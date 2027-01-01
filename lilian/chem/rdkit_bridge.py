"""Tout ce qui passe par RDKit (isolé : le reste du logiciel marche sans, en mode dégradé)."""
from typing import Dict, Iterable, List, Optional

import numpy as np

from lilian.chem.molecule import Atom, Bond, Molecule

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


try:
    from rdkit import Chem, RDLogger
    from rdkit.Chem import AllChem, rdDepictor, rdForceFieldHelpers
    from rdkit.Geometry import Point2D, Point3D
    RDLogger.DisableLog("rdApp.*")
    HAS_RDKIT = True
except Exception:       # pragma: no cover
    HAS_RDKIT = False

_BT = {}
if HAS_RDKIT:
    _BT = {1: Chem.BondType.SINGLE, 2: Chem.BondType.DOUBLE, 3: Chem.BondType.TRIPLE}


def version() -> str:
    if not HAS_RDKIT:
        return "absent"
    from rdkit import rdBase
    return rdBase.rdkitVersion


# ---------- conversion modèle -> RDKit ----------
def to_rdkit(m: Molecule, three_d: bool = True):
    rw = Chem.RWMol()
    for a in m.atoms:
        at = Chem.Atom(a.el)
        at.SetFormalCharge(int(a.charge))
        at.SetNoImplicit(True)
        at.SetNumRadicalElectrons(int(a.radical))
        rw.AddAtom(at)
    for b in m.bonds:
        rw.AddBond(int(b.a), int(b.b), _BT.get(b.order, Chem.BondType.SINGLE))
    conf = Chem.Conformer(len(m.atoms))
    for i, a in enumerate(m.atoms):
        conf.SetAtomPosition(i, Point3D(a.x, a.y, a.z) if three_d else Point3D(a.u, a.v, 0.0))
    conf.Set3D(three_d)
    rw.AddConformer(conf, assignId=True)
    mol = rw.GetMol()
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
        Chem.GetSymmSSSR(mol)
    return mol


def _hcount(m: Molecule, i: int) -> int:
    from lilian.chem.edit import implicit_h
    return implicit_h(m, i)


def _heavy_mol(m: Molecule):
    """Molécule RDKit des atomes lourds (H en NumExplicitHs) avec coordonnées 2D et flèches de stéréo."""
    heavy = [i for i, a in enumerate(m.atoms) if a.el != "H"]
    mp = {i: k for k, i in enumerate(heavy)}
    rw = Chem.RWMol()
    for i in heavy:
        a = m.atoms[i]
        at = Chem.Atom(a.el)
        at.SetFormalCharge(int(a.charge))
        at.SetNoImplicit(True)
        at.SetNumExplicitHs(_hcount(m, i))
        at.SetNumRadicalElectrons(int(a.radical))
        rw.AddAtom(at)
    for b in m.bonds:
        if b.a in mp and b.b in mp:
            rw.AddBond(mp[b.a], mp[b.b], _BT.get(b.order, Chem.BondType.SINGLE))
            if b.stereo:
                bd = rw.GetBondBetweenAtoms(mp[b.a], mp[b.b])
                bd.SetBondDir(Chem.BondDir.BEGINWEDGE if b.stereo == 1 else Chem.BondDir.BEGINDASH)
    mol = rw.GetMol()
    mol.UpdatePropertyCache(strict=False)
    Chem.GetSymmSSSR(mol)
    return mol, heavy, mp


# ---------- 2D ----------
def layout_2d(m: Molecule, fixed: Optional[Iterable[int]] = None) -> bool:
    """Calcule les coordonnées 2D des atomes lourds ; `fixed` = atomes dont (u,v) ne bougent pas."""
    if not HAS_RDKIT or not m.atoms:
        return False
    try:
        mol, heavy, mp = _heavy_mol(m)
        if mol.GetNumAtoms() == 0:
            return False
        cmap: Dict[int, "Point2D"] = {}
        for i in (fixed or []):
            if i in mp:
                cmap[mp[i]] = Point2D(m.atoms[i].u, m.atoms[i].v)
        # LA CONFIGURATION DES DOUBLES LIAISONS EST FIXÉE AVANT LA MISE À PLAT.
        #
        # `Compute2DCoords` efface le conformère et redessine la molécule. Si la configuration
        # n'est inscrite NULLE PART sur les liaisons — et elle ne l'est pas : elle n'existait
        # jusque-là que dans les coordonnées qu'on vient d'effacer — le dessinateur place les
        # substituants comme il place tout le reste, en zigzag, c'est-à-dire TRANS. Une double
        # liaison cis en 3D se retrouvait donc dessinée trans en 2D, à côté d'une étiquette
        # « (Z) » calculée, elle, sur la 3D : le dessin contredisait sa propre étiquette.
        #
        # On lit donc la configuration dans la 3D et on l'inscrit sur les liaisons avant
        # d'effacer quoi que ce soit. Le dessinateur la respecte alors.
        try:
            # La molécule RDKit est bâtie SANS conformère : il faut lui donner la 3D avant de
            # pouvoir y lire quoi que ce soit. On la lui donne, on lit, on la lui reprend.
            c3 = Chem.Conformer(len(heavy))
            for i in heavy:
                a = m.atoms[i]
                c3.SetAtomPosition(mp[i], Point3D(float(a.x), float(a.y), float(a.z)))
            c3.Set3D(True)
            mol.RemoveAllConformers()
            mol.AddConformer(c3, assignId=True)
            Chem.AssignStereochemistryFrom3D(mol)
        except Exception:
            # Molécule plate, ou trop peu d'atomes pour qu'il y ait une 3D : il n'y a rien à
            # conserver, et le dessin standard reste le bon.
            pass
        rdDepictor.Compute2DCoords(mol, canonOrient=not cmap, clearConfs=True, coordMap=cmap)
        conf = mol.GetConformer()
        for i in heavy:
            p = conf.GetAtomPosition(mp[i])
            m.atoms[i].u, m.atoms[i].v = float(p.x), float(p.y)
        for b in m.bonds:                         # H : cachés en 2D, collés à leur parent
            for h, p in ((b.a, b.b), (b.b, b.a)):
                if m.atoms[h].el == "H" and m.atoms[p].el != "H":
                    m.atoms[h].u, m.atoms[h].v = m.atoms[p].u, m.atoms[p].v
        return True
    except Exception:
        return False


