"""Lot 93 — le Lacrimosa chanté, et le chat : robes, styles, manuls.

Deux sujets sans rapport, réunis par ce qu'ils ont en commun : ce sont deux choses que je ne peux
pas juger moi-même. Je n'entends pas ce que je synthétise, et je ne vois un dessin que par ce que
j'en mesure. Les tests ci-dessous ne disent donc pas « c'est beau » ni « c'est juste » : ils
gardent les propriétés VÉRIFIABLES — ambitus, tempo, contraste, encombrement — et surtout ils
gardent les traits qui font qu'un manul est un manul et non un chat gris.
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))


def _appli():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LeLacrimosaEstLaLigneDeChant(unittest.TestCase):
    """Relevé sur deux descriptions concordantes de la partition, pas écrit de mémoire."""

    @classmethod
    def setUpClass(cls):
        from lilian import ambiance
        cls.A = ambiance
        cls.chant = ambiance._LACRIMOSA_CHANT

    def _h(self, n):
        return self.A.hauteur(n[2])

    def test_l_ambitus_est_celui_de_la_partition(self):
        """Do♯4 à la5. Une note hors de là signalerait une ligne inventée."""
        self.assertEqual(min(self.chant, key=self._h)[2], "C#4")
        self.assertEqual(max(self.chant, key=self._h)[2], "A5")

    def test_les_deux_extremes_ne_paraissent_qu_une_fois_chacun(self):
        """Le relevé est formel : UN la aigu, sur « reus », et UN do♯ grave, sur « requiem »."""
        for note in ("A5", "C#4"):
            occ = [n for n in self.chant if n[2] == note]
            self.assertEqual(len(occ), 1, "%s paraît %d fois" % (note, len(occ)))
            self.assertEqual(occ[0][3], "re", "%s doit tomber sur la syllabe « re- »" % note)

    def test_judicandus_monte_par_demi_tons(self):
        """Mi♭, mi, fa, fa♯, sol, sol♯ puis le la : six demi-tons consécutifs, sans trou."""
        montee = [n for n in self.chant if 24.0 <= n[0] <= 30.0]
        self.assertEqual([n[2] for n in montee],
                         ["Eb5", "E5", "F5", "F#5", "G5", "G#5", "A5"])
        for a, b in zip(montee, montee[1:]):
            rapport = self.A.hauteur(b[2]) / self.A.hauteur(a[2])
            self.assertAlmostEqual(rapport, 2 ** (1 / 12), places=6,
                                   msg="%s -> %s n'est pas un demi-ton" % (a[2], b[2]))

    def test_qua_resurget_remonte_du_re_au_re(self):
        """« une note brève par temps » : huit notes, une par temps, sur une octave."""
        montee = [n for n in self.chant if 16.0 <= n[0] <= 23.0]
        self.assertEqual([n[2] for n in montee], ["D4", "E4", "F4", "G4", "A4", "B4", "C5", "D5"])
        self.assertAlmostEqual(self.A.hauteur("D5") / self.A.hauteur("D4"), 2.0, places=6)
        for n in montee[:-1]:
            self.assertLess(n[1], 0.7, "une note BRÈVE, suivie d'un silence")

    def test_le_choeur_entre_apres_deux_mesures_de_cordes(self):
        """Huit temps de 12/8 à quatre temps : le chant ne commence pas avant."""
        self.assertEqual(min(n[0] for n in self.chant), 8.0)

    def test_le_tempo_est_le_larghetto_ecrit(self):
        """44 à 48 à la noire pointée. L'ancien réglage valait 87 : le double."""
        m = self.A.morceau("lacrimosa")
        bpm = 60.0 / m.pas
        self.assertTrue(44.0 <= bpm <= 48.0, "%.1f à la noire pointée" % bpm)

    def test_la_duree_tient_celle_du_mouvement(self):
        """Le relevé donne environ 2 min 15 pour les vingt-sept mesures."""
        self.assertTrue(120.0 <= self.A.duree_secondes("lacrimosa") <= 160.0,
                        "%.0f s" % self.A.duree_secondes("lacrimosa"))

    def test_le_crescendo_de_judicandus_est_ecrit_dans_les_forces(self):
        """La partition le marque ; il doit s'entendre, donc être dans les notes."""
        notes = self.A._lacrimosa()
        montee = sorted(n for n in notes if 24.0 <= n[0] <= 31.0)
        self.assertLess(montee[0][3], montee[-1][3], "la montée doit croître en force")

    def test_l_amen_finit_en_re_majeur(self):
        """Tierce picarde : le mouvement se ferme sur un accord MAJEUR."""
        self.assertIn("F#3", self.A._LACRIMOSA_ACCORDS[-1])

    def test_aucun_chevauchement_dans_la_voix(self):
        """Une seule voix : deux notes à la fois seraient un accord, pas un chant."""
        tries = sorted(self.chant)
        for a, b in zip(tries, tries[1:]):
            self.assertLessEqual(a[0] + a[1], b[0] + 1e-9,
                                 "%r déborde sur %r" % (a, b))


