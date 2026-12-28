"""Lot 77 — optTS et IRC retirés, NEB réparé, scan désencombré, et la vue cesse de mentir.

Le défaut central de ce lot est qu'un objet affiché n'était pas l'objet manipulé : la vue 3D
montrait les images d'un scan pendant que la molécule gardait l'ancienne géométrie, et le volet
NEB n'enregistrait que ce qui venait d'ailleurs, jamais ce qu'on dessinait dedans. Les symptômes
avaient l'air sans rapport — une optimisation qui se croit au minimum, une règle qui ne mesure
rien, un message rouge qui ne part pas — mais c'est la même faute, vue de trois côtés.
"""
import os
import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SRC = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class BaseQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        cls._lang = QSettings("Lilian", "Lilian").value("lang")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        cls.app = QApplication.instance() or QApplication([])
        import lilian.traduction as TR
        TR.installer(cls.app)

    @classmethod
    def tearDownClass(cls):
        from PySide6.QtCore import QSettings
        QSettings("Lilian", "Lilian").setValue("lang", cls._lang if cls._lang else "fr")

    def fermer(self, w):
        """Ferme sans la question « enregistrer avant de quitter ? ».

        Cette question est posée dès que le projet porte des modifications — ce qui est le cas de
        tout test qui touche à la molécule. Son dialogue est modal : hors écran, il attend une
        réponse qui ne vient jamais et le processus ne rend plus la main. Ce n'est pas un défaut du
        logiciel, c'est le comportement voulu ; le test doit simplement déclarer qu'il n'a rien à
        enregistrer.
        """
        w.a_des_modifications = lambda: False
        w.close()

    def fenetre(self, smiles="CCO"):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        m = rb.from_smiles(smiles)
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.show()
        self.app.processEvents()
        return w


class OptTsEtIrcRetires(BaseQt):
    """Reportés en V2 : plus de bouton, mais le moteur reste, car NEB l'emprunte."""

    def test_les_pastilles_ont_disparu(self):
        w = self.fenetre()
        try:
            from PySide6.QtWidgets import QAbstractButton
            noms = {b.text() for b in w.calc.findChildren(QAbstractButton) if b.text()}
            self.assertNotIn("OptTS", noms)
            self.assertNotIn("IRC", noms)
            self.assertIn("Opt", noms)
            self.assertIn("Freq", noms)
        finally:
            self.fermer(w)

    def test_le_moteur_reste_en_place(self):
        """Retirer le bouton, pas le code : NEB passe exactement par là."""
        from lilian.qm import tasks
        self.assertTrue(hasattr(tasks, "xtb_optts"))
        self.assertTrue(hasattr(tasks, "xtb_irc"))
        self.assertTrue(hasattr(tasks, "xtb_neb"))

    def test_le_retour_tient_a_une_ligne(self):
        from lilian.qm import catalog
        self.assertEqual(tuple(catalog.CACHES_INTERFACE), ("optts", "irc"))
        self.assertIn("optts", {k.key for k in catalog.KEYWORDS})

    def test_neb_reste_accessible(self):
        w = self.fenetre()
        try:
            self.assertTrue(hasattr(w, "open_neb"))
            f = w.open_neb()
            self.app.processEvents()
            self.assertTrue(f.isVisible())
        finally:
            self.fermer(w)


