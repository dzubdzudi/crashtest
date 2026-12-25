"""Orchestration d'une campagne QtaiM/MM : docking, puis topologie de la densité sur le site réduit.

Enchaînement, pour chaque conformère de chaque molécule :

  docking → poses → élagage des poses trop proches → agrégat (ligand + région QM figée + hydrogènes de
  rebouchage) → point simple → points critiques → descripteurs → ligne du tableau.

Deux décisions de méthode portent tout le reste.

**La région QM est figée.** Mêmes règles de sélection pour tous les ligands : même rayon, même traitement
des chaînes latérales, mêmes composants forcés. Une région ajustée ligand par ligand donnerait de
meilleurs nombres pris un par un, et des colonnes incomparables entre elles — or comparer est tout
l'objet d'un criblage.

**Seuls comptent les points critiques qui franchissent la frontière.** Un point critique entre deux atomes
du ligand décrit une liaison interne, qui existe aussi bien en solution ; il n'apprend rien sur l'affinité.
Ce qu'on cherche, ce sont les points critiques dont les deux bassins voisins sont l'un dans le ligand,
l'autre dans la protéine : ceux-là, et eux seuls, sont des interactions ligand–site.
"""
import csv
import json
import math
import os
import pickle
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from lilian.dock import qtaimmm as Q
from lilian.qm import orbitals, qtaim

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


BOHR = 0.52917721092


def pose_atoms(sdf_path, index: int = 0):
    """Tous les atomes d'une pose, HYDROGÈNES COMPRIS : (symboles, coordonnées).

    La fonction de lecture des poses du docking classique écarte les hydrogènes, parce qu'elle ne sert
    qu'à repérer la poche. Ici ils sont le cœur du sujet : une liaison hydrogène est un contact entre un H
    et un accepteur, et une densité calculée sur un ligand amputé de ses H décrirait une autre molécule.
    L'ordre est celui du fichier, et c'est l'appelant qui vérifie qu'il correspond au ligand de départ.
    """
    from rdkit import Chem
    mols = [m for m in Chem.SDMolSupplier(str(sdf_path), removeHs=False, sanitize=False) if m is not None]
    if not mols or index >= len(mols):
        return None, None
    mol = mols[index]
    els = [a.GetSymbol() for a in mol.GetAtoms()]
    return els, np.asarray(mol.GetConformer().GetPositions(), float)


def gui_available() -> bool:
    """Y a-t-il une application Qt pour dessiner ?

    Un `try/except` ne suffit pas ici : sans QGuiApplication, le premier accès aux polices appelle
    `qFatal` et termine le PROCESSUS, emportant la campagne et ses résultats. Le cas se présente dès
    qu'on exécute une campagne hors de l'interface — en ligne de commande, ou dans un test.
    """
    try:
        from PySide6.QtGui import QGuiApplication
        return QGuiApplication.instance() is not None
    except Exception:
        return False


# ----------------------------------------------------------------------------- agrégat
def build_cluster(lig_els: Sequence[str], lig_xyz: np.ndarray, rec_atoms: Sequence[dict],
                  info: Dict) -> Dict:
    """Ligand + atomes de la région QM + hydrogènes de rebouchage, dans un seul jeu de coordonnées.

    Renvoie aussi `is_ligand`, le masque qui dira plus tard quels points critiques franchissent la
    frontière. Sans ce masque on ne saurait pas distinguer une liaison interne du ligand d'un contact
    avec le site, et le tableau compterait les deux ensemble.
    """
    els = list(lig_els)
    pos = np.asarray(lig_xyz, float).reshape(-1, 3)
    if len(pos) != len(els):
        # Une pose dont le nombre d'atomes ne correspond pas au ligand associerait chaque élément à la
        # position d'un autre : l'agrégat serait chimiquement faux, et toutes les grandeurs qui en
        # sortent aussi — sans que rien ne le signale. On refuse plutôt que de produire des nombres.
        raise ValueError("la pose a %d atomes, le ligand %d : coordonnées et éléments ne correspondent pas"
                         % (len(pos), len(els)))
    xyz = [pos]
    is_lig = [True] * len(els)
    # Les hydrogènes suivent leurs atomes lourds : sans cela la sphère coupe des méthyles en deux,
    # et le rebouchage repose un hydrogène là où se trouvait celui qu'on venait d'exclure.
    idx = Q.normaliser_hydrogenes(rec_atoms, info["indices"])
    for i in idx:
        a = rec_atoms[i]
        els.append(a["el"])
        xyz.append(np.array([[a["x"], a["y"], a["z"]]], float))
        is_lig.append(False)
    caps = Q.cap_cut_bonds(rec_atoms, idx)
    for c in caps:
        els.append("H")
        xyz.append(np.array([[c["x"], c["y"], c["z"]]], float))
        is_lig.append(False)
    return {"els": els, "xyz": np.vstack(xyz), "is_ligand": np.asarray(is_lig, bool),
            "n_lig": len(lig_els), "n_rec": len(idx), "n_cap": len(caps),
            "labels": _labels(lig_els, rec_atoms, idx, len(caps))}


