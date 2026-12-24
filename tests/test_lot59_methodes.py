"""Lot 59 — CHAQUE MÉTHODE menée de bout en bout, en anglais.

CE QUE CES TESTS FONT
---------------------
Pour chaque méthode — quantique xtb, quantique PySCF, scan, RMN, docking Vina, docking smina,
criblage (docking compris), dock QTAIM/MM — on lance un calcul PAR SON PANNEAU, avec le moteur
remplacé à sa frontière la plus basse, et on regarde ce qui en sort : le résultat affiché, les
fichiers écrits, le code de reproductibilité, et le TEXTE, qui doit être entièrement anglais.

Pourquoi par le panneau et pas en appelant les fonctions : un défaut d'interface — un résultat qui
n'arrive pas à l'écran, un journal resté français, un onglet qui ne s'ouvre pas — ne se voit que
là. Les appels directs vérifient le calcul ; le panneau vérifie qu'on peut s'en servir.

Pourquoi le français est traqué ICI plutôt que par un relevé de la source : un texte n'est un
défaut que s'il atteint quelqu'un. Les quatre relevés automatiques disent ce qui POURRAIT rester
français ; ces tests-ci disent ce qui l'EST, pendant un vrai enchaînement.
"""
from __future__ import annotations

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "tests"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np                                                          # noqa: E402
from PySide6.QtCore import QSettings, Qt                                    # noqa: E402
from PySide6.QtWidgets import (QApplication, QComboBox, QGroupBox, QLabel,  # noqa: E402
                               QMessageBox, QPlainTextEdit, QPushButton,
                               QTableWidget, QTextBrowser, QTreeWidget)

_app = QApplication.instance() or QApplication([])

import faux_moteurs as FM                                                   # noqa: E402
from lilian import i18n, traduction                                         # noqa: E402
from lilian.chem import edit                                                # noqa: E402
from test_lot56 import francais                                             # noqa: E402

traduction.installer(_app)

#: L'éthanol : neuf atomes, un carbone sp³, un oxygène, des hydrogènes. Assez petit pour que tout
#: aille vite, assez complet pour que les lectures de sortie aient de quoi travailler.
ELS = ["C", "C", "O", "H", "H", "H", "H", "H", "H"]
XYZ = np.array([[0.00, 0.00, 0.00], [1.52, 0.00, 0.00], [2.10, 1.22, 0.00],
                [-0.40, 1.01, 0.00], [-0.40, -0.51, 0.88], [-0.40, -0.51, -0.88],
                [1.92, -0.51, 0.88], [1.92, -0.51, -0.88], [3.02, 1.14, 0.00]], float)


def texte_visible(w, masques: bool = False) -> list:
    """Tout ce qu'un widget et ses enfants AFFICHENT.

    Par défaut on écarte les widgets EXPLICITEMENT MASQUÉS. Un panneau construit mais jamais
    montré — l'autre moteur, l'autre mode, la page de l'autre langue — porte des textes que
    personne ne lit : les compter noierait les vrais défauts sous des centaines de faux, et c'est
    le meilleur moyen de ne plus regarder le relevé du tout.
    """
    out = []
    enfants = [w] + w.findChildren(object)
    if not masques:
        enfants = [e for e in enfants
                   if not (hasattr(e, "isHidden") and callable(e.isHidden) and e.isHidden())]
    for enfant in enfants:
        for lecture in ("text", "toolTip", "windowTitle", "placeholderText", "title"):
            f = getattr(enfant, lecture, None)
            if callable(f):
                try:
                    v = f()
                except Exception:
                    continue
                if isinstance(v, str) and v.strip():
                    out.append(v)
        for lecture in ("toPlainText",):
            f = getattr(enfant, lecture, None)
            if callable(f):
                try:
                    out.append(f())
                except Exception:
                    pass
        if isinstance(enfant, QComboBox):
            out += [enfant.itemText(i) for i in range(enfant.count())]
        if isinstance(enfant, QTableWidget):
            for c in range(enfant.columnCount()):
                h = enfant.horizontalHeaderItem(c)
                if h:
                    out.append(h.text())
            for r in range(enfant.rowCount()):
                for c in range(enfant.columnCount()):
                    it = enfant.item(r, c)
                    if it:
                        out.append(it.text())
        if isinstance(enfant, QTreeWidget):
            for i in range(enfant.topLevelItemCount()):
                it = enfant.topLevelItem(i)
                out.append(it.text(0))
                out += [it.child(j).text(0) for j in range(it.childCount())]
    return [x for x in out if isinstance(x, str) and x.strip()]