class VoletNebSuitSesEditions(BaseQt):
    """Dessiner DANS le volet doit compter : c'est ce qui manquait."""

    def _volets(self, w):
        f = w.open_neb()
        self.app.processEvents()
        return f, [v for v in f.findChildren(object) if hasattr(v, "remplie")]

    def test_un_volet_part_vide(self):
        w = self.fenetre()
        try:
            _f, vol = self._volets(w)
            self.assertGreaterEqual(len(vol), 2)
            self.assertFalse(vol[0].remplie())
            self.assertEqual(vol[0].etat.text(), "empty")
        finally:
            self.fermer(w)

    def test_dessiner_dans_le_volet_est_enregistre(self):
        """LE DÉFAUT SIGNALÉ : le message rouge persistait malgré deux structures à l'écran."""
        from lilian.chem.molecule import Atom
        w = self.fenetre()
        try:
            _f, vol = self._volets(w)
            g = vol[0]
            g.mol.atoms.append(Atom("C", 0.0, 0.0, 0.0))
            g.mol.atoms.append(Atom("H", 1.09, 0.0, 0.0))
            g.mol.changed("topo")
            self.app.processEvents()
            self.assertTrue(g.remplie(), "une structure dessinée dans le volet n'est pas comptée")
            self.assertIn("2 atoms", g.etat.text())
        finally:
            self.fermer(w)

    def test_la_validation_cesse_de_reclamer_les_deux_bouts(self):
        from lilian.chem.molecule import Atom
        w = self.fenetre()
        try:
            f, vol = self._volets(w)
            pan = getattr(f, "panneau", f)
            self.assertIn("both", (pan._probleme() or "").lower())
            for v in vol[:2]:
                v.mol.atoms.append(Atom("C", 0.0, 0.0, 0.0))
                v.mol.atoms.append(Atom("H", 1.09, 0.0, 0.0))
                v.mol.changed("topo")
            self.app.processEvents()
            vol[1].mol.atoms[1].x = 1.6
            vol[1].mol.changed("geom")
            self.app.processEvents()
            probleme = pan._probleme() or ""
            self.assertNotIn("both", probleme.lower(),
                             "le panneau réclame encore de remplir les deux extrémités")
        finally:
            self.fermer(w)

    def test_les_deux_volets_restent_independants(self):
        w = self.fenetre()
        try:
            _f, vol = self._volets(w)
            vol[0]._depuis_dessin()
            vol[1]._depuis_dessin()
            self.app.processEvents()
            self.assertIsNot(vol[0].mol, vol[1].mol)
            vol[0].mol.atoms[0].x += 1.0
            self.assertNotAlmostEqual(vol[0].mol.atoms[0].x, vol[1].mol.atoms[0].x, places=4)
        finally:
            self.fermer(w)

    def test_ouvrir_neb_n_ouvre_pas_le_panneau_de_calcul(self):
        """Une configuration B3LYP/def2-SVP surgissait, dont la fenêtre NEB ne se sert pas."""
        w = self.fenetre()
        try:
            w.calc_dock.hide()
            self.app.processEvents()
            w.open_neb()
            self.app.processEvents()
            self.assertFalse(w.calc_dock.isVisible())
        finally:
            self.fermer(w)


class LaVueCesseDeMentir(BaseQt):
    """Après un scan, l'image affichée devient la molécule dès qu'on y touche."""

    def _vue_avec_image(self, w, ecart=1.8):
        v = w.view3d
        etire = np.array([[a.x, a.y, a.z] for a in v.mol.atoms], float)
        etire[1, 0] += ecart
        v.show_frame(etire)
        self.app.processEvents()
        return v, etire

    def _dist(self, v, i, j):
        a, b = v.mol.atoms[i], v.mol.atoms[j]
        return float(np.linalg.norm(np.array([a.x, a.y, a.z]) - np.array([b.x, b.y, b.z])))

    def test_optimiser_porte_sur_ce_qu_on_voit(self):
        """Sans cela : « la géométrie est déjà au minimum » sur un H manifestement tiré."""
        w = self.fenetre("C")
        try:
            v, _ = self._vue_avec_image(w)
            msgs = []
            v.say = msgs.append
            v.full_relax()
            self.app.processEvents()
            self.assertTrue(msgs)
            self.assertNotIn("already", msgs[-1].lower(),
                             "l'optimisation a porté sur l'ancienne géométrie")
            self.assertLess(self._dist(v, 0, 1), 1.3)
        finally:
            self.fermer(w)

    def test_l_adoption_quitte_le_defilement(self):
        w = self.fenetre("C")
        try:
            v, etire = self._vue_avec_image(w)
            self.assertTrue(v.adopter_image_affichee())
            self.assertIsNone(getattr(v, "_anim", None))
            self.assertAlmostEqual(v.mol.atoms[1].x, float(etire[1, 0]), places=4)
        finally:
            self.fermer(w)

    def test_prendre_un_outil_adopte_l_image(self):
        """La règle ne mesurait rien : elle lisait la molécule, l'écran montrait autre chose."""
        w = self.fenetre("C")
        try:
            v, etire = self._vue_avec_image(w)
            v.set_tool("measure")
            from PySide6.QtCore import QPointF, Qt
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(5.0, 5.0),
                             Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            v.mousePressEvent(ev)
            self.app.processEvents()
            self.assertIsNone(getattr(v, "_anim", None))
            self.assertAlmostEqual(v.mol.atoms[1].x, float(etire[1, 0]), places=4)
        finally:
            self.fermer(w)

    def test_la_navigation_ne_touche_a_rien(self):
        """Tourner la molécule pour la regarder ne doit rien adopter."""
        w = self.fenetre("C")
        try:
            v, _ = self._vue_avec_image(w)
            v.set_tool("nav")
            from PySide6.QtCore import QPointF, Qt
            from PySide6.QtGui import QMouseEvent
            ev = QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(5.0, 5.0),
                             Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
            v.mousePressEvent(ev)
            self.app.processEvents()
            self.assertIsNotNone(getattr(v, "_anim", None))
        finally:
            self.fermer(w)

    def test_une_image_d_une_autre_taille_n_est_pas_adoptee(self):
        w = self.fenetre("C")
        try:
            v = w.view3d
            v.show_frame(np.zeros((3, 3)))
            self.app.processEvents()
            self.assertFalse(v.adopter_image_affichee())
        finally:
            self.fermer(w)


