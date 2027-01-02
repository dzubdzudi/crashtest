# -*- coding: utf-8 -*-
"""Lot 98 — les défauts d'interface rapportés à l'étape 89.

Chaque classe garde un défaut CONSTATÉ, et son commentaire dit lequel. Les panneaux de ce
logiciel sont grands : un réglage de disposition se défait sans qu'on s'en aperçoive, et seule
une mesure chiffrée le rattrape.
"""
import math
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LePanneauRmnSeLaisseRetrecir(unittest.TestCase):
    """« l'onglet RMN est énorme (75 % de l'écran) et j'arrive pas à réduire sa taille, ça
    bloque comme si la taille minimale était atteinte ». Elle l'était : une rangée horizontale a
    pour largeur minimale la SOMME de ce qu'elle contient, et sept boutons explicites faisaient
    1 077 pixels à eux seuls."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau(self):
        from lilian.ui.nmr_panel import NmrPanel
        return NmrPanel(lambda: None, lambda: None, tempfile.mkdtemp())

    def test_la_largeur_minimale_tient_sur_un_petit_ecran(self):
        w = self._panneau()
        largeur = w.minimumSizeHint().width()
        self.assertLess(largeur, 520,
                        "le panneau RMN exige %d px de large (il en exigeait 1127)" % largeur)

    def test_aucun_onglet_n_impose_une_largeur_demesuree(self):
        w = self._panneau()
        for i in range(w.tabs.count()):
            l = w.tabs.widget(i).minimumSizeHint().width()
            self.assertLess(l, 420, "l'onglet « %s » exige %d px" % (w.tabs.tabText(i), l))

    def test_les_rangees_de_boutons_s_enroulent(self):
        """C'est la propriété qui porte tout le correctif : largeur minimale = MAXIMUM et non
        somme. Sans elle, ajouter un bouton rebloquerait le panneau."""
        from lilian.ui.enrouler import Enrouler
        from PySide6.QtWidgets import QPushButton, QWidget
        hote = QWidget()
        lay = Enrouler(hote)
        boutons = []
        for k in range(7):
            b = QPushButton("Un intitulé de bouton assez long %d" % k)
            boutons.append(b)
            lay.addWidget(b)
        somme = sum(b.minimumSizeHint().width() for b in boutons)
        maxi = max(b.minimumSizeHint().width() for b in boutons)
        self.assertLess(hote.minimumSizeHint().width(), somme * 0.5)
        self.assertLessEqual(hote.minimumSizeHint().width(), maxi + 40)


class LIntervalleDesPpmEtaleLesPics(unittest.TestCase):
    """« j'ai fait CH3CH2CH3, pour l'hydrogène j'ai deux pics à 0,86 et 0,98 ; afficher jusqu'à
    12 ppm c'est inutile ». Deux champs par noyau règlent l'axe au chiffre."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau_rempli(self):
        import json
        import os
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.chem.molecule import Atom, Bond, Molecule
        m = Molecule()
        for el, xyz in (("C", (0, 0, 0)), ("C", (1.52, 0, 0)), ("C", (2.1, 1.4, 0))):
            m.atoms.append(Atom(el, *xyz))
        m.bonds.append(Bond(0, 1, 1))
        m.bonds.append(Bond(1, 2, 1))
        d = tempfile.mkdtemp()
        preds = [{"nucleus": "1H", "shift": 0.86, "atom": 0, "atoms": [0], "hs": [0]},
                 {"nucleus": "1H", "shift": 0.98, "atom": 1, "atoms": [1], "hs": [1]},
                 {"nucleus": "13C", "shift": 15.6, "atom": 0, "atoms": [0]}]
        json.dump({"ok": True, "preds": preds, "reference_how": "TMS", "dir": d},
                  open(os.path.join(d, "result.json"), "w"))
        w = NmrPanel(lambda: m, lambda: None, d)
        self.assertEqual(w.restore({"kind": "nmr", "folder": d, "title": "RMN", "params": {}}), "")
        return w

    def _trace(self, w, noyau):
        for tr in w._traces:
            if getattr(tr, "noyau", "") == noyau:
                return tr
        self.fail("pas de tracé %s" % noyau)

    def test_les_valeurs_par_defaut_sont_les_echelles_usuelles(self):
        w = self._panneau_rempli()
        self.assertEqual((w.ppm["1H"][0].value(), w.ppm["1H"][1].value()), (0.0, 12.0))
        self.assertEqual((w.ppm["13C"][0].value(), w.ppm["13C"][1].value()), (0.0, 220.0))

    def test_resserrer_l_intervalle_etale_vraiment_les_pics(self):
        w = self._panneau_rempli()
        h = self._trace(w, "1H")
        ecart_avant = (0.98 - 0.86) / (h.hi - h.lo)
        w.ppm["1H"][1].setValue(2.0)
        ecart_apres = (0.98 - 0.86) / (h.hi - h.lo)
        self.assertGreater(ecart_apres, ecart_avant * 4,
                           "l'écart entre les deux pics passe de %.1f %% à %.1f %% de l'axe"
                           % (100 * ecart_avant, 100 * ecart_apres))

    def test_les_deux_noyaux_sont_independants(self):
        """Régler le ¹H ne doit pas faire sauter la vue du ¹³C qu'on vient de cadrer."""
        w = self._panneau_rempli()
        c = self._trace(w, "13C")
        w.ppm["13C"][0].setValue(10.0)
        w.ppm["13C"][1].setValue(20.0)
        w.ppm["1H"][1].setValue(3.0)
        self.assertEqual((c.lo, c.hi), (10.0, 20.0))

    def test_un_intervalle_inverse_est_ignore(self):
        w = self._panneau_rempli()
        h = self._trace(w, "1H")
        w.ppm["1H"][1].setValue(2.0)
        avant = (h.lo, h.hi)
        w.ppm["1H"][1].setValue(-5.0)
        self.assertEqual((h.lo, h.hi), avant, "un intervalle vide a été appliqué")


