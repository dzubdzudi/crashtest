# -*- coding: utf-8 -*-
"""Lot 62 — le dossier de résultats, l'étape d'analyse, les points de reprise et le débit.

Trois pannes signalées ensemble, dont une qui jetait des heures de calcul. Les contrôles portent sur
le comportement observable : quel dossier reçoit réellement le travail, quelle étape le moteur
exécute réellement, et ce qui se trouve réellement sur le disque.
"""
import ast
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"


def _app():
    return QApplication.instance() or QApplication([])


def _source_embarquee() -> str:
    """Le programme du sous-processus, extrait de son littéral."""
    src = (RACINE / "md" / "worker_src.py").read_text(encoding="utf-8")
    m = re.search(r"WORKER = PREAMBLE \+ r'''(.*)'''", src, re.S)
    assert m, "le programme embarqué est introuvable"
    return m.group(1)


class LeDossierChoisiEstCeluiQuiTravaille(unittest.TestCase):
    """« ça demande un dossier pour les résultat mais ya rien ».

    Le dossier n'était résolu qu'à l'ouverture de la fenêtre, puis sur « editingFinished ». Or
    `setText()` — ce que fait le bouton « Parcourir… » — n'émet pas ce signal : le travail partait
    dans le dossier temporaire calculé à l'ouverture, et le dossier désigné restait vide.
    """

    def setUp(self):
        _app()
        from lilian.ui.md_panel import MdPanel
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.choisi = pathlib.Path(tempfile.mkdtemp())
        self.panel = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp, lambda *a: None)
        self.panel.open_staged()
        self.lances = []
        # On n'exécute aucune dynamique : on retient le dossier passé au fil d'exécution.
        import lilian.ui.md_panel as MP
        self._vrai_thread = MP.MdThread
        essais = self.lances
        class FauxThread:
            def __init__(self, workdir, job):
                essais.append((str(workdir), job))
                self.log = self.progress = self.done = _Signal()
            def isRunning(self):
                return False
            def start(self):
                pass
        MP.MdThread = FauxThread
        self._MP = MP

    def tearDown(self):
        self._MP.MdThread = self._vrai_thread

    def _lancer(self, stage="prep"):
        from lilian.md.run import MdSettings
        s = MdSettings()
        s.pdb = str(self.choisi / "x.pdb")
        s.task, s.stage = "md", stage
        # Le ligand ne joue aucun rôle dans le choix du dossier : on l'écarte pour que le test ne
        # porte que sur ce qu'il mesure.
        s.ligand_from_editor, s.ligand_sdf = False, ""
        self.panel._run_stage(s, stage, lambda *_a: None, lambda *_a: None, lambda *_a: None)

    def test_le_dossier_pris_au_bouton_recoit_le_travail(self):
        """Le geste exact du bouton « Parcourir… » : un setText, sans editingFinished.

        On coupe d'abord TOUT signal du champ. C'est l'état d'origine : seul `editingFinished` était
        branché, et `setText()` ne l'émet pas. Si le dossier n'est pas relu au lancement, le travail
        part ailleurs — et ce test doit alors tomber, sans quoi il ne prouve rien.
        """
        champ = self.panel._staged.out
        champ.editingFinished.disconnect()
        champ.textChanged.disconnect()
        champ.setText(str(self.choisi))
        self._lancer()
        self.assertTrue(self.lances, "aucune étape lancée")
        workdir = pathlib.Path(self.lances[-1][0])
        self.assertTrue(str(workdir).startswith(str(self.choisi)),
                        "le travail est parti dans %s au lieu du dossier choisi %s"
                        % (workdir, self.choisi))

    def test_le_champ_previent_meme_sans_frappe(self):
        """L'autre moitié : désigner un dossier au bouton doit annoncer les étapes qui s'y trouvent.

        Ce contrôle ne passe PAS par le lancement, pour qu'il ne soit pas couvert par la relecture
        du dossier au lancement : les deux correctifs répondent à deux gestes différents.
        """
        import json as _json
        etapes = self.choisi / "etapes"
        etapes.mkdir(parents=True, exist_ok=True)
        (etapes / "etapes_faites.json").write_text(_json.dumps(["prep", "minimize"]),
                                                   encoding="utf-8")
        self.panel._staged.console.clear()
        self.panel._staged.out.setText(str(self.choisi))      # exactement ce que fait « Parcourir… »
        journal = self.panel._staged.console.toPlainText()
        self.assertIn("prep", journal,
                      "les étapes déjà franchies dans le dossier choisi doivent être annoncées")

    def test_changer_de_dossier_entre_deux_etapes_est_suivi(self):
        self.panel._staged.out.setText(str(self.choisi))
        self._lancer()
        second = pathlib.Path(tempfile.mkdtemp())
        self.panel._staged.out.setText(str(second))
        self._lancer()
        self.assertTrue(str(pathlib.Path(self.lances[-1][0])).startswith(str(second)),
                        "le second dossier n'a pas été pris en compte")

    def test_sans_dossier_choisi_le_travail_reste_quelque_part(self):
        """Champ vide : on retombe sur le dossier du projet, jamais sur rien."""
        self.panel._staged.out.setText("")
        self._lancer()
        workdir = pathlib.Path(self.lances[-1][0])
        self.assertTrue(workdir.exists(), "le dossier de repli doit exister")