# ---------- 2D référencée à la 3D ----------
def _apply_dirs(m: Molecule, mol, heavy: List[int]):
    """Recopie les coins/hachures (BondDir) de `mol` (atomes lourds) sur les liaisons du modèle."""
    pos = {}
    for b in mol.GetBonds():
        d = b.GetBondDir()
        if d in (Chem.BondDir.BEGINWEDGE, Chem.BondDir.BEGINDASH):
            pos[(heavy[b.GetBeginAtomIdx()], heavy[b.GetEndAtomIdx()])] = 1 if d == Chem.BondDir.BEGINWEDGE else 2
    for bd in m.bonds:
        if (bd.a, bd.b) in pos:
            bd.stereo, bd.sclick = pos[(bd.a, bd.b)], 1
        elif (bd.b, bd.a) in pos:
            bd.a, bd.b = bd.b, bd.a
            bd.stereo, bd.sclick = pos[(bd.a, bd.b)], 1


def _heavy_with_3d_chirality(m: Molecule):
    """(mol sans H avec étiquettes de chiralité déduites de la 3D, indices lourds du modèle)."""
    full = to_rdkit(m)
    # LA CHIRALITÉ N'EST PAS TOUTE LA STÉRÉOCHIMIE.
    #
    # `AssignChiralTypesFrom3D` ne regarde que les centres TÉTRAÉDRIQUES : elle ne dit rien d'une
    # double liaison. La molécule repartait donc vers le dessinateur sans que sa configuration Z/E
    # soit inscrite nulle part, et le dessinateur la replaçait comme il place tout le reste — en
    # zigzag, c'est-à-dire trans. La queue d'une molécule cis ressortait dessinée E à côté d'une
    # étiquette « (Z) » calculée, elle, sur la 3D intacte.
    #
    # `AssignStereochemistryFrom3D` fait les deux : les centres et les doubles liaisons.
    try:
        Chem.AssignStereochemistryFrom3D(full)
    except Exception:
        # Molécule plate ou trop petite pour qu'il y ait une 3D : au pire on retombe sur l'ancien
        # comportement, qui traitait déjà la chiralité.
        Chem.AssignChiralTypesFrom3D(full)
    heavy = [i for i, a in enumerate(m.atoms) if a.el != "H"]
    mh = Chem.RemoveHs(full, sanitize=False)
    if mh.GetNumAtoms() != len(heavy):
        raise ValueError("indices lourds incohérents")
    return mh, heavy


def wedges_from_3d(m: Molecule) -> bool:
    """Met à jour les coins pleins/hachurés du dessin 2D ACTUEL pour qu'ils correspondent à la chiralité de la 3D."""
    if not HAS_RDKIT or len(m.atoms) < 4:
        return False
    try:
        mh, heavy = _heavy_with_3d_chirality(m)
        c2 = Chem.Conformer(mh.GetNumAtoms())
        for k, i in enumerate(heavy):
            c2.SetAtomPosition(k, Point3D(m.atoms[i].u, m.atoms[i].v, 0.0))
        c2.Set3D(False)
        mh.RemoveAllConformers()
        mh.AddConformer(c2, assignId=True)
        for bd in mh.GetBonds():
            bd.SetBondDir(Chem.BondDir.NONE)
        Chem.WedgeMolBonds(mh, mh.GetConformer())
        for bd in m.bonds:                                    # on remplace les anciennes marques par celles de la 3D
            if m.atoms[bd.a].el != "H" and m.atoms[bd.b].el != "H":
                bd.stereo = bd.sclick = 0
        _apply_dirs(m, mh, heavy)
        return True
    except Exception:
        return False


def layout_2d_from_3d(m: Molecule) -> bool:
    """« Nettoyer » référencé à la 3D : le dessin est une PROJECTION de la 3D (plan principal), les coins/hachures en découlent.
    Renvoie False si le résultat est mauvais (recouvrements) : l'appelant utilise alors le dessin standard."""
    if not HAS_RDKIT or len(m.atoms) < 3:
        return False
    try:
        mh, heavy = _heavy_with_3d_chirality(m)
        P = np.array([[m.atoms[i].x, m.atoms[i].y, m.atoms[i].z] for i in heavy])
        if len(P) < 3:
            return False
        c = P.mean(axis=0)
        _, _, vt = np.linalg.svd(P - c, full_matrices=False)
        Q = (P - c) @ vt.T                                    # x, y = plan principal ; z = profondeur
        ref = Chem.Mol(mh)
        ref.RemoveAllConformers()
        c3 = Chem.Conformer(len(heavy))
        for k in range(len(heavy)):
            c3.SetAtomPosition(k, Point3D(float(Q[k, 0]), float(Q[k, 1]), float(Q[k, 2])))
        c3.Set3D(True)
        ref.AddConformer(c3, assignId=True)
        cp = Chem.Mol(mh)
        cp.RemoveAllConformers()
        rdDepictor.GenerateDepictionMatching3DStructure(cp, ref)
        xy = np.array(cp.GetConformer().GetPositions())[:, :2]
        bl = [np.linalg.norm(xy[b.GetBeginAtomIdx()] - xy[b.GetEndAtomIdx()]) for b in cp.GetBonds()]
        if not bl or float(np.median(bl)) < 1e-3:
            return False
        xy = xy * (1.5 / float(np.median(bl)))
        d = np.linalg.norm(xy[:, None, :] - xy[None, :, :], axis=2) + np.eye(len(xy)) * 9
        if float(d.min()) < 0.55 * 1.5:                       # atomes qui se recouvrent : mauvaise projection
            return False
        for k, i in enumerate(heavy):
            m.atoms[i].u, m.atoms[i].v = float(xy[k][0]), float(xy[k][1])
        for b in m.bonds:                                     # H collés à leur parent
            for h, p in ((b.a, b.b), (b.b, b.a)):
                if m.atoms[h].el == "H" and m.atoms[p].el != "H":
                    m.atoms[h].u, m.atoms[h].v = m.atoms[p].u, m.atoms[p].v
        wedges_from_3d(m)
        return True
    except Exception:
        return False