def _labels(lig_els, rec_atoms, idx, n_cap) -> List[str]:
    out = ["%s%d (ligand)" % (e, k + 1) for k, e in enumerate(lig_els)]
    for i in idx:
        a = rec_atoms[i]
        out.append("%s %s%s:%s" % (a.get("name", a["el"]).strip(), a.get("resn", ""),
                                   a.get("resi", ""), a.get("chain", "")))
    out += ["H de rebouchage"] * n_cap
    return out


def cluster_xyz(cl: Dict, title: str = "agrégat QtaiM/MM") -> str:
    lines = ["%d" % len(cl["els"]), title]
    for e, p in zip(cl["els"], cl["xyz"]):
        lines.append("%-3s %14.8f %14.8f %14.8f" % (e, p[0], p[1], p[2]))
    return "\n".join(lines) + "\n"


def _run_figure_process(payload: Path):
    """Lance le processus des figures et renvoie (code de sortie, compte rendu ou None).

    L'exécutable relancé est celui du logiciel lui-même quand l'installation est figée — dans ce cas il
    n'y a pas d'interpréteur Python séparé à appeler — et l'interpréteur courant sinon. Le délai borne
    le pire cas sans gêner une grosse pose.
    """
    if getattr(sys, "frozen", False):
        cmd = [sys.executable, "--figures", str(payload)]
    else:
        cmd = [sys.executable, "-m", "lilian", "--figures", str(payload)]
    env = dict(os.environ)
    # Sous Windows, surtout pas « offscreen » : ce greffon Qt n'y voit aucune police du système et
    # écrit chaque lettre en carré vide. On laissait ici la variable au fils, qui ne pouvait donc rien
    # y faire. Peindre dans une image n'ouvre aucune fenêtre, la plateforme native convient.
    if sys.platform == "win32":
        env.pop("QT_QPA_PLATFORM", None)
    else:
        env.setdefault("QT_QPA_PLATFORM", "offscreen")
    env.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")   # plusieurs exécutions OpenMP dans un même processus
    try:
        r = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=3600, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        code = r.returncode
    except subprocess.TimeoutExpired:
        return -1, None
    except Exception:
        return -2, None
    # Le compte rendu est réécrit par le fils après CHAQUE figure : même tombé, il a laissé la liste
    # de ce qu'il avait déjà produit. On le lit donc quel que soit le code de sortie.
    out = Path(str(payload) + ".out")
    if not out.exists():
        return code, None
    try:
        return code, json.loads(out.read_text(encoding="utf-8"))
    except Exception:
        return code, None


def _resolve_threads(n: int) -> int:
    """Nombre de cœurs à employer. 0 = automatique : tous sauf un, pour que la machine reste utilisable.

    Un point simple et une recherche de points critiques sont les deux parties lourdes, et toutes deux
    savent se répartir. Laisser le choix est nécessaire : sur un portable, prendre tous les cœurs rend
    l'ordinateur inutilisable pendant une heure, et sur une machine de calcul partagée c'est impoli.
    """
    import os
    dispo = os.cpu_count() or 1
    if not n or int(n) <= 0:
        return max(1, dispo - 1)
    return max(1, min(int(n), dispo))


def cluster_pdb(cl: Dict, title: str = "agregat QtaiM/MM") -> str:
    """L'agrégat quantique au format PDB : ligand, résidus retenus et hydrogènes de rebouchage.

    Le .xyz ne porte ni résidu ni chaîne : ouvert dans un visualiseur, l'agrégat est un nuage d'atomes
    sans nom, où l'on ne sait plus quel acide aminé est lequel. Le PDB garde ces étiquettes, donc le
    complexe exact qui a été calculé peut être rouvert, mesuré et montré tel quel. Les hydrogènes de
    rebouchage sont rassemblés dans un résidu CAP à part : ils n'existent pas dans la protéine, ils
    ferment les liaisons coupées à la frontière, et les confondre avec de vrais atomes tromperait.
    """
    lignes = ["REMARK   1 %s" % _ascii(title),
              "REMARK   2 %d atomes : %d du ligand, %d du recepteur, %d H de rebouchage"
              % (len(cl["els"]), cl["n_lig"], cl["n_rec"], cl["n_cap"])]
    labels = cl.get("labels") or [""] * len(cl["els"])
    for i, (e, p) in enumerate(zip(cl["els"], cl["xyz"])):
        lab = labels[i] if i < len(labels) else ""
        if i < cl["n_lig"]:
            nom, resn, chaine, resi = "%s%d" % (e.upper(), i + 1), "LIG", "L", 1
        elif i >= len(cl["els"]) - cl["n_cap"]:
            nom, resn, chaine, resi = "H%d" % (i + 1), "CAP", "C", 1
        else:
            # « CA SER102:A » : le nom d'atome, puis le résidu, son numéro et sa chaîne.
            morceaux = lab.split()
            nom = (morceaux[0] if morceaux else e).upper()[:4]
            reste = morceaux[1] if len(morceaux) > 1 else ""
            resn = _ascii(reste[:3]).upper() or "UNK"
            chaine = (reste.split(":")[-1] or "A")[:1] if ":" in reste else "A"
            num = "".join(c for c in reste.split(":")[0][3:] if c.isdigit())
            resi = int(num) if num else 1
        lignes.append("%-6s%5d %-4s %3s %1s%4d    %8.3f%8.3f%8.3f%6.2f%6.2f          %2s"
                      % ("HETATM" if resn in ("LIG", "CAP") else "ATOM", i + 1, nom, resn,
                         chaine, resi, p[0], p[1], p[2], 1.00, 0.00, e.upper()[:2]))
    lignes.append("END")
    return "\n".join(lignes) + "\n"


