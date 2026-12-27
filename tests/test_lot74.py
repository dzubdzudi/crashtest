# -*- coding: utf-8 -*-
"""Lot 74 : un seul constructeur de rapport, skip interactif, SCF rattrapée, entropie, NEB éditable."""
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _programme(chemin="lilian/md/worker_src.py", variable="WORKER"):
    src = (RACINE / chemin).read_text(encoding="utf-8")
    d = src.index("r'''", src.index(variable + " = ")) + 4
    return src[d:src.index("'''", d)]


class UnSeulConstructeurDeRapport(unittest.TestCase):
    """Deux modules bâtissaient le rapport : les corrections allaient dans celui qu'on ne voyait pas."""

    def test_report_build_delegue_au_module_que_la_fenetre_emploie(self):
        src = (RACINE / "lilian" / "md" / "report.py").read_text(encoding="utf-8")
        d = src.index("def build(")
        corps = src[d:]
        self.assertIn("rapport_html", corps)
        # Plus aucune construction parallèle : la façade ne doit rien bâtir elle-même.
        self.assertNotIn("charts.append", corps)
        self.assertNotIn("cards.append", corps)

    def test_la_fenetre_et_le_fichier_viennent_du_meme_endroit(self):
        panneau = (RACINE / "lilian" / "ui" / "md_panel.py").read_text(encoding="utf-8")
        self.assertIn("RH.construire(cumul, brut)", panneau)
        from lilian.md import rapport_html
        self.assertTrue(hasattr(rapport_html, "construire"))


class LeRapportPorteToutCeQuOnLuiDemande(unittest.TestCase):
    @staticmethod
    def _rapport(avec_gb=True, avec_lig=True):
        n = 30
        r = {"time_ps": [i * 10.0 for i in range(n)],
             "rmsd_nm": [0.05 + 0.001 * i for i in range(n)],
             "rg_nm": [1.5] * n, "rmsf_nm": [0.1, 0.2], "residues": [1, 2],
             "contacts": [20] * n, "contact_nm": 0.4, "frames": n}
        if avec_lig:
            r["rmsd_ligand_nm"] = [0.2 + 0.004 * i for i in range(n)]
        if avec_gb:
            r["mmgbsa"] = {"frames": n, "dG_kcal": -9.1, "dG_sd": 4.184,
                           "dG_frames_kcal": [-9.1 + 0.1 * ((i % 5) - 2) for i in range(n)],
                           "e_complex": -1000.0, "e_receptor": -900.0, "e_ligand": -60.0,
                           "TdS_kcal": 3.0}
        return r

    def _construire(self, **kw):
        from lilian.md import rapport_html
        return rapport_html.construire(self._rapport(**kw), {"production_ns": 1.0})

    def test_le_rmsd_de_la_proteine_a_sa_propre_figure(self):
        titres = [c["title"] for c in self._construire()["charts"]]
        self.assertIn("Protein RMSD over time", titres)

    def test_le_mm_gbsa_a_sa_figure_et_sa_carte(self):
        d = self._construire()
        self.assertIn("MM-GBSA \u0394E per frame", [c["title"] for c in d["charts"]])
        self.assertTrue(any("MM-GBSA" in c[0] for c in d["cards"]))

    def test_l_incertitude_du_mm_gbsa_n_est_plus_toujours_nulle(self):
        """La carte lisait une clé que le calcul n'écrit pas : l'écart affiché valait 0,0 toujours."""
        carte = next(c for c in self._construire()["cards"] if "MM-GBSA" in c[0])
        self.assertNotIn("\u00b1 0.0 ", carte[1])

    def test_un_mm_gbsa_degenere_montre_ses_trois_termes(self):
        from lilian.md import rapport_html
        r = self._rapport()
        r["mmgbsa"]["dG_kcal"] = 0.0          # le cas que l'utilisateur rapporte
        d = rapport_html.construire(r, {})
        carte = next(c for c in d["cards"] if "MM-GBSA" in c[0])
        # Un zéro seul n'apprend rien ; avec les trois énergies, on voit lequel cloche.
        for mot in ("complex", "receptor", "ligand"):
            self.assertIn(mot, carte[2])

    def test_l_entropie_donne_une_enthalpie_libre(self):
        d = self._construire()
        self.assertTrue(any("Binding free energy" in c[0] for c in d["cards"]))

    def test_sans_ligand_le_rapport_ne_cree_pas_de_figure_vide(self):
        titres = [c["title"] for c in self._construire(avec_lig=False, avec_gb=False)["charts"]]
        self.assertNotIn("Protein RMSD over time", titres)
        self.assertNotIn("MM-GBSA \u0394E per frame", titres)

    def test_chaque_figure_est_expliquee(self):
        for c in self._construire()["charts"]:
            self.assertTrue(c.get("help"), "figure sans explication : %s" % c["title"])

    def test_la_methode_dit_comment_les_liaisons_h_sont_detectees(self):
        self.assertIn("Baker", self._construire()["method"])


