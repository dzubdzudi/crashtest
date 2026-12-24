# -*- coding: utf-8 -*-
"""Lot 64 — réouverture muette, molécule du code de docking, et conduite pas à pas imposée."""
import json
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from lilian.chem.molecule import Molecule  # noqa: E402
from lilian.md import run as mdrun  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"


def _app():
    return QApplication.instance() or QApplication([])


def _molecule():
    return Molecule.from_atoms([("C", 0, 0, 0), ("H", 1, 0, 0), ("H", 0, 1, 0),
                                ("H", 0, 0, 1), ("O", 1.4, 1.4, 0), ("H", 2, 2, 0)])


def _dossier_resultat(**extra):
    d = pathlib.Path(tempfile.mkdtemp())
    res = {"engine": "xtb", "kind": "freq", "task": "optfreq", "E": -25.8745, "H": -25.8245,
           "els": ["C", "H", "H", "H", "O", "H"],
           "coords": [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1.4, 1.4, 0], [2, 2, 0]],
           "vibs": [{"freq": 1050.0, "ir": 12.0}, {"freq": 1600.0, "ir": 30.0},
                    {"freq": 3200.0, "ir": 55.0}],
           "charges": {"Mulliken": [-0.2, 0.1, 0.1, 0.1, -0.3, 0.2]}, "converged": True}
    res.update(extra)
    (d / "result.json").write_text(json.dumps(res), encoding="utf-8")
    return d


