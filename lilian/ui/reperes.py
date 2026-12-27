# -*- coding: utf-8 -*-
"""Repères d'aide au dessin qu'on peut couper : ce qui s'affiche sans qu'on l'ait demandé.

Un repère utile la première fois devient une gêne quand on travaille exprès hors des cas usuels.
Le chercheur décide, le logiciel suit : l'avertissement de valence reste disponible, mais il se
coupe d'un clic, et le réglage survit à la fermeture.
"""
from PySide6.QtCore import QSettings

CLE_VALENCE = "montrer_valence"


def montrer_valence() -> bool:
    """Vrai si les atomes à valence inhabituelle sont cerclés et le pictogramme affiché."""
    # COUPÉ PAR DÉFAUT.
    #
    # Il signale un écart qui est le plus souvent VOULU — une forme limite, un intermédiaire, une
    # valence étendue qu'on dessine exprès — et un repère qui se déclenche surtout à bon escient
    # finit par être un bruit permanent. Qui le veut l'allume dans Réglages.
    v = QSettings("Lilian", "Lilian").value(CLE_VALENCE, False)
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no")
    return bool(v)


def poser_valence(valeur: bool) -> None:
    QSettings("Lilian", "Lilian").setValue(CLE_VALENCE, bool(valeur))
