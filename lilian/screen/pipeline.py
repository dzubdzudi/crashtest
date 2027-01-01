"""Exécution d'une chaîne de blocs de criblage : lecture du CSV, calculs, filtres, reprise après arrêt.

Le tableau de travail est une liste de dictionnaires (un par molécule) : `{"ID", "SMILES", …grandeurs…}`, plus
`"_out"` (raison de la mise à l'écart) quand la molécule est écartée. Rien n'est supprimé : une molécule écartée garde
sa ligne et sa raison, de sorte qu'on puisse toujours dire POURQUOI un composé a disparu.

L'avancement est sauvegardé après chaque bloc dans `state.json` : si on arrête (ou si le courant saute), `resume()`
reprend au bloc suivant.
"""
import csv
import json
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from lilian.screen import blocks as B

def _tr(s):
    """Traduit un message de journal.

    Le texte fixe est traduit d'un seul tenant, puis les valeurs y sont posées : un message
    découpé en morceaux se fait recoller de travers dès qu'une langue n'a pas le même ordre de
    mots, et c'est ainsi qu'on obtient des phrases qui ne veulent plus rien dire.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


Row = Dict[str, object]
Log = Callable[[str], None]
Progress = Callable[[float, str], None]
Cancel = Callable[[], bool]


# ----------------------------------------------------------------------------- lecture du CSV
def sniff_csv(path: Path) -> Tuple[str, List[str]]:
    head = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:5]
    if not head:
        raise ValueError("fichier vide")
    sample = "\n".join(head)
    try:
        sep = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        sep = max([",", ";", "\t"], key=lambda s: head[0].count(s))
    cols = [c.strip() for c in head[0].split(sep)]
    return sep, cols


def read_csv(path, limit: int = 0, skip_invalid: bool = True, deduplicate: bool = True,
             log: Log = lambda s: None) -> Tuple[List[Row], Dict]:
    """Lit le CSV. Exige « ID » puis « SMILES » ; signale clairement un en-tête inattendu."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(_tr("fichier introuvable : %s") % path)
    sep, cols = sniff_csv(path)
    if len(cols) < 2:
        raise ValueError(_tr("il faut au moins deux colonnes (ID puis SMILES) ; en-tête lu : %s")
                         % (cols,))
    if cols[0].upper() != "ID" or cols[1].upper() not in ("SMILES", "SMILE"):
        raise ValueError(_tr("la première colonne doit s'appeler « ID » et la deuxième "
                             "« SMILES » ; ici : « %s » et « %s »") % (cols[0], cols[1]))
    rows: List[Row] = []
    stats = {"lues": 0, "illisibles": 0, "doublons": 0, "separateur": repr(sep), "colonnes": cols}
    seen = {}
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as fh:
        reader = csv.reader(fh, delimiter=sep)
        next(reader, None)
        for line in reader:
            if not line or not line[0].strip():
                continue
            stats["lues"] += 1
            ident = line[0].strip()
            smi = line[1].strip() if len(line) > 1 else ""
            row: Row = {"ID": ident, "SMILES": smi}
            for c, v in zip(cols[2:], line[2:]):
                row[c] = v.strip()
            m = Chem.MolFromSmiles(smi) if smi else None
            if m is None:
                stats["illisibles"] += 1
                row["_out"] = "SMILES illisible"
                if not skip_invalid:
                    raise ValueError(_tr("SMILES illisible pour %s : %s") % (ident, smi))
                rows.append(row)
                continue
            can = Chem.MolToSmiles(m)
            row["canonical"] = can
            if deduplicate and can in seen:
                stats["doublons"] += 1
                row["_out"] = _tr("doublon de %s") % seen[can]
                rows.append(row)
                continue
            seen[can] = ident
            rows.append(row)
            if limit and sum(1 for r in rows if not r.get("_out")) >= limit:
                break
    log(_tr("CSV lu : %s ligne(s), %s SMILES illisible(s), %s doublon(s) ; séparateur %s")
        % (stats["lues"], stats["illisibles"], stats["doublons"], stats["separateur"]))
    return rows, stats


# ----------------------------------------------------------------------------- blocs de calcul
def _apply_filters(row: Row, block: Dict, label: str) -> Optional[str]:
    """Applique les bornes du bloc. Renvoie la raison de la mise à l'écart, ou None."""
    for key, f in (block.get("filters") or {}).items():
        if not f.get("on"):
            continue
        v = row.get(key)
        if v is None or isinstance(v, str):
            continue
        lo, hi = f.get("min"), f.get("max")
        if lo is not None and float(v) < float(lo):
            return f"{label} : {key} = {float(v):g} < {float(lo):g}"
        if hi is not None and float(v) > float(hi):
            return f"{label} : {key} = {float(v):g} > {float(hi):g}"
    return None


