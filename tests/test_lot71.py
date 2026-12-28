# -*- coding: utf-8 -*-
"""Lot 71 : chemins de réaction hors du processus, scan séquentiel continu, ligand MM-GBSA relié."""
import json
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _programme_worker(chemin, variable="WORKER"):
    """Rend le texte du programme embarqué, celui-là même qui part sur la machine de l'utilisateur."""
    src = (RACINE / chemin).read_text(encoding="utf-8")
    d = src.index("r'''", src.index(variable + " = ")) + 4
    return src[d:src.index("'''", d)]


class LeLigandRetrouveSesLiaisons(unittest.TestCase):
    """Un fichier PDB ne porte pas les liaisons d'un HETATM : sans elles, le MM-GBSA échouait."""

    def setUp(self):
        self.prog = _programme_worker("lilian/md/worker_src.py")

    def test_le_programme_repose_les_liaisons_du_ligand(self):
        # Le générateur SMIRNOFF reconnaît un résidu en comparant son GRAPHE. Un ligand relu depuis
        # un PDB arrive sans aucune liaison, donc sans graphe, d'où « Did not recognize residue UNK »
        # et l'échec répété du MM-GBSA. La fonction doit exister et être appelée avant createSystem.
        self.assertIn("def lier_ligand", self.prog)
        avant = self.prog.index("lier_ligand(pdb.topology)")
        apres = self.prog.index("createSystem", avant)
        self.assertLess(avant, apres, "les liaisons doivent être reposées AVANT createSystem")

    def test_les_liaisons_sont_posees_dans_le_bon_ordre_et_verifiees(self):
        """On rejoue la fonction sur une topologie factice : 0 liaison en entrée, toutes en sortie."""
        espace = {"__name__": "essai", "log": lambda s: None}
        # on n'exécute que la fonction, sans le reste du programme qui veut un job.json
        d = self.prog.index("    def lier_ligand(topologie):")
        f = self.prog.index("    def energies(", d)
        corps = "\n".join(l[4:] if l.startswith("    ") else l
                          for l in self.prog[d:f].splitlines())

        class Atome:
            def __init__(self, i, sym):
                self.index, self.element = i, type("E", (), {"symbol": sym})()

        class Residu:
            def __init__(self, nom, atomes):
                self.name, self._a = nom, atomes

            def atoms(self):
                return iter(self._a)

        class Topo:
            def __init__(self, res):
                self._r, self.liens = res, []

            def residues(self):
                return iter(self._r)

            def bonds(self):
                return iter(self.liens)

            def addBond(self, a, b):
                self.liens.append(type("B", (), {"atom1": a, "atom2": b})())

        symboles = ["C", "C", "O", "H", "H", "H"]
        atomes = [Atome(i, s) for i, s in enumerate(symboles)]
        topo = Topo([Residu("UNK", atomes)])
        liaisons = [(0, 1), (1, 2), (0, 3), (0, 4), (0, 5)]

        class Mol:
            n_atoms = len(symboles)
            atoms = [type("A", (), {"symbol": s})() for s in symboles]
            bonds = [type("B", (), {"atom1_index": a, "atom2_index": b})() for a, b in liaisons]

        espace.update({"lig_mol": Mol(), "lig_names": ["UNK"]})
        exec(compile(corps, "lier_ligand", "exec"), espace)
        self.assertEqual(len(topo.liens), 0)
        espace["lier_ligand"](topo)
        self.assertEqual(len(topo.liens), len(liaisons), "toutes les liaisons du ligand doivent être posées")
        posees = {(min(b.atom1.index, b.atom2.index), max(b.atom1.index, b.atom2.index))
                  for b in topo.liens}
        self.assertEqual(posees, set(liaisons))

        # Un ordre d'atomes qui ne correspond pas doit faire RENONCER, pas poser des liaisons fausses :
        # une liaison entre les mauvais atomes donnerait un ligand chimiquement faux sans rien signaler.
        topo2 = Topo([Residu("UNK", [Atome(i, s) for i, s in enumerate(["O", "C", "C", "H", "H", "H"])])])
        notes = []
        espace["log"] = notes.append
        espace["lier_ligand"](topo2)
        self.assertEqual(len(topo2.liens), 0)
        self.assertTrue(any("ordre des atomes" in n for n in notes))

    def test_l_echec_des_parametres_du_ligand_est_fatal_et_explicite(self):
        # Il n'était qu'écrit au journal : createSystem échouait juste après en accusant l'ABSENCE
        # de fichier de ligand, et l'utilisateur fournissait un SDF qui n'y changeait rien.
        i = self.prog.index("ligand_template_generator(lig_mol, {})")
        suite = self.prog[i:i + 700]
        self.assertIn("raise RuntimeError", suite)
        self.assertIn("will not change this", suite)

    def test_le_calcul_des_charges_a_un_recours_sans_boite_a_outils(self):
        # AM1-BCC demande AmberTools, absent sous Windows ; Gasteiger passait par le registre
        # d'OpenFF, dont l'enveloppe RDKit importe un paquet qui peut manquer. RDKit, lui, est
        # toujours là : le dernier recours doit l'appeler directement.
        self.assertIn("ComputeGasteigerCharges", self.prog)
        i = self.prog.index("ComputeGasteigerCharges")
        self.assertIn("mol.partial_charges =", self.prog[i:i + 1000])


