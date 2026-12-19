"""Séparateurs réglables : chaque bloc d'un panneau peut être agrandi ou rétréci à la souris.

Un panneau de Lilian empile plusieurs blocs : la configuration du calcul, les résultats, le journal, une
vue 3D. Leurs hauteurs étaient fixées à la construction, et aucune ne convenait à tout le monde : quand on
règle un calcul on veut voir la configuration, quand on lit les résultats on veut de la place pour le
tableau, et quand ça échoue on veut un grand journal.

`split_vertical` reprend des blocs déjà posés dans une disposition verticale et les replace dans un
QSplitter, sans rien changer d'autre : mêmes widgets, mêmes signaux, même ordre. Une poignée apparaît
entre chaque bloc, le curseur se change en flèche double, et un double-clic sur la poignée rend au bloc
sa taille d'origine.
"""
from typing import List, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QBoxLayout, QSplitter, QSplitterHandle, QWidget

HANDLE = """
QSplitter::handle { background: rgba(255,255,255,0.07); }
QSplitter::handle:horizontal { width: 7px; }
QSplitter::handle:vertical { height: 7px; }
QSplitter::handle:hover { background: #4b93d1; }
QSplitter::handle:pressed { background: #2f78b8; }
"""


class _Splitter(QSplitter):
    """QSplitter dont un double-clic sur une poignée rétablit les proportions de départ."""

    def __init__(self, orientation, parent=None):
        super().__init__(orientation, parent)
        self._home: Optional[List[int]] = None

    def remember(self):
        self._home = self.sizes()

    def createHandle(self):
        h = QSplitterHandle(self.orientation(), self)
        h.setToolTip("Glisser pour régler la taille des blocs — double-clic pour revenir à la disposition "
                     "de départ")
        return h

    def mouseDoubleClickEvent(self, e):           # pragma: no cover - interaction
        if self._home:
            self.setSizes(self._home)
        super().mouseDoubleClickEvent(e)


def split_vertical(layout: QBoxLayout, widgets: Sequence[QWidget], stretch: Sequence[int] = (),
                   minimums: Sequence[int] = ()) -> QSplitter:
    """Replace `widgets` (déjà dans `layout`) dans un séparateur vertical inséré à leur place.

    `stretch` donne les proportions de départ, `minimums` la hauteur sous laquelle un bloc ne descend pas.
    Un bloc peut être réduit jusqu'à disparaître si son minimum est 0, ce qui est voulu : on veut pouvoir
    escamoter le journal.
    """
    widgets = [w for w in widgets if w is not None]
    if len(widgets) < 2:
        return None
    at = layout.indexOf(widgets[0])
    sp = _Splitter(Qt.Vertical)
    sp.setStyleSheet(HANDLE)
    sp.setChildrenCollapsible(True)
    sp.setHandleWidth(7)
    for k, w in enumerate(widgets):
        layout.removeWidget(w)
        w.setParent(None)
        # Une hauteur maximale posée ailleurs (le journal était bridé à 72 px) empêcherait d'agrandir.
        w.setMaximumHeight(16777215)
        sp.addWidget(w)
        if k < len(minimums):
            w.setMinimumHeight(int(minimums[k]))
    for k, s in enumerate(stretch):
        if k < sp.count():
            sp.setStretchFactor(k, int(s))
    layout.insertWidget(max(0, at), sp, 1)
    sp.remember()
    return sp


def split_tabs(container: QWidget, left: QWidget, right: QWidget, ratio: float = 0.5) -> QSplitter:
    """Sépare deux blocs côte à côte (par exemple le tableau des poses et le diagramme) de façon réglable."""
    sp = _Splitter(Qt.Horizontal, container)
    sp.setStyleSheet(HANDLE)
    sp.setHandleWidth(7)
    sp.addWidget(left)
    sp.addWidget(right)
    sp.setStretchFactor(0, max(1, int(round(ratio * 10))))
    sp.setStretchFactor(1, max(1, int(round((1 - ratio) * 10))))
    sp.remember()
    return sp
