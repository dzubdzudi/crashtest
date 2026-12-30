# -*- coding: utf-8 -*-
"""Lot 44 — PySCF à court de mémoire, graphe moléculaire incomplet, cartes illisibles.

Le défaut le plus grave de ce lot n'avait pas été signalé comme tel : le graphe moléculaire était
FAUX. Sur un cyclopentane, deux liaisons C–C sur cinq portaient un point critique et aucune liaison
C–H n'en portait. L'utilisateur l'a vu dans la vue 3D — « on ne voit des CP liaison que pour une des
liaisons du cyclopentane » — et le compte de Poincaré–Hopf le disait depuis le début.
"""
import inspect
import pathlib
import unittest

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class LesBlocsSontTaillesSurLaMemoire(unittest.TestCase):
    """malloc(1600136696) failed in CVHFallocate_JKArray : 2 000 points × nao² avec une grande base."""

    def _bloc(self, nom):
        from lilian.qm.pyscfrun import WORKER
        i = WORKER.index("def %s(" % nom)
        return WORKER[i:WORKER.index("\ndef ", i + 10)]

    def _fn(self):
        from lilian.qm.pyscfrun import WORKER
        ns = {}
        exec(self._bloc("bloc_points"), ns)
        return ns["bloc_points"]

    def test_la_taille_du_bloc_ne_depend_plus_du_nombre_de_points(self):
        bp = self._fn()
        for nao in (35, 120, 305, 316, 700):
            n = bp(nao, nao * nao * 8.0, maxi=4096)
            octets = n * nao * nao * 8
            self.assertLessEqual(octets, 300e6,
                                 "nao=%d : un bloc de %.0f Mo, c'est ce qui a échoué" % (nao, octets / 1e6))
            self.assertGreaterEqual(n, 32, "un bloc trop petit rendrait le calcul interminable")

    def test_le_cas_exact_de_l_utilisateur(self):
        """1 598 Mo pour nao = 316 et 2 000 points : l'allocation refusée, au mégaoctet près."""
        bp = self._fn()
        self.assertAlmostEqual(2000 * 316 * 316 * 8 / 1e6, 1598.0, delta=2.0)
        n = bp(316, 316 * 316 * 8.0, maxi=4096)
        self.assertLess(n * 316 * 316 * 8, 300e6)

    def test_l_esp_et_la_densite_s_en_servent(self):
        for nom in ("esp_on", "density_on"):
            b = self._bloc(nom)
            self.assertIn("chunk = bloc_points(", b, "%s découpe encore à l'aveugle" % nom)
            self.assertIn("if chunk is None:", b)

    def test_l_echec_est_explique_sans_mentir(self):
        """CE TEST EXIGEAIT LUI-MÊME UNE AFFIRMATION FAUSSE.

        Il demandait que le message annonce que la cause était corrigée — « cette version taille
        les blocs sur la mémoire ». Or le garde-fou reposait sur une mesure indisponible sous
        Windows et n'y limitait rien : le message promettait donc une correction qui n'opérait pas
        là où la panne se produit, et envoyait chercher ailleurs. Ce qu'on exige d'un message
        d'échec, c'est qu'il dise ce qui s'est passé et ce qu'on peut faire.
        """
        from lilian.qm.pyscfrun import explain_failure
        msg = explain_failure(["malloc(1600136696) failed in CVHFallocate_JKArray"], 1, {})
        self.assertIn("1.6 Go", msg, "la taille demandée est l'information la plus utile")
        self.assertNotIn("blocs sur la mémoire", msg,
                         "le message annonce de nouveau une correction qui n'opère pas partout")
        self.assertIn("fils de calcul", msg, "il faut dire ce qu'on peut faire")
        self.assertIn("base plus petite", msg)

    def test_le_temps_de_chaque_etape_est_dit(self):
        """« ça a mis 6 min » ne se discute pas tant qu'on ne sait pas où elles sont passées."""
        from lilian.qm.pyscfrun import WORKER
        self.assertIn("def etape(", WORKER)
        for nom in ("optimisation de la géométrie", "fréquences harmoniques",
                    "potentiel électrostatique", "fonctions de Fukui"):
            self.assertIn('etape("%s")' % nom, WORKER)

    def test_les_frequences_disent_pourquoi_elles_tournent(self):
        """« pk ça affiche IR ? » — parce que la tâche choisie les demande, pas Fukui."""
        from lilian.qm.pyscfrun import WORKER
        self.assertIn("les fréquences sont calculées parce que la tâche choisie est", WORKER)


