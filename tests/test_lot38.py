"""Non-régressions du lot : lobes triés un par un, région QM comparative, CSV lisible, MD qui n'explose plus."""
import math
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LobesTriesUnParUn(unittest.TestCase):
    """« quand rouge passe devant bleu on voit que le bleu » et le maillage qui se brouille."""

    def test_une_surface_est_decoupee_en_paquets_compacts(self):
        """Le maillage positif d'une orbitale d porte deux lobes opposés : son centre tombe sur le
        noyau, exactement entre les deux. Et même lobe par lobe cela ne suffirait pas, car un lobe se
        recouvre lui-même : le découpage doit être SPATIAL."""
        from lilian.qm.orbitals import isosurface
        from lilian.ui.gl_lobes import _chunks
        n, L = 56, 8.0
        g = np.linspace(-L, L, n)
        X, Y, Z = np.meshgrid(g, g, g, indexing="ij")
        R = np.sqrt(X ** 2 + Y ** 2 + Z ** 2) + 1e-9
        tris, _nors = isosurface(X * Y * np.exp(-R / 2.0), np.array([-L, -L, -L]),
                                 float(g[1] - g[0]), 0.03, sign=1.0)
        tr = tris.reshape(-1, 3).astype(np.float32)
        lab = _chunks(tr)
        paquets = np.unique(lab)
        self.assertGreaterEqual(len(paquets), 8, "un seul maillage doit donner plusieurs paquets")
        centres = np.array([tr[np.repeat(lab == c, 3)].mean(axis=0) for c in paquets])
        etendue = float(np.linalg.norm(centres.max(axis=0) - centres.min(axis=0)))
        self.assertGreater(etendue, 2.0, "les paquets doivent être répartis dans l'espace")
        # Le centre global, lui, est sur le noyau : c'est exactement ce qui ne marchait pas.
        self.assertLess(float(np.linalg.norm(tr.mean(axis=0))), 0.5)

    def test_le_decoupage_ne_demande_plus_scipy(self):
        """L'étiquetage par composantes connexes coûtait jusqu'à 250 ms à chaque arrivée de maillage —
        l'essentiel du temps d'affichage — et dépendait de scipy."""
        import ast
        import inspect

        from lilian.ui import gl_lobes
        noeud = ast.parse(inspect.getsource(gl_lobes._chunks)).body[0]
        noeud.body = noeud.body[1:]           # la prose explique ce qui a été retiré, elle peut le citer
        self.assertNotIn("scipy", ast.unparse(noeud))
        self.assertFalse(hasattr(gl_lobes, "_components"))

    def test_le_plus_loin_se_dessine_en_premier(self):
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        c.ranges = [(0, 300, False, np.array([0.0, 0.0, -4.0])),     # devant
                    (300, 300, False, np.array([0.0, 0.0, 4.0]))]    # au fond
        plan = gl_lobes._arrange(c, np.eye(4))
        self.assertEqual([f for f, _n in plan["blend"]], [300, 0])

    def test_les_occulteurs_ne_dependent_plus_de_la_taille_des_points(self):
        """`gl_PointSize` est plafonné par le pilote, souvent à 63 pixels : dès qu'on zoomait, la
        surface repassait par-dessus le pourtour des atomes et il ne restait qu'une pastille."""
        import inspect

        from lilian.ui import gl_lobes
        src = gl_lobes.OCC_VERT + gl_lobes.OCC_FRAG + gl_lobes.VERT + gl_lobes.FRAG
        self.assertNotIn("gl_PointSize", src,
                         "aucun nuanceur ne doit plus dépendre de la taille des points")
        self.assertIn("corner", gl_lobes.OCC_VERT, "les occulteurs doivent être des quadrilatères")
        self.assertEqual(gl_lobes._CORNERS.shape, (6, 2), "deux triangles par atome")


class RegionQmComparative(unittest.TestCase):
    """« zone QM adaptative » ou « zone QM comparative », au choix."""

    def _rec(self):
        rec = []
        for resn, resi, x in (("SER", 10, 0.0), ("LEU", 11, 6.0)):
            for j, (nm, el) in enumerate((("CA", "C"), ("CB", "C"), ("OG", "O"))):
                rec.append({"name": nm, "el": el, "resn": resn, "resi": resi, "chain": "A",
                            "rec": "ATOM", "x": x + j * 0.3, "y": 0.0, "z": 0.0})
        return rec

    def test_lunion_couvre_ce_que_chaque_pose_voit(self):
        from lilian.dock import qtaimmm as Q
        from lilian.dock import qtaimmm_run as R
        c = R.Campaign.__new__(R.Campaign)
        c.rec = self._rec()
        c.s = Q.Settings()
        c.s.qm_radius, c.s.whole_sidechains = 3.0, True
        mols = [{"name": "m", "poses": [{"xyz": np.array([[1.0, 1.0, 0.0]])},
                                        {"xyz": np.array([[7.0, 1.0, 0.0]])}]}]
        keys = c.common_region(mols)
        self.assertEqual(keys, ["LEU|A|11", "SER|A|10"])
        seule = Q.qm_region(c.rec, np.array([[1.0, 1.0, 0.0]]), 3.0, True)
        avec = Q.qm_region(c.rec, np.array([[1.0, 1.0, 0.0]]), 3.0, True, keys)
        self.assertEqual(len(seule["residues"]), 1, "en adaptative, la pose ne voit que son voisin")
        self.assertEqual(len(avec["residues"]), 2, "en comparative, elle reçoit aussi l'autre")

    def test_le_mode_est_un_reglage(self):
        from lilian.dock.qtaimmm import Settings
        self.assertEqual(Settings().qm_mode, "adaptative", "le mode économique reste par défaut")


