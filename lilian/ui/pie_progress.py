"""Jauge circulaire : un disque gris qui se remplit de bleu dans le sens horaire, comme une horloge.

Une barre horizontale occupe toute la largeur d'une fenêtre pour une seule information, et son extrémité
droite est loin du texte qui dit ce qui se passe. Un cadran tient dans un coin, se lit d'un coup d'œil
depuis l'autre bout de la pièce, et laisse la place au reste.

Le tracé se fait au seizième de degré, l'unité de Qt pour les arcs : 360° valent 5760. Sens horaire
depuis midi, donc angles négatifs à partir de 90°.
"""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

ANNEAU = QColor(70, 76, 90)          # le fond du cadran, ce qui reste à faire
PLEIN = QColor(64, 142, 236)         # ce qui est fait
AIGUILLE = QColor(150, 200, 255)     # le trait qui avance et laisse du bleu derrière lui
TEXTE = QColor(236, 240, 248)


class PieProgress(QWidget):
    """Cadran d'avancement. `setValue(0..100)`, ou `setRange(0, 0)` pour l'allure indéterminée."""

    def __init__(self, parent=None, diametre: int = 86):
        super().__init__(parent)
        self._val = 0.0
        self._indetermine = False
        self._phase = 0.0
        self._d = int(diametre)
        self.setMinimumSize(self._d, self._d)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())

    # ---- même interface qu'une QProgressBar, pour remplacer l'une par l'autre sans rien changer
    def setValue(self, v):
        self._val = max(0.0, min(100.0, float(v)))
        self._indetermine = False
        self.update()

    def value(self) -> float:
        return self._val

    def setRange(self, lo, hi):
        self._indetermine = (lo == 0 and hi == 0)
        self.update()

    def setMaximum(self, hi):
        self.setRange(0, hi)

    def avance_indetermine(self, pas: float = 6.0):
        """Fait tourner l'aiguille quand on ne sait pas où l'on en est."""
        if self._indetermine:
            self._phase = (self._phase + pas) % 360.0
            self.update()

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        cote = min(self.width(), self.height()) - 6
        if cote <= 0:
            p.end()
            return
        r = QRectF((self.width() - cote) / 2.0, (self.height() - cote) / 2.0, cote, cote)
        p.setPen(Qt.NoPen)
        p.setBrush(ANNEAU)
        p.drawEllipse(r)
        depart = 90 * 16                                  # midi
        if self._indetermine:
            p.setBrush(PLEIN)
            p.drawPie(r, int(depart - self._phase * 16), -60 * 16)
        else:
            p.setBrush(PLEIN)
            p.drawPie(r, depart, -int(self._val / 100.0 * 360 * 16))
            if 0.0 < self._val < 100.0:
                # L'aiguille : elle marque la limite du bleu, comme la trotteuse d'une horloge.
                p.setPen(QPen(AIGUILLE, max(1.5, cote / 44.0)))
                p.setBrush(Qt.NoBrush)
                p.drawArc(r, int(depart - self._val / 100.0 * 360 * 16), -16)
        # Le pourcentage au centre, sur un disque de fond pour rester lisible par-dessus le bleu.
        creux = r.adjusted(cote * 0.22, cote * 0.22, -cote * 0.22, -cote * 0.22)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(26, 29, 36))
        p.drawEllipse(creux)
        f = QFont(self.font())
        f.setPointSizeF(max(7.0, cote * 0.21))
        f.setBold(True)
        p.setFont(f)
        p.setPen(TEXTE)
        p.drawText(r, Qt.AlignCenter, "…" if self._indetermine else "%d %%" % round(self._val))
        p.end()
