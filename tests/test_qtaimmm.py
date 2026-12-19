"""Docking QtaiM/MM : région QM figée, agrégat, filtre d'interface, figures, tableau."""
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from lilian.dock import qtaimmm as Q
from lilian.dock import qtaimmm_run as R


def _atom(name, resn, resi, el, x, y, z, rec="ATOM", chain="A"):
    return {"rec": rec, "name": name, "resn": resn, "chain": chain, "resi": resi,
            "el": el, "x": x, "y": y, "z": z, "alt": "", "occ": 1.0, "b": 0.0}


def _site():
    """Sérine proche, alanine lointaine, une eau : de quoi vérifier ce qui entre et ce qui reste dehors."""
    return [_atom("N", "SER", 10, "N", -2.0, 3.0, 0.0), _atom("CA", "SER", 10, "C", -1.0, 3.6, 0.9),
            _atom("C", "SER", 10, "C", -1.5, 4.8, 1.6), _atom("O", "SER", 10, "O", -2.6, 5.2, 1.4),
            _atom("CB", "SER", 10, "C", 0.2, 3.9, 0.3), _atom("OG", "SER", 10, "O", 0.9, 2.7, -0.1),
            _atom("HG", "SER", 10, "H", 1.6, 2.9, -0.7),
            _atom("N", "ALA", 40, "N", 12.0, 0.0, 0.0), _atom("CA", "ALA", 40, "C", 13.0, 0.6, 0.9),
            _atom("CB", "ALA", 40, "C", 14.2, 0.9, 0.3),
            _atom("ZN", "ZN", 300, "Zn", 9.0, 0.0, 0.0, "HETATM")]


LIG = np.array([[3.237, 3.855, -0.564], [3.90, 3.52, 0.06], [3.62, 4.60, -1.05]])


class RegionFigee(unittest.TestCase):
    def test_rayon_et_chaine_laterale(self):
        """Le rayon prend OG et HG ; la chaîne latérale entière ramène CB, jamais le squelette."""
        # À 2,5 Å seul HG est dans le rayon : c'est le cas où la règle de la chaîne latérale change
        # quelque chose. À 4 Å, CB est déjà à 3,2 Å du ligand et la règle ne se voit pas.
        sans = Q.qm_region(_site(), LIG, 2.5, False, [])
        avec = Q.qm_region(_site(), LIG, 2.5, True, [])
        noms = lambda info: sorted(_site()[i]["name"] for i in info["indices"])
        self.assertEqual(noms(sans), ["HG"])
        self.assertEqual(noms(avec), ["CB", "HG", "OG"],
                         "la chaîne latérale entière de SER doit suivre : garder HG sans son OG couperait "
                         "le groupe hydroxyle en deux")
        self.assertNotIn("CA", noms(avec), "le squelette ne doit jamais entrer par la chaîne latérale")

    def test_alanine_lointaine_exclue(self):
        info = Q.qm_region(_site(), LIG, 4.0, True, [])
        res = {_site()[i]["resn"] for i in info["indices"]}
        self.assertEqual(res, {"SER"})

    def test_composant_force(self):
        """Le zinc est à 6 Å : hors rayon, mais inclus dès qu'on le coche."""
        sans = Q.qm_region(_site(), LIG, 4.0, True, [])
        avec = Q.qm_region(_site(), LIG, 4.0, True, ["ZN|A|300"])
        self.assertNotIn("Zn", [_site()[i]["el"] for i in sans["indices"]])
        self.assertIn("Zn", [_site()[i]["el"] for i in avec["indices"]])

    def test_region_identique_pour_deux_ligands(self):
        """Figée veut dire : même ligand déplacé de rien, même région. C'est ce qui rend les colonnes
        comparables d'une molécule à l'autre."""
        a = Q.qm_region(_site(), LIG, 4.0, True, [])
        b = Q.qm_region(_site(), LIG + 0.01, 4.0, True, [])
        self.assertEqual(a["indices"], b["indices"])


