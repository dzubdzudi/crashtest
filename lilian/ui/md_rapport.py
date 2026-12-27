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
from PySide6.QtWidgets import (QDoubleSpinBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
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
        self.setWindowTitle(_tr("Molecular dynamics report"))
        self.setWindowState(self.windowState() | Qt.WindowMaximized)

        dehors = QVBoxLayout(self)
        # LE TITRE A SA PROPRE LIGNE.
        #
        # Sur la même ligne que les commandes, il les repoussait hors du cadre dès que la fenêtre
        # rétrécissait : on perdait le bouton de fermeture et celui du rapport HTML, c'est-à-dire
        # les deux qui permettent d'en sortir.
        titre = QLabel("<b>%s</b>" % _tr("Molecular dynamics report"))
        titre.setStyleSheet("font-size:17px;padding:2px 4px")
        dehors.addWidget(titre)
        barre = QHBoxLayout()

        # PLEIN ÉCRAN COMMANDABLE.
        #
        # La fenêtre s'ouvrait agrandie, et rien ne permettait d'y revenir : une fois réduite, on
        # se débattait avec les bords pour retrouver la place qu'il faut aux courbes.
        # LE DÉBUT ÉCARTÉ SE RÈGLE ICI, SANS REFAIRE LE MOINDRE CALCUL.
        #
        # Il ne se réglait qu'AVANT la simulation : juger que les premières nanosecondes sont à
        # jeter demande justement d'avoir vu la courbe, et corriger coûtait de tout relancer. Les
        # points sont déjà là : les recouper et refaire les moyennes est immédiat.
        barre.addWidget(QLabel(_tr("ns skipped")))
        self.sp_skip = QDoubleSpinBox()
        self.sp_skip.setDecimals(3)
        self.sp_skip.setSingleStep(0.05)
        self.sp_skip.setMaximum(1.0e6)
        self.sp_skip.setToolTip(_tr("Drop the beginning of the trajectory from the averages and "
                                    "the curves. Nothing is recomputed: the frames are already "
                                    "here."))
        self.sp_skip.valueChanged.connect(self._reglage_skip)
        barre.addWidget(self.sp_skip)

        self.b_grand = QPushButton(_tr("Full screen"))
        self.b_grand.setCheckable(True)
        self.b_grand.setChecked(True)
        self.b_grand.setToolTip(_tr("Switch between full screen and a window."))
        self.b_grand.toggled.connect(self._plein_ecran)
        barre.addWidget(self.b_grand)

        self.b_aide = QPushButton("?")
        self.b_aide.setFixedWidth(34)
        self.b_aide.setToolTip(_tr("How these numbers are computed"))
        self.b_aide.clicked.connect(self._aide)
        barre.addWidget(self.b_aide)

        barre.addStretch(1)
        self.b_png = QPushButton(_tr("Save the whole report (PNG 600 dpi)"))
        self.b_png.clicked.connect(self._enregistrer_png)
        barre.addWidget(self.b_png)

        self.b_html = QPushButton(_tr("Open the HTML report"))
        self.b_html.clicked.connect(self._ouvrir_html)
        self.b_html.setEnabled(bool(html_path))
        barre.addWidget(self.b_html)

        b_fermer = QPushButton(_tr("Close"))
        b_fermer.clicked.connect(self.accept)
        barre.addWidget(b_fermer)
        dehors.addLayout(barre)

        # UNE FIGURE PAR WIDGET, chacune avec son aide et son enregistrement.
        #
        # Le rapport était peint d'un seul bloc : un « ? » et un bouton d'enregistrement pour
        # l'ensemble. L'explication d'un RMSD n'est pas celle d'un RMSF, et ce qu'on met dans un
        # article est UNE figure. `VueRapport` reste pour l'export de la planche entière.
        self.vue = VueRapport(self.donnees)
        dedans = QWidget()
        pile = QVBoxLayout(dedans)
        pile.setContentsMargins(0, 0, 0, 10)
        pile.setSpacing(2)
        cartes = self.donnees.get("cards") or []
        self.bande = BandeCartes(cartes)
        pile.addWidget(self.bande)
        for texte in (self.donnees.get("warning") or "", self.donnees.get("hbonds_text") or ""):
            if texte:
                etiq = QLabel(texte)
                etiq.setWordWrap(True)
                etiq.setContentsMargins(16, 2, 16, 2)
                etiq.setStyleSheet("color:#666677;font-size:11px")
                pile.addWidget(etiq)
        # DEUX COLONNES, comme avant.
        #
        # Étalées sur toute la largeur, les courbes deviennent des bandes basses et larges où les
        # variations s'aplatissent, et il faut défiler pour en voir deux. Côte à côte, on les
        # compare d'un coup d'œil — c'est ainsi qu'on lit un RMSD contre un nombre de contacts.
        from PySide6.QtWidgets import QGridLayout
        grille = QGridLayout()
        grille.setContentsMargins(8, 4, 8, 4)
        grille.setHorizontalSpacing(10)
        grille.setVerticalSpacing(4)
        self.cartes_graphes = []
        for i, cfg in enumerate(self.donnees.get("charts") or []):
            carte = CarteGraphe(cfg, self.dossier, dedans)
            bloc = QWidget(dedans)
            bl = QVBoxLayout(bloc)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(0)
            bl.addWidget(BandeauFigure(carte, bloc))
            bl.addWidget(carte)
            grille.addWidget(bloc, i // 2, i % 2)
            self.cartes_graphes.append(carte)
        grille.setColumnStretch(0, 1)
        grille.setColumnStretch(1, 1)
        pile.addLayout(grille)
        pile.addStretch(1)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(dedans)
        dehors.addWidget(zone, 1)

    # ------------------------------------------------------------------ actions
    def _reglage_skip(self, ns: float):
        """Recoupe les courbes et refait les moyennes à partir des points DÉJÀ chargés."""
        ns = float(ns)
        for carte in self.cartes_graphes:
            carte.poser_skip(ns)
        self._refaire_cartes(ns)

    def _refaire_cartes(self, ns: float):
        """Refait les chiffres clés sur la portion gardée.

        Les cartes arrivent sous forme de texte déjà mis en forme : on les RECALCULE depuis les
        séries, seule source qui porte encore les nombres.
        """
        gardees = []
        for cfg in (self.donnees.get("charts") or []):
            if not cfg.get("skippable") and "MM-GBSA" not in str(cfg.get("title", "")):
                continue
            for s in cfg.get("series") or []:
                ys = [y for x, y in zip(s.get("x") or [], s.get("y") or [])
                      if y is not None and float(x) >= ns]
                if len(ys) < 2:
                    continue
                moy = sum(ys) / len(ys)
                ec = (sum((v - moy) ** 2 for v in ys) / (len(ys) - 1)) ** 0.5
                unite = str(cfg.get("unit", "")).strip() or ""
                gardees.append([str(s.get("name", "")),
                                "%.2f ± %.2f %s" % (moy, ec, unite),
                                _tr("%d frames kept · max %.2f") % (len(ys), max(ys))])
        if gardees:
            self.bande.cartes = gardees
            self.bande.update()

    def _plein_ecran(self, on: bool):
        if on:
            self.setWindowState(self.windowState() | Qt.WindowMaximized)
        else:
            self.setWindowState(self.windowState() & ~Qt.WindowMaximized)
            self.resize(1200, 820)

    def _aide(self):
        QMessageBox.information(self, _tr("How these numbers are computed"),
                                self.donnees.get("method", _tr("No explanation available.")))

    def _ouvrir_html(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        if self.html_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.html_path)))

    def _enregistrer_png(self):
        depart = str(self.dossier or "") + "/md_report.png" if self.dossier else "md_report.png"
        chemin, _f = QFileDialog.getSaveFileName(self, _tr("Save the figure"), depart,
                                                 "PNG (*.png)")
        if not chemin:
            return
        img = self.vue.image(dpi=600)
        if img.save(chemin, "PNG"):
            QMessageBox.information(self, _tr("Figure saved"),
                                    _tr("%d × %d pixels, 600 dpi — ready for publication.")
                                    % (img.width(), img.height()))
        else:
            QMessageBox.warning(self, _tr("Figure"), _tr("Saving failed."))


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
        return peindre_courbe(p, cfg, r)


