"""Opérations d'édition communes aux vues 2D et 3D (sans RDKit : testables partout).

Principe : le modèle contient toujours des H explicites. Après chaque édition on ajuste les H
(on retire l'excès, on complète le manque) pour que 2D et 3D restent cohérents.
"""
import math
from typing import List, Optional, Sequence

import numpy as np

from lilian.chem import elements as E
from lilian.chem.molecule import Atom, Bond, Molecule

BL2D = 1.5     # longueur de liaison en 2D


def target_valence(el: str, charge: int) -> Optional[int]:
    base = E.VALENCE.get(el)
    if base is None:
        return None
    if el in ("N", "P", "O", "S", "Se"):
        return base + charge
    if el in ("F", "Cl", "Br", "I", "At"):
        # Les halogènes tombaient dans le cas général et gardaient la valence 1 QUELLE QUE SOIT la charge :
        # dessiner un chlorure Cl⁻ lui faisait aussitôt porter un hydrogène, et on obtenait HCl. Comme pour
        # l'oxygène et l'azote, un doublet supplémentaire retire une liaison : Cl⁻ n'en fait aucune, et un
        # halogène chargé positivement (ion halonium, iode hypervalent) en fait une de plus.
        return max(0, base + charge)
    if el in ("C", "Si"):
        return base - abs(charge)
    if el == "B":
        return base - charge
    if el == "H":
        return max(0, base - abs(charge))              # H⁻ et H⁺ ne portent rien
    return base


def bond_length(a: str, b: str) -> float:
    pair = {a, b}
    if pair == {"C", "H"}:
        return 1.09
    if pair == {"N", "H"}:
        return 1.01
    if pair == {"O", "H"}:
        return 0.96
    return E.cov(a) + E.cov(b)


def _unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def _perp(v):
    v = _unit(v)
    ref = np.array([1.0, 0, 0]) if abs(v[0]) < 0.9 else np.array([0, 1.0, 0])
    return _unit(np.cross(v, ref))


def hybridization_angle(m: Molecule, i: int) -> float:
    orders = [b.order for b in m.bonds_of(i)]
    if 3 in orders or orders.count(2) >= 2:
        return 180.0
    if 2 in orders:
        return 120.0
    return 109.47


def free_directions(m: Molecule, i: int, k: int) -> List[np.ndarray]:
    """k directions libres autour de l'atome i (géométrie selon l'hybridation)."""
    p = m.atoms[i].pos3()
    nb = [_unit(m.atoms[j].pos3() - p) for j in m.neighbors(i) if np.linalg.norm(m.atoms[j].pos3() - p) > 1e-6]
    ang = hybridization_angle(m, i)
    out: List[np.ndarray] = []
    if not nb:
        tet = [np.array(v, float) / math.sqrt(3) for v in ((1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))]
        return tet[:k]
    if len(nb) == 1:
        a = nb[0]
        e1 = _perp(a)
        e2 = np.cross(a, e1)
        th = math.radians(180 - ang) if ang < 179 else 0.0
        if ang >= 179:
            return [-a][:k]
        az = (0, 180) if abs(ang - 120) < 1 else (0, 120, 240)
        for t in az[:k]:
            r = math.radians(t)
            out.append(_unit(-a * math.cos(th) * -1 * -1 + 0) if False else
                       _unit(a * math.cos(math.radians(ang)) + math.sin(math.radians(ang)) * (math.cos(r) * e1 + math.sin(r) * e2)))
        return out
    if len(nb) == 2:
        bis = _unit(-(nb[0] + nb[1]))
        nrm = np.cross(nb[0], nb[1])
        nrm = _perp(bis) if np.linalg.norm(nrm) < 1e-6 else _unit(nrm)
        if k == 1:
            if ang < 115 and abs(np.dot(nb[0], nb[1]) + 1) > 1e-3:   # sp3 : une position hors plan
                return [_unit(bis * math.cos(math.radians(54.7)) + nrm * math.sin(math.radians(54.7)))]
            return [bis]
        al = math.radians(54.7)
        return [_unit(bis * math.cos(al) + s * nrm * math.sin(al)) for s in (1, -1)][:k]
    if len(nb) == 3:
        d = -(nb[0] + nb[1] + nb[2])
        if np.linalg.norm(d) < 1e-3:
            d = np.cross(nb[0] - nb[1], nb[0] - nb[2])
        return [_unit(d)]
    return out


