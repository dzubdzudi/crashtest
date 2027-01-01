# -*- coding: utf-8 -*-
"""Tout texte français VISIBLE dans une interface construite en anglais.

Scanner les sources ne suffit pas : un littéral peut être traduit à l'affichage, et un texte
parfaitement enveloppé peut n'avoir aucune entrée dans la table. Seule l'interface réellement
construite dit ce que l'utilisateur voit. On la parcourt donc widget par widget.
"""
import re

ACCENTS = "éèêëàâäçùûüôöîïœÉÈÊÀÂÇÙÔÎ"
MOTS = (r"\b(le|la|les|un|une|des|du|de|au|aux|et|ou|est|sont|pas|plus|pour|avec|dans|sur|par|"
        r"ce|cette|ces|qui|que|dont|son|sa|ses|leur|vous|nous|sans|sous|entre|chaque|tout|tous|"
        r"déjà|encore|aucun|puis|donc|alors|quand|choisis|ouvrir|enregistrer|afficher|dessiner|"
        r"molécule|molécules|calcul|calculs|fichier|dossier|restantes|conformères|résultats|"
        r"région|étape|étapes|réglages|lancer|relancer|annuler)\b")

# Mots français qui sont aussi des termes scientifiques acceptés en anglais, ou des noms propres.
BLANCS = {"Français", "Angstrom", "Debye", "Hartree", "Mulliken", "Lowdin", "Löwdin"}

#: NOMS PROPRES ET TITRES D'ŒUVRES. Le nom d'un compositeur s'écrit pareil dans les deux langues,
#: et le titre français d'une œuvre EST son titre en anglais : une « Gymnopédie » reste une
#: gymnopédie à Londres. Les traduire n'aurait aucun sens, et les signaler comme du français
#: oublié ferait échouer un contrôle sur la seule chose qu'il ne faut justement pas toucher.
NOMS = ("Frédéric Chopin", "Erik Satie", "Gymnopédie", "Gabriel Fauré", "Claude Debussy",
        "Lilian Rouillé")


def francais(s):
    if not s or s in BLANCS:
        return False
    s = str(s)
    # « ångström » s'écrit ainsi en anglais aussi : son å ne dénonce pas du français.
    for mot in ("ångström", "Ångström", "ångströms"):
        s = s.replace(mot, "angstrom")
    for nom in NOMS:
        s = s.replace(nom, "")
    if any(c in s for c in ACCENTS):
        return True
    return len(re.findall(MOTS, s.lower())) >= 2


def textes(w):
    """Tous les textes qu'un widget expose à l'œil."""
    out = []
    for nom in ("text", "windowTitle", "toolTip", "placeholderText", "title", "statusTip",
                "whatsThis", "currentText", "suffix", "prefix", "format"):
        f = getattr(w, nom, None)
        if callable(f):
            try:
                v = f()
            except Exception:
                continue
            if isinstance(v, str) and v.strip():
                out.append((nom, v))
    # onglets, listes et tableaux : leur contenu n'est pas un widget
    if hasattr(w, "count") and hasattr(w, "tabText"):
        try:
            for i in range(w.count()):
                out.append(("tabText", w.tabText(i)))
                if w.tabToolTip(i):
                    out.append(("tabToolTip", w.tabToolTip(i)))
        except Exception:
            pass
    if hasattr(w, "count") and hasattr(w, "itemText"):
        try:
            for i in range(w.count()):
                out.append(("itemText", w.itemText(i)))
        except Exception:
            pass
    if hasattr(w, "horizontalHeaderItem"):
        try:
            for i in range(w.columnCount()):
                it = w.horizontalHeaderItem(i)
                if it is not None:
                    out.append(("header", it.text()))
            for r in range(min(w.rowCount(), 40)):
                for c in range(w.columnCount()):
                    it = w.item(r, c)
                    if it is not None:
                        out.append(("cell", it.text()))
        except Exception:
            pass
    return out


def parcourir(racine, limite=4000):
    """[(classe, propriété, texte)] de tout ce qui se lit en français."""
    from PySide6.QtWidgets import QWidget
    vus, pile, trouve = set(), [racine], []
    while pile and len(vus) < limite:
        w = pile.pop()
        if w is None or id(w) in vus:
            continue
        vus.add(id(w))
        for nom, v in textes(w):
            if francais(v):
                trouve.append((type(w).__name__, nom, v))
        try:
            for e in w.findChildren(QWidget):
                if id(e) not in vus:
                    pile.append(e)
        except Exception:
            pass
    return trouve


def corps_de(chemin, nom):
    """Rend la source de la fonction `nom` du fichier `chemin`, bornée par sa VRAIE fin.

    POURQUOI. Plusieurs tests découpaient la source sur un nombre de caractères fixe —
    `src[i:i + 4200]` — pour vérifier qu'une fonction contient bien telle ligne. La fenêtre tombe
    alors au hasard : ajouter trois lignes de commentaire pousse la ligne cherchée au-delà, et le
    test échoue en annonçant une régression qui n'existe pas. On borne donc sur la fonction
    elle-même, ce qui est à la fois exact et stable.
    """
    import ast
    import pathlib
    src = pathlib.Path(chemin).read_text(encoding="utf-8")
    arbre = ast.parse(src)
    lignes = src.splitlines(keepends=True)

    def chercher(noeuds):
        for n in noeuds:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nom:
                return n
            trouve = chercher(getattr(n, "body", []) or [])
            if trouve is not None:
                return trouve
        return None

    n = chercher(arbre.body)
    assert n is not None, "fonction %r introuvable dans %s" % (nom, chemin)
    return "".join(lignes[n.lineno - 1:n.end_lineno])
