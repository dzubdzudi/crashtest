# -*- coding: utf-8 -*-
"""Lot 91 — la RMN, la frise unique de dynamique, et six musiques au lieu d'une."""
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
    import lilian.i18n as i18n
    import lilian.traduction as TR
    avant = i18n.lang()
    i18n.set_lang("en")
    TR.installer(_app())
    return avant


def _ethanol():
    from lilian.chem.molecule import Bond, Molecule
    m = Molecule()
    m.add_atom("C", 0.0, 0.0, 0.0)
    m.add_atom("C", 1.5, 0.0, 0.0)
    m.add_atom("O", 2.2, 1.2, 0.0)
    for _ in range(6):
        m.add_atom("H", 0.0, 0.0, 0.0)
    m.bonds = [Bond(0, 1, 1), Bond(1, 2, 1), Bond(0, 3, 1), Bond(0, 4, 1), Bond(0, 5, 1),
               Bond(1, 6, 1), Bond(1, 7, 1), Bond(2, 8, 1)]
    return m


def _preds():
    return [{"nucleus": "1H", "atom": 3, "hs": [3, 4, 5], "atoms": [3, 4, 5], "shift": 1.25,
             "conf": "qm"},
            {"nucleus": "1H", "atom": 6, "hs": [6, 7], "atoms": [6, 7], "shift": 3.72,
             "conf": "qm"},
            {"nucleus": "13C", "atom": 0, "hs": [], "atoms": [0], "shift": 18.4, "conf": "qm"}]


