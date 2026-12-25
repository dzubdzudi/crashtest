# -*- coding: utf-8 -*-
"""Fenêtre de rapport d'une dynamique : les résultats en grand, et une figure publiable.

POURQUOI UNE FENÊTRE À PART. Une dynamique se regarde quand elle est finie, pas pendant. À ce
moment-là, le panneau de réglages ne sert plus à rien et les courbes ont besoin de toute la place :
une courbe de RMSD haute de cent pixels ne distingue pas une dérive d'un bruit.

POURQUOI DESSINÉE ET NON RENDUE PAR UN NAVIGATEUR. La même peinture sert à l'écran et au fichier :
le bouton d'enregistrement redessine exactement la même figure à 600 points par pouce, de sorte que
ce qu'on envoie à une revue est ce qu'on a regardé. Passer par une page web obligerait à
photographier l'écran, c'est-à-dire à livrer une image d'écran dans un article.

La page HTML reste produite à côté, pour être envoyée à quelqu'un ; elle s'ouvre d'un bouton.
"""
from typing import Dict, List, Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from lilian.traduction import tr_texte as _tr

#: Couleurs des séries, dans l'ordre. Lisibles côte à côte et distinguables en noir et blanc.
COULEURS = [(31, 119, 180), (214, 39, 40), (44, 160, 44), (148, 103, 189), (224, 138, 0)]
FOND = (255, 255, 255)
TRAIT = (205, 211, 218)
TEXTE = (29, 29, 31)
DOUX = (102, 102, 119)


def _graduations(lo: float, hi: float, n: int) -> List[float]:
    """Des graduations rondes : un axe gradué en 0,037 ne se lit pas."""
    etendue = (hi - lo) or 1.0
    brut = etendue / max(1, n)
    import math
    p = 10 ** math.floor(math.log10(brut)) if brut > 0 else 1.0
    q = brut / p
    pas = (1 if q < 1.5 else 2 if q < 3 else 5 if q < 7 else 10) * p
    out, v = [], math.ceil(lo / pas - 1e-9) * pas
    while v <= hi + pas * 1e-6:
        out.append(round(v, 10))
        v += pas
    return out


class RapportMd(QDialog):
    """Le rapport d'une dynamique, en grand, avec de quoi l'expliquer et l'emporter."""

    def __init__(self, parent, donnees: Dict, dossier: str = "", html_path: str = ""):
        super().__init__(parent)
        self.donnees = donnees or {}
        self.dossier = dossier
        self.html_path = html_path
        self.setWindowTitle(_tr("Rapport de dynamique moléculaire"))
        self.setWindowState(self.windowState() | Qt.WindowMaximized)

        dehors = QVBoxLayout(self)
        barre = QHBoxLayout()
        titre = QLabel("<b>%s</b>" % _tr("Molecular dynamics report"))
        titre.setStyleSheet("font-size:17px")
        barre.addWidget(titre)
        barre.addStretch(1)

        self.b_aide = QPushButton("?")
        self.b_aide.setFixedWidth(34)
        self.b_aide.setToolTip(_tr("Comment ces chiffres sont calculés"))
        self.b_aide.clicked.connect(self._aide)
        barre.addWidget(self.b_aide)

        self.b_png = QPushButton(_tr("Enregistrer la figure (PNG 600 dpi)"))
        self.b_png.clicked.connect(self._enregistrer_png)
        barre.addWidget(self.b_png)

        self.b_html = QPushButton(_tr("Ouvrir le rapport HTML"))
        self.b_html.clicked.connect(self._ouvrir_html)
        self.b_html.setEnabled(bool(html_path))
        barre.addWidget(self.b_html)

        b_fermer = QPushButton(_tr("Fermer"))
        b_fermer.clicked.connect(self.accept)
        barre.addWidget(b_fermer)
        dehors.addLayout(barre)

        self.vue = VueRapport(self.donnees)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(self.vue)
        dehors.addWidget(zone, 1)

    # ------------------------------------------------------------------ actions
    def _aide(self):
        QMessageBox.information(self, _tr("Comment ces chiffres sont calculés"),
                                self.donnees.get("method", _tr("Pas d'explication disponible.")))

    def _ouvrir_html(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        if self.html_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.html_path)))

    def _enregistrer_png(self):
        depart = str(self.dossier or "") + "/md_report.png" if self.dossier else "md_report.png"
        chemin, _f = QFileDialog.getSaveFileName(self, _tr("Enregistrer la figure"), depart,
                                                 "PNG (*.png)")
        if not chemin:
            return
        img = self.vue.image(dpi=600)
        if img.save(chemin, "PNG"):
            QMessageBox.information(self, _tr("Figure enregistrée"),
                                    _tr("%d × %d pixels, 600 dpi — prête pour une publication.")
                                    % (img.width(), img.height()))
        else:
            QMessageBox.warning(self, _tr("Figure"), _tr("L'enregistrement a échoué."))


