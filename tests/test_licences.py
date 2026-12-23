"""Licences : ce qui est affirmé dans le dépôt doit rester vrai.

Un fichier de licences est une affirmation juridique. Une fois écrit, il est tenu pour acquis et
plus personne ne le relit — alors que le code, lui, continue de bouger. Ces tests sont là pour que
la contradiction se voie tout de suite.

Ils ont déjà attrapé deux choses réelles :

* smina était annoncé sous Apache-2.0 à six endroits alors qu'il est sous GPL-2.0 (l'étiquette
  venait de sa base AutoDock Vina) ;
* `lilian/ui/learning.py` importait PyMuPDF, sous AGPL-3.0, ce qui aurait fait basculer Lilian
  entière sous AGPL si le paquet avait un jour été embarqué.
"""
from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from lilian.changelog import SOFTWARE, SOURCES                           # noqa: E402


def _fichiers_python():
    """Tous les .py de Lilian et de ses tests (pas les caches, pas les outils de compilation)."""
    for d in ("lilian", "tests"):
        for f in sorted((RACINE / d).rglob("*.py")):
            if "__pycache__" not in f.parts:
                yield f


class ImportsInterdits(unittest.TestCase):
    """Les imports qui changeraient la licence de Lilian ne doivent exister nulle part."""

    def test_aucun_import_open_babel(self):
        """Open Babel est sous GPL-2.0 : l'importer ferait de Lilian un travail dérivé.

        Lilian l'appelle en PROCESSUS SÉPARÉ (`obabel`, échange par fichiers), ce qui est de
        l'agrégation et laisse le code sous MIT. Un `import openbabel` suffirait à annuler tout
        le raisonnement de THIRD-PARTY-LICENSES.md.
        """
        motif = re.compile(r"^\s*(?:import|from)\s+(?:openbabel|pybel)\b", re.M)
        fautifs = [str(f.relative_to(RACINE)) for f in _fichiers_python()
                   if motif.search(f.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual([], fautifs,
                         f"import d'Open Babel (GPL-2.0) trouvé dans : {fautifs}")

    def test_aucun_import_pymupdf(self):
        """PyMuPDF est sous AGPL-3.0, la licence la plus contaminante employée en Python.

        Le rendu des fiches passe par Qt PDF, livré avec PySide6 sous LGPL-3.0.
        """
        motif = re.compile(r"^\s*(?:import\s+fitz|import\s+pymupdf|from\s+(?:fitz|pymupdf)\s)",
                           re.M | re.I)
        fautifs = [str(f.relative_to(RACINE)) for f in _fichiers_python()
                   if motif.search(f.read_text(encoding="utf-8", errors="replace"))]
        self.assertEqual([], fautifs,
                         f"import de PyMuPDF (AGPL-3.0) trouvé dans : {fautifs}")

    def test_le_rendu_des_fiches_ne_depend_que_de_qt(self):
        """Et le moteur restant doit réellement fonctionner, pas seulement exister."""
        from PySide6.QtPdf import QPdfDocument                           # noqa: F401
        from lilian.ui.learning import _Rendu
        self.assertNotIn("pymupdf", [m for m in ("pymupdf",)
                                     if m in Path(RACINE / "lilian/ui/learning.py")
                                     .read_text(encoding="utf-8").split("import fitz")[0]])
        pdfs = sorted((RACINE / "assets" / "learning").glob("*.pdf"))
        if not pdfs:
            self.skipTest("aucune fiche PDF dans assets/learning")
        r = _Rendu(pdfs[0])
        self.assertEqual("qtpdf", r.moteur)
        self.assertGreater(r.pages(), 0)
        im = r.image(0, 600)
        self.assertIsNotNone(im, "Qt PDF n'a rendu aucune image")
        self.assertEqual(600, im.width())


class TableDesComposants(unittest.TestCase):
    """La table SOFTWARE est la source unique : onglet Info ET fichier de licences en sortent."""

    def test_tout_composant_embarque_a_une_licence_et_une_source(self):
        """Sans adresse de source, on ne peut pas satisfaire l'obligation GPL-2.0."""
        sans_licence = [s.name for s in SOFTWARE if not s.licence.strip()]
        sans_source = [s.name for s in SOFTWARE if s.bundled and not s.source.strip()]
        self.assertEqual([], sans_licence)
        self.assertEqual([], sans_source,
                         f"composants embarqués sans adresse de source : {sans_source}")

    def test_aucun_composant_sous_agpl(self):
        """L'AGPL s'étendrait à Lilian entière. Aucun composant ne doit en être.

        Si un jour il en faut un, ce test doit être supprimé EXPRÈS, et la licence de Lilian
        revue — pas contourné.
        """
        agpl = [(s.name, s.licence) for s in SOFTWARE if "AGPL" in s.licence.upper()]
        self.assertEqual([], agpl, f"composant sous AGPL : {agpl}")

    def test_smina_est_bien_sous_gpl2(self):
        """Régression. smina a longtemps été annoncé Apache-2.0 ici : c'est faux.

        C'est un fork d'AutoDock Vina (Apache-2.0) mais le projet se déclare sous GPL-2.0, et
        c'est cette licence qui gouverne l'ensemble distribué.
        """
        smina = next(s for s in SOFTWARE if s.name == "smina")
        self.assertIn("GPL-2.0", smina.licence)
        self.assertNotEqual("Apache-2.0", smina.licence.strip())

    def test_les_deux_composants_gpl_sont_bien_ceux_annonces(self):
        """Exactement smina et Open Babel. Un troisième changerait l'analyse du fichier."""
        forts = sorted(s.name for s in SOFTWARE
                       if "GPL" in s.licence.upper()
                       and "LGPL" not in s.licence.upper()
                       and "EXCEPTION" not in s.licence.upper())
        self.assertEqual(["Open Babel", "smina"], forts)

    def test_pas_de_source_orpheline(self):
        """SOURCES ne doit pas garder l'adresse d'un composant retiré de la table."""
        noms = {s.name for s in SOFTWARE}
        orphelines = sorted(set(SOURCES) - noms)
        self.assertEqual([], orphelines)


class FichiersDuDepot(unittest.TestCase):
    """LICENSE et THIRD-PARTY-LICENSES.md doivent exister et dire la même chose que le code."""

    def test_le_fichier_license_existe_et_est_mit(self):
        """Sans fichier LICENSE, le code n'est sous AUCUNE licence et nul ne peut le redistribuer."""
        f = RACINE / "LICENSE"
        self.assertTrue(f.exists(), "il n'y a pas de fichier LICENSE")
        t = f.read_text(encoding="utf-8")
        self.assertIn("MIT License", t)
        self.assertIn("Lilian Rouillé", t)

    def test_le_fichier_de_licences_tierces_est_a_jour(self):
        """Il est produit par tools/gen_licences.py : s'il diverge, c'est qu'on a oublié de le
        régénérer après avoir touché la table."""
        r = subprocess.run([sys.executable, "tools/gen_licences.py", "--verifier"],
                           cwd=RACINE, capture_output=True, text=True)
        self.assertEqual(0, r.returncode,
                         f"THIRD-PARTY-LICENSES.md n'est plus à jour.\n{r.stdout}{r.stderr}")

    def test_le_fichier_de_licences_cite_chaque_composant(self):
        t = (RACINE / "THIRD-PARTY-LICENSES.md").read_text(encoding="utf-8")
        absents = [s.name for s in SOFTWARE if s.name not in t]
        self.assertEqual([], absents)

    def test_le_readme_nannonce_plus_gpl3(self):
        """Le README a longtemps annoncé GPL-3.0 alors que le code est sous MIT."""
        t = (RACINE / "README.md").read_text(encoding="utf-8")
        tete = "\n".join(t.splitlines()[:12])
        self.assertNotIn("GPL-3.0", tete,
                         "le README annonce encore GPL-3.0 en tête alors que LICENSE est MIT")
        self.assertIn("MIT", tete)


class ScriptDeCompilation(unittest.TestCase):
    """tools/build_engines.py fabrique le dossier `engines` livré avec l'installateur.

    C'est lui qui décide si les textes de licence voyagent avec les binaires. Deux défauts y ont
    été trouvés : il annonçait smina sous Apache-2.0, et il recensait les licences APRÈS avoir
    effacé les dossiers qui les contiennent.
    """

    @classmethod
    def setUpClass(cls):
        cls.src = (RACINE / "tools" / "build_engines.py").read_text(encoding="utf-8")
        # Les commentaires PARLENT de ce que le code ne doit plus faire : les lire ferait échouer
        # les tests sur les explications elles-mêmes. On ne garde donc que le code exécutable.
        cls.code = "\n".join(l.split("#", 1)[0] if l.lstrip().startswith("#") else l
                             for l in cls.src.splitlines())

    def test_plus_de_licence_ecrite_en_dur(self):
        """L'en-tête du fichier livré doit sortir de la table, pas d'une chaîne recopiée."""
        self.assertNotIn("smina : Apache-2.0", self.code)
        self.assertIn("from lilian.changelog import SOFTWARE", self.code)

    def test_la_recolte_precede_les_suppressions(self):
        """Ordre vital. `recolter_licences()` lit le cache conda et `share/doc` ; l'un est effacé
        juste après, l'autre par `prune()`. Inverser l'ordre livre un dossier licenses vide —
        sans la moindre erreur, ce qui est le pire des cas.
        """
        bloc = self.code.split('if __name__ == "__main__":')[-1]
        i_recolte = bloc.find("recolter_licences()")
        i_cache = bloc.find('rmtree(OUT / "_mamba"')
        i_prune = bloc.find("prune()")
        for nom, i in (("recolter_licences()", i_recolte), ('rmtree("_mamba")', i_cache),
                       ("prune()", i_prune)):
            self.assertGreater(i, -1, f"{nom} est absent de la séquence de compilation")
        self.assertLess(i_recolte, i_cache,
                        "recolter_licences() doit passer AVANT la suppression du cache conda")
        self.assertLess(i_recolte, i_prune,
                        "recolter_licences() doit passer AVANT prune(), qui efface share/doc")

    def test_la_recolte_lit_bien_le_cache_conda(self):
        """C'est la seule source des textes pour les paquets conda, smina et Open Babel compris."""
        self.assertIn('"info" / "licenses"', self.code)
        self.assertIn('OUT / "_mamba" / "pkgs"', self.code)

    def test_prune_efface_toujours_share_doc(self):
        """Si un jour prune() cessait d'y toucher, le commentaire sur l'ordre deviendrait faux ;
        mieux vaut que le test le signale que de laisser une explication périmée dans le code."""
        self.assertIn("Library/share/doc", self.code)


if __name__ == "__main__":
    unittest.main()