# ---------- 3D depuis le 2D (stéréochimie via coins pleins/hachurés) ----------
def embed_3d_from_2d(m: Molecule, seed: int = 7) -> bool:
    if not HAS_RDKIT or not m.atoms:
        return False
    try:
        mol, heavy, mp = _heavy_mol(m)
        conf2 = Chem.Conformer(mol.GetNumAtoms())
        for i in heavy:
            conf2.SetAtomPosition(mp[i], Point3D(m.atoms[i].u, m.atoms[i].v, 0.0))
        conf2.Set3D(False)
        mol.AddConformer(conf2, assignId=True)
        Chem.AssignChiralTypesFromBondDirs(mol, confId=conf2.GetId(), replaceExistingTags=True)
        # LA GÉOMÉTRIE DES DOUBLES LIAISONS DOIT ÊTRE LUE, ELLE AUSSI.
        #
        # La ligne du dessus ne lit que la chiralité TÉTRAÉDRIQUE, celle des coins et des
        # hachures. Sans la ligne ci-dessous, le cis/trans des doubles liaisons du dessin n'est
        # jamais transmis : ETKDG est alors libre de choisir, et il choisit au hasard. Sur la
        # queue du CAT — trois doubles liaisons trans d'affilée — il en retournait une, la
        # dernière. L'étiquette E/Z, qui se lit sur la 3D, annonçait donc « Z » juste à côté
        # d'un dessin 2D tracé trans : l'annotation contredisait la figure qu'elle annotait.
        #
        # `DetectBondStereochemistry` déduit les directions de liaison des coordonnées 2D ;
        # `AssignStereochemistry` les convertit ensuite en E/Z, qu'ETKDG respecte.
        try:
            Chem.DetectBondStereochemistry(mol, confId=conf2.GetId())
        except Exception:
            pass
        Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
        mh = Chem.AddHs(mol)
        mh.RemoveAllConformers()
        prm = AllChem.ETKDGv3()
        prm.randomSeed = seed
        if AllChem.EmbedMolecule(mh, prm) != 0:
            prm.useRandomCoords = True
            if AllChem.EmbedMolecule(mh, prm) != 0:
                return False
        try:
            AllChem.MMFFOptimizeMolecule(mh, maxIters=500)
        except Exception:
            pass
        pos = mh.GetConformer().GetPositions()
        nh = mol.GetNumAtoms()
        atoms: List[Atom] = []
        for k, i in enumerate(heavy):
            a = m.atoms[i]
            a.x, a.y, a.z = map(float, pos[k])
            atoms.append(a)
        bonds: List[Bond] = []
        old = {}
        for b in m.bonds:
            if b.a in mp and b.b in mp:
                bonds.append(Bond(mp[b.a], mp[b.b], b.order, b.stereo, b.lw))
        for k in range(nh, mh.GetNumAtoms()):
            at = mh.GetAtomWithIdx(k)
            parent = at.GetNeighbors()[0].GetIdx()
            pa = atoms[parent]
            atoms.append(Atom("H", float(pos[k][0]), float(pos[k][1]), float(pos[k][2]), pa.u, pa.v))
            bonds.append(Bond(parent, len(atoms) - 1, 1))
        m.atoms, m.bonds = atoms, bonds
        return True
    except Exception:
        return False


# ---------- shaping (MMFF94 / UFF, temps réel) ----------
class Shaper:
    """Champ de force prêt à l'emploi : on déplace un atome, il entraîne le reste."""

    def __init__(self, m: Molecule, fixed: Iterable[int] = ()):
        self.ok = False
        self.name = ""
        if not HAS_RDKIT or len(m.atoms) < 2:
            return
        try:
            self.mol = to_rdkit(m)
            ff = None
            props = rdForceFieldHelpers.MMFFGetMoleculeProperties(self.mol)
            if props is not None:
                ff = rdForceFieldHelpers.MMFFGetMoleculeForceField(self.mol, props, confId=0)
                self.name = "MMFF94"
            elif rdForceFieldHelpers.UFFHasAllMoleculeParams(self.mol):
                ff = rdForceFieldHelpers.UFFGetMoleculeForceField(self.mol, confId=0)
                self.name = "UFF"
            if ff is None:
                return
            for i in fixed:
                ff.AddFixedPoint(int(i))
            ff.Initialize()
            self.ff = ff
            self.ok = True
        except Exception:
            self.ok = False

    def move(self, idx: int, pos):
        self.mol.GetConformer().SetAtomPosition(int(idx), Point3D(float(pos[0]), float(pos[1]), float(pos[2])))

    def energy(self) -> float:
        try:
            return float(self.ff.CalcEnergy())
        except Exception:
            return float("nan")

    def step(self, m: Molecule, its: int = 25, converge: bool = False) -> bool:
        try:
            self.ff.Initialize()
            if converge:                      # on relance jusqu'à convergence (0 = convergé)
                for _ in range(40):
                    if self.ff.Minimize(maxIts=its) == 0:
                        break
            else:
                self.ff.Minimize(maxIts=its)
            m.set_coords(np.array(self.mol.GetConformer().GetPositions()))
            return True
        except Exception:
            return False


