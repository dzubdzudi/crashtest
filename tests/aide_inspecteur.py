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


def francais(s):
    if not s or s in BLANCS:
        return False
    s = str(s)
    # « ångström » s'écrit ainsi en anglais aussi : son å ne dénonce pas du français.
    for mot in ("ångström", "Ångström", "ångströms"):
        s = s.replace(mot, "angstrom")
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