class Agregat(unittest.TestCase):
    def test_rebouchage_et_masque(self):
        info = Q.qm_region(_site(), LIG, 4.0, True, [])
        cl = R.build_cluster(["O", "H", "H"], LIG, _site(), info)
        self.assertEqual(cl["n_lig"], 3)
        self.assertEqual(cl["n_rec"], 3)
        self.assertGreaterEqual(cl["n_cap"], 1, "CB a perdu CA : il faut un hydrogène de rebouchage")
        self.assertEqual(len(cl["els"]), len(cl["xyz"]))
        self.assertEqual(list(cl["is_ligand"][:3]), [True, True, True])
        self.assertFalse(cl["is_ligand"][3:].any(), "rien du site ne doit passer pour du ligand")

    def test_longueur_du_rebouchage(self):
        """L'hydrogène de rebouchage est à 1,09 Å de l'atome resté en QM, dans la direction de la liaison
        coupée : plus loin ou ailleurs, la densité au bord de la région n'a plus de sens."""
        info = Q.qm_region(_site(), LIG, 4.0, True, [])
        caps = Q.cap_cut_bonds(_site(), info["indices"])
        self.assertTrue(caps)
        P = np.array([[a["x"], a["y"], a["z"]] for a in _site()])
        for c in caps:
            d = np.linalg.norm(P[info["indices"]] - np.array([c["x"], c["y"], c["z"]]), axis=1)
            self.assertAlmostEqual(float(d.min()), 1.09, places=2)

    def test_pose_de_mauvaise_taille_refusee(self):
        """Une pose à qui il manque des atomes associerait chaque élément à la position d'un autre."""
        info = Q.qm_region(_site(), LIG, 4.0, True, [])
        with self.assertRaises(ValueError):
            R.build_cluster(["O", "H", "H"], LIG[:2], _site(), info)

    def test_charge_des_residus_ionises(self):
        site = _site() + [_atom("OD1", "ASP", 11, "O", 2.0, 3.0, 0.2),
                          _atom("OD2", "ASP", 11, "O", 2.4, 4.1, 0.6)]
        info = Q.qm_region(site, LIG, 4.0, False, [])
        cl = R.build_cluster(["O", "H", "H"], LIG, site, info)
        self.assertEqual(R.cluster_charge(cl, site, info, 0), -1)
        self.assertEqual(R.cluster_charge(cl, site, info, 1), 0, "la charge du ligand s'ajoute")


class _CP:
    def __init__(self, kind, pos, rho=0.02, lap=0.08, atoms=()):
        self.kind, self.pos, self.rho, self.lap = kind, np.asarray(pos, float), rho, lap
        self.eig = np.array([-0.04, -0.03, 0.15])
        self.g_kin, self.v_pot, self.h_tot = 0.02, -0.019, 0.001
        self.ellipticity, self.atoms, self.grad_norm = 0.1, list(atoms), 0.0


class Interface(unittest.TestCase):
    def _cl(self):
        return {"xyz": np.array([[0.0, 0, 0], [1.0, 0, 0], [3.0, 0, 0], [4.0, 0, 0]]),
                "els": ["O", "H", "O", "H"], "is_ligand": np.array([True, True, False, False]),
                "labels": ["O1 lig", "H2 lig", "O3 site", "H4 site"], "n_lig": 2, "n_rec": 2, "n_cap": 0}

    def test_seuls_les_contacts_traversants(self):
        cps = [_CP("bcp", [0.5, 0, 0], atoms=[0, 1]),      # interne au ligand
               _CP("bcp", [3.5, 0, 0], atoms=[2, 3]),      # interne au site
               _CP("bcp", [2.0, 0, 0], atoms=[1, 2]),      # traversant : le seul attendu
               _CP("ncp", [0.0, 0, 0], atoms=[0])]         # un noyau n'est pas un contact
        got = R.interface_cps(cps, self._cl())
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["pair"], "H2 lig ⋯ O3 site")
        self.assertEqual(got[0]["i_lig"], 1)

    def test_point_hors_segment_ecarte(self):
        """Un point critique loin du segment entre ses deux atomes ne décrit pas ce contact."""
        cps = [_CP("bcp", [2.0, 2.5, 0], atoms=[1, 2])]
        self.assertEqual(R.interface_cps(cps, self._cl()), [])

    def test_tri_par_densite(self):
        cps = [_CP("bcp", [2.0, 0, 0], rho=0.01, atoms=[1, 2]),
               _CP("bcp", [2.0, 0.05, 0], rho=0.05, atoms=[0, 3])]
        got = R.interface_cps(cps, self._cl())
        self.assertEqual([round(c["rho"], 3) for c in got], [0.05, 0.01])


