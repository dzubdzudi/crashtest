# -*- coding: utf-8 -*-
"""Lot 73 : axe du temps de la MD, ligand reconnu, MM-GBSA au rapport, figures lisibles une à une."""
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _programme(chemin="lilian/md/worker_src.py", variable="WORKER"):
    src = (RACINE / chemin).read_text(encoding="utf-8")
    d = src.index("r'''", src.index(variable + " = ")) + 4
    return src[d:src.index("'''", d)]


class LAxeDuTempsVientDesReglages(unittest.TestCase):
    """Une nanoseconde s'affichait de 0 à 0,1 ns : le fichier ne porte pas son pas."""

    def setUp(self):
        self.prog = _programme()

    def test_l_axe_n_est_plus_repris_brut_du_fichier(self):
        d = self.prog.index("def analyse_trajectory")
        corps = self.prog[d:self.prog.index("\ndef ", d + 1)]
        # mdtraj remplit `t.time` de 0, 1, 2… quand le DCD ne porte pas son pas : une
        # picoseconde par image, quelle que soit la simulation.
        self.assertIn('out["time_ps"] = [float((n_skip + i) * pas_ps)', corps)
        self.assertIn('out["dt_ps"]', corps)

    def test_l_axe_reconstruit_rend_la_duree_reelle(self):
        """On rejoue le calcul de l'axe : 100 images écrites toutes les 10 ps font bien 1 ns."""
        n_skip, pas_ps, n = 0, 10.0, 100
        axe = [float((n_skip + i) * pas_ps) for i in range(n)]
        self.assertAlmostEqual(axe[-1] / 1000.0, 0.99, places=2)
        # Ce que donnait l'ancien code, et qui s'affichait 0 → 0,1 ns :
        ancien = list(range(n))
        self.assertAlmostEqual(ancien[-1] / 1000.0, 0.099, places=3)

    def test_le_debut_ecarte_decale_l_axe_sans_le_remettre_a_zero(self):
        d = self.prog.index("def analyse_trajectory")
        corps = self.prog[d:self.prog.index("\ndef ", d + 1)]
        # L'origine du graphe doit rester le début de la SIMULATION, pas celui de la fenêtre
        # analysée : sinon deux analyses du même calcul ne se comparent plus.
        self.assertIn("n_skip + i", corps)


class LeLigandEstReconnuSousTousSesNoms(unittest.TestCase):
    """« resname LIG » seul : un ligand nommé UNK n'existait pas pour l'analyse."""

    def test_l_analyse_cherche_les_memes_noms_que_le_mm_gbsa(self):
        prog = _programme()
        d = prog.index("def analyse_trajectory")
        corps = prog[d:prog.index("\ndef ", d + 1)]
        self.assertIn("ligand_resnames", corps)
        self.assertNotIn('select("resname LIG and element != H")', corps)
        # Le MM-GBSA les connaissait déjà : les deux doivent lire la même liste.
        self.assertIn('"LIG", "UNL", "UNK"', corps)

    def test_le_nom_trouve_est_rapporte(self):
        prog = _programme()
        self.assertIn('out["ligand_resname"]', prog)


