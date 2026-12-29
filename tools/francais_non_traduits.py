"""Textes français destinés à l'utilisateur et absents des tables de traduction.

Le détecteur précédent cherchait les gabarits formatés avant traduction. Celui-ci cherche l'autre
façon de passer entre les mailles : un texte qui ne traverse AUCUN point de traduction. Les
messages de progression en sont le cas type — ils ne sont ni posés dans un widget, ni écrits au
journal, donc ni le balayage d'interface ni le traducteur du journal ne les voient.
"""
import ast
import importlib
import pathlib
import re
import sys

sys.path.insert(0, "/home/claude/src")
RACINE = pathlib.Path("/home/claude/src/lilian")
# ---- CE QUI TRAHIT UN TEXTE FRANÇAIS.
#
# La liste de mots ne suffisait pas : « colonne « calculer » : » n'en contient aucun et n'était donc
# pas signalé, alors qu'il s'affiche tel quel dans une interface anglaise. On ajoute deux marques
# qui ne trompent pas, et qui n'exigent aucun vocabulaire : les guillemets français « » (jamais
# employés en anglais), et les lettres accentuées. Un texte anglais n'en porte pas ; un texte
# français en porte presque toujours au moins une des trois.
FR = re.compile(r"\b(?:le|la|les|des|une|un|du|au|aux|est|sont|été|être|avec|sans|pour|dans|sur|"
                r"par|pas|plus|moins|très|déjà|encore|toujours|jamais|cette|cet|ces|son|sa|ses|"
                r"leur|calcul|calculs|calculer|colonne|colonnes|filtrer|choisir|afficher|tout|"
                r"rien|aucun|aucune|chaque|selon|entre|vers|depuis|avant|après|quand|si|mais|ou|"
                r"fichier|fichiers|erreur|échec|niveau|image|images|distance|"
                r"énergie|atome|atomes|molécule|géométrie|résultat|résultats|dossier|point|points|"
                r"ligand|protéine|poche|correct|faux|préalable|simple|charges|terminé|annulé|"
                r"optimisation|fréquences|orbitales|préparation|lecture|écriture|analyse)\b"
                r"|[«»]|[àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ]",
                re.IGNORECASE)
# Appels dont l'argument texte finit sous les yeux de l'utilisateur.
VISIBLES = {"progress", "log", "say", "setText", "setToolTip", "setTitle", "setWindowTitle",
            "setStatusTip", "setPlaceholderText", "addItem", "warning", "information",
            "critical", "question", "showMessage",
            # Méthodes dont le texte n'est pas le premier argument.
            "addTab", "insertTab", "setTabText", "setTabToolTip", "addButton", "addAction",
            "setItemText", "insertItem", "addItems", "setHeaderLabels", "setHorizontalHeaderLabels",
            "setLabelText", "setSectionText", "setWhatsThis", "setPrefix", "setSuffix",
            "setInformativeText", "setDetailedText", "appendPlainText", "setHtml", "setPlainText"}

# ---- LES CONSTRUCTEURS DE WIDGETS COMPTENT AUTANT QUE LES SETTERS.
#
# C'EST LA FUITE QUI FAISAIT REVENIR LE PROBLÈME À CHAQUE VERSION. Ce détecteur ne regardait que
# les appels de la liste ci-dessus — tous des setters. Or la moitié des textes d'une interface Qt
# n'est jamais passée à un setter : elle est donnée au CONSTRUCTEUR, « QLabel("Coche une grandeur
# pour la calculer…") », et c'est fini. Ces chaînes-là n'ont donc jamais été signalées, de sorte
# qu'on corrigeait consciencieusement ce que le détecteur montrait pendant qu'une page entière de
# français restait invisible à la mesure. Le traducteur, lui, les voit : il parcourt les widgets
# quand ils s'affichent. Il leur manquait seulement une entrée de table, que personne ne
# réclamait.
CONSTRUCTEURS = {"QLabel", "QPushButton", "QCheckBox", "QRadioButton", "QGroupBox", "QToolButton",
                 "QAction", "QCommandLinkButton", "QMenu", "QToolBox", "QDockWidget",
                 "QTreeWidgetItem", "QTableWidgetItem", "QListWidgetItem", "QMessageBox",
                 "BoutonEtroit", "QInputDialog", "QProgressDialog", "QErrorMessage"}
TRADUCTEURS = {"_tr", "tr_texte", "_tr_journal", "t", "traduire", "tr"}

tables = {}
# LE TRADUCTEUR NE REND L'ANGLAIS QUE SI LA LANGUE EST L'ANGLAIS.
#
# Sans cette ligne, `tr_texte` rend sa propre entrée pour TOUTE chaîne, et le détecteur conclut
# que rien n'est traduit : 1740 signalements au lieu de 97, c'est-à-dire aucun signalement
# utilisable. Un outil de mesure doit d'abord être dans l'état qu'il prétend mesurer.
import lilian.i18n as _i18n
_i18n.set_lang("en")
import lilian.traduction as TR
tables.update(TR.FR_EN)
for mod in ("traduction_panneaux", "traduction_moteurs", "traduction_md", "traduction_qtaim",
            "traduction_repro"):
    try:
        m = importlib.import_module("lilian." + mod)
        for nom in dir(m):
            v = getattr(m, nom)
            if isinstance(v, dict) and len(v) > 3:
                tables.update(v)
    except Exception:
        pass
