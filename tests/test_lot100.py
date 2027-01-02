# -*- coding: utf-8 -*-
"""Lot 100 — ce qui se voit, et ce qui se réserve en silence.

Trois des défauts gardés ici viennent d'une même famille : de la place retenue par ce qui n'est
plus là. Une rangée de réglages masquée qui garde ses deux cents pixels, un indicateur
d'avancement noyé dans un bloc trop haut, des polices réglées pour un écran et employées sur une
figure six fois plus large. Dans tous les cas le calcul est juste et l'affichage inutilisable.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class AucunChatNePorteDeChiffres(unittest.TestCase):
    """« il y a un chat avec des 8 sur lui ».

    Les rosettes du bengal étaient deux ovales FERMÉS, posés aux fractions 0,25 et 0,75 de
    chaque barre. Sur une pose où le corps est horizontal et les barres régulièrement espacées,
    cela fait une grille de trois colonnes par deux rangées, et l'œil y lit « 888 » — aucune
    autre lecture ne s'impose devant trois anneaux alignés.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def _anneaux_alignes(self, pose):
        """Compte les groupes de pixels marqués qui partagent la même bande horizontale.

        Trois taches de même taille, à la même hauteur et régulièrement espacées : c'est la
        configuration qui se lit comme une suite de chiffres, et c'est elle qu'on mesure.
        """
        from PySide6.QtGui import QImage, QPainter
        taille = 200
        i = QImage(taille, taille, QImage.Format_ARGB32)
        i.fill(0)
        p = QPainter(i)
        try:
            self.C.dessiner(p, self.C.robe("bengal"), "C", pose, taille)
        finally:
            p.end()
        marque = self.C.robe("bengal").marques
        bandes = {}
        for y in range(taille):
            xs = [x for x in range(taille)
                  if abs(i.pixelColor(x, y).red() - marque.red()) < 26
                  and abs(i.pixelColor(x, y).green() - marque.green()) < 26
                  and i.pixelColor(x, y).alpha() > 200]
            if len(xs) >= 2:
                groupes = 1
                for a, b in zip(xs, xs[1:]):
                    if b - a > 3:
                        groupes += 1
                bandes[y] = groupes
        return max(bandes.values()) if bandes else 0

    def test_la_pose_debout_ne_forme_pas_une_suite_de_chiffres(self):
        for pose in ("debout", "marche", "course", "assis"):
            n = self._anneaux_alignes(pose)
            self.assertLess(n, 8, "pose « %s » : %d taches alignées sur une même ligne" % (pose, n))

    def test_les_rosettes_restent_identiques_d_une_image_a_l_autre(self):
        """Le décalage est tiré des indices, pas du hasard : sinon le chat scintillerait."""
        from PySide6.QtGui import QImage, QPainter
        images = []
        for _ in range(2):
            i = QImage(120, 120, QImage.Format_ARGB32)
            i.fill(0)
            p = QPainter(i)
            try:
                self.C.dessiner(p, self.C.robe("bengal"), "C", "debout", 120)
            finally:
                p.end()
            images.append(i)
        differents = sum(1 for y in range(120) for x in range(120)
                         if images[0].pixelColor(x, y).rgba() != images[1].pixelColor(x, y).rgba())
        self.assertEqual(differents, 0, "les rosettes bougent d'une image à l'autre")