class RouvrirMontreLesResultatsEtPasSeulementLesReglages(unittest.TestCase):
    """« en cliquant sur reopen ça n'affiche que le panneau de config, pas le panneau résultat ».

    `restore` laissait échapper ses exceptions : le panneau était montré AVANT, puis l'affichage
    s'interrompait. On obtenait donc la page de réglages, sans résultat et sans message — c'est-à-dire
    l'apparence exacte d'un travail perdu, alors qu'il est intact sur le disque.
    """

    def setUp(self):
        _app()
        from lilian.ui.calc_panel import CalcPanel
        self.mol = _molecule()
        self.p = CalcPanel(lambda: self.mol, lambda: None, lambda *a: None)

    def test_les_vues_sont_remplies(self):
        d = _dossier_resultat()
        why = self.p.restore({"folder": str(d), "kind": "dft",
                              "code": "LIL1,XTB,GFN2,OPTFREQ,CHG:0,MULT:1"})
        self.assertEqual("", why)
        self.assertEqual(3, len(self.p.vibs or []), "les modes IR doivent être là")
        self.assertEqual(["Mulliken"], list(self.p.charges.keys()))

    def test_les_onglets_de_resultat_sont_visibles(self):
        d = _dossier_resultat()
        self.p.restore({"folder": str(d), "kind": "dft", "code": ""})
        visibles = [self.p.tabs.tabText(i) for i in range(self.p.tabs.count())
                    if self.p.tabs.isTabVisible(i)]
        for attendu in ("IR", "Charges / Fukui"):
            self.assertIn(attendu, visibles)

    def test_les_charges_en_liste_sont_acceptees(self):
        """Un fichier ancien peut porter une simple liste : elle faisait tout échouer.

        On vérifie la CONSÉQUENCE OBSERVABLE — le sélecteur de type est rempli et les charges sont
        consultables — et non le simple fait que la réouverture n'a pas renvoyé d'erreur : depuis
        que l'affichage rattrape ses échecs, « pas d'erreur » ne prouve plus que la section a été
        affichée.
        """
        d = _dossier_resultat(charges=[-0.2, 0.1, 0.1, 0.1, -0.3, 0.2])
        why = self.p.restore({"folder": str(d), "kind": "dft", "code": ""})
        self.assertEqual("", why)
        self.assertIsInstance(self.p.charges, dict)
        self.assertEqual(1, self.p.ch_type.count(),
                         "le sélecteur de type de charges doit être rempli")
        valeurs = next(iter(self.p.charges.values()))
        self.assertEqual(6, len(valeurs))

    def test_une_section_fautive_nemporte_pas_tout(self):
        """Ce qui peut s'afficher s'affiche, et ce qui a échoué est écrit noir sur blanc."""
        d = _dossier_resultat(vibs="pas une liste de modes")
        why = self.p.restore({"folder": str(d), "kind": "dft", "code": ""})
        self.assertEqual("", why, "un champ fautif ne doit pas faire échouer la réouverture")
        visibles = [self.p.tabs.tabText(i) for i in range(self.p.tabs.count())
                    if self.p.tabs.isTabVisible(i)]
        self.assertIn("Charges / Fukui", visibles,
                      "les onglets de résultat doivent apparaître malgré la section fautive")

    def test_la_reouverture_ne_laisse_aucune_exception_s_echapper(self):
        """Et si elle échoue, elle le DIT : un panneau muet se lit comme un travail perdu."""
        src = (RACINE / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.find("def _reopen_result(")
        bloc = src[i:src.find("def _rouvrir_qtaimmm(", i)]
        self.assertIn("try:", bloc)
        self.assertIn("panel.restore(record)", bloc)
        self.assertIn("rien n'est perdu", bloc)


class UnCodeDeDockingDessineSaMolecule(unittest.TestCase):
    """« j'ai essayé avec du dock mais ça n'a pas dessiné la molécule ».

    La branche du docking rendait la main avant la ligne qui dessine : on fournissait les
    coordonnées et il fallait ensuite les dessiner soi-même.
    """

    def setUp(self):
        _app()
        from lilian.ui.repro_dialog import ReproDialog

        essais = []

        class FauxDock:
            def apply_code(self, c):
                essais.append(c)

            def start(self):
                essais.append("start")

        class FauxMain(QWidget):
            def __init__(self):
                super().__init__()
                self.mol = Molecule()
                self.dock_panel = FauxDock()
                self.dock_dock = QWidget()
                self.calc_dock = QWidget()

            def set_current(self, m):
                self.mol = m

        self.main = FauxMain()
        self.essais = essais
        self.d = ReproDialog(self.main)

    def test_la_molecule_est_dessinee(self):
        self.d.xyz.setPlainText("C 3.70 -4.34 0.0\nO 4.52 -5.31 -0.82\nH 5.15 -4.76 -1.32")
        self.d.code.setText("LIL1,VINA,3ERT,DOCK,EXH:8,POSES:9,SEED:42,BOX:20.0,XYZ:deadbeef")
        self.d._go(False)
        self.assertEqual(3, len(self.main.mol.atoms), "la molécule du code doit être dessinée")
        self.assertTrue(self.essais, "le code doit aussi être appliqué au panneau de docking")

    def test_le_message_dit_ce_qui_a_ete_fait(self):
        self.d.xyz.setPlainText("C 0 0 0\nO 1.4 0 0")
        self.d.code.setText("LIL1,VINA,3ERT,DOCK,EXH:8,POSES:9,SEED:42,BOX:20.0,XYZ:deadbeef")
        self.d._go(False)
        txt = self.d.out.text()
        self.assertIn("2", txt, "le nombre d'atomes dessinés doit être annoncé")
        self.assertNotIn("choisis la molécule", txt,
                         "on vient de la donner : ne pas la redemander")

    def test_l_empreinte_differente_est_signalee(self):
        self.d.xyz.setPlainText("C 0 0 0\nO 1.4 0 0")
        self.d.code.setText("LIL1,VINA,3ERT,DOCK,EXH:8,POSES:9,SEED:42,BOX:20.0,XYZ:deadbeef")
        self.d._go(False)
        self.assertIn("deadbeef", self.d.out.text())

    def test_sans_coordonnees_on_redemande_la_molecule(self):
        self.d.xyz.setPlainText("")
        self.d.code.setText("LIL1,VINA,3ERT,DOCK,EXH:8,POSES:9,SEED:42,BOX:20.0,XYZ:deadbeef")
        self.d._go(False)
        self.assertIn("deadbeef", self.d.out.text())


class LesDerivesDeMdNeSeMenentQuePasAPas(unittest.TestCase):
    """« pour les dérivés de MD ne faire QUE le mode step by step run »."""

    def setUp(self):
        _app()
        from lilian.ui.md_panel import MdPanel
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.pan = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp, lambda *a: None)

    def _choisir(self, k):
        for i in range(self.pan.task.count()):
            if self.pan.task.itemData(i) == k:
                self.pan.task.setCurrentIndex(i)
                return
        self.fail("tâche %s absente" % k)

    def test_choisir_un_derive_ouvre_la_fenetre(self):
        for k in mdrun.PAS_A_PAS_SEULEMENT:
            with self.subTest(task=k):
                self._choisir(k)
                self.assertIsNotNone(getattr(self.pan, "_staged", None),
                                     "choisir %s doit ouvrir la conduite pas à pas" % k)
                self.assertEqual(k, self.pan._staged.task)

    def test_le_mode_d_un_coup_n_est_plus_propose(self):
        for k in mdrun.PAS_A_PAS_SEULEMENT:
            with self.subTest(task=k):
                self._choisir(k)
                self.assertTrue(self.pan.b_run.isHidden(),
                                "offrir les deux modes obligerait à régler le tirage deux fois")

    def test_la_dynamique_classique_garde_les_deux_modes(self):
        self._choisir("md")
        self.assertFalse(self.pan.b_run.isHidden())

    def test_choisir_md_jette_la_fenetre_du_derive(self):
        """Le défaut signalé : une fenêtre périmée qui attend qu'un chemin l'oublie."""
        self._choisir("us")
        self.assertEqual("us", self.pan._staged.task)
        self._choisir("md")
        self.assertIsNone(getattr(self.pan, "_staged", None),
                          "la fenêtre de l'umbrella ne doit pas survivre au changement de tâche")

    def test_la_fenetre_suit_toujours_la_tache(self):
        for k in ("us", "smd", "pmf", "us"):
            with self.subTest(task=k):
                self._choisir(k)
                self.assertEqual(k, self.pan._staged.task)


