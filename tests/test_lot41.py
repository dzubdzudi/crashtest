"""Non-régressions du lot : alpha du mélange, figures hors processus, lxml, taille de rendu."""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class MelangeAlpha(unittest.TestCase):
    """Les plaques claires et les atomes qui transparaissaient à travers les surfaces."""

    def test_le_canal_alpha_a_sa_propre_formule(self):
        """Avec la même formule sur les quatre canaux, l'alpha reçoit α·α au lieu de α. L'image est
        ensuite POSÉE sur la molécule déjà peinte, et Qt se fie à cet alpha."""
        import inspect

        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes.render)
        self.assertIn("glBlendFuncSeparate", src)
        i = src.index("glBlendFuncSeparate")
        self.assertIn("0x0302, 0x0303, 1, 0x0303", src[i:i + 80],
                      "couleurs en SRC_ALPHA/1−SRC_ALPHA, alpha en ONE/1−SRC_ALPHA")

    def test_l_erreur_corrigee_est_bien_celle_qu_on_voyait(self):
        """Quantifie ce que l'ancien mélange laissait passer d'un atome clair situé derrière."""
        a = 235 / 255.0
        couches = [np.array([55, 100, 184]) / 255.0, np.array([70, 120, 205]) / 255.0]

        def composite(separe, fond):
            col, al = np.zeros(3), 0.0
            for c in couches:
                col = c * a + col * (1 - a)
                al = (a + al * (1 - a)) if separe else (a * a + al * (1 - a))
            return col + fond * (1 - al)

        blanc, noir = np.ones(3), np.zeros(3)
        avant = np.abs(composite(False, blanc) - composite(False, noir)).max() * 255
        apres = np.abs(composite(True, blanc) - composite(True, noir)).max() * 255
        self.assertGreater(avant, 15, "l'ancien mélange laissait passer le fond")
        self.assertLess(apres, 4, "le nouveau ne doit presque plus rien laisser passer")

    def test_les_occulteurs_ne_peuvent_plus_ecrire_de_couleur(self):
        """Dans un disque centré sur chaque atome, le canal dominant du lobe manquait."""
        import inspect

        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes._draw_occluders)
        i = src.index("glColorMask(False")
        j = src.index("glDrawArrays", i)
        self.assertIn("glBlendFunc(0, 1)", src[i:j],
                      "ZERO × source + UN × destination : le tampon ne peut pas bouger")


class RenduPendantLaRotation(unittest.TestCase):
    """La relecture de l'image coûte au nombre de pixels, pas au nombre de triangles."""

    def test_on_rend_plus_petit_en_rotation(self):
        import inspect

        from lilian.ui.view3d import View3D
        src = inspect.getsource(View3D._gpu_image)
        self.assertIn("0.75 if self._interacting", src)
        self.assertIn("occ[:, 3] *= ech", src, "le rayon des occulteurs est en pixels")

    def test_le_diagnostic_detaille_les_etapes(self):
        from lilian.ui import gl_lobes
        self.assertIsInstance(gl_lobes.TIMES, dict)
        import inspect
        src = inspect.getsource(gl_lobes.report)
        self.assertIn("relecture", src, "« ça lag » doit pouvoir être situé")


class FiguresHorsProcessus(unittest.TestCase):
    """« ça a encore crash » : le logiciel se fermait pendant les figures, emportant la campagne."""

    def test_le_fils_rapporte_ses_echecs_sans_mourir(self):
        import pickle
        import tempfile
        from pathlib import Path

        from lilian.dock.qtaimmm_run import _run_figure_process
        d = Path(tempfile.mkdtemp())
        job = {"molden": "", "cluster": {"els": ["C"], "xyz": [[0.0, 0.0, 0.0]],
                                         "is_ligand": [True], "n_lig": 1, "n_rec": 0, "n_cap": 0,
                                         "labels": ["C1 (ligand)"]},
               "cps": [], "iface": [], "dir": str(d), "want": None, "scale": 1.0,
               "basis": "6-31G*"}
        p = d / "job.pkl"
        with open(p, "wb") as f:
            pickle.dump(job, f, protocol=4)
        code, sortie = _run_figure_process(p)
        self.assertEqual(code, 0)
        self.assertIsNotNone(sortie, "un fils vivant doit écrire son compte rendu")
        self.assertTrue(sortie.get("echecs"), "un molden vide doit être signalé, pas ignoré")

    def test_un_fils_mort_ne_perd_que_les_figures(self):
        import tempfile
        from pathlib import Path

        from lilian.dock.qtaimmm_run import _run_figure_process
        d = Path(tempfile.mkdtemp())
        p = d / "job.pkl"
        p.write_bytes(b"ceci n'est pas un pickle")
        code, sortie = _run_figure_process(p)
        self.assertNotEqual(code, 0)
        self.assertIsNone(sortie, "sans compte rendu, l'appelant doit pouvoir le constater")

    def test_la_campagne_continue_et_le_dit(self):
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._figures)
        # La promesse est devenue plus forte : ce ne sont plus seulement les AUTRES POSES qui
        # continuent, mais les autres FIGURES de la même pose, puisque chaque groupe a son processus.
        self.assertIn("Les autres figures sont", src)
        self.assertIn("exit_reason", src, "un code de sortie Windows doit être traduit")
        self.assertNotIn("qtaimmm_figs", src, "plus aucun dessin dans le processus principal")

    def test_l_executable_accepte_le_mode_figures(self):
        import pathlib
        src = pathlib.Path("lilian/__main__.py").read_text(encoding="utf-8")
        self.assertIn('"--figures"', src)
        self.assertIn("run_payload", src)


class EnvironnementDeLaDynamique(unittest.TestCase):
    """« ModuleNotFoundError: No module named 'lxml' » après plusieurs minutes de préparation."""

    def test_lxml_est_dans_la_liste_des_paquets(self):
        from lilian.engines import manager
        self.assertIn("lxml", manager.PIP_PACKAGES)

    def test_le_test_d_environnement_le_verifie(self):
        from lilian.engines import manager
        st = manager.status()
        for cle in ("lxml", "openmmforcefields", "nagl"):
            self.assertIn(cle, st, "« %s » doit figurer dans l'état de l'environnement" % cle)

    def test_la_construction_installe_sans_condition(self):
        """Le piège : openmmforcefields s'importe très bien sans lxml, qui n'est demandé qu'au fond
        de la conversion en ffxml. Le contrôle passait donc au vert."""
        import pathlib
        src = pathlib.Path("tools/build_engines.py").read_text(encoding="utf-8")
        i = src.index("OMMFF_URL)")
        bloc = src[i:i + 900]
        self.assertIn('for extra in ("lxml"', bloc)
        self.assertIn('can_import("lxml.etree")', bloc)
        self.assertNotIn("if not ok and code == 0", bloc)


if __name__ == "__main__":
    unittest.main()
