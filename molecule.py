"""Modèle moléculaire partagé par les vues 3D et 2D (une seule source de vérité).

Chaque atome porte ses coordonnées 3D (x,y,z) ET 2D (u,v) : modifier l'un n'écrase pas l'autre,
c'est ce qui permet la synchronisation en direct sans déplacer l'existant.
"""
import copy
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

import numpy as np

from lilian.chem import elements as E

Atom3 = Tuple[str, float, float, float]


@dataclass(eq=False)
class Atom:
    el: str
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    u: float = 0.0       # 2D (unités ≈ Å, liaison C-C ≈ 1,5)
    v: float = 0.0
    charge: int = 0
    radical: int = 0               # électrons célibataires
    lp: int = 0                    # doublets non liants affichés (2D)
    color: Optional[tuple] = None  # couleur 2D (None = noir)
    fs: float = 0.0                # taille de police 2D (0 = défaut)
    note: str = ""                 # texte affiché à côté de l'atome (charges, déplacements RMN…)
    note_color: Optional[tuple] = None   # couleur de la note (confiance RMN…)
    col3: Optional[tuple] = None   # couleur 3D imposée à CET atome (None = couleur de l'élément)
    r3: Optional[float] = None     # rayon 3D imposé en Å (None = celui du style)
    extra_h: int = 0               # hydrogènes AJOUTÉS EXPRÈS au-delà de la valence usuelle

    def pos3(self):
        return np.array([self.x, self.y, self.z])


@dataclass(eq=False)
class Bond:
    a: int
    b: int
    order: int = 1       # 1, 2, 3
    stereo: int = 0      # 0 rien, 1 coin plein (de a vers b), 2 hachuré
    lw: float = 0.0      # épaisseur 2D (0 = défaut)
    sclick: int = 0      # étape du cycle coin/hachure (1 = posé, 2 = inversé)

    def other(self, i):
        return self.b if i == self.a else self.a


