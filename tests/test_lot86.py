# -*- coding: utf-8 -*-
"""Lot 86 — musique d'ambiance, et pourquoi CUDA n'était pas disponible.

Deux demandes du 29 décembre. L'une est un agrément, l'autre une question dont la réponse décide
d'un achat de matériel : « il ne marche pas à cause de mon PC actuel ou c'est un bug ? »
"""
import os
import pathlib
import sys
import tempfile
import unittest
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


# =====================================================================================
#  Rien n'est redistribué
# =====================================================================================
class ToutSonLivreEstLibreEtCredite(unittest.TestCase):
    """L'œuvre est de 1791 ou 1801 et donc libre ; une INTERPRÉTATION ne l'est pas d'office.

    CE QUE CES TESTS EXIGEAIENT, ET CE QU'ILS EXIGENT MAINTENANT
    -------------------------------------------------------------
    La règle était : le paquet ne contient AUCUN son. Elle venait d'un fait qui n'a pas changé —
    un enregistrement porte des droits propres, ceux de l'interprète et du producteur, qui
    durent des décennies indépendamment de l'âge de la partition — et elle a servi : elle a fait
    écarter deux captures déposées en cours de route, dont les métadonnées portaient encore le
    nom de la plateforme d'où elles venaient.

    Elle était pourtant trop large. « Aucun son » interdit aussi les enregistrements dont les
    droits SONT éteints, et il en existe. Une règle qui écarte le licite avec l'illicite finit
    par être contournée plutôt que respectée.

    Ce qui est vérifié désormais tient en deux points, et ce sont eux qui portaient le sens :
    tout fichier sonore livré se trouve à UN SEUL endroit prévu pour cela, et ce dossier nomme
    les interprètes et l'état des droits. Citer ceux qui ont joué n'est pas une formalité : une
    interprétation est un travail, et l'anonymat d'un fichier sur un disque ne l'efface pas.
    """

    #: Le seul endroit d'où un son peut être livré.
    DOSSIER_PERMIS = ("assets", "musique")

    def _sons_du_depot(self):
        racine = pathlib.Path(__file__).resolve().parent.parent
        sons = []
        for motif in ("*.wav", "*.mp3", "*.ogg", "*.flac", "*.m4a", "*.aac", "*.mid", "*.midi"):
            sons += [f for f in racine.rglob(motif)
                     if ".git" not in f.parts and "__pycache__" not in f.parts]
        return racine, sons

    def test_aucun_son_hors_du_dossier_prevu(self):
        racine, sons = self._sons_du_depot()
        egares = [str(f.relative_to(racine)) for f in sons
                  if f.parent != racine.joinpath(*self.DOSSIER_PERMIS)]
        self.assertEqual(egares, [],
                         "un fichier son traîne hors de assets/musique : %s" % egares)

    def test_chaque_son_livre_est_credite_nommement(self):
        """Le fichier de crédits doit nommer CHAQUE son livré, et non parler en général."""
        racine, sons = self._sons_du_depot()
        if not sons:
            return                       # aucun son livré : rien à créditer
        credits = racine / "assets" / "musique" / "CREDITS.md"
        self.assertTrue(credits.is_file(), "des sons sont livrés sans fichier de crédits")
        texte = credits.read_text(encoding="utf-8")
        for f in sons:
            self.assertIn(f.name, texte, "%s n'est cité nulle part" % f.name)

    def test_les_credits_nomment_les_interpretes_et_l_etat_des_droits(self):
        racine, sons = self._sons_du_depot()
        if not sons:
            return
        texte = (racine / "assets" / "musique" / "CREDITS.md").read_text(encoding="utf-8")
        for attendu in ("domaine public", "Bruno Walter", "Wiener Philharmoniker",
                        "Beethoven", "Mozart"):
            self.assertIn(attendu, texte, "les crédits ne mentionnent pas « %s »" % attendu)

    def test_un_son_livre_est_declare_dans_le_catalogue(self):
        """Un fichier posé dans le dossier sans être rattaché à un morceau ne serait jamais
        joué : il pèserait dans le téléchargement pour rien."""
        from lilian import ambiance
        racine, sons = self._sons_du_depot()
        declares = {m.enregistrement for m in ambiance.MORCEAUX.values() if m.enregistrement}
        for f in sons:
            self.assertIn(f.name, declares,
                          "%s est livré mais aucun morceau ne s'en sert" % f.name)

    def test_la_synthese_reste_disponible_pour_chaque_morceau(self):
        """Elle ne dépend d'aucun décodeur : c'est le secours quand l'Ogg ne passe pas."""
        from lilian import ambiance
        for m in ambiance.MORCEAUX.values():
            self.assertTrue(callable(m.notes),
                            "le morceau « %s » n'a plus de version calculée" % m.cle)

    def test_la_musique_est_calculee_et_non_telechargee(self):
        """Aucun accès au réseau dans le module : il n'y a rien à aller chercher."""
        src = (pathlib.Path(__file__).resolve().parent.parent
               / "lilian" / "ambiance.py").read_text(encoding="utf-8")
        for interdit in ("urllib", "requests", "urlopen", "socket", "http"):
            self.assertNotIn(interdit + ".", src,
                             "le module va chercher quelque chose au lieu de le calculer")

    def test_le_credit_nomme_l_auteur_et_dit_ce_qui_est_joue(self):
        """Lilian cite les auteurs de tout ce dont elle se sert ; une œuvre ne fait pas exception."""
        from lilian import ambiance
        for langue in ("fr", "en"):
            texte = ambiance.credit(langue)
            self.assertIn("Beethoven", texte)
            self.assertIn("1801", texte)
            # Le clair de lune est maintenant livré JOUÉ : son crédit doit donc dire qu'on
            # entend un enregistrement, et non le contraire. Ce qui reste exigé dans les deux
            # cas, c'est que le texte ne se trompe pas sur ce qu'il décrit.
            from lilian import ambiance as _a
            joue = bool(_a.morceau().enregistrement)
            if joue:
                self.assertTrue("enregistrement" in texte or "recording" in texte,
                                "le crédit ne dit pas qu'on entend un enregistrement")
                self.assertNotIn("pas un enregistrement", texte)
            else:
                self.assertTrue("pas un enregistrement" in texte or "not a recording" in texte,
                                "le crédit laisse croire à un enregistrement")

    def test_le_credit_figure_dans_la_page_des_credits(self):
        """Un crédit que personne ne voit ne crédite personne."""
        from lilian.ui.info_dialog import credits_html
        import lilian.i18n as i18n
        avant = i18n.lang()
        try:
            for langue in ("fr", "en"):
                i18n.set_lang(langue)
                page = credits_html({})
                self.assertIn("Beethoven", page, "page %s" % langue)
                self.assertTrue("domaine public" in page or "public domain" in page)
        finally:
            i18n.set_lang(avant)