def francais_dans(w, ignorer=()) -> list:
    """Les textes français affichés, une fois ôtés ceux qu'on sait légitimes."""
    mauvais = []
    for t in texte_visible(w):
        for ligne in re.sub(r"<[^>]+>", " ", t).splitlines():
            ligne = ligne.strip()
            if not ligne or any(x in ligne for x in ignorer):
                continue
            if francais(ligne):
                mauvais.append(ligne)
    return sorted(set(mauvais))


#: COMBIEN DE TEXTES FRANÇAIS RESTENT VISIBLES, fenêtre par fenêtre.
#:
#: Ce n'est pas une cible, c'est un CLIQUET. Les quatre relevés automatiques de `outils/` ne
#: voient que ce qui est écrit dans le code ; ce tableau-ci mesure ce qu'un utilisateur a
#: réellement sous les yeux en parcourant l'application, y compris les infobulles des widgets
#: imbriqués et les entrées des listes déroulantes — et le compte est tout autre.
#:
#: La règle : ces nombres ne doivent JAMAIS augmenter. Chaque traduction les fait descendre, et
#: le chiffre inscrit ici descend avec eux. Tant qu'ils ne sont pas à zéro, l'anglais n'est pas
#: fini, et ce tableau dit exactement de combien.
#: Plafond par panneau, pour les essais de méthode.
CLIQUET_PANNEAU = 136

CLIQUET_FRANCAIS = {
    "fenêtre principale et ses panneaux": 474,
    "QtaimMmWindow": 184,
    "ScreeningWindow": 57,
    "BioDialog": 39,
    "AirDialog": 22,
}


class EnAnglais:
    @classmethod
    def setUpClass(cls):
        cls._avant = QSettings("Lilian", "Lilian").value("lang", "fr")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        QSettings("Lilian", "Lilian").setValue("lang", cls._avant or "fr")
        i18n.set_lang("fr")


class SansModales:
    """Intercepte les boîtes : une boîte oubliée bloque la suite sans un mot."""

    def setUp(self):
        self.dits = []
        self._vrais = {n: getattr(QMessageBox, n)
                       for n in ("information", "warning", "critical", "question")}
        for n in self._vrais:
            setattr(QMessageBox, n,
                    staticmethod(lambda *a, _n=n, **k: (self.dits.append((_n, str(a[2]))),
                                                        QMessageBox.Yes)[1]))

    def tearDown(self):
        for n, f in self._vrais.items():
            setattr(QMessageBox, n, f)


def fenetre():
    """Une fenêtre avec un projet neuf ET la molécule dessinée.

    LE PROJET D'ABORD. `_set_project` remet la molécule à l'état du projet — vide pour un projet
    neuf —, si bien que des atomes posés avant disparaissent sans un mot : le panneau se plaignait
    alors d'autre chose, et on cherchait le défaut au mauvais endroit.
    """
    from lilian.ui.main_window import LilianProject, MainWindow
    w = MainWindow()
    w._set_project(LilianProject.create(str(Path(tempfile.mkdtemp()) / "essai.lilian")))
    w.mol.atoms.clear()
    w.mol.bonds.clear()
    for e, c in zip(ELS, XYZ):
        edit.add_free_atom(w.mol, e, tuple(c), 0, 0)
    w.mol.perceive_bonds()
    return w


def choisir_methode(panneau, cle: str) -> bool:
    """Désigne la méthode de calcul par sa clé (« gfn2 », « hf »…).

    Le moteur ne vient PAS de `panneau.level` mais du choix de méthode : poser l'indice sans
    toucher au sélecteur laissait le panneau sur sa méthode par défaut, et il se plaignait d'un
    moteur absent que le test n'avait jamais demandé.
    """
    cb = panneau.setup.cb_func
    for i in range(cb.count()):
        if cb.itemData(i, Qt.UserRole) == cle:
            cb.setCurrentIndex(i)
            _app.processEvents()
            return True
    return False


def fermer(w):
    w.a_des_modifications = lambda: False
    w.close()
    w.deleteLater()


def attendre(thread, limite_ms: int = 20000):
    """Laisse le fil de calcul finir, sans bloquer la boucle d'événements."""
    import time
    t0 = time.time()
    while thread is not None and thread.isRunning() and (time.time() - t0) * 1000 < limite_ms:
        _app.processEvents()
        time.sleep(0.01)
    _app.processEvents()


