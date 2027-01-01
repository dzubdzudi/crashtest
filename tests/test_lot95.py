"""Lot 95 — le comportement du chat, éprouvé sans regarder l'écran.

Un comportement mêlé au dessin ne s'éprouve qu'à l'œil, donc ne s'éprouve pas : il faudrait
rester devant l'écran dix minutes pour voir si le chat finit par dormir, et une demi-heure pour
le voir grimper. `lilian.ui.chat_vie` ne connaît pas Qt pour cette raison précise — on l'avance
de mille secondes en une milliseconde, et l'on vérifie ce qui s'est passé.
"""
import os
import random
import sys
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from lilian.ui.chat_vie import Cerveau, Monde   # noqa: E402

PAS = 0.033


def _simuler(secondes, graine=1, mode="bas", ecran=(0, 0, 1280, 800), taille=80):
    m = Monde(ecran[0], ecran[1], ecran[2], ecran[3], (640.0, 400.0), taille)
    c = Cerveau(mode=mode, _rng=random.Random(graine))
    c.x, c.y = ecran[0] + 300.0, m.sol
    vus, hors, traces = Counter(), 0, []
    for _ in range(int(secondes / PAS)):
        c.avancer(PAS, m)
        vus[c.etat] += 1
        traces.append(c.etat)
        if not (m.gauche - 0.5 <= c.x <= m.droite + 0.5
                and m.plafond - 0.5 <= c.y <= m.sol + 0.5):
            hors += 1
    return c, m, vus, hors, traces


class LeChatNeSortJamaisDeL_ecran(unittest.TestCase):
    """La seule faute qui se voit tout de suite et qu'on ne peut pas rattraper."""

    def test_sur_un_quart_d_heure_et_plusieurs_graines(self):
        for graine in range(6):
            _c, _m, _vus, hors, _tr = _simuler(900, graine)
            self.assertEqual(hors, 0, "graine %d : %d images hors de l'écran" % (graine, hors))

    def test_meme_sur_un_ecran_minuscule(self):
        """Un écran plus petit que deux fois le chat ne doit pas le faire sortir non plus."""
        _c, _m, _vus, hors, _tr = _simuler(300, 3, ecran=(0, 0, 200, 150))
        self.assertEqual(hors, 0)

    def test_et_sur_un_ecran_qui_ne_commence_pas_a_zero(self):
        """Un second moniteur a des coordonnées décalées — un bornage écrit pour un écran à
        l'origine y enverrait le chat dans le vide."""
        _c, _m, _vus, hors, _tr = _simuler(300, 4, ecran=(1920, -200, 1280, 1024))
        self.assertEqual(hors, 0)


class IlFaitBeaucoupDeChosesDifferentes(unittest.TestCase):

    def test_toutes_les_activites_de_repos_finissent_par_arriver(self):
        vus = Counter()
        for graine in range(8):
            _c, _m, v, _h, _t = _simuler(600, graine)
            vus.update(v)
        for quoi in ("assis", "marche", "course", "toilette", "dort", "boule", "etire",
                     "affut", "debout"):
            self.assertGreater(vus[quoi], 0, "%s n'arrive jamais" % quoi)

    def test_il_ne_refait_jamais_deux_fois_de_suite_la_meme_activite(self):
        """Un tirage indépendant ramène la même activité une fois sur N, et cela se remarque."""
        for graine in range(5):
            _c, _m, _v, _h, traces = _simuler(900, graine)
            suite = [e for i, e in enumerate(traces) if i == 0 or traces[i - 1] != e]
            repos = {"assis", "toilette", "debout", "dort", "boule", "etire", "affut"}
            for a, b in zip(suite, suite[1:]):
                if a in repos and b in repos:
                    self.assertNotEqual(a, b, "graine %d : %s enchaîné sur lui-même" % (graine, a))

    def test_il_bouge_plus_qu_il_ne_dort(self):
        """Un vrai chat dort seize heures par jour ; celui-ci est une présence à l'écran."""
        vus = Counter()
        for graine in range(6):
            _c, _m, v, _h, _t = _simuler(900, graine)
            vus.update(v)
        total = sum(vus.values())
        sommeil = (vus["dort"] + vus["boule"]) / total
        mouvement = (vus["marche"] + vus["course"] + vus["grimpe"]
                     + vus["accroche"] + vus["tombe"]) / total
        self.assertLess(sommeil, 0.45, "il dort %.0f %% du temps" % (100 * sommeil))
        self.assertGreater(mouvement, 0.25, "il bouge %.0f %% du temps" % (100 * mouvement))


