import tempfile
import unittest
from pathlib import Path

from lilian import methods
from lilian.project2 import LilianProject


class ProjectTests(unittest.TestCase):
    def test_sessions_molecules_results(self):
        # LE PROJET EST FERMÉ QUOI QU'IL ARRIVE. Sans cela, une assertion qui tombe laisse le
        # fichier ouvert, et sous Windows le nettoyage du dossier temporaire échoue à son tour :
        # l'erreur qu'on voulait lire disparaît derrière un « WinError 32 ».
        with tempfile.TemporaryDirectory() as d:
            p = LilianProject.create(Path(d) / "essai")
            self.addCleanup(lambda: p.close())
            self.assertTrue(p.path.name.endswith(".lilian"))
            s1 = p.sessions()[0]["id"]
            s2 = p.add_session()
            p.rename_session(s2, "aspirine")
            m = p.save_molecule(s1, "eau", "3\neau\nO 0 0 0\nH 1 0 0\nH 0 1 0\n", "xyz")
            p.save_molecule(s1, "eau2", "3\nx\nO 0 0 0\nH 1 0 0\nH 0 1 0\n", "xyz", m)      # mise à jour, pas de doublon
            self.assertEqual(len(p.molecules(s1)), 1)
            run = p.new_run_dir("xtb_opt")
            rid = p.add_result(s1, "dft", "opt", {"engine": "xtb", "level": "--gfn 2", "task": "opt", "charge": 0},
                               {"E": -5.07}, "LIL1,XTB,GFN2,OPT", str(run))
            row = p.results(s1)[0]
            self.assertEqual((row["kind"], row["summary"]["E"]), ("dft", -5.07))
            self.assertEqual(p.result_folder(row), run.resolve())
            txt = methods.generate(p.results(s1))
            self.assertIn("GFN2-xTB", txt)
            self.assertIn("REFERENCES", txt)
            p.delete_result(rid)
            p.delete_session(s2)
            p.close()
            # `q` n'était jamais refermé : son handle SQLite empêchait Windows d'effacer le
            # dossier temporaire, même lorsque toutes les assertions passaient.
            with LilianProject.open(Path(d) / "essai.lilian") as q:
                self.assertEqual((len(q.sessions()), len(q.results(s1))), (1, 0))

    def test_not_a_project(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.lilian"
            f.write_text("pas une base", encoding="utf-8")
            with self.assertRaises(ValueError):
                LilianProject.open(f)


if __name__ == "__main__":
    unittest.main()
