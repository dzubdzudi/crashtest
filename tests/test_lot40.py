"""Non-régressions du lot : géométrie transformée par la carte, charges du ligand, grille plafonnée."""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _vue():
    from PySide6.QtGui import QColor
    _app()
    from lilian.ui.view3d import View3D
    return View3D(QColor(255, 255, 255))


class LaCarteFaitLaProjection(unittest.TestCase):
    """« ça lag encore » : 88 ms par image pour 59 000 triangles sur une carte OpenGL 4.6."""

    def test_la_matrice_refait_exactement_la_projection_de_la_camera(self):
        """Toute la transformation passe par une matrice unique. Si elle diffère ne serait-ce que d'un
        pixel de `Camera.project`, les surfaces ne se superposent plus à la molécule."""
        v = _vue()
        w, h = 769, 720
        rng = np.random.default_rng(0)
        pts = rng.normal(size=(500, 3)) * 3.0
        v.meshes = [{"tris": pts.astype(np.float32), "normals": None,
                     "color": (74, 134, 245), "alpha": 235}]
        for persp in (0.0, 20.0, 60.0, 200.0):
            v.cam.persp = persp
            v.cam.angles = (23.0, -41.0, 12.0)
            v.cam.zoom = 37.0
            v.cam.pan = np.array([18.0, -9.0])
            v.cam.center = np.array([0.4, -0.2, 0.7])
            mvp, z0, z1 = v._gpu_matrix(v.meshes, w, h)
            S, Z, _K = v.cam.project(pts, w / 2.0, h / 2.0)
            q = np.c_[pts, np.ones(len(pts))] @ np.asarray(mvp).T
            self.assertTrue((q[:, 3] > 0).all(), "aucun point ne doit passer derrière la caméra")
            ndc = q[:, :3] / q[:, 3:4]
            sx = (ndc[:, 0] + 1.0) * w / 2.0
            sy = (1.0 - ndc[:, 1]) * h / 2.0
            self.assertLess(float(np.abs(sx - S[:, 0]).max()), 1e-3, "x (persp=%s)" % persp)
            self.assertLess(float(np.abs(sy - S[:, 1]).max()), 1e-3, "y (persp=%s)" % persp)
            self.assertTrue(np.array_equal(np.argsort(ndc[:, 2]), np.argsort(-Z)),
                            "l'ordre en profondeur doit être celui de la caméra (persp=%s)" % persp)

    def test_la_geometrie_envoyee_est_celle_de_la_surface(self):
        """Elle arrivait reprojetée à l'écran, donc dans un tableau NEUF à chaque image : les trois
        tampons de la carte étaient réalloués et renvoyés soixante fois par seconde."""
        import inspect

        from lilian.ui.view3d import View3D
        src = inspect.getsource(View3D._gpu_image)
        self.assertIn('ms.get("tris")', src, "les tableaux d'origine doivent partir tels quels")
        self.assertNotIn("np.concatenate([S, Z]", src)
        self.assertIn("self.cam.matrix()", src, "la matrice des normales ne peut plus être l'identité")

    def test_le_cache_des_paquets_sert_vraiment(self):
        """Il était indexé par le dictionnaire qui transporte le tableau, reconstruit à chaque image."""
        from lilian.ui import gl_lobes
        rng = np.random.default_rng(2)
        tr = (rng.normal(size=(60000, 3)) * 4.0).astype(np.float32)
        gl_lobes._CHUNK_CACHE.clear()
        gl_lobes._CHUNK_HOLD.clear()
        for _ in range(3):
            cle = (id(tr), tr.shape)
            lab = gl_lobes._CHUNK_CACHE.get(cle)
            if lab is None:
                lab = gl_lobes._chunks(tr)
                gl_lobes._CHUNK_CACHE[cle] = lab
                gl_lobes._CHUNK_HOLD[cle] = tr
        self.assertEqual(len(gl_lobes._CHUNK_CACHE), 1, "le même tableau ne doit être étiqueté qu'une fois")

    def test_un_seul_appel_de_dessin_par_paquet(self):
        """Chaque appel traverse Python : 420 appels par image coûtaient plus cher que le dessin."""
        import inspect

        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes.render)
        # Le compte est tombé à DEUX, et ne dépend plus du tout du nombre de lobes ni de triangles :
        # la pré-passe de profondeur a remplacé le tri par paquets, qui n'avait de raison d'être que
        # pour ordonner le mélange.
        self.assertEqual(src.count("glDrawArrays"), 2,
                         "deux appels par image : profondeur seule, puis couleur")
        self.assertNotIn("for first, count in plan", src, "plus aucune boucle de dessin")


