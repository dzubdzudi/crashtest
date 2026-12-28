# -*- coding: utf-8 -*-
"""Lot 66 — MM-GBSA réparé, étapes conservées, résultat unique, anglais des figures, rapport final."""
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aide_md import charger, source_embarquee, tripeptide  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"


def _app():
    return QApplication.instance() or QApplication([])


class _Sig:
    def __init__(self):
        self.a = []

    def connect(self, f, *x, **k):
        self.a.append(f)

    def emit(self, *x):
        for f in list(self.a):
            f(*x)


class MmgbsaNeCompteJamaisLeLigandDeuxFois(unittest.TestCase):
    """« failed value error, xyz must be shape (any, 3237, 3) you supplied (100, 3254, 3) ».

    MDTraj classe certains noms de résidus comme protéine — « UNK » en fait partie, et c'est le nom
    que portent beaucoup de ligands sortis d'un docking. Concaténer les deux sélections mettait le
    ligand DEUX FOIS, d'où l'écart de 17 atomes. Le plantage n'était que la partie visible : si le
    ligand compte pour de la protéine, le « récepteur seul » le contient et la différence d'énergies
    ne mesure plus rien.
    """

    def _trajectoire(self, resname):
        import mdtraj as md
        import numpy as np
        d = pathlib.Path(tempfile.mkdtemp())
        chemin, _e = tripeptide(d)
        pep = md.load(str(chemin))
        top = pep.topology.copy()
        ch = top.add_chain()
        r = top.add_residue(resname, ch, resSeq=500)
        for i in range(3):
            top.add_atom("C%d" % i, md.element.carbon, r)
        n = 4
        xyz = np.zeros((n, pep.n_atoms + 3, 3), dtype=np.float32)
        for k in range(n):
            xyz[k, :pep.n_atoms] = pep.xyz[0]
            xyz[k, pep.n_atoms:] = pep.xyz[0].mean(axis=0) + np.array(
                [[0.5, 0, 0], [0.6, 0, 0], [0.7, 0, 0]])
        t = md.Trajectory(xyz, top)
        t.time = np.arange(n, dtype=float)
        t[0].save_pdb(str(d / "system.pdb"))
        t.save_dcd(str(d / "production.dcd"))
        return d, pep.n_atoms

    def test_un_ligand_nomme_unk_ne_plante_plus(self):
        """« UNK » est classé protéine par MDTraj : c'est précisément le cas qui échouait."""
        esp = charger(["mmgbsa", "resume_mmgbsa"], journal=[])
        d, _n = self._trajectoire("UNK")
        avant = os.getcwd()
        os.chdir(d)
        try:
            with self.assertRaises(RuntimeError) as e:
                esp["mmgbsa"](None, {"ligand_resnames": ["UNK"], "protein_ff": "amber14-all.xml"})
        finally:
            os.chdir(avant)
        msg = str(e.exception)
        self.assertNotIn("must be shape", msg,
                         "le découpage ne doit plus produire une trajectoire incohérente")
        # Le message est désormais en anglais — le texte d'une exception traverse le journal tel
        # quel, sans passer par l'entonnoir de traduction — et il dit quoi fournir.
        self.assertIn("the force field cannot build this subsystem", msg,
                      "on doit atteindre l'étape du champ de forces : %s" % msg[:120])
        self.assertIn("provide the ligand as an SDF file", msg,
                      "le message doit dire comment s'en sortir : %s" % msg[:160])

    def test_le_ligand_est_retire_de_la_selection_proteine(self):
        src = source_embarquee()
        i = src.find("def mmgbsa(")
        bloc = src[i:src.index("\ndef ", i)]        # la fonction ENTIÈRE : une tranche fixe se périme
        self.assertIn("ens_lig", bloc)
        self.assertIn('if int(i) not in ens_lig', bloc,
                      "le ligand doit être ôté de la sélection protéine, pas seulement ajouté après")

    def test_un_recouvrement_restant_est_refuse_et_non_calcule(self):
        """Un ΔG calculé sur un récepteur contenant le ligand vaudrait zéro sans rien signaler."""
        src = source_embarquee()
        i = src.find("def mmgbsa(")
        # La fenêtre est celle de la FONCTION : un nombre de caractères fixe lie le test à la
        # longueur du code, et un commentaire ajouté suffit alors à le faire échouer pour rien.
        j = src.find("\ndef ", i + 1)
        self.assertIn("se recouvre encore", src[i:j if j > 0 else len(src)])

    def test_le_ligand_recoit_ses_parametres(self):
        """Un ligand paramétré par OpenFF pendant la production doit l'être ici aussi."""
        src = source_embarquee()
        i = src.find("def mmgbsa(")
        bloc = src[i:src.index("\ndef ", i)]        # la fonction ENTIÈRE : une tranche fixe se périme
        self.assertIn("ligand_template_generator", bloc,
                      "sans son générateur, tout ligand réel fait échouer le MM-GBSA")


