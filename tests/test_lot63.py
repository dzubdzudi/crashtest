# -*- coding: utf-8 -*-
"""Lot 63 — reproductibilité, session rouverte, et conduite pas à pas de SMD / US / PMF.

La priorité était la reproductibilité : un code qui ne rejoue pas exactement ce qu'il annonce ne
sert à rien, et c'est précisément ce qui arrivait — soit par une erreur franche, soit, pire, en
silence.
"""
import os
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from lilian.repro import code as repro  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"
ELS = ["C", "H", "H", "H", "O", "H"]
XYZ = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1.4, 1.4, 0], [2, 2, 0]]


def _app():
    return QApplication.instance() or QApplication([])


class UnCodeXtbSApplique(unittest.TestCase):
    """« reproductibility marche pas "not enough value to unpack, expected 6 got 5" ».

    `apply_code` dépaquetait six noms depuis « ("xtb",) + LEVELS[idx][1:] ». Une entrée de LEVELS
    compte cinq champs : appliquer un code xtb levait donc une erreur, c'est-à-dire que l'onglet ne
    fonctionnait pour AUCUN code xtb — le moteur le plus utilisé. Aucune des six variables n'était
    lue ensuite : la ligne ne calculait rien et ne faisait que planter.
    """

    def setUp(self):
        _app()
        from lilian.ui.calc_panel import CalcPanel
        self.p = CalcPanel(lambda: None, lambda: None, lambda *a: None)

    def test_le_code_signale_s_applique(self):
        self.p.apply_code("LIL1,XTB,GFN2,OPTFREQ,CHG:0,MULT:1,TIGHT:0,MAXITER:500,PREOPT:1,"
                          "XYZ:fda33be8")
        self.assertEqual(0, self.p.extra["charge"])
        self.assertEqual(500, self.p.extra["maxiter"])

    def test_plus_de_depaquetage_a_six_noms(self):
        src = (RACINE / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        self.assertNotIn('("xtb",) + tuple(LEVELS[idx][1:])', src)

    def test_les_entrees_de_niveaux_ont_bien_cinq_champs(self):
        """La cause : deux lectures de LEVELS qui ne s'accordaient pas sur sa forme."""
        from lilian.ui.calc_panel import LEVELS
        self.assertTrue(LEVELS)
        for e in LEVELS:
            self.assertEqual(5, len(e), "entrée de LEVELS à %d champs : %r" % (len(e), e))


class LeCodeRejoueExactementSaTache(unittest.TestCase):
    """Le défaut silencieux : « OPTFREQ » repartait en simple « opt ».

    `self.task` est dérivé des mots-clés cochés ; l'affecter ne tenait pas, puisque la première
    resynchronisation le recalculait. Aucune erreur n'était affichée — on relançait simplement autre
    chose que ce que le code annonçait, ce qui est bien pire qu'un refus de partir.
    """

    def setUp(self):
        _app()
        from lilian.ui.calc_panel import CalcPanel
        self.p = CalcPanel(lambda: None, lambda: None, lambda *a: None)

    def test_chaque_tache_est_rejouee_telle_quelle(self):
        for tache in ("SP", "OPT", "FREQ", "OPTFREQ", "ESP", "ESP_OPT", "FUKUI", "FUKUI_OPT",
                      "OPTTS", "OPTTS_FREQ"):
            with self.subTest(tache=tache):
                self.p.apply_code("LIL1,XTB,GFN2,%s,CHG:0,MULT:1,TIGHT:0,MAXITER:500,PREOPT:0,"
                                  "XYZ:fda33be8" % tache)
                self.assertEqual(tache.lower(), self.p.task)

    def test_l_aller_retour_rend_le_code_identique(self):
        """Le seul critère qui vaille : appliquer un code puis le réémettre doit donner le même."""
        h = repro.xyz_hash(ELS, XYZ)
        for code in (
            "LIL1,XTB,GFN2,OPTFREQ,ALPB:water,CHG:0,MULT:1,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:%s" % h,
            "LIL1,XTB,GFN1,OPT,CHG:-1,MULT:2,TIGHT:0,MAXITER:250,PREOPT:0,XYZ:%s" % h,
            "LIL1,XTB,GFNFF,SP,CHG:0,MULT:1,TIGHT:0,MAXITER:500,PREOPT:0,XYZ:%s" % h,
            "LIL1,XTB,GFN2,ESP_OPT,CHG:0,MULT:1,TIGHT:0,MAXITER:500,PREOPT:1,XYZ:%s" % h,
            "LIL1,XTB,GFN2,OPTTS_FREQ,CHG:0,MULT:1,TIGHT:0,MAXITER:500,PREOPT:0,XYZ:%s" % h,
        ):
            with self.subTest(code=code.split(",")[3]):
                self.p.apply_code(code)
                self.assertEqual(code, self.p.build_code(ELS, XYZ, self.p.extra["charge"]))

    def test_l_inverse_des_mots_cles_est_exact(self):
        """Chaque entrée doit redonner sa tâche : c'est ce qui garantit l'aller-retour."""
        from lilian.qm.catalog import MOTS_CLES_PAR_TACHE, resolve_task
        for tache, mots in MOTS_CLES_PAR_TACHE.items():
            with self.subTest(tache=tache):
                self.assertEqual(tache, resolve_task(mots))

    def test_une_tache_inconnue_est_refusee_clairement(self):
        from lilian.qm.catalog import keywords_for_task
        self.assertIsNone(keywords_for_task("chose_inexistante"))


class UnCodeCollePeutPorterSaPonctuation(unittest.TestCase):
    """Un code se recopie depuis une phrase, et ramène le point ou la parenthèse qui la fermait."""

    def test_la_ponctuation_finale_est_otee(self):
        self.assertEqual("fda33be8", repro.decode(
            "LIL1,XTB,GFN2,OPTFREQ,CHG:0,MULT:1,XYZ:fda33be8.)")["xyz"])

    def test_les_guillemets_aussi(self):
        for c in ("«LIL1,XTB,GFN2,OPT,CHG:0,MULT:1,XYZ:3fa9c1d0»",
                  '"LIL1,XTB,GFN2,OPT,CHG:0,MULT:1,XYZ:3fa9c1d0"',
                  "(LIL1,XTB,GFN2,OPT,CHG:0,MULT:1,XYZ:3fa9c1d0)"):
            with self.subTest(c=c[:3]):
                self.assertEqual("3fa9c1d0", repro.decode(c)["xyz"])

    def test_un_code_reellement_abime_est_toujours_refuse(self):
        """Tolérer la ponctuation ne doit pas revenir à tout accepter."""
        for mauvais in ("LIL1,XTB,GFN2", "bonjour", "", "LIL2,XTB,GFN2,OPT"):
            with self.subTest(code=mauvais):
                with self.assertRaises(ValueError):
                    repro.decode(mauvais)


class LesCoordonneesSeulesSuffisent(unittest.TestCase):
    """« zone xyz pourquoi ne pas juste demander le xyz seul ? on peut les deviner »."""

    def setUp(self):
        _app()
        from lilian.ui.repro_dialog import ReproDialog
        self.d = ReproDialog(QWidget())

    def test_sans_en_tete(self):
        self.d.xyz.setPlainText("C 3.70 -4.34 0.0\nO 4.52 -5.31 -0.82\nH 5.15 -4.76 -1.32")
        self.assertEqual(3, len(self.d._molecules()[0].atoms))

    def test_avec_en_tete_toujours_accepte(self):
        self.d.xyz.setPlainText("3\nLilian\nC 0 0 0\nO 1.4 0 0\nH 2 0 0")
        self.assertEqual(3, len(self.d._molecules()[0].atoms))

    def test_plusieurs_blocs(self):
        self.d.xyz.setPlainText("C 0 0 0\nO 1.4 0 0\n\nC 0 0 0\nH 1 0 0\nH 0 1 0")
        self.assertEqual([2, 3], [len(m.atoms) for m in self.d._molecules()])

    def test_un_compte_annonce_faux_est_signale_pour_ce_qu_il_est(self):
        from lilian.chem.xyzio import parse_xyz
        with self.assertRaises(ValueError) as e:
            parse_xyz("5\nLilian\nC 0 0 0\nO 1.4 0 0\nH 2 0 0\n")
        self.assertIn("ombre d'atomes", str(e.exception))


class LeProjetRouvreSurLaSessionDeTravail(unittest.TestCase):
    """« quand je sauvegarde, quitte et réouvre ça n'arrive pas à réouvrir calcul ».

    C'était toujours la PREMIÈRE session qui était sélectionnée. La liste des résultats étant propre
    à une session, un projet où l'on avait travaillé ailleurs rouvrait sur une liste vide : les
    calculs étaient dans le fichier, mais rien ne les montrait.
    """

    def setUp(self):
        _app()
        from lilian.project2 import LilianProject
        self.P = LilianProject
        self.dir = pathlib.Path(tempfile.mkdtemp())
        self.chemin = self.dir / "P.lilian"

    def _projet_avec_resultat(self):
        from lilian.ui.project_panel import ProjectPanel
        p = self.P.create(self.chemin, "essai")
        sid = p.add_session("travail")
        run = p.new_run_dir("xtb")
        (run / "result.json").write_text("{}", encoding="utf-8")
        p.add_result(sid, "qm", "xtb optfreq", {}, {},
                     "LIL1,XTB,GFN2,OPTFREQ,CHG:0,MULT:1", str(run))
        pan = ProjectPanel()
        pan.set_project(p)
        pan.session_id = sid
        p.enregistrer()
        p.close()
        return sid

    def test_la_session_active_est_reprise(self):
        from lilian.ui.project_panel import ProjectPanel
        sid = self._projet_avec_resultat()
        q = self.P.open(self.chemin)
        pan = ProjectPanel()
        pan.set_project(q)
        self.assertEqual(sid, pan.session_id)

    def test_les_resultats_sont_la_et_leur_dossier_existe(self):
        from lilian.ui.project_panel import ProjectPanel
        self._projet_avec_resultat()
        q = self.P.open(self.chemin)
        pan = ProjectPanel()
        pan.set_project(q)
        self.assertEqual(1, pan.results.count())
        r = pan.results.item(0).data(Qt.UserRole)
        self.assertTrue(r["folder"], "sans dossier, l'interface annonce « rien à rouvrir »")
        f = q.result_folder(r)
        self.assertTrue(f and f.exists(), "dossier introuvable : %s" % f)

    def test_choisir_une_session_ne_marque_pas_le_projet_modifie(self):
        """Naviguer n'est pas travailler : sinon on se fait demander d'enregistrer pour un clic."""
        from lilian.ui.project_panel import ProjectPanel
        p = self.P.create(self.chemin, "essai")
        sid = p.add_session("deux")
        p.enregistrer()
        pan = ProjectPanel()
        pan.set_project(p)
        self.assertFalse(p.modifie)
        pan.session_id = sid
        self.assertFalse(p.modifie, "changer de session ne doit pas réclamer une sauvegarde")

    def test_une_session_disparue_retombe_sur_la_premiere(self):
        from lilian.ui.project_panel import ProjectPanel
        p = self.P.create(self.chemin, "essai")
        p.noter_reperes("session_active", "4242")        # session qui n'existe pas
        p.enregistrer()
        p.close()
        q = self.P.open(self.chemin)
        pan = ProjectPanel()
        pan.set_project(q)
        self.assertEqual(q.sessions()[0]["id"], pan.session_id)


class ChaqueTacheADesEtapesQuiLuiSontPropres(unittest.TestCase):
    """« SMD il faut mouvement donc c'est où ? j'ai l'impression c'est juste un copié collé ».

    La fenêtre pas à pas montrait les étapes de la dynamique classique quelle que soit la tâche, et
    `collect` imposait « task = md » en dur : le tirage n'était pas caché quelque part, il n'existait
    pas sur ce chemin.
    """

    def setUp(self):
        _app()
        from lilian.ui.md_panel import MdPanel
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.pan = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp, lambda *a: None)

    def _fenetre(self, task):
        for i in range(self.pan.task.count()):
            if self.pan.task.itemData(i) == task:
                self.pan.task.setCurrentIndex(i)
                break
        else:
            self.fail("tâche %s absente du choix" % task)
        self.pan.open_staged()
        return self.pan._staged

    def test_le_smd_a_une_etape_de_tirage(self):
        w = self._fenetre("smd")
        # LA FRISE PORTE LES QUATRE SUITES ; c'est la VISIBILITÉ qui dit laquelle on suit. Les
        # quatre tâches partagent leurs quatre premières étapes, et les garder dans une seule
        # frise permet de passer du tirage aux fenêtres sans refaire l'équilibrage.
        visibles = [k for k, _l, _d in w.stages if w.bar.circles[k].isVisible()]
        self.assertIn("smd", visibles)
        self.assertNotIn("production", visibles,
                         "un SMD ne fait pas de production ordinaire")

    def test_les_reglages_du_tirage_sont_la_et_partent_au_moteur(self):
        w = self._fenetre("smd")
        w.smd_g1.setText("ligand")
        w.smd_vel.setValue(0.02)
        w.smd_dist.setValue(4.5)
        w.smd_rep.setValue(3)
        s = w.collect("smd")
        self.assertEqual("smd", s.task)
        self.assertEqual("smd", s.stage)
        self.assertAlmostEqual(0.02, s.smd_velocity)
        self.assertAlmostEqual(4.5, s.smd_distance)
        self.assertEqual(3, s.smd_repeats)

    def test_umbrella_et_pmf(self):
        w = self._fenetre("us")
        self.assertIn("us", [k for k, _l, _d in w.stages])
        w.us_n.setValue(12)
        s = w.collect("us")
        self.assertEqual(12, s.us_windows)
        w2 = self._fenetre("pmf")
        cles = [k for k, _l, _d in w2.stages]
        self.assertIn("us", cles)
        self.assertIn("wham", cles)
        self.assertLess(cles.index("us"), cles.index("wham"),
                        "on ne reconstruit pas un PMF avant d'avoir les fenêtres")

    def test_la_tache_choisie_est_bien_transmise(self):
        for task in ("md", "smd", "us", "pmf", "minimize"):
            with self.subTest(task=task):
                w = self._fenetre(task)
                self.assertEqual(task, w.collect(w.stages[-1][0]).task)

    def test_toutes_les_etapes_de_toutes_les_taches_se_collectent(self):
        """Une page absente ne doit pas lever une erreur au clic sur Lancer."""
        for task in ("md", "smd", "us", "pmf", "minimize"):
            w = self._fenetre(task)
            for etape, _l, _d in w.stages:
                with self.subTest(task=task, etape=etape):
                    self.assertEqual(etape, w.collect(etape).stage)

    def test_changer_de_tache_refait_la_fenetre(self):
        w1 = self._fenetre("md")
        w2 = self._fenetre("smd")
        self.assertIsNot(w1, w2, "la fenêtre gardée telle quelle montrerait l'autre tâche")
        self.assertEqual("smd", w2.task)