def run_physchem(row: Row, block: Dict) -> Dict:
    vals = B._rdkit_descriptors(str(row.get("canonical") or row["SMILES"]))
    chosen = block.get("metrics") or list(vals)
    return {k: v for k, v in vals.items() if k in chosen}


def run_rules(row: Row, block: Dict, metrics: List[B.Metric], label: str) -> Tuple[Dict, Optional[str]]:
    """Lipinski / Veber : on compte les violations au lieu d'écarter sur le premier dépassement."""
    vals = B._rdkit_descriptors(str(row.get("canonical") or row["SMILES"]))
    out = {m.key: vals[m.key] for m in metrics if m.key in vals}
    tol = int((block.get("params") or {}).get("max_violations", 0) or 0)
    violations = []
    for m in metrics:
        f = (block.get("filters") or {}).get(m.key, {})
        lo = f.get("min", m.default_min) if f.get("on") else m.default_min
        hi = f.get("max", m.default_max) if f.get("on") else m.default_max
        v = out.get(m.key)
        if v is None:
            continue
        if lo is not None and v < float(lo):
            violations.append(f"{m.key} < {float(lo):g}")
        if hi is not None and v > float(hi):
            violations.append(f"{m.key} > {float(hi):g}")
    out[f"{block['kind']}_violations"] = float(len(violations))
    if len(violations) > tol:
        return out, (_tr("%s : %d violation(s) (toléré : %s) — ")
                     % (label, len(violations), tol)) + ", ".join(violations)
    return out, None


def run_standardise(row: Row, block: Dict) -> Dict:
    from rdkit import Chem
    p = block.get("params") or {}
    m = Chem.MolFromSmiles(str(row.get("canonical") or row["SMILES"]))
    if m is None:
        raise ValueError("SMILES illisible")
    frags = Chem.GetMolFrags(m, asMols=True, sanitizeFrags=False)
    out = {"n_fragments": float(len(frags))}
    if p.get("largest_fragment") and len(frags) > 1:
        m = max(frags, key=lambda f: f.GetNumHeavyAtoms())
    if p.get("remove_isotopes"):
        for a in m.GetAtoms():
            a.SetIsotope(0)
    if p.get("neutralise"):
        pattern = Chem.MolFromSmarts("[+1!h0!$([*]~[-1,-2,-3,-4]),-1!$([*]~[+1,+2,+3,+4])]")
        at_matches = m.GetSubstructMatches(pattern)
        if at_matches:
            m = Chem.RWMol(m)
            for (idx,) in at_matches:
                a = m.GetAtomWithIdx(idx)
                chg = a.GetFormalCharge()
                a.SetFormalCharge(0)
                a.SetNumExplicitHs(max(0, a.GetTotalNumHs() - chg))
                a.UpdatePropertyCache(strict=False)
            m = m.GetMol()
    try:
        Chem.SanitizeMol(m)
    except Exception:
        m.UpdatePropertyCache(strict=False)
    row["canonical"] = Chem.MolToSmiles(m)
    return out


def run_pains(row: Row, block: Dict) -> Tuple[Dict, Optional[str]]:
    from rdkit import Chem
    from rdkit.Chem import FilterCatalog
    p = block.get("params") or {}
    name = str(p.get("catalogue", "PAINS"))
    params = FilterCatalog.FilterCatalogParams()
    enum = getattr(FilterCatalog.FilterCatalogParams.FilterCatalogs, name, None)
    if enum is None:
        raise ValueError(_tr("catalogue inconnu : %s") % name)
    params.AddCatalog(enum)
    cat = FilterCatalog.FilterCatalog(params)
    m = Chem.MolFromSmiles(str(row.get("canonical") or row["SMILES"]))
    if m is None:
        raise ValueError("SMILES illisible")
    hits = cat.GetMatches(m)
    names = [h.GetDescription() for h in hits]
    out = {"pains_hits": float(len(names))}
    if names:
        row["pains_names"] = "; ".join(names[:5])
    if names and p.get("drop", True):
        return out, f"{name} : {len(names)} motif(s) — {', '.join(names[:3])}"
    return out, None