class LePanneauRmn(unittest.TestCase):

    def _panneau(self):
        from lilian.ui.nmr_panel import NmrPanel
        _app()
        self.d = pathlib.Path(tempfile.mkdtemp())
        self.mol = _ethanol()
        p = NmrPanel(lambda: self.mol, lambda: None, lambda: str(self.d))
        self.addCleanup(p.deleteLater)
        res = {"ok": True, "preds": _preds(), "reference": {"C": 188.1, "H": 31.8},
               "reference_how": "calculé", "weights": [1.0], "n_conf": 1, "n_kept": 1,
               "notes": [], "level": "PBE0", "solvent": "—", "temperature": 298.15,
               "boltzmann_cut": 1.0, "dir": str(self.d), "conformeres": []}
        p.result = res
        p._fill(_preds(), res)
        return p

    def test_reafficher_les_valeurs_les_remet(self):
        """« le bouton hide une fois qu'on cache bah cliquer sur show ne les remet pas ».

        LA CLÉ ÉTAIT FAUSSE : on relisait `result["predictions"]`, que rien n'écrit jamais — le
        résultat range ses signaux sous `preds`. La condition était donc toujours fausse et l'on
        tombait dans la branche qui EFFACE. Le bouton ne remettait rien, ce qui ressemble à un
        bouton mort plutôt qu'à une clé mal orthographiée.
        """
        p = self._panneau()
        p.b_values_h.setChecked(True)
        p._toggle_values()
        self.assertTrue(any(a.note for a in self.mol.atoms), "rien n'était affiché au départ")
        p.b_values_h.setChecked(False)
        p._toggle_values()
        self.assertTrue(all(not a.note for a in self.mol.atoms))
        p.b_values_h.setChecked(True)
        p._toggle_values()
        self.assertTrue(any(a.note for a in self.mol.atoms),
                        "réafficher les valeurs ne les remet pas")

    def test_les_deux_noyaux_ont_chacun_leur_bouton(self):
        p = self._panneau()
        p.b_values_h.setChecked(True)
        p.b_values_c.setChecked(False)
        p._toggle_values()
        self.assertTrue(self.mol.atoms[3].note, "les ¹H ne sont pas écrits")
        self.assertFalse(self.mol.atoms[0].note, "le ¹³C est écrit alors qu'il est décoché")
        p.b_values_c.setChecked(True)
        p._toggle_values()
        self.assertTrue(self.mol.atoms[0].note and self.mol.atoms[3].note)
        p.b_values_h.setChecked(False)
        p._toggle_values()
        self.assertTrue(self.mol.atoms[0].note)
        self.assertFalse(self.mol.atoms[3].note,
                         "décocher un noyau doit laisser l'autre en place")

    def test_le_spectre_s_enregistre_en_600_dpi(self):
        from PySide6.QtGui import QImage
        p = self._panneau()
        self.assertTrue(p.b_png.isEnabled())
        ecrits = p._rendre_les_spectres(str(self.d / "spectre.png"), p._traces)
        self.assertEqual(len(ecrits), len(p._traces))
        for f in ecrits:
            img = QImage(f)
            self.assertFalse(img.isNull(), f)
            self.assertEqual(round(img.dotsPerMeterX() * 0.0254), 600,
                             "la résolution inscrite dans le fichier n'est pas 600 dpi")
            self.assertGreater(img.width(), 3000,
                               "l'image n'est pas redessinée à la taille finale, elle est agrandie")

    def test_un_fichier_par_noyau_quand_il_y_en_a_deux(self):
        p = self._panneau()
        noms = [pathlib.Path(f).name for f in
                p._rendre_les_spectres(str(self.d / "s.png"), p._traces)]
        self.assertEqual(sorted(noms), ["s_13C.png", "s_1H.png"])

    def test_les_tracés_retrouvent_leur_taille_d_ecran(self):
        """On redimensionne le tracé pour le rendre : l'oublier laisserait l'interface avec un
        spectre de quatre mille pixels de large."""
        p = self._panneau()
        p._rendre_les_spectres(str(self.d / "s.png"), p._traces)
        # On ne compare pas au pixel près : Qt peut redisposer le panneau entre deux rendus. Ce
        # qui compte est qu'aucun tracé ne reste à la taille d'EXPORT — quatre mille pixels de
        # large dans une fenêtre, cela se voit.
        for t in p._traces:
            self.assertLess(t.width(), 1200,
                            "un tracé est resté à sa taille d'export : %d px" % t.width())

    def test_le_resultat_porte_son_dossier(self):
        """« onglet files ya rien » : l'onglet se remplit depuis `res["dir"]`, que le calcul RMN
        ne posait pas. Le dossier existait, les fichiers aussi, et le panneau cherchait dans une
        chaîne vide."""
        src = (pathlib.Path(__file__).resolve().parent.parent
               / "lilian" / "nmr" / "qmnmr.py").read_text(encoding="utf-8")
        self.assertIn('"dir": str(workdir)', src)

    def test_plus_aucune_mention_de_proton(self):
        racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
        fautifs = []
        for f in (racine / "ui" / "nmr_panel.py", racine / "ui" / "nmr_dialog.py",
                  racine / "nmr" / "multiplicite.py"):
            for n, ligne in enumerate(f.read_text(encoding="utf-8").split("\n"), 1):
                bas = ligne.lower()
                if "proton" in bas and "protonation" not in bas and "protoné" not in bas:
                    fautifs.append("%s:%d" % (f.name, n))
        self.assertEqual(fautifs, [], "« proton » subsiste : %s" % fautifs)


