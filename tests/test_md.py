"""Tests de la couche MD : options, construction du job, et vérification NUMÉRIQUE du WHAM.

Le WHAM est testé contre un potentiel analytique : on échantillonne exactement les distributions biaisées d'un puits
harmonique connu, puis on vérifie que le PMF reconstruit retrouve ce potentiel. Rien n'est lancé dans OpenMM ici.
"""
import ast
import math
import unittest

import numpy as np

from lilian.md import run as mdrun
from lilian.md.worker_src import WORKER

KT_PER_K = 0.00831446262          # kJ·mol⁻¹·K⁻¹


def _wham():
    """Extrait la fonction `wham` du script worker et la rend appelable (le worker ne s'exécute pas en entier)."""
    start = WORKER.index("def wham(")
    end = WORKER.index("# ------------------------------------------------------------------ programme principal")
    ns = {"np": np, "math": math}
    exec(WORKER[start:end], ns)
    return ns["wham"]


class WorkerSanity(unittest.TestCase):
    def test_worker_is_valid_python(self):
        ast.parse(WORKER)

    def test_tasks_and_job(self):
        keys = [k for k, _l, _d in mdrun.TASKS]
        self.assertEqual(keys, ["md", "smd", "us", "pmf", "minimize"])
        job = mdrun.build_job(mdrun.MdSettings(task="md", pdb="prot.pdb", report_ps=10.0, timestep_fs=2.0))
        self.assertEqual(job["settings"]["report_interval"], 5000)
        self.assertTrue(job["settings"]["seed"] > 0)              # graine tirée et consignée

    def test_defaults_are_physical(self):
        s = mdrun.MdSettings()
        self.assertEqual(s.water_model, "tip3p")
        self.assertEqual(s.temperature, 300.0)
        self.assertEqual(s.constraints, "HBonds")
        self.assertLessEqual(s.timestep_fs, 2.0)                  # 2 fs avec contrainte des liaisons X–H
        self.assertGreater(s.box_padding, 0.8)


class WhamNumerics(unittest.TestCase):
    """PMF vrai : U(x) = ½·k_u·(x − x₀)². Les distributions biaisées sont alors gaussiennes exactes."""

    def test_recovers_harmonic_pmf(self):
        wham = _wham()
        T = 300.0
        kT = KT_PER_K * T
        ku, x0 = 50.0, 1.5          # kJ/mol/nm², nm
        k = 400.0                   # ressort des fenêtres
        rng = np.random.default_rng(12345)
        windows = []
        for c in np.linspace(1.0, 2.0, 11):
            mean = (ku * x0 + k * c) / (ku + k)
            sd = math.sqrt(kT / (ku + k))
            windows.append({"center": float(c), "spring": k,
                            "samples": rng.normal(mean, sd, 4000).tolist()})
        x, pmf, counts = wham(windows, T, 60, 1e-7)
        x = np.asarray(x)
        got = np.array([np.nan if v is None else v for v in pmf])
        ok = np.isfinite(got)
        self.assertGreater(ok.sum(), 30)
        true = 0.5 * ku * (x - x0) ** 2
        true = true - np.nanmin(true[ok])
        got = got - np.nanmin(got[ok])
        # on compare là où il y a de la statistique (cœur des fenêtres)
        core = ok & (x > 1.05) & (x < 1.95)
        self.assertLess(float(np.max(np.abs(got[core] - true[core]))), 1.0)      # kJ/mol
        self.assertEqual(int(np.sum(counts)), 11 * 4000)

    def test_overlap_check_flags_a_gap(self):
        start = WORKER.index("def overlap_check(")
        end = WORKER.index("def wham(")
        ns = {"np": np, "math": math}
        exec(WORKER[start:end], ns)
        check = ns["overlap_check"]
        rng = np.random.default_rng(7)
        close = [{"center": 1.0, "spring": 1000.0, "samples": rng.normal(1.0, 0.05, 500).tolist()},
                 {"center": 1.05, "spring": 1000.0, "samples": rng.normal(1.05, 0.05, 500).tolist()}]
        far = [{"center": 1.0, "spring": 1000.0, "samples": rng.normal(1.0, 0.01, 500).tolist()},
               {"center": 3.0, "spring": 1000.0, "samples": rng.normal(3.0, 0.01, 500).tolist()}]
        self.assertFalse(check(close)["poor"])
        self.assertTrue(check(far)["poor"])              # fenêtres sans recouvrement : signalé


class ReproCodes(unittest.TestCase):
    def test_md_code_roundtrip(self):
        from lilian.repro import code
        s = mdrun.MdSettings(task="smd", pdb="1iep.pdb", temperature=310.0, smd_velocity=0.005,
                             smd_spring=1200.0, smd_distance=4.0, smd_repeats=3, production_ns=2.0, seed=4242)
        txt = code.encode_md(s.__dict__)
        self.assertTrue(txt.startswith("LIL1,MD,"))
        q = code.decode(txt)
        self.assertEqual(q["task"], "smd")
        self.assertAlmostEqual(q["md_options"]["temperature"], 310.0)
        self.assertAlmostEqual(q["md_options"]["smd_velocity"], 0.005)
        self.assertEqual(q["md_options"]["smd_repeats"], 3)
        self.assertEqual(q["md_options"]["seed"], 4242)


if __name__ == "__main__":
    unittest.main()