class TableauLisible(unittest.TestCase):
    """« ça fait des : dont ligandâ€“protÃ©ine ou des : molÃ©cule dessinÃ©e »."""

    def test_les_valeurs_sont_translitterees(self):
        from lilian.dock.qtaimmm_run import _ascii
        self.assertEqual(_ascii("molécule dessinée"), "molecule dessinee")
        self.assertEqual(_ascii("ligand–protéine"), "ligand-proteine")
        self.assertEqual(_ascii("distance (Å)"), "distance (A)")
        self.assertEqual(_ascii(3.5), 3.5, "un nombre doit traverser sans changer")

    def test_les_entetes_sont_en_anglais_abrege(self):
        from lilian.dock.qtaimmm import COLUMN_CSV
        for k in ("n_bcp", "n_rcp", "n_ccp"):
            self.assertIn("CP", COLUMN_CSV[k], "les abréviations de la littérature : BCP, RCP, CCP")
        for lab in COLUMN_CSV.values():
            self.assertTrue(lab.isascii(), "« %s » n'est pas en ASCII" % lab)


class ComplexeQmEnPdb(unittest.TestCase):
    """« dans figures finales fait les complexe .pdb QM (avec les AA et le ligand dedans) »."""

    def test_le_pdb_garde_les_residus(self):
        from lilian.dock.qtaimmm_run import cluster_pdb
        cl = {"els": ["C", "O", "N", "H"],
              "xyz": np.array([[0, 0, 0], [1.16, 0, 0], [3, 1, 0], [5, 5, 5]], float),
              "n_lig": 2, "n_rec": 1, "n_cap": 1,
              "labels": ["C1 (ligand)", "O2 (ligand)", "CA SER102:A", "H de rebouchage"]}
        txt = cluster_pdb(cl, "essai")
        lignes = [l for l in txt.splitlines() if l.startswith(("ATOM", "HETATM"))]
        self.assertEqual(len(lignes), 4)
        self.assertIn("LIG", lignes[0])
        self.assertIn("SER", lignes[2])
        self.assertIn("102", lignes[2])
        self.assertIn("CAP", lignes[3], "les H de rebouchage ne sont pas des atomes de la protéine")
        self.assertTrue(txt.isascii())


class CyclesAromatiques(unittest.TestCase):
    """« le benzène n'a que deux double liaison au lieu de 3 »."""

    def test_un_cycle_imparfait_reste_kekulise(self):
        from lilian.chem import bond_orders as BO
        from lilian.chem.molecule import Molecule
        import random
        random.seed(11)
        bons = 0
        for _ in range(20):
            m = Molecule()
            for k in range(6):
                r = 1.39 + random.uniform(-0.05, 0.05)
                m.add_atom("C", x=math.cos(k * math.pi / 3) * r,
                           y=math.sin(k * math.pi / 3) * r, z=random.uniform(-0.05, 0.05))
            BO.from_geometry(m)
            if sorted((b.order for b in m.bonds), reverse=True) == [2, 2, 2, 1, 1, 1]:
                bons += 1
        self.assertGreaterEqual(bons, 19, "un cycle mesuré n'est jamais parfaitement régulier")

    def test_un_cyclohexane_ne_devient_pas_un_benzene(self):
        from lilian.chem import bond_orders as BO
        from lilian.chem.molecule import Molecule
        m = Molecule()
        for k in range(6):
            m.add_atom("C", x=math.cos(k * math.pi / 3) * 1.53,
                       y=math.sin(k * math.pi / 3) * 1.53, z=0.0)
        BO.from_geometry(m)
        self.assertEqual([b.order for b in m.bonds], [1] * 6)

    def test_les_hydrogenes_ne_sont_pas_comptes_deux_fois(self):
        """Les retrancher de la valence EN PLUS de leurs liaisons laissait un benzène tout en simples."""
        from lilian.chem import bond_orders as BO, rdkit_bridge as rb
        from lilian.chem.molecule import Molecule
        ref = rb.from_smiles("c1ccccc1")
        m = Molecule()
        for a in ref.atoms:
            m.add_atom(a.el, x=a.x, y=a.y, z=a.z)
        BO.from_geometry(m)
        lourd = [b.order for b in m.bonds if m.atoms[b.a].el != "H" and m.atoms[b.b].el != "H"]
        self.assertEqual(sorted(lourd, reverse=True), [2, 2, 2, 1, 1, 1])