class LesReglagesDuChatSAppliquentSurDemande(unittest.TestCase):
    """« j'ai l'impression qu'il y a des bugs en essayant de réduire leur taille, ajoute un
    bouton "apply changes" ».

    Appliquer ce réglage DÉTRUIT et RECRÉE les chats : ce n'est pas un aperçu qu'on ajuste en
    continu, c'est une opération. En tapant « 80 » au clavier, l'étape intermédiaire « 8 »
    s'appliquait aussi. Une opération se déclenche, elle ne se devine pas.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def setUp(self):
        from lilian.ui import chat_fenetre as CF
        self.CF = CF
        self._t = CF._reglages().value(CF.CLE_TAILLE, 80)
        self._n = CF.nombre()

    def tearDown(self):
        self.CF._reglages().setValue(self.CF.CLE_TAILLE, self._t)
        self.CF.poser_nombre(self._n)

    def test_changer_la_valeur_n_applique_rien(self):
        f = self.CF.FenetreReglageChat()
        avant = self.CF.taille()
        f.taille.setValue(avant + 120)
        self.assertEqual(self.CF.taille(), avant, "la taille s'est appliquée toute seule")

    def test_le_bouton_applique(self):
        f = self.CF.FenetreReglageChat()
        f.taille.setValue(333)
        f.b_appliquer.click()
        self.assertEqual(self.CF.taille(), 333)

    def test_un_changement_en_attente_se_voit(self):
        """Sans ce retour, un réglage modifié et non appliqué est indiscernable d'un réglage en
        vigueur : on repart en croyant avoir changé la taille."""
        f = self.CF.FenetreReglageChat()
        self.assertNotIn("•", f.b_appliquer.text())
        f.taille.setValue(self.CF.taille() + 90)
        self.assertIn("•", f.b_appliquer.text())
        self.assertTrue(f.etat.text())
        f.b_appliquer.click()
        self.assertNotIn("•", f.b_appliquer.text(),
                         "le repère reste allumé alors qu'il n'y a plus rien à appliquer")


class LeSpectreExporteEstLisible(unittest.TestCase):
    """« la police est trop faible, c'est illisible et pas pratique ».

    L'export à 600 points par pouce redimensionne le tracé à quatre mille pixels et le fait
    redessiner : le principe est bon, il supposait que le dessin s'adapte à la taille qu'on lui
    donne. Il ne s'adaptait pas — polices, graduations et marges étaient en pixels fixes,
    réglées pour une fenêtre de sept cents. Les chiffres de l'axe occupaient trois millièmes de
    la largeur : fichier juste, figure inutilisable.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _tracé(self):
        from lilian.ui.nmr_dialog import StickPlot
        preds = [{"nucleus": "1H", "shift": 0.86, "atom": 0, "atoms": [0],
                  "hs": [0, 1, 2], "conf": "green"},
                 {"nucleus": "1H", "shift": 2.40, "atom": 1, "atoms": [1],
                  "hs": [3, 4], "conf": "green"}]
        s = StickPlot(preds, 0.0, 12.0)
        s.poser_integration(True)
        return s

    def test_l_echelle_suit_la_largeur(self):
        s = self._tracé()
        s.resize(760, 250)
        self.assertAlmostEqual(s._echelle(), 1.0, places=2)
        s.resize(4080, 1346)
        self.assertGreater(s._echelle(), 4.5, "la figure exportée garde l'échelle de l'écran")

    def test_les_chiffres_de_l_axe_gardent_leur_part_de_la_figure(self):
        """C'est la mesure qui compte : la hauteur des chiffres rapportée à celle de la figure
        doit être la même à l'écran et à l'export. Une taille en pixels ne dirait rien."""
        from PySide6.QtGui import QFontMetrics, QFont
        s = self._tracé()
        parts = []
        for largeur, hauteur in ((760, 250), (4080, 1346)):
            s.resize(largeur, hauteur)
            f = QFont(s.font())
            f.setPixelSize(max(9, int(round(12.0 * s._echelle()))))
            parts.append(QFontMetrics(f).height() / float(hauteur))
        self.assertAlmostEqual(parts[0], parts[1], delta=0.012,
                               msg="à l'écran %.4f de la hauteur, à l'export %.4f"
                                   % (parts[0], parts[1]))
        self.assertGreater(parts[1], 0.008, "les chiffres sont trop petits sur la figure")

    def test_les_raies_tombent_sur_leurs_graduations(self):
        """Les marges du calcul de position et celles du dessin doivent être les mêmes : sinon
        la figure se ment à elle-même."""
        s = self._tracé()
        for largeur in (760, 4080):
            s.resize(largeur, int(largeur * 0.33))
            s.poser_echelle(0.0, 12.0)
            # Le déplacement 0 est à droite, 12 à gauche : l'axe est inversé, comme un spectre.
            self.assertGreater(s._x(0.0), s._x(12.0))
            # Et les bornes tombent dans le cadre, marges comprises.
            self.assertGreater(s._x(12.0), 0)
            self.assertLess(s._x(0.0), largeur)

    def test_l_export_rend_une_image_non_vide(self):
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtGui import QImage, QPainter
        s = self._tracé()
        s.resize(2040, 673)
        img = QImage(s.width(), s.height(), QImage.Format_RGB32)
        img.fill(Qt.white)
        p = QPainter(img)
        try:
            s.render(p, QPoint(0, 0))
        finally:
            p.end()
        encre = sum(1 for y in range(0, s.height(), 7) for x in range(0, s.width(), 7)
                    if img.pixelColor(x, y).red() < 240)
        self.assertGreater(encre, 150, "la figure exportée est presque vide")


