"""Lot 49 — cartes QTAIM pilotables, sélection croisée, boucle de repeinture, figure de surface.

Chaque classe correspond à un défaut CONSTATÉ, reproduit ici avant d'être corrigé.
"""
import math
import pickle
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# ===================================================================================================
class ColoriageVectorise(unittest.TestCase):
    """Le coloriage point par point interdisait de piloter les cartes : une seconde par carte."""

    def test_identique_au_pixel_pres(self):
        _app()
        from lilian.dock import qtaimmm_figs as G
        rng = np.random.default_rng(7)
        f = np.abs(rng.normal(0.05, 0.08, (24, 31)))
        vec = G.couleurs_log(f)
        ref = np.array([[G._log_color(float(x)) for x in row] for row in f], np.uint8)
        np.testing.assert_array_equal(vec, ref)

    def test_divergent_identique(self):
        _app()
        from lilian.dock import qtaimmm_figs as G
        rng = np.random.default_rng(11)
        g = rng.normal(0.0, 0.4, (19, 23))
        np.testing.assert_array_equal(
            G.couleurs_div(g, 0.5),
            np.array([[G._diverge(float(x), 0.5) for x in row] for row in g], np.uint8))

    def test_contours_vectorises_comptent_juste(self):
        """Carrés marchants : même nombre de segments que la boucle de référence."""
        _app()
        from lilian.dock import qtaimmm_figs as G
        rng = np.random.default_rng(5)
        f = np.abs(rng.normal(0.05, 0.08, (40, 52)))
        lv = 0.05
        attendu = 0
        h, w = f.shape
        for j in range(h - 1):
            for i in range(w - 1):
                v = [f[j, i], f[j, i + 1], f[j + 1, i + 1], f[j + 1, i]]
                n = sum(1 for k in range(4) if (v[k] - lv) * (v[(k + 1) % 4] - lv) < 0)
                attendu += 1 if n == 2 else (2 if n == 4 else 0)
        self.assertEqual(len(G.segments_niveau(f, lv)), attendu)

    def test_image_depuis_couleurs_possede_ses_pixels(self):
        """Une QImage bâtie sur un tampon doit en être propriétaire, sinon elle lit du vide."""
        _app()
        import gc
        from lilian.dock import qtaimmm_figs as G
        rgb = np.full((8, 6, 3), 200, np.uint8)
        rgb[0, 0] = (10, 20, 30)
        img = G.image_depuis_couleurs(rgb)
        del rgb
        gc.collect()
        # ligne 0 du tableau = ligne du BAS de l'image
        c = img.pixelColor(0, img.height() - 1)
        self.assertEqual((c.red(), c.green(), c.blue()), (10, 20, 30))


