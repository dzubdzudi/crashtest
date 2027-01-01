"""Interactions protéine–ligand : détection géométrique à partir du récepteur (PDB) et d'une pose (SDF).

Code écrit pour Lilian, sans aucune dépendance à un logiciel privateur : la présentation des résultats s'inspire de ce
qu'affiche Discovery Studio Visualizer (cercles de résidus, traits pointillés colorés), mais la détection et le dessin
sont les nôtres et Lilian reste libre.

Critères géométriques retenus (valeurs courantes de la littérature des logiciels d'analyse d'interactions ; elles sont
toutes réglables dans `Criteria` et affichées dans « Détails ») :

* liaison hydrogène : distance donneur–accepteur ≤ 3,5 Å et angle D–H···A ≥ 130° (si les H sont présents),
  sinon critère de distance seul, signalé comme tel ;
* contact hydrophobe : deux carbones apolaires à ≤ 4,0 Å ;
* empilement π : centres de deux cycles aromatiques à ≤ 5,5 Å, angle entre normales < 30° (parallèle, « π–π »)
  ou > 60° (en T, « π–π en T ») ;
* π–cation : charge positive à ≤ 4,5 Å du centre d'un cycle aromatique ;
* pont salin : atome chargé + et atome chargé − à ≤ 4,0 Å ;
* liaison halogène : halogène du ligand à ≤ 3,5 Å d'un O/N/S accepteur ;
* coordination métallique : atome donneur (N, O, S, halogène) à ≤ 2,8 Å d'un ion métallique ;
* contact défavorable : deux atomes lourds qui se recouvrent (distance < somme des rayons de van der Waals − 0,5 Å),
  ou deux charges de même signe à ≤ 4,0 Å.

Chaque interaction est renvoyée avec les deux atomes concernés, la distance, l'angle quand il a un sens, et le résidu
du récepteur : le tableau de l'interface les affiche toutes, donc rien n'est « deviné » sans être montré.
"""
import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

# couleurs du diagramme, par type d'interaction
# π–alkyle : un cycle aromatique posé contre une chaîne latérale aliphatique. C'est une interaction
# parfaitement banale — et la seule que forme une molécule comme la caféine dans une poche faite de leucines
# et de valines, puisque TOUS ses carbones sont voisins d'un azote ou d'un oxygène et échappent donc au
# critère « hydrophobe », tandis que la poche ne contient aucun cycle à empiler. Sans cette catégorie, un
# docking correct à −5,3 kcal/mol affichait « aucune interaction », ce qui est faux et décourageant.
#
# Les TEINTES suivent la convention des schémas d'interaction publiés (vert = liaison hydrogène, rose =
# contacts alkyle, magenta = empilement π, orange = π–cation et pont salin, cyan = halogène, rouge =
# contact défavorable). Ce n'est pas une coquetterie : qui lit ces schémas dans la littérature reconnaît
# un type d'interaction à sa couleur avant d'avoir lu la légende, et prendre le vert pour les liaisons
# hydrogène plutôt que le bleu évite de devoir réapprendre un code rien que pour Lilian.
COLORS: Dict[str, Tuple[int, int, int]] = {
    "hydrogene": (46, 150, 60),
    "hydrophobe": (196, 100, 165),
    "pi-alkyle": (225, 165, 210),
    "pi-pi": (190, 45, 165),
    "pi-pi-T": (150, 60, 175),
    "pi-cation": (235, 130, 30),
    "pont-salin": (214, 86, 22),
    "halogene": (60, 185, 205),
    "metal": (190, 150, 40),
    "defavorable": (210, 40, 40),
    # Pas une interaction retenue : les résidus qui bordent la poche sans critère satisfait. Ils sont
    # dessinés quand même, en vert très pâle, parce qu'une poche sans son contour ne se lit pas.
    "vdw": (120, 180, 120),
}
LABELS: Dict[str, str] = {
    "hydrogene": "Liaison hydrogène",
    "pi-alkyle": "Contact π–alkyle",
    "hydrophobe": "Contact hydrophobe",
    "pi-pi": "Empilement π–π (parallèle)",
    "pi-pi-T": "Empilement π–π (en T)",
    "pi-cation": "Interaction π–cation",
    "pont-salin": "Pont salin",
    "halogene": "Liaison halogène",
    "metal": "Coordination métallique",
    "defavorable": "Contact défavorable",
    "vdw": "van der Waals (bordure de poche)",
}