class _Signal:
    def __init__(self):
        self._abonnes = []

    def connect(self, f, *a, **k):
        self._abonnes.append(f)

    def emit(self, *a, **k):
        for f in list(self._abonnes):
            f(*a, **k)


class UneEtapeTermineeDevientUnResultat(unittest.TestCase):
    """« normal qu'en ouvrant après rien n'apparaisse ».

    Seul le mode « d'un coup » appelait `on_result`. Conduire la dynamique par étapes — la seule
    façon raisonnable de mener une production de plusieurs heures — ne laissait donc AUCUNE entrée
    dans la liste des résultats : les fichiers étaient là, mais plus rien dans Lilian ne s'y
    rapportait.
    """

    def setUp(self):
        _app()
        from lilian.ui.md_panel import MdPanel
        import lilian.ui.md_panel as MP
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.choisi = pathlib.Path(tempfile.mkdtemp())
        self.notes = []
        self.panel = MdPanel(lambda: None, lambda: None, lambda *a: self.tmp,
                             lambda *a: self.notes.append(a))
        self.panel.open_staged()
        self.panel._staged.out.setText(str(self.choisi))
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

    def _lancer_puis_finir(self, stage, res):
        from lilian.md.run import MdSettings
        s = MdSettings()
        s.pdb = str(self.choisi / "x.pdb")
        s.task, s.stage = "md", stage
        s.ligand_from_editor, s.ligand_sdf = False, ""
        self.panel._run_stage(s, stage, lambda *_a: None, lambda *_a: None, lambda *_a: None)
        self.fils[-1].done.emit(res)

    def test_une_production_reussie_est_inscrite(self):
        self._lancer_puis_finir("production", {"ok": True, "stage": "production",
                                               "report": {"atoms_solvated": 41203,
                                                          "fichiers": [("production.dcd", 2048)]}})
        self.assertTrue(self.notes, "une production terminée doit laisser un résultat")
        genre, nom, _reglages, resume, code, dossier = self.notes[-1]
        self.assertEqual("md", genre)
        # Depuis que les étapes d'un calcul ne font qu'un résultat, le titre nomme le calcul et
        # l'étape atteinte, traduits ; l'étape sous forme stable est dans le code.
        self.assertTrue(nom.strip())
        self.assertIn("STAGE:production", code)
        self.assertTrue(code, "le code de reproductibilité doit accompagner le résultat")
        self.assertTrue(str(dossier).startswith(str(self.choisi)),
                        "le résultat doit désigner le dossier choisi, sinon il est introuvable")
        self.assertEqual(1, resume.get("fichiers"))

    def test_une_etape_en_echec_ninscrit_rien(self):
        self._lancer_puis_finir("production", {"error": "divergé"})
        self.assertEqual([], self.notes, "un échec ne doit pas passer pour un résultat")

    def test_lechec_de_linscription_ne_coute_pas_letape(self):
        """Inscrire est un service rendu, pas une condition de réussite du calcul."""
        self.panel.on_result = lambda *a: (_ for _ in ()).throw(RuntimeError("projet fermé"))
        self._lancer_puis_finir("nvt", {"ok": True, "stage": "nvt", "report": {}})  # ne doit pas lever