def peindre_courbe(p: QPainter, cfg: Dict, r: QRectF, survol=None):
    """Peint UNE courbe et rend la géométrie de son cadre.

    La géométrie est rendue parce qu'un widget qui suit la souris doit convertir des pixels en
    valeurs : sans elle il referait les mêmes calculs d'échelle de son côté, et deux calculs
    d'échelle finissent toujours par diverger.

    `survol` est l'abscisse en PIXELS sous le curseur, ou None. Le trait de lecture est peint ici,
    avec la courbe, pour qu'il partage exactement ses axes.
    """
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
        p.drawText(r, Qt.AlignCenter, _tr("No data."))
        return None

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
    if survol is not None and cadre.left() <= survol <= cadre.right():
        _lecture(p, cfg, series, cadre, survol, x0, x1, sx, sy)
    return {"cadre": cadre, "x0": x0, "x1": x1, "y0": y0, "y1": y1}


def _lecture(p: QPainter, cfg: Dict, series, cadre: QRectF, survol: float, x0, x1, sx, sy):
    """Le trait de lecture et l'étiquette des valeurs sous le curseur.

    C'est ce que la page HTML fait déjà au survol. Sans lui, lire une valeur précise oblige à
    viser une graduation à l'œil, ce qui ne se fait pas sur un résultat.
    """
    cible = x0 + (survol - cadre.left()) / max(1e-9, cadre.width()) * (x1 - x0)
    p.setPen(QPen(QColor(150, 155, 165), 0.8, Qt.DashLine))
    p.drawLine(int(survol), int(cadre.top()), int(survol), int(cadre.bottom()))
    lignes = ["@@XN@@ %s" % _joli(cible, cfg.get("xd"))]
    lignes[0] = lignes[0].replace("@@XN@@", str(cfg.get("xname", "x =")))
    for i, s in enumerate(series):
        xs, ys = s["x"], s["y"]
        if not xs:
            continue
        k = min(range(len(xs)), key=lambda j: abs(xs[j] - cible))
        if ys[k] is None:
            continue
        p.setBrush(QColor(*COULEURS[i % len(COULEURS)]))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(sx(xs[k]) - 2.5, sy(ys[k]) - 2.5, 5, 5))
        lignes.append("%s %s%s" % (s.get("name", ""), _joli(ys[k], cfg.get("yd")),
                                   cfg.get("unit", "")))
    p.setFont(QFont("Segoe UI", 8))
    h = 6 + 13 * len(lignes)
    w = 14 + max(6.3 * len(l) for l in lignes)
    bx = min(survol + 10, cadre.right() - w)
    boite = QRectF(bx, cadre.top() + 6, w, h)
    p.setBrush(QColor(255, 255, 255, 238))
    p.setPen(QPen(QColor(*TRAIT), 0.8))
    p.drawRoundedRect(boite, 5, 5)
    p.setPen(QColor(*TEXTE))
    for j, l in enumerate(lignes):
        p.drawText(QRectF(boite.left() + 7, boite.top() + 3 + 13 * j, boite.width() - 14, 13),
                   Qt.AlignLeft | Qt.AlignVCenter, l)


