"""Relaxation/shaping de secours en numpy pur (sans RDKit) : ressorts de liaison, d'angle et répulsion."""
from typing import Iterable, Optional

import numpy as np

from lilian.chem import elements as E
from lilian.chem.edit import bond_length, hybridization_angle
from lilian.chem.molecule import Molecule


def np_relax(m: Molecule, fixed: Optional[Iterable[int]] = None, iters: int = 80, step: float = 0.15):
    n = len(m.atoms)
    if n < 2:
        return
    fixed = set(fixed or [])
    free = np.array([i not in fixed for i in range(n)], dtype=float)[:, None]
    x = m.coords()
    pairs, targets = [], []
    for b in m.bonds:
        d0 = bond_length(m.atoms[b.a].el, m.atoms[b.b].el) * {1: 1.0, 2: 0.92, 3: 0.86}.get(b.order, 1.0)
        pairs.append((b.a, b.b))
        targets.append(d0)
    bonded = {tuple(sorted(p)) for p in pairs}
    for c in range(n):
        nb = m.neighbors(c)
        ang = np.radians(hybridization_angle(m, c))
        for k in range(len(nb)):
            for l in range(k + 1, len(nb)):
                i, j = nb[k], nb[l]
                di = bond_length(m.atoms[c].el, m.atoms[i].el)
                dj = bond_length(m.atoms[c].el, m.atoms[j].el)
                pairs.append((i, j))
                targets.append(float(np.sqrt(di * di + dj * dj - 2 * di * dj * np.cos(ang))))
                bonded.add(tuple(sorted((i, j))))
    P = np.array(pairs, dtype=int).reshape(-1, 2)
    T = np.array(targets, dtype=float)
    rad = np.array([E.vdw(a.el) for a in m.atoms])
    iu, ju = np.triu_indices(n, 1)
    keep = np.array([(int(i), int(j)) not in bonded for i, j in zip(iu, ju)], dtype=bool)
    iu, ju = iu[keep], ju[keep]
    lim = 0.75 * (rad[iu] + rad[ju])
    for _ in range(iters):
        g = np.zeros_like(x)
        if len(P):
            d = x[P[:, 1]] - x[P[:, 0]]
            L = np.linalg.norm(d, axis=1) + 1e-9
            f = ((L - T) / L)[:, None] * d
            np.add.at(g, P[:, 0], f)
            np.add.at(g, P[:, 1], -f)
        if len(iu):
            d = x[ju] - x[iu]
            L = np.linalg.norm(d, axis=1) + 1e-9
            over = np.clip(lim - L, 0, None)
            f = (-(over / L))[:, None] * d * 0.5
            np.add.at(g, iu, f)
            np.add.at(g, ju, -f)
        x = x + step * g * free
    m.set_coords(x)