def relax(m: Molecule, fixed: Iterable[int] = (), maxits: int = 300) -> str:
    """Relaxation complète : MMFF94/UFF si possible, sinon ressorts numpy. Renvoie le nom de la méthode."""
    fixed = list(fixed)
    sh = Shaper(m, fixed)
    if sh.ok and sh.step(m, maxits, converge=True):
        return sh.name
    from lilian.chem.relax import np_relax
    np_relax(m, fixed)
    return "ressorts"


# ---------- fichiers ----------
def _from_rdkit(rd, name=""):
    m = Molecule()
    m.name = name
    try:
        Chem.Kekulize(rd, clearAromaticFlags=True)
    except Exception:
        pass
    conf = rd.GetConformer() if rd.GetNumConformers() else None
    is3d = bool(conf and conf.Is3D())
    for at in rd.GetAtoms():
        p = conf.GetAtomPosition(at.GetIdx()) if conf else Point3D(0, 0, 0)
        m.add_atom(at.GetSymbol(), p.x if is3d else 0, p.y if is3d else 0, p.z if is3d else 0,
                   0 if is3d else p.x, 0 if is3d else p.y, at.GetFormalCharge())
    order = {Chem.BondType.SINGLE: 1, Chem.BondType.DOUBLE: 2, Chem.BondType.TRIPLE: 3}
    for b in rd.GetBonds():
        m.add_bond(b.GetBeginAtomIdx(), b.GetEndAtomIdx(), order.get(b.GetBondType(), 1))
    return m, is3d


def bond_orders_from_3d(m: Molecule, charge: int = 0) -> bool:
    """Déduit les liaisons ET LEURS ORDRES de la seule géométrie. True si quelque chose a été posé.

    Un PDB ne porte pas les ordres de liaison, et une perception par distances les met tous à un : un
    cycle aromatique ressortait en hexagone de simples liaisons, une amidine en chaîne plate. On passe
    donc par la perception de RDKit, qui ajuste les ordres aux valences, puis on kékulise — l'éditeur
    2D dessine des traits, pas des cercles d'aromaticité.

    La molécule est supposée NEUTRE par défaut. Un ligand chargé (une amidine protonnée, un
    carboxylate) ne se devine pas d'une géométrie seule ; c'est pourquoi la fenître qui s'en sert
    propose de donner un .sdf de référence quand le résultat ne ressemble pas à ce qu'on attend.
    """
    if not HAS_RDKIT or len(m.atoms) < 2:
        return False
    try:
        from rdkit.Chem import rdDetermineBonds
        bloc = ["%d" % len(m.atoms), m.name or ""]
        for a in m.atoms:
            bloc.append("%-3s %14.8f %14.8f %14.8f" % (a.el, a.x, a.y, a.z))
        rd = Chem.MolFromXYZBlock("\n".join(bloc) + "\n")
        if rd is None or rd.GetNumAtoms() != len(m.atoms):
            return False
        rdDetermineBonds.DetermineBonds(rd, charge=int(charge))
        Chem.Kekulize(rd, clearAromaticFlags=True)
    except Exception:
        return False
    m.bonds = []
    for b in rd.GetBonds():
        m.add_bond(b.GetBeginAtomIdx(), b.GetEndAtomIdx(),
                   {Chem.BondType.DOUBLE: 2, Chem.BondType.TRIPLE: 3}.get(b.GetBondType(), 1))
    for at in rd.GetAtoms():
        m.atoms[at.GetIdx()].charge = at.GetFormalCharge()
    return bool(m.bonds)


def read_molecule(path) -> Molecule:
    from pathlib import Path
    from lilian.chem.xyzio import parse_xyz
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".xyz":
        m = Molecule.from_atoms(parse_xyz(path.read_text(encoding="utf-8", errors="ignore")), path.stem)
        m.path = path
        if HAS_RDKIT:
            try:                                     # ordres de liaison (molécule neutre supposée)
                from rdkit.Chem import rdDetermineBonds
                rd = Chem.MolFromXYZFile(str(path))
                rdDetermineBonds.DetermineBonds(rd, charge=0)
                Chem.Kekulize(rd, clearAromaticFlags=True)
                if rd.GetNumAtoms() == len(m.atoms):
                    m.bonds = []
                    for b in rd.GetBonds():
                        m.add_bond(b.GetBeginAtomIdx(), b.GetEndAtomIdx(),
                                   {Chem.BondType.DOUBLE: 2, Chem.BondType.TRIPLE: 3}.get(b.GetBondType(), 1))
                    for at in rd.GetAtoms():
                        m.atoms[at.GetIdx()].charge = at.GetFormalCharge()
            except Exception:
                pass
            layout_2d(m)
        return m
    if not HAS_RDKIT:
        raise RuntimeError("RDKit est nécessaire pour lire ce format")
    if ext in (".mol", ".sdf"):
        rd = Chem.MolFromMolFile(str(path), removeHs=False, sanitize=False)
        if rd is None and ext == ".sdf":
            rd = next(iter(Chem.SDMolSupplier(str(path), removeHs=False, sanitize=False)), None)
    elif ext == ".pdb":
        rd = Chem.MolFromPDBFile(str(path), removeHs=False, sanitize=False)
    elif ext == ".mol2":
        rd = Chem.MolFromMol2File(str(path), removeHs=False, sanitize=False)
    else:
        raise ValueError(_tr("Format non géré pour l'édition : %s") % ext)
    if rd is None:
        raise ValueError("Fichier illisible")
    try:
        Chem.SanitizeMol(rd)
    except Exception:
        rd.UpdatePropertyCache(strict=False)
    m, is3d = _from_rdkit(rd, path.stem)
    m.path = path
    if is3d:
        layout_2d(m)
    else:                       # fichier 2D : on génère la 3D
        from lilian.chem.edit import adjust_hydrogens
        adjust_hydrogens(m)
        embed_3d_from_2d(m)
    return m