class UnResultatRmnSeRouvre(unittest.TestCase):
    """« double clic sur le result RMN ne rouvre pas les résultats précédemment calculés ».

    La cause était une famille d'accès directs à des clés de dictionnaire — `p["atom"]`,
    `p["hs"]` — sur des résultats relus du disque. Un fichier écrit par une version antérieure
    n'a pas forcément ces clés, et l'exception emportait TOUTE la réouverture alors que les
    déplacements étaient là, lisibles.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _rouvrir(self, preds):
        import json
        import os
        from lilian.ui.nmr_panel import NmrPanel
        from lilian.chem.molecule import Atom, Bond, Molecule
        m = Molecule()
        for el, xyz in (("C", (0, 0, 0)), ("C", (1.52, 0, 0)), ("C", (2.1, 1.4, 0))):
            m.atoms.append(Atom(el, *xyz))
        m.bonds.append(Bond(0, 1, 1))
        m.bonds.append(Bond(1, 2, 1))
        d = tempfile.mkdtemp()
        json.dump({"ok": True, "preds": preds, "reference_how": "TMS", "dir": d},
                  open(os.path.join(d, "result.json"), "w"))
        w = NmrPanel(lambda: m, lambda: None, d)
        return w, w.restore({"kind": "nmr", "folder": d, "title": "RMN", "params": {}})

    def test_un_resultat_complet_se_rouvre(self):
        w, why = self._rouvrir([{"nucleus": "1H", "shift": 0.86, "atom": 0, "atoms": [0],
                                 "hs": [0]},
                                {"nucleus": "13C", "shift": 15.6, "atom": 0, "atoms": [0]}])
        self.assertEqual(why, "")
        self.assertEqual(w.table.rowCount(), 2)
        self.assertEqual(len(w._traces), 2)

    def test_un_resultat_d_une_version_anterieure_se_rouvre_aussi(self):
        """Ni « atom » ni « hs » : c'est le cas qui faisait tout tomber."""
        w, why = self._rouvrir([{"nucleus": "1H", "shift": 0.86, "atoms": [0]},
                                {"nucleus": "13C", "shift": 15.6, "atoms": [0]}])
        self.assertEqual(why, "")
        self.assertEqual(w.table.rowCount(), 2)

    def test_des_indices_hors_molecule_ne_font_pas_tomber(self):
        """Une molécule remplacée depuis le calcul : les indices ne correspondent plus."""
        w, why = self._rouvrir([{"nucleus": "1H", "shift": 1.0, "atom": 99, "atoms": [99],
                                 "hs": [99]}])
        self.assertEqual(why, "")

    def test_un_resultat_vide_se_rouvre_sans_rien_montrer(self):
        w, why = self._rouvrir([])
        self.assertEqual(why, "")
        self.assertEqual(w.table.rowCount(), 0)


