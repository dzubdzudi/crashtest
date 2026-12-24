"""Lot 58 — analyser un complexe déjà formé, versions affichées, figures publiables, anglais.

Comme au lot 57, ces tests FONT MARCHER le logiciel au lieu de relire son code : on lit un vrai
PDB, on compte les atomes obtenus, on mesure les pixels d'une figure, on ouvre les fenêtres et on
regarde ce qu'elles affichent.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np                                                          # noqa: E402
from PySide6.QtCore import QSettings                                        # noqa: E402
from PySide6.QtGui import QColor, QImage                                    # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox                     # noqa: E402

_app = QApplication.instance() or QApplication([])

from aide_complexe import complexe                                          # noqa: E402
from lilian import i18n, traduction                                         # noqa: E402
from lilian.dock import complexe as CX                                      # noqa: E402
from lilian.dock import pdbio                                               # noqa: E402
from test_lot56 import francais                                             # noqa: E402

traduction.installer(_app)

#: Une aspirine : assez petite pour que les tests soient rapides, assez riche pour porter un
#: cycle aromatique, un ester et un acide — c'est-à-dire les cas où le nombre d'hydrogènes ne se
#: devine pas.
SMI = "CC(=O)Oc1ccccc1C(=O)O"


def fichier(avec_h_prot=True, avec_h_lig=True, smi=SMI) -> Path:
    texte, _els, _xyz = complexe(avec_h_prot=avec_h_prot, avec_h_lig=avec_h_lig,
                                 ligand_smiles=smi)
    p = Path(tempfile.mkdtemp()) / "complexe.pdb"
    p.write_text(texte, encoding="utf-8")
    return p


class Anglais:
    @classmethod
    def setUpClass(cls):
        cls._avant = QSettings("Lilian", "Lilian").value("lang", "fr")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        QSettings("Lilian", "Lilian").setValue("lang", cls._avant or "fr")
        i18n.set_lang("fr")


# ===================================================================================================
class SeparerLeComplexe(unittest.TestCase):
    """Protéine d'un côté, ligand de l'autre — sur un vrai fichier, pas sur une idée de fichier."""

    def test_le_ligand_est_trouve_tout_seul(self):
        atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
        rec, lig, cle = CX.separer(atoms, garder=[])
        self.assertEqual(("LIG", "A", "400"), cle)
        self.assertEqual(21, len(lig), "l'aspirine protonée compte 21 atomes")
        self.assertTrue(rec, "le site ne doit pas être vide")
        self.assertFalse(any(a["resn"] == "LIG" for a in rec),
                         "le ligand ne doit pas rester dans le site : il prendrait sa propre place")

    def test_les_heteros_non_cochés_sont_ecartes(self):
        """Un site noyé d'eaux cristallographiques donne des points critiques entre le ligand et
        des molécules d'eau qu'on n'a pas choisi d'étudier."""
        atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
        avec, _l, _c = CX.separer(atoms, garder=["HOH"])
        sans, _l2, _c2 = CX.separer(atoms, garder=[])
        self.assertTrue(any(a["resn"] == "HOH" for a in avec))
        self.assertFalse(any(a["resn"] == "HOH" for a in sans))
        self.assertEqual(1, len(avec) - len(sans))

    def test_le_ligand_est_ecarte_meme_si_son_espece_est_cochee(self):
        """Le cas qui trompe : on coche l'espèce du ligand dans les hétéro-composants à garder.

        Il faut alors que CE résidu-là reste exclu — sinon la région QM contiendrait le ligand en
        double, à quelques dixièmes d'ångström de lui-même : une densité absurde et des points
        critiques qui ne décrivent rien. Le filtre par espèce ne suffit donc pas, il faut écarter
        le résidu choisi comme ligand avant tout autre examen.
        """
        atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
        rec, lig, _c = CX.separer(atoms, garder=["LIG", "HOH"])
        self.assertEqual(21, len(lig))
        self.assertFalse(any(a["resn"] == "LIG" for a in rec),
                         "le ligand se retrouverait en double dans la région QM")
        self.assertTrue(any(a["resn"] == "HOH" for a in rec),
                        "l'eau cochée, elle, doit bien être gardée")

    def test_un_ligand_nomme_a_la_main(self):
        atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
        _r, lig, cle = CX.separer(atoms, resn="LIG", garder=[])
        self.assertEqual(("LIG", "A", "400"), cle)
        self.assertEqual(21, len(lig))

    def test_le_taux_d_hydrogenes(self):
        nu = pdbio.parse_pdb(fichier(avec_h_prot=False).read_text(encoding="utf-8"))
        plein = pdbio.parse_pdb(fichier(avec_h_prot=True).read_text(encoding="utf-8"))
        rec_nu, _l, _c = CX.separer(nu, garder=[])
        rec_plein, _l2, _c2 = CX.separer(plein, garder=[])
        self.assertEqual(0.0, CX.taux_hydrogenes(rec_nu))
        self.assertGreater(CX.taux_hydrogenes(rec_plein), CX.SEUIL_HYDROGENES)


class RendreSesHydrogenesAuLigand(unittest.TestCase):
    """Le nombre d'hydrogènes ne se devine pas : il vient du gabarit, et on vérifie la formule."""

    CAS = [("c1ccccc1", "C6H6"), (SMI, "C9H8O4"),
           ("CC(C)Cc1ccc(cc1)C(C)C(=O)O", "C13H18O2"),
           ("CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "C8H10N4O2"),
           ("CC(=O)Nc1ccc(O)cc1", "C8H9NO2"),
           ("[O-]C(=O)c1ccccc1", "C7H5O2")]

    @staticmethod
    def _ligand_nu(smi):
        atoms = pdbio.parse_pdb(fichier(avec_h_lig=False, smi=smi).read_text(encoding="utf-8"))
        _r, lig, _c = CX.separer(atoms, garder=[])
        return ([a["el"] for a in lig],
                np.array([[a["x"], a["y"], a["z"]] for a in lig], float))

    @staticmethod
    def _formule(els):
        from collections import Counter
        n = Counter(els)
        ordre = ["C", "H"] + sorted(k for k in n if k not in ("C", "H"))
        return "".join("%s%s" % (e, n[e] if n[e] > 1 else "") for e in ordre if n.get(e))

    def test_la_formule_est_juste(self):
        for smi, attendue in self.CAS:
            els, xyz = self._ligand_nu(smi)
            els2, _xyz2, pourquoi = CX.hydrogener_ligand(els, xyz, smiles=smi)
            self.assertEqual("", pourquoi, "%s : %s" % (smi, pourquoi))
            self.assertEqual(attendue, self._formule(els2), smi)

    def test_les_atomes_lourds_ne_bougent_pas(self):
        """C'est la condition même de l'exercice : on analyse LA POSE FOURNIE. Un atome lourd
        déplacé, fût-ce d'un centième d'ångström, et l'analyse porte sur autre chose."""
        for smi, _f in self.CAS:
            els, xyz = self._ligand_nu(smi)
            _els2, xyz2, pourquoi = CX.hydrogener_ligand(els, xyz, smiles=smi)
            self.assertEqual("", pourquoi)
            self.assertEqual(0.0, float(np.max(np.abs(np.asarray(xyz2)[:len(els)] - xyz))), smi)

    def test_les_hydrogenes_recoivent_de_vraies_coordonnees(self):
        """Posés à l'origine, ils seraient tous empilés au même endroit, à des ångströms de la
        molécule : la densité et la topologie n'auraient plus aucun sens, et rien dans la formule
        brute ne le montrerait — le compte d'atomes serait juste."""
        els, xyz = self._ligand_nu(SMI)
        els2, xyz2, pourquoi = CX.hydrogener_ligand(els, xyz, smiles=SMI)
        self.assertEqual("", pourquoi)
        xyz2 = np.asarray(xyz2, float)
        hydrogenes = xyz2[[i for i, e in enumerate(els2) if e == "H"]]
        self.assertTrue(len(hydrogenes) >= 8)
        self.assertFalse(np.allclose(hydrogenes, 0.0), "les hydrogènes sont tous à l'origine")
        # Chaque hydrogène doit être à distance de liaison d'un atome lourd.
        lourds = xyz2[[i for i, e in enumerate(els2) if e != "H"]]
        for h in hydrogenes:
            d = float(np.min(np.linalg.norm(lourds - h, axis=1)))
            self.assertLess(d, 1.3, "un hydrogène à %.2f Å de tout atome lourd" % d)
            self.assertGreater(d, 0.8, "un hydrogène posé sur un atome lourd")

    def test_sans_gabarit_on_renonce_et_on_le_dit(self):
        """Deviner les hydrogènes depuis les atomes lourds seuls n'a pas de réponse unique. Mieux
        vaut refuser en le disant qu'inventer une molécule."""
        els, xyz = self._ligand_nu(SMI)
        els2, _x, pourquoi = CX.hydrogener_ligand(els, xyz, smiles="")
        self.assertEqual(list(els), els2, "l'entrée doit être rendue intacte")
        # Le message doit dire CE QUI MANQUE et pourquoi, et non se plaindre d'autre chose en
        # chemin : c'est lui qui dira au chercheur quoi fournir.
        self.assertIn("nécessaire", pourquoi + traduction.tr_texte(pourquoi))
        self.assertNotIn("atomes lourds", pourquoi,
                         "ce n'est pas un problème de correspondance, c'est un gabarit absent")

    def test_un_gabarit_qui_n_est_pas_la_bonne_molecule_est_refuse(self):
        els, xyz = self._ligand_nu(SMI)
        _e, _x, pourquoi = CX.hydrogener_ligand(els, xyz, smiles="CCO")
        self.assertTrue(pourquoi, "un gabarit d'éthanol sur une aspirine doit être refusé")
        self.assertIn("13", pourquoi, "le message doit dire combien d'atomes ne collent pas")


class PreparerLeComplexe(unittest.TestCase):

    def test_le_cas_simple(self):
        r = CX.preparer(str(fichier()), garder=[])
        self.assertTrue(r["ok"])
        self.assertEqual(21, len(r["lig_els"]))
        self.assertEqual((21, 3), r["lig_xyz"].shape)
        self.assertEqual([], r["avertissements"], "rien n'a été ajouté : rien à signaler")

    def test_un_recepteur_sans_hydrogenes_est_signale(self):
        """Il n'y a pas de moteurs ici, donc l'ajout échoue — et c'est justement le cas à
        éprouver : ce qui compte est que le logiciel le DISE, au lieu de rendre une analyse qui
        aurait l'air normale."""
        r = CX.preparer(str(fichier(avec_h_prot=False)), garder=[])
        self.assertTrue(r["ok"], "on continue malgré tout : le chercheur décide")
        self.assertTrue(r["avertissements"])
        texte = " ".join(r["avertissements"])
        self.assertIn("hydrog", texte.lower())
        self.assertIn("sous-estim", texte, "il faut dire CE QUE cela change sur les résultats")

    def test_un_ligand_sans_hydrogenes_et_sans_smiles(self):
        r = CX.preparer(str(fichier(avec_h_lig=False)), garder=[])
        self.assertTrue(r["ok"])
        self.assertEqual(13, len(r["lig_els"]), "le squelette lourd est conservé tel quel")
        self.assertTrue(any("SMILES" in a for a in r["avertissements"]))

    def test_un_ligand_sans_hydrogenes_avec_smiles(self):
        r = CX.preparer(str(fichier(avec_h_lig=False)), garder=[], smiles=SMI)
        self.assertEqual(21, len(r["lig_els"]))
        self.assertTrue(any("hydrog" in a.lower() for a in r["avertissements"]))

    def test_les_refus_disent_pourquoi(self):
        vide = Path(tempfile.mkdtemp()) / "vide.pdb"
        vide.write_text("REMARK rien\nEND\n", encoding="utf-8")
        seul = Path(tempfile.mkdtemp()) / "lig.pdb"
        atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
        _r, lig, _c = CX.separer(atoms, garder=[])
        seul.write_text("\n".join(a["line"] for a in lig) + "\nEND\n", encoding="utf-8")
        for chemin, attendu in ((Path("/n/existe/pas.pdb"), "introuvable"),
                                (vide, "aucun atome"),
                                (seul, "que le ligand")):
            r = CX.preparer(str(chemin), garder=[])
            self.assertFalse(r["ok"], str(chemin))
            self.assertIn(attendu, r["error"], str(chemin))


class LaCampagneTourneSurLaPoseLue(unittest.TestCase):
    """L'essai décisif : la campagne complète, avec le quantique injecté."""

    def test_la_region_qm_est_decoupee_autour_de_la_pose_fournie(self):
        from lilian.dock import qtaimmm as Q
        from lilian.dock import qtaimmm_run as R
        prep = CX.preparer(str(fichier()), garder=[])
        s = Q.Settings()
        s.qm_radius = 5.0
        mols = [CX.molecule_du_ligand(prep["lig_els"], prep["lig_xyz"], "aspirine")]
        vus = []

        def point_simple(cl, charge, _sub):
            vus.append((len(cl.get("els") or []), charge))
            return ""                      # on s'arrête juste avant le quantique

        camp = R.Campaign(s, prep["rec_atoms"], mols,
                          CX.dock_fixe(prep["lig_els"], prep["lig_xyz"]), point_simple,
                          figures=[], phase="qtaim")
        with tempfile.TemporaryDirectory() as d:
            csv = camp.run(Path(d))
            produits = {p.name for p in Path(d).rglob("*") if p.is_file()}
        self.assertEqual([], camp.failures, "la campagne ne doit rien rater")
        self.assertEqual(1, len(vus), "une pose, un point simple — et pas un docking de plus")
        n_atomes, _charge = vus[0]
        self.assertGreater(n_atomes, len(prep["lig_els"]),
                           "la région QM doit contenir le ligand ET une part du site")
        self.assertIn("resultats.csv", Path(csv).name)
        self.assertIn("agregat.xyz", produits)
        self.assertIn("reglages.json", produits, "les réglages doivent partir avec le résultat")

    def test_la_pose_analysee_est_exactement_celle_du_fichier(self):
        prep = CX.preparer(str(fichier()), garder=[])
        dock = CX.dock_fixe(prep["lig_els"], prep["lig_xyz"])
        poses = dock(None, 0, None, None)
        self.assertEqual(1, len(poses))
        self.assertTrue(np.array_equal(prep["lig_xyz"], poses[0]["xyz"]),
                        "la pose rendue doit être celle du fichier, au bit près")

    def test_le_score_reste_vide(self):
        """Aucun docking n'a eu lieu : inscrire un zéro laisserait croire à une affinité
        calculée, et une colonne de scores nuls se lirait comme un résultat."""
        poses = CX.dock_fixe(["C"], np.zeros((1, 3)))(None, 0, None, None)
        self.assertNotEqual(poses[0]["score"], poses[0]["score"], "il faut « pas un nombre »")


class LaFenetreOffreLaVoie(Anglais, unittest.TestCase):

    def _fenetre(self):
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        return QtaimMmWindow()

    def test_choisir_un_complexe_remplit_la_molecule_et_le_site(self):
        w = self._fenetre()
        try:
            w.cplx_path.setText(str(fichier()))
            w.rb_complexe.setChecked(True)
            w._refresh_molecules()
            _app.processEvents()
            self.assertEqual(1, len(w.molecules))
            self.assertEqual(1, len(w.molecules[0]["confs"]),
                             "la pose est lue : il n'y a pas de conformères à engendrer")
            self.assertEqual(21, len(w.molecules[0]["mol"].atoms))
            self.assertTrue(w.receptor_atoms(), "le site doit venir du complexe")
        finally:
            w.close()

    def test_le_site_vient_du_complexe_et_non_de_la_cible_chargee(self):
        """Les deux fichiers n'ont aucune raison de coïncider : découper la région dans le mauvais
        ne donnerait pas un résultat approximatif, il porterait sur un autre site."""
        w = self._fenetre()
        try:
            w.rec_atoms = pdbio.parse_pdb(fichier().read_text(encoding="utf-8"))
            w.cplx_path.setText(str(fichier(avec_h_prot=False)))
            w.rb_complexe.setChecked(True)
            w._refresh_molecules()
            depuis_complexe = w.receptor_atoms()
            w.rb_current.setChecked(True)
            depuis_cible = w.receptor_atoms()
            self.assertNotEqual(len(depuis_complexe), len(depuis_cible))
        finally:
            w.close()

    def test_le_lancement_impose_la_phase_d_analyse(self):
        """Sur un complexe déjà formé il n'y a RIEN à docker : le bouton « docking » ne mène
        nulle part, et doit se replier sur l'analyse plutôt que de lancer un docking vide."""
        w = self._fenetre()
        recu = {}
        try:
            w.cplx_path.setText(str(fichier()))
            w.rb_complexe.setChecked(True)
            w._refresh_molecules()
            w.runner = lambda p: recu.update(p)
            w._start("dock")
            _app.processEvents()
            self.assertEqual("qtaim", recu.get("phase"))
            self.assertEqual(1, len(recu.get("molecules") or []))
            self.assertTrue(recu.get("receptor"))
        finally:
            w.close()

    def test_c_est_la_pose_du_fichier_qui_part_au_calcul(self):
        """Le cœur de la voie : la campagne doit recevoir une fonction de docking qui REND la pose,
        et non celle qui en lance un. Vérifier la phase ne suffit pas — une phase « qtaim » avec le
        vrai docking derrière relancerait un calcul de plusieurs heures.
        """
        from lilian.ui import qtaimmm_window as W
        w = self._fenetre()
        vus = {}
        vrai = W.CampaignThread

        class Faux(W.CampaignThread):
            def __init__(self, payload, out_dir, dock, single_point, basis="6-31G*"):
                vus["dock"] = dock
                super().__init__(payload, out_dir, dock, single_point, basis)

            def start(self):
                vus["demarre"] = True        # on n'exécute rien

        W.CampaignThread = Faux
        try:
            w.cplx_path.setText(str(fichier()))
            w.rb_complexe.setChecked(True)
            w._refresh_molecules()
            w.out_path.setText(tempfile.mkdtemp())
            w.out_name.setText("essai")
            w._start("qtaim")
            _app.processEvents()
            self.assertIn("dock", vus, "la campagne n'a pas été montée")
            poses = vus["dock"](None, 0, None, None)
            self.assertEqual(1, len(poses))
            self.assertTrue(np.array_equal(w._cplx["lig_xyz"], poses[0]["xyz"]),
                            "ce n'est pas la pose du fichier qui part au calcul")
            self.assertEqual("complexe", poses[0].get("origine"))
        finally:
            W.CampaignThread = vrai
            w.close()

    def test_un_fichier_sans_ligand_ne_lance_rien(self):
        w = self._fenetre()
        dits = []
        vrai = QMessageBox.warning
        QMessageBox.warning = staticmethod(lambda *a, **k: dits.append(str(a[2])[:200]))
        recu = {}
        try:
            sans = Path(tempfile.mkdtemp()) / "sans.pdb"
            sans.write_text("REMARK rien\nEND\n", encoding="utf-8")
            w.cplx_path.setText(str(sans))
            w.rb_complexe.setChecked(True)
            w.runner = lambda p: recu.update(p)
            w._start("qtaim")
            _app.processEvents()
            self.assertEqual({}, recu, "rien ne doit partir")
            self.assertTrue(dits, "et il faut dire pourquoi")
        finally:
            QMessageBox.warning = vrai
            w.close()


class LesVersionsAffichees(unittest.TestCase):
    """« ya plein de logiciels n'ayant pas de version affichée » et « liste des absents »."""

    def test_chaque_logiciel_du_tableau_a_une_cle_de_version(self):
        from lilian.changelog import SOFTWARE
        from lilian.ui.info_dialog import CLES_VERSION, SANS_VERSION
        orphelins = [s.name for s in SOFTWARE
                     if s.name not in CLES_VERSION and s.name not in SANS_VERSION
                     and s.version in ("voir Info", "—")]
        self.assertEqual([], orphelins,
                         "sans clé ni mention, ces logiciels affichent « ? » : %s" % orphelins)

    def test_la_sonde_couvre_toutes_les_cles(self):
        from lilian.engines.manager import MODULES_LOCAUX, SONDE_VERSIONS
        from lilian.ui.info_dialog import CLES_VERSION
        connus = set(SONDE_VERSIONS) | set(MODULES_LOCAUX) | {"xtb", "vina", "smina"}
        manquants = sorted(set(CLES_VERSION.values()) - connus)
        self.assertEqual([], manquants,
                         "rien ne lit ces modules, le tableau affichera « ? » : %s" % manquants)

    def test_la_sonde_sait_lire_un_nom_pointe_et_un_paquet_sans_attribut(self):
        """Les deux formes qui restaient à « ? ».

        `__import__("openff.toolkit")` rend le paquet RACINE, qui n'a pas de `__version__` ; et
        pdbfixer, validators ou tinydb n'ont pas d'attribut de version du tout. On exerce ici la
        mécanique exacte que la sonde exécute dans le Python des moteurs.
        """
        import importlib
        import importlib.metadata as md

        faux = Path(tempfile.mkdtemp())
        (faux / "paq" / "sous").mkdir(parents=True)
        (faux / "paq" / "__init__.py").write_text("", encoding="utf-8")
        (faux / "paq" / "sous" / "__init__.py").write_text('__version__ = "9.9.9"\n',
                                                           encoding="utf-8")
        (faux / "sansattr").mkdir()
        (faux / "sansattr" / "__init__.py").write_text("", encoding="utf-8")
        (faux / "sansattr-0.4.2.dist-info").mkdir()
        (faux / "sansattr-0.4.2.dist-info" / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: sansattr\nVersion: 0.4.2\n", encoding="utf-8")
        sys.path.insert(0, str(faux))
        try:
            def lire(n):
                v = ""
                for cand in (n, n.replace("_", "-"), n.replace(".", "-")):
                    try:
                        v = md.version(cand)
                        break
                    except Exception:
                        pass
                if not v:
                    try:
                        m = importlib.import_module(n)
                        v = getattr(m, "__version__", "") or getattr(m, "version", "")
                    except Exception:
                        v = ""
                return str(v) if v else "ABSENT"

            self.assertEqual("9.9.9", lire("paq.sous"), "un nom pointé")
            self.assertEqual("0.4.2", lire("sansattr"), "un paquet sans __version__")
            self.assertEqual("ABSENT", lire("vraiment_pas_la"))
            # L'ancienne mécanique, pour mémoire : elle rendait « ? » dans les deux cas.
            self.assertEqual("?", str(getattr(__import__("paq.sous"), "__version__", "?")))
        finally:
            sys.path.remove(str(faux))

    def test_le_script_de_la_sonde_tourne_vraiment(self):
        """On EXÉCUTE le script du logiciel, et non une copie de son idée.

        Le test précédent vérifie la mécanique ; celui-ci vérifie le texte même qui part dans le
        Python des moteurs. Sans lui, une retouche du script — revenir à `__import__`, par
        exemple — repasserait tous les noms pointés à « ? » sans qu'aucun test ne bronche.
        """
        import json
        import subprocess

        from lilian.engines.manager import CODE_SONDE_VERSIONS

        faux = Path(tempfile.mkdtemp())
        (faux / "paqtest" / "sous").mkdir(parents=True)
        (faux / "paqtest" / "__init__.py").write_text("", encoding="utf-8")
        (faux / "paqtest" / "sous" / "__init__.py").write_text('__version__ = "9.9.9"\n',
                                                               encoding="utf-8")
        (faux / "sansattr2").mkdir()
        (faux / "sansattr2" / "__init__.py").write_text("", encoding="utf-8")
        (faux / "sansattr2-0.4.2.dist-info").mkdir()
        (faux / "sansattr2-0.4.2.dist-info" / "METADATA").write_text(
            "Metadata-Version: 2.1\nName: sansattr2\nVersion: 0.4.2\n", encoding="utf-8")

        script = CODE_SONDE_VERSIONS.replace(
            repr(tuple(__import__("lilian.engines.manager", fromlist=["x"]).SONDE_VERSIONS)),
            repr(("paqtest.sous", "sansattr2", "vraiment_pas_la")))
        self.assertIn("paqtest.sous", script, "la liste n'a pas été remplacée")
        r = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                           cwd=str(faux), timeout=120,
                           env={**os.environ, "PYTHONPATH": str(faux)})
        ligne = [l for l in r.stdout.splitlines() if l.startswith("LILIANVERS")]
        self.assertTrue(ligne, "la sonde n'a rien répondu : %s" % r.stderr[-200:])
        got = json.loads(ligne[-1][10:])
        self.assertEqual("9.9.9", got["paqtest.sous"], "un nom pointé doit être lu")
        self.assertEqual("0.4.2", got["sansattr2"], "un paquet sans __version__ doit être lu")
        self.assertEqual("ABSENT", got["vraiment_pas_la"])

    def test_un_import_reussi_prime_sur_un_dossier_introuvable(self):
        """OpenMM et PDBFixer figuraient parmi les absents sur une installation où la dynamique
        moléculaire tournait très bien : le dossier n'était pas là où on le cherchait."""
        from lilian.engines import manager
        avant = dict(manager._PROBE_CACHE)
        try:
            manager._PROBE_CACHE.clear()
            sans = manager.status()
            manager._PROBE_CACHE["openmm"] = ""
            manager._PROBE_CACHE["pdbfixer"] = ""
            avec = manager.status()
            self.assertFalse(sans["openmm"])
            self.assertTrue(avec["openmm"])
            self.assertTrue(avec["pdbfixer"])
        finally:
            manager._PROBE_CACHE.clear()
            manager._PROBE_CACHE.update(avant)

    def test_un_import_echoue_n_invente_rien(self):
        from lilian.engines import manager
        avant = dict(manager._PROBE_CACHE)
        try:
            manager._PROBE_CACHE.clear()
            manager._PROBE_CACHE["mdtraj"] = "ImportError: DLL load failed"
            self.assertFalse(manager.status()["mdtraj"])
        finally:
            manager._PROBE_CACHE.clear()
            manager._PROBE_CACHE.update(avant)

    def test_un_paquet_se_reconnait_a_ses_metadonnees(self):
        """Un paquet peut ranger son code ailleurs que là où on le cherche ; son dossier de
        métadonnées, lui, prouve qu'il a bien été installé."""
        from lilian.engines import manager
        faux = Path(tempfile.mkdtemp()) / "engines"
        sp = faux / "env" / "Lib" / "site-packages"
        sp.mkdir(parents=True)
        (sp / "pdbfixer-1.12.0.dist-info").mkdir()
        (sp / "validators.py").write_text("x = 1", encoding="utf-8")
        (sp / "openff" / "toolkit").mkdir(parents=True)
        avant = os.environ.get("LILIAN_ENGINES")
        os.environ["LILIAN_ENGINES"] = str(faux)
        try:
            self.assertTrue(manager._has_module("pdbfixer"), "métadonnées seules")
            self.assertTrue(manager._has_module("validators"), "paquet d'un seul fichier")
            self.assertTrue(manager._has_module("openff/toolkit"), "nom pointé")
            self.assertFalse(manager._has_module("rien_du_tout"))
        finally:
            if avant is None:
                os.environ.pop("LILIAN_ENGINES", None)
            else:
                os.environ["LILIAN_ENGINES"] = avant


class LOngletInfoEstEnAnglais(Anglais, unittest.TestCase):
    """« dans info "role in lilian" ya encore du français » — vingt-huit lignes."""

    @staticmethod
    def _cellules(html):
        import re
        return [c.strip() for c in re.split(r"\s{2,}", re.sub(r"<[^>]+>", " ", html)) if c.strip()]

    def test_les_trois_pages(self):
        from lilian.ui.info_dialog import credits_html, table_logiciels
        for nom, html in (("court", table_logiciels({}, False)),
                          ("complet", table_logiciels({}, True)),
                          ("crédits", credits_html({}))):
            mauvais = [c for c in self._cellules(html) if francais(c)]
            self.assertEqual([], mauvais, "%s : %s" % (nom, mauvais[:3]))

    def test_chaque_logiciel_a_un_role_anglais(self):
        """Un logiciel ajouté plus tard ne doit pas repasser en français sans qu'on le voie."""
        from lilian.changelog import ROLES_EN, SOFTWARE, role_de
        for s in SOFTWARE:
            self.assertIn(s.name, ROLES_EN, "« %s » n'a pas de rôle en anglais" % s.name)
            self.assertFalse(francais(role_de(s, True)), s.name)

    def test_le_francais_reste_francais(self):
        """Traduire ne doit pas effacer la version française."""
        from lilian.changelog import SOFTWARE, auteurs_de, nom_de, role_de
        i18n.set_lang("fr")
        try:
            s = next(x for x in SOFTWARE if x.name == "RDKit")
            self.assertIn("dessin 2D", role_de(s, False))
            self.assertIn("collaborateurs", auteurs_de(s, False))
            v = next(x for x in SOFTWARE if x.name.startswith("Vinardo"))
            self.assertIn("fonction de score", nom_de(v, False))
        finally:
            i18n.set_lang("en")


class LeVerrouEtLeRapportEnAnglais(Anglais, unittest.TestCase):

    def test_le_bouton_verrouille(self):
        """« 3D ya encore marquée verrouillée » : le « ✕ » collé devant en faisait une chaîne à
        part, qui n'avait pas de traduction."""
        from lilian.traduction import tr_texte
        self.assertEqual("✕ Locked", tr_texte("✕ Verrouillée"))
        self.assertEqual("Lock", tr_texte("Verrouiller"))

    def test_les_messages_de_reouverture(self):
        from lilian.traduction import tr_texte
        for fr in ("Impossible de rouvrir ce calcul :\n\n%s",
                   "le dossier existe mais ne contient pas de fichier de résultat :",
                   "Reprendre le code et relancer"):
            self.assertFalse(francais(tr_texte(fr)), fr[:40])


class RouvrirUnCalculAncien(unittest.TestCase):
    """Jusqu'à la version 0.49, seul PySCF écrivait un fichier de résultat."""

    def test_un_xtb_ancien_se_rouvre_depuis_sa_sortie(self):
        from lilian.ui.relire import lire_resultat
        d = Path(tempfile.mkdtemp())
        (d / "xtb.out").write_text(
            "*** GEOMETRY OPTIMIZATION CONVERGED AFTER 23 ITERATIONS ***\n"
            "| TOTAL ENERGY   -25.874590291234 Eh   |\n"
            "| HOMO-LUMO GAP    4.123456789012 eV   |\n", encoding="utf-8")
        res, pourquoi = lire_resultat({"folder": str(d)})
        self.assertIsNotNone(res, pourquoi)
        self.assertAlmostEqual(-25.874590291234, res["E"], places=9)
        self.assertTrue(res["converged"])
        self.assertTrue(res["reconstruit"], "il faut dire que c'est une reconstitution")

    def test_les_frequences_sont_reprises(self):
        from lilian.ui.relire import lire_resultat
        d = Path(tempfile.mkdtemp())
        (d / "xtb.out").write_text(
            "| TOTAL ENERGY -25.87 Eh |\n"
            "projected vibrational frequencies (cm-1)\n"
            "eigval :  -0.00 -0.00 0.00 38.12 94.55 162.03\n"
            "eigval : -112.40 305.77 412.91 515.08 688.22 901.65\n", encoding="utf-8")
        res, _p = lire_resultat({"folder": str(d)})
        self.assertEqual("freq", res["kind"])
        self.assertEqual(1, res["n_imag"], "une seule fréquence vraiment imaginaire")
        self.assertIn(-112.40, res["freqs"])

    def test_la_convergence_n_est_jamais_inventee(self):
        """Un calcul mono-point n'a ni convergé ni divergé : répondre « non » signalerait un
        échec qui n'a pas eu lieu."""
        from lilian.ui.relire import lire_resultat
        d = Path(tempfile.mkdtemp())
        (d / "xtb.out").write_text("| TOTAL ENERGY -25.87 Eh |\n", encoding="utf-8")
        res, _p = lire_resultat({"folder": str(d)})
        self.assertNotIn("converged", res)

    def test_un_dossier_sans_rien_dit_ce_qu_il_contient(self):
        """« Le calcul n'est probablement jamais allé à son terme » accusait le calcul alors que
        c'était le logiciel qui n'avait rien écrit."""
        from lilian.ui.relire import lire_resultat
        d = Path(tempfile.mkdtemp())
        (d / "mol.xyz").write_text("1\n\nH 0 0 0\n", encoding="utf-8")
        (d / "job.json").write_text("{}", encoding="utf-8")
        res, pourquoi = lire_resultat({"folder": str(d)})
        self.assertIsNone(res)
        self.assertIn("mol.xyz", pourquoi, "il faut nommer ce qui est là")
        self.assertIn("job.json", pourquoi)

    def test_un_dossier_vide_le_dit_aussi(self):
        from lilian.ui.relire import lire_resultat
        res, pourquoi = lire_resultat({"folder": str(Path(tempfile.mkdtemp()))})
        self.assertIsNone(res)
        self.assertIn("vide", pourquoi.lower() + " " + pourquoi)


class LaFigureEstPubliable(unittest.TestCase):
    """« retire-la, ça tu mets dans les explications mais PAS SUR la figure »."""

    @staticmethod
    def _contacts(n=4):
        from lilian.qm.qtaim import descriptors

        class CP:
            def __init__(self, rho, lap):
                self.kind, self.rho, self.lap = "bcp", rho, lap
                self.g_kin = 0.5 * lap * 0.25 + 0.01
                self.v_pot = -(0.5 * lap * 0.25 + 0.02)
                self.h_tot = self.g_kin + self.v_pot
                self.ellipticity, self.eig = 0.05, (-0.04, -0.03, 0.10)

        out = []
        for k in range(n):
            d = descriptors(CP(0.031 - 0.006 * k, 0.090 - 0.02 * k))
            d.update({"i_lig": 3 + k, "i_rec": 11 + 7 * k, "distance": 1.9 + 0.1 * k})
            out.append(d)
        return out

    def _figure(self, opts=None):
        from lilian.dock.qtaimmm_figs import contacts_barres
        f = str(Path(tempfile.mkdtemp()) / "barres.png")
        contacts_barres(self._contacts(), {"labels": ["A", "B", "C", "D"], "els": ["C"] * 60},
                        f, opts=opts)
        return QImage(f)

    @staticmethod
    def _encre(im, y0, y1):
        return sum(1 for y in range(y0, min(y1, im.height()))
                   for x in range(55, im.width() - 40)
                   if QColor(im.pixel(x, y)).getRgb()[:3] != (255, 255, 255))

    def test_l_explication_de_methode_n_est_plus_sur_l_image(self):
        sans = self._encre(self._figure({"couleur_type": False}), 50, 68)
        self.assertEqual(0, sans, "la bande d'explication doit être vide")

    def test_l_option_la_remet(self):
        avec = self._encre(self._figure({"couleur_type": False, "note_methode": True}), 50, 68)
        self.assertGreater(avec, 0, "l'option doit remettre la phrase")

    def test_la_legende_des_couleurs_reste(self):
        """Ce n'est pas une explication mais la clé de lecture : sans elle le vert ne veut plus
        rien dire, et la figure devient inutilisable dans un article."""
        self.assertGreater(self._encre(self._figure({"couleur_type": True}), 50, 68), 0)

    def test_la_mise_en_garde_sur_les_donnees_reste(self):
        """Une figure tronquée sans le dire est un mensonge par omission — et c'est exactement ce
        qu'un relecteur d'article demande de préciser."""
        im = self._figure({"seuil": 1.0})
        self.assertGreater(self._encre(im, im.height() - 40, im.height() - 10), 0)

    def test_la_hauteur_suit_le_contenu(self):
        """Le plancher laissait près d'un tiers d'image vide avec peu de contacts : dans une
        figure qu'on télécharge pour la publier, cela oblige à recadrer."""
        im = self._figure()
        dernier = max((y for y in range(im.height())
                       if any(QColor(im.pixel(x, y)).getRgb()[:3] != (255, 255, 255)
                              for x in range(0, im.width(), 3))), default=0)
        self.assertLess(im.height() - dernier, 40, "trop de blanc sous la figure")

    def test_le_titre_de_la_figure_est_traduit(self):
        i18n.set_lang("en")
        try:
            from lilian.traduction import tr_texte
            for fr in ("Énergie des contacts ligand–site", "Graphe moléculaire QTAIM",
                       "Diagramme NCI — interactions non covalentes"):
                self.assertFalse(francais(tr_texte(fr)), fr)
        finally:
            i18n.set_lang("fr")

    def test_les_fiches_disent_ou_est_passee_l_explication(self):
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        from lilian.ui.qtaimmm_window import AIDE_FIGURES
        for cle in ("barres", "radar"):
            self.assertIn("figure settings", AIDE_FIGURES_EN[cle][1], cle)
            self.assertIn("réglages de figure", AIDE_FIGURES[cle][1], cle)


if __name__ == "__main__":
    unittest.main()