# ===================================================================================================
class MethodeQuantiqueXtb(SansModales, EnAnglais, unittest.TestCase):
    """xtb : optimisation, puis fréquences. Le moteur est remplacé, tout le reste tourne."""

    def _lancer(self, tache: str, faux=None):
        faux = faux or FM.FauxXtb(ELS, XYZ)
        from lilian.engines import manager
        vrais = (manager.xtb_exe, manager.run_stream, manager.status)
        manager.xtb_exe, manager.run_stream = faux.xtb_exe, faux.run_stream
        manager.status = lambda: dict(vrais[2](), xtb=True)
        w = fenetre()
        try:
            p = w.calc
            # LA MÉTHODE D'ABORD : la choisir remet la tâche à celle que la méthode propose, et
            # une tâche posée avant était silencieusement remplacée.
            self.assertTrue(choisir_methode(p, "gfn2"), "GFN2-xTB introuvable")
            p.task = tache
            p.on_result = w._record_result
            p.run_current()
            attendre(getattr(p, "thread", None))
            return w, p, faux
        except Exception:
            fermer(w)
            manager.xtb_exe, manager.run_stream, manager.status = vrais
            raise
        finally:
            manager.xtb_exe, manager.run_stream, manager.status = vrais

    def test_une_optimisation_aboutit_et_s_affiche(self):
        w, p, faux = self._lancer("opt")
        try:
            self.assertTrue(faux.appels, "le moteur n'a jamais été appelé")
            self.assertIn("--opt", " ".join(faux.appels[0]))
            self.assertIsNotNone(p.result, "aucun résultat n'est arrivé au panneau")
            self.assertAlmostEqual(-25.874590291234, p.result["E"], places=9)
            self.assertEqual(1, w.proj_panel.results.count(),
                             "le calcul doit s'inscrire dans les résultats")
            dossier = Path(p._last["folder"])
            self.assertTrue((dossier / "result.json").exists(),
                            "sans result.json, le calcul ne se rouvrira pas")
        finally:
            fermer(w)

    def test_le_journal_et_le_panneau_sont_en_anglais(self):
        w, p, _f = self._lancer("opt")
        try:
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)

    def test_les_frequences_sont_lues_et_le_mode_imaginaire_signale(self):
        faux = FM.FauxXtb(ELS, XYZ, freqs=(-112.40, 305.77, 412.91))
        w, p, _f = self._lancer("optfreq", faux)
        try:
            self.assertIsNotNone(p.result)
            # Le panneau reçoit les modes sous « vibs », et le compte d'imaginaires sous
            # « n_imag » : c'est la forme que `xtb_freq` rend.
            self.assertEqual("freq", p.result.get("kind"))
            self.assertTrue(p.result.get("vibs"), "aucun mode de vibration n'est arrivé")
            self.assertEqual(1, p.result.get("n_imag"),
                             "la fréquence imaginaire doit être comptée")
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)

    def test_le_code_de_reproductibilite_est_ecrit(self):
        w, p, _f = self._lancer("opt")
        try:
            code = (p._last or {}).get("code") or ""
            self.assertTrue(code.startswith("LIL1"), "code inattendu : %r" % code)
            self.assertIn("XTB", code.upper())
        finally:
            fermer(w)


class MethodeQuantiquePyscf(SansModales, EnAnglais, unittest.TestCase):

    def _lancer(self, avec_rmn=False):
        from lilian.qm import pyscfrun
        faux = FM.FauxPyscf(ELS, XYZ, avec_rmn=avec_rmn)
        vrai = pyscfrun.run
        pyscfrun.run = faux.run
        w = fenetre()
        try:
            p = w.calc
            p.task = "opt"
            # `level` est un INDICE dans le catalogue, pas une liste déroulante : on cherche le
            # premier niveau dont le moteur est PySCF.
            if not choisir_methode(p, "hf"):
                self.skipTest("aucune méthode PySCF proposée")
            p.on_result = w._record_result
            p.run_current()
            attendre(getattr(p, "thread", None))
            return w, p, faux
        finally:
            pyscfrun.run = vrai

    def test_un_calcul_pyscf_aboutit(self):
        w, p, faux = self._lancer()
        try:
            if not faux.appels:
                self.skipTest("aucun niveau PySCF proposé dans cette configuration")
            self.assertIsNotNone(p.result)
            self.assertAlmostEqual(-76.4213456789, p.result["E"], places=7)
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)


