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
# LE PAQUET ENTIER, ET NON LA SEULE INTERFACE.
#
# La règle précédente ne regardait que `lilian/ui`. C'était arbitraire : un nom de fragment vit
# dans `chem/library.py`, une explication d'erreur dans `qm/tasks.py`, une description de pKa dans
# `chem/pka.py` — et tous trois s'affichent. Cent onze acides aminés sont ainsi restés en français
# dans un menu anglais pendant que le détecteur annonçait zéro, parce qu'ils n'étaient pas rangés
# dans le bon dossier. Ce qui décide qu'un texte doit être traduit, c'est qu'il s'affiche, pas
# l'endroit où il est écrit.
UI = RACINE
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


def _toutes_les_chaines(arbre, docs):
    """Toutes les chaînes du module, Y COMPRIS CELLES DES PROGRAMMES EMBARQUÉS.

    Les moteurs tournent dans un interpréteur à part : leur code est écrit dans une CHAÎNE du
    module, qu'une analyse de code voit comme un bloc opaque. Les messages qu'ils adressent à
    l'utilisateur — « xtb n'a pas produit de gradient », « le fichier gradient ne porte pas
    d'énergie » — échappaient donc entièrement au détecteur, alors qu'ils arrivent dans le journal
    comme les autres. On ouvre ces chaînes et on y cherche la même chose.
    """
    sorties = []
    for nd in ast.walk(arbre):
        if not (isinstance(nd, ast.Constant) and isinstance(nd.value, str)):
            continue
        s = nd.value
        if len(s) > 400 and ("def " in s or "import " in s):
            try:
                sous = ast.parse(s)
            except SyntaxError:
                sorties.append((nd, "littéral"))
                continue
            interieur = _docstrings(sous)
            for autre in ast.walk(sous):
                if (isinstance(autre, ast.Constant) and isinstance(autre.value, str)
                        and autre.value not in interieur):
                    sorties.append((autre, "programme embarqué"))
            continue
        sorties.append((nd, "littéral"))
    return sorties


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
                    r"filtrer|calculer|colonne|colonnes|masquer|copier|ajouter|retirer|lire|"
                    # VERBES ET NOMS D'INTERFACE, français sans être accentués ni accompagnés d'un
                    # mot-outil. « glisser : tourner · molette : zoom » n'en contenait aucun des
                    # précédents et passait donc pour de l'anglais — en haut à droite de la vue des
                    # protéines, en français, depuis le début.
                    r"glisser|tourner|molette|cliquer|clic|souris|pivoter|agrandir|reduire|"
                    r"dessiner|effacer|mesurer|deplacer|basculer|survoler|relancer)\b",
                    re.IGNORECASE)


#: Noms propres et termes savants identiques dans les deux langues : rien à traduire.
#
# Ils portent un accent — Löwdin, Poincaré — et seraient donc pris pour du français. Traduire un
# nom de personne ou de théorème n'aurait aucun sens, et le signaler à chaque passage finirait par
# faire ignorer la liste entière.
NOMS_PROPRES = ("Löwdin", "Poincaré", "Hopf", "Lilian Rouillé", "Ångström", "Hückel",
                "Schrödinger", "Møller", "Hartree–Fock", "Mulliken", "Mayer", "Bader",
                # Le nom d'un compositeur s'écrit pareil dans les deux langues : le traduire
                # n'aurait aucun sens, et le signaler comme « français sans traduction » non plus.
                "Frédéric Chopin", "Erik Satie", "Gabriel Fauré", "Claude Debussy")


def _nom_propre(s):
    """La chaîne ne contient-elle qu'un nom propre accentué ?"""
    reste = s
    for nom in NOMS_PROPRES:
        reste = reste.replace(nom, "")
    return not ACCENT.search(reste) and not FR_SUR.search(reste)


COMPARES_PARTOUT = None


