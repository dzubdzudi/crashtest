"""Fabrique un vrai travail de figures QTAIM, pour que les tests qui en dépendent tournent.

CES TESTS NE S'EXÉCUTAIENT NULLE PART. Ils cherchaient « /tmp/figtest », un dossier fabriqué à la
main lors d'une session de mise au point et absent du dépôt : sur la machine de l'auteur comme
dans l'intégration continue, ils s'ignoraient en silence depuis le début. Dix tests annonçaient
donc une couverture qu'ils n'apportaient pas.

Le travail est reconstruit par la chaîne réelle — PySCF, puis la recherche de points critiques du
module QTAIM — et non bricolé à la main : un faux `job` passerait les tests sans rien prouver,
alors que ce sont précisément la lecture du fichier, le classement des points et le tracé qui sont
en cause. Le système est minuscule (deux molécules d'eau, STO-3G) pour que cela reste rapide ; la
physique n'a pas besoin d'être intéressante, seule sa forme compte ici.
"""
import os
import pickle
import tempfile
from pathlib import Path

_CACHE = None

# Un éthanol tenant une molécule d'eau par un pont hydrogène. Le ligand a donc assez de liaisons
# internes pour remplir le tableau, et il existe un vrai point critique d'interaction entre les
# deux — que le panneau range à part. Deux eaux ne suffisaient pas : les points internes au site
# sont masqués par défaut, et le tableau n'affichait que trois lignes.
GEOM = [("C", -1.212, 0.262, 0.000), ("C", 0.000, -0.631, 0.000), ("O", 1.190, 0.136, 0.000),
        ("H", 1.953, -0.436, 0.000), ("H", 0.021, -1.278, 0.885), ("H", 0.021, -1.278, -0.885),
        ("H", -2.138, -0.316, 0.000), ("H", -1.199, 0.900, 0.885), ("H", -1.199, 0.900, -0.885),
        ("O", 3.430, -1.544, 0.000), ("H", 4.030, -2.290, 0.000), ("H", 3.960, -0.760, 0.000)]
LIGAND = [True] * 9 + [False] * 3


def disponible() -> bool:
    try:
        import pyscf  # noqa: F401
        return True
    except Exception:
        return False


def dossier() -> str:
    """Rend un dossier contenant « job.pkl » et « figures_job.pkl ». Construit une seule fois."""
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    from pyscf import gto, scf
    from pyscf.tools import molden
    from lilian.qm import qtaim
    from lilian.qm.orbitals import parse_molden

    d = Path(tempfile.mkdtemp(prefix="figtest_"))
    mol = gto.M(atom=[(e, (x, y, z)) for e, x, y, z in GEOM], basis="sto-3g", unit="Angstrom",
                verbose=0)
    mf = scf.RHF(mol).run()
    chemin = d / "job.molden"
    molden.from_scf(mf, str(chemin))
    # `job["molden"]` porte le TEXTE du fichier, pas son chemin : c'est ce que `parse_molden`
    # attend, et c'est ce qui permet au travail de se relire sur une autre machine.
    texte = chemin.read_text(encoding="utf-8", errors="replace")

    md = parse_molden(texte)
    if md is None:
        raise RuntimeError("le MOLDEN produit n'a pas pu être relu")
    els = [e for e, _x, _y, _z in GEOM]
    liaisons = qtaim.bonds_from_geometry(md, els)
    res = qtaim.find(md, liaisons, ())
    cps = res["cps"] if isinstance(res, dict) else res

    job = {
        "dir": str(d),
        "molden": texte,
        "cps": list(cps),
        "cluster": {"xyz": [[x, y, z] for _e, x, y, z in GEOM], "els": els,
                    "is_ligand": list(LIGAND),
                    "names": ["%s%d" % (e, i + 1) for i, e in enumerate(els)],
                    "resnames": ["LIG" if l else "HOH" for l in LIGAND],
                    "resids": [1 if l else 2 for l in LIGAND]},
        "iface": [], "opts": {}, "fig_opts": {}, "plane": None, "plane_impose": False,
        "want": ["graphe"],
    }
    for nom in ("job.pkl", "figures_job.pkl"):
        with open(d / nom, "wb") as f:
            pickle.dump(job, f, protocol=4)
    _CACHE = str(d)
    return _CACHE
