# -*- coding: utf-8 -*-
"""Lot 99 — quand le logiciel dit oui et fait non.

Ce lot garde une famille de défauts que l'étape 90 a tous révélés ensemble : un réglage
accepté puis ramené en douce à l'ancienne borne, un résultat inscrit sans rien qui permette de
le retrouver, un indicateur présent mais hors de l'écran. Dans les trois cas l'interface
répondait correctement et le travail ne se faisait pas — la forme de défaut la plus coûteuse à
diagnostiquer, parce que rien ne proteste.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LesBornesDuChatSontUnSeulEndroit(unittest.TestCase):
    """« chaque fois que je veux augmenter la taille ça bloque à 200 px » et « augmenter le
    nombre au-delà de 8 ne change rien ».

    Les CONTRÔLES avaient été élargis à 1 000 et 20 ; les fonctions qui RELISENT la valeur
    bornaient encore à 200 et 8. La valeur saisie était donc bien enregistrée, puis rabotée à
    chaque lecture. Une borne écrite à deux endroits finit toujours par diverger, et rien ne
    le signale : c'est pourquoi elle n'est plus écrite qu'une fois.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def setUp(self):
        from lilian.ui import chat_fenetre as CF
        self.CF = CF
        self._taille = CF._reglages().value(CF.CLE_TAILLE, 80)
        self._nombre = CF.nombre()

    def tearDown(self):
        self.CF._reglages().setValue(self.CF.CLE_TAILLE, self._taille)
        self.CF.poser_nombre(self._nombre)

    def test_une_taille_demandee_est_une_taille_relue(self):
        for v in (150, 200, 201, 400, 1000):
            self.CF._reglages().setValue(self.CF.CLE_TAILLE, v)
            self.assertEqual(self.CF.taille(), v,
                             "taille %d enregistrée, %d relue" % (v, self.CF.taille()))

    def test_un_nombre_demande_est_un_nombre_relu(self):
        for n in (0, 3, 8, 9, 14, 20):
            self.CF.poser_nombre(n)
            self.assertEqual(self.CF.nombre(), n,
                             "nombre %d posé, %d relu" % (n, self.CF.nombre()))

    def test_au_dela_des_bornes_on_rabote_et_c_est_voulu(self):
        self.CF._reglages().setValue(self.CF.CLE_TAILLE, 5000)
        self.assertEqual(self.CF.taille(), self.CF.TAILLE_MAX)
        self.CF.poser_nombre(999)
        self.assertEqual(self.CF.nombre(), self.CF.NOMBRE_MAX)

    def test_les_controles_s_accordent_aux_bornes(self):
        """C'EST CE TEST QUI EMPÊCHE LE DÉFAUT DE REVENIR. Les deux valeurs viennent désormais
        de la même constante ; ce test vérifie que personne ne les a redissociées."""
        f = self.CF.FenetreReglageChat()
        self.assertEqual(f.taille.maximum(), self.CF.TAILLE_MAX)
        self.assertEqual(f.taille.minimum(), self.CF.TAILLE_MIN)
        self.assertEqual(f.nombre.maximum(), self.CF.NOMBRE_MAX)

    def test_aucune_borne_n_est_ecrite_en_clair_ailleurs(self):
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "chat_fenetre.py").read_text(encoding="utf-8")
        for fragment in ("min(200,", "min(8,", "setRange(0, 8)", "setRange(40, 200)"):
            self.assertNotIn(fragment, src,
                             "une ancienne borne est réapparue en clair : %s" % fragment)


