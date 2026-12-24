"""Lot 50 — sauvegarde explicite, réouverture des résultats, anglais, vitesse MD, fichiers, 3D.

Chaque classe reproduit un défaut constaté par l'utilisateur avant de vérifier sa correction.
"""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _projet():
    from lilian.project2 import LilianProject, poser_dossier_travail
    base = Path(tempfile.mkdtemp())
    poser_dossier_travail(base / "travail")
    return LilianProject.create(base / "p.lilian", "p"), base


# ===================================================================================================
class SauvegardeExplicite(unittest.TestCase):
    """« j'ai tout supprimé et j'ai quitté sans sauvegarder, j'ai ré-ouvert et toutes les session
    avaient disparues »."""

    def test_quitter_sans_sauvegarder_ne_touche_a_rien(self):
        from lilian.project2 import LilianProject
        pr, _base = _projet()
        pr.add_session("Session 2")
        chemin = pr.path
        pr.enregistrer()
        pr.abandonner()
        pr = LilianProject.open(chemin)
        avant = [r["name"] for r in pr.sessions()]
        for r in pr.sessions():
            pr.delete_session(r["id"])
        pr.abandonner()                       # on quitte SANS sauvegarder
        apres = [r["name"] for r in LilianProject.open(chemin).sessions()]
        self.assertEqual(avant, apres, "le fichier ne doit pas avoir changé")

    def test_le_projet_sait_qu_il_a_change(self):
        """Le drapeau de l'interface oubliait la suppression d'une session : la fermeture ne
        proposait donc rien à sauvegarder."""
        pr, _base = _projet()
        pr.enregistrer()
        self.assertFalse(pr.modifie)
        pr.add_session("neuve")
        self.assertTrue(pr.modifie, "ajouter une session est une modification")
        pr.enregistrer()
        self.assertFalse(pr.modifie)
        pr.delete_session(pr.sessions()[-1]["id"])
        self.assertTrue(pr.modifie, "supprimer une session est une modification")

    def test_toute_ecriture_passe_par_le_point_unique(self):
        """Marquer le projet modifié méthode par méthode, c'est oublier la prochaine."""
        import ast
        import re
        src = (RACINE / "lilian" / "project2.py").read_text(encoding="utf-8")
        arbre = ast.parse(src)
        cls = [n for n in arbre.body if isinstance(n, ast.ClassDef) and n.name == "LilianProject"][0]
        manquantes = []
        for n in cls.body:
            if not isinstance(n, ast.FunctionDef):
                continue
            corps = ast.get_source_segment(src, n) or ""
            if re.search(r"\b(INSERT|UPDATE|DELETE)\b", corps, re.I) \
                    and "_valider()" not in corps \
                    and n.name not in ("_migrate", "enregistrer_sous", "noter_reperes"):
                manquantes.append(n.name)
        self.assertEqual(manquantes, [], "ces écritures ne marquent pas le projet comme modifié")

    def test_le_repere_de_navigation_ne_marque_pas_modifie(self):
        """La seule écriture dispensée du marquage, et pourquoi.

        `noter_reperes` enregistre la session affichée, pour la retrouver à la réouverture. Choisir
        une session n'est pas un travail : si cette écriture marquait le projet modifié, cliquer
        d'un onglet à l'autre suffirait à faire demander « veux-tu enregistrer ? » en quittant — une
        question sans motif, qui apprend surtout à répondre sans lire. Le repère est donc écrit dans
        la copie de travail et reporté avec la prochaine vraie sauvegarde. L'exemption est NOMMÉE
        dans le test ci-dessus, et vérifiée ici : elle vaut pour cette méthode, pas pour la
        prochaine qu'on ajoutera.
        """
        pr, _base = _projet()
        pr.enregistrer()
        self.assertFalse(pr.modifie)
        pr.noter_reperes("session_active", "7")
        self.assertFalse(pr.modifie, "un repère de navigation n'est pas une modification")
        self.assertEqual("7", pr.meta("session_active"))
        pr.add_session("vraie modification")
        self.assertTrue(pr.modifie, "une vraie écriture doit toujours marquer le projet")

    def test_les_calculs_vont_a_cote_du_vrai_projet(self):
        """Un calcul de quatre heures doit être sur le disque tout de suite, pas dans la copie."""
        pr, base = _projet()
        d = pr.new_run_dir("essai")
        self.assertIn("p.lilian.files", str(d),
                      "les résultats lourds doivent aller à côté du projet, pas de la copie")
        self.assertTrue(d.exists())

    def test_une_copie_plus_recente_est_proposee_a_la_recuperation(self):
        import os
        import time
        from lilian.project2 import LilianProject
        pr, _base = _projet()
        pr.enregistrer()
        chemin = pr.path
        pr.abandonner()
        pr = LilianProject.open(chemin)
        pr.add_session("travail en cours")
        pr.db.commit()
        time.sleep(1.1)
        os.utime(pr.travail)                  # on simule un arrêt brutal : pas d'abandon propre
        del pr
        self.assertIsNotNone(LilianProject.copie_a_recuperer(chemin))
        rec = LilianProject.recuperer(chemin)
        self.assertIn("travail en cours", [r["name"] for r in rec.sessions()])
        self.assertTrue(rec.modifie, "récupérer laisse quelque chose à enregistrer")


