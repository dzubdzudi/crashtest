"""Frise des étapes d'une dynamique : un cercle par étape, de gauche à droite.

Elle remplace les onglets. Une dynamique n'est pas un ensemble d'onglets qu'on visite dans le désordre :
c'est une suite, et l'état de chaque étape — à faire, en cours, faite, périmée — est l'information qu'on
cherche d'un coup d'œil. Un onglet ne peut pas la montrer ; un cercle coloré, oui.

Quatre états, quatre couleurs :

* **gris** : à faire ;
* **jaune** : en cours ;
* **vert avec une coche** : faite ;
* **orange avec un point d'exclamation** : faite, mais sous d'autres réglages que ceux affichés — c'est
  l'état qui évite de produire sur une équilibration qui ne correspond plus à rien, sans que rien ne le
  dise.
"""
from typing import Callable, Dict, List, Optional, Sequence

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

TODO = "todo"
RUNNING = "running"
DONE = "done"
STALE = "stale"

COLORS = {TODO: (150, 156, 168), RUNNING: (236, 184, 44), DONE: (46, 164, 86), STALE: (232, 138, 36)}
GLYPH = {TODO: "", RUNNING: "", DONE: "✓", STALE: "!"}


class StepCircle(QWidget):
    """Un cercle numéroté, sa ligne de liaison, son nom et son bouton."""

    clicked = Signal(str)
    launch = Signal(str)

    def __init__(self, key: str, number: str, label: str, parent=None):
        super().__init__(parent)
        self.key, self.number, self.label = key, number, label
        self.state = TODO
        self.selected = False
        self.first = False
        self.last = False
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        self.top = QWidget()
        self.top.setMinimumHeight(44)
        self.top.setMaximumHeight(44)
        self.top.paintEvent = self._paint_circle
        v.addWidget(self.top)
        self.name = QLabel(label)
        self.name.setAlignment(Qt.AlignCenter)
        self.name.setWordWrap(True)
        v.addWidget(self.name)
        self.button = QPushButton("▶ Lancer")
        self.button.setMaximumWidth(130)
        self.button.clicked.connect(lambda: self.launch.emit(self.key))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.button)
        row.addStretch(1)
        v.addLayout(row)
        self._restyle()

    def set_state(self, state: str):
        if state != self.state:
            self.state = state
            # Une étape faite se relance : le bouton doit le dire, sinon on hésite à y toucher de peur
            # de perdre ce qui a été calculé.
            self.button.setText("↻ Relancer" if state in (DONE, STALE) else "▶ Lancer")
            self._restyle()

    def set_selected(self, on: bool):
        if on != self.selected:
            self.selected = on
            self._restyle()

    def _restyle(self):
        self.name.setStyleSheet(
            "font-weight:%s;padding:3px 8px;border-radius:4px;background:%s;"
            % ("600" if self.selected else "400",
               "rgba(120,170,230,70)" if self.selected else "transparent"))
        self.top.update()

    def mousePressEvent(self, ev):
        self.clicked.emit(self.key)

    def _paint_circle(self, ev):
        p = QPainter(self.top)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.top.width(), self.top.height()
        cx, cy, r = w / 2.0, h / 2.0, 15.0
        pen = QPen(QColor(190, 195, 205), 2.0)
        p.setPen(pen)
        if not self.first:
            p.drawLine(QPointF(0, cy), QPointF(cx - r - 4, cy))
        if not self.last:
            p.drawLine(QPointF(cx + r + 4, cy), QPointF(w, cy))
        col = QColor(*COLORS.get(self.state, COLORS[TODO]))
        p.setBrush(col)
        p.setPen(QPen(col.darker(118), 1.5))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(QPen(QColor(255, 255, 255)))
        f = QFont()
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter,
                   GLYPH.get(self.state) or self.number)
        p.end()


class StepBar(QWidget):
    """La frise entière. `steps` : [(clé, numéro affiché, nom)]."""

    selected = Signal(str)
    launch = Signal(str)

    def __init__(self, steps: Sequence, parent=None):
        super().__init__(parent)
        self.circles: Dict[str, StepCircle] = {}
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(0)
        for i, (key, number, label) in enumerate(steps):
            c = StepCircle(key, number, label)
            c.first = i == 0
            c.last = i == len(steps) - 1
            c.clicked.connect(self.selected.emit)
            c.launch.connect(self.launch.emit)
            self.circles[key] = c
            lay.addWidget(c, 1)
        self._current = steps[0][0] if steps else ""
        self.select(self._current)

    def select(self, key: str):
        self._current = key
        for k, c in self.circles.items():
            c.set_selected(k == key)

    def current(self) -> str:
        return self._current

    def set_state(self, key: str, state: str):
        c = self.circles.get(key)
        if c is not None:
            c.set_state(state)

    def set_enabled(self, key: str, on: bool):
        c = self.circles.get(key)
        if c is not None:
            c.button.setEnabled(on)

    def set_visible(self, key: str, on: bool):
        """Montre ou cache une étape SANS la retirer.

        La frise porte les étapes des quatre tâches à la fois — production, tirage, fenêtres,
        PMF — parce que les quatre partagent leurs quatre premières étapes et ne diffèrent qu'à
        la cinquième. Les cacher plutôt que reconstruire la frise garde l'état de chacune : on
        peut équilibrer une fois, tirer, puis revenir faire des fenêtres sans rien refaire.
        """
        c = self.circles.get(key)
        if c is not None:
            c.setVisible(bool(on))
            self._raccorder()

    def _raccorder(self):
        """Remet les bouts de ligne aux extrémités VISIBLES.

        Sans cela, le trait de liaison partirait vers un rond caché et la frise se terminerait
        dans le vide.
        """
        vus = [c for c in self.circles.values() if c.isVisible()]
        for i, c in enumerate(vus):
            c.first, c.last = i == 0, i == len(vus) - 1
            c.update()

    def states(self) -> Dict[str, str]:
        return {k: c.state for k, c in self.circles.items()}
