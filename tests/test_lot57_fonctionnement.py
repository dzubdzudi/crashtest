"""Lot 57 — des tests qui FONT MARCHER le logiciel, au lieu de relire son code.

POURQUOI CE FICHIER EXISTE À CÔTÉ DE `test_lot57.py`
----------------------------------------------------
Plusieurs tests du lot vérifient la présence d'une ligne dans un fichier source : c'est utile pour
empêcher le retour d'une forme fautive — `tabText(i) == "Résultats"`, par exemple — mais cela ne
prouve PAS que le logiciel marche. Un test qui lit du texte source passe encore quand la fonction
qu'il décrit n'est plus appelée par personne.

Les tests ci-dessous suivent donc les chemins réels : un calcul qui se termine, un double-clic sur
son résultat, une ligne écrite par un moteur, un clic de souris dans la vue 3D, une figure choisie
dans la liste. Quand ils passent, c'est le comportement qui est vérifié, et non sa description.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np                                                          # noqa: E402
from PySide6.QtCore import QPointF, QSettings, Qt                           # noqa: E402
from PySide6.QtGui import QImage, QMouseEvent                               # noqa: E402
from PySide6.QtWidgets import (QApplication, QInputDialog, QLabel,          # noqa: E402
                               QListWidgetItem, QMessageBox)

_app = QApplication.instance() or QApplication([])

from lilian import i18n, traduction                                         # noqa: E402
from lilian.chem import edit                                                # noqa: E402
from lilian.chem.molecule import Molecule                                   # noqa: E402

from test_lot56 import francais                                             # noqa: E402

traduction.installer(_app)


def tmp() -> Path:
    return Path(tempfile.mkdtemp())


class Anglais:
    """Pose la langue partout où elle est lue — i18n ET les réglages, que les fenêtres relisent."""

    @classmethod
    def setUpClass(cls):
        cls._avant = QSettings("Lilian", "Lilian").value("lang", "fr")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        QSettings("Lilian", "Lilian").setValue("lang", cls._avant or "fr")
        i18n.set_lang("fr")


class SansBoitesModales:
    """Intercepte les boîtes de dialogue et relève ce qu'elles disent.

    `exec()` attend un clic que personne ne donnera : une boîte oubliée arrête la suite sans
    message, et cela ressemble à un blocage du logiciel alors que c'est le test qui s'est piégé.
    Les intercepter permet au passage de VÉRIFIER ce qui a été dit.
    """

    def setUp(self):
        self.dits = []
        self._vrais = {n: getattr(QMessageBox, n) for n in ("information", "warning", "critical")}
        for n in self._vrais:
            setattr(QMessageBox, n,
                    staticmethod(lambda *a, _n=n, **k: self.dits.append((_n, str(a[2])[:160]))))

    def tearDown(self):
        for n, f in self._vrais.items():
            setattr(QMessageBox, n, f)


def fenetre_avec_projet():
    from lilian.ui.main_window import LilianProject, MainWindow
    w = MainWindow()
    w.mol.atoms.clear()
    w.mol.bonds.clear()
    w._set_project(LilianProject.create(str(tmp() / "essai.lilian")))
    return w


def fermer(w):
    w.a_des_modifications = lambda: False
    w.close()
    w.deleteLater()


# ===================================================================================================
class UnCalculVaJusquAuBoutEtSeRouvre(SansBoitesModales, unittest.TestCase):
    """Le chemin complet : le calcul se termine, s'inscrit, s'écrit, puis se rouvre.

    C'est le défaut que l'utilisateur a signalé avec une capture d'écran : son calcul xtb s'était
    bien terminé, et la réouverture répondait qu'il n'était probablement pas allé à son terme.
    """

    def test_de_la_fin_du_calcul_a_la_reouverture(self):
        w = fenetre_avec_projet()
        try:
            d = tmp()
            p = w.calc
            # Ce que fait le panneau quand un calcul aboutit, par son vrai chemin.
            p._last = {"folder": str(d), "code": "LIL1,XTB,GFN2,OPTFREQ,CHG:0",
                       "params": {"engine": "xtb", "task": "optfreq", "level": "--gfn 2"}}
            p.on_result = w._record_result
            p.t0 = 0.0
            p._finished({"kind": "freq", "E": -40.123456, "n_imag": 0, "converged": True,
                         "freqs": [100.0, 250.0], "coords": np.zeros((3, 3))})
            _app.processEvents()

            # 1. le calcul a laissé son résultat sur le disque
            self.assertTrue((d / "result.json").exists(),
                            "un calcul xtb terminé ne laisse pas de result.json")
            # 2. il figure dans la liste des résultats
            self.assertEqual(1, w.proj_panel.results.count())
            # 3. le double-clic le rouvre — sans message d'échec
            self.dits.clear()
            w.proj_panel._result_double(w.proj_panel.results.item(0))
            _app.processEvents()
            echecs = [t for _n, t in self.dits if "ne contient pas" in t or "cannot" in t.lower()]
            self.assertEqual([], echecs, "la réouverture a échoué : %s" % self.dits)
        finally:
            fermer(w)

    def test_le_message_d_echec_n_est_plus_du_charabia(self):
        """« le dossier existe mais ne artifact holds pas de fichier de résultat » : un morceau de
        traduction avait coupé une phrase qui n'avait rien à voir avec lui."""
        from lilian.ui.relire import lire_resultat
        i18n.set_lang("en")
        try:
            vide = tmp()
            res, pourquoi = lire_resultat({"folder": str(vide)})
            self.assertIsNone(res)
            self.assertNotIn("artifact holds", pourquoi)
        finally:
            i18n.set_lang("fr")

    def test_un_calcul_sans_dossier_ne_fait_pas_tomber_le_panneau(self):
        """L'enregistrement du résultat ne doit JAMAIS faire perdre un calcul."""
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(Molecule, lambda: None, tmp)
        try:
            p._last = {"folder": "", "code": "", "params": {}}
            p._ecrire_resultat({"E": -1.0})            # ne doit rien lever
            p._last = {"folder": "/dossier/qui/nexiste/pas", "code": "", "params": {}}
            p._ecrire_resultat({"E": -1.0})
        finally:
            p.deleteLater()