# Groupe chimique porté par un atome de chaîne latérale. Sert au diagramme : savoir qu'une liaison hydrogène
# touche « MET318 » ne dit pas AVEC QUOI ; savoir qu'elle touche son soufre de thioéther, si. Les noms d'atomes
# sont ceux de la nomenclature PDB.
GROUPS: Dict[Tuple[str, str], str] = {}
for _resn, _atoms, _grp in [
    ("MET", ("SD",), "–S–CH₃ (thioéther)"), ("CYS", ("SG",), "–SH (thiol)"),
    ("SER", ("OG",), "–OH"), ("THR", ("OG1",), "–OH"), ("TYR", ("OH",), "–OH (phénol)"),
    ("LYS", ("NZ",), "–NH₃⁺"), ("ARG", ("NE", "NH1", "NH2"), "guanidinium"),
    ("ASP", ("OD1", "OD2"), "–COO⁻"), ("GLU", ("OE1", "OE2"), "–COO⁻"),
    ("ASN", ("OD1",), "C=O (amide)"), ("ASN", ("ND2",), "–NH₂ (amide)"),
    ("GLN", ("OE1",), "C=O (amide)"), ("GLN", ("NE2",), "–NH₂ (amide)"),
    ("HIS", ("ND1", "NE2"), "imidazole"), ("TRP", ("NE1",), "N–H (indole)"),
]:
    for _a in _atoms:
        GROUPS[(_resn, _a)] = _grp
BACKBONE = {"N": "N–H (squelette)", "O": "C=O (squelette)", "OXT": "C=O (squelette)"}


def group_of(residue: str, atom: str) -> str:
    """Groupe chimique visé dans le résidu, ou chaîne vide si on ne sait pas le nommer."""
    resn = (residue or "")[:3].upper()
    a = (atom or "").strip().upper()
    if a in BACKBONE:
        return BACKBONE[a]
    return GROUPS.get((resn, a), "")


METALS = set("ZN MG FE MN CA CU NI CO CD HG NA K LI SR BA MO W PT AU AG PB V CR RU RH PD".split())
HALOGENS = {"F", "CL", "BR", "I"}
ACCEPTORS = {"O", "N", "S"}
VDW = {"H": 1.20, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "P": 1.80, "S": 1.80,
       "CL": 1.75, "BR": 1.85, "I": 1.98, "SE": 1.90}

# chaînes latérales dont on sait qu'elles portent un cycle aromatique, et leurs atomes de cycle
AROMATIC_RES = {"PHE": ["CG", "CD1", "CD2", "CE1", "CE2", "CZ"],
                "TYR": ["CG", "CD1", "CD2", "CE1", "CE2", "CZ"],
                "TRP": ["CD2", "CE2", "CE3", "CZ2", "CZ3", "CH2"],
                "HIS": ["CG", "ND1", "CD2", "CE1", "NE2"],
                "HID": ["CG", "ND1", "CD2", "CE1", "NE2"],
                "HIE": ["CG", "ND1", "CD2", "CE1", "NE2"],
                "HIP": ["CG", "ND1", "CD2", "CE1", "NE2"]}
# atomes chargés des chaînes latérales au pH physiologique
POSITIVE_RES = {"ARG": ["NE", "NH1", "NH2"], "LYS": ["NZ"], "HIP": ["ND1", "NE2"]}
NEGATIVE_RES = {"ASP": ["OD1", "OD2"], "GLU": ["OE1", "OE2"]}
# résidus à chaîne latérale apolaire : base des contacts hydrophobes
HYDROPHOBIC_RES = set("ALA VAL LEU ILE MET PHE TRP PRO TYR CYS".split())


@dataclass
class Criteria:
    hbond_dist: float = 3.5
    hbond_angle: float = 130.0
    hydrophobic_dist: float = 4.0
    pi_dist: float = 5.5
    pi_parallel: float = 30.0
    pi_tshape: float = 60.0
    pi_cation_dist: float = 4.5
    pi_alkyl_dist: float = 5.0        # centre d'un cycle aromatique à un carbone aliphatique
    salt_dist: float = 4.0
    halogen_dist: float = 3.5
    metal_dist: float = 2.8
    clash_tolerance: float = 0.5
    pocket_radius: float = 8.0          # rayon autour du ligand pour ne garder que les résidus voisins
    # Rayon des résidus « seulement proches », dessinés en pâle. 4,5 Å ne montrait que la première couronne ;
    # à 6 Å on voit la poche telle qu'on la décrirait dans un article, sans la noyer.
    nearby: float = 6.0


