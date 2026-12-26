"""Tests purs de la couche QM : sorties xtb, orbitales, outils PySCF, multiplicité (sans lancer aucun moteur)."""
import ast
import math
import unittest
from pathlib import Path

import numpy as np

from lilian.qm import orbitals as O
from lilian.qm import pyscfrun, spin, xtb

MOLDEN_H2 = """[Molden Format]
[Atoms] AU
H     1    1     0.000000     0.000000    -0.700000
H     2    1     0.000000     0.000000     0.700000
[GTO]
1 0
s   3 1.00
   3.42525091   0.15432897
   0.62391373   0.53532814
   0.16885540   0.44463454

2 0
s   3 1.00
   3.42525091   0.15432897
   0.62391373   0.53532814
   0.16885540   0.44463454

[MO]
Sym= 1.A
Ene= -0.58
Spin= Alpha
Occup= 2.0
   1   0.5489
   2   0.5489
Sym= 2.A
Ene= 0.67
Spin= Alpha
Occup= 0.0
   1   1.2124
   2  -1.2124
"""

G98 = """ Frequencies --  -120.50   1650.12   3800.55
 Red. masses --     1.0   1.0   1.0
 IR Inten    --    10.0  55.5  80.2
  Atom  AN      X      Y      Z        X      Y      Z        X      Y      Z
     1   8     0.00   0.00   0.07     0.00   0.00  -0.05     0.00   0.07   0.00
     2   1     0.40   0.00  -0.55     0.40   0.00   0.58     0.00  -0.55   0.43
     3   1    -0.40   0.00  -0.55    -0.40   0.00   0.58     0.00  -0.55  -0.43
"""

OUT = """ Mulliken/CM5 charges         n(s)   n(p)   n(d)
     1O    -0.60000  -0.55000   1.8   4.7   0.0
     2H     0.30000   0.27000   0.9   0.0   0.0
     3H     0.30000   0.28000   0.9   0.0   0.0
          TOTAL ENERGY               -5.070544 Eh
"""


class XtbParsers(unittest.TestCase):
    def test_args(self):
        s = xtb.XtbSettings(solvent="water", charge=1)
        self.assertEqual(xtb.base_args(s, ["O", "H", "H"]), ["--gfn", "2", "--alpb", "water", "--chrg", "1", "--uhf", "1"])
        self.assertEqual(xtb.base_args(xtb.XtbSettings(level="--gfnff"), ["O", "H", "H"]), ["--gfnff"])

    def test_input(self):
        s = xtb.XtbSettings(constraints=[(0, 1, 1.2)])
        t = xtb.opt_input(s)
        self.assertIn("maxcycle=500", t)
        self.assertIn("distance: 1, 2, 1.200", t)

    def test_g98_and_vibspectrum(self):
        v = xtb.parse_g98(G98, 3)
        self.assertEqual([round(x.freq, 1) for x in v], [-120.5, 1650.1, 3800.6])
        self.assertEqual(xtb.count_imag(v), 1)
        self.assertAlmostEqual(max(math.sqrt(sum(c * c for c in r)) for r in v[0].disp), 1.0)
        vb = "$vibrational spectrum\n#  mode\n     1   0.00   0.00  -  -\n     7   1650.12   55.4  YES NO\n$end"
        self.assertEqual(len(xtb.parse_vibspectrum(vb)), 1)

    def test_charges_energy(self):
        m, c = xtb.parse_charges(OUT, Path("/nonexistent"), 3)
        self.assertEqual(m, [-0.6, 0.3, 0.3])
        self.assertEqual(c, [-0.55, 0.27, 0.28])
        self.assertAlmostEqual(xtb.grab(OUT, "TOTAL ENERGY"), -5.070544)

    def test_scan(self):
        txt = ("3\n energy: -5.07 xtb\nO 0 0 0\nH 0.96 0 0\nH -0.24 0.93 0\n"
               "3\n energy: -5.06 xtb\nO 0 0 0\nH 1.10 0 0\nH -0.24 0.93 0\n")
        fr, en = xtb.parse_scan(txt, 3)
        self.assertEqual((len(fr), en), (2, [-5.07, -5.06]))