class LeRenommageSeVoitDansLaListe(unittest.TestCase):
    """Le bouton est cliqué pour de vrai, et c'est la LISTE qu'on regarde ensuite."""

    def test_le_bouton_renomme(self):
        w = fenetre_avec_projet()
        vrai = QInputDialog.getText
        QInputDialog.getText = staticmethod(lambda *a, **k: ("Eau — opt GFN2", True))
        try:
            w._record_result("qm", "xtb opt --gfn 2", {}, "r", "LIL1,XTB", str(tmp()))
            pp = w.proj_panel
            pp.results.setCurrentRow(0)
            _app.processEvents()
            avant = pp.results.item(0).text()
            pp.b_ren.click()
            _app.processEvents()
            apres = pp.results.item(0).text()
            self.assertNotEqual(avant, apres)
            self.assertIn("Eau — opt GFN2", apres)
        finally:
            QInputDialog.getText = vrai
            fermer(w)

    def test_le_nom_survit_au_rafraichissement(self):
        """Renommer doit écrire dans le PROJET, et non seulement dans la ligne affichée."""
        w = fenetre_avec_projet()
        vrai = QInputDialog.getText
        QInputDialog.getText = staticmethod(lambda *a, **k: ("Mon calcul", True))
        try:
            w._record_result("qm", "xtb opt", {}, "r", "LIL1,XTB", str(tmp()))
            pp = w.proj_panel
            pp.results.setCurrentRow(0)
            pp.b_ren.click()
            pp.refresh()
            _app.processEvents()
            self.assertIn("Mon calcul", pp.results.item(0).text())
        finally:
            QInputDialog.getText = vrai
            fermer(w)