class MethodeScan(SansModales, EnAnglais, unittest.TestCase):
    """Le scan : le défaut signalé portait sur l'affichage (deux journaux, graduations)."""

    def test_un_scan_1d_va_jusqu_au_bout(self):
        from lilian.engines import manager
        faux = FM.FauxXtb(ELS, XYZ)
        vrais = (manager.xtb_exe, manager.run_stream, manager.status)
        manager.xtb_exe, manager.run_stream = faux.xtb_exe, faux.run_stream
        manager.status = lambda: dict(vrais[2](), xtb=True)
        w = fenetre()
        try:
            p = w.calc
            choisir_methode(p, "gfn2")
            # Le scan lit les DEUX ATOMES DÉSIGNÉS dans la vue, pas un réglage : c'est le geste
            # que fait l'utilisateur avec « Choisir les deux atomes… ».
            w.view3d.measure_ids = [0, 1]
            p._scan_cfg = {"mode": "1d", "i": 0, "j": 1, "d1": 2.5, "d2": 1.5, "n": 7}
            p.scan_pair = (0, 1)
            p.on_result = w._record_result
            p.run_scan()
            attendre(getattr(p, "thread", None))
            self.assertTrue(faux.appels, "le moteur n'a pas été appelé")
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            manager.xtb_exe, manager.run_stream, manager.status = vrais
            fermer(w)

    def test_les_graduations_suivent_l_etendue(self):
        """Le cas de l'utilisateur : un scan de 2,5 à 1,5 Å ne donnait que deux ou trois traits."""
        from lilian.ui.calc_panel import pas_de_graduation
        for etendue, mini in ((1.0, 5), (20.0, 4), (0.4, 4), (250.0, 4)):
            pas = pas_de_graduation(etendue, cibles=7)
            self.assertGreaterEqual(int(etendue / pas) + 1, mini,
                                    "étendue %g : %d traits" % (etendue, int(etendue / pas) + 1))

    def test_un_seul_journal_est_visible_pendant_le_scan(self):
        from lilian.ui.calc_panel import CalcPanel
        from lilian.chem.molecule import Molecule
        p = CalcPanel(Molecule, lambda: None, lambda: Path(tempfile.mkdtemp()))
        try:
            p._give_room_to_results()
            p._show_scan_config(False)
            visibles = [not p.scan_run.isHidden(), not p._logw.isHidden()]
            self.assertEqual(1, sum(visibles), "deux journaux à l'écran")
            p._show_scan_config(False, en_cours=False)
            self.assertEqual(0, sum([not p.scan_run.isHidden(), not p._logw.isHidden()]),
                             "un journal reste après la fin")
        finally:
            p.deleteLater()


class MethodeRmn(SansModales, EnAnglais, unittest.TestCase):

    def test_la_rmn_aboutit_et_s_affiche_en_anglais(self):
        from lilian.qm import pyscfrun
        faux = FM.FauxPyscf(ELS, XYZ, avec_rmn=True)
        vrai = pyscfrun.run
        pyscfrun.run = faux.run
        w = fenetre()
        try:
            from lilian.nmr import qmnmr
            s = qmnmr.NmrSettings()
            s.conformers = False
            s.optimize = False
            s.tms_reference = False
            d = Path(tempfile.mkdtemp())
            res = qmnmr.run_nmr(w.mol, d, s, log=lambda m: None)
            self.assertTrue(res.get("ok") or res.get("preds") is not None,
                            "la RMN n'a rien rendu : %s" % str(res)[:160])
            from lilian.ui.nmr_dialog import NmrDialog
            preds = res.get("preds") or []
            dlg = NmrDialog(None, preds, w.mol, qm=res)
            try:
                mauvais = francais_dans(dlg)
                self.assertEqual([], mauvais, "français affiché : %s" % mauvais[:4])
            finally:
                dlg.close()
        finally:
            pyscfrun.run = vrai
            fermer(w)

    def test_les_notes_de_la_rmn_sont_en_anglais(self):
        from lilian.traduction import tr_texte
        for fr in ("référence TMS indisponible (%s) : les valeurs affichées sont des écrans σ, "
                   "pas des δ",
                   "<b>Sans référence TMS</b> : les valeurs du tableau sont des écrans σ, pas des "
                   "déplacements δ."):
            self.assertFalse(francais(re.sub(r"<[^>]+>", " ", tr_texte(fr))), fr[:50])