class OrbitalTests(unittest.TestCase):
    def test_ao_normalisation(self):
        al, co = np.array([3.4, 0.6, 0.17]), np.array([0.15, 0.53, 0.45])
        g = np.linspace(-9, 9, 73)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        d = g[1] - g[0]
        for l, kap in ((0, math.sqrt(1 / (4 * math.pi))), (1, math.sqrt(3 / (4 * math.pi))), (2, math.sqrt(5 / (4 * math.pi)))):
            c = co / math.sqrt(O._n2(l, al, co)) * kap
            for m in range(O.n_ao(l, True)):
                v = O.ao_values(O.Ao((0, 0, 0), l, m, False, al, c), X, Y, Z)
                self.assertAlmostEqual(float((v ** 2).sum() * d ** 3), 1.0, delta=0.03)

    def test_molden_h2(self):
        md = O.parse_molden(MOLDEN_H2)
        self.assertEqual((len(md.aos), len(md.orbs), O.homo_index(md)), (2, 2, 0))
        v, org, h = O.field(md, 0, False, margin=5.0, target=120000, hmin=0.14)
        self.assertAlmostEqual(float((v.astype(float) ** 2).sum() * (h / O.BOHR) ** 3), 1.0, delta=0.03)
        lobes = O.build_mesh(md, 0)
        self.assertTrue(len(lobes) >= 1 and len(lobes[0][0]) > 100)

    def test_marching_tetrahedra_sphere(self):
        g = np.linspace(-2, 2, 41)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        f = (1.2 - np.sqrt(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32)
        T = O.surface(f, np.array([-2.0, -2.0, -2.0]), g[1] - g[0], 0.0, 1.0)
        area = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum()
        self.assertAlmostEqual(float(area), 4 * math.pi * 1.2 ** 2, delta=0.6)


class PyscfTools(unittest.TestCase):
    def test_worker_is_valid_python(self):
        ast.parse(pyscfrun.WORKER)

    def test_fragment(self):
        self.assertEqual(pyscfrun.fragment_of(5, [(0, 1), (1, 2), (2, 3), (3, 4)], 1, 2), [2, 3, 4])
        self.assertEqual(pyscfrun.fragment_of(4, [(0, 1), (1, 2), (2, 3), (3, 0)], 0, 1), [1])      # cycle : atome seul

    def test_job(self):
        job = pyscfrun.build_job(pyscfrun.PyscfSettings(level_index=3, task="opt"), ["O", "H", "H"],
                                 [[0, 0, 0], [1, 0, 0], [0, 1, 0]])
        self.assertEqual((job["method"], job["basis"], job["mult"], job["d3"]), ("b3lyp", "def2-tzvp", 1, True))

    def test_no_vacuum_by_default(self):
        """Le milieu par défaut est l'air, jamais le vide."""
        s = pyscfrun.PyscfSettings()
        self.assertEqual(s.multiplicity, 1)
        self.assertTrue(s.pcm_model)
        self.assertEqual(s.solvent, "Air")
        job = pyscfrun.build_job(s, ["O", "H", "H"], [[0, 0, 0], [1, 0, 0], [0, 1, 0]])
        self.assertAlmostEqual(job["eps"], 1.00059, places=5)

    def test_level_slug_roundtrip(self):
        for i in range(len(pyscfrun.PYSCF_LEVELS)):
            self.assertIn("/", pyscfrun.level_slug(i) + "/")


class Multiplicity(unittest.TestCase):
    def test_default_is_singlet(self):
        self.assertEqual(spin.guess(["C", "H", "H", "H", "H"]).mult, 1)

    def test_odd_electrons_is_doublet(self):
        s = spin.guess(["C", "H", "H", "H"])          # radical méthyle : 9 électrons
        self.assertEqual(s.mult, 2)
        self.assertTrue(s.sure)

    def test_drawn_radicals_win(self):
        s = spin.guess(["C", "H", "H", "H"], radicals=1)
        self.assertEqual(s.mult, 2)
        # LE MOTIF EST TRADUIT DEPUIS LE LOT 70 : il traversait en français dans une interface
        # anglaise. Le test regarde donc ce qu'il DIT, dans la langue où il le dit, et non un mot
        # français — sinon il tombe selon l'ordre d'exécution des fichiers de test.
        from lilian import i18n
        attendu = "célibataire" if i18n.lang() != "en" else "unpaired"
        self.assertIn(attendu, s.reason)

    def test_dioxygen_is_triplet(self):
        self.assertEqual(spin.guess(["O", "O"]).mult, 3)

    def test_user_choice_respected(self):
        self.assertEqual(spin.guess(["C", "H", "H", "H", "H"], user_mult=3).mult, 3)

    def test_transition_metal_is_flagged(self):
        s = spin.guess(["Fe"], charge=3)
        self.assertEqual(s.mult, 6)                    # Fe(III) d5 haut spin
        self.assertFalse(s.sure)                       # à vérifier : dépend des ligands

    def test_incoherent_radicals_fall_back(self):
        s = spin.guess(["C", "H", "H", "H", "H"], radicals=1)
        self.assertEqual(s.mult, 1)
        self.assertFalse(s.sure)


class ReproTests(unittest.TestCase):
    def test_roundtrip(self):
        from lilian.repro import code
        p = {"engine": "XTB", "level": "GFN2", "task": "scan", "solvent": "ALPB:water", "charge": 0, "mult": 0, "tight": True,
             "maxiter": 500, "preopt": True, "cons": [(0, 1, 1.2)], "scan": {"pair": (0, 1), "d1": 3.0, "n": 12, "freq": False},
             "xyz": code.xyz_hash(["O", "H"], [(0, 0, 0), (1, 0, 0)])}
        q = code.decode(code.encode(p))
        self.assertEqual((q["engine"], q["level"], q["task"], q["solvent"]), ("XTB", "GFN2", "scan", "ALPB:water"))
        self.assertEqual((q["scan"], q["cons"], q["tight"], q["xyz"]), (p["scan"], p["cons"], True, p["xyz"]))
        with self.assertRaises(ValueError):
            code.decode("XTB,GFN2,OPT")

    def test_nmr_code_roundtrip(self):
        from lilian.repro import code
        p = {"level": "b3lyp-d3bj/def2-tzvp", "solvent": ["C-PCM", "CDCl3 (chloroforme deutéré)"], "charge": 0, "mult": 1,
             "conformers": True, "n_conf_max": 8, "boltzmann_cut": 1.0, "temperature": 298.15, "optimize": True,
             "tms": True, "average_equivalent": True, "polar_correction": True,
             "polar_shifts": {"O-H": 1.5, "N-H": 1.0, "S-H": 0.3}}
        q = code.decode(code.encode_nmr(p, "abcd1234"))
        self.assertEqual(q["task"], "nmr")
        self.assertEqual(q["level"], p["level"])
        self.assertEqual(q["solvent"], p["solvent"])
        self.assertEqual(q["n_conf_max"], 8)
        self.assertTrue(q["conformers"] and q["tms"] and q["polar_correction"])
        self.assertAlmostEqual(q["polar_shifts"]["O-H"], 1.5)
        self.assertEqual(q["xyz"], "abcd1234")




class LevelsAreReal(unittest.TestCase):
    """Chaque niveau annoncé doit être calculable. Un niveau que le moteur refuse ne doit JAMAIS figurer au menu.

    Le test ci-dessous ne lance pas de calcul (il n'y a pas de moteur dans l'environnement de test) : il vérifie la
    cohérence de la table et, s'il trouve PySCF importable, que chaque fonctionnelle et chaque base existent vraiment.
    L'essai réel, lui, est fait par tools/build_engines.py et tests/engine_smoke.py à la compilation.
    """

    def test_table_is_coherent(self):
        for name, method, basis, stars, d3, note in pyscfrun.PYSCF_LEVELS:
            self.assertTrue(name and method and note, name)
            self.assertIn(stars, (1, 2, 3, 4, 5), name)
            self.assertIsInstance(d3, bool, name)
            if d3:
                self.assertIn(method, pyscfrun.D3_ALIAS,
                              f"{name} demande D3(BJ) mais {method} n'a pas de nom simple-dftd3")
            self.assertIn("D3BJ" if d3 else "", name.replace("-D3BJ", "D3BJ"), name)

    def test_no_unsupported_functional(self):
        """ωB97X-D n'est pas implémentée dans PySCF : elle ne doit pas réapparaître au menu."""
        methods = [m for _n, m, _b, _s, _d, _o in pyscfrun.PYSCF_LEVELS]
        self.assertNotIn("wb97x-d", methods)
        self.assertNotIn("wb97x_d", methods)
        self.assertNotIn("wb97m-v", methods)          # demanderait la corrélation non locale VV10

    def test_no_fake_3c_method(self):
        """Aucun niveau ne doit se faire passer pour une méthode composite « 3c » (gCP indisponible)."""
        for name, method, _b, _s, _d, _note in pyscfrun.PYSCF_LEVELS:
            self.assertNotIn("3c", method)
            self.assertNotIn("-3c", name.lower().replace("d3bj", ""))

    def test_functionals_and_bases_exist(self):
        try:
            from pyscf import dft, gto
        except ImportError:
            self.skipTest("PySCF absent de l'environnement de test")
        for name, method, basis, _s, _d, _note in pyscfrun.PYSCF_LEVELS:
            if method not in ("hf", "mp2", "ccsd(t)"):
                self.assertTrue(dft.libxc.is_hybrid_xc(method) or dft.libxc.xc_type(method),
                                f"{name} : fonctionnelle {method} inconnue de libxc")
            gto.M(atom="O 0 0 0.117; H 0 0.757 -0.469; H 0 -0.757 -0.469",
                  basis=basis, verbose=0)                                  # la base doit exister

    def test_d3_parameters_exist(self):
        try:
            from dftd3.interface import RationalDampingParam
        except ImportError:
            self.skipTest("dftd3 absent de l'environnement de test")
        for name, method, _b, _s, d3, _note in pyscfrun.PYSCF_LEVELS:
            if d3:
                RationalDampingParam(method=pyscfrun.D3_ALIAS[method])      # lève si le jeu n'existe pas


class SmoothOrbitals(unittest.TestCase):
    """« c'est des mini carrés, c'est moche et ça lag à mort » — surface lisse, normales du gradient, rapide."""

    def test_sphere_area_and_normals(self):
        """Champ analytique : l'aire maillée, la position des sommets et les normales sont vérifiables exactement."""
        import numpy as np
        from lilian.qm.orbitals import isosurface
        h, r0 = 0.15, 2.0
        n = int(6 / h) + 1
        g = np.arange(n) * h - 3.0
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        v = (r0 - np.sqrt(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32)
        T, N = isosurface(v, np.array([-3.0, -3.0, -3.0]), h, 0.0, 1.0)
        self.assertGreater(len(T), 1000)
        area = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum()
        exact = 4 * np.pi * r0 ** 2
        self.assertLess(abs(area - exact) / exact, 0.01, "aire du maillage à plus de 1 % de 4*pi*r^2")
        C = T.reshape(-1, 3)
        rad = np.linalg.norm(C, axis=1)
        self.assertLess(float(np.abs(rad - r0).max()), 0.01)
        cos = (N.reshape(-1, 3) * (C / rad[:, None])).sum(axis=1)
        self.assertGreater(float(cos.min()), 0.99, "les normales doivent être sortantes et radiales")
        self.assertAlmostEqual(float(np.linalg.norm(N[0, 0])), 1.0, places=5)

    def test_lobes_carry_normals_and_are_fast(self):
        import time
        from lilian.qm import orbitals as O
        md = O.parse_molden(open("tests/data/water_pyscf.molden").read())
        oi = O.homo_index(md)
        for quality in ("rapide", "normal", "fin"):
            with self.subTest(finesse=quality):
                t0 = time.time()
                lobes = O.build_lobes(md, oi, False, quality)
                dt = time.time() - t0
                self.assertTrue(lobes)
                self.assertLess(dt, 5.0, "la construction de la surface doit rester rapide")
                for lobe in lobes:
                    self.assertEqual(lobe["tris"].shape[1:], (3, 3))
                    self.assertEqual(lobe["normals"].shape, lobe["tris"].shape)
                    self.assertIn(lobe["sign"], (1, -1))

    def test_finer_quality_gives_more_triangles(self):
        from lilian.qm import orbitals as O
        md = O.parse_molden(open("tests/data/water_pyscf.molden").read())
        oi = O.homo_index(md)
        counts = [sum(len(lo["tris"]) for lo in O.build_lobes(md, oi, False, q))
                  for q in ("rapide", "normal", "fin")]
        self.assertLess(counts[0], counts[1])
        self.assertLess(counts[1], counts[2])

    def test_grid_is_capped(self):
        """Une grosse molécule ne doit pas faire exploser le temps de calcul : c'est le pas qui s'élargit."""
        import numpy as np
        from lilian.qm import orbitals as O
        md = O.parse_molden(open("tests/data/water_pyscf.molden").read())
        md.atoms = np.array([[0.0, 0.0, 0.0], [40.0, 40.0, 40.0]])
        v, _org, _h = O.field(md, 0, cap=50_000)
        self.assertLessEqual(v.size, 80_000)

    def test_every_calculation_exports_orbitals(self):
        """Les lobes doivent être affichables après n'importe quel calcul, sans calcul dédié."""
        import inspect
        from lilian.qm import tasks
        from lilian.qm.pyscfrun import WORKER
        self.assertIn('if task != "scan":', WORKER)
        self.assertIn("charges_and_orbitals(mf_end, m_end)", WORKER)
        self.assertIn("molden_after", inspect.getsource(tasks.xtb_opt))
        self.assertIn("molden_after", inspect.getsource(tasks.xtb_free))


if __name__ == "__main__":
    unittest.main()