# ===================================================================================================
class ReouvrirUnResultat(unittest.TestCase):
    """« réouvrir calcul depuis result ne marche pas »."""

    def test_les_chemins_sont_enregistres_relativement(self):
        """En absolu, un projet déplacé ne retrouvait plus un seul de ses calculs."""
        pr, _base = _projet()
        sid = pr.sessions()[0]["id"]
        d = pr.new_run_dir("dft")
        (d / "result.json").write_text("{}", encoding="utf-8")
        pr.add_result(sid, "dft", "opt", {}, {}, "", str(d))
        folder = pr.results(sid)[0]["folder"]
        self.assertFalse(Path(folder).is_absolute(), "le chemin doit être relatif au projet")
        self.assertIsNotNone(pr.chemin_absolu(folder))
        self.assertEqual(pr.result_folder(pr.results(sid)[0]).resolve(), d.resolve())

    def test_un_projet_deplace_retrouve_ses_calculs(self):
        pr, base = _projet()
        sid = pr.sessions()[0]["id"]
        d = pr.new_run_dir("dft")
        (d / "result.json").write_text('{"ok": true}', encoding="utf-8")
        pr.add_result(sid, "dft", "opt", {}, {}, "", str(d))
        neuf = pr.enregistrer_sous(base / "ailleurs.lilian")
        ligne = neuf.results(neuf.sessions()[0]["id"])[0]
        trouve = neuf.chemin_absolu(ligne["folder"])
        self.assertIsNotNone(trouve, "le calcul doit être retrouvé après déplacement")
        self.assertEqual(json.loads((trouve / "result.json").read_text()), {"ok": True})

    def test_chaque_panneau_sait_se_restaurer(self):
        _app()
        from lilian.ui.calc_panel import CalcPanel
        from lilian.ui.dock_panel import DockPanel
        from lilian.ui.md_panel import MdPanel
        from lilian.ui.nmr_panel import NmrPanel
        for cls in (CalcPanel, DockPanel, MdPanel, NmrPanel):
            self.assertTrue(hasattr(cls, "restore"), "%s doit savoir rouvrir un résultat" % cls.__name__)

    def test_la_restauration_passe_par_l_affichage_habituel(self):
        """Deux affichages, c'est deux codes à tenir à jour et deux occasions de diverger."""
        src = (RACINE / "lilian" / "ui" / "relire.py").read_text(encoding="utf-8")
        self.assertIn("panneau._finished(res)", src)

    def test_une_md_se_rouvre_avec_ses_courbes(self):
        _app()
        from lilian.ui.md_panel import MdPanel
        d = Path(tempfile.mkdtemp())
        (d / "result.json").write_text(json.dumps({
            "ok": True, "task": "nvt", "n_atoms": 1200, "elapsed_s": 4200,
            "report": {"atoms": 120, "atoms_solvated": 1200},
            "series": {"time_ps": [0, 1, 2], "temperature": [100, 250, 300]}}), encoding="utf-8")
        (d / "journal.txt").write_text("NVT : 2.0 ps en 3 s, soit 57.0 ns/jour", encoding="utf-8")
        p = MdPanel(lambda: None, lambda: None, lambda *a: d, lambda *a: None)
        self.assertEqual(p.restore({"folder": str(d), "params": {"dt_fs": 4.0}, "kind": "md"}), "")
        self.assertIn("ns/jour", p.logbox.toPlainText(), "le journal du calcul doit revenir")

    def test_un_dossier_absent_est_dit_clairement(self):
        from lilian.ui import relire
        res, pourquoi = relire.lire_resultat({"folder": "/nexistepas/du/tout"})
        self.assertIsNone(res)
        self.assertIn("introuvable", pourquoi)


