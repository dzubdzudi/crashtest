"""Mise en page qui passe à la ligne quand la largeur manque.

POURQUOI CE MODULE EXISTE
-------------------------
Une `QHBoxLayout` n'a pas de largeur minimale propre : elle prend la SOMME des largeurs minimales
de ce qu'elle contient. Une rangée de huit cases à cocher impose donc au bas mot sept cents pixels
à toute la fenêtre qui la contient, et la poignée de redimensionnement refuse d'aller plus loin,
sans rien dire. La fenêtre du diagramme d'interactions ne pouvait pas être rétrécie pour cette
raison, et pour elle seule : rien n'y fixait de largeur, c'était une rangée qui ne se repliait pas.

Cette mise en page fait ce qu'on attend : elle pose les éléments de gauche à droite, et dès que la
largeur restante ne suffit plus, elle descend d'une ligne. Sa largeur minimale est celle de son
élément le plus large, pas de leur somme — la fenêtre redevient librement rétrécissable.

Sa hauteur dépend de sa largeur (plus c'est étroit, plus il y a de lignes), ce que Qt appelle
`hasHeightForWidth`. Sans cela, la fenêtre réserverait la hauteur d'une seule ligne et les lignes
suivantes seraient coupées.
"""

from PySide6.QtCore import QMargins, QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QSizePolicy


class Enrouler(QLayout):
    """Range les éléments de gauche à droite et passe à la ligne quand la place manque."""

    def __init__(self, parent=None, marge: int = 0, ecart: int = 6):
        super().__init__(parent)
        self._items = []
        self._ecart = int(ecart)
        self.setContentsMargins(QMargins(marge, marge, marge, marge))

    # ---------------------------------------------------------------- obligations de QLayout
    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(Qt.Orientation(0))

    # ---------------------------------------------------------------- hauteur selon la largeur
    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, largeur):
        return self._poser(QRect(0, 0, largeur, 0), essai=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._poser(rect, essai=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        """La largeur du plus large élément, et NON leur somme : c'est tout l'intérêt."""
        s = QSize(0, 0)
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return s + QSize(m.left() + m.right(), m.top() + m.bottom())

    # ---------------------------------------------------------------- placement
    def _poser(self, rect, essai: bool) -> int:
        m = self.contentsMargins()
        utile = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, hauteur_ligne = utile.x(), utile.y(), 0
        for it in self._items:
            w = it.widget()
            if w is not None and not w.isVisibleTo(w.parentWidget()):
                continue
            taille = it.sizeHint()
            suivant = x + taille.width()
            if suivant > utile.right() + 1 and hauteur_ligne > 0:   # on descend d'une ligne
                x = utile.x()
                y = y + hauteur_ligne + self._ecart
                suivant = x + taille.width()
                hauteur_ligne = 0
            if not essai:
                it.setGeometry(QRect(QPoint(x, y), taille))
            x = suivant + self._ecart
            hauteur_ligne = max(hauteur_ligne, taille.height())
        return y + hauteur_ligne - rect.y() + m.bottom()


def enrouler_ces_widgets(widgets, marge: int = 0, ecart: int = 6) -> Enrouler:
    """Raccourci : une mise en page enroulée contenant déjà `widgets`."""
    lay = Enrouler(None, marge, ecart)
    for w in widgets:
        lay.addWidget(w)
    return lay