class LeChatEstDessinable(unittest.TestCase):
    """462 combinaisons : 22 robes × 3 styles × 7 poses. Toutes doivent sortir un dessin."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def _image(self, rb, style, pose, taille=80, fond=0):
        """LE PEINTRE EST FERMÉ MÊME SI LE DESSIN LÈVE.

        Sans le `finally`, le test des styles refusés tuait le processus : `dessiner` lève avant
        d'avoir rien peint, `p.end()` n'est jamais atteint, et Qt détruit une image encore en
        cours de peinture — segfault, pas exception. Un garde-fou qui fait tomber la suite au
        lieu de signaler est pire que pas de garde-fou.
        """
        from PySide6.QtGui import QImage, QPainter
        img = QImage(taille, taille, QImage.Format_ARGB32)
        img.fill(fond)
        p = QPainter(img)
        try:
            self.C.dessiner(p, rb, style, pose, taille)
        finally:
            p.end()
        return img

    def test_toutes_les_combinaisons_dessinent_quelque_chose(self):
        for rb in self.C.ROBES:
            for style in self.C.STYLES:
                for pose in self.C.POSES:
                    img = self._image(rb, style, pose)
                    plein = sum(1 for y in range(0, 80, 2) for x in range(0, 80, 2)
                                if img.pixelColor(x, y).alpha() > 0)
                    self.assertGreater(plein, 80, "%s/%s/%s est presque vide"
                                       % (rb.cle, style, pose))

    def test_rien_ne_deborde_de_la_case_de_80_px(self):
        """Un sprite qui dépasse se fait rogner par le bord de l'écran ou du bouton."""
        for rb in self.C.ROBES:
            for pose in self.C.POSES:
                img = self._image(rb, "C", pose)
                bord = [(x, y) for y in (0, 79) for x in range(80)
                        if img.pixelColor(x, y).alpha() > 0]
                bord += [(x, y) for x in (0, 79) for y in range(80)
                         if img.pixelColor(x, y).alpha() > 0]
                self.assertEqual(bord, [], "%s/%s touche le bord" % (rb.cle, pose))

    def test_chaque_robe_se_detache_d_un_fond_clair(self):
        """Un chat blanc sans cerne est invisible sur une interface claire — c'est arrivé."""
        from PySide6.QtGui import QColor
        fond = QColor(247, 247, 250)

        def lum(c):
            return 0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue()

        for rb in self.C.ROBES:
            for style in self.C.STYLES:
                img = self._image(rb, style, "assis", fond=fond.rgb())
                ecart = max(abs(lum(img.pixelColor(x, y)) - lum(fond))
                            for y in range(80) for x in range(80))
                self.assertGreater(ecart, 40, "%s/%s se perd sur un fond clair" % (rb.cle, style))

    def test_un_style_ou_une_pose_inconnus_sont_refuses(self):
        rb = self.C.ROBES[0]
        for mauvais in ("D", "c", ""):
            with self.assertRaises(ValueError):
                self._image(rb, mauvais, "assis")
        with self.assertRaises(ValueError):
            self._image(rb, "C", "vole")