def cluster_charge(cl: Dict, rec_atoms: Sequence[dict], info: Dict, lig_charge: int = 0) -> int:
    """Charge de l'agrégat : celle du ligand plus celle des résidus ionisés retenus.

    Une charge fausse fausse tout : un carboxylate compté neutre change la densité de son oxygène et donc
    la force apparente de toutes ses interactions. On somme les charges formelles des résidus dont un
    atome au moins est dans la région, sans les compter deux fois.
    """
    charged = {"ASP": -1, "GLU": -1, "LYS": 1, "ARG": 1, "HIP": 1,
               "ZN": 2, "MG": 2, "CA": 2, "MN": 2, "FE": 3, "NA": 1, "K": 1, "CL": -1}
    seen, total = set(), int(lig_charge)
    for i in info["indices"]:
        a = rec_atoms[i]
        key = (a.get("resn", ""), a.get("chain", ""), a.get("resi", ""))
        if key in seen:
            continue
        seen.add(key)
        total += charged.get((a.get("resn", "") or "").strip().upper(), 0)
    return total


# ----------------------------------------------------------------------------- topologie
def interface_cps(cps: Sequence, cl: Dict, max_dist: float = 0.6) -> List[Dict]:
    """Garde les points critiques de liaison qui franchissent la frontière ligand/site.

    La paire d'atomes d'un point de liaison est déjà connue de la recherche topologique (`cp.atoms`) :
    on s'en sert, et on ne retombe sur les deux atomes les plus proches que pour un point critique trouvé
    au balayage, qui n'est rattaché à aucune graine. On exige ensuite qu'un seul des deux atomes soit dans
    le ligand — c'est la définition même d'une interaction ligand–site.

    `max_dist` écarte un point critique qui n'est proche d'aucune paire plausible : il s'en trouve dans
    les cages et les grands cycles, où il ne décrit aucun contact à deux corps.
    """
    out = []
    P = cl["xyz"]
    lig = cl["is_ligand"]
    for k, cp in enumerate(cps):
        if cp.kind != "bcp":
            continue
        pos = np.asarray(cp.pos, float)
        d = np.linalg.norm(P - pos, axis=1)
        pair = [a for a in (cp.atoms or []) if 0 <= a < len(P)]
        if len(pair) == 2:
            i, j = int(pair[0]), int(pair[1])
        else:
            order = np.argsort(d)
            i, j = int(order[0]), int(order[1])
        if lig[i] == lig[j]:
            continue                                  # interne au ligand, ou interne au site
        # Le point de liaison est à peu près sur le segment : s'il en est loin, ce n'est pas ce contact.
        seg = float(np.linalg.norm(P[i] - P[j]))
        if abs(d[i] + d[j] - seg) > max_dist:
            continue
        a, b = (i, j) if lig[i] else (j, i)
        rec = qtaim.descriptors(cp)
        rec.update({"i_lig": a, "i_rec": b, "d_lig": float(d[a]), "d_rec": float(d[b]),
                    "pair": "%s \u22ef %s" % (cl["labels"][a], cl["labels"][b]),
                    "distance": seg, "cp": k})
        out.append(rec)
    out.sort(key=lambda r: -r["rho"])
    return out


def topology_counts(res: Dict) -> Dict[str, int]:
    """Comptes par type et vérification de Poincaré–Hopf, repris du résultat de la recherche.

    n − b + r − c = 1 pour une molécule isolée. L'écart n'est pas une erreur de l'utilisateur : il dit que
    la recherche a manqué des points critiques, et c'est l'avertissement honnête à porter dans le tableau
    plutôt que de laisser croire que le compte est complet.
    """
    c = res.get("counts", {})
    return {"n_ncp": int(c.get("ncp", 0)), "n_bcp": int(c.get("bcp", 0)),
            "n_rcp": int(c.get("rcp", 0)), "n_ccp": int(c.get("ccp", 0)),
            "poincare": int(res.get("poincare", 0)), "poincare_ok": bool(res.get("poincare_ok", False))}


def residue_list(cps_iface: Sequence[Dict], rec_atoms: Sequence[dict], cl: Dict) -> str:
    """Résidus portant au moins un point critique d'interface, sans doublon, dans l'ordre de ρ.

    C'est la colonne qu'on lit en premier dans le tableau : elle dit *où* le ligand se tient, là où les
    sommes de ρ ne disent que *combien*. Deux ligands de score identique qui touchent des résidus
    différents n'ont pas la même histoire.
    """
    seen, out = set(), []
    for c in cps_iface:
        lab = cl["labels"][c["i_rec"]]
        res = lab.split(" ", 1)[-1] if " " in lab else lab
        res = res.split(":")[0].strip()
        if res and res not in seen:
            seen.add(res)
            out.append(res)
    return ", ".join(out)