def save_sdf(m: Molecule, path) -> None:
    if not HAS_RDKIT:
        raise RuntimeError("RDKit est nécessaire pour écrire un .sdf")
    mol = to_rdkit(m)
    Chem.MolToMolFile(mol, str(path), kekulize=False)


# ---------- relaxation globale (le vrai « Relax ») ----------
def composantes(m: Molecule) -> List[List[int]]:
    """Indices des atomes groupés par molécule, d'après les liaisons.

    Deux atomes appartiennent à la même molécule s'il existe un chemin de liaisons entre eux. On
    s'en sert pour optimiser chaque molécule à part : voir `optimize`.
    """
    n = len(m.atoms)
    pere = list(range(n))

    def racine(x: int) -> int:
        while pere[x] != x:
            pere[x] = pere[pere[x]]
            x = pere[x]
        return x

    for b in m.bonds:
        if 0 <= b.a < n and 0 <= b.b < n:
            ra, rb = racine(b.a), racine(b.b)
            if ra != rb:
                pere[ra] = rb
    groupes: dict = {}
    for i in range(n):
        groupes.setdefault(racine(i), []).append(i)
    # Dans l'ordre d'apparition : l'ordre des atomes du dessin est conservé au réassemblage.
    return [groupes[k] for k in sorted(groupes, key=lambda r: min(groupes[r]))]


def _sous_molecule(m: Molecule, idx: List[int]):
    """Copie d'un fragment, et la table qui ramène ses indices vers ceux d'origine."""
    import copy
    vers = {i: k for k, i in enumerate(idx)}
    sm = Molecule()
    sm.atoms = [copy.copy(m.atoms[i]) for i in idx]
    sm.bonds = [Bond(vers[b.a], vers[b.b], b.order, b.stereo, b.lw)
                for b in m.bonds if b.a in vers and b.b in vers]
    sm.no_h = getattr(m, "no_h", False)
    return sm, vers


def optimize(m: Molecule, n_conf: int = 16, seed: int = 7, maxits: int = 2000):
    """Relax complet : plusieurs conformères ETKDGv3 depuis le graphe + stéréochimie du 2D, MMFF94 à convergence,
    on garde le plus bas en énergie, puis on le superpose (Kabsch) sur la géométrie actuelle pour que la vue ne saute pas.
    Renvoie (méthode, énergie MMFF en kcal/mol ou None)."""
    # CHAQUE MOLÉCULE EST OPTIMISÉE À PART, PUIS REMISE OÙ ELLE ÉTAIT.
    #
    # C'est indispensable dès qu'il y en a plus d'une. RDKit plonge chaque fragment INDÉPENDAMMENT
    # et les centre tous sur l'origine : avec trois molécules dans le dessin, on en récupérait trois
    # superposées au même endroit, chacune juste mais l'ensemble sans aucun sens. La superposition
    # finale n'y changeait rien, puisqu'elle alignait le paquet entier d'un bloc.
    #
    # Traitées une par une, chacune est relaxée pour elle-même puis replacée sur SA position de
    # départ. Les géométries sont les mêmes qu'avec une molécule seule, et l'arrangement des
    # molécules entre elles — qui est souvent tout le propos du dessin — est conservé.
    if HAS_RDKIT and len(m.atoms) > 1:
        comps = composantes(m)
        if len(comps) > 1:
            return _optimiser_fragments(m, comps, n_conf, seed, maxits)
    if HAS_RDKIT and 1 < len(m.atoms) <= 200:
        try:
            mol, heavy, mp = _heavy_mol(m)
            conf2 = Chem.Conformer(mol.GetNumAtoms())
            for i in heavy:
                conf2.SetAtomPosition(mp[i], Point3D(m.atoms[i].u, m.atoms[i].v, 0.0))
            conf2.Set3D(False)
            mol.AddConformer(conf2, assignId=True)
            Chem.AssignChiralTypesFromBondDirs(mol, confId=conf2.GetId(), replaceExistingTags=True)
            Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
            mh = Chem.AddHs(mol)
            mh.RemoveAllConformers()
            prm = AllChem.ETKDGv3()
            prm.randomSeed = seed
            ids = list(AllChem.EmbedMultipleConfs(mh, numConfs=n_conf, params=prm))
            if not ids:
                prm.useRandomCoords = True
                ids = list(AllChem.EmbedMultipleConfs(mh, numConfs=n_conf, params=prm))
            if ids:
                try:
                    res = AllChem.MMFFOptimizeMoleculeConfs(mh, maxIters=maxits, numThreads=0)
                    method = "MMFF94"
                except Exception:
                    res = AllChem.UFFOptimizeMoleculeConfs(mh, maxIters=maxits, numThreads=0)
                    method = "UFF"
                best = min(range(len(ids)), key=lambda k: res[k][1])
                pos = mh.GetConformer(ids[best]).GetPositions()
                nh = mol.GetNumAtoms()
                # superposition sur la géométrie actuelle (atomes lourds)
                from lilian.chem.geom import kabsch
                cur = np.array([[m.atoms[i].x, m.atoms[i].y, m.atoms[i].z] for i in heavy])
                R, t = kabsch(pos[:nh], cur)
                pos = pos @ R.T + t
                atoms: List[Atom] = []
                for k, i in enumerate(heavy):
                    a = m.atoms[i]
                    a.x, a.y, a.z = map(float, pos[k])
                    atoms.append(a)
                bonds: List[Bond] = [Bond(mp[b.a], mp[b.b], b.order, b.stereo, b.lw)
                                     for b in m.bonds if b.a in mp and b.b in mp]
                for k in range(nh, mh.GetNumAtoms()):
                    parent = mh.GetAtomWithIdx(k).GetNeighbors()[0].GetIdx()
                    pa = atoms[parent]
                    atoms.append(Atom("H", float(pos[k][0]), float(pos[k][1]), float(pos[k][2]), pa.u, pa.v))
                    bonds.append(Bond(parent, len(atoms) - 1, 1))
                m.atoms, m.bonds = atoms, bonds
                m.no_h = False
                return method, float(res[best][1])
        except Exception:
            pass
    return relax(m, maxits=maxits), None


