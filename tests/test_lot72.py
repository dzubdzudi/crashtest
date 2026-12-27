# -*- coding: utf-8 -*-
"""Lot 72 : sous-processus sous Windows, valence libre, carte ESP cadrée, Mat & Meth depuis un code."""
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _programme(chemin, variable="WORKER"):
    src = (RACINE / chemin).read_text(encoding="utf-8")
    d = src.index("r'''", src.index(variable + " = ")) + 4
    return src[d:src.index("'''", d)]


class LesSousProcessusNOuvrentPasDeConsole(unittest.TestCase):
    """Fenêtre noire hors du logiciel, journal vide, UnicodeDecodeError : trois symptômes, une cause."""

    def test_le_lanceur_des_chemins_a_les_trois_precautions(self):
        src = (RACINE / "lilian/qm/cheminrun.py").read_text(encoding="utf-8")
        d = src.index("p = subprocess.Popen([str(py)")
        appel = src[d:src.index(")", src.index("creationflags", d))]
        # Sans ce drapeau, Windows ouvre une console à chaque lancement.
        self.assertIn("creationflags", appel)
        self.assertIn("manager.NO_WINDOW", appel)
        # Sans l'encodage, la sortie est décodée en cp1252 : le premier octet venu casse le
        # fil de lecture, le journal reste vide et le processus meurt sur un code opaque.
        self.assertIn('encoding="utf-8"', appel)
        self.assertIn('errors="replace"', appel)
        self.assertIn("stdin=subprocess.DEVNULL", appel)

    def test_le_programme_embarque_lance_xtb_sans_console(self):
        # Ce lancement-là est répété une fois par gradient : des centaines de fenêtres sinon.
        prog = _programme("lilian/qm/cheminrun.py")
        self.assertIn("SANS_FENETRE", prog)
        d = prog.index('subprocess.run([JOB["xtb"]]')
        appel = prog[d:prog.index(")", prog.index("creationflags", d))]
        self.assertIn("creationflags=SANS_FENETRE", appel)
        self.assertIn('encoding="utf-8"', appel)

    def test_le_programme_embarque_reste_du_python_valide(self):
        compile(_programme("lilian/qm/cheminrun.py"), "cheminrun_worker", "exec")


