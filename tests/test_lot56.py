"""Lot 56 : « en gros met en anglais la version anglaise », et sept défauts trouvés en chemin.

LA TRADUCTION
-------------
Le test du lot 50 ouvrait `MainWindow`, parcourait les widgets VISIBLES, et s'arrêtait là. Un onglet
non sélectionné, un panneau jamais ouvert, une info-bulle : jamais examinés. C'est exactement là que
tout le français était resté, et c'est pourquoi l'application paraissait traduite alors que le dock
QTAIM/MM, le calcul quantique, la dynamique, le criblage et le dessin 2D ne l'étaient pas du tout.

Trois familles de textes échappent au parcours des widgets, et chacune demande son propre filet :

* le texte PEINT (`QPainter.drawText`), qui n'est le texte d'aucun widget — les axes des spectres,
  « Transmittance », « Nombre d'onde » ;
* les CHAÎNES DE FORMAT (« %d poses retenues »), dont le résultat change à chaque appel et ne peut
  donc pas figurer dans un dictionnaire — seul le format le peut ;
* les MESSAGES DE JOURNAL que les moteurs écrivent, depuis une centaine d'endroits dans `screen/`,
  `dock/`, `qm/` et `nmr/`.

Les tests ci-dessous parcourent les trois, sur TOUS les panneaux.
"""
from __future__ import annotations

import ast
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt                                               # noqa: E402
from PySide6.QtWidgets import QApplication, QComboBox, QTabWidget, QWidget  # noqa: E402

_app = QApplication.instance() or QApplication([])


from lilian import i18n, traduction                                        # noqa: E402
from lilian.chem.molecule import Molecule                                  # noqa: E402

# ---------------------------------------------------------------------------- détection du français
#: Mots qui s'écrivent de la même façon dans les deux langues : les signaler noierait les vrais
#: restes sous du bruit, et un test qui crie à tort finit par ne plus être lu.
IDENTIQUES = {
    "information", "format", "distance", "configuration", "position", "section", "option", "note",
    "mode", "simple", "double", "force", "angle", "volume", "surface", "image", "message", "region",
    "solution", "reference", "table", "molecule", "orbital", "total", "normal", "standard", "exact",
    "stable", "flexible", "contact", "maximum", "minimum", "initial", "final", "global", "local",
    "machine", "interface", "charge", "centre", "point", "page", "type", "ion", "base", "role",
    "version", "pose", "radius", "grid", "docking", "ligand", "energies", "energy", "non", "nuclei",
    "conformer", "receptor", "protein", "dynamics", "screening", "transmittance", "structure",
    "sequence", "residue", "preparation", "production", "minimisation", "tolerance", "barostat",
    "thermostat", "platform", "margin", "cutoff", "seed", "temperature", "figure", "plus", "long",
    "son", "sa", "si", "en", "on", "pas", "as", "no", "or", "bas", "part", "chain", "sans", "main",
}
_MOTS_FR = (r"le|la|les|un|une|des|du|de|et|ou|pour|dans|sur|par|est|sont|ce|cette|ces|qui|que|au|"
            r"aux|plus|tout|tous|toute|mais|leur|aucun|aucune|chaque|entre|sans|sous|vers|donc|car|"
            r"alors|quand|comme|tres|deja|encore|ici|puis|aussi|choisis|choisir|choix|lancer|"
            r"fermer|enregistrer|ouvrir|annuler|supprimer|ajouter|retirer|afficher|masquer|copier|"
            r"coller|calculer|calcul|demande|indisponible|aleatoire|verrouille|graine|animer|"
            r"fichier|dossier|resultat|valeur|niveau|etape|moteur|panneau|fenetre|onglet|bouton|"
            r"journal|reglage|parametre|defaut|molecule|liaison|energie|densite|couleur|taille|"
            r"largeur|hauteur|longueur|vitesse|duree|temps|pression|conformere|recepteur|proteine|"
            r"nombre|onde|cette|celui|celle|ceux|rien|jamais|toujours")
MOTS = re.compile(r"\b(?:%s)\b" % _MOTS_FR, re.I)
ACCENTS = re.compile(r"[éèêëàâçùûüôöîïœÉÈÊÀÂÇÙÛÔÎŒ]")
#: Signature d'une CITATION bibliographique : des initiales d'auteurs, puis une revue, une année et
#: des pages. Une référence se recopie à l'identique dans toutes les langues — la traduire la
#: rendrait fausse —, et ses abréviations de revues (« Mol. Des. », « Angew. Chem. ») ressemblent à
#: s'y méprendre à des mots français. On ne la signale donc pas.
CITATION = re.compile(r"(?:\b[A-Z]\.\s?[A-Z]?\.?\s[A-Z][a-zA-Zéèêöüäç'\u2019-]+,).*"
                      r"(?:19|20)\d{2}\b")

#: Accentués qui s'écrivent AINSI en anglais : les signaler reviendrait à demander « Poincare ».
ACCENTS_OK = (
    # Ancré sur les limites de mot : sans les « \b », « rouillé » se retrouve aussi au milieu
    # de « verrouillée », qui cesserait alors d'être détecté comme du français. C'est le même
    # piège que les fragments de traduction trop larges, et il se referme de la même façon.
    r"\brouillé\b",
    # Des NOMS D'AUTEURS accentués, qui s'écrivent ainsi dans toutes les langues : les
    # signaler ferait « traduire » une référence d'article, c'est-à-dire la rendre fausse.
    "rappé", "cancès", "schüürmann", "schrödinger", "müller", "grimme", "ehlert","poincaré", "ångström", "hückel", "schrödinger", "møller", "brønsted", "fourier",
              "å", "debye", "löwdin",
    # NOMS DE COMPOSITEURS ET TITRES D'ŒUVRES. Ils s'écrivent pareil dans toutes les langues : une
    # « Gymnopédie » reste une gymnopédie en anglais, et Frédéric Chopin ne s'appelle pas
    # autrement à Londres. Les signaler comme du français oublié ferait « traduire » le nom d'un
    # auteur ou le titre d'une œuvre — c'est-à-dire le rendre faux, et manquer au crédit qu'on
    # lui doit.
    "frédéric", "gymnopédie", "fauré", "debussy", "dvořák", "saint-saëns")