def summarize(cps_iface: Sequence[Dict], counts: Dict) -> Dict:
    """Agrège les points critiques d'interface en une ligne de tableau.

    Les sommes et les moyennes portent sur les SEULS points critiques d'interface : y mêler les liaisons
    internes du ligand gonflerait les colonnes proportionnellement à la taille de la molécule, et le
    tableau classerait les ligands par nombre d'atomes.
    """
    row = dict(counts)
    row["n_bcp_inter"] = len(cps_iface)
    if not cps_iface:
        row.update({"rho_moy": 0.0, "rho_max": 0.0, "lap_sum": 0.0, "e_espinosa": 0.0,
                    "n_hbond": 0, "n_covalent": 0, "top_pair": "", "residus": ""})
        return row
    rho = np.array([c["rho"] for c in cps_iface], float)
    row["rho_moy"] = float(rho.mean())
    row["rho_max"] = float(rho.max())
    row["lap_sum"] = float(sum(c["laplacien"] for c in cps_iface))
    row["g_sum"] = float(sum(c["G"] for c in cps_iface))
    row["v_sum"] = float(sum(c["V"] for c in cps_iface))
    row["h_sum"] = float(sum(c["H"] for c in cps_iface))
    row["e_espinosa"] = float(sum(c["E_espinosa_kcal"] for c in cps_iface))
    row["n_hbond"] = int(sum(1 for c in cps_iface if c["allure_liaison_H"]))
    row["n_covalent"] = int(sum(1 for c in cps_iface if c["-G/V"] < 0.5))
    row["top_pair"] = cps_iface[0]["pair"]
    return row


