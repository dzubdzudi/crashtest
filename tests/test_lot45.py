# -*- coding: utf-8 -*-
"""Lot 45 — hydrogènes du site, vue 3D utilisable, allocations plafonnées.

Le point le plus important de ce lot n'est pas un défaut d'affichage : la région quantique était
découpée dans le fichier cristallographique BRUT, qui ne contient aucun hydrogène. Une analyse QTAIM
d'une interface protéine–ligand sans les hydrogènes du site ne décrit pas les liaisons hydrogène,
c'est-à-dire l'essentiel de ce qu'elle prétend mesurer.
"""
import inspect
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LaRegionQmEstDecoupeeDansLeRecepteurProtone(unittest.TestCase):

    def test_le_recepteur_protone_remplace_le_fichier_brut(self):
        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._adopter_recepteur_protone)
        self.assertIn("receptor_fixed.pdb", src, "le docking l'a déjà protoné : inutile de recommencer")
        # L'attribut s'appelle `rec` : le lot 46 a corrigé le nom, écrit ici de mémoire.
        self.assertIn("self.rec = atomes", src)
        self.assertIn("_recepteur_protone", src, "une seule fois : la cible ne change pas")

    def test_le_remplacement_a_lieu_apres_le_docking(self):
        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._one_molecule)
        self.assertIn("self._adopter_recepteur_protone(folder)", src)
        self.assertLess(src.index("got = self.dock("), src.index("_adopter_recepteur_protone"))

    def test_le_ph_est_un_reglage_et_atteint_le_moteur(self):
        from lilian.dock.qtaimmm import Settings as S
        self.assertAlmostEqual(S().ph, 7.4, places=3)
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn('"ph": float(getattr(s, "ph", 7.4))', src, "le pH doit descendre jusqu'au docking")
        self.assertIn("s.ph = float(self.sp_ph.value())", src)
        self.assertIn('rf.addRow("pH de protonation", self.sp_ph)', src)

    def test_le_compte_d_hydrogenes_est_annonce(self):
        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._adopter_recepteur_protone)
        self.assertIn("hydrogènes contre", src, "dire combien on en gagne, sinon personne ne le voit")


class CPFactice:
    """Un point critique minimal. Défini au niveau du module : une classe locale ne se sérialise pas,
    et le travail de figures passe par un fichier pickle."""

    def __init__(self, kind, pos, rho, lap, v):
        self.kind, self.pos, self.rho, self.lap, self.v_pot = kind, pos, rho, lap, v


