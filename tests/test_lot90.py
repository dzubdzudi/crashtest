# -*- coding: utf-8 -*-
"""Lot 90 — ce qui a été signalé le 30 décembre.

Trois corrections que j'avais cru faire et qui ne touchaient pas le code qui tourne chez
l'utilisateur : l'occultation des orbitales, l'ordre des liaisons et la stéréochimie du dessin.
Les trois échouaient pour la même raison de fond — j'avais corrigé UN chemin et il y en avait
deux.
"""
import os
import pathlib
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _en():
    import lilian.i18n as i18n
    import lilian.traduction as TR
    avant = i18n.lang()
    i18n.set_lang("en")
    TR.installer(_app())
    return avant


# =====================================================================================
#  Les atomes cachent les orbitales — sur la carte graphique aussi
# =====================================================================================
class L_occultationNeDependDAucuneExtension(unittest.TestCase):
    """« orbitale rien n'a changé, les atomes ayant une orbitale derrière apparaissent
    légèrement colorés ».

    Le rendu par le PROCESSEUR était corrigé et vérifié ; celui de la CARTE GRAPHIQUE, non — et
    c'est lui qui tourne. Il masquait les atomes en dessinant un panneau par atome et en
    reconstruisant la profondeur de la sphère avec `gl_FragDepth`. Quand la carte refuse cette
    fonction — ce qui est courant sur une carte intégrée — le repli ne pouvait écrire que la
    profondeur du CENTRE : tout lobe passant dans la moitié avant de la boule franchissait le test
    et se dessinait par-dessus. L'ancien défaut revenait entier, en silence.

    Des triangles ne demandent rien à personne : la carte interpole la profondeur elle-même.
    """

    def test_la_sphere_contient_la_vraie(self):
        """Une sphère INSCRITE occulte moins que la vraie : ses facettes passent en deçà de la
        surface, et un lobe qui rase l'atome se glisserait dans l'écart."""
        from lilian.ui.gl_lobes import sphere_unite
        tri = sphere_unite()
        self.assertGreaterEqual(len(tri), 64, "trop peu de facettes : la silhouette se verrait")
        centres = np.linalg.norm(tri.mean(axis=1), axis=1)
        self.assertGreaterEqual(float(centres.min()), 0.999,
                                "le centre d'une facette passe SOUS la sphère")
        sommets = np.linalg.norm(tri.reshape(-1, 3), axis=1)
        self.assertLess(float(sommets.max()), 1.2, "la sphère déborde trop de l'atome")

    def test_chaque_atome_recoit_sa_sphere_a_son_rayon(self):
        from lilian.ui.gl_lobes import sphere_unite, spheres_des_atomes
        occ = np.array([[0.0, 0, 0, 20.0, 0.70],
                        [5.0, 0, 0, 12.0, 0.31]])
        v = spheres_des_atomes(occ)
        self.assertEqual(len(v), 2 * len(sphere_unite()) * 3)
        moitie = len(v) // 2
        d1 = np.linalg.norm(v[:moitie] - np.array([0.0, 0, 0]), axis=1)
        d2 = np.linalg.norm(v[moitie:] - np.array([5.0, 0, 0]), axis=1)
        self.assertAlmostEqual(float(d1.mean()) / 0.70, float(d2.mean()) / 0.31, places=5)

    def test_les_spheres_passent_avant_les_panneaux(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/gl_lobes.py", "_draw_occluders")
        i_mesh = src.find("_draw_occluders_mesh")
        i_panneau = src.find("c.occ_prog is None")
        self.assertGreater(i_mesh, -1, "le chemin en triangles n'est pas tenté")
        self.assertLess(i_mesh, i_panneau,
                        "les panneaux passent avant les triangles : le repli fragile gagne")

    def test_le_diagnostic_dit_quel_chemin_a_servi(self):
        """Sans cette ligne, « ça n'a pas changé » ne dit pas QUEL code a tourné, et l'on corrige
        à l'aveugle celui qui ne s'exécute pas chez la personne qui le signale."""
        from lilian.ui import gl_lobes
        self.assertTrue(hasattr(gl_lobes, "LAST_OCC"))
        src = (pathlib.Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "gl_lobes.py").read_text(encoding="utf-8")
        self.assertIn("Occultation des atomes", src)

    def test_le_rendu_logiciel_reste_propre(self):
        """Il l'était déjà ; il doit le rester."""
        from lilian.ui import raster
        tri = np.array([[[10.0, 10.0], [40.0, 10.0], [25.0, 40.0]]], np.float32)
        maille = {"screen": tri, "depth": np.full((1, 3), -5.0, np.float32),
                  "shade": np.ones((1, 3), np.float32), "color": np.array([1.0, 0.2, 0.2]),
                  "alpha": 255, "cull": False}
        occ = np.array([[25.0, 25.0, 40.0, 0.0, 1.0]])
        avec = raster.rasterize([maille], 60, 60, occulteurs=occ)
        self.assertTrue(avec is None or int(np.asarray(avec)[:, :, 3].sum()) == 0)


# =====================================================================================
#  L'ordre des liaisons, jusque dans la molécule appliquée
# =====================================================================================
class L_ordreDesLiaisonsTientJusquAuBout(unittest.TestCase):
    """« on se retrouve à la fin avec un carbone lié en double avec N, en double avec C et simple
    avec autre C donc 5 liaisons ».

    L'ANIMATION était juste ; c'est « appliquer cette image » qui ne l'était pas. Elle changeait
    les coordonnées de la molécule et laissait sa TABLE DE LIAISONS intacte : on obtenait la
    géométrie de l'arrivée avec les liaisons du départ — une double liaison toujours inscrite
    entre deux carbones désormais à 1,54 Å, plus celle qui vient de se former.
    """

    @staticmethod
    def _geom(t):
        """Alcène qui devient alcane pendant qu'une imine se forme sur le carbone voisin."""
        d_cc = 1.34 + t * (1.54 - 1.34)
        d_cn = 1.47 + t * (1.28 - 1.47)
        return np.array([[0.0, 0, 0], [d_cc, 0, 0], [d_cc + 1.54, 0, 0], [d_cc, d_cn, 0]])

    def _vue(self):
        from PySide6.QtGui import QColor
        from lilian.chem.molecule import Bond, Molecule
        from lilian.ui.view3d import View3D
        _app()
        m = Molecule()
        for el, (x, y, z) in zip("CCCN", self._geom(0.0)):
            m.add_atom(el, x, y, z)
        m.bonds = [Bond(0, 1, 2), Bond(1, 2, 1), Bond(1, 3, 1)]
        v = View3D(QColor(255, 255, 255))
        self.addCleanup(v.deleteLater)
        v.set_molecule(m)
        v.dynamic_bonds = True
        v.poser_reference(self._geom(0.0))
        return v, m

    @staticmethod
    def _valences(liens):
        val = {}
        for b in liens:
            val[b.a] = val.get(b.a, 0) + b.order
            val[b.b] = val.get(b.b, 0) + b.order
        return val

    def test_le_carbone_central_ne_depasse_jamais_quatre_liaisons(self):
        v, _m = self._vue()
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            xyz = self._geom(t)
            v.show_frame(xyz)
            val = self._valences(v._bond_list(v.mol, xyz))
            self.assertLessEqual(val.get(1, 0), 4,
                                 "carbone à %d liaisons à t = %.2f" % (val.get(1, 0), t))

    def test_la_double_carbone_carbone_devient_bien_simple(self):
        v, _m = self._vue()
        xyz = self._geom(1.0)
        v.show_frame(xyz)
        ordres = {(b.a, b.b): b.order for b in v._bond_list(v.mol, xyz)}
        self.assertEqual(ordres[(0, 1)], 1, "la C=C ne s'est pas ouverte")
        self.assertEqual(ordres[(1, 3)], 2, "la C=N ne s'est pas formée")

    def test_le_changement_tombe_au_milieu_du_scan(self):
        """À 0,12 Å, la liaison ne se relisait qu'au dernier tiers : l'ordre sautait d'un coup
        près de l'arrivée, au lieu de changer au passage du col."""
        v, _m = self._vue()
        xyz = self._geom(0.5)
        v.show_frame(xyz)
        ordres = {(b.a, b.b): b.order for b in v._bond_list(v.mol, xyz)}
        self.assertEqual(ordres[(0, 1)], 1, "rien n'a changé à mi-chemin")

    def test_la_molecule_appliquee_porte_les_liaisons_de_l_image(self):
        v, _m = self._vue()
        liens = v.liaisons_de_l_image(self._geom(1.0))
        self.assertIsNotNone(liens)
        self.assertLessEqual(self._valences(liens).get(1, 0), 4)
        self.assertEqual({(b.a, b.b): b.order for b in liens}[(0, 1)], 1)

    def test_appliquer_une_image_reecrit_la_table(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "_scan_apply")
        self.assertIn("liaisons_de_l_image", src,
                      "l'application garde encore la table de liaisons du départ")
        self.assertIn("m.bonds = liaisons", src)

    def test_un_cycle_aromatique_ne_clignote_pas(self):
        """Ses liaisons valent toutes 1,39 Å, ce que la seule longueur lit comme « double » :
        sans exemption, abaisser le seuil ferait alterner un benzène au moindre frémissement."""
        import math
        from PySide6.QtGui import QColor
        from lilian.chem.molecule import Bond, Molecule
        from lilian.ui.view3d import View3D
        _app()
        m = Molecule()
        for k in range(6):
            m.add_atom("C", 1.39 * math.cos(k * math.pi / 3), 1.39 * math.sin(k * math.pi / 3), 0)
        m.bonds = [Bond(k, (k + 1) % 6, 4) for k in range(6)]
        v = View3D(QColor(255, 255, 255))
        self.addCleanup(v.deleteLater)
        v.set_molecule(m)
        v.dynamic_bonds = True
        ref = np.array([[a.x, a.y, a.z] for a in m.atoms])
        v.poser_reference(ref)
        bouge = ref * 1.08
        v.show_frame(bouge)
        self.assertEqual({b.order for b in v._bond_list(v.mol, bouge)}, {4})

    def test_le_chemin_de_reaction_pose_sa_reference(self):
        """Sans référence, « cette liaison a-t-elle changé ? » n'a pas de réponse, et la vue garde
        l'ordre inscrit dans la table : c'est l'autre chemin qui donnait cinq liaisons."""
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/calc_panel.py", "_adopter_la_molecule_du_chemin")
        self.assertIn("poser_reference", src)


# =====================================================================================
#  La stéréochimie du dessin
# =====================================================================================
class LaStereochimieSurvitALaMiseAPlat(unittest.TestCase):
    """« dessin du CAT l'erreur n'a pas bougée, en 2D il est dessiné en E alors qu'en 3D il est
    en Z ».

    J'avais corrigé `layout_2d`. L'interface appelle `layout_2d_from_3d` EN PREMIER, et n'emploie
    l'autre qu'en repli : mon correctif portait sur le chemin qui ne sert pas. Et la cause, dans
    le bon chemin, était voisine : `AssignChiralTypesFrom3D` n'assigne que les centres
    TÉTRAÉDRIQUES — elle ne dit rien d'une double liaison.
    """

    @staticmethod
    def _queue(cis, n=12):
        """Longue chaîne avec une double liaison près du bout, comme la queue signalée."""
        from lilian.chem.molecule import Bond, Molecule
        m = Molecule()
        for k in range(n):
            m.add_atom("C", 1.26 * k, 0.42 * ((-1) ** k), 0.0)
        i, j = n - 4, n - 3
        m.atoms[i].y = m.atoms[j].y = 0.0
        m.atoms[i - 1].y = 1.15
        m.atoms[j + 1].y = 1.15 if cis else -1.15
        m.bonds = [Bond(k, k + 1, 2 if k == i else 1) for k in range(n - 1)]
        return m, i, j

    @staticmethod
    def _cote(m, i, j, a, b):
        P = np.array([[x.u, x.v] for x in m.atoms])
        axe = P[j] - P[i]
        axe = axe / (np.linalg.norm(axe) or 1.0)
        nn = np.array([-axe[1], axe[0]])
        return "Z" if float(np.dot(P[a] - P[i], nn)) * float(np.dot(P[b] - P[j], nn)) > 0 else "E"

    def _accord(self, cis, par_la_3d=True):
        from lilian.chem import rdkit_bridge as rb
        if not rb.HAS_RDKIT:
            self.skipTest("RDKit absent")
        m, i, j = self._queue(cis)
        etiquettes = list(rb.stereo_labels(m)[1].values())
        fait = rb.layout_2d_from_3d(m) if par_la_3d else rb.layout_2d(m)
        self.assertTrue(fait, "la mise à plat a échoué")
        return etiquettes, self._cote(m, i, j, i - 1, j + 1)

    def test_le_chemin_reellement_employe_garde_la_configuration(self):
        etiquettes, dessin = self._accord(True)
        self.assertEqual(etiquettes, ["Z"])
        self.assertEqual(dessin, "Z", "le dessin montre trans ce que l'étiquette appelle Z")

    def test_une_double_liaison_trans_reste_trans(self):
        etiquettes, dessin = self._accord(False)
        self.assertEqual(etiquettes, ["E"])
        self.assertEqual(dessin, "E")

    def test_l_autre_chemin_reste_juste_lui_aussi(self):
        """Les deux servent : le repli ne doit pas redevenir faux pendant qu'on regarde ailleurs."""
        etiquettes, dessin = self._accord(True, par_la_3d=False)
        self.assertEqual(etiquettes, [dessin])

    def test_la_stereochimie_entiere_est_assignee(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/chem/rdkit_bridge.py", "_heavy_with_3d_chirality")
        self.assertIn("AssignStereochemistryFrom3D", src,
                      "seuls les centres tétraédriques sont assignés ; les doubles liaisons non")


if __name__ == "__main__":
    unittest.main()
