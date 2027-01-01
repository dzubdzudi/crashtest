"""Non-régressions du lot : valence, molette, onglet Scan, copie de molécule, cache de récepteur."""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class Valence(unittest.TestCase):
    """« j'ai dessiné un nitrobenzène sans noter les charges » — avertir, ne rien interdire."""

    def _mol(self, el, n_bonds, charge=0, order=1):
        from lilian.chem.molecule import Molecule
        m = Molecule()
        i = m.add_atom(el, charge=charge)
        for _ in range(n_bonds):
            m.add_bond(i, m.add_atom("C"), order)
        return m

    def test_azote_neutre_a_quatre_liaisons(self):
        from lilian.chem import valence_check as V
        odds = V.check(self._mol("N", 4))
        self.assertEqual(len(odds), 1)
        self.assertIn("quatre liaisons", odds[0].phrase())

    def test_carbone_a_cinq_et_oxygene_a_trois(self):
        from lilian.chem import valence_check as V
        self.assertTrue(V.check(self._mol("C", 5)))
        self.assertTrue(V.check(self._mol("O", 3)))

    def test_rien_sur_les_cas_ordinaires(self):
        """Un avertissement qui s'allume sur une molécule banale cesse d'être lu."""
        from lilian.chem import rdkit_bridge as rb
        from lilian.chem import valence_check as V
        for smi in ("CCO", "c1ccccc1", "CS(=O)(=O)C", "OP(=O)(O)O", "C[N+](C)(C)C",
                    "[O-][N+](=O)c1ccccc1", "O=S(=O)(O)O", "CC(=O)Oc1ccccc1C(=O)O"):
            self.assertEqual(V.check(rb.from_smiles(smi)), [], "faux avertissement sur " + smi)

    def test_ammonium_charge_accepte(self):
        """N⁺ à quatre liaisons est normal : c'est la charge qui le dit."""
        from lilian.chem import valence_check as V
        self.assertEqual(V.check(self._mol("N", 4, charge=1)), [])

    def test_hydrogene_force_survit(self):
        """« rendre possible d'ajouter un H à l'azote pour lui faire une 5e liaison »."""
        from lilian.chem import edit
        from lilian.chem.molecule import Molecule
        m = Molecule()
        m.auto_h = True
        n = m.add_atom("N")
        for _ in range(3):
            m.add_bond(n, m.add_atom("C"), 1)
        edit.adjust_hydrogens(m)
        avant = m.valence_used(0)
        m.atoms[0].extra_h = 1
        for _ in range(3):                      # le complément automatique repasse plusieurs fois
            edit.adjust_hydrogens(m)
        self.assertEqual(m.valence_used(0), avant + 1, "le H demandé a été effacé par le complément")
        m.atoms[0].extra_h = 0
        edit.adjust_hydrogens(m)
        self.assertEqual(m.valence_used(0), avant)