class Resume(unittest.TestCase):
    def test_sommes_sur_les_seuls_contacts(self):
        iface = [{"rho": 0.03, "laplacien": 0.09, "G": 0.02, "V": -0.019, "H": 0.001,
                  "E_espinosa_kcal": -6.0, "allure_liaison_H": True, "-G/V": 1.05, "pair": "a ⋯ b",
                  "i_rec": 2},
                 {"rho": 0.01, "laplacien": 0.04, "G": 0.01, "V": -0.009, "H": 0.001,
                  "E_espinosa_kcal": -2.0, "allure_liaison_H": False, "-G/V": 1.11, "pair": "c ⋯ d",
                  "i_rec": 3}]
        row = R.summarize(iface, {"n_bcp": 12, "poincare": 1})
        self.assertEqual(row["n_bcp_inter"], 2)
        self.assertEqual(row["n_hbond"], 1)
        self.assertAlmostEqual(row["rho_moy"], 0.02, places=6)
        self.assertAlmostEqual(row["rho_max"], 0.03, places=6)
        self.assertAlmostEqual(row["e_espinosa"], -8.0, places=6)
        self.assertEqual(row["n_bcp"], 12, "le compte total vient de la topologie, pas de l'interface")

    def test_sans_contact(self):
        row = R.summarize([], {"n_bcp": 8, "poincare": 1})
        self.assertEqual(row["n_bcp_inter"], 0)
        self.assertEqual(row["rho_moy"], 0.0)
        self.assertEqual(row["residus"], "")

    def test_liste_des_residus_sans_doublon(self):
        cl = {"labels": ["O1", "H2", "OG SER10:A", "NE2 HIS57:A"]}
        iface = [{"i_rec": 2, "rho": 0.03}, {"i_rec": 3, "rho": 0.02}, {"i_rec": 2, "rho": 0.01}]
        self.assertEqual(R.residue_list(iface, [], cl), "SER10, HIS57")


class Doublons(unittest.TestCase):
    def test_rmsd_sur_place(self):
        """Sans superposition : deux poses aux deux bouts de la poche sont deux poses différentes."""
        a = np.array([[0.0, 0, 0], [1.0, 0, 0], [2.0, 0, 0]])
        b = a + np.array([9.0, 0, 0])
        self.assertGreater(Q.heavy_rmsd(a, b, ["C", "C", "C"]), 8.0)
        self.assertLess(Q.heavy_rmsd(a, b, ["C", "C", "C"], superpose=True), 0.01)

    def test_ecarte_et_journalise(self):
        a = np.array([[0.0, 0, 0], [1.5, 0, 0], [3.0, 0, 0]])
        poses = [{"xyz": a, "score": -8.0}, {"xyz": a + 0.2, "score": -7.9},
                 {"xyz": a + np.array([9.0, 0, 0]), "score": -7.0}]
        kept, journal = Q.drop_duplicates(poses, ["C", "C", "C"], 1.5)
        self.assertEqual(len(kept), 2)
        self.assertEqual(len(journal), 1)

    def test_les_deux_cles_de_coordonnees(self):
        """Le moteur de docking rend « xyz », le module parlait de « coords » : les deux doivent passer,
        sans quoi la campagne s'arrête à l'élagage, juste après le docking."""
        a = np.array([[0.0, 0, 0], [1.5, 0, 0]])
        for key in ("xyz", "coords"):
            kept, _j = Q.drop_duplicates([{key: a, "score": -8.0}, {key: a + 0.1, "score": -7.0}],
                                         ["C", "C"], 1.5)
            self.assertEqual(len(kept), 1, "clé « %s » non reconnue" % key)


class Tableau(unittest.TestCase):
    def test_entete_et_colonnes_choisies(self):
        s = Q.Settings()
        s.columns = ["score_dock", "n_hbond"]
        camp = R.Campaign(s, [], [], lambda *a: [], lambda *a: "")
        camp.rows = [{"molecule": "lig", "conformere": 1, "pose": 1, "score_dock": -7.5, "n_hbond": 3}]
        with tempfile.TemporaryDirectory() as d:
            path = camp.write_csv(Path(d) / "t.csv")
            brut = Path(path).read_bytes()
            lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
        # Entêtes en ANGLAIS SANS ACCENT et fichier signé : un tableur ouvre un .csv dans l'encodage de
        # la machine, pas dans celui du fichier, et « ligand–protéine » revenait en « ligandâ€“protÃ©ine ».
        self.assertTrue(brut.startswith(b"\xef\xbb\xbf"), "il faut la signature UTF-8 pour Excel")
        self.assertIn("Dock score (kcal/mol)", lines[0])
        self.assertIn("Molecule", lines[0])
        self.assertTrue(lines[0].isascii(), "l'entête ne doit contenir que de l'ASCII")
        self.assertNotIn("Espinosa", lines[0], "une colonne décochée ne doit pas apparaître")
        self.assertTrue(lines[1].startswith("lig;1;1;"))


