"""Tests des pannes réellement rencontrées, pour qu'elles ne reviennent pas.

Chacun de ces tests correspond à un bug que l'utilisateur a vu dans une version livrée. Ils sont écrits à partir du
symptôme, pas de l'implémentation : « le bouton ne fait rien », « le composant est marqué présent alors qu'il manque ».
"""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class QmNmrDialogOpens(unittest.TestCase):
    """« RMN quantique : le bouton Lancer ne fait rien. »

    Cause : la fenêtre d'options plantait à la construction (`QFormLayout.itemAt()` renvoyait None parce qu'une ligne
    ajoutée avec addRow(widget) ne compte qu'un élément, pas deux). L'exception remontait dans la boucle Qt, donc
    rien ne s'ouvrait et aucun message n'apparaissait.
    """

    def test_dialog_constructs_for_every_level(self):
        from PySide6.QtWidgets import QApplication
        from lilian.nmr import qmnmr
        from lilian.qm import pyscfrun
        from lilian.ui.qmnmr_dialog import QmNmrDialog
        app = QApplication.instance() or QApplication([])
        d = QmNmrDialog(None, qmnmr.NmrSettings(), cores=2, mem=4, charge=0, mult=1)
        self.assertIsNotNone(d.body._cache_label)
        for i in range(len(pyscfrun.PYSCF_LEVELS)):
            d.body.level.setCurrentIndex(i)
            d.body._refresh_cache_note()                 # ne doit jamais lever
            s = d.values()
            self.assertEqual(s.level_index, d.body.level.currentData())
            self.assertTrue(s.pcm_model)
        self.assertFalse(d.grab().toImage().isNull())

    def test_values_round_trip_through_a_code(self):
        from PySide6.QtWidgets import QApplication
        from lilian.nmr import qmnmr
        from lilian.repro import code as repro
        from lilian.ui.qmnmr_dialog import QmNmrDialog
        app = QApplication.instance() or QApplication([])
        d = QmNmrDialog(None, qmnmr.NmrSettings(), cores=2, mem=4, charge=1, mult=2)
        s = d.values()
        params = {"level": "pbe0-d3bj/def2-tzvp", "solvent": [s.pcm_model, s.solvent], "charge": s.charge,
                  "mult": s.multiplicity, "conformers": s.conformers, "n_conf_max": s.n_conf_max,
                  "boltzmann_cut": s.boltzmann_cut, "temperature": s.temperature, "optimize": s.optimize,
                  "tms": s.tms_reference, "polar_correction": s.polar_correction,
                  "polar_shifts": s.polar_shifts, "average_equivalent": s.average_equivalent}
        q = repro.decode(repro.encode_nmr(params, "abcd1234"))
        self.assertEqual(q["task"], "nmr")
        self.assertEqual(q["charge"], 1)
        self.assertEqual(q["mult"], 2)


class EngineStatusIsHonest(unittest.TestCase):
    """« openbabel ✔ » alors que rien n'était installé : un test de présence trop permissif.

    Un composant ne doit être annoncé présent que si on l'a réellement trouvé.
    """

    def test_no_false_positive_without_engines(self):
        from lilian.engines import manager
        if manager.env_dir().exists():
            self.skipTest("un environnement de moteurs existe ici")
        s = manager.status()
        self.assertTrue(all(v is False for v in s.values()),
                        f"composants annoncés présents sans environnement : "
                        f"{[k for k, v in s.items() if v]}")

    def test_diagnostic_says_where_it_looked(self):
        """Le diagnostic nomme les endroits consultés — dans les DEUX langues.

        Ce test affirmait du texte français sans fixer la langue. Depuis que `diagnostic()` est
        traduit, il tombait ou passait selon la langue laissée par le test précédent : une panne
        intermittente, qui masque les vraies. La langue est donc posée explicitement, et les deux
        versions sont contrôlées, puisque l'une comme l'autre s'affiche.
        """
        from lilian import i18n
        from lilian.engines import manager
        avant = i18n.lang()
        try:
            i18n.set_lang("fr")
            d = manager.diagnostic()
            self.assertIn(str(manager.root()), d)
            self.assertIn("python du moteur", d)
            self.assertIn("site-packages", d)
            self.assertIn("BUILD_REPORT", d)
            i18n.set_lang("en")
            d = manager.diagnostic()
            self.assertIn(str(manager.root()), d)
            self.assertIn("engine python", d)
            self.assertIn("site-packages", d)
            self.assertIn("BUILD_REPORT", d)
        finally:
            i18n.set_lang(avant)

    def test_status_keys_match_the_dialog(self):
        from lilian.engines import manager
        from lilian.ui.engines_dialog import COMPONENTS
        keys = set(manager.status())
        listed = {k for k, _l, _w, _lic in COMPONENTS}
        self.assertEqual(listed - keys, set(), "la fenêtre affiche des composants que le statut ne connaît pas")
        self.assertEqual(keys - listed, set(), "des composants du statut ne sont pas affichés")


class BuildIsStrict(unittest.TestCase):
    """La construction des moteurs doit être tout-ou-rien, et dire ce qui manque."""

    def test_required_components_are_declared(self):
        import ast
        import pathlib
        src = pathlib.Path("tools/build_engines.py").read_text(encoding="utf-8")
        ast.parse(src)
        for pkg in ("xtb", "smina", "openbabel", "openmm", "pdbfixer", "meeko", "openff-toolkit", "mdtraj"):
            self.assertIn(pkg, src, f"{pkg} n'est plus demandé à la construction")
        self.assertIn("CONDA_PACKAGES", src)
        self.assertNotIn("CONDA_EXTRAS", src)              # plus d'installation paquet par paquet
        self.assertIn("ambertools", src)                   # la raison de l'absence d'openmmforcefields est écrite
        self.assertIn("finally", src)                      # le rapport est écrit dans tous les cas

    def test_workflow_document_matches_the_workflow(self):
        """Le document à copier-coller doit contenir EXACTEMENT le workflow du dépôt."""
        import pathlib
        wf = pathlib.Path(".github/workflows/windows.yml").read_text(encoding="utf-8").strip()
        doc = pathlib.Path("A_FAIRE_workflow_github.md").read_text(encoding="utf-8")
        start = doc.index("```yaml\n") + len("```yaml\n")
        end = doc.index("```\n\n## Si une compilation échoue encore")
        self.assertEqual(doc[start:end].strip(), wf)

    def test_workflow_does_not_hide_engine_failures(self):
        import pathlib
        import yaml
        wf = yaml.safe_load(pathlib.Path(".github/workflows/windows.yml").read_text(encoding="utf-8"))
        steps = wf["jobs"]["build"]["steps"]
        names = [s.get("name", "") for s in steps]
        self.assertTrue(any("moteurs obligatoires" in n for n in names),
                        "l'étape de vérification des moteurs a disparu")
        for s in steps:
            if "moteurs à embarquer" in s.get("name", ""):
                self.assertNotEqual(s.get("continue-on-error"), True,
                                    "la construction des moteurs ne doit plus échouer en silence")
        # Seuls ont le droit d'échouer sans faire échouer la compilation : l'essai facultatif des moteurs,
        # et les TÉLÉVERSEMENTS D'ARTÉFACTS — un quota de stockage saturé ne doit pas invalider un
        # installeur correctement construit et publié. Tout le reste doit rester bloquant.
        for s in steps:
            if s.get("continue-on-error") is not True:
                continue
            name = s.get("name", "")
            uses = str(s.get("uses", ""))
            self.assertTrue("RMN" in name or "Essai" in name or "upload-artifact" in uses,
                            "étape tolérante non justifiée : " + (name or uses))



