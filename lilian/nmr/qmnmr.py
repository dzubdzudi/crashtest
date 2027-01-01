"""RMN quantique (GIAO) : conformères, moyenne de Boltzmann, référence TMS calculée, moyenne des atomes équivalents.

Enchaînement d'un calcul « RMN quantique » :

1. **Conformères** — ETKDGv3 + MMFF94 (RDKit), élagage par RMSD. Option « un seul conformère » pour aller vite.
2. **Énergies** — chaque conformère est optimisé puis repris en point simple au niveau demandé ; les poids de Boltzmann
   sont calculés à la température choisie et les conformères sous 1 % sont ignorés (seuil réglable).
3. **Solvatation** — jamais le vide : si l'utilisateur ne choisit rien, le milieu est l'**air** (ε = 1,00059), ce qui est
   numériquement très proche de la phase gaz mais apparaît explicitement dans le compte rendu.
4. **Écrans** — σ par GIAO pour chaque conformère retenu, puis moyenne pondérée.
5. **Référence TMS** — le tétraméthylsilane est calculé AU MÊME NIVEAU (même méthode, même base, même solvatation) et
   mis en cache ; δ = σ(TMS) − σ(atome).
6. **Atomes équivalents** — moyenne sur les classes de symétrie (les 3 H d'un méthyle donnent un seul signal).
7. **H polaires** — en l'absence de solvatation explicite, les H échangeables (O–H, N–H, S–H) sont mal décrits : un
   décalage empirique additif, affiché et modifiable, leur est appliqué (voir `POLAR_SHIFTS`).
"""
import hashlib
import json
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from lilian.qm import pyscfrun