def _mots_compares_partout():
    """Chaînes comparées QUELQUE PART DANS LE PAQUET : des noms d'état, pas des libellés.

    Un mode est souvent posé dans un module et relu dans un autre — `commencer("deplacer")` ici,
    `if mode == "deplacer"` là. Chercher les comparaisons fichier par fichier laissait donc passer
    exactement la moitié des cas, celle où le mot est écrit loin de l'endroit où il est lu.
    """
    global COMPARES_PARTOUT
    if COMPARES_PARTOUT is None:
        COMPARES_PARTOUT = set()
        for f in RACINE.rglob("*.py"):
            try:
                a = ast.parse(f.read_text(encoding="utf-8"))
            except SyntaxError:
                continue
            COMPARES_PARTOUT |= _mots_compares(a)
    return COMPARES_PARTOUT


#: Mots français SANS accent dont l'orthographe anglaise diffère. Un accent trahit le français
#: tout seul ; « atomes » non — et c'est précisément le mot qui est resté visible dans la vue 3D
#: sous une fenêtre anglaise. Chaque entrée est choisie pour ne pas exister telle quelle en
#: anglais : « image », « pose », « session » ou « charge » en sont donc absents, malgré
#: l'envie, parce qu'ils signaleraient du français là où il n'y en a pas.
FR_SANS_ACCENT = re.compile(
    r"\b(" +
    r"absent|absente|accepteur|accepteurs|acide|acides|affichage|afficher|ailleurs|ajouter|alcane|alcool|alcyne|alcène|aldéhyde|alors|amidon|ancien|ancienne|animale|anneau|annuler|apolaire|après|arrière|assez|atome|atomes|attendu|aucun|aucune|autant|autre|aux|avant|azote|bactérien|bactérienne|bas|beaucoup|bon|bonne|bouton|boutons|brome|calcule|calculer|calculé|calculée|carbone|case|cases|cellulaire|cellule|cellulose|cerveau|cette|chaine|chaleur|champ|"
    r"champs|chaque|charger|chaud|chaîne|chez|chlore|choisir|choisis|choix|classement|coeur|colonne|colonnes|comparer|couleur|couleurs|courbe|courbes|court|cycle|cycles|cétone|cœur|dedans|dehors|depuis|dernier|dernière|derrière|dessiner|dessous|dessus|devant|donc|donneur|donneurs|dont|dossier|dossiers|doublon|doublons|droite|début|défaut|déjà|eau|encore|enregistrer|entre|entrée|entrées|enzyme|erreur|espace|essai|essais|faible|faute|fenêtre|"
    r"fenêtres|fermer|fermé|fichier|fichiers|fin|fini|finie|fluor|foie|forme|formes|fort|froid|gauche|graisse|grand|graphe|graphes|haut|hauteur|hormis|hormone|huile|humaine|humide|hydrogène|hydrogènes|ici|illisible|impossible|inconnu|inconnue|introuvable|iode|jamais|jusqu|jusque|lancer|large|largeur|lent|leur|liaison|liaisons|ligne|lignes|liste|listes|loin|lourd|léger|malgré|manquant|manquante|masse|mauvais|meilleur|meilleure|membrane|"
    r"mesure|mesures|milieu|mince|moins|molécule|molécules|métal|métaux|même|nerf|nettoyage|nitrile|niveau|niveaux|nombre|nombres|nous|nouveau|nouvelle|noyau|noyaux|nulle|onglet|onglets|ose|oside|outre|ouvert|ouvrir|oxygène|parfois|paroi|part|partout|peau|pendant|peptide|peptides|petit|peu|phosphore|phénol|pire|plein|poids|polaire|poumon|premier|première|problème|profondeur|protéine|protéines|près|présent|présente|prêt|prête|puis|"
    r"quand|quantité|que|qui|rapide|rarement|rein|relancer|retirer|rotatif|rotation|réglage|réglages|résultat|résultats|réussi|réussie|sang|sauf|score|sec|sel|selon|sels|sont|sortie|sorties|souci|soufre|souvent|squelette|sucre|sucres|supprimer|sèche|sélection|tableau|tableaux|taille|tailles|terminé|terminée|toujours|tournant|toute|toutes|tri|trié|triée|trop|valeur|valeurs|vers|vide|voici|voilà|vous|végétal|végétale|zones|"
    r"échec|échoué|énergie|épais|étape|étapes|éther|étroit)\b", re.I)