class LEntropieDInteraction(unittest.TestCase):
    """Elle se tire de la fluctuation déjà calculée : aucun mode normal, aucun calcul de plus."""

    def setUp(self):
        code = _programme()
        d = code.index("def _entropie_interaction")
        self.ns = {"__name__": "x"}
        exec(compile(code[d:code.index("def resume_mmgbsa")], "x", "exec"), self.ns)

    def test_une_serie_serree_coute_peu_d_entropie(self):
        f = self.ns["_entropie_interaction"]
        serree = np.random.RandomState(0).normal(-40, 2, 300)
        large = np.random.RandomState(1).normal(-40, 12, 300)
        self.assertLess(f(serree), f(large),
                        "plus l'énergie d'interaction fluctue, plus le terme entropique est grand")
        self.assertGreater(f(serree), 0.0)

    def test_elle_refuse_plutot_que_d_inventer(self):
        f = self.ns["_entropie_interaction"]
        self.assertIsNone(f(np.array([1.0, 2.0, 3.0])), "trop peu d'images")
        self.assertIsNone(f(np.random.RandomState(2).normal(0, 900, 300)), "exponentielle qui déborde")
        self.assertIsNone(f(None))


class LeSkipSeRegleDansLeRapport(unittest.TestCase):
    """Juger que le début est à jeter demande d'avoir vu la courbe : le régler ne doit rien relancer."""

    def _fenetre(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.md_rapport import RapportMd
        ch = [{"title": "RMSD over time", "skippable": True, "xlabel": "Time (ns)",
               "ylabel": "RMSD (Å)", "unit": " Å", "xname": "t =",
               "series": [{"name": "Protein", "x": [i * 0.01 for i in range(100)],
                           "y": [0.2 + 0.6 * min(1, i / 20.0) for i in range(100)]}]}]
        d = RapportMd(None, {"cards": [["Protein RMSD", "0.70 ± 0.20 Å", "max 0.8"]],
                             "charts": ch}, "/tmp", "")
        self.addCleanup(d.deleteLater)
        return d

    def test_ecarter_le_debut_recoupe_les_courbes(self):
        d = self._fenetre()
        self.assertEqual(len(d.cartes_graphes[0].cfg["series"][0]["x"]), 100)
        d.sp_skip.setValue(0.30)
        self.assertEqual(len(d.cartes_graphes[0].cfg["series"][0]["x"]), 70)

    def test_revenir_a_zero_rend_la_figure_de_depart(self):
        d = self._fenetre()
        avant = list(d.cartes_graphes[0].cfg["series"][0]["y"])
        d.sp_skip.setValue(0.45)
        d.sp_skip.setValue(0.0)
        self.assertEqual(d.cartes_graphes[0].cfg["series"][0]["y"], avant)

    def test_les_moyennes_suivent(self):
        d = self._fenetre()
        d.sp_skip.setValue(0.30)
        # Sur le plateau seul, l'écart-type s'effondre : c'est tout l'intérêt du réglage.
        valeur = d.bande.cartes[0][1]
        self.assertIn("0.80", valeur)
        self.assertIn("0.00", valeur)


class LeRapportSeLitEnDeuxColonnes(unittest.TestCase):
    def test_les_figures_sont_disposees_en_grille(self):
        src = (RACINE / "lilian" / "ui" / "md_rapport.py").read_text(encoding="utf-8")
        self.assertIn("QGridLayout", src)
        self.assertIn("i // 2, i % 2", src)

    def test_les_cartes_passent_a_la_ligne_plutot_que_de_se_tronquer(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.md_rapport import BandeCartes
        b = BandeCartes([["A", "1", "x"]] * 5)
        b.resize(700, 10)
        self.addCleanup(b.deleteLater)
        self.assertGreaterEqual(b._rangees(), 2, "cinq cartes sur 700 px ne tiennent pas sur une ligne")
        b.resize(1600, 10)
        self.assertEqual(b._rangees(), 1)


class UneScfQuiNeConvergePasNArretePlusTout(unittest.TestCase):
    """Un seul gradient manqué tuait une recherche d'état de transition entière."""

    def setUp(self):
        self.prog = _programme("lilian/qm/cheminrun.py")

    def test_les_reprises_sont_prevues(self):
        self.assertIn("--iterations", self.prog)
        d = self.prog.index('if (p.returncode != 0 or not f.exists()) and "converge"')
        bloc = self.prog[d:d + 900]
        self.assertIn("--acc", bloc)
        self.assertIn("--etemp", bloc)

    def test_l_echec_definitif_dit_ou_chercher(self):
        self.assertIn("charge", self.prog[self.prog.index("indice ="):][:600])
        self.assertIn("multiplicit", self.prog[self.prog.index("indice ="):][:600])

    def test_la_reprise_rattrape_vraiment_un_echec(self):
        """Avec un xtb qui échoue tant qu'on ne lui passe pas --iterations, la recherche aboutit."""
        import os
        import stat
        import tempfile
        import aide_xtb_factice as fx
        from rdkit import Chem
        from rdkit.Chem import AllChem, rdMolTransforms as T
        from lilian.engines import manager
        from lilian.qm import cheminrun, xtb as X
        boite = pathlib.Path(tempfile.mkdtemp())
        vrai = fx.installer(boite, "CC")
        if os.name == "nt":
            self.skipTest("le script de substitution est écrit pour un shell POSIX")
        faux = boite / "xtb_scf"
        faux.write_text("#!/bin/sh\n"
                        "for a in \"$@\"; do\n"
                        "  if [ \"$a\" = \"--iterations\" ]; then exec %s \"$@\"; fi\n"
                        "done\n"
                        "echo \"-1- scf: Self consistent charge iterator did not converge\"\n"
                        "exit 1\n" % vrai, encoding="utf-8")
        faux.chmod(faux.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        ancien = manager.xtb_exe
        manager.xtb_exe = lambda: faux
        self.addCleanup(lambda: setattr(manager, "xtb_exe", ancien))
        m = Chem.AddHs(Chem.MolFromSmiles("CC"))
        AllChem.EmbedMolecule(m, randomSeed=3)
        AllChem.MMFFOptimizeMolecule(m)
        c = m.GetConformer()
        T.SetDihedralDeg(c, 2, 0, 1, 5, T.GetDihedralDeg(c, 2, 0, 1, 5) + 60.0)
        els = [a.GetSymbol() for a in m.GetAtoms()]
        col = np.array([[c.GetAtomPosition(i).x, c.GetAtomPosition(i).y, c.GetAtomPosition(i).z]
                        for i in range(m.GetNumAtoms())])
        lignes = []
        r = cheminrun.run("optts", els, col, X.XtbSettings(),
                          pathlib.Path(tempfile.mkdtemp()), log=lignes.append, maxiter=30)
        self.assertTrue(r.get("ok"), "la reprise doit sauver la recherche : %s" % str(r)[:160])
        self.assertTrue(any("reprise" in l or "retrying" in l for l in lignes))


class LesVuesDuNebSontEditables(unittest.TestCase):
    def test_les_outils_sont_la_et_la_sphere_armillaire_absente(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        f = w.open_neb()
        for vue in (f.panneau.depart.vue, f.panneau.arrivee.vue):
            self.assertTrue(vue.bar.isVisibleTo(f), "sans outils on ne peut rien corriger")
            self.assertFalse(vue.gizmo.visible(),
                             "le globe prend deux fois la place pour deux fois la même chose")


class LeRepereDeValenceEstCoupeParDefaut(unittest.TestCase):
    def test_coupe_tant_qu_on_ne_l_allume_pas(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui import reperes
        s = QSettings("Lilian", "Lilian")
        avant = s.value(reperes.CLE_VALENCE, None)
        self.addCleanup(lambda: (s.setValue(reperes.CLE_VALENCE, avant) if avant is not None
                                 else s.remove(reperes.CLE_VALENCE)))
        s.remove(reperes.CLE_VALENCE)
        self.assertFalse(reperes.montrer_valence())
        reperes.poser_valence(True)
        self.assertTrue(reperes.montrer_valence())


class LeScanRelaxeOuvreSaPage(unittest.TestCase):
    def test_demander_les_atomes_mene_a_la_page_du_scan(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.calc._show_scan_config(False)
        w.relaxed_scan()
        self.assertEqual(w.calc.tabs.tabText(w.calc.tabs.currentIndex()), "Scan")
        self.assertFalse(w.calc.b_scan.isHidden())
        # L'instruction doit être là, quelle que soit la langue : c'est elle qui dit quoi faire.
        self.assertTrue(w.calc.scan_info.text().strip(), "l'instruction doit s'afficher")
        self.assertIn("3D", w.calc.scan_info.text())


class LesMessagesDesCheminsSontEnAnglais(unittest.TestCase):
    def test_le_journal_d_un_optts_ne_contient_pas_de_francais(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from aide_francais import francais_dans, vocabulaire_francais
        from lilian import i18n, traduction
        from lilian.ui.calc_panel import _tr_journal
        avant = i18n.lang()
        self.addCleanup(lambda: (i18n.set_lang(avant),
                                 QSettings("Lilian", "Lilian").setValue("lang", avant)))
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(app)
        vocab = vocabulaire_francais()
        messages = ["  %d gradients calculés" % 10,
                    "Recherche d'état de transition : hessienne initiale (%d gradients)…" % 48,
                    "point selle atteint en %d pas et %d gradients" % (3, 51),
                    "chemin de %d images" % 29,
                    "SCF non convergée : reprise avec %s" % "--iterations 500"]
        for m in messages:
            # On traduit le GABARIT, puis on formate : l'inverse ne trouve jamais sa table.
            gabarit = m.replace("10", "%d").replace("48", "%d").replace("3 pas", "%d pas")
            sortie = _tr_journal(m)
            restes = francais_dans(sortie, vocab)
            self.assertEqual(restes, set(), "resté français : %r -> %r" % (m, sortie))


if __name__ == "__main__":
    unittest.main()
