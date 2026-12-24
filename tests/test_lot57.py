"""Lot 57 : « ça affiche en français puis ça switch en anglais, c'est n'importe quoi ».

LE DÉFAUT DE FOND
-----------------
Ce n'était pas un raté d'ici ou là, c'était le mécanisme même. Les fenêtres étaient traduites à
leur affichage, et une repasse toutes les neuf cents millisecondes rattrapait ce qui avait été
écrit depuis. Tout texte posé après l'ouverture — une étiquette d'état, un titre recalculé, une
cellule remplie après coup — apparaissait donc en français, restait ainsi jusqu'à une seconde,
puis changeait sous les yeux de l'utilisateur.

Repasser plus souvent aurait été le même défaut, plus rapide. La correction consiste à enrober les
méthodes de Qt qui posent du texte, de sorte qu'un texte français ne PUISSE PLUS être posé. Il n'y
a alors rien à rattraper : les tests ci-dessous n'appellent donc aucune fonction de traduction, et
c'est précisément ce qu'ils vérifient.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, Qt                                   # noqa: E402
from PySide6.QtGui import QAction, QStandardItem                           # noqa: E402
from PySide6.QtWidgets import (QApplication, QComboBox, QFormLayout, QLabel,  # noqa: E402
                               QMenu, QPushButton, QTabWidget, QTreeWidget,
                               QTreeWidgetItem, QWidget)

_app = QApplication.instance() or QApplication([])

from lilian import i18n, traduction                                        # noqa: E402
from lilian.chem.molecule import Molecule                                  # noqa: E402

from test_lot56 import francais                                            # noqa: E402

traduction.installer(_app)


class EnAnglais:
    """Pose la langue partout où elle est lue, et la rend ensuite."""

    @classmethod
    def setUpClass(cls):
        cls._avant = QSettings("Lilian", "Lilian").value("lang", "fr")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        QSettings("Lilian", "Lilian").setValue("lang", cls._avant or "fr")
        i18n.set_lang("fr")


class LeTexteEstAnglaisDesLaPose(EnAnglais, unittest.TestCase):
    """Aucun de ces tests n'appelle `traduire_widget` : c'est tout l'enjeu."""

    def test_le_constructeur(self):
        """`QLabel("Lancer")` écrit son texte en C++ sans passer par `setText`."""
        self.assertEqual("Run", QLabel("Lancer").text())
        self.assertEqual("Save", QPushButton("Enregistrer").text())
        self.assertEqual("Open", QAction("Ouvrir").text())

    def test_les_poseurs(self):
        b = QPushButton()
        b.setText("Enregistrer")
        b.setToolTip("Fermer le panneau")
        self.assertEqual("Save", b.text())
        self.assertEqual("Close the panel", b.toolTip())

    def test_les_listes_deroulantes(self):
        c = QComboBox()
        c.addItem("Grille (avant calcul)")
        c.addItems(["Opacité"])
        self.assertEqual("Grid (before the run)", c.itemText(0))
        self.assertEqual("Opacity", c.itemText(1))

    def test_les_onglets(self):
        t = QTabWidget()
        t.addTab(QWidget(), "Résultats")
        t.setTabText(0, "Fichier")
        self.assertEqual("File", t.tabText(0))

    def test_un_constructeur_qui_recoit_une_liste(self):
        """`QTreeWidgetItem(["Médicaments", ""])` pose ses colonnes d'un coup : c'est ainsi que
        sont bâtis les catalogues AIR et BIO, et ne traiter que les chaînes les laissait entiers
        en français."""
        it = QTreeWidgetItem(["Médicaments", ""])
        self.assertEqual("Drugs", it.text(0))

    def test_une_disposition_qui_fabrique_son_etiquette(self):
        """`QFormLayout.addRow("Opacité", w)` crée un QLabel en interne : le texte n'est posé par
        aucune méthode de widget."""
        w = QWidget()
        f = QFormLayout(w)
        champ = QPushButton()
        f.addRow("Opacité", champ)
        etiquette = f.labelForField(champ)
        self.assertIsNotNone(etiquette)
        self.assertEqual("Opacity", etiquette.text())

    def test_une_action_de_menu_avec_icone(self):
        """Le texte est en DEUXIÈME argument quand il y a une icône — c'est le cas de toute la
        barre de dessin, qui restait donc entièrement en français."""
        from lilian.ui.icons import icon
        m = QMenu()
        a = m.addAction(icon("arrow_fwd"), "Flèche de réaction  →")
        self.assertEqual("Reaction arrow  →", a.text())

    def test_une_entree_de_modele(self):
        """`QStandardItem` vit dans QtGui et n'est pas un widget : rien de l'enrobage des widgets
        ne le touche, et c'est lui qui porte les familles de fonctionnelles."""
        self.assertEqual("Wavefunction", QStandardItem("Fonction d'onde").text())

    def test_une_info_bulle_d_action(self):
        """QAction hérite de QObject, pas de QWidget : son `setToolTip` est à part."""
        a = QAction("x")
        a.setToolTip("Fermer le panneau")
        self.assertEqual("Close the panel", a.toolTip())

    def test_le_francais_traverse_intact(self):
        """La correspondance est EXACTE : un chemin, un nom de molécule, une valeur ne risquent
        rien. C'est la seule règle qui ne puisse pas abîmer ce qu'elle ne comprend pas."""
        for s in ("C:/Users/Lilian/brouillons/éthanol.xyz", "2-méthylbutane", "ma-def2-SVP",
                  "1HVR", "Benzène-1,2-diol"):
            self.assertEqual(s, QLabel(s).text())