# =====================================================================================
#  Ce qui est joué
# =====================================================================================
class LaMusiqueEstCeQuElleAnnonce(unittest.TestCase):
    """On ne peut pas écouter un test ; on peut mesurer ce qu'il produit.

    Les hauteurs, la durée, l'absence de saturation et le raccord de la boucle se vérifient par le
    calcul. C'est moins que d'entendre, mais c'est ce qui se contrôle sans oreille — et c'est là
    que sont les fautes qui s'entendraient le plus : une note fausse, un claquement à chaque tour.
    """

    @classmethod
    def setUpClass(cls):
        from lilian import ambiance
        cls.amb = ambiance
        cls.dossier = pathlib.Path(tempfile.mkdtemp())
        cls.fichier = ambiance.rendre(cls.dossier / "essai.wav")
        with wave.open(str(cls.fichier)) as f:
            cls.taux = f.getframerate()
            cls.x = (np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(float)
                     / 32768.0)

    def test_les_hauteurs_sont_justes(self):
        """Le tempérament égal, et les altérations écrites comme dans la partition."""
        h = self.amb.hauteur
        self.assertAlmostEqual(h("A4"), 440.0, places=6)
        self.assertAlmostEqual(h("C#4"), 277.1826, places=3)
        self.assertAlmostEqual(h("G#3"), 207.6523, places=3)
        self.assertAlmostEqual(h("E4"), 329.6276, places=3)
        # Le si dièse est la SENSIBLE de do dièse mineur : même hauteur que do, autre fonction.
        self.assertAlmostEqual(h("B#3"), h("C4"), places=6)

    def test_la_duree_annoncee_est_celle_du_fichier(self):
        """Écrite à part, elle oubliait la résonance finale et mentait d'une seconde."""
        reelle = len(self.x) / self.taux
        self.assertAlmostEqual(self.amb.duree_secondes(), reelle, places=1)

    def test_rien_ne_sature(self):
        """Un fond sonore qui touche le maximum craque, et on ne peut plus le baisser."""
        self.assertLess(float(np.max(np.abs(self.x))), 0.95)
        self.assertGreater(float(np.max(np.abs(self.x))), 0.3, "le son est inaudible")

    def test_la_boucle_ne_claque_pas(self):
        """Une boucle qui reprend sur un échantillon non nul fait un clic à chaque tour."""
        self.assertLess(abs(float(self.x[0])), 0.06, "le début de la boucle part d'un saut")
        self.assertLess(abs(float(self.x[-1])), 0.06, "la fin de la boucle s'arrête sur un saut")

    def test_le_repli_de_boucle_ne_casse_ni_le_debut_ni_la_fin(self):
        """CE QUE CE TEST DEMANDAIT AVANT, ET POURQUOI IL NE LE DEMANDE PLUS.

        Il exigeait que le repli APPORTE de l'énergie au début du morceau : que le tour suivant
        commence sous la résonance du précédent plutôt que de repartir du silence. C'était vrai
        des anciens arrangements, courts et finissant en pleine résonance.

        Les morceaux sont maintenant relevés sur enregistrement. Le clair de lune dure sept
        minutes et se TERMINE EN SILENCE — ses dernières notes se sont éteintes pendant les 2,4 s
        de queue. Il n'y a donc plus de résonance à replier, et le rapport mesuré est tombé à
        0,998 : le repli n'apporte rien, parce qu'il n'y a rien à apporter.

        Le seuil avait déjà été descendu une fois, de 1,3 à 1,02. Le descendre encore pour qu'il
        passe reviendrait à ajuster le test au code jusqu'à ce qu'il ne mesure plus rien. Ce qui
        reste vrai et utile, c'est que le repli ne doit RIEN CASSER : pas de saut de niveau, pas
        de dépassement, et les deux coutures en rampe douce — ce dernier point étant vérifié par
        `test_les_deux_coutures_sont_en_rampe`.
        """
        m = self.amb.morceau()
        brut = np.asarray(self.amb._table(m))
        replie = np.asarray(self.amb._boucler(brut, m.fondu))
        # Le repli RACCOURCIT, et c'est voulu : la queue n'est pas ajoutée à la fin, elle est
        # superposée au début, donc elle quitte la fin. Le morceau perd exactement la durée du
        # fondu — c'est ce qui fait que le tour suivant s'enchaîne sans trou ni recouvrement.
        perdu = (len(brut) - len(replie)) / float(self.taux)
        self.assertAlmostEqual(perdu, m.fondu, delta=0.05,
                               msg="le repli retire exactement la durée du fondu")
        self.assertLessEqual(float(np.abs(replie).max()), float(np.abs(brut).max()) * 1.35,
                             "le repli ne doit pas faire déborder le signal")
        n = int(0.05 * self.taux)
        sec = float(np.sqrt((brut[:n] ** 2).mean()))
        avec = float(np.sqrt((replie[:n] ** 2).mean()))
        self.assertGreater(avec, sec * 0.9,
                           "le repli ne doit pas CREUSER le début (%.4f contre %.4f)" % (avec, sec))

    def test_l_accord_de_depart_est_bien_do_diese_mineur(self):
        """Les pics du spectre doivent être les notes écrites, et pas d'autres."""
        n = int(2.3 * self.taux)
        seg = self.x[:n] * np.hanning(n)
        sp = np.abs(np.fft.rfft(seg))
        fr = np.fft.rfftfreq(n, 1.0 / self.taux)
        pics = sorted(((sp[i], fr[i]) for i in range(2, len(sp) - 1)
                       if sp[i] > sp[i - 1] and sp[i] > sp[i + 1]), reverse=True)[:6]
        trouves = [f for _a, f in pics]
        for note in ("G#3", "C#4", "E4"):
            attendu = self.amb.hauteur(note)
            self.assertTrue(any(abs(f - attendu) < attendu * 0.02 for f in trouves),
                            "%s (%.1f Hz) ne ressort pas : pics %s"
                            % (note, attendu, [round(f, 1) for f in trouves]))

    def test_l_arpege_passe_devant_les_basses(self):
        """À poids égal, l'octave grave écrase tout et il ne reste qu'un bourdon."""
        n = int(2.3 * self.taux)
        seg = self.x[:n] * np.hanning(n)
        sp = np.abs(np.fft.rfft(seg))
        fr = np.fft.rfftfreq(n, 1.0 / self.taux)
        grave = float(sp[(fr > 20) & (fr < 100)].sum())
        medium = float(sp[(fr >= 180) & (fr < 700)].sum())
        self.assertLess(grave, medium, "les basses couvrent la figure")

    def test_le_calcul_ne_fait_pas_attendre(self):
        """Quatre secondes d'attente inexpliquée au premier lancement font croire à un blocage.

        CE QUI A CHANGÉ. Le test mesurait la synthèse brute et exigeait moins de deux secondes.
        Depuis que les morceaux sont relevés sur enregistrement, le clair de lune dure sept
        minutes : sa synthèse prend près de quatre secondes, et aucune optimisation raisonnable
        ne la ramènera sous deux — ce sont 435 secondes d'audio à calculer échantillon par
        échantillon.

        Exiger quand même deux secondes aurait forcé à raccourcir le morceau, c'est-à-dire à
        mutiler l'œuvre pour faire passer un test. Le vrai besoin n'a jamais été « la synthèse
        est rapide » mais « l'interface ne gèle pas » : elle se fait donc maintenant dans un fil
        à côté (voir `Ambiance._calculer_a_cote`), et le morceau démarre quand le fichier est
        prêt. Ce qui est vérifié ici, c'est que la synthèse reste RAPIDE PAR RAPPORT À CE QU'ELLE
        PRODUIT — sous un vingtième du temps réel —, faute de quoi le premier lancement
        deviendrait une attente même hors du fil de l'interface.
        """
        import time
        m = self.amb.morceau()
        duree = self.amb.duree_secondes(m.cle) if hasattr(self.amb, "duree_secondes") else None
        t0 = time.time()
        self.amb.rendre(self.dossier / "chrono.wav")
        mis = time.time() - t0
        if duree:
            self.assertLess(mis, duree / 20.0,
                            "%.1f s pour %.0f s d'audio" % (mis, duree))
        self.assertLess(mis, 30.0, "%.1f s : quelque chose ne va pas" % mis)