class LesCheminsPartentDansLEnvironnementDesMoteurs(unittest.TestCase):
    """geomeTRIC n'est pas dans l'exécutable gelé : OptTS, IRC et NEB doivent sortir du processus."""

    def test_les_taches_n_importent_plus_geometric_dans_le_processus(self):
        src = (RACINE / "lilian/qm/tasks.py").read_text(encoding="utf-8")
        for nom in ("def xtb_optts", "def xtb_irc", "def xtb_neb"):
            d = src.index(nom)
            corps = src[d:src.index("\ndef ", d + 1)]
            self.assertIn("cheminrun", corps, "%s doit passer par le sous-processus" % nom)

    def test_le_programme_embarque_lit_le_resultat_comme_le_module_qui_marche(self):
        prog = _programme_worker("lilian/qm/cheminrun.py")
        # `Optimize` rend sa trajectoire dans `xyzs` ; il n'a pas d'attribut « X ».
        self.assertNotIn("opt.X", prog)
        self.assertIn("opt.xyzs", prog)
        # Sans `xyzout`, l'analyse des fréquences plante sur un None.
        self.assertIn("xyzout", prog)

    def test_le_programme_embarque_est_du_python_valide_et_autonome(self):
        prog = _programme_worker("lilian/qm/cheminrun.py")
        compile(prog, "cheminrun_worker", "exec")
        self.assertNotIn("from lilian", prog, "le programme doit être autonome")
        self.assertNotIn("import lilian", prog)


class LeScanSequentielEstContinu(unittest.TestCase):
    """La seconde branche part d'où la première s'est arrêtée, et non d'une valeur saisie."""

    def test_la_seconde_branche_repart_de_la_distance_atteinte(self):
        src = (RACINE / "lilian/qm/tasks.py").read_text(encoding="utf-8")
        d = src.index("def xtb_scan2d")
        corps = src[d:src.index("\ndef ", d + 1)]
        self.assertIn("depart_reel", corps)
        i = corps.index("if leg == 1:")
        self.assertIn("np.linalg.norm(cur[pa] - cur[pb])", corps[i:i + 1200])

    def test_l_interface_ne_demande_plus_la_distance_de_depart_du_couple_rouge(self):
        """Elle ne la demande PLUS EN SÉQUENTIEL — mais elle la demande en grille.

        La règle d'origine valait pour l'enchaînement de deux balayages : la seconde série y
        commence là où la première s'arrête, et une valeur saisie arracherait la molécule. En
        grille, les deux séries ne se suivent pas, elles se croisent : chaque point combine une
        valeur de chaque axe, et l'axe rouge doit être défini de bout en bout comme le bleu.
        L'affirmation « jamais » était donc trop large, et obligeait à subir un départ de 1,5 Å
        sans rapport avec la liaison explorée. On vérifie maintenant la distinction elle-même,
        sur le comportement et non sur le texte du source.
        """
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        app = QApplication.instance() or QApplication([])
        w = MainWindow()
        try:
            m = rb.from_smiles("CCO")
            rb.embed_3d_from_2d(m)
            w.set_current(m)
            w.show()
            app.processEvents()
            w.relaxed_scan()
            app.processEvents()
            c = w.calc
            c._set_scan_mode("seq")
            app.processEvents()
            self.assertFalse(c._depart_rouge.isVisibleTo(c),
                             "en séquentiel, le départ rouge est dicté par la série bleue")
            self.assertTrue(c._depart_rouge_note.isVisibleTo(c))
            c._set_scan_mode("grid")
            app.processEvents()
            self.assertTrue(c._depart_rouge.isVisibleTo(c),
                            "en grille, l'axe rouge doit être réglable de bout en bout")
        finally:
            w.a_des_modifications = lambda: False
            w.close()