class AucuneEtapeNeTombeDansLaProduction(unittest.TestCase):
    """« MD "analyse" relance une production c'est quoi cette merde ? »

    « analysis » manquait dans la liste des étapes de l'aiguillage. La branche qui lui correspondait
    était donc du code mort : l'étape traversait tout, pour tomber sur « task == md », c'est-à-dire
    une production complète — alors que l'analyse existe précisément pour ne rien recalculer.
    """

    def test_analysis_est_dans_l_aiguillage(self):
        src = _source_embarquee()
        m = re.search(r'if st in \(([^)]*)\):', src)
        self.assertIsNotNone(m, "l'aiguillage par étape a disparu")
        self.assertIn('"analysis"', m.group(1),
                      "sans elle, demander une analyse relance une production")

    def test_chaque_etape_declaree_est_traitee(self):
        """La forme générale du défaut : une étape ajoutée ne doit pas pouvoir filer vers « md ».

        C'est ce contrôle qui manquait. Le défaut n'était pas une faute de frappe isolée : rien ne
        reliait la liste des étapes offertes à l'utilisateur à celles que le moteur sait traiter.
        """
        from lilian.md.run import STAGES
        src = _source_embarquee()
        m = re.search(r'if st in \(([^)]*)\):', src)
        aiguillage = set(re.findall(r'"([a-z]+)"', m.group(1)))
        tot = re.search(r'if st in \("prep", "minimize"\):', src)
        self.assertIsNotNone(tot, "la sortie anticipée de prep/minimize a disparu")
        traitees = aiguillage | {"prep", "minimize"}
        oubliees = [k for k, _l, _d in STAGES if k not in traitees]
        self.assertEqual([], oubliees,
                         "ces étapes tomberaient dans la production par défaut : %s" % oubliees)

    def test_la_branche_analysis_ne_lance_rien(self):
        """Elle relit la trajectoire ; aucun appel qui fasse avancer la simulation."""
        src = _source_embarquee()
        i = src.find('elif st == "analysis":')
        self.assertGreater(i, 0)
        bloc = src[i:src.find('else:', i)]
        for interdit in ("run_steps(", "sim.step(", "minimizeEnergy("):
            self.assertNotIn(interdit, bloc,
                             "l'analyse ne doit rien recalculer : %s" % interdit)