class UneLigneDeMoteurArriveEnAnglais(Anglais, unittest.TestCase):
    """Le trajet réel d'un message : écrit en français par un moteur, lu en anglais à l'écran."""

    def test_par_le_panneau_quantique(self):
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(Molecule, lambda: None, tmp)
        try:
            p._append_log("recherche des points critiques")
            p._append_log("convergence obtenue avec --etemp 1000")
            texte = p.logbox.toPlainText()
            self.assertIn("searching for critical points", texte)
            self.assertIn("converged with --etemp 1000", texte)
            self.assertFalse(francais(texte), texte[:120])
        finally:
            p.deleteLater()

    def test_par_le_criblage(self):
        from lilian.ui.screening_window import ScreeningWindow, _tr_journal
        w = ScreeningWindow()
        try:
            ligne = _tr_journal("plus aucune molécule en course : on s'arrête ici")
            self.assertIn("no molecule left", ligne)
        finally:
            w.close()

    def test_les_messages_soudes_a_leurs_valeurs(self):
        """Ces messages étaient des f-strings : le texte fixe et les valeurs ne faisaient qu'un, et
        rien ne pouvait être traduit sans être recollé de travers."""
        from lilian.nmr.qmnmr import _tr as tr_nmr
        from lilian.screen.pipeline import _tr as tr_crib
        cas = [(tr_crib, "reprise : %d bloc(s) déjà faits, %d molécule(s) encore en course",
                (3, 12), ("resuming", "3", "12")),
               (tr_nmr, "conformère %d : échec (%s)", (2, "SCF"), ("conformer", "2", "SCF")),
               (tr_nmr, "conformère %d : optimisation non convergée", (4,), ("conformer", "4"))]
        for tr, modele, valeurs, attendus in cas:
            ligne = tr(modele) % valeurs
            self.assertFalse(francais(ligne), ligne)
            for a in attendus:
                self.assertIn(str(a), ligne, "la valeur %r est tombée en route : %r" % (a, ligne))

    def test_un_texte_inconnu_traverse_intact(self):
        """Un nom de molécule, un chemin, une valeur ne doivent jamais être touchés."""
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(Molecule, lambda: None, tmp)
        try:
            for s in ("C:/Users/Lilian/brouillons/éthanol.xyz", "2-méthylbutane  E = -40.123456"):
                p._append_log(s)
                self.assertIn(s, p.logbox.toPlainText())
        finally:
            p.deleteLater()


class LeRapportDIncidentEstLisiblePourQuiAide(Anglais, unittest.TestCase):
    """« les journaux/rapport de moteur sont encore en français »."""

    def test_il_est_entierement_en_anglais(self):
        from lilian import rapport as R
        txt = R.rapport_incident(trace="ValueError: essai",
                                 dernier={"engine": "xtb", "task": "optfreq",
                                          "code": "LIL1,XTB,GFN2,OPTFREQ"})
        mauvaises = [l for l in txt.splitlines() if francais(l)]
        self.assertEqual([], mauvaises, "lignes françaises : %s" % mauvaises[:3])

    def test_les_colonnes_restent_alignees(self):
        """Les libellés portaient leurs espaces d'alignement dans le texte même : traduits, ils
        n'ont plus la même longueur, et un rapport disloqué se lit mal — or c'est le seul texte
        que lira celui qui dépanne."""
        from lilian import rapport as R
        txt = R.rapport_incident(dernier={"engine": "xtb", "code": "LIL1,XTB"})

        def colonnes(lignes):
            """Les lignes à colonne sont celles dont le libellé est COMPLÉTÉ par des espaces : c'est
            ce bourrage, et lui seul, qui prétend tenir une colonne. Une phrase qui finit par deux
            points (« Expected executables: ») n'en tient aucune."""
            return {l.index(":") for l in lignes
                    if ":" in l and l[:l.index(":")].rstrip() and l[:l.index(":")].endswith("  ")}

        # On exige l'alignement DANS chaque bloc, et non à travers tout le rapport : les listes
        # indentées du diagnostic (« xtb / vina / smina ») tiennent légitimement leur propre
        # colonne, plus courte, et les mélanger ferait échouer un rapport pourtant bien formé.
        blocs, courant = [], []
        for l in txt.splitlines():
            if l.startswith(("-", "=")) or not l.strip():
                if courant:
                    blocs.append(courant)
                courant = []
            else:
                courant.append(l)
        if courant:
            blocs.append(courant)

        vus = 0
        for bloc in blocs:
            for groupe in ([l for l in bloc if not l.startswith(" ")],
                           [l for l in bloc if l.startswith(" ")]):
                c = colonnes(groupe)
                if c:
                    vus += 1
                    self.assertEqual(1, len(c), "colonnes disloquées dans %r : %s"
                                     % (groupe[0][:40], sorted(c)))
        self.assertGreater(vus, 3, "le rapport n'a presque plus de lignes à colonne")

    def test_il_ne_fuit_aucun_chemin_personnel(self):
        from lilian import rapport as R
        txt = R.rapport_incident(dernier={"dir": "/home/quelquun/prive/calculs/run42"})
        self.assertNotIn("quelquun", txt)
        self.assertIn("run42", txt, "le NOM du dossier doit rester, pour s'y retrouver")

    def test_il_porte_le_calcul_en_cours(self):
        """Un plantage arrive PENDANT un calcul : c'est le cas le plus fréquent."""
        from lilian import rapport as R
        txt = R.rapport_incident(dernier={"engine": "xtb", "code": "LIL1,XTB,GFN2,OPTTS"})
        self.assertIn("LIL1,XTB,GFN2,OPTTS", txt)