def _joli(v: float, d=None) -> str:
    """Un nombre lisible : le nombre de décimales suit la grandeur, pas une règle fixe."""
    if d is not None:
        return "%.*f" % (int(d), v)
    a = abs(v)
    return "%.0f" % v if a >= 100 else "%.2f" % v if a >= 1 else "%.3f" % v

class CarteGraphe(QWidget):
    """UNE figure, avec son aide, son enregistrement et son curseur de lecture.

    POURQUOI UNE FIGURE PAR WIDGET. Le rapport était peint d'un bloc : un seul « ? » pour tout, un
    seul bouton d'enregistrement pour tout. Or l'explication d'un RMSD n'est pas celle d'un RMSF,
    et ce qu'on met dans un article est UNE figure, pas la planche entière. Chacune porte donc son
    aide et son enregistrement — et, la souris dessus, le trait de lecture qui donne la valeur
    exacte, comme le fait déjà la page HTML.
    """

    HAUTEUR = 330

    def __init__(self, cfg: Dict, dossier: str = "", parent=None):
        super().__init__(parent)
        self.cfg = cfg or {}
        self.dossier = dossier
        self._survol = None
        self.setMouseTracking(True)
        self.setMinimumHeight(self.HAUTEUR)

    # -- peinture ----------------------------------------------------------------------------
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.fillRect(self.rect(), QColor(*FOND))
        peindre_courbe(p, self.cfg, QRectF(0, 0, self.width(), self.height()), self._survol)
        p.end()

    def image(self, dpi: int = 600) -> QImage:
        """La MÊME figure, à la résolution demandée, et sans le trait de lecture.

        Le trait suit la souris : il aide à lire à l'écran et n'a rien à faire dans un article.
        """
        echelle = max(1.0, dpi / 96.0)
        w, h = int(self.width() * echelle), int(self.HAUTEUR * echelle)
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor(*FOND))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.scale(echelle, echelle)
        peindre_courbe(p, self.cfg, QRectF(0, 0, self.width(), self.HAUTEUR), None)
        p.end()
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        return img

    # -- curseur de lecture ------------------------------------------------------------------
    def poser_skip(self, ns: float):
        """Ne garde que les points au-delà de `ns`, et redessine.

        La configuration d'origine est conservée telle quelle : un réglage ramené à zéro doit
        rendre EXACTEMENT la figure de départ, et non une approximation refaite.
        """
        if not hasattr(self, "_cfg_origine"):
            import copy
            self._cfg_origine = copy.deepcopy(self.cfg)
        base = self._cfg_origine
        if ns <= 0:
            self.cfg = base
        else:
            coupe = dict(base)
            coupe["series"] = []
            for s in base.get("series") or []:
                xs, ys = s.get("x") or [], s.get("y") or []
                paires = [(x, y) for x, y in zip(xs, ys) if float(x) >= ns]
                coupe["series"].append(dict(s, x=[a for a, _ in paires], y=[b for _, b in paires]))
            self.cfg = coupe
        self._survol = None
        self.update()

    def mouseMoveEvent(self, e):
        self._survol = float(e.position().x())
        self.update()

    def leaveEvent(self, _e):
        self._survol = None
        self.update()

    # -- actions -----------------------------------------------------------------------------
    def aide(self) -> str:
        return str(self.cfg.get("help") or _tr("No explanation available for this figure."))

    def nom_fichier(self) -> str:
        base = "".join(c if (c.isalnum() or c in " -_") else "" for c in
                       str(self.cfg.get("title", "figure"))).strip().replace(" ", "_")
        return (base or "figure") + ".png"


