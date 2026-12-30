# -*- coding: utf-8 -*-
"""Lot 87 — ce qui a été signalé le 29 décembre au soir.

Un plantage, un geste inversé, un bouton dangereux, des orbitales qui traversent les atomes, des
fréquences abandonnées en silence, des liaisons figées pendant l'animation, une règle muette — et
une famille entière de textes français que le contrôle déclarait traduits sans que rien ne les
traduise jamais.
"""
import os
import pathlib
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _en():
    """Passe l'interface en anglais et rend de quoi la remettre."""
    import lilian.i18n as i18n
    import lilian.traduction as TR
    avant = i18n.lang()
    i18n.set_lang("en")
    TR.installer(_app())
    return avant


def _detecteur(test):
    """Charge le détecteur de français en lui rendant la langue qu'il a trouvée.

    LE CHARGER CHANGE L'ÉTAT DU PAQUET : pour comparer un texte à sa traduction, le script passe
    l'interface en anglais, et il n'a aucune raison de la remettre — c'est un outil, pas un test.
    Chargé depuis une suite, il laissait donc l'anglais derrière lui, et un test postérieur qui
    attendait « Masse molaire » lisait « Molecular weight ». Il a fallu le chercher, alors que
    chaque test pris seul passait : c'est exactement le genre d'échec qui fait douter du code
    plutôt que de la suite.
    """
    import contextlib
    import importlib.util
    import io
    import lilian.i18n as i18n
    avant = i18n.lang()
    test.addCleanup(lambda: i18n.set_lang(avant))
    racine = pathlib.Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "detecteur_sous_essai", racine / "tools" / "francais_non_traduits.py")
    det = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(det)
    return det


