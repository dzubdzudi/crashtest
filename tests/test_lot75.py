"""Lot 75 — axe du temps déduit de la trajectoire, verdict sur un ΔE nul, géométries impossibles,
vue 3D forcée pour le scan, message ESP retiré.

Chaque test porte sur un défaut RAPPORTÉ, et vérifie la cause, pas l'apparence : un axe du temps
qui suit ce qui a tourné et non ce qui a été demandé, un zéro accompagné de la distance qui dit
s'il est juste, une géométrie dégénérée écartée avant d'atteindre xtb, et la vue dans laquelle il
faut cliquer effectivement à l'écran.
"""
import os
import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from aide_md import charger


class AxeDuTemps(unittest.TestCase):
    """L'axe suit la trajectoire écrite, pas l'intervalle demandé."""

    def setUp(self):
        self.journal = []
        self.ns = charger(["pas_mesure", "analyser", "analyse_trajectory", "pas_entre_images"],
                          journal=self.journal)

    def test_pas_deduit_de_la_duree_et_du_nombre_d_images(self):
        """100 images pour 1 ns font 10 ps par image, quels que soient les réglages."""
        import mdtraj as mdt
        import tempfile
        rep = tempfile.mkdtemp()
        base = _topologie_minimale(rep)
        n = 100
        xyz = np.repeat(base.xyz, n, axis=0)
        mdt.Trajectory(xyz, base.top).save_dcd(os.path.join(rep, "p.dcd"))
        g = self.ns["pas_mesure"].__globals__
        g["S"] = {"production_ns": 1.0, "timestep_fs": 4.0, "report_interval": 250}
        ancien = os.getcwd()
        try:
            os.chdir(rep)
            self.assertAlmostEqual(self.ns["pas_mesure"]("p"), 10.0, places=6)
        finally:
            os.chdir(ancien)

    def test_les_reglages_mentent_et_la_trajectoire_corrige(self):
        """Le quotient réel doit différer du produit des réglages : c'est tout le défaut."""
        g = self.ns["pas_entre_images"].__globals__
        g["S"] = {"production_ns": 1.0, "timestep_fs": 4.0, "report_interval": 250}
        self.assertAlmostEqual(self.ns["pas_entre_images"](), 1.0, places=6)

    def test_analyser_emploie_le_pas_mesure_et_non_celui_des_reglages(self):
        """LE TEST QUI COMPTE : que le pas mesuré soit bien celui qui part à l'analyse.

        Calculer le bon pas ne sert à rien s'il n'est pas transmis. C'est exactement ce qui avait
        manqué : le quotient était juste, l'analyse continuait d'employer les réglages, et l'axe
        affichait encore un dixième de la durée. On intercepte donc l'appel pour lire le `dt_ps`
        réellement passé.
        """
        import mdtraj as mdt
        import tempfile
        rep = tempfile.mkdtemp()
        base = _topologie_minimale(rep)
        n = 100
        mdt.Trajectory(np.repeat(base.xyz, n, axis=0), base.top).save_dcd(
            os.path.join(rep, "p.dcd"))
        g = self.ns["analyser"].__globals__
        g["S"] = {"production_ns": 1.0, "timestep_fs": 4.0, "report_interval": 250,
                  "contact_nm": 0.4, "hbond_occ": 0.1, "skip_ns": 0.0, "view_frames": 100}
        recu = {}

        def espion(tag, topology, **kw):
            recu.update(kw)
            return {}

        ancien_appel = g["analyse_trajectory"]
        ancien_rep = os.getcwd()
        try:
            os.chdir(rep)
            g["analyse_trajectory"] = espion
            self.ns["analyser"]("p", base.top)
        finally:
            os.chdir(ancien_rep)
            g["analyse_trajectory"] = ancien_appel
        self.assertAlmostEqual(recu.get("dt_ps"), 10.0, places=6,
                               msg="l'analyse a reçu le pas des réglages, pas celui mesuré")

    def test_le_desaccord_est_signale(self):
        """Un écart entre réglages et trajectoire est un défaut à voir, pas à taire."""
        import mdtraj as mdt
        import tempfile
        rep = tempfile.mkdtemp()
        base = _topologie_minimale(rep)
        mdt.Trajectory(np.repeat(base.xyz, 100, axis=0), base.top).save_dcd(
            os.path.join(rep, "p.dcd"))
        g = self.ns["analyser"].__globals__
        g["S"] = {"production_ns": 1.0, "timestep_fs": 4.0, "report_interval": 250,
                  "contact_nm": 0.4, "hbond_occ": 0.1, "skip_ns": 0.0, "view_frames": 100}
        ancien_appel = g["analyse_trajectory"]
        ancien_rep = os.getcwd()
        try:
            os.chdir(rep)
            g["analyse_trajectory"] = lambda tag, topology, **kw: {}
            self.ns["analyser"]("p", base.top)
        finally:
            os.chdir(ancien_rep)
            g["analyse_trajectory"] = ancien_appel
        self.assertTrue([l for l in self.journal if "Axe du temps" in str(l)],
                        "le désaccord réglages/trajectoire n'a pas été signalé")

    def test_pas_mesure_retombe_sur_le_defaut_sans_duree(self):
        """Sans production_ns, pas de quotient : on garde la valeur des réglages."""
        g = self.ns["pas_mesure"].__globals__
        g["S"] = {}
        self.assertEqual(self.ns["pas_mesure"]("absent", 7.0), 7.0)

    def test_pas_mesure_retombe_sur_le_defaut_sans_fichier(self):
        g = self.ns["pas_mesure"].__globals__
        g["S"] = {"production_ns": 1.0}
        self.assertEqual(self.ns["pas_mesure"]("inexistant", 3.0), 3.0)