class LaSelectionEn3dSAbandonne(unittest.TestCase):
    """De vrais événements de souris, sur de vrais outils."""

    def _fenetre(self):
        w = fenetre_avec_projet()
        for k in range(3):
            edit.add_free_atom(w.mol, "C", (2.0 * k, 0, 0), 0, 0)
        w.view3d.resize(400, 300)
        return w

    @staticmethod
    def _clic_dans_le_vide(v, mod=Qt.NoModifier):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(398, 298),
                                          Qt.LeftButton, Qt.LeftButton, mod))

    def test_par_le_bouton_d_outil_de_la_barre(self):
        """On clique le BOUTON, comme l'utilisateur : si le bouton ne passait pas par `set_tool`,
        la correction ne servirait à rien et ce test le dirait."""
        w = self._fenetre()
        try:
            v = w.view3d
            v.set_tool("select")
            v.selected = {0, 1}
            self.assertIn("draw", v.tool_buttons, "l'outil Dessiner n'a pas de bouton")
            v.tool_buttons["draw"].click()
            _app.processEvents()
            self.assertEqual("draw", v.tool)
            self.assertEqual(set(), v.selected, "la sélection a survécu au changement d'outil")
        finally:
            fermer(w)

    def test_tous_les_outils_abandonnent_la_selection(self):
        w = self._fenetre()
        try:
            v = w.view3d
            for cle in ("nav", "draw", "erase", "move", "measure"):
                v.set_tool("select")
                v.selected = {0, 2}
                v.set_tool(cle)
                self.assertEqual(set(), v.selected, "l'outil « %s » garde la sélection" % cle)
        finally:
            fermer(w)

    def test_le_clic_dans_le_vide(self):
        w = self._fenetre()
        try:
            v = w.view3d
            for cle in ("nav", "draw", "move", "measure"):
                v.set_tool(cle)
                v.selected = {0, 1}
                self._clic_dans_le_vide(v)
                self.assertEqual(set(), v.selected, "l'outil « %s » garde la sélection" % cle)
        finally:
            fermer(w)

    def test_maj_ajoute_et_ne_defait_pas(self):
        w = self._fenetre()
        try:
            v = w.view3d
            v.set_tool("move")
            v.selected = {0, 1}
            self._clic_dans_le_vide(v, Qt.ShiftModifier)
            self.assertEqual({0, 1}, v.selected)
        finally:
            fermer(w)

    def test_un_clic_sur_un_atome_ne_le_deselectionne_pas(self):
        """La correction ne doit pas défaire ce qui marchait : cliquer un atome le sélectionne."""
        w = self._fenetre()
        try:
            import warnings
            v = w.view3d
            v.set_tool("select")
            v.selected = set()
            # On vise le centre, là où se trouve la molécule.
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                v.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress,
                                              QPointF(v.width() / 2, v.height() / 2),
                                              Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
            # Soit un atome a été pris, soit un rectangle de sélection a commencé : dans les deux
            # cas le clic a été TRAITÉ, et rien n'a été effacé par erreur.
            self.assertTrue(v.selected or v._drag == "band")
        finally:
            fermer(w)


class LeScanNeMontreQuUnJournal(unittest.TestCase):
    """La séquence réelle : on lance, on reçoit des lignes, le calcul finit."""

    def test_la_sequence_complete(self):
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(Molecule, lambda: None, tmp)
        try:
            p._give_room_to_results()
            p._show_scan_config(False)               # lancement
            p._append_log("optimisation initiale terminée ; distance 2.500 Å (imposée : 2.500 Å)")
            visibles = [not p.scan_run.isHidden(), not p._logw.isHidden()]
            self.assertEqual(1, sum(visibles), "deux journaux à l'écran pendant le scan")
            p._show_scan_config(False, en_cours=False)   # fin
            self.assertEqual(0, sum([not p.scan_run.isHidden(), not p._logw.isHidden()]),
                             "un journal reste après la fin du scan")
            self.assertFalse(p.b_scan_again.isHidden(),
                             "le bouton « Modifier la configuration » doit rester")
        finally:
            p.deleteLater()

    def test_rien_n_est_perdu(self):
        """Une seule vue est montrée, mais les deux reçoivent : basculer de l'une à l'autre ne doit
        pas faire apparaître un journal tronqué."""
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(Molecule, lambda: None, tmp)
        try:
            for i in range(5):
                p._append_log("ligne %d" % i)
            for vue in (p.logbox, p.scan_log):
                for i in range(5):
                    self.assertIn("ligne %d" % i, vue.toPlainText())
        finally:
            p.deleteLater()

    def test_les_graduations_de_l_abscisse(self):
        """Le cas exact de l'utilisateur : un scan de 2,5 à 1,5 Å ne donnait que trois traits."""
        from lilian.ui.calc_panel import pas_de_graduation
        pas = pas_de_graduation(2.5 - 1.5, cibles=7)
        self.assertGreaterEqual(int(1.0 / pas) + 1, 5)


