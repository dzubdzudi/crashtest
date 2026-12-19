"""Tests du criblage : lecture du CSV, blocs, filtres, reprise après arrêt, code de reproductibilité.

Tout tourne sans moteur externe : seuls les blocs RDKit (descripteurs, PAINS, conformères) sont exécutés.
"""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from lilian.repro import code as repro
from lilian.screen import blocks as B
from lilian.screen import pipeline as P

CSV = """ID;SMILES
aspirine;CC(=O)Oc1ccccc1C(=O)O
cafeine;Cn1cnc2c1c(=O)n(C)c(=O)n2C
cholesterol;CC(C)CCCC(C)C1CCC2(C)C1CCC1C2CC=C2CC(O)CCC12C
sel;CC(=O)[O-].[Na+]
doublon;CC(=O)Oc1ccccc1C(=O)O
casse;ceci-n-est-pas-un-smiles
quercetine;O=c1c(O)c(-c2ccc(O)c(O)c2)oc2cc(O)cc(O)c12
"""


def write_csv(text: str = CSV, name: str = "lig.csv") -> Path:
    d = Path(tempfile.mkdtemp())
    f = d / name
    f.write_text(text, encoding="utf-8")
    return f


class CsvReading(unittest.TestCase):
    def test_reads_and_reports_problems(self):
        f = write_csv()
        rows, stats = P.read_csv(f)
        self.assertEqual(stats["lues"], 7)
        self.assertEqual(stats["illisibles"], 1)
        self.assertEqual(stats["doublons"], 1)
        self.assertEqual(len(P.alive(rows)), 5)
        out = {r["ID"]: r.get("_out") for r in rows}
        self.assertIn("illisible", out["casse"])
        self.assertIn("doublon", out["doublon"])

    def test_header_must_be_id_then_smiles(self):
        f = write_csv("Nom;Structure\na;CCO\n")
        with self.assertRaises(ValueError) as e:
            P.read_csv(f)
        self.assertIn("ID", str(e.exception))

    def test_separator_is_detected(self):
        for sep in (",", ";", "\t"):
            f = write_csv(f"ID{sep}SMILES\na{sep}CCO\nb{sep}CCC\n", name=f"s{ord(sep)}.csv")
            rows, stats = P.read_csv(f)
            self.assertEqual(len(P.alive(rows)), 2, sep)

    def test_limit(self):
        f = write_csv()
        rows, _ = P.read_csv(f, limit=2)
        self.assertEqual(len(P.alive(rows)), 2)


