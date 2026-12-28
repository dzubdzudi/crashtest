"""Textes français assemblés dans une variable avant d'être affichés.

Troisième angle mort. Le texte final est une concaténation : aucune table ne peut le contenir, et
le balayage d'interface ne voit qu'un nom de variable. On cherche donc les LITTÉRAUX français des
modules d'interface qui ne sont ni enveloppés dans un traducteur, ni présents dans une table.
"""
import ast, importlib, pathlib, re, sys
sys.path.insert(0, "/home/claude/src")
RACINE = pathlib.Path("/home/claude/src/lilian")
FR = re.compile(r"\b(?:le|la|les|des|une|un|du|au|aux|est|sont|été|être|avec|sans|pour|dans|sur|"
                r"par|pas|plus|moins|très|déjà|encore|toujours|jamais|cette|cet|ces|son|sa|ses|"
                r"leur|calcul|fichier|erreur|échec|niveau|image|images|distance|énergie|atome|"
                r"atomes|molécule|géométrie|résultat|dossier|points|ligand|protéine|poche|"
                r"optimisation|fréquences|orbitales|charges|prends|choisis|clique|sélectionne)\b",
                re.IGNORECASE)
TRAD = {"_tr", "tr_texte", "_tr_journal", "t", "traduire", "tr"}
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

trouves = []
for f in sorted((RACINE / "ui").rglob("*.py")):
    if "traduction" in f.name:
        continue
    src = f.read_text(encoding="utf-8")
    try:
        arbre = ast.parse(src)
    except SyntaxError:
        continue
    # littéraux déjà enveloppés : on les note pour les sauter
    enveloppes = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and (
                (isinstance(n.func, ast.Name) and n.func.id in TRAD)
                or (isinstance(n.func, ast.Attribute) and n.func.attr in TRAD)):
            for a in ast.walk(n):
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    enveloppes.add(id(a))
    for n in ast.walk(arbre):
        if not (isinstance(n, ast.Constant) and isinstance(n.value, str)):
            continue
        if id(n) in enveloppes:
            continue
        s = n.value
        if len(s.strip()) < 14 or not FR.search(s):
            continue
        if s in tables or s.strip() in tables:
            continue
        # docstrings et commentaires n'ont pas de parent d'expression : on les repère grossièrement
        trouves.append((f.relative_to(RACINE.parent), n.lineno, s))

# les docstrings sont des Expr seuls : on les retire
docs = set()
for f in sorted((RACINE / "ui").rglob("*.py")):
    try:
        arbre = ast.parse(f.read_text(encoding="utf-8"))
    except SyntaxError:
        continue
    for n in ast.walk(arbre):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            d = ast.get_docstring(n, clean=False)
            if d:
                docs.add((f.relative_to(RACINE.parent).as_posix(), d))
restants = [(c, l, s) for c, l, s in trouves if (c.as_posix(), s) not in docs]
for c, l, s in restants[:40]:
    print("%-34s:%-5d %s" % (c, l, s.strip()[:72].replace("\n", " ")))
print("\n%d littéraux français non traduits dans l'interface" % len(restants))
