"""Lot 55 : finition — l'onglet Files partout, les fiches de figures en anglais, un rapport d'incident.

Trois manques relevés en faisant le tour du logiciel, et aucun n'était une fonctionnalité absente :
c'étaient trois choses faites à moitié.

* l'onglet Files n'était que dans deux panneaux sur cinq — et une fonctionnalité à moitié déployée
  est pire qu'une absente, parce qu'on apprend à compter dessus ;
* les fiches « À quoi sert cette figure » étaient restées en français alors que les pages Info sont
  bilingues depuis le lot 52, et ce sont justement les textes qui expliquent COMMENT LIRE une
  figure QTAIM ;
* les renseignements nécessaires pour comprendre une panne vivaient dans quatre endroits
  différents, qu'il fallait aller chercher un par un.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QPushButton                      # noqa: E402

_app = QApplication.instance() or QApplication([])

from lilian import i18n                                                     # noqa: E402
from lilian.chem.molecule import Molecule                                   # noqa: E402


class LesFichiersSontDecrits(unittest.TestCase):
    """Chaque fichier doit être nommé pour CE QU'IL EST, pas par son extension."""

    def test_les_nouveaux_fichiers_ont_leur_description(self):
        from lilian.ui.fichiers import _decrire
        attendu = {
            "optts.xyz": "état de transition",
            "irc.xyz": "Chemin de réaction",
            "esp_rho.npy": "densité",
            "esp_pot.npy": "potentiel",
            "resultats.csv": "criblage",
            "survivantes.csv": "retenues",
            "cps.csv": "Points critiques",
            "code_reproductibilite.txt": "reproductibilité",
        }
        for nom, morceau in attendu.items():
            titre, aide = _decrire(nom)
            self.assertIn(morceau, titre, f"« {nom} » est décrit « {titre} »")
            self.assertTrue(aide, f"« {nom} » n'a pas d'explication")

    def test_le_motif_le_plus_precis_gagne(self):
        """Le défaut : la table prenait le PREMIER motif qui correspond, si bien qu'un `*.npy` placé
        avant répondait « grille volumique » pour `esp_pot.npy`. Corriger l'ordre marcherait une
        fois ; le prochain motif précis retomberait dedans sans qu'on le voie, puisque le résultat
        reste plausible."""
        from lilian.ui.fichiers import _decrire, specificite
        self.assertEqual("Grille du potentiel (carte ESP)", _decrire("esp_pot.npy")[0])
        self.assertEqual("Grille volumique", _decrire("autre_chose.npy")[0])
        self.assertEqual("Toutes les molécules du criblage", _decrire("resultats.csv")[0])
        self.assertEqual("Tableau de valeurs", _decrire("journal.csv")[0])
        # et la règle elle-même
        self.assertGreater(specificite("esp_pot.npy"), specificite("*.npy"))
        self.assertGreater(specificite("conformere_*.xyz"), specificite("*.xyz"))

    def test_un_fichier_inconnu_ne_plante_pas(self):
        from lilian.ui.fichiers import _decrire
        titre, aide = _decrire("truc.bidon")
        self.assertEqual("truc.bidon", titre)
        self.assertEqual("", aide)

    def test_les_journaux_sont_apres_tout_le_reste(self):
        """Le piège qui m'a attrapé : l'ordre de la table EST l'ordre de pertinence, et ajouter une
        entrée à la fin la place après les journaux. On vérifie donc les familles, pas une liste."""
        from lilian.ui.fichiers import DESCRIPTIONS
        motifs = [m for m, _t, _a in DESCRIPTIONS]
        i_journaux = min(motifs.index(m) for m in ("journal*.txt", "*.out", "*.log"))
        for avant in ("resume_lilian.txt", "optts.xyz", "irc.xyz", "esp_pot.npy", "cps.csv",
                      "molden.input", "result.json", "system.xml", "resultats.csv"):
            self.assertLess(motifs.index(avant), i_journaux,
                            f"« {avant} » se classe après les journaux")
        # et le fourre-tout reste en dernier
        self.assertEqual("*.xyz", motifs[-1])

    def test_le_resume_est_toujours_en_tete(self):
        from lilian.ui.fichiers import DESCRIPTIONS
        self.assertEqual("resume_lilian.txt", DESCRIPTIONS[0][0])

    def test_le_classement_suit_la_pertinence(self):
        """Le résumé d'abord, les journaux à la fin : c'est l'ordre dans lequel on les ouvre."""
        from lilian.ui.fichiers import lister
        d = Path(tempfile.mkdtemp())
        for n in ("xtb.log", "optts.xyz", "resume_lilian.txt", "esp_pot.npy"):
            (d / n).write_text("x", encoding="utf-8")
        noms = [f.name for f in lister(d)]
        self.assertEqual("resume_lilian.txt", noms[0])
        self.assertLess(noms.index("optts.xyz"), noms.index("xtb.log"))