class LaGrimpeEstUneSequenceEtNonUnHasard(unittest.TestCase):
    """Monter, traverser le plafond la tête en bas, lâcher, tomber, atterrir — dans cet ordre."""

    def test_elle_arrive_et_va_jusqu_au_bout(self):
        vus = Counter()
        for graine in range(8):
            _c, _m, v, _h, _t = _simuler(900, graine)
            vus.update(v)
        for etape in ("grimpe", "accroche", "tombe", "atterrit"):
            self.assertGreater(vus[etape], 0, "%s n'arrive jamais" % etape)

    def test_l_ordre_des_etapes_est_toujours_respecte(self):
        """On ne tombe pas avant d'avoir grimpé. Une séquence est là pour cela.

        LE TEST NE DÉCOUPE PLUS PAR QUATRE.
        Première version : elle relevait les quatre états de la grimpe, les découpait en
        tranches de quatre et comparait chaque tranche à la suite attendue. Cela supposait que
        ces quatre états n'arrivent QUE pendant une escalade — ce qui a cessé d'être vrai le
        jour où le chat s'est mis à sauter tout seul, puisqu'un bond se termine lui aussi par
        « atterrit ». Le découpage se décalait alors d'un cran et le test criait au désordre
        alors que les escalades étaient parfaitement ordonnées.

        On vérifie maintenant l'invariant lui-même, qui ne dépend d'aucun découpage : on ne
        s'accroche qu'après avoir grimpé, et on ne tombe qu'après s'être accroché.
        """
        for graine in range(8):
            _c, _m, _v, _h, traces = _simuler(900, graine)
            suite = [e for i, e in enumerate(traces)
                     if e in ("grimpe", "accroche", "tombe")
                     and (i == 0 or traces[i - 1] != e)]
            precedent = None
            for e in suite:
                if e == "accroche":
                    self.assertEqual(precedent, "grimpe",
                                     "graine %d : accroché sans avoir grimpé (%s)"
                                     % (graine, suite))
                elif e == "tombe":
                    self.assertEqual(precedent, "accroche",
                                     "graine %d : tombé sans être accroché (%s)"
                                     % (graine, suite))
                precedent = e

    def test_il_monte_vraiment_jusqu_au_plafond(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(1))
        c.x, c.y = 600.0, m.sol
        c._lancer_la_grimpe(m)
        plus_haut = m.sol
        for _ in range(4000):
            c.avancer(PAS, m)
            plus_haut = min(plus_haut, c.y)
            if c.etat == "atterrit":
                break
        self.assertLessEqual(plus_haut, m.plafond + 1.0, "il doit atteindre le haut de l'écran")
        self.assertEqual(c.etat, "atterrit")
        self.assertAlmostEqual(c.y, m.sol, delta=1.0, msg="et redescendre au sol")

    def test_il_traverse_l_ecran_au_plafond(self):
        """Partir d'un bord pour y revenir ne montrerait rien : c'est la traversée qui compte."""
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(2))
        c.x, c.y = 100.0, m.sol
        c._lancer_la_grimpe(m)
        depart = None
        parcouru = 0.0
        for _ in range(6000):
            avant = c.x
            c.avancer(PAS, m)
            if c.etat == "accroche":
                if depart is None:
                    depart = c.x
                parcouru += abs(c.x - avant)
            elif depart is not None:
                break
        self.assertIsNotNone(depart, "il ne s'est jamais accroché")
        self.assertGreater(parcouru, m.largeur * 0.5,
                           "il doit traverser, pas faire deux pas")

    def test_la_chute_accelere(self):
        """Une chute à vitesse constante se lit comme un ascenseur."""
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(3))
        c.x, c.y = 600.0, m.plafond
        c.etat, c.reste, c.vy = "tombe", 30.0, 0.0
        vitesses = []
        for _ in range(60):
            avant = c.y
            c.avancer(PAS, m)
            vitesses.append(c.y - avant)
            if c.etat != "tombe":
                break
        self.assertGreater(vitesses[-1], vitesses[0], "la chute doit accélérer")