def run_substructure(row: Row, block: Dict) -> Tuple[Dict, Optional[str]]:
    from rdkit import Chem
    p = block.get("params") or {}
    smarts = str(p.get("smarts") or "").strip()
    if not smarts:
        return {}, None
    q = Chem.MolFromSmarts(smarts)
    if q is None:
        raise ValueError(_tr("SMARTS illisible : %s") % smarts)
    m = Chem.MolFromSmiles(str(row.get("canonical") or row["SMILES"]))
    if m is None:
        raise ValueError("SMILES illisible")
    n = len(m.GetSubstructMatches(q))
    out = {"smarts_hits": float(n)}
    mode = str(p.get("mode", "obligatoire"))
    if mode == "obligatoire" and n == 0:
        return out, _tr("motif obligatoire absent (%s)") % smarts
    if mode == "interdit" and n > 0:
        return out, _tr("motif interdit présent (%s, %d×)") % (smarts, n)
    return out, None


def run_conformers(row: Row, block: Dict) -> Dict:
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdMolAlign
    p = block.get("params") or {}
    m = Chem.AddHs(Chem.MolFromSmiles(str(row.get("canonical") or row["SMILES"])))
    prm = AllChem.ETKDGv3()
    prm.randomSeed = int(p.get("seed", 7))
    prm.pruneRmsThresh = float(p.get("rmsd_prune", 0.5))
    ids = list(AllChem.EmbedMultipleConfs(m, numConfs=int(p.get("n_conf", 10)), params=prm))
    if not ids:
        raise RuntimeError("aucun conformère généré")
    try:
        res = AllChem.MMFFOptimizeMoleculeConfs(m, maxIters=2000, numThreads=0)
        energies = [e for _c, e in res]
    except Exception:
        res = AllChem.UFFOptimizeMoleculeConfs(m, maxIters=2000, numThreads=0)
        energies = [e for _c, e in res]
    return {"mmff_energy": float(min(energies)), "n_conformers": float(len(ids))}


def _mol_for_qm(row: Row, seed: int = 7):
    """Molécule 3D de Lilian prête pour un calcul (conformère MMFF le plus bas)."""
    from lilian.chem import rdkit_bridge as rb
    m = rb.from_smiles(str(row.get("canonical") or row["SMILES"]))
    rb.optimize(m, n_conf=8, seed=seed)
    return m


def run_xtb(row: Row, block: Dict, workdir: Path, log: Log, cancel: Cancel) -> Tuple[Dict, Optional[str]]:
    """Optimisation GFN2, ou optimisation + fréquences avec reprise le long du mode imaginaire."""
    import numpy as np
    from lilian.qm import tasks, xtb
    p = block.get("params") or {}
    m = _mol_for_qm(row)
    els = [a.el for a in m.atoms]
    coords = m.coords().copy()
    s = xtb.XtbSettings(level="--gfn 2", solvent=str(p.get("solvent") or ""), charge=int(p.get("charge", 0) or 0),
                        cores=int(p.get("cores", 2)), tight=bool(p.get("tight", False)))
    bonds = [(b.a, b.b) for b in m.bonds]

    def ctx(sub, co):
        return tasks.Ctx(els, co, bonds, workdir / sub, log=lambda x: None, cancel=cancel)

    if block["kind"] == "xtb_opt":
        r = tasks.xtb_opt(ctx("opt", coords), s)
        if r.get("error"):
            return {}, "xtb : " + str(r["error"])[:150]
        return {"xtb_energy": r.get("E")}, None

    attempts = 0
    max_att = int(p.get("max_attempts", 10))
    best: Dict = {}
    while attempts < max_att:
        attempts += 1
        if cancel():
            return best, "arrêté"
        r = tasks.xtb_freq(ctx(f"freq_{attempts:02d}", coords), s)
        if r.get("error"):
            return best, "xtb : " + str(r["error"])[:150]
        n_imag = int(r.get("n_imag") or 0)
        best = {"xtb_energy": r.get("E"), "n_imag": float(n_imag), "attempts": float(attempts)}
        if r.get("G") is not None and r.get("E") is not None:
            best["zpe"] = None                           # xtb ne donne pas le ZPE séparément
        if r.get("coords") is not None:
            coords = np.asarray(r["coords"])
        if n_imag == 0 and p.get("until_clean", True):
            break
        neg = [v for v in (r.get("vibs") or []) if v.freq < -5.0 and v.disp]
        if not neg:
            break
        v = min(neg, key=lambda x: x.freq)               # on descend le long du mode le plus bas
        d = np.asarray(v.disp)
        if d.shape != coords.shape:
            break
        coords = coords + 0.35 * d
        log(_tr("%s : %d fréquence(s) imaginaire(s) à l'essai %d, on suit le mode %.0f cm⁻¹")
            % (row["ID"], n_imag, attempts, v.freq))
    if best.get("n_imag", 0) > 0 and p.get("drop_imaginary"):
        return best, _tr("fréquence imaginaire persistante après %d essai(s)") % attempts
    return best, None