class LeGrapheMoleculaireEstComplet(unittest.TestCase):
    """La graine d'un point de liaison partait sur un noyau dès que la densité n'avait pas de cœur."""

    def test_la_graine_reste_a_l_interieur_du_segment(self):
        src = inspect.getsource(__import__("lilian.qm.qtaim", fromlist=["x"]).bond_seed)
        self.assertIn("central", src, "seuls les minima de la partie centrale sont recevables")
        self.assertIn("rho[k] <= rho[k - 1]", src, "un minimum LOCAL, pas le plus bas du segment")

    def test_sur_un_profil_sans_electrons_de_coeur(self):
        """Profil mesuré sur une liaison C–C de l'agrégat : maxima vers les bords, creux au milieu,
        et ρ qui RETOMBE sur les noyaux. L'ancien code prenait le bord ; le nouveau prend le creux."""
        from lilian.qm import qtaim as Q

        class FauxMd:
            pass

        ts_profil = np.array([0.017, 0.104, 0.245, 0.326, 0.345, 0.331, 0.306, 0.279, 0.256,
                              0.241, 0.235, 0.240, 0.255, 0.278, 0.303, 0.328, 0.341, 0.322,
                              0.243, 0.103, 0.017])

        def faux_density(md, pts):
            # On rend le profil mesuré, interpolé sur la position demandée le long du segment.
            t = np.linalg.norm(pts - np.array([0.0, 0.0, 0.0]), axis=1) / 1.536
            return np.interp(t, np.linspace(0, 1, len(ts_profil)), ts_profil)

        vrai = Q.density
        try:
            Q.density = faux_density
            a = np.zeros(3)
            b = np.array([1.536, 0.0, 0.0])
            s = Q.bond_seed(FauxMd(), a, b)
        finally:
            Q.density = vrai
        t = float(np.linalg.norm(s - a) / 1.536)
        self.assertGreater(t, 0.4, "la graine doit tomber au CREUX central, pas au bord")
        self.assertLess(t, 0.6)

    def test_une_densite_de_valence_est_reconnue(self):
        from lilian.qm.qtaim import densite_de_valence

        class Orb:
            def __init__(self, occ):
                self.occ = occ

        class Md:
            def __init__(self, n_el, els):
                self.orbs = [Orb(2.0)] * int(n_el // 2)
                self.els = els

        els = ["C"] * 43 + ["H"] * 24 + ["O"] * 5 + ["N"] * 4
        self.assertTrue(densite_de_valence(Md(246, els)), "246 électrons pour 350 de numéro atomique")
        self.assertFalse(densite_de_valence(Md(350, els)), "une densité complète ne doit pas l'être")

    def test_on_ne_juge_pas_une_densite_de_valence_par_poincare_hopf(self):
        from lilian.qm import qtaim as Q
        src = inspect.getsource(Q.find)
        self.assertIn("if ph != 1 and not valence", src)
        self.assertIn('if valence and kind == "ncp"', src,
                      "un noyau n'est pas un maximum sans électrons de cœur")
        self.assertIn('if valence and cp.kind != "bcp"', src,
                      "le balayage ne rend que du bruit hors des liaisons")

    def test_le_balayage_reste_actif_car_il_trouve_les_contacts(self):
        """Il ne fallait pas le couper : les contacts non liants n'ont aucune graine chimique."""
        from lilian.qm import qtaim as Q
        src = inspect.getsource(Q.find)
        i = src.index("if scan")
        self.assertNotIn("not valence", src[i:i + 40], "le balayage doit tourner aussi sans cœurs")


class LesCartesSontLisibles(unittest.TestCase):
    """« je ne sais pas c'est quoi ces merdes, fais plus large, centré sur le ligand entier »."""

    def _cl(self):
        xyz = np.array([[0., 0, 0], [1.5, 0, 0], [3.0, 0, 0.4], [4.5, 0, 0], [8.0, 0, 0]])
        return {"els": ["C", "C", "C", "C", "N"], "xyz": xyz,
                "is_ligand": np.array([True, True, True, True, False]),
                "labels": ["C1 LIG", "C2 LIG", "C3 LIG", "C4 LIG", "NZ LYS10:A"]}

    def test_le_cadre_couvre_le_ligand(self):
        from lilian.dock.qtaimmm_figs import cadre_ligand
        cl = self._cl()
        plane = {"origin": np.array([0., 0, 0]), "u": np.array([1., 0, 0]),
                 "v": np.array([0., 1, 0]), "n": np.array([0., 0, 1])}
        c = cadre_ligand(cl, plane)
        # Le ligand s'étale de 0 à 4,5 Å : le cadre doit le contenir, marge comprise.
        self.assertGreaterEqual(c["half_u"], 4.5 / 2.0)
        centre = np.asarray(c["plane"]["origin"], float)
        self.assertAlmostEqual(float(centre[0]), 2.25, places=6,
                               msg="le centre doit être celui du ligand, pas celui du contact")

    def test_le_cadre_est_borne(self):
        from lilian.dock.qtaimmm_figs import cadre_ligand
        cl = self._cl()
        cl["xyz"] = np.array([[0., 0, 0], [40., 0, 0], [80., 0, 0], [120., 0, 0], [160., 0, 0]])
        cl["is_ligand"] = np.array([True] * 5)
        plane = {"origin": np.zeros(3), "u": np.array([1., 0, 0]), "v": np.array([0., 1, 0]),
                 "n": np.array([0., 0, 1])}
        c = cadre_ligand(cl, plane)
        self.assertLessEqual(c["half_u"], 9.0, "un grand ligand ne doit pas diluer la carte")

    def test_le_squelette_et_la_distance_au_plan_sont_dessines(self):
        src = inspect.getsource(
            __import__("lilian.dock.qtaimmm_figs", fromlist=["x"])._atoms_on_plane)
        self.assertIn("_covalent_pairs", src, "le squelette projeté sert de repère")
        self.assertIn('"%.1f Å" % hors', src, "un atome hors du plan doit dire de combien")

    def test_le_contact_qui_definit_le_plan_est_nomme(self):
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        self.assertIn("plan contenant le contact", src)
        self.assertIn("sous=sous", src, "le sous-titre doit atteindre les deux cartes")


class LaVue3dEtLaGalerie(unittest.TestCase):

    def test_un_rayon_impose_par_atome(self):
        """Ajout strictement additif au moteur 3D : sans l'attribut, rien ne change."""
        from PySide6.QtGui import QColor
        _app()
        from lilian.chem.molecule import Atom
        from lilian.ui.view3d import View3D
        v = View3D(QColor(255, 255, 255))
        a = Atom(el="C", x=0, y=0, z=0)
        self.assertAlmostEqual(v._ball_r("C"), v._ball_r("C", a), places=9)
        a.r3 = 0.11
        self.assertAlmostEqual(v._ball_r("C", a), 0.11, places=9)

    def test_les_pastilles_de_residu(self):
        from lilian.ui.qtaim3d import R_CP, R_RESIDU, molecule_du_graphe

        class CP:
            def __init__(self, kind, pos):
                self.kind, self.pos = kind, pos
                self.rho, self.lap, self.v_pot, self.atoms = 0.01, 0.03, -0.004, []

        job = {"cluster": {"els": ["C", "H", "O", "C", "N"],
                           "xyz": [[0., 0, 0], [1., 0, 0], [3., 0, 0], [4., 0, 0], [9., 0, 0]],
                           "is_ligand": [True, True, False, False, False],
                           "labels": ["C1 LIG", "H2 LIG", "O SER12:A", "CA SER12:A", "NZ LYS40:B"]},
               "cps": [CP("bcp", [0.5, 0, 0])], "iface": []}
        tout = {k: True for k in ("bcp", "rcp", "ccp", "ncp", "ligand", "site", "hydrogenes",
                                  "squelette", "contacts", "cp_interaction", "cp_ligand", "cp_site", "h_carbone_site", "residus")}
        m = molecule_du_graphe(job, tout)
        self.assertEqual([n for n, _c in m.residus], ["SER12", "LYS40"])
        grosses = [a for a in m.atoms if a.r3 == R_RESIDU]
        self.assertEqual(len(grosses), 2)
        self.assertGreater(R_RESIDU, 3 * R_CP, "la pastille doit se distinguer d'un point critique")
        # La pastille PREND LA PLACE du carbone alpha et hérite de ses liaisons DANS son résidu : une
        # chaîne latérale s'écrit R–reste, et c'est à la place du R que le nom doit se trouver. Un
        # résidu réduit à un seul atome n'a rien à quoi se relier, et c'est juste ainsi. Ce qui est
        # proscrit, c'est l'éventail d'avant : un trait vers CHAQUE atome du résidu.
        liens = sorted(sum(1 for b in m.bonds if m.atoms.index(g) in (b.a, b.b)) for g in grosses)
        self.assertEqual(liens, [0, 1],
                         "SER12 a deux atomes donc un trait ; LYS40 n'en a qu'un, donc aucun")

    def test_l_absence_d_hydrogenes_du_site_est_expliquee(self):
        from lilian.ui.qtaim3d import hydrogenes_du_site
        cl = {"els": ["C", "H", "C", "H", "H"],
              "is_ligand": np.array([True, True, False, False, False]),
              "labels": ["C1 LIG", "H2 LIG", "CA LEU3:A", "H de rebouchage", "H de rebouchage"]}
        site_h, cap = hydrogenes_du_site(cl)
        self.assertEqual((site_h, cap), (0, 2))

    def test_la_galerie_zoome(self):
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertIn("def wheelEvent", src)
        self.assertIn("self._zoom", src)
        self.assertIn("QScrollArea()", src)
        i = src.index("def wheelEvent")
        self.assertIn("min(8.0", src[i:i + 500], "le zoom doit être borné")


class LAvancementBougeDansUnePose(unittest.TestCase):
    """« les chargements qui restent à 0 % et d'un coup tout disparaît car c'est fini »."""

    def test_les_etapes_internes_sont_rapportees(self):
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._one_pose)
        self.assertIn("avance(0.10", src, "le point simple quantique")
        self.assertIn("avance(0.45", src, "la recherche des points critiques")
        self.assertIn("avance(0.70", src, "les figures")
        appel = inspect.getsource(R.Campaign._one_molecule)
        self.assertIn("etape=lambda", appel, "la pose doit pouvoir faire avancer la barre")
        self.assertIn("base + 0.05 * part", appel, "et pas seulement d'une pose à l'autre")

    def test_chaque_groupe_de_figures_fait_avancer(self):
        import inspect

        from lilian.dock import qtaimmm_run as R
        src = inspect.getsource(R.Campaign._figures)
        self.assertIn('avance(0.70 + ng * pas', src)