class PlusAucunRattrapage(EnAnglais, unittest.TestCase):
    """La repasse périodique était la cause du clignotement : elle doit avoir disparu."""

    def test_la_minuterie_n_existe_plus(self):
        src = (RACINE / "lilian" / "traduction.py").read_text(encoding="utf-8")
        code = "\n".join(l.split("#")[0] for l in src.splitlines())
        self.assertNotIn("QTimer()", code, "une repasse périodique subsiste")
        self.assertNotIn("_MINUTERIE.start()", code)

    def test_les_panneaux_sont_anglais_sans_une_seule_passe(self):
        """Le vrai critère : ce que l'utilisateur voit au PREMIER affichage."""
        from lilian.ui.air_dialog import AirDialog
        from lilian.ui.bio_dialog import BioDialog
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.dock_panel import DockPanel
        from lilian.ui.engines_dialog import PanneauMoteurs
        from lilian.ui.info_dialog import InfoDialog
        from lilian.ui.md_panel import MdPanel
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        from lilian.ui.screening_window import ScreeningWindow

        mol = Molecule
        tmp = lambda: Path(tempfile.mkdtemp())            # noqa: E731
        fabriques = {
            "quantique": lambda: CalcPanel(mol, lambda: None, tmp),
            "docking": lambda: DockPanel(mol, lambda: None, tmp),
            "dynamique": lambda: MdPanel(mol, lambda: None, tmp),
            "RMN": lambda: NmrPanel(mol, lambda: None, tmp),
            "criblage": ScreeningWindow,
            "dock QTAIM/MM": QtaimMmWindow,
            "Info": InfoDialog,
            "moteurs": PanneauMoteurs,
            "catalogue AIR": AirDialog,
            "catalogue BIO": BioDialog,
        }
        for nom, fab in fabriques.items():
            w = fab()
            try:
                restes = self._restes(w)
            finally:
                w.close()
            self.assertEqual([], restes, "français affiché dans %s : %s" % (nom, restes[:3]))

    @staticmethod
    def _restes(racine) -> list:
        out = set()
        for c in [racine] + racine.findChildren(QWidget):
            for lire in ("text", "toolTip", "windowTitle", "placeholderText", "title"):
                f = getattr(c, lire, None)
                if callable(f):
                    try:
                        v = f()
                    except Exception:
                        continue
                    if francais(v):
                        out.add(v.strip()[:80])
            if isinstance(c, QComboBox):
                for i in range(c.count()):
                    if francais(c.itemText(i)):
                        out.add(c.itemText(i)[:80])
            if isinstance(c, QTabWidget):
                for i in range(c.count()):
                    if francais(c.tabText(i)):
                        out.add(c.tabText(i)[:80])
            if isinstance(c, QTreeWidget):
                for i in range(c.topLevelItemCount()):
                    it = c.topLevelItem(i)
                    if francais(it.text(0)):
                        out.add(it.text(0)[:80])
                    for j in range(it.childCount()):
                        if francais(it.child(j).text(0)):
                            out.add(it.child(j).text(0)[:80])
        for a in racine.findChildren(QAction):
            for lire in ("text", "toolTip"):
                v = getattr(a, lire)()
                if francais(v):
                    out.add(v.strip()[:80])
        return sorted(out)