# ===================================================================================================
class RenommerUnResultat(unittest.TestCase):
    """« au lieu de xtb opt… on pourrait écrire "scan 1" ou encore "ESP" »."""

    def test_le_nom_change_et_rien_d_autre(self):
        pr, _base = _projet()
        sid = pr.sessions()[0]["id"]
        rid = pr.add_result(sid, "dft", "xtb opt", {"engine": "xtb"}, {"E": -5.07},
                            "LIL1,XTB,GFN2,OPT", "")
        pr.rename_result(rid, "scan 1")
        r = pr.results(sid)[0]
        self.assertEqual(r["title"], "scan 1")
        self.assertEqual(r["code"], "LIL1,XTB,GFN2,OPT", "le code doit rester intact")
        self.assertEqual(dict(r["params"]), {"engine": "xtb"})

    def test_un_nom_vide_est_refuse(self):
        pr, _base = _projet()
        sid = pr.sessions()[0]["id"]
        rid = pr.add_result(sid, "dft", "opt", {}, {}, "", "")
        pr.rename_result(rid, "   ")
        self.assertEqual(pr.results(sid)[0]["title"], "opt")


# ===================================================================================================
class VitesseEtEtapesDeLaMd(unittest.TestCase):
    """« équilibrage NPT 500 ps en 2 h 30 » et « les voyants sont passés en point d'exclamation »."""

    def test_la_plateforme_la_plus_rapide_est_essayee_d_abord(self):
        src = (RACINE / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        i = src.index("PLATEFORMES = (")
        bloc = src[i:i + 260]
        for carte in ("CUDA", "HIP", "OpenCL"):
            self.assertIn(carte, bloc)
        self.assertLess(bloc.index("CUDA"), bloc.index("CPU"),
                        "forcer le processeur coûte un facteur dix à vingt sur une machine équipée")
        self.assertIn('"Precision": "mixed"', bloc)

    def test_l_essai_ne_fait_pas_de_dynamique(self):
        """Vingt pas sur un système fraîchement solvaté divergent sur TOUTE plateforme."""
        src = (RACINE / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
        bloc = src[src.index("def plateforme_utilisable"):src.index("def choisir_plateforme")]
        self.assertIn("getForces", bloc)
        self.assertNotIn("integ.step(", bloc)

    def test_le_barostat_est_espace(self):
        from lilian.md import worker_src
        self.assertIn("PAS_BAROSTAT = 100", worker_src.WORKER,
                      "un essai tous les 25 pas coûte 22 % du temps pour le même volume d'équilibre")

    def test_la_duree_de_production_ne_perime_que_la_production(self):
        from lilian.md import run as mdrun
        a = mdrun.MdSettings(pdb="x.pdb", production_ns=10.0)
        b = mdrun.MdSettings(pdb="x.pdb", production_ns=1.0)
        change = [k for k, _l, _d in mdrun.STAGES
                  if mdrun.reglages_de_l_etape(a, k) != mdrun.reglages_de_l_etape(b, k)]
        # Les étapes qui PARTENT de la trajectoire de production en dépendent, et doivent bien être
        # périmées : c'est l'analyse et le MM-GBSA. Ce qui ne doit pas l'être, c'est tout ce qui a
        # été calculé AVANT elle, et qu'on aurait refait pour rien.
        for avant in ("prep", "minimize", "nvt", "npt"):
            self.assertNotIn(avant, change,
                             "changer la durée de production périmait « %s », déjà calculée" % avant)
        self.assertIn("production", change)

    def test_la_temperature_perime_bien_le_chauffage_et_la_suite(self):
        from lilian.md import run as mdrun
        a = mdrun.MdSettings(pdb="x.pdb")
        b = mdrun.MdSettings(pdb="x.pdb", temperature=310.0)
        change = [k for k, _l, _d in mdrun.STAGES
                  if mdrun.reglages_de_l_etape(a, k) != mdrun.reglages_de_l_etape(b, k)]
        self.assertNotIn("prep", change)
        self.assertNotIn("minimize", change)
        self.assertIn("nvt", change)
        self.assertIn("npt", change)

    def test_la_frequence_des_rapports_ne_perime_rien(self):
        from lilian.md import run as mdrun
        a = mdrun.MdSettings(pdb="x.pdb")
        b = mdrun.MdSettings(pdb="x.pdb", report_ps=2.0)
        for k, _l, _d in mdrun.STAGES:
            self.assertEqual(mdrun.reglages_de_l_etape(a, k), mdrun.reglages_de_l_etape(b, k),
                             "observer plus souvent ne change aucun résultat")


# ===================================================================================================
class OptimisationDePlusieursMolecules(unittest.TestCase):
    """« le opt marche mais quand ya plusieurs molécules ça foire, ça met tout en 0;0;0 »."""

    def _trois(self):
        from lilian.chem.molecule import Bond, Molecule
        from lilian.chem.rdkit_bridge import HAS_RDKIT, from_smiles
        if not HAS_RDKIT:
            self.skipTest("RDKit absent")
        m = Molecule()
        for smi, dx in (("CCO", 0.0), ("c1ccccc1", 12.0), ("CC(=O)O", 24.0)):
            s = from_smiles(smi)
            base = len(m.atoms)
            for a in s.atoms:
                a.x += dx
                a.u += dx
                m.atoms.append(a)
            for b in s.bonds:
                m.bonds.append(Bond(base + b.a, base + b.b, b.order, b.stereo, b.lw))
        return m

    def test_les_molecules_sont_bien_separees(self):
        from lilian.chem.rdkit_bridge import composantes
        m = self._trois()
        self.assertEqual(len(composantes(m)), 3)

    def test_chacune_reste_a_sa_place(self):
        from lilian.chem.rdkit_bridge import composantes, optimize
        m = self._trois()
        comps = composantes(m)
        avant = [np.mean([[m.atoms[i].x, m.atoms[i].y, m.atoms[i].z] for i in c], axis=0)
                 for c in comps]
        optimize(m)
        comps = composantes(m)
        apres = [np.mean([[m.atoms[i].x, m.atoms[i].y, m.atoms[i].z] for i in c], axis=0)
                 for c in comps]
        for k, (a, b) in enumerate(zip(avant, apres)):
            self.assertLess(float(np.linalg.norm(a - b)), 1.5,
                            "la molécule %d a sauté de %.1f Å : RDKit plonge chaque fragment centré "
                            "sur l'origine, il faut les traiter un par un"
                            % (k + 1, float(np.linalg.norm(a - b))))
        # et surtout : elles ne sont pas toutes au même endroit
        for i in range(len(apres)):
            for j in range(i + 1, len(apres)):
                self.assertGreater(float(np.linalg.norm(apres[i] - apres[j])), 3.0,
                                   "deux molécules se retrouvent superposées")

    def test_les_geometries_sont_justes(self):
        from lilian.chem.rdkit_bridge import composantes, optimize
        m = self._trois()
        meth, e = optimize(m)
        self.assertIn(meth, ("MMFF94", "UFF"))
        c = composantes(m)[0]
        d = min(float(np.linalg.norm(
            np.array([m.atoms[i].x, m.atoms[i].y, m.atoms[i].z])
            - np.array([m.atoms[j].x, m.atoms[j].y, m.atoms[j].z])))
            for i in c for j in c if i < j and m.atoms[i].el != "H" and m.atoms[j].el != "H")
        self.assertTrue(1.3 < d < 1.6, "liaison lourde la plus courte : %.3f Å" % d)


# ===================================================================================================
class OngletFichiers(unittest.TestCase):
    """« ajouter un onglet files […] c'est ultra important pour reproductibilité et vérif »."""

    def _dossier(self):
        d = Path(tempfile.mkdtemp())
        for nom in ("result.json", "molden.input", "depart.xyz", "final.xyz", "journal.txt",
                    "ligand.pdbqt", "spectre.png"):
            (d / nom).write_text("x", encoding="utf-8")
        return d

    def test_les_fichiers_les_plus_parlants_viennent_en_premier(self):
        from lilian.ui import fichiers
        d = self._dossier()
        noms = [f.name for f in fichiers.lister(d)]
        self.assertLess(noms.index("molden.input"), noms.index("spectre.png"))
        self.assertLess(noms.index("depart.xyz"), noms.index("result.json"))

    def test_chaque_fichier_est_decrit(self):
        from lilian.ui import fichiers
        for nom, attendu in (("molden.input", "Molden"), ("final.xyz", "finale"),
                             ("ligand.pdbqt", "PDBQT"), ("system.xml", "OpenMM")):
            titre, aide = fichiers._decrire(nom)
            self.assertIn(attendu, titre)
            self.assertTrue(aide, "%s doit dire à quoi il sert" % nom)

    def test_le_resume_porte_le_code_et_les_reglages(self):
        from lilian.ui import fichiers
        d = self._dossier()
        rec = {"title": "scan 1", "kind": "dft", "code": "LIL1,XTB,GFN2,OPT",
               "params": {"engine": "xtb", "charge": 0, "solvent": "ALPB:water", "seed": 1234},
               "summary": {"E": -5.07}}
        f = fichiers.ecrire_resume(d, rec, {})
        self.assertIsNotNone(f)
        txt = f.read_text(encoding="utf-8")
        for attendu in ("LIL1,XTB,GFN2,OPT", "seed", "1234", "ALPB:water", "scan 1",
                        "COMMENT REFAIRE CE CALCUL"):
            self.assertIn(attendu, txt)

    def test_le_panneau_liste_sans_planter_sur_un_dossier_absent(self):
        _app()
        from lilian.ui.fichiers import PanneauFichiers
        w = PanneauFichiers()
        w.poser("/nexistepas")
        self.assertEqual(w.table.rowCount(), 0)


# ===================================================================================================
class InterfaceEnAnglais(unittest.TestCase):
    """« vraiment tout partout en anglais »."""

    def test_rien_n_est_traduit_en_francais(self):
        from lilian import i18n, traduction
        i18n.set_lang("fr")
        try:
            self.assertEqual(traduction.tr_riche("Copier"), "Copier")
        finally:
            i18n.set_lang("fr")

    def test_un_texte_inconnu_traverse_intact(self):
        """On ne traduit que sur correspondance EXACTE : un nom de molécule ne doit rien risquer."""
        from lilian import i18n, traduction
        i18n.set_lang("en")
        try:
            for s in ("2-méthylbutane", "C:/calculs/éthanol.xyz", "ma-def2-SVP", "Si"):
                self.assertEqual(traduction.tr_riche(s), s)
        finally:
            i18n.set_lang("fr")

    def test_les_prefixes_et_suffixes_sont_rendus(self):
        from lilian import i18n, traduction
        i18n.set_lang("en")
        try:
            self.assertEqual(traduction.tr_riche("Lancer…"), "Run…")
            self.assertEqual(traduction.tr_riche("⚠ Fermer"), "⚠ Close")
            self.assertEqual(traduction.tr_riche("Copier :"), "Copy:")
        finally:
            i18n.set_lang("fr")

    def test_les_boutons_cites_par_l_utilisateur(self):
        from lilian import i18n, traduction
        i18n.set_lang("en")
        try:
            for fr, en in (("Copier", "Copy"), ("Verrouiller", "Lock"), ("Outils", "Tools"),
                           ("Supprimer la session", "Delete session"),
                           ("Choisis un élément…", "Pick an element…"),
                           ("Sans titre", "Untitled")):
                self.assertEqual(traduction.tr_riche(fr), en)
        finally:
            i18n.set_lang("fr")

    def test_la_fenetre_principale_n_a_plus_de_francais_visible(self):
        """Le vrai test : on ouvre l'application en anglais et on regarde ce qui est à l'écran."""
        import re
        from PySide6.QtCore import QEventLoop, QSettings, QTimer
        from PySide6.QtWidgets import QComboBox, QWidget
        app = _app()
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        from lilian import traduction
        traduction.installer(app)
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.resize(1400, 900)
        w.show()

        def att(ms):
            l = QEventLoop()
            QTimer.singleShot(ms, l.quit)
            l.exec()

        att(1800)
        traduction.traduire_widget(w)
        motifs = re.compile(r"[éèêàçùûôîïœ]|\b(le|la|les|une|des|du|et|pour|dans|avec|sans|qui|"
                            r"que|sur|aucun|aucune|choisis|lancer|fermer|enregistrer)\b")
        restes = set()
        for c in [w] + w.findChildren(QWidget):
            if not c.isVisible():
                continue
            for lire in ("text", "toolTip", "windowTitle", "placeholderText", "title"):
                f = getattr(c, lire, None)
                if not callable(f):
                    continue
                try:
                    v = f()
                except Exception:
                    continue
                if isinstance(v, str) and len(v.strip()) > 3 and motifs.search(v):
                    restes.add(v.strip()[:70])
            if isinstance(c, QComboBox):
                for i in range(c.count()):
                    v = c.itemText(i)
                    if len(v.strip()) > 3 and motifs.search(v):
                        restes.add(v.strip()[:70])
        QSettings("Lilian", "Lilian").setValue("lang", "fr")
        self.assertEqual(sorted(restes), [],
                         "ces textes sont encore en français à l'écran : %s" % sorted(restes)[:5])


# ===================================================================================================
class ComposantsSousGpl(unittest.TestCase):
    """La licence : smina et Open Babel vont ensemble, et Lilian ne les lie pas."""

    def test_les_deux_composants_gpl_sont_nommes(self):
        from lilian.engines.manager import GPL_FACULTATIFS
        self.assertEqual(sorted(GPL_FACULTATIFS), ["openbabel", "smina"])
        for _nom, licence, pourquoi in GPL_FACULTATIFS.values():
            self.assertEqual(licence, "GPL-2.0")
            self.assertTrue(pourquoi)

    def test_sans_gpl_retire_les_deux(self):
        """Retirer Open Babel seul ne sert à rien : smina le réinstalle comme dépendance."""
        from lilian.engines.manager import paquets_a_installer
        sans = paquets_a_installer(sans_gpl=True)
        self.assertNotIn("smina", sans)
        self.assertNotIn("openbabel", sans)
        avec = paquets_a_installer()
        self.assertIn("smina", avec)
        self.assertIn("openbabel", avec)

    def test_open_babel_n_est_jamais_importe(self):
        """Lilian LANCE l'exécutable ; elle n'édite pas de lien avec la bibliothèque."""
        import re
        for f in (RACINE / "lilian").rglob("*.py"):
            src = f.read_text(encoding="utf-8", errors="replace")
            self.assertIsNone(re.search(r"^\s*(import\s+openbabel|from\s+openbabel\s+import|"
                                        r"import\s+pybel)", src, re.M),
                              "%s importe Open Babel : ce serait une édition de lien" % f)


if __name__ == "__main__":
    unittest.main()
