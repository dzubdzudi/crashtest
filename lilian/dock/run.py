"""Docking côté Lilian : options -> job.json -> worker (python des moteurs) -> résultat ; recherche de la plateforme de visualisation."""
import json
import random
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np

from lilian.dock.worker_src import WORKER
from lilian.engines import manager

def _tr(s):
    """Traduit un gabarit AVANT que les valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(s) if s else s

DEFAULTS = {"exhaustiveness": 8, "n_poses": 9, "box": 20.0, "ph": 7.4, "keep_water": False, "metals": ["ALL"], "chains": [],
            "ligand_resn": "", "scoring": "vina", "energy_range": 3, "center": None, "seed": 0, "cpu": 4,
            # « dock poussé » : ce qu'on garde de la structure d'origine
            "keep_cofactors": False, "keep_file_hydrogens": False, "add_missing_atoms": True,
            "rebuild_loops": False, "altloc": "A", "drop_residues": [], "flexible_residues": [],
            # mode métalloprotéine (smina) : terme de coordination ajouté à la fonction de score
            "metal_weight": -0.5, "metal_offset": -0.85, "metal_width": 0.4, "metal_term": True}
METAL_CHOICES = ["ZN", "MG", "FE", "MN", "CA", "CU", "NI", "CO", "CD"]


def split_targets(text: str) -> List[str]:
    """« AB1C; 2FAS; E1FS » (point-virgule, virgule ou espace) -> ['AB1C', '2FAS', 'E1FS'] ; chemins locaux conservés."""
    out = []
    for t in text.replace(",", ";").replace("\n", ";").split(";"):
        for u in (t.split() if not Path(t.strip()).exists() else [t.strip()]):
            if u.strip():
                out.append(u.strip())
    return out


# Modes du panneau -> (moteur, tâche du worker)
MODE_ENGINE = {"simple": ("vina", "dock"), "detail": ("vina", "dock"), "multi": ("vina", "dock"),
               "redock": ("vina", "redock"), "metal_simple": ("smina", "dock"),
               "metal_detail": ("smina", "dock"), "metal_multi": ("smina", "dock"),
               "metal_redock": ("smina", "redock")}
METAL_MODES = ("metal_simple", "metal_detail", "metal_multi", "metal_redock")


def build_job(mode: str, targets: List[str], ligand_sdf: Path, options: Dict, engine: str = "") -> Dict:
    from lilian.dock import smina_score
    o = dict(DEFAULTS)
    o.update(options)
    if not o.get("seed"):
        o["seed"] = random.randint(1, 2_000_000_000)
    eng, task = MODE_ENGINE.get(mode, ("vina", "dock"))
    eng = engine or eng
    v = manager.vina_exe()
    s = manager.smina_exe()
    job = {"mode": task, "engine": eng, "ui_mode": mode, "targets": targets, "ligand_sdf": str(ligand_sdf),
           "vina": str(v) if v else "", "smina": str(s) if s else "", "options": o}
    if eng == "smina":
        base = o.get("scoring") if o.get("scoring") in ("vina", "vinardo") else "vina"
        metal = ({"weight": o.get("metal_weight"), "offset": o.get("metal_offset"), "width": o.get("metal_width")}
                 if o.get("metal_term", True) else None)
        job["scoring_file"] = smina_score.scoring_file(base, metal, o.get("metals") or None)
        job["scoring_base_file"] = smina_score.scoring_file(base, None)
        job["scoring_label"] = smina_score.describe(base, metal)
        job["metal_site"] = mode in METAL_MODES
    return job


def run(workdir: Path, job: Dict, log: Callable[[str], None], cancel: Optional[Callable[[], bool]] = None,
        holder: Optional[list] = None) -> Dict:
    py = manager.python_exe()
    workdir.mkdir(parents=True, exist_ok=True)
    if py is None:
        return {"ok": False, "error": "Python des moteurs absent (compilation sans moteurs)."}
    if not job["vina"] and not manager.status().get("vina"):
        return {"ok": False, "error": "AutoDock Vina est absent de cette compilation."}
    (workdir / "job.json").write_text(json.dumps(job), encoding="utf-8")
    (workdir / "worker.py").write_text(WORKER, encoding="utf-8")
    rf = workdir / "result.json"
    if rf.exists():
        rf.unlink()
    env = manager.child_env({"OMP_NUM_THREADS": str(job["options"]["cpu"])})
    code = manager.run_stream([str(py), "worker.py"], log, cwd=str(workdir), env=env, cancel=cancel, holder=holder)
    if not rf.exists():
        return {"ok": False,
                "error": _tr("Le docking n'a rien produit (code %s). Voir le journal.") % code}
    out = json.loads(rf.read_text(encoding="utf-8"))
    # Empreinte du ligand réellement docké, remontée au niveau du résultat : c'est elle que porte le code de
    # reproductibilité, et elle atteste qu'un calcul relancé part bien de la même molécule.
    out.setdefault("ligand_xyz", next((x.get("ligand_xyz") for x in out.get("targets", []) if x.get("ligand_xyz")), ""))
    return out


# ------------------------------------------------------------ visualisation
def receptor_overlay(pdb_path: str, center, radius: float = 10.0, near=None, cut: float = 4.5) -> Dict:
    """Poche du récepteur : atomes + liaisons (par distance) à dessiner en fil gris.

    `near` = coordonnées du ligand. Quand elles sont fournies, on ne garde que les **résidus entiers** dont au
    moins un atome lourd est à moins de `cut` ångströms du ligand. Sans ce filtre, on affichait tout ce qui se
    trouvait dans une sphère de 14 Å : plusieurs centaines d'atomes liés entre eux par distance, soit un
    enchevêtrement de traits gris illisible. Les hydrogènes sont écartés, comme dans tous les visualiseurs.
    """
    from lilian.chem import elements as E
    xyz, els, keys = [], [], []
    for line in Path(pdb_path).read_text(errors="replace").splitlines():
        if line.startswith(("ATOM  ", "HETATM")) and len(line) >= 54:
            el = line[76:78].strip().capitalize() or line[12:16].strip()[:1].capitalize()
            if el == "H":
                continue
            try:
                xyz.append((float(line[30:38]), float(line[38:46]), float(line[46:54])))
            except ValueError:
                continue
            els.append(el)
            keys.append(line[17:27])                     # résidu + numéro + chaîne : identité d'un acide aminé
    P = np.array(xyz)
    if len(P) == 0:
        return {"xyz": np.zeros((0, 3)), "bonds": [], "color": (150, 150, 150)}
    if near is not None and len(near):
        L = np.asarray(near, float)
        dmin = np.linalg.norm(P[:, None, :] - L[None, :, :], axis=2).min(axis=1)
        close = {keys[i] for i in np.where(dmin <= cut)[0]}
        keep = np.array([i for i, k in enumerate(keys) if k in close], dtype=int)
        if len(keep) == 0:
            keep = np.where(dmin <= cut + 3.0)[0]
    else:
        keep = np.where(np.linalg.norm(P - np.array(center), axis=1) <= radius + 4.0)[0]
    Q = P[keep]
    rad = np.array([E.cov(els[i]) for i in keep])
    d = np.linalg.norm(Q[:, None, :] - Q[None, :, :], axis=2)
    lim = rad[:, None] + rad[None, :] + 0.45
    ii, jj = np.where(np.triu((d < lim) & (d > 0.4), 1))
    return {"xyz": Q, "bonds": list(zip(ii.tolist(), jj.tolist())), "color": (150, 150, 155), "width": 1.0,
            "elements": [els[i] for i in keep], "residues": sorted({keys[i].strip() for i in keep})}


def pose_coords(sdf: str, index: int = 0):
    """Coordonnées des atomes lourds d'une pose : sert à ne garder que les résidus de la poche."""
    from rdkit import Chem
    mols = [m for m in Chem.SDMolSupplier(str(sdf), removeHs=False, sanitize=False) if m is not None]
    if not mols or index >= len(mols):
        return None
    mol = mols[index]
    pos = mol.GetConformer().GetPositions()
    keep = [i for i, a in enumerate(mol.GetAtoms()) if a.GetSymbol() != "H"]
    return np.array(pos)[keep] if keep else np.array(pos)