class LeManulEstUnManul(unittest.TestCase):
    """Ce qui distingue un manul d'un chat gris n'est pas sa couleur mais sa charpente."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_il_y_a_des_manuls(self):
        manuls = [r for r in self.C.ROBES if r.motif == "manul"]
        self.assertGreaterEqual(len(manuls), 3)
        for m in manuls:
            self.assertTrue(m.sauvage, "le manul n'est pas une race domestique")

    def test_ses_oreilles_sont_basses_sa_pupille_ronde_sa_face_large(self):
        for m in [r for r in self.C.ROBES if r.motif == "manul"]:
            self.assertEqual(m.oreilles, "basses")
            self.assertEqual(m.pupille, "ronde")
            self.assertGreaterEqual(m.joues, 0.8)
            self.assertGreaterEqual(m.trapu, 0.9)
            self.assertIsNotNone(m.cerne_oeil, "l'anneau clair autour de l'œil")

    def test_il_est_mesurablement_plus_large_et_plus_bas_qu_un_chat(self):
        """La charpente, vérifiée sur les pixels et non sur l'intention."""
        from PySide6.QtGui import QImage, QPainter

        def boite(cle):
            img = QImage(80, 80, QImage.Format_ARGB32)
            img.fill(0)
            p = QPainter(img)
            self.C.dessiner(p, self.C.robe(cle), "C", "assis", 80)
            p.end()
            pts = [(x, y) for y in range(80) for x in range(80)
                   if img.pixelColor(x, y).alpha() > 0]
            xs = [x for x, _ in pts]
            ys = [y for _, y in pts]
            return max(xs) - min(xs), max(ys) - min(ys)

        lm, hm = boite("manul")
        lc, hc = boite("roux-tigre")
        self.assertGreater(lm, lc, "le manul doit être plus large")
        self.assertLess(hm, hc, "et plus bas")

    def test_la_pupille_ronde_n_est_pas_qu_un_champ(self):
        """Elle doit changer le dessin : une fente et un rond ne couvrent pas la même surface."""
        from PySide6.QtGui import QImage, QPainter
        from dataclasses import replace

        def pixels_sombres(rb):
            img = QImage(160, 160, QImage.Format_ARGB32)
            img.fill(0)
            p = QPainter(img)
            self.C.dessiner(p, rb, "C", "assis", 160)
            p.end()
            return sum(1 for y in range(40, 90) for x in range(50, 115)
                       if img.pixelColor(x, y).alpha() > 0
                       and img.pixelColor(x, y).lightness() < 70)

        m = self.C.robe("manul")
        self.assertNotEqual(pixels_sombres(m), pixels_sombres(replace(m, pupille="fente")))


class LeTirageAuSortPorteSurLesDeux(unittest.TestCase):
    """« en affichant le chat ça met l'un d'eux aléatoirement » — robe ET style."""

    @classmethod
    def setUpClass(cls):
        cls.app = _appli()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_le_tirage_est_reproductible_avec_une_graine(self):
        import random
        a = self.C.au_hasard(random.Random(7))
        b = self.C.au_hasard(random.Random(7))
        self.assertEqual((a[0].cle, a[1]), (b[0].cle, b[1]))

    def test_sur_beaucoup_de_tirages_toutes_les_robes_et_tous_les_styles_sortent(self):
        import random
        rng = random.Random(1234)
        robes, styles = set(), set()
        for _ in range(4000):
            rb, st = self.C.au_hasard(rng)
            robes.add(rb.cle)
            styles.add(st)
        self.assertEqual(robes, {r.cle for r in self.C.ROBES})
        self.assertEqual(styles, set(self.C.STYLES))

    def test_le_style_A_efface_le_motif_mais_garde_la_couleur(self):
        """Un bengal en style A reste un bengal doré, sans ses rosettes."""
        bengal = self.C.robe("bengal")
        plat = self.C._robe_du_style(bengal, "A")
        self.assertEqual(plat.motif, "uni")
        self.assertEqual(plat.corps.name(), bengal.corps.name())
        self.assertEqual(self.C._robe_du_style(bengal, "C").motif, "rosettes")

    def test_les_cles_de_robe_sont_uniques(self):
        cles = [r.cle for r in self.C.ROBES]
        self.assertEqual(len(cles), len(set(cles)))


if __name__ == "__main__":
    unittest.main()
