"""Lot 83 — les cinq briques de criblage demandées le 28 décembre.

Protonation et tautomère selon le pH, ADMET par règles publiées, similarité de Tanimoto, tri par
diversité en cases physico-chimiques, filtre pharmacophorique en trois dimensions — et le bouton
qui dit combien de molécules restent avant d'engager l'étape suivante.
"""
import csv
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from lilian.screen import blocks as B
from lilian.screen import chimie as C
from lilian.screen import pipeline as P


class LaProtonationSuitLePh(unittest.TestCase):
    """« protonation et tautomère selon pH »."""

    def forme(self, smiles, ph=7.4):
        return C.etat_de_protonation(smiles, ph)

    def test_un_acide_carboxylique_est_charge_a_ph_physiologique(self):
        r = self.forme("CC(=O)O")
        self.assertEqual(r["charge_ph"], -1)
        self.assertIn("[O-]", r["smiles_ph"])

    def test_une_amine_aliphatique_est_protonee(self):
        """LE DÉFAUT CORRIGÉ : le motif était écrit sur deux littéraux voisins.

        Python les recollait bout à bout et la dernière exclusion se retrouvait HORS du crochet :
        le motif devenait invalide, RDKit rendait None, et AUCUNE amine n'était jamais protonée —
        l'éthylamine ressortait neutre à pH 7,4, ce qui est faux de plus de trois unités.
        """
        r = self.forme("CCN")
        self.assertEqual(r["charge_ph"], +1)
        self.assertIn("+", r["smiles_ph"])

    def test_tous_les_motifs_de_la_table_sont_valides(self):
        """Un SMARTS fautif ne lève pas : il rend None, et la règle disparaît en silence."""
        from rdkit import Chem
        for nom, smarts, _pka in list(C.ACIDES) + list(C.BASES):
            self.assertIsNotNone(Chem.MolFromSmarts(smarts), "motif invalide : %s" % nom)

    def test_une_guanidine_ne_porte_qu_une_charge(self):
        """Une guanidine CONTIENT une amidine, qui contient une amine : sans mémoire des atomes
        déjà chargés, les trois règles s'appliquaient et le guanidinium sortait à +2."""
        self.assertEqual(self.forme("NC(=N)N")["charge_ph"], +1)

    def test_un_amide_n_est_pas_une_amine(self):
        self.assertEqual(self.forme("CC(=O)Nc1ccccc1")["charge_ph"], 0)

    def test_un_phenol_reste_neutre_a_ph_physiologique(self):
        """pKa ≈ 10 : à pH 7,4 la forme neutre est majoritaire, et c'est bien ce qu'on veut."""
        self.assertEqual(self.forme("c1ccccc1O")["charge_ph"], 0)

    def test_le_meme_phenol_est_charge_a_ph_12(self):
        self.assertEqual(self.forme("c1ccccc1O", ph=12.0)["charge_ph"], -1)

    def test_un_groupe_au_bord_de_son_pka_est_signale(self):
        """Tout près du pKa les deux formes coexistent : on le dit au lieu de trancher."""
        self.assertIn("imidazole", self.forme("c1c[nH]cn1", ph=7.4)["note_pka"])

    def test_un_smiles_illisible_ne_fait_pas_tomber_le_criblage(self):
        self.assertIn("erreur", self.forme("ceci n'est pas un smiles"))

    def test_le_tautomere_canonique_est_rendu(self):
        r = C.tautomere_principal("CC(=O)CC(=O)C")
        self.assertTrue(r["smiles_tautomere"])
        self.assertGreater(r["n_tautomeres"], 1)