class IlReagitAuLogiciel(unittest.TestCase):
    """« on voit le chat lever sa tête dans la direction de la molécule »"""

    def _assis(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(7))
        c.x, c.y = 200.0, m.sol
        c.etat, c.reste = "assis", 8.0
        return c, m

    def test_il_leve_la_tete_dans_la_bonne_direction(self):
        c, m = self._assis()
        c.regarder(1100.0, 100.0)
        c.avancer(PAS, m)
        self.assertEqual(c.etat, "regarde")
        self.assertGreater(c.regard[0], 0.3, "la chose est à DROITE")
        self.assertLess(c.regard[1], -0.3, "et en HAUT")

    def test_il_se_tourne_vers_ce_qu_il_regarde(self):
        """Un chat qui fixe quelque chose derrière lui, la tête à l'envers, fait peur.

        LA CONVENTION A ÉTÉ CORRIGÉE, ET CE TEST GARDAIT L'ERREUR. Le sprite est dessiné tourné
        vers la GAUCHE, donc `miroir` doit être levé pour aller à DROITE. Huit endroits posaient
        l'inverse, et ce test exigeait lui aussi l'inverse — il confirmait donc le défaut au lieu
        de l'attraper. C'est ce que l'utilisateur a vu à l'écran : un chat qui glisse à reculons.
        Le test porte maintenant sur le SENS et non sur la valeur du drapeau.
        """
        c, m = self._assis()
        c.x = 600.0
        c.miroir = True
        c.regarder(10.0, 700.0)              # loin à GAUCHE
        c.avancer(PAS, m)
        self.assertFalse(c.miroir, "tourné vers la gauche : le sprite n'est pas retourné")
        c.regarder(1270.0, 700.0)            # loin à DROITE
        c.avancer(PAS, m)
        self.assertTrue(c.miroir, "tourné vers la droite : le sprite est retourné")

    def test_il_marche_du_cote_ou_il_regarde(self):
        """Le défaut se voyait surtout en marchant : il avançait dos devant."""
        c, m = self._assis()
        c.x = 600.0
        c.cible_x, c.cible_y = 1200.0, None
        c.etat, c.reste = "marche", 30.0
        c.avancer(PAS, m)
        self.assertTrue(c.miroir, "il va à droite, donc le sprite est retourné")
        c.cible_x = 100.0
        c.avancer(PAS, m)
        self.assertFalse(c.miroir, "il va à gauche, donc le sprite reste tel quel")

    def test_endormi_il_s_etire_d_abord(self):
        """On ne passe pas du sommeil à l'attention en une image.

        Le réveil compte maintenant plusieurs temps, et il commence tantôt par un sursaut,
        tantôt par le simple relevé de tête. Ce qui doit rester vrai dans TOUS les cas, et qui
        est le fond du test, c'est qu'un étirement vienne avant que le chat reprenne ses
        esprits : c'est le geste qui dit qu'il dormait.
        """
        for graine in range(12):
            c, m = self._assis()
            c._rng = random.Random(graine)
            c.etat, c.reste = "dort", 20.0
            c.regarder(900.0, 200.0)
            self.assertIn(c.etat, ("reveil", "surprise"),
                          "graine %d : réveil sans transition (%s)" % (graine, c.etat))
            self.assertIn("etire", list(c.sequence),
                          "graine %d : il se réveille sans s'étirer" % graine)

    def test_le_regard_retombe_tout_seul(self):
        c, m = self._assis()
        c.regarder(1100.0, 100.0, duree=0.5)
        for _ in range(int(4.0 / PAS)):
            c.avancer(PAS, m)
        self.assertLess(abs(c.regard[0]) + abs(c.regard[1]), 0.15,
                        "il ne doit pas fixer le vide indéfiniment")

    def test_il_ne_court_pas_apres_chaque_trait_de_crayon(self):
        """La fonction est branchée sur les écouteurs de la molécule : elle est appelée à chaque
        trait. S'il se déplaçait, dessiner deviendrait insupportable."""
        c, m = self._assis()
        depart = c.x
        for _ in range(40):
            c.regarder(1100.0, 100.0)
            c.avancer(PAS, m)
        self.assertAlmostEqual(c.x, depart, delta=0.5)

    def test_porte_il_ne_regarde_plus_ailleurs(self):
        c, m = self._assis()
        c.prendre()
        c.regarder(1100.0, 100.0)
        self.assertEqual(c.etat, "porte")
        self.assertIsNone(c.interet)