def _tr(s):
    """Traduit un message de journal.

    Le texte fixe est traduit d'un seul tenant, puis les valeurs y sont posées : un message
    découpé en morceaux se fait recoller de travers dès qu'une langue n'a pas le même ordre de
    mots, et c'est ainsi qu'on obtient des phrases qui ne veulent plus rien dire.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


R_KCAL = 1.987204259e-3            # kcal·mol⁻¹·K⁻¹
HARTREE_KCAL = 627.5094740631

# Décalages des protons échangeables : aucune valeur universelle n'existe, et Lilian n'en invente donc pas. Le
# déplacement d'un O–H ou d'un N–H dépend de la concentration, de la température et du solvant — pour un alcool
# dans le chloroforme deutéré, l'expérience couvre couramment 1 à 5 ppm selon la dilution. Un continuum ne décrit
# pas la liaison hydrogène, d'où l'écart, mais le corriger par une constante serait arbitraire. Les valeurs partent
# donc de zéro, la correction est désactivée, et le panneau RMN propose de la CALIBRER sur une valeur
# expérimentale connue : Lilian calcule l'écran, l'utilisateur donne le δ mesuré, la différence devient le décalage.
POLAR_SHIFTS: Dict[str, float] = {"O-H": 0.0, "N-H": 0.0, "S-H": 0.0}

# Tétraméthylsilane : géométrie de départ (optimisée ensuite au niveau demandé)
TMS_SMILES = "C[Si](C)(C)C"


@dataclass
class NmrSettings:
    # B3LYP-D3BJ / def2-SVP. Ce n'est PAS le plus gros niveau disponible, et c'est délibéré : mesuré sur le
    # propan-1-ol, écrans référencés au TMS calculé au même niveau, contre les déplacements expérimentaux —
    #   B3LYP/def2-SVP    13C écart quadratique 3,3 ppm   1H 0,24 ppm    48 s
    #   B3LYP/6-31G(d,p)                        3,5 ppm      0,20 ppm    35 s
    #   PBE0/pcSseg-1                           6,1 ppm      0,26 ppm    46 s
    #   B3LYP/def2-TZVP                         6,4 ppm      0,17 ppm   419 s
    # La grande base est neuf fois plus lente ET moins juste en 13C : sans facteur d'échelle empirique, elle
    # dépasse systématiquement les déplacements carbone. Le défaut est donc la petite base, et les niveaux
    # supérieurs restent proposés dans la liste pour qui veut comparer.
    level_index: int = 2                       # B3LYP-D3BJ / def2-SVP (voir la mesure ci-dessus)
    pcm_model: str = "C-PCM"
    solvent: str = "CDCl3 (chloroforme deutéré)"
    charge: int = 0
    multiplicity: int = 1
    threads: int = 2
    memory_gb: int = 2                         # la RMN alloue de gros tampons : voir le repli mémoire
    maxiter: int = 300
    # Grille d'intégration DFT. C'est elle, et non le solveur, qui faisait exploser la mémoire : mesuré sur le
    # propan-1-ol en def2-TZVP, passer de la grille 3 à la grille 2 fait tomber le pic de 3,30 à 2,67 Go et le
    # champ auto-cohérent de 24,4 à 8,4 s, pour un écran isotrope IDENTIQUE au millième de ppm près.
    grid: int = 2
    conformers: bool = True                    # 1) chercher les conformères
    n_conf_max: int = 5                        # chaque conformère est un calcul complet : cinq suffisent en pratique
    boltzmann_cut: float = 1.0                 # % : en dessous, le conformère est ignoré
    temperature: float = 298.15
    optimize: bool = False                     # optimisation quantique AVANT les écrans : très coûteuse
    polar_correction: bool = False             # 3) correction empirique des H polaires — DÉSACTIVÉE par défaut
    polar_shifts: Dict[str, float] = field(default_factory=lambda: dict(POLAR_SHIFTS))
    tms_reference: bool = True                 # 4) référence TMS calculée automatiquement
    average_equivalent: bool = True


# ------------------------------------------------------------------ cache de la référence TMS
def cache_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    d = Path(base) / "Lilian" / "nmr_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def level_key(s: NmrSettings) -> str:
    raw = f"{pyscfrun.level_slug(s.level_index)}|{s.pcm_model}|{s.solvent}"
    return hashlib.sha1(raw.encode()).hexdigest()[:12]


def cached_tms(s: NmrSettings) -> Optional[Dict[str, float]]:
    f = cache_dir() / f"tms_{level_key(s)}.json"
    if f.exists():
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            return {"C": float(d["C"]), "H": float(d["H"]), "level": d.get("level", ""), "date": d.get("date", "")}
        except Exception:
            return None
    return None


def save_tms(s: NmrSettings, c: float, h: float):
    f = cache_dir() / f"tms_{level_key(s)}.json"
    f.write_text(json.dumps({"C": c, "H": h, "level": pyscfrun.level_slug(s.level_index),
                             "solvent": "%s / %s" % (s.pcm_model, _tr(s.solvent)), "date": time.strftime("%Y-%m-%d")}),
                 encoding="utf-8")


# ---------------------------------------------------------------- détail des conformères
EH_EN_KJ = 2625.4996394799


def rmsd_apres_recalage(A, B) -> float:
    """Écart quadratique moyen entre deux géométries, APRÈS le meilleur recalage possible.

    Sans recalage, deux copies de la même molécule placées à deux endroits de l'espace donnent
    un écart énorme : on mesurerait la translation, pas la différence de forme.
    """
    import numpy as _np
    from lilian.chem.geom import kabsch
    P, Q = _np.asarray(A, float), _np.asarray(B, float)
    if P.shape != Q.shape or len(P) == 0:
        return float("nan")
    R, tr = kabsch(P, Q)
    aligne = (R @ P.T).T + tr
    return float(_np.sqrt(((aligne - Q) ** 2).sum(axis=1).mean()))


def _detail_des_conformeres(els, runs, poids, temperature):
    """Un enregistrement par conformère calculé : énergie, poids, écart au plus stable.

    Les conformères ÉCARTÉS y figurent aussi, avec un poids nul. Savoir qu'un conformère a été
    calculé puis jugé trop haut en énergie fait partie du résultat : sans cette ligne, on ne
    distingue pas « il n'y en avait qu'un » de « il y en avait cinq et quatre ont été écartés ».
    """
    import numpy as _np
    lourds = [i for i, e in enumerate(els) if e != "H"]
    energies = [float(r["E"]) for r in runs]
    e_min = min(energies) if energies else 0.0
    k_plus_stable = energies.index(e_min) if energies else 0
    ref_geom = runs[k_plus_stable].get("geom") if runs else None

    def lourds_de(g):
        if g is None:
            return None
        arr = _np.asarray(g, float)
        if arr.ndim != 2 or arr.shape[0] != len(els):
            return None
        return arr[lourds] if lourds else arr

    base = lourds_de(ref_geom)
    sortie = []
    for k, r in enumerate(runs):
        g = lourds_de(r.get("geom"))
        ecart = float("nan")
        if base is not None and g is not None:
            ecart = rmsd_apres_recalage(g, base)
        sortie.append({
            "index": k,
            "energie_hartree": energies[k] if k < len(energies) else float("nan"),
            "energie_relative_kj": (energies[k] - e_min) * EH_EN_KJ if k < len(energies) else float("nan"),
            "poids": float(poids[k]) if k < len(poids) else 0.0,
            "retenu": bool(k < len(poids) and poids[k] > 0),
            "rmsd_au_plus_stable": ecart,
            "plus_stable": k == k_plus_stable,
            "geometrie": r.get("geom"),
        })
    return sortie


def _ecrire_les_geometries(workdir, els, conformeres, log) -> int:
    """Écrit un .xyz par conformère, pour que l'onglet Files ait quelque chose à montrer.

    Les géométries existaient en mémoire et disparaissaient avec le processus : l'onglet Files
    d'un calcul RMN était vide, alors que c'est la première chose qu'on veut revoir pour juger
    un écran — sur quelle structure a-t-il été calculé ?
    """
    from pathlib import Path as _P
    n = 0
    try:
        dossier = _P(workdir) / "geometries"
        dossier.mkdir(parents=True, exist_ok=True)
        for c in conformeres:
            g = c.get("geometrie")
            if g is None:
                continue
            lignes = ["%d" % len(els),
                      "conformere %d — E = %.8f Eh — %+.2f kJ/mol — poids %.1f %%%s"
                      % (c["index"] + 1, c["energie_hartree"], c["energie_relative_kj"],
                         100.0 * c["poids"], "" if c["retenu"] else " (ecarte)")]
            for e, xyz in zip(els, g):
                lignes.append("%-3s %14.8f %14.8f %14.8f" % (e, xyz[0], xyz[1], xyz[2]))
            nom = "conf_%02d%s.xyz" % (c["index"] + 1, "" if c["retenu"] else "_ecarte")
            (dossier / nom).write_text("\n".join(lignes) + "\n", encoding="utf-8")
            n += 1
    except Exception as exc:                       # écrire les géométries ne doit jamais faire
        log(_tr("géométries non écrites : %s") % exc)   # échouer un calcul qui a abouti
    return n


# ------------------------------------------------------------------ conformères
def conformers(m, n_max: int = 10, seed: int = 7) -> List[np.ndarray]:
    """Géométries de départ (Å) : ETKDGv3 + MMFF94, élaguées par RMSD. Renvoie au moins la géométrie actuelle."""
    from lilian.chem import rdkit_bridge as rb
    cur = m.coords().copy()
    if not rb.HAS_RDKIT or n_max <= 1 or len(m.atoms) < 4:
        return [cur]
    try:
        from rdkit import Chem
        from rdkit.Chem import AllChem, rdMolAlign
        mol = rb.to_rdkit(m)
        mh = Chem.Mol(mol)
        prm = AllChem.ETKDGv3()
        prm.randomSeed = seed
        prm.pruneRmsThresh = 0.5
        mh.RemoveAllConformers()
        ids = list(AllChem.EmbedMultipleConfs(mh, numConfs=max(4, n_max * 4), params=prm))
        if not ids:
            return [cur]
        try:
            AllChem.MMFFOptimizeMoleculeConfs(mh, maxIters=2000, numThreads=0)
        except Exception:
            AllChem.UFFOptimizeMoleculeConfs(mh, maxIters=2000, numThreads=0)
        keep: List[int] = []
        for cid in ids:
            if all(rdMolAlign.GetBestRMS(mh, mh, prbId=cid, refId=k) > 0.5 for k in keep):
                keep.append(cid)
            if len(keep) >= n_max:
                break
        out = [np.asarray(mh.GetConformer(c).GetPositions()) for c in keep]
        return out or [cur]
    except Exception:
        return [cur]


def boltzmann(energies_hartree: List[float], temperature: float, cut_percent: float) -> List[float]:
    """Poids de Boltzmann (somme = 1) ; les poids sous `cut_percent` % sont mis à zéro puis renormalisés."""
    e = np.asarray(energies_hartree, dtype=float)
    rel = (e - e.min()) * HARTREE_KCAL
    w = np.exp(-rel / (R_KCAL * max(1.0, temperature)))
    w = w / w.sum()
    w[w < cut_percent / 100.0] = 0.0
    if w.sum() <= 0:
        w = np.zeros_like(w)
        w[int(np.argmin(rel))] = 1.0
    return (w / w.sum()).tolist()


# ------------------------------------------------------------------ classes d'équivalence
def equivalence_classes(m) -> List[int]:
    """Classe de symétrie de chaque atome (atomes chimiquement équivalents = même classe)."""
    from lilian.chem import rdkit_bridge as rb
    n = len(m.atoms)
    if not rb.HAS_RDKIT:
        return list(range(n))
    try:
        from rdkit import Chem
        mol = rb.to_rdkit(m)
        ranks = list(Chem.CanonicalRankAtoms(mol, breakTies=False))
        return [int(r) for r in ranks] if len(ranks) == n else list(range(n))
    except Exception:
        return list(range(n))


def polar_kind(m, i: int) -> Optional[str]:
    """« O-H », « N-H », « S-H » si l'atome i est un hydrogène porté par O, N ou S."""
    if m.atoms[i].el != "H":
        return None
    for j in m.neighbors(i):
        el = m.atoms[j].el
        if el in ("O", "N", "S"):
            return f"{el}-H"
    return None


