"""Non-régressions du lot : stéréo en 2D, ligand co-cristallisé, ligand de la MD, chemins sans accent.

Chaque test porte le nom du défaut constaté, pas celui de la fonction corrigée : c'est le défaut qui ne
doit pas revenir, et la fonction peut très bien être réécrite entre-temps.
"""
import os
import unittest

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def poses_module(tree):
    """Noms posés au niveau du module : imports, constantes, fonctions et classes."""
    import ast
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            out.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(n.name)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            out |= {(a.asname or a.name).split(".")[0] for a in n.names}
    return out


def _pdb_with_ligand() -> str:
    """Un site minuscule avec une benzamidine en HETATM : écrit dans un fichier temporaire.

    Le ligand du cristal doit être un VRAI groupe reconnaissable — ni eau ni ion — sans quoi
    `choose_ligand` l'écarte et le test passerait pour une mauvaise raison.
    """
    import math
    import tempfile
    lines = []
    n = 0
    site = [("N", "SER", 10, "N", -2.0, 3.0, 0.0), ("CA", "SER", 10, "C", -1.0, 3.6, 0.9),
            ("C", "SER", 10, "C", -1.5, 4.8, 1.6), ("O", "SER", 10, "O", -2.6, 5.2, 1.4),
            ("CB", "SER", 10, "C", 0.2, 3.9, 0.3), ("OG", "SER", 10, "O", 0.9, 2.7, -0.1)]
    for name, resn, resi, el, x, y, z in site:
        n += 1
        lines.append("ATOM  %5d %-4s %3s A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                     % (n, name, resn, resi, x, y, z, el))
    # Cycle à six carbones (1,39 A de côté) + amidine : les liaisons se déduisent des distances.
    ring = [(math.cos(k * math.pi / 3) * 1.39, math.sin(k * math.pi / 3) * 1.39) for k in range(6)]
    het = [("C%d" % (k + 1), "C", x, y, 0.0) for k, (x, y) in enumerate(ring)]
    het += [("C7", "C", ring[0][0] + 1.49, ring[0][1], 0.0),
            ("N1", "N", ring[0][0] + 2.14, ring[0][1] + 1.10, 0.0),
            ("N2", "N", ring[0][0] + 2.14, ring[0][1] - 1.10, 0.0)]
    for name, el, x, y, z in het:
        n += 1
        lines.append("HETATM%5d %-4s %3s A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                     % (n, name, "BEN", 300, x, y, z, el))
    lines.append("END")
    f = tempfile.NamedTemporaryFile("w", suffix=".pdb", delete=False, encoding="utf-8")
    f.write("\n".join(lines) + "\n")
    f.close()
    return f.name


class StereoEn2D(unittest.TestCase):
    """« NameError: name '_drawn' is not defined » au clic sur Config."""

    def test_dessiner_la_stereo_ne_leve_rien(self):
        """`_drawn` était une variable LOCALE de paintEvent, lue depuis `_draw_stereo` comme si elle
        était globale. Le bouton Config plantait donc à la PREMIÈRE molécule chirale rencontrée."""
        _app()
        from PySide6.QtGui import QImage, QPainter

        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view2d import View2D
        v = View2D()
        v.resize(400, 300)
        v.set_molecule(rb.from_smiles("C[C@H](N)C(=O)O"))   # alanine : un centre défini
        v.show_stereo = True
        img = QImage(400, 300, QImage.Format_ARGB32)
        img.fill(0)
        p = QPainter(img)
        try:
            v._draw_stereo(p)                               # levait NameError
        finally:
            p.end()

    def test_aucune_fonction_ne_lit_un_nom_quelle_na_pas_pose(self):
        """La vérification porte sur les PORTÉES, pas sur les lignes : `drawn` est un nom local
        parfaitement légitime dans `paintEvent`, qui le pose ; il ne l'est pas ailleurs. Le défaut
        était exactement là — `_draw_stereo` lisait le nom posé par `paintEvent`."""
        import ast
        import builtins
        import pathlib

        from lilian.ui import view2d
        tree = ast.parse(pathlib.Path(view2d.__file__).read_text(encoding="utf-8"))
        FN = (ast.FunctionDef, ast.AsyncFunctionDef)
        toujours = set(dir(builtins)) | set(dir(view2d)) | {"self", "cls", "__class__"}

        def poses(fn):
            """Noms que cette portée met à disposition : affectations, arguments, def et class."""
            out = set()
            for n in ast.walk(fn):
                if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                    out.add(n.id)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    out.add(n.name)
                elif isinstance(n, ast.ExceptHandler) and n.name:
                    out.add(n.name)
                elif isinstance(n, (ast.Import, ast.ImportFrom)):
                    out |= {(a.asname or a.name).split(".")[0] for a in a_list(n)}
            a = fn.args
            out |= {x.arg for x in list(a.args) + list(a.posonlyargs) + list(a.kwonlyargs)}
            for x in (a.vararg, a.kwarg):
                if x is not None:
                    out.add(x.arg)
            return out

        def a_list(node):
            return node.names

        def visite(node, dispo):
            if isinstance(node, FN):
                dispo = dispo | poses(node)
                for enfant in ast.iter_child_nodes(node):
                    visite(enfant, dispo)
                return
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in dispo:
                    self.fail("« %s » lu ligne %d sans avoir été posé dans sa portée ni préfixé "
                              "par `self.`" % (node.id, node.lineno))
            for enfant in ast.iter_child_nodes(node):
                visite(enfant, dispo)

        visite(tree, toujours | poses_module(tree))


class LigandCoCristallise(unittest.TestCase):
    """« ajoute bouton ... masquer/afficher ligand co-cristallisé ... ajoute lui des liaisons »."""

    def _window(self):
        _app()
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        w = QtaimMmWindow(get_mol=lambda: rb.from_smiles("CCO"))
        w.ed_pdb.setText(_pdb_with_ligand())
        w._load_pdb()
        return w

    def test_le_ligand_arrive_avec_ses_liaisons(self):
        """Il était tracé en semis de pastilles : la forme était illisible."""
        w = self._window()
        xyz, els, bonds = w._colig()
        self.assertIsNotNone(xyz, "le ligand du cristal n'a pas été trouvé")
        self.assertEqual(len(els), len(xyz))
        self.assertTrue(bonds, "aucune liaison déduite : on retombe sur le semis de pastilles")
        for a, b in bonds:
            d = float(np.linalg.norm(xyz[a] - xyz[b]))
            self.assertTrue(0.4 < d < 1.95, "liaison de %.2f A hors des bornes covalentes" % d)

    def test_la_case_le_masque_vraiment(self):
        w = self._window()
        self.assertTrue(w.chk_colig.isChecked(), "montré par défaut")
        self.assertIsNotNone(w.view_prot.ligand)
        w.chk_colig.setChecked(False)
        self.assertIsNone(w.view_prot.ligand, "décocher doit retirer le ligand de la vue")
        w.chk_colig.setChecked(True)
        self.assertIsNotNone(w.view_prot.ligand, "recocher doit le remettre")

    def test_il_reste_hors_de_la_region_quantique(self):
        """Le masquer ne doit RIEN changer au calcul : c'est un repère visuel, pas une entrée."""
        w = self._window()
        n = len(w.receptor_atoms())
        w.chk_colig.setChecked(False)
        self.assertEqual(len(w.receptor_atoms()), n)


class RubanDesChaines(unittest.TestCase):
    """« on voit des trucs clairs entre les chaines c'est pas normal »."""

    def test_le_ruban_nest_pas_rempli(self):
        """Un QPainterPath est REMPLI si un pinceau est actif, et le pinceau restait celui de l'atome
        peint juste avant : le ruban se remplissait d'un aplat qui barrait l'espace entre les chaînes.
        On croyait à une densité de surface, c'était une fuite d'état du QPainter."""
        import pathlib

        from lilian.ui import cartoon
        src = pathlib.Path(cartoon.__file__).read_text(encoding="utf-8")
        i = src.index("drawPath")
        head = src[:i]
        self.assertIn("setBrush(Qt.NoBrush)", head,
                      "il faut couper le pinceau avant de tracer un chemin")
        self.assertGreater(head.rindex("setBrush(Qt.NoBrush)"), head.rindex("setBrush(") - 1)


class LigandDeLaDynamique(unittest.TestCase):
    """« le ligand détecté c'est n'importe quoi » : des symboles isolés alignés en colonne."""

    def test_la_molecule_reconstruite_est_reconnaissable(self):
        """Elle doit revenir avec ses ORDRES DE LIAISON et ses hydrogènes, comme dans l'éditeur 2D.

        Un PDB ne porte pas les ordres et n'a généralement aucun hydrogène : sans les deux, une
        benzamidine s'affichait en hexagone de simples traits, sans NH ni NH2 — bonne formule brute,
        molécule méconnaissable.
        """
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.md_window import _mol_from_atoms
        ref = rb.from_smiles("NC(=N)c1ccccc1")        # benzamidine : le ligand du 3PTB
        lourds = [{"el": a.el, "x": a.x, "y": a.y, "z": a.z} for a in ref.atoms if a.el != "H"]
        self.assertEqual(len(lourds), 9)
        m = _mol_from_atoms(lourds)
        self.assertIsNotNone(m)
        self.assertEqual(sum(1 for a in m.atoms if a.el != "H"), 9,
                         "les atomes lourds doivent tous être là")
        self.assertGreaterEqual(sum(1 for b in m.bonds if b.order == 2), 4,
                                "le cycle et l'amidine : au moins quatre doubles liaisons")
        self.assertTrue(any(a.el == "H" for a in m.atoms),
                        "sans hydrogènes, pas de NH2 à l'écran")
        self.assertEqual(rb.smiles(m), rb.smiles(ref), "ce n'est plus la même molécule")
        xs = [a.x for a in m.atoms]
        ys = [a.y for a in m.atoms]
        self.assertGreater(max(xs) - min(xs), 1.0, "tout est resté à l'origine du plan")
        self.assertGreater(max(ys) - min(ys), 1.0, "les atomes sont alignés en colonne")

    def test_les_hydrogenes_du_pdb_ne_sont_pas_repris_tels_quels(self):
        """Ceux du fichier sont écartés — ils manquent le plus souvent et sont mal placés quand ils
        sont là — puis recalculés d'après les valences."""
        from lilian.ui.md_window import _mol_from_atoms
        atomes = [{"el": "C", "x": 0.0, "y": 0.0, "z": 0.0},
                  {"el": "O", "x": 1.43, "y": 0.0, "z": 0.0},
                  {"el": "H", "x": -9.0, "y": -9.0, "z": 0.0}]      # un H absurde, loin de tout
        m = _mol_from_atoms(atomes)
        self.assertEqual([a.el for a in m.atoms if a.el != "H"], ["C", "O"])
        for a in m.atoms:
            self.assertFalse(abs(a.x + 9.0) < 0.01 and abs(a.y + 9.0) < 0.01,
                             "l'hydrogène du fichier a été repris tel quel")

    def test_une_liaison_longue_reste_simple(self):
        """La déduction se fait sur les LONGUEURS : un cyclohexane ne doit pas devenir un benzène."""
        from lilian.chem import bond_orders as BO
        from lilian.chem.molecule import Molecule
        import math
        m = Molecule()
        for k in range(6):                            # hexagone au pas de 1,53 Å : liaisons simples
            m.add_atom("C", x=math.cos(k * math.pi / 3) * 1.53, y=math.sin(k * math.pi / 3) * 1.53, z=0.0)
        BO.from_geometry(m)
        self.assertEqual(sorted(b.order for b in m.bonds), [1] * 6)
        n = Molecule()
        for k in range(6):                            # le même au pas de 1,39 Å : cycle aromatique
            n.add_atom("C", x=math.cos(k * math.pi / 3) * 1.39, y=math.sin(k * math.pi / 3) * 1.39, z=0.0)
        BO.from_geometry(n)
        self.assertEqual(sorted((b.order for b in n.bonds), reverse=True), [2, 2, 2, 1, 1, 1],
                         "un benzène kékulisé : trois doubles qui alternent")


class FenetreDeDynamique(unittest.TestCase):
    """« la fenetre MD doit de base être en grand écran et ... on voit pas les texte des réglages »."""

    def test_elle_souvre_en_grand(self):
        _app()
        from lilian.ui.md_window import MdWindow
        w = MdWindow(None, lambda *a, **k: None)
        self.assertTrue(w.isMaximized() or w.windowState() & 0x02,
                        "la fenêtre doit s'ouvrir agrandie")

    def test_les_libelles_gardent_leur_hauteur(self):
        """Les textes étaient rognés au passage en plein écran, et revenaient en changeant d'étape :
        la disposition n'était pas recalculée après l'agrandissement. On vérifie donc qu'aucun libellé
        n'est écrasé APRÈS un redimensionnement, sans changer d'étape."""
        _app()
        from PySide6.QtWidgets import QLabel
        from lilian.ui.md_window import MdWindow
        w = MdWindow(None, lambda *a, **k: None)
        w.resize(1600, 900)
        w.show()
        for key, page in w.pages.items():
            # La page de l'embranchement est une ZONE DÉFILANTE : sa disposition est portée par
            # le contenu qu'elle transporte, pas par elle-même. Le panneau des réglages a une
            # hauteur imposée par la poignée du journal, et sans défilement les paragraphes se
            # chevauchaient au lieu de se laisser faire défiler.
            porteur = page.widget() if hasattr(page, "widget") and page.widget() else page
            self.assertIsNotNone(porteur.layout(), "l'étape %s n'a pas de disposition" % key)
            for lab in page.findChildren(QLabel):
                if not lab.text().strip():
                    continue
                need = lab.fontMetrics().height()
                self.assertGreaterEqual(lab.height() + 1, need,
                                        "libellé rogné dans l'étape %s : « %s » (%d px pour %d)"
                                        % (key, lab.text()[:30], lab.height(), need))


class CheminsSansAccent(unittest.TestCase):
    """« File error: Bad output file C:\\...\\molécule dessinée\\dock_01\\ligand_input.sdf »."""

    def test_le_nom_de_dossier_est_translittere(self):
        from lilian.dock.qtaimmm_run import _slug
        self.assertEqual(_slug("molécule dessinée"), "molecule_dessinee")
        self.assertEqual(_slug("Ligand n°3 (essai)"), "Ligand_n_3_essai")
        self.assertEqual(_slug("  "), "molecule", "un nom vide doit retomber sur un nom par défaut")

    def test_tout_est_ascii_et_sans_espace(self):
        from lilian.dock.qtaimmm_run import _slug
        for name in ("àéîõü", "a b  c", "naïve/çà", "東京", "x" * 200):
            s = _slug(name)
            self.assertTrue(s.isascii(), name)
            self.assertNotIn(" ", s)
            self.assertTrue(s, "un nom vide casserait la création du dossier")


if __name__ == "__main__":
    unittest.main()