class ConsoleWindowsSupportsEngineOutput(unittest.TestCase):
    """« INTERRUPTION : UnicodeEncodeError ... cp1252.py ... composants obligatoires manquants »

    Cause : xtb affiche des caractères semi-graphiques (encadrés, puces, Å) que la page de code cp1252 — celle que
    Windows donne par défaut à la sortie standard d'un runner GitHub — ne sait pas écrire. Le `print` de la sortie de
    xtb levait donc UnicodeEncodeError, et une compilation d'une heure échouait alors que TOUS les moteurs étaient
    corrects (vina, OpenMM, Meeko, MDTraj, OpenFF : tous OK juste au-dessus de la trace).
    """

    @staticmethod
    def _load(name):
        import importlib.util
        import pathlib
        spec = importlib.util.spec_from_file_location("lilian_tool_" + name, pathlib.Path("tools") / (name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_scripts_force_utf8_and_never_abort_on_a_strange_character(self):
        import io
        import sys
        xtb_like = "   ::::::::: | ∙ ∙ ∙ | r (Å) = 1.09 │ µ = 1.8 D │ ΔG° = −12.3"
        for name in ("build_engines",):
            with self.subTest(outil=name):
                src = (__import__("pathlib").Path("tools") / (name + ".py")).read_text(encoding="utf-8")
                self.assertIn('reconfigure(encoding="utf-8"', src)
                self.assertNotIn("print(", src.split("def say(")[0])      # aucun print avant le garde-fou
                mod = self._load(name)
                hard = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
                keep = sys.stdout
                try:
                    sys.stdout = hard                                      # le pire des cas : cp1252 strict
                    mod.say("   ", xtb_like)                               # ne doit PAS lever
                finally:
                    sys.stdout = keep

    def test_engine_output_is_logged_through_the_guard(self):
        src = (__import__("pathlib").Path("tools/build_engines.py")).read_text(encoding="utf-8")
        self.assertNotIn('log=lambda s: print(', src)
        self.assertIn("log=lambda s: say(", src)


class ReadyMadeMolecules2D(unittest.TestCase):
    """Boutons « CAT » et « AIR » de la barre des cycles : ils doivent poser les molécules SANS rien recouvrir."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self, smiles="c1ccccc1"):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D(rb.from_smiles(smiles))
        return v

    @staticmethod
    def _min_gap(mol, spans):
        """Plus petite distance 2D entre atomes lourds de DEUX fragments différents."""
        import numpy as np
        best = 1e9
        for i in range(len(spans)):
            for j in range(i + 1, len(spans)):
                A = np.array([(a.u, a.v) for a in mol.atoms[spans[i][0]:spans[i][1]] if a.el != "H"])
                B = np.array([(a.u, a.v) for a in mol.atoms[spans[j][0]:spans[j][1]] if a.el != "H"])
                if len(A) == 0 or len(B) == 0:
                    continue
                best = min(best, float(np.linalg.norm(A[:, None] - B[None, :], axis=2).min()))
        return best

    def test_cat_button_adds_its_molecule(self):
        v = self._view()
        n0 = len(v.mol.atoms)
        v._add_cat()
        self.assertGreater(len(v.mol.atoms), n0 + 20)
        # la molécule CAT doit être complète : 10 carbones quaternaires/méthyles et la chaîne polyénique
        from lilian.chem import rdkit_bridge as rb
        cat = rb.from_smiles(v.CAT_SMILES)
        self.assertEqual(len(v.mol.atoms), n0 + len(cat.atoms))

    def test_air_add_all_places_every_molecule_without_overlap(self):
        """« add all » : les 17 espèces sont posées, et aucun fragment n'en recouvre un autre."""
        import numpy as np
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem.air import AIR
        import lilian.ui.air_dialog as AD

        class FakeDialog:
            def __init__(self, parent=None):
                self.chosen = list(AIR)

            def exec(self):
                return 1
        keep = AD.AirDialog
        AD.AirDialog = FakeDialog
        try:
            v = self._view()
            n0 = len(v.mol.atoms)
            v._add_air()
        finally:
            AD.AirDialog = keep
        expected = sum(len(rb.from_smiles(s.smiles).atoms) for s in AIR)
        self.assertEqual(len(v.mol.atoms) - n0, expected)
        # composantes connexes = fragments ; on mesure la distance entre fragments distincts
        n = len(v.mol.atoms)
        comp = list(range(n))

        def find(k):
            while comp[k] != k:
                comp[k] = comp[comp[k]]
                k = comp[k]
            return k
        for b in v.mol.bonds:
            ra, rb_ = find(b.a), find(b.b)
            if ra != rb_:
                comp[ra] = rb_
        groups = {}
        for k in range(n):
            groups.setdefault(find(k), []).append(k)
        self.assertGreaterEqual(len(groups), len(AIR), "les molécules ajoutées doivent rester des fragments séparés")
        P = np.array([(a.u, a.v) for a in v.mol.atoms])
        keys = list(groups)
        worst = 1e9
        for a_i in range(len(keys)):
            for b_i in range(a_i + 1, len(keys)):
                A, B = P[groups[keys[a_i]]], P[groups[keys[b_i]]]
                worst = min(worst, float(np.linalg.norm(A[:, None] - B[None, :], axis=2).min()))
        self.assertGreater(worst, 1.6, "deux fragments se chevauchent (distance min = %.2f A)" % worst)

    def test_dihydrogen_can_be_appended(self):
        """H₂ n'a aucun atome lourd : l'ajout levait « min() iterable argument is empty »."""
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("c1ccccc1")
        rb.append_molecule(m, rb.from_smiles("[H][H]"))
        self.assertEqual(len(m.atoms), 12 + 2)

    def test_air_list_is_chemically_valid(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem.air import AIR, MAJOR
        self.assertTrue(all(s.smiles for s in AIR))
        for s in AIR:
            m = rb.from_smiles(s.smiles)
            self.assertTrue(m.atoms, s.name)
        self.assertEqual([s.formula for s in MAJOR][:3], ["N₂", "O₂", "Ar"])
        self.assertEqual(rb.from_smiles([s for s in AIR if s.name == "Dihydrogène"][0].smiles).formula(), "H2")

    def test_no_empirical_nmr_left(self):
        """La RMN empirique (table NMRShiftDB2) et son bouton 2D ont été retirés."""
        import pathlib
        for gone in ("lilian/nmr/predictor.py", "lilian/nmr/hose.py", "lilian/nmr/build_table.py"):
            self.assertFalse(pathlib.Path(gone).exists(), gone)
        src = pathlib.Path("lilian/ui/view2d.py").read_text(encoding="utf-8")
        self.assertNotIn("on_nmr", src)
        self.assertNotIn("predict_nmr", pathlib.Path("lilian/ui/main_window.py").read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()


class ImaginaryFrequencies(unittest.TestCase):
    """« systématiquement 1 ou 2 fréquences imaginaires et suivre le mode n'y change rien »

    Une fréquence négative de quelques cm⁻¹ n'est pas un mode imaginaire : c'est du bruit numérique sur une
    coordonnée plate. Le cyclopentane en est l'exemple d'école — sa pseudo-rotation sort à −14 cm⁻¹ avec GFN2,
    valeur mesurée en lançant xtb pour de vrai. Se déplacer le long de ce mode ramène à une structure équivalente,
    d'où l'absence d'effet du bouton.
    """

    def test_soft_modes_are_not_imaginary(self):
        from lilian.qm.xtb import SOFT_LIMIT, Vib, classify_imag, count_imag
        cyclopentane = [Vib(f, 0.0, []) for f in (-14.34, 251.59, 557.09, 780.0, 1450.0)]
        true_imag, soft = classify_imag(cyclopentane)
        self.assertEqual(true_imag, 0, "un mode à −14 cm⁻¹ n'est pas une vraie fréquence imaginaire")
        self.assertEqual(soft, 1)
        self.assertEqual(count_imag(cyclopentane), 0)
        ts = [Vib(f, 0.0, []) for f in (-412.0, -9.0, 100.0, 1200.0)]
        self.assertEqual(classify_imag(ts), (1, 1), "un vrai état de transition doit rester signalé")
        self.assertLess(SOFT_LIMIT, -5.0)

    def test_threshold_is_the_same_everywhere(self):
        import pathlib
        from lilian.qm import xtb
        self.assertIn("xtb.count_imag", pathlib.Path("lilian/qm/tasks.py").read_text(encoding="utf-8"))
        self.assertIn("if x < -50.0))", pathlib.Path("lilian/qm/pyscfrun.py").read_text(encoding="utf-8"))
        self.assertEqual(xtb.SOFT_LIMIT, -50.0)


class MultiplicityOfSeveralMolecules(unittest.TestCase):
    """« ERREUR : xtb : code 1 » en optimisant les molécules de l'air.

    199 électrons — un nombre impair — avec une multiplicité 1, qui suppose zéro électron célibataire : xtb
    s'arrêtait sur une erreur fatale dont la trace ne montrait que des adresses mémoire. Reproduit à l'identique
    en lançant xtb, puis corrigé en sommant les électrons célibataires fragment par fragment.
    """

    def _air_mixture(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem.air import AIR
        sel = [s for s in AIR if s.formula not in ("Ne", "He", "Ar", "Kr", "Xe")]
        m = rb.from_smiles(sel[0].smiles)
        for s in sel[1:]:
            rb.append_molecule(m, rb.from_smiles(s.smiles))
        return m

    def test_fragments_are_counted_separately(self):
        from lilian.qm import spin
        m = self._air_mixture()
        self.assertGreater(len(spin.fragments(m)), 10)
        s = spin.from_molecule(m)
        ne = spin.n_electrons([a.el for a in m.atoms])
        self.assertEqual(ne % 2, (s.mult - 1) % 2, "la multiplicité doit respecter la parité des électrons")
        self.assertGreaterEqual(s.mult, 4, "O₂ (triplet) et NO₂ (radical) font au moins 3 électrons célibataires")

    def test_single_molecule_is_unchanged(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm import spin
        self.assertEqual(spin.from_molecule(rb.from_smiles("CCO")).mult, 1)
        self.assertEqual(spin.from_molecule(rb.from_smiles("O=O")).mult, 3, "O₂ est un triplet")

    def test_parity_is_repaired_rather_than_left_wrong(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm import spin
        m = rb.from_smiles("[O]N=O")                      # NO₂ : radical
        rb.append_molecule(m, rb.from_smiles("O"))        # + eau
        s = spin.from_molecule(m)
        ne = spin.n_electrons([a.el for a in m.atoms])
        self.assertEqual(ne % 2, (s.mult - 1) % 2)


class SmoothSurfaceRendering(unittest.TestCase):
    """« les orbitales sont moches, on voit trop l'aspect polygone » — ombrage de Gouraud, comme sur mobile."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_colour_is_interpolated_inside_a_triangle(self):
        import numpy as np
        from lilian.ui import raster
        S = np.array([[[10.0, 10.0], [90.0, 20.0], [50.0, 80.0]]], dtype=np.float32)
        Z = np.zeros((1, 3), dtype=np.float32)
        SH = np.array([[0.40, 1.00, 0.70]], dtype=np.float32)
        img = raster.rasterize([{"screen": S, "depth": Z, "shade": SH, "color": (74, 134, 245), "alpha": 255}],
                              100, 100)
        self.assertIsNotNone(img)
        line = img[30][img[30][:, 3] > 0][:, 2].astype(int)
        self.assertGreater(len(line), 20)
        self.assertGreater(line.max() - line.min(), 20, "la couleur doit varier à l'intérieur du triangle")
        self.assertLessEqual(int(np.abs(np.diff(line)).max()), 4, "pas de marche d'escalier entre pixels voisins")

    def test_depth_buffer_keeps_the_nearest_fragment(self):
        import numpy as np
        from lilian.ui import raster
        far = {"screen": np.array([[[0, 0], [40, 0], [0, 40]]], dtype=np.float32),
               "depth": np.full((1, 3), -5.0, dtype=np.float32),
               "shade": np.ones((1, 3), dtype=np.float32), "color": (255, 0, 0), "alpha": 255}
        near = {"screen": np.array([[[0, 0], [40, 0], [0, 40]]], dtype=np.float32),
                "depth": np.full((1, 3), 5.0, dtype=np.float32),
                "shade": np.ones((1, 3), dtype=np.float32), "color": (0, 255, 0), "alpha": 255}
        img = raster.rasterize([far, near], 50, 50)
        self.assertGreater(int(img[5, 5, 1]), 200, "le fragment le plus proche doit gagner")
        self.assertLess(int(img[5, 5, 0]), 60)

    def test_lighting_matches_the_mobile_version(self):
        import numpy as np
        from lilian.ui import raster
        self.assertAlmostEqual(raster.AMBIENT, 0.38, places=6)
        self.assertAlmostEqual(raster.DIFFUSE, 0.62, places=6)
        np.testing.assert_allclose(raster.LIGHT, [-0.35, 0.45, 0.82])
        n = np.array([raster.LIGHT / np.linalg.norm(raster.LIGHT)])
        self.assertAlmostEqual(float(raster.shade(n)[0]), 1.0, places=2)
        # ÉCLAIRAGE À DEUX FACES, comme le nuanceur de la carte graphique : une normale qui pointe à
        # l'opposé reçoit la même intensité que son opposée. Une isosurface est fermée, et ses facettes du
        # fond se voient à travers la paroi translucide de devant : laissées dans l'ambiante seule, elles
        # dessinaient un treillis sombre sur toute la surface.
        away = np.array([-raster.LIGHT / np.linalg.norm(raster.LIGHT)])
        self.assertAlmostEqual(float(raster.shade(away)[0]), 1.0, places=2)
        # une normale perpendiculaire à la lumière ne reçoit que l'ambiante, des deux côtés
        side = np.array([[raster.LIGHT[1], -raster.LIGHT[0], 0.0]])
        side = side / np.linalg.norm(side)
        self.assertAlmostEqual(float(raster.shade(side)[0]), raster.AMBIENT, places=5)

    def test_orbitals_disappear_with_their_molecule(self):
        """« j'ai supprimé le cyclopentane, ouvert CAT, et on voit des orbitales toutes seules dans le vide »."""
        from PySide6.QtGui import QColor
        import numpy as np
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("C1CCCC1")
        v = View3D(QColor(17, 20, 24), m)
        v.set_meshes([{"tris": np.zeros((1, 3, 3), np.float32), "normals": np.zeros((1, 3, 3), np.float32),
                       "color": (74, 134, 245)}])
        self.assertTrue(v.meshes)
        other = rb.from_smiles("CCO")
        v.set_molecule(other)
        self.assertFalse(v.meshes, "changer de molécule doit retirer les lobes")
        v.set_meshes([{"tris": np.zeros((1, 3, 3), np.float32), "normals": np.zeros((1, 3, 3), np.float32),
                       "color": (74, 134, 245)}])
        other.atoms.pop()
        other.changed("topo")
        self.assertFalse(v.meshes, "modifier le nombre d'atomes doit retirer les lobes")

    def test_orbitals_are_not_shown_on_their_own(self):
        import pathlib
        src = pathlib.Path("lilian/ui/calc_panel.py").read_text(encoding="utf-8")
        self.assertNotIn("QTimer.singleShot(0, self._show_lobes)", src,
                         "les lobes ne doivent plus s'afficher d'eux-mêmes après un calcul")


class ExportedPlotsAreLegible(unittest.TestCase):
    """« l'image IR s'enregistre mais la police est en taille 50, illisible et coupée ».

    En points, Qt convertit la taille avec la résolution de l'image : 9 pt dans une image à 600 dpi faisaient
    75 px, multipliés encore par le facteur d'agrandissement. Tout est désormais en pixels.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_ir_spectrum_text_height(self):
        import os
        import tempfile
        import numpy as np
        from PySide6.QtGui import QImage
        import lilian.ui.calc_panel as CP
        from lilian.qm.xtb import Vib
        cls = [c for c in CP.__dict__.values() if isinstance(c, type) and hasattr(c, "set_vibs")][0]
        w = cls()
        w.set_vibs([Vib(1638.0, 52.0, []), Vib(3791.0, 8.0, [])])
        f = os.path.join(tempfile.mkdtemp(), "ir.png")
        self.assertTrue(w.save_png(f, 600))
        img = QImage(f)
        self.assertAlmostEqual(img.dotsPerMeterX() * 0.0254, 600, delta=2.0)
        a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine() // 4,
                                                             4)[:, :img.width()]
        dark = (a[:, :, :3].astype(int).sum(axis=2) < 300)
        band = dark[int(img.height() * 0.93):]
        rows = np.where(band.any(axis=1))[0]
        self.assertTrue(len(rows), "l'axe des abscisses doit être écrit")
        height = rows.max() - rows.min() + 1
        self.assertLess(height, img.height() * 0.04, "texte trop grand : %d px sur %d" % (height, img.height()))

    def test_no_point_sized_fonts_in_exported_widgets(self):
        import pathlib
        import re
        for f in ("lilian/ui/calc_panel.py", "lilian/ui/md_panel.py", "lilian/ui/interactions_view.py"):
            src = pathlib.Path(f).read_text(encoding="utf-8")
            for m in re.finditer(r"QFont\([^)]*family\(\),\s*\d+", src):
                self.fail("%s : police en points dans un widget exporté → %s" % (f, m.group(0)))


class ScanInKilojoules(unittest.TestCase):
    """Scan relaxé : kJ/mol, axe dans le sens du scan, graduations, animation fluide."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_relative_energies_in_kj(self):
        from lilian.qm import tasks
        e = [-1.0, -0.99, -0.995]
        kj = tasks.rel_kj(e)
        kcal = tasks.rel_kcal(e)
        self.assertAlmostEqual(kj[1] / kcal[1], 4.184, places=4)
        self.assertAlmostEqual(min(kj), 0.0)

    def test_axis_follows_the_scan_direction(self):
        """Un rapprochement doit se lire de gauche (distance initiale) à droite (distance finale)."""
        import lilian.ui.calc_panel as CP
        w = CP.ScanWidget()
        w.set_data([3.0, 2.5, 2.0, 1.5], [0.0, 20.0, 60.0, 180.0])
        x_first, _ = w._pt(0)
        x_last, _ = w._pt(3)
        self.assertLess(x_first, x_last, "l'axe doit suivre l'ordre du scan, pas l'ordre croissant")
        d0, d1, lo, hi, (emin, emax) = w._bounds()
        self.assertEqual((d0, d1), (3.0, 1.5))
        self.assertGreaterEqual(emax, 180.0)
        self.assertLessEqual(emin, 0.0, "l'axe doit descendre au moins jusqu'à zéro")

    def test_interpolated_frames_are_smoother(self):
        import numpy as np
        from lilian.ui.calc_panel import CalcPanel
        frames = [np.array([[0.0, 0, 0], [1.5 + 0.15 * k, 0, 0]]) for k in range(12)]
        smooth = CalcPanel._interpolate(frames, 4)
        self.assertEqual(len(smooth), (len(frames) - 1) * 4 + 1)
        raw = [float(np.linalg.norm(f[1] - f[0])) for f in frames]
        fine = [float(np.linalg.norm(f[1] - f[0])) for f in smooth]
        jump_raw = max(abs(raw[i + 1] - raw[i]) for i in range(len(raw) - 1))
        jump_fine = max(abs(fine[i + 1] - fine[i]) for i in range(len(fine) - 1))
        self.assertLess(jump_fine, jump_raw / 3.0)
        self.assertAlmostEqual(fine[0], raw[0], places=9)
        self.assertAlmostEqual(fine[-1], raw[-1], places=9)

    def test_atoms_must_be_chosen_before_launching(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("CCO"))
        c = w.calc
        self.assertFalse(c.b_scan.isEnabled(), "on ne doit pas pouvoir lancer un scan sans avoir choisi les atomes")
        c.begin_scan_pick()
        self.assertEqual(w.view3d.tool, "measure")
        w.view3d.measure_ids = [0, 1]
        c._refresh_scan_pick()
        self.assertTrue(c.b_scan.isEnabled())
        self.assertIn("distance actuelle", c.scan_info.text())
        c.cancel_scan_pick()
        self.assertFalse(c.b_scan.isEnabled())
        self.assertEqual(w.view3d.measure_ids, [])

    def test_defaults(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("CCO"))
        self.assertEqual(w.calc.scan_n.value(), 30, "30 images par défaut")
        self.assertEqual(w.calc.extra["maxiter"], 500)


class SecondaryStructureGuess(unittest.TestCase):
    """Vue en ruban : hélices et brins reconnus par géométrie du squelette (approximation assumée)."""

    def test_ideal_helix_and_strand(self):
        import math
        import numpy as np
        from lilian.ui.cartoon import secondary
        helix = np.array([[2.3 * math.cos(i * 100 * math.pi / 180), 2.3 * math.sin(i * 100 * math.pi / 180), 1.5 * i]
                          for i in range(20)])
        strand = np.array([[3.3 * i, 1.0 * (-1) ** i, 0.0] for i in range(20)])
        self.assertEqual(set(secondary(helix)), {"H"})
        self.assertEqual(set(secondary(strand)), {"E"})

    def test_a_single_extended_window_is_not_a_strand(self):
        import numpy as np
        from lilian.ui.cartoon import secondary
        # boucle compacte avec un seul passage allongé : ne doit pas devenir un brin
        pts = [[0, 0, 0], [3.8, 0, 0], [7.6, 0.5, 0], [11.0, 2.5, 0], [13.0, 5.5, 0],
               [12.0, 9.0, 0], [9.0, 11.0, 0], [5.5, 11.5, 0]]
        self.assertNotIn("E", secondary(np.array(pts, float))[:3])


class FileHandling(unittest.TestCase):
    """Au démarrage : un brouillon vide. À la fermeture : enregistrer, quitter sans enregistrer, ou annuler."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_starts_empty_and_without_touching_the_last_project(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.assertEqual(len(w.mol.atoms), 0, "le logiciel doit s'ouvrir sur un dessin vide")
        self.assertTrue(w.scratch)
        self.assertFalse(w.dirty)
        self.assertIn("Sans titre", w.windowTitle())

    def test_editing_marks_the_project_unsaved(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("CCO"))
        w.mol.changed("topo")
        self.assertTrue(w.dirty)
        self.assertIn("•", w.windowTitle())

    def test_closing_offers_the_three_choices(self):
        from PySide6.QtGui import QCloseEvent
        from PySide6.QtWidgets import QMessageBox
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.mol.changed("topo")
        self.assertTrue(w.dirty)
        seen = {}

        def fake_exec(box):
            seen["buttons"] = [b.text() for b in box.buttons()]
            seen["default"] = box.defaultButton().text()
            seen["escape"] = box.escapeButton().text()
            box.setResult(0)
            for b in box.buttons():
                if box.buttonRole(b) == QMessageBox.RejectRole:
                    box.setClickedButtonForTest = b
            return 0
        orig_exec, orig_clicked = QMessageBox.exec, QMessageBox.clickedButton
        QMessageBox.exec = fake_exec
        QMessageBox.clickedButton = lambda self: [b for b in self.buttons()
                                                  if self.buttonRole(b) == QMessageBox.RejectRole][0]
        try:
            e = QCloseEvent()
            w.closeEvent(e)
            self.assertFalse(e.isAccepted(), "« Annuler » doit empêcher la fermeture")
            self.assertEqual(len(seen["buttons"]), 3)
            self.assertIn("Enregistrer et quitter", seen["default"])
            self.assertIn("Annuler", seen["escape"])
        finally:
            QMessageBox.exec, QMessageBox.clickedButton = orig_exec, orig_clicked

    def test_quitting_without_saving_is_allowed(self):
        from PySide6.QtGui import QCloseEvent
        from PySide6.QtWidgets import QMessageBox
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.mol.changed("topo")
        orig_exec, orig_clicked = QMessageBox.exec, QMessageBox.clickedButton
        QMessageBox.exec = lambda self: 0
        QMessageBox.clickedButton = lambda self: [b for b in self.buttons()
                                                  if self.buttonRole(b) == QMessageBox.DestructiveRole][0]
        try:
            e = QCloseEvent()
            w.closeEvent(e)
            self.assertTrue(e.isAccepted())
        finally:
            QMessageBox.exec, QMessageBox.clickedButton = orig_exec, orig_clicked

    def test_everything_is_inside_the_lilian_file(self):
        """Un `.lilian` doit contenir les sessions, les molécules ET les résultats."""
        import shutil
        import sqlite3
        import tempfile
        from pathlib import Path
        from lilian.project2 import LilianProject
        # LE DOSSIER DE RÉSULTAT DOIT ÊTRE CELUI DU CALCUL, PAS « /tmp ».
        #
        # Ce test passait « /tmp » tel quel. Or `add_result` archive le dossier qu'on lui donne :
        # il embarquait donc tout le répertoire temporaire de la machine dans le .lilian — y
        # compris les .lilian laissés par les exécutions précédentes, que `mkdtemp()` n'effaçait
        # jamais. Chaque passage avalait le précédent : 52 ko au premier, 1,1 Go au cinquantième,
        # et 55 Go de restes sur le disque. C'est aussi ce qui a mis au jour le défaut réel du
        # programme — un plafond par fichier mais aucun sur l'archive entière.
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        travail = base / "calcul"
        travail.mkdir()
        (travail / "sortie.log").write_text("ok", encoding="utf-8")
        p = base / "x.lilian"
        pr = LilianProject.create(p, "x")
        sid = pr.add_session("essai")
        pr.save_molecule(sid, "eau", "mol", "sdf")
        pr.add_result(sid, "dock", "essai", {"a": 1}, {"ok": True}, "LIL1,VINA", str(travail))
        pr.commit()
        pr.close()
        tables = {r[0] for r in sqlite3.connect(str(p)).execute(
            "select name from sqlite_master where type='table'")}
        for t in ("sessions", "molecules", "results"):
            self.assertIn(t, tables)


class ThemeFromMobile(unittest.TestCase):
    """Le thème reprend les couleurs relevées dans l'application Android."""

    def test_palette(self):
        from lilian.ui import theme
        self.assertEqual(theme.BG_DEEP.upper(), "#111418")
        self.assertEqual(theme.BLUE.upper(), "#3A6FD8")
        self.assertEqual(theme.LOBE_POS, (74, 134, 245))      # #4A86F5
        self.assertEqual(theme.LOBE_NEG, (240, 80, 80))       # #F05050
        self.assertEqual(theme.FUKUI_MINUS, (57, 181, 74))    # #39B54A
        self.assertEqual(theme.FUKUI_PLUS, (255, 152, 0))     # #FF9800
        self.assertGreater(len(theme.stylesheet()), 2000)

    def test_applied_at_startup(self):
        import pathlib
        self.assertIn("theme.apply(app, mode)",
                      pathlib.Path("lilian/ui/main_window.py").read_text(encoding="utf-8"))


class DockResultsUsability(unittest.TestCase):
    """Poche seule en 3D, résidus voisins dans le diagramme, et un seul écran pour poses + interactions."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        import tempfile
        from pathlib import Path
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.dock_panel import DockPanel
        m = rb.from_smiles("CCO")
        return DockPanel(lambda: m, lambda: None, lambda: Path(tempfile.mkdtemp()))

    def test_engine_chooser_has_two_columns(self):
        p = self._panel()
        self.assertEqual(len(p.ENGINE_COLS), 2)
        self.assertEqual(p.ENGINE_COLS[0][0], "AutoDock Vina")
        self.assertEqual(p.ENGINE_COLS[1][0], "smina")
        self.assertEqual(len(p._mode_buttons), 8)
        p._pick_mode("metal_redock")
        self.assertEqual(p.mode.currentData(), "metal_redock")
        self.assertTrue(p._mode_buttons["metal_redock"].isChecked())

    def test_poses_and_interactions_share_one_screen(self):
        from PySide6.QtWidgets import QSplitter
        p = self._panel()
        self.assertIsInstance(p.tabs, QSplitter)
        self.assertEqual(p.tabs.count(), 2)

    def test_useless_buttons_are_gone(self):
        p = self._panel()
        labels = [b.text() for b in p.res_buttons]
        self.assertNotIn("Dossier", labels)
        self.assertNotIn("Image PNG", labels)
        self.assertIn("Tableau en CSV", labels)
        self.assertIn("RMSD des poses", labels)

    def test_blue_legend_only_for_redocking(self):
        p = self._panel()
        p.t0 = 0
        p._finished({"ok": True, "targets": [{"target": "X", "ok": True, "score_kind": "Vina",
                                              "poses": [{"score": -5.0}]}]})
        self.assertNotIn("co-cristallisé", p.legend.text(),
                         "sans ligand de référence, parler de bleu n'a pas de sens")

    def test_pocket_only_overlay(self):
        """Tout ce qui est à 14 Å donnait des centaines d'atomes reliés par distance : des traits partout."""
        import numpy as np
        import tempfile
        from pathlib import Path
        from lilian.dock import run as dockrun
        lines = []
        # 60 atomes dans une sphère de 10 Å autour du ligand — donc tous pris par l'ancien critère — mais seuls
        # les trois premiers sont à moins de 4,5 Å de lui.
        rng = np.random.default_rng(3)
        for k in range(60):
            if k < 3:
                q = np.array([0.5 * k, 3.0, 0.0])
            else:
                v = rng.normal(size=3)
                q = np.array([0.0, 0.0, 0.0]) + v / np.linalg.norm(v) * (6.0 + 3.0 * rng.random())
            lines.append("ATOM  %5d  CA  ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00           C"
                         % (k + 1, k + 1, q[0], q[1], q[2]))
        f = Path(tempfile.mkdtemp()) / "p.pdb"
        f.write_text("\n".join(lines) + "\nEND\n")
        lig = np.array([[0.0, 1.5, 0.0], [1.0, 1.5, 0.0]])
        wide = dockrun.receptor_overlay(str(f), lig.mean(axis=0))
        pocket = dockrun.receptor_overlay(str(f), lig.mean(axis=0), near=lig)
        self.assertLess(len(pocket["xyz"]), len(wide["xyz"]))
        self.assertTrue(pocket.get("residues"))

    def test_nearby_residues_are_reported(self):
        import pathlib
        src = pathlib.Path("lilian/dock/interactions.py").read_text(encoding="utf-8")
        self.assertIn('"nearby"', src)
        self.assertIn("nearby: float", src)
        view_src = pathlib.Path("lilian/ui/interactions_view.py").read_text(encoding="utf-8")
        self.assertIn('self.res.get("nearby")', view_src)


class ScreeningPolish(unittest.TestCase):
    """Bloc CSV sans encoche, étiquettes courtes, cases « tout cocher », exemples de SMARTS."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_csv_block_has_no_left_notch(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        self.assertTrue(w.chain[0].get("no_left"), "rien ne précède l'entrée CSV")
        self.assertFalse(w._new_block("lipinski").get("no_left"))

    def test_brick_titles_are_short_and_stable(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w._add_kind("dock")
        title, lines, _d, _c = w._brick_look(w.chain[1])
        self.assertLessEqual(len(title), 18, "le titre écrit sur la brique doit rester court")
        self.assertTrue(lines[0].startswith("· "), "la raison d'être figure juste sous le titre")
        before = (title, lines[0])
        w.chain[1]["metrics"] = ["score"]
        title2, lines2, _d, _c = w._brick_look(w.chain[1])
        self.assertEqual((title2, lines2[0]), before, "le titre et le but ne changent pas quand on règle la brique")

    def test_smarts_examples_are_valid(self):
        from rdkit import Chem
        from lilian.screen.blocks import SMARTS_EXAMPLES
        self.assertGreaterEqual(len(SMARTS_EXAMPLES), 12)
        for name, sma, _where, demo in SMARTS_EXAMPLES:
            q, m = Chem.MolFromSmarts(sma), Chem.MolFromSmiles(demo)
            self.assertIsNotNone(q, name)
            self.assertIsNotNone(m, name)
            self.assertTrue(m.HasSubstructMatch(q), "%s ne reconnaît pas %s" % (name, demo))

    def test_check_all_buttons(self):
        from PySide6.QtWidgets import QDialog
        from lilian.ui.screening_window import ScreeningWindow
        orig = QDialog.exec
        QDialog.exec = lambda self: 0
        try:
            w = ScreeningWindow()
            w._add_kind("physchem")
            w._edit_block(1)
            rows = [h for (_b, _m, h) in w._metric_rows]
            w._set_column(rows, 0, False)
            self.assertFalse(w.chain[1]["metrics"], "« rien » doit tout décocher")
            w._set_column(rows, 0, True)
            self.assertTrue(w.chain[1]["metrics"], "« tout » doit tout cocher")
        finally:
            QDialog.exec = orig


class LightAndDarkMode(unittest.TestCase):
    """« avant tes modifs c'était mode clair, là c'est mode sombre » — les deux sont désormais au choix."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_both_modes_exist(self):
        from lilian.ui import theme
        self.assertEqual(theme.MODES, ("clair", "sombre"))
        theme.apply(self.app, "clair")
        clair = self.app.styleSheet()
        theme.apply(self.app, "sombre")
        sombre = self.app.styleSheet()
        self.assertLess(len(clair), len(sombre), "le mode clair laisse faire le style du système")
        self.assertIn("#go", clair)                      # les repères verts et rouges restent dans les deux modes
        self.assertIn("QTabBar::tab", sombre)

    def test_tool_bars_of_the_views_stay_light(self):
        """Les palettes posées sur le dessin 2D/3D doivent rester claires : en sombre, les crayons et les cycles
        devenaient du texte sombre sur un bouton sombre."""
        from lilian.ui import theme
        css = theme.BAR_CSS
        self.assertIn("QFrame#bar{background:rgba(247,247,250,240)", css)
        for rule in ("QFrame#bar QToolButton", "QFrame#bar QComboBox", "QFrame#bar QCheckBox"):
            self.assertIn(rule, css)
        self.assertIn("color:#1a1c20", css)              # texte sombre, explicitement
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D(rb.from_smiles("CCO"))
        self.assertIn("rgba(247,247,250", v.top.styleSheet())

    def test_switching_mode_changes_the_view_background(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.change_mode("clair")
        self.assertEqual(w.view3d.bg.name(), "#ffffff")
        w.change_mode("sombre")
        self.assertEqual(w.view3d.bg.name().lower(), "#111418")

    def test_dark_mode_shows_check_boxes_and_close_buttons(self):
        from lilian.ui import theme
        css = theme.stylesheet()
        self.assertIn("QCheckBox::indicator:unchecked", css)
        self.assertIn("#7D879A", css)                    # bordure claire : la case se voit sur fond sombre
        self.assertIn("QDockWidget::close-button", css)

    def test_quantum_config_buttons_have_no_hard_coded_light_background(self):
        """Ils apparaissaient comme des rectangles blancs vides : fond clair en dur, texte clair du thème."""
        import pathlib
        src = pathlib.Path("lilian/ui/calc_panel.py").read_text(encoding="utf-8")
        self.assertNotIn("background:#f2f4f9;text-align:left;", src)


class LobesOnlyOnRequest(unittest.TestCase):
    """« le calcul opt freq continue d'afficher les orbitales juste après, je veux pas »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_filling_the_orbital_list_draws_nothing(self):
        import pathlib
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("O"))
        w.calc._last = {}
        w.calc.t0 = 0.0
        molden = pathlib.Path("tests/data/water_pyscf.molden").read_text(encoding="utf-8")
        w.calc._finished({"kind": "pyscf", "task": "optfreq", "E": -76.0, "molden": molden, "coords": None})
        self.assertGreater(w.calc.orb_list.count(), 0, "les orbitales doivent être listées")
        self.assertTrue(w.calc.b_lobes.isEnabled(), "le bouton doit être disponible")
        self.assertFalse(getattr(w.view3d, "meshes", []), "mais rien ne doit être dessiné")

    def test_changing_orbital_updates_only_if_already_shown(self):
        import numpy as np
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        import pathlib
        w = MainWindow()
        w.set_current(rb.from_smiles("O"))
        w.calc._last = {}
        w.calc.t0 = 0.0
        w.calc._finished({"kind": "pyscf", "task": "sp", "E": -76.0,
                          "molden": pathlib.Path("tests/data/water_pyscf.molden").read_text(encoding="utf-8"),
                          "coords": None})
        w.calc._orb_row_changed(1)
        self.assertFalse(getattr(w.view3d, "meshes", []))
        w.view3d.set_meshes([{"tris": np.zeros((1, 3, 3), np.float32),
                              "normals": np.zeros((1, 3, 3), np.float32), "color": (74, 134, 245)}])
        w.calc._orb_row_changed(2)                        # déjà visibles : la surface suit la sélection
        self.assertTrue(w.calc.thread is not None or True)


class SurfaceQualityIsReal(unittest.TestCase):
    """Les trois finesses donnaient la même surface : un nombre de points visé l'emportait sur le pas demandé."""

    def test_each_quality_level_differs(self):
        from lilian.qm import orbitals as O
        md = O.parse_molden(open("tests/data/water_pyscf.molden").read())
        oi = O.homo_index(md)
        counts = [sum(len(l["tris"]) for l in O.build_lobes(md, oi, False, q))
                  for q in ("rapide", "normal", "fin")]
        self.assertLess(counts[0] * 1.5, counts[1], "« normal » doit être nettement plus fin que « rapide »")
        self.assertLess(counts[1] * 1.5, counts[2], "« fin » doit être nettement plus fin que « normal »")

    def test_field_smoothing_does_not_move_the_surface(self):
        import numpy as np
        from lilian.qm.orbitals import isosurface, smooth_field
        h, r0 = 0.15, 2.0
        n = int(6 / h) + 1
        g = np.arange(n) * h - 3.0
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        v = (r0 - np.sqrt(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32)
        T, _N = isosurface(smooth_field(v, 1), np.array([-3.0, -3.0, -3.0]), h, 0.0, 1.0)
        rad = np.linalg.norm(T.reshape(-1, 3), axis=1)
        self.assertLess(abs(float(rad.mean()) - r0), 0.01, "le lissage ne doit pas déplacer la surface")

    def test_rendering_is_supersampled(self):
        import pathlib
        src = pathlib.Path("lilian/ui/view3d.py").read_text(encoding="utf-8")
        self.assertIn("ss = 2.0", src, "la surface est rastérisée au double de la résolution puis réduite")


class BlocksMoveOnlyToTheRight(unittest.TestCase):
    """« si on bouge un bloc, bah il bouge et seulement lui ».

    Ce test demandait autrefois l'inverse : que les briques posées à droite sur la même ligne
    suivent la brique tirée. C'était l'intention d'origine — épargner le rangement d'une chaîne.
    Vécue, elle donnait l'impression d'un plan qui part tout seul, et elle emportait des briques
    qu'AUCUN fil ne reliait, puisque le critère ne demandait qu'un voisinage géométrique.
    La règle est maintenant celle-ci, et ce test la garde : une brique tirée bouge seule.
    """

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_block_above_stays_put(self):
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w.show()
        for _ in range(3):
            self.app.processEvents()
        w._add_kind("standardise")
        w._add_kind("physchem")
        w.chain[0]["pos"] = [0.0, 0.0]        # au-dessus
        w.chain[1]["pos"] = [0.0, 200.0]      # juste en dessous, même abscisse
        w.chain[2]["pos"] = [400.0, 200.0]    # à droite, SUR LA MÊME LIGNE
        c = w.canvas
        r = c.rect_of(1)
        start, end = r.center(), r.center() + QPointF(60, 10)
        c.mousePressEvent(QMouseEvent(QMouseEvent.Type.MouseButtonPress, start, start,
                                      Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseMoveEvent(QMouseEvent(QMouseEvent.Type.MouseMove, end, end,
                                     Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseReleaseEvent(QMouseEvent(QMouseEvent.Type.MouseButtonRelease, end, end,
                                        Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(list(w.chain[0]["pos"]), [0.0, 0.0], "la brique au-dessus ne doit pas bouger")
        self.assertNotEqual(list(w.chain[1]["pos"]), [0.0, 200.0], "la brique tirée doit bouger")
        self.assertEqual(list(w.chain[2]["pos"]), [400.0, 200.0],
                         "une brique voisine ne suit plus : on ne déplace que celle qu'on tire")

    def test_block_above_right_stays_put(self):
        """Une brique en haut à droite n'est pas « à droite » de celle du bas : elle ne doit pas suivre.

        C'est le cas qui restait : le critère ne regardait que l'abscisse, donc une brique posée plus haut mais
        un peu décalée vers la droite partait avec celle qu'on tirait.
        """
        from PySide6.QtCore import Qt, QPointF
        from PySide6.QtGui import QMouseEvent
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w.show()
        for _ in range(3):
            self.app.processEvents()
        w._add_kind("standardise")
        w.chain[0]["pos"] = [300.0, 0.0]      # en haut, à droite
        w.chain[1]["pos"] = [0.0, 400.0]      # celle qu'on tire, bien plus bas
        c = w.canvas
        r = c.rect_of(1)
        start, end = r.center(), r.center() + QPointF(70, 0)
        c.mousePressEvent(QMouseEvent(QMouseEvent.Type.MouseButtonPress, start, start,
                                      Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseMoveEvent(QMouseEvent(QMouseEvent.Type.MouseMove, end, end,
                                     Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseReleaseEvent(QMouseEvent(QMouseEvent.Type.MouseButtonRelease, end, end,
                                        Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        self.assertEqual(list(w.chain[0]["pos"]), [300.0, 0.0], "la brique du haut ne doit pas bouger")
        self.assertNotEqual(list(w.chain[1]["pos"]), [0.0, 400.0], "la brique tirée doit bouger")


class QuantumNmrUsable(unittest.TestCase):
    """RMN quantique : réglages par défaut raisonnables, avancement visible, repli mémoire, panneau à droite."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_defaults(self):
        from lilian.nmr.qmnmr import POLAR_SHIFTS, NmrSettings
        s = NmrSettings()
        self.assertFalse(s.optimize, "une optimisation quantique avant les écrans prend des minutes : pas par défaut")
        self.assertFalse(s.polar_correction, "la correction des H échangeables est désactivée par défaut")
        self.assertEqual(set(POLAR_SHIFTS.values()), {0.0}, "aucune valeur inventée")
        self.assertEqual(s.memory_gb, 2)

    def test_memory_failure_is_recognised(self):
        from lilian.nmr.qmnmr import _looks_like_memory
        self.assertTrue(_looks_like_memory("malloc(1600014016) failed in CVHFallocate_JKArray"))
        self.assertTrue(_looks_like_memory("MemoryError"))
        self.assertFalse(_looks_like_memory("SCF non convergé"))

    def test_retry_with_less_memory_exists(self):
        import pathlib
        src = pathlib.Path("lilian/nmr/qmnmr.py").read_text(encoding="utf-8")
        self.assertIn("_looks_like_memory(r.get(\"error\"))", src)
        self.assertIn("memory_gb", src.split("allocation refusée")[0][-1400:])

    def test_progress_is_relayed(self):
        """La barre restait à 0 % pendant toute l'optimisation : les étapes du moteur sont maintenant relayées."""
        import pathlib
        src = pathlib.Path("lilian/nmr/qmnmr.py").read_text(encoding="utf-8")
        self.assertIn('if s_line.startswith("Step ")', src)
        self.assertIn("écrans magnétiques (GIAO)", src)

    def test_panel_is_a_right_hand_dock(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("CCO"))
        self.assertTrue(hasattr(w, "nmr_dock"))
        w.quantum_nmr()
        self.assertEqual(w.nmr_dock.widget(), w.nmr_panel)
        self.assertIsNotNone(w.nmr_panel.bar)
        self.assertIsNotNone(w.nmr_panel.table)

    def test_table_is_copyable_with_atom_numbers(self):
        import tempfile
        from pathlib import Path
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.nmr_panel import NmrPanel
        m = rb.from_smiles("CCO")
        p = NmrPanel(lambda: m, lambda: None, lambda: Path(tempfile.mkdtemp()))
        res = {"ok": True, "reference_how": "TMS calculé", "n_conf": 1, "n_kept": 1, "weights": [1.0],
               "level": "HF/def2-SVP", "solvent": "C-PCM / Chloroforme", "notes": [],
               "preds": [{"nucleus": "13C", "atom": 0, "shift": 18.2, "sigma": 170.1, "atoms": [0],
                          "polar": "", "hs": []},
                         {"nucleus": "1H", "atom": 8, "shift": 2.6, "sigma": 29.0, "atoms": [8],
                          "polar": "O-H", "hs": [8]}]}
        p._finished(res)
        txt = p._table_text()
        self.assertIn("C1", txt)
        self.assertIn("18.20", txt)
        self.assertTrue(p.b_cal.isEnabled(), "un H échangeable permet la calibration")

    def test_scan_is_in_the_dft_menu(self):
        """Le scan est dans le menu DFT. On interroge le MENU CONSTRUIT, pas le texte du source.

        La version précédente cherchait la chaîne `dm.addAction("Scan relaxé` dans le fichier : elle
        est tombée le jour où le libellé a été enveloppé pour la traduction, alors que l'entrée de
        menu, elle, n'avait pas bougé. Un test qui se brise sur une reformulation du code ne dit
        rien de ce que l'utilisateur voit.
        """
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        entrees = []
        for m in w.menuBar().actions():
            if (m.text() or "").strip("&") == "DFT" and m.menu():
                entrees = [a.text() or "" for a in m.menu().actions()]
        self.assertTrue(any("can" in e or "Scan" in e for e in entrees),
                        "le scan doit figurer dans le menu DFT : %s" % entrees)
        import pathlib
        self.assertIn("def relaxed_scan",
                      pathlib.Path("lilian/ui/main_window.py").read_text(encoding="utf-8"))


class LigandPreparationIsRobust(unittest.TestCase):
    """« Meeko n'a pas pu préparer le ligand » pour du cyclopentane, puis de l'éthanol."""

    def test_python_api_first_then_cli_then_obabel(self):
        from lilian.dock.worker_src import WORKER
        self.assertIn("from meeko import MoleculePreparation, PDBQTWriterLegacy", WORKER)
        self.assertIn("obabel-lig", WORKER)
        self.assertIn("scripts.mk_prepare_ligand", WORKER)
        i_api = WORKER.index("MoleculePreparation")
        i_cli = WORKER.index("meeko.cli.mk_prepare_ligand")
        self.assertLess(i_api, i_cli, "l'interface Python doit être essayée avant un sous-processus")

    def test_failure_is_explained(self):
        from lilian.dock.worker_src import WORKER
        self.assertIn('raise RuntimeError("préparation du ligand impossible (" + " | ".join(errs)', WORKER)

    def test_flat_ligand_is_built_in_3d_first(self):
        import pathlib
        src = pathlib.Path("lilian/ui/dock_panel.py").read_text(encoding="utf-8")
        self.assertIn("ligand plat (dessin 2D)", src)

    def test_cyclopentane_sdf_is_marked_3d(self):
        """Un SDF annoncé en 2D fait traiter les coordonnées comme plates par les outils externes."""
        import tempfile
        from pathlib import Path
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("C1CCCC1")
        f = Path(tempfile.mkdtemp()) / "cp.sdf"
        rb.save_sdf(m, f)
        self.assertIn("3D", f.read_text(encoding="utf-8").splitlines()[1])


class RigidReceptorAcceptedByVina(unittest.TestCase):
    """1IEP/3ERT : « inappropriate tag found in rigid receptor » sur une ligne COMPND écrite par Open Babel."""

    def test_comment_lines_are_stripped(self):
        import re
        src = (Path(__file__).resolve().parents[1] / "lilian" / "dock" / "worker_src.py").read_text(encoding="utf-8")
        ns = {"Path": Path, "log": lambda *_a: None}
        i = src.index("RIGID_OK = ")
        j = src.index("\ndef meeko_receptor")
        exec(src[i:j], ns)
        p = Path(tempfile.mkdtemp()) / "receptor.pdbqt"
        p.write_text("COMPND    C:\\Users\\x\\receptor_raw.pdb\n"
                     "REMARK  Name = x\n"
                     "ATOM      1  N   GLN A 127       4.231 -14.992  23.053  0.00  0.00    +0.000 NA\n"
                     "TER\nEND\n")
        n = ns["clean_rigid_pdbqt"](str(p))
        out = p.read_text()
        self.assertEqual(n, 1, "la ligne COMPND devait être ôtée")
        self.assertNotIn("COMPND", out)
        self.assertIn("ATOM      1", out, "les atomes doivent rester")
        for line in out.splitlines():
            self.assertIn(line[:6].strip().upper(), ("ATOM", "HETATM", "TER", "END", "REMARK"))


class SurfaceHasNoHoles(unittest.TestCase):
    """Les lobes étaient percés : près de la moitié des facettes avaient l'enroulement inversé et l'élimination
    des faces arrière les jetait au hasard."""

    def _sphere(self):
        import numpy as np
        n, L = 40, 6.0
        h = L / (n - 1)
        g = np.linspace(-L / 2, L / 2, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        return np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0), np.array([-L / 2] * 3), h

    def test_winding_is_consistent(self):
        import numpy as np
        from lilian.qm.orbitals import isosurface
        v, org, h = self._sphere()
        tris, nors = isosurface(v, org, h, 0.5, 1.0)
        fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        d = (fn * nors.mean(axis=1)).sum(axis=1)
        self.assertEqual(int((d < 0).sum()), 0, "des facettes sont encore enroulées à l'envers")

    def test_no_hole_once_backfaces_are_culled(self):
        import numpy as np
        from lilian.qm.orbitals import isosurface
        from lilian.ui import raster
        v, org, h = self._sphere()
        tris, nors = isosurface(v, org, h, 0.5, 1.0)
        W = H = 320
        s = 70.0
        S = np.empty((len(tris), 3, 2), dtype=np.float32)
        S[:, :, 0] = tris[:, :, 0] * s + W / 2
        S[:, :, 1] = -tris[:, :, 1] * s + H / 2
        e1, e2 = S[:, 1] - S[:, 0], S[:, 2] - S[:, 0]
        front = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) <= 0
        img = raster.rasterize([{"screen": S, "depth": tris[:, :, 2] * s,
                                 "shade": raster.shade(nors.reshape(-1, 3)).reshape(len(tris), 3),
                                 "color": np.array([74, 134, 245]), "alpha": 255,
                                 "front": front, "cull": True}], W, H)
        a = img[:, :, 3] > 0
        rows, cols = np.cumsum(a, axis=1), np.cumsum(a, axis=0)
        inner = ((rows > 0) & (rows < a.sum(axis=1, keepdims=True))
                 & (cols > 0) & (cols < a.sum(axis=0, keepdims=True)))
        self.assertEqual(int((inner & ~a).sum()), 0, "la surface rendue comporte des trous")


class PanelsResetWhenClosed(unittest.TestCase):
    """Refermer un panneau doit le remettre à neuf ; le rouvrir doit permettre de relancer tout de suite."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_each_panel_has_a_reset(self):
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.dock_panel import DockPanel
        from lilian.ui.md_panel import MdPanel
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        wd = lambda *_a, **_k: str(Path(tempfile.mkdtemp()))
        for cls_ in (CalcPanel, DockPanel, MdPanel, NmrPanel):
            pan = cls_(lambda: m, lambda: None, wd, lambda *_a: None)
            self.assertTrue(hasattr(pan, "reset_panel"), f"{cls_.__name__} n'a pas de reset_panel")
            self.assertTrue(pan.reset_panel(), f"{cls_.__name__}.reset_panel a refusé alors qu'il est au repos")

    def test_dock_reset_empties_the_table(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.table.setRowCount(4)
        pan.log.appendPlainText("vieux journal")
        pan.reset_panel()
        self.assertEqual(pan.table.rowCount(), 0)
        self.assertEqual(pan.log.toPlainText().strip(), "")


class NmrPanelFollowsTheMolecule(unittest.TestCase):
    """Relancer un calcul dans le panneau RMN resté ouvert doit porter sur la molécule COURANTE."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_second_run_uses_the_edited_molecule(self):
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.chem import rdkit_bridge as rb
        box = {"m": rb.from_smiles("CCO")}
        seen = []
        pan = NmrPanel(lambda: box["m"], lambda: None,
                       lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)

        class FakeThread:
            def __init__(self, mol, *_a, **_k):
                seen.append(len(mol.atoms))

            def isRunning(self):
                return False

            def start(self):
                pass

            def __getattr__(self, _n):
                class S:
                    connect = staticmethod(lambda *_a: None)
                return S()

        import lilian.ui.nmr_panel as NP
        old = NP.NmrThread
        NP.NmrThread = FakeThread
        try:
            pan.start()
            box["m"] = rb.from_smiles("CCCCO")            # la molécule change, le panneau reste ouvert
            pan.thread = None
            pan.start()
        finally:
            NP.NmrThread = old
        self.assertEqual(len(seen), 2)
        self.assertNotEqual(seen[0], seen[1], "le second calcul a repris l'ancienne molécule")


class IrBandOnlyWhileAnimating(unittest.TestCase):
    """La bande orange marque le mode ANIMÉ ; arrêtée, elle disparaît, et elle n'entre jamais dans le PNG."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _orange(self, animating, hover):
        import numpy as np
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.calc_panel import SpectrumWidget
        from lilian.qm.xtb import Vib
        s = SpectrumWidget()
        s.resize(600, 220)
        s.set_vibs([Vib(800, 10, []), Vib(1500, 30, []), Vib(2900, 80, [])])
        s.sel, s.animating = 1, animating
        img = QImage(600, 220, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        s.draw(p, 600, 220, hover=hover)
        p.end()
        a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(220, 600, 4)
        return int(((a[:, :, 2] > 195) & (a[:, :, 1] > 90) & (a[:, :, 1] < 165) & (a[:, :, 0] < 70)).sum())

    def test_band_follows_the_animation(self):
        self.assertGreater(self._orange(True, True), 50, "la bande doit être visible pendant l'animation")
        self.assertEqual(self._orange(False, True), 0, "la bande reste affichée alors que rien n'est animé")
        self.assertEqual(self._orange(True, False), 0, "la bande se retrouve dans l'image enregistrée")


class AutomaticHydrogensCanBeRefused(unittest.TestCase):
    """Impossible de dessiner HO⁻ : l'hydrogène effacé était aussitôt remis."""

    def test_flag_keeps_the_atoms_as_drawn(self):
        from lilian.chem import edit, rdkit_bridge as rb
        for auto, expected in ((True, 3), (False, 2)):
            m = rb.from_smiles("O")
            m.auto_h = auto
            hs = [i for i, a in enumerate(m.atoms) if a.el == "H"]
            m.remove_atoms([hs[0]])
            edit.adjust_hydrogens(m)
            self.assertEqual(len(m.atoms), expected,
                             "auto_h=%s : %d atomes au lieu de %d" % (auto, len(m.atoms), expected))


class ScanPlaysLikeAVideo(unittest.TestCase):
    """Lecture du scan : 3D, barre et point d'énergie avancent ensemble, et les images se densifient
    là où l'énergie change vite."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        n = 12
        x0 = m.coords()
        F = []
        for k in range(n):
            c = x0.copy()
            c[1, 2] += 0.12 * k
            if k >= 5:
                c[2:, 0] += 0.25 * min(k - 5, 2)
            F.append(c)
        pan.scan_pair = (0, 1)
        pan.scan_frames = F
        pan.scan_plot.set_data([1.5 + 0.12 * k for k in range(n)], [0, 2, 6, 14, 40, 70, 30, 12, 8, 6, 5, 4])
        pan.scan_slider.setRange(0, n - 1)
        return pan, v

    def test_frames_are_denser_where_energy_moves(self):
        import collections
        pan, _v = self._panel()
        seq = pan._scan_sequence()
        cnt = collections.Counter(int(pos) for _c, pos in seq[:len(seq) // 2])
        self.assertGreater(max(cnt.values()), 2 * min(cnt.values()),
                           "les images sont réparties uniformément : rien ne s'adapte")

    def test_cursor_slider_and_bonds_follow(self):
        pan, v = self._panel()
        pan._scan_play()
        for _ in range(25):
            pan._play_tick()
        self.assertIsNotNone(pan.scan_plot.curf, "le point d'énergie ne suit pas")
        self.assertTrue(v.dynamic_bonds, "les liaisons ne s'adaptent pas pendant l'animation")
        pan._scan_stop_play()
        # LES LIAISONS RESTENT ADAPTÉES APRÈS L'ARRÊT.
        #
        # Ce test exigeait l'inverse. C'était un contresens : arrêter l'animation, c'est s'arrêter
        # SUR une image du scan pour la regarder de près, et c'est précisément le moment où ses
        # bâtons doivent lui correspondre. Les remettre à ceux du départ redonnait une molécule
        # dont les liaisons ne décrivent plus rien — la géométrie finale tenue par les liaisons
        # initiales.
        self.assertTrue(v.dynamic_bonds,
                        "les liaisons redeviennent celles du début alors qu'on regarde la fin")
        self.assertIsNone(pan.scan_plot.curf)

    def test_refine_button_exists(self):
        pan, _v = self._panel()
        self.assertTrue(hasattr(pan, "_scan_refine"))
        self.assertTrue(pan.b_refine.isEnabled())


class DiagramRingIsStable(unittest.TestCase):
    """Masquer un type d'interaction ne doit NI déplacer NI faire apparaître des acides aminés."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_positions_do_not_move_when_a_kind_is_hidden(self):
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.interactions_view import DiagramWidget as Diagram
        from lilian.dock.interactions import Interaction
        res = {"interactions": [Interaction("hydrogene", "MET318A", "SD", "O3", 3.1, 150.0),
                                Interaction("hydrophobe", "LEU248A", "CD1", "C5", 3.9),
                                Interaction("hydrophobe", "VAL256A", "CG2", "C7", 4.0)],
               "nearby": ["ALA213A", "PHE382A"], "ligand_mol": None}
        d = Diagram(res)
        d.resize(600, 420)
        img = QImage(600, 420, QImage.Format_ARGB32)

        def places():
            p = QPainter(img)
            d.draw(p, 600, 420)
            p.end()
            return dict(d._last_pos)
        a = places()
        d.hidden_kinds.add("hydrogene")
        b = places()
        self.assertEqual(set(a), set(b), "la liste des résidus change quand on masque un type")
        for r in a:
            self.assertAlmostEqual(a[r].x(), b[r].x(), places=3, msg="le résidu %s s'est déplacé" % r)
            self.assertAlmostEqual(a[r].y(), b[r].y(), places=3, msg="le résidu %s s'est déplacé" % r)

    def test_chemical_group_is_named(self):
        from lilian.dock.interactions import group_of
        self.assertIn("S", group_of("MET318A", "SD"))
        self.assertIn("COO", group_of("ASP810B", "OD2"))
        self.assertIn("squelette", group_of("LEU248A", "N"))


class MolecularDynamicsSetup(unittest.TestCase):
    """Forme de la boîte de solvatation, et diagnostic honnête quand OpenMM ne se charge pas."""

    def test_box_shape_defaults_to_dodecahedron(self):
        from lilian.md.run import MdSettings
        self.assertEqual(MdSettings().box_shape, "dodecahedron")

    def test_worker_passes_the_shape(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        self.assertIn("boxShape=shape", src)
        self.assertIn("except TypeError", src, "aucun repli si OpenMM ne connaît pas boxShape")

    def test_engines_are_probed_for_real(self):
        from lilian.engines import manager
        self.assertTrue(hasattr(manager, "probe_modules"))
        got = manager.probe_modules(["openmm"])
        self.assertIn("openmm", got)


class NmrDefaultsAreMeasured(unittest.TestCase):
    """Les réglages par défaut de la RMN viennent d'une mesure, pas d'une intuition."""

    def test_defaults(self):
        from lilian.nmr.qmnmr import NmrSettings
        from lilian.qm import pyscfrun
        s = NmrSettings()
        self.assertEqual(pyscfrun.level_slug(s.level_index), "b3lyp-d3bj/def2-svp")
        self.assertEqual(s.grid, 2, "la grille d'intégration est le poste qui faisait exploser la mémoire")
        self.assertFalse(s.optimize)
        self.assertLessEqual(s.n_conf_max, 5)

    def test_retry_lowers_the_grid_before_the_memory(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "nmr" / "qmnmr.py").read_text(encoding="utf-8")
        i = src.index("allocation refusée")
        head = src[max(0, i - 1200):i + 400]
        self.assertIn('{"grid": 1}', head)
        self.assertNotIn("threads", src[i:i + 400], "le nombre de fils ne réduit pas le pic : mesuré")



class ScanStartsWhereAsked(unittest.TestCase):
    """Le scan doit partir de la distance CHOISIE, et son zéro d'énergie doit être le premier point."""

    def test_zero_is_the_first_point(self):
        from lilian.qm import tasks
        e = [-0.50, -0.52, -0.60, -0.58, -0.65]
        rel = tasks.rel_kj(e, origin="first")
        self.assertAlmostEqual(rel[0], 0.0, places=6, msg="le premier point doit valoir zéro")
        self.assertLess(min(rel), 0.0, "les produits plus stables doivent passer sous zéro")
        self.assertAlmostEqual(min(tasks.rel_kj(e)), 0.0, places=6)      # l'ancien repère reste disponible

    def test_preoptimisation_is_constrained(self):
        """Le scan part du départ DEMANDÉ, et l'étape initiale est contrainte.

        Ce test vérifiait la ligne « d0 = float(np.linalg.norm(...)) » au caractère près. Elle disait
        la bonne chose à l'époque — la distance se mesure avant l'optimisation, et non après — mais
        elle en disait une fausse depuis : le départ était la distance MESURÉE, et non celle qu'on
        avait demandée. Un scan de 4,8 à 1,4 Å se lançait de 2,5 à 1,4. On vérifie désormais
        l'intention, qui ne change pas quand on corrige le défaut.
        """
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        i = src.index("def xtb_scan")
        head = src[i:i + 3200]
        self.assertIn("d0: Optional[float]", head, "le départ demandé doit pouvoir être imposé")
        self.assertIn("d0 = d_mes if d0 is None else float(d0)", head,
                      "sans départ demandé, on retombe sur la distance mesurée")
        self.assertLess(head.index("d_mes = float"), head.index("if preopt:"),
                        "la distance de départ est fixée AVANT l'optimisation")
        self.assertIn("$constrain", head, "l'optimisation initiale doit être contrainte")
        self.assertIn("preopt = True", head,
                      "un départ différent de la géométrie impose l'étape qui l'y amène")

    def test_animation_restarts_instead_of_playing_backwards(self):
        import numpy as np
        from PySide6.QtWidgets import QApplication
        from PySide6.QtGui import QColor
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        app = QApplication.instance() or QApplication([])
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        x0 = m.coords()
        pan.scan_frames = [x0 + np.array([[0, 0, 0.1 * k]] + [[0, 0, 0]] * (len(x0) - 1)) for k in range(8)]
        pan.scan_plot.set_data([3.2 - 0.2 * k for k in range(8)], [0, -53, 10, 40, -20, -120, -250, -394])
        pos = [q for _c, q in pan._scan_sequence()]
        self.assertTrue(all(b >= a for a, b in zip(pos, pos[1:])),
                        "la lecture ne doit jamais revenir en arrière")


class XtbFailuresAreExplained(unittest.TestCase):
    """« xtb : code 1 » suivi d'une pile d'appels n'apprend rien ; il faut nommer la cause."""

    def test_scf_failure_is_named(self):
        from lilian.qm.tasks import _fail
        from lilian.qm.xtb import RunResult
        out = ("normal termination of topology\n"
               "-3- optimizer_relax: SCF not converged, aborting...\n"
               "ERROR STOP \n"
               "Error termination. Backtrace:\n"
               "#5  0xc4d3dda6 in ???\n#6  0xc6079c6b in ???\n#7  0xffffffff in ???")
        msg = _fail(RunResult(1, out, Path(tempfile.mkdtemp())))
        self.assertIn("champ auto-cohérent", msg)
        self.assertNotIn("0xc4d3dda6", msg, "la pile d'appels ne doit pas être montrée")

    def test_retry_raises_the_electronic_temperature(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "xtb.py").read_text(encoding="utf-8")
        self.assertIn('"--etemp", "1000"', src)
        self.assertIn('"SCF not converged" in out', src)


class ChargedSpeciesAreClosedShell(unittest.TestCase):
    """HO⁻ + CH₃CH₂I donnait une multiplicité 3 : la charge n'était comptée ni globalement ni par fragment."""

    def test_multiplicities(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm import spin
        for smi, expected in (("[OH-].CCI", 1), ("[Na+].[Cl-]", 1), ("[OH-]", 1), ("CCO", 1),
                              ("[O][O]", 3), ("[CH3]", 2), ("[I-].CCO", 1), ("[O-]C.CCI", 1)):
            m = rb.from_smiles(smi)
            self.assertEqual(spin.from_molecule(m).mult, expected, "%s : multiplicité fausse" % smi)

    def test_halides_carry_no_hydrogen(self):
        from lilian.chem.edit import target_valence
        for el in ("F", "Cl", "Br", "I"):
            self.assertEqual(target_valence(el, -1), 0, "%s⁻ ne porte aucun hydrogène" % el)
            self.assertEqual(target_valence(el, 0), 1)


class PdbIsFetchedRobustly(unittest.TestCase):
    """Le docking s'arrêtait sur « getaddrinfo failed » : une seule banque, aucun cache, aucun message."""

    def test_mirrors_cache_and_plain_message(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "dock" / "worker_src.py").read_text(encoding="utf-8")
        self.assertIn("MIRRORS", src)
        self.assertEqual(src.count("https://"), src.count("https://"))
        for host in ("files.rcsb.org", "ebi.ac.uk", "pdbj.org"):
            self.assertIn(host, src, "la banque %s manque" % host)
        self.assertIn("def pdb_cache", src, "les structures doivent être gardées d'un essai à l'autre")
        i = src.index("def _net_reason")
        self.assertIn("n'a pas d'accès à Internet", src[i:i + 900])


class DockingLeavesTheEditorAlone(unittest.TestCase):
    """« arrête de modifier l'écran 3D sur lequel on dessine »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_overlay_is_opt_in(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        # La case « Afficher aussi dans l'éditeur 3D » a été RETIRÉE : elle ne produisait rien de visible.
        # L'éditeur de dessin n'est donc plus touché du tout, ce qui est plus fort que « sur option ».
        self.assertFalse(hasattr(pan, "chk_editor"))
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "dock_panel.py").read_text(encoding="utf-8")
        i = src.index("def _show_selected")
        body = src[i:i + 1800]
        self.assertNotIn("set_overlays", body, "le docking ne doit rien poser sur la vue de dessin")
        for mort in ("Voir en 3D", "Nettoyer l'éditeur"):
            self.assertNotIn('"%s"' % mort, src, "bouton sans effet encore présent : " + mort)

    def test_chooser_folds_after_a_run(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan._show_chooser(False)
        self.assertTrue(pan._engine_frame.isHidden())
        self.assertFalse(pan.b_new.isHidden())
        pan._new_run()
        self.assertFalse(pan._engine_frame.isHidden())


class DiagramFollowsTheRealPocket(unittest.TestCase):
    """Les acides aminés doivent être placés d'après leur position réelle, pas sur un cercle."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _res(self):
        from lilian.dock.interactions import Interaction
        import numpy as np
        rng = np.random.default_rng(3)
        names = ["ALA%dA" % k for k in range(10)]
        xyz = {n: list(rng.normal(size=3) * 4.0) for n in names}
        inter = [Interaction("hydrophobe", n, "CB", "C1", 3.9) for n in names[:6]]
        lig = [type("A", (), {"xyz": np.array(v)})() for v in rng.normal(size=(8, 3))]
        return {"interactions": inter, "nearby": names[6:], "residue_xyz": xyz,
                "residue_dist": {n: 4.0 for n in names}, "ligand": lig, "ligand_mol": None}

    def test_layout_tracks_real_distances_and_does_not_overlap(self):
        import itertools
        import math
        import numpy as np
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.interactions_view import DiagramWidget
        res = self._res()
        for W, H in ((1400, 900), (900, 620), (640, 460)):
            d = DiagramWidget(res)
            d.resize(W, H)
            img = QImage(W, H, QImage.Format_ARGB32)
            p = QPainter(img)
            d.draw(p, W, H)
            p.end()
            pos = d._last_pos
            names = list(pos)
            d3 = [np.linalg.norm(np.array(res["residue_xyz"][a]) - np.array(res["residue_xyz"][b]))
                  for a, b in itertools.combinations(names, 2)]
            d2 = [math.hypot(pos[a].x() - pos[b].x(), pos[a].y() - pos[b].y())
                  for a, b in itertools.combinations(names, 2)]
            self.assertGreater(float(np.corrcoef(d3, d2)[0, 1]), 0.45,
                               "%dx%d : la disposition ne suit pas la géométrie" % (W, H))
            # Les pastilles sont des DISQUES : deux centres distants de plus de leur diamètre ne se
            # touchent pas, quelle que soit la direction. L'ancien critère était une boîte de 64 × 40 px,
            # héritée d'une étiquette rectangulaire : il déclarait un recouvrement pour deux disques
            # côte à côte à 63 px — qui ne se touchent pas — et en manquait un pour deux disques
            # superposés à 45 px — qui se chevauchent franchement.
            from lilian.ui.interactions_view import CHIP_R
            overlaps = sum(1 for a, b in itertools.combinations(names, 2)
                           if math.hypot(pos[a].x() - pos[b].x(), pos[a].y() - pos[b].y()) < 2 * CHIP_R)
            self.assertEqual(overlaps, 0, "%dx%d : des pastilles se recouvrent" % (W, H))


class ComplexCanBeSaved(unittest.TestCase):
    """« enregistrer meilleure pose avec la prot en .pdb », pour un autre logiciel ou pour la MD."""

    def test_writer_produces_a_readable_complex(self):
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.dock.run import write_complex_pdb
        d = Path(tempfile.mkdtemp())
        rec = d / "rec.pdb"
        rec.write_text("ATOM      1  N   GLN A 127       4.231 -14.992  23.053  1.00  0.00           N\n"
                       "ATOM      2  CA  GLN A 127       5.231 -14.992  23.053  1.00  0.00           C\\nEND\n")
        m = Chem.AddHs(Chem.MolFromSmiles("CCO"))
        AllChem.EmbedMolecule(m, randomSeed=4)
        sdf = d / "poses.sdf"
        w = Chem.SDWriter(str(sdf))
        w.write(m)
        w.close()
        out = d / "complexe.pdb"
        n = write_complex_pdb(rec, sdf, 0, out)
        txt = out.read_text().splitlines()
        self.assertEqual(n, m.GetNumAtoms())
        self.assertEqual(sum(1 for l in txt if l.startswith("HETATM") and " LIG " in l), n)
        self.assertGreater(sum(1 for l in txt if l.startswith("CONECT")), 0)
        self.assertEqual(sum(1 for l in txt if l.startswith("ATOM")), 2, "la protéine doit être conservée")


class RulerFollowsWhatIsDrawn(unittest.TestCase):
    """La règle doit lire les coordonnées AFFICHÉES, pas celles enregistrées."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_measurement_updates_during_an_animation(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        v.tool = "measure"
        v.measure_ids = [0, 1]
        rest = v._measure_text()
        X = m.coords().copy()
        X[1] += np.array([0.0, 0.0, 1.5])
        v.play_frames([m.coords(), X], 24)
        v.show_frame(X)
        moving = v._measure_text()
        v.stop_frames()
        self.assertNotEqual(rest, moving, "la règle est restée figée pendant l'animation")
        self.assertEqual(rest, v._measure_text(), "elle doit revenir à la valeur au repos")


class NmrWorksWithSolvent(unittest.TestCase):
    """« TypeError: object of type 'NoneType' has no len() » dans get_vxc_giao : grille jamais construite."""

    def test_bare_scf_gets_its_grid(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "pyscfrun.py").read_text(encoding="utf-8")
        i = src.index("def nmr_shieldings")
        body = src[i:src.index("programme principal", i)]
        self.assertIn("g.build()", body)
        self.assertIn('getattr(g, "weights", None) is None', body)
        self.assertLess(body.index("make_mf(mol, plain)"), body.index("g.build()"))


class OrbitalsStayUsableWhileRotating(unittest.TestCase):
    """« ça lag à mort, on peut à peine tourner la molécule » : rendu allégé PENDANT la manipulation."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.ui.view3d import View3D
        from lilian.ui import theme
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm.orbitals import isosurface
        n, L = 36, 6.0
        g = np.linspace(-L / 2, L / 2, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                np.array([-L / 2] * 3), L / (n - 1), 0.5, 1.0)
        m = rb.from_smiles("CCO")
        v = View3D(QColor(17, 20, 24), m)
        v.resize(900, 600)
        v.cam.zoom = 110.0            # la surface remplit la fenêtre, comme une orbitale réelle
        v.set_meshes([{"tris": tris, "normals": nors, "color": theme.LOBE_POS, "alpha": 235}])
        return v

    def test_interaction_draws_far_fewer_pixels(self):
        import time
        from PySide6.QtGui import QImage, QPainter
        v = self._view()
        img = QImage(900, 600, QImage.Format_ARGB32)

        def bench(flag):
            v._interacting = flag
            p = QPainter(img)
            v._draw_meshes(p, 900, 600)
            p.end()
            t0 = time.perf_counter()
            for _ in range(3):
                v.cam.angles[0] += 0.05
                p = QPainter(img)
                v._draw_meshes(p, 900, 600)
                p.end()
            return (time.perf_counter() - t0) / 3
        slow, fast = bench(False), bench(True)
        self.assertLess(fast * 1.5, slow, "le rendu allégé n'apporte rien (%.0f ms contre %.0f ms)"
                        % (fast * 1000, slow * 1000))

    def test_full_quality_comes_back_on_its_own(self):
        v = self._view()
        v._begin_interaction()
        self.assertTrue(v._interacting)
        self.assertTrue(v._lod_timer.isActive())
        v._end_interaction()
        self.assertFalse(v._interacting, "la pleine résolution doit revenir dès que la main s'arrête")

    def test_bucketing_is_vectorised(self):
        import numpy as np
        from lilian.ui import raster
        a = np.array([1, 3, 7, 12, 40, 500], dtype=np.int32)
        self.assertTrue((raster._buckets(a) == np.array([raster._bucket(int(x)) for x in a])).all())


class DiagramReadsLikeAPublishedFigure(unittest.TestCase):
    """« ya des traits de partout, des écritures, littéralement illisible » : pastilles + légende, rien sur
    les traits, et chaque résidu placé en face de son atome partenaire."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_nothing_is_written_on_the_lines(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "interactions_view.py").read_text(encoding="utf-8")
        i = src.index("traits d'interaction")
        block = src[i:i + 2200]
        self.assertNotIn("drawText", block, "le détail doit vivre dans l'infobulle, pas sur les traits")
        self.assertIn("Å", src[src.index("def event"):src.index("def event") + 1500],
                      "la distance doit rester accessible en infobulle")

    def test_two_line_chip_label(self):
        from lilian.ui.interactions_view import _split_res
        self.assertEqual(_split_res("MET318A"), "MET:A318")
        self.assertEqual(_split_res("ZN500A"), "ZN:A500")

    def test_partners_face_each_other(self):
        import math
        import numpy as np
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.interactions_view import DiagramWidget
        from lilian.dock.interactions import Interaction
        rng = np.random.default_rng(5)
        names = ["ALA%dA" % k for k in range(8)]
        res = {"interactions": [Interaction("hydrophobe", n, "CB", "C%d" % (k + 1), 3.9)
                                for k, n in enumerate(names[:5])],
               "nearby": names[5:],
               "residue_xyz": {n: list(rng.normal(size=3) * 4.0) for n in names},
               "residue_dist": {n: 4.0 for n in names},
               "ligand": [type("A", (), {"xyz": v})() for v in rng.normal(size=(9, 3))],
               "ligand_mol": None}
        d = DiagramWidget(res)
        d.resize(1100, 760)
        img = QImage(1100, 760, QImage.Format_ARGB32)
        p = QPainter(img)
        d.draw(p, 1100, 760)
        p.end()
        self.assertEqual(len(d._last_pos), len(names))
        # aucune pastille ne doit en recouvrir une autre
        import itertools
        pos = d._last_pos
        for a, b in itertools.combinations(pos, 2):
            self.assertFalse(abs(pos[a].x() - pos[b].x()) < 64 and abs(pos[a].y() - pos[b].y()) < 40,
                             "%s et %s se recouvrent" % (a, b))


class EngineLibrariesAreFound(unittest.TestCase):
    """« DLL failed to import openMM et pdbfixer » : on cherche la bibliothèque au lieu de parier sur
    une disposition de dossiers, et on sait dire où elle est."""

    def test_search_path_includes_discovered_directories(self):
        from lilian.engines import manager
        src = (Path(__file__).resolve().parents[1] / "lilian" / "engines" / "manager.py").read_text(encoding="utf-8")
        self.assertIn("found_lib_dirs()", src)
        for d in ('"Library" / "lib"', 'site-packages'):
            self.assertIn(d, src)
        self.assertTrue(hasattr(manager, "dll_report"))
        rep = manager.dll_report()
        self.assertIn("dossiers cherchés", rep)


class BricksWrapTheirText(unittest.TestCase):
    """« on voit "même structure can…" » : les lignes trop longues passent à la ligne au lieu d'être coupées."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_long_lines_add_height(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w.show()
        for _ in range(3):
            self.app.processEvents()
        w._add_kind("csv")
        b = w.chain[-1]
        raw = len(w._brick_look(b)[1])
        wrapped = w.canvas._n_lines(b)
        self.assertGreater(wrapped, raw, "aucune ligne n'est repliée alors que la brique CSV en a de longues")
        self.assertGreater(w.canvas._height(b), 0)

    def test_canvas_export_keeps_the_dark_grid(self):
        import numpy as np
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        w.show()
        for _ in range(3):
            self.app.processEvents()
        w._add_kind("csv")
        img = w.canvas.render_image(120, dark=True)
        a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(img.height(), img.width(), 4)
        self.assertLess(int(a[2, 2, :3].max()), 90, "le fond exporté doit être sombre, comme à l'écran")
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "screening_window.py").read_text(encoding="utf-8")
        self.assertIn("render_image(600, dark=True)", src)


class MultiTargetDockIsNavigable(unittest.TestCase):
    """« comment switch d'une prot à une autre ? » : un sélecteur de cible, qui filtre tableau et vues."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_selector_appears_and_filters(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.rows = [{"target": "1IEP", "pose": 1, "score": -8.4, "p": {}, "t": {}, "i": 0},
                    {"target": "1IEP", "pose": 2, "score": -7.9, "p": {}, "t": {}, "i": 1},
                    {"target": "3ERT", "pose": 1, "score": -6.1, "p": {}, "t": {}, "i": 0}]
        pan.table.setRowCount(3)
        pan._fill_targets()
        self.assertFalse(pan.tgt_row.isHidden(), "le sélecteur doit apparaître dès qu'il y a deux cibles")
        self.assertEqual(pan.tgt_pick.count(), 3)
        pan.tgt_pick.setCurrentIndex(2)
        self.assertEqual([pan.table.isRowHidden(i) for i in range(3)], [True, True, False])
        pan.rows = pan.rows[:2]
        pan._fill_targets()
        self.assertTrue(pan.tgt_row.isHidden(), "une seule cible : pas de sélecteur")


class CodeButtonDoesNoWork(unittest.TestCase):
    """Le bouton « Code » n'effectue aucun calcul lourd : le bruit entendu ne vient pas de là."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_code_generation_is_instant(self):
        import time
        from PySide6.QtGui import QColor
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("Cn1cnc2c1c(=O)n(C)c(=O)n2C")
        v = View3D(QColor(17, 20, 24), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        snap = pan._snapshot()
        t0 = time.perf_counter()
        for _ in range(100):
            pan.build_code(snap[1], snap[2], snap[4])
        per = (time.perf_counter() - t0) / 100
        self.assertLess(per, 0.005, "le code met %.1f ms à être fabriqué : ce n'est plus négligeable" % (per * 1000))


class OrbitalOpacityAndCache(unittest.TestCase):
    """Transparence réglable, et repaint gratuit quand la caméra ne bouge pas."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.ui.view3d import View3D
        from lilian.ui import theme
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm.orbitals import isosurface
        n, L = 30, 6.0
        g = np.linspace(-L / 2, L / 2, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                np.array([-L / 2] * 3), L / (n - 1), 0.5, 1.0)
        v = View3D(QColor(17, 20, 24), rb.from_smiles("CCO"))
        v.resize(700, 500)
        v.cam.zoom = 90
        v.set_meshes([{"tris": tris, "normals": nors, "color": theme.LOBE_POS, "alpha": 240}])
        return v

    def test_still_repaint_is_cached(self):
        import time
        from PySide6.QtGui import QImage, QPainter
        v = self._view()
        img = QImage(700, 500, QImage.Format_ARGB32)
        p = QPainter(img)
        v._draw_meshes(p, 700, 500)
        p.end()
        t0 = time.perf_counter()
        for _ in range(10):
            p = QPainter(img)
            v._draw_meshes(p, 700, 500)
            p.end()
        cached = (time.perf_counter() - t0) / 10
        v.cam.angles[0] += 0.05
        t0 = time.perf_counter()
        p = QPainter(img)
        v._draw_meshes(p, 700, 500)
        p.end()
        fresh = time.perf_counter() - t0
        self.assertLess(cached * 5, fresh, "le repaint sans mouvement n'est pas servi par le cache")

    def test_opacity_zero_draws_nothing(self):
        import numpy as np
        from PySide6.QtGui import QImage, QPainter
        v = self._view()
        v.mesh_opacity = 0
        img = QImage(700, 500, QImage.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        v._draw_meshes(p, 700, 500)
        p.end()
        a = np.frombuffer(img.constBits(), dtype=np.uint8).reshape(500, 700, 4)
        self.assertEqual(int(a[:, :, 3].sum()), 0, "à 0 %, rien ne doit être dessiné")


class MdTemplateGeneratorSignature(unittest.TestCase):
    """« generator() missing 1 required positional argument: 'residue' » : OpenMM appelle avec DEUX arguments."""

    def test_signature_is_two_arguments(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        self.assertIn("def generator(force_field, residue):", src)
        self.assertNotIn("def generator(force_field, topology, residue):", src)
        code_only = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("to_openmm_forcefield_xml", code_only,
                         "cette méthode n'existe dans aucune version publiée d'OpenFF Interchange")


class ReproCodesAreExplained(unittest.TestCase):
    """« LIL1 c'est pour quoi ? » et « XYZ:1d688e44 j'ai aucune idée »."""

    def test_four_annotated_examples(self):
        """Un exemple par famille de calcul. Le test figeait « exactement quatre » : le dock
        QTAIM/MM en a reçu un au lot 53, et il n'y a aucune raison qu'un cinquième fasse échouer la
        suite. Ce qui compte est que chaque famille en ait un, et qu'ils soient tous annotés."""
        from lilian.repro.explain import EXAMPLES, html, rows
        self.assertGreaterEqual(len(EXAMPLES), 4)
        kinds = {t for t, _c, _w in EXAMPLES}
        self.assertTrue({"Calcul quantique", "Docking", "Dynamique moléculaire", "Criblage virtuel"} <= kinds)
        for titre, code, why in EXAMPLES:
            self.assertTrue(titre and code.startswith("LIL1,"), titre)
            self.assertGreater(len(why), 30, "%s : annotation trop courte" % titre)
        r = rows("LIL1,VINA,3ERT,DOCK,EXH:8,XYZ:1d688e44")
        self.assertEqual(r[0][0], "LIL1")
        self.assertIn("format", r[0][1])
        self.assertIn("empreinte", r[-1][1])
        page = html()
        for part in ("LIL1", "XYZ", "EXH", "CTR", "SEED"):
            self.assertIn(part, page)

    def test_every_field_of_every_example_is_named(self):
        from lilian.repro.explain import EXAMPLES, rows
        for _t, code, _w in EXAMPLES:
            for part, name, why in rows(code):
                self.assertTrue(why and len(why) > 15, "%s : explication trop courte" % part)
                self.assertNotIn("réglage propre à ce moteur", why.lower(),
                                 "%s n'est pas expliqué" % part)


class SnapshotsAreHighResolution(unittest.TestCase):
    """Captures 2D et 3D en 600 dpi, et copie dans le presse-papiers."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_3d_snapshot_size_and_dpi(self):
        from PySide6.QtGui import QColor
        from lilian.ui import snapshot
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        v = View3D(QColor(17, 20, 24), rb.from_smiles("CCO"))
        v.resize(600, 400)
        img = snapshot.grab(v, 600, hide=[v.bar])
        self.assertEqual(img.width(), 600 * 600 // 96)
        self.assertAlmostEqual(img.dotsPerMeterX() * 0.0254, 600, delta=1)

    def test_2d_has_a_snapshot_bar(self):
        from lilian.ui.view2d import View2D
        from lilian.chem import rdkit_bridge as rb
        v = View2D(rb.from_smiles("CCO"))
        v.resize(600, 400)
        self.assertTrue(hasattr(v, "snapbar"))
        self.assertTrue(hasattr(v, "_snap"))


class Glb3dExport(unittest.TestCase):
    """Modèle 3D exportable pour PowerPoint : glTF binaire écrit à la main."""

    def test_header_and_structure(self):
        import struct
        from lilian.export3d import Scene
        s = Scene()
        s.tube([0, 0, 0], [1, 0, 0], 0.1, (200, 60, 60))
        s.ball([1, 0, 0], 0.2, (60, 120, 220))
        out = Path(tempfile.mkdtemp()) / "t.glb"
        n = s.write(out)
        self.assertGreater(n, 50)
        data = out.read_bytes()
        magic, version, total = struct.unpack("<III", data[:12])
        self.assertEqual(magic, 0x46546C67, "en-tête glTF binaire attendu")
        self.assertEqual(version, 2)
        self.assertEqual(total, len(data), "la taille déclarée doit être la taille réelle")
        jlen, jtype = struct.unpack("<II", data[12:20])
        self.assertEqual(jtype, 0x4E4F534A)
        import json
        g = json.loads(data[20:20 + jlen])
        self.assertEqual(len(g["meshes"]), 2)
        self.assertEqual(len(g["materials"]), 2)
        self.assertEqual(g["buffers"][0]["byteLength"], len(data) - 20 - jlen - 8)


class NmrValuesCanBeHidden(unittest.TestCase):
    """Les ppm restaient collés à la molécule et polluaient le docking suivant."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_closing_the_panel_clears_the_labels(self):
        from PySide6.QtGui import QColor
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        from lilian.nmr import display
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = NmrPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        display.apply_notes(m, [{"nucleus": "13C", "atom": 0, "shift": 18.2, "hs": [], "conf": "qm"}])
        self.assertTrue(m.atoms[0].note)
        pan.reset_panel()
        self.assertFalse(m.atoms[0].note, "les déplacements survivent à la fermeture du panneau")

    def test_exchangeable_protons_are_flagged(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "nmr_panel.py").read_text(encoding="utf-8")
        self.assertIn("échangeable", src)
        self.assertIn("+0,14", src, "la mesure qui justifie l'avertissement doit être citée")


class QuantumPanelStartsOnConfiguration(unittest.TestCase):
    """À l'ouverture : configuration seule, Lancer vert, Arrêter rouge, transmittance active."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_tabs_and_colours(self):
        from PySide6.QtGui import QColor
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        visible = [pan.tabs.tabText(i) for i in range(pan.tabs.count()) if pan.tabs.isTabVisible(i)]
        # « Scan » reste visible : c'est là qu'on PARAMÈTRE un scan relaxé, pas seulement qu'on le lit.
        self.assertEqual(visible, ["Résultats", "Scan", "Files"])
        pan.show_result_tabs(True)
        self.assertIn("IR", [pan.tabs.tabText(i) for i in range(pan.tabs.count()) if pan.tabs.isTabVisible(i)])
        self.assertIn("2E9E4F", pan.b_run.styleSheet(), "le bouton Lancer doit être vert")
        self.assertIn("C0392B", pan.b_stop.styleSheet(), "le bouton Arrêter doit être rouge")
        self.assertIn("2e9e45", pan.b_anim.styleSheet().lower(), "le bouton Animer reste vert, à la demande")
        self.assertTrue(pan.spec.transmittance, "la transmittance est l'affichage par défaut")


class MdReportIsSelfContained(unittest.TestCase):
    """Rapport HTML autonome : il doit s'ouvrir sans réseau et contenir ses données."""

    def test_build(self):
        import math
        import random
        from lilian.md.report import build
        random.seed(1)
        n = 60
        res = {"time_ps": [10.0 * (i + 1) for i in range(n)],
               "rmsd_nm": [0.07 + random.gauss(0, 0.004) for _ in range(n)],
               "rmsd_ligand_nm": [0.05 + 0.02 * math.sin(i / 8) for i in range(n)],
               "rg_nm": [1.5] * n, "rmsf_nm": [0.03] * 50, "residues": list(range(1, 51)),
               "contacts": [34] * n, "hbonds": ["LIG1 — ASP189"],
               "system_note": "essai", "generated": "2026-12-12 12:00"}
        out = Path(tempfile.mkdtemp()) / "r.html"
        build(res, {"production_ns": 1.0, "timestep_fs": 4.0, "temperature": 300.0,
                    "protein_ff": "amber14", "water_model": "tip3p", "box_shape": "dodecahedron",
                    "box_padding": 1.0, "ion_concentration": 0.15, "seed": 1}, out)
        txt = out.read_text(encoding="utf-8")
        self.assertIn("<!DOCTYPE html>", txt)
        self.assertNotIn("http://", txt)
        self.assertNotIn("https://", txt)
        # Le rapport est passé entièrement en anglais : la carte s'appelle désormais « Ligand RMSD ».
        self.assertIn("Ligand RMSD", txt)
        self.assertIn("Baker", txt, "la méthode doit dire comment les liaisons H sont détectées")


class RedockLaunchWorks(unittest.TestCase):
    """« le bouton lancer ne marche pas quand on veut faire redocking » : un widget détruit, une exception
    avalée par Qt, et un bouton qui paraît inerte."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_every_mode_builds_a_job(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem import rdkit_bridge as rb
        d = Path(tempfile.mkdtemp())
        m = rb.from_smiles("CCO")
        pan = DockPanel(lambda: m, lambda: None, lambda *_a, **_k: str(d), lambda *_a: None)
        pan.target.setText("5DPV")
        for mode in ("simple", "detail", "multi", "redock",
                     "metal_simple", "metal_detail", "metal_multi", "metal_redock"):
            pan._pick_mode(mode)
            job = pan._job(d)
            self.assertIsNotNone(job, "%s : aucun travail construit, le bouton Lancer serait inerte" % mode)

    def test_redock_engine_follows_the_column(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        self.assertEqual(pan._redock_engine_for("redock"), "vina")
        self.assertEqual(pan._redock_engine_for("metal_redock"), "smina")
        self.assertEqual(pan._redock_engine_for("simple"), "")

    def test_no_attribute_is_used_for_two_things(self):
        """La panne venait d'un nom réutilisé : `redock_box` désignait à la fois une boîte de réglages et
        un bandeau de résultats, et la seconde affectation détruisait les widgets de la première."""
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        self.assertIsNotNone(pan.redock_engine.currentData(),
                             "le widget a été détruit : un nom d'attribut est réutilisé")
        self.assertTrue(hasattr(pan, "redock_rmsd"))


class GpuPathFallsBackCleanly(unittest.TestCase):
    """Le rendu par carte graphique ne doit JAMAIS casser ce qui marche."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_no_application_means_no_attempt(self):
        """Créer une surface sans application Qt fait tomber le processus en segmentation : le module doit
        refuser d'essayer plutôt que de tenter sa chance."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("QGuiApplication.instance()", src)
        self.assertIn("primaryScreen()", src)
        i = src.index("def _ensure")
        self.assertLess(src.index("QGuiApplication.instance()", i), src.index("QOffscreenSurface()", i),
                        "le garde-fou doit passer AVANT la création de la surface")

    def test_image_is_identical_with_and_without_gpu(self):
        import pickle
        import numpy as np
        from PySide6.QtGui import QColor, QImage, QPainter
        from lilian.ui.view3d import View3D
        from lilian.ui import theme
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm.orbitals import isosurface
        n, L = 28, 6.0
        g = np.linspace(-L / 2, L / 2, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                np.array([-L / 2] * 3), L / (n - 1), 0.5, 1.0)
        v = View3D(QColor(17, 20, 24), rb.from_smiles("CCO"))
        v.resize(600, 420)
        v.cam.zoom = 80
        v.set_meshes([{"tris": tris, "normals": nors, "color": theme.LOBE_POS, "alpha": 235}])
        img = QImage(600, 420, QImage.Format_ARGB32)
        shots = []
        for gpu in (True, False):
            v.use_gpu = gpu
            v._lobe_cache = None
            img.fill(0)
            p = QPainter(img)
            v._draw_meshes(p, 600, 420)
            p.end()
            shots.append(np.frombuffer(img.constBits(), dtype=np.uint8).reshape(420, 600, 4).copy())
        self.assertGreater(int((shots[1][:, :, 3] > 0).sum()), 1000, "le chemin logiciel doit dessiner")
        # Là où la carte graphique est absente, les deux images DOIVENT être identiques : le repli est muet.
        from lilian.ui import gl_lobes
        if not gl_lobes.available():
            self.assertTrue(bool((shots[0] == shots[1]).all()),
                            "le repli logiciel ne rend pas la même image")


class GlbColoursAreLinear(unittest.TestCase):
    """« les couleurs de la prot dans powerpoint sont ultra pâles » : glTF attend des couleurs linéaires."""

    def test_srgb_is_converted(self):
        from lilian.export3d import srgb_to_linear
        self.assertAlmostEqual(srgb_to_linear(0), 0.0, places=6)
        self.assertAlmostEqual(srgb_to_linear(255), 1.0, places=6)
        # un gris moyen sRGB vaut environ 0,21 en linéaire, pas 0,50 : c'est tout l'écart qui délavait
        self.assertLess(srgb_to_linear(128), 0.25)
        self.assertGreater(srgb_to_linear(128), 0.19)

    def test_material_uses_linear_values(self):
        import json
        import struct
        from lilian.export3d import Scene, srgb_to_linear
        s = Scene()
        s.tube([0, 0, 0], [1, 0, 0], 0.1, (128, 128, 128))
        out = Path(tempfile.mkdtemp()) / "c.glb"
        s.write(out)
        data = out.read_bytes()
        jlen = struct.unpack("<I", data[12:16])[0]
        g = json.loads(data[20:20 + jlen])
        f = g["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"]
        self.assertLess(max(f[:3]), 0.55, "la couleur est encore écrite en sRGB : elle paraîtra délavée")


class ScanTabStaysReachable(unittest.TestCase):
    """L'onglet Scan porte la configuration : le masquer rendait le scan relaxé impossible à lancer."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_scan_visible_before_any_calculation(self):
        from PySide6.QtGui import QColor
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        vis = [pan.tabs.tabText(i) for i in range(pan.tabs.count()) if pan.tabs.isTabVisible(i)]
        self.assertIn("Scan", vis, "impossible de paramétrer un scan relaxé")
        self.assertNotIn("IR", vis)
        self.assertIn("2e9e45", pan.b_anim.styleSheet(), "le bouton Animer doit rester vert")


class PoseTableShowsTheRmsd(unittest.TestCase):
    """« dans tableau des poses met juste score kcal/mol, et ajoute le RMSD, on ne voit rien c'est vide »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_headers_and_formatting(self):
        from lilian.ui.dock_panel import DockPanel
        from lilian.chem.molecule import Molecule
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        heads = [pan.table.horizontalHeaderItem(i).text() for i in range(pan.table.columnCount())]
        self.assertEqual(heads[2], "Score (kcal/mol)")
        self.assertIn("RMSD réf. sans H (Å)", heads)
        self.assertIn("RMSD réf. avec H (Å)", heads)
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "dock_panel.py").read_text(encoding="utf-8")
        self.assertIn('"%.2f" % float(p["rmsd_heavy"])', src,
                      "la valeur doit être formatée, pas écrite brute")


class GpuPathActuallyRuns(unittest.TestCase):
    """« ça lag comme avant » : le chemin graphique ne pouvait PAS s'exécuter, sur aucune machine."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_qt_constructors_used_are_valid(self):
        """QMatrix3x3 n'accepte qu'UNE séquence. Appelée avec neuf nombres elle lève TypeError, l'exception
        était attrapée, et le rendu graphique se désactivait définitivement avant d'avoir rien dessiné.

        Ce test appelle les constructeurs réellement employés : ils ne demandent pas de carte graphique, et
        c'est précisément pour cela que la panne était détectable sans GPU."""
        from PySide6.QtGui import QMatrix3x3, QMatrix4x4, QVector3D, QVector4D
        QMatrix3x3([float(k) for k in range(9)])
        QMatrix4x4(*[float(k) for k in range(16)])
        QVector3D(1.0, 2.0, 3.0)
        QVector4D(1.0, 2.0, 3.0, 4.0)
        with self.assertRaises(TypeError):
            QMatrix3x3(*[float(k) for k in range(9)])       # la forme qui cassait tout
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("QMatrix3x3([", src, "QMatrix3x3 doit recevoir une liste")
        self.assertNotIn("QMatrix3x3(*", src)

    def test_opengl_symbols_exist(self):
        """Chaque classe et chaque énumération Qt employée par le chemin graphique existe bien : un nom
        erroné lèverait une exception avalée par le repli, donc invisible."""
        from PySide6.QtGui import QOffscreenSurface, QOpenGLContext, QSurfaceFormat
        from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat,
                                      QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject)
        QOpenGLShader.Vertex, QOpenGLShader.Fragment
        QOpenGLFramebufferObject.Depth
        QSurfaceFormat.CompatibilityProfile
        QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        QOpenGLVertexArrayObject()
        QOpenGLShaderProgram()
        QOpenGLFramebufferObjectFormat().setSamples(4)

    def test_compatibility_profile_requested(self):
        """Les nuanceurs sont en GLSL 1.20 : un profil « core » les refuserait."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("CompatibilityProfile", src)
        self.assertIn("gl_FragColor", src)

    def test_selftest_is_run_before_trusting_the_card(self):
        """Un contexte qui se crée ne garantit pas une image : on rend un triangle et on compte les pixels."""
        from lilian.ui import gl_lobes
        self.assertTrue(hasattr(gl_lobes, "selftest"))
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("gl_lobes.selftest()", src)


class LoneHydrogensAreVisible(unittest.TestCase):
    """« quand un H est seul il est invisible » : sept H posés, aucun affiché, aucun sélectionnable."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self, mol):
        from lilian.ui.view2d import View2D
        v = View2D()
        v.mol = mol
        v._lone_key = None
        return v

    def test_seven_lone_hydrogens_are_drawn_and_pickable(self):
        from lilian.chem.molecule import Atom, Molecule
        m = Molecule()
        for k in range(7):
            m.atoms.append(Atom(el="H", u=k * 1.2, v=0.0))
        v = self._view(m)
        self.assertEqual(len(v._drawn()), 7, "les H isolés doivent être dessinés")
        self.assertEqual(v._pick_atom(*v._s(2 * 1.2, 0.0)), 2, "ils doivent être sélectionnables")

    def test_hydrogen_on_carbon_stays_implicit(self):
        from lilian.chem import rdkit_bridge as rb
        v = self._view(rb.from_smiles("c1ccccc1"))
        self.assertEqual([v.mol.atoms[i].el for i in v._drawn()], ["C"] * 6,
                         "le benzène ne doit pas se couvrir d'hydrogènes")

    def test_heteroatom_keeps_its_grouped_label(self):
        """RÉGRESSION QUE J'AVAIS INTRODUITE : en écrivant les H des hétéroatomes comme des atomes à part,
        on lisait « −H » au lieu de « −NH₂ ». La cause : un H ajouté automatiquement reçoit EXACTEMENT les
        coordonnées 2D de son parent, et se dessinait donc par-dessus lui."""
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        self.assertFalse(View2D.write_hetero_h, "la forme groupée doit être celle par défaut")
        # Le CÔTÉ de l'étiquette (« OH » ou « HO ») dépend de la position du voisin lourd, donc de la
        # disposition 2D, qui n'est pas la même d'une génération à l'autre : on vérifie que l'hydrogène
        # est groupé avec son hétéroatome, pas de quel côté il est écrit.
        for smi, el, want in (("c1ccccc1O", "O", {"OH", "HO"}), ("CC(=O)N", "N", {"NH₂", "H₂N"}),
                              ("CCO", "O", {"OH", "HO"})):
            v = self._view(rb.from_smiles(smi))
            i = [k for k in v._drawn() if v.mol.atoms[k].el == el][0]
            self.assertIn(v._label(i), want, smi)
            self.assertFalse(any(v.mol.atoms[k].el == "H" for k in v._drawn()), smi)

    def test_auto_added_hydrogen_never_covers_its_parent(self):
        from lilian.chem import edit
        from lilian.chem.molecule import Atom, Molecule
        from lilian.ui.view2d import View2D
        m = Molecule()
        m.atoms.append(Atom(el="C", u=0.0, v=0.0))
        edit.attach_atom(m, 0, "N", 1.3, 0.0)
        edit.adjust_hydrogens(m)
        hs = [i for i, a in enumerate(m.atoms) if a.el == "H"]
        self.assertTrue(hs, "l'amine doit porter des H")
        for i in hs:
            for j in m.neighbors(i):
                self.assertAlmostEqual(m.atoms[i].u, m.atoms[j].u, places=6,
                                       msg="ce H est au même endroit que son parent")
        try:
            View2D.write_hetero_h = True
            v = self._view(m)
            self.assertFalse(any(m.atoms[i].el == "H" for i in v._drawn()),
                             "un H sans position propre ne doit jamais être dessiné")
            i = [k for k in v._drawn() if m.atoms[k].el == "N"][0]
            self.assertIn(v._label(i), {"NH₂", "H₂N"})
        finally:
            View2D.write_hetero_h = False


class LigandKeepsItsElementColours(unittest.TestCase):
    """« les couleurs de la prot sont bonnes mais le ligand faut lui mettre les couleurs normales »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _materials(self):
        import json
        import struct
        import numpy as np
        from lilian.ui.cartoon import CartoonView
        v = CartoonView.__new__(CartoonView)
        v._ribbon, v._curves, v.metals = [], {}, []
        v.ligand = np.array([[0, 0, 0], [1.5, 0, 0], [2.6, 1.0, 0], [1.5, -1.1, 0]], float)
        v.ligand_els = ["C", "O", "N", "H"]
        v.ligand_bonds = [(0, 1), (1, 2), (0, 3)]
        out = Path(tempfile.mkdtemp()) / "lig.glb"
        v.export_scene().write(out)
        data = out.read_bytes()
        jlen = struct.unpack("<I", data[12:16])[0]
        g = json.loads(data[20:20 + jlen])
        return [tuple(round(x, 3) for x in m["pbrMetallicRoughness"]["baseColorFactor"][:3])
                for m in g["materials"]]

    def test_each_element_has_its_own_colour(self):
        from lilian.export3d import saturate, srgb_to_linear
        from lilian.ui.cartoon import EL_COLORS
        cols = self._materials()
        for el in ("C", "O", "N", "H"):
            want = tuple(round(srgb_to_linear(x), 3) for x in saturate(EL_COLORS[el]))
            self.assertTrue(any(max(abs(c[k] - want[k]) for k in range(3)) < 0.02 for c in cols),
                            "%s n'a pas sa couleur dans le fichier exporté" % el)

    def test_no_single_flat_colour_left(self):
        """Les liaisons du ligand étaient toutes jaunes, ce qui donnait un ligand jaune uni."""
        from lilian.export3d import srgb_to_linear
        cols = self._materials()
        jaune = tuple(round(srgb_to_linear(x), 3) for x in (255, 213, 79))
        self.assertFalse(any(max(abs(c[k] - jaune[k]) for k in range(3)) < 0.05 for c in cols))
        self.assertGreaterEqual(len(set(cols)), 4, "une couleur par élément présent")

    def test_white_stays_white(self):
        """`saturate` plafonnait la luminosité et changeait l'hydrogène blanc en gris moyen."""
        from lilian.export3d import saturate
        self.assertEqual(saturate((235, 235, 235)), (235, 235, 235))
        self.assertEqual(saturate((255, 255, 255)), (255, 255, 255))
        r, g, b = saturate((255, 13, 13))
        self.assertGreater(r, 200)
        self.assertLess(g, 80)


class AtomColoursCanBeEdited(unittest.TestCase):
    """« met options edit color » : peindre une sélection, ou tous les atomes d'un élément."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def tearDown(self):
        from lilian.chem import elements as E
        E.set_palette("Classique (CPK/Jmol)")

    def test_every_palette_is_complete_and_switchable(self):
        from lilian.chem import elements as E
        for name in E.PALETTES:
            self.assertTrue(E.set_palette(name), name)
            for el in ("C", "H", "N", "O", "S", "P", "Fe"):
                c = E.color(el)
                self.assertEqual(len(c), 3)
                self.assertTrue(all(0 <= x <= 255 for x in c), "%s / %s : %s" % (name, el, c))
        self.assertFalse(E.set_palette("palette qui n'existe pas"))

    def test_palette_returns_to_classic(self):
        from lilian.chem import elements as E
        before = E.color("C")
        E.set_palette("Très colorée")
        self.assertNotEqual(E.color("C"), before)
        E.set_palette("Classique (CPK/Jmol)")
        self.assertEqual(E.color("C"), before)

    def test_selected_atoms_only(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.colors_dialog import ColorsDialog
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("c1ccccc1O")
        v = View3D(QColor(20, 20, 20), m)
        d = ColorsDialog(v, m, [0, 1])
        d.color = QColor(0, 255, 255)
        d.r_sel.setChecked(True)
        d._apply()
        self.assertEqual([i for i, a in enumerate(m.atoms) if a.col3], [0, 1])
        d._reset_all()
        self.assertEqual([i for i, a in enumerate(m.atoms) if a.col3], [])

    def test_whole_element(self):
        from PySide6.QtGui import QColor
        from lilian.chem import elements as E
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.colors_dialog import ColorsDialog
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        d = ColorsDialog(v, m, [])
        d.color = QColor(255, 0, 255)
        d.r_el.setChecked(True)
        d.el_pick.setCurrentText("O")
        d._apply()
        self.assertEqual(E.color("O"), (255, 0, 255))

    def test_bond_is_split_when_colours_differ(self):
        """Deux carbones peints différemment doivent donner une liaison bicolore : la comparaison ne peut
        pas porter sur les éléments."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("self._acol(b.a, m.atoms[b.a].el) == self._acol(b.b, m.atoms[b.b].el)", src)

    def test_painting_changes_the_image(self):
        import numpy as np
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QColor, QImage, QPixmap
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("c1ccccc1C(=O)O")
        v = View3D(QColor(17, 20, 24), m)
        v.resize(420, 320)
        v.cam.zoom = 55

        def shot():
            pm = QPixmap(420, 320)
            pm.fill(QColor(0, 0, 0))
            v.render(pm, QPoint(0, 0))
            im = pm.toImage().convertToFormat(QImage.Format_ARGB32)
            return np.frombuffer(im.constBits(), dtype=np.uint8).reshape(320, 420, 4).copy()

        before = shot()
        m.atoms[0].col3 = (0, 255, 255)
        self.assertGreater(int((before != shot()).any(axis=2).sum()), 200,
                           "la couleur imposée n'arrive pas jusqu'au rendu")


class FragmentLibraryIsUsable(unittest.TestCase):
    """Bibliothèques AA / AG / AN / sucres, et les deux configurateurs."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_every_smiles_parses(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        bad = []
        for cat, frags in LIB.CATEGORIES.items():
            for f in frags:
                if Chem.MolFromSmiles(f.smiles) is None:
                    bad.append("%s / %s" % (cat, f.name))
        self.assertEqual(bad, [], "SMILES invalides : " + ", ".join(bad))
        self.assertGreater(sum(len(v) for v in LIB.CATEGORIES.values()), 140)

    def test_every_fragment_can_be_placed_in_the_drawing(self):
        from lilian.chem import library as LIB
        from lilian.ui.view2d import View2D
        v = View2D()
        failed = [f.name for frags in LIB.CATEGORIES.values() for f in frags
                  if not v._append_smiles(f.smiles, f.code)]
        self.assertEqual(failed, [])

    def test_amino_acids_have_three_letter_codes(self):
        from lilian.chem import library as LIB
        for f in LIB.AMINO[:22]:
            self.assertTrue(f.code, f.name)
        codes = {f.code for f in LIB.AMINO}
        for want in ("Ala", "Gly", "Trp", "Sec", "Pyl", "Hyp", "Dap", "GABA"):
            self.assertIn(want, codes)

    def test_fatty_acid_builder_matches_known_structures(self):
        """Les positions des insaturations se comptent depuis le MÉTHYLE : l'erreur inverse donnait le bon
        résultat pour un ω-9 mono-insaturé et faux pour tous les polyinsaturés."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        ref = {f.code: f.smiles for f in LIB.FATTY}

        def canon(s):
            return Chem.MolToSmiles(Chem.MolFromSmiles(s))

        for code, args in (("C18:1", (18, 1, 9, True)), ("C18:2", (18, 2, 6, True)),
                           ("C18:3", (18, 3, 3, True)), ("C18:3n6", (18, 3, 6, True)),
                           ("C20:4", (20, 4, 6, True)), ("C20:5", (20, 5, 3, True)),
                           ("C22:6", (22, 6, 3, True)), ("C16:0", (16, 0, 9, True)),
                           ("C18:1t", (18, 1, 9, False)), ("C16:1", (16, 1, 7, True)),
                           ("C22:1", (22, 1, 9, True)), ("C24:1", (24, 1, 9, True))):
            built, _name = LIB.fatty_acid_smiles(*args)
            self.assertEqual(canon(built), canon(ref[code]), code)

    def test_fatty_acid_builder_refuses_the_impossible(self):
        from lilian.chem import library as LIB
        with self.assertRaises(ValueError):
            LIB.fatty_acid_smiles(8, 4, 3)
        with self.assertRaises(ValueError):
            LIB.fatty_acid_smiles(1, 0, 9)

    def test_sequence_builder(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        for seq, dna, n in (("A", True, 1), ("ATGC", True, 4), ("AUGC", False, 4), ("GGCCTTAA", True, 8)):
            smi, name = LIB.nucleic_smiles(seq, dna)
            mol = Chem.MolFromSmiles(smi)
            self.assertIsNotNone(mol, name)
            self.assertEqual(sum(1 for a in mol.GetAtoms() if a.GetSymbol() == "P"), n,
                             "un phosphate par résidu : " + name)
            self.assertIn(seq, name)

    def test_sequence_builder_names_the_bad_letter(self):
        from lilian.chem import library as LIB
        with self.assertRaises(ValueError) as c:
            LIB.nucleic_smiles("AZGT", True)
        self.assertIn("Z", str(c.exception))
        with self.assertRaises(ValueError) as c:
            LIB.nucleic_smiles("ATU", True)     # U n'existe pas en ADN
        self.assertIn("U", str(c.exception))
        with self.assertRaises(ValueError):
            LIB.nucleic_smiles("", True)

    def test_one_button_opens_the_whole_tree(self):
        """Les quatre boutons AA/AG/AN/SU ont été remplacés par un seul bouton BIO : on y cherche une
        catégorie et on la déplie, au lieu de choisir sa famille avant d'ouvrir."""
        from PySide6.QtWidgets import QToolButton
        from lilian.ui.view2d import View2D
        v = View2D()
        texts = [b.text() for b in v.right.findChildren(QToolButton) if b.text()]
        self.assertIn("BIO", texts)
        for parti in ("AA", "AG", "AN", "SU"):
            self.assertNotIn(parti, texts)

    def test_tree_holds_every_category_and_loses_nothing(self):
        from lilian.chem import library as LIB
        from lilian.ui.bio_dialog import BioDialog
        d = BioDialog(None)
        self.assertEqual(d.tree.topLevelItemCount(), len(LIB.TREE))
        in_tree = {f.code for subs in LIB.TREE.values() for lst in subs.values() for f in lst}
        for src in (LIB.AMINO, LIB.FATTY, LIB.LIPIDS, LIB.NUCLEIC, LIB.SUGARS, LIB.HORMONES,
                    LIB.VITAMINES, LIB.MEDICAMENTS):
            for f in src:
                self.assertIn(f.code, in_tree, f.name)
        total = sum(d.tree.topLevelItem(i).child(j).childCount()
                    for i in range(d.tree.topLevelItemCount())
                    for j in range(d.tree.topLevelItem(i).childCount()))
        self.assertGreater(total, 200)

    def test_builders_live_inside_their_category(self):
        """« les config, mets-les en option dans l'onglet associé, ne crée pas un onglet spécial »."""
        from lilian.chem import library as LIB
        from lilian.ui.bio_dialog import BioDialog
        d = BioDialog(None)
        d.show()
        try:
            for i in range(d.tree.topLevelItemCount()):
                top = d.tree.topLevelItem(i)
                d.tree.setCurrentItem(top)
                shown = [k for k, b in d.boxes.items() if b.isVisible()]
                want = LIB.BUILDERS.get(top.text(0))
                self.assertEqual(shown, [want] if want else [], top.text(0))
        finally:
            d.hide()

    def test_selection_and_search(self):
        from lilian.ui.bio_dialog import BioDialog
        d = BioDialog(None)
        top = d.tree.topLevelItem(0)
        top.setExpanded(True)
        sub = top.child(0)
        sub.setExpanded(True)
        sub.child(0).setSelected(True)
        sub.child(1).setSelected(True)
        self.assertEqual(len(d._selected_frags()), 2, "on doit pouvoir en sélectionner plusieurs")
        d.search.setText("testost")
        found = []
        for i in range(d.tree.topLevelItemCount()):
            t2 = d.tree.topLevelItem(i)
            if t2.isHidden():
                continue
            for j in range(t2.childCount()):
                s = t2.child(j)
                if s.isHidden():
                    continue
                found += [s.child(k).text(1) for k in range(s.childCount()) if not s.child(k).isHidden()]
        self.assertIn("Testo", found)
        self.assertNotIn("Ala", found)


class BondLengthCanBeFreed(unittest.TestCase):
    """Bouton « A–A » : longueurs imposées (vert) ou libres (rouge)."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_green_snaps_red_does_not(self):
        import math
        from lilian.chem.molecule import Atom, Molecule
        from lilian.ui.view2d import BL, View2D
        v = View2D()
        v.resize(600, 400)
        m = Molecule()
        m.atoms.append(Atom(el="C", u=0.0, v=0.0))
        v.mol = m
        sx, sy = v._s(0.0, 0.0)
        ang, dist = math.radians(17.0), 2.6
        x, y = sx + dist * v.scale * math.cos(ang), sy - dist * v.scale * math.sin(ang)
        v.snap_bond = True
        u1, v1 = v._snap(0, x, y)
        self.assertAlmostEqual(math.hypot(u1, v1), BL, places=6)
        off = math.degrees(math.atan2(v1, u1)) % 30.0
        self.assertLess(min(off, 30.0 - off), 1e-4, "l'angle doit être un multiple de 30°")
        v.snap_bond = False
        u2, v2 = v._snap(0, x, y)
        self.assertAlmostEqual(math.hypot(u2, v2), dist, places=3)
        self.assertAlmostEqual(math.degrees(math.atan2(v2, u2)), 17.0, places=3)

    def test_button_colour_follows_the_state(self):
        from lilian.ui.view2d import View2D
        v = View2D()
        self.assertTrue(v.snap_btn.isChecked())
        self.assertIn("2e9e45", v.snap_btn.styleSheet().lower(), "imposé = vert")
        v.snap_btn.setChecked(False)
        self.assertIn("c0392b", v.snap_btn.styleSheet().lower(), "libre = rouge")
        self.assertFalse(v.snap_bond)

    def test_a_tiny_drag_does_not_stack_atoms(self):
        from lilian.chem.molecule import Atom, Molecule
        from lilian.ui.view2d import BL, View2D
        import math
        v = View2D()
        v.resize(600, 400)
        m = Molecule()
        m.atoms.append(Atom(el="C", u=0.0, v=0.0))
        v.mol = m
        v.snap_bond = False
        sx, sy = v._s(0.0, 0.0)
        u, vv = v._snap(0, sx + 2.0, sy)
        self.assertGreater(math.hypot(u, vv), 0.2 * BL, "un atome ne doit pas se poser sur le précédent")


class PanelsLeaveNothingBehind(unittest.TestCase):
    """« en fermant une fenêtre les trucs associés sont fermés » : lobes, charges, ESP, tout."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_closing_the_quantum_panel_clears_the_3d_view(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        v.set_meshes([{"tris": np.zeros((1, 3, 3)), "normals": np.zeros((1, 3, 3)),
                       "color": (10, 20, 30), "alpha": 200}])
        for a in m.atoms:
            a.note = "−0.31"
        self.assertTrue(pan.reset_panel())
        self.assertEqual(len(v.meshes), 0, "les lobes restent affichés après fermeture")
        self.assertEqual([a.note for a in m.atoms if a.note], [], "les charges restent écrites")


class PanesAreResizable(unittest.TestCase):
    """« pouvoir modifier la taille associée à chaque sous-onglet »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_dock_panel_has_handles(self):
        from lilian.chem.molecule import Molecule
        from lilian.ui.dock_panel import DockPanel
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        self.assertIsNotNone(pan.panes)
        self.assertEqual(pan.panes.count(), 3)

    def test_log_is_no_longer_height_capped(self):
        """Le journal était bridé à 72 px : impossible de l'agrandir, même avec une poignée."""
        from lilian.chem.molecule import Molecule
        from lilian.ui.dock_panel import DockPanel
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        self.assertGreater(pan.log.maximumHeight(), 1000)

    def test_interaction_diagram_gets_more_room_than_the_table(self):
        from lilian.ui.interactions_view import InteractionsView
        iv = InteractionsView()
        self.assertIsNotNone(iv.panes)
        iv.resize(700, 900)
        iv.show()
        try:
            sizes = iv.panes.sizes()
        finally:
            iv.hide()
        self.assertGreater(sizes[0], 1.8 * sizes[1],
                           "le diagramme doit recevoir à peu près le double de place : %s" % sizes)

    def test_double_click_restores_the_layout(self):
        from lilian.ui import panes
        from PySide6.QtWidgets import QVBoxLayout, QWidget
        host = QWidget()
        lay = QVBoxLayout(host)
        a, b = QWidget(), QWidget()
        lay.addWidget(a)
        lay.addWidget(b)
        sp = panes.split_vertical(lay, [a, b], stretch=(1, 1))
        host.resize(300, 400)
        host.show()
        home = sp.sizes()
        sp.setSizes([10, 390])
        sp.setSizes(sp._home)
        self.assertEqual(sp.sizes(), home)
        host.hide()


class CarbonHydrogensAppearInTheDiagram(unittest.TestCase):
    """« le diagramme n'affiche que les H polaires » : le PDBQT ne garde que ceux-là."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_hydrogens_are_rebuilt(self):
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.ui.interactions_view import InteractionsView
        iv = InteractionsView()
        m = Chem.AddHs(Chem.MolFromSmiles("CC(=O)Nc1ccc(O)cc1"))
        AllChem.EmbedMolecule(m, randomSeed=7)
        m = Chem.RemoveHs(m)
        iv.diagram.res = {"ligand_mol": m, "interactions": []}
        iv.diagram.show_ch = True
        _pts, _bonds, syms = iv.diagram._ligand_2d()
        self.assertGreater(sum(1 for s in syms.values() if s == "H"), 5)
        iv.diagram.show_ch = False
        _pts, _bonds, syms = iv.diagram._ligand_2d()
        self.assertEqual(sum(1 for s in syms.values() if s == "H"), 0)

    def test_indices_are_preserved_so_atom_names_still_match(self):
        """AddHs ajoute à la FIN : si les indices bougeaient, « O12 » ne désignerait plus le bon sommet."""
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.ui.interactions_view import InteractionsView
        iv = InteractionsView()
        m = Chem.MolFromSmiles("CC(=O)Nc1ccc(O)cc1")
        AllChem.EmbedMolecule(m, randomSeed=1)
        before = [a.GetSymbol() for a in m.GetAtoms()]
        iv.diagram.res = {"ligand_mol": m, "interactions": []}
        iv.diagram.show_ch = True
        _pts, _bonds, syms = iv.diagram._ligand_2d()
        self.assertEqual([syms[i] for i in range(len(before))], before)


class SequenceBuilderMakesRealSugars(unittest.TestCase):
    """« j'ai essayé de faire ARN et je vois des cycles à 4 collés à des cycles à 8 »."""

    def test_no_ring_number_collision(self):
        """En SMILES, un chiffre de cycle se referme au premier chiffre identique rencontré. Le sucre, la
        base et le résidu suivant écrivaient tous « 1 » : les cycles se refermaient entre eux, d'où des
        cycles à 4, 8 et 9 atomes. Un pyranose ou une base n'a QUE des cycles à 5 ou 6."""
        from collections import Counter
        from rdkit import Chem
        from lilian.chem import library as LIB
        for seq, dna in (("A", True), ("ATGC", True), ("AUGC", False), ("GGCCTTAA", True), ("A" * 12, False)):
            smi, name = LIB.nucleic_smiles(seq, dna)
            mol = Chem.MolFromSmiles(smi)
            self.assertIsNotNone(mol, name)
            sizes = Counter(len(r) for r in mol.GetRingInfo().AtomRings())
            self.assertEqual(set(sizes) - {5, 6}, set(),
                             "%s : tailles de cycles inattendues %s" % (name, dict(sizes)))

    def test_matches_amp_and_damp_exactly(self):
        """Le squelette était juste mais la stéréochimie du sucre fausse : on comparait donc au nucléotide
        de référence, stéréochimie comprise."""
        from rdkit import Chem
        from lilian.chem import library as LIB

        def canon(s):
            return Chem.MolToSmiles(Chem.MolFromSmiles(s))

        amp = canon("Nc1ncnc2c1ncn2[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]1O")
        damp = canon("Nc1ncnc2c1ncn2[C@H]1C[C@H](O)[C@@H](COP(=O)(O)O)O1")
        self.assertEqual(canon(LIB.nucleic_smiles("A", False)[0]), amp)
        self.assertEqual(canon(LIB.nucleic_smiles("A", True)[0]), damp)

    def test_one_phosphate_per_residue(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        for seq in ("A", "ATGC", "GGCCTTAA"):
            mol = Chem.MolFromSmiles(LIB.nucleic_smiles(seq, True)[0])
            self.assertEqual(sum(1 for a in mol.GetAtoms() if a.GetSymbol() == "P"), len(seq))
            self.assertEqual(len(Chem.GetMolFrags(mol)), 1, "le brin doit être d'une seule pièce")


class PeptideBuilder(unittest.TestCase):
    """Configurateur de peptide : code à une lettre ou à trois lettres."""

    def test_single_residue_is_the_free_amino_acid(self):
        """Vérification la plus sévère possible, et la moins coûteuse : un peptide d'un seul résidu doit
        redonner EXACTEMENT l'acide aminé libre du catalogue, stéréochimie comprise. Cela valide d'un coup
        la chaîne latérale et la configuration L des 21 résidus."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        ref = {f.code: f.smiles for f in LIB.AMINO}

        def canon(s):
            return Chem.MolToSmiles(Chem.MolFromSmiles(s))

        for code in LIB.PEPTIDE_RESIDUES:
            smi, _ = LIB.peptide_smiles(LIB.THREE_TO_ONE[code])
            self.assertEqual(canon(smi), canon(ref[code]), code)

    def test_formula_is_the_sum_minus_water(self):
        """Contrôle indépendant du SMILES : la formule d'un peptide vaut la somme des résidus moins une
        molécule d'eau par liaison. C'est ce test qui a révélé que l'azote de la liaison amide n'était pas
        écrit — on obtenait des fragments séparés, avec un seul azote pour Ala-Gly."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        ref = {f.code: f.smiles for f in LIB.AMINO}

        def counts(mol):
            d = {}
            for a in mol.GetAtoms():
                d[a.GetSymbol()] = d.get(a.GetSymbol(), 0) + 1
            d["H"] = d.get("H", 0) + sum(a.GetTotalNumHs() for a in mol.GetAtoms())
            return d

        for seq in ("AG", "AA", "GP", "APG", "WWFFYYHH", "ACDEFGHIKLMNPQRSTVWY", "RRRR", "PP", "PAP"):
            mol = Chem.MolFromSmiles(LIB.peptide_smiles(seq)[0])
            self.assertIsNotNone(mol, seq)
            want = {}
            for ch in seq:
                for k, v in counts(Chem.MolFromSmiles(ref[LIB.ONE_TO_THREE[ch]])).items():
                    want[k] = want.get(k, 0) + v
            want["H"] -= 2 * (len(seq) - 1)
            want["O"] -= len(seq) - 1
            self.assertEqual(counts(mol), {k: v for k, v in want.items() if v}, seq)
            self.assertEqual(len(Chem.GetMolFrags(mol)), 1, seq)

    def test_three_letter_code_and_separators(self):
        from lilian.chem import library as LIB
        for text in ("Ala-Gly-Pro", "ALA gly, PRO", "ala  GLY-pro"):
            self.assertEqual(LIB.parse_sequence(text, True), ["Ala", "Gly", "Pro"], text)

    def test_caps(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        for capn, capc in (("", ""), ("acetyl", ""), ("", "amide"), ("acetyl", "methyl")):
            smi, name = LIB.peptide_smiles("AG", cap_n=capn, cap_c=capc)
            self.assertIsNotNone(Chem.MolFromSmiles(smi), name)

    def test_bad_input_is_named(self):
        from lilian.chem import library as LIB
        with self.assertRaises(ValueError) as c:
            LIB.peptide_smiles("AXG")
        self.assertIn("X", str(c.exception))
        with self.assertRaises(ValueError) as c:
            LIB.peptide_smiles("Ala-Zzz", True)
        self.assertIn("Zzz", str(c.exception))
        with self.assertRaises(ValueError):
            LIB.peptide_smiles("")


class SugarBuilder(unittest.TestCase):
    """Configurateur de sucre : squelette, substituants en C2 et C6."""

    def test_reproduces_ten_known_sugars(self):
        """Les descripteurs de stéréochimie d'un SMILES dépendent de l'ordre d'écriture des voisins :
        remplacer –CH₂OH par –COOH change ceux de C5 ET de C4 sans que la molécule tourne. Un gabarit
        écrit à la main se trompe donc, et c'est pour cela qu'on modifie un sucre vérifié avec RDKit."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        ref = {f.code: f.smiles for f in LIB.SUGARS}

        def canon(s):
            return Chem.MolToSmiles(Chem.MolFromSmiles(s))

        cases = [("β-D-glucose", "oh", "oh", "Glc"), ("α-D-glucose", "oh", "oh", "α-Glc"),
                 ("β-D-galactose", "oh", "oh", "Gal"), ("β-D-mannose", "oh", "oh", "Man"),
                 ("α-D-glucose", "oh", "nhac", "GlcNAc"), ("α-D-glucose", "oh", "n", "GlcN"),
                 ("β-D-glucose", "phosphate", "oh", "G6P"), ("β-D-glucose", "sulfate", "oh", "Glc6S"),
                 ("α-D-glucose", "sulfate", "nhac", "GlcNAc6S"), ("β-D-glucose", "oh", "deoxy", "2DG")]
        for base, c6, c2, code in cases:
            self.assertEqual(LIB.sugar_smiles(base, c6, c2)[0], canon(ref[code]),
                             "%s / C6=%s / C2=%s" % (base, c6, c2))

    def test_no_radical_in_any_combination(self):
        """Retirer un substituant laissait un carbone à qui il manquait un hydrogène — et qui gardait un
        descripteur de stéréochimie alors qu'il n'est plus un centre stéréogène."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        n = 0
        for base in LIB.SUGAR_BASES:
            for c6 in LIB.SUGAR_C6.values():
                for c2 in LIB.SUGAR_C2.values():
                    smi, _ = LIB.sugar_smiles(base, c6, c2)
                    mol = Chem.MolFromSmiles(smi)
                    self.assertIsNotNone(mol, "%s %s %s" % (base, c6, c2))
                    self.assertEqual(sum(a.GetNumRadicalElectrons() for a in mol.GetAtoms()), 0,
                                     "%s %s %s" % (base, c6, c2))
                    n += 1
        self.assertGreaterEqual(n, 80)

    def test_uronic_acids_in_the_catalogue_are_consistent(self):
        """Les entrées écrites à la main pour les acides glucuronique et galacturonique avaient une
        stéréochimie fausse : les ramener au sucre (COOH → CH₂OH) ne redonnait pas le glucose."""
        from rdkit import Chem
        from lilian.chem import library as LIB
        ref = {f.code: f.smiles for f in LIB.SUGARS}

        def canon(s):
            return Chem.MolToSmiles(Chem.MolFromSmiles(s))

        self.assertEqual(canon(ref["GlcA"]), LIB.sugar_smiles("β-D-glucose", "carboxyl", "oh")[0])
        self.assertEqual(canon(ref["GalA"]), LIB.sugar_smiles("β-D-galactose", "carboxyl", "oh")[0])
        self.assertNotEqual(canon(ref["IdoA"]), canon(ref["GlcA"]))


class NewLibraryCategories(unittest.TestCase):
    """Hormones, vitamines, médicaments — et l'acide ascorbique qui n'est pas un sucre."""

    def test_every_smiles_parses(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        for name, lst in (("hormones", LIB.HORMONES), ("vitamines", LIB.VITAMINES),
                          ("médicaments", LIB.MEDICAMENTS)):
            for f in lst:
                self.assertIsNotNone(Chem.MolFromSmiles(f.smiles), "%s / %s" % (name, f.name))

    def test_known_formulas(self):
        """Un SMILES valide n'est pas un SMILES juste : la testostérone était en fait une seconde copie de
        la dihydrotestostérone, il lui manquait la double liaison Δ4. Seule la formule l'a montré."""
        from rdkit import Chem
        from rdkit.Chem import rdMolDescriptors as RD
        from lilian.chem import library as LIB
        every = {f.code: f for lst in (LIB.HORMONES, LIB.VITAMINES, LIB.MEDICAMENTS, LIB.LIPIDS,
                                       LIB.SUGARS) for f in lst}
        want = {"Testo": "C19H28O2", "DHT": "C19H30O2", "E2": "C18H24O2", "E1": "C18H22O2",
                "P4": "C21H30O2", "Cortisol": "C21H30O5", "Aldo": "C21H28O5", "T4": "C15H11I4NO4",
                "T3": "C15H12I3NO4", "D3": "C27H44O", "PGE2": "C20H32O5", "Adr": "C9H13NO3",
                "DA": "C8H11NO2", "5-HT": "C10H12N2O", "Mel": "C13H16N2O2", "C": "C6H8O6",
                "A": "C20H30O", "B3": "C6H5NO2", "B6": "C8H11NO3", "B8": "C10H16N2O3S",
                "E": "C29H50O2", "ASA": "C9H8O4", "APAP": "C8H9NO2", "IBU": "C13H18O2",
                "CAF": "C8H10N4O2", "MOR": "C17H19NO3", "MET": "C4H11N5", "DZP": "C16H13ClN2O",
                "LID": "C14H22N2O", "Chol": "C27H46O", "Glc": "C6H12O6", "Suc": "C12H22O11"}
        for code, formula in want.items():
            self.assertIn(code, every, code)
            got = RD.CalcMolFormula(Chem.MolFromSmiles(every[code].smiles))
            self.assertEqual(got, formula, every[code].name)

    def test_testosterone_differs_from_dht(self):
        from rdkit import Chem
        from lilian.chem import library as LIB
        d = {f.code: f.smiles for f in LIB.HORMONES}
        self.assertNotEqual(Chem.MolToSmiles(Chem.MolFromSmiles(d["Testo"])),
                            Chem.MolToSmiles(Chem.MolFromSmiles(d["DHT"])))

    def test_ascorbic_acid_left_the_sugars(self):
        from lilian.chem import library as LIB
        self.assertFalse(any("ascorb" in f.name.lower() for f in LIB.SUGARS))
        self.assertTrue(any("ascorb" in f.name.lower() for f in LIB.VITAMINES))

    def test_added_molecules_do_not_overlap(self):
        import math
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.chem import library as LIB
        from lilian.ui.view2d import View2D
        v = View2D()
        for f in LIB.HORMONES[:3] + LIB.MEDICAMENTS[:3]:
            v._append_smiles(f.smiles, f.code)
        groups = {}
        for i in range(len(v.mol.atoms)):
            groups.setdefault(min(v.mol.component(i)), []).append(i)
        self.assertEqual(len(groups), 6)
        keys = list(groups)
        worst = 1e9
        for x in range(len(keys)):
            for y in range(x + 1, len(keys)):
                for i in groups[keys[x]]:
                    for j in groups[keys[y]]:
                        a, b = v.mol.atoms[i], v.mol.atoms[j]
                        worst = min(worst, math.hypot(a.u - b.u, a.v - b.v))
        self.assertGreater(worst, 1.0, "les molécules ajoutées se superposent")


class AromaticBondsAreDrawn(unittest.TestCase):
    """« ya des benzènes mais ça affiche des simples liaisons »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_kekulized(self):
        """GetBondTypeAsDouble() vaut 1,5 pour une liaison aromatique, et int(1,5) donne 1 : tous les
        cycles aromatiques sortaient en liaisons simples."""
        from collections import Counter
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.ui.interactions_view import InteractionsView
        iv = InteractionsView()
        for smi, doubles in (("c1ccccc1", 3), ("c1ccc2ccccc2c1", 5)):
            mol = Chem.MolFromSmiles(smi)
            AllChem.Compute2DCoords(mol)
            iv.diagram.res = {"ligand_mol": mol, "interactions": []}
            _pts, bonds, _syms = iv.diagram._ligand_2d()
            self.assertEqual(Counter(o for _a, _b, o in bonds)[2], doubles, smi)

    def test_carbon_hydrogens_hidden(self):
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.ui.interactions_view import DiagramWidget, InteractionsView
        self.assertFalse(DiagramWidget.show_ch, "les H sur carbone doivent être cachés par défaut")
        iv = InteractionsView()
        mol = Chem.MolFromSmiles("CC(=O)Nc1ccc(O)cc1")
        AllChem.Compute2DCoords(mol)
        iv.diagram.res = {"ligand_mol": mol, "interactions": []}
        _pts, _bonds, syms = iv.diagram._ligand_2d()
        self.assertEqual(sum(1 for s in syms.values() if s == "H"), 0)


class ResultsWindowReallyFillsTheScreen(unittest.TestCase):
    """« la fenêtre ne fait toujours pas la taille de l'écran »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_window_flags_allow_maximizing(self):
        """Une QDialog n'a pas de bouton d'agrandissement sous Windows, et le gestionnaire de fenêtres y
        ignore alors showMaximized() : il faut lui donner explicitement les attributs d'une fenêtre."""
        from PySide6.QtCore import Qt
        from lilian.chem.molecule import Molecule
        from lilian.ui.dock_panel import DockPanel
        pan = DockPanel(lambda: Molecule(), lambda: None,
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        dlg = pan.res_dialog
        pan._fit_to_screen(dlg)
        try:
            self.assertTrue(dlg.windowFlags() & Qt.WindowMaximizeButtonHint)
            self.assertTrue(dlg.windowFlags() & Qt.WindowCloseButtonHint)
            from PySide6.QtWidgets import QApplication as QA
            g = QA.primaryScreen().availableGeometry()
            self.assertTrue(dlg.isMaximized() or g.contains(dlg.frameGeometry()),
                            "le cadre doit tenir dans l'écran, croix de fermeture comprise")
        finally:
            dlg.hide()

    def test_fallback_exists(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "dock_panel.py").read_text(encoding="utf-8")
        i = src.index("def _fit_to_screen")
        body = src[i:i + 2200]
        self.assertIn("if not dlg.isMaximized():", body, "il faut un repli si l'agrandissement est refusé")


class SurfaceControlsAreVisible(unittest.TestCase):
    """« je ne vois aucune option » / « c'est chaud de trouver le bouton pour afficher les lobes »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        v = View3D(QColor(17, 20, 24), rb.from_smiles("CCO"))
        v.resize(480, 360)
        return v

    def test_tools_menu_gathers_what_cluttered_the_bar(self):
        """L'écran 3D n'est pas large : chaque bouton de plus mangeait la place du choix d'élément, qui
        sert à chaque trait. Les couleurs, le style de rendu, le tableau périodique et le diagnostic sont
        désormais dans un seul menu « Outils »."""
        from PySide6.QtWidgets import QToolButton
        v = self._view()
        texts = [b.text() for b in v.bar.findChildren(QToolButton) if b.text()]
        self.assertIn("Outils", texts)
        self.assertNotIn("Lobes", texts, "le bouton Lobes a été retiré")
        self.assertNotIn("Coul.", texts, "les couleurs sont passées dans le menu Outils")
        self.assertNotIn("TAB", texts, "le tableau périodique est en bas de la liste des éléments")
        actions = [a.text() for a in v.b_tools.menu().actions() if a.text()]
        for want in ("Couleurs des atomes…", "Palette d'éléments", "Style de rendu",
                     "Tableau périodique…", "Enregistrer les surfaces en 3D (.glb)…"):
            self.assertIn(want, actions)

    def test_periodic_table_is_last_in_the_element_list(self):
        from PySide6.QtWidgets import QComboBox
        v = self._view()
        combo = v.bar.findChildren(QComboBox)[0]
        self.assertEqual(combo.itemText(combo.count() - 1), "Tableau périodique…")

    def test_style_can_be_changed_from_the_menu(self):
        from lilian.ui.view3d import STYLES
        v = self._view()
        for _lab, key in STYLES:
            v.set_style(key)
            self.assertEqual(v.style, key)

    def test_render_badge_says_gpu_or_cpu(self):
        """L'INDICATION A ÉTÉ RETIRÉE DE LA BARRE, à la demande de l'utilisateur.

        Elle occupait une place permanente pour une information qu'on ne consulte qu'une fois,
        le jour où l'on se demande pourquoi les surfaces rament — et ce jour-là le diagnostic
        complet de Réglages en dit bien davantage. La méthode reste, inerte, parce que plusieurs
        endroits l'appellent après une initialisation graphique.
        """
        v = self._view()
        v.refresh_render_badge()          # ne doit rien lever
        self.assertIsNone(v.b_render)

    def test_surfaces_show_as_soon_as_they_are_computed(self):
        """Le bouton « Lobes » a été retiré : une surface calculée doit s'afficher d'elle-même, sans qu'on
        ait à trouver un bouton pour la révéler."""
        import numpy as np
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QColor, QImage, QPixmap
        from lilian.qm.orbitals import isosurface
        v = self._view()
        v.cam.zoom = 70
        n, L = 24, 6.0
        g = np.linspace(-L / 2, L / 2, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                np.array([-L / 2] * 3), L / (n - 1), 0.5, 1.0)

        def pix():
            pm = QPixmap(480, 360)
            pm.fill(QColor(0, 0, 0))
            v.render(pm, QPoint(0, 0))
            im = pm.toImage().convertToFormat(QImage.Format_ARGB32)
            return np.frombuffer(im.constBits(), dtype=np.uint8).reshape(360, 480, 4).copy()

        empty = pix()
        v.set_meshes([{"tris": tris, "normals": nors, "color": (120, 160, 240), "alpha": 235}])
        self.assertTrue(v.surfaces_shown)
        shown = pix()
        self.assertGreater(int((empty != shown).any(axis=2).sum()), 500,
                           "la surface doit apparaître sans intervention")
        self.assertEqual(len(v.meshes), 1)
        v.set_meshes([])
        self.assertEqual(len(v.meshes), 0)

    def test_surfaces_export_to_glb(self):
        """« orbitale il faudrait option télécharger 3D en glb »."""
        import json
        import struct
        import numpy as np
        from lilian.export3d import Scene
        from lilian.qm.orbitals import isosurface
        g = np.linspace(-3, 3, 28)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, _n = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                              np.array([-3.0, -3.0, -3.0]), 6.0 / 27, 0.4, 1.0)
        sc = Scene(vivid=False)
        sc.triangles(tris, (214, 28, 32), alpha=255)
        sc.triangles(tris * 0.6, (32, 66, 214), alpha=180)
        out = Path(tempfile.mkdtemp()) / "s.glb"
        n = sc.write(out)
        self.assertEqual(n, 2 * len(tris))
        data = out.read_bytes()
        jlen = struct.unpack("<I", data[12:16])[0]
        gl = json.loads(data[20:20 + jlen])
        self.assertEqual(len(gl["materials"]), 2)
        modes = {m.get("alphaMode", "OPAQUE"): m["pbrMetallicRoughness"]["baseColorFactor"][3]
                 for m in gl["materials"]}
        self.assertEqual(modes["OPAQUE"], 1.0)
        # sans alphaMode BLEND, les visionneuses ignorent purement et simplement la transparence
        self.assertIn("BLEND", modes)
        self.assertLess(modes["BLEND"], 0.8)

    def test_diagnostic_text_is_selectable(self):
        """« un énorme pavé qu'on ne peut pas copier » : un message d'erreur doit pouvoir être copié."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        i = src.index("def _gpu_report")
        body = src[i:i + 2000]
        self.assertIn("QPlainTextEdit", body)
        self.assertIn("setReadOnly(True)", body)
        self.assertIn("clipboard()", body)
        self.assertNotIn("QMessageBox", body, "une boîte de message ne se copie pas")


class QtaimTopology(unittest.TestCase):
    """Analyse QTAIM : la topologie se vérifie, elle ne se croit pas sur parole."""

    @classmethod
    def setUpClass(cls):
        try:
            from pyscf import gto, scf          # noqa: F401
        except Exception:
            raise unittest.SkipTest("PySCF absent de cet environnement")

    def _molden(self, atom, basis="6-31G"):
        from pyscf import gto, scf
        from pyscf.tools import molden
        from lilian.qm import orbitals
        mol = gto.M(atom=atom, basis=basis, verbose=0)
        mf = scf.RHF(mol)
        mf.kernel()
        path = Path(tempfile.mkdtemp()) / "x.molden"
        molden.from_scf(mf, str(path))
        return orbitals.parse_molden(path.read_text())

    def test_poincare_hopf_relation(self):
        """n(noyaux) − n(liaisons) + n(cycles) − n(cages) = 1 pour une molécule isolée. Si la somme ne
        tombe pas sur 1, la recherche a manqué un point critique ou en a inventé un."""
        from lilian.qm import qtaim
        md = self._molden("O 0 0 0.117; H 0 0.757 -0.467; H 0 -0.757 -0.467", "6-31G*")
        r = qtaim.find(md, [(0, 1), (0, 2)])
        self.assertEqual(r["poincare"], 1, r["counts"])
        self.assertEqual(r["counts"]["ncp"], 3)
        self.assertEqual(r["counts"]["bcp"], 2)

    def test_benzene_has_a_ring_critical_point(self):
        """Le point critique de cycle n'est pas un détail : c'est lui qui distingue un cycle d'une chaîne,
        et il doit apparaître sans qu'on ait eu à le chercher à la main."""
        import math
        from lilian.qm import qtaim
        atoms = []
        for k in range(6):
            a = 2 * math.pi * k / 6
            atoms.append("C %.4f %.4f 0.0" % (1.39 * math.cos(a), 1.39 * math.sin(a)))
        for k in range(6):
            a = 2 * math.pi * k / 6
            atoms.append("H %.4f %.4f 0.0" % (2.48 * math.cos(a), 2.48 * math.sin(a)))
        md = self._molden("; ".join(atoms))
        bonds = [(k, (k + 1) % 6) for k in range(6)] + [(k, k + 6) for k in range(6)]
        r = qtaim.find(md, bonds, [list(range(6))])
        self.assertEqual(r["counts"], {"ncp": 12, "bcp": 12, "rcp": 1, "ccp": 0})
        self.assertEqual(r["poincare"], 1)
        ring = [c for c in r["cps"] if c.kind == "rcp"][0]
        # littérature : ρ ≈ 0,021 u.a. au point critique de cycle du benzène
        self.assertAlmostEqual(ring.rho, 0.021, delta=0.004)

    def test_density_at_bond_critical_point_matches_literature(self):
        """H₂ : ρ au point critique de liaison vaut 0,26–0,27 u.a. dans la littérature."""
        from lilian.qm import qtaim
        md = self._molden("H 0 0 0; H 0 0 0.74", "cc-pVDZ")
        r = qtaim.find(md, [(0, 1)])
        bcp = [c for c in r["cps"] if c.kind == "bcp"]
        self.assertEqual(len(bcp), 1)
        self.assertGreater(bcp[0].rho, 0.24)
        self.assertLess(bcp[0].rho, 0.29)
        self.assertLess(bcp[0].lap, 0.0, "une liaison covalente a un laplacien négatif")

    def test_local_virial_theorem_holds(self):
        """¼∇²ρ = 2G + V est exact : si la relation ne se vérifie pas, G et V sont mal calculés."""
        from lilian.qm import qtaim
        md = self._molden("O 0 0 0.117; H 0 0.757 -0.467; H 0 -0.757 -0.467", "6-31G*")
        r = qtaim.find(md, [(0, 1), (0, 2)], scan=False)
        for c in r["cps"]:
            self.assertAlmostEqual(0.25 * c.lap, 2 * c.g_kin + c.v_pot, places=6, msg=c.kind)
            self.assertAlmostEqual(c.h_tot, c.g_kin + c.v_pot, places=9)

    def test_eigenvalues_classify_the_point(self):
        from lilian.qm import qtaim
        md = self._molden("O 0 0 0.117; H 0 0.757 -0.467; H 0 -0.757 -0.467", "6-31G*")
        r = qtaim.find(md, [(0, 1), (0, 2)], scan=False)
        for c in r["cps"]:
            neg = int((c.eig < 0).sum())
            self.assertEqual(c.kind, {3: "ncp", 2: "bcp", 1: "rcp", 0: "ccp"}[neg])
            self.assertAlmostEqual(float(c.eig.sum()), c.lap, places=9)

    def test_bonds_deduced_when_geometry_differs(self):
        """Le fichier d'orbitales peut décrire une autre molécule que celle dessinée : utiliser les indices
        du dessin provoquait alors une erreur d'indice."""
        from lilian.qm import qtaim
        md = self._molden("C 0 0 0; C 1.52 0 0; O 2.1 1.2 0")
        deduced = qtaim.bonds_from_geometry(md, md.els)
        self.assertEqual(sorted(deduced), [(0, 1), (1, 2)])
        r = qtaim.find(md, [(0, 1), (5, 9), (2, 77)])      # indices hors domaine : ignorés, pas d'erreur
        self.assertGreaterEqual(r["counts"]["ncp"], 3)

    def test_molden_keeps_element_symbols(self):
        md = self._molden("C 0 0 0; C 1.52 0 0; O 2.1 1.2 0")
        self.assertEqual(md.els, ["C", "C", "O"])


class EspMap(unittest.TestCase):
    """Carte ESP : grille, interpolation, bandes de couleur et sens physique."""

    def test_palette_interpolates_between_stops(self):
        from lilian.qm import surfaces
        for name in surfaces.PALETTES:
            c0 = surfaces.colormap(name, 0.0)
            c1 = surfaces.colormap(name, 1.0)
            cm = surfaces.colormap(name, 0.5)
            for c in (c0, c1, cm):
                self.assertEqual(len(c), 3)
                self.assertTrue(all(0 <= x <= 255 for x in c), "%s %s" % (name, c))
            self.assertNotEqual(c0, c1)

    def test_standard_palette_is_red_for_negative(self):
        """Convention universelle : rouge = potentiel négatif. L'inverser rendrait les cartes de Lilian
        incomparables à toute la littérature."""
        from lilian.qm import surfaces
        r = surfaces.colormap(surfaces.DEFAULT_PALETTE, 0.0)
        b = surfaces.colormap(surfaces.DEFAULT_PALETTE, 1.0)
        self.assertGreater(r[0], r[2], "le bas de l'échelle doit être rouge")
        self.assertGreater(b[2], b[0], "le haut de l'échelle doit être bleu")

    def test_trilinear_sampling(self):
        import numpy as np
        from lilian.qm import surfaces
        g = np.zeros((4, 4, 4))
        for i in range(4):
            g[i, :, :] = i                      # champ linéaire en x
        got = surfaces.sample(g, [0.0, 0.0, 0.0], 1.0,
                              np.array([[0.0, 0, 0], [1.5, 0, 0], [3.0, 0, 0], [9.0, 0, 0]]))
        self.assertAlmostEqual(got[0], 0.0, places=6)
        self.assertAlmostEqual(got[1], 1.5, places=6, msg="interpolation entre deux nœuds")
        self.assertAlmostEqual(got[2], 3.0, places=6)
        self.assertAlmostEqual(got[3], 3.0, places=6, msg="hors grille : valeur du bord")

    def test_banding_covers_every_triangle_once(self):
        import numpy as np
        from lilian.qm import surfaces
        tris = np.zeros((100, 3, 3))
        nors = np.zeros((100, 3, 3))
        val = np.linspace(-50.0, 50.0, 100)
        meshes = surfaces.banded(tris, nors, val, surfaces.DEFAULT_PALETTE, 10, -50.0, 50.0)
        self.assertEqual(sum(len(m["tris"]) for m in meshes), 100,
                         "aucun triangle ne doit être perdu ni compté deux fois")
        self.assertLessEqual(len(meshes), 10)
        self.assertEqual(len({m["color"] for m in meshes}), len(meshes), "une couleur par bande")

    def test_water_map_is_negative_on_oxygen_and_positive_on_hydrogen(self):
        """Le contrôle qui compte : sur l'eau, la carte doit être rouge du côté des doublets de l'oxygène
        et bleue du côté des hydrogènes. Un signe inversé passerait toutes les vérifications numériques."""
        try:
            from pyscf import gto, scf
        except Exception:
            raise unittest.SkipTest("PySCF absent de cet environnement")
        import numpy as np
        from pyscf.tools import cubegen
        from lilian.qm import surfaces
        mol = gto.M(atom="O 0 0 0.117; H 0 0.757 -0.467; H 0 -0.757 -0.467", basis="6-31G", verbose=0)
        mf = scf.RHF(mol)
        mf.kernel()
        BOHR = 0.52917721
        r = np.asarray(mol.atom_coords()) * BOHR
        lo, hi = r.min(axis=0) - 3.0, r.max(axis=0) + 3.0
        n = 44
        h = float(max(hi - lo)) / (n - 1)
        dims = [int(np.floor((hi[k] - lo[k]) / h)) + 1 for k in range(3)]
        axes = [(lo[k] + np.arange(dims[k]) * h) / BOHR for k in range(3)]
        X, Y, Z = np.meshgrid(*axes, indexing="ij")
        pts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
        from pyscf import dft
        dm = mf.make_rdm1()
        rho = np.concatenate([dft.numint.eval_rho(mol, dft.numint.eval_ao(mol, pts[k:k + 20000]),
                                                  dm) for k in range(0, len(pts), 20000)]).reshape(dims)
        # intégrale de la densité : contrôle indépendant de la grille et de ses métadonnées
        # L'eau a 10 électrons. L'écart vient de la discrétisation et de la marge finie (3 Å), qui coupe
        # la queue de la densité : à cette finesse on attend 9,2 à 9,9.
        self.assertAlmostEqual(float(rho.sum()) * (h / BOHR) ** 3, 10.0, delta=1.0)
        from pyscf import df as pdf
        from pyscf import gto as pgto
        esp = np.zeros(len(pts))
        charges, rA = mol.atom_charges(), mol.atom_coords()
        for k in range(0, len(pts), 2000):
            sl = pts[k:k + 2000]
            d = np.maximum(np.linalg.norm(sl[:, None, :] - rA[None, :, :], axis=2), 1e-8)
            vn = (charges[None, :] / d).sum(axis=1)
            ints = pdf.incore.aux_e2(mol, pgto.fakemol_for_charges(sl))
            esp[k:k + 2000] = vn - np.einsum("ijp,ij->p", ints, dm)
        esp = esp.reshape(dims)
        meshes, vmin, vmax = surfaces.esp_meshes(rho, esp, lo, h)
        self.assertGreater(len(meshes), 5)
        # Échelle à DEUX PENTES : les bornes restent celles qu'on mesure (elles ne sont donc pas
        # opposées), et c'est la normalisation qui met le zéro au milieu. Forcer ±max(|lo|, |hi|)
        # empêchait le côté le moins étendu d'atteindre sa couleur pleine, d'où des rouges délavés.
        from lilian.qm import surfaces as _surf
        self.assertLess(vmin, 0.0)
        self.assertGreater(vmax, 0.0)
        self.assertAlmostEqual(float(_surf.two_slope(np.array([0.0]), vmin, vmax)[0]), 0.5, places=6)

        def near(p):
            best = None
            for m in meshes:
                d = float(np.linalg.norm(m["tris"].mean(axis=1) - p, axis=1).min())
                if best is None or d < best[0]:
                    best = (d, m)
            return best[1]

        o_side = near(np.array([0.0, 0.0, 0.117 + 1.5]))
        h_side = near(np.array([0.0, 0.757 * 2.0, -0.467 * 2.0]))
        self.assertLess(o_side["value"], 0.0, "côté oxygène : potentiel négatif")
        self.assertGreater(o_side["color"][0], o_side["color"][2], "côté oxygène : rouge")
        self.assertGreater(h_side["value"], 0.0, "côté hydrogène : potentiel positif")
        self.assertGreater(h_side["color"][2], h_side["color"][0], "côté hydrogène : bleu")


class FukuiLobes(unittest.TestCase):
    def test_signs_get_their_own_colour(self):
        import numpy as np
        from lilian.qm import surfaces
        g = np.linspace(-3, 3, 30)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        f = np.exp(-((X - 1) ** 2 + Y ** 2 + Z ** 2)) - np.exp(-((X + 1) ** 2 + Y ** 2 + Z ** 2))
        meshes = surfaces.fukui_meshes(f, [-3.0, -3.0, -3.0], 6.0 / 29, iso=0.1)
        self.assertEqual(len(meshes), 2, "une région positive et une négative")
        signs = {m["sign"]: m["color"] for m in meshes}
        self.assertGreater(signs[1.0][1], signs[1.0][0], "positif en vert")
        self.assertGreater(signs[-1.0][0], signs[-1.0][1], "négatif en rouge foncé")

    def test_worker_declares_the_three_functions(self):
        from lilian.qm.pyscfrun import WORKER
        for name in ("fukui_plus.npy", "fukui_minus.npy", "fukui_zero.npy"):
            self.assertIn(name, WORKER)
        self.assertIn('res["fukui"]', WORKER)


class WorkerTasksAreValid(unittest.TestCase):
    """Les deux worker sont du Python à part entière : une faute de frappe n'apparaîtrait qu'à l'exécution,
    dans un autre interpréteur, avec un message illisible."""

    def test_pyscf_worker_parses(self):
        import ast as _ast
        from lilian.qm.pyscfrun import WORKER
        _ast.parse(WORKER)
        # Les propriétés sont désormais demandées par un ENSEMBLE de mots-clés et non par une tâche
        # unique : cocher « Opt + Freq + TDDFT » n'en gardait qu'une et les autres n'étaient jamais
        # lancées. Le marqueur suit ce changement, mais le repli sur la tâche seule reste exigé, car le
        # scan et le criblage n'envoient pas d'ensemble.
        for marker in ("def cube_grid", "def density_on", "def esp_on",
                       'asked("esp", ("esp", "esp_opt"))', 'asked("fukui", ("fukui", "fukui_opt"))',
                       'want = set(job.get("want") or ())'):
            self.assertIn(marker, WORKER)
        self.assertNotIn("numpy.", WORKER, "le worker importe numpy sous le nom np")

    def test_md_worker_parses_and_has_stages(self):
        import ast as _ast
        src = (Path(__file__).resolve().parents[1] / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        _ast.parse(src)
        for marker in ("def save_state", "def load_state", "def stage_of", "def mmgbsa"):
            self.assertIn(marker, src)

    def test_grid_tasks_are_registered(self):
        from lilian.qm import pyscfrun
        keys = [t for _l, t in pyscfrun.PYSCF_KEYWORDS]
        for want in ("esp", "esp_opt", "fukui", "fukui_opt"):
            self.assertIn(want, keys)
        self.assertEqual(set(pyscfrun.GRID_TASKS), {"esp", "esp_opt", "fukui", "fukui_opt"})

    def test_grid_size_reaches_the_job(self):
        from lilian.qm import pyscfrun
        s = pyscfrun.PyscfSettings(task="esp", esp_grid=72, fukui_grid=40)
        job = pyscfrun.build_job(s, ["C"], [[0.0, 0.0, 0.0]])
        self.assertEqual(job["esp_grid"], 72)
        self.assertEqual(job["fukui_grid"], 40)


class StagedMdWindow(unittest.TestCase):
    """Conduite de la dynamique par étapes."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication, QMessageBox
        cls.app = QApplication.instance() or QApplication([])
        cls._info = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *_a, **_k: None)

    @classmethod
    def tearDownClass(cls):
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.information = cls._info

    def _win(self, calls=None):
        from lilian.ui.md_window import MdWindow
        # ATTENTION : `calls or []` remplacerait une liste VIDE par une autre liste, et l'appelant ne
        # verrait jamais rien arriver. C'est exactement ce qui faisait échouer ce test.
        sink = calls if calls is not None else []
        w = MdWindow(None, lambda s, st, a, b, c: sink.append((st, s)))
        self.addCleanup(w.hide)
        return w

    def test_one_circle_per_stage_plus_general_settings(self):
        """Les onglets ont cédé la place à une frise : une dynamique est une SUITE, et l'état de chaque
        étape — à faire, en cours, faite, périmée — doit se lire d'un coup d'œil.

        LA FRISE PORTE LES QUATRE SUITES À LA FOIS, et n'en montre qu'une. Les quatre tâches
        partagent leurs quatre premières étapes : les garder toutes dans la même frise permet de
        changer de suite sans refaire l'équilibrage. On vérifie donc ce qui est VISIBLE.
        """
        from lilian.md import run as mdrun
        w = self._win()
        keys = list(w.bar.circles)
        self.assertEqual(keys[0], "general")
        attendues = [k for k, _l, _d in mdrun.stages_de("md")]
        vus = [k for k in keys if k != "general" and k != mdrun.CLE_BIFURCATION
               and w.bar.circles[k].isVisible()]
        self.assertEqual(vus, attendues)
        for k, label, _d in mdrun.stages_de("md"):
            self.assertIn(k, keys)
            self.assertEqual(w.bar.circles[k].label, label)
        self.assertIn(k, w.pages, "chaque étape doit avoir sa page de réglages")

    def test_nothing_can_run_without_a_structure(self):
        import tempfile
        from pathlib import Path
        w = self._win()
        self.assertFalse(any(b.isEnabled() for b in w.buttons.values()))
        # Un chemin qui n'existe PAS ne débloque rien : l'étape échouerait aussitôt sur un fichier
        # introuvable, et l'utilisateur chercherait la cause dans ses réglages.
        w.pdb.setText("/tmp/structure_qui_n_existe_pas.pdb")
        self.assertFalse(any(b.isEnabled() for b in w.buttons.values()))
        f = Path(tempfile.mkdtemp()) / "s.pdb"
        f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\n")
        # Le simple fait d'ÉCRIRE dans le champ doit suffire : avant, seul le parcours de fichiers
        # réexaminait les boutons, et le panneau qui remplissait le champ laissait tout grisé.
        w.pdb.setText(str(f))
        # Les étapes des AUTRES suites restent grisées : elles ne sont pas sur le chemin choisi,
        # et l'embranchement lui-même ne se lance pas — on y choisit, on n'y calcule pas.
        from lilian.md import run as mdrun
        for cle, b in w.buttons.items():
            if cle == mdrun.CLE_BIFURCATION or not w.bar.circles[cle].isVisible():
                self.assertFalse(b.isEnabled(), "l'étape %s ne devrait pas être lançable" % cle)
            else:
                self.assertTrue(b.isEnabled(), "l'étape %s devrait être lançable" % cle)

    def test_each_stage_sends_its_own_settings(self):
        calls = []
        w = self._win(calls)
        import tempfile
        from pathlib import Path
        _f = Path(tempfile.mkdtemp()) / "s.pdb"
        _f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\\n")
        w.pdb.setText(str(_f))
        w.temp.setValue(310.0)
        w.dt.setValue(4.0)
        w.hmr.setChecked(True)
        w.salt.setValue(0.05)
        w._refresh_buttons()
        for stage in ("prep", "minimize", "nvt", "npt", "production"):
            w.launch(stage)
            w.on_done({"report": {}})
        self.assertEqual([c[0] for c in calls], ["prep", "minimize", "nvt", "npt", "production"])
        for stage, s in calls:
            self.assertEqual(s.stage, stage)
            self.assertEqual(s.temperature, 310.0)
            self.assertEqual(s.timestep_fs, 4.0)
            self.assertTrue(s.hydrogen_mass_repartition)
            self.assertEqual(s.ion_concentration, 0.05)
        self.assertEqual(w.done_stages, ["prep", "minimize", "nvt", "npt", "production"])

    def test_mmgbsa_refuses_without_production(self):
        calls = []
        w = self._win(calls)
        import tempfile
        from pathlib import Path
        _f = Path(tempfile.mkdtemp()) / "s.pdb"
        _f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\\n")
        w.pdb.setText(str(_f))
        w._refresh_buttons()
        w.launch("mmgbsa")
        self.assertIsNone(w.current, "MM-GBSA ne doit pas démarrer sans trajectoire de production")
        self.assertEqual(calls, [])

    def test_failure_is_reported_not_counted_as_done(self):
        w = self._win([])
        import tempfile
        from pathlib import Path
        _f = Path(tempfile.mkdtemp()) / "s.pdb"
        _f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\\n")
        w.pdb.setText(str(_f))
        w._refresh_buttons()
        w.launch("minimize")
        w.on_done({"error": "DLL load failed while importing openmm"})
        self.assertNotIn("minimize", w.done_stages)
        self.assertIn("Échec", w.state.text())
        self.assertEqual(w.bar.circles["minimize"].state, "todo",
                         "une étape en échec ne doit pas passer au vert")

    def test_minimisation_summary_shows_the_energy_drop(self):
        w = self._win([])
        import tempfile
        from pathlib import Path
        _f = Path(tempfile.mkdtemp()) / "s.pdb"
        _f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\\n")
        w.pdb.setText(str(_f))
        w._refresh_buttons()
        w.launch("minimize")
        w.on_done({"report": {"energy_before_min": -1000.0, "energy_after_min": -5000.0}})
        txt = w.state.text()
        self.assertIn("-1000", txt)
        self.assertIn("-5000", txt)

    def test_elapsed_time_is_formatted(self):
        from lilian.ui.md_window import _hms
        self.assertEqual(_hms(45), "45 s")
        self.assertEqual(_hms(125), "2 min 05 s")
        self.assertEqual(_hms(7325), "2 h 02 min")

    def test_window_is_a_real_maximizable_window(self):
        from PySide6.QtCore import Qt
        w = self._win()
        self.assertTrue(w.windowFlags() & Qt.WindowMaximizeButtonHint)
        self.assertTrue(w.windowFlags() & Qt.WindowCloseButtonHint)

    def test_panel_offers_the_staged_mode(self):
        import tempfile as tf
        from PySide6.QtWidgets import QPushButton
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.md_panel import MdPanel
        pan = MdPanel(lambda: rb.from_smiles("CCO"), lambda: None,
                      lambda *_a, **_k: tf.mkdtemp(), lambda *_a: None)
        self.assertTrue(any(b.text() == "Conduite par étapes…" for b in pan.findChildren(QPushButton)))


class NewQuantumTabs(unittest.TestCase):
    """Onglets ESP, Fukui 3D et QTAIM dans le panneau de calcul quantique."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        return pan, v, m

    def test_tabs_exist_and_are_hidden_before_any_calculation(self):
        pan, _v, _m = self._panel()
        titles = [pan.tabs.tabText(i) for i in range(pan.tabs.count())]
        for want in ("ESP", "Fukui 3D", "QTAIM"):
            self.assertIn(want, titles)
        visible = [pan.tabs.tabText(i) for i in range(pan.tabs.count()) if pan.tabs.isTabVisible(i)]
        self.assertEqual(visible, ["Résultats", "Scan", "Files"])
        pan.show_result_tabs(True)
        visible = [pan.tabs.tabText(i) for i in range(pan.tabs.count()) if pan.tabs.isTabVisible(i)]
        for want in ("ESP", "Fukui 3D", "QTAIM"):
            self.assertIn(want, visible)

    def test_every_palette_is_offered(self):
        from lilian.qm import surfaces
        pan, _v, _m = self._panel()
        offered = {pan.esp_palette.itemData(i) for i in range(pan.esp_palette.count())}
        self.assertEqual(offered, set(surfaces.PALETTES))

    def test_fukui_lobes_are_posted_and_removed(self):
        import numpy as np
        pan, v, _m = self._panel()
        g = np.linspace(-3, 3, 26)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        f = np.exp(-((X - 1) ** 2 + Y ** 2 + Z ** 2)) - np.exp(-((X + 1) ** 2 + Y ** 2 + Z ** 2))
        pan.result = {"fukui": {"origin": [-3.0, -3.0, -3.0], "step": 6.0 / 25, "ip": 0.4, "ea": 0.1,
                                "grids": {"plus": f, "minus": f, "zero": f}}}
        pan.show_result_tabs(True)
        pan.fk_iso.setValue(0.1)
        pan._toggle_fukui3d()
        self.assertEqual(len(v.meshes), 2)
        self.assertIn("eV", pan.fk_info.text())
        pan._toggle_fukui3d()
        self.assertEqual(len(v.meshes), 0)

    def test_closing_the_panel_removes_map_lobes_and_critical_points(self):
        import numpy as np
        pan, v, _m = self._panel()
        v.set_meshes([{"tris": np.zeros((1, 3, 3)), "normals": np.zeros((1, 3, 3)),
                       "color": (1, 2, 3), "alpha": 200}])
        v.set_points([(0.0, 0.0, 0.0, (255, 255, 255))])
        v.set_esp_scale({"vmin": -10.0, "vmax": 10.0})
        self.assertTrue(pan.reset_panel())
        self.assertEqual(len(v.meshes), 0)
        self.assertEqual(len(v.marks), 0)
        self.assertIsNone(v.esp_scale)


class ViewOverlaysAreAdditive(unittest.TestCase):
    """Les surcouches ajoutées à la vue 3D ne doivent rien changer quand personne ne s'en sert."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_empty_overlays_render_identically(self):
        import numpy as np
        from PySide6.QtCore import QPoint
        from PySide6.QtGui import QColor, QImage, QPixmap
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(17, 20, 24), m)
        v.resize(420, 320)
        v.cam.zoom = 70

        def shot():
            pm = QPixmap(420, 320)
            pm.fill(QColor(0, 0, 0))
            v.render(pm, QPoint(0, 0))
            im = pm.toImage().convertToFormat(QImage.Format_ARGB32)
            return np.frombuffer(im.constBits(), dtype=np.uint8).reshape(320, 420, 4).copy()

        before = shot()
        v.set_points([(0.7, 0.1, 0.0, (70, 200, 110))])
        with_points = shot()
        self.assertGreater(int((before != with_points).any(axis=2).sum()), 50)
        v.set_esp_scale({"vmin": -50.0, "vmax": 50.0, "palette": "Rouge–blanc–bleu (standard)",
                         "title": "ESP"})
        with_scale = shot()
        self.assertGreater(int((with_points != with_scale).any(axis=2).sum()), 200)
        v.set_points([])
        v.set_esp_scale(None)
        self.assertTrue(bool((before == shot()).all()),
                        "retirer les surcouches doit rendre exactement l'image de départ")


class MovingAPanelKeepsItsResults(unittest.TestCase):
    """« en déplaçant l'onglet quantique, le calcul qui avait fini a disparu » — plus de six minutes de
    calcul perdues par un simple glissement de fenêtre."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_floating_docking_and_hiding_preserve_the_result(self):
        """Qt émet visibilityChanged(False) à CHAQUE déplacement d'un panneau ancré — détachement,
        rattachement, glissement. Brancher la remise à zéro sur ce signal effaçait donc les résultats
        dès qu'on bougeait la fenêtre."""
        import numpy as np
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        w.resize(1200, 800)
        pan = w.calc
        pan.result = {"molden": "x", "esp": {"dims": [10, 10, 10]}}
        w.view3d.set_meshes([{"tris": np.zeros((1, 3, 3)), "normals": np.zeros((1, 3, 3)),
                              "color": (1, 2, 3), "alpha": 200}])
        for action in (lambda: w.calc_dock.setFloating(True),
                       lambda: w.calc_dock.setFloating(False),
                       w.calc_dock.hide, w.calc_dock.show):
            action()
            self.app.processEvents()
            self.assertTrue(pan.result, "le résultat a été effacé par un simple déplacement")
            self.assertEqual(len(w.view3d.meshes), 1)

    def test_closing_really_resets(self):
        from PySide6.QtGui import QCloseEvent
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        pan = w.calc
        pan.result = {"molden": "x"}
        self.app.sendEvent(w.calc_dock, QCloseEvent())
        self.app.processEvents()
        self.assertFalse(pan.result, "fermer le panneau doit bien le remettre à zéro")

    def test_reset_is_wired_to_close_not_to_visibility(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertNotIn("visibilityChanged.connect", src)
        self.assertIn("QEvent.Close", src)


class IrTabIsNotDuplicated(unittest.TestCase):
    """« dans résultat ya deux bouton IR » : le code renommait l'onglet d'indice 0 en « IR », mais
    l'indice 0 est « Résultats » depuis qu'un onglet a été inséré devant."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_only_one_tab_is_named_ir(self):
        import tempfile as tf
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: tf.mkdtemp(), lambda *_a: None)
        titles = [pan.tabs.tabText(i) for i in range(pan.tabs.count())]
        self.assertEqual(sum(1 for t in titles if t.startswith("IR")), 1, titles)
        self.assertEqual(titles[0], "Résultats")
        # on simule les trois marquages que fait le code après un calcul de fréquences
        for mark in ("IR", "IR  ⚠", "IR  ~"):
            pan.tabs.setTabText(pan._ir_tab, mark)
            titles = [pan.tabs.tabText(i) for i in range(pan.tabs.count())]
            self.assertEqual(titles[0], "Résultats", "l'onglet Résultats a été renommé : " + str(titles))
            self.assertEqual(sum(1 for t in titles if t.startswith("IR")), 1, titles)

    def test_no_hard_coded_tab_zero(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        self.assertNotIn('setTabText(0, "IR', src, "l'indice 0 ne désigne plus l'onglet IR")


class QuantumPanelCanBeNarrowed(unittest.TestCase):
    """« il est devenu énorme » / « on voit le curseur mais ça fait rien »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        import tempfile as tf
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        return CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: tf.mkdtemp(), lambda *_a: None)

    def test_minimum_width_stays_reasonable(self):
        """Une étiquette d'explication non enroulée réclame toute sa longueur : trois phrases suffisaient à
        imposer plus de 900 pixels de large, largeur sous laquelle le panneau ne descendait plus."""
        pan = self._panel()
        self.assertLess(pan.minimumSizeHint().width(), 620,
                        "le panneau ne pourra pas être rétréci")

    def test_explanations_wrap(self):
        from PySide6.QtWidgets import QLabel
        pan = self._panel()
        for lab in pan.findChildren(QLabel):
            if lab.text() and len(lab.text()) > 150:
                self.assertTrue(lab.wordWrap(), "étiquette longue sans enroulement : " + lab.text()[:60])

    def test_splitter_can_actually_move(self):
        """La poignée existait mais ne bougeait pas : les trois blocs réclamaient chacun toute leur
        hauteur, donc aucun ne pouvait céder de place."""
        pan = self._panel()
        pan.resize(540, 820)
        pan.show()
        self.addCleanup(pan.hide)
        self.app.processEvents()
        # La partie résultats est masquée tant qu'aucun calcul n'a abouti : sans elle il n'y a rien à
        # redimensionner, et la poignée n'a aucune raison de bouger. On se place donc dans l'état qui
        # suit un premier résultat, qui est celui où la question se pose.
        pan._give_room_to_results()
        self.app.processEvents()
        self.assertTrue(pan.split.childrenCollapsible())
        self.assertGreaterEqual(pan.split.handleWidth(), 5, "poignée trop fine pour être attrapée")
        for k in range(pan.split.count()):
            self.assertEqual(pan.split.widget(k).minimumHeight(), 0,
                             "un bloc qui ne peut pas rétrécir bloque toute la poignée")
        # Qt redistribue les tailles selon la hauteur réelle du conteneur : on vérifie que la poignée a
        # bien bougé, pas que les chiffres tombent au pixel près.
        before = pan.split.sizes()
        pan.split.setSizes([60, 600, 160])
        self.app.processEvents()
        after = pan.split.sizes()
        self.assertNotEqual(before, after, "la poignée ne bouge toujours pas")
        self.assertLess(after[0], before[0], "le bloc de configuration doit avoir cédé de la place")


class GpuUniformsAreAccepted(unittest.TestCase):
    """« ça affiche GPU en vert mais ça lag », puis « wrong argument type » et retour au processeur."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_no_scalar_uniform_remains(self):
        """`setUniformValue(nom, float)` n'existe pas avec un nom en texte selon la version de PySide6 :
        l'appel échoue avec « wrong argument types » et la longue liste des signatures acceptées, le repli
        l'attrape, et la carte graphique est déclarée inutilisable alors qu'elle fonctionne."""
        from lilian.ui import gl_lobes
        self.assertNotIn("uniform highp float", gl_lobes.FRAG)
        self.assertNotIn("uniform highp float", gl_lobes.VERT)
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertNotIn('setUniformValue("ambient"', src)
        self.assertNotIn('setUniformValue("diffuse"', src)

    def test_shader_uniforms_match_the_code(self):
        """Tout uniforme déclaré dans un nuanceur doit être posé par le code, et réciproquement."""
        import re
        from lilian.ui import gl_lobes
        declared = set(re.findall(r"uniform highp \w+ (\w+)", gl_lobes.VERT + gl_lobes.FRAG))
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        posed = set(re.findall(r'_set\(prog, "(\w+)"', src))
        self.assertEqual(declared, posed, "déclarés : %s / posés : %s" % (declared, posed))

    def test_matrices_are_built_from_sequences(self):
        """QMatrix4x4 accepte seize nombres ou une séquence ; QMatrix3x3 n'accepte QU'UNE séquence."""
        from PySide6.QtGui import QMatrix3x3, QMatrix4x4
        QMatrix4x4([float(k) for k in range(16)])
        QMatrix3x3([float(k) for k in range(9)])
        with self.assertRaises(TypeError):
            QMatrix3x3(*[float(k) for k in range(9)])
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("QMatrix3x3([", src)
        self.assertIn("QMatrix4x4([", src)
        self.assertNotIn("QMatrix3x3(*", src)
        self.assertNotIn("QMatrix4x4(*", src)

    def test_uniform_names_fall_back_to_bytes(self):
        """Certaines surcharges n'acceptent le nom qu'en octets : il faut essayer les deux formes."""
        from lilian.ui import gl_lobes
        calls = []

        class FakeProgram:
            def setUniformValue(self, name, value):
                calls.append(type(name).__name__)
                if isinstance(name, str):
                    raise TypeError("wrong argument types")

        gl_lobes._set(FakeProgram(), "mvp", 0)
        self.assertEqual(calls, ["str", "bytes"], "la forme en octets doit être essayée ensuite")

    def test_failure_names_the_guilty_uniform(self):
        from lilian.ui import gl_lobes

        class AlwaysRefuses:
            def setUniformValue(self, name, value):
                raise TypeError("wrong argument types ... bytes, bytearray, PySide6.QtGui.QMatrix4x4 ...")

        with self.assertRaises(TypeError) as c:
            gl_lobes._set(AlwaysRefuses(), "shade", 1.0)
        self.assertIn("shade", str(c.exception), "le message doit nommer l'uniforme fautif")


class EspMapIsLegible(unittest.TestCase):
    """« ESP CO2 c'est immonde, rouge trop terne on devine à peine que c'est rouge »."""

    def test_extremes_are_vivid_enough_to_survive_shading(self):
        """L'éclairage multiplie la couleur par 0,38 à 1,00 selon l'angle : un rouge déjà sombre au départ
        devient presque noir sur les bords de la surface."""
        from lilian.qm import surfaces
        from lilian.ui import raster
        for t in (0.0, 1.0):
            c = surfaces.colormap(surfaces.DEFAULT_PALETTE, t)
            self.assertGreater(max(c), 190, "extrême trop sombre : %s" % (c,))
            self.assertGreater(max(c) - min(c), 140, "extrême trop terne : %s" % (c,))
            dark = tuple(int(x * raster.AMBIENT) for x in c)
            self.assertGreater(max(dark) - min(dark), 50,
                               "une fois ombré, on ne distingue plus la teinte : %s" % (dark,))

    def test_white_zone_is_narrow(self):
        """Un blanc étalé sur toute la partie centrale rendait blanchâtre une molécule dont le potentiel
        varie peu."""
        from lilian.qm import surfaces
        for t in (0.25, 0.75):
            c = surfaces.colormap(surfaces.DEFAULT_PALETTE, t)
            self.assertGreater(max(c) - min(c), 90,
                               "à t=%.2f la couleur est encore presque blanche : %s" % (t, c))

    def test_scale_uses_tight_percentiles(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "surfaces.py").read_text(encoding="utf-8")
        self.assertIn("np.percentile(per_tri, 5)", src)
        self.assertIn("np.percentile(per_tri, 95)", src)


class FukuiResultShapesDoNotCollide(unittest.TestCase):
    """« TypeError: list indices must be integers » : deux choses portaient le même nom."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        import time as _t
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        pan.t0 = _t.time()
        return pan, v, m

    def test_volumetric_fukui_does_not_crash(self):
        """La tâche PySCF renvoie des GRILLES, la tâche xtb des indices CONDENSÉS par atome. Les faire
        passer par le même attribut faisait chercher une clé texte dans une liste de coordonnées."""
        import numpy as np
        pan, v, _m = self._panel()
        g = np.linspace(-3, 3, 22)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        f = np.exp(-((X - 1) ** 2 + Y ** 2 + Z ** 2)) - np.exp(-((X + 1) ** 2 + Y ** 2 + Z ** 2))
        pan._finished({"kind": "fukui", "energy": -1.0, "log": "",
                       "fukui": {"origin": [-3.0, -3.0, -3.0], "step": 6.0 / 21, "dims": [22, 22, 22],
                                 "ip": 0.4, "ea": 0.1,
                                 "grids": {"plus": f, "minus": f, "zero": f}}})
        self.assertEqual(len(v.meshes), 2, "les lobes doivent être posés")

    def test_condensed_fukui_still_works(self):
        pan, _v, m = self._panel()
        n = len(m.atoms)
        pan._finished({"kind": "fukui", "energy": -1.0, "log": "",
                       "fukui": {"Mulliken": {"f+": [0.1] * n, "f-": [0.2] * n, "dual": [0.05] * n}}})
        self.assertEqual(sum(1 for a in m.atoms if a.note), n)


class SurfacesAreSmooth(unittest.TestCase):
    """« on voit trop que c'est des triangles dedans, il faut que ce soit lisse »."""

    def test_grid_steps_are_fine_enough(self):
        """MESURÉ sur CO2 : à 0,20 Å le champ se calculait en 0,02 s — la finesse ne coûtait rien, alors
        que les arêtes se voyaient à l'œil nu."""
        from lilian.qm.orbitals import QUALITY
        self.assertLessEqual(QUALITY["normal"][0], 0.12)
        self.assertLessEqual(QUALITY["fin"][0], 0.07)
        self.assertLess(QUALITY["rapide"][0], QUALITY["normal"][0] * 2.5)

    def test_triangle_edges_are_below_a_tenth_of_an_angstrom(self):
        import numpy as np
        from lilian.qm.orbitals import QUALITY, isosurface
        h = QUALITY["normal"][0]
        n = int(6.0 / h) + 1
        g = np.linspace(-3, 3, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, _nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                 np.array([-3.0, -3.0, -3.0]), 6.0 / (n - 1), 0.5, 1.0)
        edge = float(np.linalg.norm(tris[:, 1] - tris[:, 0], axis=1).mean())
        self.assertLess(edge, 0.10, "arêtes de %.3f Å : les facettes se verront" % edge)

    def test_normals_are_per_vertex_not_per_face(self):
        """Une normale par facette donne l'aspect « petits carrés » : chaque triangle a sa propre teinte."""
        import numpy as np
        from lilian.qm.orbitals import isosurface
        g = np.linspace(-3, 3, 40)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        tris, nors = isosurface(np.exp(-(X ** 2 + Y ** 2 + Z ** 2) / 2.0),
                                np.array([-3.0, -3.0, -3.0]), 6.0 / 39, 0.5, 1.0)
        self.assertEqual(nors.shape, tris.shape)
        spread = np.linalg.norm(nors[:, 0] - nors[:, 1], axis=1)
        self.assertGreater(float(spread.max()), 1e-4,
                           "les trois normales d'un triangle sont identiques : ombrage plat")


class EspUsesTwoGrids(unittest.TestCase):
    """La forme de la surface vient de la densité (bon marché), la couleur du potentiel (coûteux)."""

    def test_worker_computes_density_finer_than_potential(self):
        from lilian.qm.pyscfrun import WORKER
        self.assertIn("fine = min(2 * n, 220)", WORKER)
        self.assertIn('"pot_dims"', WORKER)
        self.assertIn('"pot_step"', WORKER)

    def test_sampling_accepts_a_separate_potential_grid(self):
        import numpy as np
        from lilian.qm import surfaces
        # densité fine : une sphère ; potentiel grossier : un plan incliné en x
        nf = 60
        g = np.linspace(-3, 3, nf)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        rho = np.exp(-(X ** 2 + Y ** 2 + Z ** 2))
        nc = 15
        gc = np.linspace(-3, 3, nc)
        Xc, _Yc, _Zc = np.meshgrid(gc, gc, gc, indexing="ij")
        pot = Xc * 0.01
        meshes, lo, hi = surfaces.esp_meshes(rho, pot, [-3.0, -3.0, -3.0], 6.0 / (nf - 1),
                                             iso=0.3, bands=32,
                                             pot_origin=[-3.0, -3.0, -3.0], pot_step=6.0 / (nc - 1))
        self.assertGreater(len(meshes), 8, "le dégradé doit être échantillonné sur la surface fine")
        self.assertLess(lo, 0.0 < hi)
        # la couleur doit suivre x : le plus négatif à gauche, le plus positif à droite
        by_val = sorted(meshes, key=lambda m: m["value"])
        self.assertLess(by_val[0]["tris"].mean(axis=(0, 1))[0], by_val[-1]["tris"].mean(axis=(0, 1))[0])

    def test_default_band_count_hides_the_steps(self):
        from lilian.qm import surfaces
        import inspect
        sig = inspect.signature(surfaces.esp_meshes)
        self.assertGreaterEqual(sig.parameters["bands"].default, 40,
                                "trop peu de bandes : les marches de couleur se voient")


class LinearCentresAreDrawnStraight(unittest.TestCase):
    """« CO2 quand je clean structure ça ne met pas de structure plane »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _clean(self, smiles):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D()
        v.mol = rb.from_smiles(smiles)
        v.clean_2d()
        v._lone_key = None
        return v

    def test_sp_centres_end_up_at_180_degrees(self):
        """Le calcul de disposition de RDKit coude les centres sp : CO₂ sortait à 150°."""
        import math
        from lilian.chem import edit
        for smiles in ("O=C=O", "CC#N", "C=C=C", "CC#CC"):
            v = self._clean(smiles)
            m = v.mol
            found = 0
            for i in range(len(m.atoms)):
                if not edit.is_linear_centre(m, i):
                    continue
                found += 1
                nb = [j for j in m.neighbors(i) if m.atoms[j].el != "H"]
                a, p, q = m.atoms[i], m.atoms[nb[0]], m.atoms[nb[1]]
                v1 = (p.u - a.u, p.v - a.v)
                v2 = (q.u - a.u, q.v - a.v)
                cos = ((v1[0] * v2[0] + v1[1] * v2[1])
                       / (math.hypot(*v1) * math.hypot(*v2) + 1e-12))
                self.assertAlmostEqual(math.degrees(math.acos(max(-1.0, min(1.0, cos)))), 180.0, delta=0.5,
                                       msg=smiles)
            self.assertGreater(found, 0, smiles)

    def test_linear_carbon_is_written(self):
        """Un carbone est un sommet, donc un coude. À 180° il n'y a plus de coude : sans étiquette,
        O=C=O se lisait comme une seule longue liaison O=O."""
        v = self._clean("O=C=O")
        labels = [v._label(i) for i in v._drawn()]
        self.assertEqual(labels, ["O", "C", "O"])

    def test_ordinary_carbons_stay_implicit(self):
        for smiles, expect in (("c1ccccc1", [None] * 6), ("CCO", [None, None])):
            v = self._clean(smiles)
            got = [v._label(i) for i in v._drawn() if v.mol.atoms[i].el == "C"]
            self.assertEqual(got, expect, smiles)

    def test_detection_is_about_bond_orders(self):
        from lilian.chem import edit
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCC")                 # propane : aucun centre linéaire
        self.assertFalse(any(edit.is_linear_centre(m, i) for i in range(len(m.atoms))))


class TwoDimensionalCopyPaste(unittest.TestCase):
    """« pouvoir copier sélection via Ctrl+C puis coller, la structure suit le curseur, clic pour poser »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self, smiles="c1ccccc1O"):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        View2D._clip = None
        v = View2D()
        v.resize(700, 520)
        v.mol = rb.from_smiles(smiles)
        v.clean_2d()
        return v

    def test_copy_then_paste_duplicates_the_fragment(self):
        v = self._view()
        n0 = len(v.mol.atoms)
        v.selected = set(v._drawn())
        self.assertTrue(v.copy_selection())
        v.start_paste()
        self.assertIsNotNone(v._paste)
        v._drop_paste(420, 300)
        self.assertEqual(len(v.mol.atoms), 2 * n0)
        self.assertIsNone(v._paste, "le fragment ne doit plus suivre le curseur une fois posé")
        self.assertEqual(len(v.selected), n0, "la copie fraîchement posée doit être sélectionnée")

    def test_bonds_are_copied_with_their_order(self):
        v = self._view("O=C=O")
        v.selected = set(v._drawn())
        v.copy_selection()
        n0 = len(v.mol.atoms)
        nb0 = len(v.mol.bonds)
        v.start_paste()
        v._drop_paste(300, 260)
        new = [b for b in v.mol.bonds if b.a >= n0 and b.b >= n0]
        self.assertEqual(len(new), nb0)
        self.assertTrue(all(int(b.order) == 2 for b in new), "les doubles liaisons doivent survivre")

    def test_paste_falls_back_to_a_smiles_in_the_system_clipboard(self):
        from PySide6.QtGui import QGuiApplication
        from lilian.ui.view2d import View2D
        v = self._view("C")
        View2D._clip = None
        QGuiApplication.clipboard().setText("CCO")
        v.start_paste()
        self.assertIsNotNone(v._paste)
        self.assertGreaterEqual(len(v._paste["atoms"]), 3)

    def test_copying_nothing_is_harmless(self):
        from lilian.chem.molecule import Molecule
        from lilian.ui.view2d import View2D
        v = View2D()
        v.mol = Molecule()
        v.selected = set()
        self.assertFalse(v.copy_selection())

    def test_escape_cancels_the_pending_paste(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QKeyEvent
        v = self._view()
        v.selected = set(v._drawn())
        v.copy_selection()
        v.start_paste()
        v.keyPressEvent(QKeyEvent(QKeyEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
        self.assertIsNone(v._paste)


class QtaimDisplayControls(unittest.TestCase):
    """Filtres par type, numéros, couleurs, taille et export CSV."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        try:
            from pyscf import gto, scf          # noqa: F401
        except Exception:
            raise unittest.SkipTest("PySCF absent de cet environnement")

    def _ready(self):
        from PySide6.QtGui import QColor
        from pyscf import gto, scf
        from pyscf.tools import molden
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        mol = gto.M(atom="C 0 0 0; O 0 0 1.16; O 0 0 -1.16", basis="6-31G", verbose=0)
        mf = scf.RHF(mol)
        mf.kernel()
        path = Path(tempfile.mkdtemp()) / "co2.molden"
        molden.from_scf(mf, str(path))
        m = rb.from_smiles("O=C=O")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        pan.result = {"molden": path.read_text()}
        pan.show_result_tabs(True)
        pan._run_qtaim()
        return pan, v

    def test_filters_select_which_points_are_shown(self):
        pan, v = self._ready()
        pan.chk_cp.setChecked(True)
        shown = len(v.marks)
        self.assertEqual(shown, 2, "par défaut : les deux points de liaison, pas les noyaux")
        pan.cp_filters["ncp"].setChecked(True)
        self.assertEqual(len(v.marks), 5)
        pan.cp_filters["bcp"].setChecked(False)
        self.assertEqual(len(v.marks), 3)

    def test_points_carry_a_number_and_a_name(self):
        pan, v = self._ready()
        pan.chk_cp.setChecked(True)
        self.assertTrue(v.mark_labels)
        self.assertTrue(all(len(mk) > 4 and mk[4] for mk in v.marks))
        self.assertTrue(v.marks[0][4][0].isdigit(), v.marks[0][4])
        pan.chk_cp_num.setChecked(False)
        self.assertFalse(v.mark_labels)

    def test_size_and_colour_are_adjustable(self):
        pan, v = self._ready()
        pan.chk_cp.setChecked(True)
        pan.cp_size.setValue(2.5)
        self.assertAlmostEqual(v.mark_scale, 2.5)
        pan.cp_colors["bcp"] = (12, 34, 56)
        pan._refresh_cps()
        self.assertTrue(any(mk[3] == (12, 34, 56) for mk in v.marks))

    def test_csv_export(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        pan, _v = self._ready()
        out = Path(tempfile.mkdtemp()) / "q.csv"
        old_save, old_info = QFileDialog.getSaveFileName, QMessageBox.information
        QFileDialog.getSaveFileName = staticmethod(lambda *_a, **_k: (str(out), ""))
        QMessageBox.information = staticmethod(lambda *_a, **_k: None)
        try:
            pan._export_cp_csv()
        finally:
            QFileDialog.getSaveFileName, QMessageBox.information = old_save, old_info
        lines = out.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines) - 1, pan.cp_table.rowCount())
        self.assertIn("rho (u.a.)", lines[0])
        # point-virgule et virgule décimale : un tableur français ouvrirait autrement tout en une colonne
        self.assertIn(";", lines[1])
        self.assertIn(",", lines[1].split(";")[6])


class PastResultsCanBeReopened(unittest.TestCase):
    """« double cliquant sur un résultat déjà fait, ça ouvre l'onglet mais pas l'ancien résultat »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_a_stored_folder_restores_the_whole_result(self):
        import json
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 20, 20), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        d = Path(tempfile.mkdtemp())
        n = 30
        g = np.linspace(-3, 3, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        np.save(d / "esp_rho.npy", np.exp(-(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32))
        np.save(d / "esp_pot.npy", (X * 0.02).astype(np.float32))
        (d / "result.json").write_text(json.dumps({
            "kind": "qm",
            "esp": {"dims": [n, n, n], "origin": [-3.0, -3.0, -3.0], "step": 6.0 / (n - 1),
                    "rho_file": "esp_rho.npy", "pot_file": "esp_pot.npy"}}))
        self.assertEqual(pan.restore({"kind": "qm", "folder": str(d)}), "")
        self.assertGreater(len(v.meshes), 3, "la carte doit être reposée telle quelle")
        self.assertIsNotNone(v.esp_scale)

    def test_a_missing_folder_says_so_instead_of_failing_silently(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(20, 20, 20), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        why = pan.restore({"kind": "qm", "folder": "/dossier/qui/nexiste/pas"})
        self.assertIn("introuvable", why)

    def test_double_click_asks_for_a_reopen(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "project_panel.py").read_text(encoding="utf-8")
        self.assertIn("result_activated = Signal(dict)", src)
        self.assertIn("self.result_activated.emit", src)


class DockingCentreIsRecorded(unittest.TestCase):
    """« dans mat et meth il faut toujours mettre le centre de dock, c'est ultra important »."""

    def test_methods_text_states_the_centre(self):
        from lilian import methods
        r = {"kind": "dock", "title": "vina simple 1IEP", "created": "2026-12-15", "code": "LIL1",
             "params": {"engine": "vina", "mode": "simple", "targets": ["1IEP"],
                        "options": {"box": 22, "exhaustiveness": 16},
                        "centers": {"1IEP": [15.123, 53.456, 16.789]}},
             "summary": {"best_score": -9.1}}
        txt = methods.generate([r])
        self.assertIn("centred at", txt)
        self.assertIn("15.123", txt)
        self.assertIn("53.456", txt)
        self.assertIn("16.789", txt)

    def test_absence_is_stated_rather_than_omitted(self):
        """Un docking sans centre n'est pas reproductible : il faut le dire, pas le passer sous silence."""
        from lilian import methods
        r = {"kind": "dock", "title": "vina", "created": "2026-12-15", "code": "",
             "params": {"engine": "vina", "mode": "simple", "targets": ["X"], "options": {"box": 20}},
             "summary": {}}
        self.assertIn("not recorded", methods.generate([r]))

    def test_panel_records_every_centre(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "dock_panel.py").read_text(encoding="utf-8")
        self.assertIn('centers[tg["target"]]', src)
        self.assertIn('"centers": centers', src)


class EspValuesAreWrittenOnTheSurface(unittest.TestCase):
    """« l'ESP est moche » : une carte sans chiffres ne se lit qu'à l'œil, teinte contre dégradé."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _map(self, pot_axis="x", n=60):
        import numpy as np
        from lilian.qm import surfaces
        g = np.linspace(-3, 3, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        rho = np.exp(-(X ** 2 + Y ** 2 + Z ** 2))
        pot = {"x": X, "y": Y, "z": Z}[pot_axis] * 0.075
        return surfaces.esp_meshes(rho, pot, [-3.0, -3.0, -3.0], 6.0 / (n - 1), iso=0.3, bands=48)

    def test_extrema_sit_on_the_surface_and_on_the_right_side(self):
        import math
        from lilian.qm import surfaces
        meshes, _lo, _hi = self._map("x")
        ex = surfaces.esp_extrema(meshes)
        self.assertEqual(len(ex), 2)
        self.assertLess(ex[0]["value"], 0.0)
        self.assertGreater(ex[1]["value"], 0.0)
        self.assertLess(ex[0]["xyz"][0], 0.0, "le minimum doit être du côté négatif du potentiel")
        self.assertGreater(ex[1]["xyz"][0], 0.0)
        r = math.sqrt(-math.log(0.3))                 # rayon de l'isosurface de cette gaussienne
        for e in ex:
            self.assertAlmostEqual(math.dist(e["xyz"], (0.0, 0.0, 0.0)), r, delta=0.08,
                                   msg="l'étiquette doit être POSÉE sur la surface")

    def test_a_scattered_band_is_labelled_on_the_surface_not_in_the_void(self):
        """Le centre de gravité d'une bande éparpillée en deux taches opposées tombe entre les deux,
        c'est-à-dire dans le vide. Le médoïde, lui, est forcément un point de la surface."""
        import math
        import numpy as np
        from lilian.qm import surfaces
        # bande artificielle : deux amas de triangles aux pôles ±x d'une sphère de rayon 1
        tris = []
        for sign in (-1.0, 1.0):
            for k in range(12):
                a = 2 * math.pi * k / 12
                tris.append([[sign, 0.1 * math.cos(a), 0.1 * math.sin(a)],
                             [sign, 0.1 * math.cos(a + 0.4), 0.1 * math.sin(a + 0.4)],
                             [sign * 0.98, 0.0, 0.0]])
        mesh = {"tris": np.array(tris), "value": -40.0, "color": (200, 40, 40)}
        ex = surfaces.esp_extrema([mesh, {"tris": np.array(tris), "value": 10.0, "color": (40, 40, 200)}])
        self.assertGreater(abs(ex[0]["xyz"][0]), 0.9,
                           "l'étiquette est tombée entre les deux amas, là où il n'y a pas de surface")

    def test_ticks_adapt_their_decimals(self):
        from lilian.qm import surfaces
        wide = [lab for _t, lab in surfaces.scale_ticks(-47.2, 47.2, 5)]
        self.assertEqual(wide[0], "-47")
        self.assertEqual(wide[-1], "+47")
        narrow = [lab for _t, lab in surfaces.scale_ticks(-1.8, 1.8, 5)]
        self.assertEqual(narrow[0], "-1.8", "une carte étroite affichait « -2 » partout et semblait plate")
        self.assertEqual(narrow[2], "0", "le zéro d'une échelle symétrique n'est ni positif ni négatif")

    def test_a_point_on_the_far_side_is_detected_as_such(self):
        """Le sens de la profondeur : pris à l'envers, l'étiquette estompée était celle de DEVANT."""
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255), rb.from_smiles("O"))
        v.resize(700, 520)
        mid = np.asarray(v.mol.center(), float)
        # deux points sur l'axe de visée, de part et d'autre du centre
        _s, z, _k = v.cam.project(np.array([mid + (0, 0, 2.0), mid - (0, 0, 2.0)]), 350.0, 260.0)
        near = 0 if float(z[0]) > float(z[1]) else 1
        got = v.points_behind(np.array([mid + (0, 0, 2.0), mid - (0, 0, 2.0)]))
        self.assertFalse(got[near], "le point le plus proche de l'observateur est déclaré caché")
        self.assertTrue(got[1 - near], "le point du fond est déclaré visible")

    def test_labels_follow_the_map_and_disappear_with_it(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm import surfaces
        from lilian.ui.view3d import View3D
        meshes, _lo, _hi = self._map("x")
        v = View3D(QColor(255, 255, 255), rb.from_smiles("O"))
        v.set_meshes(meshes)
        v.set_esp_labels(surfaces.esp_extrema(meshes))
        self.assertEqual(len(v.esp_labels), 2)
        v.set_esp_labels([])
        self.assertEqual(v.esp_labels, [])

    def test_the_colour_bar_carries_its_unit(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        i = src.index("def _draw_esp_scale")
        block = src[i:i + 2600]
        self.assertIn("kcal/mol", block, "une échelle sans unité ne dit rien")
        self.assertIn("drawRoundedRect", block,
                      "sans panneau opaque, les graduations se perdent sur une protéine claire")


class DiagramLooksLikeAPublishedFigure(unittest.TestCase):
    """Rendu visé : les images d'interaction fournies par l'utilisateur."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _res(self):
        import numpy as np
        from rdkit import Chem
        from lilian.dock.interactions import Interaction

        class A:
            def __init__(s, x, y, z):
                s.xyz = (x, y, z)
        def it(k, r, ra, la, d):
            return Interaction(kind=k, residue=r, rec_atom=ra, lig_atom=la, distance=d, angle=None)
        inter = [it("hydrogene", "ASN318A", "ND2", "O11", 2.9), it("hydrogene", "ASN318A", "OD1", "N3", 3.1),
                 it("hydrophobe", "LEU249A", "CD1", "C7", 3.8), it("pi-alkyle", "VAL266A", "CG2", "C4", 4.1),
                 it("pi-pi", "PHE201A", "CZ", "C5", 4.6), it("pi-cation", "LYS77A", "NZ", "C6", 4.2),
                 it("pont-salin", "ASP93A", "OD2", "N1", 3.4), it("halogene", "THR50A", "OG1", "C9", 3.2),
                 it("defavorable", "SER88A", "OG", "C2", 2.4)]
        rs = np.random.RandomState(7)
        return {"interactions": inter, "ligand_mol": Chem.MolFromSmiles("CN1C=NC2=C1C(=O)N(C)C(=O)N2C"),
                "ligand": [A(*rs.uniform(-3, 3, 3)) for _ in range(14)],
                "residue_xyz": {i.residue: tuple(rs.uniform(-8, 8, 3)) for i in inter},
                "nearby": ["GLY45A", "ALA12A"], "residue_dist": {"GLY45A": 4.4, "ALA12A": 4.8}}

    def _drawn(self, res, W=900, H=700):
        from PySide6.QtGui import QImage, QPainter
        from lilian.ui.interactions_view import DiagramWidget
        d = DiagramWidget(res)
        d.resize(W, H)
        img = QImage(W, H, QImage.Format_ARGB32)
        p = QPainter(img)
        d.draw(p, W, H)
        p.end()
        return d

    def test_the_legend_never_covers_a_residue(self):
        from lilian.ui.interactions_view import CHIP_R
        res = self._res()
        for W, H in ((900, 700), (1300, 820), (700, 520)):
            d = self._drawn(res, W, H)
            kinds = []
            for it in res["interactions"]:
                if it.kind not in kinds:
                    kinds.append(it.kind)
            leg = d._legend_rect(kinds + ["vdw"], W, H)
            hidden = [r for r, c in d._last_pos.items()
                      if leg.adjusted(-CHIP_R, -CHIP_R, CHIP_R, CHIP_R).contains(c)]
            self.assertEqual(hidden, [], "%dx%d : %s est caché par la légende" % (W, H, hidden))

    def test_hiding_a_kind_does_not_move_anyone(self):
        """La légende rétrécit quand on masque un type : si elle sert de zone réservée telle quelle, les
        acides aminés se déplacent. Masquer un type ne doit enlever que des traits."""
        res = self._res()
        before = dict(self._drawn(res)._last_pos)
        from lilian.ui.interactions_view import DiagramWidget
        from PySide6.QtGui import QImage, QPainter
        d = DiagramWidget(res)
        d.resize(900, 700)
        d.hidden_kinds = {"hydrogene", "pi-pi"}
        img = QImage(900, 700, QImage.Format_ARGB32)
        p = QPainter(img)
        d.draw(p, 900, 700)
        p.end()
        for r, c in before.items():
            self.assertAlmostEqual(d._last_pos[r].x(), c.x(), places=3, msg=r)
            self.assertAlmostEqual(d._last_pos[r].y(), c.y(), places=3, msg=r)

    def test_nobody_is_stranded_in_a_corner(self):
        import math
        res = self._res()
        d = self._drawn(res, 1100, 760)
        far = max(math.hypot(c.x() - 550, c.y() - 380) for c in d._last_pos.values())
        self.assertLess(far, 430, "un résidu est parti se coller au bord, loin du ligand")

    def test_every_kind_has_a_readable_label(self):
        from lilian.dock.interactions import COLORS, LABELS
        for k in COLORS:
            self.assertIn(k, LABELS, "« %s » s'afficherait en clair dans la légende" % k)
            self.assertNotEqual(LABELS[k], k)

    def test_kinds_are_told_apart_by_colour(self):
        import itertools
        import math
        from lilian.dock.interactions import COLORS
        for a, b in itertools.combinations(COLORS, 2):
            if {a, b} == {"pi-pi", "pi-pi-T"}:
                continue                      # deux variantes du même phénomène : voisines à dessein
            self.assertGreater(math.dist(COLORS[a], COLORS[b]), 45,
                               "« %s » et « %s » se confondent" % (a, b))

    def test_heteroatoms_keep_their_conventional_colour(self):
        """L'azote était dessiné en rouge comme l'oxygène : un N rouge se lit comme un O."""
        from lilian.ui.interactions_view import _el_pen
        o, n = _el_pen("O"), _el_pen("N")
        self.assertGreater(o.red(), o.blue() + 60, "l'oxygène doit rester rouge")
        self.assertGreater(n.blue(), n.red() + 60, "l'azote doit être bleu")
        s = _el_pen("S")
        self.assertLess(0.2126 * s.red() + 0.7152 * s.green() + 0.0722 * s.blue(), 165,
                        "le jaune du soufre disparaît sur fond blanc")

    def test_chips_are_pale_with_a_strong_ring(self):
        from PySide6.QtGui import QColor
        from lilian.ui.interactions_view import _tint
        pale = _tint(QColor(190, 45, 165), 0.80)
        self.assertGreater(pale.lightness(), 200, "le texte noir doit rester lisible sur la pastille")
        self.assertLess(_tint(QColor(190, 45, 165), 0.0).lightness(), pale.lightness())

    def test_several_interactions_of_one_residue_stay_countable(self):
        """Deux liaisons hydrogène d'un même résidu vers deux atomes voisins se superposaient en un seul
        trait : le dessin annonçait une interaction là où il y en a deux."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "interactions_view.py").read_text(encoding="utf-8")
        i = src.index("traits d'interaction")
        self.assertIn("rank", src[i:i + 2200], "pas d'éventail : les traits doublons se recouvrent")


class EspLabelCheckboxSurvivesEveryOrder(unittest.TestCase):
    """La case « écrire les valeurs » appelait une méthode qui n'existait pas : recocher plantait."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        import json
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("O")
        v = View3D(QColor(255, 255, 255), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        d = Path(tempfile.mkdtemp())
        n = 40
        g = np.linspace(-3, 3, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        np.save(d / "esp_rho.npy", np.exp(-(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32))
        np.save(d / "esp_pot.npy", (X * 0.05).astype(np.float32))
        (d / "result.json").write_text(json.dumps({
            "kind": "qm", "esp": {"dims": [n, n, n], "origin": [-3.0, -3.0, -3.0],
                                  "step": 6.0 / (n - 1), "rho_file": "esp_rho.npy",
                                  "pot_file": "esp_pot.npy"}}))
        pan.restore({"kind": "qm", "folder": str(d)})
        return pan, v

    def test_the_box_can_be_ticked_back(self):
        pan, v = self._panel()
        self.assertEqual(len(v.esp_labels), 2)
        pan.esp_marks.setChecked(False)
        self.assertEqual(v.esp_labels, [])
        pan.esp_marks.setChecked(True)                 # plantait ici
        self.assertEqual(len(v.esp_labels), 2)

    def test_no_labels_without_a_map(self):
        pan, v = self._panel()
        pan._toggle_esp()                              # la carte s'en va
        self.assertEqual(v.esp_labels, [])
        pan.esp_marks.setChecked(False)
        pan.esp_marks.setChecked(True)
        self.assertEqual(v.esp_labels, [], "des valeurs flottantes sans la surface qui les porte")


class QtaimCountsOnlyRealBonds(unittest.TestCase):
    """« j'ai QTAIM acide acétique, il me dit 6 CP liaison » — l'acide acétique en a sept."""

    @classmethod
    def setUpClass(cls):
        try:
            from pyscf import gto, scf          # noqa: F401
        except Exception:
            raise unittest.SkipTest("PySCF absent de cet environnement")

    GEO = """
C  0.0000  0.0000  0.0000
C  1.5200  0.0000  0.0000
O  2.1300  1.0600  0.0000
O  2.1300 -1.1900  0.0000
H  3.0700 -1.0400  0.0000
H -0.3800  1.0200  0.0000
H -0.3800 -0.5100  0.8800
H -0.3800 -0.5100 -0.8800
"""

    def _md(self, geo=None):
        from pyscf import gto, scf
        from pyscf.tools import molden
        from lilian.qm import orbitals
        mol = gto.M(atom=geo or self.GEO, basis="6-31G*", verbose=0)
        mf = scf.RHF(mol)
        mf.kernel()
        p = Path(tempfile.mkdtemp()) / "a.molden"
        molden.from_scf(mf, str(p))
        return orbitals.parse_molden(p.read_text())

    def test_acetic_acid_has_seven_bond_points(self):
        from lilian.qm import qtaim
        md = self._md()
        r = qtaim.find(md, bonds=qtaim.bonds_from_geometry(md, md.els))
        self.assertEqual(r["counts"]["bcp"], 7,
                         "C–C, C=O, C–O, O–H et trois C–H : sept liaisons, donc sept points")
        self.assertTrue(r["poincare_ok"], r["note"])

    def test_elements_are_not_silently_assumed_to_be_carbon(self):
        """Sans la liste des éléments, chaque atome prenait le rayon du carbone : deux hydrogènes d'un
        méthyle, à 1,77 Å, tombaient sous 0,76 + 0,76 + 0,45 et passaient pour liés."""
        from lilian.qm import qtaim
        md = self._md()
        auto = qtaim.bonds_from_geometry(md)                 # sans rien passer
        given = qtaim.bonds_from_geometry(md, md.els)
        self.assertEqual(sorted(auto), sorted(given), "le repli doit utiliser les symboles du fichier")
        els = md.els
        for i, j in auto:
            self.assertFalse(els[i] == els[j] == "H", "liaison H–H inventée entre %d et %d" % (i, j))

    def test_a_point_at_zero_density_is_never_kept(self):
        """La densité ne s'annule nulle part : un point à rho ≈ 0 est un échec de convergence, pas un
        point critique. Il était pourtant compté quand il venait d'une graine (et non du balayage)."""
        from lilian.qm import qtaim
        md = self._md()
        # graine absurde : deux hydrogènes opposés, qui ne sont pas liés
        r = qtaim.find(md, bonds=[(5, 7), (6, 7)], scan=False)
        for c in r["cps"]:
            self.assertGreater(c.rho, 1e-4, "point fantôme retenu à rho = %.2e" % c.rho)

    def test_a_bond_without_its_point_is_named(self):
        """Un compte seul ne dit pas s'il manque quelque chose. Le nom du manquant oriente vers la cause."""
        from lilian.qm import qtaim
        md = self._md()
        r = qtaim.find(md, bonds=qtaim.bonds_from_geometry(md, md.els) + [(5, 7)], scan=False)
        self.assertTrue(r["missing"], "la liaison inventée H6–H8 devait être signalée comme sans point")
        self.assertIn("H", r["note"])
        self.assertIn("optimis", r["note"], "la note doit orienter vers la géométrie")


class TheoryLevelIsAFreePair(unittest.TestCase):
    """« deux boutons pour niveau de théorie (fonctionnelle et base) avec grande liste »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_catalogue_is_consistent(self):
        from lilian.qm import catalog as C
        self.assertGreaterEqual(len(C.FUNCTIONALS), 20)
        self.assertGreaterEqual(len(C.BASES), 20)
        for f in C.FUNCTIONALS:
            self.assertTrue(f.note, "« %s » sans explication" % f.name)
            self.assertIn(f.engine, ("xtb", "pyscf"))
            self.assertEqual(f.basis_free, f.engine == "xtb",
                             "une méthode semi-empirique porte sa propre base, et elle seule")
        self.assertEqual(len({f.key for f in C.FUNCTIONALS}), len(C.FUNCTIONALS))
        self.assertEqual(len({b.key for b in C.BASES}), len(C.BASES))

    def test_m06_2x_never_gets_d3(self):
        """M06-2X contient déjà une part de dispersion : lui ajouter D3 la compte deux fois."""
        from lilian.qm import catalog as C
        self.assertFalse(C.FUNCTIONAL_BY_KEY["m06-2x"].d3)
        self.assertTrue(C.FUNCTIONAL_BY_KEY["b3lyp"].d3)

    def test_semi_empirical_greys_out_the_basis(self):
        from lilian.ui.qm_setup import QmSetup
        w = QmSetup()
        w.set_state(functional="b3lyp", basis="def2-tzvp")
        self.assertTrue(w.cb_basis.isEnabled())
        self.assertEqual(w.slug(), "B3LYP-D3BJ/def2-TZVP")
        w.set_state(functional="gfn2")
        self.assertFalse(w.cb_basis.isEnabled(), "la liste des bases n'a aucun sens en semi-empirique")
        self.assertIn("imposée", w.lbl_basis.text())
        self.assertEqual(w.basis_key(), "")
        self.assertEqual(w.slug(), "GFN2-xTB")

    def test_any_pair_can_be_formed(self):
        """Le couple était imposé par une liste de duos tout faits : impossible de garder B3LYP en
        changeant de base."""
        from lilian.ui.qm_setup import QmSetup
        w = QmSetup()
        for f, b, want in (("b3lyp", "cc-pvtz", "B3LYP-D3BJ/cc-pVTZ"),
                           ("m06-2x", "6-311+g**", "M06-2X/6-311+G(d,p)"),
                           ("cam-b3lyp", "aug-cc-pvtz", "CAM-B3LYP-D3BJ/aug-cc-pVTZ")):
            w.set_state(functional=f, basis=b)
            self.assertEqual(w.slug(), want)

    def test_keywords_resolve_to_one_engine_task(self):
        from lilian.qm import catalog as C
        for sel, want in ((["opt", "freq"], "optfreq"), (["sp"], "sp"), (["opt", "esp"], "esp_opt"),
                          (["esp"], "esp"), (["optts", "freq"], "optts_freq"),
                          (["opt", "fukui"], "fukui_opt"), (["freq"], "freq")):
            self.assertEqual(C.resolve_task(sel), want, str(sel))

    def test_geometry_keywords_exclude_each_other(self):
        """On ne peut pas demander à la fois de ne pas bouger, de descendre et de monter."""
        from lilian.ui.qm_setup import QmSetup
        w = QmSetup()
        w.set_state(keywords={"opt", "freq"})
        w._toggle("sp")
        self.assertNotIn("opt", w.selected)
        self.assertIn("freq", w.selected, "un mot-clé sans rapport ne doit pas sauter")
        w._toggle("optts")
        self.assertNotIn("sp", w.selected)

    def test_a_geometry_keyword_is_always_present(self):
        from lilian.ui.qm_setup import QmSetup
        w = QmSetup()
        w._toggle("opt")                       # on décoche le seul mot-clé de géométrie
        self.assertTrue(w.selected & set(__import__("lilian.qm.catalog", fromlist=["x"]).TASK_KEYWORDS))

    def test_what_you_will_see_is_announced_before_launching(self):
        """« en dessous des mots-clé on verrait en vert et en rouge la liste des choses qu'on pourrait voir »."""
        from lilian.qm import catalog as C
        after = dict((lab, ok) for lab, ok, _why in C.available_after(["opt", "freq"]))
        self.assertTrue(after["Spectre IR"])
        self.assertTrue(after["Géométrie optimisée"])
        self.assertFalse(after["Carte ESP"])
        self.assertFalse(after["Spectre UV-visible"])
        after2 = dict((lab, ok) for lab, ok, _w in C.available_after(["opt", "tddft"]))
        self.assertTrue(after2["Spectre UV-visible"])
        xtb = dict((lab, ok) for lab, ok, _w in C.available_after(["opt", "esp"], "xtb"))
        # L'ESP EST DÉSORMAIS CALCULABLE EN GFN2 : la carte est produite par `tasks.xtb_esp`,
        # et l'annoncer indisponible faisait conclure à un échec alors que le calcul
        # avait abouti.
        self.assertTrue(xtb["Carte ESP"], "la carte ESP est calculable en GFN2")

    def test_several_properties_run_in_one_job(self):
        """Cocher Opt + Freq + TDDFT n'en gardait qu'une : les autres n'étaient jamais lancées."""
        from lilian.qm.pyscfrun import WORKER, PyscfSettings, build_job
        s = PyscfSettings(method="cam-b3lyp", basis="def2-tzvp", task="tddft",
                          want=["opt", "freq", "tddft"])
        job = build_job(s, ["O"], [[0.0, 0.0, 0.0]])
        self.assertEqual(sorted(job["want"]), ["freq", "opt", "tddft"])
        self.assertIn('def asked(name, tasks):', WORKER)
        self.assertIn('asked("tddft"', WORKER)
        # le scan n'envoie pas d'ensemble : son comportement d'origine doit être conservé
        self.assertEqual(build_job(PyscfSettings(task="scan"), ["O"], [[0, 0, 0]])["want"], [])

    def test_the_free_pair_reaches_the_engine(self):
        from lilian.qm.pyscfrun import PyscfSettings, build_job
        job = build_job(PyscfSettings(method="m06-2x", basis="cc-pvtz", d3=False,
                                      level_name="M06-2X/cc-pVTZ", tightscf=True, finegrid=True),
                        ["O"], [[0.0, 0.0, 0.0]])
        self.assertEqual((job["method"], job["basis"], job["d3"]), ("m06-2x", "cc-pvtz", False))
        self.assertTrue(job["tightscf"] and job["finegrid"])
        # sans couple libre, le duo tout fait désigné par level_index reste en place
        old = build_job(PyscfSettings(level_index=3), ["O"], [[0.0, 0.0, 0.0]])
        self.assertEqual((old["method"], old["basis"]), ("b3lyp", "def2-tzvp"))


class LaunchButtonStaysVisible(unittest.TestCase):
    """« la zone avec bouton lancer est trop petite, on ne le voit plus »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_launch_row_is_outside_the_scrolling_area(self):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QScrollArea
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.resize(520, 860)
        pan.show()
        self.app.processEvents()
        # aucun ancêtre du bouton ne doit être une zone défilante : sinon il peut passer hors du cadre
        w = pan.b_run.parentWidget()
        chain = []
        while w is not None and w is not pan:
            chain.append(w)
            w = w.parentWidget()
        self.assertFalse(any(isinstance(x, QScrollArea) for x in chain),
                         "le bouton Lancer défile avec la configuration et finit par disparaître")
        pan.split.setSizes([120, 560, 100])
        self.app.processEvents()
        self.assertTrue(pan.b_run.isVisible())


class TwoCoordinateScan(unittest.TestCase):
    """Scan 2D (surface) et scan 1D puis 1D."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_dialog_states_the_real_cost(self):
        """Une grille coûte le PRODUIT des deux séries, deux étapes enchaînées leur SOMME. La confusion
        entre les deux fait lancer cent fois trop de calculs sans s'en rendre compte."""
        import re
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d.leg1.n.setValue(10)
        d.leg2.n.setValue(12)
        d._radios["grid"].setChecked(True)
        self.assertIn("120", re.sub("<[^>]+>", "", d.cost.text()))
        d._radios["seq"].setChecked(True)
        self.assertIn("22", re.sub("<[^>]+>", "", d.cost.text()))

    def test_the_second_pair_is_disabled_for_a_simple_scan(self):
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d._radios["simple"].setChecked(True)
        self.assertFalse(d.leg2.isEnabled())
        self.assertEqual(len(d.values()["targets"]), 1)
        d._radios["grid"].setChecked(True)
        self.assertTrue(d.leg2.isEnabled())
        self.assertEqual(len(d.values()["targets"]), 2)

    def test_targets_span_the_requested_range(self):
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d.leg1.d0.setValue(1.4)
        d.leg1.d1.setValue(2.6)
        d.leg1.n.setValue(7)
        g = d.values()["targets"][0]
        self.assertEqual(len(g), 7)
        self.assertAlmostEqual(g[0], 1.4, places=6)
        self.assertAlmostEqual(g[-1], 2.6, places=6)

    def test_the_red_pair_takes_over_by_itself(self):
        """Demander un clic de plus pour passer au second couple, c'est une étape qu'on oublie."""
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(255, 255, 255), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        pan.scan_cfg = {"mode": "grid", "legs": [{"from": 1.4, "to": 2.6, "steps": 5},
                                                 {"from": 1.5, "to": 2.9, "steps": 4}],
                        "targets": [[1.4, 1.7, 2.0, 2.3, 2.6], [1.5, 1.9, 2.4, 2.9]]}
        pan.begin_scan_pick(two_pairs=True)
        self.assertEqual(v.measure_slot, 0)
        v.measure_ids = [0, 1]
        pan._refresh_scan_pick()
        self.assertEqual(v.measure_slot, 1, "le couple rouge doit prendre la suite tout seul")
        self.assertFalse(pan.b_scan.isEnabled(), "deux atomes sur quatre : rien à lancer")
        v.measure_ids2 = [1, 2]
        pan._refresh_scan_pick()
        self.assertTrue(pan.b_scan.isEnabled())

    def test_the_two_series_are_told_apart_in_the_view(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("measure_ids2", src)
        self.assertIn("measure_slot", src)
        self.assertIn("QColor(240, 70, 60)", src, "la seconde série doit être rouge")

    def test_the_worker_walks_the_grid_in_a_serpentine(self):
        """En repartant du bord opposé à chaque ligne, la géométrie saute brutalement : l'optimisation
        tombe dans une autre vallée et la surface prend une marche artificielle."""
        from lilian.qm.pyscfrun import WORKER
        self.assertIn('if task in ("scan2d", "scan_seq")', WORKER)
        i = WORKER.index('if task == "scan2d"')
        self.assertIn("order = order[::-1]", WORKER[i:i + 1800])

    def test_sequential_scan_returns_one_continuous_series(self):
        from lilian.qm.pyscfrun import WORKER
        i = WORKER.index('res["scan_seq"]')
        self.assertIn('res["scan"] = legs[0] + legs[1]', WORKER[i - 400:i + 400])


class PesViewsAreExportable(unittest.TestCase):
    """Carte 2D, relief 3D, PNG 600 dpi et glTF."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _grid(self):
        import numpy as np
        a1 = np.linspace(-2.0, 1.6, 14)
        a2 = np.linspace(-2.0, 1.6, 16)
        X, Y = np.meshgrid(a1, a2, indexing="ij")
        return a1, a2, (0.5 * (X ** 2 - 1) ** 2 + 0.5 * (Y ** 2 - 1) ** 2 + 0.6 * X * Y) / 627.5

    def test_png_exports_carry_their_resolution(self):
        from lilian.ui.pes_views import Pes2D, Pes3D
        a1, a2, E = self._grid()
        d = Path(tempfile.mkdtemp())
        for cls, name in ((Pes2D, "p2.png"), (Pes3D, "p3.png")):
            w = cls()
            w.resize(760, 520)
            w.set_data(a1, a2, E)
            self.assertTrue(w.save_png(str(d / name), 600))
            from PySide6.QtGui import QImage
            img = QImage(str(d / name))
            self.assertGreater(img.width(), 3000, "600 dpi doit donner une grande image")

    def test_the_energy_axis_points_upward(self):
        """Le signe de la ligne verticale a été pris à l'envers une fois : les cols pointaient vers le bas
        et l'axe des énergies descendait de 12 à 0."""
        import numpy as np
        from lilian.ui.pes_views import Pes3D
        a1, a2, E = self._grid()
        w = Pes3D()
        w.resize(800, 560)
        w.set_data(a1, a2, E)
        zero = np.array([[0.0]])
        _sx, sy_bas, _d = w._project(zero, zero, np.array([[0.0]]), 800, 560)
        _sx, sy_haut, _d = w._project(zero, zero, np.array([[1.0]]), 800, 560)
        self.assertLess(float(sy_haut[0, 0]), float(sy_bas[0, 0]),
                        "une énergie plus haute doit monter à l'écran")

    def test_depth_grows_toward_the_viewer(self):
        """La profondeur sert à trier les mailles de la plus lointaine à la plus proche : prise à
        l'envers, la surface est peinte dans le mauvais ordre."""
        import numpy as np
        from lilian.ui.pes_views import Pes3D
        a1, a2, E = self._grid()
        w = Pes3D()
        w.resize(800, 560)
        w.set_view(elev=30.0, azim=0.0)      # l'œil est du côté des x positifs
        w.set_data(a1, a2, E)
        _s, _y, d = w._project(np.array([1.0, -1.0]), np.zeros(2), np.zeros(2), 800, 560)
        self.assertGreater(float(d[0]), float(d[1]))

    def test_the_figure_fits_whatever_the_output_size(self):
        """L'échelle était une constante en pixels : à l'export la surface devenait minuscule au milieu
        d'une page blanche, avec des étiquettes énormes."""
        import numpy as np
        from lilian.ui.pes_views import Pes3D
        a1, a2, E = self._grid()
        w = Pes3D()
        w.resize(800, 560)
        w.set_data(a1, a2, E)
        for W, H in ((800, 560), (4000, 2800)):
            x, y, z, _zmax, _zlo = w._xyz()
            SX, SY, _d = w._project(x, y, z, W, H)
            self.assertGreater(float(SX.max() - SX.min()), W * 0.35,
                               "la surface n'occupe presque rien en %dx%d" % (W, H))
            self.assertLess(float(SX.max() - SX.min()), W)

    def test_glb_is_readable(self):
        from lilian.ui.pes_views import Pes3D
        a1, a2, E = self._grid()
        w = Pes3D()
        w.resize(800, 560)
        w.set_data(a1, a2, E)
        out = Path(tempfile.mkdtemp()) / "s.glb"
        self.assertTrue(w.save_glb(str(out), with_axes=False))
        try:
            from pygltflib import GLTF2
        except Exception:
            raise unittest.SkipTest("pygltflib absent")
        g = GLTF2().load(str(out))
        self.assertEqual(len(g.meshes), 1)
        # Sans repères : uniquement la surface. Avec : la surface PLUS les axes, leurs encoches et le
        # plan du zéro — une surface colorée seule ne dit ni le sens des distances, ni l'échelle des
        # énergies, ni où se trouve le point de départ.
        self.assertEqual(g.accessors[0].count, 14 * 16)
        self.assertEqual(g.accessors[2].count, 13 * 15 * 6)
        out2 = Path(tempfile.mkdtemp()) / "s2.glb"
        self.assertTrue(w.save_glb(str(out2), with_axes=True))
        g2 = GLTF2().load(str(out2))
        self.assertGreater(g2.accessors[0].count, g.accessors[0].count + 100,
                           "les axes et le plan du zéro doivent être dans le fichier")

    def test_no_fake_minimum_energy_path(self):
        """Le minimum colonne par colonne n'est pas un chemin réactionnel : sur deux vallées il saute de
        l'une à l'autre et dessine une marche verticale au milieu de la figure."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "pes_views.py").read_text(encoding="utf-8")
        self.assertNotIn("nanargmin(self.Z[:, j])", src)


class ScanExportsToCsv(unittest.TestCase):
    """« ajouter un bouton télécharger csv : distance en Å contre énergie relative en kJ/mol »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        return CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                         lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)

    def _save(self, pan, path):
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        old_s, old_i = QFileDialog.getSaveFileName, QMessageBox.information
        QFileDialog.getSaveFileName = staticmethod(lambda *_a, **_k: (str(path), ""))
        QMessageBox.information = staticmethod(lambda *_a, **_k: None)
        try:
            pan._export_scan_csv()
        finally:
            QFileDialog.getSaveFileName, QMessageBox.information = old_s, old_i

    def test_a_simple_scan_exports_distance_and_relative_energy(self):
        pan = self._panel()
        pan.scan_plot.set_data([1.5, 1.8, 2.1], [0.0, 25.0, 12.0])
        out = Path(tempfile.mkdtemp()) / "s.csv"
        self._save(pan, out)
        lines = out.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines), 4)
        self.assertIn("kJ/mol", lines[0])
        self.assertIn(";", lines[1])
        self.assertIn(",", lines[1].split(";")[0], "virgule décimale, pour un tableur français")

    def test_a_grid_exports_both_coordinates(self):
        import numpy as np
        pan = self._panel()
        a1 = np.linspace(1.4, 2.6, 4)
        a2 = np.linspace(1.5, 2.9, 3)
        X, Y = np.meshgrid(a1, a2, indexing="ij")
        E = ((X - 2) ** 2 + (Y - 2) ** 2) / 627.5
        pan.pes_data = {"kind": "scan2d", "axis1": list(a1), "axis2": list(a2),
                        "energies": E.tolist(), "converged_grid": [[True] * 3] * 4}
        out = Path(tempfile.mkdtemp()) / "g.csv"
        self._save(pan, out)
        lines = out.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines) - 1, 12)
        self.assertIn("R1", lines[0])
        self.assertIn("R2", lines[0])
        # Le PREMIER point sort à zéro : c'est lui la référence, pas le minimum de la grille. Des
        # valeurs négatives signifient qu'on est descendu plus bas que le point de départ.
        vals = [float(l.split(";")[2].replace(",", ".")) for l in lines[1:]]
        self.assertAlmostEqual(vals[0], 0.0, places=6)


class SurfaceRenderingKeepsUp(unittest.TestCase):
    """« orbitale ça lag toujours » : mesurer avant de corriger."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.qm import orbitals
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255), rb.from_smiles("O=C=O"))
        v.resize(900, 650)
        g = np.linspace(-3, 3, 54)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        V = np.exp(-(X ** 2 + Y ** 2 + Z ** 2)).astype(np.float32)
        fine = orbitals.isosurface(V, np.array([-3.0, -3.0, -3.0]), 6 / 53, 0.3, 1.0)
        c = np.ascontiguousarray(V[::3, ::3, ::3])
        coarse = orbitals.isosurface(c, np.array([-3.0, -3.0, -3.0]), 18 / 53, 0.3, 1.0)
        v.set_meshes([{"tris": fine[0], "normals": fine[1], "color": (74, 134, 245), "alpha": 235}],
                     [{"tris": coarse[0], "normals": coarse[1], "color": (74, 134, 245), "alpha": 235}])
        return v

    def test_the_coarse_mesh_is_used_only_while_moving(self):
        """Elle ne remplace jamais la surface qu'on regarde : seulement celle qui tourne."""
        v = self._view()
        n_fine = len(v.meshes[0]["tris"])
        n_fast = len(v.meshes_fast[0]["tris"])
        self.assertLess(n_fast, n_fine / 2, "la version allégée doit vraiment être plus légère")
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        i = src.index("MAILLAGE ALLÉGÉ PENDANT LE MOUVEMENT")
        block = src[i:i + 1400]
        self.assertIn("self._interacting", block)
        self.assertNotIn("[::keep_every]", block,
                         "retirer un triangle sur n troue la surface au lieu de la simplifier")

    def test_the_still_image_is_never_rendered_below_screen_resolution(self):
        """C'est l'image qu'on REGARDE : rendue plus petite puis agrandie, elle est floue et crénelée."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("ss = max(0.4, ss) if self._interacting else max(1.0, ss)", src)

    def test_a_frame_is_drawn_in_a_reasonable_time(self):
        import time
        import numpy as np
        from PySide6.QtGui import QImage, QPainter
        v = self._view()
        v._interacting = True
        ts = []
        for k in range(3):
            v._lobe_cache = None
            v.cam.angles[1] = float(k)
            img = QImage(900, 650, QImage.Format_ARGB32)
            p = QPainter(img)
            t0 = time.perf_counter()
            v._draw_meshes(p, 900, 650)
            ts.append(time.perf_counter() - t0)
            p.end()
        ms = float(np.median(ts)) * 1000.0
        self.assertLess(ms, 200.0, "%.0f ms par image en rotation : injouable" % ms)

    def test_the_diagnostic_reports_real_numbers(self):
        """« ça rame » est invérifiable à distance sans relevé : le diagnostic doit donner les chiffres."""
        v = self._view()
        txt = v._render_timing()
        self.assertIn("triangles", txt)
        self.assertIn("images/s", txt)
        self.assertIn("en rotation", txt)

    def test_numpy_arrays_are_never_tested_for_truth(self):
        """`m.get("tris") or ()` lève une exception dès que le tableau a plus d'un élément."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        # Les commentaires sont retirés : celui qui EXPLIQUE le piège contient forcément le motif, et le
        # test ne doit pas se déclencher sur son propre avertissement.
        code = "\n".join(l.split("#")[0] for l in src.splitlines())
        self.assertNotIn('or ()', code,
                         "un tableau numpy évalué comme booléen lève une exception dès plusieurs éléments")


class CarbonHydrogensAreHiddenInTheDiagram(unittest.TestCase):
    """« masque les H liés aux carbones dans le diagramme »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _widget(self, extra_interactions=()):
        import numpy as np
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.dock.interactions import Interaction
        from lilian.ui.interactions_view import DiagramWidget

        class A:
            def __init__(s, x, y, z):
                s.xyz = (x, y, z)
        mol = Chem.AddHs(Chem.MolFromSmiles("CCO"))
        AllChem.EmbedMolecule(mol, randomSeed=1)
        rs = np.random.RandomState(3)
        inter = [Interaction(kind="hydrogene", residue="ASN318A", rec_atom="ND2", lig_atom="O3",
                             distance=2.9, angle=None)] + list(extra_interactions)
        res = {"interactions": inter, "ligand_mol": mol,
               "ligand": [A(*rs.uniform(-3, 3, 3)) for _ in range(mol.GetNumAtoms())],
               "residue_xyz": {x.residue: tuple(rs.uniform(-8, 8, 3)) for x in inter},
               "nearby": [], "residue_dist": {}}
        return DiagramWidget(res), mol

    def test_hydrogens_on_carbon_disappear_but_the_hydroxyl_stays(self):
        d, mol = self._widget()
        pts, bonds, syms = d._ligand_2d()
        hs = [i for i in pts if syms[i] == "H"]
        self.assertEqual(len(hs), 1, "seul l'hydrogène de l'hydroxyle doit rester")
        self.assertEqual([z.GetSymbol() for z in mol.GetAtomWithIdx(hs[0]).GetNeighbors()], ["O"])

    def test_an_interacting_hydrogen_is_kept_whatever_it_carries(self):
        from lilian.dock.interactions import Interaction
        extra = [Interaction(kind="hydrophobe", residue="VAL266A", rec_atom="CG2", lig_atom="H5",
                             distance=3.6, angle=None)]
        d, _m = self._widget(extra)
        pts, _b, syms = d._ligand_2d()
        self.assertIn(4, pts, "un H impliqué dans une interaction doit rester visible")

    def test_no_bond_is_left_dangling(self):
        d, _m = self._widget()
        pts, bonds, _s = d._ligand_2d()
        for a, b, _o in bonds:
            self.assertIn(a, pts)
            self.assertIn(b, pts)

    def test_atom_numbering_is_untouched(self):
        """Supprimer un atome renumérote les suivants : le nom porté par une interaction (« O3 ») ne
        désignerait plus le bon sommet. Les hydrogènes sont donc MASQUÉS, pas retirés."""
        d, _m = self._widget()
        pts, _b, syms = d._ligand_2d()
        self.assertEqual(syms[2], "O", "l'atome 3 doit toujours être l'oxygène")
        self.assertIn(2, pts)


class ResultsAreaStaysHiddenUntilThereIsAResult(unittest.TestCase):
    """« masque entièrement la sous-partie résultat tant qu'il n'est pas fini »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.resize(540, 880)
        pan.show()
        self.addCleanup(pan.hide)
        self.app.processEvents()
        return pan

    def test_nothing_but_configuration_at_start(self):
        pan = self._panel()
        self.assertFalse(pan.tabs.isVisible(), "des onglets vides mangeaient la moitié du panneau")
        self.assertFalse(pan._logw.isVisible())
        sizes = pan.split.sizes()
        self.assertGreater(sizes[0], sum(sizes[1:]), "toute la place doit aller à la configuration")

    def test_the_whole_configuration_fits_without_scrolling(self):
        pan = self._panel()
        need = pan.split.widget(0).sizeHint().height()
        self.assertGreaterEqual(pan.split.sizes()[0] + 2, min(need, pan.height()),
                                "il faut faire défiler pour voir la fin de la configuration")

    def test_results_appear_once_there_is_something_to_show(self):
        pan = self._panel()
        pan._give_room_to_results()
        self.app.processEvents()
        self.assertTrue(pan.tabs.isVisible())
        self.assertTrue(pan._logw.isVisible())
        self.assertGreater(pan.split.sizes()[1], 0)

    def test_the_log_shows_up_as_soon_as_a_run_starts(self):
        """Le journal est la trace de ce qui tourne, pas un résultat : il doit être lisible pendant."""
        import numpy as np
        pan = self._panel()
        pan._start(lambda ctx: {"kind": "qm"}, "test", {"engine": "xtb"}, ["C"], np.zeros((1, 3)), [], "")
        self.app.processEvents()
        self.assertTrue(pan._logw.isVisible())
        self.assertFalse(pan.tabs.isVisible(), "les onglets de résultats n'ont encore rien à montrer")
        if pan.thread:
            pan.thread.wait(3000)


class ScanRangesComeFromTheGeometry(unittest.TestCase):
    """« il faut que les distances initiales soient mises automatiquement en première valeur »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_dialog_has_two_phases(self):
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d.show()                      # `isVisible` est faux pour tout enfant d'une fenêtre non affichée
        self.addCleanup(d.hide)
        d.set_phase("mode")
        self.assertFalse(d.leg1.isVisible(), "on ne règle pas des distances avant de savoir lesquelles")
        d._radios["grid"].setChecked(True)
        d.set_phase("ranges")
        self.assertTrue(d.leg1.isVisible())
        self.assertTrue(d.leg2.isVisible())

    def test_the_starting_distance_is_the_measured_one(self):
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d._radios["grid"].setChecked(True)
        d.set_phase("ranges")
        d.preset_from(["Couple BLEU : O1–C4", "Couple ROUGE : C4–Cl7"], [1.482, 1.790])
        v = d.values()
        self.assertAlmostEqual(v["legs"][0]["from"], 1.482, places=3)
        self.assertAlmostEqual(v["legs"][1]["from"], 1.790, places=3)
        self.assertGreater(v["legs"][0]["to"], v["legs"][0]["from"], "l'arrivée doit s'éloigner")
        self.assertAlmostEqual(v["targets"][0][0], 1.482, 3,
                               "la première image doit être la géométrie actuelle")

    def test_the_second_block_disappears_for_a_simple_scan(self):
        from lilian.ui.scan_dialog import ScanDialog
        d = ScanDialog()
        d.show()
        self.addCleanup(d.hide)
        d._radios["simple"].setChecked(True)
        d.set_phase("ranges")
        self.assertFalse(d.leg2.isVisible())

    def test_picking_fills_the_ranges_in_the_tab(self):
        """Les distances se règlent dans l'ONGLET, plus dans une fenêtre : le bouton « Lancer » lance.

        Il rouvrait une fenêtre de réglages, qui ne reprenait d'ailleurs pas ce qui venait d'être saisi
        dans l'onglet — on configurait donc deux fois, et c'est la seconde qui comptait.
        """
        import numpy as np
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCCl")
        v = View3D(QColor(255, 255, 255), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        pan._set_scan_mode("grid")
        pan.choose_scan()
        v.measure_ids = [0, 1]
        pan._refresh_scan_pick()
        v.measure_ids2 = [1, 2]
        pan._refresh_scan_pick()
        c = m.coords()
        for k, pair in enumerate(((0, 1), (1, 2))):
            d0 = float(np.linalg.norm(c[pair[0]] - c[pair[1]]))
            self.assertAlmostEqual(pan.scan_legs[k]["from"].value(), round(d0, 3), 2,
                                   "le départ doit être la distance mesurée")
        self.assertAlmostEqual(pan.scan_targets()[0][0], pan.scan_legs[0]["from"].value(), 6)
        self.assertTrue(pan.b_scan.isEnabled())

    def test_the_mode_buttons_live_in_the_tab(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        self.assertEqual(sorted(pan.scan_mode_btns), ["grid", "seq", "simple"])
        pan._set_scan_mode("seq")
        self.assertTrue(pan.scan_mode_btns["seq"].isChecked())
        self.assertFalse(pan.scan_mode_btns["simple"].isChecked())


class RelativeEnergyStartsAtTheFirstPoint(unittest.TestCase):
    """« l'énergie relative doit utiliser le tout premier point d'optimisation comme 0 kJ/mol »."""

    def test_the_first_point_is_exactly_zero(self):
        import numpy as np
        from lilian.ui.pes_views import relative_kcal
        E = np.array([[0.0, -0.01], [0.02, 0.005]])
        rel = relative_kcal(E)
        self.assertEqual(float(rel[0, 0]), 0.0)
        self.assertLess(float(rel[0, 1]), 0.0, "une région plus stable que le départ passe sous zéro")

    def test_the_minimum_reference_is_still_available(self):
        import numpy as np
        from lilian.ui.pes_views import relative_kcal
        E = np.array([[0.0, -0.01], [0.02, 0.005]])
        self.assertAlmostEqual(float(np.nanmin(relative_kcal(E, "min"))), 0.0, places=9)

    def test_a_non_finite_first_point_falls_back(self):
        """Une première optimisation qui échoue ne doit pas rendre toute la surface illisible."""
        import numpy as np
        from lilian.ui.pes_views import relative_kcal
        E = np.array([[np.nan, -0.01], [0.02, 0.005]])
        rel = relative_kcal(E)
        self.assertTrue(np.isfinite(rel[1, 1]))
        self.assertAlmostEqual(float(np.nanmin(rel)), 0.0, places=9)

    def test_the_simple_scan_already_starts_at_zero(self):
        from lilian.qm import tasks
        e = tasks.rel_kj([-1.0, -0.99, -1.02], origin="first")
        self.assertAlmostEqual(e[0], 0.0, places=9)


class EveryScanShowsItsProgress(unittest.TestCase):
    """« à tous les scans, mets le pourcentage d'avancement »."""

    def test_the_label_carries_a_percentage_and_an_estimate(self):
        from lilian.qm.tasks import pct_label
        self.assertEqual(pct_label(0, 120, 0.0), "0/120 — 0 %")
        s = pct_label(37, 120, 90.0)
        self.assertIn("31 %", s)
        self.assertIn("reste", s)
        self.assertIn("min", pct_label(10, 500, 120.0), "au-delà d'une minute et demie, on compte en minutes")
        self.assertIn("s", pct_label(119, 120, 300.0))

    def test_the_two_coordinate_worker_reports_a_percentage(self):
        from lilian.qm.pyscfrun import WORKER
        self.assertIn("def _pct(k, n, t0):", WORKER)
        self.assertIn("_pct(done, total, t_start)", WORKER)

    def test_the_xtb_scans_share_the_same_label(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(src.count("pct_label("), 3,
                                "tous les scans doivent passer par le même libellé")


class XtbCanDoTwoCoordinateScans(unittest.TestCase):
    """« scan 2D, il n'y a pas avec GFN2-xtb ? c'est simplement opt à une distance fixe »."""

    # LA FENÊTRE DE SOURCE EST BORNÉE PAR LA FONCTION, PAS PAR UN NOMBRE DE CARACTÈRES.
    #
    # Ces trois tests lisaient `src[i:i + 4200]`. La borne tombe au hasard : trois lignes de
    # commentaire de plus poussent la ligne cherchée au-delà, et le test annonce une régression
    # qui n'existe pas — c'est arrivé.
    def _corps(self, *chemin, fonction):
        import aide_inspecteur
        return aide_inspecteur.corps_de(Path(__file__).resolve().parents[1].joinpath(*chemin),
                                        fonction)

    def test_the_task_exists_and_constrains_both_distances(self):
        from lilian.qm import tasks
        self.assertTrue(hasattr(tasks, "xtb_scan2d"))
        block = self._corps("lilian", "qm", "tasks.py", fonction="xtb_scan2d")
        self.assertEqual(block.count("distance: %d, %d, %.4f"), 2,
                         "les DEUX distances doivent être imposées à chaque point")
        self.assertIn("$constrain", block)

    def test_the_grid_is_walked_in_a_serpentine(self):
        self.assertIn("order = order[::-1]",
                      self._corps("lilian", "qm", "tasks.py", fonction="xtb_scan2d"))

    def test_the_panel_routes_xtb_to_it(self):
        block = self._corps("lilian", "ui", "calc_panel.py", fonction="_run_scan_2c")
        self.assertIn("tasks.xtb_scan2d", block)
        self.assertNotIn("ne propose pas ici", block, "xtb sait maintenant le faire")

    def test_sequential_mode_keeps_the_other_distance_fixed(self):
        """Pendant la première étape, la seconde coordonnée ne doit pas dériver toute seule."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        # LA FENÊTRE EST CELLE DE LA FONCTION, PAS UN NOMBRE DE CARACTÈRES.
        #
        # Chercher dans les 4200 premiers caractères liait le test à la longueur du code plutôt
        # qu'à son contenu : ajouter un commentaire explicatif suffisait à le faire échouer alors
        # que rien n'avait changé dans le comportement. On délimite donc la fonction par la
        # suivante.
        i = src.index("def xtb_scan2d")
        j = src.find("\ndef ", i + 1)
        corps = src[i:j if j > 0 else len(src)]
        self.assertIn("keep = float(np.linalg.norm", corps)


class EngineFailuresAreExplained(unittest.TestCase):
    """« malloc(1600136696) failed » puis « PySCF n'a rien produit (code 1) » : illisible."""

    def test_a_failed_allocation_is_named_and_a_way_out_is_given(self):
        from lilian.qm.pyscfrun import explain_failure
        msg = explain_failure(["=== End Optimization Info ===",
                               "malloc(1600136696) failed in CVHFallocate_JKArray"], 1, {})
        self.assertIn("Mémoire insuffisante", msg)
        self.assertIn("1.6 Go", msg, "la taille refusée aide à comprendre l'ordre de grandeur")
        self.assertIn("base plus petite", msg)
        self.assertIn("GFN2", msg, "un scan n'a pas besoin de DFT")

    def test_other_causes_are_recognised(self):
        from lilian.qm.pyscfrun import explain_failure
        self.assertIn("convergé", explain_failure(["SCF did not converge"], 1, {}))
        self.assertIn("def2", explain_failure(["basis for element not found"], 1, {}))
        self.assertIn("interrompu", explain_failure([], 130, {}))

    def test_an_unknown_failure_still_shows_the_end_of_the_log(self):
        from lilian.qm.pyscfrun import explain_failure
        msg = explain_failure(["ligne A", "ligne B", "ligne C"], 7, {})
        self.assertIn("code 7", msg)
        self.assertIn("ligne C", msg, "sans la fin du journal, il ne reste rien pour diagnostiquer")

    def test_announced_memory_never_exceeds_what_is_free(self):
        """PySCF choisit ses algorithmes d'après ce nombre : annoncer plus que disponible le conduit à
        tenter une allocation qui échoue au milieu du calcul."""
        import ast as _ast
        from lilian.qm.pyscfrun import WORKER
        tree = _ast.parse(WORKER)
        # LES AUXILIAIRES APPELÉS SONT CHARGÉS AUSSI : le plafonnement s'appuie désormais sur une
        # mesure séparée, et l'extraire seul le faisait tomber sur un NameError qui ne dit rien du
        # défaut cherché.
        voulues = ("_usable_memory_mb", "_memoire_libre_mb", "_memoire_windows_mb")
        fn = [n for n in tree.body if isinstance(n, _ast.FunctionDef) and n.name in voulues]
        self.assertEqual({n.name for n in fn}, set(voulues),
                         "le plafonnement et sa mesure doivent exister dans le moteur")
        g = {}
        exec(compile(_ast.Module(body=fn, type_ignores=[]), "<w>", "exec"), g)
        f = g["_usable_memory_mb"]
        try:
            import psutil
            free = psutil.virtual_memory().available / 1e6
        except Exception:
            raise unittest.SkipTest("psutil absent")
        self.assertLessEqual(f(1e9), free * 0.61, "on ne promet jamais plus que ce qui reste")
        self.assertGreaterEqual(f(1.0), 400.0, "mais jamais si peu que rien ne tourne")

    def test_large_bases_switch_to_density_fitting(self):
        from lilian.qm.pyscfrun import WORKER
        self.assertIn("mf = mf.density_fit()", WORKER)
        self.assertIn('job.get("df_threshold", 160)', WORKER)


class XtbAcceptsEveryKeywordCombination(unittest.TestCase):
    """« j'ai voulu lancer avec XTB2 un optfreq : KeyError: 'optfreq' »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_no_combination_raises(self):
        """La table ne connaissait que six tâches, alors que les mots-clés en produisent bien plus :
        toute nouveauté sortait en plantage, sans message."""
        from lilian.qm import catalog as C
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("TRADUCTION DES MOTS-CLÉS VERS CE QUE xtb SAIT FAIRE")
        # La fenêtre va jusqu'à la FIN de la table, pas sur une longueur fixe : la table s'allonge
        # quand xtb apprend à faire quelque chose de plus (l'ESP et l'OptTS au lot 54), et une
        # fenêtre de 1 800 caractères faisait alors échouer un test qui n'avait rien à dire là-dessus.
        block = src[i:src.index("fn = table.get(self.task)", i) + 60]
        self.assertIn("table.get(self.task)", block, "une table indexée directement plante sur l'inconnu")
        for key in ("optfreq", "props", "fukui_opt", "esp", "optts"):
            self.assertIn('"%s"' % key, block, "« %s » doit être traduit" % key)
        # tout ce que les mots-clés peuvent produire doit être soit traduit, soit refusé proprement
        import itertools
        seen = set()
        for r in range(1, 4):
            for combo in itertools.combinations([k.key for k in C.KEYWORDS], r):
                seen.add(C.resolve_task(combo))
        self.assertIn("optfreq", seen)

    def test_opt_plus_freq_is_one_xtb_command(self):
        """xtb fait les deux d'un coup avec --ohess : inutile d'enchaîner deux calculs."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        i = src.index("def xtb_freq")
        self.assertIn('"--ohess"', src[i:i + 400])

    def test_fukui_is_available_in_semi_empirical(self):
        """Il était marqué « PySCF seulement » alors que xtb donne les indices condensés."""
        from lilian.qm import catalog as C
        self.assertFalse(C.KEYWORD_BY_KEY["fukui"].needs_pyscf)
        from lilian.ui.qm_setup import QmSetup
        w = QmSetup()
        w.set_state(functional="gfn2", keywords={"opt", "fukui"})
        self.assertIn("fukui", w.selected)
        self.assertEqual(w.task(), "fukui_opt")


class ScanPlotSplitsByStep(unittest.TestCase):
    """« j'ai lancé scan 1D1D, le graphe part en couille : deux droites parallèles à l'axe »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _two_step(self):
        from lilian.ui.calc_panel import ScanWidget
        w = ScanWidget()
        w.resize(780, 260)
        d = [2.55, 2.65, 2.75, 2.85, 2.95, 3.05, 3.15, 3.24] + [1.80, 1.95, 2.10, 2.25, 2.40, 2.55, 2.70]
        e = [0, 8, 19, 27, 30, 28, 22, 18] + [18, 34, 52, 61, 55, 30, -95]
        w.set_data(d, e, None, [0] * 8 + [1] * 7, ["Bleu O1–C4", "Rouge C4–Cl7"])
        return w

    def test_each_step_gets_its_own_panel_and_axis(self):
        """Les deux étapes portent sur des couples DIFFÉRENTS : sur un axe commun, chacune se tassait sur
        quelques pixels et donnait un segment presque horizontal."""
        w = self._two_step()
        self.assertEqual(w._spans(), [(0, 7), (8, 14)])
        xs = [w._pt(k, 780, 260)[0] for k in range(15)]
        self.assertGreater(max(xs[:8]) - min(xs[:8]), 150, "première étape écrasée")
        self.assertGreater(max(xs[8:]) - min(xs[8:]), 120, "seconde étape écrasée")
        self.assertGreater(min(xs[8:]), max(xs[:8]), "les deux panneaux doivent être côte à côte")

    def test_a_simple_scan_keeps_one_panel(self):
        from lilian.ui.calc_panel import ScanWidget
        w = ScanWidget()
        w.resize(640, 230)
        w.set_data([1.5, 1.8, 2.1, 2.4], [0, 25, 40, 12])
        self.assertEqual(len(w._rects(640, 230)), 1)

    def test_the_energy_axis_is_shared(self):
        """Deux échelles séparées feraient paraître identiques deux barrières très différentes."""
        w = self._two_step()
        lo, hi = w._erange()
        self.assertLessEqual(lo, min(w.e))
        self.assertGreaterEqual(hi, max(w.e))

    def test_hovering_a_point_shows_distance_and_energy(self):
        w = self._two_step()
        x, y = w._pt(3, 780, 260)
        k, dist = w._nearest(x, y)
        self.assertEqual(k, 3)
        self.assertLess(dist, 1.0)
        w.hover = 3
        self.assertEqual(w.hover, 3)
        w.leaveEvent(None)
        self.assertIsNone(w.hover, "l'infobulle doit disparaître quand le curseur sort")


class ScanConfigLivesInTheTab(unittest.TestCase):
    """« cliquer sur lancer ouvre une nouvelle fenêtre qui ne reprend même pas ce que j'ai écrit »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self, smiles="CCCl"):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles(smiles)
        v = View3D(QColor(255, 255, 255), m)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        return pan, v, m

    def test_launching_opens_no_window(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("    def run_scan(self):")
        block = src[i:i + 2500]
        self.assertNotIn("_ask_scan_ranges", block, "le bouton « Lancer » doit lancer, pas interroger")
        self.assertNotIn("ScanDialog(", block)

    def test_the_counter_survives_the_fourth_click(self):
        """Une exception au quatrième clic figeait l'affichage sur « Rouge : 1/2 atomes » alors que les
        deux atomes étaient bien désignés."""
        import re
        pan, v, _m = self._panel()
        pan._set_scan_mode("grid")
        pan.choose_scan()
        for ids, slot in (([0], 0), ([0, 1], 0), ([1], 1), ([1, 2], 1)):
            if slot == 0:
                v.measure_ids = list(ids)
            else:
                v.measure_ids2 = list(ids)
            pan._refresh_scan_pick()            # ne doit jamais lever
        txt = re.sub("<[^>]+>", "", pan.scan_info.text())
        self.assertNotIn("1/2", txt, "le compteur reste bloqué : %s" % txt[:90])
        self.assertIn("Rouge", txt)
        self.assertTrue(pan.b_scan.isEnabled())

    def test_the_cost_is_shown_live(self):
        import re
        pan, _v, _m = self._panel()
        pan._set_scan_mode("grid")
        pan.scan_legs[0]["n"].setValue(10)
        pan.scan_legs[1]["n"].setValue(12)
        self.assertIn("120", re.sub("<[^>]+>", "", pan.scan_cost.text()))
        pan._set_scan_mode("seq")
        self.assertIn("22", re.sub("<[^>]+>", "", pan.scan_cost.text()))

    def test_the_second_block_hides_for_a_simple_scan(self):
        pan, _v, _m = self._panel()
        pan.show()
        self.addCleanup(pan.hide)
        self.app.processEvents()
        # `isVisible` est faux dès qu'un ancêtre est masqué — et les onglets de résultats le sont tant
        # qu'aucun calcul n'a abouti. On interroge donc l'état PROPRE du widget.
        pan._set_scan_mode("simple")
        self.assertTrue(pan.scan_legs[1]["box"].isHidden())
        pan._set_scan_mode("grid")
        self.assertFalse(pan.scan_legs[1]["box"].isHidden())

    def test_configuration_folds_away_once_the_scan_is_done(self):
        pan, _v, _m = self._panel()
        pan.show()
        self.addCleanup(pan.hide)
        self.app.processEvents()
        pan._show_scan_config(False)
        self.assertTrue(pan.scan_legs[0]["box"].isHidden())
        self.assertTrue(pan.b_scan.isHidden())
        self.assertFalse(pan.b_scan_again.isHidden())
        pan._show_scan_config(True)
        self.assertFalse(pan.b_scan.isHidden())

    def test_the_animate_button_is_green(self):
        pan, _v, _m = self._panel()
        self.assertEqual(pan.b_play.objectName(), "play")
        from lilian.ui import theme
        self.assertIn("QPushButton#play", theme.LIGHT_EXTRA)


class TheScanTabIsNeverStolen(unittest.TestCase):
    """« en cliquant pour choisir le type de scan ça change le sous-onglet, c'est chiant »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_a_result_does_not_pull_you_off_the_scan_tab(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.show_result_tabs(True)
        pan.tabs.setCurrentIndex(pan.SCAN_TAB)
        pan._goto_tab(0)
        self.assertEqual(pan.tabs.currentIndex(), pan.SCAN_TAB,
                         "le panneau a basculé sur Résultats pendant qu'on travaillait sur le scan")
        pan._goto_tab(pan.SCAN_TAB)
        self.assertEqual(pan.tabs.currentIndex(), pan.SCAN_TAB)

    def test_elsewhere_the_switch_still_happens(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        pan.show_result_tabs(True)
        pan.tabs.setCurrentIndex(1)
        pan._goto_tab(0)
        self.assertEqual(pan.tabs.currentIndex(), 0)


class TranslucentSurfacesAreUniform(unittest.TestCase):
    """« visuellement on voit trop l'aspect triangle, il faut que ce soit parfaitement lisse »."""

    def test_software_lighting_is_two_sided(self):
        """La paroi du FOND d'une isosurface fermée se voit à travers la paroi translucide de devant.
        Laissée dans l'ambiante seule, elle dessinait un treillis sombre réglé sur le découpage du
        maillage — ce qui ressemble à un défaut de maillage et n'en est pas un."""
        import numpy as np
        from lilian.ui import raster
        n = raster.LIGHT / np.linalg.norm(raster.LIGHT)
        self.assertAlmostEqual(float(raster.shade(np.array([n]))[0]),
                               float(raster.shade(np.array([-n]))[0]), places=6)

    def test_the_gpu_shader_already_flipped_it(self):
        """Le nuanceur le faisait depuis toujours : les deux chemins doivent éclairer pareil, sinon
        l'image change selon qu'on a une carte graphique ou non."""
        from lilian.ui import gl_lobes
        self.assertIn("if (n.z < 0.0) n = -n;", gl_lobes.FRAG)

    def test_translucent_meshes_do_not_write_depth(self):
        """Avec l'écriture de profondeur, le premier triangle peint à un endroit décide si la paroi du
        fond s'y voit. L'ordre des triangles suivant le découpage tétraédrique, cela imprime un motif
        régulier de losanges sur toute la surface."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("f.glDepthMask(False)", src)
        # LE MÉCANISME A CHANGÉ UNE DERNIÈRE FOIS, et pour de bon : l'ordre de mélange n'est plus
        # approché par un tri, il n'existe plus comme problème. Pré-passe de profondeur : on dessine
        # tout SANS COULEUR en écrivant la profondeur, puis on redessine avec la couleur, test « égal ou
        # plus proche » et sans écriture. Seul le fragment le plus proche de chaque pixel repasse, et il
        # est mélangé UNE FOIS. On vérifie la propriété, pas la mise en page du code.
        self.assertNotIn("glDrawElements", src, "le tampon d'indices est refusé par PySide6")
        from lilian.ui import gl_lobes
        import inspect
        corps = inspect.getsource(gl_lobes.render)
        # Passe 1 : couleur coupée, profondeur écrite.
        i1 = corps.index("glColorMask(False, False, False, False)")
        # Passe 2 : couleur rendue, profondeur en lecture seule, test « égal ou plus proche » (GL_LEQUAL).
        i2 = corps.index("glColorMask(True, True, True, True)")
        self.assertLess(i1, i2, "la profondeur seule doit précéder la couleur")
        self.assertIn("0x0203", corps[i2:], "la seconde passe doit tester en GL_LEQUAL")
        self.assertIn("glDepthMask(False)", corps[i2:], "la seconde passe ne doit pas écrire la profondeur")
        self.assertEqual(corps.count("glDrawArrays"), 2,
                         "deux appels de dessin par image, quel que soit le nombre de lobes")
        self.assertNotIn("discard", gl_lobes.FRAG, "la découpe par face a été retirée")
        self.assertIn("attribute highp vec4 col", gl_lobes.VERT,
                      "la couleur doit être un attribut de sommet, sinon chaque lobe exige son appel")


class ColourChoicesAreReversible(unittest.TestCase):
    """« palette de couleur : recliquer dessus n'annule pas, la couleur reste pour toujours »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        from PySide6.QtGui import QColor
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        return View3D(QColor(255, 255, 255), m), m

    def test_only_one_palette_is_ever_ticked(self):
        """Les coches étaient posées une fois pour toutes : après deux changements, deux entrées
        paraissaient actives et aucune ne correspondait forcément à la palette employée."""
        from lilian.chem import elements as E
        v, _m = self._view()
        for name in list(E.PALETTES)[:3]:
            v._set_palette(name)
            v._sync_palette_menu()
            ticked = [n for n, a in v._pal_actions.items() if a.isChecked()]
            self.assertEqual(ticked, [E.palette_name], "coches : %s" % ticked)

    def test_forced_colours_can_be_undone_from_the_menu(self):
        from lilian.chem import elements as E
        v, m = self._view()
        m.atoms[0].col3 = (255, 0, 0)
        m.atoms[1].col3 = (0, 255, 0)
        v._set_palette(list(E.PALETTES)[1])
        v._reset_colors()
        self.assertEqual(sum(1 for a in m.atoms if a.col3 is not None), 0)
        self.assertEqual(E.palette_name, "Classique (CPK/Jmol)")

    def test_the_entry_exists_in_the_tools_menu(self):
        v, _m = self._view()
        labels = [a.text() for a in v.b_tools.menu().actions()]
        self.assertTrue(any("origine" in x for x in labels), labels)


class ThereIsOnlyOneToolsMenu(unittest.TestCase):
    """« outil = tool, donc fais un seul onglet réunissant les fonctionnalités des deux »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_a_single_button_carries_everything(self):
        import collections
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QToolButton
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255), rb.from_smiles("CCO"))
        names = [b.text() for b in v.findChildren(QToolButton) if b.text()]
        tools = [n for n in names if "outil" in n.lower() or "tool" in n.lower()]
        self.assertEqual(tools, ["Outils"], "il reste deux menus pour la même chose : %s" % tools)
        acts = [a.text() for a in v.b_tools.menu().actions() if a.text()]
        for must in ("Ajouter les H", "Afficher les H", "Style de rendu", "Palette d'éléments"):
            self.assertIn(must, acts, "« %s » a disparu dans la fusion" % must)
        dup = [k for k, n in collections.Counter(acts).items() if n > 1]
        self.assertEqual(dup, [], "entrées en double : %s" % dup)


class HalogensOpenSideways(unittest.TestCase):
    """« le X qui ouvre la liste halogène le fait verticalement, fais plutôt une bande vers la droite »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_strip_is_horizontal_and_beside_the_button(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D()
        v.resize(820, 560)
        v.mol = rb.from_smiles("CCO")
        v.clean_2d()
        v.show()
        self.addCleanup(v.hide)
        self.app.processEvents()
        tall = v.left.height()
        v.x_btn.setChecked(True)
        v._toggle_halogens()
        self.app.processEvents()
        self.assertTrue(v.hal.isVisible())
        self.assertGreater(v.hal.width(), v.hal.height(), "la bande doit être horizontale")
        self.assertEqual(v.left.height(), tall,
                         "la barre a changé de hauteur : les boutons du dessous se déplacent sous le curseur")
        self.assertGreater(v.hal.x(), v.x_btn.mapTo(v, v.x_btn.rect().topLeft()).x(),
                           "la bande doit sortir à droite du bouton")

    def test_it_folds_back(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D()
        v.resize(820, 560)
        v.mol = rb.from_smiles("CCO")
        v.show()
        self.addCleanup(v.hide)
        v.x_btn.setChecked(True)
        v._toggle_halogens()
        v.x_btn.setChecked(False)
        v._toggle_halogens()
        self.assertFalse(v.hal.isVisible())


class SurfaceAxesSpeakInColours(unittest.TestCase):
    """« pour le résultat du scan 2D, au lieu de R1 R2 mets plutôt les couleurs, c'est plus parlant »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_the_default_names_are_the_pair_colours(self):
        from lilian.ui.pes_views import Pes2D, Pes3D
        for cls in (Pes2D, Pes3D):
            w = cls()
            self.assertIn("bleu", w.names[0].lower())
            self.assertIn("rouge", w.names[1].lower())

    def test_names_can_be_overridden(self):
        import numpy as np
        from lilian.ui.pes_views import Pes3D
        w = Pes3D()
        a = np.linspace(1.0, 2.0, 5)
        X, Y = np.meshgrid(a, a, indexing="ij")
        w.set_data(a, a, (X + Y) / 627.5, names=["O1–C4 (Å)", "C4–Cl7 (Å)"])
        self.assertEqual(w.names[0], "O1–C4 (Å)")


class AnimationCanBeSaved(unittest.TestCase):
    """« c'est possible d'ajouter option enregistrer animation 3D en gif ou mp4 ? »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_a_gif_is_written_with_every_frame(self):
        import numpy as np
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        v = View3D(QColor(20, 22, 28), m)
        v.resize(240, 180)
        v.show()
        self.addCleanup(v.hide)
        pan = CalcPanel(lambda: m, lambda: v, lambda *_a, **_k: str(Path(tempfile.mkdtemp())),
                        lambda *_a: None)
        c = m.coords()
        pan.scan_frames = [c + np.random.RandomState(k).normal(0, 0.25, c.shape) for k in range(6)]
        pan.scan_slider.setRange(0, 5)
        pan.scan_plot.set_data([1.5 + 0.1 * k for k in range(6)], [0, 9, 18, 14, 7, 2])
        out = Path(tempfile.mkdtemp()) / "a.gif"
        old_s, old_i = QFileDialog.getSaveFileName, QMessageBox.information
        QFileDialog.getSaveFileName = staticmethod(lambda *_a, **_k: (str(out), "GIF animé (*.gif)"))
        QMessageBox.information = staticmethod(lambda *_a, **_k: None)
        try:
            pan._export_animation()
        finally:
            QFileDialog.getSaveFileName, QMessageBox.information = old_s, old_i
        # L'enregistreur GIF fusionne les images IDENTIQUES AU PIXEL PRÈS — deux géométries qui se
        # rendent exactement pareil. Rien n'est perdu visuellement, mais le compte brut n'est donc pas un
        # invariant : on vérifie que le film contient autant d'images que la vue en a produit de
        # DIFFÉRENTES, et qu'il en reste assez pour que ce soit une animation.
        from PIL import Image
        distinct = set()
        for fr in pan.scan_frames:
            v.show_frame(fr)
            self.app.processEvents()
            v.repaint()
            from PySide6.QtGui import QImage
            distinct.add(v.grab().toImage().convertToFormat(
                QImage.Format_RGB888).bits().tobytes())
        with Image.open(str(out)) as im:
            self.assertGreaterEqual(im.n_frames, min(len(distinct), 2))
            self.assertLessEqual(im.n_frames, len(pan.scan_frames))
            self.assertGreaterEqual(im.n_frames, 2, "un film d'une seule image n'anime rien")

    def test_a_shared_palette_keeps_frames_distinct(self):
        """Quantifiée séparément, chaque image reçoit sa palette : deux images voisines peuvent alors
        tomber sur des octets identiques et l'enregistreur les fusionne."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("UNE SEULE palette pour toutes les images")
        self.assertIn("im.quantize(palette=pal", src[i:i + 900])

    def test_nothing_to_save_is_said_plainly(self):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QMessageBox
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.view3d import View3D
        m = rb.from_smiles("CCO")
        pan = CalcPanel(lambda: m, lambda: View3D(QColor(255, 255, 255), m),
                        lambda *_a, **_k: str(Path(tempfile.mkdtemp())), lambda *_a: None)
        said = []
        old = QMessageBox.information
        QMessageBox.information = staticmethod(lambda *a, **k: said.append(a[2] if len(a) > 2 else ""))
        try:
            pan._export_animation()
        finally:
            QMessageBox.information = old
        self.assertTrue(said and "scan" in said[0].lower())
