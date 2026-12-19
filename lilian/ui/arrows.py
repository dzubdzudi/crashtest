"""Flèches de réaction (dessin pur QPainter) : types disponibles pour l'éditeur 2D et les icônes."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPen, QPolygonF

ARROW_KINDS = [
    ("fwd", "Flèche de réaction  →"),
    ("dash", "Flèche pointillée  ⇢"),
    ("both", "Résonance  ↔"),
    ("eq", "Équilibre  ⇌"),
    ("retro", "Rétrosynthèse  ⇒"),
    ("curve", "Flèche courbe (paire d'électrons)"),
    ("hook", "Demi-flèche courbe (radical)"),
    ("no", "Pas de réaction (barrée)"),
]


def _head(p, tip, ang, size, half=0):
    """Pointe de flèche pleine (half = +1/−1 : une seule moitié, pour les radicaux)."""
    a1, a2 = ang + math.radians(150), ang - math.radians(150)
    p1 = QPointF(tip.x() + size * math.cos(a1), tip.y() + size * math.sin(a1))
    p2 = QPointF(tip.x() + size * math.cos(a2), tip.y() + size * math.sin(a2))
    if half == 1:
        poly = QPolygonF([tip, p1, QPointF((tip.x() + p1.x()) / 2 - 0, (tip.y() + p1.y()) / 2)])
        poly = QPolygonF([tip, p1, QPointF(tip.x() + size * 0.35 * math.cos(ang + math.pi),
                                           tip.y() + size * 0.35 * math.sin(ang + math.pi))])
    elif half == -1:
        poly = QPolygonF([tip, p2, QPointF(tip.x() + size * 0.35 * math.cos(ang + math.pi),
                                           tip.y() + size * 0.35 * math.sin(ang + math.pi))])
    else:
        poly = QPolygonF([tip, p1, p2])
    p.setBrush(p.pen().color())
    p.drawPolygon(poly)


def _line_arrow(p, a, b, size, half=0, head=True):
    p.drawLine(a, b)
    if head:
        _head(p, b, math.atan2(b.y() - a.y(), b.x() - a.x()), size, half)


def draw_arrow(p, kind, a, b, color, width=2.0):
    """Dessine une flèche de `a` vers `b` (QPointF) avec le QPainter p."""
    p.save()
    pen = QPen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    L = math.hypot(b.x() - a.x(), b.y() - a.y())
    if L < 3:
        p.restore()
        return
    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
    nx, ny = -math.sin(ang), math.cos(ang)
    size = min(11.0, max(6.0, L * 0.25))
    if kind == "fwd":
        _line_arrow(p, a, b, size)
    elif kind == "dash":
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawLine(a, b)
        pen.setStyle(Qt.SolidLine)
        p.setPen(pen)
        _head(p, b, ang, size)
    elif kind == "both":
        p.drawLine(a, b)
        _head(p, b, ang, size)
        _head(p, a, ang + math.pi, size)
    elif kind == "eq":
        o = 3.0
        a1, b1 = QPointF(a.x() + nx * o, a.y() + ny * o), QPointF(b.x() + nx * o, b.y() + ny * o)
        a2, b2 = QPointF(a.x() - nx * o, a.y() - ny * o), QPointF(b.x() - nx * o, b.y() - ny * o)
        _line_arrow(p, a1, b1, size, half=1)
        _line_arrow(p, b2, a2, size, half=1)
    elif kind == "retro":
        o = 3.0
        for s in (1, -1):
            a1, b1 = QPointF(a.x() + nx * o * s, a.y() + ny * o * s), QPointF(b.x() + nx * o * s, b.y() + ny * o * s)
            p.drawLine(a1, QPointF(b1.x() - math.cos(ang) * size * 0.6, b1.y() - math.sin(ang) * size * 0.6))
        p.setBrush(Qt.NoBrush)
        h = size
        t1 = QPointF(b.x() - math.cos(ang) * h + nx * h * 0.9, b.y() - math.sin(ang) * h + ny * h * 0.9)
        t2 = QPointF(b.x() - math.cos(ang) * h - nx * h * 0.9, b.y() - math.sin(ang) * h - ny * h * 0.9)
        p.drawLine(t1, b)
        p.drawLine(t2, b)
    elif kind in ("curve", "hook"):
        mid = QPointF((a.x() + b.x()) / 2 + nx * L * 0.35, (a.y() + b.y()) / 2 + ny * L * 0.35)
        path = QPainterPath(a)
        path.quadTo(mid, b)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        end_ang = math.atan2(b.y() - mid.y(), b.x() - mid.x())
        _head(p, b, end_ang, size, half=1 if kind == "hook" else 0)
    elif kind == "no":
        _line_arrow(p, a, b, size)
        m = QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
        d = 7.0
        p.drawLine(QPointF(m.x() - d, m.y() - d), QPointF(m.x() + d, m.y() + d))
        p.drawLine(QPointF(m.x() - d, m.y() + d), QPointF(m.x() + d, m.y() - d))
    p.restore()
