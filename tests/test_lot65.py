# -*- coding: utf-8 -*-
"""Lot 65 — un résultat de MD ou de dock QTAIM/MM est inscrit, codé et rouvrable ; MD vérifiée.

Les deux premières classes répondent à « vérif que MD et dock QTAIM/MM ajoutent bien un result
réouvrable et aussi qu'ils ont code de calcul » : on ne se contente pas de voir l'appel partir, on
rouvre le résultat et on regarde ce qui revient.

Les suivantes éprouvent l'analyse et MM-GBSA en les EXÉCUTANT, sur des trajectoires dont le résultat
est connu d'avance. OpenMM, PDBFixer et MDTraj étant installés ici, ce sont de vrais calculs et non
des imitations.
"""
import json
import math
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from aide_md import charger, tripeptide, trajectoire_connue  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"


def _app():
    return QApplication.instance() or QApplication([])


class _Signal:
    def __init__(self):
        self._abonnes = []

    def connect(self, f, *a, **k):
        self._abonnes.append(f)

    def emit(self, *a, **k):
        for f in list(self._abonnes):
            f(*a, **k)


# =====================================================================================
#  1. La dynamique inscrit un résultat, avec son code, et il se rouvre
# =====================================================================================
class LaDynamiqueInscritUnResultatRouvrable(unittest.TestCase):
    """Inscrit, muni de son code de calcul, et rouvrable — les trois, pas seulement le premier."""

    def setUp(self):
        _app()
        import lilian.ui.md_panel as MP
        from lilian.ui.md_panel import MdPanel
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.notes = []
        self.pan = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp,
                           lambda *a: self.notes.append(a))
        self.pan.open_staged()
        self.pan._staged.out.setText(str(self.tmp))
        self._vrai = MP.MdThread
        fils = []

        class FauxThread:
            def __init__(self, workdir, job):
                self.workdir, self.job = str(workdir), job
                self.log, self.progress, self.done = _Signal(), _Signal(), _Signal()
                fils.append(self)

            def isRunning(self):
                return False

            def start(self):
                pass

        MP.MdThread = FauxThread
        self._MP, self.fils = MP, fils

    def tearDown(self):
        self._MP.MdThread = self._vrai

    def _lancer(self, stage, res):
        from lilian.md.run import MdSettings
        s = MdSettings()
        s.pdb = str(self.tmp / "x.pdb")
        s.task, s.stage = "md", stage
        s.ligand_from_editor, s.ligand_sdf = False, ""
        self.pan._run_stage(s, stage, lambda *_a: None, lambda *_a: None, lambda *_a: None)
        self.fils[-1].done.emit(res)
        return self.fils[-1].workdir

    def test_chaque_etape_reussie_est_inscrite_avec_son_code(self):
        for stage in ("prep", "minimize", "nvt", "npt", "production", "analysis", "mmgbsa"):
            with self.subTest(stage=stage):
                avant = len(self.notes)
                self._lancer(stage, {"ok": True, "stage": stage, "report": {}})
                self.assertEqual(avant + 1, len(self.notes), "étape %s non inscrite" % stage)
                genre, titre, _reglages, _resume, code, dossier = self.notes[-1]
                self.assertEqual("md", genre)
                # Le titre nomme le calcul et l'étape atteinte, dans la langue de l'interface ;
                # c'est le CODE qui porte l'étape sous une forme stable, et c'est lui qu'on contrôle.
                self.assertTrue(titre.strip(), "un résultat sans titre ne se choisit pas")
                from lilian.md.run import DESCRIPTIONS
                from lilian.traduction import tr_texte
                self.assertIn(tr_texte(DESCRIPTIONS[stage][0]), titre,
                              "le titre doit dire jusqu'où le calcul est allé : %r" % titre)
                self.assertTrue(code, "l'étape %s doit porter un code de calcul" % stage)
                self.assertTrue(code.startswith("LIL1,MD,"), "code inattendu : %r" % code)
                self.assertIn("STAGE:%s" % stage, code,
                              "le code doit dire QUELLE ÉTAPE il décrit : %r" % code)
                self.assertTrue(dossier, "sans dossier, le résultat n'est pas rouvrable")

    def test_le_code_se_relit(self):
        """Un code qu'on ne sait pas relire ne sert à rien."""
        from lilian.repro import code as repro
        self._lancer("production", {"ok": True, "stage": "production", "report": {}})
        lu = repro.decode(self.notes[-1][4])
        self.assertEqual("MD", lu["engine"])
        self.assertEqual("production", lu["stage"])

    def test_les_codes_de_deux_etapes_se_distinguent(self):
        """Sans l'étape, deux codes d'un même calcul ne différaient par RIEN."""
        self._lancer("npt", {"ok": True, "stage": "npt", "report": {}})
        a = self.notes[-1][4]
        self._lancer("production", {"ok": True, "stage": "production", "report": {}})
        b = self.notes[-1][4]
        self.assertNotEqual(a, b, "les deux étapes portent le même code")

    def test_la_graine_automatique_est_partagee_par_les_etapes(self):
        """Tirée à chaque étape, elle rendait les étapes d'un même calcul incohérentes entre elles."""
        from lilian.repro import code as repro
        from lilian.md.run import MdSettings
        graines = []
        for stage in ("nvt", "npt", "production"):
            s = MdSettings()
            s.pdb = str(self.tmp / "x.pdb")
            s.task, s.stage, s.seed = "md", stage, 0        # 0 = automatique
            s.ligand_from_editor, s.ligand_sdf = False, ""
            self.pan._run_stage(s, stage, lambda *_a: None, lambda *_a: None, lambda *_a: None)
            self.fils[-1].done.emit({"ok": True, "stage": stage, "report": {}})
            graines.append(repro.decode(self.notes[-1][4])["md_options"]["seed"])
        self.assertEqual(1, len(set(graines)),
                         "les étapes doivent partager une seule graine : %s" % graines)
        self.assertTrue(all(g > 0 for g in graines))

    def test_le_dossier_inscrit_est_celui_du_travail(self):
        workdir = self._lancer("npt", {"ok": True, "stage": "npt", "report": {}})
        self.assertEqual(workdir, self.notes[-1][5])

    def test_le_resultat_se_rouvre(self):
        """On rouvre pour de bon, et l'on vérifie que le panneau a repris le calcul."""
        dossier = pathlib.Path(self._lancer("production", {"ok": True, "stage": "production",
                                                           "report": {"atoms_solvated": 4123}}))
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "result.json").write_text(json.dumps(
            {"ok": True, "stage": "production", "elapsed_s": 42.0,
             "report": {"atoms_solvated": 4123, "platform": "CPU"}}), encoding="utf-8")
        why = self.pan.restore({"folder": str(dossier), "kind": "md",
                                "code": self.notes[-1][4], "params": {}, "summary": {}})
        self.assertEqual("", why, "la réouverture a échoué : %s" % why)
        self.assertIn("Résultat rouvert", self.pan.logbox.toPlainText())

    def test_une_etape_en_echec_ninscrit_rien(self):
        avant = len(self.notes)
        self._lancer("production", {"error": "divergé"})
        self.assertEqual(avant, len(self.notes))