@dataclass
class Atom:
    el: str
    name: str
    resn: str
    chain: str
    resi: str
    xyz: np.ndarray
    index: int = -1
    aromatic: bool = False
    charge: float = 0.0
    donor: bool = False
    acceptor: bool = False
    hydrophobic: bool = False
    hs: List[np.ndarray] = field(default_factory=list)      # H portés (pour les angles)

    @property
    def residue(self) -> str:
        return f"{self.resn}{self.resi}{self.chain}".strip()


@dataclass
class Ring:
    center: np.ndarray
    normal: np.ndarray
    residue: str
    side: str                            # "rec" ou "lig"
    atoms: List[int] = field(default_factory=list)


@dataclass
class Interaction:
    kind: str
    residue: str
    rec_atom: str
    lig_atom: str
    distance: float
    angle: Optional[float] = None
    note: str = ""

    @property
    def label(self) -> str:
        """Le libellé TRADUIT. Cette propriété sert directement à l'affichage."""
        return _tr(LABELS.get(self.kind, self.kind))

    @property
    def color(self) -> Tuple[int, int, int]:
        return COLORS.get(self.kind, (130, 130, 130))


# ------------------------------------------------------------------ lecture du récepteur
def element_of(line: str) -> str:
    el = line[76:78].strip().upper()
    if not el:
        name = re.sub(r"[^A-Za-z]", "", line[12:16]).upper()
        el = name[:2] if name[:2] in VDW or name[:2] in METALS else name[:1]
    return el


def read_receptor(pdb_path, criteria: Optional[Criteria] = None) -> List[Atom]:
    """Atomes du récepteur avec leurs propriétés (donneur, accepteur, aromatique, charge, hydrophobe)."""
    atoms: List[Atom] = []
    hydrogens: List[Tuple[str, np.ndarray]] = []
    for line in Path(pdb_path).read_text(errors="replace").splitlines():
        if not line.startswith(("ATOM  ", "HETATM")) or len(line) < 54:
            continue
        try:
            xyz = np.array([float(line[30:38]), float(line[38:46]), float(line[46:54])])
        except ValueError:
            continue
        el = element_of(line)
        name = line[12:16].strip()
        resn = line[17:20].strip().upper()
        chain = line[21].strip() or "A"
        resi = line[22:26].strip()
        if el == "H":
            hydrogens.append((f"{resn}|{resi}|{chain}", xyz))
            continue
        a = Atom(el=el, name=name, resn=resn, chain=chain, resi=resi, xyz=xyz, index=len(atoms))
        a.acceptor = el in ACCEPTORS
        a.donor = el in ("N", "O", "S")
        a.hydrophobic = (el == "C" and resn in HYDROPHOBIC_RES)
        if resn in AROMATIC_RES and name in AROMATIC_RES[resn]:
            a.aromatic = True
        if resn in POSITIVE_RES and name in POSITIVE_RES[resn]:
            a.charge = +1.0
        if resn in NEGATIVE_RES and name in NEGATIVE_RES[resn]:
            a.charge = -1.0
        if name == "N" and resn not in ("HOH", "WAT"):
            a.donor = True                                  # azote de squelette
        if el in METALS and resn in METALS:
            a.charge = +2.0
        atoms.append(a)
    for a in atoms:                                          # rattache les H à leur atome lourd (≤ 1,3 Å)
        key = f"{a.resn}|{a.resi}|{a.chain}"
        for k, h in hydrogens:
            if k == key and np.linalg.norm(h - a.xyz) <= 1.3:
                a.hs.append(h)
    if hydrogens:
        # Structure protonée (sortie de PDBFixer) : un atome lourd SANS hydrogène n'est pas un donneur. Sans cette
        # règle, chaque C=O de squelette était compté comme donneur, ce qui produisait des liaisons hydrogène
        # « angle non vérifié » en double de la vraie, côté accepteur.
        for a in atoms:
            if a.donor and not a.hs:
                a.donor = False
    return atoms


def receptor_rings(atoms: Sequence[Atom]) -> List[Ring]:
    """Cycles aromatiques du récepteur, un par résidu aromatique."""
    groups: Dict[str, List[Atom]] = {}
    for a in atoms:
        if a.aromatic:
            groups.setdefault(f"{a.resn}|{a.resi}|{a.chain}", []).append(a)
    rings = []
    for key, g in groups.items():
        if len(g) < 5:
            continue
        pts = np.array([a.xyz for a in g])
        rings.append(Ring(center=pts.mean(axis=0), normal=plane_normal(pts), residue=g[0].residue, side="rec",
                          atoms=[a.index for a in g]))
    return rings


