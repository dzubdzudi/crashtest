"""Lot 78 — deux RMSD de ligand, axe du temps reconstruit, ESP qui se contrôle, et le français
qui reste est chiffré plutôt que subi.

Trois façons distinctes de laisser passer du français ont été identifiées : le gabarit formaté
avant traduction, le texte qui ne traverse aucun traducteur (les messages de progression), et le
texte assemblé dans une variable avant d'être posé. Les deux premières sont closes ; la troisième
laisse un arriéré, qu'on mesure ici pour qu'il ne puisse que décroître.
"""
import os
import pathlib
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SRC = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aide_md import charger


def _systeme(rep, n_lig=5, n_res=10):
    """Un petit « complexe » sur disque : dix résidus et un ligand UNK."""
    import mdtraj as mdt
    rng = np.random.RandomState(4)
    lignes, k = [], 0
    for r in range(1, n_res + 1):
        for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
            k += 1
            lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                          % (k, nom, r, 10 + r * 0.9, 10 + rng.uniform(-1, 1),
                             10 + rng.uniform(-1, 1), el))
    for i in range(n_lig):
        k += 1
        lignes.append("HETATM%5d  C%-2d UNK B%4d    %8.3f%8.3f%8.3f  1.00  0.00           C"
                      % (k, i, 1, 14 + i * 0.15, 10.3, 10.2))
    lignes.append("END")
    chemin = os.path.join(rep, "system.pdb")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    return mdt.load(chemin), n_res * 4


class DeuxRmsdDeLigand(unittest.TestCase):
    """Bouger dans la poche et changer de forme sont deux questions distinctes."""

    def setUp(self):
        self.ns = charger(["analyse_trajectory"])

    def _trajectoire(self, glisse=0.0, tord=0.0, n=30):
        import mdtraj as mdt
        import tempfile
        rep = tempfile.mkdtemp()
        base, n_prot = _systeme(rep)
        xyz = np.repeat(base.xyz, n, axis=0)
        for i in range(n):
            if glisse:
                xyz[i, n_prot:, 0] += glisse * i
            if tord:
                xyz[i, -1, 1] += tord * i
        ancien = os.getcwd()
        os.chdir(rep)
        mdt.Trajectory(xyz.astype("float32"), base.top).save_dcd("p.dcd")
        return base, ancien

    def _mesure(self, **kw):
        base, ancien = self._trajectoire(**kw)
        try:
            r = self.ns["analyse_trajectory"]("p", base.top, duree_ns=1.0,
                                              ligand_resnames=("UNK",))
        finally:
            os.chdir(ancien)
        return (np.array(r["rmsd_ligand_nm"]) * 10.0,
                np.array(r["rmsd_ligand_self_nm"]) * 10.0)

    def test_un_ligand_qui_glisse_sans_se_deformer(self):
        """Grand RMSD vis-à-vis de la protéine, nul vis-à-vis de lui-même."""
        contre_prot, contre_soi = self._mesure(glisse=0.02)
        self.assertGreater(contre_prot.max(), 3.0)
        self.assertLess(contre_soi.max(), 0.05)

    def test_un_ligand_immobile_qui_se_tord(self):
        """L'inverse : il ne quitte pas sa place, mais sa forme change."""
        contre_prot, contre_soi = self._mesure(tord=0.01)
        self.assertGreater(contre_soi.max(), 0.3)

    def test_les_deux_courbes_ont_la_meme_longueur(self):
        contre_prot, contre_soi = self._mesure(glisse=0.01)
        self.assertEqual(len(contre_prot), len(contre_soi))