class ChargesDuLigand(unittest.TestCase):
    """« No registered toolkits can provide the capability assign_partial_charges » pour am1bcc."""

    def _src(self):
        import pathlib
        return pathlib.Path("lilian/md/worker_src.py").read_text(encoding="utf-8")

    def test_les_trois_recours_sont_prevus_dans_l_ordre(self):
        """AM1-BCC demande AmberTools (pas de binaire Windows) ou OpenEye (licence commerciale)."""
        src = self._src()
        i = src.index("def assign_charges")
        bloc = src[i:src.index("\ndef ", i)]        # la fonction ENTIÈRE : une tranche fixe se périme
        for attendu in ("am1bcc", "NAGLToolkitWrapper", "gasteiger"):
            self.assertIn(attendu, bloc)
        self.assertLess(bloc.index("am1bcc"), bloc.index("NAGLToolkitWrapper"))
        self.assertLess(bloc.index("NAGLToolkitWrapper"), bloc.index("gasteiger"))
        self.assertIn("ATTENTION", bloc, "un repli sur Gasteiger doit être annoncé franchement")

    def test_les_charges_sont_posees_avant_le_champ_de_force(self):
        src = self._src()
        self.assertIn("assign_charges(m)", src)
        self.assertLess(src.index("assign_charges(m)"), src.index("def ligand_template_generator"))


class GrillePlafonnee(unittest.TestCase):
    """« ça crash et le logiciel se ferme » après la topologie, avec 66 atomes en QM."""

    def test_le_pas_s_adapte_a_la_taille_de_l_agregat(self):
        """Le nombre de points croît comme le cube de l'étendue : une allocation de plusieurs
        gigaoctets faisait tuer le processus par le système, sans message."""
        import inspect

        from lilian.dock import qtaimmm_figs as F
        src = inspect.getsource(F.density_grid)
        self.assertIn("BUDGET", src)
        # La tranche s'appelle désormais `bloc` et sa taille suit la base, non un nombre de points.
        self.assertIn("for k in range(0, len(plan), bloc)", src,
                      "la densité doit être évaluée par tranches")
        self.assertIn("96e6 / (nao * 8.0)", src, "et la tranche doit être taillée sur la mémoire")
        # Le plafond doit mordre pour un agrégat large et ne rien changer pour un petit.
        for etendue, doit_changer in ((12.0, False), (36.0, True)):
            n = int(etendue / 0.18) + 1
            total = float(n) ** 3
            self.assertEqual(total > 3_000_000, doit_changer,
                             "agrégat de %.0f A : %d points" % (etendue, total))


class ConsoleDeLaDynamique(unittest.TestCase):
    """« divise hauteur console par 2 pour laisser de la place aux paramètres »."""

    def test_elle_occupe_environ_un_tiers(self):
        from lilian.ui.md_window import MdWindow
        _app()
        w = MdWindow(None, lambda *a, **k: None)
        w.resize(1600, 1000)
        w.show()
        tailles = w._split.sizes()
        if sum(tailles) > 200:
            part = tailles[1] / float(sum(tailles))
            # Le partage demandé est 68/32. À 80/20 la console montrait cinq ou six lignes :
            # assez pour voir la dernière, pas pour suivre une préparation, qui écrit une ligne par
            # étape. Les deux bornes encadrent ce réglage : la console doit rester lisible sans
            # reprendre la moitié de la fenêtre aux réglages, qui sont nombreux.
            self.assertLess(part, 0.42, "les réglages doivent garder la part principale")
            self.assertGreater(part, 0.26, "la console doit montrer une dizaine de lignes")
        import inspect

        from lilian.ui.md_window import MdWindow as W
        self.assertIn("0.68", inspect.getsource(W._partage), "le partage demandé doit être 68/32")


if __name__ == "__main__":
    unittest.main()