class LAdmetEstFaitDeReglesCitables(unittest.TestCase):
    """« ADMET » — descripteurs et règles publiées, pas des prédictions de modèle appris."""

    ASPIRINE = "CC(=O)Oc1ccccc1C(=O)O"

    def test_les_descripteurs_usuels_sont_la(self):
        a = C.admet(self.ASPIRINE)
        for k in ("mw", "logp", "tpsa", "hbd", "hba", "qed", "fsp3", "molar_refractivity"):
            self.assertIn(k, a)
        self.assertAlmostEqual(a["mw"], 180.16, places=1)

    def test_esol_reproduit_l_equation_publiee(self):
        """logS = 0,16 − 0,63·clogP − 0,0062·MW + 0,066·RB − 0,74·AP (Delaney, 2004)."""
        from rdkit import Chem
        from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors
        mol = Chem.MolFromSmiles(self.ASPIRINE)
        ar = sum(1 for at in mol.GetAtoms() if at.GetIsAromatic()) / mol.GetNumHeavyAtoms()
        attendu = (0.16 - 0.63 * Crippen.MolLogP(mol) - 0.0062 * Descriptors.MolWt(mol)
                   + 0.066 * rdMolDescriptors.CalcNumRotatableBonds(mol) - 0.74 * ar)
        self.assertAlmostEqual(C.esol_logS(mol), attendu, places=6)

    def test_le_logd_tient_compte_de_la_charge(self):
        """Présenter le logP d'une forme neutre pour une molécule ionisée est l'erreur courante."""
        neutre = C.admet(self.ASPIRINE, charge_ph=0)["logd_ph"]
        charge = C.admet(self.ASPIRINE, charge_ph=-1)["logd_ph"]
        self.assertLess(charge, neutre)

    def test_les_violations_sont_comptees_et_non_tranchees(self):
        """Compter permet d'en tolérer ; un verdict binaire ne le permet pas."""
        gros = C.admet("C" * 60)
        self.assertGreaterEqual(gros["lipinski_violations"], 1)
        self.assertEqual(C.admet("CCO")["lipinski_violations"], 0)

    def test_chaque_regle_publiee_a_sa_colonne(self):
        a = C.admet(self.ASPIRINE)
        for k in ("lipinski_violations", "veber_violations", "ghose_violations",
                  "egan_violations", "muegge_violations", "ro3_violations",
                  "leadlike_violations", "bbb_likely"):
            self.assertIn(k, a)

    def test_les_alertes_sont_comptees_catalogue_par_catalogue(self):
        r = C.alertes_structurales(self.ASPIRINE, ("BRENK", "NIH", "PAINS"))
        for k in ("alert_brenk", "alert_nih", "alert_pains", "alertes_total"):
            self.assertIn(k, r)
        self.assertEqual(r["alertes_total"],
                         r["alert_brenk"] + r["alert_nih"] + r["alert_pains"])


class LaSimilariteDeTanimoto(unittest.TestCase):
    ASPIRINE = "CC(=O)Oc1ccccc1C(=O)O"

    def refs(self):
        return [("aspirine", C.empreinte(self.ASPIRINE))]

    def test_une_molecule_est_identique_a_elle_meme(self):
        self.assertEqual(C.tanimoto(self.ASPIRINE, self.refs())["tanimoto_max"], 1.0)

    def test_une_molecule_etrangere_est_loin(self):
        self.assertLess(C.tanimoto("CCCCCC", self.refs())["tanimoto_max"], 0.2)

    def test_la_reference_la_plus_proche_est_nommee(self):
        refs = [("hexane", C.empreinte("CCCCCC")), ("aspirine", C.empreinte(self.ASPIRINE))]
        self.assertEqual(C.tanimoto(self.ASPIRINE, refs)["tanimoto_ref"], "aspirine")

    def test_sans_reference_la_valeur_est_vide_et_non_zero(self):
        """Zéro voudrait dire « aucune ressemblance » ; l'absence de référence n'est pas cela."""
        self.assertIsNone(C.tanimoto(self.ASPIRINE, [])["tanimoto_max"])


