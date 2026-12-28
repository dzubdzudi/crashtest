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

for c, l, nom, s in trouves:
    print("%-40s:%-5d %-10s %s" % (c, l, nom, s.strip()[:66].replace("\n", " ")))
print("\n%d textes français visibles SANS entrée de table" % len(trouves))
