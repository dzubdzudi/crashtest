"""Lot 76 — traduction des textes déjà formatés, ligand ramené dans sa boîte, axe du temps
indépendant des fichiers, écart de contrainte signalé.

Ces quatre défauts avaient une cause commune : un calcul juste rendu inutilisable par un détail
d'acheminement. Un gabarit traduit après formatage ne correspond plus à sa table ; un ligand écrit
de l'autre côté de la boîte périodique n'interagit plus avec rien ; un pas déduit d'un fichier
absent retombe en silence sur une valeur fausse ; une contrainte qui cède change l'abscisse d'un
point sans le dire. On teste donc l'acheminement, pas seulement le calcul.
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from aide_md import charger


class TextesDejaFormates(unittest.TestCase):
    """Un texte formaté avant traduction doit être reconnu par son gabarit."""

    def setUp(self):
        import lilian.i18n as i18n
        self._lang = i18n.lang()
        i18n.set_lang("en")

    def tearDown(self):
        import lilian.i18n as i18n
        i18n.set_lang(self._lang)

    def _tr(self, s):
        import lilian.traduction as TR
        return TR.tr_texte(s)

    def test_la_somme_du_scan_1d_1d(self):
        s = ("30 + 30 = <b>60</b> optimisations sous contrainte — la SOMME des deux séries, "
             "et non leur produit.")
        r = self._tr(s)
        self.assertNotEqual(r, s)
        self.assertIn("60", r)
        self.assertIn("SUM", r)

    def test_le_produit_du_scan_2d(self):
        s = ("12 × 10 = <b>120</b> optimisations sous contrainte. Le coût d'une grille est le "
             "PRODUIT des deux séries : doubler la finesse d'un axe double le temps total.")
        r = self._tr(s)
        self.assertIn("120", r)
        self.assertIn("PRODUCT", r)

    def test_les_valeurs_mesurees_sont_preservees(self):
        """Traduire ne doit jamais abîmer un nombre : c'est le résultat du calcul."""
        r = self._tr("Zéro est correct : le ligand a quitté la poche (3.43 nm).")
        self.assertIn("3.43 nm", r)
        self.assertNotIn("Zéro", r)

    def test_une_valeur_textuelle_connue_est_traduite_aussi(self):
        r = self._tr("Air : 3 molécule(s) ajoutée(s) — eau")
        self.assertIn("water", r)
        self.assertIn("3", r)

    def test_un_chemin_de_fichier_traverse_intact(self):
        """Un %s peut porter un chemin : il ne doit surtout pas être touché."""
        r = self._tr("Dossier       : C:\\Users\\LIlian\\AppData\\Local\\Lilian")
        self.assertIn("C:\\Users\\LIlian\\AppData\\Local\\Lilian", r)

    def test_un_texte_inconnu_traverse_intact(self):
        s = "Zorglub 42 blurp"
        self.assertEqual(self._tr(s), s)

    def test_rien_ne_bouge_en_francais(self):
        import lilian.i18n as i18n
        i18n.set_lang("fr")
        s = "30 + 30 = <b>60</b> optimisations sous contrainte — la SOMME des deux séries."
        self.assertEqual(self._tr(s), s)

    def test_le_message_de_memoire_insuffisante(self):
        s = ("Mémoire insuffisante pendant les intégrales sur grille (3.2 Go demandés d'un "
             "coup). Cette version taille les blocs sur la mémoire et non sur le nombre de "
             "points, ce qui supprime la cause : si le message revient, c'est qu'il reste "
             "vraiment trop peu de place. Réduis le nombre de fils de calcul dans « Extras », "
             "prends une base plus petite, ou ferme les autres applications. Pour un scan, un "
             "niveau semi-empirique (GFN2-xTB) fait le même travail sans ce coût.")
        r = self._tr(s)
        self.assertIn("Not enough memory", r)
        self.assertNotIn("Mémoire insuffisante", r)