class LaFigureChoisieEstCelleExpliquee(unittest.TestCase):
    """On remplit la liste comme le fait le logiciel, puis on demande la clé."""

    def _galerie_remplie(self, avec_interactif: bool):
        """Reproduit `_pose_changee` : deux entrées interactives en tête QUAND le travail de
        figures existe, puis les figures. C'est cette présence variable qui rendait le décalage
        intermittent — et donc si difficile à voir."""
        from lilian.ui.qtaimmm_window import ROLE_CLE, Gallery
        g = Gallery()
        if avec_interactif:
            for libelle in ("Graphe QTAIM en 3D (interactif)", "Cartes QTAIM pilotables (interactif)"):
                g.list_figs.addItem(QListWidgetItem(libelle))
        for libelle, cle in (("Carte de densité ρ", "densite"),
                             ("Carte du laplacien ∇²ρ", "laplacien"),
                             ("Diagramme NCI", "nci")):
            g.list_figs.addItem(QListWidgetItem(libelle))
            g.list_figs.item(g.list_figs.count() - 1).setData(ROLE_CLE, cle)
        return g

    def test_avec_les_entrees_interactives(self):
        g = self._galerie_remplie(True)
        try:
            for rang, attendu in ((2, "densite"), (3, "laplacien"), (4, "nci")):
                g.list_figs.setCurrentRow(rang)
                self.assertEqual(attendu, g._cle_courante(),
                                 "la ligne %d renvoie la clé d'une autre figure" % rang)
        finally:
            g.close()

    def test_sans_les_entrees_interactives(self):
        """Le décalage disparaissait quand le travail de figures manquait : c'est ce qui faisait
        croire à un hasard."""
        g = self._galerie_remplie(False)
        try:
            for rang, attendu in ((0, "densite"), (1, "laplacien"), (2, "nci")):
                g.list_figs.setCurrentRow(rang)
                self.assertEqual(attendu, g._cle_courante())
        finally:
            g.close()

    def test_une_entree_interactive_n_a_pas_de_cle(self):
        g = self._galerie_remplie(True)
        try:
            g.list_figs.setCurrentRow(0)
            self.assertEqual("", g._cle_courante())
        finally:
            g.close()

    def test_la_galerie_se_remplit_depuis_un_vrai_dossier(self):
        """Rouvrir une campagne relit les figures du disque, sans refaire l'analyse."""
        from lilian.ui.qtaimmm_window import Gallery
        d = tmp() / "campagne"
        for mol in ("aspirine", "ibuprofene"):
            for pose in ("pose_1", "pose_2"):
                s = d / mol / pose
                s.mkdir(parents=True)
                for fig in ("graphe", "nci"):
                    QImage(20, 15, QImage.Format_RGB32).save(str(s / ("%s.png" % fig)))
        g = Gallery()
        try:
            self.assertEqual(4, g.charger_dossier(d))
            self.assertEqual(4, g.list_poses.count())
        finally:
            g.close()