def implicit_h(m: Molecule, i: int) -> int:
    """Nombre de H à afficher : explicites, ou calculés par la valence en mode « sans H »."""
    if not m.no_h:
        return m.n_h(i)
    a = m.atoms[i]
    tv = target_valence(a.el, a.charge)
    if tv is None:
        return 0
    return max(0, tv + int(getattr(a, "extra_h", 0) or 0) - m.valence_used(i) - a.radical)


def remove_all_h(m: Molecule):
    m.remove_atoms([i for i, a in enumerate(m.atoms) if a.el == "H"])
    m.no_h = True


def add_all_h(m: Molecule):
    m.no_h = False
    adjust_hydrogens(m)


def adjust_hydrogens(m: Molecule, atoms: Optional[Sequence[Atom]] = None) -> List[Atom]:
    """Retire les H en trop et ajoute les H manquants. Renvoie les nouveaux atomes H."""
    if m.no_h or not getattr(m, "auto_h", True):
        return []
    # UN HYDROGÈNE ISOLÉ EST UNE CIBLE, UN HYDROGÈNE LIÉ N'EN EST PAS UNE.
    #
    # Les H étaient tous écartés, ce qui est juste tant qu'ils sont accrochés à quelque chose :
    # leur valence est déjà satisfaite par cette liaison, et les compléter n'aurait pas de sens.
    # Mais un H posé seul n'a aucune liaison et une valence libre : c'est le dihydrogène qu'on est
    # en train de dessiner. L'écarter rendait H₂ impossible à obtenir par la complétion, alors que
    # c'est la molécule la plus simple qui soit.
    def _a_completer(a):
        if a not in m.atoms:
            return False
        if a.el != "H":
            return True
        return not m.neighbors(m.atoms.index(a))

    targets = [a for a in (atoms if atoms is not None else list(m.atoms)) if _a_completer(a)]
    # 1) excès
    dead = []
    for a in targets:
        i = m.atoms.index(a)
        tv = target_valence(a.el, a.charge)
        if tv is None:
            continue
        # Les hydrogènes demandés expressément ne sont PAS retirés : le chercheur décide, le logiciel
        # suit. Sans cela, un H ajouté à la main sur un azote déjà à quatre liaisons était effacé dans la
        # foulée par le complément automatique, et le geste semblait sans effet.
        tv += int(getattr(a, "extra_h", 0) or 0)
        need = tv - m.valence_used(i) - a.radical
        hs = [j for j in m.neighbors(i) if m.atoms[j].el == "H"]
        while need < 0 and hs:
            dead.append(hs.pop())
            need += 1
    if dead:
        keep_targets = targets
        m.remove_atoms(dead)
        targets = [a for a in keep_targets if a in m.atoms]
    # 2) manque
    added: List[Atom] = []
    for a in targets:
        i = m.atoms.index(a)
        tv = target_valence(a.el, a.charge)
        if tv is None:
            continue
        tv += int(getattr(a, "extra_h", 0) or 0)      # hydrogènes demandés expressément
        need = tv - m.valence_used(i) - a.radical
        if need <= 0:
            continue
        dirs = free_directions(m, i, need)
        # compléter si l'hybridation donne moins de directions que de H
        while len(dirs) < need:
            dirs.append(_unit(np.random.default_rng(i + len(dirs)).normal(size=3)))
        for d in dirs[:need]:
            p = a.pos3() + d * bond_length(a.el, "H")
            h = Atom("H", float(p[0]), float(p[1]), float(p[2]), a.u, a.v)
            m.atoms.append(h)
            m.bonds.append(Bond(i, len(m.atoms) - 1, 1))
            added.append(h)
    return added