def plane_normal(pts: np.ndarray) -> np.ndarray:
    c = pts - pts.mean(axis=0)
    _u, _s, vt = np.linalg.svd(c, full_matrices=False)
    n = vt[-1]
    return n / max(1e-9, float(np.linalg.norm(n)))


# ------------------------------------------------------------------ lecture du ligand
def read_ligand(sdf_path, index: int = 0) -> Tuple[List[Atom], List[Ring], Optional[object]]:
    """Atomes et cycles aromatiques d'une pose (SDF ou MOL). Les propriétés viennent de RDKit."""
    from rdkit import Chem
    path = str(sdf_path)
    if path.lower().endswith(".sdf"):
        mols = [m for m in Chem.SDMolSupplier(path, removeHs=False, sanitize=True) if m is not None]
        if not mols:
            mols = [m for m in Chem.SDMolSupplier(path, removeHs=False, sanitize=False) if m is not None]
        if not mols:
            raise ValueError("aucune pose lisible dans le fichier SDF")
        mol = mols[min(index, len(mols) - 1)]
    else:
        mol = Chem.MolFromMolFile(path, removeHs=False, sanitize=False)
        if mol is None:
            raise ValueError("ligand illisible")
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
        Chem.GetSymmSSSR(mol)
    pos = mol.GetConformer().GetPositions()
    atoms: List[Atom] = []
    for at in mol.GetAtoms():
        if at.GetSymbol() == "H":
            continue
        el = at.GetSymbol().upper()
        a = Atom(el=el, name=f"{at.GetSymbol()}{at.GetIdx() + 1}", resn="LIG", chain="L", resi="1",
                 xyz=np.array(pos[at.GetIdx()]), index=at.GetIdx())
        # includeNeighbors=True : indispensable quand le fichier porte des hydrogènes explicites, sinon RDKit
        # renvoie 0 et aucun donneur n'est reconnu.
        nh = at.GetTotalNumHs(includeNeighbors=True)
        a.aromatic = at.GetIsAromatic()
        a.acceptor = el in ("O", "N") and at.GetFormalCharge() <= 0 and not (el == "N" and nh >= 1 and at.GetIsAromatic())
        a.donor = el in ("O", "N", "S") and nh > 0
        a.hydrophobic = el == "C" and all(nb.GetSymbol() in ("C", "H") for nb in at.GetNeighbors())
        a.charge = float(at.GetFormalCharge())
        for nb in at.GetNeighbors():
            if nb.GetSymbol() == "H":
                a.hs.append(np.array(pos[nb.GetIdx()]))
        atoms.append(a)
    rings: List[Ring] = []
    for ring in mol.GetRingInfo().AtomRings():
        if not all(mol.GetAtomWithIdx(i).GetIsAromatic() for i in ring):
            continue
        pts = np.array([pos[i] for i in ring])
        rings.append(Ring(center=pts.mean(axis=0), normal=plane_normal(pts), residue="LIG", side="lig",
                          atoms=list(ring)))
    return atoms, rings, mol


# ------------------------------------------------------------------ détection
def _angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """Angle a–b–c en degrés."""
    v1, v2 = a - b, c - b
    n = np.linalg.norm(v1) * np.linalg.norm(v2)
    if n < 1e-9:
        return 0.0
    return float(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v1, v2)) / n)))))


def _best_hbond_angle(donor: Atom, acceptor: Atom) -> Optional[float]:
    """Meilleur angle D–H···A parmi les H du donneur ; None si le donneur n'a pas de H explicite."""
    if not donor.hs:
        return None
    return max(_angle(donor.xyz, h, acceptor.xyz) for h in donor.hs)


