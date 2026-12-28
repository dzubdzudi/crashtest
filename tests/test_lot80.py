"""Lot 80 — le ligand se trouve quel que soit son nom, l'énergie d'un scan est celle de la
molécule et non du ressort, le NEB s'encode, et l'accéléré accélère vraiment.

Deux défauts de ce lot avaient la même forme : une grandeur affichée qui décrivait le dispositif
de mesure plutôt que l'objet mesuré. L'énergie d'un scan contenait la pénalité du ressort qui
impose la distance ; la recherche du ligand dépendait du nom que la chaîne de préparation avait
posé plutôt que de ce qu'est un ligand. Dans les deux cas le rapport semblait simplement
incomplet ou étrange, sans rien pour désigner la cause.
"""
import os
import pathlib
import stat
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from aide_md import charger


def _complexe(rep, nom_ligand, n_lig=5):
    """Un complexe sur disque : dix résidus, un ligand nommé `nom_ligand`, des eaux et un ion."""
    import mdtraj as mdt
    rng = np.random.RandomState(1)
    lignes, k = [], 0
    for r in range(1, 11):
        for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
            k += 1
            lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                          % (k, nom, r, 10 + r * 0.9, 10 + rng.uniform(-1, 1),
                             10 + rng.uniform(-1, 1), el))
    noms = [("C1", "C"), ("C2", "C"), ("O1", "O"), ("N1", "N"), ("H1", "H")][:n_lig]
    for i, (nom, el) in enumerate(noms):
        k += 1
        lignes.append("HETATM%5d  %-3s %3s B%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                      % (k, nom, nom_ligand, 1, 14 + i * 0.4, 10.3, 10.2, el))
    for i in range(3):
        k += 1
        lignes.append("HETATM%5d  O   HOH W%4d    %8.3f%8.3f%8.3f  1.00  0.00           O"
                      % (k, i + 1, 25.0 + i, 25.0, 25.0))
    k += 1
    lignes.append("HETATM%5d  NA   NA X%4d    %8.3f%8.3f%8.3f  1.00  0.00          NA"
                  % (k, 1, 30.0, 30.0, 30.0))
    lignes.append("END")
    # L'analyse rouvre la topologie sous ce nom : c'est celui que le moteur écrit.
    chemin = os.path.join(rep, "system.pdb")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")
    return mdt.load(chemin)


class LeLigandSeTrouveQuelQueSoitSonNom(unittest.TestCase):
    """LE DÉFAUT SIGNALÉ DEUX FOIS : aucun RMSD de ligand dans le rapport."""

    def setUp(self):
        self.journal = []
        self.ns = charger(["trouver_ligand", "analyse_trajectory"], journal=self.journal)

    def test_les_noms_connus_marchent_toujours(self):
        rep = tempfile.mkdtemp()
        for nom in ("LIG", "UNL", "UNK"):
            t = _complexe(rep, nom)
            lig, trouve = self.ns["trouver_ligand"](t.topology, ("LIG", "UNL", "UNK"))
            self.assertEqual(trouve, nom)
            self.assertEqual(len(lig), 5)

    def test_un_code_pdb_quelconque_est_trouve_aussi(self):
        """C'est le cas réel : une pose de docking garde le code à trois lettres du ligand."""
        rep = tempfile.mkdtemp()
        for nom in ("STI", "B30", "X7P", "ATP"):
            t = _complexe(rep, nom)
            lig, trouve = self.ns["trouver_ligand"](t.topology, ("LIG", "UNL", "UNK"))
            self.assertEqual(trouve, nom, "ligand %s non trouvé" % nom)
            self.assertEqual(len(lig), 5)

    def test_l_eau_et_les_ions_ne_sont_jamais_pris_pour_le_ligand(self):
        rep = tempfile.mkdtemp()
        t = _complexe(rep, "STI")
        _lig, trouve = self.ns["trouver_ligand"](t.topology, ())
        self.assertNotIn(trouve, ("HOH", "NA", "WAT", "SOL"))

    def test_un_cryoprotectant_plus_gros_que_le_ligand_est_ecarte(self):
        """LE CAS QUI TRANCHE : le glycérol d'une structure cristalline a six atomes lourds.

        La règle « le plus gros candidat » le choisirait devant un petit ligand, et toute
        l'analyse porterait sur une molécule de congélation. Seule la liste des résidus qui ne
        sont jamais le ligand l'empêche — la taille ne suffit pas.
        """
        import mdtraj as mdt
        rep = tempfile.mkdtemp()
        rng = np.random.RandomState(1)
        lignes, k = [], 0
        for r in range(1, 11):
            for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
                k += 1
                lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                              % (k, nom, r, 10 + r * 0.9, 10 + rng.uniform(-1, 1),
                                 10 + rng.uniform(-1, 1), el))
        for i, (nom, el) in enumerate((("C1", "C"), ("C2", "C"), ("O1", "O"))):
            k += 1
            lignes.append("HETATM%5d  %-3s STI B%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                          % (k, nom, 1, 14 + i * 0.4, 10.3, 10.2, el))
        for i, (nom, el) in enumerate((("C1", "C"), ("C2", "C"), ("C3", "C"),
                                       ("O1", "O"), ("O2", "O"), ("O3", "O"))):
            k += 1
            lignes.append("HETATM%5d  %-3s GOL C%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                          % (k, nom, 1, 22 + i * 0.4, 18.0, 18.0, el))
        lignes.append("END")
        chemin = os.path.join(rep, "system.pdb")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        t = mdt.load(chemin)
        _lig, trouve = self.ns["trouver_ligand"](t.topology, ())
        self.assertEqual(trouve, "STI",
                         "le glycérol a été pris pour le ligand parce qu'il est plus gros")

    def test_sans_ligand_du_tout_on_rend_vide(self):
        import mdtraj as mdt
        rep = tempfile.mkdtemp()
        lignes, k = [], 0
        for r in range(1, 6):
            for nom, el in (("N", "N"), ("CA", "C"), ("C", "C"), ("O", "O")):
                k += 1
                lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                              % (k, nom, r, r * 3.0, 0.0, 0.0, el))
        lignes.append("END")
        chemin = os.path.join(rep, "prot.pdb")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("\n".join(lignes) + "\n")
        t = mdt.load(chemin)
        lig, trouve = self.ns["trouver_ligand"](t.topology, ("LIG",))
        self.assertEqual(len(lig), 0)
        self.assertEqual(trouve, "")

    def test_un_ion_isole_mal_nomme_n_est_pas_un_ligand(self):
        """Trois atomes lourds au minimum : un ion seul n'est pas une molécule d'intérêt."""
        rep = tempfile.mkdtemp()
        t = _complexe(rep, "ZZZ", n_lig=2)
        _lig, trouve = self.ns["trouver_ligand"](t.topology, ())
        self.assertNotEqual(trouve, "ZZZ")

    def test_le_rapport_porte_bien_les_deux_rmsd(self):
        """Bout à bout : un ligand au nom inattendu doit produire ses courbes."""
        import mdtraj as mdt
        rep = tempfile.mkdtemp()
        base = _complexe(rep, "STI")
        n = 30
        xyz = np.repeat(base.xyz, n, axis=0)
        for i in range(n):
            xyz[i, 40:45, 0] += 0.01 * i
        ancien = os.getcwd()
        try:
            os.chdir(rep)
            mdt.Trajectory(xyz.astype("float32"), base.top).save_dcd("p.dcd")
            r = self.ns["analyse_trajectory"]("p", base.top, duree_ns=1.0,
                                              ligand_resnames=("LIG", "UNL", "UNK"))
        finally:
            os.chdir(ancien)
        self.assertIn("rmsd_ligand_nm", r, r.get("analysis_error"))
        self.assertIn("rmsd_ligand_self_nm", r)
        self.assertEqual(r.get("ligand_resname"), "STI")
        self.assertTrue(len(r["rmsd_ligand_nm"]) > 0)

    def test_le_ligand_retenu_est_journalise(self):
        import mdtraj as mdt
        rep = tempfile.mkdtemp()
        base = _complexe(rep, "B30")
        xyz = np.repeat(base.xyz, 20, axis=0) + np.random.RandomState(2).normal(
            0, 0.01, (20, base.n_atoms, 3))
        ancien = os.getcwd()
        try:
            os.chdir(rep)
            mdt.Trajectory(xyz.astype("float32"), base.top).save_dcd("p.dcd")
            self.ns["analyse_trajectory"]("p", base.top, duree_ns=1.0)
        finally:
            os.chdir(ancien)
        self.assertTrue([l for l in self.journal if "B30" in str(l)],
                        "le ligand retenu n'est pas dit dans le journal")


class LEnergieDuScanEstCelleDeLaMolecule(unittest.TestCase):
    """Elle ne doit pas contenir la pénalité du ressort qui impose la distance."""

    def setUp(self):
        # LE REMPLACEMENT DU MOTEUR EST GLOBAL : il doit être rendu.
        #
        # Laisser un xtb factice en place imposait ce faux moteur aux fichiers de tests suivants,
        # dont l'un vérifie justement que le logiciel n'annonce PAS un moteur absent. L'échec
        # tombait alors loin de sa cause, et seulement selon l'ordre de passage.
        from lilian.engines import manager
        self._xtb_avant = manager.xtb_exe

    def tearDown(self):
        from lilian.engines import manager
        manager.xtb_exe = self._xtb_avant

    def _montage(self):
        import aide_xtb_factice as fx
        from lilian.engines import manager
        boite = pathlib.Path(tempfile.mkdtemp())
        vrai = fx.installer(boite, "CC")
        faux = boite / "xtb_biais"
        faux.write_text(
            "#!/bin/sh\n"
            'if [ -f pt.inp ]; then\n'
            '  "' + str(vrai) + '" "$@" | sed "s/TOTAL ENERGY .*/TOTAL ENERGY      -1.000000 Eh   |/"\n'
            "else\n"
            '  exec "' + str(vrai) + '" "$@"\n'
            "fi\n", encoding="utf-8")
        faux.chmod(faux.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
        manager.xtb_exe = lambda: faux
        return boite

    def test_la_valeur_biaisee_n_est_pas_retenue(self):
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.qm import tasks, xtb as X
        self._montage()
        m = Chem.AddHs(Chem.MolFromSmiles("CC"))
        AllChem.EmbedMolecule(m, randomSeed=7)
        AllChem.MMFFOptimizeMolecule(m)
        els = [a.GetSymbol() for a in m.GetAtoms()]
        c = m.GetConformer()
        col = np.array([[c.GetAtomPosition(i).x, c.GetAtomPosition(i).y, c.GetAtomPosition(i).z]
                        for i in range(m.GetNumAtoms())])
        ctx = tasks.Ctx(elements=els, coords=col, bonds=[],
                        workdir=pathlib.Path(tempfile.mkdtemp()), log=lambda _s: None)
        res = tasks.xtb_scan2d(ctx, X.XtbSettings(), [(0, 2), (1, 5)],
                               [[1.09, 1.20], [1.09, 1.20]], mode="seq")
        valeurs = [v for v in res["energies"] if v is not None]
        self.assertTrue(valeurs)
        self.assertFalse(any(abs(v + 1.0) < 1e-9 for v in valeurs),
                         "l'énergie sous contrainte, qui contient le ressort, est encore utilisée")

    def test_le_point_simple_est_bien_lance(self):
        import pathlib as _p
        src = _p.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        self.assertIn("_energie_sans_contrainte", t)
        i_def = t.index("def _energie_sans_contrainte")
        bloc = t[i_def:i_def + 700]
        self.assertNotIn("pt.inp", bloc, "le point simple ne doit imposer aucune contrainte")


class LeCodeDuNeb(unittest.TestCase):
    """Le code de reproductibilité d'une bande élastique s'écrit et se relit."""

    def _params(self):
        return {"engine": "XTB", "level": "GFN2", "task": "neb", "charge": 0, "mult": 0,
                "maxiter": 500, "xyz": "ff00aa11",
                "scan": {"neb": {"images": 11, "maxcyc": 100, "ressort": 1.0,
                                 "grimpante": True, "produit": "ab12cd34"}}}

    def test_l_encodage_ne_leve_plus_de_cle_manquante(self):
        """LE DÉFAUT SIGNALÉ : KeyError 'pair' — la bande n'a pas de paire d'atomes."""
        from lilian.repro import code as C
        self.assertIn("NEB:", C.encode(self._params()))

    def test_l_aller_retour_est_fidele(self):
        from lilian.repro import code as C
        nb = C.decode(C.encode(self._params()))["scan"]["neb"]
        self.assertEqual(nb["images"], 11)
        self.assertEqual(nb["maxcyc"], 100)
        self.assertAlmostEqual(nb["ressort"], 1.0, places=6)
        self.assertTrue(nb["grimpante"])
        self.assertEqual(nb["produit"], "ab12cd34")

    def test_la_structure_d_arrivee_est_dans_le_code(self):
        """Un chemin relie DEUX structures : sans l'empreinte de la seconde, il n'est pas reproductible."""
        from lilian.repro import code as C
        self.assertIn("PROD:ab12cd34", C.encode(self._params()))

    def test_un_scan_ordinaire_s_encode_toujours(self):
        from lilian.repro import code as C
        p = {"engine": "XTB", "level": "GFN2", "task": "scan", "charge": 0, "mult": 0,
             "maxiter": 500, "xyz": "3fa9c1d0",
             "scan": {"pair": (0, 1), "d1": 3.0, "n": 12, "freq": False}}
        self.assertEqual(C.decode(C.encode(p))["scan"]["pair"], (0, 1))


class LAccelereAccelereVraiment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def _panneau(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.a_des_modifications = lambda: False
        return w

    def _duree(self, c, images=100):
        return images / c._saut_animation() * c._pas_animation() / 1000.0

    def test_la_duree_suit_exactement_le_facteur(self):
        """« Deux fois plus vite » doit durer deux fois moins, pas 3,2 fois moins."""
        w = self._panneau()
        try:
            c = w.calc
            durees = {}
            for i in range(c.scan_vitesse.count()):
                c.scan_vitesse.setCurrentIndex(i)
                durees[float(c.scan_vitesse.currentData())] = self._duree(c)
            base = durees[1.0]
            for facteur, duree in durees.items():
                self.assertAlmostEqual(duree, base * facteur, places=2,
                                       msg="facteur %.2f mal appliqué" % facteur)
        finally:
            w.close()

    def test_l_accelere_saute_des_images(self):
        """Sous le plancher de redessin, raccourcir l'attente n'accélère plus rien."""
        w = self._panneau()
        try:
            c = w.calc
            c.scan_vitesse.setCurrentIndex(c.scan_vitesse.count() - 1)   # le plus rapide
            self.assertGreater(c._saut_animation(), 1)
            self.assertGreaterEqual(c._pas_animation(), 1)
        finally:
            w.close()

    def test_le_ralenti_n_en_saute_aucune(self):
        w = self._panneau()
        try:
            c = w.calc
            c.scan_vitesse.setCurrentIndex(0)                            # le plus lent
            self.assertEqual(c._saut_animation(), 1)
        finally:
            w.close()

    def test_un_seul_graphe_n_apparait_qu_en_1d_1d(self):
        w = self._panneau()
        try:
            c = w.calc
            for mode, visible in (("simple", False), ("grid", False), ("seq", True)):
                c._set_scan_mode(mode)
                self.app.processEvents()
                # `isHidden` lit le drapeau propre du widget : `isVisibleTo` serait faux tant
                # que la barre des résultats n'est pas affichée, c'est-à-dire tant qu'aucun scan
                # n'a tourné — et le test ne mesurerait alors plus rien.
                self.assertEqual(not c.chk_fusion.isHidden(), visible,
                                 "mode %s : case « un seul graphe » mal affichée" % mode)
        finally:
            w.close()

    def test_les_boutons_de_mode_restent_etroits(self):
        """Étirés, ils imposaient leur largeur au panneau et le troisième sortait de l'écran."""
        w = self._panneau()
        try:
            from PySide6.QtWidgets import QSizePolicy
            for b in w.calc.scan_mode_btns.values():
                self.assertNotEqual(b.sizePolicy().horizontalPolicy(), QSizePolicy.Expanding)
            self.assertEqual(w.calc.scan_mode_btns["grid"].text(), "2D")
        finally:
            w.close()


if __name__ == "__main__":
    unittest.main()