def run_dft(row: Row, block: Dict, workdir: Path, log: Log, cancel: Cancel) -> Tuple[Dict, Optional[str]]:
    from lilian.qm import pyscfrun, tasks
    p = block.get("params") or {}
    m = _mol_for_qm(row)
    els = [a.el for a in m.atoms]
    s = pyscfrun.PyscfSettings(level_index=int(p.get("level", 2)), task="optfreq" if p.get("freq", True) else "opt",
                               pcm_model=str(p.get("pcm", "C-PCM")), solvent=str(p.get("solvent", "Air")),
                               threads=int(p.get("cores", 2)))
    ctx = tasks.Ctx(els, m.coords().copy(), [(b.a, b.b) for b in m.bonds], workdir / "dft",
                    log=lambda x: None, cancel=cancel)
    r = tasks.pyscf_task(ctx, s)
    if r.get("error"):
        return {}, "PySCF : " + str(r["error"])[:150]
    out = {"dft_energy": r.get("E"), "dft_gibbs": r.get("G")}
    if r.get("n_imag") is not None:
        out["n_imag"] = float(r["n_imag"])
    return out, None


def run_dock(row: Row, block: Dict, workdir: Path, log: Log, cancel: Cancel) -> Tuple[Dict, Optional[str]]:
    from lilian.chem import rdkit_bridge as rb
    from lilian.dock import run as dockrun
    p = block.get("params") or {}
    targets = dockrun.split_targets(str(p.get("targets") or ""))
    if not targets:
        return {}, "aucune cible de docking indiquée"
    m = _mol_for_qm(row)
    workdir.mkdir(parents=True, exist_ok=True)
    lig = workdir / "ligand.sdf"
    rb.save_sdf(m, lig)
    opts = {"exhaustiveness": int(p.get("exhaustiveness", 8)), "n_poses": int(p.get("n_poses", 9)),
            "box": float(p.get("box", 20.0)), "ph": float(p.get("ph", 7.4)), "seed": int(p.get("seed", 0) or 0),
            "keep_water": bool(p.get("keep_water")), "cpu": int(p.get("cpu", 4)),
            "metals": [x.strip().upper() for x in str(p.get("metals") or "").replace(",", ";").split(";") if x.strip()]}
    job = dockrun.build_job("multi" if len(targets) > 1 else "simple", targets, lig, opts)
    r = dockrun.run(workdir, job, lambda line: None, cancel)
    if not r.get("ok"):
        return {}, "docking : " + str(r.get("error"))[:150]
    scores, n = [], 0
    for tg in r.get("targets", []):
        for pose in tg.get("poses", []) or []:
            if pose.get("score") is not None:
                scores.append(float(pose["score"]))
            n += 1
    if not scores:
        return {"dock_poses": float(n)}, "docking : aucune pose notée"
    row["dock_seed"] = job["options"]["seed"]
    return {"dock_score": min(scores), "dock_poses": float(n)}, None


# ----------------------------------------------------------------------------- chaîne complète
HEAVY = {"xtb_opt", "xtb_freq", "dft", "dock"}


def run_protonation(row: Row, block: Dict) -> Dict:
    """Met la molécule sous la forme qu'elle a au pH demandé, et éventuellement la remplace."""
    from lilian.screen import chimie
    p = block.get("params") or {}
    smiles = str(row.get("canonical") or row["SMILES"])
    out = dict(chimie.etat_de_protonation(smiles, float(p.get("ph", 7.4))))
    if p.get("tautomere", True):
        base = str(out.get("smiles_ph") or smiles)
        out.update(chimie.tautomere_principal(base))
    if p.get("remplacer", True):
        # LA SUITE DE LA CHAÎNE TRAVAILLE SUR CETTE FORME.
        #
        # C'est tout l'intérêt de la brique : docker une forme neutre d'un acide carboxylique qui
        # est en réalité un carboxylate à pH 7,4, c'est se tromper de molécule — la charge change
        # les interactions électrostatiques du site. Le SMILES d'entrée reste dans sa colonne.
        forme = out.get("smiles_tautomere") or out.get("smiles_ph")
        if forme:
            row["smiles_avant_ph"] = smiles
            row["canonical"] = forme
    return out