#: TYPOGRAPHIE FRANÇAISE. Elle trahit la langue sans qu'un seul mot soit français.
#:
#: C'est la deuxième moitié de la réponse à « comment cette erreur a-t-elle été oubliée ». Le
#: contrôle ne reconnaissait le français qu'à ses ACCENTS et à une trentaine de mots. Or
#: « Copier le tableau », « H sur carbone » et « 78,08 % (air sec) » n'ont pas un seul accent :
#: ils passaient donc pour de l'anglais. Trois marques suffisent à les rattraper :
#:
#: 1. la virgule décimale — « 78,08 » s'écrit « 78.08 » en anglais ;
#: 2. l'espace avant « : ; ! ? » — l'anglais colle ces signes au mot ;
#: 3. les guillemets « » et l'abréviation « nº ».
#: La virgule décimale ne compte PAS quand elle sépare des locants : « 2,4-diaminobutyrique »,
#: « fructose-1,6-bisphosphate ». Le signe distinctif est le tiret qui suit le groupe de
#: chiffres — un nombre décimal n'est jamais suivi d'un tiret collé à une lettre. Sans cette
#: exception, tout nom de chimie substituée passe pour du français et noie les vraies fautes.
TYPO_FR = re.compile(r"\d,\d(?!\d*-[A-Za-zÀ-ÿ])|\s[:;!?]\s|[«»]|\bn[ºo]\s*\d")

#: Une feuille de style Qt s'écrit « color: rgb(…); font-weight: bold; » : elle a des deux-points
#: entourés d'espaces comme une phrase française, et elle n'est JAMAIS affichée. L'exempter est
#: nécessaire, sinon la règle de typographie noie les vraies fautes sous du CSS.
CSS = re.compile(r"(color|font|background|border|margin|padding|width|height)\s*:|rgba?\(|\bpx\b|;\s*$")


#: Les noms de POLICE. « DejaVu Sans », « Liberation Sans » : le mot « sans » y est anglais (ou
#: plutôt typographique — « sans serif »), et il n'a rien à voir avec la préposition française.
#: Ces chaînes ne sont jamais affichées : ce sont des identifiants passés à QFont.
POLICES = re.compile(r"^(DejaVu|Liberation|Noto|Nimbus|Free|Ubuntu|Sans|Serif|Monospace|monospace)\b"
                     r"|\bSans(\s+(Serif|Mono))?$|\bSerif$")


def est_un_nom_de_police(s: str) -> bool:
    """Cette chaîne nomme-t-elle une police plutôt qu'un texte à lire ?"""
    return bool(POLICES.search(s.strip()))


def est_du_css(s: str) -> bool:
    """Cette chaîne est-elle une feuille de style plutôt qu'une phrase ?"""
    return bool(CSS.search(s)) and "{" not in s.replace("rgb{", "")


#: Les marques d'une expression régulière. Une seule suffit : aucune phrase française n'en porte.
MOTIF = re.compile(r"\[\^|\\[dwsSWDbAZ]|\(\?:|\(\?[=!<]|\{\d+,?\d*\}|"
                   r"^\^|\$$|\[[A-Za-z0-9]-[A-Za-z0-9]")


def est_une_expression_reguliere(s: str) -> bool:
    """Cette chaîne est-elle un motif de recherche plutôt qu'un texte à lire ?

    DIXIÈME FAMILLE DE FAUX POSITIFS, ET ELLE VIENT DES ACCENTS EUX-MÊMES.
    Une classe de caractères qui couvre les lettres accentuées s'écrit « À-ÿ », et le détecteur
    y voit deux accents — donc du français. Le motif `[^0-9A-Za-zÀ-ÿ._-]` a ainsi été signalé
    comme un texte à traduire, ce qu'il n'est évidemment pas : le traduire le casserait.

    Une expression régulière se reconnaît à sa syntaxe : une classe niée, une échappée de
    classe, un groupe non capturant, un quantificateur accolé, une ancre, ou une PLAGE de
    caractères — et c'est cette dernière marque qui attrape justement le cas des accents.
    Aucune phrase française ne contient « A-Z » ni « 0-9 » écrits ainsi.
    """
    return bool(MOTIF.search(s))