# ------------------------------------------------------------------ calcul complet
def _settings(s: NmrSettings, task: str) -> pyscfrun.PyscfSettings:
    return pyscfrun.PyscfSettings(level_index=s.level_index, task=task, pcm_model=s.pcm_model, solvent=s.solvent,
                                  charge=s.charge, multiplicity=s.multiplicity, threads=s.threads,
                                  memory_gb=s.memory_gb, maxiter=s.maxiter, grid=int(s.grid))


def _run(workdir: Path, els: List[str], coords, s: NmrSettings, task: str, log, cancel, holder,
         extra: Optional[dict] = None) -> Dict:
    st = _settings(s, task)
    job = pyscfrun.build_job(st, els, coords, extra)
    return pyscfrun.run(workdir, job, log, cancel, holder)


def tms_reference(base: Path, s: NmrSettings, log, cancel=None, holder=None) -> Tuple[Optional[Dict], str]:
    """σ(13C) et σ(1H) du TMS au même niveau. Mise en cache : calculé une seule fois par niveau et par solvant."""
    hit = cached_tms(s)
    if hit:
        log(_tr("Référence TMS : reprise du cache (%s, calculée le %s)")
            % (hit["level"], hit["date"]))
        return hit, "cache"
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        return None, "RDKit absent"
    try:
        tms = rb.from_smiles(TMS_SMILES)
    except Exception as e:
        return None, _tr("TMS : construction impossible (%s)") % e
    els = [a.el for a in tms.atoms]
    log("Référence TMS : optimisation puis écrans GIAO au même niveau (une seule fois, puis mise en cache)…")
    s2 = NmrSettings(**{**s.__dict__, "charge": 0, "multiplicity": 1})
    r = _run(base / "tms", els, tms.coords().tolist(), s2, "nmr_opt" if s.optimize else "nmr", log, cancel, holder)
    if not r.get("ok") or not r.get("shieldings"):
        return None, str(r.get("error", "échec du calcul du TMS"))[:300]
    sig = r["shieldings"]
    cs = [sig[i] for i, e in enumerate(els) if e == "C"]
    hs = [sig[i] for i, e in enumerate(els) if e == "H"]
    if not cs or not hs:
        return None, "TMS : aucun C ou H trouvé"
    ref = {"C": float(np.mean(cs)), "H": float(np.mean(hs)), "level": pyscfrun.level_slug(s.level_index),
           "date": time.strftime("%Y-%m-%d")}
    save_tms(s, ref["C"], ref["H"])
    return ref, "calculé"