class ToutesLesEtapesSeMarquentFaites(unittest.TestCase):
    """« j'avais tout fini jusqu'au 6 (analyse) […] il n'a retenu que jusqu'au 4 (NPT) ».

    Le marquage était répété dans chaque branche, et trois l'avaient oublié : la production,
    l'analyse et le MM-GBSA. Une dynamique menée jusqu'à l'analyse rouvrait donc en n'ayant retenu
    que l'équilibrage.
    """

    def test_chaque_sortie_reussie_marque_son_etape(self):
        src = source_embarquee()
        sorties = [m.start() for m in
                   re.finditer(r'json\.dump\(res, open\("result\.json", "w"\)', src)]
        self.assertGreaterEqual(len(sorties), 2)
        # les deux sorties « par étape » (la troisième est le mode « d'un coup », sans étapes)
        for s in sorties[:2]:
            self.assertIn("marquer_etape(st)", src[max(0, s - 900):s],
                          "une sortie d'étape qui ne marque rien fait disparaître le travail")

    def test_le_marquage_est_a_un_seul_endroit_par_chemin(self):
        """Répété par branche, il a été oublié trois fois ; il tient maintenant au point commun."""
        src = source_embarquee()
        appels = src.count("marquer_etape(st)") - src.count("def marquer_etape(st)")
        self.assertEqual(2, appels,
                         "un appel par chemin de sortie, et pas un par branche")