class AxeDuTempsDuRapport(unittest.TestCase):
    """Le rapport ne laisse pas un axe hérité contredire la durée connue."""

    def _rapport(self, time_ps, duree, n=100):
        from lilian.md import rapport_html as RH
        rng = np.random.RandomState(0)
        res = {"time_ps": time_ps,
               "rmsd_nm": [0.08 + 0.004 * i / n for i in range(n)],
               "rmsd_ligand_nm": [0.05 + 0.15 * i / n for i in range(n)],
               "rmsd_ligand_self_nm": [0.01 + 0.002 * rng.rand() for _ in range(n)],
               "contacts": [40.0] * n}
        return RH.construire(res, {"production_ns": duree})

    def test_un_axe_herite_est_corrige(self):
        """LE DÉFAUT SIGNALÉ QUATRE FOIS : le rapport s'accumule et survit aux versions."""
        c = self._rapport([float(i + 1) for i in range(100)], 1.0)
        self.assertAlmostEqual(c["charts"][0]["series"][0]["x"][-1], 1.0, places=2)

    def test_un_axe_deja_juste_n_est_pas_touche(self):
        c = self._rapport([float((i + 1) * 10) for i in range(100)], 1.0)
        self.assertAlmostEqual(c["charts"][0]["series"][0]["x"][-1], 1.0, places=2)

    def test_sans_duree_connue_on_ne_devine_pas(self):
        from lilian.md import rapport_html as RH
        res = {"time_ps": [float(i + 1) for i in range(50)],
               "rmsd_nm": [0.1] * 50, "contacts": [1.0] * 50}
        c = RH.construire(res, {})
        self.assertAlmostEqual(c["charts"][0]["series"][0]["x"][-1], 0.05, places=3)

    def test_la_figure_du_rmsd_interne_existe(self):
        c = self._rapport([float((i + 1) * 10) for i in range(100)], 1.0)
        titres = [g["title"] for g in c["charts"]]
        self.assertTrue(any("internal" in x.lower() for x in titres), titres)

    def test_la_carte_du_rmsd_interne_existe(self):
        c = self._rapport([float((i + 1) * 10) for i in range(100)], 1.0)
        noms = [x[0] for x in c["cards"]]
        self.assertIn("Ligand RMSD (ligand-fitted)", noms)
        self.assertIn("Ligand RMSD (protein-fitted)", noms)


class EspSeControle(unittest.TestCase):
    """Le potentiel d'une molécule neutre s'annule au loin ; sinon la carte est fausse."""

    def test_le_champ_lointain_d_un_systeme_neutre_est_nul(self):
        from lilian.qm import xtb_esp as E
        n, pas = 48, 0.35
        dims = (n, n, n)
        origine = np.array([-(n - 1) * pas / 2.0] * 3)
        r = np.linalg.norm(E.points_de(origine, pas, dims), axis=1).reshape(dims)
        alpha = 1.4
        rho = (alpha / np.pi) ** 1.5 * np.exp(-alpha * r ** 2)
        rho *= 1.0 / (rho.sum() * pas ** 3)
        v = (E.potentiel_nucleaire(origine, pas, dims, np.zeros((1, 3)), np.array([1.0]))
             - E.potentiel_electronique(rho, pas))
        loin = r > 6.0
        self.assertLess(abs(float(v[loin].mean()) * E.HARTREE_KCAL), 1.0)

    def test_le_potentiel_electronique_suit_la_solution_exacte(self):
        from lilian.qm import xtb_esp as E
        n, pas, alpha = 48, 0.35, 1.4
        dims = (n, n, n)
        origine = np.array([-(n - 1) * pas / 2.0] * 3)
        r = np.linalg.norm(E.points_de(origine, pas, dims), axis=1).reshape(dims)
        rho = (alpha / np.pi) ** 1.5 * np.exp(-alpha * r ** 2)
        rho *= 1.0 / (rho.sum() * pas ** 3)
        v = E.potentiel_electronique(rho, pas)
        exact = E.potentiel_gaussienne_exact(r, alpha, 1.0)
        zone = (r > 1.0) & (r < 4.0)
        self.assertLess(float(np.abs(v[zone] - exact[zone]).max()) * E.HARTREE_KCAL, 5.0)

    def test_les_bornes_de_surface_ecartent_les_mailles_aberrantes(self):
        """Au ras d'un noyau le potentiel diverge : ces mailles ne doivent pas fixer l'échelle."""
        from lilian.qm import xtb_esp as E
        rho = np.full((9, 9, 9), 0.002)
        pot = np.zeros((9, 9, 9))
        pot[4, 4, 4] = 50.0
        bas, haut = E._bornes_surface(rho, pot, 0.002)
        self.assertLess(haut, 1.0)
        self.assertGreater(bas, -1.0)

    def test_la_densite_perdue_est_rattrapee(self):
        """Une grille qui ne capte que 90 % de la densité laisse la molécule positive partout."""
        from lilian.qm import xtb_esp as E
        rho = np.full((4, 4, 4), 1.0)
        corrige = E.renormaliser(rho, 7.2, 8.0)
        self.assertAlmostEqual(float(corrige.sum()) / float(rho.sum()), 8.0 / 7.2, places=6)

    def test_un_ecart_demesure_n_est_pas_masque(self):
        """Un facteur loin de 1 n'est plus une queue de densité : le corriger cacherait la faute."""
        from lilian.qm import xtb_esp as E
        rho = np.full((4, 4, 4), 1.0)
        self.assertIs(E.renormaliser(rho, 1.0, 8.0), rho)
        self.assertIs(E.renormaliser(rho, 0.0, 8.0), rho)

    def test_une_grille_juste_n_est_pas_touchee(self):
        from lilian.qm import xtb_esp as E
        rho = np.full((4, 4, 4), 1.0)
        self.assertAlmostEqual(float(E.renormaliser(rho, 8.0, 8.0).sum()), float(rho.sum()),
                               places=9)

    def test_sans_coquille_on_retombe_sur_la_grille(self):
        from lilian.qm import xtb_esp as E
        rho = np.full((5, 5, 5), 1.0)          # aucune maille proche de l'isodensité
        pot = np.linspace(-1.0, 1.0, 125).reshape((5, 5, 5))
        bas, haut = E._bornes_surface(rho, pot, 0.002)
        self.assertAlmostEqual(bas, float(pot.min()), places=6)
        self.assertAlmostEqual(haut, float(pot.max()), places=6)