class LOngletScanNeMontreQueSonPropreBouton(unittest.TestCase):
    """« quand on ouvre la fenêtre scan relaxé, enlève le bouton run/stop du calcul quantique
    classique, faut laisser que celui tout en bas pour le scan ». Deux boutons verts nommés
    « Lancer » dans la même fenêtre, dont un seul fait ce qu'on est venu faire."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _panneau(self):
        from lilian.ui.calc_panel import CalcPanel
        w = CalcPanel(lambda: None, lambda: None, tempfile.mkdtemp(), lambda *a, **k: None)
        w.resize(520, 700)
        w.show()
        return w

    def test_l_onglet_scan_existe_toujours(self):
        """`SCAN_TAB` se calcule par `indexOf` d'un widget repère : déplacer ce widget sans
        déplacer le repère rendrait −1, et tout ce qui vise le scan partirait nulle part."""
        w = self._panneau()
        self.assertGreaterEqual(w.SCAN_TAB, 0)
        self.assertEqual(w.tabs.tabText(w.SCAN_TAB), "Scan")

    def test_la_zone_de_lancement_disparait_sur_le_scan_et_revient_ailleurs(self):
        w = self._panneau()
        w.tabs.setCurrentIndex(w.SCAN_TAB)
        self.app.processEvents()
        self.assertFalse(w.launch.isVisible(), "le « Lancer » du calcul ordinaire reste affiché")
        w.tabs.setCurrentIndex(0)
        self.app.processEvents()
        self.assertTrue(w.launch.isVisible(), "il ne revient pas sur les autres onglets")

    def test_les_commandes_d_animation_ne_defilent_pas(self):
        """« le graphe est trop grand, je vois pas le bouton animer, et je peux pas scroll ».
        Elles étaient dans la zone défilante, après un graphe et une surface d'énergie qui
        s'étirent tous les deux : elles finissaient sous le bord."""
        w = self._panneau()
        page = w.tabs.widget(w.SCAN_TAB)
        self.assertIsNot(page, w._scan_scroll,
                         "la page du scan est encore la zone défilante elle-même")
        enfants = []

        def descendre(widget):
            for c in widget.children():
                if hasattr(c, "isWidgetType") and c.isWidgetType():
                    enfants.append(c)
                    descendre(c)
        descendre(w._scan_scroll)
        self.assertNotIn(w.scan_slider, enfants,
                         "le curseur d'animation est dans la zone qui défile")

    def test_le_graphe_du_scan_a_un_plafond(self):
        """Sans maximum, il prend toute la hauteur que l'étirement lui accorde.

        La valeur exacte a été resserrée depuis : 480 pixels ne suffisaient pas, l'utilisateur
        ne voyait toujours rien dessous. Le lot suivant vérifie la borne courante ; ici on ne
        garde que l'exigence qui ne dépend pas du réglage — qu'un plafond EXISTE, et qu'il
        laisse tout de même de quoi lire une courbe.
        """
        w = self._panneau()
        self.assertGreater(w.scan_plot.maximumHeight(), 0, "le graphe n'a aucun plafond")
        self.assertLessEqual(w.scan_plot.maximumHeight(), 600)
        self.assertGreaterEqual(w.scan_plot.maximumHeight(), 180)


