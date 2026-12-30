"""Capture d'écran de qualité publication : on choisit un rectangle, on obtient un PNG à 600 dpi.

POURQUOI PAS LA CAPTURE DU SYSTÈME
----------------------------------
La capture du système prend les pixels de l'écran : à 96 points par pouce, une figure de dix
centimètres de large fait 378 pixels, et elle est floue dès qu'on l'imprime. Ici, on ne capture pas
l'écran : on redemande à Qt de DESSINER la zone choisie à six fois sa taille. Le texte, les traits
et les courbes sont alors recalculés à cette résolution au lieu d'être agrandis — c'est la différence
entre une image utilisable dans un article et une image qu'un relecteur refuse.

L'image part aussi dans le presse-papiers : la plupart du temps on la colle tout de suite, et passer
par un fichier pour cela serait un détour.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QPoint, QRect, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QGuiApplication, QImage, QKeySequence, QPainter, QPen, QPixmap,
                           QShortcut)
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


#: Facteur de rendu. 96 dpi × 6,25 = 600 dpi, la résolution demandée par la plupart des revues.
ECHELLE_600 = 600.0 / 96.0


class Voile(QWidget):
    """Le calque transparent sur lequel on trace le rectangle à capturer.

    Il couvre toute la fenêtre et prend tous les clics : c'est ainsi que « les boutons sont
    désactivés » pendant la capture, sans avoir à les parcourir un par un pour les éteindre puis les
    rallumer — ce qui laisserait l'interface dans un drôle d'état si quelque chose tournait mal au
    milieu.
    """

    fini = Signal(object)                     # QRect en coordonnées de la fenêtre, ou None

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setGeometry(parent.rect())
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.depart: Optional[QPoint] = None
        self.courant: Optional[QPoint] = None
        self.raise_()
        self.show()
        self.setFocus()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        voile = QColor(20, 24, 32, 90)
        if self.depart is None or self.courant is None:
            p.fillRect(self.rect(), voile)
            p.setPen(QPen(QColor(255, 255, 255, 220)))
            p.drawText(self.rect(), Qt.AlignCenter,
                       _tr("Clique un coin, puis le coin opposé.\nÉchap annule."))
            return
        r = QRect(self.depart, self.courant).normalized()
        # Le voile partout SAUF dans le rectangle : on voit exactement ce qu'on va capturer.
        for bout in (QRect(0, 0, self.width(), r.top()),
                     QRect(0, r.bottom() + 1, self.width(), self.height() - r.bottom()),
                     QRect(0, r.top(), r.left(), r.height()),
                     QRect(r.right() + 1, r.top(), self.width() - r.right(), r.height())):
            p.fillRect(bout, voile)
        p.setPen(QPen(QColor(255, 255, 255), 1.4))
        p.drawRect(r)
        p.setPen(QPen(QColor(255, 255, 255, 230)))
        p.drawText(QRectF(r.left(), max(0, r.top() - 20), 320, 18), Qt.AlignLeft,
                   _tr("%d × %d px  →  %d × %d à 600 dpi")
                   % (r.width(), r.height(), int(r.width() * ECHELLE_600),
                      int(r.height() * ECHELLE_600)))

    def mousePressEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        if self.depart is None:
            self.depart = ev.position().toPoint()
            self.courant = self.depart
            self.update()
        else:
            r = QRect(self.depart, ev.position().toPoint()).normalized()
            self.fini.emit(r if r.width() > 4 and r.height() > 4 else None)

    def mouseMoveEvent(self, ev):
        if self.depart is not None:
            self.courant = ev.position().toPoint()
            self.update()

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.fini.emit(None)


class Captureur(QObject):
    """Installe le raccourci et mène la capture du début à la fin."""

    def __init__(self, fenetre: QWidget, touche: str = "P"):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.voile: Optional[Voile] = None
        self.raccourci = QShortcut(QKeySequence(touche), fenetre)
        self.raccourci.setContext(Qt.ApplicationShortcut)
        self.raccourci.activated.connect(self.commencer)
        self.actif = False

    def commencer(self):
        if self.actif:
            return
        # Un raccourci d'une seule lettre ne doit pas se déclencher pendant qu'on écrit : la touche
        # « p » d'un nom de fichier ou d'un SMILES appartient au champ de saisie, pas à la capture.
        foyer = QApplication.focusWidget()
        if foyer is not None and foyer.inherits("QLineEdit") or \
                (foyer is not None and foyer.inherits("QAbstractSpinBox")) or \
                (foyer is not None and foyer.inherits("QPlainTextEdit")) or \
                (foyer is not None and foyer.inherits("QTextEdit")):
            return
        self.actif = True
        self.voile = Voile(self.fenetre)
        self.voile.fini.connect(self._termine)

    def _termine(self, rect):
        if self.voile is not None:
            self.voile.hide()
            self.voile.setParent(None)
            self.voile.deleteLater()
            self.voile = None
        self.actif = False
        if rect is None:
            return
        try:
            img = rendre(self.fenetre, rect, ECHELLE_600)
        except Exception as e:
            QMessageBox.warning(self.fenetre, "Capture", _tr("La capture a échoué :\n%s") % tr_erreur(e))
            return
        QGuiApplication.clipboard().setImage(img)
        dest, _f = QFileDialog.getSaveFileName(self.fenetre, "Capture 600 dpi", "capture.png",
                                               "Image PNG (*.png)")
        if dest:
            if not dest.lower().endswith(".png"):
                dest += ".png"
            img.save(dest)
            self.fenetre.statusBar().showMessage(
                _tr("Capture écrite (%d × %d, 600 dpi) et copiée : %s") % (img.width(), img.height(),
                                                                      dest), 8000) \
                if hasattr(self.fenetre, "statusBar") else None
        else:
            if hasattr(self.fenetre, "statusBar"):
                self.fenetre.statusBar().showMessage(
                    _tr("Capture copiée dans le presse-papiers (%d × %d, 600 dpi).")
                    % (img.width(), img.height()), 8000)


def rendre(fenetre: QWidget, rect: QRect, echelle: float) -> QImage:
    """Redessine la zone à l'échelle demandée, plutôt que d'agrandir des pixels.

    `QWidget.render` dessine le widget dans l'image qu'on lui donne, avec la transformation qu'on a
    posée sur le peintre. En posant une mise à l'échelle avant, tout est tracé à la résolution
    finale : les textes sont rendus à 600 dpi, les traits restent nets, les dégradés ne font pas
    d'escaliers.
    """
    larg = max(1, int(rect.width() * echelle))
    haut = max(1, int(rect.height() * echelle))
    img = QImage(larg, haut, QImage.Format_RGB32)
    dpm = int(round(96.0 * echelle / 0.0254))
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    img.fill(QColor(255, 255, 255))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.scale(echelle, echelle)
    p.translate(-rect.topLeft())
    fenetre.render(p, QPoint(0, 0), QRect(0, 0, fenetre.width(), fenetre.height()),
                   QWidget.DrawChildren)
    p.end()
    return img