def free_angle_2d(m: Molecule, i: int) -> float:
    a = m.atoms[i]
    angs = sorted(math.atan2(m.atoms[j].v - a.v, m.atoms[j].u - a.u)
                  for j in m.neighbors(i) if m.atoms[j].el != "H" and
                  (m.atoms[j].u != a.u or m.atoms[j].v != a.v))
    if not angs:
        return math.radians(-30)
    if len(angs) == 1:
        return angs[0] + math.radians(120)
    gaps = [((angs[(k + 1) % len(angs)] - angs[k]) % (2 * math.pi), angs[k]) for k in range(len(angs))]
    g, start = max(gaps)
    return start + g / 2


def attach_atom(m: Molecule, parent: int, el: str, u: Optional[float] = None, v: Optional[float] = None,
                order: int = 1) -> Atom:
    """Nouvel atome lié à `parent` : prend la place d'un H du parent (même direction 3D)."""
    pa = m.atoms[parent]
    if u is None or v is None:
        ang = free_angle_2d(m, parent)
        u, v = pa.u + BL2D * math.cos(ang), pa.v + BL2D * math.sin(ang)
    hs = [j for j in m.neighbors(parent) if m.atoms[j].el == "H"]
    if hs:
        j = hs[0]
        d = _unit(m.atoms[j].pos3() - pa.pos3())
        m.remove_atoms([j])
        parent = m.atoms.index(pa)
    else:
        dirs = free_directions(m, parent, 1)
        d = dirs[0] if dirs else np.array([1.0, 0, 0])
    p = pa.pos3() + d * bond_length(pa.el, el)
    new = Atom(el, float(p[0]), float(p[1]), float(p[2]), float(u), float(v))
    m.atoms.append(new)
    m.bonds.append(Bond(parent, len(m.atoms) - 1, order))
    adjust_hydrogens(m, [pa, new])
    return new


def add_free_atom(m: Molecule, el: str, pos3, u: float, v: float) -> Atom:
    a = Atom(el, float(pos3[0]), float(pos3[1]), float(pos3[2]), float(u), float(v))
    m.atoms.append(a)
    adjust_hydrogens(m, [a])
    return a


def bond_atoms(m: Molecule, i: int, j: int, order: int = 1) -> Optional[Bond]:
    """Lie deux atomes existants (ou augmente l'ordre si déjà liés)."""
    if i == j:
        return None
    a, b = m.atoms[i], m.atoms[j]
    if a.el == "H" or b.el == "H":
        return None
    ex = m.bond_between(i, j)
    if ex:
        ex.order = ex.order % 3 + 1 if order == 1 else order
        adjust_hydrogens(m, [a, b])
        return ex
    nb = m.add_bond(i, j, order)
    adjust_hydrogens(m, [a, b])
    return nb


def set_element(m: Molecule, i: int, el: str):
    a = m.atoms[i]
    if a.el == "H" and el != "H":
        return
    a.el = el
    adjust_hydrogens(m, [a])


def delete_atoms(m: Molecule, idx: Sequence[int]):
    idx = set(idx)
    for i in list(idx):
        if m.atoms[i].el != "H":
            idx.update(j for j in m.neighbors(i) if m.atoms[j].el == "H")
    idx = sorted(idx)
    objs = [m.atoms[i] for i in idx]
    nbs = []
    for i in idx:
        for j in m.neighbors(i):
            o = m.atoms[j]
            if o not in objs and o not in nbs:
                nbs.append(o)
    m.remove_atoms(idx)
    adjust_hydrogens(m, nbs)