# =====================================================================================
#  2. Le dock QTAIM/MM inscrit un résultat, avec son code, et il se rouvre
# =====================================================================================
class LeDockQtaimMmInscritUnResultatRouvrable(unittest.TestCase):
    """Les deux phases sont inscrites séparément : un docking sans analyse reste un résultat."""

    def setUp(self):
        _app()
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        self.notes = []
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.fen = QtaimMmWindow(None, get_mol=lambda: None,
                                 on_result=lambda *a: self.notes.append(a))

    def _res(self, n=2):
        return {"rows": [{"figures": {"a": "a.png", "b": "b.png"}} for _ in range(n)],
                "csv": str(self.tmp / "resume.csv")}

    def test_les_deux_phases_sont_inscrites_avec_leur_code(self):
        for phase in ("dock", "qtaim"):
            with self.subTest(phase=phase):
                avant = len(self.notes)
                self.fen._enregistrer_resultat(self._res(), phase, str(self.tmp), 2)
                self.assertEqual(avant + 1, len(self.notes), "phase %s non inscrite" % phase)
                genre, titre, params, resume, code, dossier = self.notes[-1]
                self.assertEqual("dock_qtaimmm", genre)
                self.assertTrue(code, "la phase %s doit porter un code" % phase)
                self.assertEqual(phase, params["phase"])
                self.assertEqual(2, resume["poses"])
                self.assertEqual(str(self.tmp), dossier)

    def test_le_code_se_relit(self):
        from lilian.repro import code as repro
        self.fen._enregistrer_resultat(self._res(), "dock", str(self.tmp), 1)
        lu = repro.decode(self.notes[-1][4])
        self.assertTrue(lu.get("engine"), "le code doit nommer son moteur : %r" % self.notes[-1][4])

    def test_le_genre_mene_a_la_bonne_fenetre(self):
        """« dock_qtaimmm » commence par « dock » : testé en dernier, il partait au mauvais panneau."""
        src = (RACINE / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.find("def _reopen_result(")
        bloc = src[i:src.find("def _rouvrir_qtaimmm(", i)]
        pos_qtaim = bloc.find('kind == "dock_qtaimmm"')
        pos_prefixe = bloc.find('kind.startswith("dock")')
        self.assertGreater(pos_qtaim, 0)
        self.assertGreater(pos_prefixe, 0)
        self.assertLess(pos_qtaim, pos_prefixe,
                        "le genre exact doit être testé AVANT le préfixe")

    def test_la_galerie_relit_le_dossier(self):
        """Rouvrir, c'est relire les figures sur le disque — sans rien recalculer."""
        from PIL import Image
        # La campagne écrit UN SOUS-DOSSIER PAR POSE : c'est cette disposition qu'on relit.
        for pose in ("ligand_pose01", "ligand_pose02"):
            (self.tmp / pose).mkdir(parents=True, exist_ok=True)
            for nom in ("surface", "contacts"):
                Image.new("RGB", (8, 8), (255, 255, 255)).save(self.tmp / pose / ("%s.png" % nom))
        n = self.fen.gallery.charger_dossier(str(self.tmp))
        self.assertEqual(2, n, "la galerie doit relire les deux poses du dossier")

    def test_un_dossier_disparu_rend_zero_sans_lever(self):
        self.assertEqual(0, self.fen.gallery.charger_dossier(str(self.tmp / "inexistant")))

    def test_l_echec_d_inscription_ne_perd_pas_la_campagne(self):
        """La langue est posée explicitement : ce test affirme un texte, qui est traduit.

        Sans cela il passait seul et tombait au milieu de la suite, selon la langue laissée par le
        test précédent — une panne intermittente, qui masque les vraies.
        """
        from lilian import i18n
        avant = i18n.lang()
        try:
            i18n.set_lang("fr")
            self.fen.on_result = lambda *a: (_ for _ in ()).throw(RuntimeError("projet fermé"))
            self.fen._enregistrer_resultat(self._res(), "dock", str(self.tmp), 1)  # ne doit pas lever
            self.assertIn("non inscrit", self.fen.lbl_state.text())
        finally:
            i18n.set_lang(avant)


# =====================================================================================
#  3. L'analyse de trajectoire, exécutée sur une trajectoire connue
# =====================================================================================
class LAnalyseMesureCeQuElleAnnonce(unittest.TestCase):
    """Vérité connue : le squelette ne fait que se translater, seul le ligand s'éloigne."""

    @classmethod
    def setUpClass(cls):
        cls.esp = charger(["analyse_trajectory"])

    def _analyser(self, dossier, **kw):
        avant = os.getcwd()
        os.chdir(dossier)
        try:
            return self.esp["analyse_trajectory"]("production", None, **kw)
        finally:
            os.chdir(avant)

    def test_une_translation_d_ensemble_donne_un_rmsd_nul(self):
        """Superposer, c'est justement retirer les translations : sinon tout bouge toujours."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 10, decalage_ligand=0.0)
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        self.assertIsNone(out.get("analysis_error"), out.get("analysis_error"))
        self.assertEqual(10, out["frames"])
        self.assertLess(max(out["rmsd_nm"]), 1e-3,
                        "une translation d'ensemble ne doit pas compter comme un mouvement")
        self.assertEqual([1, 2, 3, 4], out["residues"])

    def test_le_ligand_est_mesure_dans_la_poche(self):
        """0,6 nm de déplacement imposé, en dix images : la mesure doit retrouver exactement cela."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 10, decalage_ligand=0.6)
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        serie = out["rmsd_ligand_nm"]
        self.assertEqual(10, len(serie))
        self.assertAlmostEqual(0.0, serie[0], places=5)
        self.assertAlmostEqual(0.6, serie[-1], places=3)
        # strictement croissant : le ligand s'éloigne sans jamais revenir
        self.assertEqual(serie, sorted(serie))

    def test_le_seuil_de_contact_est_celui_qu_on_demande(self):
        """C'est tout l'objet d'une étape d'analyse qu'on puisse la relancer avec un autre seuil."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 10, decalage_ligand=0.6)
        serre = self._analyser(d, contact_nm=0.35, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        large = self._analyser(d, contact_nm=0.80, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        self.assertEqual(0.35, serre["contact_nm"])
        self.assertEqual(0.80, large["contact_nm"])
        self.assertLess(sum(serre["contacts"]), sum(large["contacts"]),
                        "un seuil plus large doit compter plus de contacts")

    def test_le_debut_de_trajectoire_demande_est_ecarte(self):
        """Un RMSD calculé sur une période encore en équilibrage monte pour rien."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 20, decalage_ligand=0.4, dt_ps=10.0)   # 10 ps entre images
        # Le pas RÉEL est donné par l'appelant : un DCD relu rend souvent 1 ps par image, quelle que
        # soit la simulation, et le nombre d'images à écarter serait alors faux.
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.05, view_frames=100,
                             dt_ps=10.0)
        self.assertEqual(5, out.get("skipped_frames"), "0,05 ns à 10 ps par image = 5 images")
        self.assertEqual(15, out["frames"])

    def test_un_dcd_sans_axe_du_temps_ne_fausse_plus_le_calcul(self):
        """Le défaut : mdtraj relit 1 ps par image, donc « écarter 0,5 ns » n'écartait rien."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 20, dt_ps=10.0)
        sans = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.05, view_frames=100)
        avec = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.05, view_frames=100,
                              dt_ps=10.0)
        self.assertEqual(1.0, sans.get("skip_dt_ps"),
                         "le fichier relu annonce 1 ps par image : c'est le piège")
        self.assertEqual(10.0, avec.get("skip_dt_ps"))
        self.assertEqual(5, avec.get("skipped_frames"))

    def test_un_ecart_plus_long_que_la_trajectoire_est_dit(self):
        """Ne rien écarter est acceptable ; le laisser croire ne l'est pas."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 6, dt_ps=10.0)
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=5.0, view_frames=100,
                             dt_ps=10.0)
        self.assertNotIn("skipped_frames", out)
        self.assertIn("skip_warning", out)
        self.assertIn("rien n'a été écarté", out["skip_warning"])

    def test_sans_ligand_l_analyse_reste_utile(self):
        """Une dynamique de protéine seule doit donner RMSD, RMSF et rayon de giration."""
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 8, avec_ligand=False)
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        self.assertIsNone(out.get("analysis_error"), out.get("analysis_error"))
        self.assertEqual(8, out["frames"])
        self.assertEqual(4, len(out["rmsf_nm"]))
        self.assertEqual(8, len(out["rg_nm"]))
        self.assertNotIn("rmsd_ligand_nm", out)

    def test_le_pas_est_calcule_depuis_les_reglages(self):
        """2 fs d'intégration et une image toutes les 500 étapes font 1 ps entre images."""
        esp = charger(["pas_entre_images"])
        esp["S"] = {"timestep_fs": 2.0, "report_interval": 500}
        self.assertAlmostEqual(1.0, esp["pas_entre_images"](), places=9)
        esp["S"] = {"timestep_fs": 4.0, "report_interval": 2500}
        self.assertAlmostEqual(10.0, esp["pas_entre_images"](), places=9)
        esp["S"] = {}
        self.assertEqual(0.0, esp["pas_entre_images"](), "sans réglages, on ne devine pas")

    def test_tous_les_appels_du_moteur_transmettent_le_pas(self):
        """Le défaut vivait dans les APPELS, pas dans la fonction : les deux doivent être tenus.

        Un appel qui oublie `dt_ps` retombe sur l'axe du temps du fichier, c'est-à-dire sur 1 ps par
        image — et « écarter les premières nanosecondes » redevient silencieusement sans effet.
        """
        from aide_md import source_embarquee
        src = source_embarquee()
        # IL N'Y A PLUS QU'UN SEUL POINT DE PASSAGE, et c'est une garantie plus forte que de
        # compter les appels : un appel ajouté demain ne peut plus oublier le pas, puisqu'il n'a
        # qu'un endroit où passer. On vérifie donc qu'il n'existe qu'un appel direct, qu'il
        # transmet le pas, et que les autres endroits appellent bien `analyser`.
        appels = src.count("analyse_trajectory(") - 1          # moins la définition
        self.assertEqual(appels, 1, "l'analyse doit avoir UN seul point de passage, pas %d" % appels)
        d = src.index("def analyser(tag, topology):")
        passage = src[d:src.index("\ndef ", d + 1)]
        # Le pas ne vient plus des réglages mais de la trajectoire : les réglages pouvaient
        # annoncer 1 ps quand les rapporteurs en avaient écrit 10, et l'axe affichait alors le
        # dixième de la durée. On exige ici que `dt_ps` soit transmis ; que la valeur transmise
        # soit bien celle mesurée est vérifié sur le comportement dans
        # test_lot75.AxeDuTemps.test_analyser_emploie_le_pas_mesure_et_non_celui_des_reglages.
        self.assertIn("dt_ps=", passage)
        self.assertIn("pas_mesure(", passage)
        for cle in ("skip_ns", "contact_nm", "hbond_occ"):
            self.assertIn(cle, passage, "le point de passage doit transmettre %s" % cle)
        self.assertGreaterEqual(src.count("analyser(") - 1, 2,
                                "les étapes doivent passer par le point unique")

    def test_une_trajectoire_absente_est_dite_et_non_tue(self):
        d = pathlib.Path(tempfile.mkdtemp())
        out = self._analyser(d, contact_nm=0.5, hbond_occ=0.1, skip_ns=0.0, view_frames=100)
        self.assertIn("analysis_error", out)