class VerdictSurUnDeltaENul(unittest.TestCase):
    """Un ΔE nul est expliqué par la distance, ou signalé comme faux."""

    def setUp(self):
        self.journal = []
        self.ns = charger(["resume_mmgbsa", "_juger_mmgbsa", "_entropie_interaction",
                           "_distance_minimale"], journal=self.journal)

    def _resume(self, dE, dist):
        e_c = np.full(20, -1000.0 + dE)
        e_p = np.full(20, -900.0)
        e_l = np.full(20, -100.0)
        r = self.ns["resume_mmgbsa"](e_c, e_p, e_l)
        r["contact_min_nm"] = dist
        self.ns["_juger_mmgbsa"](r)
        return r

    def test_ligand_parti_zero_est_juste(self):
        r = self._resume(0.0, 2.5)
        self.assertIn("quitté la poche", r["alerte"])
        self.assertIn("correct", r["alerte"])

    def test_ligand_au_contact_zero_est_faux(self):
        r = self._resume(0.0, 0.32)
        self.assertIn("faux", r["alerte"])
        self.assertNotIn("correct", r["alerte"])

    def test_distance_inconnue_resultat_inexploitable(self):
        r = self._resume(0.0, None)
        self.assertIn("inexploitable", r["alerte"])

    def test_un_vrai_resultat_ne_declenche_aucune_alerte(self):
        r = self._resume(-120.0, 0.30)
        self.assertIsNone(r.get("alerte"))

    def test_le_verdict_est_journalise(self):
        self._resume(0.0, 2.5)
        self.assertTrue([l for l in self.journal if "quitté la poche" in str(l)])

    def test_distance_minimale_sans_ligand(self):
        """Pas d'atomes de ligand : aucune distance, et surtout pas une exception."""
        import tempfile
        rep = tempfile.mkdtemp()
        base = _topologie_minimale(rep)
        self.assertIsNone(self.ns["_distance_minimale"](base, base.n_atoms))
        self.assertIsNone(self.ns["_distance_minimale"](base, 0))

    def test_distance_minimale_mesure_vraiment(self):
        """Deux groupes séparés d'une distance connue."""
        import mdtraj as mdt
        import tempfile
        rep = tempfile.mkdtemp()
        base = _topologie_minimale(rep)
        n_prot = 3
        xyz = base.xyz.copy()
        xyz[0, n_prot:, 0] += 1.0                    # 1 nm plus loin selon x
        t = mdt.Trajectory(xyz, base.top)
        d = self.ns["_distance_minimale"](t, n_prot)
        self.assertIsNotNone(d)
        self.assertGreater(d, 0.5)