class UnCalculRmnLaisseDeQuoiLeRouvrir(unittest.TestCase):
    """« ça rouvre toujours pas le calcul : ce résultat ne garde ni dossier ni code ».

    Le message disait exactement la vérité. Le panneau RMN inscrivait son résultat avec un
    dossier vide et un code vide : la liste recevait une entrée qui ne désignait aucun calcul.
    Les correctifs précédents portaient sur la LECTURE de ces données — justes, et sans objet,
    puisque rien n'était jamais écrit. On ne rouvre pas ce qu'on n'a pas noté.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau(self):
        from lilian.chem.molecule import Atom, Bond, Molecule
        from lilian.ui.nmr_panel import NmrPanel
        m = Molecule()
        for el, xyz in (("C", (0, 0, 0)), ("C", (1.52, 0, 0)), ("C", (2.1, 1.4, 0))):
            m.atoms.append(Atom(el, *xyz))
        m.bonds.append(Bond(0, 1, 1))
        m.bonds.append(Bond(1, 2, 1))
        self.vus = {}
        return NmrPanel(lambda: m, lambda: None, tempfile.mkdtemp(),
                        on_result=lambda r: self.vus.update(r))

    def _lancer_et_arreter(self, w):
        import time
        w.start()
        for _ in range(30):
            self.app.processEvents()
            time.sleep(0.01)
        w._stop()

    def test_un_code_de_reproductibilite_est_fabrique(self):
        """Obligation du projet : tout calcul en produit un. Elle était tenue par le panneau de
        calcul et pas par celui-ci — une règle tenue à un endroit sur deux ne tient pas."""
        w = self._panneau()
        self._lancer_et_arreter(w)
        code = (w._params or {}).get("code", "")
        self.assertTrue(code, "aucun code de reproductibilité n'a été fabriqué")
        from lilian.repro import code as repro
        decode = repro.decode(code)
        self.assertEqual(decode["task"], "nmr")
        self.assertEqual(decode["engine"], "PYSCF")

    def test_le_dossier_de_calcul_est_retenu(self):
        w = self._panneau()
        self._lancer_et_arreter(w)
        self.assertTrue(w._dossier, "aucun dossier de calcul n'a été retenu")
        self.assertTrue(Path(w._dossier).is_dir())

    def test_le_dossier_de_travail_marche_avec_un_chemin_comme_avec_une_fonction(self):
        """Les deux usages coexistent : la fenêtre principale passe une fonction, les essais un
        chemin. Écrire `self.workdir()` partout tombait sur le second."""
        w = self._panneau()
        chemin = tempfile.mkdtemp()
        w.workdir = chemin
        self.assertEqual(w._dossier_de_travail(), chemin)
        w.workdir = lambda: chemin
        self.assertEqual(w._dossier_de_travail(), chemin)

    def test_un_code_impossible_a_calculer_ne_bloque_pas_le_calcul(self):
        """Perdre un code vaut mieux que perdre un calcul — mais l'échec doit se voir."""
        w = self._panneau()
        w.get_mol = lambda: (_ for _ in ()).throw(RuntimeError("molécule indisponible"))
        try:
            w.start()
        except Exception:
            pass                       # l'absence de molécule est traitée ailleurs
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "nmr_panel.py").read_text(encoding="utf-8")
        self.assertIn("Code de reproductibilité non calculé",
                      src, "un échec de code disparaîtrait sans trace")


