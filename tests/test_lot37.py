"""Non-régressions du lot : poses réordonnées, avancement, voile de chargement, console de la MD.

Chaque test porte le nom du défaut constaté chez l'utilisateur, pas celui de la fonction corrigée.
"""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class PosesReordonnees(unittest.TestCase):
    """« 31 atomes au lieu de 31 donc pose 1 ignorée », pour toutes les poses, docking perdu."""

    def test_la_formule_remplace_le_compte(self):
        from lilian.ui.qtaimmm_window import _formula
        self.assertEqual(_formula(["C", "C", "H", "H", "H", "N", "O"]), "C2H3NO")
        self.assertEqual(_formula(["H"]), "H")
        self.assertEqual(_formula([]), "")
        # Deux ordres différents de la MÊME molécule donnent la même formule : c'est tout l'enjeu.
        a = ["C", "H", "C", "H", "N"]
        self.assertEqual(_formula(a), _formula(sorted(a)))

    def test_lordre_du_fichier_ne_fait_plus_jeter_la_pose(self):
        """Open Babel et Meeko replacent couramment les hydrogènes en fin de liste. Exiger le même
        ORDRE revenait à exiger que le moteur n'écrive pas son fichier comme il l'écrit."""
        import inspect

        from lilian.ui.qtaimmm_window import QtaimMmWindow
        src = inspect.getsource(QtaimMmWindow._dock_one)
        self.assertIn("sorted(els) != sorted(want)", src,
                      "la comparaison doit porter sur la composition, pas sur l'ordre")
        self.assertIn('"els": list(els)', src,
                      "l'ordre propre à la pose doit voyager avec elle")

    def test_les_elements_de_la_pose_priment(self):
        """Associer les coordonnées d'une pose aux éléments du ligand de DÉPART donnerait un agrégat
        chimiquement faux dès que l'ordre diffère — sans que rien ne le signale."""
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._one_molecule)
        self.assertIn('p.get("els") or els', src)


class AvancementDuDocking(unittest.TestCase):
    """« le % d'avancement bouge pas » : il ne progressait qu'entre deux molécules."""

    def test_il_progresse_pendant_la_molecule(self):
        from lilian.dock import qtaimmm_run as R
        vus = []

        class Faux(R.Campaign):
            def __init__(self):
                self.progress = lambda frac, text, eta: vus.append(round(frac, 3))
                self.t0 = 0.0

        c = Faux()
        for k in range(4):                       # quatre conformères d'une seule molécule
            c._tick(k / 4.0 * 4, 4, "conformère %d" % k)
        self.assertEqual(vus, [0.0, 0.25, 0.5, 0.75],
                         "avec une seule molécule, la barre restait à zéro du début à la fin")

    def test_le_rappel_accepte_une_fraction(self):
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign.run)
        self.assertIn("sub * n", src, "l'avancement doit tenir compte du conformère en cours")


class VoileDeChargement(unittest.TestCase):
    """« met un petit fond blanc ou autre pour qu'on voit bien ce qui est écrit »."""

    def test_le_fond_est_peint_a_la_main(self):
        """Une feuille de style ne peint PAS le fond d'une classe dérivée de QWidget : le voile
        restait transparent et le texte se lisait par-dessus le ruban de la protéine."""
        from lilian.ui.qtaimmm_window import RunOverlay
        self.assertTrue(hasattr(RunOverlay, "paintEvent"))

    def test_il_couvre_vraiment_ce_quil_y_a_derriere(self):
        from lilian.ui.qtaimmm_window import RunOverlay
        _app()
        ov = RunOverlay()
        ov.resize(300, 200)
        c = ov.grab().toImage().pixelColor(150, 100)
        self.assertLess(c.lightness(), 80,
                        "le fond clair transparaît encore : le texte reste illisible")


class ExhaustiviteExpliquee(unittest.TestCase):
    """« dans l'explication exhaustiveness: dit juste que c'est profondeur de recherche »."""

    def test_elle_dit_ce_que_c_est(self):
        import inspect

        from lilian.ui.qtaimmm_window import QtaimMmWindow
        src = inspect.getsource(QtaimMmWindow)
        i = src.index("Exhaustivité")
        bloc = src[i:i + 1800].lower()
        for mot in ("indépendantes", "tirée au sort", "8", "32"):
            self.assertIn(mot, bloc, "l'explication doit dire ce qu'est ce nombre, pas seulement son coût")


class ConsoleDeLaDynamique(unittest.TestCase):
    """« il faut laisser un poil plus de place en bas pour voir les retour de la console »."""

    def test_la_console_a_sa_part_et_une_poignee(self):
        from PySide6.QtWidgets import QSplitter
        from lilian.ui.md_window import MdWindow
        _app()
        w = MdWindow(None, lambda *a, **k: None)
        self.assertTrue(w.findChildren(QSplitter),
                        "sans poignée, le partage entre réglages et journal reste figé")
        self.assertGreaterEqual(w.console.minimumHeight(), 150)

    def test_un_code_de_plantage_windows_est_traduit(self):
        """« la préparation a échouée code 3221225477 voir journal » — et le journal est muet, car
        le processus a été tué avant d'écrire quoi que ce soit."""
        from lilian.md.run import exit_reason
        for code in (3221225477, -1073741819):            # 0xC0000005, en non signé et en signé
            txt = exit_reason(code)
            self.assertIn("violation d'accès", txt)
            self.assertIn("CPU", txt + " ", "il faut dire quoi essayer, pas seulement nommer la panne")
        self.assertEqual(exit_reason(0), "")
        self.assertEqual(exit_reason(None), "")


class LigandDuCristal(unittest.TestCase):
    """« même avec afficher ligand co-cristallisé décoché on voit les atomes »."""

    def test_la_cle_retire_le_residu_du_semis(self):
        from lilian.ui.cartoon import CartoonView, het_key
        _app()
        v = CartoonView()
        v.het = [("C", np.zeros(3), het_key("BEN", "A", "300")),
                 ("O", np.ones(3), het_key("NAG", "A", "401"))]
        v.set_ligand(None, (), (), hide_key=het_key("BEN", "A", "300"))
        montres = [h for h in v.het if h[2] not in v.hidden_het]
        self.assertEqual([h[0] for h in montres], ["O"],
                         "le ligand masqué doit disparaître AUSSI du semis d'hétéroatomes")

    def test_la_cle_secrit_pareil_des_deux_cotes(self):
        from lilian.ui.cartoon import het_key
        self.assertEqual(het_key("ben", " A ", " 300 "), het_key("BEN", "A", 300))


if __name__ == "__main__":
    unittest.main()