class LaVue3dNeBougePlusSousLesDoigts(unittest.TestCase):

    def _job(self):
        CP = CPFactice
        return {"cluster": {"els": ["C", "H", "O", "C", "N"],
                            "xyz": [[0., 0, 0], [1., 0, 0], [3., 0, 0], [4., 0, 0], [9., 0, 0]],
                            "is_ligand": [True, True, False, False, False],
                            "labels": ["C1 LIG", "H2 LIG", "O SER12:A", "CA SER12:A", "NZ LYS40:B"]},
                "cps": [CP("bcp", [0.5, 0, 0], 0.25, -0.6, -0.5),
                        CP("bcp", [2.0, 0, 0], 0.01, 0.03, -0.004)],
                "iface": [{"i_lig": 1, "i_rec": 2, "cp": 1, "allure_liaison_H": True,
                           "distance": 1.9, "rho": 0.01, "E_espinosa_kcal": -1.2}]}

    def test_cocher_une_case_ne_recadre_pas(self):
        _app()
        from lilian.ui.qtaim3d import Graphe3D
        src = inspect.getsource(Graphe3D._refaire)
        self.assertIn("cam.zoom, cam.pan = garde[1]", src)
        self.assertIn("_vu_une_fois", src, "le premier affichage, lui, doit bien cadrer")
        self.assertLess(src.index("garde = ("), src.index("self.vue.set_molecule(m)"),
                        "la caméra doit être sauvée AVANT d'être écrasée")

    def test_la_projection_emploie_le_centre_et_non_la_taille(self):
        """`Camera.project` attend le centre : lui donner la largeur plaçait tout hors du cadre, et
        aucune étiquette n'apparaissait."""
        from lilian.ui.qtaim3d import Etiquettes
        src = inspect.getsource(Etiquettes._ecran)
        self.assertIn("self.vue.width() / 2.0", src)
        self.assertIn("self.vue.height() / 2.0", src)

    def test_les_numeros_de_points_critiques_s_affichent_et_se_masquent(self):
        _app()
        from lilian.ui.qtaim3d import molecule_du_graphe
        tout = {k: True for k in ("bcp", "rcp", "ccp", "ncp", "ligand", "site", "hydrogenes",
                                  "squelette", "contacts", "cp_interaction", "cp_ligand", "cp_site", "h_carbone_site", "residus")}
        m = molecule_du_graphe(self._job(), tout)
        self.assertEqual([n for n, _p, _c in m.numeros], [1, 2])
        sans = molecule_du_graphe(self._job(), dict(tout, bcp=False))
        self.assertEqual(sans.numeros, [], "masquer la famille doit masquer ses numéros")

    def test_le_tableau_donne_les_grandeurs_du_point(self):
        _app()
        import tempfile

        from lilian.ui import qtaim3d as Q
        d = tempfile.mkdtemp()
        import pickle
        with open(pathlib.Path(d) / "figures_job_graphe.pkl", "wb") as f:
            pickle.dump(self._job(), f, protocol=4)
        g = Q.Graphe3D(None, d)
        for cle in ("cp_site", "cp_ligand", "cp_interaction"):
            g.cases[cle].setChecked(True)      # ce test veut voir TOUTES les familles
        g._remplir_table()
        self.assertEqual(g.table.rowCount(), 2)
        # LE CONTACT LIGAND–SITE PASSE EN PREMIER : un tableau de deux cents lignes dont les quatre
        # utiles sont au milieu ne se lit pas.
        self.assertEqual(g.table.item(0, 1).text(), "2")
        self.assertEqual(g.table.item(0, 2).text(), "bcp")
        self.assertIn("H", g.table.item(0, 3).text(), "la colonne des atomes nomme le sujet")
        # L'énergie est donnée pour TOUS : la formule d'Espinosa s'applique à tout point de liaison,
        # c'est son interprétation comme énergie d'interaction qui est réservée aux contacts.
        self.assertNotEqual(g.table.item(0, 6).text(), "")
        self.assertNotEqual(g.table.item(1, 6).text(), "")

    def test_la_pastille_est_posee_sur_le_carbone_alpha(self):
        """Une chaîne latérale s'écrit R–reste, R étant le carbone alpha : c'est là que le nom du
        résidu doit se trouver, et de là que la chaîne doit partir. Posée sur le barycentre, la
        pastille se retrouvait collée au soufre d'une méthionine, la chaîne de part et d'autre."""
        from lilian.ui.qtaim3d import molecule_du_graphe
        tout = {k: True for k in ("bcp", "rcp", "ccp", "ncp", "ligand", "site", "hydrogenes",
                                  "squelette", "contacts", "cp_interaction", "cp_ligand",
                                  "cp_site", "h_carbone_site", "residus")}
        job = self._job()
        m = molecule_du_graphe(job, tout)
        P = np.asarray(job["cluster"]["xyz"], float)
        labels = job["cluster"]["labels"]
        vus = 0
        for nom, c in m.residus:
            ca = [k for k, l in enumerate(labels)
                  if nom in l and l.split() and l.split()[0] in ("CA", "C")]
            if ca:
                vus += 1
                self.assertLess(float(np.linalg.norm(np.asarray(c) - P[ca[0]])), 1e-6)
        self.assertGreater(vus, 0, "il faut au moins un résidu avec un carbone alpha pour conclure")

    def test_la_molette_arrive_jusqu_a_la_galerie(self):
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn("self.zone_img.viewport().installEventFilter(self)", src,
                      "sans cela, la zone défilante mange la molette")
        self.assertIn("def eventFilter", src)
        i = src.index("def eventFilter")
        self.assertIn("QEvent.Wheel", src[i:i + 500])

    def test_l_image_est_recadree_quand_la_zone_change_de_taille(self):
        """Sinon elle garde le cadrage qu'elle avait avant l'affichage de la fenêtre : une figure
        minuscule au milieu d'un grand rectangle sombre."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        i = src.index("def eventFilter")
        self.assertIn("QEvent.Resize", src[i:i + 500])
        self.assertIn("def showEvent", src)

    def test_la_galerie_remplit_la_zone(self):
        _app()
        from PySide6.QtWidgets import QApplication
        from lilian.ui.qtaimmm_window import Gallery
        g = Gallery()
        g.resize(1000, 700)
        g.show()
        g.charger([{"molecule": "m", "pose": "1", "folder": "/tmp",
                    "figures": {"graphe": str(RACINE / "lilian" / "ui" / "qtaimmm_window.py")}}])
        QApplication.processEvents()
        # Le fichier n'est pas une image : on vérifie seulement que le mécanisme de recadrage existe
        # et que la zone a bien une taille utile.
        self.assertGreater(g.zone_img.viewport().width(), 400)


class LesAllocationsSontPlafonnees(unittest.TestCase):
    """Trois fois la même faute dans ce logiciel : une taille d'allocation qui suit les données."""

    def test_la_figure_a_un_plafond_de_pixels(self):
        from lilian.dock.qtaimmm_figs import _PIXELS_MAX, _canvas
        _app()
        img, p = _canvas(1000, 800, scale=20.0)       # 320 Mpx si on l'écoutait
        p.end()
        self.assertLessEqual(img.width() * img.height(), _PIXELS_MAX * 1.01)
        self.assertGreater(img.width(), 1000, "le plafond ne doit pas ramener à l'échelle 1")

    def test_le_cote_des_triangles_est_calcule_par_tranches(self):
        src = inspect.getsource(
            __import__("lilian.dock.qtaimmm_figs", fromlist=["x"]).side_value)
        self.assertIn("for i in range(0, len(cen), bloc)", src)
        self.assertIn("32e6 / max(1, len(P))", src)

    def test_le_cote_reste_juste_apres_decoupage(self):
        """Le découpage ne doit rien changer au résultat : on le vérifie sur un cas simple."""
        from lilian.dock.qtaimmm_figs import side_value
        rng = np.random.default_rng(0)
        tris = rng.normal(size=(500, 3, 3)) * 3.0
        cl = {"xyz": np.array([[-3., 0, 0], [-2., 0, 0], [3., 0, 0], [2., 0, 0]]),
              "is_ligand": np.array([True, True, False, False])}
        v = side_value(tris, cl)
        # Un triangle très à gauche est du côté ligand, très à droite du côté site.
        cen = tris.mean(axis=1)
        self.assertLess(float(v[np.argmin(cen[:, 0])]), 0.0)
        self.assertGreater(float(v[np.argmax(cen[:, 0])]), 0.0)
        self.assertTrue(np.all(np.abs(v) <= 1.0 + 1e-9))