class FrancaisResiduel(unittest.TestCase):
    """L'arriéré est chiffré : il peut décroître, jamais croître.

    Un plafond vaut mieux qu'une intention. Sans lui, chaque message écrit en français se glisse
    dans le lot suivant et l'interface anglaise se dégrade sans que personne s'en aperçoive avant
    une capture d'écran.
    """

    PLAFONDS = {"francais_non_traduits.py": 2, "francais_assembles.py": 269}

    def _compter(self, outil):
        chemin = SRC / "tools" / outil
        self.assertTrue(chemin.exists(), "détecteur absent : %s" % outil)
        sortie = subprocess.run([sys.executable, str(chemin)], capture_output=True, text=True,
                                timeout=600, cwd=str(SRC))
        derniere = [l for l in sortie.stdout.strip().splitlines() if l.strip()][-1]
        return int(derniere.split()[0])

    def test_aucun_texte_visible_sans_traduction_ne_revient(self):
        n = self._compter("francais_non_traduits.py")
        self.assertLessEqual(n, self.PLAFONDS["francais_non_traduits.py"],
                             "des messages visibles sont repassés en français")

    def test_l_arriere_assemble_ne_croit_pas(self):
        n = self._compter("francais_assembles.py")
        self.assertLessEqual(n, self.PLAFONDS["francais_assembles.py"],
                             "l'arriéré de français assemblé a augmenté")


class LaTraductionResteRapide(unittest.TestCase):
    """La reconnaissance par gabarit ne doit pas coûter plus qu'elle ne rapporte.

    Introduite pour réparer d'un coup deux cent trente-neuf messages, elle confrontait chaque texte
    inconnu aux cinq cents gabarits des tables. Ceux qui portent plusieurs « %s » ont plusieurs
    groupes non gourmands, et sur un texte long une expression régulière de cette forme peut
    repartir en arrière un nombre de fois qui explose avec la longueur. Le balayage de l'interface
    passait de quelques secondes à plus de cinq minutes, et l'application se figeait pendant qu'un
    journal défilait. Un filtre par morceau fixe, une mémoire des réponses et un plafond de
    longueur l'ont ramenée à son coût d'origine — ces tests empêchent la rechute.
    """

    def setUp(self):
        import lilian.i18n as i18n
        self._lang = i18n.lang()
        i18n.set_lang("en")
        import lilian.traduction as TR
        TR._preparer_motifs()
        TR._DEJA_VU.clear()

    def tearDown(self):
        import lilian.i18n as i18n
        i18n.set_lang(self._lang)

    def test_un_texte_long_et_inconnu_ne_coute_rien(self):
        import time
        import lilian.traduction as TR
        long = ("Un texte français très long qui ne correspond à aucun gabarit mais qui contient "
                "des mots communs %s et des nombres 42 ") * 8
        t0 = time.perf_counter()
        for i in range(200):
            TR.tr_texte(long + str(i))
        ecoule = time.perf_counter() - t0
        self.assertLess(ecoule, 2.0,
                        "la reconnaissance par gabarit repart en arrière : %.1f s" % ecoule)

    def test_beaucoup_de_textes_courts_restent_rapides(self):
        import time
        import lilian.traduction as TR
        t0 = time.perf_counter()
        for i in range(2000):
            TR.tr_texte("image %d/%d" % (i, 100))
        ecoule = time.perf_counter() - t0
        self.assertLess(ecoule, 3.0, "%.1f s pour 2000 textes courts" % ecoule)

    def test_la_memoire_evite_de_recommencer(self):
        import time
        import lilian.traduction as TR
        s = "Zéro est correct : le ligand a quitté la poche (3.43 nm)."
        TR._DEJA_VU.clear()
        t0 = time.perf_counter()
        TR.tr_texte(s)
        premier = time.perf_counter() - t0
        t0 = time.perf_counter()
        for _ in range(500):
            TR.tr_texte(s)
        self.assertLess(time.perf_counter() - t0, max(0.5, premier * 50))

    def test_la_traduction_reste_juste(self):
        """La vitesse ne doit pas s'acheter au prix d'une traduction manquée."""
        import lilian.traduction as TR
        r = TR.tr_texte("Zéro est correct : le ligand a quitté la poche (3.43 nm).")
        self.assertIn("3.43 nm", r)
        self.assertNotIn("Zéro", r)

    def test_le_plafond_de_longueur_laisse_passer_les_textes_de_table(self):
        """Aucun gabarit réel ne doit tomber sous le plafond."""
        import lilian.traduction as TR
        TR._preparer_motifs()
        trop_longs = [fr for fr in TR.FR_EN if "%" in fr and len(fr) > TR._LONGUEUR_MAX]
        self.assertEqual(trop_longs, [], "des gabarits dépassent le plafond de longueur")