class UnResultatRmnSeRouvreEnEntier(unittest.TestCase):
    """« réouvrir le résultat marche pour le spectre mais pas pour le tableau ».

    `_remplir_les_infos` tenait `res["reference"]` pour un dictionnaire des écrans du TMS par
    noyau et appelait `.get("C")` dessus. Le moteur rend parfois un simple NOMBRE. Sur un tel
    résultat, la réouverture levait « 'float' object has no attribute 'get' » EN PLEIN MILIEU du
    remplissage : une réouverture à moitié faite, sans qu'on sache laquelle des deux moitiés est
    la bonne.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _rouvrir(self, reference):
        import json
        import os
        from lilian.chem.molecule import Atom, Bond, Molecule
        from lilian.ui.nmr_panel import NmrPanel
        m = Molecule()
        for el, xyz in (("C", (0, 0, 0)), ("C", (1.52, 0, 0)),
                        ("H", (-0.5, 0.9, 0)), ("H", (2.0, 0.9, 0))):
            m.atoms.append(Atom(el, *xyz))
        for a, b in ((0, 1), (0, 2), (1, 3)):
            m.bonds.append(Bond(a, b, 1))
        preds = [{"nucleus": "13C", "atom": 0, "hs": [], "atoms": [0], "shift": 15.6,
                  "sigma": 170.0, "n": 1, "r": 0, "sd": 0.1, "conf": "qm",
                  "polar": "", "polar_correction": 0.0},
                 {"nucleus": "1H", "atom": 2, "hs": [2], "atoms": [2], "shift": 0.86,
                  "sigma": 31.2, "n": 1, "r": 0, "sd": 0.02, "conf": "qm",
                  "polar": "", "polar_correction": 0.0}]
        d = tempfile.mkdtemp()
        json.dump({"ok": True, "preds": preds, "reference": reference,
                   "reference_how": "TMS", "weights": [1.0], "n_conf": 1, "n_kept": 1,
                   "notes": [], "level": "b3lyp/def2-svp", "solvent": "C-PCM / CDCl3",
                   "temperature": 298.15, "conformeres": [], "boltzmann_cut": 0.02, "dir": d},
                  open(os.path.join(d, "result.json"), "w"))
        w = NmrPanel(lambda: m, lambda: None, d)
        return w, w.restore({"kind": "nmr", "folder": d, "title": "RMN", "params": {}})

    def test_une_reference_en_nombre_ne_casse_plus_rien(self):
        """C'est la forme que rend le moteur, et celle qui échouait."""
        w, why = self._rouvrir(31.7)
        self.assertEqual(why, "", why[:300])
        self.assertEqual(w.table.rowCount(), 2, "le tableau des déplacements est vide")
        self.assertEqual(len(w._traces), 2)

    def test_une_reference_en_dictionnaire_marche_aussi(self):
        w, why = self._rouvrir({"C": 186.5, "H": 31.7})
        self.assertEqual(why, "")
        self.assertEqual(w.table.rowCount(), 2)

    def test_une_reference_absente_marche_aussi(self):
        w, why = self._rouvrir(None)
        self.assertEqual(why, "")
        self.assertEqual(w.table.rowCount(), 2)

    def test_le_tableau_et_le_spectre_vont_toujours_ensemble(self):
        """Ils viennent des MÊMES données : l'un sans l'autre signale un remplissage interrompu.
        C'est exactement le symptôme qu'a décrit l'utilisateur."""
        for ref in (31.7, {"C": 186.5, "H": 31.7}, None, "inattendu"):
            w, why = self._rouvrir(ref)
            self.assertEqual(why, "", "référence %r : %s" % (ref, why[:200]))
            self.assertTrue(bool(w.table.rowCount()) == bool(len(w._traces)),
                            "référence %r : tableau %d lignes, spectre %d tracés"
                            % (ref, w.table.rowCount(), len(w._traces)))