# ----------------------------------------------------------------------------- campagne
class Campaign:
    """Déroule la campagne. `dock` et `single_point` sont injectés : les tests les remplacent."""

    def __init__(self, settings: Q.Settings, rec_atoms: Sequence[dict], molecules: Sequence[Dict],
                 dock: Callable, single_point: Callable,
                 log: Callable[[str], None] = lambda s: None,
                 progress: Callable[[float, str, float], None] = lambda f, s, eta: None,
                 cancel: Callable[[], bool] = lambda: False, figures=True,
                 basis: str = "6-31G*", phase: str = "qtaim"):
        # `figures` accepte un booléen — toutes ou aucune — ou la liste des figures voulues.
        # `want_figures = None` veut dire « toutes », et une liste vide « aucune ».
        self.want_figures = set(figures) if isinstance(figures, (list, tuple, set)) else None
        self.figures = bool(figures)
        # phase « dock » : on s'arrête après les poses et leur tableau. L'analyse topologique coûte mille
        # fois plus cher ; l'enchaîner d'office engagerait des heures sur un docking que personne n'a vu.
        self.phase = phase
        self.basis = basis
        self.s = settings
        self.rec = list(rec_atoms)
        self.mols = list(molecules)
        self.dock = dock
        self._recepteur_protone = False
        self.single_point = single_point
        self.log = log
        self.progress = progress
        self.cancel = cancel
        self.rows: List[Dict] = []
        # Résidus imposés à TOUTES les poses (région comparative). Vide en région adaptative.
        self.forced_keys: List[str] = []
        self.threads = _resolve_threads(getattr(self.s, "n_threads", 0))
        self.failed_figures: List[tuple] = []
        self._last_molden = ""
        self.dropped: List[str] = []
        self.failures: List[str] = []
        self.details: Dict[str, List[Dict]] = {}
        self.t0 = time.time()

    def _tick(self, done: float, total: int, text: str):
        """Avancement et temps restant, estimés sur le rythme observé et non sur une durée annoncée.

        Une pose peut prendre dix fois le temps d'une autre selon la taille de la région : seule la
        moyenne courante dit quelque chose d'utile.
        """
        frac = done / max(1, total)
        eta = (time.time() - self.t0) / done * (total - done) if done else 0.0
        self.progress(frac, text, eta)

    def run(self, out_dir: Path) -> Path:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        total = sum(len(m["confs"]) for m in self.mols)
        done = 0
        if self.phase != "dock" and getattr(self.s, "qm_mode", "adaptative") == "comparative":
            self.forced_keys = self.common_region(self.mols)
            self.log("région QM comparative : %d résidus imposés à toutes les poses (%s)"
                     % (len(self.forced_keys),
                        ", ".join(k.split("|")[0] + k.split("|")[2] for k in self.forced_keys[:12])
                        + ("…" if len(self.forced_keys) > 12 else "")))
        for m in self.mols:
            if self.cancel():
                break
            folder = out_dir / _slug(m["name"])
            folder.mkdir(parents=True, exist_ok=True)
            # L'avancement doit bouger PENDANT la molécule. Il ne progressait qu'entre deux molécules :
            # avec la molécule dessinée, c'est-à-dire une seule, la barre restait à zéro du début à la
            # fin, et rien ne distinguait un docking qui travaille d'un docking figé.
            n_here = max(1, len(m["confs"]))
            self._one_molecule(m, folder,
                               lambda t, sub=0.0, d=done, n=n_here: self._tick(d + sub * n, total, t))
            done += len(m["confs"])
            self._tick(done, total, m["name"])
        if self.phase != "dock" and self.figures and self.rows:
            try:
                self._radar(out_dir)
            except Exception as e:
                self.log("radar non produit : %s" % e)
        csv_path = self.write_csv(out_dir / ("poses_dock.csv" if self.phase == "dock"
                                              else "resultats.csv"))
        (out_dir / "poses_ecartees.txt").write_text(
            "\n".join(self.dropped) or "aucune pose écartée", encoding="utf-8")
        (out_dir / "reglages.json").write_text(
            json.dumps(_settings_json(self.s), ensure_ascii=False, indent=2), encoding="utf-8")
        return csv_path

    def common_region(self, molecules) -> List[str]:
        """Union des résidus proches de TOUTES les poses, pour la région QM comparative.

        En mode adaptatif, chaque pose a la région que son rayon lui donne : au plus juste, au moins
        cher, mais deux ligands peuvent se retrouver entourés d'acides aminés différents — et leurs
        énergies d'interaction ne portent alors plus sur le même objet. En mode comparatif, on relève
        d'abord ce que CHAQUE pose attrape, puis on impose l'union à toutes. La comparaison devient
        franche ; le calcul grossit d'autant.
        """
        keys = set()
        for m in molecules:
            for p in (m.get("poses") or []):
                xyz = np.asarray(p.get("xyz"), float)
                if not len(xyz):
                    continue
                info = Q.qm_region(self.rec, xyz, self.s.qm_radius, self.s.whole_sidechains)
                for r in info.get("residues", []):
                    keys.add(r if isinstance(r, str) else "%s|%s|%s" % tuple(r))
        return sorted(keys)

    def _one_molecule(self, m: Dict, folder: Path, tick: Callable[..., None]):
        els = [a.el for a in m["mol"].atoms]
        heavy = [e for e in els]
        poses: List[Dict] = []
        for k, xyz in enumerate(m["confs"]):
            if self.cancel():
                return
            tick("%s — conformère %d : docking" % (m["name"], k + 1), k / max(1, len(m["confs"])))
            (folder / ("conformere_%02d.xyz" % (k + 1))).write_text(
                _xyz(els, xyz, "%s conformère %d" % (m["name"], k + 1)), encoding="utf-8")
            try:
                got = self.dock(m, k, xyz, folder)
            except Exception as e:
                self.failures.append(_tr("%s conformère %d : %s") % (m["name"], k + 1, e))
                self.log("DOCKING IMPOSSIBLE — %s conformère %d : %s" % (m["name"], k + 1, e))
                continue
            for p in got:
                p.setdefault("conformer", k + 1)
            poses.extend(got)
            self._adopter_recepteur_protone(folder)
        if not poses:
            # Distinguer « le docking n'a rien produit » de « l'élagage a tout écarté ». Le second
            # accuse un filtre qui n'a jamais rien eu à filtrer, et l'on cherche la panne au mauvais
            # endroit — alors que la vraie cause est dans le journal du moteur, juste au-dessus.
            self.log("%s : le docking n'a produit AUCUNE pose — l'élagage n'y est pour rien."
                     % m["name"])
            return
        kept, journal = Q.drop_duplicates(poses, heavy, self.s.dedup_rmsd)
        self.dropped.extend("%s : %s" % (m["name"], j) for j in journal)
        self.log(_tr("%s : %d pose(s) gardée(s) sur %d")
                 % (m["name"], len(kept), len(poses)))
        rows = []
        for n, p in enumerate(kept):
            if self.cancel():
                break
            if self.phase == "dock":
                # Premier temps : on enregistre la pose et son score, sans toucher au quantique.
                (folder / ("pose_%02d.xyz" % (n + 1))).write_text(
                    _xyz(p.get("els") or els, p["xyz"], "%s pose %d" % (m["name"], n + 1)),
                    encoding="utf-8")
                score = float(p.get("score", float("nan")))
                rows.append({"molecule": m["name"], "smiles": m.get("smiles", ""),
                             "conformere": p.get("conformer", 1), "pose": n + 1,
                             "score_dock": score,
                             "affinite": (-score if score == score else float("nan")),
                             "boltzmann": float(p.get("boltzmann", float("nan")))})
                continue
            # L'AVANCEMENT DOIT BOUGER DANS UNE POSE, et pas seulement d'une pose à l'autre. Avec une
            # seule molécule, un seul conformère et une seule pose — le cas le plus courant quand on
            # essaie quelque chose — toutes ces fractions valaient zéro : la barre restait à 0 %
            # pendant plusieurs minutes, puis tout disparaissait d'un coup. On passe donc à l'étape
            # suivante une fraction qui avance À L'INTÉRIEUR de la pose.
            base = n / max(1, len(kept))
            part = 1.0 / max(1, len(kept))
            tick("%s — pose %d/%d : région QM et densité" % (m["name"], n + 1, len(kept)),
                 base + 0.05 * part)
            row = self._one_pose(m, p, p.get("els") or els, folder, n,
                                 etape=lambda f, txt, b=base, q=part:
                                 tick("%s — pose %d/%d : %s" % (m["name"], n + 1, len(kept), txt),
                                      b + q * min(0.98, f)))
            if row:
                rows.append(row)
        self.details[m["name"]] = rows
        self.rows.extend(rows)

    def _adopter_recepteur_protone(self, folder: Path):
        """Remplace le récepteur brut par celui que le docking a protoné.

        POURQUOI CELA COMPTE. Une structure cristallographique ne porte presque jamais d'hydrogènes :
        les rayons X ne les voient pas. La région QM taillée dans ce fichier n'en contenait donc aucun,
        hormis ceux ajoutés pour refermer les liaisons coupées — et une analyse QTAIM privée des
        hydrogènes du site ne décrit pas grand-chose, puisque ce sont eux qui portent les liaisons
        hydrogène, c'est-à-dire l'essentiel de ce qu'on vient mesurer.

        Le docking, lui, protone déjà la cible avec PDBFixer au pH demandé, et laisse le résultat dans
        son dossier de travail. Il n'y a donc rien à calculer de plus : il suffit de découper la région
        quantique dans CE fichier-là plutôt que dans le fichier d'origine. Fait une seule fois, au
        premier docking réussi — la cible ne change pas d'une molécule à l'autre.
        """
        if getattr(self, "_recepteur_protone", False):
            return
        try:
            cands = sorted(Path(folder).rglob("receptor_fixed.pdb"))
            if not cands:
                return
            from lilian.dock import pdbio
            atomes = pdbio.parse_pdb(cands[0].read_text(encoding="utf-8", errors="replace"))
        except Exception as e:
            self.log("récepteur protoné illisible (%s) : on garde le fichier d'origine." % e)
            self._recepteur_protone = True
            return
        if not atomes:
            return
        # Le récepteur s'appelle `rec`, pas `receptor` : écrit de mémoire, cela plantait la campagne
        # au premier docking réussi. Les attributs ne se devinent pas.
        avant = sum(1 for a in self.rec if str(a.get("el", "")).upper() == "H")
        apres = sum(1 for a in atomes if str(a.get("el", "")).upper() == "H")
        self.rec = atomes
        self._recepteur_protone = True
        self.log("région QM découpée dans le récepteur PROTONÉ (%d hydrogènes contre %d dans le "
                 "fichier d'origine). Sans eux, les liaisons hydrogène du site n'existent pas pour "
                 "l'analyse topologique." % (apres, avant))

    def _one_pose(self, m: Dict, pose: Dict, els: Sequence[str], folder: Path, n: int,
                  etape: Optional[Callable[[float, str], None]] = None) -> Optional[Dict]:
        xyz = np.asarray(pose["xyz"], float)
        info = Q.qm_region(self.rec, xyz, self.s.qm_radius, self.s.whole_sidechains,
                           list(self.s.qm_components) + list(self.forced_keys))
        cl = build_cluster(els, xyz, self.rec, info)
        charge = cluster_charge(cl, self.rec, info, pose.get("charge", 0))
        sub = folder / ("pose_%02d" % (n + 1))
        sub.mkdir(parents=True, exist_ok=True)
        (sub / "agregat.xyz").write_text(cluster_xyz(cl), encoding="utf-8")
        (sub / "complexe_qm.pdb").write_text(cluster_pdb(cl), encoding="utf-8")
        avance = etape or (lambda _f, _t: None)
        avance(0.10, "point simple quantique (%d atomes)" % len(cl["els"]))
        # CHRONOMÉTRÉ, étape par étape. « Cinq minutes pour du CO2 » ne se discute pas tant qu'on ne
        # sait pas où elles passent : l'agrégat quantique n'est pas le ligand, il contient aussi les
        # acides aminés retenus et leurs hydrogènes de rebouchage, et la recherche des points critiques
        # balaie une grille, ce qui ne dépend pas de la taille du ligand non plus.
        t_dep = time.time()
        try:
            md_text = self.single_point(cl, charge, sub)
        except Exception as e:
            self.log("point simple échoué (%s pose %d) : %s" % (m["name"], n + 1, e))
            return None
        if not md_text:
            return None
        self._last_molden = md_text
        md = orbitals.parse_molden(md_text)
        if md is None:
            self.log("fichier d'orbitales illisible (%s pose %d)" % (m["name"], n + 1))
            return None
        t_qm = time.time() - t_dep
        avance(0.45, "recherche des points critiques")
        bonds = qtaim.bonds_from_geometry(md, cl["els"])
        res = qtaim.find(md, bonds, (), log=self.log)
        t_top = time.time() - t_dep - t_qm
        self.log("%s pose %d : %d atomes en QM (%d du ligand, %d du récepteur, %d de rebouchage) — "
                 "point simple %.1f s, topologie %.1f s"
                 % (m["name"], n + 1, len(cl["els"]), cl["n_lig"], cl["n_rec"], cl["n_cap"],
                    t_qm, t_top))
        iface = interface_cps(res["cps"], cl)
        row = summarize(iface, topology_counts(res))
        score = float(pose.get("score", float("nan")))
        row.update({"molecule": m["name"], "smiles": m.get("smiles", ""),
                    "conformere": pose.get("conformer", 1), "pose": n + 1,
                    "score_dock": score,
                    # L'affinité est le score changé de signe : sur un graphe en radar, le haut doit
                    # vouloir dire « mieux », sinon la figure se lit à l'envers de toutes les autres.
                    "affinite": (-score if score == score else float("nan")),
                    "boltzmann": float(pose.get("boltzmann", float("nan"))),
                    "residus": residue_list(iface, self.rec, cl),
                    "n_qm": len(cl["els"]), "n_cap": cl["n_cap"],
                    "folder": str(sub), "contacts": iface, "cluster": cl})
        _write_contacts(sub / "contacts.csv", iface)
        if self.figures:
            avance(0.70, "figures")
            row["figures"] = self._figures(sub, md, cl, res["cps"], iface, avance=avance)
        return row

    def _figures(self, sub: Path, md, cl: Dict, cps: Sequence, iface: Sequence[Dict],
                 avance: Optional[Callable[[float, str], None]] = None) -> Dict[str, str]:
        """Les figures d'une pose, produites DANS UN PROCESSUS À PART.

        Une erreur sur l'une ne doit pas faire perdre les autres ni la ligne du tableau — c'était déjà
        le cas. Ce qui ne l'était pas : un arrêt brutal du processus, sans exception et sans trace, qui
        emportait le logiciel entier et avec lui une campagne de plusieurs heures. Les figures sont
        l'étape qui alloue le plus et qui touche le plus de code natif — grilles de plusieurs millions
        de points, images de 5 000 pixels de côté, densités atomiques calculées par PySCF, dont le
        noyau est en C. Les sortir du processus principal transforme le pire des cas en « cette pose
        n'a pas de figures », et la campagne continue.
        """
        if not gui_available():
            return {}
        from lilian.dock.figs_worker import GROUPES
        from lilian.md.run import exit_reason
        base = {"molden": self._last_molden,
                "cluster": {"els": list(cl["els"]), "xyz": np.asarray(cl["xyz"], float).tolist(),
                            "is_ligand": np.asarray(cl["is_ligand"], bool).tolist(),
                            "n_lig": int(cl["n_lig"]), "n_rec": int(cl["n_rec"]),
                            "n_cap": int(cl["n_cap"]), "labels": list(cl.get("labels") or [])},
                "cps": list(cps), "iface": list(iface), "dir": str(sub),
                "scale": max(1.0, float(getattr(self.s, "fig_dpi", 600)) / 96.0),
                "basis": self.basis,
                "opts": dict(getattr(self.s, "graph_options", None) or {}),
                # LES RÉGLAGES DE CHAQUE FIGURE voyagent avec le travail : sans eux, une campagne
                # relancée depuis un code de reproductibilité redessinait ses figures avec les
                # valeurs d'origine, c'est-à-dire pas les figures qu'on avait réglées.
                "fig_opts": {k: dict(v) for k, v in
                             (getattr(self.s, "fig_opts", None) or {}).items()},
                "plane": getattr(self.s, "graph_plane", None)}
        voulues = None if self.want_figures is None else set(self.want_figures)
        faites, perdus = {}, []
        pas = 0.30 / max(1, len(GROUPES))
        for ng, (nom_groupe, noms) in enumerate(GROUPES):
            if avance:
                avance(0.70 + ng * pas, "figures — %s" % nom_groupe)
            want = [n for n in noms if voulues is None or n in voulues]
            if not want:
                continue
            payload = sub / ("figures_job_%s.pkl" % nom_groupe)
            job = dict(base)
            job["want"] = want
            # La langue part AVEC le travail : le sous-processus qui dessine n'a aucun autre moyen
            # de la connaître, et les titres sont peints sur les images.
            try:
                from lilian import i18n
                job["lang"] = i18n.lang()
            except Exception:
                job["lang"] = "fr"
            try:
                with open(payload, "wb") as f:
                    pickle.dump(job, f, protocol=4)
            except Exception as e:
                self.failed_figures.append((nom_groupe, "préparation impossible : %s" % e))
                continue
            code, sortie = _run_figure_process(payload)
            if sortie is not None:
                for nom, err in sortie.get("echecs", []):
                    self.failed_figures.append((nom, err))
                    self.log("figure « %s » non produite : %s" % (nom, str(err)[:160]))
                faites.update({k: v for k, v in (sortie.get("figures") or {}).items() if v})
            if code != 0:
                # Le groupe est tombé au niveau du système. Les autres groupes tournent quand même :
                # c'est tout l'intérêt de les avoir séparés.
                reste = [n for n in want if n not in faites]
                perdus.extend(reste)
                raison = exit_reason(code) or ""
                self.failed_figures.append(
                    (nom_groupe, "processus arrêté (code %s) ; figures perdues : %s"
                     % (code, ", ".join(reste) or "aucune")))
                self.log("le groupe « %s » s'est arrêté (code %s)%s ; %s. Les autres figures sont "
                         "quand même produites."
                         % (nom_groupe, code, raison,
                            ("figures perdues : " + ", ".join(reste)) if reste else
                            "aucune figure perdue"))
        if perdus:
            self.log("figures manquantes pour cette pose : %s" % ", ".join(perdus))
        return faites

    def _radar(self, out_dir: Path) -> str:
        """Un radar par campagne, bâti sur la MEILLEURE pose de chaque molécule.

        Comparer les molécules sur leur meilleure pose et non sur la moyenne de leurs poses : une pose
        médiocre parmi dix n'enlève rien à ce que la molécule sait faire, alors qu'une moyenne la
        pénaliserait pour l'avoir exploré.
        """
        if not gui_available():
            return ""
        if self.want_figures is not None and "radar" not in self.want_figures:
            return ""
        from lilian.dock import qtaimmm_figs as G
        best: Dict[str, Dict] = {}
        for r in self.rows:
            k = r.get("molecule", "?")
            cur = best.get(k)
            if cur is None or _num(r.get("score_dock")) < _num(cur.get("score_dock")):
                best[k] = r
        if len(best) < 2:
            # Un radar sert à COMPARER : avec une seule molécule, chaque axe est à la fois son minimum et
            # son maximum, le polygone est arbitraire et la figure ne dit rien.
            return ""
        keys = [c for c in ("affinite", "rho_moy", "e_espinosa", "n_bcp_inter", "n_hbond")
                if c in (self.s.columns or Q.DEFAULT_COLUMNS)]
        return G.radar(list(best.values()), keys, str(out_dir / "radar.png"), labels=Q.COLUMN_LABEL)

    def write_csv(self, path: Path) -> Path:
        cols = [c for c in self.s.columns] or Q.DEFAULT_COLUMNS
        head = ["molecule", "conformere", "pose"] + [c for c in cols
                                                     if c not in ("molecule", "conformere")]
        labels = dict(Q.COLUMN_CSV)
        # utf-8-sig : la signature est ce qui fait ouvrir correctement un CSV dans Excel. Les valeurs
        # sont en plus translittérées, car un nom de molécule ou un tiret cadratin suffisait à rendre
        # une ligne illisible.
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([_ascii(labels.get(c, Q.COLUMN_LABEL.get(c, c))) for c in head])
            for r in self.rows:
                w.writerow([_ascii(_fmt(r.get(c, ""))) for c in head])
        return path