class LeMenuPoseLaTacheAvantDOuvrir(unittest.TestCase):
    """« j'ai ouvert US […] puis j'ai ouvert "classical MD" mais ça ouvre la fenetre US ».

    `_open_md("md")` ouvrait la conduite par étapes SANS remettre la tâche : la liste gardait celle
    d'avant, et `open_staged` ouvrait donc la fenêtre de la tâche précédente. Le menu disait une
    chose, la fenêtre en montrait une autre.
    """

    def test_le_menu_choisit_la_tache_puis_ouvre(self):
        src = (RACINE / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.find("def _open_md(")
        bloc = src[i:src.find("def open_screening(", i)]
        pose = bloc.find("setCurrentIndex(i)")
        ouvre = bloc.find("open_staged()")
        self.assertGreater(pose, 0, "le menu doit poser la tâche")
        self.assertGreater(ouvre, 0, "le menu doit ouvrir la conduite pas à pas")
        self.assertLess(pose, ouvre, "la tâche doit être posée AVANT l'ouverture")

    def test_toutes_les_taches_passent_par_la_conduite_pas_a_pas(self):
        src = (RACINE / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.find("def _open_md(")
        bloc = src[i:src.find("def open_screening(", i)]
        self.assertNotIn('if task == "md":', bloc,
                         "la dynamique classique n'est plus un cas à part")

    def test_l_accord_fenetre_tache_est_a_un_seul_endroit(self):
        """Possédé à un seul endroit, il ne peut pas être oublié par un troisième chemin."""
        src = (RACINE / "ui" / "md_panel.py").read_text(encoding="utf-8")
        self.assertIn("def _accorder_fenetre(", src)
        self.assertEqual(3, src.count("_accorder_fenetre("),
                         "la définition, et ses deux appels : changement de tâche et ouverture")


if __name__ == "__main__":
    unittest.main()