def detect(receptor_atoms: Sequence[Atom], rec_rings: Sequence[Ring], lig_atoms: Sequence[Atom],
           lig_rings: Sequence[Ring], criteria: Optional[Criteria] = None) -> List[Interaction]:
    """Toutes les interactions entre le récepteur et une pose du ligand."""
    c = criteria or Criteria()
    out: List[Interaction] = []
    rec: List[Atom] = []
    if lig_atoms and receptor_atoms:
        L = np.array([a.xyz for a in lig_atoms])
        R = np.array([a.xyz for a in receptor_atoms])
        near = np.where(np.min(np.linalg.norm(R[:, None, :] - L[None, :, :], axis=2), axis=1) <= c.pocket_radius)[0]
        rec = [receptor_atoms[i] for i in near]
    for ra in rec:
        for la in lig_atoms:
            d = float(np.linalg.norm(ra.xyz - la.xyz))
            if d > max(c.hbond_dist, c.hydrophobic_dist, c.salt_dist) + 0.1:
                continue
            # métal
            if ra.el in METALS and la.el in (ACCEPTORS | HALOGENS) and d <= c.metal_dist:
                out.append(Interaction("metal", ra.residue, ra.name, la.name, d))
                continue
            # liaison hydrogène, dans les deux sens
            if d <= c.hbond_dist:
                for donor, acc, note in ((ra, la, "donneur : récepteur"), (la, ra, "donneur : ligand")):
                    if not (donor.donor and acc.acceptor):
                        continue
                    ang = _best_hbond_angle(donor, acc)
                    if ang is None:
                        out.append(Interaction("hydrogene", ra.residue, ra.name, la.name, d, None,
                                               note + " — angle non vérifié (pas d'hydrogène explicite)"))
                    elif ang >= c.hbond_angle:
                        out.append(Interaction("hydrogene", ra.residue, ra.name, la.name, d, ang, note))
            # pont salin et contact défavorable entre charges
            if d <= c.salt_dist and ra.charge and la.charge:
                if ra.charge * la.charge < 0:
                    out.append(Interaction("pont-salin", ra.residue, ra.name, la.name, d))
                else:
                    out.append(Interaction("defavorable", ra.residue, ra.name, la.name, d,
                                           note="deux charges de même signe"))
            # halogène
            if d <= c.halogen_dist and la.el in HALOGENS and ra.acceptor:
                out.append(Interaction("halogene", ra.residue, ra.name, la.name, d))
            if d <= c.halogen_dist and ra.el in HALOGENS and la.acceptor:
                out.append(Interaction("halogene", ra.residue, ra.name, la.name, d))
            # hydrophobe
            if d <= c.hydrophobic_dist and ra.hydrophobic and la.hydrophobic:
                out.append(Interaction("hydrophobe", ra.residue, ra.name, la.name, d))
            # recouvrement
            lim = VDW.get(ra.el, 1.7) + VDW.get(la.el, 1.7) - c.clash_tolerance
            if d < lim:
                out.append(Interaction("defavorable", ra.residue, ra.name, la.name, d,
                                       note=f"recouvrement de van der Waals (limite {lim:.2f} Å)"))
    # π–alkyle, dans les deux sens
    for lr in lig_rings:
        for ra in receptor_atoms:
            if not ra.hydrophobic:
                continue
            d = float(np.linalg.norm(ra.xyz - lr.center))
            if d <= c.pi_alkyl_dist:
                out.append(Interaction("pi-alkyle", ra.residue, ra.name, "cycle", d))
    for rr in rec_rings:
        for la in lig_atoms:
            if not la.hydrophobic:
                continue
            d = float(np.linalg.norm(la.xyz - rr.center))
            if d <= c.pi_alkyl_dist:
                out.append(Interaction("pi-alkyle", rr.residue, "cycle", la.name, d))
    # empilements π et π–cation
    for rr in rec_rings:
        for lr in lig_rings:
            d = float(np.linalg.norm(rr.center - lr.center))
            if d > criteria_pi(c):
                continue
            ang = float(math.degrees(math.acos(min(1.0, abs(float(np.dot(rr.normal, lr.normal)))))))
            if d <= c.pi_dist and ang <= c.pi_parallel:
                out.append(Interaction("pi-pi", rr.residue, "cycle", "cycle", d, ang))
            elif d <= c.pi_dist and ang >= c.pi_tshape:
                out.append(Interaction("pi-pi-T", rr.residue, "cycle", "cycle", d, ang))
    for rr in rec_rings:
        for la in lig_atoms:
            if la.charge > 0:
                d = float(np.linalg.norm(rr.center - la.xyz))
                if d <= c.pi_cation_dist:
                    out.append(Interaction("pi-cation", rr.residue, "cycle", la.name, d))
    for lr in lig_rings:
        for ra in rec:
            if ra.charge > 0:
                d = float(np.linalg.norm(lr.center - ra.xyz))
                if d <= c.pi_cation_dist:
                    out.append(Interaction("pi-cation", ra.residue, ra.name, "cycle", d))
    return prune(out)


def criteria_pi(c: Criteria) -> float:
    return c.pi_dist


