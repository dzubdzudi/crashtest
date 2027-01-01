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


class LesDeuxMorceauxSontRelevesSurUnEnregistrement(unittest.TestCase):
    """Écrits de mémoire, ils sonnaient faux — et je ne peux pas les écouter pour m'en rendre
    compte. Ils ont été relevés sur les enregistrements fournis. Ces tests gardent ce que le
    relevé a établi, pour qu'une retouche « à l'oreille » que personne n'a entendue ne le défasse
    pas."""

    @classmethod
    def setUpClass(cls):
        from lilian import ambiance
        cls.A = ambiance

    # ---------------------------------------------------------------- clair de lune
    def test_le_tempo_du_clair_de_lune_est_celui_mesure(self):
        """0,511 s par triolet, soit 39 à la noire. L'ancien réglage, 0,333 s, allait 53 % trop
        vite — c'est la faute que le relevé a rendue visible."""
        self.assertAlmostEqual(self.A.morceau("clair-de-lune").pas, 0.511, places=3)

    def test_sa_duree_est_celle_de_l_enregistrement(self):
        """71 mesures de 6,13 s font 435 s ; le fichier fourni en dure 436. Une durée qui
        s'écarte signalerait un tempo ou un nombre de mesures changé."""
        d = self.A.duree_secondes("clair-de-lune")
        self.assertTrue(425.0 <= d <= 445.0, "%.1f s" % d)

    def test_il_commence_en_do_diese_mineur(self):
        """La première mesure relevée : arpège sol♯–do♯–mi sur une basse de do♯."""
        arpege, basse = self.A._CLAIR_MESURES[0]
        self.assertEqual(list(arpege), ["G#3", "C#4", "E4"])
        self.assertTrue(basse.startswith("C#"), basse)

    def test_la_basse_est_dans_le_grave_et_non_dans_l_arpege(self):
        """Elle avait été cherchée trop haut dans le spectre : elle rendait l'arpège au lieu du
        socle. Toutes les basses relevées doivent rester sous le la3."""
        for arpege, basse in self.A._CLAIR_MESURES:
            self.assertLess(self.A.hauteur(basse), self.A.hauteur("A3"),
                            "basse %s trop haute" % basse)

    def test_chaque_mesure_a_trois_notes_d_arpege_distinctes(self):
        for k, (arpege, _) in enumerate(self.A._CLAIR_MESURES):
            self.assertEqual(len(set(arpege)), 3, "mesure %d : %s" % (k + 1, arpege))

    # ---------------------------------------------------------------- Lacrimosa
    def test_le_lacrimosa_est_en_secondes_mesurees(self):
        """Son rubato est marqué — 1,25 s sur une note de la montée, 1,75 s sur la suivante.
        Le plaquer sur une grille de temps égaux effacerait le relevé."""
        self.assertEqual(self.A.morceau("lacrimosa").pas, 1.0)

    def test_son_introduction_descend_en_soupirs_autour_du_la(self):
        """Elle était écrite MONTANTE et une octave trop bas. Le relevé la donne descendante,
        autour du la4 : c'est la faute la plus nette qu'il ait révélée."""
        debut = [n for n in self.A._LACRIMOSA_CHANT if n[0] < 9.0]
        self.assertGreaterEqual(len(debut), 6)
        hauteurs = [self.A.hauteur(n[2]) for n in debut]
        self.assertGreater(max(hauteurs), self.A.hauteur("E5"),
                           "l'introduction monte jusqu'au-dessus du mi5")
        # elle alterne un sommet et un retour vers le la4 : au moins quatre descentes
        descentes = sum(1 for a, b in zip(hauteurs, hauteurs[1:]) if b < a)
        self.assertGreaterEqual(descentes, 4, "des soupirs DESCENDENT")

    def test_la_montee_chromatique_est_bien_celle_relevee(self):
        """Mi♭5, mi5, fa5, fa♯5, sol5, sol♯5, la5. Le relevé a CONFIRMÉ ce qui avait été écrit :
        c'est le seul endroit où la mémoire avait vu juste."""
        attendu = ["Eb5", "E5", "F5", "F#5", "G5", "G#5", "A5"]
        fenetre = [n for n in self.A._LACRIMOSA_CHANT if 24.0 <= n[0] <= 34.0]
        vues = [n[2] for n in fenetre]
        for note in attendu:
            self.assertIn(note, vues, "%s manque dans la montée" % note)
        ordre = [vues.index(x) for x in attendu]
        self.assertEqual(ordre, sorted(ordre), "la montée doit être dans l'ordre")

    def test_le_la_aigu_est_le_sommet_et_ne_vient_qu_une_fois_dans_la_montee(self):
        fenetre = [n for n in self.A._LACRIMOSA_CHANT if 24.0 <= n[0] <= 34.0]
        self.assertEqual(sum(1 for n in fenetre if n[2] == "A5"), 1)
        self.assertEqual(max(fenetre, key=lambda n: self.A.hauteur(n[2]))[2], "A5")

    def test_le_crescendo_de_judicandus_est_dans_les_forces(self):
        notes = self.A._lacrimosa()
        dedans = [n[3] for n in notes if 24.0 <= n[0] <= 34.0]
        dehors = [n[3] for n in notes if 40.0 <= n[0] <= 50.0]
        self.assertGreater(max(dedans), max(dehors), "la montée doit croître")

    # ---------------------------------------------------------------- les deux
    def test_aucun_des_deux_ne_sature(self):
        """Le rendu est mesurable même si je ne peux pas l'écouter : une crête au plafond
        s'entendrait comme un grésillement sur toute la durée."""
        import array
        import tempfile
        import wave
        for cle in ("clair-de-lune", "lacrimosa"):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                chemin = f.name
            self.A.rendre(chemin, cle)
            w = wave.open(chemin)
            d = array.array("h")
            d.frombytes(w.readframes(w.getnframes()))
            w.close()
            crete = max(abs(x) for x in d)
            self.assertLess(crete, 32700, "%s sature (crête %d)" % (cle, crete))
            self.assertGreater(crete, 4000, "%s est inaudible (crête %d)" % (cle, crete))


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

        # ON COMPARE DES FORMES, PAS DES TAILLES.
        #
        # Première version : les largeurs brutes en pixels. Elle a cédé dès qu'une retouche a
        # changé l'échelle à laquelle le manul est rendu — la marge du sprite a été réduite
        # pour les robes à queue touffue, dont il fait partie, et le manul est devenu plus
        # PETIT tout en restant plus LARGE pour sa taille. Le test mesurait donc l'échelle au
        # lieu de la silhouette, et criait à la régression sur un dessin parfaitement juste.
        #
        # Le rapport largeur sur hauteur, lui, ne dépend pas de l'échelle, et c'est exactement
        # ce que dit la phrase « plus large et plus bas ».
        lm, hm = boite("manul")
        lc, hc = boite("roux-tigre")
        self.assertGreater(lm / hm, lc / hc,
                           "le manul doit être plus large que haut, davantage qu'un chat "
                           "ordinaire (%.2f contre %.2f)" % (lm / hm, lc / hc))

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