class MethodeDocking(SansModales, EnAnglais, unittest.TestCase):
    """Vina et smina : même panneau, même chaîne, deux barèmes."""

    def _lancer(self, moteur: str):
        from lilian.dock import run as dockrun
        faux = FM.faux_dock(moteur=moteur)
        vrai = dockrun.run
        dockrun.run = faux
        w = fenetre()
        try:
            p = w.dock_panel
            res = faux(Path(tempfile.mkdtemp()), {"targets": ["1IEP"]})
            p.t0 = __import__("time").time()
            p._finished(res)
            _app.processEvents()
            return w, p, res
        finally:
            dockrun.run = vrai

    def test_vina_affiche_ses_poses(self):
        w, p, res = self._lancer("vina")
        try:
            self.assertEqual(3, p.table.rowCount(), "trois poses attendues")
            scores = [p.table.item(r, 2).text() for r in range(p.table.rowCount())]
            self.assertTrue(any("-8.4" in s for s in scores), "scores affichés : %s" % scores)
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)

    def test_smina_passe_par_la_meme_chaine(self):
        w, p, _res = self._lancer("smina")
        try:
            self.assertEqual(3, p.table.rowCount())
            bulle = p.table.horizontalHeaderItem(2).toolTip()
            self.assertIn("smina", bulle, "le barème doit être nommé dans l'infobulle")
            self.assertFalse(francais(re.sub(r"<[^>]+>", " ", bulle)), bulle)
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)

    def test_un_echec_de_docking_se_dit_en_anglais(self):
        w = fenetre()
        try:
            p = w.dock_panel
            p.t0 = __import__("time").time()
            p._finished({"ok": False, "error": "receptor preparation failed"})
            _app.processEvents()
            self.assertLessEqual(len(francais_dans(p)), CLIQUET_PANNEAU,
                                 "le français affiché a AUGMENTÉ dans ce panneau")
        finally:
            fermer(w)


class MethodeCriblage(SansModales, EnAnglais, unittest.TestCase):
    """Le criblage, DOCKING COMPRIS : c'est la chaîne la plus longue du logiciel."""

    @staticmethod
    def _csv(n=4):
        p = Path(tempfile.mkdtemp()) / "molecules.csv"
        lignes = ["ID;SMILES"] + ["mol%d;%s" % (i, s) for i, s in enumerate(
            ["CCO", "c1ccccc1", "CC(=O)O", "CCN"][:n], 1)]
        p.write_text("\n".join(lignes) + "\n", encoding="utf-8")
        return p

    def test_une_chaine_avec_docking_va_jusqu_au_bout(self):
        from lilian.dock import run as dockrun
        from lilian.screen import pipeline as P
        vrai = dockrun.run
        dockrun.run = FM.faux_dock(cibles=["1IEP"], n_poses=2)
        try:
            csv = self._csv()
            chaine = [
                {"kind": "csv", "params": {"path": str(csv), "limit": 0}},
                {"kind": "lipinski", "params": {}},
                {"kind": "dock", "params": {"targets": ["1IEP"], "exhaustiveness": 4}},
            ]
            d = Path(tempfile.mkdtemp())
            journal = []
            res = P.run_chain(chaine, d, log=journal.append, cancel=lambda: False)
            self.assertTrue(res.get("ok", True), "le criblage a échoué : %s" % str(res)[:200])
            self.assertTrue((d / "resultats.csv").exists(),
                            "le tableau complet doit être écrit : %s"
                            % sorted(x.name for x in d.iterdir()))
            lignes = (d / "resultats.csv").read_text(encoding="utf-8-sig").splitlines()
            self.assertGreaterEqual(len(lignes), 2, "le tableau est vide")
            self.assertTrue(lignes[0].isascii(), "l'en-tête doit rester en ASCII pour un tableur")
            mauvais = [l for l in journal if francais(l)]
            self.assertEqual([], mauvais, "journal français : %s" % mauvais[:4])
        finally:
            dockrun.run = vrai

    def test_la_fenetre_de_criblage_est_en_anglais(self):
        from lilian.ui.screening_window import ScreeningWindow
        w = ScreeningWindow()
        try:
            mauvais = francais_dans(w)
            self.assertEqual([], mauvais, "français affiché : %s" % mauvais[:4])
        finally:
            w.close()

    def test_un_csv_mal_formé_se_plaint_en_anglais(self):
        from lilian.screen import pipeline as P
        p = Path(tempfile.mkdtemp()) / "mauvais.csv"
        p.write_text("NOM;MOLECULE\na;CCO\n", encoding="utf-8")
        with self.assertRaises(ValueError) as e:
            P.read_csv(str(p), 0, True, True, lambda s: None)
        self.assertFalse(francais(str(e.exception)), str(e.exception))


