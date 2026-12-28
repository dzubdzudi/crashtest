"""Lot 79 — départ libre de la série rouge en grille, graphe fusionné à bandes, copier-coller 3D,
et appariement automatique des atomes du NEB.

Le fil commun de ce lot est qu'une contrainte juste dans un cas était imposée dans tous : le
départ de la seconde série est dicté par la première en séquentiel mais pas en grille, et l'ordre
des atomes d'une bande élastique doit correspondre, sans que ce soit à l'utilisateur de le
produire à la main dans un éditeur qui ne le permet pas.
"""
import os
import random
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class BaseQt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def fenetre(self, smiles="CCO"):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        m = rb.from_smiles(smiles)
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.show()
        self.app.processEvents()
        w.a_des_modifications = lambda: False
        return w


class DepartLibreEnGrille(BaseQt):
    """La série rouge a son propre départ en grille, pas en séquentiel."""

    def test_le_champ_apparait_seulement_en_grille(self):
        w = self.fenetre()
        try:
            c = w.calc
            w.relaxed_scan()
            self.app.processEvents()
            attendu = {"simple": False, "seq": False, "grid": True}
            for mode, visible in attendu.items():
                c._set_scan_mode(mode)
                self.app.processEvents()
                self.assertEqual(c._depart_rouge.isVisibleTo(c), visible,
                                 "mode %s : champ de départ rouge mal affiché" % mode)
        finally:
            w.close()

    def test_la_mention_de_continuite_remplace_le_champ_en_sequentiel(self):
        """En séquentiel, la seconde série part là où la première s'arrête : on le dit."""
        w = self.fenetre()
        try:
            c = w.calc
            w.relaxed_scan()
            self.app.processEvents()
            c._set_scan_mode("seq")
            self.app.processEvents()
            self.assertTrue(c._depart_rouge_note.isVisibleTo(c))
            c._set_scan_mode("grid")
            self.app.processEvents()
            self.assertFalse(c._depart_rouge_note.isVisibleTo(c))
        finally:
            w.close()

    def test_le_depart_saisi_est_celui_qui_part_au_calcul(self):
        """Afficher le champ ne sert à rien s'il n'est pas lu."""
        w = self.fenetre()
        try:
            c = w.calc
            w.relaxed_scan()
            self.app.processEvents()
            c._set_scan_mode("grid")
            c.scan_legs[1]["from"].setValue(1.9)
            c.scan_legs[1]["to"].setValue(3.1)
            c.scan_legs[1]["n"].setValue(5)
            self.app.processEvents()
            serie = c.scan_targets()[1]
            self.assertAlmostEqual(serie[0], 1.9, places=6)
            self.assertAlmostEqual(serie[-1], 3.1, places=6)
            self.assertEqual(len(serie), 5)
        finally:
            w.close()

    def test_designer_les_atomes_ne_replie_pas_la_configuration(self):
        """C'est au moment de remplir les distances qu'on en a le plus besoin."""
        w = self.fenetre()
        try:
            c = w.calc
            c._give_room_to_results(force=True, pour_lecture=True)
            self.app.processEvents()
            lecture = c.split.sizes()
            c._give_room_to_results(force=True, pour_configuration=True)
            self.app.processEvents()
            config = c.split.sizes()
            self.assertGreaterEqual(config[0], lecture[0],
                                    "la configuration a moins de place en configurant qu'en lisant")
        finally:
            w.close()


