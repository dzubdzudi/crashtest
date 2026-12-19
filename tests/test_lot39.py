"""Non-régressions du lot : ordre de mélange par paquets, figures lisibles, MD qui échoue vite et clair."""
import math
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class OrdreDeMelange(unittest.TestCase):
    """« des orbitales qui passent au dessus d'une autre », et le marbrage des surfaces."""

    def test_le_tri_porte_sur_des_paquets_compacts(self):
        """Deux passes avant/arrière ne suffisent que pour une forme CONVEXE. Un lobe d'orbitale ne
        l'est pas : un rayon peut couper sa surface quatre fois, et l'ordre des deux passages du
        milieu était faux. Mesuré sur une orbitale repliée : 36,5 % des pixels s'écartaient d'un tri
        exact par triangle, contre 0,1 % avec des paquets."""
        from lilian.qm.orbitals import isosurface
        from lilian.ui.gl_lobes import _chunks
        # Un VRAI maillage : des triangles minuscules sur une surface étendue. Des points tirés au
        # hasard ne conviennent pas — chaque « triangle » y relierait trois points opposés et son
        # centre tomberait au milieu de la scène.
        n, L = 60, 8.0
        g = np.linspace(-L, L, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        R = np.sqrt(X ** 2 + Y ** 2 + Z ** 2) + 1e-9
        tris, _nors = isosurface(X * Y * np.exp(-R / 2.0), np.array([-L, -L, -L]),
                                 float(g[1] - g[0]), 0.03, sign=1.0)
        tr = tris.reshape(-1, 3).astype(np.float32)
        lab = _chunks(tr, cible=1500)
        u = np.unique(lab)
        self.assertGreaterEqual(len(u), 8, "il faut assez de paquets pour que l'ordre veuille dire quelque chose")
        self.assertLessEqual(len(u), 400, "trop de paquets : autant d'appels de dessin par image")
        tout = float(np.linalg.norm(tr.max(axis=0) - tr.min(axis=0)))
        spans = []
        for c in u:
            pts = tr[np.repeat(lab == c, 3)]
            if len(pts) > 60:
                spans.append(float(np.linalg.norm(pts.max(axis=0) - pts.min(axis=0))) / tout)
        self.assertLess(float(np.median(spans)), 0.4,
                        "un paquet doit rester nettement plus petit que la surface entière")

    def test_un_petit_maillage_reste_dun_seul_tenant(self):
        from lilian.ui.gl_lobes import _chunks
        tr = np.zeros((300, 3), np.float32)
        self.assertEqual(len(np.unique(_chunks(tr))), 1)

    def test_les_paquets_vont_du_fond_vers_lavant(self):
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        c.ranges = [(0, 90, False, np.array([0.0, 0.0, -4.0])),
                    (90, 90, False, np.array([0.0, 0.0, 1.0])),
                    (180, 90, False, np.array([0.0, 0.0, 6.0]))]
        plan = gl_lobes._arrange(c, np.eye(4))
        self.assertEqual([f for f, _n in plan["blend"]], [180, 90, 0])


class FiguresLisibles(unittest.TestCase):
    """« 600 dpi », « j'ai du mal à voir le ligand », « quel atome correspond à quel AA »."""

    def _cluster(self):
        els, xyz, labels, islig = [], [], [], []
        for k in range(6):
            els.append("C")
            xyz.append([math.cos(k * math.pi / 3) * 1.39, math.sin(k * math.pi / 3) * 1.39, 0.0])
            labels.append("C%d (ligand)" % (k + 1))
            islig.append(True)
        for res, base in (("SER102:A", (4.5, 2.0, 1.0)), ("LEU55:A", (4.8, -2.4, -1.2))):
            for j, nm in enumerate(("CA", "CB", "CG")):
                els.append("C")
                xyz.append([base[0] + j * 1.5, base[1], base[2]])
                labels.append("%s %s" % (nm, res))
                islig.append(False)
        return {"els": els, "xyz": np.array(xyz, float), "labels": labels,
                "is_ligand": np.array(islig, bool), "n_lig": 6, "n_rec": 6, "n_cap": 0}

    def test_la_resolution_est_inscrite_dans_le_png(self):
        """Un PNG de 5000 pixels sans résolution déclarée est importé à 96 dpi et étalé sur un mètre."""
        from PySide6.QtGui import QGuiApplication, QImage
        import tempfile
        if QGuiApplication.instance() is None:
            _app()
        from lilian.dock import qtaimmm_figs as F
        d = tempfile.mkdtemp()
        for ech, dpi in ((1.0, 96), (6.25, 600)):
            p = os.path.join(d, "g%d.png" % dpi)
            F.qtaim_graph(self._cluster(), [], [], p, scale=ech)
            im = QImage(p)
            self.assertEqual(round(im.dotsPerMeterX() * 0.0254), dpi)
            # La bande de légende, désormais HORS du cadre, s'ajoute à la largeur du dessin.
            self.assertEqual(im.width(), int((860 + 300) * ech))
            sans = os.path.join(d, "nu%d.png" % dpi)
            F.qtaim_graph(self._cluster(), [], [], sans, scale=ech, opts={"legende": False})
            self.assertEqual(QImage(sans).width(), int(860 * ech),
                             "sans légende, la bande ne doit pas être réservée")

    def test_les_residus_sont_nommes_sur_le_graphe(self):
        from lilian.dock.qtaimmm_figs import _residue_labels
        cl = self._cluster()
        Q = cl["xyz"][:, :2]
        noms = _residue_labels(cl, Q)
        self.assertEqual(sorted(noms), ["LEU55", "SER102"],
                         "sans le nom du résidu, le site n'est qu'un nuage de ronds gris")

    def test_les_liaisons_viennent_des_distances(self):
        """« t'as des C isolés, des C reliés à des H ultra loin » : un chemin de liaison QTAIM n'est
        pas une liaison chimique."""
        from lilian.dock.qtaimmm_figs import _covalent_pairs
        P = np.array([[0.0, 0.0, 0.0], [1.39, 0.0, 0.0], [6.0, 0.0, 0.0]])
        paires = _covalent_pairs(P, ["C", "C", "C"])
        self.assertEqual(paires, [(0, 1)], "le carbone à 6 Å ne doit être lié à rien")

    def test_chaque_figure_a_son_explication(self):
        from lilian.ui.qtaimmm_window import AIDE_FIGURES, FIGURES
        for cle, _lab, _nom in FIGURES:
            self.assertIn(cle, AIDE_FIGURES, "la figure « %s » n'a pas de fiche d'aide" % cle)
        for cle, (titre, corps) in AIDE_FIGURES.items():
            self.assertIn("Comment", corps, "l'aide de « %s » doit dire comment la lire" % cle)
            self.assertGreater(len(corps), 300)


class ReglagesDeCalcul(unittest.TestCase):
    """« qtaim utilise cb de coeurs ? il faudrait pouvoir choisir ou mettre 0 pour mode auto »."""

    def test_zero_veut_dire_automatique(self):
        import os as _os
        from lilian.dock.qtaimmm_run import _resolve_threads
        dispo = _os.cpu_count() or 1
        self.assertEqual(_resolve_threads(0), max(1, dispo - 1),
                         "automatique = tous sauf un, pour que la machine reste utilisable")
        self.assertEqual(_resolve_threads(1), 1)
        self.assertEqual(_resolve_threads(10 ** 6), dispo, "on ne promet pas plus de cœurs qu'il n'y en a")
        self.assertEqual(_resolve_threads(-3), max(1, dispo - 1))

    def test_les_reglages_existent(self):
        from lilian.dock.qtaimmm import Settings
        s = Settings()
        self.assertEqual(s.n_threads, 0)
        self.assertEqual(s.fig_dpi, 600)


class DynamiqueQuiEchoueVite(unittest.TestCase):
    """« MD préparation prend ultra longtemps avant d'échouer » puis « Particle position is NaN »."""

    def test_le_ligand_detecte_est_ecrit_avec_ses_liaisons(self):
        """Un ligand de PDB n'a ni ordres de liaison ni hydrogènes : le champ de force lui donne alors
        des paramètres qui ne correspondent à rien, et la production explose un quart d'heure plus
        tard. On écrit donc explicitement la molécule qui sera simulée."""
        import sys
        import tempfile
        sys.path.insert(0, os.path.dirname(__file__))
        from test_lot36 import _pdb_with_ligand
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.md_window import MdWindow, _mol_from_atoms
        _app()
        w = MdWindow(None, lambda *a, **k: None)
        w.pdb.setText(_pdb_with_ligand())
        w.out.setText(tempfile.mkdtemp())
        w.chk_detect.setChecked(True)
        self.assertTrue(getattr(w, "detected_ligand", None), "le ligand doit être repéré")
        s = w.collect("prepare")
        self.assertTrue(s.ligand_sdf.endswith("ligand_detecte.sdf"))
        self.assertTrue(os.path.exists(s.ligand_sdf))
        m = _mol_from_atoms(w.detected_ligand["atoms"])
        self.assertEqual(rb.smiles(m), rb.smiles(rb.from_smiles("NC(=N)c1ccccc1")),
                         "c'est bien la molécule montrée en 2D qui part en simulation")
        self.assertGreaterEqual(sum(1 for b in m.bonds if b.order == 2), 4)

    def test_le_controle_de_sante_existe_et_explique(self):
        import pathlib
        src = pathlib.Path("lilian/md/worker_src.py").read_text(encoding="utf-8")
        self.assertIn("def verifier_sante", src)
        i = src.index("def verifier_sante")
        bloc = src[i:i + 3000]
        self.assertIn("énergie non finie", bloc)
        self.assertIn("0.05", bloc, "un contact sous 0,05 nm ne survit à aucune dynamique")
        # Appelé juste après la minimisation, et non à la fin de la production.
        j = src.index("    verifier_sante(sim, e1)")
        self.assertIn("minimisation", src[max(0, j - 400):j],
                      "le contrôle doit avoir lieu juste après la minimisation, pas à la fin")

    def test_le_journal_laisse_plus_de_place_aux_reglages(self):
        from lilian.ui.md_window import MdWindow
        _app()
        w = MdWindow(None, lambda *a, **k: None)
        w.resize(1600, 1000)
        w.show()
        tailles = w._split.sizes()
        if sum(tailles) > 200:
            part = tailles[1] / float(sum(tailles))
            self.assertLess(part, 0.35, "le journal prenait trop de place sur les réglages")
            self.assertGreater(part, 0.2, "il doit rester lisible")


if __name__ == "__main__":
    unittest.main()