try:
    tables.update(getattr(TR, "MORCEAUX", {}))
except Exception:
    pass


def litteral(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
        return litteral(n.left)
    return None


def enveloppe_traduite(n):
    return (isinstance(n, ast.Call)
            and ((isinstance(n.func, ast.Name) and n.func.id in TRADUCTEURS)
                 or (isinstance(n.func, ast.Attribute) and n.func.attr in TRADUCTEURS)))


# ---- LES LITTÉRAUX RANGÉS DANS UNE STRUCTURE DE DONNÉES.
#
# C'EST LA CINQUIÈME VOIE DE FUITE, ET LA DERNIÈRE QUI RESTAIT OUVERTE. Les quatre précédentes
# concernaient des textes passés à un appel : un setter, un constructeur, un gabarit formaté. Ici
# il n'y a aucun appel à inspecter. Le texte est écrit dans un tuple —
#
#     for txt, col, val in (("tout", 0, True), ("rien", 0, False)):
#         b = QPushButton(txt)
#
# — et c'est une VARIABLE qui arrive au constructeur. Aucune inspection d'appel ne peut voir
# « tout » : au moment où le détecteur regarde l'argument, il n'y a plus qu'un nom. Deux boutons
# sont ainsi restés en français sous les yeux de tous, à côté de textes consciencieusement
# traduits, pendant que le détecteur annonçait zéro.
#
# La seule règle qui les attrape ne regarde plus COMMENT le texte voyage, mais CE QU'IL EST : dans
# un module d'interface, toute chaîne française doit avoir sa traduction, où qu'elle soit écrite.
# On accepte la contrepartie — quelques chaînes signalées qui ne s'affichent jamais — parce qu'une
# entrée de table inutile ne coûte rien, alors qu'un bouton français coûte la confiance dans tout
# le reste de la page.
#
# DEUX FAMILLES SONT EXCLUES, et pour des raisons opposées :
#   — les modules de texte français qui ont leur jumeau anglais (details.py ↔ details_en.py) : ils
#     ne servent QUE quand la langue est le français, et les signaler reviendrait à demander la
#     traduction d'une traduction ;
#   — ce qui n'est pas de la langue : un programme de carte graphique, une feuille de style. Ces
#     chaînes contiennent « sur », « pas » ou un accent par accident.
UI = RACINE / "ui"
SANS_LANGUE = ("gl_Position", "uniform ", "varying ", "attribute ", "QPushButton#", "font-family:",
               "background:", "border-radius:", "#version ", "precision ")


def _jumeau_anglais(f):
    """Ce module porte-t-il sa propre version anglaise ?

    Deux formes, et il faut les deux : un module jumeau (`details.py` ↔ `details_en.py`), et un
    module qui garde les deux langues côte à côte sous deux fonctions (`verification_html` et
    `verification_html_en`). Ne reconnaître que la première faisait signaler cinquante-cinq
    paragraphes français qui sont la VERSION FRANÇAISE d'un texte déjà traduit — on aurait demandé
    la traduction d'une traduction, et noyé les vraies fuites sous elle.
    """
    if f.name.endswith("_en.py") or (f.parent / (f.stem + "_en.py")).exists():
        return True
    try:
        arbre = ast.parse(f.read_text(encoding="utf-8"))
    except SyntaxError:
        return False
    return any(isinstance(nd, (ast.FunctionDef, ast.AsyncFunctionDef)) and nd.name.endswith("_en")
               for nd in ast.walk(arbre))


def _cles_anglaises():
    """Les clés de tous les dictionnaires anglais du projet (`*_EN` dans un module `*_en.py`).

    Un texte français peut avoir sa traduction AILLEURS QUE DANS UNE TABLE : les fiches des figures
    QTAIM vivent en français dans `qtaimmm_window.py` et en anglais dans `aide_figures_en.py`, et
    c'est `i18n.lang()` qui choisit. Les signaler reviendrait à réclamer la traduction d'un texte
    déjà traduit — et le détecteur ne sert plus à rien dès qu'il crie au loup.
    """
    jeux = []
    for f in sorted(UI.rglob("*_en.py")):
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for nd in ast.walk(arbre):
            if not isinstance(nd, ast.Dict):
                continue
            cles = {k.value for k in nd.keys
                    if isinstance(k, ast.Constant) and isinstance(k.value, str)}
            if len(cles) >= 3:
                jeux.append(cles)
    return jeux


CLES_ANGLAISES = None


def _a_son_jumeau(cles):
    """Ce dictionnaire est-il la version française d'un dictionnaire anglais connu ?"""
    global CLES_ANGLAISES
    if CLES_ANGLAISES is None:
        CLES_ANGLAISES = _cles_anglaises()
    if len(cles) < 3:
        return False
    for jeu in CLES_ANGLAISES:
        communes = len(cles & jeu)
        if communes >= 3 and communes >= 0.8 * len(cles):
            return True
    return False


def _textes_a_jumeau(arbre):
    """Les chaînes qui vivent dans un dictionnaire ayant sa version anglaise ailleurs."""
    couverts = set()
    for nd in ast.walk(arbre):
        if not isinstance(nd, ast.Dict):
            continue
        cles = {k.value for k in nd.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        if not _a_son_jumeau(cles):
            continue
        for v in nd.values:
            for sous in ast.walk(v):
                if isinstance(sous, ast.Constant) and isinstance(sous.value, str):
                    couverts.add(sous.value)
    return couverts


def _docstrings(arbre):
    vus = set()
    for nd in ast.walk(arbre):
        if isinstance(nd, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            d = ast.get_docstring(nd, clean=False)
            if d:
                vus.add(d)
    return vus


# Un texte est anglais s'il porte un mot-outil anglais SANS accent français : « the », « with »…
ANGLAIS = re.compile(r"\b(?:the|and|with|this|that|from|for|are|is|of|to|in|on)\b", re.IGNORECASE)
# Marques qui ne trompent pas, même sur un mot seul : accents et guillemets français.
ACCENT = re.compile(r"[«»]|[àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ]")
# Mots français SANS équivalent anglais identique : on peut les signaler même isolés, là où
# « image », « distance » ou « point » seraient ambigus.
FR_SUR = re.compile(r"\b(?:le|la|les|des|une|du|aux|est|sont|avec|sans|pour|dans|sur|par|pas|"
                    r"cette|cet|ces|son|ses|leur|tout|tous|toute|toutes|rien|aucun|aucune|chaque|"
                    r"selon|vers|fermer|annuler|ouvrir|enregistrer|lancer|choisir|afficher|"
                    r"filtrer|calculer|colonne|colonnes|masquer|copier|ajouter|retirer|lire)\b",
                    re.IGNORECASE)


def _deja_traduit(s):
    """Le traducteur sait-il DÉJÀ rendre cette chaîne ? C'est le seul critère qui vaille.

    Chercher la chaîne dans les tables passe à côté des gabarits — « %d images » est traduit par
    reconnaissance de motif sans figurer nulle part tel quel. On interroge donc le traducteur
    lui-même plutôt que sa matière première.
    """
    try:
        return TR.tr_texte(s) != s or TR.tr_riche(s) != s
    except Exception:
        return False


def litteraux_perdus():
    """Chaînes françaises d'un module d'interface que le traducteur laisse telles quelles."""
    perdus = []
    for f in sorted(UI.rglob("*.py")):
        if "traduction" in f.name or _jumeau_anglais(f):
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        docs = _docstrings(arbre) | _textes_a_jumeau(arbre)
        for nd in ast.walk(arbre):
            if not (isinstance(nd, ast.Constant) and isinstance(nd.value, str)):
                continue
            s = nd.value
            if s in docs or len(s.strip()) < 2:
                continue
            if any(m in s for m in SANS_LANGUE):
                continue
            if not (ACCENT.search(s) or FR_SUR.search(s)):
                continue
            if ANGLAIS.search(s) and not ACCENT.search(s):
                continue
            if _deja_traduit(s):
                continue
            perdus.append((f.relative_to(RACINE.parent), nd.lineno, "littéral", s))
    return perdus


trouves = []
for f in sorted(RACINE.rglob("*.py")):
    if "traduction" in f.name or f.name == "changelog.py":
        continue
    texte = f.read_text(encoding="utf-8")
    sources = [(texte, 0)]
    for marque in ("WORKER = ", "PROGRAMME = ", "SOURCE = "):
        if marque in texte:
            d = texte.index("r'''", texte.index(marque)) + 4
            sources.append((texte[d:texte.index("'''", d)], texte[:d].count("\n")))
    for src, decalage in sources:
        try:
            arbre = ast.parse(src)
        except SyntaxError:
            continue
        for n in ast.walk(arbre):
            if not isinstance(n, ast.Call):
                continue
            nom = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
            if nom in CONSTRUCTEURS:
                nom = "setText"          # ses arguments textuels se traitent comme ceux d'un setter
            if nom not in VISIBLES:
                continue
            for arg in n.args:
                if enveloppe_traduite(arg):
                    continue
                s = litteral(arg)
                if not s or len(s.strip()) < 10 or not FR.search(s):
                    continue
                if s in tables or s.strip() in tables:
                    continue
                trouves.append((f.relative_to(RACINE.parent), n.lineno + decalage, nom, s))

trouves.extend(litteraux_perdus())
trouves.sort(key=lambda x: (str(x[0]), x[1]))

for c, l, nom, s in trouves:
    print("%-40s:%-5d %-10s %s" % (c, l, nom, s.strip()[:66].replace("\n", " ")))
print("\n%d textes français visibles SANS entrée de table" % len(trouves))