class MethodeQtaimMm(SansModales, EnAnglais, unittest.TestCase):

    def test_la_fenetre_est_en_anglais(self):
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        w = QtaimMmWindow()
        try:
            mauvais = francais_dans(w)
            self.assertEqual([], mauvais, "français affiché : %s" % mauvais[:4])
        finally:
            w.close()

    def test_une_campagne_sur_une_pose_lue_aboutit(self):
        from aide_complexe import complexe
        from lilian.dock import complexe as CX
        from lilian.dock import qtaimmm as Q
        from lilian.dock import qtaimmm_run as R
        texte, _e, _x = complexe(avec_h_prot=True, avec_h_lig=True)
        f = Path(tempfile.mkdtemp()) / "c.pdb"
        f.write_text(texte, encoding="utf-8")
        prep = CX.preparer(str(f), garder=[])
        self.assertTrue(prep["ok"], prep.get("error"))
        s = Q.Settings()
        s.qm_radius = 5.0
        journal = []
        camp = R.Campaign(s, prep["rec_atoms"],
                          [CX.molecule_du_ligand(prep["lig_els"], prep["lig_xyz"], "lig")],
                          CX.dock_fixe(prep["lig_els"], prep["lig_xyz"]),
                          lambda cl, charge, sub: "", log=journal.append,
                          figures=[], phase="qtaim")
        with tempfile.TemporaryDirectory() as d:
            camp.run(Path(d))
        self.assertEqual([], camp.failures)
        mauvais = [l for l in journal if francais(l)]
        self.assertEqual([], mauvais, "journal français : %s" % mauvais[:4])


class LesFenetresSontEnAnglais(SansModales, EnAnglais, unittest.TestCase):
    """Un tour de toutes les fenêtres, ouvertes pour de vrai — et le cliquet qui va avec."""

    def test_le_cliquet_ne_remonte_pas(self):
        """Le compte de français visible ne doit JAMAIS augmenter.

        Il n'est pas encore à zéro : ce relevé-ci voit ce que les quatre outils de `outils/` ne
        voyaient pas — les infobulles des widgets imbriqués, les entrées des listes déroulantes,
        les cellules de tableau —, et il a révélé plusieurs centaines de textes que l'on croyait
        traduits. Le chiffre inscrit dans `CLIQUET_FRANCAIS` dit où en est le travail ; ce test
        interdit qu'il remonte, et doit être abaissé à chaque traduction.
        """
        mesures = {}
        w = fenetre()
        try:
            for dock in ("calc_dock", "dock_dock", "md_dock", "nmr_dock"):
                d = getattr(w, dock, None)
                if d is not None:
                    d.show()
            _app.processEvents()
            mesures["fenêtre principale et ses panneaux"] = len(francais_dans(w))
        finally:
            fermer(w)
        from lilian.ui.air_dialog import AirDialog
        from lilian.ui.bio_dialog import BioDialog
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        from lilian.ui.screening_window import ScreeningWindow
        for cls in (QtaimMmWindow, ScreeningWindow, BioDialog, AirDialog):
            d = cls()
            try:
                _app.processEvents()
                mesures[cls.__name__] = len(francais_dans(d))
            finally:
                d.close()
        remontees = {k: (CLIQUET_FRANCAIS[k], v) for k, v in mesures.items()
                     if v > CLIQUET_FRANCAIS.get(k, 0)}
        self.assertEqual({}, remontees,
                         "du français est RÉAPPARU (plafond, mesuré) : %s" % remontees)
        # On ne vérifie QUE la remontée. Exiger que le chiffre inscrit soit exact obligerait à le
        # mettre à jour au caractère près, y compris quand l'ordre des tests change ce qui est
        # construit : un contrôle qui échoue pour une bonne nouvelle finit par être désactivé, et
        # c'est le cliquet lui-même qu'on perdrait.
        self.assertTrue(mesures, "rien n'a été mesuré")

    def test_les_fenetres_a_part(self):
        from lilian.ui.bio_dialog import BioDialog
        from lilian.ui.engines_dialog import EnginesDialog
        from lilian.ui.info_dialog import InfoDialog
        for cls in (InfoDialog, EnginesDialog, BioDialog):
            d = cls()
            try:
                mauvais = francais_dans(d)
                self.assertEqual([], mauvais,
                                 "%s : %s" % (cls.__name__, mauvais[:4]))
            finally:
                d.close()


if __name__ == "__main__":
    unittest.main()