def _ascii(v):
    """Rend une valeur lisible par n'importe quel tableur : accents déposés, tirets longs ramenés.

    « molécule dessinée » devenait « molÃ©cule dessinÃ©e » et « ligand–protéine » devenait
    « ligandâ€“protÃ©ine ». Le fichier était pourtant juste : c'est le tableur qui le relisait dans
    l'encodage de la machine. Plutôt que de parier là-dessus, on n'y met que de l'ASCII.
    """
    import unicodedata
    if not isinstance(v, str):
        return v
    v = (v.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
          .replace("\u2019", "'").replace("\u00b0", "deg").replace("\u00c5", "A")
          .replace("\u03c1", "rho").replace("\u03bb", "lambda").replace("\u03b5", "eps")
          .replace("\u03a3", "sum").replace("\u2207", "grad"))
    return unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode("ascii")


def _write_contacts(path: Path, iface: Sequence[Dict]):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["pair", "distance (A)", "rho (a.u.)", "laplacian (a.u.)", "G", "V", "H",
                    "-G/V", "E (kcal/mol)", "ellipticity", "nature", "H-bond-like"])
        for c in iface:
            w.writerow([c["pair"], "%.3f" % c["distance"], "%.5f" % c["rho"], "%.5f" % c["laplacien"],
                        "%.5f" % c["G"], "%.5f" % c["V"], "%.5f" % c["H"], "%.3f" % c["-G/V"],
                        "%.2f" % c["E_espinosa_kcal"], "%.3f" % c["ellipticite"],
                        _ascii(c["nature"]), "yes" if c["allure_liaison_H"] else "no"])