class LEspEtFukuiOntLeurSurfaceAllegee(unittest.TestCase):
    """« l'ESP est joli mais lag beaucoup… les 5 fps c'est chaud » : il n'avait pas de version lâche."""

    def _rho(self, n=48):
        ax = np.linspace(-6, 6, n)
        X, Y, Z = np.meshgrid(ax, ax, ax, indexing="ij")
        r = np.zeros((n, n, n))
        for c in np.array([[0., 0, 0], [2.2, 0, 0], [-2.0, 1.4, 0]]):
            r += np.exp(-((X - c[0]) ** 2 + (Y - c[1]) ** 2 + (Z - c[2]) ** 2) / 0.9)
        return r, X

    def test_la_grille_lache_divise_les_triangles(self):
        from lilian.qm import surfaces as S
        rho, X = self._rho()
        pot = np.tanh(X / 3.0)
        pas = 12.0 / 47
        fin, lo, hi = S.esp_meshes(rho, pot, [-6, -6, -6], pas, iso=0.25, bands=16)
        lache, _l, _h = S.esp_meshes(rho, pot, [-6, -6, -6], pas, iso=0.25, bands=16,
                                     vmin=lo, vmax=hi, coarse=2)
        nf = sum(len(m["tris"]) for m in fin)
        nl = sum(len(m["tris"]) for m in lache)
        self.assertGreater(nf, 0)
        self.assertLess(nl, nf / 2.5, "une grille deux fois plus lâche doit alléger d'autant")
        self.assertGreater(nl, 0, "mais il doit rester une surface")

    def test_l_origine_ne_bouge_pas(self):
        """`[::2]` garde l'indice 0 : seule la maille double, la surface reste au même endroit."""
        from lilian.qm import surfaces as S
        rho, X = self._rho()
        pot = np.tanh(X / 3.0)
        pas = 12.0 / 47
        fin, lo, hi = S.esp_meshes(rho, pot, [-6, -6, -6], pas, iso=0.25, bands=8)
        lache, _l, _h = S.esp_meshes(rho, pot, [-6, -6, -6], pas, iso=0.25, bands=8,
                                     vmin=lo, vmax=hi, coarse=2)
        cf = np.concatenate([m["tris"].reshape(-1, 3) for m in fin]).mean(axis=0)
        cl = np.concatenate([m["tris"].reshape(-1, 3) for m in lache]).mean(axis=0)
        self.assertLess(float(np.linalg.norm(cf - cl)), 0.35,
                        "la surface lâche doit rester au même endroit que la fine")

    def test_les_deux_surfaces_sont_passees_a_la_vue(self):
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        self.assertIn("v.set_meshes(meshes, rapide)", src, "ESP")
        self.assertIn("self.get_view().set_meshes(meshes, rapide)", src, "Fukui")
        self.assertIn("coarse=2", src)

    def test_l_echelle_de_couleur_est_partagee(self):
        """La version lâche doit employer les bornes de la fine, sinon la couleur saute en rotation."""
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = src.index("rapide, _lo2, _hi2 = surfaces.esp_meshes(")
        self.assertIn("vmin=lo, vmax=hi", src[i:i + 420])