class LeMmGbsaFigureAuRapport(unittest.TestCase):
    """Le calcul tournait, le rapport n'en portait ni carte ni figure."""

    @staticmethod
    def _res(avec_gb=True):
        n = 20
        res = {"time_ps": [i * 10.0 for i in range(n)],
               "rmsd_nm": [0.05 + 0.001 * i for i in range(n)],
               "rmsd_ligand_nm": [0.2 + 0.004 * i for i in range(n)],
               "rg_nm": [1.0] * n, "rmsf_nm": [0.1, 0.2], "residues": [1, 2],
               "contacts": [12] * n, "hbonds": []}
        if avec_gb:
            res["mmgbsa"] = {"frames": n, "dG_kcal": -8.2, "dG_sd": 4.184,
                             "dG_frames_kcal": [-8.2 + 0.1 * ((i % 5) - 2) for i in range(n)]}
        return res

    def _construire(self, res):
        import tempfile
        from lilian.md import report
        d = pathlib.Path(tempfile.mkdtemp()) / "r.html"
        report.build(res, {"production_ns": 1.0, "timestep_fs": 2.0, "temperature": 300}, d)
        return d.read_text(encoding="utf-8")

    def test_la_serie_par_image_est_rendue_par_le_calcul(self):
        prog = _programme()
        d = prog.index("def resume_mmgbsa")
        corps = prog[d:prog.index("\ndef ", d + 1)]
        # Sans la série, aucune figure n'est traçable et l'on ne voit pas si la valeur dérive.
        self.assertIn('"dG_frames_kcal"', corps)

    def test_le_rapport_porte_une_carte_et_une_figure_mm_gbsa(self):
        h = self._construire(self._res())
        self.assertIn("MM-GBSA binding enthalpy", h)
        self.assertIn("MM-GBSA binding enthalpy per frame", h)

    def test_sans_mm_gbsa_le_rapport_ne_ment_pas(self):
        h = self._construire(self._res(avec_gb=False))
        self.assertNotIn("MM-GBSA binding enthalpy per frame", h)

    def test_le_rmsd_de_la_proteine_a_sa_propre_figure(self):
        h = self._construire(self._res())
        # Tracée avec celle du ligand, la courbe de la protéine s'écrase contre l'axe : le ligand
        # bouge de plusieurs ångströms là où le squelette varie de quelques dixièmes.
        self.assertIn("Protein RMSD over time", h)

    def test_chaque_figure_porte_son_explication(self):
        h = self._construire(self._res())
        self.assertGreaterEqual(h.count('"help"'), 5)

    def test_le_rapport_est_en_anglais(self):
        from aide_francais import francais_dans, vocabulaire_francais
        h = self._construire(self._res())
        import re
        titres = re.findall(r'"(?:title|xlabel|ylabel)": "([^"]+)"', h)
        vocab = vocabulaire_francais()
        for txt in titres:
            self.assertEqual(francais_dans(txt, vocab), set(), "titre resté français : %s" % txt)


class LesReglagesDAnalyseSontToujoursLus(unittest.TestCase):
    """La case « ns skipped » était saisie, enregistrée… et ignorée par trois appels sur quatre."""

    def test_un_seul_point_de_passage_lit_les_reglages(self):
        prog = _programme()
        self.assertIn("def analyser(tag, topology):", prog)
        d = prog.index("def analyser(tag, topology):")
        corps = prog[d:prog.index("\ndef ", d + 1)]
        for cle in ("contact_nm", "hbond_occ", "skip_ns", "view_frames", "pas_entre_images"):
            self.assertIn(cle, corps)

    def test_tous_les_appels_passent_par_lui(self):
        prog = _programme()
        # Il ne doit plus rester d'appel direct qui reparte des valeurs par défaut.
        direct = [l for l in prog.splitlines()
                  if "analyse_trajectory(" in l and "def analyse_trajectory" not in l
                  and "return analyse_trajectory" not in l]
        self.assertEqual(direct, [], "appels directs restants : %s" % direct[:3])