class Molette(unittest.TestCase):
    """« à chaque fois que je descends, mon curseur est au mauvais endroit et tout change »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        from lilian.ui import wheel
        wheel.install(cls.app)

    def _molette(self, w):
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication
        QApplication.sendEvent(w, QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, -120),
                                              QPoint(0, -120), Qt.NoButton, Qt.NoModifier,
                                              Qt.NoScrollPhase, False))

    def test_aucun_reglage_ne_bouge(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QSlider, QSpinBox
        c = QComboBox()
        c.addItems(list("abc"))
        c.setCurrentIndex(1)
        s, d = QSpinBox(), QDoubleSpinBox()
        s.setValue(5)
        d.setValue(5.0)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(0, 10)
        sl.setValue(5)
        for w in (c, s, d, sl):
            self._molette(w)
        self.assertEqual((c.currentIndex(), s.value(), d.value(), sl.value()), (1, 5, 5.0, 5))

    def test_la_page_defile_quand_meme(self):
        """Bloquer la molette sans la rendre à la page créerait une zone morte."""
        from PySide6.QtWidgets import QScrollArea, QSpinBox, QVBoxLayout, QWidget
        sa = QScrollArea()
        inner = QWidget()
        lay = QVBoxLayout(inner)
        for _ in range(40):
            lay.addWidget(QSpinBox())
        sp = QSpinBox()
        sp.setValue(5)
        lay.addWidget(sp)
        sa.setWidget(inner)
        sa.setWidgetResizable(True)
        sa.resize(200, 150)
        sa.show()
        self.addCleanup(sa.hide)
        self.app.processEvents()
        avant = sa.verticalScrollBar().value()
        self._molette(sp)
        self.app.processEvents()
        self.assertNotEqual(sa.verticalScrollBar().value(), avant)
        self.assertEqual(sp.value(), 5)

    def test_echappatoire(self):
        from PySide6.QtWidgets import QSpinBox
        from lilian.ui import wheel
        w = wheel.allow_wheel(QSpinBox())
        w.setValue(5)
        self._molette(w)
        self.assertNotEqual(w.value(), 5)


class OngletScan(unittest.TestCase):
    """« en cliquant dessus ça ouvre l'onglet des charges au lieu du bon »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panel(self):
        from lilian.chem.molecule import Molecule
        from lilian.ui.calc_panel import CalcPanel
        return CalcPanel(lambda: Molecule(), lambda: None, lambda: "/tmp", lambda *a: None)

    def test_index_cherche_et_non_code_en_dur(self):
        pan = self._panel()
        self.assertGreaterEqual(pan.SCAN_TAB, 0)
        self.assertEqual(pan.tabs.tabText(pan.SCAN_TAB), "Scan",
                         "l'index du scan désigne un autre onglet")

    def test_la_protection_garde_bien_le_scan(self):
        pan = self._panel()
        pan._goto_tab(pan.SCAN_TAB)
        self.assertEqual(pan.tabs.currentIndex(), pan.SCAN_TAB)
        pan._goto_tab(0)                       # le programme tente d'aller aux résultats
        self.assertEqual(pan.tabs.currentIndex(), pan.SCAN_TAB,
                         "le scan a été quitté pendant qu'on y travaillait")

    def test_niveau_de_theorie_present_et_synchronise(self):
        """« on ne peut plus choisir le niveau de théorie, c'est chiant »."""
        pan = self._panel()
        k = next(i for i in range(pan.scan_fn.count()) if "B3LYP" in pan.scan_fn.itemText(i))
        pan.scan_fn.setCurrentIndex(k)
        self.app.processEvents()
        self.assertIn("B3LYP", pan.setup.functional().name)
        pan.setup.set_state(functional="gfn2")
        self.app.processEvents()
        self.assertIn("GFN2", pan.scan_fn.currentText().upper())

    def test_avancement_et_journal_dans_l_onglet(self):
        pan = self._panel()
        pan._show_scan_config(False)
        self.assertFalse(pan.scan_run.isHidden(), "ni avancement ni journal pendant le scan")
        pan._progress(0.42, "image 21/50")
        pan._append_log("xtb : image 21 convergée")
        self.assertEqual(pan.scan_bar.value(), 420)
        self.assertIn("21", pan.scan_lbl.text())
        self.assertIn("convergée", pan.scan_log.toPlainText())

    def test_l_onglet_scan_ne_vole_pas_la_hauteur(self):
        """« par moment ça s'étend en hauteur et ce qui était en bas est masqué »."""
        pan = self._panel()
        pan.resize(540, 820)
        pan.show()
        self.addCleanup(pan.hide)
        self.app.processEvents()
        pan._give_room_to_results()
        self.app.processEvents()
        avant = pan.split.sizes()
        pan.split.setSizes([60, 600, 160])
        self.app.processEvents()
        self.assertLess(pan.split.sizes()[0], avant[0],
                        "le bloc de configuration ne peut plus céder de place")