class LesMorceauxNAbimentPlusLePropos(unittest.TestCase):
    """« ne artifact holds pas de fichier de résultat » : un morceau avait coupé une phrase."""

    def setUp(self):
        i18n.set_lang("en")

    def tearDown(self):
        i18n.set_lang("fr")

    def test_la_phrase_abimee_est_intacte(self):
        """Le morceau « contient » venait du tableau des moteurs. Il ne savait pas d'où venait le
        texte qu'il coupait, et il a transformé un message d'erreur en charabia."""
        s = "le dossier existe mais ne contient pas de fichier de résultat"
        self.assertNotIn("artifact holds", traduction.tr_texte(s))
        self.assertNotIn("artifact holds", traduction.tr_riche(s))

    def test_le_traducteur_d_interface_ignore_les_morceaux(self):
        """`tr_texte` ne traduit que sur correspondance exacte : c'est la seule règle qui ne puisse
        pas abîmer ce qu'elle ne comprend pas."""
        for s in ("une phrase qui contient un mot connu",
                  "C:/dossier/qui contient/des espaces.xyz",
                  "ce texte est disponible quelque part"):
            self.assertEqual(s, traduction.tr_texte(s))

    def test_plus_aucun_morceau_n_est_un_mot_courant(self):
        """Un morceau court fait de mots courants coupe n'importe quelle phrase."""
        from lilian.traduction_panneaux import MORCEAUX_JOURNAUX, MORCEAUX_PANNEAUX
        dangereux = {"contient", "et", "ou", "de", "la", "le", "les", "des", "est", "pour", "dans",
                     "conformère", "disponible", "indisponible", "instantané", "quelques"}
        # On ne dépouille QUE les espaces. « » et « » reste encadré de guillemets : il ne peut
        # pas couper une phrase quelconque, et le dépouiller de sa ponctuation le ferait passer
        # pour le mot « et », qui le pourrait.
        for d in (MORCEAUX_PANNEAUX, MORCEAUX_JOURNAUX):
            for k in d:
                self.assertNotIn(k.strip(), dangereux,
                                 "le morceau %r peut couper n'importe quelle phrase" % k)