class RaccourcisElements(unittest.TestCase):
    """Frapper la lettre d'un élément le choisit, sauf P qui sert ailleurs."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _fenetre(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.show()
        self.app.processEvents()
        w.a_des_modifications = lambda: False
        return w

    def test_p_est_ecarte(self):
        from lilian.ui import raccourcis_outils as R
        self.assertNotIn("P", R.ELEMENTS_UNE_LETTRE)

    def test_les_symboles_a_deux_lettres_sont_ecartes(self):
        from lilian.ui import raccourcis_outils as R
        self.assertTrue(all(len(s) == 1 for s in R.ELEMENTS_UNE_LETTRE))

    def test_la_lettre_choisit_l_element_en_3d(self):
        w = self._fenetre()
        try:
            w.view3d._choisir_element("N")
            self.app.processEvents()
            self.assertEqual(w.view3d.el_combo.currentText(), "N")
            self.assertEqual(w.view3d.tool, "draw")
        finally:
            w.close()

    def test_la_lettre_choisit_l_element_en_2d(self):
        w = self._fenetre()
        try:
            w.view2d.choose_element("O")
            self.app.processEvents()
            self.assertEqual(w.view2d.element, "O")
            self.assertEqual(w.view2d.tool, "draw")
        finally:
            w.close()


class PlaceAuxResultats(unittest.TestCase):
    """Rouvrir un résultat lui donne la place, à chaque fois."""

    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _fenetre(self):
        from lilian.chem import rdkit_bridge as rb
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        m = rb.from_smiles("CCO")
        rb.embed_3d_from_2d(m)
        w.set_current(m)
        w.show()
        self.app.processEvents()
        w.a_des_modifications = lambda: False
        return w

    def test_le_partage_se_refait_a_chaque_fois(self):
        """LE DÉFAUT SIGNALÉ TROIS FOIS : il ne se faisait qu'une fois par session."""
        w = self._fenetre()
        try:
            c = w.calc
            # Premier résultat de la session : le partage se fait, et `_results_room` passe à vrai.
            c._give_room_to_results(force=True, pour_lecture=True)
            self.app.processEvents()
            self.assertTrue(c._results_room)
            # L'utilisateur replie ensuite les figures. Qt écrête les tailles à la hauteur réelle,
            # donc on vise la totalité : ce qui compte est qu'il ne reste RIEN aux figures.
            c.split.setSizes([c.split.height() or 900, 0, 0])
            self.app.processEvents()
            self.assertEqual(c.split.sizes()[1], 0, "préalable : les figures doivent être repliées")
            # Réouverture d'un résultat : c'est ici que le partage ne se refaisait pas.
            c._give_room_to_results(force=True, pour_lecture=True)
            self.app.processEvents()
            tailles = c.split.sizes()
            self.assertGreater(tailles[1], 0,
                               "les figures restent écrasées : le partage ne s'est pas refait")
            self.assertGreater(tailles[1], tailles[0],
                               "les figures n'ont pas la plus grande part en lecture")
        finally:
            w.close()

    def test_sans_force_le_partage_reste_celui_de_l_utilisateur(self):
        """On ne bouscule pas une disposition choisie à la main sans raison."""
        w = self._fenetre()
        try:
            c = w.calc
            c._give_room_to_results(force=True)
            self.app.processEvents()
            c.split.setSizes([700, 100, 50])
            avant = c.split.sizes()
            c._give_room_to_results()
            self.app.processEvents()
            self.assertEqual(c.split.sizes(), avant)
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