class LeTravailLaisseDesTraces(unittest.TestCase):
    """« aucun checkpoint, aucun résultat intermédiaire que dalle »."""

    def test_un_point_de_reprise_est_pose(self):
        src = _source_embarquee()
        i = src.find("def reporters(")
        self.assertGreater(i, 0)
        bloc = src[i:i + 1400]
        self.assertIn("CheckpointReporter", bloc,
                      "une production coupée doit laisser de quoi repartir")
        self.assertIn('"%s.chk" % tag', bloc)

    def test_labsence_du_rapporteur_ne_fait_pas_echouer_letape(self):
        """Une version d'OpenMM sans ce rapporteur ne doit pas coûter le calcul.

        La fonction est RÉELLEMENT exécutée contre un faux module qui n'offre pas
        `CheckpointReporter` : chercher « except » dans le texte ne dirait pas si la protection
        entoure la bonne ligne.
        """
        import types
        src = _source_embarquee()
        i = src.find("def reporters(")
        code = src[i:src.find("\ndef ", i + 10)]

        faux = types.ModuleType("openmm.app")

        class _R:
            def __init__(self, *a, **k):
                pass
        faux.DCDReporter = _R
        faux.StateDataReporter = _R
        # et surtout PAS de CheckpointReporter

        openmm = types.ModuleType("openmm")
        openmm.app = faux
        dits = []
        espace = {"sys": sys, "log": dits.append}
        exec(compile(code, "<reporters>", "exec"), espace)

        class FausseSim:
            reporters = []
        anciens = {k: sys.modules.get(k) for k in ("openmm", "openmm.app")}
        sys.modules["openmm"], sys.modules["openmm.app"] = openmm, faux
        try:
            espace["reporters"](FausseSim(), "production", 100)   # ne doit pas lever
        finally:
            for k, v in anciens.items():
                if v is None:
                    sys.modules.pop(k, None)
                else:
                    sys.modules[k] = v
        self.assertTrue(any("reprise" in d for d in dits),
                        "l'absence du point de reprise doit être DITE, pas tue : %s" % dits)

    def test_le_contenu_du_dossier_est_releve_et_annonce(self):
        src = _source_embarquee()
        self.assertIn("def fichiers_ecrits(", src)
        self.assertIn("def annoncer_fichiers(", src)
        # CHAQUE sortie doit être précédée de son annonce, et non « autant d'annonces que de
        # sorties » : un compte global laisse passer deux annonces au même endroit et une sortie
        # muette ailleurs.
        muettes = []
        for m in re.finditer(r'json\.dump\(res, open\("result\.json", "w"\)', src):
            avant = src[max(0, m.start() - 320):m.start()]
            if "annoncer_fichiers()" not in avant:
                ligne = src[:m.start()].count("\n") + 1
                muettes.append(ligne)
        self.assertEqual([], muettes,
                         "sorties qui n'annoncent pas ce qu'elles ont écrit, lignes %s" % muettes)

    def test_le_releve_decrit_vraiment_le_dossier(self):
        """La fonction est exécutée pour de bon, dans un dossier connu."""
        src = _source_embarquee()
        i = src.find("def fichiers_ecrits(")
        j = src.find("def annoncer_fichiers(")
        code = src[i:j]
        espace = {"os": os}
        exec(compile(code, "<fichiers_ecrits>", "exec"), espace)
        d = pathlib.Path(tempfile.mkdtemp())
        (d / "production.dcd").write_bytes(b"x" * 2048)
        (d / "production.chk").write_bytes(b"y" * 512)
        (d / "job.json").write_text("{}", encoding="utf-8")
        avant = os.getcwd()
        try:
            os.chdir(d)
            vus = dict(espace["fichiers_ecrits"]())
        finally:
            os.chdir(avant)
        self.assertEqual({"production.dcd": 2048, "production.chk": 512}, vus,
                         "job.json est une entrée, pas un résultat")


class LeDebitEstDitPendantLaCourse(unittest.TestCase):
    """« MD production ajoute l'indication de la vitesse en ns/day »."""

    def test_la_ligne_davancement_porte_le_debit(self):
        src = _source_embarquee()
        i = src.find("def run_steps(")
        bloc = src[i:src.find("def chauffage_progressif(", i)]
        self.assertIn("ns/jour", bloc, "le débit doit être dit pendant l'étape, pas seulement après")
        self.assertIn("86400", bloc, "le débit se compte en nanosecondes par jour")

    def test_le_debit_est_juste(self):
        """4 fs par pas, 250 000 pas en 100 s : 1 ns simulée, soit 864 ns/jour."""
        done, timestep_fs, el = 250000, 4.0, 100.0
        ns = done * timestep_fs * 1e-6
        self.assertAlmostEqual(1.0, ns, places=6)
        self.assertAlmostEqual(864.0, ns / el * 86400.0, places=1)

    def test_il_attend_davoir_de_quoi_mesurer(self):
        """Sur les premières secondes, le débit n'est qu'un artefact du démarrage."""
        src = _source_embarquee()
        i = src.find("def run_steps(")
        bloc = src[i:src.find("def chauffage_progressif(", i)]
        self.assertIn("if el > 5:", bloc)
        # et sous ce seuil, la ligne d'avancement existe quand même, sans le débit
        self.assertIn('"%s : %d/%d pas (reste ≈ %.0f s)" % (label, done, n, rest)', bloc)

    def test_le_debit_fait_partie_de_la_phrase(self):
        """Deux gabarits entiers, et non une phrase plus un suffixe collé.

        Un suffixe assemblé arrive au traducteur comme une valeur capturée, qu'il laisse telle
        quelle pour ne pas abîmer un chemin : « ns/jour » restait français au milieu d'une ligne
        anglaise.
        """
        from lilian import i18n, traduction
        avant = i18n.lang()
        try:
            i18n.set_lang("en")
            out = traduction.tr_riche("production : 120000/250000 pas (reste ≈ 540 s) — 86.4 ns/jour")
            self.assertEqual("production: 120000/250000 steps (about 540 s left) — 86.4 ns/day", out)
        finally:
            i18n.set_lang(avant)


if __name__ == "__main__":
    unittest.main()