class LAxeDuSpectreSeLit(unittest.TestCase):
    """« faudrait ajouter davantage de graduations » : le pas valait 1 ppm quelle que soit
    l'étendue sous 100, donc trois repères seulement une fois resserré sur 0–2 ppm. On venait
    de gagner la résolution et l'on perdait la règle qui permet de la lire."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _tracé(self):
        from lilian.ui.nmr_dialog import StickPlot
        return StickPlot([], 0.0, 12.0)

    def test_toute_etendue_garde_entre_six_et_quinze_reperes(self):
        s = self._tracé()
        for lo, hi in ((0, 12), (0, 2), (0.8, 1.1), (0, 220), (100, 140), (0, 0.5),
                       (7.2, 7.4), (0, 1), (2.5, 3.0), (0, 500)):
            s.poser_echelle(lo, hi)
            grand, _petit = s._pas_de_graduation()
            n = int((hi - lo) / grand) + 1
            self.assertGreaterEqual(n, 6, "axe %g–%g : %d repères seulement" % (lo, hi, n))
            self.assertLessEqual(n, 15, "axe %g–%g : %d repères, c'est illisible" % (lo, hi, n))

    def test_le_pas_est_toujours_un_nombre_rond(self):
        """Une graduation à 0,17 ppm ne se lit pas."""
        import math
        s = self._tracé()
        for lo, hi in ((0, 12), (0, 2), (0.83, 1.07), (0, 220), (3.1, 7.9)):
            s.poser_echelle(lo, hi)
            grand, _ = s._pas_de_graduation()
            mantisse = grand / 10.0 ** math.floor(math.log10(grand))
            self.assertTrue(any(abs(mantisse - f) < 1e-6 for f in (1.0, 2.0, 5.0)),
                            "pas de %g ppm sur l'axe %g–%g" % (grand, lo, hi))

    def test_les_traits_secondaires_subdivisent_sans_reste(self):
        s = self._tracé()
        for lo, hi in ((0, 12), (0, 2), (0, 220), (1.2, 1.9)):
            s.poser_echelle(lo, hi)
            grand, petit = s._pas_de_graduation()
            n = grand / petit
            self.assertAlmostEqual(n, round(n), places=6,
                                   msg="%g ne divise pas %g en parts entières" % (petit, grand))

    def test_la_molette_et_le_glisse_ont_disparu(self):
        """« enlève le système de déplacement/mouvement en scrollant, c'est juste chiant ».
        La molette sert d'abord à faire défiler le panneau : un tracé qui la capture piège le
        geste le plus banal. Le cadrage se règle au chiffre, dans les champs d'intervalle."""
        from lilian.ui.nmr_dialog import StickPlot
        for methode in ("wheelEvent", "mouseMoveEvent", "mousePressEvent",
                        "mouseDoubleClickEvent"):
            self.assertNotIn(methode, StickPlot.__dict__,
                             "le tracé capture encore « %s »" % methode)

    def test_la_ligne_d_aide_a_disparu_avec_les_gestes(self):
        """Une aide qui décrit ce qui n'existe plus est pire que pas d'aide : elle fait
        chercher."""
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "nmr_panel.py").read_text(encoding="utf-8")
        self.assertNotIn('_tr("molette : zoomer', src)


class LesNomsDeMassifsNeSontPasDesNombres(unittest.TestCase):
    """« pour sept pics il y a marqué "sept" en français ».

    « sept » est l'abréviation conventionnelle de septuplet, et elle est la même en anglais.
    Elle a pourtant dû partir : au-dessus d'un massif, elle se lit d'abord comme le NOMBRE
    sept. Une étiquette juste mais ambiguë vaut moins qu'une étiquette sans ambiguïté.
    """

    def test_aucune_abreviation_ne_ressemble_a_un_nombre_ecrit(self):
        from lilian.nmr.multiplicite import ABREGES
        nombres = {"un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
                   "dix", "one", "two", "three", "four", "five", "six", "seven"}
        for n, a in ABREGES.items():
            self.assertNotIn(a.lower(), nombres,
                             "l'abréviation « %s » (%d raies) se lit comme un nombre" % (a, n))

    def test_les_sept_multiplicites_ont_encore_une_abreviation(self):
        from lilian.nmr.multiplicite import ABREGES, NOMS
        self.assertEqual(sorted(ABREGES), sorted(NOMS))
        self.assertEqual(len(set(ABREGES.values())), len(ABREGES),
                         "deux massifs portent la même abréviation")

    def test_les_noms_de_massifs_sont_traduits(self):
        """Ils étaient dessinés tels quels, donc en français, y compris en interface anglaise :
        ils ne passaient par aucun traducteur."""
        import lilian.i18n as i18n
        from lilian.traduction import tr_texte
        avant = i18n.lang()
        try:
            i18n.set_lang("en")
            for fr, en in (("singulet", "singlet"), ("doublet", "doublet"),
                           ("triplet", "triplet"), ("quadruplet", "quartet"),
                           ("quintuplet", "quintet"), ("sextuplet", "sextet"),
                           ("septuplet", "septet"), ("multiplet", "multiplet")):
                self.assertEqual(tr_texte(fr), en, "« %s » n'est pas traduit" % fr)
        finally:
            i18n.set_lang(avant)