def run_admet(row: Row, block: Dict) -> Dict:
    """Descripteurs et règles publiées, plus les catalogues d'alertes demandés."""
    from lilian.screen import chimie
    p = block.get("params") or {}
    smiles = str(row.get("canonical") or row["SMILES"])
    out = dict(chimie.admet(smiles, charge_ph=row.get("charge_ph")))
    choix = str(p.get("alertes", "BRENK+NIH+PAINS"))
    if choix and choix != "aucun":
        out.update(chimie.alertes_structurales(smiles, tuple(choix.split("+"))))
    return out


def references_tanimoto(block: Dict) -> List:
    """Prépare les empreintes des références UNE SEULE FOIS pour tout le lot.

    Les recalculer à chaque molécule coûterait autant que le criblage lui-même : avec mille
    molécules et dix références, c'est dix mille empreintes au lieu de dix.
    """
    from lilian.screen import chimie
    p = block.get("params") or {}
    couples: List[Tuple[str, str]] = []
    for morceau in str(p.get("references") or "").split(";"):
        morceau = morceau.strip()
        if not morceau:
            continue
        if "=" in morceau:
            nom, smi = morceau.split("=", 1)
            couples.append((nom.strip(), smi.strip()))
        else:
            couples.append((morceau, morceau))
    chemin = str(p.get("fichier") or "").strip()
    if chemin:
        try:
            lignes, _ = read_csv(Path(chemin), limit=0, skip_invalid=True, deduplicate=False)
            couples += [(str(r["ID"]), str(r["SMILES"])) for r in lignes]
        except Exception:
            pass
    rayon, bits = int(p.get("rayon", 2)), int(p.get("bits", 2048))
    prets = []
    for nom, smi in couples:
        fp = chimie.empreinte(smi, rayon, bits)
        if fp is not None:
            prets.append((nom, fp))
    return prets


def run_diversity(rows: List[Row], block: Dict, log: Log) -> Dict:
    """Range le lot entier dans des cases (MW, logP, TPSA) et n'en garde qu'un nombre par case."""
    from lilian.screen import chimie
    p = block.get("params") or {}
    vivantes = alive(rows)
    # LA LARGEUR DE CASE EST LE RÉGLAGE NORMAL ; les bornes restent acceptées pour les chaînes
    # déjà enregistrées, qui ne doivent pas cesser de fonctionner.
    largeurs = {"mw": float(p.get("largeur_mw") or 0.0),
                "logp": float(p.get("largeur_logp") or 0.0),
                "tpsa": float(p.get("largeur_tpsa") or 0.0)}
    bornes = {"mw": _nombres(p.get("bornes_mw")), "logp": _nombres(p.get("bornes_logp")),
              "tpsa": _nombres(p.get("bornes_tpsa"))}
    # LES TROIS GRANDEURS SONT CALCULÉES ICI SI ELLES MANQUENT : la brique doit pouvoir servir
    # sans qu'on ait pensé à poser « Physico-chimie » avant elle.
    for r in vivantes:
        if not all(isinstance(r.get(k), (int, float)) for k in ("mw", "logp", "tpsa")):
            r.update(_physchem_minimal(str(r.get("canonical") or r["SMILES"])))
    gardes, compte = chimie.repartir_en_cases(
        vivantes, bornes, par_case=int(p.get("par_case", 5)),
        colonne=str(p.get("column") or ""), meilleur_grand=bool(p.get("meilleur_grand", False)),
        graine=int(p.get("seed", 2026)), largeurs=largeurs)
    garde = set(gardes)
    stats = {"kind": "diversity", "entrees": len(vivantes), "erreurs": 0, "ecartees": 0}
    for i, r in enumerate(vivantes):
        for cle, nom in (("mw", "case_mw"), ("logp", "case_logp"), ("tpsa", "case_tpsa")):
            r[nom] = (chimie.case_par_largeur(r.get(cle), largeurs[cle]) if largeurs[cle]
                      else chimie.case_de(r.get(cle), bornes[cle]))
        if i not in garde:
            r["_out"] = _tr("diversité : la case (%s, %s, %s) était déjà pleine") % (
                r["case_mw"], r["case_logp"], r["case_tpsa"])
            stats["ecartees"] += 1
    stats.update(compte)
    # LE COMPTE DE SORTIE EST DÉCLARÉ COMME POUR LES AUTRES BRIQUES.
    #
    # Sans lui, le tableau « combien en reste-t-il ? » affichait un tiret sur la seule ligne qui
    # écarte des molécules — c'est-à-dire précisément celle qu'on voulait lire.
    stats["sorties"] = len(alive(rows))
    log(_tr("diversité : %d case(s) occupée(s), %d molécule(s) gardée(s) sur %d")
        % (compte.get("cases_occupees", 0), compte.get("gardees", 0), len(vivantes)))
    return stats