# =====================================================================================
#  4. MM-GBSA : l'arithmétique exacte, et les refus clairs
# =====================================================================================
class MmgbsaCompteJuste(unittest.TestCase):
    """La moyenne, la dispersion et les conversions, sur des nombres connus.

    Un facteur 4,184 à l'envers ou un écart-type non corrigé ne se verrait sur aucune trajectoire,
    et fausserait pourtant tous les classements de ligands.
    """

    @classmethod
    def setUpClass(cls):
        # `resume_mmgbsa` appelle désormais `_entropie_interaction` : les deux voyagent ensemble.
        cls.esp = charger(["_entropie_interaction", "resume_mmgbsa"])

    def test_la_difference_et_sa_dispersion(self):
        import numpy as np
        cplx = np.array([-100.0, -110.0, -90.0, -104.0])
        prot = np.array([-60.0, -62.0, -58.0, -60.0])
        lig = np.array([-20.0, -20.0, -20.0, -20.0])
        m = self.esp["resume_mmgbsa"](cplx, prot, lig)
        d = cplx - prot - lig                      # [-20, -28, -12, -24]
        self.assertEqual(4, m["frames"])
        self.assertAlmostEqual(float(d.mean()), m["dG_kj"], places=9)
        self.assertAlmostEqual(-21.0, m["dG_kj"], places=9)
        self.assertAlmostEqual(float(d.std(ddof=1)), m["dG_sd"], places=9,
                               msg="l'écart-type doit être corrigé (ddof=1)")

    def test_la_conversion_en_kcal(self):
        import numpy as np
        m = self.esp["resume_mmgbsa"](np.array([-41.84, -41.84]), np.array([0.0, 0.0]),
                                      np.array([0.0, 0.0]))
        self.assertAlmostEqual(-41.84, m["dG_kj"], places=9)
        self.assertAlmostEqual(-10.0, m["dG_kcal"], places=9, msg="1 kcal = 4,184 kJ")

    def test_l_erreur_type_est_celle_de_la_moyenne(self):
        import numpy as np
        cplx = np.array([-100.0, -110.0, -90.0, -104.0, -96.0])
        prot = np.zeros(5)
        lig = np.zeros(5)
        m = self.esp["resume_mmgbsa"](cplx, prot, lig)
        attendu = m["dG_sd"] / math.sqrt(m["frames"])
        self.assertAlmostEqual(attendu, m["sem_kj"], places=9)
        self.assertLess(m["sem_kj"], m["dG_sd"], "l'erreur-type est plus petite que la dispersion")

    def test_une_seule_image_ne_pretend_a_aucune_dispersion(self):
        import numpy as np
        m = self.esp["resume_mmgbsa"](np.array([-50.0]), np.array([-20.0]), np.array([-10.0]))
        self.assertAlmostEqual(-20.0, m["dG_kj"], places=9)
        self.assertEqual(0.0, m["dG_sd"])
        self.assertEqual(0.0, m["sem_kj"])

    def test_les_trois_moyennes_sont_rapportees(self):
        """Pour qu'on puisse refaire la soustraction soi-même : c'est ce qui rend le chiffre lisible."""
        import numpy as np
        cplx, prot, lig = np.array([-100.0, -102.0]), np.array([-60.0, -61.0]), np.array([-20.0, -21.0])
        m = self.esp["resume_mmgbsa"](cplx, prot, lig)
        self.assertAlmostEqual(m["dG_kj"], m["e_complex"] - m["e_receptor"] - m["e_ligand"],
                               places=9)

    def test_la_note_dit_ce_que_le_chiffre_n_est_pas(self):
        """Sans terme d'entropie : donner le nombre sans le dire serait trompeur."""
        import numpy as np
        m = self.esp["resume_mmgbsa"](np.array([-1.0]), np.array([0.0]), np.array([0.0]))
        self.assertIn("entropie", m["note"])
        self.assertIn("CLASSER", m["note"])