def prune(items: List[Interaction]) -> List[Interaction]:
    """Garde une interaction par (type, résidu, paire d'atomes).

    Une liaison hydrogène peut être trouvée dans les deux sens (le récepteur donneur, puis le ligand donneur) : on garde
    celle dont l'angle a réellement pu être vérifié, et seulement à défaut celle qui n'a qu'un critère de distance.
    """
    def rank(it: Interaction):
        return (0 if it.angle is not None else 1, it.distance)

    best: Dict[Tuple[str, str, str, str], Interaction] = {}
    for it in items:
        k = (it.kind, it.residue, it.rec_atom, it.lig_atom)
        if k not in best or rank(it) < rank(best[k]):
            best[k] = it
    order = list(LABELS.keys())
    return sorted(best.values(), key=lambda x: (order.index(x.kind) if x.kind in order else 99, x.distance))


def analyse(receptor_pdb, poses_sdf, pose_index: int = 0, criteria: Optional[Criteria] = None) -> Dict:
    """Entrée unique : renvoie {interactions, residues, ligand, criteria} pour une pose."""
    c = criteria or Criteria()
    rec = read_receptor(receptor_pdb, c)
    rings = receptor_rings(rec)
    lig, lrings, mol = read_ligand(poses_sdf, pose_index)
    inter = detect(rec, rings, lig, lrings, c)
    residues: Dict[str, List[Interaction]] = {}
    for it in inter:
        residues.setdefault(it.residue, []).append(it)
    # Résidus simplement proches, sans interaction retenue : un diagramme qui ne montre que les deux ou trois
    # résidus en contact paraît vide et donne une fausse idée de la poche. On les liste pour les dessiner en pâle.
    nearby: List[str] = []
    # Position de chaque résidu de la poche : barycentre de ses atomes les PLUS PROCHES du ligand, et non de
    # tout le résidu. C'est cette position que le diagramme projette pour placer les étiquettes là où les
    # acides aminés sont réellement, au lieu de les répartir sur un cercle qui ne veut rien dire.
    centers: Dict[str, List[float]] = {}
    mindist: Dict[str, float] = {}
    L = np.array([a.xyz for a in lig])
    if len(L):
        for key, atoms in _by_residue(rec).items():
            Q = np.array([a.xyz for a in atoms])
            d = np.linalg.norm(Q[:, None, :] - L[None, :, :], axis=2).min(axis=1)
            dmin = float(d.min())
            if key not in residues and dmin > c.nearby:
                continue
            close = Q[d <= dmin + 1.5]                    # la face du résidu tournée vers le ligand
            centers[key] = [float(x) for x in close.mean(axis=0)]
            mindist[key] = dmin
            if key not in residues:
                nearby.append(key)
    return {"interactions": inter, "residues": residues, "nearby": sorted(nearby), "ligand": lig,
            "residue_xyz": centers, "residue_dist": mindist,
            "ligand_rings": lrings, "ligand_mol": mol, "criteria": c,
            "n_hydrogen": sum(1 for i in inter if i.kind == "hydrogene"),
            "n_clash": sum(1 for i in inter if i.kind == "defavorable")}


def _by_residue(rec):
    """Atomes groupés par résidu, par la même clé que celle affichée dans le diagramme."""
    out: Dict[str, list] = {}
    for a in rec:
        out.setdefault(a.residue, []).append(a)
    return out


def _tr(s: str) -> str:
    """Traduit un texte d'interface depuis un module de calcul.

    Ce module n'est pas de l'interface, mais `summary` en produit : sa ligne se retrouve en tête
    du diagramme d'interactions et dans le Mat & Meth. Elle était bâtie en f-string à partir de
    `LABELS`, qui est français — d'où « Contact hydrophobe : 7 » sur une interface anglaise,
    alors que le DÉTAIL, juste en dessous, était bien traduit. Le même texte, traduit à un
    endroit et pas à l'autre : c'est la signature d'un point d'affichage oublié.
    """
    try:
        from lilian.traduction import tr_texte
    except Exception:
        return s
    return tr_texte(s)


def summary(res: Dict) -> str:
    """Résumé en une ligne, utilisé dans les résultats du projet et le Mat & Meth."""
    counts: Dict[str, int] = {}
    for it in res["interactions"]:
        counts[it.kind] = counts.get(it.kind, 0) + 1
    if not counts:
        return _tr("aucune interaction détectée avec les critères par défaut")
    return _tr(" ; ").join(_tr("%s : %d") % (_tr(LABELS[k]), v)
                           for k, v in counts.items() if k in LABELS)
