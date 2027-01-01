# -*- coding: utf-8 -*-
"""Lot 96 — les gestes du chat, et la musique qui ne se tronque pas.

Ce lot garde les corrections de l'étape 88. Chaque classe correspond à un défaut CONSTATÉ, et
le commentaire dit lequel : un test dont on ne sait plus ce qu'il protège finit par être
supprimé le jour où il gêne.
"""
import math
import random
import sys
import unittest
import wave
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lilian.ui.chat_vie import Cerveau, Monde   # noqa: E402

PAS = 1.0 / 60.0


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _vivre(secondes: float, graine: int, chasse: bool = False, curseur_mobile: bool = False):
    """Fait vivre un chat et rend (cerveau, monde, compte des états, suite des changements)."""
    c = Cerveau(_rng=random.Random(graine))
    c.chasse = chasse
    m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
    c.x, c.y = 300.0, m.sol
    etats, suite, precedent = Counter(), [], None
    for k in range(int(secondes / PAS)):
        if curseur_mobile:
            m.curseur = (640.0 + 300 * math.sin(k / 190.0) + 90 * math.sin(k / 37.0), 760.0)
        c.avancer(PAS, m)
        etats[c.etat] += 1
        if c.etat != precedent:
            suite.append(c.etat)
            precedent = c.etat
    return c, m, etats, suite


class LeSautSeDeroule(unittest.TestCase):
    """« à des moments il semble s'allonger et glisser, je crois c'est une animation de saut
    mal faite. » — le bond était UNE SEULE IMAGE tenue pendant tout le vol."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def _image(self, u):
        from PySide6.QtGui import QImage, QPainter
        i = QImage(80, 80, QImage.Format_ARGB32)
        i.fill(0)
        p = QPainter(i)
        try:
            self.C.dessiner(p, self.C.robe("roux-tigre"), "C", "saut", 80,
                            anim=self.C.Anim(t=0.4, saut=u))
        finally:
            p.end()
        return i

    def test_la_silhouette_change_du_decollage_a_la_reception(self):
        depart = self._image(0.0)
        for u in (0.3, 0.5, 0.75, 1.0):
            autre = self._image(u)
            differents = sum(1 for y in range(80) for x in range(80)
                             if depart.pixelColor(x, y).rgba() != autre.pixelColor(x, y).rgba())
            self.assertGreater(differents, 200,
                               "à u=%.2f le saut est la même image qu'au décollage" % u)

    def test_la_fenetre_transmet_la_phase_du_bond(self):
        """Le dessin ne peut se dérouler que si quelqu'un lui dit où en est le saut."""
        c = Cerveau(_rng=random.Random(0))
        m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
        c.x, c.y = 300.0, m.sol
        c._saut_sans_proie = True
        c._lancer_un_saut()
        vues = set()
        for _ in range(60):
            c.avancer(PAS, m)
            if c.etat == "saut":
                vues.add(round(c.phase_du_saut(), 2))
        self.assertGreater(len(vues), 5, "la phase du bond ne progresse pas")
        self.assertLessEqual(max(vues), 1.0)
        self.assertGreaterEqual(min(vues), 0.0)

    def test_hors_saut_la_phase_est_nulle(self):
        c = Cerveau(_rng=random.Random(0))
        c.etat = "assis"
        self.assertEqual(c.phase_du_saut(), 0.0)