class LigandRamenneDansSaBoite(unittest.TestCase):
    """Un ligand écrit de l'autre côté de la boîte est remis près de son site."""

    def setUp(self):
        self.journal = []
        self.ns = charger(["_recentrer_ligand", "_distance_minimale"], journal=self.journal)

    def _scene(self, fraction_deplacee=0.5, boite=4.0):
        import mdtraj as mdt
        import tempfile
        rng = np.random.RandomState(4)
        rep = tempfile.mkdtemp()
        lignes, k = [], 0
        for r in range(1, 11):
            for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
                k += 1
                lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                              % (k, nom, r, 10 + r * 0.9, 10 + rng.uniform(-1, 1),
                                 10 + rng.uniform(-1, 1), el))
        for i in range(5):
            k += 1
            lignes.append("HETATM%5d  C%-2d UNK B%4d    %8.3f%8.3f%8.3f  1.00  0.00           C"
                          % (k, i, 1, 14 + i * 0.15, 10.3, 10.2))
        lignes.append("END")
        chemin = os.path.join(rep, "system.pdb")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        base = mdt.load(chemin)
        n_prot, n = 40, 20
        xyz = np.repeat(base.xyz, n, axis=0) + rng.normal(0, 0.01, (n, base.n_atoms, 3))
        coupe = int(n * (1.0 - fraction_deplacee))
        xyz[coupe:, n_prot:, 0] += boite
        t = mdt.Trajectory(xyz.astype("float32"), base.top)
        t.unitcell_lengths = np.full((n, 3), boite, dtype="float32")
        t.unitcell_angles = np.full((n, 3), 90.0, dtype="float32")
        return t, n_prot

    def _lue_par_mmgbsa(self, t, n_prot, image):
        """Distance protéine–ligand SANS périodicité : ce que lit le solvant implicite."""
        import itertools
        import mdtraj as mdt
        paires = np.array(list(itertools.product(range(n_prot), range(n_prot, t.n_atoms))))
        return float(mdt.compute_distances(t, paires, periodic=False).min(axis=1)[image])

    def test_le_ligand_deplace_revient_au_contact(self):
        t, n_prot = self._scene()
        avant = self._lue_par_mmgbsa(t, n_prot, 15)
        apres = self._lue_par_mmgbsa(self.ns["_recentrer_ligand"](t, n_prot), n_prot, 15)
        self.assertGreater(avant, 2.0, "préalable : le ligand doit partir déplacé")
        self.assertLess(apres, 0.5, "le ligand n'a pas été ramené près de la protéine")

    def test_la_geometrie_interne_du_ligand_est_intacte(self):
        """On translate le ligand d'un bloc : sa forme ne doit pas changer d'un cheveu."""
        t, n_prot = self._scene()
        avant = np.array(t.xyz[15, n_prot:] - t.xyz[15, n_prot:].mean(axis=0))
        t2 = self.ns["_recentrer_ligand"](t, n_prot)
        apres = np.array(t2.xyz[15, n_prot:] - t2.xyz[15, n_prot:].mean(axis=0))
        self.assertLess(float(np.abs(avant - apres).max()), 1e-5)

    def test_le_deplacement_est_journalise(self):
        t, n_prot = self._scene()
        self.ns["_recentrer_ligand"](t, n_prot)
        self.assertTrue([l for l in self.journal if "boîte périodique" in str(l)
                         or "periodic box" in str(l)])

    def test_un_ligand_deja_bien_place_n_est_pas_touche(self):
        t, n_prot = self._scene(fraction_deplacee=0.0)
        avant = np.array(t.xyz)
        t2 = self.ns["_recentrer_ligand"](t, n_prot)
        self.assertLess(float(np.abs(avant - t2.xyz).max()), 1e-6)
        self.assertFalse([l for l in self.journal if "boîte périodique" in str(l)])

    def test_sans_boite_enregistree_rien_ne_bouge(self):
        t, n_prot = self._scene()
        t.unitcell_lengths = None
        avant = np.array(t.xyz)
        t2 = self.ns["_recentrer_ligand"](t, n_prot)
        self.assertLess(float(np.abs(avant - t2.xyz).max()), 1e-6)

    def test_la_distance_rapportee_tient_compte_de_la_periodicite(self):
        """Sans cela, le verdict annonçait « ligand parti » pour un ligand resté en place.

        TOUTES les images sont déplacées : sinon le minimum pris sur la trajectoire retombe sur
        une image restée correcte et le défaut passe inaperçu.
        """
        t, n_prot = self._scene(fraction_deplacee=1.0)
        self.assertLess(self.ns["_distance_minimale"](t, n_prot), 0.5,
                        "la distance ignore la périodicité : un ligand en place est dit parti")

    def test_le_calcul_mmgbsa_recentre_avant_de_decouper(self):
        """Recentrer sert à MM-GBSA : encore faut-il que MM-GBSA le fasse, et AVANT de découper.

        Les autres tests appellent la fonction directement ; supprimer son appel dans la chaîne
        MM-GBSA les laisserait tous passer alors que le défaut serait revenu entier.
        """
        import pathlib
        src = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        self.assertIn("_recentrer_ligand(sub, int(n_prot))", t)
        appel = t.index("_recentrer_ligand(sub, int(n_prot))")
        ecriture = t.index('sub.atom_slice(np.arange(n_prot)).save_pdb("mmgbsa_receptor.pdb")')
        self.assertLess(appel, ecriture,
                        "le recentrage doit précéder l'écriture des sous-systèmes")