class OnPeutLePrendreEtLeLacher(unittest.TestCase):

    def test_lache_en_l_air_il_tombe(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(4))
        c.x, c.y = 600.0, 100.0
        c.prendre()
        c.poser(m)
        self.assertEqual(c.etat, "tombe")
        for _ in range(int(6.0 / PAS)):
            c.avancer(PAS, m)
            if c.etat == "atterrit":
                break
        self.assertEqual(c.etat, "atterrit")
        self.assertAlmostEqual(c.y, m.sol, delta=1.0)

    def test_lache_au_sol_il_se_receptionne(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(4))
        c.x, c.y = 600.0, m.sol
        c.prendre()
        c.poser(m)
        self.assertEqual(c.etat, "atterrit")

    def test_porte_il_ne_bouge_plus_tout_seul(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(4))
        c.x, c.y = 600.0, m.sol
        c.prendre()
        x0, y0 = c.x, c.y
        for _ in range(200):
            c.avancer(PAS, m)
        self.assertEqual((c.x, c.y), (x0, y0))


class LaChasseSuitLeCurseur(unittest.TestCase):
    """Touche X."""

    def test_il_se_rapproche_du_curseur(self):
        """La chasse est faite de PAUSES : il guette, il feinte, puis il détale. Cinq secondes
        ne suffisent donc pas toujours — c'était la durée de l'ancienne poursuite en ligne
        droite, qui n'avait pas d'étapes. On lui laisse quinze secondes, ce qui reste très
        court pour traverser mille pixels en s'arrêtant sans cesse."""
        m = Monde(0, 0, 1280, 800, (1100.0, 760.0), 80)
        c = Cerveau(_rng=random.Random(8))
        c.x, c.y = 100.0, m.sol
        c.chasse = True
        c.reste = 0.0
        ecart = abs(c.x + m.taille / 2 - m.curseur[0])
        for _ in range(int(15.0 / PAS)):
            c.avancer(PAS, m)
        self.assertLess(abs(c.x + m.taille / 2 - m.curseur[0]), ecart / 2.0)

    def test_il_reste_au_sol_en_chassant(self):
        """Il saute, il ne vole pas."""
        m = Monde(0, 0, 1280, 800, (1100.0, 20.0), 80)
        c = Cerveau(_rng=random.Random(8))
        c.x, c.y = 100.0, m.sol
        c.chasse = True
        for _ in range(int(5.0 / PAS)):
            c.avancer(PAS, m)
            self.assertAlmostEqual(c.y, m.sol, delta=1.0)


class ChaquePoseEstDessinable(unittest.TestCase):
    """Les dix-neuf poses, et leurs tables."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_chaque_pose_a_sa_queue_et_ses_marques(self):
        for pose in self.C.POSES:
            self.assertIn(pose, self.C._QUEUES, "%s n'a pas de queue" % pose)
            self.assertIn(pose, self.C._RAYURES, "%s n'a pas de marques" % pose)

    def test_le_cerveau_ne_demande_que_des_poses_qui_existent(self):
        """Une pose inconnue lève une exception dans le dessin : ce serait un plantage à
        l'affichage, au moment précis où le chat fait quelque chose de nouveau."""
        vues = set()
        for graine in range(8):
            _c, _m, v, _h, _t = _simuler(600, graine)
            vues.update(v)
        inconnues = sorted(v for v in vues if v not in self.C.POSES and v != "porte")
        self.assertEqual(inconnues, [], "états sans pose : %s" % inconnues)

    def test_le_regard_et_le_miroir_changent_le_dessin(self):
        from PySide6.QtGui import QImage, QPainter

        def image(**kw):
            im = QImage(80, 80, QImage.Format_ARGB32)
            im.fill(0)
            p = QPainter(im)
            try:
                self.C.dessiner(p, self.C.robe("roux-tigre"), "C", "assis", 80, **kw)
            finally:
                p.end()
            return im

        base = image()
        for quoi, kw in (("miroir", {"miroir": True}), ("regard", {"regard": (1.0, -1.0)})):
            autre = image(**kw)
            diff = sum(1 for y in range(80) for x in range(80)
                       if base.pixelColor(x, y).rgba() != autre.pixelColor(x, y).rgba())
            self.assertGreater(diff, 60, "%s ne change rien au dessin" % quoi)