class LaReouvertureDUnCalculXtb(unittest.TestCase):
    """« réouvrir ancien calcul ça marche pas (pourtant le calcul s'est bien terminé) »."""

    def test_tout_moteur_ecrit_son_resultat(self):
        """Seul PySCF écrivait `result.json` — son script de travail le produit lui-même. Tout
        calcul xtb, c'est-à-dire la plus grande partie de ce qu'on lance, n'en laissait aucun, et
        la réouverture répondait que le calcul n'était probablement pas allé à son terme. C'était
        faux, et c'est ce qui rendait le message si déroutant."""
        import json

        import numpy as np

        from lilian.ui.calc_panel import CalcPanel
        d = Path(tempfile.mkdtemp())
        p = CalcPanel(Molecule, lambda: None, lambda: d)
        try:
            p._last = {"folder": str(d), "code": "LIL1,XTB",
                       "params": {"engine": "xtb", "task": "optfreq"}}
            p._ecrire_resultat({"kind": "freq", "E": -12.3456, "n_imag": 0,
                                "coords": np.zeros((3, 3))})
            f = d / "result.json"
            self.assertTrue(f.exists(), "aucun result.json écrit pour un calcul xtb")
            self.assertEqual(-12.3456, json.loads(f.read_text(encoding="utf-8"))["E"])
        finally:
            p.deleteLater()

    def test_les_grosses_grilles_restent_dehors(self):
        """Une grille ESP pèse plusieurs mégaoctets et vit déjà à côté en `.npy` : ce qu'on garde
        ici, c'est le NOM de ces fichiers."""
        import numpy as np

        from lilian.ui.calc_panel import CalcPanel
        d = Path(tempfile.mkdtemp())
        p = CalcPanel(Molecule, lambda: None, lambda: d)
        try:
            p._last = {"folder": str(d), "code": "", "params": {}}
            p._ecrire_resultat({"E": -1.0, "esp": {"pot_file": "esp_pot.npy"},
                                "grille": np.zeros((150, 150, 150))})
            txt = (d / "result.json").read_text(encoding="utf-8")
            self.assertIn("esp_pot.npy", txt)
            self.assertLess(len(txt), 20000, "le fichier emporte une grille entière")
        finally:
            p.deleteLater()

    def test_le_resultat_se_relit(self):
        import numpy as np

        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.relire import lire_resultat
        d = Path(tempfile.mkdtemp())
        p = CalcPanel(Molecule, lambda: None, lambda: d)
        try:
            p._last = {"folder": str(d), "code": "", "params": {}}
            p._ecrire_resultat({"kind": "opt", "E": -7.5, "coords": np.zeros((2, 3))})
            res, pourquoi = lire_resultat({"folder": str(d)})
            self.assertIsNotNone(res, pourquoi)
            self.assertEqual(-7.5, res["E"])
        finally:
            p.deleteLater()

    def test_un_resultat_pyscf_n_est_pas_ecrase(self):
        """PySCF écrit le sien, plus complet : on ne passe pas par-dessus."""
        from lilian.ui.calc_panel import CalcPanel
        d = Path(tempfile.mkdtemp())
        (d / "result.json").write_text('{"E": -99.0, "source": "pyscf"}', encoding="utf-8")
        p = CalcPanel(Molecule, lambda: None, lambda: d)
        try:
            p._last = {"folder": str(d), "code": "", "params": {}}
            p._ecrire_resultat({"E": -1.0})
            import json
            self.assertEqual(-99.0, json.loads((d / "result.json").read_text())["E"])
        finally:
            p.deleteLater()