class Molecule:
    def __init__(self):
        self.atoms: List[Atom] = []
        self.bonds: List[Bond] = []
        self.name = ""
        self.path = None
        self._undo: List[tuple] = []
        self._redo: List[tuple] = []
        self.listeners: List[Callable[[str], None]] = []   # appelé avec "geom" ou "topo"
        self.volumes = []                                   # surfaces/orbitales (étapes suivantes)
        self.no_h = False                                   # True = H explicites retirés (mode « sans H »)
        # True (par défaut) : les H manquants sont complétés d'après la valence à chaque modification. Mis à
        # False, la molécule garde exactement les atomes posés — nécessaire pour dessiner une espèce dont la
        # valence n'est pas celle du tableau : HO⁻ sans charge saisie, un radical, un intermédiaire.
        self.auto_h = True
        self.locked = False                                 # structure verrouillée (après une optimisation)
        self.charges: dict = {}                             # {"Mulliken": [...], "CM5": [...]} du dernier calcul
        self.flag_atoms: set = set()                        # atomes mis en évidence (PAINS…) — non annulable
        self.shapes: list = []                              # flèches, signes, traits libres (2D)

    # ---- copie ----
    def __deepcopy__(self, memo):
        """Copie profonde SANS les auditeurs.

        `listeners` contient des méthodes liées de l'interface — la fenêtre principale, une vue 3D. Les
        copier entraînerait toute l'interface dans la copie, ce que `deepcopy` refuse net :
        « cannot pickle 'MainWindow' object ». Et sémantiquement, un auditeur surveille UNE molécule :
        une copie est une autre molécule, que personne ne regarde encore. C'est à celui qui la reçoit de
        s'y abonner s'il le souhaite.
        """
        import copy as _copy
        clone = Molecule.__new__(Molecule)
        memo[id(self)] = clone
        for key, val in self.__dict__.items():
            if key == "listeners":
                clone.listeners = []
                continue
            try:
                setattr(clone, key, _copy.deepcopy(val, memo))
            except Exception:
                # Un attribut non copiable ne doit pas faire perdre la molécule : on le passe à côté
                # plutôt que de laisser remonter une exception au milieu d'un affichage.
                setattr(clone, key, val)
        return clone

    # ---- notification ----
    def changed(self, kind: str = "topo", source=None):
        for cb in list(self.listeners):
            cb(kind)

    def set_locked(self, v: bool):
        if self.locked != bool(v):
            self.locked = bool(v)
            self.changed("lock")

    # ---- historique ----
    def _snap(self):
        return (copy.deepcopy(self.atoms), copy.deepcopy(self.bonds), copy.deepcopy(self.shapes), self.no_h)

    def push_undo(self):
        self._undo.append(self._snap())
        if len(self._undo) > 200:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self):
        if not self._undo:
            return
        self._redo.append(self._snap())
        self.atoms, self.bonds, self.shapes, self.no_h = self._undo.pop()
        self.changed("topo")

    def redo(self):
        if not self._redo:
            return
        self._undo.append(self._snap())
        self.atoms, self.bonds, self.shapes, self.no_h = self._redo.pop()
        self.changed("topo")

    # ---- édition ----
    def add_atom(self, el: str, x=0.0, y=0.0, z=0.0, u=0.0, v=0.0, charge=0) -> int:
        self.atoms.append(Atom(el, x, y, z, u, v, charge))
        return len(self.atoms) - 1

    def bond_between(self, i: int, j: int) -> Optional[Bond]:
        for b in self.bonds:
            if (b.a == i and b.b == j) or (b.a == j and b.b == i):
                return b
        return None

    def add_bond(self, i: int, j: int, order: int = 1, stereo: int = 0) -> Optional[Bond]:
        if i == j:
            return None
        b = self.bond_between(i, j)
        if b:
            return b
        b = Bond(i, j, order, stereo)
        self.bonds.append(b)
        return b

    def remove_atoms(self, idx):
        dead = set(idx)
        if not dead:
            return
        remap, k = {}, 0
        for i in range(len(self.atoms)):
            if i not in dead:
                remap[i] = k
                k += 1
        self.atoms = [a for i, a in enumerate(self.atoms) if i not in dead]
        nb = []
        for b in self.bonds:
            if b.a in remap and b.b in remap:
                b.a, b.b = remap[b.a], remap[b.b]
                nb.append(b)
        self.bonds = nb

    def remove_bond(self, b: Bond):
        if b in self.bonds:
            self.bonds.remove(b)

    def neighbors(self, i: int) -> List[int]:
        return [b.other(i) for b in self.bonds if b.a == i or b.b == i]

    def bonds_of(self, i: int) -> List[Bond]:
        return [b for b in self.bonds if b.a == i or b.b == i]

    def valence_used(self, i: int) -> int:
        return sum(min(b.order, 3) for b in self.bonds_of(i))

    def n_h(self, i: int) -> int:
        return sum(1 for j in self.neighbors(i) if self.atoms[j].el == "H")

    def component(self, i: int) -> set:
        """Fragment (composante connexe) contenant l'atome i."""
        seen, todo = {i}, [i]
        while todo:
            k = todo.pop()
            for j in self.neighbors(k):
                if j not in seen:
                    seen.add(j)
                    todo.append(j)
        return seen

    # ---- géométrie ----
    def coords(self) -> np.ndarray:
        return np.array([[a.x, a.y, a.z] for a in self.atoms], dtype=float).reshape(-1, 3)

    def set_coords(self, xyz: np.ndarray):
        for a, p in zip(self.atoms, xyz):
            a.x, a.y, a.z = float(p[0]), float(p[1]), float(p[2])

    def coords2d(self) -> np.ndarray:
        return np.array([[a.u, a.v] for a in self.atoms], dtype=float).reshape(-1, 2)

    def center(self) -> np.ndarray:
        c = self.coords()
        return c.mean(axis=0) if len(c) else np.zeros(3)

    def radius(self) -> float:
        c = self.coords()
        if len(c) == 0:
            return 3.0
        return float(np.linalg.norm(c - c.mean(axis=0), axis=1).max()) + 1.5

    # ---- construction depuis des atomes nus (xyz) ----
    @classmethod
    def from_atoms(cls, atoms: List[Atom3], name: str = "") -> "Molecule":
        m = cls()
        m.name = name
        for el, x, y, z in atoms:
            m.add_atom(el, x, y, z)
        m.perceive_bonds()
        m.layout_2d_simple()
        return m

    def perceive_bonds(self, tol: float = 0.45):
        """Liaisons par distance (rayons covalents + tolérance), ordre 1 par défaut."""
        self.bonds = []
        n = len(self.atoms)
        if n < 2:
            return
        xyz = self.coords()
        rad = np.array([E.cov(a.el) for a in self.atoms])
        d = np.linalg.norm(xyz[:, None, :] - xyz[None, :, :], axis=2)
        lim = rad[:, None] + rad[None, :] + tol
        for i in range(n):
            for j in range(i + 1, n):
                if 0.4 < d[i, j] < lim[i, j]:
                    if self.atoms[i].el == "H" and self.atoms[j].el == "H":
                        continue
                    self.bonds.append(Bond(i, j, 1))

    def layout_2d_simple(self):
        """Dépliage 2D de secours (sans RDKit) : projection PCA des coordonnées 3D."""
        xyz = self.coords()
        if len(xyz) == 0:
            return
        c = xyz - xyz.mean(axis=0)
        if len(xyz) >= 3:
            _, _, vt = np.linalg.svd(c, full_matrices=False)
            p = c @ vt[:2].T
        else:
            p = np.c_[c[:, 0], c[:, 1]] if len(xyz) else np.zeros((0, 2))
        s = 1.0            # unités 2D = Å (liaison ≈ 1,5)
        for a, q in zip(self.atoms, p):
            a.u, a.v = float(q[0] * s), float(-q[1] * s)

    def formula(self) -> str:
        from collections import Counter
        c = Counter(a.el for a in self.atoms)
        order = (["C"] if "C" in c else []) + (["H"] if "H" in c else []) + sorted(k for k in c if k not in ("C", "H"))
        return "".join(k + (str(c[k]) if c[k] > 1 else "") for k in order)
