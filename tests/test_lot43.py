# -*- coding: utf-8 -*-
"""Lot 43 — l'occlusion des orbitales, la divergence de la MD, et les figures QTAIM lisibles.

Trois signalements :

* « un atome de carbone qui a derrière lui l'orbitale apparaît comme transparent comme si il était
  dedans (alors qu'il ne l'est pas, il est loin devant) » ;
* « Particle coordinate is NaN », en production, après une minimisation et un équilibrage passés ;
* « il n'a fait qu'une figure (code 3221225477) », et la figure produite reste difficile à lire.
"""
import inspect
import math
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class UnAtomeDevantCacheCeQuiEstDerriere(unittest.TestCase):
    """Deux causes distinctes, qui se cumulaient."""

    def _vue(self):
        from PySide6.QtGui import QColor
        _app()
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255))
        v.set_molecule(rb.from_smiles("CCO"))
        return v

    def _faux_maillage(self, centre):
        tri = np.asarray(centre, np.float32)[None, None, :] + np.zeros((1, 3, 3), np.float32)
        return [{"tris": tri, "normals": np.zeros((1, 3, 3), np.float32),
                 "color": (1, 2, 3), "alpha": 200}]

    def test_les_atomes_entrent_dans_la_plage_de_profondeur(self):
        """CAUSE 1. La plage était tirée des seuls lobes : un atome plus proche que le lobe le plus
        proche tombait devant le plan avant, se faisait découper, et n'écrivait AUCUNE profondeur."""
        v = self._vue()
        xyz = np.asarray(v.mol.coords(), float)
        maillage = self._faux_maillage(xyz.mean(axis=0) + np.array([0, 0, -0.3]))
        occ = v._atom_occluders(600, 600, 0.0, 1.0)
        self.assertIsNotNone(occ)

        def decoupes(M):
            M = np.asarray(M, float).reshape(4, 4)
            n = 0
            for o in occ:
                q = M @ np.append(o[:3].astype(float), 1.0)
                if not (-1.0 <= q[2] / q[3] <= 1.0):
                    n += 1
            return n

        sans = decoupes(v._gpu_matrix(maillage, 600, 600)[0])
        avec = decoupes(v._gpu_matrix(maillage, 600, 600,
                                      extra=np.vstack([xyz - 0.4, xyz + 0.4]))[0])
        self.assertGreater(sans, 0, "le cas que décrit l'utilisateur doit bien exister")
        self.assertEqual(avec, 0, "aucun atome ne doit sortir de la plage une fois celle-ci élargie")

    def test_la_boite_des_atomes_est_bien_passee(self):
        src = (RACINE / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        i = src.index("mvp, z0, z1 = self._gpu_matrix(meshes, w, h")
        self.assertIn("extra=", src[i:i + 120], "le rendu doit transmettre la boîte des atomes")
        self.assertIn("p0 - r0", src[max(0, i - 700):i], "le RAYON compte, pas seulement le centre")

    def test_l_occulteur_est_une_sphere_et_non_un_disque(self):
        """CAUSE 2. Un disque plat posé à la profondeur du CENTRE laisse passer tout lobe situé dans
        la moitié avant de la boule : l'atome paraît transparent."""
        from lilian.ui import gl_lobes
        self.assertIn("gl_FragDepth", gl_lobes.OCC_FRAG_SPHERE)
        self.assertIn("sqrt(1.0 - d2)", gl_lobes.OCC_FRAG_SPHERE)
        self.assertIn("radm", gl_lobes.OCC_VERT, "le rayon en ångströms doit voyager jusqu'au nuanceur")
        # Le disque plat reste disponible : gl_FragDepth n'existe pas sur toutes les cartes.
        self.assertNotIn("gl_FragDepth", gl_lobes.OCC_FRAG)
        src = inspect.getsource(gl_lobes._draw_occluders)
        self.assertIn("OCC_FRAG_SPHERE", src)
        self.assertLess(src.index("OCC_FRAG_SPHERE"), src.index("(OCC_FRAG, False)"),
                        "on tente la sphère d'abord, le disque en repli")

    def test_le_rayon_en_angstroms_accompagne_chaque_atome(self):
        v = self._vue()
        occ = v._atom_occluders(600, 600, 0.0, 1.0)
        self.assertEqual(occ.shape[1], 5, "x, y, z, rayon en pixels, rayon en ångströms")
        self.assertTrue((occ[:, 4] > 0).all())
        self.assertTrue((occ[:, 4] < 3.0).all(), "un rayon de boule, pas une distance d'écran")

    def test_la_profondeur_ecrite_rejette_ce_qui_est_dans_la_boule(self):
        """On rejoue le calcul du nuanceur : c'est la propriété qui compte, pas sa rédaction."""
        v = self._vue()
        maillage = self._faux_maillage(np.asarray(v.mol.coords(), float).mean(axis=0))
        mvp, _z0, _z1 = v._gpu_matrix(maillage, 600, 600)
        occ = v._atom_occluders(600, 600, 0.0, 1.0)
        M = np.asarray(mvp, float).reshape(4, 4)
        g = M[2, :3]
        oeil = -g / np.linalg.norm(g)
        cen, rm = occ[0, :3].astype(float), float(occ[0, 4])

        def prof(p):
            q = M @ np.append(np.asarray(p, float), 1.0)
            return q[2] / q[3]

        plat, sphere = prof(cen), prof(cen + oeil * rm)
        dedans = prof(cen + oeil * rm * 0.6)          # dans la moitié avant de la boule
        devant = prof(cen + oeil * rm * 2.5)          # franchement devant
        self.assertLess(dedans, plat, "c'est bien le défaut décrit : le disque plat le laissait passer")
        self.assertGreater(dedans, sphere, "la sphère doit le rejeter")
        self.assertLess(devant, sphere, "ce qui est devant la boule doit rester visible")
        # Et la profondeur écrite rejoint le centre quand on va vers le bord du disque.
        for d, attendu in ((0.0, rm), (1.0, 0.0)):
            z = prof(cen + oeil * rm * math.sqrt(max(0.0, 1.0 - d * d)))
            self.assertAlmostEqual(z, prof(cen + oeil * attendu), places=9)


class LaMdDitQuiALache(unittest.TestCase):
    """« Particle coordinate is NaN » ne dit ni où ni pourquoi."""

    def _bloc(self, nom):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def %s(" % nom)
        return WORKER[i:WORKER.index("\ndef ", i + 10)]

    def test_la_surveillance_garde_le_dernier_etat_sain(self):
        b = self._bloc("run_steps")
        self.assertIn("pos_ok", b)
        self.assertIn("isfinite", b, "l'énergie cesse d'être finie un morceau avant le moteur")
        self.assertIn("expliquer_explosion", b)
        self.assertLess(b.index("sim.step(k)"), b.index("expliquer_explosion"))

    def test_le_diagnostic_nomme_atome_residu_et_voisin(self):
        b = self._bloc("expliquer_explosion")
        self.assertIn("getForces", b, "les forces du dernier état sain disent tout")
        self.assertIn("a.residue.name", b, "nommer l'atome sans son résidu ne sert à rien")
        self.assertIn("argmin", b, "le voisin le plus proche est la cause la plus fréquente")
        for cause in ("superposés", "SMILES", "pas de temps"):
            self.assertIn(cause, b, "les trois causes habituelles doivent être citées")

    def test_le_chauffage_est_progressif_et_retient_le_solute(self):
        b = self._bloc("chauffage_progressif")
        self.assertIn("CustomExternalForce", b, "les atomes lourds du soluté sont tenus")
        self.assertIn("removeForce", b, "et relâchés : une retenue oubliée fausserait la production")
        self.assertIn("setTemperature", b)
        self.assertIn("soft_start", b, "le chercheur décide : l'ancien départ direct reste accessible")

    def test_le_depart_brutal_a_disparu_des_deux_chemins(self):
        """Le réglage existe en un seul endroit, et les deux chemins — tout d'un coup et étape par
        étape — passent par lui."""
        from lilian.md.worker_src import WORKER
        self.assertEqual(WORKER.count("chauffage_progressif(sim, system)"), 2)
        from lilian.md.run import MdSettings
        s = MdSettings()
        self.assertTrue(s.soft_start)
        self.assertTrue(s.watch_blowup)

    def test_la_case_est_dans_la_fenetre(self):
        src = (RACINE / "lilian" / "ui" / "md_window.py").read_text(encoding="utf-8")
        self.assertIn("self.doux", src)
        self.assertIn("s.soft_start = bool(self.doux.isChecked())", src)


class LeGrapheQtaimSeLit(unittest.TestCase):
    """« il faudrait pouvoir afficher/masquer les trucs » et une légende qui ne cache rien."""

    def _cluster(self):
        xyz = np.array([[0., 0, 0], [1.5, 0, 0], [3.0, 0, 0], [4.5, 0, 0.3], [6.0, 0, 0]])
        return {"els": ["C", "H", "O", "N", "C"], "xyz": xyz,
                "is_ligand": np.array([True, True, False, False, False]),
                "labels": ["C1 LIG", "H2 LIG", "O SER12:A", "N SER12:A", "CA GLY13:A"]}

    def test_chaque_famille_a_son_interrupteur(self):
        from lilian.dock.qtaimmm_figs import GRAPH_DEFAUT, GRAPH_OPTIONS, options_graphe
        cles = [c for c, _n, _e, _k in GRAPH_OPTIONS]
        for attendu in ("bcp", "rcp", "ccp", "ncp", "contacts", "hbonds", "legende"):
            self.assertIn(attendu, cles)
        self.assertTrue(all(GRAPH_DEFAUT.values()), "tout est montré tant qu'on n'a rien décoché")
        o = options_graphe({"ncp": False, "inconnu": True})
        self.assertFalse(o["ncp"])
        self.assertNotIn("inconnu", o)
        self.assertTrue(o["bcp"], "une option partielle ne doit pas éteindre le reste")

    def test_le_site_est_en_vert_degrade_par_element(self):
        from lilian.dock.qtaimmm_figs import GREEN_EL

        def lum(el):
            r, v, b = GREEN_EL[el]
            return (r * 299 + v * 587 + b * 114) / 1000.0

        self.assertGreater(lum("H"), lum("C"), "l'hydrogène doit être le plus clair")
        self.assertGreater(lum("C"), lum("N"), "azote et oxygène sont les plus foncés")
        self.assertGreater(lum("N"), lum("O"))
        for r, v, b in GREEN_EL.values():
            self.assertGreater(v, r, "ce doit rester un vert")
            self.assertGreater(v, b)

    def test_la_legende_sort_du_cadre(self):
        from PySide6.QtGui import QImage
        _app()
        import os
        import tempfile
        from lilian.dock import qtaimmm_figs as F
        d = tempfile.mkdtemp()
        a = os.path.join(d, "avec.png")
        b = os.path.join(d, "sans.png")
        F.qtaim_graph(self._cluster(), [], [], a)
        F.qtaim_graph(self._cluster(), [], [], b, opts={"legende": False})
        self.assertEqual(QImage(a).width() - QImage(b).width(), 300,
                         "la légende occupe sa propre bande, elle ne recouvre pas le dessin")

    def test_les_options_changent_vraiment_l_image(self):
        import hashlib
        import os
        import tempfile
        _app()
        from lilian.dock import qtaimmm_figs as F
        d = tempfile.mkdtemp()
        sommes = set()
        for n, opts in enumerate(({}, {"residus": False}, {"lettres_site": False},
                                  {"squelette": False})):
            p = os.path.join(d, "g%d.png" % n)
            F.qtaim_graph(self._cluster(), [], [], p, opts=opts)
            sommes.add(hashlib.md5(open(p, "rb").read()).hexdigest())
        self.assertEqual(len(sommes), 4, "chaque interrupteur doit avoir un effet visible")


class LesFiguresSontProduitesParGroupes(unittest.TestCase):
    """« il n'a fait qu'une figure » : un arrêt emportait les quatre autres, pas encore commencées."""

    def test_trois_groupes_couvrent_toutes_les_figures(self):
        from lilian.dock.figs_worker import FIGURES, GROUPES
        couvert = [n for _g, noms in GROUPES for n in noms]
        self.assertEqual(sorted(couvert), sorted(FIGURES))
        self.assertEqual(len(couvert), len(set(couvert)), "aucune figure produite deux fois")
        self.assertEqual([g for g, _n in GROUPES][0], "graphe",
                         "la figure la moins chère passe en premier, donc elle passe toujours")
        cartes = dict(GROUPES)["cartes"]
        self.assertEqual(len(cartes), 3, "les trois cartes partagent leur grille, qui est la part chère")

    def test_chaque_groupe_a_son_processus(self):
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._figures)
        self.assertIn("in enumerate(GROUPES)", src)
        self.assertIn('"figures_job_%s.pkl" % nom_groupe', src, "un fichier par groupe")
        self.assertIn("continue", src, "la chute d'un groupe ne doit pas sortir de la boucle")

    def test_l_angle_et_les_options_voyagent_jusqu_a_la_figure(self):
        """L'angle et les réglages doivent arriver jusqu'au dessin.

        Le test vérifiait la forme littérale `opts=job.get("opts")`. Depuis que CHAQUE figure a ses
        propres réglages, ils passent par `ropt(nom)`, qui reprend l'ancien emplacement pour le
        graphe et lit `fig_opts` pour les autres. C'est l'intention qui est vérifiée ici, pas
        l'écriture.
        """
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        i = src.index('essai("graphe"')
        self.assertIn('plane=job.get("plane")', src[i:i + 260])
        self.assertIn("opts=", src[i:i + 260], "les réglages n'arrivent pas au graphe")
        # L'ancien emplacement reste lu : un travail enregistré avant doit garder ses réglages.
        self.assertIn('job.get("opts")', src)
        self.assertIn('job.get("fig_opts")', src)

    def test_chaque_figure_recoit_ses_propres_reglages(self):
        """Les huit autres figures n'en recevaient aucun : le bouton « personnaliser » ouvrait les
        réglages du graphe quelle que soit la figure affichée.

        La vérification portait sur une FENÊTRE DE 400 CARACTÈRES après chaque `essai(...)`, ce qui
        exigeait que les réglages soient écrits juste à côté de l'appel. Déplacer un appel dans une
        petite fonction — ce qu'a demandé la figure NCI, dont le garde-fou était fautif — cassait le
        test sans que rien n'ait changé pour l'utilisateur. On vérifie donc le fait lui-même :
        chaque figure a bien quelque part son `ropt("<nom>")`, où qu'il soit écrit.
        """
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        for nom in ("barres", "correlation", "nci", "surface", "densite", "laplacien",
                    "deformation"):
            self.assertIn('essai("%s"' % nom, src, "la figure « %s » n'est pas produite" % nom)
            self.assertIn('ropt("%s")' % nom, src,
                          "la figure « %s » ne reçoit pas ses réglages" % nom)


class LaVue3dDuGraphe(unittest.TestCase):
    """« ce serait possible une vue 3D du graphe QTAIM ? » — oui, sans toucher au moteur 3D."""

    def _tout(self):
        return {k: True for k in ("bcp", "rcp", "ccp", "ncp", "ligand", "site", "hydrogenes",
                                  "squelette", "contacts", "cp_interaction", "cp_ligand", "cp_site", "h_carbone_site", "residus")}

    def _job(self):
        class CP:
            def __init__(self, kind, pos):
                self.kind, self.pos = kind, pos
                self.rho, self.lap, self.v_pot, self.atoms = 0.01, 0.03, -0.004, []

        xyz = [[0., 0, 0], [1.5, 0, 0], [3.4, 0, 0], [4.9, 0, 0]]
        return {"cluster": {"els": ["C", "H", "O", "C"], "xyz": xyz,
                            "is_ligand": [True, True, False, False],
                            "labels": ["C1 LIG", "H2 LIG", "O SER12:A", "CA SER12:A"]},
                "cps": [CP("bcp", [2.4, 0, 0]), CP("rcp", [1.0, 0.5, 0]), CP("ccp", [2.0, 1.0, 0])],
                "iface": [{"i_lig": 1, "i_rec": 2, "cp": 0, "allure_liaison_H": True,
                           "distance": 1.9, "rho": 0.03, "E_espinosa_kcal": -4.0}]}

    def test_les_points_critiques_sont_des_atomes_fictifs_colores(self):
        from lilian.dock.qtaimmm_figs import CP_COLORS
        from lilian.ui.qtaim3d import molecule_du_graphe
        tout = dict(self._tout(), residus=False)
        m = molecule_du_graphe(self._job(), tout)
        fictifs = [a for a in m.atoms if a.el == "He"]
        self.assertEqual(len(fictifs), 3, "un pseudo-atome par point critique montré")
        self.assertIn(tuple(CP_COLORS["bcp"]), [tuple(a.col3) for a in fictifs])
        # Trois fois plus petits qu'un noyau : un point critique n'est pas un atome.
        from lilian.ui.qtaim3d import R_CP
        self.assertTrue(all(abs(a.r3 - R_CP) < 1e-9 for a in fictifs))
        self.assertLess(R_CP, 0.2)
        self.assertFalse(m.auto_h, "surtout pas de complétion automatique des hydrogènes ici")

    def test_chaque_case_retranche_ce_qu_elle_doit(self):
        from lilian.ui.qtaim3d import molecule_du_graphe
        job = self._job()
        tout = dict(self._tout(), residus=False)
        base = len(molecule_du_graphe(job, tout).atoms)
        for cle, perdus in (("rcp", 1), ("ccp", 1), ("hydrogenes", 1), ("site", 2)):
            o = dict(tout)
            o[cle] = False
            self.assertEqual(len(molecule_du_graphe(job, o).atoms), base - perdus,
                             "décocher « %s » doit retirer exactement ce qu'elle nomme" % cle)

    def test_le_contact_passe_par_son_point_critique(self):
        from lilian.ui.qtaim3d import molecule_du_graphe
        m = molecule_du_graphe(self._job(), dict(self._tout(), residus=False))
        he = {i for i, a in enumerate(m.atoms) if a.el == "He"}
        par_cp = [b for b in m.bonds if b.a in he or b.b in he]
        self.assertEqual(len(par_cp), 2, "le contact se dessine en deux segments, via son point")

    def test_l_angle_de_la_camera_donne_un_plan_orthonorme(self):
        from PySide6.QtGui import QColor
        _app()
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.qtaim3d import plan_depuis_camera
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255))
        v.set_molecule(rb.from_smiles("CCO"))
        pl = plan_depuis_camera(v.cam, np.zeros(3))
        for a in ("u", "v", "n"):
            self.assertAlmostEqual(float(np.linalg.norm(pl[a])), 1.0, places=6)
        self.assertAlmostEqual(float(pl["u"] @ pl["v"]), 0.0, places=6)
        self.assertLess(float(np.linalg.norm(np.cross(pl["u"], pl["v"]) - pl["n"])), 1e-6,
                        "repère direct : sinon la figure sortirait en miroir")

    def test_le_moteur_3d_n_est_pas_touche(self):
        """La vue 3D passe par une molécule ordinaire : rien de neuf dans le moteur."""
        src = (RACINE / "lilian" / "ui" / "qtaim3d.py").read_text(encoding="utf-8")
        self.assertIn("from lilian.ui.view3d import View3D", src)
        self.assertNotIn("set_meshes", src, "aucune surface ajoutée au moteur")
        self.assertIn("col3", src, "la couleur passe par l'attribut déjà prévu pour cela")


if __name__ == "__main__":
    unittest.main()