class LeBoutonRenommer(unittest.TestCase):
    """« on n'a toujours pas de bouton pour renommer un result »."""

    def test_il_existe_et_suit_la_selection(self):
        """F2 et le clic droit existaient : un raccourci qu'on ne connaît pas et un menu qu'on
        n'ouvre pas sont invisibles."""
        from lilian.ui.main_window import LilianProject, MainWindow
        w = MainWindow()
        w._set_project(LilianProject.create(str(Path(tempfile.mkdtemp()) / "e.lilian")))
        try:
            pp = w.proj_panel
            self.assertFalse(pp.b_ren.isEnabled(), "actif sans résultat choisi")
            d = Path(tempfile.mkdtemp())
            (d / "result.json").write_text("{}", encoding="utf-8")
            w._record_result("qm", "xtb opt", {}, "r", "LIL1,XTB", str(d))
            pp.results.setCurrentRow(0)
            _app.processEvents()
            self.assertTrue(pp.b_ren.isEnabled())
            self.assertTrue(pp.b_open.isEnabled())
        finally:
            w.a_des_modifications = lambda: False
            w.close()

    def test_il_renomme_vraiment(self):
        from PySide6.QtWidgets import QInputDialog

        from lilian.ui.main_window import LilianProject, MainWindow
        w = MainWindow()
        w._set_project(LilianProject.create(str(Path(tempfile.mkdtemp()) / "e.lilian")))
        vrai = QInputDialog.getText
        QInputDialog.getText = staticmethod(lambda *a, **k: ("Eau — opt GFN2", True))
        try:
            w._record_result("qm", "xtb opt", {}, "r", "LIL1,XTB",
                             str(Path(tempfile.mkdtemp())))
            pp = w.proj_panel
            pp.results.setCurrentRow(0)
            pp.b_ren.click()
            self.assertIn("Eau — opt GFN2", pp.results.item(0).text())
        finally:
            QInputDialog.getText = vrai
            w.a_des_modifications = lambda: False
            w.close()


class LeScan(unittest.TestCase):
    """« pendant le scan on voit toujours deux journaux et le log du bas reste à la fin »."""

    def _panneau(self):
        from lilian.ui.calc_panel import CalcPanel
        return CalcPanel(Molecule, lambda: None, lambda: Path(tempfile.mkdtemp()))

    def test_un_seul_journal_a_l_ecran(self):
        p = self._panneau()
        try:
            p._give_room_to_results()
            self.assertFalse(p._logw.isHidden(), "après un calcul ordinaire, le journal du bas est là")
            p._show_scan_config(False)
            self.assertFalse(p.scan_run.isHidden(), "le journal du scan doit être visible")
            self.assertTrue(p._logw.isHidden(), "les deux journaux sont affichés en même temps")
            p._show_scan_config(False, en_cours=False)
            self.assertTrue(p.scan_run.isHidden(), "le journal du scan reste après la fin")
            self.assertTrue(p._logw.isHidden(), "le journal du bas reste après la fin")
            self.assertFalse(p.b_scan_again.isHidden(), "le bouton Modifier doit rester")
        finally:
            p.deleteLater()

    def test_les_deux_vues_recoivent_tout(self):
        """Une seule est montrée, mais les deux reçoivent : basculer de l'une à l'autre ne doit
        pas faire apparaître un journal tronqué."""
        p = self._panneau()
        try:
            p._append_log("une ligne")
            self.assertIn("une ligne", p.logbox.toPlainText())
            self.assertIn("une ligne", p.scan_log.toPlainText())
        finally:
            p.deleteLater()

    def test_les_couples_sont_traduits(self):
        """« scan ya marqué couple bleu »."""
        i18n.set_lang("en")
        try:
            self.assertEqual("BLUE pair", traduction.tr_texte("Couple BLEU"))
            self.assertEqual("RED pair", traduction.tr_texte("Couple ROUGE"))
        finally:
            i18n.set_lang("fr")