# ===================================================================================================
class GeometrieDuPlan(unittest.TestCase):
    """« carte densité et carte laplacien on ne peut toujours rien en faire, pas les bouger orienter
    choisir coupe etc rien du tout »."""

    def setUp(self):
        _app()
        from lilian.ui import cartes as C
        self.C = C
        self.P = np.array([[0.0, 0.0, 0.0], [1.5, 0.0, 0.0], [0.0, 1.2, 0.0], [0.4, 0.3, 2.0]])

    def test_plan_par_trois_atomes(self):
        pl = self.C.plan_depuis_trois_atomes(self.P, 0, 1, 2)
        self.assertIsNotNone(pl)
        for i in (0, 1, 2):
            d = float(np.dot(self.P[i] - pl["origin"], pl["n"]))
            self.assertLess(abs(d), 1e-9, "l'atome %d doit être dans le plan" % i)

    def test_trois_atomes_alignes_sont_refuses(self):
        """Rendre un repère arbitraire donnerait une carte fausse sans prévenir."""
        P = np.array([[0.0, 0, 0], [1.0, 0, 0], [2.0, 0, 0]])
        self.assertIsNone(self.C.plan_depuis_trois_atomes(P, 0, 1, 2))

    def test_decalage_le_long_de_la_normale(self):
        pl = self.C.plan_axe(self.P, "xy")
        out = self.C.decaler_plan(pl, 1.7)
        d = np.asarray(out["origin"]) - np.asarray(pl["origin"])
        self.assertAlmostEqual(float(np.dot(d, pl["n"])), 1.7, places=9)
        self.assertAlmostEqual(float(np.linalg.norm(d)), 1.7, places=9)

    def test_rotation_laisse_la_normale_en_place(self):
        pl = self.C.plan_axe(self.P, "xz")
        out = self.C.tourner_plan(pl, "n", 90.0)
        np.testing.assert_allclose(out["n"], pl["n"], atol=1e-12)
        self.assertAlmostEqual(
            math.degrees(math.acos(float(np.clip(np.dot(out["u"], pl["u"]), -1, 1)))), 90.0, places=6)

    def test_bascule_tourne_la_normale(self):
        pl = self.C.plan_axe(self.P, "xy")
        out = self.C.tourner_plan(pl, "u", 30.0)
        self.assertAlmostEqual(
            math.degrees(math.acos(float(np.clip(np.dot(out["n"], pl["n"]), -1, 1)))), 30.0, places=6)

    def test_le_repere_reste_orthonorme(self):
        """Une dérive du repère fausserait les distances lues sur la carte."""
        pl = self.C.plan_axe(self.P, "yz")
        for _ in range(40):
            pl = self.C.tourner_plan(pl, "u", 7.0)
            pl = self.C.tourner_plan(pl, "v", -5.0)
            pl = self.C.tourner_plan(pl, "n", 3.0)
        for a in ("u", "v", "n"):
            self.assertAlmostEqual(float(np.linalg.norm(pl[a])), 1.0, places=9)
        self.assertAlmostEqual(float(np.dot(pl["u"], pl["v"])), 0.0, places=9)
        self.assertAlmostEqual(float(np.dot(pl["u"], pl["n"])), 0.0, places=9)

    def test_plan_principal_du_ligand(self):
        """Pour un groupe plat, la normale doit être perpendiculaire à ce plan."""
        rng = np.random.default_rng(3)
        Q = np.c_[rng.normal(0, 2, 20), rng.normal(0, 2, 20), np.zeros(20)]
        pl = self.C.plan_principal(Q)
        self.assertAlmostEqual(abs(float(pl["n"][2])), 1.0, places=6)