def _optimiser_fragments(m: Molecule, comps: List[List[int]], n_conf: int, seed: int, maxits: int):
    """Optimise chaque molécule séparément et réassemble le dessin.

    L'énergie rendue est la SOMME des énergies des fragments : c'est l'énergie interne du dessin,
    sans les interactions entre molécules, que le champ de force n'a pas calculées ici. La méthode
    rendue est celle employée pour le premier fragment qui en a rendu une.
    """
    methodes, total, vu_energie = [], 0.0, False
    atomes: List[Atom] = []
    liaisons: List[Bond] = []
    for idx in comps:
        sm, _vers = _sous_molecule(m, idx)
        if len(sm.atoms) > 1:
            meth, e = optimize(sm, n_conf=n_conf, seed=seed, maxits=maxits)
            methodes.append(meth)
            if e is not None:
                total += float(e)
                vu_energie = True
        # Un atome seul n'a rien à relaxer : on le garde exactement où il est.
        base = len(atomes)
        atomes.extend(sm.atoms)
        liaisons.extend(Bond(base + b.a, base + b.b, b.order, b.stereo, b.lw) for b in sm.bonds)
    m.atoms, m.bonds = atomes, liaisons
    m.no_h = False
    bonnes = [x for x in methodes if x]
    return (bonnes[0] if bonnes else "aucune"), (total if vu_energie else None)


# ---------- SMILES -> molécule ----------
def from_smiles(smi: str) -> Molecule:
    """Dessin 2D (RDKit) + coins/hachures pour la stéréochimie, H ajoutés, puis 3D ETKDGv3."""
    if not HAS_RDKIT:
        raise RuntimeError("RDKit est nécessaire pour lire un SMILES")
    mol = Chem.MolFromSmiles(smi.strip())
    if mol is None:
        raise ValueError("SMILES invalide")
    Chem.Kekulize(mol, clearAromaticFlags=True)
    rdDepictor.Compute2DCoords(mol)
    conf = mol.GetConformer()
    try:
        Chem.WedgeMolBonds(mol, conf)
    except Exception:
        pass
    m = Molecule()
    for at in mol.GetAtoms():
        p = conf.GetAtomPosition(at.GetIdx())
        a = Atom(at.GetSymbol(), 0.0, 0.0, 0.0, float(p.x), float(p.y), at.GetFormalCharge())
        a.radical = at.GetNumRadicalElectrons()
        m.atoms.append(a)
    order = {Chem.BondType.SINGLE: 1, Chem.BondType.DOUBLE: 2, Chem.BondType.TRIPLE: 3}
    for b in mol.GetBonds():
        st = 0
        if b.GetBondDir() == Chem.BondDir.BEGINWEDGE:
            st = 1
        elif b.GetBondDir() == Chem.BondDir.BEGINDASH:
            st = 2
        m.bonds.append(Bond(b.GetBeginAtomIdx(), b.GetEndAtomIdx(), order.get(b.GetBondType(), 1), st))
    # coordonnées 3D provisoires = 2D à plat, puis H, puis vrai plongement 3D
    for a in m.atoms:
        a.x, a.y = a.u, a.v
    from lilian.chem.edit import adjust_hydrogens
    adjust_hydrogens(m)
    if not embed_3d_from_2d(m):
        relax(m, maxits=500)
    return m


def append_molecule(m: Molecule, new: Molecule, gap_2d: float = 4.5, gap_3d: float = 4.0):
    """Ajoute `new` à `m` (sans rien supprimer) : décalée à droite en 2D comme en 3D."""
    if not new.atoms:
        return
    base = len(m.atoms)
    du = dx = 0.0
    if m.atoms:
        heavy = [a for a in m.atoms if a.el != "H"] or m.atoms
        # H₂ n'a aucun atome lourd : sans ce repli, ajouter du dihydrogène levait une exception sur un min() vide.
        new_heavy = [a for a in new.atoms if a.el != "H"] or new.atoms
        du = max(a.u for a in heavy) + gap_2d - min(a.u for a in new_heavy)
        dx = max(a.x for a in m.atoms) + gap_3d - min(a.x for a in new.atoms)
    for a in new.atoms:
        a.u += du
        a.x += dx
    m.atoms.extend(new.atoms)
    for b in new.bonds:
        b.a += base
        b.b += base
        m.bonds.append(b)


# ---------- SMILES, descripteurs ----------
def _chiral_heavy(m: Molecule):
    mol, heavy, mp = _heavy_mol(m)
    conf2 = Chem.Conformer(mol.GetNumAtoms())
    for i in heavy:
        conf2.SetAtomPosition(mp[i], Point3D(m.atoms[i].u, m.atoms[i].v, 0.0))
    conf2.Set3D(False)
    mol.AddConformer(conf2, assignId=True)
    Chem.AssignChiralTypesFromBondDirs(mol, confId=conf2.GetId(), replaceExistingTags=True)
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
    Chem.AssignStereochemistry(mol, cleanIt=True, force=True)
    return mol


