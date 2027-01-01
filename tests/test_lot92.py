"""Lot 92 — grand ménage de langue, et les cinq défauts signalés sur le criblage.

Ce lot répond à une question posée par l'utilisateur : « cherche comment cette erreur a été oubliée
pour retrouver les autres du même type ». La réponse tient en une ligne : le contrôle de langue ne
reconnaissait le français qu'à ses ACCENTS et à une trentaine de mots. « Copier le tableau »,
« H sur carbone » et « 78,08 % (air sec) » n'ont pas un seul accent — ils passaient pour de
l'anglais. Deux cent quatre-vingt-neuf textes se cachaient derrière ce trou.

Les tests ci-dessous gardent les deux moitiés du correctif : le vocabulaire élargi et la
typographie française, puis chacun des cinq défauts de la fenêtre de criblage.
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tools"))


def _appli():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LeDetecteurVoitLeFrancaisSansAccent(unittest.TestCase):
    """Le trou par lequel 289 textes sont passés : l'absence d'accent valait absolution."""

    @classmethod
    def setUpClass(cls):
        import francais_non_traduits as D
        cls.D = D

    def test_phrases_sans_un_seul_accent_reconnues(self):
        for s in ("Copier le tableau", "H sur carbone", "Ouvrir cette chaine",
                  "Choisis une pose dans le tableau du docking"):
            self.assertFalse(bool(self.D.ACCENT.search(s)), "%r ne porte pas d'accent" % s)
            self.assertTrue(bool(self.D.FR_SANS_ACCENT.search(s)) or bool(self.D.TYPO_FR.search(s)),
                            "%r doit être reconnu comme français" % s)

    def test_virgule_decimale(self):
        """« 78,08 % » est français ; « 78.08 % » est anglais. Rien d'autre ne les distingue."""
        self.assertTrue(self.D.TYPO_FR.search("78,08 % (air sec)"))
        self.assertFalse(self.D.TYPO_FR.search("78.08 % (dry air)"))

    def test_espace_avant_les_deux_points(self):
        self.assertTrue(self.D.TYPO_FR.search("calcule : masse"))
        self.assertFalse(self.D.TYPO_FR.search("computes: mass"))

    def test_une_feuille_de_style_n_est_pas_une_phrase(self):
        """Sinon la règle de typographie noie les vraies fautes sous du CSS."""
        self.assertTrue(self.D.est_du_css("color: rgb(10,20,30); font-weight: bold;"))
        self.assertFalse(self.D.est_du_css("Chaîne reconstruite : 7 brique(s)."))

    def test_le_controle_complet_reste_garde_ailleurs(self):
        """Le zéro lui-même est vérifié par `test_lot82`, qui lance l'outil en sous-processus.
        Ici on garde seulement les RÈGLES, parce que c'est leur faiblesse qui a laissé passer
        deux cent quatre-vingt-neuf textes, pas l'outil."""
        self.assertTrue(hasattr(self.D, "TYPO_FR"))
        self.assertGreater(len(self.D.FR_SANS_ACCENT.pattern), 2000,
                           "le vocabulaire sans accent doit rester large : c'est lui qui a manqué")


class ChaquePieceDuCriblageEstTraduite(unittest.TestCase):
    """Les trois modules nommés par l'utilisateur, vérifiés chaîne par chaîne."""

    @classmethod
    def setUpClass(cls):
        import lilian.i18n as i18n
        from lilian.traduction import tr_texte
        cls.depart = i18n.lang()
        cls.i18n = i18n
        cls.tr = staticmethod(tr_texte)
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        cls.i18n.set_lang(cls.depart)

    def test_air_sec(self):
        for fr, en in (("78,08 % (air sec)", "78.08 % (dry air)"),
                       ("Dioxyde de carbone", "Carbon dioxide"),
                       ("Protoxyde d'azote", "Nitrous oxide")):
            self.assertEqual(self.tr(fr), en)

    def test_noms_de_la_bibliotheque_bio(self):
        for fr, en in (("Acide muramique", "Muramic acid"),
                       ("acide sialique", "sialic acid"),
                       ("sels biliaires", "bile salts"),
                       ("huile de ricin", "castor oil")):
            self.assertEqual(self.tr(fr), en)

    def test_briques_de_criblage(self):
        for fr, en in (("calcule :", "computes:"), ("filtre :", "filters:"),
                       ("sels, doublons, formes", "salts, duplicates, forms"),
                       ("Meilleur score (kcal/mol)", "Best score (kcal/mol)")):
            self.assertEqual(self.tr(fr), en)

    def test_une_mesure_traduite_prend_le_point_decimal(self):
        """« 78,08 % » doit devenir « 78.08 % », pas rester « 78,08 % ».

        Le test ne porte QUE sur les chaînes qui sont une mesure — un nombre suivi d'une unité.
        La virgule n'est pas toujours décimale : elle sépare les locants d'un nom chimique
        (« Acide 2,4-diaminobutyrique ») et les milliers en anglais (« 1,100 compounds »). Une
        règle aveugle sur la virgule déclarerait ces deux cas fautifs, à tort.
        """
        import importlib
        import re
        from lilian import traduction_panneaux
        MESURE = re.compile(r"^[≈~<>\s]*\d+(?:[.,]\d+)?\s*(%|ppm|Å|s|nm|eV|kcal/mol|kJ/mol|u\.a\.)\b")
        tables = [("traduction", importlib.import_module("lilian.traduction").FR_EN)]
        for tb in traduction_panneaux.TOUS:
            if isinstance(tb, dict):
                tables.append((getattr(tb, "__name__", "?"), tb))
        fautes = []
        for nom, table in tables:
            for fr, en in table.items():
                if not (isinstance(fr, str) and isinstance(en, str)):
                    continue
                if MESURE.match(fr) and re.search(r"\d,\d", fr) and re.search(r"\d,\d", en):
                    fautes.append("%s : %r -> %r" % (nom, fr, en))
        self.assertEqual(fautes, [], "mesure dont la virgule décimale survit en anglais :\n  "
                         + "\n  ".join(fautes))