class GeometriesImpossibles(unittest.TestCase):
    """Une géométrie dégénérée est écartée avant xtb, et l'optimiseur est repoussé."""

    def setUp(self):
        import pathlib
        src = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "qm" / "cheminrun.py").read_text(encoding="utf-8")
        d = t.index("r'''", t.index("WORKER = ")) + 4
        prog = t[d:t.index("'''", d)]
        self.ns = {"__name__": "w", "np": np}
        bloc = prog[:prog.index("JOB = json.loads")]
        exec(compile(bloc, "worker", "exec"), self.ns)

    def test_seuil_detecte_deux_atomes_superposes(self):
        xyz = np.array([[0.0, 0.0, 0.0], [0.2, 0.0, 0.0], [3.0, 0.0, 0.0]])
        trop = self.ns["_trop_proches"](xyz)
        self.assertIsNotNone(trop)
        self.assertEqual(trop[:2], (0, 1))

    def test_une_geometrie_normale_passe(self):
        xyz = np.array([[0.0, 0.0, 0.0], [1.54, 0.0, 0.0], [3.0, 0.0, 0.0]])
        self.assertIsNone(self.ns["_trop_proches"](xyz))

    def test_le_seuil_est_sous_la_plus_courte_liaison_reelle(self):
        """H–H dans le dihydrogène fait 0,74 Å : le seuil ne doit pas l'écarter."""
        self.assertLess(self.ns["SEUIL_CONTACT"], 0.74)


class ScanEtVue3D(unittest.TestCase):
    """La vue dans laquelle il faut désigner les atomes est à l'écran."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _fenetre(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.show()
        self.app.processEvents()
        return w

    def test_le_scan_fait_apparaitre_la_vue_3d(self):
        """Depuis le mode 2D seul, la vue 3D doit revenir : sinon on ne peut rien désigner."""
        w = self._fenetre()
        try:
            w.set_view_mode(2)
            self.app.processEvents()
            self.assertFalse(w.view3d.isVisible())
            w.relaxed_scan()
            self.app.processEvents()
            self.assertTrue(w.view3d.isVisible())
        finally:
            w.close()

    def test_le_scan_ouvre_bien_l_onglet_scan(self):
        w = self._fenetre()
        try:
            w.relaxed_scan()
            self.app.processEvents()
            self.assertEqual(w.calc.tabs.tabText(w.calc.tabs.currentIndex()), "Scan")
            self.assertTrue(w.calc._scan_picking)
        finally:
            w.close()

    def test_le_scan_depuis_le_mode_2d_3d_ne_change_pas_le_mode(self):
        """La vue 3D déjà visible : on n'y touche pas."""
        w = self._fenetre()
        try:
            w.set_view_mode(0)
            self.app.processEvents()
            w.relaxed_scan()
            self.app.processEvents()
            self.assertTrue(w.view3d.isVisible())
        finally:
            w.close()

    def test_la_consigne_du_scan_est_visible_sur_une_session_neuve(self):
        """LE DÉFAUT SIGNALÉ TROIS FOIS : la configuration du scan vit dans la zone résultats.

        Cette zone est masquée tant qu'aucun calcul n'a abouti. Sélectionner l'onglet « Scan »
        à l'intérieur d'un widget masqué ne montre rien : le panneau s'ouvre sur la configuration
        de calcul, la consigne « désigne deux atomes » n'apparaît nulle part, et aucun scan ne
        peut être préparé. Vérifier l'onglet courant ne suffit donc pas — il faut vérifier que la
        consigne est RÉELLEMENT À L'ÉCRAN.
        """
        w = self._fenetre()
        try:
            self.assertFalse(w.calc.tabs.isVisible(),
                             "préalable du test : la zone résultats doit partir masquée")
            w.relaxed_scan()
            for _ in range(8):
                self.app.processEvents()
            self.assertTrue(w.calc.tabs.isVisible())
            self.assertTrue(w.calc.scan_info.isVisible(),
                            "la consigne du scan n'est pas affichée : rien ne peut être désigné")
        finally:
            w.close()

    def test_les_reglages_du_scan_sont_a_l_ecran(self):
        w = self._fenetre()
        try:
            w.relaxed_scan()
            for _ in range(8):
                self.app.processEvents()
            vus = [x for x in w.calc.scan_cfg_widgets if x.isVisible()]
            self.assertGreaterEqual(len(vus), 3,
                                    "les réglages du scan ne sont pas visibles")
        finally:
            w.close()

    def test_plus_de_message_pyscf_dans_l_onglet_esp(self):
        """L'avertissement contredisait une carte ESP que GFN2 produit bel et bien."""
        import pathlib
        src = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        d = t.index("# ---------------------------------------------------------------- carte ESP")
        bloc = t[d:d + 1400]
        self.assertNotIn("ne calculent pas de potentiel", bloc)
        self.assertIn("Potentiel électrostatique", bloc)