def _nombres(texte) -> List[float]:
    """Lit « 150;250;350 » en liste de nombres, en ignorant ce qui n'en est pas."""
    out = []
    for m in str(texte or "").replace(",", ";").split(";"):
        m = m.strip()
        if not m:
            continue
        try:
            out.append(float(m))
        except ValueError:
            continue
    return sorted(out)


def _physchem_minimal(smiles: str) -> Dict:
    """Masse molaire, logP et TPSA — le strict nécessaire au rangement par cases."""
    try:
        from rdkit import Chem
        from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return {}
        return {"mw": round(float(Descriptors.MolWt(mol)), 2),
                "logp": round(float(Crippen.MolLogP(mol)), 2),
                "tpsa": round(float(rdMolDescriptors.CalcTPSA(mol)), 2)}
    except Exception:
        return {}


def lire_contraintes(texte: str) -> List[Dict]:
    """Lit « Aromatic-Acceptor:4.0-7.0 ; Donor-Acceptor:2.5-5 » en contraintes utilisables."""
    out: List[Dict] = []
    for morceau in str(texte or "").split(";"):
        morceau = morceau.strip()
        if not morceau or ":" not in morceau:
            continue
        paire, intervalle = morceau.split(":", 1)
        if "-" not in paire:
            continue
        a, b = paire.split("-", 1)
        bornes = intervalle.replace("–", "-").split("-")
        try:
            dmin = float(bornes[0])
            dmax = float(bornes[1]) if len(bornes) > 1 else 99.0
        except (ValueError, IndexError):
            continue
        out.append({"a": a.strip(), "b": b.strip(), "dmin": dmin, "dmax": dmax})
    return out


def run_pharmacophore(row: Row, block: Dict) -> Tuple[Dict, Optional[str]]:
    """Vérifie les contraintes de distance sur les conformères, et écarte si demandé."""
    from lilian.screen import chimie
    p = block.get("params") or {}
    contraintes = lire_contraintes(str(p.get("contraintes") or ""))
    out = chimie.satisfait_pharmacophore(
        str(row.get("canonical") or row["SMILES"]), contraintes,
        n_conformeres=int(p.get("n_conformeres", 10)), graine=int(p.get("seed", 2026)))
    raison = None
    if p.get("drop", True) and not out.get("pharmacophore_ok"):
        raison = _tr("pharmacophore : %s") % (out.get("pharmacophore_note") or _tr("non satisfait"))
    return out, raison


def alive(rows: List[Row]) -> List[Row]:
    return [r for r in rows if not r.get("_out")]