class LesReglagesSontReprisALaReouverture(unittest.TestCase):
    """« il affiche point d'exclamation pour dire que les paramètres ont changés ».

    Le dossier rouvrait avec les réglages par défaut : une dynamique menée avec redistribution des
    masses d'hydrogène et un pas de 4 fs se rouvrait en 2 fs sans redistribution, et toutes les
    étapes franchies passaient en « à refaire ».
    """

    def setUp(self):
        _app()
        import lilian.ui.md_panel as MP
        from lilian.ui.md_panel import MdPanel
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.pan = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp, lambda *a: None)
        self.pan.open_staged()
        self.pan._staged.out.setText(str(self.tmp))
        self.fils = []
        essais = self.fils

        class Faux:
            def __init__(s, w, j):
                s.log, s.progress, s.done = _Sig(), _Sig(), _Sig()
                essais.append(s)

            def isRunning(s):
                return False

            def start(s):
                pass

        self._vrai, MP.MdThread, self._MP = MP.MdThread, Faux, MP

    def tearDown(self):
        self._MP.MdThread = self._vrai

    def _lancer(self, **kw):
        from lilian.md.run import MdSettings
        s = MdSettings()
        s.pdb = str(self.tmp / "x.pdb")
        s.task, s.stage = "md", "npt"
        s.ligand_from_editor, s.ligand_sdf = False, ""
        for k, v in kw.items():
            setattr(s, k, v)
        self.pan._run_stage(s, "npt", lambda *a: None, lambda *a: None, lambda *a: None)
        return s

    def test_les_reglages_sont_ecrits_dans_le_dossier(self):
        self._lancer(timestep_fs=4.0, hydrogen_mass_repartition=True, temperature=310.0)
        f = pathlib.Path(self.pan._staged_dir) / "reglages.json"
        self.assertTrue(f.exists())
        brut = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(4.0, brut["timestep_fs"])
        self.assertTrue(brut["hydrogen_mass_repartition"])
        self.assertNotIn("stage", brut, "l'étape change à chaque lancement : elle n'en fait pas partie")

    def test_ils_sont_repris_dans_une_fenetre_neuve(self):
        self._lancer(timestep_fs=4.0, hydrogen_mass_repartition=True, temperature=310.0)
        self.pan._staged.close()
        self.pan._staged = None
        self.pan.open_staged()
        fen = self.pan._staged
        fen.dt.setValue(2.0)
        fen.hmr.setChecked(False)
        fen.temp.setValue(300.0)
        fen.out.setText(str(self.tmp))
        self.pan._dossier_change()
        self.assertEqual(4.0, fen.dt.value(), "le pas d'intégration doit être repris")
        self.assertTrue(fen.hmr.isChecked(), "la redistribution des masses doit être reprise")
        self.assertEqual(310.0, fen.temp.value())

    def test_l_aller_retour_des_reglages_est_fidele(self):
        """`appliquer_reglages` est l'inverse de `collect` : le test est ce qui les tient ensemble."""
        fen = self.pan._staged
        s = fen.collect("production")
        s.timestep_fs, s.temperature, s.production_ns = 4.0, 312.5, 7.5
        s.hydrogen_mass_repartition, s.soft_start = True, False
        s.box_padding, s.ion_concentration, s.ph = 1.4, 0.2, 7.4
        fen.appliquer_reglages(s)
        s2 = fen.collect("production")
        for champ in ("timestep_fs", "temperature", "production_ns",
                      "hydrogen_mass_repartition", "soft_start", "box_padding",
                      "ion_concentration", "ph"):
            with self.subTest(champ=champ):
                self.assertEqual(getattr(s, champ), getattr(s2, champ))

    def test_les_reglages_sont_repris_avant_les_etapes(self):
        """Marquer d'abord comparerait aux réglages par défaut, donc périmerait tout aussitôt."""
        src = (RACINE / "ui" / "md_panel.py").read_text(encoding="utf-8")
        i = src.find("def _dossier_change(")
        bloc = src[i:src.find("def _etapes_faites(", i)]
        self.assertLess(bloc.find("_reprendre_reglages()"), bloc.find("marquer_faites("),
                        "les réglages doivent être repris AVANT le marquage des étapes")


class UnSeulResultatParCalcul(unittest.TestCase):
    """« il faudrait qu'un seul result pour toute la MD » — et de même pour le dock QTAIM/MM."""

    def setUp(self):
        _app()
        from lilian.project2 import LilianProject
        self.dir = pathlib.Path(tempfile.mkdtemp())
        self.p = LilianProject.create(self.dir / "P.lilian", "essai")
        self.sid = self.p.sessions()[0]["id"]
        self.run = self.p.new_run_dir("md")

    def _inscrire(self, kind, titre, resume, code):
        ancien = self.p.result_du_dossier(self.sid, kind, str(self.run))
        if ancien is not None:
            f = dict(ancien.get("summary") or {})
            f.update(resume)
            self.p.maj_result(ancien["id"], titre, {}, f, code, str(self.run))
        else:
            self.p.add_result(self.sid, kind, titre, {}, resume, code, str(self.run))

    def test_sept_etapes_font_un_resultat(self):
        for e in ("prep", "minimize", "nvt", "npt", "production", "analysis", "mmgbsa"):
            self._inscrire("md", "Dynamique — %s" % e, {e: True}, "LIL1,MD,MD,MD,STAGE:%s" % e)
        self.assertEqual(1, len(self.p.results(self.sid)))

    def test_le_resume_s_enrichit_au_lieu_de_s_ecraser(self):
        self._inscrire("md", "a", {"atomes": 17402}, "c1")
        self._inscrire("md", "b", {"rmsd": 0.77}, "c2")
        r = self.p.results(self.sid)[0]
        self.assertEqual({"atomes": 17402, "rmsd": 0.77}, r["summary"])
        self.assertEqual("c2", r["code"], "le code suit la dernière étape")

    def test_deux_dossiers_restent_deux_resultats(self):
        """Fusionner par dossier ne doit pas confondre deux calculs différents."""
        self._inscrire("md", "a", {}, "c1")
        autre = self.p.new_run_dir("md")
        self.p.add_result(self.sid, "md", "b", {}, {}, "c2", str(autre))
        self.assertEqual(2, len(self.p.results(self.sid)))

    def test_les_deux_phases_du_dock_font_un_resultat(self):
        for phase in ("dock", "qtaim"):
            self._inscrire("dock_qtaimmm", "Docking QTAIM/MM — %s" % phase, {phase: 3}, "c")
        self.assertEqual(1, len(self.p.results(self.sid)))

    def test_un_genre_different_reste_un_resultat_different(self):
        self._inscrire("md", "a", {}, "c1")
        self._inscrire("dock_qtaimmm", "b", {}, "c2")
        self.assertEqual(2, len(self.p.results(self.sid)))