class LongletFilesEstPartout(unittest.TestCase):
    """Il n'était que dans le quantique et la dynamique."""

    def test_la_rmn_a_son_onglet(self):
        from lilian.ui.nmr_panel import NmrPanel
        p = NmrPanel(lambda: Molecule(), lambda: None, lambda: Path(tempfile.mkdtemp()))
        try:
            noms = [p.tabs.tabText(i) for i in range(p.tabs.count())]
            self.assertIn("Files", noms)
            self.assertTrue(callable(p._poser_fichiers))
        finally:
            p.deleteLater()

    def test_la_rmn_remplit_son_onglet_a_la_fin_du_calcul(self):
        """ON LIT LA MÉTHODE, ET NON MILLE QUATRE CENTS CARACTÈRES APRÈS SON NOM.

        Première version : `_poser_fichiers` devait apparaître dans la fenêtre de 1 400
        caractères qui suit « def _finished ». Elle a cédé le jour où l'on a ajouté un
        commentaire dans cette méthode — l'appel était toujours là, toujours au bon endroit,
        simplement repoussé au-delà de la fenêtre. Un test qui dépend du nombre de caractères
        d'un commentaire ne mesure pas ce qu'il prétend mesurer ; il interdit d'expliquer le
        code. On découpe donc sur la méthode elle-même.
        """
        import ast as _ast
        src = (RACINE / "lilian" / "ui" / "nmr_panel.py").read_text(encoding="utf-8")
        arbre = _ast.parse(src)
        corps = None
        for n in _ast.walk(arbre):
            if isinstance(n, _ast.FunctionDef) and n.name == "_finished":
                corps = _ast.dump(n)
                break
        self.assertIsNotNone(corps, "la méthode _finished a disparu")
        self.assertIn("_poser_fichiers", corps, "l'onglet existe mais rien ne le remplit")

    def test_le_criblage_a_son_bouton(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        try:
            self.assertIn("Files…", [b.text() for b in w.out_buttons])
            self.assertTrue(callable(w._ouvrir_fichiers))
        finally:
            w.deleteLater()

    def test_le_dock_qtaimmm_a_son_bouton(self):
        from lilian.ui.qtaimmm_window import Gallery
        g = Gallery()
        try:
            self.assertIn("Files…", [b.text() for b in g.findChildren(QPushButton)])
            self.assertTrue(callable(g._ouvrir_fichiers))
        finally:
            g.deleteLater()

    def test_la_fenetre_est_la_meme_partout(self):
        """Trois variantes de la même fenêtre divergeraient. Elles passent toutes par une fonction."""
        from lilian.ui.fichiers import ouvrir_fenetre
        self.assertTrue(callable(ouvrir_fenetre))
        for f in ("screening_window.py", "qtaimmm_window.py"):
            src = (RACINE / "lilian" / "ui" / f).read_text(encoding="utf-8")
            self.assertIn("ouvrir_fenetre", src, f"{f} ne passe pas par la fenêtre commune")

    def test_sans_dossier_elle_le_dit_au_lieu_de_souvrir_vide(self):
        from lilian.ui.fichiers import ouvrir_fenetre
        from PySide6.QtWidgets import QMessageBox
        vrai = QMessageBox.information
        dits = []
        QMessageBox.information = lambda *a, **k: dits.append(a)
        try:
            fen = ouvrir_fenetre(None, "", {}, None)
        finally:
            QMessageBox.information = vrai
        self.assertIsNone(fen)
        self.assertTrue(dits, "rien n'a été dit à l'utilisateur")

    def test_la_fenetre_est_gardee_en_vie(self):
        """Sans référence, Python la ramasse aussitôt et elle disparaît avant d'être vue."""
        from PySide6.QtWidgets import QWidget
        from lilian.ui.fichiers import ouvrir_fenetre
        d = Path(tempfile.mkdtemp())
        (d / "resume_lilian.txt").write_text("essai", encoding="utf-8")
        parent = QWidget()
        try:
            fen = ouvrir_fenetre(parent, d, {"title": "essai"}, None)
            self.assertIsNotNone(fen)
            self.assertIn(fen, getattr(parent, "_fenetres_fichiers", []))
        finally:
            parent.deleteLater()


class LesFichesDeFiguresSontBilingues(unittest.TestCase):
    """Elles expliquent comment LIRE une figure QTAIM : ce sont celles dont un lecteur non
    francophone a le plus besoin, et elles étaient restées en français."""

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang("fr")

    def test_les_deux_tables_ont_les_memes_cles(self):
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        from lilian.ui.qtaimmm_window import AIDE_FIGURES
        self.assertEqual(sorted(AIDE_FIGURES), sorted(AIDE_FIGURES_EN),
                         "une figure décrite dans une langue et pas dans l'autre")

    def test_les_neuf_figures_sont_couvertes(self):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        from lilian.ui.qtaimmm_window import AIDE_FIGURES
        for cle in OPTIONS_FIGURES:
            self.assertIn(cle, AIDE_FIGURES, cle)
            self.assertIn(cle, AIDE_FIGURES_EN, cle)

    def test_la_fiche_change_de_langue(self):
        from lilian.ui.qtaimmm_window import aide_figure
        i18n.set_lang("fr")
        tf, cf = aide_figure("nci")
        i18n.set_lang("en")
        te, ce = aide_figure("nci")
        self.assertEqual("Diagramme NCI", tf)
        self.assertEqual("NCI diagram", te)
        self.assertNotEqual(cf, ce)
        self.assertIn("Ce que c'est", cf)
        self.assertIn("What it is", ce)

    def test_la_version_anglaise_na_pas_de_francais_oublie(self):
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        suspects = ("Ce que c'est", "À quoi ça sert", "Comment la lire", "Comment le lire",
                    "Ce qu'elle ne dit pas", "Ce qu'il ne dit pas", "c'est-à-dire")
        for cle, (titre, corps) in AIDE_FIGURES_EN.items():
            for s in suspects:
                self.assertNotIn(s, corps, f"français resté dans la fiche « {cle} » : « {s} »")
            self.assertNotIn("é", titre.replace("é", "é") if False else "",
                             "")  # titres : vérifiés ci-dessous

    def test_les_titres_anglais_sont_en_anglais(self):
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        for cle, (titre, _c) in AIDE_FIGURES_EN.items():
            for mot in ("Carte", "Densité", "Graphe", "Énergies", "Diagramme", "Surface d'"):
                self.assertNotIn(mot, titre, f"titre français pour « {cle} » : {titre}")

    def test_les_fiches_gardent_les_memes_grandeurs(self):
        """Les seuils et les symboles sont le CONTENU : ils doivent être identiques d'une langue à
        l'autre, sinon la fiche anglaise enseigne autre chose que la française."""
        import re
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        from lilian.ui.qtaimmm_window import AIDE_FIGURES
        for cle in AIDE_FIGURES:
            nf = sorted(re.findall(r"\d+[.,]?\d*", AIDE_FIGURES[cle][1]))
            ne = sorted(re.findall(r"\d+[.,]?\d*", AIDE_FIGURES_EN[cle][1]))
            self.assertEqual([x.replace(",", ".") for x in nf],
                             [x.replace(",", ".") for x in ne],
                             f"les nombres diffèrent dans la fiche « {cle} »")

    def test_la_fiche_souvre_dans_les_deux_langues(self):
        from lilian.ui.qtaimmm_window import AideFigure
        for code in ("fr", "en"):
            i18n.set_lang(code)
            d = AideFigure(None, "surface")
            try:
                self.assertTrue(d.windowTitle())
            finally:
                d.deleteLater()

    def test_une_cle_inconnue_ne_plante_pas(self):
        from lilian.ui.qtaimmm_window import aide_figure
        for code in ("fr", "en"):
            i18n.set_lang(code)
            titre, corps = aide_figure("figure_qui_nexiste_pas")
            self.assertTrue(titre)
            self.assertTrue(corps)


class LeRapportDincident(unittest.TestCase):
    """Les renseignements qu'on réclame à qui signale une panne, rassemblés d'un coup."""

    def test_il_contient_ce_quon_demande_toujours(self):
        from lilian import rapport as R
        txt = R.rapport_incident(trace="ValueError: essai",
                                 dernier={"engine": "xtb", "level": "--gfn 2", "task": "optts",
                                          "code": "LIL1,XTB,GFN2,OPTTS,CHG:0"})
        for morceau in ("RAPPORT D'INCIDENT", "version", "système", "architecture", "Python",
                        "PySide6", "NumPy", "DERNIER CALCUL", "TRACE PYTHON", "MOTEURS"):
            self.assertIn(morceau, txt, f"« {morceau} » manque au rapport")
        self.assertIn("LIL1,XTB,GFN2,OPTTS", txt, "le code de reproductibilité doit y être")

    def test_il_ne_fuit_aucun_chemin_personnel(self):
        """Un rapport se colle dans un message public : le chemin d'un dossier de travail dit où
        quelqu'un range ses affaires sans rien apprendre sur la panne."""
        from lilian import rapport as R
        txt = R.rapport_incident(dernier={"engine": "xtb",
                                          "dir": "/home/quelquun/prive/calculs/abc123"})
        self.assertNotIn("quelquun", txt)
        self.assertNotIn("/prive/", txt)
        self.assertIn("abc123", txt, "le NOM du dossier doit rester, pour s'y retrouver")

    def test_sans_dernier_calcul_il_le_dit(self):
        from lilian import rapport as R
        txt = R.rapport_incident()
        self.assertIn("DERNIER CALCUL", txt)
        self.assertIn("aucun calcul", txt)

    def test_il_garde_la_fin_des_journaux_pas_le_debut(self):
        """La panne est à la fin, jamais au début, et un journal entier rendrait le rapport
        incollable."""
        from lilian import rapport as R
        d = Path(tempfile.mkdtemp())
        f = d / "j.txt"
        f.write_text("\n".join("ligne %d" % i for i in range(500)), encoding="utf-8")
        bout = R._fin(f, 10)
        self.assertIn("ligne 499", bout)
        self.assertNotIn("ligne 0\n", bout)
        self.assertIn("lignes précédentes non reproduites", bout)

    def test_un_journal_absent_ne_plante_pas(self):
        from lilian import rapport as R
        self.assertEqual("(absent)", R._fin(Path(tempfile.mkdtemp()) / "rien.txt"))

    def test_il_sécrit_sur_le_disque(self):
        from lilian import rapport as R
        d = Path(tempfile.mkdtemp())
        f = R.ecrire(d, trace="essai")
        self.assertIsNotNone(f)
        self.assertTrue(f.exists())
        self.assertIn("RAPPORT D'INCIDENT", f.read_text(encoding="utf-8"))

    def test_le_bouton_est_dans_la_boite_derreur(self):
        src = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.index("Lilian — erreur interne")
        bout = src[i:i + 2200]
        self.assertIn("Copier le rapport complet", bout)
        self.assertIn("rapport_incident", bout)

    def test_le_bouton_est_aussi_dans_info(self):
        """Une panne ne se manifeste pas toujours par une exception : un calcul qui ne rend rien, un
        moteur absent, une figure vide. Le rapport doit pouvoir être demandé sans attendre."""
        from lilian.ui.info_dialog import InfoDialog
        d = InfoDialog()
        try:
            self.assertIn("Rapport d'incident…",
                          [b.text() for b in d.findChildren(QPushButton)])
            self.assertTrue(callable(d._rapport))
        finally:
            d.close()

    def test_le_calcul_en_cours_est_connu_du_rapport(self):
        """Un plantage arrive PENDANT un calcul — c'est le cas le plus fréquent — et à ce moment-là
        aucun résultat n'a été enregistré."""
        # LA FENÊTRE EST BORNÉE PAR LA FONCTION, pas par 1600 caractères : une borne arbitraire
        # se déplace au premier commentaire ajouté, et le test annonce alors une régression qui
        # n'existe pas.
        import aide_inspecteur
        corps = aide_inspecteur.corps_de(RACINE / "lilian" / "ui" / "calc_panel.py", "_start")
        self.assertIn("dernier_calcul", corps,
                      "le calcul en cours n'est pas noté au lancement")
        mw = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("dernier_calcul = None", mw,
                      "la fenêtre principale doit toujours avoir l'attribut")


if __name__ == "__main__":
    unittest.main()