def delete_bond(m: Molecule, b: Bond):
    ends = [m.atoms[b.a], m.atoms[b.b]]
    m.remove_bond(b)
    adjust_hydrogens(m, ends)


def change_charge(m: Molecule, i: int, d: int):
    a = m.atoms[i]
    a.charge += d
    adjust_hydrogens(m, [a])


def set_stereo(m: Molecule, b: Bond, kind: int):
    """kind : 1 coin plein, 2 hachuré ; ré-appliquer le même type l'enlève."""
    b.stereo = 0 if b.stereo == kind else kind


def ring_points(n: int, center, rot: float):
    r = BL2D / (2 * math.sin(math.pi / n))
    return [(center[0] + r * math.cos(rot + 2 * math.pi * k / n),
             center[1] + r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]


def add_ring(m: Molecule, n: int, aromatic: bool, anchor_atom: Optional[int] = None,
             anchor_bond: Optional[Bond] = None, at=(0.0, 0.0)) -> List[Atom]:
    """Ajoute un cycle de n carbones : libre (clic dans le vide), sur un atome ou fusionné sur une liaison."""
    r = BL2D / (2 * math.sin(math.pi / n))
    apothem = r * math.cos(math.pi / n)
    shared: List[Atom] = []
    pts: List[tuple] = []
    if anchor_bond is not None:
        a, b = m.atoms[anchor_bond.a], m.atoms[anchor_bond.b]
        mx, my = (a.u + b.u) / 2, (a.v + b.v) / 2
        ang = math.atan2(b.v - a.v, b.u - a.u)
        # côté opposé au voisinage existant
        nx, ny = -math.sin(ang), math.cos(ang)
        side = 0.0
        for j in m.neighbors(anchor_bond.a) + m.neighbors(anchor_bond.b):
            o = m.atoms[j]
            side += (o.u - mx) * nx + (o.v - my) * ny
        sg = -1.0 if side > 0 else 1.0
        c = (mx + sg * nx * apothem, my + sg * ny * apothem)
        rot = math.atan2(a.v - c[1], a.u - c[0])
        direction = 1 if ((b.u - c[0]) * (a.v - c[1]) - (b.v - c[1]) * (a.u - c[0])) < 0 else -1
        ring = [(c[0] + r * math.cos(rot + direction * 2 * math.pi * k / n),
                 c[1] + r * math.sin(rot + direction * 2 * math.pi * k / n)) for k in range(n)]
        pts = ring[2:]            # les 2 premiers sommets = atomes a et b
        shared = [a, b]
    elif anchor_atom is not None:
        a = m.atoms[anchor_atom]
        ang = free_angle_2d(m, anchor_atom)
        c = (a.u + r * math.cos(ang), a.v + r * math.sin(ang))
        rot = math.atan2(a.v - c[1], a.u - c[0])
        ring = [(c[0] + r * math.cos(rot + 2 * math.pi * k / n),
                 c[1] + r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]
        pts = ring[1:]
        shared = [a]
    else:
        pts = ring_points(n, at, math.radians(90))
    base3 = m.center() if m.atoms else np.zeros(3)
    ref = shared[0] if shared else None
    new: List[Atom] = []
    for (u, v) in pts:
        if ref is not None:
            p3 = np.array([ref.x + (u - ref.u), ref.y - (v - ref.v), ref.z])
        else:
            p3 = np.array([base3[0] + u, base3[1] - v, base3[2]])
        at_ = Atom("C", float(p3[0]), float(p3[1]), float(p3[2]), float(u), float(v))
        m.atoms.append(at_)
        new.append(at_)
    chain = shared + new if anchor_bond is None else [shared[0], shared[1]] + new
    if anchor_bond is not None:
        chain = [shared[0], shared[1]] + new      # a, b, puis le reste dans l'ordre du cycle
    idx = [m.atoms.index(x) for x in chain]
    # retirer les H des atomes partagés pris par les nouvelles liaisons (adjust_hydrogens s'en charge)
    for k in range(len(idx)):
        i, j = idx[k], idx[(k + 1) % len(idx)]
        if anchor_bond is not None and {i, j} == {idx[0], idx[1]}:
            continue
        if not m.bond_between(i, j):
            m.bonds.append(Bond(i, j, 1))
    if aromatic and n % 2 == 0:
        for k in range(0, len(idx), 2):
            b = m.bond_between(idx[k], idx[(k + 1) % len(idx)])
            if b and b.order == 1 and not (anchor_bond is not None and {b.a, b.b} == {idx[0], idx[1]}):
                if all(bb.order == 1 for bb in m.bonds_of(b.a) + m.bonds_of(b.b)):
                    b.order = 2
    adjust_hydrogens(m, chain)
    return new


def is_linear_centre(m, i) -> bool:
    """Vrai si l'atome `i` est un centre LINÉAIRE : deux voisins, et des liaisons multiples cumulées.

    C'est le cas du carbone de CO₂ et des allènes (deux doubles liaisons), et de celui d'un alcyne ou d'un
    nitrile (une triple). La géométrie y est à 180°, et toute représentation coudée est fausse.
    """
    nb = [j for j in m.neighbors(i) if m.atoms[j].el != "H"]
    if len(nb) != 2:
        return False
    orders = []
    for b in m.bonds:
        if b.a == i and b.b in nb or b.b == i and b.a in nb:
            orders.append(int(getattr(b, "order", 1)))
    return len(orders) == 2 and (sorted(orders) == [2, 2] or max(orders) >= 3)


def straighten_sp(m) -> int:
    """Redresse les centres linéaires d'un dessin 2D. Renvoie le nombre de centres corrigés.

    POURQUOI C'EST NÉCESSAIRE. Le calcul de disposition 2D de RDKit place les atomes selon des règles
    valables pour la grande majorité des structures, mais il coude les centres sp : le CO₂ en ressort à
    150° au lieu de 180°. Chimiquement c'est faux, et visuellement cela suggère un angle là où il n'y en a
    pas. On fait donc tourner, autour du centre, la plus petite des deux branches jusqu'à ce que l'angle
    vaille exactement 180°.
    """
    import math
    fixed = 0
    for i, _a in enumerate(m.atoms):
        if not is_linear_centre(m, i):
            continue
        nb = [j for j in m.neighbors(i) if m.atoms[j].el != "H"]
        c = m.atoms[i]
        p, q = m.atoms[nb[0]], m.atoms[nb[1]]
        v1 = (p.u - c.u, p.v - c.v)
        v2 = (q.u - c.u, q.v - c.v)
        a1 = math.atan2(v1[1], v1[0])
        a2 = math.atan2(v2[1], v2[0])
        delta = (a1 + math.pi) - a2          # rotation à appliquer à la branche de `q`
        delta = (delta + math.pi) % (2 * math.pi) - math.pi
        if abs(delta) < 1e-6:
            continue
        # On tourne la branche la plus petite, pour déranger le moins d'atomes possible.
        side_q = _branch(m, i, nb[1])
        side_p = _branch(m, i, nb[0])
        if len(side_p) < len(side_q):
            side, ang = side_p, -delta
        else:
            side, ang = side_q, delta
        ca, sa = math.cos(ang), math.sin(ang)
        for k in side:
            at = m.atoms[k]
            du, dv = at.u - c.u, at.v - c.v
            at.u, at.v = c.u + ca * du - sa * dv, c.v + sa * du + ca * dv
        fixed += 1
    return fixed


def _branch(m, centre: int, start: int):
    """Atomes atteignables depuis `start` sans repasser par `centre`."""
    seen, stack = {start}, [start]
    while stack:
        k = stack.pop()
        for j in m.neighbors(k):
            if j != centre and j not in seen:
                seen.add(j)
                stack.append(j)
    return seen