def _num(v, default: float = 1e9) -> float:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return default if f != f else f


def _fmt(v):
    if isinstance(v, float):
        if math.isnan(v):
            return ""
        return ("%.5f" % v) if abs(v) < 1.0 else ("%.3f" % v)
    return v


def _slug(name: str) -> str:
    """Nom de dossier SANS accent ni espace, pour les outils qui ne les supportent pas.

    Le docking passe par Open Babel et Meeko, qui reçoivent les chemins comme arguments de ligne de
    commande : un dossier « molécule dessinée » donnait « File error: Bad output file ... » et le
    docking échouait avant même d'avoir commencé, sur chaque conformère. Le nom visible dans
    l'interface reste celui que l'utilisateur a choisi ; seul le NOM DE DOSSIER est translittéré.
    """
    import unicodedata
    plain = unicodedata.normalize("NFKD", str(name))
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    keep = [ch if (ch.isalnum() and ch.isascii()) else "_" for ch in plain]
    out = "".join(keep).strip("_")
    while "__" in out:
        out = out.replace("__", "_")
    return (out or "molecule")[:48]


def _xyz(els, xyz, title) -> str:
    lines = ["%d" % len(els), title]
    for e, p in zip(els, np.asarray(xyz, float)):
        lines.append("%-3s %14.8f %14.8f %14.8f" % (e, p[0], p[1], p[2]))
    return "\n".join(lines) + "\n"


def _settings_json(s) -> Dict:
    try:
        return asdict(s)
    except Exception:
        return {k: v for k, v in vars(s).items() if not k.startswith("_")}


# ----------------------------------------------------------------------------- point simple
def xtb_single_point(level: str = "gfn2", cores: int = 2) -> Callable:
    """Fabrique un `single_point` qui appelle xtb et renvoie le texte molden."""
    from lilian.qm import xtb as X

    def go(cl: Dict, charge: int, workdir: Path) -> str:
        s = X.XtbSettings()
        s.method = level
        s.charge = int(charge)
        s.cores = cores
        args = X.base_args(s, cl["els"]) + ["--molden"]
        r = X.run(Path(workdir) / "sp", args, cluster_xyz(cl), {}, cores)
        f = Path(workdir) / "sp" / "molden.input"
        if r.code != 0 or not f.exists():
            raise RuntimeError("xtb a renvoyé le code %s" % r.code)
        return f.read_text(encoding="utf-8", errors="replace")

    return go