class CopieDeMolecule(unittest.TestCase):
    """« TypeError: cannot pickle 'MainWindow' object » en regardant un conformère."""

    def test_la_copie_laisse_les_auditeurs(self):
        import copy
        from lilian.chem.molecule import Molecule
        m = Molecule()
        m.add_atom("C")
        temoin = []
        m.listeners.append(lambda *a, **k: temoin.append(1))
        c = copy.deepcopy(m)
        self.assertEqual(c.listeners, [], "la copie a emporté les auditeurs de l'interface")
        self.assertEqual(len(c.atoms), 1)
        c.atoms[0].x = 9.0
        self.assertNotEqual(m.atoms[0].x, 9.0, "la copie partage ses atomes avec l'original")


class CacheRecepteur(unittest.TestCase):
    """« il faut préparer la cible avec meeko puis la garder, ne pas la re-préparer sans arrêt »."""

    def _ns(self):
        from lilian.dock.worker_src import WORKER
        src = WORKER
        code = "import os, hashlib\nfrom pathlib import Path\ndef log(m): pass\n"
        for fn in ("def receptor_fingerprint", "def receptor_cache_dir", "def _keep_receptor"):
            bloc = src[src.index(fn):]
            code += bloc[:bloc.index("\n\n\ndef ")] + "\n\n"
        ns = {}
        exec(code, ns)
        return ns

    def test_empreinte_sur_le_contenu(self):
        import tempfile
        from pathlib import Path
        ns = self._ns()
        d = Path(tempfile.mkdtemp())
        a = d / "a.pdb"
        a.write_text("ATOM  x\n")
        sub = d / "lig1"
        sub.mkdir()
        b = sub / "b.pdb"
        b.write_text("ATOM  x\n")
        c = d / "c.pdb"
        c.write_text("ATOM  y\n")
        self.assertEqual(ns["receptor_fingerprint"](a), ns["receptor_fingerprint"](b),
                         "le même récepteur dans deux dossiers doit donner la même empreinte")
        self.assertNotEqual(ns["receptor_fingerprint"](a), ns["receptor_fingerprint"](c))

    def test_cache_commun_aux_ligands(self):
        import tempfile
        from pathlib import Path
        ns = self._ns()
        d = Path(tempfile.mkdtemp())
        self.assertEqual(ns["receptor_cache_dir"](d / "lig1"), ns["receptor_cache_dir"](d / "lig2"),
                         "chaque ligand aurait son propre cache : il ne servirait jamais")


class Criblage(unittest.TestCase):
    """« j'ai trié selon logP pour voir à la fin que la colonne était notée logp »."""

    def test_colonnes_proposees_en_amont(self):
        from lilian.screen import blocks as B
        chain = [B.default_block(k) for k in ("csv", "standardise", "physchem", "lipinski", "pains",
                                              "rank", "dock")]
        cols = B.columns_before(chain, 5)
        self.assertIn("logp", cols)
        self.assertNotIn("logP", cols)
        self.assertNotIn("dock_score", cols,
                         "une colonne produite APRÈS le classement ne doit pas être proposée")


class Details(unittest.TestCase):
    """« au lieu de bis, six, nonies, mets plutôt 9.1, 9.2 »."""

    def test_numerotation_decimale(self):
        import pathlib
        import re
        from lilian.ui import details
        txt = pathlib.Path(details.__file__).read_text(encoding="utf-8")
        self.assertFalse(re.search(r"<h3>9 (bis|ter|quater|quinquies|sexies|septies|octies|nonies)",
                                   txt), "numérotation latine encore présente")
        self.assertIn("<h3>9.1.", txt)

    def test_credits_2d_retires(self):
        """L'historique des versions garde la trace du retrait — c'est son rôle. Ce sont les surfaces
        VIVANTES qui ne doivent plus les citer : la liste des inspirations, l'onglet Info, l'onglet
        Détails."""
        import pathlib
        from lilian import changelog
        from lilian.ui import details as d, info_dialog
        noms = " ".join("%s %s" % (a, b) for a, b in getattr(changelog, "INSPIRED", []))
        for src in (noms,
                    pathlib.Path(d.__file__).read_text(encoding="utf-8"),
                    pathlib.Path(info_dialog.__file__).read_text(encoding="utf-8")):
            self.assertNotIn("ChemSketch", src)
            self.assertNotIn("ChemCanvas", src)