def run_block(rows: List[Row], block: Dict, workdir: Path, log: Log, progress: Progress,
              cancel: Cancel) -> Dict:
    """Applique un bloc à toutes les molécules encore en course. Renvoie des statistiques."""
    d = B.BY_KIND[block["kind"]]
    todo = alive(rows)
    stats = {"kind": block["kind"], "entrees": len(todo), "erreurs": 0, "ecartees": 0}
    if block["kind"] == "diversity":
        # LE TRI PAR DIVERSITÉ PORTE SUR LE LOT ENTIER, pas molécule par molécule : on ne peut pas
        # savoir si une case est pleine avant d'avoir vu tout le monde.
        return run_diversity(rows, block, log)
    if block["kind"] == "rank":
        p = block.get("params") or {}
        col = str(p.get("column") or "")
        keep = int(p.get("keep", 0) or 0)
        vals = [r for r in todo if isinstance(r.get(col), (int, float))]
        vals.sort(key=lambda r: float(r[col]), reverse=not p.get("ascending", True))
        if keep and len(vals) > keep:
            for r in vals[keep:]:
                r["_out"] = _tr("classement : hors des %s meilleures sur %s") % (keep, col)
                stats["ecartees"] += 1
        stats["sans_valeur"] = len(todo) - len(vals)
        log(_tr("classement sur « %s » : %d molécule(s) notées, %d écartée(s)")
            % (col, len(vals), stats["ecartees"]))
        stats["sorties"] = len(alive(rows))
        return stats

    refs_tanimoto = references_tanimoto(block) if block["kind"] == "tanimoto" else None
    if block["kind"] == "tanimoto" and not refs_tanimoto:
        # Sans référence lisible, la similarité n'a pas de sens : on le dit au lieu de remplir une
        # colonne de vides que l'on prendrait pour « aucune ressemblance ».
        log(_tr("similarité : aucune référence lisible, le bloc est sans effet"))
        stats["sorties"] = len(alive(rows))
        stats["sans_reference"] = True
        return stats

    for i, row in enumerate(todo):
        if cancel():
            stats["arrete"] = True
            break
        progress(i / max(1, len(todo)), f"{d.label} — {row['ID']} ({i + 1}/{len(todo)})")
        sub = workdir / block["kind"] / str(row["ID"]).replace("/", "_")[:60]
        try:
            reason = None
            if block["kind"] == "physchem":
                row.update(run_physchem(row, block))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "lipinski":
                vals, reason = run_rules(row, block, B.LIPINSKI_METRICS, "Lipinski")
                row.update(vals)
            elif block["kind"] == "veber":
                vals, reason = run_rules(row, block, B.VEBER_METRICS, "Veber")
                row.update(vals)
            elif block["kind"] == "sa":
                row.update(B._sa_score(str(row.get("canonical") or row["SMILES"])))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "standardise":
                row.update(run_standardise(row, block))
            elif block["kind"] == "pains":
                vals, reason = run_pains(row, block)
                row.update(vals)
                reason = reason or _apply_filters(row, block, d.label)
            elif block["kind"] == "substructure":
                vals, reason = run_substructure(row, block)
                row.update(vals)
            elif block["kind"] == "conformers":
                row.update(run_conformers(row, block))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "protonation":
                row.update(run_protonation(row, block))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "admet":
                row.update(run_admet(row, block))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "tanimoto":
                from lilian.screen import chimie
                p_t = block.get("params") or {}
                row.update(chimie.tanimoto(str(row.get("canonical") or row["SMILES"]),
                                           refs_tanimoto, int(p_t.get("rayon", 2)),
                                           int(p_t.get("bits", 2048))))
                reason = _apply_filters(row, block, d.label)
            elif block["kind"] == "pharmacophore":
                vals, reason = run_pharmacophore(row, block)
                row.update(vals)
                reason = reason or _apply_filters(row, block, d.label)
            elif block["kind"] in ("xtb_opt", "xtb_freq"):
                vals, reason = run_xtb(row, block, sub, log, cancel)
                row.update({k: v for k, v in vals.items() if v is not None})
                reason = reason or _apply_filters(row, block, d.label)
            elif block["kind"] == "dft":
                vals, reason = run_dft(row, block, sub, log, cancel)
                row.update({k: v for k, v in vals.items() if v is not None})
                reason = reason or _apply_filters(row, block, d.label)
            elif block["kind"] == "dock":
                vals, reason = run_dock(row, block, sub, log, cancel)
                row.update({k: v for k, v in vals.items() if v is not None})
                reason = reason or _apply_filters(row, block, d.label)
            else:
                raise ValueError(_tr("bloc non exécutable : %s") % block["kind"])
            if reason:
                row["_out"] = reason
                stats["ecartees"] += 1
        except Exception as e:
            row["_error"] = f"{d.label} : {e}"
            row["_out"] = _tr("erreur — %s") % e
            stats["erreurs"] += 1
            log(_tr("%s : %s a échoué — %s") % (row["ID"], _tr(d.label), e))
    stats["sorties"] = len(alive(rows))
    log(_tr("%s : %s entrée(s) → %s restante(s) (%s écartée(s), %s erreur(s))")
        % (_tr(d.label), stats["entrees"], stats["sorties"], stats["ecartees"],
           stats["erreurs"]))
    return stats


def save_state(workdir: Path, rows: List[Row], done: int, chain: List[Dict], stats: List[Dict]):
    (Path(workdir) / "state.json").write_text(
        json.dumps({"rows": rows, "done": done, "chain": chain, "stats": stats,
                    "saved": time.strftime("%Y-%m-%d %H:%M:%S")}, default=str), encoding="utf-8")


def load_state(workdir: Path) -> Optional[Dict]:
    f = Path(workdir) / "state.json"
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_step_removed(workdir: Path, k: int, block: Dict, removed: List[Row]) -> Optional[Path]:
    """CSV des molécules écartées PAR CE BLOC : identifiant, SMILES, raison, et les valeurs calculées.

    Un criblage sans ce fichier est inexploitable : quand il ne reste que 40 molécules sur 200 000, la question
    suivante est toujours « pourquoi les autres sont parties ». L'ID est repris tel quel pour pouvoir retrouver
    chaque composé dans le fichier d'origine.
    """
    if not removed:
        return None
    d = B.BY_KIND.get(block["kind"])
    name = "etape_%02d_%s_retirees.csv" % (k, block["kind"])
    out = Path(workdir) / name
    cols = columns_of(removed)
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["# bloc %d : %s (difficulté %s/5) — %d molécule(s) écartée(s)"
                    % (k, d.label if d else block["kind"], d.difficulty if d else "?", len(removed))])
        w.writerow(["raison"] + cols)
        for r in removed:
            w.writerow([r.get("_out", "")] + [r.get(c, "") for c in cols])
    return out