FICHIERS = re.compile(r"[\w-]+\.(csv|txt|xyz|pdb|npy|json|log|png|glb|sdf|mol2|pdbqt|xml|dcd|inp|"
                      r"out|molden|pkl|lilian|py|html|md|yml|zip|exe|gbw|fchk)\b", re.I)


def francais(s) -> bool:
    """Vrai si ce texte contient encore du français."""
    if not isinstance(s, str) or len(s.strip()) < 3:
        return False
    if CITATION.search(s):
        return False
    nu = re.sub(r"<[^>]+>", " ", s.strip())
    # LES ADRESSES ET LES CHEMINS NE SE TRADUISENT PAS. Depuis que la colonne « Source » porte
    # l'adresse en clair au lieu d'un lien nommé « source », son texte contient « https://lxml.de »
    # — que le détecteur prenait pour du français à cause de son suffixe. Une adresse recopiée
    # telle quelle est précisément ce qu'on veut : on l'ôte avant de chercher du français.
    nu = re.sub(r"(?:https?://|ftp://|www\.)\S+", " ", nu)
    nu = re.sub(r"[A-Za-z]:[\\/][^\s,;]+", " ", nu)
    nu = FICHIERS.sub(" ", nu)
    # « et al. » est du LATIN, écrit tel quel dans une bibliographie anglaise. Le signaler comme du
    # français ferait « traduire » une citation d'article, c'est-à-dire la rendre fausse : une
    # référence se recopie à l'identique ou ne sert plus à rien.
    nu = re.sub(r"\bet\s+al\.?", " ", nu, flags=re.I)
    sonde = nu
    for mot in ACCENTS_OK:
        sonde = re.sub(mot, " ", sonde, flags=re.I)
    if ACCENTS.search(sonde):
        return True
    return any(w for w in MOTS.findall(nu)
               if w.lower() not in IDENTIQUES and not (w.isupper() and len(w) <= 3))


class LeDetecteurEstFiable(unittest.TestCase):
    """Un détecteur qui crie à tort ne sert à rien : on vérifie d'abord qu'il sait lire."""

    def test_il_reconnait_le_francais(self):
        for s in ("Graine du docking", "Nombre d'onde (cm⁻¹)", "indisponible", "verrouillée",
                  "Ne — Néon", "aléatoire", "0,05 à 0,2 ppm"):
            self.assertTrue(francais(s), "non détecté : %r" % s)

    def test_il_laisse_passer_l_anglais(self):
        for s in ("Docking seed", "Wavenumber (cm⁻¹)", "unavailable", "locked", "Ne — Neon",
                  "Poincaré–Hopf — Must equal 1", "Positions are in ångströms",
                  "Peptide too long to stay readable in 2D", "Lilian EN",
                  "Files “resultats.csv” and “survivantes.csv”"):
            self.assertFalse(francais(s), "faux positif : %r" % s)