def molfile_overlay(path: str, color, index: int = 0, width: float = 3.0) -> Dict:
    from rdkit import Chem
    if str(path).lower().endswith(".sdf"):
        mols = [m for m in Chem.SDMolSupplier(str(path), removeHs=False) if m is not None]
        mol = mols[index]
    else:
        mol = Chem.MolFromMolFile(str(path), removeHs=False)
    pos = mol.GetConformer().GetPositions()
    return {"xyz": np.array(pos), "bonds": [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol.GetBonds()],
            "color": color, "width": width, "elements": [a.GetSymbol() for a in mol.GetAtoms()]}


def write_complex_pdb(receptor_pdb, poses_sdf, index: int, out) -> int:
    """Protéine préparée + une pose, dans un seul .pdb. Renvoie le nombre d'atomes du ligand.

    Le ligand devient le résidu `LIG` de la chaîne `Z`, numéroté après le dernier atome de la protéine, avec
    ses liaisons en CONECT. C'est le format qu'attendent PDBFixer, OpenMM et la plupart des visualiseurs pour
    repartir d'un complexe sans avoir à redeviner quoi que ce soit.
    """
    from rdkit import Chem
    mols = [m for m in Chem.SDMolSupplier(str(poses_sdf), removeHs=False, sanitize=False) if m is not None]
    if not mols:
        raise RuntimeError("aucune pose lisible dans %s" % poses_sdf)
    mol = mols[min(max(0, int(index)), len(mols) - 1)]
    pos = mol.GetConformer().GetPositions()
    keep, serial = [], 0
    for line in Path(receptor_pdb).read_text(errors="replace").splitlines():
        if line.startswith(("ATOM", "HETATM")):
            keep.append(line)
            try:
                serial = max(serial, int(line[6:11]))
            except ValueError:
                pass
    lines = list(keep) + ["TER"]
    first = serial + 1
    counts: Dict[str, int] = {}
    for i, atom in enumerate(mol.GetAtoms()):
        el = atom.GetSymbol()
        counts[el] = counts.get(el, 0) + 1
        nm = ("%s%d" % (el.upper(), counts[el]))[:4]
        x, y, z = pos[i]
        lines.append("HETATM%5d %-4s %3s %1s%4d    %8.3f%8.3f%8.3f%6.2f%6.2f          %2s"
                     % (first + i, nm, "LIG", "Z", 1, x, y, z, 1.00, 0.00, el.upper()[:2]))
    for b in mol.GetBonds():
        a, c = first + b.GetBeginAtomIdx(), first + b.GetEndAtomIdx()
        lines.append("CONECT%5d%5d" % (a, c))
        lines.append("CONECT%5d%5d" % (c, a))
    lines.append("END")
    Path(out).write_text("\n".join(lines) + "\n")
    return mol.GetNumAtoms()