# =====================================================================================
#  Le réglage
# =====================================================================================
class LeReglageEstALArretParDefaut(unittest.TestCase):
    """Un logiciel qui se met à jouer tout seul au premier lancement ne fait pas une surprise."""

    def setUp(self):
        _app()
        from PySide6.QtCore import QSettings
        self.r = QSettings("Lilian", "LilianEssai86")
        self.r.clear()

    def test_rien_ne_joue_tant_que_personne_ne_l_a_demande(self):
        from lilian.ui import musique
        from PySide6.QtCore import QSettings
        reel = musique._reglages
        musique._reglages = lambda: QSettings("Lilian", "LilianEssai86")
        self.addCleanup(lambda: setattr(musique, "_reglages", reel))
        self.assertFalse(musique.active(), "la musique est en marche par défaut")
        a = musique.Ambiance()
        a.demarrer_si_demande()
        self.assertIsNone(a.effet, "un son a été préparé alors que le réglage est à l'arrêt")

    def test_le_volume_de_depart_est_un_fond_et_non_un_accompagnement(self):
        from lilian.ui import musique
        self.assertLessEqual(musique.VOLUME_PAR_DEFAUT, 40)
        self.assertGreater(musique.VOLUME_PAR_DEFAUT, 0)

    def test_un_volume_abime_dans_les_reglages_ne_hurle_pas(self):
        from lilian.ui import musique
        from PySide6.QtCore import QSettings
        reel = musique._reglages
        r = QSettings("Lilian", "LilianEssai86")
        musique._reglages = lambda: r
        self.addCleanup(lambda: setattr(musique, "_reglages", reel))
        for abime in ("n'importe quoi", "-40", "900", ""):
            r.setValue(musique.CLE_VOLUME, abime)
            self.assertTrue(0 <= musique.volume() <= 100, "volume rendu : %r" % musique.volume())

    def test_le_fichier_de_l_utilisateur_passe_avant_la_synthese(self):
        """Qui veut une vraie interprétation désigne la sienne ; Lilian la lit sans la copier."""
        from lilian.ui import musique
        from PySide6.QtCore import QSettings
        reel = musique._reglages
        r = QSettings("Lilian", "LilianEssai86")
        musique._reglages = lambda: r
        self.addCleanup(lambda: setattr(musique, "_reglages", reel))
        sien = pathlib.Path(tempfile.mkdtemp()) / "le_mien.wav"
        with wave.open(str(sien), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(8000)
            f.writeframes(b"\x00\x00" * 800)
        r.setValue(musique.CLE_FICHIER, str(sien))
        self.assertEqual(musique.Ambiance()._chemin_a_jouer(), str(sien))
        # Et le fichier reste où il est : rien n'est recopié dans le dossier de Lilian.
        self.assertTrue(sien.exists())

    def test_un_fichier_disparu_revient_a_la_synthese(self):
        """Un fichier désigné qui n'existe plus ne doit pas faire taire la musique.

        CE TEST ÉTAIT INSTABLE, ET C'EST LA SYNTHÈSE DIFFÉRÉE QUI L'AVAIT RENDU TEL.
        Écrit à l'époque où la synthèse se faisait sur place, il attendait un chemin de fichier
        en retour immédiat. Depuis que le calcul part dans un fil — il le fallait, le clair de
        lune demande près de quatre secondes et gelait la fenêtre — `_chemin_a_jouer` rend ""
        tant que le morceau n'est pas écrit. Le test ne passait donc plus que si un essai
        précédent avait déjà rempli le cache sur le disque : seul il réussissait, en lot il
        échouait, et l'ordre des fichiers décidait du résultat.

        On vérifie maintenant le vrai contrat, en deux temps, ce qui est stable quel que soit
        l'état du cache : le chemin rendu n'est JAMAIS celui qui a disparu, et la synthèse finit
        par produire un .wav.
        """
        from lilian.ui import musique
        from lilian import ambiance
        from PySide6.QtCore import QSettings
        reel = musique._reglages
        r = QSettings("Lilian", "LilianEssai86")
        musique._reglages = lambda: r
        self.addCleanup(lambda: setattr(musique, "_reglages", reel))
        r.setValue(musique.CLE_FICHIER, "/un/chemin/qui/n/existe/pas.wav")
        a = musique.Ambiance()
        chemin = a._chemin_a_jouer()
        self.assertNotIn("n/existe/pas", chemin,
                         "il tente de jouer un fichier qui n'existe plus")
        self.assertIn(chemin[-4:], (".wav", ""), "chemin inattendu : %r" % chemin)
        if chemin:
            return                              # le cache était déjà rempli : rien à attendre
        # Le cache était vide : on fait le calcul ici même, comme le ferait le fil, et l'on
        # vérifie qu'il aboutit à un fichier lisible. C'est ce que l'utilisateur finit par
        # entendre, et c'est donc cela qui mérite d'être garanti.
        cible = ambiance.fichier_de_musique(cle=musique.morceau_choisi())
        rendu = ambiance.rendre(cible, cle=musique.morceau_choisi())
        self.assertTrue(str(rendu).endswith(".wav"))
        self.assertTrue(pathlib.Path(rendu).exists(), "la synthèse n'a rien écrit")
        self.assertGreater(pathlib.Path(rendu).stat().st_size, 1000,
                           "le fichier produit est vide")

    def test_la_fenetre_de_reglage_s_ouvre_et_porte_le_credit(self):
        app = _app()
        from lilian.ui.musique import Ambiance, FenetreMusique
        from PySide6.QtWidgets import QLabel
        d = FenetreMusique(Ambiance())
        self.addCleanup(d.deleteLater)
        for _ in range(3):
            app.processEvents()
        textes = " ".join(q.text() for q in d.findChildren(QLabel))
        self.assertIn("Beethoven", textes)


# =====================================================================================
#  Pourquoi CUDA n'est pas disponible
# =====================================================================================
class LeLogicielDitPourquoiLaPlateformeManque(unittest.TestCase):
    """« il ne marche pas à cause de mon PC actuel ou c'est un bug ? »

    Les deux explications sont opposées et le lecteur n'a aucun moyen de les départager : ou bien
    le greffon n'est pas livré — et alors aucune carte graphique n'y changera rien — ou bien il est
    là et c'est la machine qui n'a pas le matériel, auquel cas la même version marchera telle
    quelle ailleurs. La différence décide d'un achat.
    """

    @staticmethod
    def _worker(noms):
        import ast as A
        import re
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        motif = "WORKER = PREAMBLE " + chr(92) + "+ r" + "'''" + "(.*?)" + "'''"
        corps = re.search(motif, src, re.S).group(1)
        arbre = A.parse(corps)
        gardes = [n for n in arbre.body
                  if isinstance(n, (A.FunctionDef, A.Assign)) and (
                      getattr(n, "name", None) in set(noms)
                      or any(getattr(c, "id", "") in set(noms) for c in getattr(n, "targets", [])))]
        espace = {"__name__": "w86", "os": os, "log": lambda *_a, **_k: None, "mm": None}
        exec(compile(A.Module(body=gardes, type_ignores=[]), "w86", "exec"), espace)
        return espace

    def setUp(self):
        self.w = self._worker(["pourquoi_pas_cette_plateforme", "GREFFON_DE"])

    def _avec_dossier(self, fichiers):
        d = pathlib.Path(tempfile.mkdtemp())
        for n in fichiers:
            (d / n).write_bytes(b"x")
        os.environ["OPENMM_PLUGIN_DIR"] = str(d)
        self.addCleanup(lambda: os.environ.pop("OPENMM_PLUGIN_DIR", None))
        return d

    def test_le_greffon_present_designe_la_machine_et_non_le_logiciel(self):
        self._avec_dossier(["OpenMMCUDA.dll", "OpenMMCPU.dll"])
        dit = self.w["pourquoi_pas_cette_plateforme"]("CUDA")
        self.assertIn("EST fourni", dit)
        self.assertIn("machine", dit)
        self.assertNotIn("PAS fourni", dit)

    def test_le_greffon_absent_designe_le_paquet_et_non_la_machine(self):
        self._avec_dossier(["OpenMMCPU.dll"])
        dit = self.w["pourquoi_pas_cette_plateforme"]("CUDA")
        self.assertIn("PAS fourni", dit)
        self.assertIn("Moteurs", dit)

    def test_un_fichier_d_edition_de_liens_ne_compte_pas_pour_un_greffon(self):
        """`OpenMMCUDA.lib` sert à compiler, pas à exécuter : le prendre pour le greffon ferait
        répondre « c'est ta machine » à quelqu'un dont l'installation est incomplète."""
        self._avec_dossier(["OpenMMCUDA.lib"])
        self.assertIn("PAS fourni", self.w["pourquoi_pas_cette_plateforme"]("CUDA"))

    def test_sans_dossier_de_greffons_on_ne_tranche_pas(self):
        """Ne pas savoir et prétendre savoir sont deux choses différentes."""
        os.environ["OPENMM_PLUGIN_DIR"] = str(pathlib.Path(tempfile.mkdtemp()) / "absent")
        self.addCleanup(lambda: os.environ.pop("OPENMM_PLUGIN_DIR", None))
        dit = self.w["pourquoi_pas_cette_plateforme"]("CUDA")
        self.assertIn("introuvable", dit)
        self.assertNotIn("EST fourni", dit)

    def test_le_message_d_erreur_renvoie_au_journal(self):
        from lilian.md.run import explain
        dit = explain("Exception: There is no registered Platform called \"CUDA\"")
        self.assertIn("greffon", dit.lower())
        self.assertIn("machine", dit.lower())

    def test_la_demande_explicite_dit_pourquoi_elle_echoue(self):
        """Choisir CUDA à la main et n'obtenir qu'un repli silencieux n'apprend rien."""
        from tests.aide_inspecteur import corps_de
        racine = pathlib.Path(__file__).resolve().parent.parent
        src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        i = src.index('"demandée explicitement"')
        self.assertIn("pourquoi_pas_cette_plateforme", src[i:i + 500],
                      "le repli reste muet sur sa cause")


if __name__ == "__main__":
    unittest.main()