class LesCinqDefautsDuCriblage(unittest.TestCase):
    """Un test par défaut signalé, nommé comme l'utilisateur l'a décrit."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()

    def _fenetre(self):
        import tempfile
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow(None, lambda: tempfile.mkdtemp())
        w.show()
        for _ in range(4):
            self.app.processEvents()
        return w

    def test_le_tri_vient_apres_le_docking(self):
        """« ya le tri des best N selon le score de dock AVANT l'étape du dock »."""
        w = self._fenetre()
        for i in range(w.preset.count()):
            kinds = w.preset.itemData(i)
            if kinds and "dock" in kinds and "rank" in kinds:
                self.assertLess(kinds.index("dock"), kinds.index("rank"),
                                "on ne trie pas sur un score qui n'est pas encore calculé")
        w.close()

    def test_une_brique_tiree_bouge_seule(self):
        """« si on bouge un bloc, bah il bouge et seulement lui »."""
        from lilian.ui.blueprint import BlueprintCanvas
        c = BlueprintCanvas()
        c.set_blocks([{"kind": "csv", "pos": [0, 0]}, {"kind": "rank", "pos": [400, 0]},
                      {"kind": "dock", "pos": [800, 0]}], 0, [("0", "1"), ("1", "2")])
        self.assertEqual(c.drag_group(0), [0], "aucune autre brique ne suit, fil ou pas")
        self.assertEqual(c.drag_group(1), [1])

    def test_le_code_se_copie_et_se_relit(self):
        """« quand on affiche le code de reproductibilité on peut pas le copier »
        et « option pour afficher chaine de calcul en rentrant un code »."""
        from PySide6.QtWidgets import QApplication
        from lilian.ui.screening_window import FenetreCode
        w = self._fenetre()
        w.preset.setCurrentIndex(2)
        for _ in range(4):
            self.app.processEvents()
        code = w._code()
        d = FenetreCode(w, code, w._relire_un_code)
        self.assertTrue(d.champ.isReadOnly())
        d._copier()
        self.assertEqual(QApplication.clipboard().text(), code, "le bouton doit mettre le code au presse-papiers")
        # et l'aller-retour reconstruit la même chaîne
        avant = [b["kind"] for b in w.chain]
        w.chain = []
        w._relire_un_code(code)
        self.assertEqual([b["kind"] for b in w.chain], avant)
        self.assertEqual(w._code(), code, "le code d'une chaîne relue doit être le code de départ")
        w.close()

    def test_un_code_etranger_est_refuse_sans_casser_la_chaine(self):
        from lilian.ui.screening_window import FenetreCode
        w = self._fenetre()
        w.preset.setCurrentIndex(2)
        for _ in range(4):
            self.app.processEvents()
        avant = [b["kind"] for b in w.chain]
        d = FenetreCode(w, w._code(), w._relire_un_code)
        d.saisie.setText("n'importe quoi")
        d._ouvrir()
        self.assertIn("rejected", d.etat.text().lower() + d.etat.text())
        self.assertEqual([b["kind"] for b in w.chain], avant, "un code refusé ne touche pas à la chaîne")
        w.close()

    def test_le_diagramme_d_interactions_se_retrecit(self):
        """« fais en sorte qu'on puisse réduire sa taille surtout sa largeur »."""
        from lilian.ui.interactions_view import InteractionsView
        v = InteractionsView()
        v.show()
        for _ in range(4):
            self.app.processEvents()
        self.assertLess(v.minimumSizeHint().width(), 420,
                        "la rangée de cases ne doit plus imposer sa largeur à la fenêtre")
        v.close()


class LaRangeeEnrouleeNePrendPasLaSommeDesLargeurs(unittest.TestCase):
    """Le cœur du correctif de largeur : une QHBoxLayout prend la SOMME, celle-ci prend le MAXIMUM."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()

    def test_largeur_minimale_et_hauteur_selon_la_largeur(self):
        from PySide6.QtWidgets import QCheckBox, QWidget
        from lilian.ui.enrouler import Enrouler
        hote = QWidget()
        lay = Enrouler(hote)
        cases = [QCheckBox("Liaison hydrogène %d" % i) for i in range(8)]
        for c in cases:
            lay.addWidget(c)
        hote.show()
        self.app.processEvents()
        somme = sum(c.sizeHint().width() for c in cases)
        self.assertLess(lay.minimumSize().width(), somme / 3,
                        "la largeur minimale doit être celle du plus large, pas leur somme")
        self.assertTrue(lay.hasHeightForWidth())
        self.assertGreater(lay.heightForWidth(300), lay.heightForWidth(900),
                           "plus c'est étroit, plus il y a de lignes")


class LaCouleurDesLignesSuitLaLangue(unittest.TestCase):
    """Défaut créé par la traduction elle-même : le préfixe était comparé en français."""

    def test_le_prefixe_est_celui_de_la_langue_affichee(self):
        import lilian.i18n as i18n
        from lilian.ui.blueprint import _tr
        depart = i18n.lang()
        try:
            i18n.set_lang("en")
            self.assertTrue(_tr("calcule :").startswith("computes"))
            self.assertTrue("computes:".startswith(_tr("calcule :").split()[0]))
            i18n.set_lang("fr")
            self.assertTrue("calcule : masse".startswith(_tr("calcule :").split()[0]))
        finally:
            i18n.set_lang(depart)


if __name__ == "__main__":
    unittest.main()