class RapportAfficheLeVerdict(unittest.TestCase):
    """Le rapport montre le verdict avant le détail des énergies."""

    def test_l_alerte_remplace_le_sous_titre(self):
        from lilian.md import rapport_html
        res = {"mmgbsa": {"dG_kcal": 0.0, "dG_kj": 0.0, "dG_sd": 0.0, "frames": 50,
                          "e_complex": -1000.0, "e_receptor": -900.0, "e_ligand": -100.0,
                          "alerte": "Zero is correct: the ligand has left the pocket (2.50 nm)."},
               "time_ps": [float(i) for i in range(50)]}
        import tempfile
        chemin = os.path.join(tempfile.mkdtemp(), "rapport.html")
        rapport_html.ecrire(chemin, res, {}, sous_titre="essai")
        texte = pathlib.Path(chemin).read_text(encoding="utf-8")
        self.assertIn("2.50 nm", texte)
        # le verdict passe devant : le détail des trois énergies ne doit pas le masquer
        self.assertNotIn("complex -1000.0", texte)

    def test_la_distance_apparait_quand_tout_va_bien(self):
        from lilian.md import rapport_html
        res = {"mmgbsa": {"dG_kcal": -28.7, "dG_kj": -120.0, "dG_sd": 8.0, "frames": 50,
                          "contact_min_nm": 0.31},
               "time_ps": [float(i) for i in range(50)]}
        import tempfile
        chemin = os.path.join(tempfile.mkdtemp(), "rapport.html")
        rapport_html.ecrire(chemin, res, {}, sous_titre="essai")
        self.assertIn("0.31", pathlib.Path(chemin).read_text(encoding="utf-8"))


def _topologie_minimale(rep):
    """Un petit peptide écrit sur disque, et sa trajectoire d'une image."""
    import mdtraj as mdt
    p = os.path.join(rep, "system.pdb")
    with open(p, "w", encoding="utf-8") as f:
        f.write("\n".join([
            "ATOM      1  N   ALA A   1      -1.000   0.000   0.000  1.00  0.00           N",
            "ATOM      2  CA  ALA A   1       0.458   0.000   0.000  1.00  0.00           C",
            "ATOM      3  C   ALA A   1       1.000   1.420   0.000  1.00  0.00           C",
            "HETATM    4  C1  UNK B   1       5.000   0.000   0.000  1.00  0.00           C",
            "HETATM    5  C2  UNK B   1       5.500   1.000   0.000  1.00  0.00           C",
            "END"]) + "\n")
    return mdt.load(p)


if __name__ == "__main__":
    unittest.main()
