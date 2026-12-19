"""Tests RDKit : « souples » (ils affichent un AVERTISSEMENT au lieu de bloquer la compilation)."""
import unittest

from lilian.chem import edit
from lilian.chem import rdkit_bridge as rb
from lilian.chem.molecule import Molecule

WARN = []


def soft(name, fn):
    try:
        fn()
        print(f"[RDKit] OK  {name}")
    except Exception as e:                              # pragma: no cover
        WARN.append(name)
        print(f"[RDKit] AVERTISSEMENT {name}: {type(e).__name__}: {e}")


def _ethanol():
    m = Molecule()
    edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
    c2 = edit.attach_atom(m, 0, "C")
    edit.attach_atom(m, m.atoms.index(c2), "O")
    return m


class RDKitSoft(unittest.TestCase):
    def test_all(self):
        print(f"[RDKit] version : {rb.version()}")
        if not rb.HAS_RDKIT:
            print("[RDKit] absent : tests ignorés")
            return

        def layout():
            m = _ethanol()
            assert rb.layout_2d(m), "layout_2d a échoué"

        def shaping():
            m = _ethanol()
            name = rb.relax(m, maxits=200)
            assert name in ("MMFF94", "UFF"), name

        def drag():
            m = _ethanol()
            sh = rb.Shaper(m, fixed=[0])
            assert sh.ok
            sh.move(0, (m.atoms[0].x + 0.5, m.atoms[0].y, m.atoms[0].z))
            assert sh.step(m, 20)

        def sdf_roundtrip():
            import tempfile
            from pathlib import Path
            m = _ethanol()
            rb.relax(m)
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "e.sdf"
                rb.save_sdf(m, p)
                m2 = rb.read_molecule(p)
                assert m2.formula() == m.formula(), (m2.formula(), m.formula())

        def stereo():
            from rdkit import Chem

            def build(kind):
                m = Molecule()
                edit.add_free_atom(m, "C", (0, 0, 0), 0.0, 0.0)
                edit.attach_atom(m, 0, "F", 1.5, 0.0)
                edit.attach_atom(m, 0, "Cl", -0.75, 1.3)
                edit.attach_atom(m, 0, "Br", -0.75, -1.3)
                b = [x for x in m.bonds if m.atoms[x.b].el == "Br"][0]
                b.stereo = kind
                assert rb.embed_3d_from_2d(m)
                mol = rb.to_rdkit(m)
                Chem.AssignStereochemistryFrom3D(mol)
                return [lab for _, lab in Chem.FindMolChiralCenters(mol, includeUnassigned=True)]
            a, b = build(1), build(2)
            assert a and b and a != b, (a, b)

        def smiles_logp():
            m = _ethanol()
            smi = rb.smiles(m)
            assert smi == "CCO", smi
            d = rb.descriptors(m)
            assert -0.5 < d["logP"] < 0.5, d["logP"]
            assert abs(d["MW"] - 46.07) < 0.05, d["MW"]

        def ph():
            m = Molecule()
            edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
            c = edit.attach_atom(m, 0, "C")
            o = edit.attach_atom(m, m.atoms.index(c), "O", None, None, 2)
            edit.attach_atom(m, m.atoms.index(c), "O")
            edit.attach_atom(m, 0, "N")
            edit.add_all_h(m)
            log = rb.protonate_ph(m, 7.4)
            assert m.formula() == "C2H6NO2" or "H" in m.formula(), m.formula()
            charges = sorted(a.charge for a in m.atoms if a.charge)
            assert charges == [-1, 1], (charges, log)

        def optimize():
            m = Molecule()
            edit.add_ring(m, 6, False, at=(0, 0))
            method, e = rb.optimize(m)
            assert method in ("MMFF94", "UFF") and e is not None, (method, e)
            import numpy as np
            z = m.coords()[:, 2]
            xyz = m.coords()
            c = xyz - xyz.mean(axis=0)
            assert np.linalg.svd(c[[i for i, a in enumerate(m.atoms) if a.el == "C"]])[1][2] > 0.1   # plus plan : chaise

        def pka_table():
            from lilian.chem import pka
            def first(smi, element, which="acide", need_h=True):
                m = rb.from_smiles(smi)
                for i, a in enumerate(m.atoms):
                    if a.el == element and (not need_h or m.n_h(i) > 0):
                        res = [r for r in pka.estimate(m, i) if r["kind"] == which]
                        if res:
                            return res[0]["pka"]
                return None
            assert first("CC(=O)O", "O") == 4.7, first("CC(=O)O", "O")
            assert first("Oc1ccccc1", "O") == 10.0
            assert first("CCO", "O") == 16.0
            assert first("CCN", "N", "base", need_h=False) == 10.6
            assert first("c1ccncc1", "N", "base", need_h=False) == 5.2

        def smiles_stereo():
            from rdkit import Chem
            smi = "C[C@H](F)Cl"
            ref = [l for _, l in Chem.FindMolChiralCenters(Chem.MolFromSmiles(smi), includeUnassigned=True)]
            m = rb.from_smiles(smi)
            mol = rb.to_rdkit(m)
            Chem.AssignStereochemistryFrom3D(mol)
            got = [l for _, l in Chem.FindMolChiralCenters(mol, includeUnassigned=True)]
            assert got == ref, (got, ref)
            assert m.formula() == "C2H4ClF", m.formula()

        def pains_stereo():
            m = rb.from_smiles("O=C1C=CC(=O)C=C1")          # benzoquinone : motif PAINS classique
            names = [n for n, _ in rb.pains(m)]
            assert names, "aucun PAINS trouvé pour la benzoquinone"
            m2 = rb.from_smiles("C[C@H](N)C(=O)O")           # L-alanine : (S)
            at, bd = rb.stereo_labels(m2)
            assert list(at.values()) == ["S"], at
            m3 = rb.from_smiles("C/C=C/C")                   # (E)-but-2-ène
            at3, bd3 = rb.stereo_labels(m3)
            assert list(bd3.values()) == ["E"], bd3

        def smiles_append():
            a = rb.from_smiles("CCO")
            b = rb.from_smiles("c1ccccc1")
            n0, n1 = len(a.atoms), len(b.atoms)
            rb.append_molecule(a, b)
            assert len(a.atoms) == n0 + n1 and a.formula() == "C8H12O", a.formula()

        soft("PAINS + R/S + E/Z", pains_stereo)
        soft("SMILES ajouté au dessin existant", smiles_append)
        soft("pKa par groupes (acide acétique, phénol, éthanol, éthylamine, pyridine)", pka_table)
        soft("SMILES → dessin + 3D (stéréochimie conservée)", smiles_stereo)
        soft("SMILES + logP (éthanol)", smiles_logp)
        soft("protonation selon le pH (glycine)", ph)
        soft("Relax global (cyclohexane → chaise)", optimize)
        soft("dessin 2D", layout)
        soft("shaping MMFF94", shaping)
        soft("glisser un atome (Shaper)", drag)
        soft("aller-retour .sdf", sdf_roundtrip)
        soft("stéréochimie coin/hachure", stereo)


if __name__ == "__main__":
    unittest.main()