class LaValenceAvertitSansJamaisEmpecher(unittest.TestCase):
    """« Je veux avoir le droit de le faire » : le chercheur décide, le logiciel suit."""

    def test_un_azote_a_cinq_liaisons_se_dessine(self):
        from lilian.chem import edit, valence_check as V
        from lilian.chem.molecule import Molecule
        m = Molecule()
        n = edit.add_free_atom(m, "N", (0, 0, 0), 0.0, 0.0)
        for _ in range(5):
            edit.attach_atom(m, m.atoms.index(n), "C", None, None, 1)
        voisins = [m.atoms[j].el for j in m.neighbors(m.atoms.index(n))]
        self.assertEqual(voisins.count("C"), 5, "les cinq liaisons doivent tenir")
        odds = V.check(m)
        self.assertTrue(odds, "et l'écart doit être SIGNALÉ, sans être défait")

    def test_le_relachement_survit_a_la_disparition_de_l_atome_de_depart(self):
        """Poser une liaison réajuste les H : celui dont partait le geste pouvait disparaître.

        L'appel suivant à `index()` levait alors « Atom(el='H', …) is not in list » en plein
        relâchement de la souris : le geste semblait refusé et le dessin était perdu. La fonction
        vérifie désormais l'indice de départ, et redemande la position après chaque édition.

        La vue est construite SEULE, sans la fenêtre principale : le défaut est dans le widget, et
        ce qui l'entoure n'y change rien.
        """
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.chem import edit
        from lilian.chem.molecule import Molecule
        from lilian.ui.view2d import View2D, pre_state
        m = Molecule()
        n = edit.add_free_atom(m, "N", (0, 0, 0), 0.0, 0.0)
        for _ in range(2):
            edit.attach_atom(m, m.atoms.index(n), "C", None, None, 1)
        libre = edit.add_free_atom(m, "H", (3.0, 3.0, 0.0), 3.0, 3.08)
        v = View2D(m)
        self.addCleanup(v.deleteLater)
        v.resize(900, 700)
        v.element, v.tool = "C", "draw"
        v._src = m.atoms.index(libre)
        v._press_xy = v._s(libre.u, libre.v)
        v._pre = pre_state(m)
        v._new_start = False
        # L'atome de départ a disparu entre l'appui et le relâchement : c'est exactement l'état
        # que le réajustement des hydrogènes pouvait produire.
        m.remove_atoms([m.atoms.index(libre)])
        v._finish_bond(*v._s(m.atoms[0].u, m.atoms[0].v))     # ne doit rien lever

        # Et le cas voisin : l'indice retenu désigne encore un atome, mais plus le bon.
        v._src = len(m.atoms) + 5
        v._pre = pre_state(m)
        v._finish_bond(*v._s(m.atoms[0].u, m.atoms[0].v))

    def test_le_repere_de_valence_se_coupe(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui import reperes
        avant = reperes.montrer_valence()
        self.addCleanup(reperes.poser_valence, avant)
        reperes.poser_valence(False)
        self.assertFalse(reperes.montrer_valence())
        reperes.poser_valence(True)
        self.assertTrue(reperes.montrer_valence())

    def test_l_infobulle_de_valence_est_traduite(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from lilian import i18n, traduction
        from lilian.chem import edit, valence_check as V
        from lilian.chem.molecule import Molecule
        avant = i18n.lang()
        self.addCleanup(lambda: (i18n.set_lang(avant),
                                 QSettings("Lilian", "Lilian").setValue("lang", avant)))
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(app)
        m = Molecule()
        n = edit.add_free_atom(m, "N", (0, 0, 0), 0.0, 0.0)
        for _ in range(5):
            edit.attach_atom(m, m.atoms.index(n), "C", None, None, 1)
        txt = V.summary(V.check(m))
        self.assertIn("Unusual valence", txt)
        # Détection PAR MOTS et non par sous-chaîne : « porte » se trouve dans « exported ».
        from aide_francais import francais_dans, vocabulaire_francais
        restes = francais_dans(txt.replace("<br>", " "), vocabulaire_francais())
        self.assertEqual(restes, set(), "l'infobulle doit être entièrement en anglais")


class LaCarteEspEstCadreeEtImmediate(unittest.TestCase):
    """Énorme, décalée, trouée, et visible seulement après réouverture : deux défauts distincts."""

    def test_le_descripteur_exporte_des_angstroms(self):
        """On lit le dictionnaire QUE `carte_esp` REND, puisque c'est lui qui partait en bohr.

        Le calcul se mène en bohr — unité des densités et des potentiels — mais la vue 3D place
        les atomes en ångströms, et la grille ESP de PySCF les lui donne déjà ainsi. Exportée en
        bohr, la surface sortait 1,89 fois trop grande et décalée d'autant.
        """
        from lilian.qm import qtaim, xtb_esp as E
        atomes = np.array([[0.0, 0.0, 0.0], [1.4, 0.0, 0.0]])
        marge = 3.0

        class _Md:
            els = ["C", "C"]
            atoms = atomes
            orbs = []

        # Le contenu physique n'est pas l'objet du test : on neutralise ce qui coûte, et l'on
        # regarde UNIQUEMENT les unités que la fonction déclare en sortie.
        anciens = (E.verifier_valence, E.est_valence, E.charges_de_coeur,
                   E.potentiel_nucleaire, E.potentiel_electronique, qtaim.density)
        E.verifier_valence = lambda md: (True, "")
        E.est_valence = lambda md: True
        E.charges_de_coeur = lambda els, val: np.ones(len(els))
        E.potentiel_nucleaire = lambda o, h, d, x, z: np.zeros(d)
        E.potentiel_electronique = lambda rho, h: np.zeros(rho.shape)
        qtaim.density = lambda md, pts: np.zeros(len(pts))

        def remettre():
            (E.verifier_valence, E.est_valence, E.charges_de_coeur,
             E.potentiel_nucleaire, E.potentiel_electronique, qtaim.density) = anciens
        self.addCleanup(remettre)

        carte = E.carte_esp(_Md(), n_pot=16, marge=marge)
        debut = float(carte["origin"][0])
        fin = debut + (carte["dims"][0] - 1) * float(carte["step"])
        self.assertAlmostEqual(debut, atomes[:, 0].min() - marge, places=2,
                               msg="l'origine exportée doit être en ångströms")
        self.assertGreaterEqual(fin, atomes[:, 0].max() + marge - 0.05)
        self.assertLess(float(carte["step"]), 0.6, "le pas exporté doit être en ångströms")
        self.assertAlmostEqual(float(carte["pot_origin"][0]), debut, places=2)

    def test_la_surface_est_centree_sur_la_molecule(self):
        from lilian.qm import xtb_esp as E
        from lilian.qm.surfaces import esp_meshes
        atomes = np.array([[0.0, 0.0, 0.0], [1.4, 0.0, 0.0]])
        o, h, d = E.grille_cube(atomes, 40, 3.0)
        oA, hA = o * E.BOHR, h * E.BOHR
        ax = [oA[k] + np.arange(d[k]) * hA for k in range(3)]
        X, Y, Z = np.meshgrid(*ax, indexing="ij")
        rho = sum(np.exp(-((X - a[0]) ** 2 + (Y - a[1]) ** 2 + (Z - a[2]) ** 2) / 0.9)
                  for a in atomes)
        maillages, _lo, _hi = esp_meshes(rho, np.zeros(d), oA.tolist(), float(hA), iso=0.05)
        self.assertTrue(maillages)
        pts = np.concatenate([np.asarray(m["tris"], float).reshape(-1, 3) for m in maillages])
        # Exportée en bohr, la surface était 1,89 fois trop grande et décalée d'autant : la
        # molécule se retrouvait dans un coin, et sortait même de la boîte — d'où le trou.
        self.assertLess(abs(pts[:, 0].mean() - atomes[:, 0].mean()), 0.15)
        self.assertLess(pts[:, 0].max() - pts[:, 0].min(), 8.0)

    def test_les_grilles_sont_relues_sans_attendre_une_reouverture(self):
        import tempfile
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        d = pathlib.Path(tempfile.mkdtemp())
        np.save(d / "esp_rho.npy", np.ones((6, 6, 6)))
        np.save(d / "esp_pot.npy", np.zeros((6, 6, 6)))
        w.calc.result = {"kind": "esp", "folder": str(d),
                         "esp": {"rho_file": "esp_rho.npy", "pot_file": "esp_pot.npy",
                                 "origin": [0, 0, 0], "step": 0.3}}
        meta, rho, pot = w.calc._esp_data()
        self.assertIsNotNone(meta, "la carte doit s'afficher dès la fin du calcul")
        self.assertEqual(rho.shape, (6, 6, 6))

    def test_l_esp_n_est_plus_annoncee_indisponible_en_xtb(self):
        from lilian.qm import catalog as C
        lignes = C.available_after({"esp"}, "xtb")
        esp = [(ok, why) for label, ok, why in lignes if "ESP" in str(label)]
        self.assertTrue(esp, "la ligne ESP doit exister")
        self.assertTrue(esp[0][0], "l'ESP est calculable en GFN2 : ne plus la dire indisponible")


class LeMatMethSEcritDepuisUnCode(unittest.TestCase):
    """Un code porte tout ce qui définit un calcul : de quoi rédiger le paragraphe."""

    def test_le_moteur_annonce_est_celui_du_code(self):
        from lilian.repro import materiel as M
        texte, _ = M.depuis_code("LIL1,XTB,--gfn 2,OPT,CHG:0,MULT:1,XYZ:abcd1234")
        # Le nom du moteur était comparé en tenant compte de la casse : tout code relu partait
        # dans la branche PySCF, et le paragraphe annonçait PySCF pour un calcul semi-empirique.
        self.assertIn("xtb", texte)
        self.assertIn("GFN2-xTB", texte)
        self.assertNotIn("performed with PySCF", texte)

    def test_le_solvant_du_code_n_est_pas_declare_en_phase_gazeuse(self):
        from lilian.repro import materiel as M
        texte, _ = M.depuis_code("LIL1,XTB,--gfn 2,OPT,ALPB:water,CHG:0,MULT:1,XYZ:abcd1234")
        # Écrit en une seule chaîne, le solvant n'était jamais découpé : un calcul solvaté était
        # déclaré « in the gas phase », ce qui est une méthode FAUSSE dans un article.
        self.assertIn("water", texte)
        self.assertIn("ALPB", texte)
        self.assertNotIn("gas phase", texte)

    def test_un_calcul_sans_solvant_reste_en_phase_gazeuse(self):
        from lilian.repro import materiel as M
        texte, _ = M.depuis_code("LIL1,XTB,--gfn 2,SP,CHG:0,MULT:1,XYZ:abcd1234")
        self.assertIn("gas phase", texte)

    def test_ce_qu_un_code_ne_porte_pas_est_signale_et_non_invente(self):
        from lilian.repro import materiel as M
        texte = M.texte_complet("LIL1,XTB,--gfn 2,OPTFREQ,CHG:0,MULT:1,XYZ:abcd1234")
        self.assertIn("TO BE COMPLETED BY HAND", texte)
        self.assertIn("REFERENCES", texte)

    def test_un_code_illisible_est_refuse(self):
        from lilian.repro import materiel as M
        with self.assertRaises(ValueError):
            M.depuis_code("ceci n'est pas un code")


class LInterfaceNeMelangePlusLesLangues(unittest.TestCase):
    """Le détecteur apprend le vocabulaire français des tables : rien à tenir à jour."""

    def test_aucune_fenetre_n_affiche_de_francais_en_anglais(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from lilian import i18n, traduction
        from aide_francais import textes_suspects, vocabulaire_francais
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
        self.assertGreater(len(vocab), 200, "le vocabulaire doit être appris des tables")
        restes = {t: m for _c, _p, t, m in textes_suspects(w, vocab)}
        self.assertEqual(restes, {}, "textes restés en français : %s" % list(restes)[:6])

    def test_la_fenetre_neb_est_en_anglais(self):
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from lilian import i18n, traduction
        from aide_francais import textes_suspects, vocabulaire_francais
        avant = i18n.lang()
        self.addCleanup(lambda: (i18n.set_lang(avant),
                                 QSettings("Lilian", "Lilian").setValue("lang", avant)))
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(app)
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        f = w.open_neb()
        restes = {t for _c, _p, t, _m in textes_suspects(f, vocabulaire_francais())}
        self.assertEqual(restes, set(), "textes restés en français : %s" % list(restes)[:6])


class LeNebVitDansSaPropreFenetre(unittest.TestCase):
    """Deux structures à comparer en 3D : un tiers d'écran ne suffit pas."""

    def test_le_neb_s_ouvre_depuis_le_menu_dft_et_non_dans_un_onglet(self):
        from PySide6.QtWidgets import QApplication, QMenu
        QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        onglets = [w.calc.tabs.tabText(i) for i in range(w.calc.tabs.count())]
        self.assertNotIn("NEB", onglets, "le NEB ne doit plus être un onglet du panneau")
        dft = [m for m in w.menuBar().findChildren(QMenu) if m.title() == "DFT"]
        self.assertTrue(dft)
        libelles = " ".join(a.text() for a in dft[0].actions())
        self.assertIn("NEB", libelles, "le NEB doit figurer dans la liste du menu DFT")

    def test_les_deux_vues_prennent_l_essentiel_de_la_fenetre(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        f = w.open_neb()
        f.resize(1300, 860)
        f.show()
        app.processEvents()
        for vue in (f.panneau.depart.vue, f.panneau.arrivee.vue):
            self.assertGreater(vue.height(), 380, "les vues 3D doivent être grandes")
            self.assertGreater(vue.width(), 380)
        # LA BARRE EST REVENUE, à la demande de l'utilisateur : sans elle, on ne pouvait rien
        # corriger de ce que les deux vues montrent. C'est la sphère armillaire qui est partie.
        self.assertTrue(f.panneau.depart.vue.bar.isVisibleTo(f),
                        "sans outils on ne peut rien éditer dans les deux vues")
        self.assertFalse(f.panneau.depart.vue.gizmo.visible())


class LaConfigurationDuScanRevient(unittest.TestCase):
    """Demander les deux atomes après un scan menait à un onglet où il n'y avait plus rien."""

    def test_demander_les_atomes_redeploie_les_reglages(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        self.addCleanup(w.close)
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.calc._show_scan_config(False)          # état d'après un scan : tout est replié
        # `isHidden` et non `isVisibleTo` : la fenêtre n'est pas montrée dans un test, et c'est
        # bien l'appel explicite à `setVisible` qu'on veut constater.
        self.assertTrue(w.calc.b_scan.isHidden())
        self.assertFalse(w.calc.b_scan_again.isHidden())
        w.calc.begin_scan_pick()
        self.assertFalse(w.calc.b_scan.isHidden(), "le bouton de lancement doit revenir")
        self.assertFalse(w.calc.scan_cfg_widgets[0].isHidden(),
                         "les réglages doivent reparaître")
        self.assertEqual(w.calc.tabs.tabText(w.calc.tabs.currentIndex()), "Scan")

    def test_la_rangee_genre_de_calcul_a_ete_retiree(self):
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        self.assertNotIn("_choisir_mode", src)
        self.assertNotIn("Genre de calcul", src)


if __name__ == "__main__":
    unittest.main()