class LesReglagesDuChat(unittest.TestCase):
    """Bornes demandées, et le compteur qui sautait de 1 à 8."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def _fenetre(self):
        from lilian.ui.chat_fenetre import FenetreReglageChat
        return FenetreReglageChat()

    def test_les_bornes_sont_celles_demandees(self):
        f = self._fenetre()
        self.assertEqual(f.nombre.maximum(), 20)
        self.assertEqual(f.taille.maximum(), 1000)

    def test_le_compteur_n_applique_pas_a_chaque_cran(self):
        """LE DÉFAUT : « le bouton pour augmenter le nombre bug, il passe de 1 à 8 tout seul ».

        Ce n'est pas le compteur qui s'emballait : chaque cran créait aussitôt une fenêtre sans
        cadre et translucide, et pendant ce temps l'auto-répétition de Qt empilait des clics,
        tous traités au retour.

        LE REMÈDE A CHANGÉ DEPUIS, ET CE TEST AVEC LUI. Un délai d'inactivité réglait
        l'emballement mais laissait un défaut plus discret : en tapant « 80 » au clavier,
        l'étape intermédiaire « 8 » s'appliquait. L'application est désormais commandée par un
        bouton. Ce qui reste vrai — et c'est le fond du test — est qu'un cran du compteur
        n'applique RIEN par lui-même ; on ne vérifie plus le mécanisme, mais l'effet.
        """
        f = self._fenetre()
        from lilian.ui import chat_fenetre as CF
        avant = CF.nombre()
        self.addCleanup(CF.poser_nombre, avant)
        f.nombre.setValue(min(CF.NOMBRE_MAX, avant + 5))
        self.assertEqual(CF.nombre(), avant,
                         "un cran du compteur a appliqué le changement tout seul")
        self.assertTrue(hasattr(f, "b_appliquer"), "aucun bouton pour appliquer")

    def test_un_chaton_est_deux_fois_plus_petit(self):
        from lilian.ui import chat_fenetre as CF
        grand = CF.cote_pour(False)
        petit = CF.cote_pour(True)
        self.assertAlmostEqual(petit, max(24, grand // 2), delta=1)
        self.assertLess(petit, grand)


class LeChatSeLacheEtSeDessineJuste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def _largeur_de_tete(self, cle):
        """Part de la silhouette occupée par le crâne et ses oreilles, pour une robe donnée."""
        from PySide6.QtGui import QImage, QPainter
        rb = self.C.robe(cle)
        # `robe()` retombe sur une robe par défaut quand la clé est inconnue — utile pour ne
        # jamais planter, traître pour un test, qui éprouverait alors un autre chat.
        self.assertEqual(rb.cle, cle, "la robe « %s » n'existe pas" % cle)
        i = QImage(160, 160, QImage.Format_ARGB32)
        i.fill(0)
        p = QPainter(i)
        try:
            self.C.dessiner(p, rb, "C", "assis", 160)
        finally:
            p.end()
        # ON REND UN RAPPORT, PAS DES PIXELS.
        #
        # Une largeur en pixels mesure aussi l'échelle à laquelle le sprite est dessiné, et
        # celle-ci change dès qu'on touche à la marge — ce qui est arrivé dans cette même
        # session. Le rapport de la largeur du CRÂNE à celle de la silhouette entière, lui, ne
        # dépend que de la forme : c'est exactement la question posée.
        tete = [x for y in range(24, 62) for x in range(160)
                if i.pixelColor(x, y).alpha() > 0]
        tout = [x for y in range(160) for x in range(160)
                if i.pixelColor(x, y).alpha() > 0]
        if not tete or not tout or max(tout) == min(tout):
            return 0.0
        return (max(tete) - min(tete)) / float(max(tout) - min(tout))

    def test_le_manul_a_des_oreilles(self):
        """Elles étaient dessinées AVANT le crâne, et le crâne du manul — le plus large de
        tous — les recouvrait intégralement : le manul n'avait pas d'oreilles du tout.

        LE SEUIL EST RELATIF, ET IL DOIT L'ÊTRE. Écrit en pixels, il s'est périmé dès la
        retouche suivante : réduire la marge du sprite pour les queues touffues rétrécit le
        manul, et un seuil absolu se met alors à mesurer l'échelle du dessin au lieu de la
        présence des oreilles. On compare donc au chat domestique rendu dans le même essai, ce
        qui est la question posée : cette tête déborde-t-elle plus que celle d'un chat ordinaire ?
        """
        ordinaire = self._largeur_de_tete("gris-tigre")
        self.assertGreater(ordinaire, 0.3, "le chat témoin ne se dessine pas")
        for cle in ("manul", "manul-hiver", "manul-roux"):
            large = self._largeur_de_tete(cle)
            self.assertGreater(
                large, ordinaire * 1.10,
                "%s : la tête occupe %.2f de la silhouette contre %.2f pour un chat "
                "ordinaire — pas d'oreilles saillantes" % (cle, large, ordinaire))

    def test_le_crane_du_manul_n_est_pas_ecrase(self):
        """« les manuls ont une tête beaucoup trop aplatie ». Le rapport largeur sur hauteur
        valait 1,54 ; au-delà de 1,40 on ne lit plus un crâne de chat."""
        rb = self.C.robe("manul")
        rx = 1.0 + 0.16 * rb.joues
        ry = 0.92 - 0.03 * rb.joues
        self.assertLess(rx / ry, 1.40, "rapport largeur/hauteur de %.2f" % (rx / ry))

    # LE TEST DE LA POSE « GRIMPE » A ÉTÉ RETIRÉ AVEC ELLE.
    #
    # Il vérifiait que les pattes avant montent au-dessus de la tête, ce qui était le correctif
    # d'un défaut réel : elles étaient tracées avant le corps, qui les recouvrait. Le correctif
    # a tenu, la pose se lisait — et l'utilisateur a tout de même fait retirer l'animation,
    # parce qu'une escalade au plafond n'allait avec rien d'autre de ce que fait le chat. Le
    # test disparaît avec son sujet plutôt que de rester à vide.

    def test_aucune_pose_ne_deborde_de_sa_case(self):
        from PySide6.QtGui import QImage, QPainter
        for pose in self.C.POSES:
            i = QImage(80, 80, QImage.Format_ARGB32)
            i.fill(0)
            p = QPainter(i)
            try:
                self.C.dessiner(p, self.C.robe("manul"), "C", pose, 80,
                                anim=self.C.Anim(t=0.5, saut=0.4))
            finally:
                p.end()
            bord = [(x, y) for y in (0, 79) for x in range(80)
                    if i.pixelColor(x, y).alpha() > 0]
            bord += [(x, y) for x in (0, 79) for y in range(80)
                     if i.pixelColor(x, y).alpha() > 0]
            self.assertEqual(bord, [], "la pose « %s » touche le bord" % pose)

    def test_balayage_complet_des_debordements(self):
        """Toutes les robes, toutes les poses, tous les styles, plusieurs instants, adulte et
        chaton. Ce balayage a trouvé vingt-sept débordements que l'essai à un seul instant
        laissait passer, TOUS sur des robes à queue touffue : le trait de la queue y est plus
        large, et la marge du sprite avait été mesurée sur une queue ordinaire. Rentrer les
        trajets un par un n'aurait traité que les cas déjà vus.
        """
        from PySide6.QtGui import QImage, QPainter
        fautifs = []
        for rb in self.C.ROBES:
            for pose in self.C.POSES:
                for style in ("A", "C"):
                    for k in (0, 6, 12, 18):
                        for chaton in (False, True):
                            i = QImage(80, 80, QImage.Format_ARGB32)
                            i.fill(0)
                            p = QPainter(i)
                            try:
                                self.C.dessiner(p, rb, style, pose, 80,
                                                anim=self.C.Anim(t=k * 0.33,
                                                                 saut=(k % 4) / 3.0),
                                                chaton=chaton)
                            finally:
                                p.end()
                            bord = [1 for y in (0, 79) for x in range(80)
                                    if i.pixelColor(x, y).alpha() > 0]
                            bord += [1 for x in (0, 79) for y in range(80)
                                     if i.pixelColor(x, y).alpha() > 0]
                            if bord:
                                fautifs.append((rb.cle, pose, style, chaton))
        self.assertEqual(fautifs, [], "%d images débordent, par exemple %s"
                                      % (len(fautifs), fautifs[:4]))

    def test_la_marge_tient_compte_de_l_epaisseur_de_la_queue(self):
        """C'est la propriété qui rend le balayage ci-dessus durable : une pose ajoutée demain
        ne rouvrira pas le défaut, puisque la marge connaît l'épaisseur du trait."""
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "chat_sprite.py").read_text(encoding="utf-8")
        self.assertIn("MARGE = 0.88 - 0.035 * rb.queue_touffue", src)

    def test_il_n_y_a_plus_d_ondes_sonores(self):
        """« met pas les vagues censées représenter le miaulement ». Ce sprite est un petit
        animal dessiné, pas une bande dessinée."""
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "chat_sprite.py").read_text(encoding="utf-8")
        self.assertNotIn("drawArc(QRectF(26", src, "les arcs de ronronnement sont revenus")

    def test_il_ne_miaule_plus_parce_qu_on_le_tient(self):
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "chat_fenetre.py").read_text(encoding="utf-8")
        self.assertNotIn("monotonic() - self._appui > 10.0", src)

    def test_la_souris_est_capturee_pendant_le_port(self):
        """Sans capture, la fenêtre se replace sous le curseur à chaque image et le clic de
        relâchement part parfois à la fenêtre d'en dessous."""
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "chat_fenetre.py").read_text(encoding="utf-8")
        self.assertIn("grabMouse()", src)
        self.assertIn("releaseMouse()", src)
        self.assertIn("_verifier_la_prise", src)