class ChaqueFigureAUneAideEtUnEnregistrement(unittest.TestCase):
    """Un seul « ? » et un seul bouton pour toute la planche : ni l'un ni l'autre n'allait."""

    @staticmethod
    def _donnees():
        return {"cards": [("Protein RMSD", "0.80 Å", "maximum 1.2 Å")],
                "charts": [{"title": "RMSD over time", "help": "Read the plateau.",
                            "xlabel": "Time (ns)", "ylabel": "RMSD (Å)", "xname": "t =",
                            "unit": " Å",
                            "series": [{"name": "Protein", "x": [0, 1, 2], "y": [0.1, 0.5, 0.6]}]},
                           {"title": "MM-GBSA binding enthalpy per frame", "help": "Watch the spread.",
                            "xlabel": "Time (ns)", "ylabel": "ΔH", "xname": "t =", "signed": True,
                            "series": [{"name": "ΔH", "x": [0, 1, 2], "y": [-8, -7.5, -8.2]}]}]}

    def _fenetre(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.md_rapport import RapportMd
        d = RapportMd(None, self._donnees(), "/tmp", "")
        self.addCleanup(d.deleteLater)
        return d

    def test_une_carte_par_figure_avec_son_aide(self):
        d = self._fenetre()
        self.assertEqual(len(d.cartes_graphes), 2)
        self.assertIn("plateau", d.cartes_graphes[0].aide())
        self.assertIn("spread", d.cartes_graphes[1].aide())

    def test_chaque_figure_propose_son_propre_fichier(self):
        d = self._fenetre()
        noms = [c.nom_fichier() for c in d.cartes_graphes]
        self.assertEqual(len(set(noms)), 2, "deux figures ne peuvent pas proposer le même fichier")
        self.assertTrue(all(n.endswith(".png") for n in noms))

    def test_le_plein_ecran_se_commande(self):
        from PySide6.QtCore import Qt
        d = self._fenetre()
        self.assertTrue(d.b_grand.isChecked())
        d.b_grand.setChecked(False)
        self.assertFalse(bool(d.windowState() & Qt.WindowMaximized))
        d.b_grand.setChecked(True)
        self.assertTrue(bool(d.windowState() & Qt.WindowMaximized))

    def test_le_curseur_de_lecture_donne_la_valeur_sous_la_souris(self):
        """Le trait suiveur de la page HTML, dans la fenêtre du logiciel."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.md_rapport import peindre_courbe
        cfg = self._donnees()["charts"][0]
        rendus = []
        for survol in (None, 300.0):
            img = QImage(620, 330, QImage.Format_RGB32)
            img.fill(0xFFFFFFFF)
            p = QPainter(img)
            g = peindre_courbe(p, cfg, QRectF(0, 0, 620, 330), survol)
            p.end()
            rendus.append(img)
            self.assertIn("cadre", g)
        # Le trait et l'étiquette changent le dessin : sans eux les deux images seraient identiques.
        self.assertNotEqual(rendus[0].constBits().tobytes(), rendus[1].constBits().tobytes())

    def test_la_figure_exportee_n_emporte_pas_le_trait_de_lecture(self):
        d = self._fenetre()
        c = d.cartes_graphes[0]
        c.resize(620, 330)
        c._survol = 300.0
        img = c.image(dpi=96)
        c._survol = None
        img2 = c.image(dpi=96)
        self.assertEqual(img.constBits().tobytes(), img2.constBits().tobytes(),
                         "le trait suit la souris : il n'a rien à faire dans un article")


class LeCodeSAfficheEnEntier(unittest.TestCase):
    """Une boîte de message ne replie qu'aux espaces ; un code n'en contient aucun."""

    def test_le_code_entier_est_lisible_et_repliable(self):
        from PySide6.QtGui import QTextOption
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.code_dialog import FenetreCode
        code = "LIL1,MD,amber14-all.xml,MD," + ",".join("K%d:v%d" % (i, i) for i in range(30))
        f = FenetreCode(None, code, "Calculation code", "")
        self.addCleanup(f.deleteLater)
        self.assertGreater(len(code), 200)
        self.assertEqual(f.zone.toPlainText(), code, "le code doit être là en entier")
        self.assertEqual(f.zone.wordWrapMode(), QTextOption.WrapAnywhere)

    def test_la_md_n_emploie_plus_une_boite_de_message(self):
        src = (RACINE / "lilian" / "ui" / "md_panel.py").read_text(encoding="utf-8")
        d = src.index("def _show_code")
        corps = src[d:src.index("\n    def ", d + 1)]
        self.assertIn("code_dialog", corps)
        self.assertNotIn("QMessageBox", corps)


class PlusDIndicationGpuSurLaBarre(unittest.TestCase):
    def test_la_barre_3d_ne_porte_plus_gpu_ni_cpu(self):
        from PySide6.QtWidgets import QApplication, QLabel, QToolButton
        QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        self.assertIsNone(w.view3d.b_render)
        w.view3d.refresh_render_badge()          # ne doit rien lever
        libelles = ([b.text() for b in w.view3d.findChildren(QToolButton)]
                    + [l.text() for l in w.view3d.findChildren(QLabel)])
        self.assertNotIn("GPU", libelles)
        self.assertNotIn("CPU", libelles)


class ToutesLesFenetresSontEnAnglais(unittest.TestCase):
    """Le détecteur apprend son vocabulaire des tables : rien à tenir à jour."""

    def test_aucune_fenetre_n_affiche_de_francais(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from aide_francais import textes_suspects, vocabulaire_francais
        from lilian import i18n, traduction
        avant = i18n.lang()
        self.addCleanup(lambda: (i18n.set_lang(avant),
                                 QSettings("Lilian", "Lilian").setValue("lang", avant)))
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(app)
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        vocab = vocabulaire_francais()
        fenetres = [("main", w), ("NEB", w.open_neb()), ("MD options", w.md_panel.opt_dialog)]
        try:
            w.open_qtaimmm()
            if getattr(w, "_qtaimmm", None) is not None:
                fenetres.append(("QTAIM/MM", w._qtaimmm))
        except Exception:
            pass
        restes = {}
        for nom, f in fenetres:
            for _c, _p, txt, mots in textes_suspects(f, vocab):
                restes[txt] = (nom, mots)
        self.assertEqual(restes, {}, "textes restés en français : %s" % list(restes)[:6])


if __name__ == "__main__":
    unittest.main()