class VueRapport(QWidget):
    """La peinture du rapport : cartes en haut, courbes dessous. Une seule routine pour les deux
    usages — l'écran et le fichier — afin que la figure publiée soit celle qu'on a regardée."""

    LARGEUR = 1180
    H_CARTE = 86
    H_COURBE = 300

    def __init__(self, donnees: Dict, parent=None):
        super().__init__(parent)
        self.donnees = donnees or {}
        n = max(1, len(self.donnees.get("charts") or []))
        lignes = (n + 1) // 2
        self.setMinimumSize(self.LARGEUR, self.H_CARTE + 70 + lignes * self.H_COURBE + 60)

    # ------------------------------------------------------------------ peinture
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.fillRect(self.rect(), QColor(*FOND))
        self._peindre(p, 1.0, self.width())
        p.end()

    def image(self, dpi: int = 600) -> QImage:
        """La même figure, à la résolution demandée."""
        echelle = max(1.0, dpi / 96.0)
        w = int(self.LARGEUR * echelle)
        h = int(self.minimumHeight() * echelle)
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor(*FOND))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.scale(echelle, echelle)
        self._peindre(p, 1.0, self.LARGEUR)
        p.end()
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        return img

    def _peindre(self, p: QPainter, _s: float, largeur: int):
        y = 14
        cartes = self.donnees.get("cards") or []
        if cartes:
            y = self._cartes(p, cartes, largeur, y) + 18
        avert = self.donnees.get("warning") or ""
        if avert:
            p.setPen(QColor(179, 92, 0))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(16, y, largeur - 32, 34), Qt.TextWordWrap, avert)
            y += 36
        hb = self.donnees.get("hbonds_text") or ""
        if hb:
            p.setPen(QColor(*DOUX))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(16, y, largeur - 32, 34), Qt.TextWordWrap, hb)
            y += 38
        for i, cfg in enumerate(self.donnees.get("charts") or []):
            col = i % 2
            if col == 0 and i:
                y += self.H_COURBE
            x = 16 + col * ((largeur - 44) / 2 + 12)
            self._courbe(p, cfg, QRectF(x, y, (largeur - 44) / 2, self.H_COURBE - 16))
        return y

    def _cartes(self, p: QPainter, cartes, largeur: int, y: int) -> int:
        n = len(cartes)
        w = (largeur - 32 - 12 * (n - 1)) / max(1, n)
        for i, (cle, val, sous) in enumerate(cartes):
            r = QRectF(16 + i * (w + 12), y, w, self.H_CARTE)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(244, 245, 247))
            p.drawRoundedRect(r, 9, 9)
            p.setBrush(Qt.NoBrush)
            p.setPen(QColor(*DOUX))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(r.left() + 11, r.top() + 7, r.width() - 22, 16), Qt.AlignLeft, cle)
            p.setPen(QColor(*TEXTE))
            p.setFont(QFont("Segoe UI", 15, QFont.DemiBold))
            p.drawText(QRectF(r.left() + 11, r.top() + 25, r.width() - 22, 26), Qt.AlignLeft, val)
            p.setPen(QColor(*DOUX))
            p.setFont(QFont("Segoe UI", 8))
            p.drawText(QRectF(r.left() + 11, r.top() + 54, r.width() - 22, 28),
                       Qt.TextWordWrap, sous)
        return y + self.H_CARTE

    def _courbe(self, p: QPainter, cfg: Dict, r: QRectF):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(248, 249, 251))
        p.drawRoundedRect(r, 9, 9)
        p.setBrush(Qt.NoBrush)
        p.setPen(QColor(*TEXTE))
        p.setFont(QFont("Segoe UI", 10, QFont.DemiBold))
        p.drawText(QRectF(r.left() + 12, r.top() + 8, r.width() - 24, 18), Qt.AlignLeft,
                   cfg.get("title", ""))

        series = [s for s in (cfg.get("series") or []) if s.get("x") and s.get("y")]
        if not series:
            p.setPen(QColor(*DOUX))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(r, Qt.AlignCenter, _tr("Pas de données."))
            return

        xs = [v for s in series for v in s["x"] if v is not None]
        ys = [v for s in series for v in s["y"] if v is not None]
        x0, x1 = min(xs), max(xs)
        y0 = min(ys) if cfg.get("signed") else min(0.0, min(ys))
        y1 = max(ys)
        if x1 == x0:
            x1 = x0 + 1
        y1 += (y1 - y0) * 0.06 or 1.0

        # légende
        p.setFont(QFont("Segoe UI", 8))
        lx = r.left() + 12
        for i, s in enumerate(series):
            c = QColor(*COULEURS[i % len(COULEURS)])
            p.setBrush(c)
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(lx, r.top() + 30, 9, 9), 2, 2)
            p.setBrush(Qt.NoBrush)
            p.setPen(QColor(*DOUX))
            nom = s.get("name", "")
            p.drawText(QRectF(lx + 13, r.top() + 26, 200, 16), Qt.AlignLeft, nom)
            lx += 26 + 6.2 * len(nom)

        cadre = QRectF(r.left() + 52, r.top() + 48, r.width() - 68, r.height() - 92)
        sx = lambda v: cadre.left() + (v - x0) / (x1 - x0) * cadre.width()
        sy = lambda v: cadre.bottom() - (v - y0) / (y1 - y0) * cadre.height()

        p.setFont(QFont("Segoe UI", 8))
        for v in _graduations(y0, y1, 5):
            yy = sy(v)
            if not (cadre.top() - 1 <= yy <= cadre.bottom() + 1):
                continue
            p.setPen(QPen(QColor(*TRAIT), 0.6))
            p.drawLine(QRectF(cadre.left(), yy, cadre.width(), 0).toRect().topLeft(),
                       QRectF(cadre.left(), yy, cadre.width(), 0).toRect().topRight())
            p.setPen(QColor(*DOUX))
            p.drawText(QRectF(r.left() + 4, yy - 8, 44, 16), Qt.AlignRight | Qt.AlignVCenter,
                       "%g" % round(v, 4))
        for v in _graduations(x0, x1, 6):
            xx = sx(v)
            if not (cadre.left() - 1 <= xx <= cadre.right() + 1):
                continue
            p.setPen(QColor(*DOUX))
            p.drawText(QRectF(xx - 30, cadre.bottom() + 4, 60, 14), Qt.AlignCenter,
                       "%g" % round(v, 4))
        p.setPen(QColor(*DOUX))
        p.drawText(QRectF(cadre.left(), r.bottom() - 24, cadre.width(), 14), Qt.AlignCenter,
                   cfg.get("xlabel", ""))
        p.save()
        p.translate(r.left() + 14, cadre.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-80, -8, 160, 16), Qt.AlignCenter, cfg.get("ylabel", ""))
        p.restore()

        for i, s in enumerate(series):
            p.setPen(QPen(QColor(*COULEURS[i % len(COULEURS)]), 1.4))
            prev = None
            for xv, yv in zip(s["x"], s["y"]):
                if yv is None:
                    prev = None
                    continue
                pt = (sx(xv), sy(yv))
                if prev is not None:
                    p.drawLine(int(prev[0]), int(prev[1]), int(pt[0]), int(pt[1]))
                prev = pt
