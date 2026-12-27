"""Raccourcis chiffrés pour les outils des éditeurs 2D et 3D, et leur marque sur les boutons.

Changer d'outil au clavier change la façon de travailler : on dessine, on efface, on mesure sans
quitter la molécule des yeux ni viser une icône de vingt pixels. Encore faut-il savoir quel chiffre
va avec quel outil, d'où le petit numéro peint dans le coin de chaque bouton — l'indication tient
dans l'icône, sans ajouter ni texte ni rangée.

LES DEUX FRAPPES D'UNE MÊME TOUCHE SONT ACCEPTÉES. Sur un clavier français, la rangée des chiffres
donne « & é " ' ( - è _ ç à » sans la touche majuscule : exiger le chiffre obligerait à tenir
Maj pour chaque changement d'outil, ce qui enlève tout l'intérêt. Chaque position accepte donc son
chiffre ET le caractère que la même touche produit en français.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QShortcut

# Position → (chiffre, caractère produit par la même touche sur un clavier français)
TOUCHES: Sequence = (("1", "&"), ("2", "é"), ("3", '"'), ("4", "'"), ("5", "("),
                     ("6", "-"), ("7", "è"), ("8", "_"), ("9", "ç"), ("0", "à"))


def numeroter(vue, ordre: List[str], taille: int = 21) -> Dict[str, str]:
    """Attribue un chiffre à chaque outil de `ordre`, installe les raccourcis et marque les boutons.

    `ordre` donne les clés d'outils dans l'ordre de la barre ; au-delà de dix, les suivants n'ont
    pas de raccourci — il vaut mieux dix raccourcis sûrs qu'une vingtaine d'associations que
    personne ne retient. Rend la correspondance outil → chiffre, pour les infobulles.
    """
    attribues: Dict[str, str] = {}
    boutons = getattr(vue, "tool_buttons", {}) or {}
    for position, cle in enumerate(ordre):
        if position >= len(TOUCHES):
            break
        bouton = boutons.get(cle)
        if bouton is None:
            continue
        chiffre, variante = TOUCHES[position]
        attribues[cle] = chiffre
        for frappe in (chiffre, variante):
            raccourci = QShortcut(QKeySequence(frappe), vue)
            # Le raccourci n'agit que si cette vue, ou l'un de ses enfants, a le clavier : sans
            # cela, taper « 2 » dans une zone de saisie changerait d'outil au lieu d'écrire, et
            # les deux éditeurs se disputeraient les mêmes touches.
            raccourci.setContext(Qt.WidgetWithChildrenShortcut)
            raccourci.activated.connect(lambda v=vue, k=cle: _choisir(v, k))
        _marquer(bouton, chiffre, taille)
        infobulle = bouton.toolTip()
        if infobulle and ("[%s]" % chiffre) not in infobulle:
            bouton.setToolTip("%s   [%s]" % (infobulle, chiffre))
    return attribues


def _choisir(vue, cle: str) -> None:
    """Active l'outil, et coche son bouton comme un clic l'aurait fait."""
    try:
        vue.set_tool(cle)
    except Exception:
        return
    bouton = (getattr(vue, "tool_buttons", {}) or {}).get(cle)
    if bouton is not None and bouton.isCheckable():
        bouton.setChecked(True)


def _marquer(bouton, chiffre: str, taille: int) -> None:
    """Peint le chiffre en bas à droite de l'icône du bouton.

    On repart de l'icône existante plutôt que d'ajouter un libellé : la barre d'outils 3D flotte
    au-dessus de la molécule et chaque pixel pris lui est enlevé.
    """
    icone: Optional[QIcon] = bouton.icon()
    if icone is None or icone.isNull():
        return
    source = icone.pixmap(QSize(taille, taille))
    if source.isNull():
        return
    sortie = QPixmap(source)
    sortie.setDevicePixelRatio(source.devicePixelRatio())
    p = QPainter(sortie)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    large = sortie.width() / sortie.devicePixelRatio()
    haut = sortie.height() / sortie.devicePixelRatio()
    police = QFont()
    police.setPixelSize(max(7, int(round(haut * 0.42))))
    police.setBold(True)
    p.setFont(police)
    cadre = QRectF(large * 0.42, haut * 0.40, large * 0.58, haut * 0.60)
    # Un liseré clair derrière le chiffre : l'icône est sombre par endroits, et un chiffre posé
    # dessus sans contraste devient illisible exactement là où on le cherche.
    p.setPen(QColor(255, 255, 255, 220))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        p.drawText(cadre.adjusted(dx, dy, dx, dy), Qt.AlignRight | Qt.AlignBottom, chiffre)
    p.setPen(QColor(35, 38, 45))
    p.drawText(cadre, Qt.AlignRight | Qt.AlignBottom, chiffre)
    p.end()
    bouton.setIcon(QIcon(sortie))