class AxeDuTempsIndependantDesFichiers(unittest.TestCase):
    """Le pas se déduit de la trajectoire ouverte, sans dépendre d'un fichier ni d'un nom."""

    def setUp(self):
        self.ns = charger(["analyse_trajectory"])

    def _trajectoire(self, images=100):
        import mdtraj as mdt
        import tempfile
        rng = np.random.RandomState(2)
        rep = tempfile.mkdtemp()
        lignes, k = [], 0
        for r in range(1, 11):
            for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
                k += 1
                lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                              % (k, nom, r, r * 3.8 + rng.uniform(-.6, .6),
                                 rng.uniform(-2, 2), rng.uniform(-2, 2), el))
        lignes.append("END")
        chemin = os.path.join(rep, "system.pdb")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        base = mdt.load(chemin)
        xyz = np.repeat(base.xyz, images, axis=0) + rng.normal(0, 0.02, (images, base.n_atoms, 3))
        ancien = os.getcwd()
        os.chdir(rep)
        mdt.Trajectory(xyz.astype("float32"), base.top).save_dcd("p.dcd")
        return base, ancien

    def test_la_duree_produite_fixe_l_axe(self):
        """100 images pour 1 ns font un axe d'1 ns, même si les réglages annoncent 1 ps."""
        base, ancien = self._trajectoire()
        try:
            r = self.ns["analyse_trajectory"]("p", base.top, dt_ps=1.0, duree_ns=1.0)
            tp = r.get("time_ps")
            self.assertIsNotNone(tp, r.get("analysis_error"))
            self.assertAlmostEqual(tp[-1] / 1000.0, 0.99, places=2)
        finally:
            os.chdir(ancien)

    def test_sans_duree_on_retombe_sur_les_reglages(self):
        base, ancien = self._trajectoire()
        try:
            r = self.ns["analyse_trajectory"]("p", base.top, dt_ps=1.0, duree_ns=0.0)
            self.assertAlmostEqual(r["time_ps"][-1], 99.0, places=2)
        finally:
            os.chdir(ancien)

    def test_le_nombre_d_images_est_respecte(self):
        """Moitié moins d'images pour la même durée : pas deux fois plus grand."""
        base, ancien = self._trajectoire(images=50)
        try:
            r = self.ns["analyse_trajectory"]("p", base.top, dt_ps=1.0, duree_ns=1.0)
            self.assertAlmostEqual(r["time_ps"][1] - r["time_ps"][0], 20.0, places=2)
        finally:
            os.chdir(ancien)


class ContrainteQuiCede(unittest.TestCase):
    """Une distance obtenue différente de celle demandée doit être signalée."""

    def test_le_code_signale_l_ecart(self):
        import pathlib
        src = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        self.assertIn("distance demandée %.3f", t)
        self.assertIn("abs(obtenue - vise) > 0.05", t)

    def test_le_message_existe_en_anglais(self):
        import lilian.i18n as i18n
        import lilian.traduction as TR
        ancien = i18n.lang()
        i18n.set_lang("en")
        try:
            r = TR.tr_texte("Image 30 : distance demandée 1.000 Å, obtenue 2.210 Å — la "
                            "contrainte n'a pas tenu contre la répulsion.")
            self.assertIn("requested distance", r)
            self.assertIn("2.210", r)
        finally:
            i18n.set_lang(ancien)


if __name__ == "__main__":
    unittest.main()
