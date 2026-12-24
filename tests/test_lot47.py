# -*- coding: utf-8 -*-
"""Lot 47 — la conduite pas à pas lançait la production dès la Préparation.

Ce lot est le premier où la dynamique moléculaire a pu être REPRODUITE : OpenMM a été installé dans
l'environnement de développement, et le protocole complet rejoué. Deux fautes sont apparues en une
seule exécution, et elles expliquent tous les « Particle coordinate is NaN » rapportés depuis une
semaine, y compris avec un pas de temps correct.
"""
import inspect
import pathlib
import unittest

RACINE = pathlib.Path(__file__).resolve().parents[1]


class LesEtapesNeLancentPasLaProduction(unittest.TestCase):
    """Cliquer « Préparation » lançait une production sur un système jamais minimisé."""

    def test_prep_et_minimize_s_arretent(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index('if st in ("prep", "minimize"):')
        bloc = WORKER[i:i + 400]
        self.assertIn("sys.exit(0)", bloc, "sans cela on tombe dans l'aiguillage par tâche")
        self.assertIn("marquer_etape(st)", bloc)
        # Et l'arrêt précède bien la branche « md », qui est la production.
        self.assertLess(i, WORKER.index('elif S["task"] == "md":'))

    def test_l_enchainement_des_etapes_est_verifie(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def verifier_enchainement")
        b = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn("manquantes", b)
        self.assertIn("Lance %s d'abord", b)
        self.assertIn("ORDRE", b)
        self.assertIn("verifier_enchainement(st)", WORKER)

    def test_l_ordre_des_etapes(self):
        """L'ordre d'une dynamique classique, et celui de chaque autre tâche.

        Il n'y avait qu'un ordre, celui de la MD. Un SMD y attendait donc une production qu'il ne
        fera jamais : les étapes propres à chaque tâche ont chacune leur enchaînement.
        """
        from lilian.md.worker_src import WORKER
        i = WORKER.index("ORDRES = {")
        bloc = WORKER[i:i + 420]
        self.assertIn('"prep", "minimize", "nvt", "npt", "production"', bloc)
        self.assertIn('"prep", "minimize", "nvt", "npt", "smd"', bloc)
        self.assertIn('"prep", "minimize", "nvt", "npt", "us", "wham"', bloc)

    def test_chaque_tache_offerte_a_son_ordre(self):
        """Une tâche sans ordre retomberait sur celui de la MD, donc sur une étape qui n'existe pas."""
        import re
        from lilian.md.run import ETAPES_PAR_TACHE
        from lilian.md.worker_src import WORKER
        i = WORKER.index("ORDRES = {")
        bloc = WORKER[i:WORKER.index("ORDRE = ORDRES", i)]
        for task in ETAPES_PAR_TACHE:
            self.assertIn('"%s": [' % task, bloc, "la tâche « %s » n'a pas d'ordre" % task)


class LeSystemeNEstConstruitQuUneFois(unittest.TestCase):
    """La solvatation ne pose pas le même nombre d'eaux deux fois : l'état ne se rechargeait plus."""

    def test_le_systeme_est_enregistre_puis_repris(self):
        from lilian.md.worker_src import WORKER
        self.assertIn('f.write(mm.XmlSerializer.serialize(system))', WORKER)
        self.assertIn('app.PDBFile.writeFile(modeller.topology, modeller.positions', WORKER)
        i = WORKER.index("def reprendre_systeme")
        b = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn("system.xml", b)
        self.assertIn("system_build.pdb", b)
        self.assertIn("aucune reconstruction", b)

    def test_la_reprise_a_lieu_pour_les_etapes_suivantes_seulement(self):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("repris = None if stage_of(S) in (None, \"prep\")")
        self.assertIn("reprendre_systeme()", WORKER[i:i + 200])
        self.assertIn("else:\n        modeller, system, ff, report, lig = build_system()",
                      WORKER[i:i + 400], "sans système enregistré, on reconstruit")


class LesHydrogenesSuiventLeurAtomeLourd(unittest.TestCase):
    """Un méthyle à deux hydrogènes, et un hydrogène seul au milieu de rien."""

    def _methyle(self):
        return [{"el": "C", "x": 0, "y": 0, "z": 0},
                {"el": "H", "x": 1.09, "y": 0, "z": 0},
                {"el": "H", "x": -0.36, "y": 1.03, "z": 0},
                {"el": "H", "x": -0.36, "y": -0.51, "z": 0.89},
                {"el": "C", "x": 1.54, "y": 0, "z": 1.2},
                {"el": "H", "x": 2.60, "y": 0, "z": 1.2}]

    def test_un_methyle_coupe_est_complete(self):
        from lilian.dock.qtaimmm import normaliser_hydrogenes
        self.assertEqual(normaliser_hydrogenes(self._methyle(), [0, 1]), [0, 1, 2, 3])

    def test_un_hydrogene_orphelin_est_retire(self):
        from lilian.dock.qtaimmm import normaliser_hydrogenes
        self.assertEqual(normaliser_hydrogenes(self._methyle(), [5]), [])

    def test_le_doublon_de_rebouchage_disparait(self):
        """La liaison C–H coupée était rebouchée par un hydrogène posé à 1,09 Å dans sa direction,
        c'est-à-dire là où se trouvait celui qu'on venait d'exclure."""
        import numpy as np

        from lilian.dock.qtaimmm import cap_cut_bonds, normaliser_hydrogenes
        at = self._methyle()
        idx = normaliser_hydrogenes(at, [0, 1])
        caps = cap_cut_bonds(at, idx)
        P = np.array([[a["x"], a["y"], a["z"]] for a in at], float)
        for c in caps:
            d = np.linalg.norm(P[idx] - np.array([c["x"], c["y"], c["z"]]), axis=1)
            self.assertGreater(float(d.min()), 0.3,
                               "un hydrogène de rebouchage ne doit pas tomber sur un atome retenu")

    def test_la_campagne_s_en_sert(self):
        src = (RACINE / "lilian" / "dock" / "qtaimmm_run.py").read_text(encoding="utf-8")
        self.assertIn("Q.normaliser_hydrogenes(rec_atoms, info[\"indices\"])", src)


class LeTableauDesPointsCritiques(unittest.TestCase):
    """« le tableau des CP est ultra important » : il lui manquait le sujet et l'ordre."""

    def test_les_colonnes(self):
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        self.assertIn('["", "n°", "type", "atomes", "ρ", "∇²ρ", "E (kcal/mol)"]', src)
        self.assertIn("QHeaderView.Stretch", src, "la colonne des atomes doit respirer")

    def test_les_familles_et_leur_ordre(self):
        from lilian.ui.qtaim3d import classer_cps

        class CP:
            def __init__(self, pos, rho, atoms):
                self.kind, self.pos, self.rho, self.atoms = "bcp", pos, rho, atoms
                self.lap, self.v_pot = 0.03, -0.004

        job = {"cluster": {"els": ["C", "H", "O", "C"],
                           "xyz": [[0., 0, 0], [1., 0, 0], [3., 0, 0], [4., 0, 0]],
                           "is_ligand": [True, True, False, False], "labels": []},
               "cps": [CP([0.5, 0, 0], 0.30, [0, 1]),      # interne au ligand
                       CP([3.5, 0, 0], 0.25, [2, 3]),      # interne au site
                       CP([2.0, 0, 0], 0.01, [1, 2])],     # contact
               "iface": [{"cp": 2, "i_lig": 1, "i_rec": 2}]}
        ordre = [(d["n"], d["famille"]) for d in classer_cps(job)]
        self.assertEqual(ordre[0], (2, "interaction"), "le contact passe en premier")
        self.assertEqual([f for _n, f in ordre], ["interaction", "ligand", "site"])

    def test_les_atomes_d_un_point_sont_nommes(self):
        import numpy as np

        from lilian.ui.qtaim3d import atomes_du_cp

        class CP:
            pos = [1.0, 0, 0]
            atoms = []

        P = np.array([[0., 0, 0], [2., 0, 0], [9., 0, 0]])
        self.assertEqual(atomes_du_cp(CP(), P, ["C", "O", "N"]), [0, 1])

    def test_chaque_point_a_sa_case(self):
        from lilian.ui import qtaim3d as Q
        src = inspect.getsource(Q.Graphe3D._case_changee)
        self.assertIn("self.caches.discard", src)
        self.assertIn("self.caches.add", src)
        self.assertIn("self._refaire()", src, "masquer un point doit redessiner la vue")

    def test_les_filtres_par_famille_existent(self):
        from lilian.ui import qtaim3d as Q
        src = inspect.getsource(Q.molecule_du_graphe)
        for cle in ("cp_site", "cp_interaction", "cp_ligand", "h_carbone_site"):
            self.assertIn('montre.get("%s"' % cle, src)


class LaVue3dEstLaVuePrincipale(unittest.TestCase):

    def test_le_panneau_est_un_widget(self):
        """Pour pouvoir être posé AUSSI dans l'onglet des images, et pas seulement dans une fenêtre."""
        from PySide6.QtWidgets import QWidget
        from lilian.ui.qtaim3d import FenetreGraphe3D, Graphe3D
        self.assertTrue(issubclass(Graphe3D, QWidget))
        from PySide6.QtWidgets import QDialog
        self.assertTrue(issubclass(FenetreGraphe3D, QDialog))

    def test_la_galerie_place_la_3d_en_premier(self):
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn('"Graphe QTAIM en 3D (interactif)"', src)
        self.assertIn('setData(Qt.UserRole, "::3d::")', src)
        self.assertIn("QStackedWidget()", src)
        i = src.index('self.list_figs.addItem("Graphe QTAIM en 3D')
        j = src.index("for key, path in figs.items():")
        self.assertLess(i, j, "la 3D doit être ajoutée AVANT les images, donc sélectionnée d'office")

    def test_les_cartes_acceptent_un_plan_impose(self):
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        self.assertIn('job.get("plane_impose")', src)
        from lilian.ui import qtaim3d as Q
        s = inspect.getsource(Q.refaire_cartes)
        self.assertIn('job["plane_impose"] = True', s)
        self.assertIn('["densite", "laplacien"]', s)


if __name__ == "__main__":
    unittest.main()