class LeScanMontreCeQuiSePasse(unittest.TestCase):
    """« t'as enlevé le pourcentage d'avancement, le nombre d'images et le temps restant ».

    Rien n'avait été enlevé : la barre se trouvait dans la zone défilante, après un graphe et
    une surface d'énergie qui s'étirent tous les deux. Elle était donc poussée sous le bord au
    moment précis où l'on en a besoin — pendant que le calcul tourne. Un indicateur
    d'avancement qu'il faut aller chercher n'indique rien.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau(self):
        from lilian.ui.calc_panel import CalcPanel
        w = CalcPanel(lambda: None, lambda: None, tempfile.mkdtemp(), lambda *a, **k: None)
        w.pes_box.setVisible(True)
        w.scan_run.setVisible(True)
        w.scan_slider.setVisible(True)
        w.resize(520, 700)
        w.show()
        w.tabs.setCurrentIndex(w.SCAN_TAB)
        self.app.processEvents()
        return w

    def _dans_le_defilement(self, w, widget):
        p = widget.parent()
        while p is not None:
            if p is w._scan_scroll:
                return True
            p = p.parent()
        return False

    def test_l_avancement_ne_defile_pas(self):
        """L'AVANCEMENT A ÉTÉ SÉPARÉ DU JOURNAL DEPUIS, et ce test suit.

        Les deux ne faisaient qu'un : `scan_run` portait la barre, le pourcentage, puis un
        journal de quatre-vingt-seize pixels. Épingler ce bloc épinglait donc aussi le journal,
        et l'ensemble devenait assez haut pour que la barre — en haut du bloc — sorte malgré
        tout de la fenêtre. Ce sont deux choses de nature différente : l'une qu'on surveille,
        l'autre qu'on consulte. C'est désormais `scan_avancement` qui est épinglé, et le
        journal reste dans la page, où il a la place de s'étendre.
        """
        w = self._panneau()
        self.assertFalse(self._dans_le_defilement(w, w.scan_avancement),
                         "la barre d'avancement est dans la zone qui défile")

    def test_les_commandes_d_animation_ne_defilent_pas(self):
        w = self._panneau()
        self.assertFalse(self._dans_le_defilement(w, w.scan_slider))

    def test_l_avancement_affiche_bien_ce_qu_on_lui_donne(self):
        w = self._panneau()
        w._progress(0.42, "image 5/12 — il reste environ 3 min")
        self.assertIn("5/12", w.scan_lbl.text())
        self.assertEqual(w.scan_bar.value(), 420)

    def test_le_graphe_ne_peut_pas_avaler_la_page(self):
        """Le plafond posé à l'étape précédente valait 480 px, soit encore le double de ce
        qu'il faut : l'utilisateur ne voyait toujours rien dessous."""
        w = self._panneau()
        self.assertLessEqual(w.scan_plot.maximumHeight(), 260)
        self.assertGreaterEqual(w.scan_plot.maximumHeight(), 180)

    def test_le_lancement_du_calcul_ordinaire_reste_masque_sur_le_scan(self):
        w = self._panneau()
        self.assertFalse(w.launch.isVisible())
        w.tabs.setCurrentIndex(0)
        self.app.processEvents()
        self.assertTrue(w.launch.isVisible())


if __name__ == "__main__":
    unittest.main()