class LOngletScanNeReserveRienPourRien(unittest.TestCase):
    """« les proportions sont trop mauvaises, c'est inutilisable, on ne voit plus les options
    d'animation » et « on ne voit toujours pas le % d'avancement ».
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau(self):
        from lilian.ui.calc_panel import CalcPanel
        w = CalcPanel(lambda: None, lambda: None, tempfile.mkdtemp(), lambda *a, **k: None)
        w.resize(700, 820)
        w.show()
        w.tabs.setCurrentIndex(w.SCAN_TAB)
        for _ in range(3):
            self.app.processEvents()
        return w

    def test_replier_les_reglages_rend_vraiment_la_place(self):
        """MASQUER NE SUFFIT PAS. Mesure faite : la rangée des réglages gardait exactement
        207 pixels alors que tout son contenu était caché, et ne tombait à zéro qu'après une
        réactivation explicite du calque — la page étant dans une zone défilante, Qt ne
        repropage pas l'invalidation jusqu'au calque intérieur. Ces 207 pixels sont la bande
        vide au-dessus du graphe, prise sur le résultat qu'on vient regarder."""
        w = self._panneau()
        lay = w._scan_scroll.widget().layout()
        deplie = lay.itemAt(2).geometry().height()
        self.assertGreater(deplie, 80, "les réglages ne prennent déjà pas de place")
        w._show_scan_config(False)
        for _ in range(4):
            self.app.processEvents()
        replie = lay.itemAt(2).geometry().height()
        self.assertLess(replie, 12,
                        "la rangée garde %d px alors que tout y est masqué" % replie)

    def test_l_avancement_est_un_bandeau_minuscule_et_epingle(self):
        """Il était noyé dans un bloc contenant aussi un journal de 96 px : épingler le bloc
        épinglait le journal, et la barre — en haut du bloc — sortait tout de même de la
        fenêtre."""
        w = self._panneau()
        w._show_scan_config(False, en_cours=True)
        for _ in range(3):
            self.app.processEvents()

        def epingle(widget):
            p = widget.parent()
            while p is not None:
                if p is w._scan_scroll:
                    return False
                p = p.parent()
            return True
        self.assertTrue(epingle(w.scan_avancement), "l'avancement défile encore")
        self.assertLess(w.scan_avancement.sizeHint().height(), 40,
                        "le bandeau d'avancement est trop haut pour être toujours visible")
        self.assertFalse(epingle(w.scan_log),
                         "le journal est épinglé alors qu'il doit pouvoir s'étendre")

    def test_l_avancement_porte_bien_le_pourcentage_et_le_reste(self):
        w = self._panneau()
        w._show_scan_config(False, en_cours=True)
        w._progress(0.42, "image 13/30 — il reste environ 2 min 40 s")
        self.assertIn("13/30", w.scan_lbl.text())
        self.assertIn("min", w.scan_lbl.text())
        self.assertEqual(w.scan_bar.value(), 420)

    def test_les_commandes_d_animation_restent_hors_du_defilement(self):
        w = self._panneau()
        p = w.scan_slider.parent()
        dedans = False
        while p is not None:
            if p is w._scan_scroll:
                dedans = True
                break
            p = p.parent()
        self.assertFalse(dedans)

    def test_le_graphe_garde_son_plafond(self):
        w = self._panneau()
        self.assertLessEqual(w.scan_plot.maximumHeight(), 260)


if __name__ == "__main__":
    unittest.main()