if __name__ == "__main__":
    unittest.main()


class LaCaresseDemandeUnVraiGeste(unittest.TestCase):
    """« en agitant le curseur sur son corps ça le caresse »"""

    def _assis(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(_rng=random.Random(1))
        c.x, c.y = 300.0, m.sol
        c.etat, c.reste = "assis", 30.0
        return c, m

    def test_un_va_et_vient_franc_le_fait_ronronner(self):
        c, m = self._assis()
        for k in range(40):
            c.frotter(12.0 if k % 2 else -12.0, 3.0, PAS)
            c.avancer(PAS, m)
        self.assertEqual(c.etat, "caresse")

    def test_une_simple_traversee_ne_suffit_pas(self):
        """Quelqu'un dont le curseur passe sur le chat pour aller ailleurs ne le caresse pas."""
        c, m = self._assis()
        for _ in range(12):
            c.frotter(7.0, 0.0, 0.05)
            c.avancer(0.05, m)
        self.assertEqual(c.etat, "assis")

    def test_l_agitation_s_oublie(self):
        """Sans oubli, deux passages séparés d'une minute s'additionneraient et le chat se
        mettrait à ronronner tout seul."""
        c, m = self._assis()
        for _ in range(8):
            c.frotter(20.0, 0.0, PAS)
        reste = c.agitation
        for _ in range(int(5.0 / PAS)):
            c.avancer(PAS, m)
        self.assertLess(c.agitation, reste * 0.1)

    def test_porte_il_ne_se_laisse_pas_caresser(self):
        c, m = self._assis()
        c.prendre()
        for k in range(60):
            c.frotter(15.0 if k % 2 else -15.0, 0.0, PAS)
        self.assertEqual(c.etat, "porte")


class IlDortSurLesBoutons(unittest.TestCase):
    """« il pourrait se mettre en boule pour dormir à des endroits au pif comme sur un bouton
    pour nous empêcher d'y accéder »"""

    BOUTONS = [(100.0, 700.0, 90.0, 30.0), (400.0, 710.0, 120.0, 30.0), (900.0, 200.0, 80.0, 28.0)]

    def test_il_va_parfois_dormir_sur_un_bouton(self):
        trouve = 0
        for graine in range(6):
            m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80, list(self.BOUTONS))
            c = Cerveau(_rng=random.Random(graine))
            c.x, c.y = 600.0, m.sol
            for _ in range(int(900 / PAS)):
                c.avancer(PAS, m)
                if c.etat in ("dort", "boule"):
                    for bx, _by, bw, _bh in self.BOUTONS:
                        if bx - 80 <= c.x <= bx + bw:
                            trouve += 1
                            break
        self.assertGreater(trouve, 0, "il ne dort jamais sur un bouton")

    def test_il_dort_aussi_ailleurs(self):
        """Toujours sur un bouton serait une obsession, pas un chat."""
        places = set()
        for graine in range(6):
            m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80, list(self.BOUTONS))
            c = Cerveau(_rng=random.Random(graine))
            c.x, c.y = 600.0, m.sol
            for _ in range(int(600 / PAS)):
                c.avancer(PAS, m)
                if c.etat in ("dort", "boule"):
                    places.add(round(c.x / 40))
        self.assertGreater(len(places), 3, "il dort toujours au même endroit")

    def test_en_mode_bas_il_ne_vise_que_les_boutons_qu_il_peut_atteindre(self):
        """Sans ce filtre, il partirait se coucher dans le vide au milieu de l'écran.

        Les deux premiers boutons sont au ras du sol, le troisième est à mi-hauteur. Un chat
        qui marche au sol ne peut viser que les deux premiers.
        """
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80, list(self.BOUTONS))
        atteignables = [b for b in self.BOUTONS if abs(b[1] - m.sol) < m.taille * 1.6]
        self.assertEqual(len(atteignables), 2, "le jeu d'essai doit contenir un bouton trop haut")
        centres = sorted(round(bx + bw / 2.0 - m.taille / 2.0) for bx, _by, bw, _bh in atteignables)
        c = Cerveau(mode="bas", _rng=random.Random(3))
        vises = set()
        for _ in range(60):
            c.x, c.y = 600.0, m.sol
            c.cible_x = None
            c._aller_dormir_sur_un_bouton("boule", m)
            if c.cible_x is not None:
                vises.add(round(c.cible_x))
            self.assertIsNone(c.cible_y, "en mode bas, il ne vise jamais une hauteur")
        self.assertTrue(vises, "il ne vise jamais aucun bouton")
        self.assertTrue(vises <= set(centres),
                        "il vise un bouton hors d'atteinte : %s contre %s" % (sorted(vises), centres))

    def test_sans_bouton_il_dort_quand_meme(self):
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80, [])
        c = Cerveau(_rng=random.Random(5))
        c.x, c.y = 600.0, m.sol
        c._aller_dormir_sur_un_bouton("boule", m)
        self.assertEqual(c.etat, "boule")