class LesAlluresVarient(unittest.TestCase):
    """« fais aussi des vitesses de déplacement changeant aléatoirement dans un intervalle,
    pareil hauteur de saut »."""

    def test_deux_chats_n_ont_pas_le_meme_temperament(self):
        import random
        from lilian.ui.chat_vie import Cerveau
        vus = {round(Cerveau(_rng=random.Random(g)).vivacite, 3) for g in range(20)}
        self.assertGreater(len(vus), 15, "les tempéraments se répètent")
        for v in vus:
            self.assertGreater(v, 0.5)
            self.assertLess(v, 1.6)

    def test_le_temperament_n_est_jamais_nul(self):
        """Il MULTIPLIE la vitesse : laissé à zéro, le chat resterait cloué sur place."""
        import random
        from lilian.ui.chat_vie import Cerveau
        for g in range(30):
            self.assertGreater(Cerveau(_rng=random.Random(g)).vivacite, 0.0)

    def test_les_hauteurs_de_saut_forment_un_continuum(self):
        import random
        from lilian.ui.chat_vie import Cerveau, Monde
        hauteurs = set()
        for g in range(6):
            c = Cerveau(_rng=random.Random(g))
            m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
            c.x, c.y = 300.0, m.sol
            for _ in range(30000):
                avant = c.etat
                c.avancer(1 / 60.0, m)
                if c.etat == "saut" and avant != "saut":
                    hauteurs.add(round(c._saut_h, 1))
        self.assertGreater(len(hauteurs), 15,
                           "seulement %d hauteurs distinctes" % len(hauteurs))

    def test_un_chat_se_deplace_vraiment(self):
        """La contre-épreuve du tempérament : un facteur mal posé immobilise l'animal."""
        import random
        from lilian.ui.chat_vie import Cerveau, Monde
        c = Cerveau(_rng=random.Random(4))
        m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
        c.x, c.y = 300.0, m.sol
        depart = c.x
        loin = 0.0
        for _ in range(20000):
            c.avancer(1 / 60.0, m)
            loin = max(loin, abs(c.x - depart))
        self.assertGreater(loin, 120.0, "le chat n'a parcouru que %.0f px" % loin)