class La3d(unittest.TestCase):
    """« cliquer dans le vide déselectionne, pareil pour changement d'onglet »."""

    def _fenetre(self):
        from lilian.chem import edit
        from lilian.ui.main_window import MainWindow
        # `MainWindow` relit la langue dans QSettings à sa construction : la poser dans `i18n`
        # seulement la ferait remettre au français, et le test mesurerait autre chose.
        QSettings("Lilian", "Lilian").setValue("lang", i18n.lang())
        w = MainWindow()
        w.mol.atoms.clear()
        w.mol.bonds.clear()
        for k in range(3):
            edit.add_free_atom(w.mol, "C", (2.0 * k, 0, 0), 0, 0)
        w.view3d.resize(400, 300)
        return w

    @staticmethod
    def _clic(v, mod=Qt.NoModifier):
        import warnings

        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QMouseEvent
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            v.mousePressEvent(QMouseEvent(QMouseEvent.MouseButtonPress, QPointF(398, 298),
                                          Qt.LeftButton, Qt.LeftButton, mod))

    def test_le_changement_d_outil_abandonne_la_selection(self):
        w = self._fenetre()
        try:
            w.view3d.set_tool("select")
            w.view3d.selected = {0, 1}
            w.view3d.set_tool("move")
            self.assertEqual(set(), w.view3d.selected)
        finally:
            w.a_des_modifications = lambda: False
            w.close()

    def test_un_clic_dans_le_vide_abandonne_la_selection(self):
        w = self._fenetre()
        try:
            w.view3d.set_tool("move")
            w.view3d.selected = {0, 1}
            self._clic(w.view3d)
            self.assertEqual(set(), w.view3d.selected)
        finally:
            w.a_des_modifications = lambda: False
            w.close()

    def test_maj_garde_la_selection(self):
        """Maj est le geste qui AJOUTE à une sélection : il ne doit pas la défaire."""
        w = self._fenetre()
        try:
            w.view3d.set_tool("move")
            w.view3d.selected = {0, 1}
            self._clic(w.view3d, Qt.ShiftModifier)
            self.assertEqual({0, 1}, w.view3d.selected)
        finally:
            w.a_des_modifications = lambda: False
            w.close()

    def test_les_messages_d_etat_sont_traduits(self):
        """`say` range le texte dans une variable qui est PEINTE : aucun widget ne le porte."""
        i18n.set_lang("en")
        w = self._fenetre()
        try:
            w.mol.set_locked(True)
            w.view3d.full_relax()
            self.assertFalse(francais(w.view3d.status), w.view3d.status)
            self.assertIn("locked", w.view3d.status)
        finally:
            i18n.set_lang("fr")
            QSettings("Lilian", "Lilian").setValue("lang", "fr")
            w.a_des_modifications = lambda: False
            w.close()