def smiles(m: Molecule) -> str:
    if not HAS_RDKIT or not any(a.el != "H" for a in m.atoms):
        return ""
    return Chem.MolToSmiles(_chiral_heavy(m), isomericSmiles=True)


def descriptors(m: Molecule) -> Dict[str, float]:
    """logP (Wildman–Crippen), MR, TPSA, masse… sur la molécule des atomes lourds (H comptés)."""
    from rdkit.Chem import Crippen, Descriptors, Lipinski, rdMolDescriptors
    mol = _chiral_heavy(m)
    return {
        "logP": Crippen.MolLogP(mol), "MR": Crippen.MolMR(mol), "TPSA": rdMolDescriptors.CalcTPSA(mol),
        "MW": Descriptors.MolWt(mol), "mass": Descriptors.ExactMolWt(mol),
        "HBD": Lipinski.NumHDonors(mol), "HBA": Lipinski.NumHAcceptors(mol),
        "rotb": Lipinski.NumRotatableBonds(mol),
    }


# ---------- PAINS et configuration stéréo ----------
def pains(m: Molecule) -> List[tuple]:
    """Filtres PAINS (A, B, C : Baell & Holloway) : [(nom du motif, [indices d'atomes du modèle])]."""
    if not HAS_RDKIT:
        raise RuntimeError("RDKit est nécessaire pour détecter les PAINS")
    from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams
    params = FilterCatalogParams()
    params.AddCatalog(FilterCatalogParams.FilterCatalogs.PAINS)
    cat = FilterCatalog(params)
    mol, heavy, mp = _heavy_mol(m)
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
        Chem.GetSymmSSSR(mol)
    out = []
    for entry in cat.GetMatches(mol):
        atoms = set()
        for fm in entry.GetFilterMatches(mol):
            for _q, k in fm.atomPairs:
                atoms.add(heavy[k])
        out.append((entry.GetDescription(), sorted(atoms)))
    return out


def basculer_centre(m: Molecule, idx: int) -> bool:
    """Bascule la configuration du centre `idx` : R devient S, et inversement.

    Un dessin à plat ne fixe pas la configuration, et quand une liaison en coin la fixe, c'est
    souvent l'autre énantiomère que l'on voulait. Le seul recours était d'effacer la liaison et de
    la redessiner dans l'autre sens, en espérant que la 3D suive.

    MÉTHODE. On ne retourne pas les coordonnées à la main : échanger deux voisins donne des
    longueurs de liaison fausses, et refléter la molécule entière basculerait TOUS les centres. On
    inverse l'étiquette chirale du seul atome visé, puis on redemande une géométrie cohérente avec
    ce nouveau choix. Le reste de la molécule n'est pas touché autrement que par cette cohérence.
    """
    if not HAS_RDKIT or not (0 <= idx < len(m.atoms)):
        return False
    try:
        from rdkit.Chem import AllChem
        mol = to_rdkit(m)
        Chem.AssignStereochemistryFrom3D(mol)
        rw = Chem.RWMol(mol)
        a = rw.GetAtomWithIdx(int(idx))
        tag = a.GetChiralTag()
        if tag == Chem.ChiralType.CHI_TETRAHEDRAL_CW:
            a.SetChiralTag(Chem.ChiralType.CHI_TETRAHEDRAL_CCW)
        elif tag == Chem.ChiralType.CHI_TETRAHEDRAL_CCW:
            a.SetChiralTag(Chem.ChiralType.CHI_TETRAHEDRAL_CW)
        else:
            return False                 # pas un centre dont la configuration soit fixée
        neuf = rw.GetMol()
        Chem.SanitizeMol(neuf)
        if AllChem.EmbedMolecule(neuf, randomSeed=1) != 0:
            return False
        try:
            AllChem.MMFFOptimizeMolecule(neuf)
        except Exception:
            pass
        conf = neuf.GetConformer()
        if conf.GetNumAtoms() != len(m.atoms):
            return False
    except Exception:
        return False
    # Les coordonnées sont posées seulement maintenant : si quoi que ce soit a échoué plus haut, la
    # molécule du chercheur est restée intacte.
    for i in range(len(m.atoms)):
        pos = conf.GetAtomPosition(i)
        m.atoms[i].x, m.atoms[i].y, m.atoms[i].z = float(pos.x), float(pos.y), float(pos.z)
    return True


def basculer_double_liaison(m: Molecule, a: int, b: int) -> bool:
    """Bascule une double liaison : E devient Z, et inversement."""
    if not HAS_RDKIT:
        return False
    try:
        from rdkit.Chem import AllChem
        mol = to_rdkit(m)
        Chem.AssignStereochemistryFrom3D(mol)
        rw = Chem.RWMol(mol)
        liaison = rw.GetBondBetweenAtoms(int(a), int(b))
        if liaison is None or liaison.GetStereo() not in (Chem.BondStereo.STEREOE,
                                                          Chem.BondStereo.STEREOZ):
            return False
        liaison.SetStereo(Chem.BondStereo.STEREOZ
                          if liaison.GetStereo() == Chem.BondStereo.STEREOE
                          else Chem.BondStereo.STEREOE)
        neuf = rw.GetMol()
        Chem.SanitizeMol(neuf)
        if AllChem.EmbedMolecule(neuf, randomSeed=1) != 0:
            return False
        try:
            AllChem.MMFFOptimizeMolecule(neuf)
        except Exception:
            pass
        conf = neuf.GetConformer()
        if conf.GetNumAtoms() != len(m.atoms):
            return False
    except Exception:
        return False
    for i in range(len(m.atoms)):
        pos = conf.GetAtomPosition(i)
        m.atoms[i].x, m.atoms[i].y, m.atoms[i].z = float(pos.x), float(pos.y), float(pos.z)
    return True


