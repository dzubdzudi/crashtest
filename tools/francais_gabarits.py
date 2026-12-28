"""Trouve les textes formatés AVANT d'être traduits — la cause qui laisse passer du français.

Un gabarit formaté puis traduit ne correspond plus à aucune entrée de table : « (%.2f nm) » est
devenu « (3.43 nm) ». Le balayage d'interface ne les voit pas non plus, car beaucoup ne passent
jamais par un setter Qt (lignes de journal, messages d'erreur). Ce détecteur lit le SOURCE.
"""
import ast
import pathlib
import re
import sys

RACINE = pathlib.Path("/home/claude/src/lilian")
# Un mot français sûr, qui n'existe pas tel quel en anglais.
FR = re.compile(r"\b(?:le|la|les|des|une|un|du|au|aux|est|sont|été|être|avec|sans|pour|dans|sur|"
                r"par|pas|plus|moins|très|déjà|encore|toujours|jamais|ici|cette|cet|ces|son|sa|"
                r"ses|leur|leurs|nombre|calcul|calculs|fichier|fichiers|erreur|échec|réussi|"
                r"點|niveau|image|images|distance|énergie|atome|atomes|molécule|géométrie|"
                r"résultat|résultats|dossier|point|points|ligand|protéine|poche|correct|faux|"
                r"utiliser|mesurable|contact|reprise|convergé|convergée)\b", re.IGNORECASE)
TRADUCTEURS = {"_tr", "tr_texte", "_tr_journal", "t", "traduire", "tr"}


def francais(s):
    return bool(FR.search(s)) and len(s.strip()) > 12


def litteral(n):
    """Rend la chaîne si le nœud est une constante texte ou une concaténation implicite."""
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return "".join(p.value for p in n.values if isinstance(p, ast.Constant)
                       and isinstance(p.value, str))
    return None


def traduit(n):
    """Le nœud est-il déjà enveloppé dans un appel de traduction ?"""
    return (isinstance(n, ast.Call) and
            ((isinstance(n.func, ast.Name) and n.func.id in TRADUCTEURS) or
             (isinstance(n.func, ast.Attribute) and n.func.attr in TRADUCTEURS)))


trouves = []
for f in sorted(RACINE.rglob("*.py")):
    if "traduction" in f.name:
        continue
    texte = f.read_text(encoding="utf-8")
    sources = [(f, texte, 0)]
    # Les programmes embarqués dans une chaîne (worker_src, cheminrun) comptent aussi.
    for marque in ("WORKER = ", "PROGRAMME = ", "SOURCE = "):
        if marque in texte:
            d = texte.index("r'''", texte.index(marque)) + 4
            fin = texte.index("'''", d)
            decalage = texte[:d].count("\n")
            sources.append((f, texte[d:fin], decalage))
    for chemin, src, decalage in sources:
        try:
            arbre = ast.parse(src)
        except SyntaxError:
            continue
        for n in ast.walk(arbre):
            # cas 1 : "gabarit français" % (...)
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
                s = litteral(n.left)
                if s and francais(s) and not traduit(n.left):
                    trouves.append((chemin, n.lineno + decalage, "%", s))
            # cas 2 : "gabarit français".format(...)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and n.func.attr == "format":
                s = litteral(n.func.value)
                if s and francais(s):
                    trouves.append((chemin, n.lineno + decalage, ".format", s))
            # cas 3 : f"… {x} … français"
            elif isinstance(n, ast.JoinedStr) and any(
                    isinstance(p, ast.FormattedValue) for p in n.values):
                s = litteral(n)
                if s and francais(s):
                    trouves.append((chemin, n.lineno + decalage, "f-string", s))

for chemin, ligne, genre, s in trouves:
    print("%-42s:%-5d %-9s %s" % (chemin.relative_to(RACINE.parent), ligne, genre,
                                  s.strip()[:72].replace("\n", " ")))
print("\n%d gabarits français formatés avant traduction" % len(trouves))