# ===================================================================================================
class ChampsDuPlan(unittest.TestCase):
    """Le hessien complet se déduit des trois tranches déjà calculées : aucune évaluation de plus."""

    def test_le_hessien_est_rendu_sans_evaluation_supplementaire(self):
        src = (RACINE / "lilian" / "dock" / "qtaimmm_figs.py").read_text(encoding="utf-8")
        bloc = src[src.index("def plane_fields"):src.index("def lambda2_plan")]
        self.assertIn('"hess"', bloc)
        self.assertIn('"s"', bloc)
        # trois appels à la densité : le plan et ses deux tranches, pas davantage
        self.assertEqual(bloc.count("qtaim.density("), 3,
                         "les champs dérivés doivent sortir des grilles existantes")

    def test_lambda2_sur_une_forme_connue(self):
        """Sur ρ = exp(−(a x² + b y² + c z²)), les valeurs propres du hessien au centre sont connues."""
        _app()
        from lilian.dock import qtaimmm_figs as G
        a, b, c = 1.0, 2.0, 3.0

        class FauxPlan(dict):
            pass

        pl = {"origin": np.zeros(3), "u": np.array([1.0, 0, 0]), "v": np.array([0, 1.0, 0]),
              "n": np.array([0, 0, 1.0])}
        import lilian.qm.qtaim as Q
        ancien = Q.density
        Q.density = lambda md, pts: np.exp(-(a * np.asarray(pts, float)[:, 0] ** 2
                                             + b * np.asarray(pts, float)[:, 1] ** 2
                                             + c * np.asarray(pts, float)[:, 2] ** 2))
        try:
            f = G.plane_fields(None, pl, 0.6, 0.6, 41)
            l2 = G.lambda2_plan(f)
            h, w = f["rho"].shape
            au_centre = float(l2[h // 2, w // 2])
            # valeurs propres attendues : −2a, −2b, −2c (en u.a. après conversion), la deuxième est −2b
            attendu = -2.0 * b * (0.52917721092 ** 2)
            self.assertLess(abs(au_centre - attendu) / abs(attendu), 0.05,
                            "λ₂ au centre : %.4f, attendu %.4f" % (au_centre, attendu))
        finally:
            Q.density = ancien


# ===================================================================================================
class EchelleNci(unittest.TestCase):
    """Une carte NCI doit employer les bornes des publications, et ses deux critères."""

    def test_bornes_consacrees(self):
        from lilian.ui import cartes as C
        self.assertEqual(C.NCI_LIM, 0.05)
        self.assertEqual(C.NCI_RHO_PLEIN, 0.05)

    def test_les_liaisons_covalentes_sont_masquees(self):
        """Sans le critère sur ρ, les liaisons du ligand ressortent et occupent la carte."""
        _app()
        from lilian.ui import cartes as C
        forme = (5, 5)
        fields = {"rho": np.full(forme, 0.30), "s": np.full(forme, 0.05)}   # une liaison covalente
        val = np.full(forme, -0.30)
        rgb = C.champ_couleurs("nci", val, fields, None, None)
        self.assertTrue(np.all(rgb == 255), "une liaison covalente doit rester blanche sur une carte NCI")

    def test_une_interaction_faible_est_coloree(self):
        _app()
        from lilian.ui import cartes as C
        forme = (5, 5)
        fields = {"rho": np.full(forme, 0.015), "s": np.full(forme, 0.2)}
        rgb = C.champ_couleurs("nci", np.full(forme, -0.015), fields, None, None)
        self.assertFalse(np.all(rgb == 255), "une interaction attractive faible doit se voir")


# ===================================================================================================
class SelectionCroisee(unittest.TestCase):
    """« en cliquant sur une ligne, ça mette le CP en question en surbrillance […] et aussi en
    cliquant sur un CP directement en 3D ça […] sélectionne la ligne du tableau associé »."""

    @classmethod
    def setUpClass(cls):
        # LE TRAVAIL DE FIGURES EST CONSTRUIT, PLUS CHERCHÉ DANS « /tmp ».
        #
        # Ces tests visaient « /tmp/figtest », un dossier fabriqué à la main pendant une session de
        # mise au point et absent du dépôt. Sur la machine de l'auteur comme dans l'intégration
        # continue, il n'a jamais existé : les tests s'ignoraient en silence et annonçaient une
        # couverture qu'ils n'apportaient pas. `aide_figtest` reconstruit un vrai travail par la
        # chaîne réelle, PySCF puis recherche de points critiques.
        import aide_figtest
        if not aide_figtest.disponible():
            raise unittest.SkipTest("PySCF absent : le travail de figures ne peut pas être construit")
        cls.dossier = Path(aide_figtest.dossier())

    def _panneau(self):
        _app()
        from PySide6.QtCore import QEventLoop, QTimer
        from lilian.ui.qtaim3d import Graphe3D
        g = Graphe3D(None, str(self.dossier))
        g.resize(1300, 820)
        g.show()
        l = QEventLoop()
        QTimer.singleShot(1400, l.quit)
        l.exec()
        return g

    def test_ligne_choisie_met_le_point_en_avant(self):
        from PySide6.QtCore import QEventLoop, QTimer, Qt
        from lilian.ui.qtaim3d import CP_ACTIF, R_CP
        g = self._panneau()
        self.assertGreater(g.table.rowCount(), 3)
        g.table.selectRow(2)
        l = QEventLoop()
        QTimer.singleShot(400, l.quit)
        l.exec()
        n = g.table.item(2, 0).data(Qt.UserRole)
        self.assertEqual(g.cp_actif, n)
        a = g.vue.mol.atoms[g.vue.mol.pos_cp[n]]
        self.assertGreater(a.r3, R_CP * 2, "la bille désignée doit être nettement plus grosse")
        self.assertEqual(tuple(a.col3), CP_ACTIF)

    def test_clic_en_3d_selectionne_la_ligne(self):
        from PySide6.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
        from PySide6.QtGui import QMouseEvent, QPointingDevice
        g = self._panneau()
        cible = g.table.item(5, 0).data(Qt.UserRole)
        mol = g.vue.mol
        a = mol.atoms[mol.pos_cp[cible]]
        s, _z, _k = g.vue.cam.project(np.array([[a.x, a.y, a.z]]), g.vue.width() / 2.0,
                                      g.vue.height() / 2.0)
        x, y = float(s[0][0]), float(s[0][1])
        dev = QPointingDevice.primaryPointingDevice()
        for ty, btn, btns in ((QEvent.MouseButtonPress, Qt.LeftButton, Qt.LeftButton),
                              (QEvent.MouseButtonRelease, Qt.LeftButton, Qt.NoButton)):
            g.eventFilter(g.vue, QMouseEvent(ty, QPointF(x, y), QPointF(x, y), btn, btns,
                                             Qt.NoModifier, dev))
        l = QEventLoop()
        QTimer.singleShot(400, l.quit)
        l.exec()
        self.assertEqual(g.cp_actif, cible)
        self.assertEqual(g.table.item(g.table.currentRow(), 0).data(Qt.UserRole), cible)

    def test_la_selection_vient_apres_la_reconstruction(self):
        """`_refaire` vide le tableau : sélectionner avant revenait à ne rien sélectionner."""
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        bloc = src[src.index("def designer_cp"):src.index("def _selectionner_ligne")]
        self.assertLess(bloc.index("self._refaire()"), bloc.index("_selectionner_ligne"))


# ===================================================================================================
class BoucleDeRepeinture(unittest.TestCase):
    """« dock QtaiM/MM ça rame à mort en 3D c'est normal ? »"""

    def test_rien_ne_se_repeint_au_repos(self):
        _app()
        from PySide6.QtCore import QEvent, QEventLoop, QObject, QTimer
        from lilian.ui.qtaim3d import Graphe3D
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent : le travail de figures ne peut pas être construit")
        d = Path(aide_figtest.dossier())
        g = Graphe3D(None, str(d))
        g.resize(1100, 720)
        g.show()
        l = QEventLoop()
        QTimer.singleShot(1400, l.quit)
        l.exec()
        compte = {"n": 0}

        class Compteur(QObject):
            def eventFilter(self, obj, ev):
                if ev.type() == QEvent.Paint:
                    compte["n"] += 1
                return False

        c = Compteur()
        g.vue.installEventFilter(c)
        g.etiquettes.installEventFilter(c)
        l = QEventLoop()
        QTimer.singleShot(900, l.quit)
        l.exec()
        self.assertLessEqual(
            compte["n"], 6,
            "la vue et le calque se repeignent l'un l'autre sans fin : %d repeintures en 1,5 s alors "
            "que rien ne bouge" % compte["n"])

    def test_le_calque_suit_quand_la_camera_bouge(self):
        """La correction ne doit pas figer les étiquettes."""
        _app()
        from lilian.ui.qtaim3d import Graphe3D
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent : le travail de figures ne peut pas être construit")
        d = Path(aide_figtest.dossier())
        from PySide6.QtCore import QEventLoop, QTimer
        g = Graphe3D(None, str(d))
        g.resize(1100, 720)
        g.show()
        l = QEventLoop()
        QTimer.singleShot(1200, l.quit)
        l.exec()
        s0 = g._signature_camera()
        g.vue.cam.angles[1] += 15.0
        self.assertNotEqual(s0, g._signature_camera(),
                            "la signature doit voir l'orientation changer, sinon les étiquettes "
                            "resteraient sur place")

    def test_l_orientation_est_conservee_quand_on_coche(self):
        """Le code lisait `cam.rot`, qui n'existe pas : l'angle était perdu à chaque case cochée."""
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        bloc = src[src.index("garde = (list(getattr(cam"):src.index("garde = (list(getattr(cam")
                   + 900]
        self.assertIn("angles", bloc)
        self.assertNotIn("cam.rot", bloc)


# ===================================================================================================
class FigureDeSurface(unittest.TestCase):
    """« la figure surface n'est toujours pas là » — code 3221225477 chez l'utilisateur."""

    def test_le_tampon_a_la_taille_annoncee(self):
        """La QImage déclarait 1800 × 1400 sur un tampon de 900 × 700 : Qt lisait hors du tampon."""
        src = (RACINE / "lilian" / "dock" / "qtaimmm_figs.py").read_text(encoding="utf-8")
        bloc = src[src.index("def density_surface"):src.index("def _rot(elev")]
        self.assertIn("rgba = raster.rasterize(draw, wp, hp)", bloc,
                      "il faut rastériser à la taille finale")
        self.assertIn("QImage(tampon.data, wp, hp, 4 * wp", bloc,
                      "l'image doit être lue avec les dimensions du tampon")
        self.assertNotIn("w = int(w * ech_rendu)", bloc,
                         "w ne doit plus être redéfini après la rastérisation")

    def test_l_image_source_possede_ses_pixels(self):
        src = (RACINE / "lilian" / "dock" / "qtaimmm_figs.py").read_text(encoding="utf-8")
        bloc = src[src.index("def density_surface"):src.index("def _rot(elev")]
        i = bloc.index("QImage(tampon.data")
        self.assertIn(".copy()", bloc[i:i + 160],
                      "une QImage bâtie sur un tampon doit en prendre copie")

    def test_la_figure_sort_a_la_bonne_taille(self):
        _app()
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent : le travail de figures ne peut pas être construit")
        d = Path(aide_figtest.dossier())
        import gc
        from lilian.dock import qtaimmm_figs as G
        from lilian.qm.orbitals import parse_molden
        j = pickle.load(open(d / "job.pkl", "rb"))
        md = parse_molden(j["molden"])
        gc.set_threshold(1, 1, 1)                 # c'est sous cette contrainte que le défaut sortait
        try:
            from PySide6.QtGui import QImage
            for ech, attendu in ((1.0, 900), (2.0, 1800)):
                G.density_surface(md, j["cluster"], j["iface"], j["cps"],
                                  "/tmp/t_surf.png", scale=ech)
                im = QImage("/tmp/t_surf.png")
                self.assertEqual(im.width(), attendu)
        finally:
            gc.set_threshold(700, 10, 10)


class GestesSurLaCarte(unittest.TestCase):
    """Le clic et le glissement ne doivent pas se marcher dessus."""

    def _page(self):
        _app()
        from PySide6.QtCore import QEventLoop, QTimer
        from lilian.qm.orbitals import parse_molden
        from lilian.ui.cartes import PageCartes
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent : le travail de figures ne peut pas être construit")
        d = Path(aide_figtest.dossier())
        j = pickle.load(open(d / "job.pkl", "rb"))
        pg = PageCartes()
        pg.resize(1100, 740)
        pg.poser(parse_molden(j["molden"]), j["cluster"], j["cps"], j["iface"], str(d))
        pg.show()
        l = QEventLoop()
        # La grille fine arrive APRÈS la grossière : il faut lui laisser le temps des deux, sinon
        # le test mesure la vitesse de la machine et non le comportement du programme.
        QTimer.singleShot(5000, l.quit)
        l.exec()
        return pg

    @staticmethod
    def _geste(vue, p0, p1, mod=None):
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent, QPointingDevice
        mod = mod or Qt.NoModifier
        dev = QPointingDevice.primaryPointingDevice()

        def ev(ty, pos, btn, btns):
            return QMouseEvent(ty, QPointF(*pos), QPointF(*pos), btn, btns, mod, dev)

        vue.mousePressEvent(ev(QEvent.MouseButtonPress, p0, Qt.LeftButton, Qt.LeftButton))
        vue.mouseMoveEvent(ev(QEvent.MouseMove, p1, Qt.NoButton, Qt.LeftButton))
        vue.mouseReleaseEvent(ev(QEvent.MouseButtonRelease, p1, Qt.LeftButton, Qt.NoButton))

    def test_un_clic_ne_deplace_pas_la_carte(self):
        """Désigner un point critique à l'appui annulait le déplacement, et deux pixels de tremblement
        déplaçaient la carte au moment même où l'on cliquait."""
        from PySide6.QtCore import QPointF
        pg = self._page()
        v = pg.vue
        o0 = np.asarray(v.plane["origin"], float).copy()
        # un point sous lequel il y a un point critique
        import lilian.dock.qtaimmm_figs as G
        q = G._project(v.plane, np.array([np.asarray(c.pos, float) for c in v.cps]))
        dedans = [i for i in range(len(q))
                  if abs(q[i, 2]) < 0.5 and abs(q[i, 0]) < v.hu * 0.7 and abs(q[i, 1]) < v.hv * 0.7]
        if not dedans:
            self.skipTest("aucun point critique dans la coupe")
        e = v._ecran(q[dedans[0], 0], q[dedans[0], 1])
        vus = []
        v.cp_designe.connect(vus.append)
        self._geste(v, (e.x(), e.y()), (e.x() + 2, e.y() + 1))
        self.assertTrue(vus, "un clic net sur un point critique doit le désigner")
        np.testing.assert_allclose(np.asarray(v.plane["origin"], float), o0, atol=1e-12)

    def test_un_glissement_deplace_la_carte_dans_son_plan(self):
        pg = self._page()
        v = pg.vue
        o0 = np.asarray(v.plane["origin"], float).copy()
        n0 = np.asarray(v.plane["n"], float).copy()
        self._geste(v, (300, 300), (390, 360))
        d = np.asarray(v.plane["origin"], float) - o0
        self.assertGreater(float(np.linalg.norm(d)), 0.3)
        self.assertLess(abs(float(np.dot(d, n0))), 1e-9,
                        "un glissement déplace la coupe DANS son plan, il ne la traverse pas")

    def test_la_grille_fine_arrive_sans_qu_on_touche_a_rien(self):
        """La grossière n'existe que pour accompagner le geste ; laissée seule, la carte restait au
        quart de sa résolution sans que rien ne le signale."""
        pg = self._page()
        self.assertIsNotNone(pg.vue.fields)
        self.assertGreaterEqual(max(pg.vue.fields["shape"]), 240)

    def test_le_tableau_des_cp_n_est_plus_a_largeur_figee(self):
        """« la page j'ai enlevé grand écran puis remis […] le tableau est coupé »."""
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        self.assertNotIn("setFixedWidth(330)", src)
        self.assertIn("QSplitter", src)


class FermerPendantUnCalcul(unittest.TestCase):
    """Le geste le plus naturel du monde, et il faisait tomber le processus."""

    def test_le_fil_n_appartient_pas_a_la_vue(self):
        """Un QThread parenté à la vue est détruit avec elle, en plein travail : arrêt brutal."""
        src = (RACINE / "lilian" / "ui" / "cartes.py").read_text(encoding="utf-8")
        self.assertIn("super().__init__(None)", src,
                      "le fil de calcul ne doit pas avoir la vue pour parent")
        self.assertIn("_FILS.add(fil)", src, "il faut garder une référence ailleurs que dans la vue")

    def test_fermer_pendant_un_calcul_ne_tue_rien(self):
        _app()
        from PySide6.QtCore import QEventLoop, QTimer
        from lilian.qm.orbitals import parse_molden
        from lilian.ui import cartes as C
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent : le travail de figures ne peut pas être construit")
        d = Path(aide_figtest.dossier())
        j = pickle.load(open(d / "job.pkl", "rb"))
        md = parse_molden(j["molden"])
        pg = C.PageCartes()
        pg.resize(900, 650)
        pg.poser(md, j["cluster"], j["cps"], j["iface"], str(d))
        pg.show()
        l = QEventLoop()
        QTimer.singleShot(60, l.quit)          # on ferme AVANT que la grille soit prête
        l.exec()
        pg.vue.recalculer(200)                 # une grille longue, volontairement
        pg.close()
        pg.deleteLater()
        l = QEventLoop()
        QTimer.singleShot(200, l.quit)
        l.exec()
        self.assertTrue(C.attendre_les_calculs(20000),
                        "les calculs doivent pouvoir s'achever après la fermeture de la page")


if __name__ == "__main__":
    unittest.main()
