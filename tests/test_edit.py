"""Tests purs (sans Qt ni RDKit) : édition, hydrogènes, caméra, cercles de rotation, relaxation."""
import math
import unittest

import numpy as np

from lilian.chem import edit, geom
from lilian.chem.molecule import Molecule
from lilian.chem.relax import np_relax
from lilian.ui.camera import Camera
from lilian.ui.gizmo import Gizmo


def _ang(x, a, b, c):
    v1, v2 = x[a] - x[b], x[c] - x[b]
    return math.degrees(math.acos(np.dot(v1, v2) / np.linalg.norm(v1) / np.linalg.norm(v2)))


class EditTests(unittest.TestCase):
    def test_methane_ethane_ethanol(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        self.assertEqual(m.formula(), "CH4")
        c2 = edit.attach_atom(m, 0, "C")
        self.assertEqual(m.formula(), "C2H6")
        edit.attach_atom(m, m.atoms.index(c2), "O")
        self.assertEqual(m.formula(), "C2H6O")
        hs = [j for j in m.neighbors(0) if m.atoms[j].el == "H"]
        self.assertAlmostEqual(_ang(m.coords(), hs[0], 0, hs[1]), 109.5, delta=1.0)

    def test_double_bond_and_delete(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        c2 = edit.attach_atom(m, 0, "C")
        edit.bond_atoms(m, 0, m.atoms.index(c2), 2)
        self.assertEqual(m.formula(), "C2H4")
        o = edit.attach_atom(m, m.atoms.index(c2), "O")
        edit.delete_atoms(m, [m.atoms.index(o)])
        self.assertEqual(m.formula(), "C2H4")

    def test_rings(self):
        m = Molecule()
        edit.add_ring(m, 6, True, at=(0, 0))
        self.assertEqual(m.formula(), "C6H6")
        self.assertEqual(sum(b.order == 2 for b in m.bonds), 3)
        ring_bonds = [b for b in m.bonds if m.atoms[b.a].el == "C" and m.atoms[b.b].el == "C"]
        edit.add_ring(m, 6, True, anchor_bond=ring_bonds[1])
        self.assertEqual(m.formula(), "C10H8")

    def test_undo(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        m.push_undo()
        edit.attach_atom(m, 0, "N")
        self.assertEqual(m.formula(), "CH5N")
        m.undo()
        self.assertEqual(m.formula(), "CH4")
        m.redo()
        self.assertEqual(m.formula(), "CH5N")

    def test_relax_numpy(self):
        m = Molecule()
        edit.add_ring(m, 6, True, at=(0, 0))
        x = m.coords()
        x += np.random.default_rng(0).normal(scale=0.2, size=x.shape)
        m.set_coords(x)
        np_relax(m, iters=300)
        d = [np.linalg.norm(m.atoms[b.a].pos3() - m.atoms[b.b].pos3()) for b in m.bonds]
        self.assertTrue(0.95 < min(d) and max(d) < 1.7)


class ExtraTests(unittest.TestCase):
    def test_remove_add_h(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        edit.attach_atom(m, 0, "O")
        edit.remove_all_h(m)
        self.assertEqual(m.formula(), "CO")
        self.assertEqual(edit.implicit_h(m, 0), 3)
        edit.add_all_h(m)
        self.assertEqual(m.formula(), "CH4O")

    def test_radical_and_charge(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        m.atoms[0].radical = 1
        edit.adjust_hydrogens(m, [m.atoms[0]])
        self.assertEqual(m.formula(), "CH3")
        m2 = Molecule()
        edit.add_free_atom(m2, "N", (0, 0, 0), 0, 0)
        edit.change_charge(m2, 0, 1)
        self.assertEqual(m2.formula(), "H4N")

    def test_replace_keeps_bonds(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        edit.attach_atom(m, 0, "C")
        edit.set_element(m, 0, "O")
        self.assertEqual(m.formula(), "CH4O")

    def test_geometry(self):
        self.assertAlmostEqual(geom.angle([1, 0, 0], [0, 0, 0], [0, 1, 0]), 90.0)
        self.assertAlmostEqual(geom.dihedral([1, 0, 0], [0, 0, 0], [0, 0, 1], [0, 1, 1]), 90.0)
        P = np.random.default_rng(1).normal(size=(6, 3))
        th = 0.7
        R0 = np.array([[math.cos(th), -math.sin(th), 0], [math.sin(th), math.cos(th), 0], [0, 0, 1]])
        Q = P @ R0.T + np.array([1, 2, 3])
        R, t = geom.kabsch(P, Q)
        self.assertTrue(np.allclose(P @ R.T + t, Q))

    def test_fragment(self):
        m = Molecule()
        edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
        edit.add_free_atom(m, "O", (5, 0, 0), 5, 0)
        self.assertEqual(len(m.component(0)), 5)
        self.assertEqual(len(m.component(m.atoms.index([a for a in m.atoms if a.el == "O"][0]))), 3)


class CameraTests(unittest.TestCase):
    def test_euler_roundtrip(self):
        c = Camera()
        c.angles = [20, 35, -50]
        c2 = Camera()
        c2.set_matrix(c.matrix())
        for a, b in zip(c.angles, c2.angles):
            self.assertAlmostEqual(a, b, places=6)

    def test_project_unproject(self):
        c = Camera()
        c.angles = [10, 20, 30]
        p = np.array([[1.0, 2.0, 0.5]])
        s, z, _ = c.project(p, 400, 300)
        q = c.unproject(s[0][0], s[0][1], 400, 300, z[0])
        self.assertTrue(np.allclose(q, p[0], atol=1e-6))

    def test_screen_rotation_updates_angles(self):
        c = Camera()
        c.rotate_screen(2, 30)
        self.assertAlmostEqual(c.angles[2], 30, places=6)


class GizmoTests(unittest.TestCase):
    def test_bead_follows_angle(self):
        g = Gizmo()
        g.size = 2
        for i in range(3):
            x, y, _ = g.bead_pos(i, 1000, 700, 0.0)
            pts, _z = g.ring_screen(i, 1000, 700)
            self.assertLess(min(np.hypot(pts[:, 0] - x, pts[:, 1] - y)), 1.5)          # la perle est sur l'anneau
            a = g.angle_from_mouse(i, x, y, 1000, 700)
            self.assertAlmostEqual(a, 0.0, delta=1.5)
            x2, y2, _ = g.bead_pos(i, 1000, 700, 70.0)
            self.assertAlmostEqual(g.angle_from_mouse(i, x2, y2, 1000, 700), 70.0, delta=1.5)

    def test_auto_speed(self):
        g = Gizmo()
        g.size, g.auto = 2, True
        g.auto_angle[0] = 3.0
        self.assertEqual(g.speed_deg_s(0), 0.0)                 # zone morte = arrêt
        g.auto_angle[0] = 45.0
        s1 = g.speed_deg_s(0)
        g.auto_angle[0] = 90.0
        self.assertGreater(g.speed_deg_s(0), 3 * s1)             # plus loin = plus vite
        g.auto_angle[0] = -90.0
        self.assertLess(g.speed_deg_s(0), 0)                     # sens inverse
        self.assertTrue(g.moving())

    def test_size_zero_hidden(self):
        g = Gizmo()
        g.size = 0
        self.assertFalse(g.visible())
        self.assertIsNone(g.hit_ring(900, 650, 1000, 700))


if __name__ == "__main__":
    unittest.main()
