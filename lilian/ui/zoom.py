# -*- coding: utf-8 -*-
"""Sens du zoom à la molette et au pavé tactile, en UN SEUL endroit.

POURQUOI CE MODULE EXISTE. Les sept vues zoomables de Lilian lisaient chacune `angleDelta().y()`
et en tiraient leur propre convention. Six multipliaient le zoom par `1.0015 ** y`, une
(`cartoon`) par `1.0015 ** (-y)` : sur un même pavé tactile, le même geste agrandissait ici et
rapetissait là. Inverser « le » sens n'était donc pas une opération possible — il n'y en avait pas
un seul.

CE QUE CE MODULE GARANTIT. `delta_zoom(evenement)` rend un nombre dont le signe veut dire la même
chose partout : POSITIF = AGRANDIR. Chaque vue l'élève ensuite à sa propre puissance, sans se
soucier du matériel ni du réglage.

LE RÉGLAGE. Sur un pavé tactile Windows (défilement « de précision »), deux doigts vers le haut
rendent un delta NÉGATIF : la convention historique rapetissait donc là où l'utilisateur attendait
un agrandissement. Le défaut est l'inversion ; une souris à molette peut vouloir l'autre sens, et
le réglage se change dans le menu Réglages, sans reconstruire le logiciel.
"""
from PySide6.QtCore import QSettings

CLE = "zoom_inverse"


def inverse() -> bool:
    """Vrai si le geste vers le haut doit agrandir (défaut)."""
    v = QSettings("Lilian", "Lilian").value(CLE, True)
    if isinstance(v, str):                       # QSettings rend parfois la chaîne "true"/"false"
        return v.strip().lower() not in ("false", "0", "no")
    return bool(v)


def poser(valeur: bool) -> None:
    QSettings("Lilian", "Lilian").setValue(CLE, bool(valeur))


def brut(evenement) -> float:
    """Le déplacement signalé par le matériel, en seizièmes de degré, pavé tactile compris."""
    d = evenement.angleDelta().y()
    if not d:
        # Un pavé tactile fin peut ne remplir que `pixelDelta`. Le facteur 8 rapproche les deux
        # échelles (120 unités d'angle valent un cran, soit environ 15 pixels de défilement).
        d = evenement.pixelDelta().y() * 8
    return float(d)


def est_un_pincement(evenement) -> bool:
    """Ce geste est-il un PINCEMENT, et non un défilement à deux doigts ?

    Sur un pavé tactile Windows, les deux arrivent par le même chemin — un événement de molette —
    et c'est la touche Ctrl, ajoutée par le système, qui distingue le pincement. (Une souris avec
    Ctrl enfoncé produit le même signal, et c'est très bien : Ctrl+molette veut dire « zoom »
    partout, dans le même sens.)
    """
    try:
        from PySide6.QtCore import Qt
        return bool(evenement.modifiers() & Qt.ControlModifier)
    except Exception:
        return False


def delta_zoom(evenement) -> float:
    """Le déplacement ramené à la convention unique : POSITIF = AGRANDIR.

    LE PINCEMENT N'EST JAMAIS INVERSÉ. Le réglage d'inversion porte sur le DÉFILEMENT à deux
    doigts, dont le sens est affaire de goût : certains attendent que deux doigts vers le haut
    agrandissent, d'autres l'inverse. Le pincement, lui, n'a pas deux conventions — écarter les
    doigts agrandit, partout, dans tous les logiciels, et personne n'attend autre chose. Les faire
    passer par le même réglage revenait à promettre à l'utilisateur de choisir le sens de son
    défilement et à lui retourner son pincement par la même occasion.
    """
    d = brut(evenement)
    if est_un_pincement(evenement):
        return d
    return -d if inverse() else d