def stereo_labels(m: Molecule):
    """Configurations déduites de la 3D : ({atome: 'R'|'S'}, {(a, b): 'E'|'Z'}, {atomes non définis}).

    Le troisième élément est l'apport important : les carbones ASYMÉTRIQUES DONT LE DESSIN NE DIT PAS
    lequel des deux énantiomères on veut. Ils sont très fréquents — toute molécule dessinée à plat en a —
    et jusqu'ici rien ne s'affichait pour eux. On croyait la fonction en panne alors qu'elle disait la
    vérité : il n'y a pas de configuration à montrer tant qu'aucune liaison en coin ne la fixe. Les
    signaler d'un « ? » dit la différence entre « pas de centre » et « centre non précisé ».
    """
    if not HAS_RDKIT or len(m.atoms) < 3:
        return {}, {}, set()
    mol = to_rdkit(m)
    try:
        Chem.AssignStereochemistryFrom3D(mol)
    except Exception:
        return {}, {}, _unassigned(mol)
    atoms, bonds = {}, {}
    for a in mol.GetAtoms():
        if a.HasProp("_CIPCode"):
            atoms[a.GetIdx()] = a.GetProp("_CIPCode")
    for b in mol.GetBonds():
        st = b.GetStereo()
        if st == Chem.BondStereo.STEREOE:
            bonds[(b.GetBeginAtomIdx(), b.GetEndAtomIdx())] = "E"
        elif st == Chem.BondStereo.STEREOZ:
            bonds[(b.GetBeginAtomIdx(), b.GetEndAtomIdx())] = "Z"
    try:                                   # algorithme CIP « nouvelle génération » s'il est disponible (plus exact)
        from rdkit.Chem import rdCIPLabeler
        rdCIPLabeler.AssignCIPLabels(mol)
        for a in mol.GetAtoms():
            if a.HasProp("_CIPCode"):
                atoms[a.GetIdx()] = a.GetProp("_CIPCode")
        for b in mol.GetBonds():
            if b.HasProp("_CIPCode") and b.GetProp("_CIPCode") in ("E", "Z"):
                bonds[(b.GetBeginAtomIdx(), b.GetEndAtomIdx())] = b.GetProp("_CIPCode")
    except Exception:
        pass
    undefined = {i for i in _unassigned(mol) if i not in atoms}
    return atoms, bonds, undefined


def _unassigned(mol) -> set:
    """Atomes qui SONT des centres stéréogènes mais dont la configuration n'est pas fixée."""
    try:
        from rdkit.Chem import FindMolChiralCenters
        found = FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False)
        return {int(i) for i, lab in found if lab in ("?", None, "")}
    except Exception:
        return set()


# ---------- protonation selon le pH ----------
# (nom, SMARTS, position de l'atome qui porte/perd le proton dans le motif, type, pKa typique)
PKA_RULES = [
    ("acide sulfonique", "[SX4](=O)(=O)[OX2H1,OX1H0-]", 3, "acid", -1.5),
    ("acide phosphorique/phosphonique", "[PX4](=O)[OX2H1,OX1H0-]", 2, "acid", 2.0),
    ("acide carboxylique", "[CX3](=O)[OX2H1,OX1H0-]", 2, "acid", 4.5),
    ("phénol", "[c][OX2H1,OX1H0-]", 1, "acid", 10.0),
    ("thiol", "[CX4][SX2H1,SX1H0-]", 1, "acid", 10.0),
    ("guanidine", "[NX3]C(=[NX2,NX3+;!$(N-C=O)])[NX3]", 2, "base", 12.5),
    ("amidine", "[#6][CX3](=[NX2,NX3+;!$(N-C=O)])[NX3;!$(N-C=O)]", 2, "base", 12.0),
    ("imidazole", "[nX2,nX3+;r5]1:c:[nX3]:c:c1", 0, "base", 7.0),
    ("pyridine", "[nX2,nX3+;r6]", 0, "base", 5.2),
    ("amine aliphatique",
     "[$([NX3;!$(N-[!#6;!#1]);!$(N-C=[O,S,N]);!$(N-a);!$(N-C#N);!$(N=*);!$(N#*)]),"
     "$([NX4+;!H0;!$(N~[!#6;!#1])])]", 0, "base", 10.0),
    ("aniline", "[$([NX3;$(N-a);!$(N-C=[O,S,N]);!$(N-S)]),$([NX4+;$(N-a);!H0])]", 0, "base", 4.6),
]


def protonate_ph(m: Molecule, ph: float) -> List[str]:
    """Met chaque groupe ionisable dans son état majoritaire à ce pH (seuil net : pH vs pKa typique)."""
    if not HAS_RDKIT or not m.atoms:
        return []
    from lilian.chem.edit import adjust_hydrogens
    mol, heavy, mp = _heavy_mol(m)
    try:
        Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
        Chem.GetSymmSSSR(mol)
    done, log = set(), []
    for name, sma, pos, kind, pka in PKA_RULES:
        patt = Chem.MolFromSmarts(sma)
        if patt is None:
            continue
        for match in mol.GetSubstructMatches(patt):
            ai = heavy[match[pos]]
            if ai in done:
                continue
            a = m.atoms[ai]
            done.add(ai)
            if kind == "acid":
                want = -1 if ph > pka else 0
            else:
                want = 1 if ph < pka else 0
            if a.charge == want:
                continue
            if kind == "acid" and a.charge in (0, -1):
                a.charge = want
            elif kind == "base" and a.charge in (0, 1):
                a.charge = want
            else:
                continue
            adjust_hydrogens(m, [a])
            log.append(f"{name} (pKa≈{pka:g}) → {'chargé' if want else 'neutre'}")
    return log