class LaChasseEstFaiteDePausesEtDeSauts(unittest.TestCase):
    """« avec plein de sauts différents possible, des feintes, une course »"""

    def _chasse(self, secondes=60.0, graine=4):
        import math as _m
        m = Monde(0, 0, 1280, 800, (900.0, 760.0), 80)
        c = Cerveau(_rng=random.Random(graine))
        c.x, c.y = 200.0, m.sol
        c.chasse, c.reste = True, 0.0
        etats, etapes, hauteurs = Counter(), Counter(), set()
        for k in range(int(secondes / 0.02)):
            m.curseur = (900.0 + 260 * _m.sin(k * 0.004), 760.0)
            c.avancer(0.02, m)
            etats[c.etat] += 1
            etapes[c._etape_chasse] += 1
            if c.etat == "saut":
                hauteurs.add(round(m.sol - c.y))
        return c, m, etats, etapes, hauteurs

    def test_il_guette_court_feinte_et_bondit(self):
        """Et, depuis, il attrape ou il rate — ce qui est le fond de la chasse.

        « atterrit » a disparu de la liste attendue, et c'est voulu : un bond de chasse ne se
        termine plus par une réception neutre mais par une PRISE ou un RATÉ. Une chasse dont
        tous les sauts se valaient n'était qu'une agitation ; c'est l'issue qui en fait un jeu.
        """
        _c, _m, etats, etapes, _h = self._chasse()
        for quoi in ("affut", "course", "saut", "attrape", "rate"):
            self.assertGreater(etats[quoi], 0, "%s n'arrive jamais" % quoi)
        self.assertGreater(etapes["feinte"], 0, "il ne feinte jamais")

    def test_il_ne_reussit_ni_toujours_ni_jamais(self):
        """Un chat qui attrape à tous les coups, ou jamais, ne joue pas.

        Le guidage du bond est réglé pour viser 55 à 65 % de réussite contre un curseur qui
        bouge. Les deux bornes comptent autant l'une que l'autre : à 80 %, l'issue du saut ne
        voulait plus rien dire, et c'est ce que mesurait la version précédente du moteur.
        """
        import math as _m
        pris = rate = 0
        for graine in range(4):
            c = Cerveau(_rng=random.Random(graine))
            c.chasse = True
            m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
            c.x, c.y = 300.0, m.sol
            for k in range(30000):
                m.curseur = (640.0 + 300 * _m.sin(k / 190.0) + 90 * _m.sin(k / 37.0), 760.0)
                avant = c.etat
                c.avancer(0.02, m)
                if c.etat != avant:
                    if c.etat == "attrape":
                        pris += 1
                    elif c.etat == "rate":
                        rate += 1
        total = pris + rate
        self.assertGreater(total, 40, "trop peu de bonds pour conclure")
        part = pris / total
        self.assertGreater(part, 0.40, "il rate presque tout (%.0f %% de prises)" % (100 * part))
        self.assertLess(part, 0.80, "il attrape presque tout (%.0f %% de prises)" % (100 * part))

    def test_les_sauts_sont_de_hauteurs_differentes(self):
        """Un seul saut répété se lit comme un automate."""
        _c, _m, _e, _s, hauteurs = self._chasse()
        self.assertGreater(len(hauteurs), 10)
        self.assertGreater(max(hauteurs), 50.0, "il doit y avoir de vrais bonds")

    def test_il_finit_par_rattraper_le_curseur(self):
        c, m, _e, _s, _h = self._chasse()
        self.assertLess(abs(c.x + m.taille / 2.0 - m.curseur[0]), 120.0)

    def test_il_retombe_toujours_au_sol(self):
        """Il saute, il ne vole pas : à la fin de chaque bond il est au sol."""
        m = Monde(0, 0, 1280, 800, (700.0, 760.0), 80)
        c = Cerveau(_rng=random.Random(6))
        c.x, c.y = 300.0, m.sol
        c.chasse, c.reste = True, 0.0
        for _ in range(int(40 / 0.02)):
            c.avancer(0.02, m)
            if c.etat not in ("saut",):
                self.assertAlmostEqual(c.y, m.sol, delta=1.0)

    def test_la_chasse_a_la_main_entiere(self):
        """Premier essai : `_chasser` choisissait l'étape et `_decider` la remplaçait par
        « assis » — le chat restait assis pendant que son automate courait."""
        _c, _m, etats, _s, _h = self._chasse()
        self.assertEqual(etats["assis"], 0, "le repos ne doit pas s'immiscer dans la chasse")