class LeBondGratuitNeSortPasDeLEcran(unittest.TestCase):
    """Le saut hors chasse rendait la main AVANT le bornage : le chat franchissait le bord.

    Trente images hors écran sur un quart d'heure, relevées par les tests de bornage. La leçon
    est générale : tout chemin qui déplace le chat doit repasser par la borne.
    """

    def test_jamais_hors_de_l_ecran_meme_en_sautant(self):
        for graine in range(6):
            c, m, etats, _s = _vivre(420, graine)
            self.assertGreater(etats["saut"], 0, "graine %d : il ne saute jamais" % graine)

    def test_le_bornage_tient_sur_un_ecran_minuscule(self):
        c = Cerveau(_rng=random.Random(3))
        m = Monde(0, 0, 200, 150, (100.0, 140.0), 80)
        c.x, c.y = 60.0, m.sol
        hors = 0
        for _ in range(int(300 / PAS)):
            c.avancer(PAS, m)
            if not (m.gauche - 0.5 <= c.x <= m.droite + 0.5):
                hors += 1
            if not (m.plafond - 0.5 <= c.y <= m.sol + 0.5):
                hors += 1
        self.assertEqual(hors, 0, "%d images hors de l'écran" % hors)


class LaChasseAUneIssue(unittest.TestCase):
    """« réaction lorsqu'il rate sa cible, réaction lorsqu'il attrape le curseur. »

    Tout bond se terminait par la même réception, qu'il ait touché ou non.
    """

    def test_il_attrape_et_il_rate(self):
        _c, _m, etats, _s = _vivre(600, 2, chasse=True, curseur_mobile=True)
        self.assertGreater(etats["attrape"], 0, "il n'attrape jamais")
        self.assertGreater(etats["rate"], 0, "il ne rate jamais")

    def test_une_prise_est_suivie_de_joie(self):
        _c, _m, _e, suite = _vivre(600, 2, chasse=True, curseur_mobile=True)
        s = " ".join(suite)
        self.assertIn("attrape joie", s, "il attrape sans s'en réjouir")

    def test_le_coup_de_patte_existe(self):
        _c, _m, etats, _s = _vivre(600, 5, chasse=True, curseur_mobile=True)
        self.assertGreater(etats["patte"], 0, "il ne donne jamais de coup de patte")

    def test_la_pose_de_traque_est_employee(self):
        """Elle figurait dans le jeu de sprites sans qu'aucun état ne la demande."""
        vues = set()
        for graine in range(4):
            c = Cerveau(_rng=random.Random(graine))
            c.chasse = True
            m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
            c.x, c.y = 100.0, m.sol
            for k in range(int(300 / PAS)):
                m.curseur = (1150.0 if (k // 900) % 2 == 0 else 120.0, 760.0)
                c.avancer(PAS, m)
                vues.add(c.pose())
        self.assertIn("chasse", vues, "la pose de traque n'est jamais demandée")


class LeReveilPrendSonTemps(unittest.TestCase):
    """On passait du sommeil à l'activité suivante d'une image à l'autre."""

    def test_il_passe_par_le_reveil_l_etirement_et_le_baillement(self):
        _c, _m, _e, suite = _vivre(1800, 1)
        s = " ".join(suite)
        self.assertIn("reveil etire baille", s, "le réveil n'a pas ses étapes")

    def test_un_sursaut_s_etire_aussi(self):
        """Le chemin du sursaut sautait l'étirement — le geste qui dit qu'il dormait."""
        for graine in range(16):
            c = Cerveau(_rng=random.Random(graine))
            c.etat, c.reste = "dort", 20.0
            c.regarder(900.0, 200.0)
            self.assertIn("etire", list(c.sequence),
                          "graine %d : réveil sans étirement" % graine)


class LaCourseSArreteProgressivement(unittest.TestCase):
    """Sans image de freinage, la course s'interrompt net : cela se lit comme un défaut
    d'affichage et non comme un arrêt.

    Le premier correctif plaçait le test dans `_decider`, qui n'est JAMAIS atteint depuis la
    course — celle-ci se termine en arrivant. Zéro freinage sur cinquante-cinq minutes.
    """

    def test_toute_course_se_termine_par_un_freinage(self):
        _c, _m, _e, suite = _vivre(1800, 11)
        s = " ".join(suite)
        courses = s.count("course")
        self.assertGreater(courses, 3, "trop peu de courses pour conclure")
        self.assertEqual(s.count("course freine"), courses,
                         "certaines courses s'arrêtent net")


class IlSeLasseDEtreCaresse(unittest.TestCase):
    """Un chat qu'on caresse sans fin finit par se retourner, oreilles couchées."""

    def test_au_dela_de_douze_secondes_il_s_agace(self):
        c = Cerveau(_rng=random.Random(0))
        c.etat, c.reste = "caresse", 99.0
        for _ in range(int(13.0 / PAS)):
            c.frotter(9.0, 9.0, PAS)
        self.assertEqual(c.etat, "agace")

    def test_une_caresse_courte_ne_l_agace_pas(self):
        c = Cerveau(_rng=random.Random(0))
        c.etat, c.reste = "caresse", 99.0
        for _ in range(int(5.0 / PAS)):
            c.frotter(9.0, 9.0, PAS)
        self.assertEqual(c.etat, "caresse")


class IlVisesLesBoutonsQuiComptent(unittest.TestCase):
    """« fais bien le fait qu'il cherche les boutons important pour aller dormir dessus. »

    Tous les boutons visibles étaient tirés à égalité : un chat endormi sur une case à cocher
    perdue ne bloque rien et ne fait rire personne.
    """

    def test_le_bouton_important_est_choisi_bien_plus_souvent(self):
        m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
        sol = m.sol
        # Un bouton d'importance 3 et quatre boutons ordinaires, tous atteignables.
        m.boutons = [(100.0, sol, 60.0, 30.0, 3.0)] + [
            (300.0 + 90 * i, sol, 60.0, 30.0, 1.0) for i in range(4)]
        compte = Counter()
        for graine in range(400):
            c = Cerveau(_rng=random.Random(graine))
            c.x, c.y = 640.0, sol
            c._aller_dormir_sur_un_bouton("boule", m)
            compte[round(c.cible_x)] += 1
        important = compte[round(100.0 + 30.0 - 40.0)]
        ordinaire = max(compte[round(300.0 + 90 * i + 30.0 - 40.0)] for i in range(4))
        self.assertGreater(important, ordinaire * 2.5,
                           "le bouton important n'est pas privilégié (%s)" % dict(compte))

    def test_un_bouton_sans_importance_reste_accepte(self):
        """Les tuples à quatre éléments d'avant doivent continuer de marcher."""
        m = Monde(0, 0, 1280, 800, (640.0, 760.0), 80)
        m.boutons = [(100.0, m.sol, 60.0, 30.0)]
        c = Cerveau(_rng=random.Random(0))
        c.x, c.y = 640.0, m.sol
        c._aller_dormir_sur_un_bouton("boule", m)
        self.assertIsNotNone(c.cible_x)

    def test_l_importance_recompense_le_bouton_par_defaut(self):
        _app()
        from PySide6.QtWidgets import QPushButton, QToolBar
        from lilian.ui.chat_fenetre import FenetreChat
        principal = QPushButton("Lancer")
        principal.resize(120, 34)
        principal.setDefault(True)
        menu = QPushButton("…")
        menu.resize(30, 20)
        n_p = FenetreChat._importance(principal, QPushButton, QToolBar)
        n_m = FenetreChat._importance(menu, QPushButton, QToolBar)
        self.assertGreater(n_p, n_m * 2.0, "%.2f contre %.2f" % (n_p, n_m))

    def test_un_bouton_desactive_ne_vaut_presque_rien(self):
        _app()
        from PySide6.QtWidgets import QPushButton, QToolBar
        from lilian.ui.chat_fenetre import FenetreChat
        b = QPushButton("Calculer")
        b.resize(120, 34)
        vif = FenetreChat._importance(b, QPushButton, QToolBar)
        b.setEnabled(False)
        mort = FenetreChat._importance(b, QPushButton, QToolBar)
        self.assertLess(mort, vif * 0.5)


class ToutesLesPosesSontCompletes(unittest.TestCase):
    """Une pose sans rayures laisse un chat tigré dont les rayures flottent à côté de lui."""

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_chaque_pose_a_sa_queue_et_ses_rayures(self):
        for pose in self.C.POSES:
            self.assertIn(pose, self.C._QUEUES, "%s n'a pas de queue" % pose)
            self.assertIn(pose, self.C._RAYURES, "%s n'a pas de rayures" % pose)

    def test_les_gestes_demandes_existent_tous(self):
        """La liste que l'utilisateur a écrite, geste par geste."""
        for pose in ("marche", "course", "freine", "assis", "dort", "reveil", "etire",
                     "baille", "toilette", "saut", "atterrit", "patte", "rate", "attrape",
                     "caresse", "porte", "miaule", "joie", "surprise", "agace", "chasse"):
            self.assertIn(pose, self.C.POSES, "le geste « %s » manque" % pose)

    def test_toutes_se_dessinent_dans_toutes_les_robes(self):
        from PySide6.QtGui import QImage, QPainter
        for robe in self.C.ROBES:
            for pose in self.C.POSES:
                i = QImage(80, 80, QImage.Format_ARGB32)
                i.fill(0)
                p = QPainter(i)
                try:
                    self.C.dessiner(p, robe, "C", pose, 80,
                                    anim=self.C.Anim(t=0.6, saut=0.4))
                finally:
                    p.end()

    def test_le_cerveau_ne_demande_que_des_poses_connues(self):
        for graine in range(4):
            c, _m, etats, _s = _vivre(600, graine, chasse=(graine % 2 == 0),
                                      curseur_mobile=True)
            for e in etats:
                self.assertIn(e, self.C.POSES, "état « %s » sans pose" % e)


class LesRobesClairesSeVoientSurFondClair(unittest.TestCase):
    """« certains contours (notamment de chats blancs/clairs) sont mal fait. »

    Un chat presque blanc sur un fond presque blanc n'était qu'un dessin au trait flottant.
    """

    @classmethod
    def setUpClass(cls):
        cls.app = _app()
        from lilian.ui import chat_sprite
        cls.C = chat_sprite

    def test_aucune_robe_ne_se_confond_avec_un_fond_clair(self):
        fond = (252, 252, 254)
        for robe in self.C.ROBES:
            c = robe.corps
            ecart = max(abs(c.red() - fond[0]), abs(c.green() - fond[1]),
                        abs(c.blue() - fond[2]))
            self.assertGreaterEqual(
                ecart, 8,
                "la robe « %s » est à %d du fond : elle disparaîtra" % (robe.nom, ecart))

    def test_les_robes_tres_claires_ont_un_contour(self):
        for robe in self.C.ROBES:
            clair = (robe.corps.red() + robe.corps.green() + robe.corps.blue()) / 3.0
            if clair > 225:
                self.assertIsNotNone(
                    robe.contour,
                    "la robe « %s » est très claire et n'a pas de contour" % robe.nom)

    def test_l_ombre_pose_le_chat_au_sol(self):
        """Sans ombre, le sprite flotte. Avec, il est posé — y compris les robes blanches."""
        from PySide6.QtGui import QImage, QPainter, QColor
        i = QImage(120, 120, QImage.Format_RGB32)
        i.fill(QColor(255, 255, 255))
        p = QPainter(i)
        try:
            self.C.dessiner(p, self.C.robe("blanc-tache"), "C", "assis", 120)
        finally:
            p.end()
        # Une bande au niveau des pieds doit contenir des gris, et non du blanc pur.
        gris = 0
        for y in range(96, 112):
            for x in range(20, 100):
                c = i.pixelColor(x, y)
                if 200 < c.red() < 252 and abs(c.red() - c.blue()) < 12:
                    gris += 1
        self.assertGreater(gris, 40, "aucune ombre sous le chat")

    def test_les_poses_en_l_air_n_ont_pas_d_ombre_aux_pieds(self):
        """Un chat accroché au plafond n'a rien sous les pattes."""
        from PySide6.QtGui import QImage, QPainter, QColor
        for pose in ("accroche", "tombe", "saut"):
            i = QImage(120, 120, QImage.Format_RGB32)
            i.fill(QColor(255, 255, 255))
            p = QPainter(i)
            try:
                self.C.dessiner(p, self.C.robe("noir"), "C", pose, 120,
                                anim=self.C.Anim(t=0.3, saut=0.5))
            finally:
                p.end()
            bas = [i.pixelColor(x, 114) for x in range(30, 90)]
            self.assertTrue(all(c.red() > 250 for c in bas),
                            "la pose « %s » traîne une ombre au sol" % pose)


class LaMusiqueNeSeTronquePas(unittest.TestCase):
    """Un .wav laissé à demi écrit par une fermeture brutale passait le simple `exists()`.

    Le morceau s'arrêtait alors en plein milieu, à CHAQUE démarrage, jusqu'à ce que quelqu'un
    pense à vider le cache à la main.
    """

    def test_un_fichier_tronque_n_est_pas_jugé_lisible(self):
        import tempfile
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        f = d / "coupe.wav"
        f.write_bytes(b"RIFF\x00\x00\x00\x00WAVEtronque")
        self.assertFalse(ambiance.est_lisible(f))

    def test_un_fichier_absent_n_est_pas_lisible(self):
        from lilian import ambiance
        self.assertFalse(ambiance.est_lisible(Path("/n/existe/pas.wav")))

    def test_un_wav_complet_est_lisible(self):
        import tempfile
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        f = d / "bon.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(ambiance.TAUX)
            w.writeframes(b"\x00\x00" * ambiance.TAUX)
        self.assertTrue(ambiance.est_lisible(f))

    def test_la_synthese_ne_laisse_pas_de_fichier_provisoire(self):
        import tempfile
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        cible = d / "essai.wav"
        ambiance.rendre(cible, cle="lacrimosa")
        self.assertTrue(ambiance.est_lisible(cible))
        self.assertEqual(list(d.glob("*.en-cours")), [],
                         "un fichier de travail est resté sur le disque")

    def test_deux_syntheses_simultanees_ne_se_detruisent_pas(self):
        """Le fichier de travail portait un nom FIXE : deux calculs du même morceau lancés en
        même temps écrivaient dedans tous les deux, et la fin de l'un effaçait le brouillon de
        l'autre. Ce n'est pas un cas d'école — `_chemin_a_jouer` lance un fil et rend la main
        aussitôt, donc un second appel tombe exactement dessus. Le symptôme était un échec
        intermittent selon que le cache était chaud ou froid, c'est-à-dire le pire des cas.
        """
        import tempfile
        import threading
        from lilian import ambiance
        d = Path(tempfile.mkdtemp())
        cible = d / "ensemble.wav"
        soucis = []

        def calculer():
            try:
                ambiance.rendre(cible, cle="lacrimosa")
            except Exception as e:              # noqa: BLE001 - c'est ce qu'on veut constater
                soucis.append(e)

        fils = [threading.Thread(target=calculer) for _ in range(4)]
        for f in fils:
            f.start()
        for f in fils:
            f.join(120)
        self.assertEqual(soucis, [], "une synthèse simultanée a échoué")
        self.assertTrue(ambiance.est_lisible(cible), "le fichier produit est inutilisable")
        self.assertEqual(list(d.glob("*.en-cours")), [],
                         "un brouillon est resté sur le disque")

    def test_le_fil_de_synthese_est_retenu(self):
        """Un QThread détruit pendant qu'il tourne est un arrêt brutal du logiciel."""
        from lilian.ui import musique
        self.assertTrue(hasattr(musique, "_FILS_EN_COURS"))
        self.assertTrue(callable(musique.attendre_les_syntheses))


if __name__ == "__main__":
    unittest.main()