class LaGrilleDeDensiteTientEnMemoire(unittest.TestCase):
    """Le même défaut que PySCF, au même endroit : une taille de bloc comptée en points."""

    def test_le_bloc_suit_le_nombre_de_fonctions_de_base(self):
        src = inspect.getsource(
            __import__("lilian.dock.qtaimmm_figs", fromlist=["x"]).density_grid)
        self.assertIn("nao = max(1, len(getattr(md", src)
        self.assertIn("96e6 / (nao * 8.0)", src)
        for nao in (35, 232, 700):
            bloc = int(max(2_000, min(200_000, 96e6 / (nao * 8.0))))
            self.assertLessEqual(bloc * nao * 8, 110e6, "nao=%d : bloc trop gros" % nao)

    def test_la_grille_n_est_plus_materialisee_en_entier(self):
        src = inspect.getsource(
            __import__("lilian.dock.qtaimmm_figs", fromlist=["x"]).density_grid)
        self.assertNotIn("np.meshgrid(ax[0], ax[1], ax[2]", src,
                         "trois tableaux de la taille de la grille, avant tout calcul")
        self.assertIn("for i in range(int(n[0]))", src, "plan par plan")


class LaMdNommeUnVoisinUtile(unittest.TestCase):
    """Le premier diagnostic désignait, pour un oxygène de l'eau, sa propre liaison O–H."""

    def _bloc(self, nom):
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def %s(" % nom)
        return WORKER[i:WORKER.index("\ndef ", i + 10)]

    def test_le_voisin_du_meme_residu_est_ecarte(self):
        b = self._bloc("expliquer_explosion")
        self.assertIn("res_de == res_de[i]", b, "sa propre molécule ne dit rien")
        self.assertIn("voisins.get(i", b, "ses liaisons non plus")
        self.assertIn("EXTÉRIEUR", b)

    def test_le_terme_de_force_fautif_est_nomme(self):
        b = self._bloc("decomposer_forces")
        self.assertIn("setForceGroup", b)
        self.assertIn("groups={n}", b, "une énergie par terme du champ de forces")
        self.assertIn("type(f).__name__", b, "il faut dire LEQUEL")

    def test_l_etat_de_depart_est_verifie(self):
        b = self._bloc("run_steps")
        self.assertIn("l'état de départ porte déjà une force", b,
                      "une étape qui diverge au pas 0 a hérité, elle n'a rien cassé")

    def test_le_journal_se_copie(self):
        src = (RACINE / "lilian" / "ui" / "md_window.py").read_text(encoding="utf-8")
        self.assertIn("def _copier_journal", src)
        self.assertIn("def _enregistrer_journal", src)
        # Et surtout : l'échec passe par on_log, qui fait défiler.
        # Le gabarit est traduit AVANT d'être rempli, et le texte de l'erreur — écrit en
        # français par le sous-processus — passe par le traducteur de journal.
        self.assertIn('self.on_log(_tr("ÉCHEC : %s") % _tr_journal(res["error"]))', src)
        self.assertNotIn('self.console.appendPlainText("ÉCHEC', src)


if __name__ == "__main__":
    unittest.main()