class LaFriseDeDynamiqueEstUnique(unittest.TestCase):
    """« fais plutôt une seule interface pour MD, SMD et US ».

    Ce n'est pas une ressemblance de surface : le moteur exécute les quatre premières étapes de la
    même façon, dans le même dossier, et écrit le même rapport. Quatre fenêtres distinctes
    obligeaient à refaire un équilibrage entier pour essayer une autre suite.
    """

    def _fenetre(self, tache="md"):
        from lilian.ui.md_window import MdWindow
        _app()
        w = MdWindow(None, lambda *a, **k: None, get_mol=lambda: None, task=tache)
        self.addCleanup(w.close)
        return w

    @staticmethod
    def _visibles(w):
        return [k for k in w.bar.circles
                if k != "general" and w.bar.circles[k].isVisible()]

    def test_chaque_tache_montre_ses_etapes_et_l_embranchement(self):
        from lilian.md import run as mdrun
        for tache in ("md", "smd", "us", "pmf"):
            w = self._fenetre(tache)
            attendu = (mdrun.ETAPES_COMMUNES + [mdrun.CLE_BIFURCATION]
                       + mdrun.BRANCHES[tache]["etapes"])
            self.assertEqual(self._visibles(w), attendu, "tâche %s" % tache)

    def test_la_branche_production_garde_l_analyse_et_la_mmgbsa(self):
        """ELLES AVAIENT DISPARU. J'avais recopié la liste des étapes depuis l'ordre du worker,
        qui s'arrête plus tôt : deux listes qui doivent rester d'accord finissent toujours par ne
        plus l'être. Elles se déduisent maintenant l'une de l'autre."""
        from lilian.md import run as mdrun
        self.assertEqual(self._visibles(self._fenetre("md")),
                         [k for k, _l, _d in mdrun.stages_de("md")][:4]
                         + [mdrun.CLE_BIFURCATION]
                         + [k for k, _l, _d in mdrun.stages_de("md")][4:])

    def test_chaque_branche_retrouve_ses_etapes_dans_son_ordre(self):
        """Les ronds sont posés une fois puis montrés ou cachés : leur ordre est FIXE. Pris
        branche par branche, l'union plaçait « analyse » avant « tirage »."""
        from lilian.md import run as mdrun
        self.assertTrue(mdrun.ordre_respecte())
        for tache in ("md", "smd", "us", "pmf"):
            vus = [k for k in self._visibles(self._fenetre(tache))
                   if k not in mdrun.ETAPES_COMMUNES and k != mdrun.CLE_BIFURCATION]
            self.assertEqual(vus, mdrun.BRANCHES[tache]["etapes"], "tâche %s" % tache)

    def test_changer_de_suite_ne_touche_pas_aux_etapes_communes(self):
        from lilian.md import run as mdrun
        w = self._fenetre("md")
        w.done_stages = list(mdrun.ETAPES_COMMUNES)
        w.poser_la_branche("us")
        self.assertEqual(w.done_stages, mdrun.ETAPES_COMMUNES,
                         "changer de suite a effacé l'équilibrage déjà fait")
        self.assertEqual(w.collect("us").task, "us", "le moteur reçoit encore l'ancienne tâche")

    def test_l_embranchement_ne_se_lance_pas(self):
        """Rien ne s'y calcule : un bouton « lancer » y promettrait un calcul qui n'existe pas,
        et une coche verte un calcul déjà fait."""
        from lilian.md import run as mdrun
        w = self._fenetre("md")
        self.assertFalse(w.bar.circles[mdrun.CLE_BIFURCATION].button.isEnabled())
        self.assertNotEqual(w.bar.circles[mdrun.CLE_BIFURCATION].state, "done")

    def test_les_quatre_suites_sont_proposees(self):
        w = self._fenetre("md")
        w._select("suite")
        self.assertEqual(set(w.radios_branche), {"md", "smd", "us", "pmf"})