class DynamiqueQuiNExplosePlus(unittest.TestCase):
    """« Particle position is NaN » après des avertissements « duplicate atom »."""

    def test_les_noms_dupliques_sont_corriges(self):
        import pathlib
        import re
        import tempfile
        src = pathlib.Path("lilian/md/worker_src.py").read_text(encoding="utf-8")
        ns = {}
        i = src.index("def unique_atom_names")
        exec(src[i:src.index("def prepare_structure")], ns)
        d = tempfile.mkdtemp()
        entree = os.path.join(d, "in.pdb")
        with open(entree, "w") as f:
            f.write("ATOM      1  N   SER A  10      -2.000   3.000   0.000  1.00  0.00           N\n")
            for k, (x, y, z) in enumerate(((-0.3, -14.3, 14.6), (-2.0, -16.0, 15.1), (-1.0, -15.5, 14.3))):
                f.write("HETATM%5d  C   LIG L   1      %6.3f %7.3f %7.3f  1.00  0.00           C\n"
                        % (1639 + k, x, y, z))
            f.write("END\n")
        sortie = os.path.join(d, "out.pdb")
        n = ns["unique_atom_names"](entree, sortie)
        self.assertEqual(n, 2, "deux des trois carbones portaient un nom déjà pris")
        noms, coords = [], []
        for line in open(sortie):
            if line.startswith(("ATOM  ", "HETATM")):
                noms.append(line[12:16].strip())
                coords.append(line[30:54])
        self.assertEqual(len(set(noms)), len(noms), "les noms doivent être uniques")
        self.assertEqual(coords, ["  -0.300 -14.300  14.600", "  -2.000 -16.000  15.100",
                                  "  -1.000 -15.500  14.300", "  -2.000   3.000   0.000"][3:] +
                                 ["  -0.300 -14.300  14.600", "  -2.000 -16.000  15.100",
                                  "  -1.000 -15.500  14.300"],
                         "les coordonnées ne doivent pas bouger d'un millième")

    def test_le_message_de_nan_est_traduit(self):
        from lilian.md.run import explain
        txt = explain("ValueError: Particle position is NaN. For more information, see ...")
        self.assertIn("SUPERPOSÉS", txt, "la cause la plus fréquente doit être nommée en premier")
        self.assertNotIn("Traceback", txt)


class JaugeCirculaire(unittest.TestCase):
    """« fait plutôt en camembert gris qui se remplit peu à peu en bleu »."""

    def test_le_bleu_croit_avec_la_valeur(self):
        from PySide6.QtGui import QColor
        from lilian.ui.pie_progress import PieProgress
        _app()
        w = PieProgress()
        w.resize(120, 120)
        bleus = []
        for v in (0, 25, 50, 75, 100):
            w.setValue(v)
            img = w.grab().toImage()
            bleus.append(sum(1 for y in range(0, 120, 2) for x in range(0, 120, 2)
                             if QColor(img.pixel(x, y)).blue() > 150
                             and QColor(img.pixel(x, y)).red() < 120))
        self.assertEqual(bleus[0], 0, "à zéro, rien de bleu")
        self.assertEqual(bleus, sorted(bleus), "le bleu ne doit jamais reculer")
        self.assertGreater(bleus[-1], 1000)


class GalerieDesFigures(unittest.TestCase):
    """« après calcul il faudrait pouvoir voir les images directement dans le logiciel »."""

    def test_elle_montre_et_explique_les_manques(self):
        from PySide6.QtGui import QImage
        from lilian.ui.qtaimmm_window import Gallery
        _app()
        import tempfile
        d = tempfile.mkdtemp()
        chemin = os.path.join(d, "f.png")
        img = QImage(200, 150, QImage.Format_RGB32)
        img.fill(0x335577)
        img.save(chemin)
        g = Gallery()
        g.resize(700, 500)
        g.charger([{"molecule": "CO2", "pose": 1, "folder": d, "figures": {"graphe": chemin}},
                   {"molecule": "CO2", "pose": 2, "folder": d, "figures": {}}],
                  [("surface", "pas de contexte")])
        self.assertEqual(g.list_poses.count(), 2)
        self.assertEqual(g.list_figs.count(), 1)
        g.list_poses.setCurrentRow(1)
        self.assertIn("pas de contexte", g.view.text(),
                      "une figure manquante doit dire pourquoi, pas laisser un vide")


class BoutonUnique(unittest.TestCase):
    """« onglet 4 le bouton test QM est en double »."""

    def test_un_seul_bouton_de_test_qm(self):
        from PySide6.QtWidgets import QPushButton
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        _app()
        w = QtaimMmWindow(get_mol=lambda: rb.from_smiles("CCO"))
        n = [b for b in w.findChildren(QPushButton) if "Test QM" in b.text()]
        self.assertEqual(len(n), 1)


if __name__ == "__main__":
    unittest.main()