class BlocksBehaviour(unittest.TestCase):
    def setUp(self):
        self.f = write_csv()

    def _chain(self, kinds):
        chain = [B.default_block(k) for k in kinds]
        chain[0]["params"]["path"] = str(self.f)
        return chain

    def test_physchem_values_are_sensible(self):
        chain = self._chain(["csv", "physchem"])
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        self.assertTrue(res["ok"])
        asp = next(r for r in res["rows"] if r["ID"] == "aspirine")
        self.assertAlmostEqual(float(asp["mw"]), 180.16, delta=0.2)      # masse molaire de l'aspirine
        self.assertEqual(int(asp["hbd"]), 1)
        self.assertGreater(float(asp["tpsa"]), 60.0)

    def test_filter_excludes_and_says_why(self):
        chain = self._chain(["csv", "physchem"])
        chain[1]["filters"] = {"mw": {"on": True, "min": None, "max": 200.0}}
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        chol = next(r for r in res["rows"] if r["ID"] == "cholesterol")
        self.assertTrue(chol["_out"])
        self.assertIn("mw", chol["_out"])
        self.assertIn("200", chol["_out"])
        self.assertIsNotNone(chol.get("mw"))                            # la valeur reste visible
        self.assertTrue(any(r["ID"] == "aspirine" and not r.get("_out") for r in res["rows"]))

    def test_lipinski_counts_violations(self):
        chain = self._chain(["csv", "lipinski"])
        chain[1]["params"]["max_violations"] = 0
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        chol = next(r for r in res["rows"] if r["ID"] == "cholesterol")
        self.assertGreaterEqual(float(chol["lipinski_violations"]), 1.0)   # logP du cholestérol > 5
        self.assertTrue(chol["_out"])
        chain[1]["params"]["max_violations"] = 2
        res2 = P.run_chain(chain, Path(tempfile.mkdtemp()))
        chol2 = next(r for r in res2["rows"] if r["ID"] == "cholesterol")
        self.assertFalse(chol2.get("_out"))

    def test_pains_flags_quercetin(self):
        chain = self._chain(["csv", "pains"])
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        q = next(r for r in res["rows"] if r["ID"] == "quercetine")
        self.assertGreaterEqual(float(q["pains_hits"]), 1.0)
        self.assertTrue(q["_out"])
        chain[1]["params"]["drop"] = False                              # compter sans écarter
        res2 = P.run_chain(chain, Path(tempfile.mkdtemp()))
        q2 = next(r for r in res2["rows"] if r["ID"] == "quercetine")
        self.assertGreaterEqual(float(q2["pains_hits"]), 1.0)
        self.assertFalse(q2.get("_out"))

    def test_standardise_desalts(self):
        chain = self._chain(["csv", "standardise"])
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        sel = next(r for r in res["rows"] if r["ID"] == "sel")
        self.assertEqual(float(sel["n_fragments"]), 2.0)
        self.assertNotIn("Na", str(sel["canonical"]))                   # le contre-ion est parti

    def test_substructure_required_and_forbidden(self):
        chain = self._chain(["csv", "substructure"])
        chain[1]["params"] = {"smarts": "c1ccccc1", "mode": "obligatoire"}
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        caf = next(r for r in res["rows"] if r["ID"] == "cafeine")
        self.assertTrue(caf["_out"])                                     # pas de benzène dans la caféine
        chain[1]["params"]["mode"] = "interdit"
        res2 = P.run_chain(chain, Path(tempfile.mkdtemp()))
        asp = next(r for r in res2["rows"] if r["ID"] == "aspirine")
        self.assertTrue(asp["_out"])

    def test_rank_keeps_best(self):
        chain = self._chain(["csv", "physchem", "rank"])
        chain[2]["params"] = {"column": "mw", "ascending": True, "keep": 2}
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        self.assertEqual(res["survivors"], 2)
        kept = sorted(float(r["mw"]) for r in P.alive(res["rows"]))
        others = [float(r["mw"]) for r in res["rows"] if r.get("_out") and r.get("mw")]
        self.assertTrue(all(k <= min(others) for k in kept))

    def test_chain_must_start_with_csv(self):
        res = P.run_chain([B.default_block("physchem")], Path(tempfile.mkdtemp()))
        self.assertFalse(res["ok"])
        self.assertIn("CSV", res["error"])

    def test_errors_do_not_stop_the_chain(self):
        chain = self._chain(["csv", "substructure"])
        chain[1]["params"] = {"smarts": "ceci n'est pas un smarts", "mode": "obligatoire"}
        res = P.run_chain(chain, Path(tempfile.mkdtemp()))
        self.assertTrue(res["ok"])
        self.assertTrue(all("erreur" in str(r.get("_out", "")) for r in res["rows"] if r["ID"] == "aspirine"))


class ResumeAndFiles(unittest.TestCase):
    def test_resume_after_stop(self):
        f = write_csv()
        chain = [B.default_block(k) for k in ("csv", "physchem", "lipinski", "sa")]
        chain[0]["params"]["path"] = str(f)
        wd = Path(tempfile.mkdtemp())
        calls = {"n": 0}

        def cancel():
            calls["n"] += 1
            return calls["n"] > 10
        first = P.run_chain(chain, wd, cancel=cancel)
        self.assertFalse(first["ok"])
        state = P.load_state(wd)
        self.assertIsNotNone(state)
        self.assertGreaterEqual(state["done"], 1)
        second = P.run_chain(chain, wd)
        self.assertTrue(second["ok"])
        self.assertTrue(any("sa_score" in r for r in P.alive(second["rows"])))

    def test_writes_two_csv_files(self):
        f = write_csv()
        chain = [B.default_block("csv"), B.default_block("pains")]
        chain[0]["params"]["path"] = str(f)
        wd = Path(tempfile.mkdtemp())
        res = P.run_chain(chain, wd)
        self.assertTrue((wd / "resultats.csv").exists())
        self.assertTrue((wd / "survivantes.csv").exists())
        all_txt = (wd / "resultats.csv").read_text(encoding="utf-8-sig")
        keep_txt = (wd / "survivantes.csv").read_text(encoding="utf-8-sig")
        self.assertIn("quercetine", all_txt)                 # écartée, mais présente avec sa raison
        self.assertNotIn("quercetine", keep_txt)