class LaMdDitToutDUnCoup(unittest.TestCase):

    def _bloc(self, nom):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def %s(" % nom)
        return WORKER[i:WORKER.index("\ndef ", i + 10)]

    def test_la_boite_et_la_coupure_sont_rapportees(self):
        b = self._bloc("etat_du_systeme")
        for quoi in ("boîte", "coupure", "contraintes", "pas de temps", "plateforme"):
            self.assertIn(quoi, b)
        self.assertIn("INFÉRIEUR à deux", b,
                      "une boîte plus petite que deux fois la coupure fausse toutes les forces")

    def test_le_diagnostic_est_ecrit_sur_le_disque(self):
        b = self._bloc("expliquer_explosion")
        self.assertIn("diagnostic_divergence.txt", b,
                      "trente lignes dans une console, on en perd toujours la moitié")
        self.assertIn("etat_du_systeme(sim)", b)

    def test_les_sites_virtuels_sont_replaces(self):
        """`setPositions` ne les replace pas : on lirait les forces d'un système dont les charges
        portées par ces sites sont restées où elles étaient."""
        from lilian.md.worker_src import WORKER
        self.assertGreaterEqual(WORKER.count("computeVirtualSites"), 2)

    def test_le_journal_pyscf_est_garde(self):
        src = (RACINE / "lilian" / "qm" / "pyscfrun.py").read_text(encoding="utf-8")
        self.assertIn("journal_pyscf.txt", src)
        self.assertIn("réglages du calcul", src, "le journal seul ne dit pas avec quoi on a lancé")
        self.assertIn("Journal complet, réglages compris", src)


class LOcculteurNeLaissePlusDeTrou(unittest.TestCase):
    """Un attribut supprimé par le compilateur recevait quand même un tableau."""

    def test_une_position_d_attribut_invalide_est_ignoree(self):
        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes._draw_occluders)
        self.assertIn("if a is None or int(a) < 0:", src)
        i = src.index("if a is None or int(a) < 0:")
        self.assertIn("continue", src[i:i + 700], "il faut passer, pas transmettre -1 à la carte")

    def test_le_nuanceur_de_repli_emploie_ses_varyings(self):
        from lilian.ui import gl_lobes
        self.assertIn("vrm * 0.0", gl_lobes.OCC_FRAG,
                      "sinon le compilateur les supprime et l'attribut perd sa position")


if __name__ == "__main__":
    unittest.main()