class LeMoteurSaitExecuterCesEtapes(unittest.TestCase):
    """Les étapes offertes doivent exister dans le moteur, sinon elles filent vers la production."""

    @staticmethod
    def _source():
        src = (RACINE / "md" / "worker_src.py").read_text(encoding="utf-8")
        m = re.search(r"WORKER = PREAMBLE \+ r'''(.*)'''", src, re.S)
        assert m
        return m.group(1)

    def test_chaque_etape_offerte_est_traitee(self):
        from lilian.md.run import ETAPES_PAR_TACHE
        src = self._source()
        m = re.search(r"if st in \(([^)]*)\):", src)
        aiguillage = set(re.findall(r'"([a-z]+)"', m.group(1))) | {"prep", "minimize"}
        for task, etapes in ETAPES_PAR_TACHE.items():
            for k in etapes:
                with self.subTest(task=task, etape=k):
                    self.assertIn(k, aiguillage,
                                  "l'étape « %s » tomberait dans la production par défaut" % k)

    def test_le_wham_ne_relance_aucune_dynamique(self):
        src = self._source()
        i = src.find('if st == "wham":')
        self.assertGreater(i, 0)
        bloc = src[i:src.find("else:", i)]
        for interdit in ("run_steps(", "run_umbrella(", "run_smd("):
            self.assertNotIn(interdit, bloc, "le PMF doit se reconstruire sans recalculer")

    def test_les_fenetres_sont_conservees_pour_rejouer_le_pmf(self):
        """Et l'étape des fenêtres doit VRAIMENT les écrire, pas seulement pouvoir le faire.

        Vérifier que la fonction existe ne dit rien : c'est l'appel qui compte. Sans écriture, le
        PMF refuserait de partir après des heures de fenêtres parfaitement calculées — ou, pire,
        obligerait à les refaire pour changer un nombre de classes.
        """
        src = self._source()
        self.assertIn("def ecrire_fenetres(", src)
        self.assertIn("def lire_fenetres(", src)
        self.assertIn("fenetres.json", src)
        i = src.find('                    run_umbrella(sim, system, g1, g2, report)')
        self.assertGreater(i, 0, "la branche des fenêtres a disparu")
        self.assertIn("ecrire_fenetres(", src[i:i + 320],
                      "l'étape des fenêtres doit les écrire juste après les avoir calculées")
        j = src.find('if st == "wham":')
        self.assertIn("lire_fenetres()", src[j:j + 400],
                      "le PMF doit relire les fenêtres du dossier de travail")

    def test_le_pmf_refuse_clairement_sans_fenetres(self):
        """Le message doit dire quoi faire, pas seulement que ça ne va pas."""
        src = self._source()
        j = src.find('if st == "wham":')
        bloc = src[j:j + 700]
        self.assertIn("aucune fenêtre d'umbrella", bloc)
        self.assertIn("Fenêtres d'umbrella", bloc, "le message doit nommer l'étape à lancer")

    def test_l_ordre_depend_de_la_tache(self):
        src = self._source()
        self.assertIn("ORDRES = {", src)
        self.assertIn('ordre = ORDRES.get(S.get("task", "md"), ORDRE)', src)

    def test_les_reglages_du_tirage_perimeent_l_etape(self):
        """Changer la vitesse doit faire repasser l'étape en « à refaire »."""
        from lilian.md.run import DEPEND
        for k in ("smd", "us", "wham"):
            self.assertIn(k, DEPEND, "sans dépendances, %s ne périme jamais" % k)
        self.assertIn("smd_velocity", DEPEND["smd"])
        self.assertIn("us_windows", DEPEND["us"])
        self.assertIn("wham_bins", DEPEND["wham"])


if __name__ == "__main__":
    unittest.main()