class ScreenCodes(unittest.TestCase):
    def test_round_trip_is_exact(self):
        chain = [B.default_block("csv"), B.default_block("physchem"), B.default_block("dock")]
        chain[0]["params"]["path"] = "C:/mes travaux/ligands, v2.csv"
        chain[1]["filters"] = {"mw": {"on": True, "min": None, "max": 450.0},
                               "logp": {"on": True, "min": -1.0, "max": 5.0}}
        chain[2]["params"].update({"targets": "1IEP;2FAS", "metals": "ZN;MG", "seed": 4242})
        q = repro.decode(repro.encode_screen(chain, "ligands.csv", 4242))
        self.assertEqual([b["kind"] for b in q["blocks"]], ["csv", "physchem", "dock"])
        self.assertEqual(q["blocks"][0]["params"]["path"], "C:/mes travaux/ligands, v2.csv")
        self.assertEqual(q["blocks"][2]["params"]["targets"], "1IEP;2FAS")
        self.assertEqual(q["blocks"][2]["params"]["metals"], "ZN;MG")
        self.assertEqual(q["blocks"][1]["filters"]["mw"], {"on": True, "min": None, "max": 450.0})
        self.assertEqual(q["blocks"][1]["filters"]["logp"], {"on": True, "min": -1.0, "max": 5.0})
        self.assertEqual(q["seed"], 4242)

    def test_difficulty_is_declared_for_every_block(self):
        for d in B.BLOCKS:
            self.assertIn(d.difficulty, (1, 2, 3, 4, 5), d.kind)
            self.assertTrue(d.help and d.cost, d.kind)
            self.assertIn(d.difficulty, B.DIFFICULTY_LABEL)

    def test_heavy_blocks_declare_their_needs(self):
        for kind in ("xtb_opt", "xtb_freq", "dft", "dock"):
            self.assertTrue(B.BY_KIND[kind].needs, kind)
            self.assertGreaterEqual(B.BY_KIND[kind].difficulty, 4, kind)




class MaterialsAndMethods(unittest.TestCase):
    """Le « Materials and Methods » est en anglais : il doit nommer les blocs en anglais et numéroter ses références."""

    def test_screening_paragraph_is_english_and_cited(self):
        from lilian import methods
        chain = [B.default_block(k) for k in ("csv", "physchem", "lipinski", "pains", "xtb_freq", "dock")]
        chain[1]["filters"] = {"mw": {"on": True, "min": None, "max": 450.0}}
        chain[5]["params"].update({"targets": "1IEP", "seed": 4242})
        txt = methods.generate([{"kind": "screen", "title": "s", "params": {"chain": chain},
                                 "summary": {"total": 1000, "survivors": 12}, "code": "LIL1,SCREEN,x"}])
        body = txt[:txt.index("REFERENCES")]
        self.assertIn("Physicochemical descriptors", body)
        self.assertIn("Lipinski rule of five", body)
        self.assertIn("mw <= 450", body)
        self.assertIn("seed 4242", body)
        self.assertNotIn("Propriétés physico-chimiques", body)      # pas de français dans un texte anglais
        self.assertNotIn("Règle de cinq", body)
        self.assertIn("[1]", body)                                   # références numérotées
        self.assertIn("Lipinski", txt[txt.index("REFERENCES"):])

    def test_md_paragraph_states_the_jarzynski_caveat(self):
        from lilian import methods
        txt = methods.generate([{"kind": "md", "title": "m",
                                 "params": {"task": "smd", "ph": 7.4, "protein_ff": "amber14-all.xml",
                                            "water_model": "tip3p", "ligand_sdf": "l.sdf", "smd_repeats": 3,
                                            "seed": 7},
                                 "summary": {"dG_jarzynski": -31.2}, "code": "LIL1,MD,SMD,MD,x"}])
        self.assertIn("Steered molecular dynamics", txt)
        self.assertIn("Jarzynski", txt)
        self.assertIn("biased", txt)                                 # la limite est écrite, pas cachée
        self.assertIn("seed was 7", txt)

    def test_every_block_has_an_english_label(self):
        for d in B.BLOCKS:
            self.assertTrue(d.label_en, d.kind)