class LeDiagrammeNci(unittest.TestCase):
    """« NCI enlève le petit quadrillage en fond »."""

    def test_plus_de_quadrillage(self):
        import numpy as np
        from PySide6.QtGui import QColor, QImage

        from lilian.dock.qtaimmm_figs import nci_diagram
        rng = np.random.default_rng(1)
        n = 3000
        data = {"rho": rng.uniform(0.001, 0.05, n), "l2": rng.normal(0, 1, n),
                "s": rng.uniform(0, 2, n)}
        f = str(Path(tempfile.mkdtemp()) / "nci.png")
        nci_diagram(data, f)
        im = QImage(f)
        gris = sum(1 for y in range(80, im.height() - 120)
                   if QColor(im.pixel(im.width() // 2, y)).getRgb()[:3] == (228, 232, 240))
        self.assertEqual(0, gris, "le quadrillage traverse encore le nuage")

    def test_le_fond_reste_blanc(self):
        import numpy as np
        from PySide6.QtGui import QColor, QImage

        from lilian.dock.qtaimmm_figs import nci_diagram
        rng = np.random.default_rng(2)
        n = 2000
        data = {"rho": rng.uniform(0.001, 0.05, n), "l2": rng.normal(0, 1, n),
                "s": rng.uniform(0, 2, n)}
        f = str(Path(tempfile.mkdtemp()) / "nci.png")
        nci_diagram(data, f)
        self.assertEqual((255, 255, 255),
                         QColor(QImage(f).pixel(150, 95)).getRgb()[:3])


class LaFicheDesFigures(unittest.TestCase):
    """« c'est quand je clique sur density map que j'ai l'info pour NCI »."""

    def test_la_cle_est_rangee_dans_l_element(self):
        """Elle était DÉDUITE DU RANG de la ligne. Or la liste commence par deux entrées
        interactives quand le travail de figures existe : le rang était décalé de deux, et le
        décalage dépendait de cette présence, ce qui le rendait intermittent."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        code = "\n".join(l.split("#")[0] for l in src.splitlines())
        self.assertIn("ROLE_CLE", code)
        self.assertIn("it.setData(ROLE_CLE, key)", code)
        self.assertNotIn("noms[j] if j < len(noms)", code,
                         "la clé est encore déduite du rang de la ligne")

    def test_elle_est_lue_sur_l_element(self):
        from PySide6.QtWidgets import QListWidgetItem

        from lilian.ui.qtaimmm_window import ROLE_CLE, Gallery
        g = Gallery()
        try:
            # Deux entrées interactives, puis deux figures : c'est la disposition qui décalait tout.
            for libelle, cle in (("Graphe QTAIM en 3D (interactif)", None),
                                 ("Cartes QTAIM pilotables (interactif)", None),
                                 ("Carte de densité ρ", "densite"),
                                 ("Diagramme NCI", "nci")):
                g.list_figs.addItem(QListWidgetItem(libelle))
                if cle:
                    g.list_figs.item(g.list_figs.count() - 1).setData(ROLE_CLE, cle)
            g.list_figs.setCurrentRow(2)
            self.assertEqual("densite", g._cle_courante(),
                             "la carte de densité renvoie la clé d'une autre figure")
            g.list_figs.setCurrentRow(3)
            self.assertEqual("nci", g._cle_courante())
        finally:
            g.close()

    def test_un_seul_texte_pour_toutes_les_figures(self):
        """Une fiche par figure obligeait à ouvrir, lire, fermer, changer, rouvrir — neuf fois,
        pour comparer deux cartes qu'on regarde côte à côte."""
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        from lilian.ui.qtaimmm_window import AideFigures, aide_figure
        i18n.set_lang("en")
        try:
            d = AideFigures(None, "nci")
            txt = d.findChild(QLabel).text()
            for k in OPTIONS_FIGURES:
                self.assertIn(aide_figure(k)[0], txt, "la figure « %s » manque au texte" % k)
            self.assertEqual("How to read these figures", d.windowTitle())
            d.close()
        finally:
            i18n.set_lang("fr")

    def test_le_bouton_est_au_pluriel(self):
        from lilian.ui.qtaimmm_window import Gallery
        i18n.set_lang("en")
        try:
            g = Gallery()
            self.assertEqual("How to read these figures", g.b_aide.text())
            g.close()
        finally:
            i18n.set_lang("fr")


class LesOngletsNeSeCherchentPlusParLeurNom(unittest.TestCase):
    """Un effet de bord de la traduction à la source, et une leçon."""

    def test_le_panneau_quantique_se_batit_en_anglais(self):
        """`tabText(i) == "Résultats"` ne pouvait marcher qu'en français, et rien ne le disait :
        en anglais la recherche ne trouvait rien et la construction s'arrêtait net. Un widget, lui,
        ne change pas de nom avec la langue."""
        from lilian.ui.calc_panel import CalcPanel
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        try:
            p = CalcPanel(Molecule, lambda: None, lambda: Path(tempfile.mkdtemp()))
            self.assertEqual(6, len(p._result_tabs))
            self.assertEqual(0, p._wait_tab)
            self.assertEqual("Results", p.tabs.tabText(p._wait_tab))
            p.deleteLater()
        finally:
            i18n.set_lang("fr")
            QSettings("Lilian", "Lilian").setValue("lang", "fr")

    def test_aucun_onglet_n_est_cherche_par_son_libelle(self):
        for f in sorted((RACINE / "lilian" / "ui").rglob("*.py")):
            code = "\n".join(l.split("#")[0] for l in f.read_text(encoding="utf-8").splitlines())
            for m in re.finditer(r"tabText\([^)]*\)\s*(?:==|in)\s*[\(\[]?\"", code):
                self.fail("%s cherche un onglet par son libellé (ligne %d)"
                          % (f.name, code[:m.start()].count("\n") + 1))


if __name__ == "__main__":
    unittest.main()