class PanneauScanDesencombre(BaseQt):
    """Le niveau n'est plus demandé deux fois, et une distance absurde est annoncée."""

    def test_le_niveau_n_est_plus_repete(self):
        w = self.fenetre()
        try:
            w.relaxed_scan()
            for _ in range(6):
                self.app.processEvents()
            # `isVisibleTo` interroge l'état propre du widget, sans tenir compte de ses parents :
            # `isVisible` serait faux aussi longtemps que le panneau n'est pas affiché, et
            # laisserait donc passer un niveau qu'on aurait remis dans l'onglet.
            self.assertFalse(w.calc.scan_level.isVisibleTo(w.calc))
            self.assertNotIn(w.calc.scan_level, w.calc.scan_cfg_widgets)
        finally:
            self.fermer(w)

    def test_les_reglages_propres_au_scan_restent(self):
        w = self.fenetre()
        try:
            w.relaxed_scan()
            for _ in range(6):
                self.app.processEvents()
            self.assertGreaterEqual(len([x for x in w.calc.scan_cfg_widgets if x.isVisible()]), 3)
        finally:
            self.fermer(w)

    def test_une_distance_trop_courte_est_annoncee(self):
        w = self.fenetre()
        try:
            w.relaxed_scan()
            self.app.processEvents()
            w.calc.scan_pair = (0, 1)
            w.calc.scan_legs[0]["to"].setValue(1.0)
            self.app.processEvents()
            self.assertIn("far below", w.calc.scan_cost.text())
        finally:
            self.fermer(w)

    def test_une_distance_normale_ne_declenche_rien(self):
        w = self.fenetre()
        try:
            w.relaxed_scan()
            self.app.processEvents()
            w.calc.scan_pair = (0, 1)
            for v in (1.2, 1.55, 2.5):
                w.calc.scan_legs[0]["to"].setValue(v)
                self.app.processEvents()
                self.assertNotIn("far below", w.calc.scan_cost.text())
                self.assertNotIn("far beyond", w.calc.scan_cost.text())
        finally:
            self.fermer(w)

    def test_une_distance_tres_longue_est_annoncee(self):
        w = self.fenetre()
        try:
            w.relaxed_scan()
            self.app.processEvents()
            w.calc.scan_pair = (0, 1)
            w.calc.scan_legs[0]["to"].setValue(9.0)
            self.app.processEvents()
            self.assertIn("far beyond", w.calc.scan_cost.text())
        finally:
            self.fermer(w)


class VitesseDeLAnimation(BaseQt):
    def test_les_cinq_vitesses_existent(self):
        w = self.fenetre()
        try:
            self.assertEqual(w.calc.scan_vitesse.count(), 5)
            self.assertEqual(w.calc.scan_vitesse.currentText(), "normal")
        finally:
            self.fermer(w)

    def test_le_facteur_agit_sur_la_cadence(self):
        """LA DURÉE TOTALE EST CE QUI COMPTE, pas l'intervalle seul.

        Sous le plancher de redessin, raccourcir l'attente n'accélère plus rien : l'accélération
        se fait en sautant des images, et l'intervalle remonte en conséquence. Vérifier
        l'intervalle seul reviendrait donc à exiger un réglage qui ne produit pas l'effet voulu —
        c'est exactement l'erreur qui avait laissé « quatre fois plus vite » sans effet.
        """
        w = self.fenetre()
        try:
            c = w.calc
            n = 100
            durees = {}
            for i in range(c.scan_vitesse.count()):
                c.scan_vitesse.setCurrentIndex(i)
                durees[float(c.scan_vitesse.currentData())] = (
                    n / c._saut_animation() * c._pas_animation())
            base = durees[1.0]
            for facteur, duree in durees.items():
                self.assertAlmostEqual(duree, base * facteur, delta=base * 0.02)
        finally:
            self.fermer(w)

    def test_le_changement_agit_sans_relancer(self):
        w = self.fenetre()
        try:
            w.calc._play_timer.start(40)
            w.calc.scan_vitesse.setCurrentIndex(0)
            self.app.processEvents()
            self.assertEqual(w.calc._play_timer.interval(), 160)
            w.calc._play_timer.stop()
        finally:
            self.fermer(w)