def gabarits_non_enrobes(fichier, arbre):
    """NEUVIÈME FAMILLE : un gabarit français rempli AVANT d'être traduit.

    `"La carte n'a pas pu être écrite :\n%s" % e` passe par `%` puis file droit dans une boîte de
    dialogue. Le texte rempli est différent à chaque appel : il ne figure dans aucun dictionnaire,
    et le traducteur qui parcourt les widgets ne le reconnaît pas. Le piège est que la traduction
    EXISTE — le gabarit, lui, est bien dans une table — si bien que le contrôle se déclarait
    satisfait pendant que la phrase s'affichait en français. Cent cinq sites étaient dans ce cas.

    La règle ne demande pas une traduction de plus : elle demande que `_tr` soit APPELÉ.
    """
    souci = []
    fichier = pathlib.Path(fichier)
    if "ui" not in fichier.parts:
        return souci
    for nd in ast.walk(arbre):
        if not (isinstance(nd, ast.BinOp) and isinstance(nd.op, (ast.Mod, ast.Add))):
            continue
        g = nd.left
        if not (isinstance(g, ast.Constant) and isinstance(g.value, str)):
            continue
        s = g.value.strip()
        if len(s) < 6 or _code_et_non_mot(s, fichier) or _est_de_l_anglais(s):
            continue
        if not (ACCENT.search(s) or FR_SUR.search(s) or FR_SANS_ACCENT.search(s) or (TYPO_FR.search(s) and not est_du_css(s))):
            continue
        souci.append((str(fichier), nd.lineno, s[:70]))
    return souci


def fstrings_francaises(fichier, arbre):
    """HUITIÈME FAMILLE : une f-string n'est pas une chaîne constante.

    `f"{m.formula()} · {len(m.atoms)} atomes"` ne contient, pour l'analyseur, que des morceaux :
    « · » et « atomes ». Aucun n'est un texte entier, donc aucun traducteur ne les cherche et
    aucune règle ne les relevait. La vue 3D affichait « 6 atomes » sous une fenêtre anglaise, et
    c'est un APERÇU qui l'a montré — pas le contrôle, qui se déclarait satisfait.

    La règle recolle les morceaux littéraux et juge le texte reconstitué. Les trous laissés par
    les champs comptent comme des blancs : « Niveau «  » inconnu pour » se lit encore.
    """
    souci = []
    fichier = pathlib.Path(fichier)
    for nd in ast.walk(arbre):
        if not isinstance(nd, ast.JoinedStr):
            continue
        if any(isinstance(v, ast.FormattedValue) for v in nd.values) is False:
            continue
        lit = " ".join(v.value for v in nd.values
                       if isinstance(v, ast.Constant) and isinstance(v.value, str))
        s = lit.strip()
        if "{" in s and ";" in s and ":" in s:
            continue                                   # feuille de style, pas une phrase
        if len(s) < 3 or _code_et_non_mot(s, fichier) or _est_de_l_anglais(s):
            continue
        if not (ACCENT.search(s) or FR_SUR.search(s) or FR_SANS_ACCENT.search(s) or (TYPO_FR.search(s) and not est_du_css(s))):
            continue
        souci.append((str(fichier), nd.lineno, s[:70]))
    return souci


def _mots_ranges_pour_affichage(arbre):
    """Chaînes rangées dans un tuple ou une liste HORS comparaison.

    Un nom d'état se compare ; il ne se range pas dans une table d'affichage. C'est ce qui sépare
    « tourner » — comparé, jamais montré — de « tout », qui est à la fois comparé ailleurs dans le
    paquet (`genre == "tout"`, un mode de carte) ET rangé dans `(("tout", 0, True), …)` pour
    fabriquer un bouton. Sans cette distinction, le mode faisait taire le libellé : le bouton
    « tout » du criblage était invisible au contrôle, et c'est exactement celui qui a été signalé
    en français dans une interface anglaise.
    """
    dans_comparaison = set()
    for nd in ast.walk(arbre):
        if isinstance(nd, ast.Compare):
            for sous in ast.walk(nd):
                dans_comparaison.add(id(sous))
    vus = set()
    for nd in ast.walk(arbre):
        if isinstance(nd, (ast.Tuple, ast.List)) and id(nd) not in dans_comparaison:
            for el in nd.elts:
                if isinstance(el, ast.Constant) and isinstance(el.value, str):
                    vus.add(el.value)
                elif isinstance(el, (ast.Tuple, ast.List)):
                    for e2 in el.elts:
                        if isinstance(e2, ast.Constant) and isinstance(e2.value, str):
                            vus.add(e2.value)
    return vus