if __name__ == "__main__":
    unittest.main()


class Orbitales(unittest.TestCase):
    """« ça lag toujours à mort » et « on ne voit que la rouge malgré que la bleue soit devant »."""

    def test_rien_n_est_recompile_par_image(self):
        """Les nuanceurs étaient recompilés et le tampon de rendu recréé À CHAQUE IMAGE : à elle seule,
        la compilation expliquait l'essentiel des 124 ms mesurées."""
        import pathlib

        from lilian.ui import gl_lobes
        src = pathlib.Path(gl_lobes.__file__).read_text(encoding="utf-8")
        i = src.index("def render(")
        corps = src[i:src.index("def _draw_occluders(")]
        self.assertIn("if c.prog is None:", corps, "les nuanceurs doivent être gardés d'une image à l'autre")
        self.assertIn("if c.fbo is None or c.fbo_size", corps, "le tampon de rendu doit être gardé")
        self.assertIn("if key != c.key:", corps, "la géométrie ne doit repartir que si elle a changé")

    def test_couleur_par_sommet_donc_un_seul_appel(self):
        from lilian.ui import gl_lobes
        self.assertIn("attribute highp vec4 col", gl_lobes.VERT)
        self.assertIn("vcol", gl_lobes.FRAG)

    def test_tri_du_fond_vers_l_avant(self):
        """Avec cette matrice, z croît en s'éloignant : l'ordre doit être décroissant."""
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        c.centroids = np.array([[0, 0, 0.0], [0, 0, 5.0], [0, 0, -5.0]])
        c.n_tris = 3
        c.opaque = np.zeros(0, np.uint32)
        mvp = np.eye(4)
        z = c.centroids[:, 2]
        order = gl_lobes._depth_order(c, mvp)
        self.assertTrue(np.all(np.diff(z[order]) <= 0), "les triangles ne vont pas du fond vers l'avant")

    def test_les_opaques_sortent_du_melange(self):
        """Une surface opaque se dessine avant les autres, profondeur écrite : elle n'a rien à faire
        dans l'ordre de mélange. Le tri porte désormais sur les SURFACES et non sur les triangles."""
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        # En coordonnées de projection, z CROÎT en s'éloignant (−1 au plus près, +1 au plus loin) :
        # la surface à z = +5 est donc celle du fond, et c'est elle qui se dessine en premier.
        c.ranges = [(0, 300, False, np.array([0.0, 0.0, -5.0])),      # translucide, devant
                    (300, 150, True, np.array([0.0, 0.0, 0.0])),      # opaque
                    (450, 90, False, np.array([0.0, 0.0, 5.0]))]      # translucide, au fond
        plan = gl_lobes._arrange(c, np.eye(4))
        self.assertEqual(plan["opaque"], [(300, 150)])
        self.assertEqual([f for f, _n in plan["blend"]], [450, 0],
                         "les translucides vont du fond vers l'avant, sans l'opaque")

    def test_la_geometrie_ne_repart_pas_a_chaque_image(self):
        """C'est ici que se jouaient les 69 ms par image : le tri par triangle recopiait et renvoyait
        onze méga-octets de sommets à chaque rotation. Le plan de dessin ne doit toucher aucun tampon."""
        import ast
        import inspect
        import textwrap

        from lilian.ui import gl_lobes
        src = ""
        for fn in (gl_lobes._arrange, gl_lobes._depth_order):
            # Le CODE seul : la prose explique justement ce qui a été retiré, et la citer n'est pas
            # le refaire. On relit donc l'arbre sans sa chaîne de documentation.
            noeud = ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0]
            if (noeud.body and isinstance(noeud.body[0], ast.Expr)
                    and isinstance(noeud.body[0].value, ast.Constant)):
                noeud.body = noeud.body[1:]
            src += ast.unparse(noeud)
        for interdit in ("allocate", "tobytes", "argsort", "QOpenGLBuffer"):
            self.assertNotIn(interdit, src,
                             "« %s » par image : la géométrie repart sur la carte" % interdit)

    def test_identite_des_surfaces(self):
        from lilian.ui import gl_lobes
        tr = np.zeros((4, 3, 3), np.float32)
        no = np.zeros((4, 3, 3), np.float32)
        a = [{"tris": tr, "normals": no, "color": (255, 0, 0), "alpha": 200}]
        self.assertEqual(gl_lobes._mesh_key(a), gl_lobes._mesh_key(a))
        b = [{"tris": tr, "normals": no, "color": (0, 0, 255), "alpha": 200}]
        self.assertNotEqual(gl_lobes._mesh_key(a), gl_lobes._mesh_key(b),
                            "changer la couleur doit forcer un nouvel envoi")

    def test_repli_propre_sans_carte(self):
        """Sans contexte graphique, `render` doit rendre None et non lever."""
        from lilian.ui import gl_lobes
        tr = np.zeros((1, 3, 3), np.float32)
        out = gl_lobes.render([{"tris": tr, "normals": tr, "color": (1, 2, 3), "alpha": 200}],
                              np.eye(4), np.eye(3), 32, 32, (0, 0, 1), 0.3, 0.7)
        self.assertIsNone(out)