if __name__ == "__main__":
    unittest.main()


class UnResultatSeRouvreEntierement(unittest.TestCase):
    """Le défaut le plus coûteux : un calcul intact sur le disque qui s'affiche vide."""

    @staticmethod
    def _panneau():
        from PySide6.QtWidgets import QApplication
        from lilian.ui.main_window import MainWindow
        QApplication.instance() or QApplication([])
        w = MainWindow()
        return w, w.calc

    @staticmethod
    def _resultat_scan(n=8, deux_branches=True):
        frames = [np.array([[0, 0, 0], [1.5 + 0.1 * k, 0, 0], [0, 2.5 - 0.1 * k, 0], [0, 0, 1.1]]).tolist()
                  for k in range(n)]
        d = {"kind": "scan", "frames": frames,
             "energies": [-40.0 - 0.001 * k for k in range(n)],
             "dists": [1.5 + 0.1 * k for k in range(n // 2)] + [2.5 - 0.1 * k for k in range(n // 2)],
             "elements": ["C", "C", "O", "H"], "converged": n, "failed": 0, "notes": []}
        if deux_branches:
            d["legs"] = [0] * (n // 2) + [1] * (n // 2)
            d["pairs"] = [(0, 1), (0, 2)]
        return d

    def _rouvrir(self, res):
        import json
        import tempfile
        from lilian.chem.molecule import Molecule
        w, c = self._panneau()
        self.addCleanup(w.close)
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "result.json").write_text(json.dumps(res), encoding="utf-8")
        w.set_current(Molecule())            # écran VIDE : c'est le cas qui échouait
        c.restore({"id": 1, "kind": "qm", "title": "scan", "folder": str(d),
                   "created": "2026-01-01 10:00", "code": "", "params": "{}", "summary": "{}"})
        return c

    def test_un_scan_a_deux_branches_se_rouvre_sans_ecran_vide(self):
        c = self._rouvrir(self._resultat_scan())
        rates = [l for l in c.logbox.toPlainText().splitlines() if "pas pu être affichée" in l]
        self.assertEqual(rates, [], "l'affichage ne doit plus s'arrêter en route")
        self.assertEqual(c.tabs.tabText(c.tabs.currentIndex()), "Scan",
                         "la page du scan doit s'ouvrir d'elle-même")
        self.assertEqual(len(c.scan_frames), 8)
        self.assertTrue(c.scan_smooth, "l'animation doit être prête")
        self.assertIn("images", c.scan_info.text(),
                      "le résumé du scan ne doit pas être remplacé par l'invite de départ")

    def test_les_geometries_relues_sont_des_tableaux(self):
        """Un JSON rend des listes ; tout le panneau les traite comme des tableaux numpy."""
        from lilian.ui import relire
        res = self._resultat_scan()
        self.assertIsInstance(res["frames"][0], list)
        relire.rebatir_objets(res)
        self.assertIsInstance(res["frames"][0], np.ndarray)
        # Le symptôme exact : l'interpolation de l'animation multipliait une liste par un flottant.
        from lilian.ui.calc_panel import CalcPanel
        lisse = CalcPanel._interpolate(res["frames"], 4)
        self.assertGreater(len(lisse), len(res["frames"]))

    def test_les_etiquettes_des_branches_ne_dependent_pas_de_l_ecran(self):
        c = self._rouvrir(self._resultat_scan())
        self.assertEqual(len(c.scan_plot.leg_labels), 2)
        for e in c.scan_plot.leg_labels:
            self.assertRegex(e, r"\d")       # les numéros d'atomes viennent du résultat lui-même

    def test_l_animation_reprend_ou_elle_s_est_arretee(self):
        c = self._rouvrir(self._resultat_scan())
        c._scan_pick(5)
        c._scan_play()
        self.addCleanup(c._scan_stop_play)
        self.assertTrue(c._play_timer.isActive())
        self.assertGreaterEqual(c._play_seq[c._play_i][1], 5,
                                "relancer après une pause ne doit pas revenir au début")


class LeNomDUnResultatEstEntierementModifiable(unittest.TestCase):
    """« DFT · xtb scan … » : le mot de tête venait du genre, hors d'atteinte du renommage."""

    def test_un_titre_choisi_remplace_le_genre(self):
        import tempfile
        from lilian.project2 import LilianProject
        d = pathlib.Path(tempfile.mkdtemp())
        p = LilianProject.create(str(d / "essai.lilian"), "essai")
        self.addCleanup(p.close)
        sid = p.add_session("s1")
        rid = p.add_result(sid, "qm", "xtb scan C1-C2", {}, {}, "", "")
        ligne = next(x for x in p.results(sid) if x["id"] == rid)
        self.assertFalse(ligne["titre_choisi"])
        p.rename_result(rid, "Chemin de réaction maison")
        ligne = next(x for x in p.results(sid) if x["id"] == rid)
        self.assertTrue(ligne["titre_choisi"], "la liste doit alors cesser de préfixer le genre")
        self.assertEqual(ligne["title"], "Chemin de réaction maison")
        # Un nouveau passage du moteur ne doit pas reprendre la main sur le nom choisi.
        p.maj_result(rid, "xtb scan C1-C2", {}, {}, "", "")
        self.assertEqual(next(x for x in p.results(sid) if x["id"] == rid)["title"],
                         "Chemin de réaction maison")


class LeSensDuZoomEstUnique(unittest.TestCase):
    """Sept vues, sept conventions : inverser « le » sens n'était pas une opération possible."""

    def test_toutes_les_vues_passent_par_le_point_unique(self):
        for nom in ("pes_views", "cartoon", "view3d", "view2d", "qtaimmm_window", "cartes",
                    "blueprint"):
            src = (RACINE / "lilian" / "ui" / ("%s.py" % nom)).read_text(encoding="utf-8")
            d = src.index("def wheelEvent")
            corps = src[d:d + 1400]
            self.assertIn("delta_zoom", corps, "%s doit passer par lilian.ui.zoom" % nom)

    def test_le_signe_suit_le_reglage(self):
        from PySide6.QtCore import QPointF, QPoint, Qt
        from PySide6.QtGui import QWheelEvent
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from lilian.ui import zoom
        avant = zoom.inverse()
        self.addCleanup(zoom.poser, avant)
        ev = QWheelEvent(QPointF(0, 0), QPointF(0, 0), QPoint(0, 0), QPoint(0, -120),
                         Qt.NoButton, Qt.NoModifier, Qt.ScrollUpdate, False)
        zoom.poser(True)
        self.assertGreater(zoom.delta_zoom(ev), 0, "deux doigts vers le haut doivent agrandir")
        zoom.poser(False)
        self.assertLess(zoom.delta_zoom(ev), 0)

    def test_la_vue_blueprint_n_inverse_plus_deux_fois(self):
        src = (RACINE / "lilian/ui/blueprint.py").read_text(encoding="utf-8")
        d = src.index("def wheelEvent")
        corps = src[d:d + 1400]
        self.assertNotIn("if self.invert_zoom:", corps,
                         "l'inversion locale annulerait celle du point de passage")


class LesDerivesDeMdRendentLeMemeResultat(unittest.TestCase):
    """US, SMD et PMF écrivaient leurs fichiers sans jamais les déclarer."""

    def test_le_programme_declare_trajectoire_et_structure_finale(self):
        prog = _programme_worker("lilian/md/worker_src.py")
        d = prog.index('elif S["task"] in ("smd", "us", "pmf"):')
        corps = prog[d:prog.index('        raise RuntimeError("tâche inconnue', d)]
        self.assertIn('res["trajectory"]', corps)
        self.assertIn('res["topology"]', corps)
        self.assertIn('final.pdb', corps)
        self.assertIn('analyser(', corps)