class LaFicheCouvreToutesLesFigures(Anglais, unittest.TestCase):

    def test_le_texte_contient_les_neuf(self):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        from lilian.ui.qtaimmm_window import AideFigures, aide_figure
        d = AideFigures(None, "nci")
        try:
            txt = d.findChild(QLabel).text()
            for k in OPTIONS_FIGURES:
                self.assertIn(aide_figure(k)[0], txt, "« %s » manque au texte" % k)
            self.assertFalse(francais(txt.replace("&nbsp;", " ")), "du français dans la fiche")
        finally:
            d.close()

    def test_le_bouton_l_ouvre(self):
        """On clique le bouton de la galerie, et c'est bien le texte complet qui s'ouvre."""
        from lilian.ui.qtaimmm_window import AideFigures, Gallery
        g = Gallery()
        ouvertes = []
        vrai = AideFigures.exec
        AideFigures.exec = lambda self: ouvertes.append(self.windowTitle())
        try:
            g._aide()
            self.assertEqual(["How to read these figures"], ouvertes)
        finally:
            AideFigures.exec = vrai
            g.close()


class LeDiagrammeNciEstPropre(unittest.TestCase):
    """On produit une vraie image et on regarde ses pixels."""

    @staticmethod
    def _image():
        rng = np.random.default_rng(1)
        n = 3000
        data = {"rho": rng.uniform(0.001, 0.05, n), "l2": rng.normal(0, 1, n),
                "s": rng.uniform(0, 2, n)}
        from lilian.dock.qtaimmm_figs import nci_diagram
        f = str(tmp() / "nci.png")
        nci_diagram(data, f)
        return QImage(f)

    def test_ni_quadrillage_ni_fond_teinte(self):
        from PySide6.QtGui import QColor
        im = self._image()
        self.assertGreater(im.width(), 100)
        quadrillage = sum(1 for y in range(80, im.height() - 120)
                          if QColor(im.pixel(im.width() // 2, y)).getRgb()[:3] == (228, 232, 240))
        self.assertEqual(0, quadrillage, "le quadrillage traverse encore le nuage")
        self.assertEqual((255, 255, 255), QColor(im.pixel(150, 95)).getRgb()[:3],
                         "le fond est encore teinté")

    def test_les_graduations_restent(self):
        """Retirer le quadrillage ne doit pas emporter l'échelle avec lui."""
        from PySide6.QtGui import QColor
        im = self._image()
        marques = sum(1 for x in range(60, im.width() - 60)
                      if QColor(im.pixel(x, im.height() - 118)).getRgb()[:3] != (255, 255, 255))
        self.assertGreater(marques, 0, "plus aucune graduation sur le cadre")


class LesCataloguesSontEnAnglais(Anglais, unittest.TestCase):
    """« les descriptions qui apparaissent en mettant le curseur sur un bouton — genre médicament »."""

    def test_bio(self):
        from PySide6.QtWidgets import QTreeWidget
        from lilian.ui.bio_dialog import BioDialog
        d = BioDialog()
        try:
            mauvais = []
            for tw in d.findChildren(QTreeWidget):
                for i in range(tw.topLevelItemCount()):
                    it = tw.topLevelItem(i)
                    if francais(it.text(0)):
                        mauvais.append(it.text(0))
                    for j in range(it.childCount()):
                        if francais(it.child(j).text(0)):
                            mauvais.append(it.child(j).text(0))
            self.assertEqual([], mauvais, "catégories françaises : %s" % mauvais[:4])
        finally:
            d.close()

    def test_air(self):
        from PySide6.QtWidgets import QCheckBox
        from lilian.ui.air_dialog import AirDialog
        d = AirDialog()
        try:
            mauvais = [c.text() for c in d.findChildren(QCheckBox) if francais(c.text())]
            self.assertEqual([], mauvais, "espèces françaises : %s" % mauvais[:4])
        finally:
            d.close()


class LeVerrouSeDitEnAnglais(Anglais, unittest.TestCase):
    """« quand on passe la géométrie verrouillée, c'est écrit en français »."""

    def test_en_3d(self):
        w = fenetre_avec_projet()
        try:
            edit.add_free_atom(w.mol, "C", (0, 0, 0), 0, 0)
            w.mol.set_locked(True)
            w.view3d.full_relax()
            self.assertTrue(w.view3d.status, "aucun message affiché")
            self.assertIn("locked", w.view3d.status)
            self.assertFalse(francais(w.view3d.status), w.view3d.status)
        finally:
            fermer(w)

    def test_en_2d(self):
        w = fenetre_avec_projet()
        try:
            w.view2d.say("Structure verrouillée (bouton « Verrouiller ») : déverrouille-la pour "
                         "la modifier.")
            self.assertIn("locked", w.view2d._say)
            self.assertFalse(francais(w.view2d._say), w.view2d._say)
        finally:
            fermer(w)


if __name__ == "__main__":
    unittest.main()
