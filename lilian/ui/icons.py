"""Icônes dessinées en code (pas de fichiers image) : outils 3D façon Avogadro 2, outils 2D, cycles."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from lilian.ui.arrows import draw_arrow

_cache = {}
S = 32


def _pt(x, y):
    return QPointF(x, y)


def _arrow(p, a, b, size=5):
    p.drawLine(a, b)
    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
    for s in (1, -1):
        t = ang + math.pi + s * math.radians(28)
        p.drawLine(b, QPointF(b.x() + size * math.cos(t), b.y() + size * math.sin(t)))


def _poly(n, cx, cy, r, rot=-90):
    return [QPointF(cx + r * math.cos(math.radians(rot + 360 * k / n)),
                    cy + r * math.sin(math.radians(rot + 360 * k / n))) for k in range(n)]


def _text(p, txt, size=11, bold=True):
    f = QFont()
    f.setPixelSize(size)
    f.setBold(bold)
    p.setFont(f)
    p.drawText(QRectF(0, 0, S, S), Qt.AlignCenter, txt)


def _draw(p, name, fg):
    pen = QPen(fg, 2)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if name == "nav":                                   # navigation : quatre flèches
        c = 16
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            _arrow(p, _pt(c + dx * 2, c + dy * 2), _pt(c + dx * 12, c + dy * 12), 5)
    elif name == "pencil":
        p.setBrush(fg)
        p.drawPolygon(QPolygonF([_pt(6, 26), _pt(8, 19), _pt(23, 4), _pt(28, 9), _pt(13, 24)]))
        p.setBrush(Qt.NoBrush)
        p.drawLine(_pt(20, 7), _pt(25, 12))
    elif name == "eraser":
        p.drawPolygon(QPolygonF([_pt(4, 20), _pt(16, 6), _pt(27, 15), _pt(17, 27), _pt(10, 27)]))
        p.drawLine(_pt(10, 12), _pt(22, 22))
    elif name == "select":                              # sélection de zone
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        p.drawRect(QRectF(4, 6, 20, 17))
        pen.setStyle(Qt.SolidLine)
        p.setPen(pen)
        p.setBrush(fg)
        p.drawPolygon(QPolygonF([_pt(17, 15), _pt(17, 29), _pt(21, 25), _pt(25, 30), _pt(27, 28), _pt(23, 23), _pt(28, 22)]))
    elif name == "move":                                # déplacer atome / sélection
        p.setBrush(fg)
        p.drawEllipse(QPointF(16, 16), 4, 4)
        p.setBrush(Qt.NoBrush)
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            _arrow(p, _pt(16 + dx * 6, 16 + dy * 6), _pt(16 + dx * 13, 16 + dy * 13), 4)
    elif name == "ruler":                               # mesure
        p.save()
        p.translate(16, 16)
        p.rotate(-35)
        p.drawRect(QRectF(-14, -5, 28, 10))
        for k in range(-10, 12, 5):
            p.drawLine(_pt(k, -5), _pt(k, 0 if k % 10 else 2))
        p.restore()
    elif name == "hand":
        for k, (x, h) in enumerate(((8, 11), (12, 14), (16, 15), (20, 13))):
            p.drawRoundedRect(QRectF(x, 16 - h, 3.4, h), 1.7, 1.7)
        p.drawRoundedRect(QRectF(7, 14, 17, 12), 5, 5)
        p.drawLine(_pt(7, 18), _pt(4, 14))
    elif name == "smile":
        p.drawEllipse(QPointF(16, 16), 12, 12)
        p.setBrush(fg)
        p.drawEllipse(QPointF(11.5, 12.5), 1.4, 1.4)
        p.drawEllipse(QPointF(20.5, 12.5), 1.4, 1.4)
        p.setBrush(Qt.NoBrush)
        path = QPainterPath(_pt(10, 18))
        path.quadTo(_pt(16, 26), _pt(22, 18))
        p.drawPath(path)
    elif name == "logp":
        _text(p, "logP", 11)
    elif name == "nmr":
        _text(p, "NMR", 10)
    elif name == "brush":
        p.drawLine(_pt(25, 4), _pt(13, 16))
        p.setBrush(fg)
        path = QPainterPath(_pt(13, 16))
        path.quadTo(_pt(5, 17), _pt(5, 27))
        path.quadTo(_pt(15, 26), _pt(17, 19))
        path.closeSubpath()
        p.drawPath(path)
    elif name == "plusminus":
        _text(p, "+ −", 15)
    elif name == "arrows":
        draw_arrow(p, "fwd", _pt(3, 16), _pt(29, 16), fg, 2)
    elif name == "plus":                                # charge + entourée
        p.drawEllipse(QPointF(16, 16), 11, 11)
        p.drawLine(_pt(16, 10), _pt(16, 22))
        p.drawLine(_pt(10, 16), _pt(22, 16))
    elif name == "minus":                               # charge − entourée
        p.drawEllipse(QPointF(16, 16), 11, 11)
        p.drawLine(_pt(10, 16), _pt(22, 16))
    elif name == "radical":                             # radical : « A » avec son point
        f = QFont()
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(2, 4, 20, 24), Qt.AlignCenter, "A")
        p.setBrush(fg)
        p.drawEllipse(QPointF(25, 9), 2.6, 2.6)
    elif name == "lp":                                  # doublet non liant : « A » avec son trait à côté
        f = QFont()
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(6, 9, 20, 22), Qt.AlignCenter, "A")
        p.drawLine(_pt(10, 8), _pt(22, 8))                       # trait À PLAT, au-dessus du A, centré
    elif name == "txt":
        _text(p, "Txt", 12)
    elif name == "pains":
        _text(p, "PAINS", 8)
    elif name == "config":
        _text(p, "R/S", 11)
    elif name == "analyse":
        _text(p, "Anal.", 9)
    elif name == "tools3d":
        _text(p, "Tool", 11)
    elif name == "smi":
        _text(p, "SMI", 11)
    elif name == "pka":
        _text(p, "pKa", 11)
    elif name == "hshow":
        _text(p, "H", 17)
    elif name == "clean":
        _text(p, "✦", 18, False)
    elif name == "to3d":
        _text(p, "→3D", 11)
    elif name == "fit":
        p.drawRect(QRectF(6, 6, 20, 20))
        _arrow(p, _pt(16, 16), _pt(24, 8), 4)
    elif name == "relax":
        _text(p, "⟳", 20, False)
    elif name == "addh":
        _text(p, "+H", 14)
    elif name == "rmh":
        _text(p, "−H", 14)
    elif name.startswith("ring"):
        n = int(name[4:])
        p.drawPolygon(QPolygonF(_poly(n, 16, 16, 12)))
    elif name == "benz":
        pts = _poly(6, 16, 16, 12)
        p.drawPolygon(QPolygonF(pts))
        p.drawEllipse(QPointF(16, 16), 6.5, 6.5)
    elif name == "cpd":                                 # cyclopentadiényle : pentagone + 2 doubles
        pts = _poly(5, 16, 16, 12)
        p.drawPolygon(QPolygonF(pts))
        for a, b in ((0, 1), (2, 3)):
            m = QPointF((pts[a].x() + pts[b].x()) / 2 * 0.0 + 16 + (pts[a].x() + pts[b].x() - 32) * 0.40,
                        16 + (pts[a].y() + pts[b].y() - 32) * 0.40)
            p.drawLine(QPointF(16 + (pts[a].x() - 16) * 0.72, 16 + (pts[a].y() - 16) * 0.72),
                       QPointF(16 + (pts[b].x() - 16) * 0.72, 16 + (pts[b].y() - 16) * 0.72))
    elif name == "naph":
        for cx in (10.5, 21.5):
            p.drawPolygon(QPolygonF(_poly(6, cx, 16, 7.5, rot=0)))
    elif name.startswith("arrow_"):
        draw_arrow(p, name[6:], _pt(3, 20), _pt(29, 12), fg, 2)
    elif name == "bond1":
        p.drawLine(_pt(5, 25), _pt(27, 7))
    elif name == "wedge":
        p.setBrush(fg)
        p.drawPolygon(QPolygonF([_pt(5, 16), _pt(27, 8), _pt(27, 24)]))
    elif name == "hash":
        for k in range(1, 8):
            t = k / 8
            x = 5 + 22 * t
            h = 8 * t
            p.drawLine(_pt(x, 16 - h), _pt(x, 16 + h))
    else:
        _text(p, name[:3], 11)


def icon(name: str, color=(40, 40, 40), size: int = 28) -> QIcon:
    key = (name, color, size)
    if key in _cache:
        return _cache[key]
    pm = QPixmap(S * 2, S * 2)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2, 2)
    _draw(p, name, QColor(*color))
    p.end()
    ic = QIcon(pm)
    _cache[key] = ic
    return ic