def _mots_compares(arbre):
    """Chaînes que ce module COMPARE quelque part : des noms d'état, pas des libellés.

    `self._drag == "tourner"`, `if mode in ("glisser", "basculer")` : ces mots sont français, mais
    ils ne s'affichent jamais — ils nomment un état interne. Un libellé, lui, ne se compare pas.
    C'est le seul critère qui les sépare sans écarter du même coup « tout » et « rien », qui sont
    de vrais libellés de bouton, en minuscules et sans accent eux aussi.
    """
    vus = set()
    for nd in ast.walk(arbre):
        if isinstance(nd, ast.Compare):
            for c in [nd.left] + list(nd.comparators):
                for sous in ast.walk(c):
                    if isinstance(sous, ast.Constant) and isinstance(sous.value, str):
                        vus.add(sous.value)
    return vus


def _code_et_non_mot(s, fichier):
    """Un mot court sans accent est-il un code plutôt qu'un mot français ?

    « LA » est l'abréviation de l'acide lipoïque, « pas » peut être une clé interne : hors d'un
    module d'interface, un fragment de quelques lettres sans accent est bien plus souvent un code
    qu'un texte affiché. Dans `lilian/ui`, au contraire, une étiquette de bouton fait quatre
    lettres — « tout », « rien » — et c'est précisément là qu'il faut les voir.
    """
    court = len(s.strip()) < 7 and not ACCENT.search(s)
    return court and "ui" not in fichier.parts


def _est_de_l_anglais(s):
    if est_un_nom_de_police(s) or est_une_expression_reguliere(s):
        return True
    """Cette phrase est-elle anglaise, malgré un mot savant accentué ?

    « ångström » et « Å » portent un accent, et un paragraphe de méthode parfaitement anglais s'en
    trouvait signalé comme français. Un accent isolé ne fait pas une langue : deux mots-outils
    anglais, si.
    """
    mots = len(ANGLAIS.findall(s))
    if not mots:
        return False
    # DES MOTS ANGLAIS ET AUCUN MOT FRANÇAIS : la question est tranchée, accent ou pas. L'accent
    # vient alors d'un terme savant — « ångström », « Löwdin » — qui s'écrit pareil dans les deux
    # langues. Exiger deux mots-outils anglais laissait passer les phrases courtes, qui sont
    # justement celles où un seul « in » suffit à lever le doute.
    if not FR_SUR.search(s):
        return True
    return mots >= 2 and not ACCENT.search(s)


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
        # `changelog.py` est un registre de développement : `changelog_html()` n'est appelé par
        # aucune fenêtre. Le traduire ne mettrait pas un mot de plus sous les yeux de personne, et
        # ses six cents paragraphes noieraient les textes qui, eux, s'affichent.
        # L'OUTIL NE SE SIGNALE PAS LUI-MÊME. Ses listes de mots français — « le », « des »,
        # « aucun » — sont sa matière de travail, pas du texte affiché ; les compter reviendrait à
        # réclamer la traduction du détecteur de traductions manquantes.
        if f.resolve() == pathlib.Path(__file__).resolve():
            continue
        if "traduction" in f.name or f.name == "changelog.py" or _jumeau_anglais(f):
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        docs = (_docstrings(arbre) | _textes_a_jumeau(arbre)
                | (_mots_compares_partout() - _mots_ranges_pour_affichage(arbre)))
        for nd, ou in _toutes_les_chaines(arbre, docs):
            s = nd.value
            if s in docs or len(s.strip()) < 2:
                continue
            if any(m in s for m in SANS_LANGUE):
                continue
            if not (ACCENT.search(s) or FR_SUR.search(s)):
                continue
            if _est_de_l_anglais(s):
                continue
            if _nom_propre(s):
                continue
            if _code_et_non_mot(s, f):
                continue
            # Un jeu de ponctuation — « .,;:)]}>»”" » — contient des guillemets français sans être
            # du texte. Sans lettre, il n'y a pas de langue, donc rien à traduire.
            if not any(c.isalpha() for c in s):
                continue
            if _deja_traduit(s):
                continue
            perdus.append((f.relative_to(RACINE.parent), nd.lineno, ou, s))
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