class LaMusiqueEstUneBibliotheque(unittest.TestCase):
    """« ajoute en d'autre de mozart beethoven chopin etc […] mais fais toi même les musique ».

    Une œuvre de 1722 ou de 1839 est dans le domaine public : sa PARTITION appartient à tout le
    monde. Un enregistrement, lui, est une interprétation, protégée comme n'importe quelle autre
    production — l'âge de la musique n'y change rien. Les notes sont donc écrites dans le code et
    le son calculé sur la machine de l'utilisateur.
    """

    def test_six_morceaux_tous_anterieurs_a_1929(self):
        from lilian import ambiance
        ms = ambiance.liste()
        self.assertGreaterEqual(len(ms), 6)
        for m in ms:
            self.assertLess(m.annee, 1929,
                            "%s (%d) n'est pas sûrement dans le domaine public" % (m.cle, m.annee))
            self.assertTrue(m.compositeur and m.quoi, m.cle)

    def test_les_deux_favoris_passent_devant(self):
        from lilian import ambiance
        ms = ambiance.liste()
        self.assertTrue(ms[0].en_evidence and ms[1].en_evidence)
        self.assertEqual({ms[0].cle, ms[1].cle}, {"clair-de-lune", "lacrimosa"})

    def test_chaque_morceau_se_rend_sans_saturer(self):
        import wave
        from lilian import ambiance
        d = pathlib.Path(tempfile.mkdtemp())
        for m in ambiance.liste():
            f = ambiance.rendre(d / (m.cle + ".wav"), m.cle)
            with wave.open(str(f)) as w:
                n, taux = w.getnframes(), w.getframerate()
                x = np.frombuffer(w.readframes(n), "<i2").astype(float) / 32768.0
            self.assertLess(float(np.abs(x).max()), 0.999, "%s sature" % m.cle)
            self.assertGreater(n / taux, 15.0, "%s est trop court pour un fond sonore" % m.cle)
            self.assertAlmostEqual(n / taux, ambiance.duree_secondes(m.cle), places=1,
                                   msg="%s : la durée annoncée ne décrit pas le fichier" % m.cle)

    def test_le_tempo_du_clair_de_lune_est_un_adagio(self):
        """Il a été corrigé DEUX fois, et seule la seconde s'appuyait sur une mesure.

        Première correction : de 85 à 60 à la noire, au jugé, parce qu'un Adagio sostenuto joué
        à 85 n'en est plus un. C'était mieux, et toujours faux. L'enregistrement fourni donne un
        triolet toutes les 0,511 s, soit 39 à la noire — l'œuvre est plus lente encore que ce que
        j'avais supposé, et la durée le confirme : 71 mesures de 6,13 s font 435 s, la durée du
        fichier à une seconde près. La leçon tient en une ligne : sur une question de son, une
        estimation vaut mieux que rien, et beaucoup moins qu'une mesure.
        """
        from lilian import ambiance
        m = ambiance.morceau("clair-de-lune")
        noire = 60.0 / (m.pas * 3)           # trois triolets par noire
        self.assertTrue(36.0 <= noire <= 42.0, "%.0f à la noire, hors du tempo relevé" % noire)

    def test_l_ordre_aleatoire_ne_repete_jamais_deux_fois_de_suite(self):
        """Tirer indépendamment donne des répétitions immédiates — une fois sur six —, et cela
        s'entend comme un défaut, pas comme du hasard."""
        from lilian import ambiance
        cles = [m.cle for m in ambiance.liste()]
        for graine in range(12):
            p = ambiance.Programme(cles, aleatoire=True, graine=graine)
            tire = [p.suivant() for _ in range(len(cles) * 4)]
            self.assertTrue(all(a != b for a, b in zip(tire, tire[1:])),
                            "répétition immédiate avec la graine %d" % graine)

    def test_chaque_morceau_passe_une_fois_par_tour(self):
        from lilian import ambiance
        cles = [m.cle for m in ambiance.liste()]
        p = ambiance.Programme(cles, aleatoire=True, graine=3)
        for _tour in range(4):
            self.assertEqual(sorted(p.suivant() for _ in range(len(cles))), sorted(cles))

    def test_l_ordre_simple_suit_la_liste(self):
        from lilian import ambiance
        cles = [m.cle for m in ambiance.liste()]
        p = ambiance.Programme(cles, aleatoire=False)
        self.assertEqual([p.suivant() for _ in cles], cles)

    def test_les_hauteurs_sont_justes(self):
        from lilian import ambiance
        self.assertAlmostEqual(ambiance.hauteur("A3"), 220.0, places=6)
        self.assertAlmostEqual(ambiance.hauteur("A4"), 440.0, places=6)
        self.assertAlmostEqual(ambiance.hauteur("C#4"), 277.1826, places=3)
        # Les enharmonies sont identiques : la partition les écrit autrement pour dire la
        # fonction harmonique, pas une hauteur différente.
        self.assertAlmostEqual(ambiance.hauteur("B#3"), ambiance.hauteur("C4"), places=9)
        self.assertAlmostEqual(ambiance.hauteur("Bb3"), ambiance.hauteur("A#3"), places=9)

    def test_les_sons_livres_restent_rares_et_a_leur_place(self):
        """La règle n'est plus « aucun son » mais « aucun son qui traîne ».

        Elle interdisait tout fichier sonore dans le dépôt, parce qu'une interprétation porte
        des droits propres. Le fait n'a pas changé ; la règle, elle, était trop large — elle
        écartait aussi les enregistrements dont les droits sont éteints. Ce qui doit rester
        vrai, c'est qu'un son ne se retrouve jamais ailleurs que dans le dossier prévu, où il
        est crédité, et qu'il y en ait peu : chacun pèse dans le téléchargement.
        """
        racine = pathlib.Path(__file__).resolve().parent.parent
        permis = racine / "assets" / "musique"
        sons = [f for ext in ("*.wav", "*.mp3", "*.ogg", "*.flac", "*.m4a")
                for f in racine.rglob(ext) if "__pycache__" not in f.parts]
        egares = [str(f.relative_to(racine)) for f in sons if f.parent != permis]
        self.assertEqual(egares, [], "des sons traînent hors de assets/musique : %s" % egares)
        self.assertLessEqual(len(sons), 4, "trop de sons livrés : %d" % len(sons))

    def test_chaque_compositeur_est_cite(self):
        """« cite bien les créateurs » : une réduction de quelques mesures reste l'œuvre de celui
        qui l'a écrite."""
        _app()
        from lilian import ambiance
        from lilian.ui.info_dialog import credits_html
        html = credits_html()
        for m in ambiance.liste():
            self.assertIn(m.compositeur, html, "%s n'est pas cité" % m.compositeur)
            self.assertIn(str(m.annee), html)

    def test_le_credit_dit_la_verite_sur_ce_qu_on_entend(self):
        """Chaque morceau doit dire SA situation, et aucun ne doit mentir sur l'autre.

        Le test exigeait auparavant que chaque crédit contienne « pas un enregistrement ». La
        phrase était vraie de tous les morceaux, jusqu'à ce que deux soient livrés joués.
        L'exiger encore reviendrait à réclamer une affirmation fausse — et c'est bien ce qui
        s'est produit : ce test a échoué le jour où le logiciel est devenu honnête.

        Ce qui doit tenir, c'est la correspondance entre ce que le crédit annonce et ce que le
        catalogue contient. Un morceau synthétisé le dit ; un morceau joué nomme ses
        interprètes, qui ont fait un travail distinct de celui du compositeur.
        """
        from lilian import ambiance
        for m in ambiance.liste():
            texte = ambiance.credit("fr", m.cle)
            if m.enregistrement:
                self.assertIn("Vous entendez un enregistrement", texte,
                              "%s est livré joué et ne le dit pas" % m.cle)
                self.assertIn(m.interpretes, texte,
                              "%s ne nomme pas ses interprètes" % m.cle)
                self.assertNotIn("pas un enregistrement", texte,
                                 "%s est joué et prétend être synthétisé" % m.cle)
            else:
                self.assertIn("pas un enregistrement", texte,
                              "%s est synthétisé et ne le dit pas" % m.cle)

    def test_les_deux_morceaux_joues_nomment_qui_les_a_joues(self):
        """Une interprétation est un travail : l'anonymat d'un fichier ne l'efface pas."""
        from lilian import ambiance
        credit = ambiance.credit("fr", "lacrimosa")
        for attendu in ("Wiener Philharmoniker", "Bruno Walter", "1956"):
            self.assertIn(attendu, credit, "« %s » manque au crédit du Lacrimosa" % attendu)
        # Le fichier du clair de lune ne porte aucun nom dans ses métadonnées : le crédit doit
        # le DIRE plutôt que d'inventer un interprète ou de rester vague.
        self.assertIn("non nommé", ambiance.credit("fr", "clair-de-lune"))

    def test_la_boucle_ne_claque_a_aucun_bout(self):
        from lilian import ambiance
        for cle in ("clair-de-lune", "lacrimosa", "bach-ut-majeur"):
            m = ambiance.morceau(cle)
            out = np.asarray(ambiance._boucler(ambiance._table(m), m.fondu))
            self.assertLess(abs(float(out[0])), 1e-6, "%s : saut au début" % cle)
            self.assertLess(abs(float(out[-1])), 1e-6, "%s : saut à la fin" % cle)


if __name__ == "__main__":
    unittest.main()