class GrapheFusionne(BaseQt):
    """Les deux séries en un seul graphe, avec une bande par liaison."""

    def _trace(self, fusionner):
        import math
        from lilian.ui.calc_panel import ScanWidget
        g = ScanWidget()
        g.resize(900, 420)
        d = [1.5 + 0.05 * i for i in range(30)] + [1.1 + 0.03 * i for i in range(20)]
        e = ([0.0] + [12.0 * math.sin(i / 9.0) + i * 0.8 for i in range(29)]
             + [25.0 + 9.0 * math.sin(i / 6.0) for i in range(20)])
        g.set_data(d, e, None, [0] * 30 + [1] * 20, ["C1-C2", "C2-O3"])
        g.fusionner = fusionner
        return g

    def test_deux_panneaux_par_defaut(self):
        g = self._trace(False)
        self.assertEqual(len(g._rects(900, 420)), 2)

    def test_un_seul_panneau_une_fois_fusionne(self):
        g = self._trace(True)
        rects = g._rects(900, 420)
        self.assertEqual(len(rects), 1)
        a, b, _r = rects[0]
        self.assertEqual((a, b), (0, 49), "le panneau unique doit couvrir les deux séries")

    def test_l_abscisse_devient_le_rang(self):
        """Deux liaisons différentes n'ont pas d'axe de distances commun."""
        g = self._trace(True)
        x0, _y0 = g._pt(0, 900, 420)
        x_mid, _ = g._pt(25, 900, 420)
        x_fin, _ = g._pt(49, 900, 420)
        self.assertLess(x0, x_mid)
        self.assertLess(x_mid, x_fin)
        # Le rang est régulier : l'écart entre deux images voisines ne dépend pas de la distance.
        pas = [g._pt(k + 1, 900, 420)[0] - g._pt(k, 900, 420)[0] for k in range(0, 48)]
        self.assertLess(max(pas) - min(pas), 1e-6)

    def test_la_courbe_reste_continue_en_energie(self):
        """La dernière image de la série bleue et la première de la rouge se suivent."""
        g = self._trace(True)
        _x, y_fin_bleu = g._pt(29, 900, 420)
        _x2, y_debut_rouge = g._pt(30, 900, 420)
        self.assertLess(abs(y_fin_bleu - y_debut_rouge), 60.0)

    def test_le_dessin_fusionne_ne_leve_rien(self):
        from PySide6.QtGui import QImage, QPainter
        for fusionner in (False, True):
            g = self._trace(fusionner)
            img = QImage(900, 420, QImage.Format_ARGB32)
            p = QPainter(img)
            try:
                g.draw(p, 900, 420)
            finally:
                p.end()

    def test_la_bascule_suit_la_case(self):
        w = self.fenetre()
        try:
            c = w.calc
            c.chk_fusion.setChecked(True)
            self.app.processEvents()
            self.assertTrue(c.scan_plot.fusionner)
            c.chk_fusion.setChecked(False)
            self.app.processEvents()
            self.assertFalse(c.scan_plot.fusionner)
        finally:
            w.close()


class CopierColler3D(BaseQt):
    """Copier une sélection et la coller, y compris dans un autre volet."""

    def test_copier_puis_coller_ajoute_le_morceau(self):
        w = self.fenetre()
        try:
            v = w.view3d
            n0 = len(v.mol.atoms)
            v.selected = {0, 1}
            self.assertEqual(v.copier_selection(), 2)
            self.assertEqual(v.coller(), 2)
            self.assertEqual(len(v.mol.atoms), n0 + 2)
        finally:
            w.close()

    def test_le_morceau_colle_devient_la_selection(self):
        w = self.fenetre()
        try:
            v = w.view3d
            n0 = len(v.mol.atoms)
            v.selected = {0, 1}
            v.copier_selection()
            v.coller()
            self.assertEqual(sorted(v.selected), list(range(n0, n0 + 2)))
        finally:
            w.close()

    def test_le_morceau_est_ecarte_de_l_original(self):
        """Collé au même endroit, il se superposerait et paraîtrait n'avoir rien fait."""
        w = self.fenetre()
        try:
            v = w.view3d
            v.selected = {0, 1}
            v.copier_selection()
            v.coller()
            self.assertGreater(abs(v.mol.atoms[-1].x - v.mol.atoms[1].x), 1.0)
        finally:
            w.close()

    def test_les_liaisons_internes_suivent(self):
        w = self.fenetre()
        try:
            v = w.view3d
            n0 = len(v.mol.atoms)
            v.selected = {0, 1}
            v.copier_selection()
            v.coller()
            self.assertTrue(any(b.a >= n0 and b.b >= n0 for b in v.mol.bonds))
        finally:
            w.close()

    def test_sans_selection_toute_la_molecule_est_copiee(self):
        w = self.fenetre()
        try:
            v = w.view3d
            v.selected = set()
            self.assertEqual(v.copier_selection(), len(v.mol.atoms))
        finally:
            w.close()

    def test_le_presse_papiers_traverse_les_vues(self):
        """C'EST L'USAGE ATTENDU : copier dans le dessin principal, coller dans un volet NEB."""
        w = self.fenetre()
        try:
            w.view3d.selected = {0, 1}
            w.view3d.copier_selection()
            f = w.open_neb()
            self.app.processEvents()
            volets = [x for x in f.findChildren(object) if hasattr(x, "remplie")]
            avant = len(volets[0].mol.atoms)
            volets[0].vue.coller()
            self.app.processEvents()
            self.assertEqual(len(volets[0].mol.atoms), avant + 2)
            self.assertTrue(volets[0].remplie())
        finally:
            w.close()

    def test_coller_sans_rien_copie_ne_casse_rien(self):
        from lilian.ui.view3d import View3D
        w = self.fenetre()
        try:
            View3D.presse_papiers = None
            n0 = len(w.view3d.mol.atoms)
            self.assertEqual(w.view3d.coller(), 0)
            self.assertEqual(len(w.view3d.mol.atoms), n0)
        finally:
            w.close()