def textes_peints():
    """Textes français DESSINÉS sans passer par une traduction.

    SIXIÈME FAMILLE. Le traducteur d'interface parcourt les widgets et remplace leur propriété de
    texte. Un texte peint n'est la propriété de personne : il est dessiné à chaque rafraîchissement
    par la méthode de peinture, et aucun balayage ne le verra jamais. Sa traduction pouvait donc
    exister dans les tables, écrite et vérifiée, sans que rien ne l'applique — et c'est le pire des
    cas, puisque le contrôle, lui, se déclarait satisfait.

    La règle est donc sur la FORME de l'appel : le littéral doit être enrobé d'un `_tr(...)`.
    """
    perdus = []
    for f in sorted(RACINE.rglob("*.py")):
        if "traduction" in f.name or f.resolve() == pathlib.Path(__file__).resolve():
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for nd in ast.walk(arbre):
            if not (isinstance(nd, ast.Call) and getattr(nd.func, "attr", "") == "drawText"):
                continue
            # LES LITTÉRAUX DÉJÀ ENROBÉS, où qu'ils soient dans l'expression.
            #
            # Un texte peint s'écrit souvent `_tr("… %d …") % n` : l'argument n'est alors pas
            # l'appel de traduction mais une opération qui le contient. Ne regarder que la forme
            # de l'argument faisait signaler treize textes parfaitement traduits — et un contrôle
            # qui crie au loup sur ce qui est juste ne sera plus lu.
            enrobes = set()
            for sous in ast.walk(nd):
                if isinstance(sous, ast.Call) and getattr(sous.func, "id", "") in ("_tr", "tr_texte"):
                    for arg in sous.args:
                        for c in ast.walk(arg):
                            if isinstance(c, ast.Constant):
                                enrobes.add(id(c))
            for a in nd.args:
                for c in ast.walk(a):
                    if id(c) in enrobes:
                        continue
                    if not (isinstance(c, ast.Constant) and isinstance(c.value, str)):
                        continue
                    s = c.value
                    if len(s.strip()) < 4 or not (ACCENT.search(s) or FR_SUR.search(s)):
                        continue
                    if _est_de_l_anglais(s) or _nom_propre(s):
                        continue
                    perdus.append((f.relative_to(RACINE.parent), nd.lineno, "texte peint", s))
    return perdus


def _tous_les_gabarits():
    """Parcourt `lilian/ui` et applique la règle des gabarits non enrobés (9ᵉ famille)."""
    perdus = []
    for f in sorted((RACINE / "ui").rglob("*.py")):
        if "traduction" in f.name or _jumeau_anglais(f):
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for _c, ligne, s in gabarits_non_enrobes(f, arbre):
            perdus.append((f.relative_to(RACINE.parent), ligne, "gabarit non enrobé", s))
    return perdus


def _toutes_les_fstrings():
    """Parcourt le paquet et applique la règle des f-strings (8ᵉ famille)."""
    perdus = []
    for f in sorted(RACINE.rglob("*.py")):
        if "traduction" in f.name or f.name == "changelog.py" or _jumeau_anglais(f):
            continue
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for _chemin, ligne, s in fstrings_francaises(f, arbre):
            perdus.append((f.relative_to(RACINE.parent), ligne, "f-string", s))
    return perdus


trouves.extend(litteraux_perdus())
trouves.extend(textes_peints())
trouves.extend(_toutes_les_fstrings())
trouves.extend(_tous_les_gabarits())
trouves.sort(key=lambda x: (str(x[0]), x[1]))

for c, l, nom, s in trouves:
    print("%-40s:%-5d %-10s %s" % (c, l, nom, s.strip()[:66].replace("\n", " ")))
print("\n%d textes français visibles SANS entrée de table" % len(trouves))