# =====================================================================================
#  Le plantage de la musique
# =====================================================================================
class LaMusiqueDemarreVraiment(unittest.TestCase):
    """`QSoundEffect.Infinite` est un MEMBRE D'ÉNUMÉRATION, pas un entier.

    Le nom se lit comme une constante et `setLoopCount` veut un nombre : la première mise en
    marche levait donc une TypeError. Mes essais éprouvaient tout ce qui entoure cette ligne —
    le réglage, le choix du fichier, la synthèse — sans jamais l'exécuter.
    """

    def test_la_preparation_du_son_ne_leve_rien(self):
        _app()
        from lilian import ambiance
        from lilian.ui.musique import Ambiance
        d = pathlib.Path(tempfile.mkdtemp())
        a = Ambiance()
        self.assertTrue(a._preparer(str(ambiance.rendre(d / "essai.wav"))),
                        "la préparation du son a échoué : %s" % a.souci())
        self.assertEqual(a.effet.loopCount(), -2, "la boucle n'est pas infinie")

    def test_le_nombre_de_tours_est_un_entier(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/musique.py", "_preparer")
        self.assertIn("int(QSoundEffect.Infinite.value)", src,
                      "l'énumération est repassée telle quelle à une méthode qui veut un entier")


# =====================================================================================
#  Le pincement
# =====================================================================================
class LePincementNEstJamaisInverse(unittest.TestCase):
    """Le réglage d'inversion porte sur le DÉFILEMENT, dont le sens est affaire de goût.

    Écarter les doigts agrandit, partout et dans tous les logiciels : personne n'attend autre
    chose. Faire passer les deux gestes par le même réglage revenait à promettre à l'utilisateur
    de choisir le sens de son défilement et à lui retourner son pincement par la même occasion.
    """

    @staticmethod
    def _molette(dy, ctrl):
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtCore import QPoint, QPointF, Qt
        return QWheelEvent(QPointF(0, 0), QPointF(0, 0), QPoint(0, 0), QPoint(0, dy),
                           Qt.NoButton, Qt.ControlModifier if ctrl else Qt.NoModifier,
                           Qt.NoScrollPhase, False)

    def setUp(self):
        _app()

    def test_doigts_ecartes_agrandit(self):
        from lilian.ui import zoom as Z
        self.assertGreater(Z.delta_zoom(self._molette(120, True)), 0)

    def test_doigts_serres_rapetisse(self):
        from lilian.ui import zoom as Z
        self.assertLess(Z.delta_zoom(self._molette(-120, True)), 0)

    def test_le_reglage_du_defilement_ne_touche_pas_au_pincement(self):
        from lilian.ui import zoom as Z
        avant = Z.inverse()
        try:
            for sens in (True, False):
                Z.poser(sens)
                self.assertGreater(Z.delta_zoom(self._molette(120, True)), 0,
                                   "le pincement suit le réglage du défilement (inverse=%s)" % sens)
        finally:
            Z.poser(avant)

    def test_le_defilement_lui_suit_bien_le_reglage(self):
        """Sans quoi on aurait « corrigé » le pincement en cassant le réglage qu'il offre."""
        from lilian.ui import zoom as Z
        avant = Z.inverse()
        try:
            Z.poser(True)
            a = Z.delta_zoom(self._molette(120, False))
            Z.poser(False)
            b = Z.delta_zoom(self._molette(120, False))
            self.assertLess(a * b, 0, "le réglage d'inversion ne fait plus rien")
        finally:
            Z.poser(avant)


# =====================================================================================
#  La session qu'on supprime d'un doigt qui ripe
# =====================================================================================
class SupprimerUneSessionDemandeUneIntention(unittest.TestCase):
    """La corbeille était à trois pixels du crayon, sur une ligne qu'on clique pour changer de
    session. Un doigt qui ripe, et c'est une session entière qui part — sans retour."""

    def test_la_ligne_ne_porte_plus_de_corbeille(self):
        _app()
        from PySide6.QtWidgets import QToolButton
        from lilian.ui.project_panel import SessionRow
        appels = []
        r = SessionRow("Session 1", lambda: None, lambda: appels.append(1))
        self.addCleanup(r.deleteLater)
        libelles = [b.text() for b in r.findChildren(QToolButton)]
        self.assertNotIn("🗑", libelles, "la corbeille est toujours sur la ligne")
        self.assertIn("✎", libelles, "le renommage a disparu avec elle")

    def test_la_suppression_reste_possible_et_previent(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/project_panel.py", "_demander_la_suppression")
        self.assertIn("seront perdus", src, "on ne dit pas ce qu'on perd")
        self.assertIn("self.on_delete()", src, "la suppression n'est plus atteignable")
        menu = corps_de("lilian/ui/project_panel.py", "contextMenuEvent")
        self.assertIn("_demander_la_suppression", menu,
                      "le clic droit ne mène plus à la suppression")


# =====================================================================================
#  Les atomes cachent les orbitales
# =====================================================================================
class LesAtomesCachentLesOrbitales(unittest.TestCase):
    """Le chemin de la carte graphique recevait les atomes comme occulteurs ; celui du processeur
    ne les a jamais reçus — et c'est celui qu'emploie une machine sans carte dédiée.

    Un commentaire affirmait pourtant qu'il partageait « un seul tampon de profondeur ». C'était
    faux, et cette phrase a sans doute découragé d'aller y voir.
    """

    def test_la_carte_d_occultation_reconstruit_la_demi_sphere(self):
        from lilian.ui import raster
        # Une boule de rayon 1 (repère molécule) vue sur 20 pixels, centre à la profondeur 0.
        carte = raster.carte_d_occultation(np.array([[50.0, 50.0, 20.0, 0.0, 1.0]]), 100, 100)
        self.assertIsNotNone(carte)
        self.assertAlmostEqual(float(carte[50, 50]), 1.0, places=6)      # sommet de la sphère
        self.assertAlmostEqual(float(carte[50, 70]), 0.0, places=6)      # silhouette
        self.assertEqual(float(carte[5, 5]), -np.inf)                    # hors de la boule

    def test_un_disque_plat_ne_suffirait_pas(self):
        """La moitié AVANT de la boule est plus proche que son centre : un disque plat laisserait
        passer tout ce qui la traverse, et l'atome paraîtrait transparent."""
        from lilian.ui import raster
        carte = raster.carte_d_occultation(np.array([[50.0, 50.0, 20.0, 0.0, 1.0]]), 100, 100)
        self.assertGreater(float(carte[50, 50]), 0.5,
                           "l'occulteur est posé à la profondeur du centre, pas de la surface")

    def test_un_fragment_derriere_un_atome_est_jete(self):
        from lilian.ui import raster
        tri = np.array([[[10.0, 10.0], [40.0, 10.0], [25.0, 40.0]]], np.float32)
        maille = {"screen": tri, "depth": np.full((1, 3), -5.0, np.float32),
                  "shade": np.ones((1, 3), np.float32), "color": np.array([1.0, 0.2, 0.2]),
                  "alpha": 255, "cull": False}
        sans = raster.rasterize([maille], 60, 60)
        self.assertIsNotNone(sans, "le cas d'épreuve ne dessine rien")
        # Une boule large, DEVANT (profondeur plus grande), couvrant tout le triangle.
        occ = np.array([[25.0, 25.0, 40.0, 0.0, 1.0]])
        avec = raster.rasterize([maille], 60, 60, occulteurs=occ)
        self.assertTrue(avec is None or int(np.asarray(avec)[:, :, 3].sum()) == 0,
                        "la surface se dessine encore par-dessus l'atome qui la cache")

    def test_un_fragment_devant_l_atome_reste(self):
        from lilian.ui import raster
        tri = np.array([[[10.0, 10.0], [40.0, 10.0], [25.0, 40.0]]], np.float32)
        maille = {"screen": tri, "depth": np.full((1, 3), 9.0, np.float32),
                  "shade": np.ones((1, 3), np.float32), "color": np.array([1.0, 0.2, 0.2]),
                  "alpha": 255, "cull": False}
        occ = np.array([[25.0, 25.0, 40.0, 0.0, 1.0]])
        avec = raster.rasterize([maille], 60, 60, occulteurs=occ)
        self.assertIsNotNone(avec, "une surface placée DEVANT l'atome a été jetée")
        self.assertGreater(int(np.asarray(avec)[:, :, 3].sum()), 0)

    def test_le_rendu_logiciel_recoit_les_occulteurs(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/view3d.py", "_draw_meshes")
        self.assertIn("occulteurs=", src,
                      "le rastériseur du processeur ne reçoit toujours pas les atomes")

    def test_l_image_gardee_depend_des_positions_atomiques(self):
        """Sinon l'orbitale d'une image serait découpée par la molécule de la précédente."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/view3d.py", "_draw_meshes")
        self.assertIn("empreinte", src, "la clé du cache ignore les atomes")


# =====================================================================================
#  Les fréquences abandonnées
# =====================================================================================
class LesFrequencesNeSontPlusAbandonnees(unittest.TestCase):
    """L'ordre des tests décidait silencieusement de ce qui serait calculé.

    La règle qui ramène les mots-clés à une tâche examinait « esp » avant « freq » : cocher
    optimisation, fréquences et ESP donnait `esp_opt`. On lançait un hessien, on attendait, et il
    n'y avait pas de spectre — sans le moindre message.
    """

    def test_les_trois_mots_cles_donnent_les_trois_calculs(self):
        from lilian.qm.catalog import resolve_task
        self.assertEqual(resolve_task({"opt", "freq", "esp"}), "esp_optfreq")

    def test_les_combinaisons_voisines_ne_changent_pas(self):
        from lilian.qm.catalog import resolve_task
        self.assertEqual(resolve_task({"opt", "esp"}), "esp_opt")
        self.assertEqual(resolve_task({"opt", "freq"}), "optfreq")
        self.assertEqual(resolve_task({"esp"}), "esp")

    def test_la_tache_sait_refaire_ses_mots_cles(self):
        """Rejouer un code suppose de remettre l'interface dans l'état qui PRODUIT la tâche."""
        from lilian.qm.catalog import resolve_task, MOTS_CLES_PAR_TACHE
        self.assertIn("esp_optfreq", MOTS_CLES_PAR_TACHE)
        self.assertEqual(resolve_task(MOTS_CLES_PAR_TACHE["esp_optfreq"]), "esp_optfreq")

    def test_le_moteur_semi_empirique_connait_la_tache(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "run_current")
        self.assertIn('"esp_optfreq"', src,
                      "xtb ne sait pas faire la tâche que la règle lui demande désormais")

    def test_la_tache_composee_optimise_une_seule_fois(self):
        """La géométrie sort déjà optimisée du calcul de fréquences : la refaire serait payer
        deux fois la même chose."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/qm/tasks.py", "xtb_esp_freq")
        self.assertIn("preopt=False", src, "la carte ESP réoptimise une géométrie déjà optimisée")
        self.assertIn("xtb_freq", src)

    def test_un_echec_de_la_carte_ne_jette_pas_les_frequences(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/qm/tasks.py", "xtb_esp_freq")
        self.assertIn("esp_error", src,
                      "une carte ratée emporterait le hessien, qui est pourtant bon")


# =====================================================================================
#  Les liaisons pendant un chemin
# =====================================================================================
class LesLiaisonsSuiventLaReaction(unittest.TestCase):
    """« ya liaison C=C qui devient C-C et une C-N devenant C=N, c'est ultra intéressant
    chimiquement mais visuellement on voit toujours le même ordre qu'au début »."""

    def _vue(self):
        from PySide6.QtGui import QColor
        from lilian.ui.view3d import View3D
        _app()
        v = View3D(QColor(255, 255, 255))
        self.addCleanup(v.deleteLater)
        return v

    @staticmethod
    def _deux_carbones(d0=1.34, ordre=2):
        from lilian.chem.molecule import Molecule, Bond
        m = Molecule()
        m.add_atom("C", 0, 0, 0)
        m.add_atom("C", d0, 0, 0)
        m.bonds = [Bond(0, 1, ordre)]
        return m

    def _ordre_a(self, v, m, d):
        xyz = np.array([[0.0, 0, 0], [d, 0, 0]])
        v.show_frame(xyz)
        return [b.order for b in v._bond_list(m, xyz)]

    def test_une_double_qui_s_allonge_devient_simple(self):
        v, m = self._vue(), self._deux_carbones()
        v.set_molecule(m)
        v.dynamic_bonds = True
        v.poser_reference(np.array([[0.0, 0, 0], [1.34, 0, 0]]))
        self.assertEqual(self._ordre_a(v, m, 1.54), [1])

    def test_une_simple_qui_se_raccourcit_devient_double(self):
        v, m = self._vue(), self._deux_carbones(1.54, 1)
        v.set_molecule(m)
        v.dynamic_bonds = True
        v.poser_reference(np.array([[0.0, 0, 0], [1.54, 0, 0]]))
        self.assertEqual(self._ordre_a(v, m, 1.34), [2])

    def test_une_liaison_qui_n_a_pas_bouge_garde_son_ordre(self):
        """Déduire l'ordre de la seule longueur redessinerait un benzène en simples et doubles
        alternées dès la première image — un changement que la chimie ne demande pas."""
        v, m = self._vue(), self._deux_carbones(1.39, 4)      # 4 : aromatique
        v.set_molecule(m)
        v.dynamic_bonds = True
        v.poser_reference(np.array([[0.0, 0, 0], [1.39, 0, 0]]))
        self.assertEqual(self._ordre_a(v, m, 1.40), [4],
                         "une liaison immobile a été redessinée")

    def test_le_curseur_a_la_main_adapte_aussi_les_liaisons(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "_scan_pick")
        self.assertIn("dynamic_bonds = True", src,
                      "en poussant le curseur on voit la géométrie finale avec les liaisons du début")
        self.assertIn("poser_reference", src)

    def test_l_arret_de_l_animation_ne_refige_pas_les_liaisons(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "_scan_stop_play")
        self.assertNotIn("dynamic_bonds = False", src,
                         "s'arrêter pour regarder de près remet les liaisons du départ")


# =====================================================================================
#  La règle
# =====================================================================================
class LaRegleMesureCeQuOnLuiDonne(unittest.TestCase):
    """Le choix des atomes d'un scan à deux couples laissait la série ROUGE active : tout ce
    qu'on mesurait ensuite partait dans une série dont le texte n'était jamais écrit."""

    def _vue(self):
        from PySide6.QtGui import QColor
        from lilian.ui.view3d import View3D
        from lilian.chem.molecule import Molecule, Bond
        _app()
        v = View3D(QColor(255, 255, 255))
        self.addCleanup(v.deleteLater)
        m = Molecule()
        for x in (0, 1.5, 3.0, 4.5):
            m.add_atom("C", x, 0, 0)
        m.bonds = [Bond(0, 1, 1), Bond(1, 2, 1), Bond(2, 3, 1)]
        v.set_molecule(m)
        v.set_tool("measure")
        return v, m

    def test_la_serie_rouge_affiche_sa_mesure(self):
        v, _m = self._vue()
        v.measure_ids, v.measure_ids2 = [], [2, 3]
        self.assertIn("C3", v._measure_text(), "la série rouge mesure en silence")

    def test_les_deux_series_s_affichent_ensemble(self):
        v, _m = self._vue()
        v.measure_ids, v.measure_ids2 = [0, 1], [2, 3]
        texte = v._measure_text()
        self.assertIn("C1", texte)
        self.assertIn("C3", texte)

    def test_la_regle_marche_sur_une_structure_verrouillee(self):
        v, m = self._vue()
        m.set_locked(True)
        v.measure_ids = [0, 1]
        self.assertIn("1.500", v._measure_text())

    def test_le_choix_des_atomes_rend_la_serie_bleue(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "run_scan")
        self.assertIn("measure_slot = 0", src,
                      "la règle reste sur le couple rouge après un scan à deux couples")


# =====================================================================================
#  Les textes qu'aucun traducteur n'atteignait
# =====================================================================================
class LesTextesPeintsSontTraduits(unittest.TestCase):
    """SIXIÈME FAMILLE. Le traducteur parcourt les widgets et remplace leur propriété de texte ;
    un texte dessiné n'est la propriété de personne. Sa traduction existait, vérifiée, et rien ne
    l'appliquait — et le contrôle, lui, se déclarait satisfait."""

    def test_un_texte_peint_passe_en_anglais(self):
        avant = _en()
        try:
            from lilian.ui import cartoon, interactions_view
            self.assertEqual(
                cartoon._tr("Aucune protéine chargée.\nLance un docking : la cible s'affiche ici."),
                "No protein loaded.\nRun a docking: the target appears here.")
            self.assertIn("No interaction", interactions_view._tr(
                "Aucune interaction à afficher.\nLance un docking puis choisis une pose."))
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_le_detecteur_exige_l_enrobage(self):
        det = _detecteur(self)
        self.assertTrue(hasattr(det, "textes_peints"),
                        "le détecteur ne regarde pas les textes dessinés")

    def test_un_nom_d_etat_n_est_pas_un_libelle(self):
        """`self._drag == "tourner"` est un mot français qui ne s'affiche jamais ; « tout » et
        « rien » sont des libellés de bouton. Les deux sont en minuscules et sans accent."""
        det = _detecteur(self)
        compares = det._mots_compares_partout()
        self.assertIn("tourner", compares, "les noms d'état ne sont pas relevés")
        # « tout » est les DEUX À LA FOIS : un mode de carte (`genre == "tout"`) et le libellé
        # d'un bouton du criblage. L'exclusion globale le faisait donc taire partout — et c'est
        # précisément ce bouton-là qui a été signalé en français. Ce qui le sauve, c'est d'être
        # rangé dans un tuple d'affichage, ce qu'un nom d'état ne fait jamais.
        self.assertIn("tout", compares)
        ranges = det._mots_ranges_pour_affichage(
            __import__("ast").parse('for t, c, v in (("tout", 0, True), ("rien", 0, False)): pass'))
        self.assertIn("tout", ranges, "un libellé rangé dans un tuple n'est pas rattrapé")
        etat = det._mots_ranges_pour_affichage(
            __import__("ast").parse('if mode in ("glisser", "tourner"): pass'))
        self.assertEqual(etat, set(), "un tuple de comparaison est pris pour un tuple d'affichage")


class UnBoutonRaccourciResteTraduisible(unittest.TestCase):
    """SEPTIÈME FAMILLE : un widget qui TRANSFORME son texte se rend introuvable.

    Ce bouton n'affiche pas son libellé mais sa version raccourcie — « Affiner autour du m… » —
    qui ne figure dans aucune table. La recherche échouait, et il restait en français dans une
    interface anglaise alors que sa traduction existait à quelques lignes de là.
    """

    def test_le_libelle_est_traduit_avant_d_etre_raccourci(self):
        app = _app()
        avant = _en()
        try:
            from lilian.ui.calc_panel import BoutonEtroit
            b = BoutonEtroit("Affiner autour du maximum")
            b.setToolTip("Affiner autour du maximum")
            self.addCleanup(b.deleteLater)
            b.resize(400, 24)
            b._ajuster()
            app.processEvents()
            self.assertEqual(b.text(), "Refine around the maximum")
            b.resize(80, 24)
            b._ajuster()
            app.processEvents()
            self.assertTrue(b.text().startswith("Refine"),
                            "raccourci à partir du français : %r" % b.text())
            self.assertTrue(b.text() != "Refine around the maximum", "rien n'a été raccourci")
            self.assertIn("Refine around the maximum", b.toolTip(),
                          "le libellé entier n'est plus lisible une fois le bouton étroit")
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_un_redimensionnement_declenche_le_reajustement(self):
        """Sans quoi le test ci-dessus passerait sur une méthode que Qt n'appelle jamais."""
        from tests.aide_inspecteur import corps_de
        self.assertIn("_ajuster()", corps_de("lilian/ui/calc_panel.py", "resizeEvent"))



class UnTexteAssembleEstTraduitEnEntier(unittest.TestCase):
    """Un fragment traduit noyé dans une chaîne assemblée reste en français, table ou pas : le
    traducteur ne reconnaît que des chaînes ENTIÈRES."""

    def test_le_message_d_ajout_est_un_gabarit(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/view2d.py", "_add_bio")
        self.assertIn('_tr("Ajouté : %s")', src,
                      "le message est encore assemblé morceau par morceau")

    def test_le_gabarit_passe_en_anglais(self):
        avant = _en()
        try:
            from lilian.traduction import tr_texte
            self.assertEqual(tr_texte("Ajouté : %s") % "glycine", "Added: glycine")
            self.assertEqual(tr_texte("⚠ %s échangeable") % "OH", "⚠ OH exchangeable")
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)


# =====================================================================================
#  Le redocking
# =====================================================================================
class L_ecartAvecHydrogenesEstExplique(unittest.TestCase):
    """Un tiret muet ne dit pas pourquoi. L'écart avec hydrogènes manque le plus souvent parce que
    le ligand du cristal n'en porte pas — la diffraction ne les voit pas."""

    def test_le_calcul_rend_une_raison(self):
        import ast as A
        import re
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "dock" / "worker_src.py").read_text(encoding="utf-8")
        i = src.index("def rmsd_poses")
        bloc = src[i:i + 2200]
        self.assertIn("with_h_note", bloc, "aucune raison n'accompagne l'absence de valeur")
        self.assertIn("absents du ", bloc,
                      "le cas le plus fréquent — pas d'hydrogènes dans le cristal — n'est pas dit")

    def test_l_interface_montre_la_raison(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/dock_panel.py", "_finished")
        self.assertIn("rmsd_h_note", src, "la raison est calculée puis jetée")


class LaCaseUnSeulGrapheSuitLeResultat(unittest.TestCase):
    """Elle était masquée à la configuration, jamais sur l'écran de résultat."""

    def test_la_visibilite_depend_des_series_affichees(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "afficher_resultat")
        self.assertIn("chk_fusion.setVisible(len(self.scan_plot._spans()) > 1)", src,
                      "la case reste visible sur un graphe à une seule série")


if __name__ == "__main__":
    unittest.main()


class AucuneTableNeContreditUneAutre(unittest.TestCase):
    """Deux tables donnaient deux anglais différents pour « Supprimer la session ».

    Laquelle gagne dépend de l'ordre de consultation — c'est-à-dire de rien du tout. Le bouton
    affichait « Delete session », le menu « Delete the session », et rien ne signalait la
    contradiction : chaque table, prise seule, était juste. Ce contrôle les lit ensemble.
    """

    @staticmethod
    def _tables():
        import importlib
        from lilian import traduction_panneaux
        tables = [("traduction", importlib.import_module("lilian.traduction").FR_EN)]
        for t in traduction_panneaux.TOUS:
            tables.append((getattr(t, "__name__", "?"), t if isinstance(t, dict) else {}))
        return [(n, d) for n, d in tables if isinstance(d, dict) and d]

    def test_une_meme_chaine_a_une_seule_traduction(self):
        vu, conflits = {}, []
        for nom, table in self._tables():
            for fr, en in table.items():
                if not isinstance(fr, str) or not isinstance(en, str):
                    continue
                if fr in vu and vu[fr][1] != en:
                    conflits.append("%r : %s dit %r, %s dit %r" % (fr, vu[fr][0], vu[fr][1], nom, en))
                else:
                    vu.setdefault(fr, (nom, en))
        self.assertEqual(conflits, [], "tables en désaccord :\n  " + "\n  ".join(conflits))

    def test_le_controle_voit_vraiment_les_tables(self):
        """Sans quoi il passerait sur un ensemble vide."""
        self.assertGreater(sum(len(d) for _n, d in self._tables()), 1000)


class LesFStringsSontDesTextesCommeLesAutres(unittest.TestCase):
    """HUITIÈME FAMILLE. `f"{m.formula()} · {len(m.atoms)} atomes"` ne contient, pour
    l'analyseur, que des morceaux : « · » et « atomes ». Aucun n'est un texte entier, donc aucun
    traducteur ne le cherche et aucune règle ne le relevait.

    C'est un APERÇU qui l'a montré — la vue 3D affichait « 6 atomes » sous une fenêtre anglaise —
    et non le contrôle, qui se déclarait satisfait. D'où cette règle.
    """

    def test_la_vue_3d_compte_ses_atomes_en_anglais(self):
        avant = _en()
        try:
            from lilian.traduction import tr_texte
            self.assertEqual(tr_texte("%s  ·  %d atomes") % ("C2H4", 6), "C2H4  ·  6 atoms")
        finally:
            import lilian.i18n as i18n
            i18n.set_lang(avant)

    def test_la_regle_voit_une_f_string_francaise(self):
        import ast as A
        det = _detecteur(self)
        arbre = A.parse('x = f"{a}  ·  {n} atomes"')
        self.assertEqual(len(det.fstrings_francaises("essai.py", arbre)), 1,
                         "une f-string française passe au travers")

    def test_un_mot_sans_accent_ne_suffit_pas_a_etre_francais(self):
        """« atomes » n'a pas d'accent : sans liste explicite, la règle le laissait filer. Mais
        la liste ne doit pas prendre un mot anglais pour du français."""
        import ast as A
        det = _detecteur(self)
        for anglais in ('x = f"{a} frames"', 'x = f"{n} poses"', 'x = f"{s} images"'):
            self.assertEqual(det.fstrings_francaises("essai.py", A.parse(anglais)), [],
                             "mot anglais pris pour du français : %s" % anglais)

    def test_une_feuille_de_style_n_est_pas_une_phrase(self):
        import ast as A
        det = _detecteur(self)
        css = 'x = f"QWidget {{ background:{c}; color:{d}; }}"'
        self.assertEqual(det.fstrings_francaises("essai.py", A.parse(css)), [])

    def test_le_paquet_entier_est_propre(self):
        import ast as A
        det = _detecteur(self)
        racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
        reste = []
        for f in sorted(racine.rglob("*.py")):
            if "traduction" in f.name or f.name == "changelog.py" or det._jumeau_anglais(f):
                continue
            try:
                arbre = A.parse(f.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            reste += det.fstrings_francaises(f, arbre)
        self.assertEqual(reste, [], "f-strings françaises :\n  " +
                         "\n  ".join("%s:%d %s" % r for r in reste))