class MmgbsaRefuseClairementCeQuIlNePeutPasFaire(unittest.TestCase):
    """Les deux refus qu'un utilisateur rencontrera pour de bon, éprouvés avec OpenMM."""

    @classmethod
    def setUpClass(cls):
        cls.journal = []
        cls.esp = charger(["mmgbsa", "resume_mmgbsa"], journal=cls.journal)

    def _lancer(self, dossier, S, max_frames=50):
        avant = os.getcwd()
        os.chdir(dossier)
        try:
            return self.esp["mmgbsa"](None, S, max_frames=max_frames)
        finally:
            os.chdir(avant)

    def test_sans_ligand_il_le_dit_et_nomme_ce_qu_il_cherchait(self):
        d = pathlib.Path(tempfile.mkdtemp())
        trajectoire_connue(d, 4, avec_ligand=False)
        out = self._lancer(d, {"ligand_resnames": ["LIG", "UNL"], "protein_ff": "amber14-all.xml"})
        self.assertIn("mmgbsa_error", out)
        self.assertIn("LIG", out["mmgbsa_error"], "le message doit nommer les résidus cherchés")

    def test_un_ligand_sans_parametres_donne_un_message_utile(self):
        """Le cas le plus fréquent en vrai : un ligand que le champ de forces ne connaît pas."""
        import mdtraj as md
        import numpy as np
        d = pathlib.Path(tempfile.mkdtemp())
        chemin, _e = tripeptide(d)
        pep = md.load(str(chemin))
        top = pep.topology.copy()
        ch = top.add_chain()
        r = top.add_residue("CL", ch, resSeq=500)
        top.add_atom("CL", md.element.chlorine, r)
        centre = pep.xyz[0].mean(axis=0)
        xyz = np.zeros((4, pep.n_atoms + 1, 3), dtype=np.float32)
        for k in range(4):
            xyz[k, :pep.n_atoms] = pep.xyz[0]
            xyz[k, pep.n_atoms] = centre + np.array([0.5 + 0.05 * k, 0.0, 0.0])
        t = md.Trajectory(xyz, top)
        t.time = np.arange(4, dtype=np.float64) * 10.0
        t[0].save_pdb(str(d / "system.pdb"))
        t.save_dcd(str(d / "production.dcd"))
        with self.assertRaises(RuntimeError) as e:
            self._lancer(d, {"ligand_resnames": ["CL"], "protein_ff": "amber14-all.xml"})
        msg = str(e.exception)
        # Le message est en anglais depuis le lot 69 : le texte d'une exception traverse le journal
        # tel quel, sans passer par l'entonnoir de traduction, et il restait français au milieu
        # d'une interface anglaise. Il dit toujours QUOI FAIRE, et le dit maintenant plus
        # précisément : quel fichier fournir, et où.
        self.assertIn("the force field cannot build this subsystem", msg, msg[:140])
        self.assertIn("provide the ligand as an SDF file", msg,
                      "le message doit dire QUOI FAIRE, pas seulement que ça ne va pas")

    def test_les_images_sont_sous_echantillonnees(self):
        """Cent images coûteraient cent fois trois calculs d'énergie : on en retient au plus N."""
        import mdtraj as md
        import numpy as np
        d = pathlib.Path(tempfile.mkdtemp())
        chemin, _e = tripeptide(d)
        pep = md.load(str(chemin))
        top = pep.topology.copy()
        ch = top.add_chain()
        r = top.add_residue("CL", ch, resSeq=500)
        top.add_atom("CL", md.element.chlorine, r)
        n = 120
        xyz = np.zeros((n, pep.n_atoms + 1, 3), dtype=np.float32)
        for k in range(n):
            xyz[k, :pep.n_atoms] = pep.xyz[0]
            xyz[k, pep.n_atoms] = pep.xyz[0].mean(axis=0) + np.array([0.6, 0.0, 0.0])
        t = md.Trajectory(xyz, top)
        t.time = np.arange(n, dtype=np.float64)
        t[0].save_pdb(str(d / "system.pdb"))
        t.save_dcd(str(d / "production.dcd"))
        self.journal.clear()
        try:
            self._lancer(d, {"ligand_resnames": ["CL"], "protein_ff": "amber14-all.xml"},
                         max_frames=50)
        except RuntimeError:
            pass                      # le refus vient APRÈS le sous-échantillonnage, qu'on mesure ici
        dits = [l for l in self.journal if "images retenues" in l]
        self.assertTrue(dits, "le nombre d'images retenues doit être dit : %s" % self.journal)
        self.assertIn("60", dits[0], "120 images, 1 sur 2 : %s" % dits[0])


# =====================================================================================
#  5. Le peptide tourne vraiment : OpenMM est éprouvé, pas supposé
# =====================================================================================
class OpenmmTourneVraiment(unittest.TestCase):
    """Sans cela, les classes précédentes ne diraient rien de l'état réel du moteur."""

    def test_un_peptide_se_minimise(self):
        d = pathlib.Path(tempfile.mkdtemp())
        chemin, energie = tripeptide(d)
        self.assertTrue(chemin.exists())
        self.assertLess(energie, 0.0, "un peptide minimisé doit avoir une énergie négative")
        self.assertGreater(energie, -5000.0, "énergie invraisemblable : %s" % energie)

    def test_la_plateforme_cpu_existe(self):
        import openmm as mm
        noms = [mm.Platform.getPlatform(i).getName() for i in range(mm.Platform.getNumPlatforms())]
        self.assertIn("CPU", noms, "plateformes disponibles : %s" % noms)


if __name__ == "__main__":
    unittest.main()
