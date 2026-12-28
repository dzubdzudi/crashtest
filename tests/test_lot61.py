# -*- coding: utf-8 -*-
"""Lot 61 — version de Vina, source bibliographique, reproductibilité et journaux de dynamique.

Chaque classe correspond à un point signalé. Les vérifications portent sur ce qui S'AFFICHE, et non
sur la présence d'une entrée dans un dictionnaire : une clé peut exister sans jamais être atteinte,
et c'est exactement ce qui s'était produit pour les entrées à trous.
"""
import ast
import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from lilian import i18n, traduction  # noqa: E402

RACINE = pathlib.Path(__file__).resolve().parent.parent / "lilian"


def _app():
    return QApplication.instance() or QApplication([])


def _texte(html: str) -> str:
    """Le texte lu par l'utilisateur, sans balises ni feuille de style."""
    sans_style = re.sub(r"<style>.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sans_style))


class LaVersionDeVinaEstDemandeeAuMoteur(unittest.TestCase):
    """« info pour vina ya marqué "vina.exe (exécutable embarqué)" […] je veux la version »."""

    def test_le_code_appelle_vina_avec_version(self):
        src = (RACINE / "engines" / "manager.py").read_text(encoding="utf-8")
        i = src.find("v = vina_exe()")
        self.assertGreater(i, 0, "le bloc de Vina a disparu")
        bloc = src[i:i + 900]
        self.assertIn('"--version"', bloc,
                      "Vina doit être interrogé sur sa version, comme smina l'est déjà")

    def test_le_nom_de_fichier_ne_tient_plus_lieu_de_version(self):
        src = (RACINE / "engines" / "manager.py").read_text(encoding="utf-8")
        self.assertNotIn('exécutable embarqué")', src,
                         "un nom de fichier n'est pas une version : c'est ce qu'on vient chercher "
                         "dans cette colonne pour écrire un article")

    def test_la_sortie_du_moteur_devient_la_version(self):
        """La première ligne non vide de la sortie, et rien d'autre."""
        import subprocess

        from lilian.engines import manager as M
        faux = type("R", (), {"stdout": "AutoDock Vina v1.2.5\nCopyright …\n", "stderr": ""})()
        vrai_run, vrai_exe = subprocess.run, M.vina_exe
        try:
            M.vina_exe = lambda: pathlib.Path("/x/vina.exe")
            subprocess.run = lambda *a, **k: faux
            out = M.versions()
        finally:
            subprocess.run, M.vina_exe = vrai_run, vrai_exe
        self.assertEqual("AutoDock Vina v1.2.5", out.get("vina"))

    def test_aucun_chemin_de_machine_dans_le_code_livre(self):
        """« n'utilise jamais dans le code des chemin propre à mon ordi »."""
        motifs = (re.compile(r"/home/[a-z]+/"), re.compile(r"[Cc]:\\\\Users\\\\"),
                  re.compile(r"/Users/[a-z]+/"))
        fautifs = []
        for f in RACINE.rglob("*.py"):
            txt = f.read_text(encoding="utf-8")
            for m in motifs:
                if m.search(txt):
                    fautifs.append(str(f.relative_to(RACINE)))
        self.assertEqual([], sorted(set(fautifs)))


class LaSourceEstUneReference(unittest.TestCase):
    """« dans "source" ne met pas un lien cliquable mais plutôt la ref biblio »."""

    @classmethod
    def setUpClass(cls):
        _app()
        # LA LANGUE EST UN ÉTAT GLOBAL : on note la précédente pour la rendre.
        #
        # Laissée en anglais, elle s'imposait aux fichiers de tests exécutés ensuite, dont les
        # attentes sont écrites en français — un test juste échouait alors uniquement selon
        # l'ordre de passage, ce qui est la pire sorte d'échec à diagnostiquer.
        cls._langue_avant = i18n.lang()
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang(getattr(cls, "_langue_avant", "fr") or "fr")

    def test_la_colonne_porte_la_reference_et_pas_de_lien(self):
        from lilian.ui.info_dialog import table_logiciels
        html = table_logiciels({"vina": "AutoDock Vina v1.2.5"}, complet=True)
        self.assertNotIn("<a href", html, "la colonne ne doit plus porter de lien cliquable")
        self.assertIn("J. Comput. Chem. 2010, 31, 455", html,
                      "la référence de Vina doit apparaître en clair")

    def test_smina_pointe_le_projet_dorigine(self):
        """Le dépôt GitHub trouvé (3 observateurs) est un FORK : son README renvoie à l'original."""
        from lilian.changelog import SOFTWARE
        smina = next(s for s in SOFTWARE if s.name == "smina")
        self.assertNotIn("mwojcikowski", smina.source or "",
                         "ce dépôt se déclare lui-même « private fork of Smina code »")
        self.assertIn("sourceforge.net/projects/smina", smina.source or "")
        self.assertIn("Koes", smina.reference)


class LaPageDeReproductibiliteEstEnAnglais(unittest.TestCase):
    """« dans reproducibility la description de construction des codes c'est en français »."""

    def test_aucun_francais_dans_la_page(self):
        from test_lot56 import francais

        from lilian.repro import explain
        i18n.set_lang("en")
        mauvais = [p for p in _texte(explain.html()).split(". ") if francais(p)]
        self.assertEqual([], mauvais[:3], "page de reproductibilité : %s" % mauvais[:2])

    def test_la_phrase_dintroduction_est_traduite(self):
        from lilian.repro import explain
        i18n.set_lang("en")
        self.assertIn("calculation code", _texte(explain.html()))

    def test_le_francais_reste_intact(self):
        """Traduire ne doit pas vider la version française."""
        from lilian.repro import explain
        i18n.set_lang("fr")
        fr = _texte(explain.html())
        self.assertIn("code de calcul", fr)
        self.assertGreater(len(fr), 5000)


class LesGabaritsAttrapentLesLignesRemplies(unittest.TestCase):
    """Le défaut de fond : les entrées à trous ne servaient à rien.

    Les dictionnaires portent « densité %s : terme nucléaire avec %s ». Les moteurs journalisent la
    phrase une fois le « % » appliqué. La recherche par égalité ne pouvait donc jamais aboutir.
    """

    @classmethod
    def setUpClass(cls):
        _app()
        # LA LANGUE EST UN ÉTAT GLOBAL : on note la précédente pour la rendre.
        #
        # Laissée en anglais, elle s'imposait aux fichiers de tests exécutés ensuite, dont les
        # attentes sont écrites en français — un test juste échouait alors uniquement selon
        # l'ordre de passage, ce qui est la pire sorte d'échec à diagnostiquer.
        cls._langue_avant = i18n.lang()
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang(getattr(cls, "_langue_avant", "fr") or "fr")

    def test_une_ligne_remplie_est_traduite(self):
        out = traduction.tr_riche("densité alpha : terme nucléaire avec PySCF")
        self.assertEqual("density alpha: nuclear term with PySCF", out)

    def test_les_valeurs_sont_remises_a_leur_place(self):
        out = traduction.tr_riche("minimisation : 154823.0 -> -98214.5 kJ/mol")
        self.assertEqual("minimisation: 154823.0 -> -98214.5 kJ/mol", out)

    def test_un_pourcentage_litteral_nest_pas_un_trou(self):
        """« 29 % de volume » est un pourcentage écrit en français, pas la conversion « % d »."""
        self.assertEqual([], traduction._trous("environ 29 % de volume en moins"))
        self.assertEqual(["%d"], traduction._trous("%d atomes"))

    def test_un_gabarit_sans_texte_fixe_est_ecarte(self):
        """« %s » seul attraperait n'importe quelle ligne."""
        self.assertIsNone(traduction._motif("%s"))
        self.assertIsNone(traduction._motif("%s : %s"))

    def test_une_valeur_connue_est_traduite_dans_la_phrase(self):
        out = traduction.tr_riche("chauffage NVT terminé, retenues retirées")
        self.assertEqual("NVT heating finished, restraints removed", out)

    def test_un_chemin_capture_traverse_intact(self):
        """Traduire des morceaux à l'intérieur d'un chemin le rendrait faux."""
        chemin = "D:/Lilian/moteurs/production/lib"
        out = traduction.tr_riche("greffons OpenMM chargés depuis " + chemin)
        self.assertEqual("OpenMM plugins loaded from " + chemin, out)

    def test_le_francais_nest_pas_touche(self):
        i18n.set_lang("fr")
        try:
            ligne = "minimisation : 154823.0 -> -98214.5 kJ/mol"
            self.assertEqual(ligne, traduction.tr_riche(ligne))
        finally:
            i18n.set_lang("en")


class LesJournauxDeDynamiqueSontTraduits(unittest.TestCase):
    """« MD : […] son contenu est encore en français, pareil pour les rapports à la fin »."""

    @classmethod
    def setUpClass(cls):
        _app()
        # LA LANGUE EST UN ÉTAT GLOBAL : on note la précédente pour la rendre.
        #
        # Laissée en anglais, elle s'imposait aux fichiers de tests exécutés ensuite, dont les
        # attentes sont écrites en français — un test juste échouait alors uniquement selon
        # l'ordre de passage, ce qui est la pire sorte d'échec à diagnostiquer.
        cls._langue_avant = i18n.lang()
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang(getattr(cls, "_langue_avant", "fr") or "fr")
        traduction.installer(QApplication.instance())

    def test_la_fenetre_traduit_ses_lignes(self):
        from lilian.ui.md_window import _tr_journal
        self.assertEqual("system built and solvated — no dynamics run at this stage",
                         _tr_journal("système construit et solvaté — aucune dynamique lancée à "
                                     "cette étape"))

    def test_toutes_les_lignes_passent_par_le_traducteur(self):
        """Une seule ligne affichée sans traduction suffit à montrer du français."""
        src = (RACINE / "ui" / "md_window.py").read_text(encoding="utf-8")
        i = src.find("def on_log(")
        self.assertGreater(i, 0)
        corps = src[i:i + 900]
        self.assertIn("_tr_journal(line)", corps,
                      "le point de passage unique doit traduire avant d'afficher")

    def test_le_rapport_de_fin_est_traduit(self):
        self.assertEqual("System built.", traduction.tr("Système construit%s.") % "")
        self.assertEqual("=== %s finished in %s ===", traduction.tr("=== %s terminée en %s ==="))

    def test_lavertissement_denchainement_est_traduit(self):
        out = traduction.tr("L'étape « %s » n'est pas encore passée. Celle-ci sera refusée : elle "
                            "n'aurait aucun état à reprendre, et une structure non équilibrée part "
                            "en NaN au premier pas.")
        self.assertTrue(out.startswith("Stage"), out[:40])
        self.assertNotIn("étape", out)

    def test_le_journal_occupe_une_place_lisible(self):
        """« déjà engine log augmente un peu la taille »."""
        import inspect

        from lilian.ui.md_window import MdWindow
        self.assertIn("0.68", inspect.getsource(MdWindow._partage))


class LesSourcesEmbarqueesSontBalayees(unittest.TestCase):
    """L'angle mort : un programme porté dans un littéral échappait à tous les relevés.

    `md/worker_src.py` tient le programme du sous-processus dans une chaîne de plusieurs centaines
    de lignes. Les scanners y voyaient un seul littéral et annonçaient zéro message français, alors
    que la dynamique était française de bout en bout.
    """

    ECRIVAINS = {"log", "avance", "info", "warn", "warning", "say", "emit",
                 "RuntimeError", "ValueError", "note", "journal"}

    @classmethod
    def setUpClass(cls):
        _app()
        # LA LANGUE EST UN ÉTAT GLOBAL : on note la précédente pour la rendre.
        #
        # Laissée en anglais, elle s'imposait aux fichiers de tests exécutés ensuite, dont les
        # attentes sont écrites en français — un test juste échouait alors uniquement selon
        # l'ordre de passage, ce qui est la pire sorte d'échec à diagnostiquer.
        cls._langue_avant = i18n.lang()
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang(getattr(cls, "_langue_avant", "fr") or "fr")

    @staticmethod
    def _squelette(n):
        if isinstance(n, ast.Constant):
            return n.value if isinstance(n.value, str) else "…"
        if isinstance(n, ast.JoinedStr):
            return "".join(LesSourcesEmbarqueesSontBalayees._squelette(v) for v in n.values)
        if isinstance(n, ast.FormattedValue):
            return "…"
        if isinstance(n, ast.BinOp):
            if isinstance(n.op, ast.Add):
                return (LesSourcesEmbarqueesSontBalayees._squelette(n.left)
                        + LesSourcesEmbarqueesSontBalayees._squelette(n.right))
            if isinstance(n.op, ast.Mod):
                return LesSourcesEmbarqueesSontBalayees._squelette(n.left)
        return ""

    def _messages(self):
        from test_lot56 import francais
        restants, sources = [], 0
        for f in sorted(RACINE.rglob("*.py")):
            if f.name.startswith("traduction"):
                continue
            try:
                arbre = ast.parse(f.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            for n in ast.walk(arbre):
                if not (isinstance(n, ast.Constant) and isinstance(n.value, str)
                        and n.value.count("\n") > 20):
                    continue
                try:
                    interne = ast.parse(n.value)
                except SyntaxError:
                    continue
                sources += 1
                for c in ast.walk(interne):
                    if not isinstance(c, ast.Call) or not c.args:
                        continue
                    nom = (c.func.attr if isinstance(c.func, ast.Attribute)
                           else getattr(c.func, "id", ""))
                    if nom not in self.ECRIVAINS:
                        continue
                    s = self._squelette(c.args[0])
                    if s and francais(s) and francais(traduction.tr_riche(s)):
                        restants.append("%s : %s" % (f.name, s[:70]))
        return sources, restants

    def test_il_y_a_bien_des_sources_embarquees(self):
        """Si ce compte tombe à zéro, le relevé ne mesure plus rien."""
        sources, _ = self._messages()
        self.assertGreaterEqual(sources, 3, "les programmes des sous-processus ont disparu du relevé")

    def test_aucun_message_francais_dans_les_sources_embarquees(self):
        _, restants = self._messages()
        self.assertEqual([], restants[:4], "%d message(s) encore français" % len(restants))


if __name__ == "__main__":
    unittest.main()