def run_chain(chain: List[Dict], workdir: Path, log: Log = lambda s: None,
              progress: Progress = lambda f, t: None, cancel: Cancel = lambda: False,
              resume: bool = True) -> Dict:
    """Exécute toute la chaîne. Reprend où elle s'était arrêtée si `state.json` est présent."""
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if not chain or chain[0]["kind"] != "csv":
        return {"ok": False, "error": "la chaîne doit commencer par le bloc « Entrée : fichier CSV »"}
    state = load_state(workdir) if resume else None
    stats: List[Dict] = []
    if state and state.get("chain") == chain:
        rows = state["rows"]
        start = int(state["done"])
        stats = state.get("stats", [])
        log(_tr("reprise : %d bloc(s) déjà faits, %d molécule(s) encore en course")
            % (start, len(alive(rows))))
    else:
        p = chain[0].get("params") or {}
        try:
            rows, csv_stats = read_csv(p.get("path"), int(p.get("limit", 0) or 0),
                                       bool(p.get("skip_invalid", True)), bool(p.get("deduplicate", True)), log)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        stats = [{"kind": "csv", "entrees": csv_stats["lues"], "sorties": len(alive(rows)),
                  "ecartees": csv_stats["illisibles"] + csv_stats["doublons"], "erreurs": 0, "detail": csv_stats}]
        f0 = write_step_removed(workdir, 0, chain[0], [r for r in rows if r.get("_out")])
        if f0:
            stats[0]["fichier_retirees"] = str(f0)
        start = 1
        save_state(workdir, rows, start, chain, stats)
    n_blocks = len(chain)
    for k in range(start, n_blocks):
        block = chain[k]
        if cancel():
            save_state(workdir, rows, k, chain, stats)
            return {"ok": False,
                    "error": _tr("Criblage arrêté (reprise possible : relance avec le même "
                                 "dossier)."),
                    "rows": rows, "stats": stats, "done": k}
        log(_tr("— bloc %d/%d : %s (difficulté %s/5)")
            % (k, n_blocks - 1, _tr(B.BY_KIND[block["kind"]].label),
               B.BY_KIND[block["kind"]].difficulty))

        def sub_progress(f: float, text: str, k=k):
            progress((k + max(0.0, min(1.0, f))) / n_blocks, text)
        before = {id(r) for r in alive(rows)}
        stats.append(run_block(rows, block, workdir, log, sub_progress, cancel))
        removed = [r for r in rows if id(r) in before and r.get("_out")]
        f = write_step_removed(workdir, k, block, removed)
        if f:
            stats[-1]["fichier_retirees"] = str(f)
            log("%d molécule(s) écartée(s) par ce bloc → %s" % (len(removed), f.name))
        save_state(workdir, rows, k + 1, chain, stats)
        if not alive(rows):
            log("plus aucune molécule en course : on s'arrête ici")
            break
    out = {"ok": True, "rows": rows, "stats": stats, "survivors": len(alive(rows)), "total": len(rows)}
    write_results(workdir, rows)
    out["files"] = {"final": str(Path(workdir) / "survivantes.csv"), "complet": str(Path(workdir) / "resultats.csv"),
                    "etapes": [s["fichier_retirees"] for s in stats if s.get("fichier_retirees")]}
    return out


def columns_of(rows: List[Row]) -> List[str]:
    first = ["ID", "SMILES", "canonical"]
    rest: List[str] = []
    for r in rows:
        for k in r:
            if k not in first and k not in rest and not k.startswith("_"):
                rest.append(k)
    return first + sorted(rest) + ["_out", "_error"]


def write_results(workdir: Path, rows: List[Row]) -> Path:
    """Deux fichiers : toutes les molécules avec la raison de leur sortie, et les survivantes seules."""
    cols = columns_of(rows)
    out = Path(workdir) / "resultats.csv"
    with out.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])
    keep = Path(workdir) / "survivantes.csv"
    with keep.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow([c for c in cols if not c.startswith("_")])
        for r in alive(rows):
            w.writerow([r.get(c, "") for c in cols if not c.startswith("_")])
    return out