class LesFiguresSontDanLaLangueDeLInterface(unittest.TestCase):
    """« contact énergie l'image 2D c'est écrit en français dessus ».

    Les figures sont dessinées dans un SOUS-PROCESSUS, qui démarrait toujours dans la langue par
    défaut. Les titres peints sur les images restaient donc français quelle que soit l'interface —
    et une figure se télécharge pour être publiée.
    """

    def test_la_langue_part_avec_le_travail(self):
        src = (RACINE / "dock" / "qtaimmm_run.py").read_text(encoding="utf-8")
        self.assertIn('job["lang"] = i18n.lang()', src)

    def test_le_sous_processus_la_pose(self):
        src = (RACINE / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        i = src.find("def run_payload(")
        bloc = src[i:i + 1400]
        self.assertIn("i18n.set_lang(langue)", bloc)
        self.assertLess(bloc.find("i18n.set_lang"), bloc.find('sortie = {"figures"'),
                        "la langue doit être posée AVANT de dessiner quoi que ce soit")

    def test_le_worker_pose_vraiment_la_langue_recue(self):
        import pickle

        from lilian import i18n
        from lilian.dock import figs_worker
        avant = i18n.lang()
        try:
            i18n.set_lang("fr")
            d = pathlib.Path(tempfile.mkdtemp())
            f = d / "job.pkl"
            with open(f, "wb") as fh:
                pickle.dump({"lang": "en", "want": [], "dir": str(d)}, fh)
            try:
                figs_worker.run_payload(str(f))
            except Exception:
                pass                       # le travail est vide : seul le réglage de langue compte
            self.assertEqual("en", i18n.lang())
        finally:
            i18n.set_lang(avant)

    def test_les_textes_peints_sont_traduits(self):
        from lilian import i18n
        from lilian.dock import qtaimmm_figs as F
        avant = i18n.lang()
        try:
            i18n.set_lang("en")
            self.assertEqual("Energy of the ligand–site contacts",
                             F._tr("Énergie des contacts ligand–site"))
            self.assertEqual("green: hydrogen-bond-like",
                             F._tr("vert : allure de liaison hydrogène"))
        finally:
            i18n.set_lang(avant)


class LeDockQtaimMmEstEnAnglais(unittest.TestCase):
    """« encore gros problème d'anglais dans les dock QtaiM/MM »."""

    @classmethod
    def setUpClass(cls):
        _app()
        from lilian import i18n, traduction
        i18n.set_lang("en")
        traduction.installer(QApplication.instance())

    @classmethod
    def tearDownClass(cls):
        from lilian import i18n
        i18n.set_lang("fr")

    def test_l_onglet_six_s_appelle_figures(self):
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        w = QtaimMmWindow(None, get_mol=lambda: None)
        libelles = [w.tabs.tabText(i) for i in range(w.tabs.count())]
        self.assertIn("Figures", libelles[-1])
        self.assertNotIn("Images", libelles[-1])

    def test_aucun_francais_dans_la_fenetre(self):
        from test_lot59_methodes import francais_dans

        from lilian.ui.qtaimmm_window import QtaimMmWindow
        w = QtaimMmWindow(None, get_mol=lambda: None)
        self.assertEqual([], francais_dans(w)[:3])

    def test_aucun_francais_dans_les_dialogues_de_figure(self):
        from test_lot59_methodes import francais_dans

        import lilian.ui.qtaimmm_window as W
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        for cle in OPTIONS_FIGURES:
            with self.subTest(figure=cle):
                d = W.ReglagesFigure(None, cle)
                self.assertEqual([], francais_dans(d)[:2])
                self.assertTrue(d.windowTitle().startswith("Customize"),
                                "titre encore français : %r" % d.windowTitle())
                d.close()

    def test_une_seule_pose_par_conformere_par_defaut(self):
        """« par défaut partie dock met qu'une pose retenue par conformère »."""
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        w = QtaimMmWindow(None, get_mol=lambda: None)
        self.assertEqual(1, w.sp_poses.value())
        self.assertEqual(20, w.sp_poses.maximum(), "le réglage doit rester disponible")


class LeRapportFinal(unittest.TestCase):
    """« crée un fichier final en html […] évidemment 100 % en anglais »."""

    def _report(self, avec_mmgbsa=True):
        n = 40
        r = {"frames": n, "time_ps": [10.0 * (i + 1) for i in range(n)],
             "rmsd_nm": [0.077] * n, "rmsd_ligand_nm": [0.070 + 0.001 * i for i in range(n)],
             "rg_nm": [1.42] * n, "rmsf_nm": [0.05] * 12, "residues": list(range(1, 13)),
             "contacts": [35.0] * n, "contact_nm": 0.4, "hbond_occupancy": 0.1,
             "hbonds": [["LIG-N1", "LIG-H6", "ASP189-OD1"]]}
        if avec_mmgbsa:
            r["mmgbsa"] = {"frames": n, "dG_kj": -130.0, "dG_sd": 12.0, "dG_kcal": -31.07,
                           "sem_kj": 1.9, "e_complex": -1, "e_receptor": -1, "e_ligand": -1,
                           "note": "x"}
        return r

    def test_la_page_est_autonome(self):
        """Elle s'envoie à un collègue : elle ne doit dépendre de rien."""
        from lilian.md import rapport_html as R
        out = pathlib.Path(tempfile.mkdtemp()) / "md_report.html"
        R.ecrire(out, self._report(), {"timestep_fs": 4.0})
        txt = out.read_text(encoding="utf-8")
        avant_script = txt.split("<script")[0]
        self.assertNotIn("http", avant_script, "aucune ressource extérieure")
        # Les courbes sont tracées par le script de la page elle-même : ce sont son code et ses
        # données qui doivent s'y trouver, pas un SVG déjà écrit.
        self.assertIn("<svg width=", txt, "la page doit porter de quoi dessiner ses courbes")
        self.assertIn('id="data"', txt, "les données doivent être dans le fichier")
        self.assertNotIn("src=", txt, "aucun fichier extérieur appelé")
        self.assertGreater(len(txt), 8000)

    def test_elle_est_entierement_en_anglais(self):
        from lilian.md import rapport_html as R
        out = pathlib.Path(tempfile.mkdtemp()) / "md_report.html"
        R.ecrire(out, self._report(), {"timestep_fs": 4.0, "temperature": 300.0})
        txt = out.read_text(encoding="utf-8")
        visible = re.sub(r"<style.*?</style>", " ", txt, flags=re.S)
        visible = re.sub(r"<script.*?</script>", " ", visible, flags=re.S)
        visible = re.sub(r"<[^>]+>", " ", visible)
        accentues = [m for m in re.findall(r"[A-Za-zÀ-ÿ]{4,}", visible)
                     if any(c in m for c in "éèêàùçôûî")]
        self.assertEqual([], accentues, "mots français dans la page : %s" % accentues[:5])

    def test_la_langue_de_l_interface_ne_change_pas_la_page(self):
        """Elle circule : elle est en anglais même quand Lilian est en français."""
        from lilian import i18n
        from lilian.md import rapport_html as R
        avant = i18n.lang()
        try:
            i18n.set_lang("fr")
            d = R.construire(self._report(), {})
            self.assertIn("Ligand RMSD (protein-fitted)", [c[0] for c in d["cards"]])
            self.assertIn("RMSD over time", [c["title"] for c in d["charts"]])
        finally:
            i18n.set_lang(avant)

    def test_les_rmsd_sont_en_angstroms(self):
        """Ils sont calculés en nanomètres et se lisent en ångströms : un facteur dix."""
        from lilian.md import rapport_html as R
        d = R.construire({"rmsd_nm": [0.1, 0.2], "time_ps": [10.0, 20.0], "contact_nm": 0.4}, {})
        serie = d["charts"][0]["series"][0]["y"]
        self.assertAlmostEqual(1.0, serie[0], places=6)
        self.assertAlmostEqual(2.0, serie[1], places=6)

    def test_le_mmgbsa_porte_sa_reserve_a_cote_du_nombre(self):
        """Donner un ΔG sans dire qu'il n'en est pas un serait la faute grave de cette page."""
        from lilian.md import rapport_html as R
        d = R.construire(self._report(), {})
        carte = [c for c in d["cards"] if "MM-GBSA" in c[0]]
        self.assertTrue(carte)
        self.assertIn("no entropy term", carte[0][0])
        self.assertIn("NO entropy term", d["method"])
        self.assertIn("RANK", d["method"])

    def test_sans_mmgbsa_la_page_tient_quand_meme(self):
        from lilian.md import rapport_html as R
        d = R.construire(self._report(avec_mmgbsa=False), {})
        self.assertTrue(d["cards"])
        self.assertEqual([], [c for c in d["cards"] if "MM-GBSA" in c[0]])
        self.assertNotIn("MM-GBSA", d["method"])

    def test_le_rayon_de_giration_garde_son_echelle(self):
        """Tracé depuis zéro, il devient une ligne droite — et c'est sa variation qu'on regarde."""
        from lilian.md import rapport_html as R
        d = R.construire(self._report(), {})
        rg = [c for c in d["charts"] if "gyration" in c["title"]]
        self.assertTrue(rg)
        self.assertTrue(rg[0].get("signed"), "l'échelle ne doit pas être forcée à zéro")

    def test_un_avertissement_d_analyse_est_repris(self):
        from lilian.md import rapport_html as R
        r = self._report()
        r["skip_warning"] = "0.500 ns asked for, nothing was discarded."
        d = R.construire(r, {})
        self.assertIn("nothing was discarded", d["warning"])


class LaFenetreDeRapport(unittest.TestCase):
    """« affiche sur tout l'écran cette interface de résultat […] point d'interrogation et bouton save »."""

    def setUp(self):
        _app()
        from lilian.md import rapport_html as R
        n = 30
        self.d = R.construire(
            {"frames": n, "time_ps": [10.0 * (i + 1) for i in range(n)],
             "rmsd_nm": [0.077] * n, "contacts": [35.0] * n, "contact_nm": 0.4,
             "rg_nm": [1.42] * n}, {"timestep_fs": 4.0})

    def test_elle_s_ouvre_en_grand(self):
        from PySide6.QtCore import Qt
        from lilian.ui.md_rapport import RapportMd
        w = RapportMd(None, self.d)
        self.assertTrue(w.windowState() & Qt.WindowMaximized)

    def test_elle_a_son_point_d_interrogation_et_son_bouton(self):
        from lilian.ui.md_rapport import RapportMd
        w = RapportMd(None, self.d)
        self.assertEqual("?", w.b_aide.text())
        self.assertIn("600", w.b_png.text())

    def test_la_figure_s_exporte_en_600_dpi(self):
        """Et c'est la MÊME peinture qu'à l'écran : ce qu'on publie est ce qu'on a regardé."""
        from lilian.ui.md_rapport import VueRapport
        v = VueRapport(self.d)
        img = v.image(dpi=600)
        self.assertGreater(img.width(), 6000)
        self.assertAlmostEqual(600 / 0.0254, img.dotsPerMeterX(), delta=2)
        out = pathlib.Path(tempfile.mkdtemp()) / "fig.png"
        self.assertTrue(img.save(str(out), "PNG"))
        self.assertGreater(out.stat().st_size, 50_000)

    def test_le_point_d_interrogation_dit_comment_c_est_calcule(self):
        self.assertIn("superpos", self.d["method"])
        self.assertIn("Contacts", self.d["method"])

    def test_une_vue_sans_donnees_ne_plante_pas(self):
        from lilian.ui.md_rapport import VueRapport
        v = VueRapport({})
        self.assertTrue(v.image(dpi=96).width() > 0)


if __name__ == "__main__":
    unittest.main()
