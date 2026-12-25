# -*- coding: utf-8 -*-
"""Gabarits français formatés AVANT d'être traduits.

L'enrobage à la source empêche de poser un texte français — mais seulement s'il figure dans la
table, au caractère près. Or « environ 50 s restantes » n'y figure pas et n'y figurera jamais : le
nombre change à chaque seconde. C'est le GABARIT qu'il faut traduire, avant que les valeurs n'y
entrent. Écrit dans l'autre ordre, le texte traverse en français.

Ce scanner cherche donc : un littéral français, avec un trou de formatage, qu'on formate sans
l'avoir traduit d'abord.
"""
import ast
import pathlib
import re
import sys

ACCENTS = "éèêëàâäçùûüôöîïœÉÈÊÀÂÇÙÔÎ"
MOTS = (r"\b(le|la|les|un|une|des|du|de|au|aux|et|ou|est|sont|pas|plus|pour|avec|dans|sur|par|ce|"
        r"cette|qui|que|son|sa|ses|vous|sans|chaque|tout|tous|déjà|encore|aucun|puis|donc|alors)\b")
TRADUCTEURS = {"_tr", "tr", "tr_texte", "tr_riche", "tr_gabarit", "t", "_", "N_"}


def francais(s):
    if not s or len(s) < 6:
        return False
    if any(c in s for c in ACCENTS):
        return True
    return len(re.findall(MOTS, s.lower())) >= 2


def trou(s):
    return bool(re.search(r"%[-+ #0-9.]*[sdfgexc%]|\{\}|\{[a-z_0-9]+\}", s))


def traduit(n):
    """Vrai si ce nœud est déjà passé par une fonction de traduction."""
    if isinstance(n, ast.Call):
        f = n.func
        nom = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
        return nom in TRADUCTEURS
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
        return traduit(n.left)
    return False


def fautifs(chemin):
    try:
        src = chemin.read_text(encoding="utf-8")
        arbre = ast.parse(src)
    except (OSError, SyntaxError):
        return []
    out = []

    def regarder(arbre, decalage=0):
        for n in ast.walk(arbre):
            # cas 1 : "gabarit français" % valeurs
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod):
                g = n.left
                if isinstance(g, ast.Constant) and isinstance(g.value, str):
                    if francais(g.value) and trou(g.value):
                        out.append((n.lineno + decalage, g.value))
            # cas 2 : "gabarit français".format(...)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and n.func.attr == "format" and isinstance(n.func.value, ast.Constant) \
                    and isinstance(n.func.value.value, str):
                v = n.func.value.value
                if francais(v) and trou(v):
                    out.append((n.lineno + decalage, v))
            # cas 3 : f"…{x}…" en français
            if isinstance(n, ast.JoinedStr):
                morceaux = "".join(p.value for p in n.values
                                   if isinstance(p, ast.Constant) and isinstance(p.value, str))
                if francais(morceaux):
                    out.append((n.lineno + decalage, morceaux))
            # programmes embarqués dans un littéral
            if isinstance(n, ast.Constant) and isinstance(n.value, str) \
                    and "\n" in n.value and len(n.value) > 400 \
                    and ("def " in n.value or "import " in n.value):
                try:
                    regarder(ast.parse(n.value), n.lineno)
                except SyntaxError:
                    pass
    regarder(arbre)
    return out


# LE CRITÈRE DÉCISIF : le gabarit a-t-il une traduction ?
#
# Un gabarit formaté avant traduction n'est un défaut que si personne ne sait le traduire. Ceux qui
# figurent dans une table sont rattrapés — par l'enrobage à la source pour les textes posés sur un
# widget, par la correspondance de gabarits du journal pour les messages des moteurs.
from lilian import i18n
from lilian.traduction import tr_texte, tr_riche
i18n.set_lang("en")


def couvert(s):
    return tr_texte(s) != s or tr_riche(s) != s


def principal():
    racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
    total = {}
    for f in sorted(racine.rglob("*.py")):
        if any(k in f.name for k in ("traduction", "changelog")):
            continue
        v = [x for x in fautifs(f) if not couvert(x[1])]
        if v:
            total[str(f.relative_to(racine))] = v
    n = sum(len(v) for v in total.values())
    for k in sorted(total, key=lambda k: -len(total[k])):
        print("%-40s %3d" % (k, len(total[k])))
        if "--detail" in sys.argv:
            for l, s in total[k][:40]:
                print("     %5d  %s" % (l, s[:100].replace("\n", " ")))
    print("TOTAL : %d gabarits dans %d fichiers" % (n, len(total)))


if __name__ == "__main__":
    principal()
