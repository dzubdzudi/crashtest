"""Lecture/écriture XYZ minimale (sans dépendance)."""
from typing import List, Tuple

Atom = Tuple[str, float, float, float]


def parse_xyz(text: str) -> List[Atom]:
    lines = [l for l in text.replace("\r", "").split("\n")]
    if len(lines) < 3:
        raise ValueError("XYZ trop court")
    n = int(lines[0].strip())
    atoms: List[Atom] = []
    for l in lines[2:2 + n]:
        p = l.split()
        if len(p) < 4:
            raise ValueError(f"Ligne XYZ invalide : {l!r}")
        atoms.append((p[0].capitalize(), float(p[1]), float(p[2]), float(p[3])))
    if len(atoms) != n:
        raise ValueError("Nombre d'atomes incohérent")
    return atoms


def write_xyz(atoms: List[Atom], comment: str = "") -> str:
    out = [str(len(atoms)), comment]
    out += [f"{e:<2s} {x:14.8f} {y:14.8f} {z:14.8f}" for e, x, y, z in atoms]
    return "\n".join(out) + "\n"