class BandeauFigure(QWidget):
    """Le titre d'une figure et ses deux boutons, au-dessus d'elle."""

    def __init__(self, carte: CarteGraphe, parent=None):
        super().__init__(parent)
        self.carte = carte
        h = QHBoxLayout(self)
        h.setContentsMargins(12, 6, 12, 0)
        h.setSpacing(6)
        # PAS DE TITRE ICI : LA FIGURE PORTE LE SIEN.
        #
        # Le répéter au-dessus le faisait lire deux fois à quelques pixels d'intervalle. Celui de
        # la figure est le bon : il part avec elle dans le fichier PNG, là où un titre de bandeau
        # serait perdu.
        h.addStretch(1)
        b_aide = QPushButton("?")
        b_aide.setFixedWidth(30)
        b_aide.setToolTip(_tr("What this figure shows, and how to read it"))
        b_aide.clicked.connect(self._aide)
        h.addWidget(b_aide)
        b_png = QPushButton(_tr("Save (PNG 600 dpi)"))
        b_png.clicked.connect(self._enregistrer)
        h.addWidget(b_png)

    def _aide(self):
        QMessageBox.information(self, str(self.carte.cfg.get("title", "")), self.carte.aide())

    def _enregistrer(self):
        depart = (str(self.carte.dossier) + "/" + self.carte.nom_fichier()
                  if self.carte.dossier else self.carte.nom_fichier())
        chemin, _f = QFileDialog.getSaveFileName(self, _tr("Save the figure"), depart, "PNG (*.png)")
        if not chemin:
            return
        img = self.carte.image(dpi=600)
        if img.save(chemin, "PNG"):
            QMessageBox.information(self, _tr("Figure saved"),
                                    _tr("%d × %d pixels, 600 dpi — ready for publication.")
                                    % (img.width(), img.height()))
        else:
            QMessageBox.warning(self, _tr("Figure"), _tr("Saving failed."))


class BandeCartes(QWidget):
    """Les chiffres clés, en haut du rapport.

    `_cartes` est emprunté à `VueRapport`, qui lit `self.H_CARTE` : la constante est donc reprise
    ici, sans quoi la peinture échoue dès la première carte.
    """

    H_CARTE = VueRapport.H_CARTE
    MARGE = getattr(VueRapport, "MARGE", 16)
    LARGEUR_MIN = 215          # en deçà, le texte d'une carte est tronqué

    def __init__(self, cartes, parent=None):
        super().__init__(parent)
        self.cartes = cartes or []
        self._ajuster()

    def _rangees(self) -> int:
        """Nombre de rangées nécessaires pour que chaque carte reste lisible.

        Toutes serrées sur une ligne, les cartes rétrécissent jusqu'à couper leur titre et leur
        valeur — « MM-GBSA ΔE (no enti… », « -9.1 ± 0.1 kc… ». Mieux vaut une seconde rangée
        qu'un chiffre coupé : c'est le chiffre qu'on vient lire.
        """
        n = max(1, len(self.cartes))
        par_rangee = max(1, int((self.width() - 2 * self.MARGE) // self.LARGEUR_MIN) or 1)
        return (n + par_rangee - 1) // par_rangee

    def _ajuster(self):
        h = self._rangees() * (self.H_CARTE + 10) + 4
        self.setMinimumHeight(h)
        self.setMaximumHeight(h)

    def resizeEvent(self, e):
        self._ajuster()
        super().resizeEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(*FOND))
        rangees = self._rangees()
        par_rangee = (len(self.cartes) + rangees - 1) // max(1, rangees)
        y = 4
        for k in range(rangees):
            lot = self.cartes[k * par_rangee:(k + 1) * par_rangee]
            if lot:
                VueRapport._cartes(self, p, lot, self.width(), y)
            y += self.H_CARTE + 10
        p.end()