class LeModeLibreVautAutantQueLeModeBas(unittest.TestCase):
    """« fais tout aussi mode libre »"""

    def test_il_ne_sort_pas_de_l_ecran_non_plus(self):
        for graine in range(5):
            _c, _m, _v, hors, _t = _simuler(900, graine, mode="libre")
            self.assertEqual(hors, 0)

    def test_il_quitte_vraiment_le_sol(self):
        hauteurs = set()
        for graine in range(4):
            m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
            c = Cerveau(mode="libre", _rng=random.Random(graine))
            c.x, c.y = 300.0, m.sol
            for _ in range(int(600 / PAS)):
                c.avancer(PAS, m)
                hauteurs.add(round((m.sol - c.y) / 60))
        self.assertGreater(len(hauteurs), 4, "en mode libre il doit occuper la hauteur")

    def test_il_grimpe_aussi_en_mode_libre(self):
        """La grimpe était réservée au mode « bas ». C'est pourtant en mode libre qu'un chat
        accroché au plafond a le plus de sens."""
        vus = Counter()
        for graine in range(5):
            _c, _m, v, _h, _t = _simuler(900, graine, mode="libre")
            vus.update(v)
        for etape in ("grimpe", "accroche", "tombe"):
            self.assertGreater(vus[etape], 0, "%s n'arrive jamais en mode libre" % etape)

    def test_la_pose_devient_grimpe_quand_il_monte(self):
        """Un chat qui se déplace verticalement en pose « marche » a l'air de léviter."""
        m = Monde(0, 0, 1280, 800, (640.0, 400.0), 80)
        c = Cerveau(mode="libre", _rng=random.Random(2))
        c.x, c.y = 300.0, m.sol
        c.etat, c.reste = "marche", 30.0
        c.cible_x, c.cible_y = 305.0, m.plafond
        c.avancer(PAS, m)
        self.assertEqual(c.pose(), "grimpe")
        c.cible_x, c.cible_y = 1200.0, c.y + 2.0
        self.assertEqual(c.pose(), "marche")