class ScreeningInterface(unittest.TestCase):
    """La fenêtre de criblage refaite : canevas dominant, liaisons manuelles, annulation, sorties CSV."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w.show()
        for _ in range(3):
            self.app.processEvents()
        w.resize(1500, 900)
        for _ in range(3):
            self.app.processEvents()
        return w

    def test_csv_block_is_there_at_opening_and_nothing_is_linked(self):
        w = self._win()
        self.assertEqual([b["kind"] for b in w.chain], ["csv"])
        self.assertEqual(w.canvas.links, [], "aucune liaison ne doit exister par défaut")

    def test_canvas_takes_at_least_three_quarters_of_the_window(self):
        w = self._win()
        self.assertGreaterEqual(w.canvas_share(), 0.75,
                                "le canevas doit occuper au moins 75 %% de la fenêtre (mesuré : %.1f %%)"
                                % (100 * w.canvas_share()))

    def test_links_are_manual_and_decide_the_order(self):
        w = self._win()
        w._add_kind("pains")
        w._add_kind("lipinski")
        self.assertEqual(w.canvas.links, [])
        w.chain[1]["pos"] = [900.0, 36.0]
        w.chain[2]["pos"] = [500.0, 36.0]
        self.assertEqual([w.chain[i]["kind"] for i in w.canvas.order()], ["csv", "lipinski", "pains"])
        self.assertTrue(w.canvas.add_link(0, 1))
        self.assertTrue(w.canvas.add_link(1, 2))
        self.assertEqual([w.chain[i]["kind"] for i in w.canvas.order()], ["csv", "pains", "lipinski"])

    def test_no_cycle_can_be_created(self):
        w = self._win()
        w._add_kind("physchem")
        self.assertTrue(w.canvas.add_link(0, 1))
        self.assertFalse(w.canvas.add_link(1, 0), "une boucle doit être refusée")

    def test_link_close_blocks(self):
        w = self._win()
        w._add_kind("standardise")
        w._add_kind("physchem")
        w.chain[0]["pos"] = [0.0, 0.0]
        w.chain[1]["pos"] = [300.0, 0.0]
        w.chain[2]["pos"] = [600.0, 0.0]
        self.assertEqual(w.canvas.link_close_blocks(), 2)
        self.assertEqual([w.chain[i]["kind"] for i in w.canvas.order()], ["csv", "standardise", "physchem"])

    def test_undo_brings_back_a_deleted_brick(self):
        w = self._win()
        w._add_kind("pains")
        self.assertEqual(len(w.chain), 2)
        w._remove(1)
        self.assertEqual(len(w.chain), 1)
        w.undo()
        self.assertEqual([b["kind"] for b in w.chain], ["csv", "pains"])

    def test_zoom_goes_up_to_zoom_in(self):
        """« vers le haut ça zoome, vers le bas ça dézoome » — y compris sur pavé tactile."""
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        w = self._win()
        c = w.canvas
        c.zoom = 1.0

        def wheel(dy):
            e = QWheelEvent(QPointF(100, 100), QPointF(100, 100), QPoint(0, 0), QPoint(0, dy),
                            Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
            c.wheelEvent(e)
        wheel(-120)
        self.assertGreater(c.zoom, 1.0, "le geste vers le haut doit agrandir")
        z = c.zoom
        wheel(+120)
        self.assertLess(c.zoom, z, "le geste vers le bas doit réduire")

    def test_information_is_written_on_the_bricks(self):
        w = self._win()
        w._add_kind("lipinski")
        blk = w.chain[1]
        blk["metrics"] = ["mw", "logp"]
        blk["filters"] = {"mw": {"on": True, "min": None, "max": 500.0},
                          "logp": {"on": True, "min": -1.0, "max": 5.0}}
        title, lines, diff, _col = w._brick_look(blk)
        joined = " | ".join(lines)
        self.assertIn("Masse molaire", joined)
        self.assertIn("≤ 500", joined)
        self.assertIn("-1 ≤ logP ≤ 5", joined)
        self.assertEqual(diff, 1)
        self.assertTrue(title)

    def test_png_export_is_600_dpi(self):
        w = self._win()
        w._add_kind("physchem")
        img = w.canvas.render_image(600)
        self.assertGreater(img.width(), 1000)
        self.assertAlmostEqual(img.dotsPerMeterX() * 0.0254, 600, delta=1.0)

    def test_full_run_through_the_window_produces_every_csv(self):
        w = self._win()
        d = Path(tempfile.mkdtemp())
        src = d / "in.csv"
        src.write_text("ID;SMILES\nA1;CCO\nA2;O=C1C=CC(=O)C=C1\nA3;pas-un-smiles\n", encoding="utf-8")
        w.chain[0].setdefault("params", {})["path"] = str(src)
        w._add_kind("pains")
        w.canvas.link_close_blocks()
        w._workdir = lambda: d
        w.start()
        self.assertIsNotNone(w.thread)
        w.thread.wait(60000)
        for _ in range(5):
            self.app.processEvents()
        res = w.result
        self.assertTrue(res.get("ok"), res.get("error"))
        files = res["files"]
        self.assertTrue(Path(files["final"]).exists())
        self.assertTrue(Path(files["complet"]).exists())
        self.assertTrue(files["etapes"], "il doit y avoir au moins un CSV intermédiaire")
        txt = Path(files["etapes"][-1]).read_text(encoding="utf-8-sig")
        self.assertIn("raison", txt)
        self.assertIn("A2", txt)
        self.assertTrue(all(b.isEnabled() for b in w.out_buttons))


if __name__ == "__main__":
    unittest.main()