class LeTriParDiversite(unittest.TestCase):
    """« pour diversité faire un système de tri selon environnement physicochimique »."""

    def lot(self, n=300):
        import random
        rng = random.Random(0)
        return [{"mw": 150 + rng.random() * 400, "logp": -1 + rng.random() * 6,
                 "tpsa": rng.random() * 160, "score": rng.random()} for _ in range(n)]

    def test_une_case_ne_garde_pas_plus_que_demande(self):
        bornes = C.bornes_par_defaut()
        gardes, compte = C.repartir_en_cases(self.lot(), bornes, par_case=2)
        self.assertLessEqual(len(gardes), 2 * compte["cases_occupees"])

    def test_le_tri_reduit_vraiment_le_lot(self):
        """Garder « les mille meilleures » donne mille analogues ; c'est ce qu'on veut éviter."""
        lot = self.lot()
        gardes, _c = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=1)
        self.assertLess(len(gardes), len(lot))

    def test_la_colonne_de_notes_decide_qui_reste(self):
        lot = [{"mw": 200, "logp": 1.0, "tpsa": 50, "score": s} for s in (0.1, 0.9, 0.5)]
        gardes, _c = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=1,
                                         colonne="score", meilleur_grand=True)
        self.assertEqual(gardes, [1], "la mieux notée de la case n'a pas été gardée")

    def test_sans_colonne_le_tirage_est_reproductible(self):
        lot = self.lot()
        a, _ = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=2, graine=7)
        b, _ = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=2, graine=7)
        self.assertEqual(a, b, "une graine fixe doit donner le même tirage")

    def test_deux_graines_donnent_des_choix_differents(self):
        lot = self.lot()
        a, _ = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=1, graine=1)
        b, _ = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=1, graine=2)
        self.assertNotEqual(a, b)

    def test_une_molecule_sans_valeur_est_comptee_a_part(self):
        lot = [{"mw": 200, "logp": 1.0, "tpsa": 50}, {"mw": None, "logp": 1.0, "tpsa": 50}]
        _g, compte = C.repartir_en_cases(lot, C.bornes_par_defaut(), par_case=5)
        self.assertEqual(compte["sans_valeur"], 1)

    def test_les_reperes_de_la_chimiotheque_sont_rendus(self):
        """Sans eux on ne sait pas où poser les bornes : elles ne sont comparables qu'une fois posées."""
        r = C.reperes_de_la_chimiotheque([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertEqual(r["min"], 1.0)
        self.assertEqual(r["median"], 3.0)
        self.assertEqual(r["max"], 5.0)
        self.assertEqual(r["n"], 5)


class LeFiltrePharmacophorique(unittest.TestCase):
    """« filtrer selon pharmacophore (exiger cycle aromatique, à une certaine distance d'un HBA) »."""

    CONTRAINTE = [{"a": "Aromatic", "b": "Acceptor", "dmin": 2.0, "dmax": 8.0}]

    def test_une_molecule_sans_la_caracteristique_est_refusee(self):
        r = C.satisfait_pharmacophore("CCCCCC", self.CONTRAINTE, n_conformeres=4)
        self.assertEqual(r["pharmacophore_ok"], 0)
        self.assertIn("absente", r["pharmacophore_note"])

    def test_une_molecule_qui_porte_les_deux_passe(self):
        r = C.satisfait_pharmacophore("CC(=O)Oc1ccccc1C(=O)O", self.CONTRAINTE, n_conformeres=6)
        self.assertEqual(r["pharmacophore_ok"], 1)

    def test_une_distance_impossible_refuse_la_molecule(self):
        """Le refus porte sur la géométrie, pas sur la présence des caractéristiques."""
        loin = [{"a": "Aromatic", "b": "Acceptor", "dmin": 40.0, "dmax": 50.0}]
        r = C.satisfait_pharmacophore("CC(=O)Oc1ccccc1C(=O)O", loin, n_conformeres=6)
        self.assertEqual(r["pharmacophore_ok"], 0)
        self.assertIn("distances", r["pharmacophore_note"])

    def test_toutes_les_contraintes_doivent_tenir_ensemble(self):
        """LE CŒUR DE LA BRIQUE : les contraintes valent sur UN MÊME conformère.

        Une molécule qui satisfait la première et pas la seconde doit être refusée. Si le code se
        contentait d'une contrainte satisfaite sur l'ensemble, exiger « un aromatique près d'un
        accepteur ET un donneur à telle distance » laisserait passer tout ce qui remplit l'une
        OU l'autre — c'est-à-dire presque tout, et le filtre ne filtrerait plus rien.
        """
        possible = {"a": "Aromatic", "b": "Acceptor", "dmin": 2.0, "dmax": 8.0}
        impossible = {"a": "Aromatic", "b": "Acceptor", "dmin": 40.0, "dmax": 50.0}
        seule = C.satisfait_pharmacophore("CC(=O)Oc1ccccc1C(=O)O", [possible], n_conformeres=6)
        self.assertEqual(seule["pharmacophore_ok"], 1, "la contrainte tenable doit passer seule")
        ensemble = C.satisfait_pharmacophore("CC(=O)Oc1ccccc1C(=O)O",
                                             [possible, impossible], n_conformeres=6)
        self.assertEqual(ensemble["pharmacophore_ok"], 0,
                         "une contrainte intenable doit refuser la molécule")

    def test_sans_contrainte_tout_passe(self):
        self.assertEqual(C.satisfait_pharmacophore("CCO", [], n_conformeres=2)["pharmacophore_ok"], 1)

    def test_le_conformere_retenu_est_nomme(self):
        """Les contraintes valent sur UN MÊME conformère : la molécule ne peut pas adopter deux
        formes à la fois, et savoir laquelle convient est ce qu'on emporte vers le docking."""
        r = C.satisfait_pharmacophore("CC(=O)Oc1ccccc1C(=O)O", self.CONTRAINTE, n_conformeres=6)
        self.assertIn("pharmacophore_conformere", r)

    def test_les_contraintes_se_lisent_depuis_le_texte(self):
        c = P.lire_contraintes("Aromatic-Acceptor:4.0-7.0 ; Donor-Acceptor:2.5-5")
        self.assertEqual(len(c), 2)
        self.assertEqual(c[0], {"a": "Aromatic", "b": "Acceptor", "dmin": 4.0, "dmax": 7.0})

    def test_une_contrainte_mal_ecrite_est_ignoree_sans_tout_faire_tomber(self):
        self.assertEqual(P.lire_contraintes("n'importe quoi ; Aromatic-Donor:3-6"),
                         [{"a": "Aromatic", "b": "Donor", "dmin": 3.0, "dmax": 6.0}])


class LesBriquesSontDansLeCatalogue(unittest.TestCase):

    ATTENDUES = ("protonation", "admet", "tanimoto", "diversity", "pharmacophore")

    def test_les_cinq_briques_existent(self):
        for k in self.ATTENDUES:
            self.assertIn(k, B.BY_KIND, "la brique %s manque au catalogue" % k)

    def test_chacune_se_decrit(self):
        """Ce qui est écrit sur la brique est ce qu'on lit sans rien cliquer."""
        for k in self.ATTENDUES:
            d = B.BY_KIND[k]
            self.assertTrue(d.label and d.help and d.short and d.purpose)
            self.assertTrue(d.label_en, "le Materials and Methods a besoin du nom anglais")
            self.assertIn(d.difficulty, (1, 2, 3, 4, 5))

    def test_chacune_a_un_reglage_par_defaut_utilisable(self):
        for k in self.ATTENDUES:
            blk = B.default_block(k)
            self.assertEqual(blk["kind"], k)
            self.assertIsInstance(blk.get("params"), dict)


class LaChaineEnchaineLesNouvellesBriques(unittest.TestCase):

    MOLECULES = ["CC(=O)Oc1ccccc1C(=O)O", "CCN", "c1ccccc1O", "NC(=N)N", "CCCCCCCC",
                 "CC(=O)Nc1ccc(O)cc1", "c1ccc2ccccc2c1", "OC(=O)c1ccccc1O",
                 "CN1C=NC2=C1C(=O)N(C)C(=O)N2C", "CCOc1ccccc1"]

    def dossier(self):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(__import__("shutil").rmtree, d, True)
        f = d / "lot.csv"
        with open(f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "SMILES"])
            for i, s in enumerate(self.MOLECULES):
                w.writerow(["M%d" % i, s])
        return d, f

    def lancer(self, blocs):
        d, f = self.dossier()
        chaine = [{"kind": "csv", "params": {"path": str(f)}}] + blocs
        res = P.run_chain(chaine, d, resume=False)
        return res, res.get("rows") or []

    def test_la_protonation_remplace_la_forme_pour_la_suite(self):
        """Docker une forme neutre d'un acide qui est un carboxylate à pH 7,4, c'est se tromper
        de molécule : la charge change les interactions électrostatiques du site."""
        _res, rows = self.lancer([{"kind": "protonation",
                                   "params": {"ph": 7.4, "tautomere": False, "remplacer": True}}])
        aspirine = [r for r in rows if r["ID"] == "M0"][0]
        self.assertIn("[O-]", str(aspirine["canonical"]))
        self.assertIn("smiles_avant_ph", aspirine)

    def test_la_protonation_peut_seulement_noter_sans_remplacer(self):
        _res, rows = self.lancer([{"kind": "protonation",
                                   "params": {"ph": 7.4, "tautomere": False, "remplacer": False}}])
        aspirine = [r for r in rows if r["ID"] == "M0"][0]
        self.assertNotIn("[O-]", str(aspirine["canonical"]))
        self.assertIn("[O-]", str(aspirine["smiles_ph"]))

    def test_l_admet_remplit_ses_colonnes(self):
        _res, rows = self.lancer([{"kind": "admet", "params": {"ph": 7.4, "alertes": "BRENK"}}])
        self.assertTrue(all("qed" in r for r in rows))

    def test_un_filtre_admet_ecarte_vraiment(self):
        _res, rows = self.lancer([{"kind": "admet", "params": {"ph": 7.4, "alertes": "aucun"},
                                   "filters": {"qed": {"on": True, "min": 0.99, "max": None}}}])
        self.assertTrue([r for r in rows if r.get("_out")], "aucune molécule écartée")

    def test_la_similarite_sans_reference_le_dit_au_lieu_de_remplir_des_vides(self):
        """Une colonne vide se lirait comme « aucune ressemblance »."""
        res, _rows = self.lancer([{"kind": "tanimoto", "params": {"references": ""}}])
        stats = [s for s in res.get("stats") or [] if s.get("kind") == "tanimoto"]
        self.assertTrue(stats and stats[0].get("sans_reference"))

    def test_la_similarite_note_la_reference(self):
        _res, rows = self.lancer([{"kind": "tanimoto",
                                   "params": {"references": "aspi=CC(=O)Oc1ccccc1C(=O)O"}}])
        aspirine = [r for r in rows if r["ID"] == "M0"][0]
        self.assertEqual(aspirine["tanimoto_ref"], "aspi")
        self.assertEqual(aspirine["tanimoto_max"], 1.0)

    def test_la_diversite_calcule_ses_grandeurs_meme_sans_bloc_physico_chimique(self):
        """La brique doit servir sans qu'on ait pensé à poser « Physico-chimie » avant elle."""
        _res, rows = self.lancer([{"kind": "diversity",
                                   "params": {"bornes_mw": "150;250", "bornes_logp": "1",
                                              "bornes_tpsa": "40", "par_case": 1}}])
        self.assertTrue(all(isinstance(r.get("mw"), (int, float)) for r in rows))
        self.assertTrue(all("case_mw" in r for r in rows))

    def test_la_diversite_declare_ses_sorties(self):
        """Sans cela le tableau « combien en reste-t-il ? » affichait un tiret sur la seule
        ligne qui écarte des molécules — celle qu'on voulait lire."""
        res, _rows = self.lancer([{"kind": "diversity",
                                   "params": {"bornes_mw": "150;250", "bornes_logp": "1",
                                              "bornes_tpsa": "40", "par_case": 1}}])
        stats = [s for s in res.get("stats") or [] if s.get("kind") == "diversity"][0]
        self.assertIsInstance(stats.get("sorties"), int)
        self.assertLess(stats["sorties"], stats["entrees"])

    def test_le_pharmacophore_ecarte_et_dit_pourquoi(self):
        _res, rows = self.lancer([{"kind": "pharmacophore",
                                   "params": {"contraintes": "Aromatic-Acceptor:4.0-7.0",
                                              "n_conformeres": 5, "drop": True}}])
        ecartees = [r for r in rows if r.get("_out")]
        self.assertTrue(ecartees)
        self.assertTrue(all("pharmacophore" in str(r["_out"]) for r in ecartees))

    def test_le_pharmacophore_peut_seulement_noter(self):
        _res, rows = self.lancer([{"kind": "pharmacophore",
                                   "params": {"contraintes": "Aromatic-Acceptor:4.0-7.0",
                                              "n_conformeres": 5, "drop": False}}])
        self.assertFalse([r for r in rows if r.get("_out")])
        self.assertTrue(all("pharmacophore_ok" in r for r in rows))

    def test_les_bornes_se_lisent_avec_virgule_ou_point_virgule(self):
        self.assertEqual(P._nombres("150;250;350"), [150.0, 250.0, 350.0])
        self.assertEqual(P._nombres("150, 250 , 350"), [150.0, 250.0, 350.0])
        self.assertEqual(P._nombres("150;abc;250"), [150.0, 250.0])


if __name__ == "__main__":
    unittest.main()


class LeBoutonCombienEnResteTIl(unittest.TestCase):
    """« il faudrait pouvoir cliquer "how many compounds left" … c'est important »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def fenetre(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        self.addCleanup(w.close)
        return w

    def fichier(self, n=40):
        import shutil
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        f = d / "lot.csv"
        base = ["CC(=O)Oc1ccccc1C(=O)O", "CCN", "c1ccccc1O", "NC(=N)N", "CCCCCCCC",
                "CC(=O)Nc1ccc(O)cc1", "c1ccc2ccccc2c1", "OC(=O)c1ccccc1O",
                "CN1C=NC2=C1C(=O)N(C)C(=O)N2C", "CCOc1ccccc1"]
        with open(f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "SMILES"])
            for i in range(n):
                w.writerow(["M%d" % i, base[i % len(base)]])
        return f

    def _messages(self):
        from PySide6.QtWidgets import QMessageBox
        vus = []
        original = QMessageBox.exec

        def faux(self_b):
            vus.append((self_b.text(), self_b.informativeText()))
            return QMessageBox.Ok

        QMessageBox.exec = faux
        self.addCleanup(lambda: setattr(QMessageBox, "exec", original))
        return vus

    def test_il_faut_un_fichier_d_entree(self):
        w = self.fenetre()
        w.chain = [{"kind": "csv", "params": {"path": ""}}]
        vus = self._messages()
        w._combien_reste(0)
        self.assertEqual(len(vus), 1)
        self.assertIn("CSV", vus[0][0])

    def test_le_compte_donne_un_tableau_etape_par_etape(self):
        """Un criblage se règle à l'aveugle : savoir ce qui reste AVANT de payer l'étape suivante
        est ce qui permet de desserrer une borne au bon moment."""
        w = self.fenetre()
        f = self.fichier()
        w.chain = [{"kind": "csv", "params": {"path": str(f)}},
                   {"kind": "admet", "params": {"ph": 7.4, "alertes": "aucun"},
                    "filters": {"qed": {"on": True, "min": 0.5, "max": None}}}]
        vus = self._messages()
        w._combien_reste(1)
        texte = vus[0][0]
        self.assertIn("survivent", texte)
        self.assertIn("ADMET", texte)

    def test_le_criblage_lui_meme_n_est_pas_lance(self):
        w = self.fenetre()
        f = self.fichier()
        w.chain = [{"kind": "csv", "params": {"path": str(f)}}]
        vus = self._messages()
        w._combien_reste(0)
        self.assertIn("pas été lancé", vus[0][1])

    def test_les_reperes_apparaissent_pour_la_diversite(self):
        """Des bornes fixes sont comparables, mais on ne sait pas où les poser sans voir le lot."""
        w = self.fenetre()
        f = self.fichier()
        w.chain = [{"kind": "csv", "params": {"path": str(f)}},
                   {"kind": "diversity", "params": {"bornes_mw": "150;250", "bornes_logp": "1",
                                                    "bornes_tpsa": "40", "par_case": 1}}]
        vus = self._messages()
        w._combien_reste(1)
        self.assertIn("médiane", vus[0][0])
        self.assertIn("Masse molaire", vus[0][0])

    def test_l_echantillon_est_borne(self):
        """Compter sur le lot entier reviendrait à faire le criblage pour savoir s'il faut le faire."""
        self.assertLessEqual(type(self.fenetre()).ECHANTILLON, 2000)

    def test_le_nombre_de_lignes_du_fichier_est_lu(self):
        w = self.fenetre()
        self.assertEqual(w._compter_lignes(str(self.fichier(25))), 25)


class LesNouvellesBriquesParlentAnglais(unittest.TestCase):
    """« la quasi totalité des utilisateurs seront anglophones »."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        import lilian.i18n as i18n
        import lilian.traduction as TR
        self.ancienne = i18n.lang()
        i18n.set_lang("en")
        TR.installer(self.app)
        self.addCleanup(lambda: i18n.set_lang(self.ancienne))

    NOUVELLES = ("protonation", "admet", "tanimoto", "diversity", "pharmacophore")

    def test_tout_ce_qui_est_ecrit_sur_la_brique_est_traduit(self):
        """Ce sont ces textes qu'on lit sans rien cliquer, et qu'on retrouve sur une capture."""
        from lilian.traduction import tr_texte
        restes = []
        for k in self.NOUVELLES:
            d = B.BY_KIND[k]
            for champ in ("label", "short", "purpose", "help", "cost"):
                v = getattr(d, champ)
                if v and tr_texte(v) == v and any(c in v for c in "éèêàçùûôîï"):
                    restes.append("%s.%s" % (k, champ))
        self.assertEqual(restes, [], "textes restés en français : %s" % restes)

    def test_les_reglages_et_les_grandeurs_sont_traduits(self):
        from lilian.traduction import tr_texte
        restes = []
        for k in self.NOUVELLES:
            d = B.BY_KIND[k]
            for prm in d.params:
                if tr_texte(prm.label) == prm.label and any(c in prm.label for c in "éèêàçùûôîï"):
                    restes.append("%s/%s" % (k, prm.key))
            for met in d.metrics:
                if tr_texte(met.label) == met.label and any(c in met.label for c in "éèêàçùûôîï"):
                    restes.append("%s:%s" % (k, met.key))
        self.assertEqual(restes, [], "réglages restés en français : %s" % restes)


class ChaqueBriqueTientSurUnLotVarie(unittest.TestCase):
    """« fais des tests de chaque brique avec un csv varié pour t'assurer que tout marche ».

    LE LOT CI-DESSOUS EST CHOISI POUR FAIRE MAL, pas pour faire joli. Il mélange des médicaments
    courants, un sel, un zwitterion, un composé sans aucun cycle, un macrocycle, une molécule à
    plusieurs centres stéréogènes, un fragment minuscule, un atome isolé, un SMILES illisible et
    une ligne vide. Un criblage qui ne survit qu'à des molécules bien élevées ne survivra pas à une
    chimiothèque réelle, où ces cas sont la règle et non l'exception.
    """

    LOT = [
        ("aspirine", "CC(=O)Oc1ccccc1C(=O)O"),
        ("cafeine", "CN1C=NC2=C1C(=O)N(C)C(=O)N2C"),
        ("paracetamol", "CC(=O)Nc1ccc(O)cc1"),
        ("ibuprofene", "CC(C)Cc1ccc(cc1)C(C)C(=O)O"),
        ("benzamidine", "NC(=N)c1ccccc1"),
        ("glycine_zwitterion", "[NH3+]CC(=O)[O-]"),
        ("sel_de_sodium", "CC(=O)[O-].[Na+]"),
        ("sans_cycle", "CCCCCCCCCCCCO"),
        ("macrocycle", "C1CCCCCCCCCCCCCCC1"),
        ("stereo_multiple", "C[C@H](O)[C@@H](N)C(=O)O"),
        ("fragment", "c1ccccc1"),
        ("atome_isole", "[Na+]"),
        ("tres_gros", "CC(=O)Oc1ccccc1C(=O)OCCOc1ccc(cc1)C(=O)Nc1ccc(cc1)S(=O)(=O)N"),
        ("phosphate", "OP(=O)(O)OCC"),
        ("tetrazole", "c1nn[nH]n1"),
        ("illisible", "ceci n'est pas un smiles"),
        ("vide", ""),
    ]

    def dossier(self):
        import shutil
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        f = d / "varie.csv"
        with open(f, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "SMILES"])
            for nom, smi in self.LOT:
                w.writerow([nom, smi])
        return d, f

    def lancer(self, bloc, **kw):
        d, f = self.dossier()
        chaine = [{"kind": "csv", "params": {"path": str(f), "skip_invalid": True}}, bloc]
        res = P.run_chain(chaine, d, resume=False, **kw)
        return res, res.get("rows") or []

    # ------------------------------------------------------------------ brique par brique
    def test_protonation(self):
        res, rows = self.lancer({"kind": "protonation",
                                 "params": {"ph": 7.4, "tautomere": True, "remplacer": True}})
        self.assertTrue(rows)
        self.assertFalse(res.get("error"))
        charges = {r["ID"]: r.get("charge_ph") for r in rows}
        self.assertEqual(charges.get("aspirine"), -1, "l'acide doit être déprotoné")
        self.assertEqual(charges.get("benzamidine"), +1, "l'amidine doit être protonée")
        self.assertEqual(charges.get("cafeine"), 0, "les amides ne sont pas des amines")

    def test_protonation_ne_touche_pas_a_un_zwitterion_deja_ecrit(self):
        """Les charges portées par le SMILES d'entrée sont une donnée, pas une hypothèse."""
        _res, rows = self.lancer({"kind": "protonation", "params": {"ph": 7.4}})
        z = [r for r in rows if r["ID"] == "glycine_zwitterion"][0]
        self.assertEqual(z.get("charge_ph"), 0)

    def test_admet(self):
        res, rows = self.lancer({"kind": "admet", "params": {"ph": 7.4,
                                                             "alertes": "BRENK+NIH+PAINS"}})
        self.assertFalse(res.get("error"))
        # Les lignes écartées dès la lecture n'ont aucune valeur, et c'est normal : la brique ne
        # les a jamais vues. On ne juge que ce qui lui est effectivement parvenu.
        for r in P.alive(rows):
            for k in ("mw", "logp", "tpsa", "qed", "logs_esol"):
                self.assertIsNotNone(r.get(k), "%s manque pour %s" % (k, r["ID"]))

    def test_admet_sur_un_atome_isole(self):
        """Un ion sodium n'a ni cycle ni liaison rotable : rien ne doit lever pour autant."""
        _res, rows = self.lancer({"kind": "admet", "params": {"alertes": "aucun"}})
        na = [r for r in P.alive(rows) if r["ID"] == "atome_isole"]
        if na:
            self.assertIsNotNone(na[0].get("mw"))

    def test_tanimoto(self):
        res, rows = self.lancer({"kind": "tanimoto",
                                 "params": {"references": "aspi=CC(=O)Oc1ccccc1C(=O)O"}})
        self.assertFalse(res.get("error"))
        self.assertEqual([r for r in rows if r["ID"] == "aspirine"][0]["tanimoto_max"], 1.0)
        self.assertTrue(all("tanimoto_max" in r for r in P.alive(rows)))

    def test_diversite_par_largeur(self):
        res, rows = self.lancer({"kind": "diversity",
                                 "params": {"largeur_mw": 50.0, "largeur_logp": 0.5,
                                            "largeur_tpsa": 10.0, "par_case": 1}})
        self.assertFalse(res.get("error"))
        self.assertTrue(P.alive(rows), "le tri par diversité a tout écarté")

    def test_pharmacophore(self):
        res, rows = self.lancer({"kind": "pharmacophore",
                                 "params": {"contraintes": "Aromatic-Acceptor:3.0-8.0",
                                            "n_conformeres": 4, "drop": False}})
        self.assertFalse(res.get("error"))
        self.assertTrue(all("pharmacophore_ok" in r for r in P.alive(rows)))

    def test_pharmacophore_sur_une_molecule_sans_conformere_possible(self):
        """Un atome isolé ne donne aucun conformère : la brique doit le dire, pas lever."""
        r = C.satisfait_pharmacophore("[Na+]", [{"a": "Aromatic", "b": "Acceptor",
                                                 "dmin": 2.0, "dmax": 6.0}], n_conformeres=3)
        self.assertEqual(r["pharmacophore_ok"], 0)

    # ------------------------------------------------------- les briques mises bout à bout
    def test_la_chaine_complete_tient_sur_le_lot_varie(self):
        """Les cinq briques enchaînées : c'est ainsi qu'elles serviront."""
        d, f = self.dossier()
        chaine = [
            {"kind": "csv", "params": {"path": str(f), "skip_invalid": True}},
            {"kind": "protonation", "params": {"ph": 7.4, "tautomere": True, "remplacer": True}},
            {"kind": "admet", "params": {"ph": 7.4, "alertes": "BRENK"}},
            {"kind": "tanimoto", "params": {"references": "aspi=CC(=O)Oc1ccccc1C(=O)O"}},
            {"kind": "pharmacophore", "params": {"contraintes": "Aromatic-Acceptor:3.0-8.0",
                                                 "n_conformeres": 4, "drop": False}},
            {"kind": "diversity", "params": {"largeur_mw": 100.0, "largeur_logp": 1.0,
                                             "largeur_tpsa": 30.0, "par_case": 2}},
        ]
        journal = []
        res = P.run_chain(chaine, d, log=journal.append, resume=False)
        self.assertFalse(res.get("error"), "la chaîne entière est tombée : %s" % res.get("error"))
        rows = res.get("rows") or []
        self.assertTrue(rows)
        vivantes = P.alive(rows)
        self.assertTrue(vivantes, "plus rien ne survit : une brique écarte tout")
        for s in res.get("stats") or []:
            self.assertEqual(s.get("erreurs", 0), 0,
                             "la brique %s a produit %s erreur(s)" % (s.get("kind"),
                                                                      s.get("erreurs")))

    def test_les_smiles_illisibles_sont_mis_de_cote_et_non_fatals(self):
        d, f = self.dossier()
        res = P.run_chain([{"kind": "csv", "params": {"path": str(f), "skip_invalid": True}}],
                          d, resume=False)
        # « Mises de côté et comptées, jamais supprimées en silence » : elles restent dans le
        # tableau avec leur motif de retrait, et ne passent pas aux briques suivantes.
        rows = res.get("rows") or []
        ecartees = {r["ID"]: r.get("_out") for r in rows if r.get("_out")}
        self.assertIn("illisible", ecartees)
        self.assertTrue(ecartees["illisible"], "le motif du retrait doit être écrit")
        vivantes = [r["ID"] for r in P.alive(rows)]
        self.assertNotIn("illisible", vivantes)
        self.assertIn("aspirine", vivantes)