class Figures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sans application Qt, le premier accès aux polices appelle qFatal et TUE le processus de test :
        # un `try` ne rattraperait rien.
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def test_radar_oriente_vers_le_meilleur(self):
        """Sur tous les axes, « vers l'extérieur » doit vouloir dire « meilleur » : une énergie
        d'interaction est d'autant meilleure qu'elle est négative."""
        from lilian.dock import qtaimmm_figs as G
        self.assertIn("e_espinosa", G.BETTER_LOW)
        self.assertIn("score_dock", G.BETTER_LOW)
        self.assertNotIn("rho_moy", G.BETTER_LOW)

    def test_radar_refuse_une_seule_molecule(self):
        from lilian.dock import qtaimmm_figs as G
        with tempfile.TemporaryDirectory() as d:
            got = G.radar([{"molecule": "a", "affinite": 1.0, "rho_moy": 0.02, "e_espinosa": -3.0}],
                          ["affinite", "rho_moy", "e_espinosa"], str(Path(d) / "r.png"))
        self.assertTrue(got, "un radar d'une seule molécule reste dessinable, c'est la campagne qui s'abstient")

    def test_cote_du_ligand_en_teinte_chaude(self):
        """La palette « coolwarm » de Lilian va du chaud au froid : le signe doit être posé en
        conséquence, sinon la légende annonce l'inverse de ce qu'on voit."""
        from lilian.dock import qtaimmm_figs as G
        from lilian.qm import surfaces as S
        cl = {"xyz": np.array([[0.0, 0, 0], [6.0, 0, 0]]), "is_ligand": np.array([True, False]),
              "els": ["C", "C"]}
        tris = np.array([[[0.2, 0, 0], [0.2, 0.1, 0], [0.2, 0, 0.1]],      # côté ligand
                         [[5.8, 0, 0], [5.8, 0.1, 0], [5.8, 0, 0.1]]])     # côté site
        val = G.side_value(tris, cl)
        rouge = S.colormap("coolwarm", (val[0] + 1) / 2)
        bleu = S.colormap("coolwarm", (val[1] + 1) / 2)
        self.assertGreater(rouge[0], rouge[2], "le ligand doit sortir en teinte chaude")
        self.assertGreater(bleu[2], bleu[0], "le site doit sortir en teinte froide")

    def test_plan_du_contact_contient_les_deux_atomes(self):
        from lilian.dock import qtaimmm_figs as G
        cl = {"xyz": np.array([[0.0, 0, 0], [1.9, 0, 0], [3.0, 1.0, 0.5]]),
              "is_ligand": np.array([True, False, False]), "els": ["O", "H", "C"],
              "labels": ["O1", "H2", "C3"]}
        cps = [_CP("bcp", [0.95, 0.1, 0.0], atoms=[0, 1])]
        plane = G.contact_plane(cl, {"i_lig": 0, "i_rec": 1, "cp": 0}, cps)
        proj = G._project(plane, cl["xyz"])
        self.assertAlmostEqual(float(proj[0][2]), 0.0, places=6)
        self.assertAlmostEqual(float(proj[1][2]), 0.0, places=6)
        self.assertAlmostEqual(float(np.dot(plane["u"], plane["v"])), 0.0, places=9)


class Lecture(unittest.TestCase):
    def test_csv_point_virgule_ou_virgule(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = Path(d) / "a.csv"
            p1.write_text("nom;smiles\nun;CCO\ndeux;CCC\n", encoding="utf-8")
            p2 = Path(d) / "b.csv"
            p2.write_text("CCO\nCCC\n", encoding="utf-8")
            self.assertEqual(Q.read_smiles_csv(p1), [("un", "CCO"), ("deux", "CCC")])
            self.assertEqual([s for _n, s in Q.read_smiles_csv(p2)], ["CCO", "CCC"])


if __name__ == "__main__":
    unittest.main()