class LaMusiqueAccepteLesFichiersDeLUtilisateur(unittest.TestCase):
    """« pour la musique prend les mp4, extrait l'audio et met le dans la partie musique ».

    La lecture reste sur `QSoundEffect`, qui ne connaît que le WAV et ne dépend d'aucun codec —
    ce choix tient toujours pour un fond sonore qui tourne des heures. C'est à l'ENTRÉE que le
    refus n'avait pas lieu d'être : on décode une fois, à l'import.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()

    def test_la_conversion_existe_et_rend_none_sur_un_fichier_absent(self):
        from lilian import ambiance
        self.assertTrue(callable(ambiance.convertir_en_wav))
        self.assertIsNone(ambiance.convertir_en_wav("/n/existe/vraiment/pas.mp4"))

    def test_le_nom_de_la_conversion_est_stable_et_suit_le_fichier(self):
        """Redésigner le même fichier doit retrouver la conversion déjà faite ; le modifier
        doit en refaire une."""
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        f = d / "Mon Morceau (démo).mp3"
        f.write_bytes(b"x" * 100)
        a = ambiance._nom_de_fichier_sur(f)
        self.assertEqual(a, ambiance._nom_de_fichier_sur(f))
        f.write_bytes(b"x" * 200)
        self.assertNotEqual(a, ambiance._nom_de_fichier_sur(f))
        self.assertNotIn("(", a)
        self.assertNotIn(" ", a)

    def test_le_selecteur_accepte_audio_et_video(self):
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "musique.py").read_text(encoding="utf-8")
        for ext in ("*.mp3", "*.mp4", "*.flac", "*.ogg", "*.m4a"):
            self.assertIn(ext, src, "le sélecteur refuse %s" % ext)

    def test_un_wav_reste_accepte_tel_quel(self):
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        f = d / "deja.wav"
        import wave
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(ambiance.TAUX)
            w.writeframes(b"\x00\x00" * ambiance.TAUX)
        self.assertTrue(ambiance.est_lisible(f))


if __name__ == "__main__":
    unittest.main()
