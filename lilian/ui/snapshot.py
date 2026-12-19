"""Capture d'une vue (2D ou 3D) en image haute résolution.

Une capture d'écran ordinaire rend la vue à la résolution de l'écran, soit environ 96 points par pouce :
collée dans un document ou projetée, elle est floue. Ici, la vue est redessinée dans une image plus grande,
sans rien changer à ce qu'elle contient — fond, molécule, orbitales, charges, étiquettes : ce que l'on voit
est ce que l'on obtient, en net.
"""
from typing import Optional

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QImage, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget

SCREEN_DPI = 96.0


def grab(view: QWidget, dpi: int = 600, hide: Optional[list] = None) -> QImage:
    """Redessine `view` dans une image à `dpi`. Les widgets de `hide` (barres d'outils) sont masqués le temps
    de la capture : on veut la scène, pas les boutons posés dessus."""
    scale = max(1.0, float(dpi) / SCREEN_DPI)
    w, h = max(1, view.width()), max(1, view.height())
    img = QImage(int(w * scale), int(h * scale), QImage.Format_ARGB32)
    img.fill(0)
    hidden = []
    for x in (hide or []):
        if x is not None and x.isVisible():
            x.hide()
            hidden.append(x)
    try:
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.scale(scale, scale)
        view.render(p, QPoint(0, 0), QRegion(QRect(0, 0, w, h)))
        p.end()
    finally:
        for x in hidden:
            x.show()
    img.setDotsPerMeterX(int(dpi / 0.0254))
    img.setDotsPerMeterY(int(dpi / 0.0254))
    return img


def copy(view: QWidget, dpi: int = 600, hide: Optional[list] = None) -> None:
    """Met la capture dans le presse-papiers : un Ctrl+V suffit ensuite."""
    QApplication.clipboard().setImage(grab(view, dpi, hide))


def save(view: QWidget, parent: QWidget, default: str = "capture.png", dpi: int = 600,
         hide: Optional[list] = None) -> str:
    out, _ = QFileDialog.getSaveFileName(parent, "Enregistrer l'image", default, "Image PNG (*.png)")
    if out:
        grab(view, dpi, hide).save(out, "PNG")
    return out
