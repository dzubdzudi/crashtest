"""Fin d'édition commune aux deux vues : met 2D et 3D d'accord sans bouger ce qui existait."""
from lilian.chem import rdkit_bridge as rb


def pre_state(m):
    objs = list(m.atoms)                     # références fortes : évite la réutilisation des id()
    return objs, {id(a) for a in objs}


def finish_edit(m, pre, layout2d: bool, relax3d: bool):
    _, ids = pre
    fixed = [i for i, a in enumerate(m.atoms) if id(a) in ids and a.el != "H"]
    if layout2d:
        rb.layout_2d(m, fixed)
    if relax3d and 1 < len(m.atoms) < 600:
        rb.relax(m, fixed, maxits=200)
    m.changed("topo")