class RaccourcisDesOutils(BaseQt):
    def test_les_deux_editeurs_sont_numerotes(self):
        w = self.fenetre()
        try:
            for vue, premier in ((w.view3d, "nav"), (w.view2d, "select")):
                self.assertIn("[1]", vue.tool_buttons[premier].toolTip())
        finally:
            self.fermer(w)

    def test_le_raccourci_change_bien_d_outil(self):
        from lilian.ui import raccourcis_outils as R
        w = self.fenetre()
        try:
            v = w.view3d
            v.set_tool("nav")
            R._choisir(v, "measure")
            self.assertEqual(v.tool, "measure")
            self.assertTrue(v.tool_buttons["measure"].isChecked())
        finally:
            self.fermer(w)

    def test_la_rangee_francaise_est_acceptee(self):
        """Sans cela il faudrait tenir Maj pour chaque changement d'outil sur un clavier français."""
        from lilian.ui import raccourcis_outils as R
        self.assertEqual([p[1] for p in R.TOUCHES[:4]], ["&", "é", '"', "'"])
        self.assertEqual(len(R.TOUCHES), 10)


class HydrogeneIsole(unittest.TestCase):
    """Un H seul se complète en H₂ ; un H déjà lié ne bouge pas."""

    def _mol(self, *elements):
        from lilian.chem.molecule import Atom, Molecule
        m = Molecule()
        for k, el in enumerate(elements):
            m.atoms.append(Atom(el, float(k) * 1.2, 0.0, 0.0))
        return m

    def test_un_h_seul_devient_h2(self):
        from lilian.chem import edit
        m = self._mol("H")
        edit.adjust_hydrogens(m)
        self.assertEqual(len(m.atoms), 2)
        self.assertEqual(len(m.bonds), 1)

    def test_h2_ne_grossit_pas_indefiniment(self):
        from lilian.chem import edit
        m = self._mol("H")
        edit.adjust_hydrogens(m)
        edit.adjust_hydrogens(m)
        edit.adjust_hydrogens(m)
        self.assertEqual(len(m.atoms), 2)

    def test_le_carbone_donne_toujours_du_methane(self):
        from lilian.chem import edit
        m = self._mol("C")
        edit.adjust_hydrogens(m)
        self.assertEqual(sorted(a.el for a in m.atoms), ["C", "H", "H", "H", "H"])

    def test_l_oxygene_donne_toujours_de_l_eau(self):
        from lilian.chem import edit
        m = self._mol("O")
        edit.adjust_hydrogens(m)
        self.assertEqual(sorted(a.el for a in m.atoms), ["H", "H", "O"])


class VerrouillageApresOptimisation(BaseQt):
    """Le critère est ce que le calcul a produit, pas le nom du mot-clé."""

    def test_une_esp_avec_optimisation_verrouille(self):
        w = self.fenetre()
        try:
            mol = w.mol
            mol.set_locked(False)
            coords = mol.coords().copy()
            coords[0, 0] += 0.25
            w.calc.afficher_resultat({"kind": "free", "E": -1.0, "coords": coords.tolist()}, 1.0)
            self.app.processEvents()
            self.assertTrue(mol.locked)
        finally:
            self.fermer(w)

    def test_un_calcul_sans_geometrie_ne_verrouille_pas(self):
        w = self.fenetre()
        try:
            mol = w.mol
            mol.set_locked(False)
            w.calc.afficher_resultat({"kind": "free", "E": -1.0}, 1.0)
            self.app.processEvents()
            self.assertFalse(mol.locked)
        finally:
            self.fermer(w)


class DechetsHorsDeLaLivraison(unittest.TestCase):
    """Les sorties de moteur laissées à la racine ne partent pas dans le zip."""

    def test_plus_de_fichier_tsclimb(self):
        self.assertFalse((SRC / ".tsClimb.xyz").exists())

    def test_le_document_a_recoller_est_toujours_la(self):
        """Il NE DOIT PAS disparaître : c'est le seul moyen de rétablir le workflow à la main.

        L'envoi par l'interface web de GitHub ignore le dossier « .github » ; sans ce document,
        le fichier « windows.yml » ne peut plus être recollé et la compilation s'arrête. Il avait
        été pris pour une note de travail et supprimé — un test de régression l'a rattrapé.
        """
        self.assertTrue((SRC / "A_FAIRE_workflow_github.md").exists())

    def test_aucun_fichier_cache_inattendu_a_la_racine(self):
        legitimes = {".gitignore", ".gitattributes", ".editorconfig", ".github",
                     ".pytest_cache", ".git"}
        caches = [p.name for p in SRC.iterdir() if p.name.startswith(".")
                  and p.name not in legitimes]
        self.assertEqual(caches, [], "fichiers cachés inattendus : %s" % caches)


if __name__ == "__main__":
    unittest.main()
