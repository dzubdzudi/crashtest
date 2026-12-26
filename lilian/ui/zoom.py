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


def delta_zoom(evenement) -> float:
    """Le déplacement ramené à la convention unique : POSITIF = AGRANDIR."""
    d = brut(evenement)
    return -d if inverse() else d