def _looks_like_memory(err) -> bool:
    txt = str(err or "").lower()
    return any(k in txt for k in ("malloc", "memoryerror", "bad_alloc", "cannot allocate", "out of memory"))


def run_nmr(m, workdir: Path, s: NmrSettings, log: Callable[[str], None] = lambda x: None,
            progress: Callable[[float, str], None] = lambda f, t: None,
            cancel: Optional[Callable[[], bool]] = None, holder: Optional[list] = None) -> Dict:
    """Calcul RMN complet. Renvoie {ok, preds, conformers, reference, notes, …} ; `preds` est au format du panneau RMN."""
    workdir = Path(workdir)
    els = [a.el for a in m.atoms]
    if not els:
        return {"ok": False, "error": "molécule vide"}
    if not any(e == "C" for e in els):
        return {"ok": False, "error": "aucun carbone : la RMN 13C/1H n'a pas d'objet ici"}
    geoms = conformers(m, s.n_conf_max if s.conformers else 1)
    log(_tr("%d conformère(s) de départ ; niveau %s ; milieu %s / %s (ε = %g)")
        % (len(geoms), pyscfrun.level_slug(s.level_index), s.pcm_model, _tr(s.solvent),
           pyscfrun.eps_of(s.solvent)))
    notes: List[str] = []
    runs: List[Dict] = []
    for k, g in enumerate(geoms):
        if cancel and cancel():
            return {"ok": False, "error": "Calcul arrêté."}
        base = k / max(1, len(geoms))
        span = 1.0 / max(1, len(geoms))
        stage = {"txt": "préparation", "step": 0}

        def relay(line: str, _k=k, _base=base, _span=span, _stage=stage):
            """Transforme la sortie du moteur en avancement lisible.

            Sans cela, la barre restait à 0 % pendant toute une optimisation de géométrie — plusieurs minutes — et
            le journal ne montrait que la bannière de geomeTRIC. On repère les étapes d'optimisation et le début
            des écrans pour dire où on en est.
            """
            log(line)
            s_line = line.strip()
            if s_line.startswith("Step "):
                try:
                    _stage["step"] = int(s_line.split()[1])
                except (IndexError, ValueError):
                    pass
                _stage["txt"] = "optimisation, étape %d" % _stage["step"]
            elif "shielding" in s_line.lower() or "GIAO" in s_line:
                _stage["txt"] = "écrans magnétiques (GIAO)"
            elif "cycle=" in s_line and "E=" in s_line:
                _stage["txt"] = "champ auto-cohérent"
            else:
                return
            frac = min(0.95, 0.1 + 0.8 * min(1.0, _stage["step"] / 25.0))
            progress(_base + _span * frac, "conformère %d/%d : %s" % (_k + 1, len(geoms), _stage["txt"]))

        progress(base, _tr("conformère %d/%d : démarrage…") % (k + 1, len(geoms)))
        task = "nmr_opt" if s.optimize else "nmr"
        r = _run(workdir / f"conf_{k:02d}", els, g.tolist(), s, task, relay, cancel, holder)
        if not r.get("ok") and _looks_like_memory(r.get("error")):
            # « malloc(1600014016) failed in CVHFallocate_JKArray ». Deux reprises, de la moins coûteuse à la plus coûteuse en temps.
            #
            # 1. Grille d'intégration plus lâche. C'est le poste qui pèse : grille 1 au lieu de 2 fait tomber
            #    le pic de 2,67 à 1,77 Go sur le propan-1-ol en def2-TZVP, pour un écran identique au millième
            #    de ppm. C'est donc la première chose à essayer, et elle ne coûte presque rien.
            # 2. Moins de mémoire annoncée. PySCF découpe alors ses intégrales en blocs plus petits : le pic
            #    descend encore, mais les écrans GIAO passent de 27 à 90 s. En dernier recours seulement.
            #
            # Le nombre de fils n'entre pas en jeu : mesuré, passer de 2 à 1 fil ne change pas le pic (3,30 Go
            # dans les deux cas) et double le temps de calcul. L'ancienne reprise le divisait pour rien.
            import copy as _copy
            for lab, tweak in (("grille d'intégration plus lâche", {"grid": 1}),
                               ("mémoire annoncée réduite de moitié", {"grid": 1,
                                                                       "memory_gb": max(1, int(s.memory_gb) // 2)})):
                s2 = _copy.deepcopy(s)
                for key, val in tweak.items():
                    setattr(s2, key, val)
                log("allocation refusée : nouvelle tentative avec %s" % lab)
                progress(base + span * 0.1, "conformère %d/%d : reprise (%s)…" % (k + 1, len(geoms), lab))
                r = _run(workdir / f"conf_{k:02d}_retry{s2.grid}{s2.memory_gb}", els, g.tolist(), s2, task,
                         relay, cancel, holder)
                if r.get("ok") or not _looks_like_memory(r.get("error")):
                    break
        if not r.get("ok"):
            log(_tr("conformère %d : échec (%s)") % (k + 1, str(r.get("error"))[-200:]))
            continue
        if r.get("converged") is False:
            notes.append(_tr("conformère %d : optimisation non convergée") % (k + 1))
        runs.append({"E": r["energy"], "sigma": r["shieldings"], "geom": r.get("geometry"),
                     "gas_operators": r.get("nmr_gas_operators", False)})
    if not runs:
        return {"ok": False, "error": "aucun conformère n'a abouti (voir le journal)"}
    w = boltzmann([r["E"] for r in runs], s.temperature, s.boltzmann_cut)
    kept = [(r, x) for r, x in zip(runs, w) if x > 0]
    log(_tr("%d/%d conformère(s) retenu(s) (poids de Boltzmann ≥ %g %% à %g K) :")
        % (len(kept), len(runs), s.boltzmann_cut, s.temperature)
        + " " + ", ".join("%.1f %%" % (x * 100) for _r, x in kept))
    sigma = np.zeros(len(els))
    for r, x in kept:
        sigma += x * np.asarray(r["sigma"])

    # ---- CE QUI A SERVI AU CALCUL, ÉCRIT NOIR SUR BLANC.
    #
    # Le panneau n'affichait qu'une ligne : « 3 conformères calculés, 2 retenus ». On ne savait
    # pas lesquels, ni de combien ils différaient, ni laquelle des structures avait pesé le plus
    # — et on ne pouvait pas non plus les regarder, puisque aucune géométrie n'était écrite sur
    # le disque. Un résultat dont on ne peut pas inspecter les entrées ne se vérifie pas.
    conformeres = _detail_des_conformeres(els, runs, w, s.temperature)
    _ecrire_les_geometries(workdir, els, conformeres, log)

    ref, how = (None, "désactivée")
    if s.tms_reference:
        progress(0.9, "référence TMS…")
        ref, how = tms_reference(workdir, s, log, cancel, holder)
        if ref is None:
            notes.append(_tr("référence TMS indisponible (%s) : les valeurs affichées sont "
                             "des écrans σ, pas des δ") % how)
    classes = equivalence_classes(m) if s.average_equivalent else list(range(len(els)))
    if any(r["gas_operators"] for r, _x in kept):
        notes.append(_tr("écrans calculés avec les orbitales solvatées mais des opérateurs magnétiques en phase gaz "
                     "(la réponse du continuum au champ magnétique n'est pas implémentée dans PySCF)"))

    preds: List[Dict] = []
    group: Dict[int, List[int]] = {}
    for i, c in enumerate(classes):
        group.setdefault(c, []).append(i)
    done = set()
    for i, el in enumerate(els):
        if i in done or el not in ("C", "H"):
            continue
        same = [j for j in group[classes[i]] if els[j] == el]
        done.update(same)
        sig = float(np.mean([sigma[j] for j in same]))
        if ref:
            delta = ref[el] - sig
        else:
            delta = sig
        kind = polar_kind(m, i)
        corr = 0.0
        if s.polar_correction and kind and ref:
            corr = float(s.polar_shifts.get(kind, 0.0))
            delta += corr
        spread = float(np.std([sigma[j] for j in same])) if len(same) > 1 else 0.0
        preds.append({"nucleus": "1H" if el == "H" else "13C", "atom": i,
                      "hs": [j for j in same if el == "H"] if el == "H" else [],
                      "atoms": same, "shift": delta, "sigma": sig, "n": len(kept), "r": 0, "sd": spread,
                      "conf": "qm", "polar": kind or "", "polar_correction": corr})
    return {"ok": True, "preds": preds, "reference": ref, "reference_how": how, "weights": [x for _r, x in kept],
            "n_conf": len(runs), "n_kept": len(kept), "notes": notes,
            "level": pyscfrun.level_slug(s.level_index), "solvent": "%s / %s" % (s.pcm_model, _tr(s.solvent)),
            "temperature": s.temperature, "geometry": kept[0][0].get("geom"),
            "conformeres": conformeres,
            "boltzmann_cut": s.boltzmann_cut,
            # SANS CETTE LIGNE, L'ONGLET FILES EST VIDE. Il se remplit depuis `res["dir"]`, que ce
            # résultat ne portait pas : le dossier existait, les fichiers aussi, et le panneau
            # cherchait dans une chaîne vide.
            "dir": str(workdir)}