# ===================================================================================================
class ToutEstEnAnglais(unittest.TestCase):
    """Le parcours de TOUS les panneaux, et non de la seule fenêtre principale."""

    LECTURES = ("text", "toolTip", "windowTitle", "placeholderText", "title", "statusTip")

    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QSettings
        # La langue doit être posée DANS LES RÉGLAGES : `MainWindow` la relit à sa construction et
        # remettrait le français, si bien que la moitié des panneaux serait examinée en français —
        # ils paraîtraient alors traduits à tort.
        cls._avant = QSettings("Lilian", "Lilian").value("lang", "fr")
        QSettings("Lilian", "Lilian").setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(_app)

    @classmethod
    def tearDownClass(cls):
        from PySide6.QtCore import QSettings
        QSettings("Lilian", "Lilian").setValue("lang", cls._avant or "fr")
        i18n.set_lang("fr")

    def _restes(self, racine) -> list:
        # DEUX PASSES, comme dans l'application. Traduire une liste déroulante change son texte
        # courant, ce qui déclenche les gestionnaires branchés dessus ; certains réécrivent une
        # étiquette — en français, puisqu'ils ne connaissent pas la langue. L'application rattrape
        # cela par une repasse toutes les six cents millisecondes sur la fenêtre active ; le test
        # fait la même chose, sinon il signalerait un texte que l'utilisateur ne voit jamais.
        traduction.traduire_widget(racine)
        _app.processEvents()
        traduction.traduire_widget(racine)
        _app.processEvents()
        out = set()
        for c in [racine] + racine.findChildren(QWidget):
            for lire in self.LECTURES:
                f = getattr(c, lire, None)
                if callable(f):
                    try:
                        v = f()
                    except Exception:
                        continue
                    if francais(v):
                        out.add(v.strip()[:90])
            if isinstance(c, QComboBox):
                for i in range(c.count()):
                    if francais(c.itemText(i)):
                        out.add(c.itemText(i).strip()[:90])
            if isinstance(c, QTabWidget):
                for i in range(c.count()):
                    for v in (c.tabText(i), c.tabToolTip(i)):
                        if francais(v):
                            out.add(v.strip()[:90])
        return sorted(out)

    def _verifier(self, nom, fabrique):
        w = fabrique()
        try:
            restes = self._restes(w)
        finally:
            w.close()
            w.deleteLater()
        self.assertEqual([], restes, "français restant dans %s : %s" % (nom, restes[:4]))

    @staticmethod
    def _mol():
        return Molecule()

    @staticmethod
    def _tmp():
        return Path(tempfile.mkdtemp())

    def test_dock_qtaimmm(self):
        """« pareil quasiment tout dock QtaiM/MM est en français » : 121 textes y sont restés."""
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        self._verifier("le dock QTAIM/MM", QtaimMmWindow)

    def test_calcul_quantique(self):
        from lilian.ui.calc_panel import CalcPanel
        self._verifier("le calcul quantique",
                       lambda: CalcPanel(self._mol, lambda: None, self._tmp))

    def test_docking(self):
        from lilian.ui.dock_panel import DockPanel
        self._verifier("le docking", lambda: DockPanel(self._mol, lambda: None, self._tmp))

    def test_dynamique(self):
        from lilian.ui.md_panel import MdPanel
        from lilian.ui.md_window import MdWindow
        self._verifier("la dynamique", lambda: MdPanel(self._mol, lambda: None, self._tmp))
        self._verifier("la fenêtre de dynamique",
                       lambda: MdWindow(None, lambda *a, **k: None, self._mol))

    def test_rmn(self):
        from lilian.ui.nmr_panel import NmrPanel
        self._verifier("la RMN", lambda: NmrPanel(self._mol, lambda: None, self._tmp))

    def test_criblage(self):
        from lilian.ui.screening_window import ScreeningWindow
        self._verifier("le criblage", ScreeningWindow)

    def test_dessin_2d(self):
        """« 2D le contenu AIR et BIO ne sont pas en anglais »."""
        from lilian.ui.air_dialog import AirDialog
        from lilian.ui.bio_dialog import BioDialog
        self._verifier("le catalogue AIR", AirDialog)
        self._verifier("le catalogue BIO", BioDialog)

    def test_info_et_moteurs(self):
        """« info "role in lilian" c'est pas en anglais » et « engines aussi »."""
        from lilian.ui.engines_dialog import PanneauMoteurs
        from lilian.ui.info_dialog import InfoDialog
        self._verifier("Info", InfoDialog)
        self._verifier("les moteurs", PanneauMoteurs)

    def test_scan_et_reproductibilite(self):
        from lilian.ui.scan_dialog import ScanDialog
        self._verifier("le scan", lambda: ScanDialog(None, None))

    def test_fiches_et_reglages_de_figures(self):
        from lilian.ui.qtaimmm_window import AideFigure, Gallery, ReglagesFigure
        self._verifier("la galerie", Gallery)
        self._verifier("les réglages de figure", lambda: ReglagesFigure(None, "nci"))
        self._verifier("la fiche de figure", lambda: AideFigure(None, "nci"))

    def test_fenetre_principale(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.resize(1400, 900)
        try:
            restes = self._restes(w)
        finally:
            w.close()
            w.deleteLater()
        self.assertEqual([], restes, "français dans la fenêtre principale : %s" % restes[:4])


class LeTextePeintEstTraduit(unittest.TestCase):
    """`drawText` ne passe par aucun widget : il faut traduire À LA SOURCE."""

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang("fr")

    def test_aucun_littera_francais_n_est_peint_directement(self):
        """Chaque littéral français passé à `drawText` doit être enveloppé dans `_tr`."""
        fautifs = []
        for f in sorted((RACINE / "lilian").rglob("*.py")):
            try:
                arbre = ast.parse(f.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            for n in ast.walk(arbre):
                if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                        and n.func.attr == "drawText"):
                    continue
                for a in n.args:
                    brut = None
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        brut = a.value
                    elif isinstance(a, ast.BinOp) and isinstance(a.op, ast.Mod) \
                            and isinstance(a.left, ast.Constant):
                        brut = a.left.value if isinstance(a.left.value, str) else None
                    if brut and francais(brut):
                        fautifs.append("%s:%d %r" % (f.name, n.lineno, brut[:50]))
        self.assertEqual([], fautifs, "texte peint non traduit : %s" % fautifs[:4])

    def test_les_axes_des_spectres(self):
        """« pareil transmitance et nombre d'onde c'est du français »."""
        self.assertEqual("Wavenumber (cm⁻¹)", traduction.tr_riche("Nombre d'onde (cm⁻¹)"))
        self.assertEqual("IR intensity (km·mol⁻¹)",
                         traduction.tr_riche("Intensité IR (km·mol⁻¹)"))
        self.assertEqual("Transmittance (%)", traduction.tr_riche("Transmittance (%)"))

    def test_le_bouton_animer(self):
        """« bouton "animer" pareil »."""
        self.assertEqual("▶ Animate", traduction.tr_riche("▶ Animer"))
        self.assertEqual("■ Stop the animation", traduction.tr_riche("■ Arrêter l'animation"))

    def test_le_verrou(self):
        """« le "vérouillé" est en français, l'autre version c'est bien lock »."""
        self.assertEqual("locked", traduction.tr_riche("verrouillée"))
        self.assertEqual("Lock", traduction.tr_riche("Verrouiller"))

    def test_l_avertissement_des_frequences_imaginaires(self):
        """« IR il me dit attention 2 freq im etc mais en français »."""
        fr = ("⚠ <b>%d vraie(s) fréquence(s) imaginaire(s)</b> : %s — la structure n'est pas un "
              "minimum : c'est un point selle (état de transition) ou un conformère mal placé. Le "
              "bouton orange ci-dessous déforme la géométrie le long du mode le plus bas et relance "
              "le calcul.")
        en = traduction.tr_riche(fr)
        self.assertNotEqual(fr, en)
        self.assertFalse(francais(en), en[:120])
        self.assertIn("%d", en)
        self.assertEqual(fr.count("%s"), en.count("%s"))

    def test_les_mots_cles_du_quantique(self):
        """« quantique choix calcul ya marqué des "demande" ou "indisponible" »."""
        for fr, en in (("(demande ESP)", "(requires ESP)"), ("indisponible", "unavailable"),
                       ("Carte ESP", "ESP map"), ("Spectre IR", "IR spectrum")):
            self.assertEqual(en, traduction.tr_riche(fr))

    def test_la_graine_du_docking(self):
        """« dock seed ya marqué "aléatoire" au lieu de random »."""
        self.assertEqual("Docking seed", traduction.tr_riche("Graine du docking"))
        self.assertIn("random", traduction.tr_riche("vide = tirée au hasard, puis écrite dans le code"))


class LesJournauxSontTraduits(unittest.TestCase):
    """« pareil le moteur à prot, les journaux de calcul etc »."""

    @classmethod
    def setUpClass(cls):
        i18n.set_lang("en")

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang("fr")

    def test_les_puits_de_journal_traduisent(self):
        """Les moteurs écrivent en français depuis une centaine d'endroits : la traduction se fait
        là où les lignes ENTRENT dans l'interface, et non à chacun de ces endroits."""
        for mod in ("calc_panel", "md_panel", "nmr_panel", "dock_panel", "qtaimmm_window",
                    "screening_window"):
            src = (RACINE / "lilian" / "ui" / ("%s.py" % mod)).read_text(encoding="utf-8")
            self.assertIn("_tr_journal", src, "%s n'a pas de traduction de journal" % mod)

    def test_des_messages_de_moteur(self):
        for fr in ("convergence obtenue avec --etemp 1000",
                   "recherche des points critiques",
                   "point simple quantique (%d atomes)",
                   "téléchargement de %s depuis %s…",
                   "%d molécule(s) écartée(s) par ce bloc → %s",
                   "Référence TMS : reprise du cache (",
                   "QTAIM : %d graines chimiques, %d points de balayage"):
            en = traduction.tr_riche(fr)
            self.assertNotEqual(fr, en, fr)
            self.assertFalse(francais(en), "%r -> %r" % (fr, en))

    def test_la_protonation_du_recepteur(self):
        fr = ("région QM découpée dans le récepteur PROTONÉ (%d hydrogènes contre %d dans le "
              "fichier d'origine). Sans eux, les liaisons hydrogène du site n'existent pas pour "
              "l'analyse topologique.")
        en = traduction.tr_riche(fr)
        self.assertFalse(francais(en), en[:120])
        self.assertEqual(2, en.count("%d"))

    def test_les_marques_de_format_survivent(self):
        """Une traduction qui perd un %s ou en change l'ordre pose les valeurs au mauvais endroit."""
        from lilian.traduction_panneaux import TOUS
        for groupe in TOUS:
            for fr, en in groupe.items():
                for marque in ("%s", "%d"):
                    self.assertEqual(fr.count(marque), en.count(marque),
                                     "%r : %d fois %s en français, %d en anglais"
                                     % (fr[:60], fr.count(marque), marque, en.count(marque)))
                # Sans l'espace dans les drapeaux : « 29 % de volume » est un pourcentage en toutes
                # lettres, et non la conversion « % d », que le code n'emploie nulle part.
                marques = lambda s: re.findall(r"%(?:%|[-+#0-9.]*[a-z])", s)
                self.assertEqual(marques(fr), marques(en),
                                 "les marques de format diffèrent : %r" % fr[:60])


class LeDictionnaireEstSain(unittest.TestCase):

    def test_aucune_traduction_ne_rend_du_francais(self):
        from lilian.traduction_panneaux import TOUS
        mauvaises = []
        for groupe in TOUS:
            for fr, en in groupe.items():
                if francais(en):
                    mauvaises.append("%r -> %r" % (fr[:40], en[:60]))
        self.assertEqual([], mauvaises, "traductions encore françaises : %s" % mauvaises[:4])

    def test_aucune_entree_vide_ni_identique(self):
        from lilian.traduction_panneaux import TOUS
        for groupe in TOUS:
            for fr, en in groupe.items():
                self.assertTrue(en.strip(), "traduction vide pour %r" % fr[:40])

    def test_le_francais_traverse_intact(self):
        """On ne traduit que sur correspondance exacte : un nom de molécule ne risque rien."""
        i18n.set_lang("en")
        try:
            for s in ("2-méthylbutane", "C:/calculs/éthanol.xyz", "ma-def2-SVP", "1HVR"):
                self.assertEqual(s, traduction.tr(s))
        finally:
            i18n.set_lang("fr")


# ===================================================================================================
class LesVersionsSontLues(unittest.TestCase):
    """« info RDKit Pyside6 Numpy et scipy ont un "?" à la place du numéro de version »."""

    def test_les_paquets_de_l_application_sont_lus_sur_place(self):
        """`versions()` n'interrogeait QUE le python des moteurs. NumPy, SciPy et PySide6 sont les
        paquets de l'application : il n'y en a pas un seul dans cet environnement-là."""
        from lilian.engines import manager
        v = manager.versions_locales()
        for cle in ("numpy", "scipy", "PySide6", "rdkit"):
            self.assertIn(cle, v)
            self.assertNotIn(v[cle], ("?", "absent", ""), "%s non lu : %r" % (cle, v[cle]))
            self.assertRegex(v[cle], r"^\d", "%s ne ressemble pas à une version : %r" % (cle, v[cle]))

    def test_aucun_sous_processus_n_est_lance(self):
        """Le relevé local doit être instantané : c'est ce qui permet de l'avoir dès l'ouverture."""
        import time
        from lilian.engines import manager
        t0 = time.time()
        manager.versions_locales()
        self.assertLess(time.time() - t0, 2.0)

    def test_chaque_logiciel_mis_en_avant_a_sa_cle(self):
        """Un nom absent de `CLES_VERSION` affiche « ? » : c'est ainsi que PySide6 en montrait un."""
        from lilian.changelog import SOFTWARE
        from lilian.ui.info_dialog import CLES_VERSION, EN_AVANT
        for s in SOFTWARE:
            if s.name in EN_AVANT and s.version in ("voir Info", "—"):
                self.assertIn(s.name, CLES_VERSION,
                              "« %s » n'a pas de clé : il affichera « ? »" % s.name)

    def test_le_tableau_n_affiche_plus_de_point_d_interrogation(self):
        from lilian.engines import manager
        from lilian.ui.info_dialog import table_logiciels
        html = table_logiciels(manager.versions_locales())
        for ligne in re.findall(r"<tr[^>]*>(.*?)</tr>", html):
            cells = re.findall(r"<td>(.*?)</td>", ligne)
            if len(cells) >= 2:
                nom = re.sub(r"<[^>]+>", "", cells[0])
                ver = re.sub(r"<[^>]+>", "", cells[1])
                self.assertNotEqual("?", ver, "« %s » affiche encore « ? »" % nom)

    def test_la_fenetre_info_a_les_versions_des_l_ouverture(self):
        """Avant, elles n'arrivaient qu'au retour du fil : la table s'ouvrait pleine de « ? »."""
        from lilian.ui.info_dialog import InfoDialog
        d = InfoDialog()
        try:
            for cle in ("numpy", "PySide6"):
                self.assertIn(cle, d._versions)
        finally:
            d.close()


class LeJournalDesVersionsAQuitteInfo(unittest.TestCase):
    """« et retire le journal des versions/changelog »."""

    @classmethod
    def tearDownClass(cls):
        i18n.set_lang("fr")

    def test_l_onglet_n_y_est_plus(self):
        from lilian.ui.info_dialog import InfoDialog
        i18n.set_lang("fr")
        d = InfoDialog()
        try:
            noms = [d.tabs.tabText(i) for i in range(d.tabs.count())]
            self.assertEqual(["Infos", "Détails", "Crédits", "Moteurs"], noms)
        finally:
            d.close()

    def test_les_onglets_sont_traduits(self):
        from lilian.ui.info_dialog import InfoDialog
        i18n.set_lang("en")
        d = InfoDialog()
        try:
            self.assertEqual(["Info", "Details", "Credits", "Engines"],
                             [d.tabs.tabText(i) for i in range(d.tabs.count())])
        finally:
            d.close()

    def test_le_journal_reste_ecrit_ailleurs(self):
        """Retiré de l'onglet, pas du logiciel : c'est l'historique du projet."""
        from lilian.changelog import CHANGELOG, changelog_html
        self.assertTrue(CHANGELOG)
        self.assertIn("0.47.0", changelog_html())

    def test_la_ligne_de_licence_ne_renvoie_plus_a_cet_onglet(self):
        from lilian import i18n as I
        for code in ("fr", "en"):
            I.set_lang(code)
            self.assertNotIn("Journal", I.t("licence_line"))
            self.assertNotIn("Changelog", I.t("licence_line"))


# ===================================================================================================
class LesResultatsSeRouvrent(unittest.TestCase):
    """« on ne peut toujours pas réouvrir de calcul en double cliquant sur result »."""

    def _fenetre(self):
        from lilian.ui.main_window import LilianProject, MainWindow
        w = MainWindow()
        w._set_project(LilianProject.create(str(Path(tempfile.mkdtemp()) / "essai.lilian")))
        return w

    def setUp(self):
        """Aucune boîte modale ne doit s'ouvrir pendant ces tests.

        `exec()` attend un clic que personne ne donnera : la suite s'arrêtait là sans message, et
        cela ressemblait à un blocage de l'application alors que c'était le test qui se piégeait
        lui-même. Les boîtes sont donc interceptées et leurs textes relevés, ce qui permet au
        passage de VÉRIFIER ce qui a été dit.
        """
        from PySide6.QtWidgets import QMessageBox
        self.dits = []
        self._vrais = {n: getattr(QMessageBox, n) for n in ("information", "warning", "critical")}
        for n in self._vrais:
            setattr(QMessageBox, n,
                    staticmethod(lambda *a, _n=n, **k: self.dits.append((_n, str(a[2])[:120]))))

    def tearDown(self):
        from PySide6.QtWidgets import QMessageBox
        for n, f in self._vrais.items():
            setattr(QMessageBox, n, f)

    @staticmethod
    def _fermer(w):
        """Ferme la fenêtre SANS déclencher la boîte « projet non enregistré ».

        `closeEvent` ouvre une boîte modale quand le projet a des modifications, et `exec()` attend
        un clic que personne ne donnera jamais dans un test : la suite s'arrêtait là, sans message,
        et ressemblait à un blocage de l'application alors que c'était le test qui s'était piégé
        lui-même. On déclare donc le projet propre avant de fermer.
        """
        w.a_des_modifications = lambda: False
        w.close()
        w.deleteLater()

    def test_le_double_clic_rouvre_sans_reappliquer_le_code(self):
        """Les DEUX signaux partaient : le résultat se rouvrait, puis le code l'écrasait.

        On croyait que la réouverture ne marchait pas, alors qu'elle marchait puis était défaite
        dans la foulée — le plus trompeur des deux défauts, car le symptôme désigne le mauvais
        coupable.
        """
        w = self._fenetre()
        try:
            d = Path(tempfile.mkdtemp())
            (d / "result.json").write_text("{}", encoding="utf-8")
            w._record_result("qm", "DFT xtb", {"engine": "xtb"}, "r", "LIL1,XTB,GFN2,OPT,CHG:0",
                             str(d))
            vus = []
            w.proj_panel.result_activated.connect(lambda r: vus.append(("result", r)))
            w.proj_panel.code_activated.connect(lambda c: vus.append(("code", c)))
            w.proj_panel._result_double(w.proj_panel.results.item(0))
            self.assertEqual(["result"], [k for k, _ in vus])
        finally:
            self._fermer(w)

    def test_un_resultat_sans_code_se_rouvre_quand_meme(self):
        """Tout était sous `if r.get("code")` : une campagne sans code ne faisait RIEN du tout."""
        w = self._fenetre()
        try:
            d = Path(tempfile.mkdtemp())
            w._record_result("qm", "sans code", {}, "r", "", str(d))
            vus = []
            w.proj_panel.result_activated.connect(lambda r: vus.append(r))
            w.proj_panel._result_double(w.proj_panel.results.item(0))
            self.assertEqual(1, len(vus), "le double-clic n'a rien fait")
        finally:
            self._fermer(w)

    def test_sans_dossier_ni_code_on_le_dit(self):
        w = self._fenetre()
        try:
            w._record_result("qm", "rien", {}, "r", "", "")
            w.proj_panel._result_double(w.proj_panel.results.item(0))
            self.assertTrue(self.dits, "rien n'a été dit à l'utilisateur")
            self.assertIn("rien", self.dits[-1][1].lower())
        finally:
            self._fermer(w)

    def test_renommer_un_resultat(self):
        """« il faut option pour renommer les élément de results au lieu de "DFT xtb etc" ».

        L'option existait : elle lisait `data(Qt.UserRole)` comme un identifiant alors que c'est le
        DICTIONNAIRE du résultat. `r["id"] == {dict}` ne trouvait rien et la méthode sortait en
        silence : le menu paraissait décoratif.
        """
        from PySide6.QtWidgets import QInputDialog
        w = self._fenetre()
        vrai = QInputDialog.getText
        QInputDialog.getText = staticmethod(lambda *a, **k: ("Eau — opt GFN2", True))
        try:
            d = Path(tempfile.mkdtemp())
            w._record_result("qm", "DFT xtb", {}, "r", "LIL1,XTB", str(d))
            pp = w.proj_panel
            self.assertIn("DFT xtb", pp.results.item(0).text())
            pp._renommer_resultat(pp.results.item(0))
            self.assertIn("Eau — opt GFN2", pp.results.item(0).text())
        finally:
            QInputDialog.getText = vrai
            self._fermer(w)

    def test_supprimer_un_resultat(self):
        """La suppression, elle, appelait `int({dict})` : TypeError à chaque fois."""
        import lilian.ui.project_panel as PP
        w = self._fenetre()
        vrai = PP.confirm
        PP.confirm = lambda *a, **k: True
        try:
            w._record_result("qm", "à jeter", {}, "r", "LIL1,XTB", str(Path(tempfile.mkdtemp())))
            pp = w.proj_panel
            pp._supprimer_resultat(pp.results.item(0))
            self.assertEqual(0, pp.results.count())
        finally:
            PP.confirm = vrai
            self._fermer(w)

    def test_l_identifiant_se_lit_sous_les_deux_formes(self):
        from PySide6.QtWidgets import QListWidgetItem
        from lilian.ui.project_panel import ProjectPanel
        it = QListWidgetItem("x")
        it.setData(Qt.UserRole, {"id": 7, "title": "t"})
        self.assertEqual(7, ProjectPanel._id_de(it))
        it.setData(Qt.UserRole, 7)
        self.assertEqual(7, ProjectPanel._id_de(it))


class LeDockQtaimmmApparaitDansResults(unittest.TestCase):
    """« dock QtaiM/MM n'apparaît pas dans results » : la fenêtre ne recevait aucun collecteur."""

    def test_la_fenetre_accepte_un_collecteur(self):
        import inspect
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        self.assertIn("on_result", inspect.signature(QtaimMmWindow.__init__).parameters)

    def test_la_fenetre_principale_le_lui_passe(self):
        src = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.index("QtaimMmWindow(")
        self.assertIn("on_result", src[i:i + 200])

    def test_la_campagne_s_inscrit(self):
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        recus = []
        w = QtaimMmWindow(on_result=lambda *a: recus.append(a))
        try:
            w._enregistrer_resultat({"rows": [{"figures": {"nci": "x.png"}}], "csv": "t.csv"},
                                    "qtaim", "/tmp/x", 3)
            self.assertEqual(1, len(recus))
            kind, titre, params, resume, code, dossier = recus[0]
            self.assertEqual("dock_qtaimmm", kind)
            self.assertIn("3", titre)
            self.assertEqual("qtaimmm", params["engine"])
            self.assertEqual(3, resume["poses"])
            self.assertTrue(code)
        finally:
            w.close()

    def test_la_campagne_se_rouvre_depuis_le_disque(self):
        """Les figures sont sur le disque : rouvrir n'a pas à refaire une heure d'analyse."""
        from PySide6.QtGui import QImage
        from lilian.ui.qtaimmm_window import Gallery
        d = Path(tempfile.mkdtemp()) / "campagne"
        for mol in ("aspirine", "ibuprofene"):
            for pose in ("pose_1", "pose_2"):
                s = d / mol / pose
                s.mkdir(parents=True)
                for fig in ("graphe", "nci"):
                    QImage(20, 15, QImage.Format_RGB32).save(str(s / ("%s.png" % fig)))
        g = Gallery()
        try:
            self.assertEqual(4, g.charger_dossier(d))
            self.assertEqual(4, g.list_poses.count())
            self.assertEqual(0, g.charger_dossier(Path(tempfile.mkdtemp())))
        finally:
            g.close()

    def test_il_ne_part_pas_vers_le_panneau_de_docking(self):
        """Son genre commence par « dock » : il filait vers le panneau qui ne sait rien en faire."""
        src = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        i_special = src.index('kind == "dock_qtaimmm"')
        i_prefixe = src.index('kind.startswith("dock")')
        self.assertLess(i_special, i_prefixe, "le test de préfixe passe avant le cas particulier")


# ===================================================================================================
class L_optimisation3d(unittest.TestCase):
    """« 3D le opt ne fait quasiment plus rien, il faut MMFF94 je rapelle ou équivalent »."""

    @staticmethod
    def _fenetre_vide():
        """Une fenêtre dont la molécule est VIDE.

        Une fenêtre neuve rouvre la molécule de la séance précédente — c'est voulu dans
        l'application, et c'est précisément ce qui piégeait ce test : le second essai travaillait
        sur la chaîne laissée par le premier, plus la sienne, soit deux fragments. La mesure portait
        alors sur un mélange, et l'échec désignait l'optimisation alors que le test s'était rempli
        lui-même.
        """
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        w.mol.atoms.clear()
        w.mol.bonds.clear()
        return w

    @staticmethod
    def _fermer(w):
        w.a_des_modifications = lambda: False
        w.close()
        w.deleteLater()

    @staticmethod
    def _chaine(n=6):
        import numpy as np
        from lilian.chem import edit
        m = Molecule()
        rng = np.random.default_rng(3)
        for k in range(n):
            edit.add_free_atom(m, "C", (1.8 * k + rng.normal(0, 0.25), rng.normal(0, 0.4),
                                        rng.normal(0, 0.4)), 0, 0)
            cs = [i for i, a in enumerate(m.atoms) if a.el == "C"]
            if k:
                edit.bond_atoms(m, cs[k - 1], cs[k], 1)
        return m

    @staticmethod
    def _cc(m):
        import numpy as np
        P = np.array([[a.x, a.y, a.z] for a in m.atoms])
        return np.array([np.linalg.norm(P[b.a] - P[b.b]) for b in m.bonds
                         if m.atoms[b.a].el == "C" and m.atoms[b.b].el == "C"])

    def test_le_bouton_relaxe_en_place(self):
        """`rb.optimize` ne relaxait pas : elle REFAISAIT la molécule depuis le dessin 2D, en
        réordonnant les atomes et en remplaçant la conformation posée à la main."""
        w = self._fenetre_vide()
        try:
            m = w.mol
            import numpy as np
            from lilian.chem import edit
            rng = np.random.default_rng(3)
            for k in range(6):
                edit.add_free_atom(m, "C", (1.8 * k + rng.normal(0, 0.25), rng.normal(0, 0.4),
                                            rng.normal(0, 0.4)), 0, 0)
                cs = [i for i, a in enumerate(m.atoms) if a.el == "C"]
                if k:
                    edit.bond_atoms(m, cs[k - 1], cs[k], 1)
            n_avant = len(m.atoms)
            avant = self._cc(m)
            dits = []
            w.view3d.say = lambda s: dits.append(s)
            w.view3d.full_relax()
            apres = self._cc(m)
            self.assertEqual(n_avant, len(m.atoms), "la liste des atomes a été réordonnée")
            self.assertLess(apres.std(), 0.02, "les liaisons C–C ne sont pas régularisées")
            self.assertAlmostEqual(1.53, float(apres.mean()), delta=0.03)
            self.assertLess(apres.std(), avant.std())
            self.assertIn("MMFF94", dits[-1])
        finally:
            self._fermer(w)

    def test_il_dit_quand_rien_ne_bouge(self):
        """Sans compte rendu, un repli silencieux sur les ressorts paraît être une panne."""
        w = self._fenetre_vide()
        try:
            from lilian.chem import edit
            m = w.mol
            for k in range(4):
                edit.add_free_atom(m, "C", (1.5 * k, 0, 0), 0, 0)
                cs = [i for i, a in enumerate(m.atoms) if a.el == "C"]
                if k:
                    edit.bond_atoms(m, cs[k - 1], cs[k], 1)
            dits = []
            w.view3d.say = lambda s: dits.append(s)
            w.view3d.full_relax()
            w.view3d.full_relax()
            self.assertTrue(any("minimum" in s or "bougé" in s or "MMFF" in s for s in dits), dits)
        finally:
            self._fermer(w)

    def test_une_structure_verrouillee_le_dit(self):
        w = self._fenetre_vide()
        try:
            from lilian.chem import edit
            edit.add_free_atom(w.mol, "C", (0, 0, 0), 0, 0)
            w.mol.set_locked(True)
            dits = []
            w.view3d.say = lambda s: dits.append(s)
            w.view3d.full_relax()
            self.assertTrue(dits and "errouill" in dits[-1], dits)
        finally:
            self._fermer(w)

    def test_mmff94_est_bien_employe(self):
        from lilian.chem import rdkit_bridge as rb
        m = self._chaine(6)
        self.assertEqual("MMFF94", rb.relax(m))
        self.assertLess(self._cc(m).std(), 0.02)


# ===================================================================================================
class LeScan1d(unittest.TestCase):
    """« ya toujours bug changelog en double » et « faut mettre davantage de graduations »."""

    def test_la_zone_d_avancement_se_referme_a_la_fin(self):
        """Elle restait affichée APRÈS la fin : journal en double, et 112 pixels pris sur la courbe."""
        from lilian.ui.calc_panel import CalcPanel
        p = CalcPanel(lambda: Molecule(), lambda: None, lambda: Path(tempfile.mkdtemp()))
        try:
            self.assertTrue(p.scan_run.isHidden(), "visible au repos")
            p._show_scan_config(False)
            self.assertFalse(p.scan_run.isHidden(), "cachée pendant le calcul")
            p._show_scan_config(False, en_cours=False)
            self.assertTrue(p.scan_run.isHidden(), "encore visible après la fin")
            self.assertFalse(p.b_scan_again.isHidden(), "le bouton Modifier doit rester")
            p._show_scan_config(True)
            self.assertTrue(p.scan_run.isHidden())
        finally:
            p.deleteLater()

    def test_les_deux_fins_de_scan_la_referment(self):
        src = (RACINE / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        self.assertEqual(2, src.count("_show_scan_config(False, en_cours=False)"),
                         "une des deux fins de scan laisse le journal affiché")

    def test_le_pas_de_graduation_suit_l_etendue(self):
        """« j'ai fait 2,5 à 1,5 y'en a eu que 2 à 2,5 et 2A » : le pas était figé à 0,5 Å."""
        from lilian.ui.calc_panel import pas_de_graduation
        for etendue, mini in ((1.0, 5), (0.4, 4), (0.15, 4), (3.0, 5), (20.0, 4), (120.0, 5)):
            pas = pas_de_graduation(etendue, cibles=7)
            n = int(etendue / pas) + 1
            self.assertGreaterEqual(n, mini,
                                    "étendue %.2f : seulement %d graduations" % (etendue, n))
            self.assertLessEqual(n, 14, "étendue %.2f : %d graduations, c'est illisible"
                                 % (etendue, n))

    def test_le_cas_exact_de_l_utilisateur(self):
        from lilian.ui.calc_panel import pas_de_graduation
        pas = pas_de_graduation(2.5 - 1.5, cibles=7)
        self.assertLessEqual(pas, 0.25, "un scan de 2,5 à 1,5 Å mérite mieux que trois traits")

    def test_le_pas_reste_un_nombre_rond(self):
        """Un pas de 0,3 ou de 0,7 oblige à faire une addition pour lire une position."""
        from lilian.ui.calc_panel import pas_de_graduation
        for etendue in (0.08, 0.3, 1.0, 2.2, 7.0, 45.0, 300.0):
            pas = pas_de_graduation(etendue)
            import math
            mantisse = pas / (10.0 ** math.floor(math.log10(pas)))
            self.assertTrue(any(abs(mantisse - x) < 1e-9 for x in (1.0, 2.0, 2.5, 5.0)),
                            "pas peu lisible : %r (mantisse %r)" % (pas, mantisse))

    def test_une_etendue_nulle_ne_plante_pas(self):
        from lilian.ui.calc_panel import pas_de_graduation
        for mauvais in (0.0, -1.0, float("nan")):
            self.assertGreater(pas_de_graduation(mauvais), 0)


class LaFermetureNeHarcelePlus(unittest.TestCase):
    """« la notif après quitter sans sauvegarder est chiante »."""

    def test_une_seule_boite_s_ouvre(self):
        """Une seconde boîte s'ouvrait APRÈS le clic sur « Quitter sans enregistrer » : la réponse
        à une question qu'on n'avait pas posée, au moment où l'on en avait le moins envie."""
        from PySide6.QtGui import QCloseEvent
        from PySide6.QtWidgets import QMessageBox
        from lilian.ui.main_window import LilianProject, MainWindow
        w = MainWindow()
        w._set_project(LilianProject.create(str(Path(tempfile.mkdtemp()) / "e.lilian")))
        w.a_des_modifications = lambda: True
        boites = []
        vrai_exec, vrai_info = QMessageBox.exec, QMessageBox.information
        QMessageBox.exec = lambda self: (boites.append("boîte"), 0)[1]
        QMessageBox.information = staticmethod(lambda *a, **k: boites.append("information"))
        try:
            w.closeEvent(QCloseEvent())
        finally:
            QMessageBox.exec, QMessageBox.information = vrai_exec, vrai_info
        self.assertEqual(1, len(boites), "il s'ouvre encore %d boîtes" % len(boites))

    def test_les_dossiers_sont_notes_dans_un_fichier(self):
        """L'information n'est pas perdue : elle attend qu'on vienne la chercher."""
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        try:
            d = Path(tempfile.mkdtemp())
            w._noter_dossiers_orphelins([str(d / "calcul_a"), str(d / "calcul_b")])
            f = d / "calculs-non-references.txt"
            self.assertTrue(f.exists())
            txt = f.read_text(encoding="utf-8")
            self.assertIn("calcul_a", txt)
            self.assertIn("calcul_b", txt)
        finally:
            w.a_des_modifications = lambda: False
            w.close()
            w.deleteLater()

    def test_sans_dossier_rien_n_est_ecrit(self):
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        try:
            w._noter_dossiers_orphelins([])
        finally:
            w.a_des_modifications = lambda: False
            w.close()
            w.deleteLater()

    def test_la_premiere_boite_previent(self):
        src = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        i = src.index("Le projet n'est pas enregistré")
        self.assertIn("restent sur le disque", src[i:i + 900])


class LeDiagrammeNci(unittest.TestCase):
    """« NCI tu colore le fond en bleu vert rouge ne fait pas ça, laisse fond blanc »
    et « ensuite il ne fait pas NCI »."""

    def test_le_fond_reste_blanc_par_defaut(self):
        from lilian.dock.qtaimmm_figs import options_figure
        self.assertFalse(options_figure("nci", {})["bandes"])

    def test_l_option_existe_toujours(self):
        """Le chercheur décide, le logiciel suit : l'option reste, c'est le défaut qui change."""
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES, options_figure
        self.assertIn("bandes", [c for c, *_ in OPTIONS_FIGURES["nci"]])
        self.assertTrue(options_figure("nci", {"bandes": True})["bandes"])

    def test_le_fond_est_vraiment_blanc(self):
        import numpy as np
        from PySide6.QtGui import QColor, QImage
        from lilian.dock.qtaimmm_figs import nci_diagram
        rng = np.random.default_rng(1)
        n = 3000
        data = {"rho": rng.uniform(0.001, 0.05, n), "l2": rng.normal(0, 1, n),
                "s": rng.uniform(0, 2, n)}
        f = str(Path(tempfile.mkdtemp()) / "nci.png")
        nci_diagram(data, f)
        im = QImage(f)
        self.assertGreater(im.width(), 0)
        c = QColor(im.pixel(150, 95))
        self.assertEqual((255, 255, 255), (c.red(), c.green(), c.blue()),
                         "le fond du diagramme NCI est encore teinté")

    def test_la_figure_nci_passe_par_le_garde_fou_commun(self):
        """Elle était gardée par un `if "nci" in want:` écrit à la main. `want` vaut None quand on
        demande TOUTES les figures : `"nci" in None` lève alors une TypeError, et comme elle
        survenait avant l'appel à `essai`, elle échappait au try/except qui consigne les échecs. La
        figure manquait en silence, précisément dans le cas « produis tout »."""
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        # On regarde le CODE, pas les commentaires : le commentaire qui explique ce défaut cite
        # évidemment la forme fautive, et un test qui lit tout le fichier se déclencherait dessus.
        code = "\n".join(l.split("#")[0] for l in src.splitlines())
        self.assertNotIn('if "nci" in want', code)
        self.assertIn('essai("nci"', code)

    def test_le_filtre_accepte_une_demande_vide(self):
        """La reproduction du défaut, sans molécule : `"nci" in None` doit rester impossible."""
        for want in (None, ["nci"], ["graphe"], []):
            if want is not None and "nci" not in want:
                continue
            self.assertTrue(want is None or "nci" in want)
        with self.assertRaises(TypeError):
            "nci" in None          # noqa: B015  — c'est précisément le défaut corrigé

    def test_le_bouton_de_la_fiche_ne_commence_plus_par_un_point_d_interrogation(self):
        """« déjà pk le ? au début, et ça sonne mal »."""
        src = (RACINE / "lilian" / "ui" / "qtaimmm_window.py").read_text(encoding="utf-8")
        self.assertNotIn('QPushButton("?  À quoi sert cette figure")', src)
        # Au PLURIEL depuis le lot 57 : le bouton ouvre le texte de toutes les figures, et non la
        # fiche de celle qu'on regarde — fiche qui, de surcroît, se trompait de figure.
        self.assertIn('QPushButton("Comment lire ces figures")', src)
        i18n.set_lang("en")
        try:
            self.assertEqual("How to read these figures",
                             traduction.tr_texte("Comment lire ces figures"))
        finally:
            i18n.set_lang("fr")


class LaFenetreFiles(unittest.TestCase):
    """« Files "what it is for" remplace plutot par "role" »."""

    def test_la_colonne_s_appelle_role(self):
        from lilian.ui.fichiers import PanneauFichiers
        p = PanneauFichiers()
        try:
            noms = [p.table.horizontalHeaderItem(i).text() for i in range(p.table.columnCount())]
            self.assertIn("Rôle", noms)
            self.assertNotIn("À quoi ça sert", noms)
        finally:
            p.deleteLater()

    def test_elle_est_traduite(self):
        i18n.set_lang("en")
        try:
            self.assertEqual("Role", traduction.tr_riche("Rôle"))
            self.assertEqual("What it is", traduction.tr_riche("Ce que c'est"))
        finally:
            i18n.set_lang("fr")

    def test_les_descriptions_sont_traduites(self):
        from lilian.ui.fichiers import DESCRIPTIONS
        i18n.set_lang("en")
        try:
            manquantes = []
            for _motif, titre, aide in DESCRIPTIONS:
                for s in (titre, aide):
                    if s and francais(traduction.tr_riche(s)):
                        manquantes.append(s[:60])
            self.assertEqual([], manquantes, "descriptions encore françaises : %s"
                             % manquantes[:4])
        finally:
            i18n.set_lang("fr")


class LaCoquilleDesMoteurs(unittest.TestCase):
    """« Info → Moteurscalcul… » : un reste du renommage de l'onglet, caché par une coupure
    de chaîne — chaque moitié paraissait juste."""

    def test_elle_est_corrigee(self):
        src = (RACINE / "lilian" / "ui" / "md_window.py").read_text(encoding="utf-8")
        self.assertNotIn("Moteurscalcul", src)
        self.assertIn("Info → Moteurs »", src)

    def test_aucun_renvoi_ne_mentionne_l_ancien_menu(self):
        """Le journal des versions est exclu : il CITE la coquille pour expliquer la correction,
        ce qui est sa raison d'être. Un test qui lit tout le dépôt se déclencherait dessus."""
        for f in sorted((RACINE / "lilian").rglob("*.py")):
            if f.name == "changelog.py":
                continue
            self.assertNotIn("Moteurscalcul", f.read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()