class AppariementDesAtomesNeb(unittest.TestCase):
    """Deux structures dessinées séparément n'ont pas le même ordre d'atomes : on le règle."""

    def _molecules(self, graine=5, deformation=0.25):
        import copy
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.neb_panel import reordonner
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        a, b = copy.deepcopy(m), copy.deepcopy(m)
        for at in b.atoms:
            at.x += deformation
        perm = list(range(len(b.atoms)))
        random.Random(graine).shuffle(perm)
        reordonner(b, perm)
        return a, b

    def test_l_ordre_melange_est_retabli(self):
        from lilian.ui.neb_panel import apparier, reordonner
        a, b = self._molecules()
        self.assertNotEqual([x.el for x in a.atoms], [x.el for x in b.atoms])
        ordre = apparier(a, b)
        self.assertIsNotNone(ordre)
        reordonner(b, ordre)
        self.assertEqual([x.el for x in a.atoms], [x.el for x in b.atoms])

    def test_chaque_atome_retrouve_son_homologue(self):
        """L'ordre juste ne suffit pas : il faut le BON atome en face de chacun.

        La déformation imposée est connue ; si l'appariement est correct, l'écart entre atomes
        appariés vaut exactement cette déformation. Un appariement qui se contenterait de ranger
        les éléments donnerait des écarts bien plus grands.
        """
        from lilian.ui.neb_panel import apparier, reordonner
        a, b = self._molecules(deformation=0.25)
        reordonner(b, apparier(a, b))
        A = np.array([[x.x, x.y, x.z] for x in a.atoms])
        B = np.array([[x.x, x.y, x.z] for x in b.atoms])
        self.assertAlmostEqual(float(np.abs(A - B).max()), 0.25, places=6)

    def test_une_composition_differente_est_refusee(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.neb_panel import apparier
        a, _b = self._molecules()
        autre = rb.from_smiles("CC")
        rb.embed_3d_from_2d(autre)
        self.assertIsNone(apparier(a, autre))

    def test_des_tailles_differentes_sont_refusees(self):
        import copy
        from lilian.ui.neb_panel import apparier
        a, b = self._molecules()
        c = copy.deepcopy(b)
        c.atoms.pop()
        self.assertIsNone(apparier(a, c))

    def test_le_reordonnancement_suit_les_liaisons(self):
        from lilian.ui.neb_panel import apparier, reordonner
        a, b = self._molecules()
        avant = sorted(tuple(sorted((b.atoms[x.a].el, b.atoms[x.b].el))) for x in b.bonds)
        reordonner(b, apparier(a, b))
        apres = sorted(tuple(sorted((b.atoms[x.a].el, b.atoms[x.b].el))) for x in b.bonds)
        self.assertEqual(avant, apres, "les liaisons ne désignent plus les mêmes atomes")

    def test_un_ordre_deja_bon_n_est_pas_change(self):
        import copy
        from lilian.ui.neb_panel import apparier
        from lilian.chem import rdkit_bridge as rb
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        b = copy.deepcopy(m)
        self.assertEqual(apparier(m, b), list(range(len(m.atoms))))


class LeNebAccepteDeuxDessinsSepares(BaseQt):
    """Bout à bout : la validation ne doit plus renvoyer l'utilisateur à son dessin."""

    def test_la_bande_part_malgre_des_ordres_differents(self):
        import copy
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.neb_panel import reordonner
        w = self.fenetre()
        try:
            f = w.open_neb()
            self.app.processEvents()
            volets = [x for x in f.findChildren(object) if hasattr(x, "remplie")]
            m = rb.from_smiles("CCO")
            rb.embed_3d_from_2d(m)
            volets[0].poser(copy.deepcopy(m), "essai")
            arrivee = copy.deepcopy(m)
            for at in arrivee.atoms:
                at.x += 0.3
            perm = list(range(len(arrivee.atoms)))
            random.Random(3).shuffle(perm)
            reordonner(arrivee, perm)
            volets[1].poser(arrivee, "essai")
            self.app.processEvents()
            panneau = getattr(f, "panneau", f)
            probleme = panneau._probleme() or ""
            self.assertEqual(probleme, "", "la bande refuse encore : %s" % probleme)
        finally:
            w.close()

    def test_deux_molecules_differentes_sont_toujours_refusees(self):
        """L'appariement ne doit pas masquer une vraie erreur."""
        import copy
        from lilian.chem import rdkit_bridge as rb
        w = self.fenetre()
        try:
            f = w.open_neb()
            self.app.processEvents()
            volets = [x for x in f.findChildren(object) if hasattr(x, "remplie")]
            a = rb.from_smiles("CCO")
            rb.embed_3d_from_2d(a)
            b = rb.from_smiles("CCC")
            rb.embed_3d_from_2d(b)
            volets[0].poser(copy.deepcopy(a), "essai")
            volets[1].poser(copy.deepcopy(b), "essai")
            self.app.processEvents()
            panneau = getattr(f, "panneau", f)
            self.assertNotEqual(panneau._probleme() or "", "")
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