class DynamiqueParEtapes(unittest.TestCase):
    """« il marche pas, il détecte pas que j'ai bien mis un pdb » ; conduite par étapes par défaut."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _win(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.set_current(rb.from_smiles("CCO"))
        self.addCleanup(w.close)
        w._open_md("md")
        self.app.processEvents()
        return w.md_panel._staged

    def test_la_dynamique_classique_ouvre_les_etapes(self):
        """Elle ouvre la fenêtre à frise, et non le panneau latéral."""
        from lilian.md import run as mdrun
        win = self._win()
        self.assertIsNotNone(win)
        self.assertTrue(hasattr(win, "bar"), "la fenêtre doit porter la frise des étapes")
        # La frise porte les étapes des quatre suites ; celles de la dynamique classique doivent
        # toutes y être et être VISIBLES.
        for k, _l, _d in mdrun.stages_de("md"):
            self.assertIn(k, win.buttons)
            self.assertTrue(win.bar.circles[k].isVisible(), "étape %s cachée en dynamique" % k)
        self.assertFalse(win.bar.circles["smd"].isVisible(),
                         "le tirage n'a rien à faire dans une dynamique classique")

    def test_le_champ_pdb_debloque_les_etapes(self):
        """Les boutons n'étaient réexaminés qu'au parcours de fichiers : taper ou coller un chemin — ou
        le recevoir du panneau — ne débloquait rien."""
        import tempfile
        from pathlib import Path
        win = self._win()
        self.assertEqual([k for k, b in win.buttons.items() if b.isEnabled()], [])
        f = Path(tempfile.mkdtemp()) / "s.pdb"
        f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\n")
        win.pdb.setText(str(f))
        self.app.processEvents()
        self.assertTrue([k for k, b in win.buttons.items() if b.isEnabled()],
                        "le chemin saisi n'a pas débloqué les étapes")

    def test_un_code_pdb_attend_le_telechargement(self):
        win = self._win()
        win.pdb.setText("1HVR")
        self.app.processEvents()
        self.assertEqual([k for k, b in win.buttons.items() if b.isEnabled()], [],
                         "une étape lancée sur un fichier inexistant échouerait aussitôt")

    def test_une_etape_devient_perimee(self):
        """Changer un réglage DONT L'ÉTAPE DÉPEND : elle reste faite, mais son résultat ne vaut plus.

        Ce test changeait la température et attendait que la PRÉPARATION devienne périmée. C'était
        le comportement d'alors — toute étape se comparait à la totalité des réglages — mais il
        était faux : bâtir le système, le solvater et le protoner ne dépend pas de la température.
        Pire, il rendait l'avertissement inutile en le déclenchant pour tout, y compris en changeant
        la durée d'une étape pas encore lancée. On vérifie maintenant les deux faces : un réglage
        dont l'étape dépend la périme, un réglage étranger la laisse tranquille.
        """
        import tempfile
        from pathlib import Path
        win = self._win()
        f = Path(tempfile.mkdtemp()) / "s.pdb"
        f.write_text("ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N\n")
        win.pdb.setText(str(f))
        self.app.processEvents()
        win.done_stages = ["prep"]
        win.stage_params = {"prep": win._params("prep")}
        self.assertEqual(win.stale_stages(), [])

        # La température ne concerne pas la préparation.
        for attr in ("temp", "T", "sp_temp"):
            if hasattr(win, attr):
                w = getattr(win, attr)
                w.setValue(w.value() + 25)
                break
        self.app.processEvents()
        self.assertEqual(win.stale_stages(), [],
                         "la température ne change rien à la construction du système")

        # Le pH, lui, décide des hydrogènes ajoutés : la préparation ne vaut plus.
        change = False
        for attr in ("ph", "sp_ph", "pH"):
            if hasattr(win, attr):
                w = getattr(win, attr)
                w.setValue(w.value() + 2.0)
                change = True
                break
        if not change:
            for attr in ("pad", "sp_pad", "box_padding"):
                if hasattr(win, attr):
                    w = getattr(win, attr)
                    w.setValue(w.value() + 0.3)
                    change = True
                    break
        self.assertTrue(change, "aucun réglage de préparation trouvé dans la fenêtre")
        self.app.processEvents()
        self.assertEqual(win.stale_stages(), ["prep"],
                         "changer un réglage de la préparation doit bien la périmer")

    def test_installe_sans_ses_dependances(self):
        """Son paquet conda exige AmberTools, qui n'a aucun binaire Windows ; le paquet lui-même est du
        Python pur et le générateur SMIRNOFF n'appelle jamais AmberTools."""
        import pathlib
        src = pathlib.Path("tools/build_engines.py").read_text(encoding="utf-8")
        self.assertIn("OMMFF_URL", src)
        self.assertIn("--no-deps", src)
        self.assertIn("openmmforcefields.generators", src,
                      "le contrôle d'import final doit couvrir openmmforcefields")
        from lilian.engines import manager
        self.assertTrue(any("openmmforcefields" in s for s in manager.PIP_NODEPS))


class Lot35(unittest.TestCase):
    """Non-régressions du lot suivant."""

    def test_indices_passes_en_entier(self):
        """`glDrawElements(..., None)` levait une TypeError à la première image, ce qui coupait le
        chemin graphique pour toute la session : le rendu retombait sur le processeur, à 1 image/s."""
        import pathlib

        from lilian.ui import gl_lobes
        src = pathlib.Path(gl_lobes.__file__).read_text(encoding="utf-8")
        # PySide6 refuse le pointeur d'indices SOUS TOUTES SES FORMES : `None` lève une TypeError,
        # `0` une ValueError (« glDrawElements(4, 3, 5125, 0) »). On a donc abandonné le tampon
        # d'indices : les sommets sont réordonnés et dessinés par `glDrawArrays`, qui ne prend aucun
        # pointeur. La propriété à tenir n'est plus la forme du dernier argument mais l'absence totale
        # de cet appel — une exception à la première image coupe le chemin graphique pour la session
        # entière et le rendu retombe sur le processeur, à 3 images par seconde.
        self.assertNotIn("glDrawElements", src)
        self.assertIn("glDrawArrays(0x0004", src, "le dessin doit passer par glDrawArrays")

    def test_centre_asymetrique_non_precise_est_signale(self):
        """Une molécule dessinée à plat n'a pas de configuration : avant, rien ne s'affichait et on
        croyait la fonction en panne."""
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CC(N)C(=O)O")
        for a in m.atoms:
            a.z = 0.0
        at, _bd, undef = rb.stereo_labels(m)
        self.assertEqual(at, {}, "une géométrie plate ne peut pas fixer R ou S")
        self.assertTrue(undef, "le carbone asymétrique doit être signalé comme non précisé")

    def test_pas_de_centre_pas_de_signalement(self):
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        for a in m.atoms:
            a.z = 0.0
        _at, _bd, undef = rb.stereo_labels(m)
        self.assertEqual(undef, set())

    def test_especes_regroupees(self):
        """« j'ai HOH A1, A2, A3… autour de 80 molécules d'eau » : une espèce, une ligne."""
        import pathlib
        import tempfile

        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        lines = ["ATOM      1  N   SER A  10      -2.000   3.000   0.000  1.00  0.00           N"]
        for i in range(6):
            # Le PDB est un format À COLONNES FIXES : « 10.000 » décale tout le reste de la ligne.
            lines.append("HETATM  9%02d  O   HOH A%4d    %8.3f%8.3f%8.3f  1.00  0.00           O"
                         % (i, 700 + i, 5.0 + i, 2.0, 0.0))
        lines.append("HETATM  950 ZN    ZN A 600       8.000   5.000  -1.000  1.00  0.00          ZN")
        f = pathlib.Path(tempfile.mkdtemp()) / "e.pdb"
        f.write_text("\n".join(lines) + "\nEND\n")
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        q = QtaimMmWindow(get_mol=lambda: rb.from_smiles("CCO"))
        self.addCleanup(q.close)
        q.ed_pdb.setText(str(f))
        q._load_pdb()
        app.processEvents()
        textes = [q.list_comp.item(i).text() for i in range(q.list_comp.count())]
        self.assertEqual(sum(1 for t in textes if t.startswith("HOH")), 1,
                         "les six eaux doivent faire UNE ligne")
        self.assertIn("×6", " ".join(textes))

    def test_echec_du_docking_remonte(self):
        """« aucune pose retenue après élagage » accusait l'élagage alors que le moteur n'avait rien
        produit : l'erreur était jetée."""
        import pathlib

        from lilian.ui import qtaimmm_window
        src = pathlib.Path(qtaimmm_window.__file__).read_text(encoding="utf-8")
        self.assertNotIn("D.run(work, job, lambda m: None)", src, "le journal du moteur doit remonter")
        self.assertIn('if not res.get("ok", True):', src)
        from lilian.dock import qtaimmm_run as R
        rsrc = pathlib.Path(R.__file__).read_text(encoding="utf-8")
        self.assertIn("AUCUNE pose", rsrc,
                      "il faut distinguer « rien produit » de « tout écarté par l'élagage »")

    def test_formule_des_chaines_laterales(self):
        from lilian.dock import qtaimmm as Q
        self.assertEqual(Q.side_chain("MET"), "CH2–CH2–S–CH3")
        self.assertEqual(Q.side_chain("GLY"), "H")
        self.assertEqual(Q.side_chain("HOH"), "", "une molécule d'eau n'a pas de chaîne latérale")

    def test_energies_et_rmsd_des_conformeres(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.dock import qtaimmm as Q
        m = rb.from_smiles("CCCCC(=O)Oc1ccccc1")
        geoms = Q.conformers_of(m, 6, 0.5)
        if len(geoms) < 2:
            self.skipTest("un seul conformère engendré")
        e = Q.conformer_energies(m, geoms)
        r = Q.conformer_rmsds(geoms, [a.el for a in m.atoms])
        self.assertEqual(len(e), len(geoms))
        self.assertEqual(len(r), len(geoms))
        self.assertAlmostEqual(min(v for v in e if v == v), 0.0, 6,
                               "les énergies sont relatives au plus bas")
        self.assertEqual(r[0], 0.0, "le premier conformère est la référence")

    def test_cout_du_docking_dans_le_criblage(self):
        """« il dit minutes à heures par molécule, pas vraiment »."""
        from lilian.screen import blocks as B
        d = B.BY_KIND["dock"]
        self.assertNotIn("heures", d.cost)
        self.assertIn("minute", d.cost)
