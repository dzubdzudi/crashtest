"""Surfaces d'énergie potentielle : carte 2D et surface 3D navigable.

Un scan à deux coordonnées produit une grille d'énergies. Deux lectures en découlent, et il faut les deux :

* la CARTE 2D (courbes de niveau) est celle qui se lit vraiment — on y suit un chemin réactionnel, on y
  repère un col du regard, et c'est elle qui va dans un rapport ;
* la SURFACE 3D est celle qui se comprend du premier coup d'œil — vallées, cols et sommets prennent un
  relief que des courbes de niveau ne donnent jamais à qui n'a pas l'habitude d'en lire.

Les deux s'exportent en PNG 600 dpi, et la surface 3D en glTF binaire (.glb) pour être tournée ailleurs.
"""
import math
import struct
from typing import List, Optional, Sequence, Tuple

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



HARTREE_KCAL = 627.5094740631
HARTREE_KJ = 2625.499639479


def _font(widget, px: int, bold: bool = False) -> QFont:
    """Police dimensionnée en PIXELS.

    Une taille en POINTS est convertie par Qt selon la résolution du support. À l'écran (96 dpi) et sur
    une image à 600 dpi, la même valeur ne donne donc pas le même texte — et comme le peintre est DÉJÀ mis
    à l'échelle pour l'export, la taille était appliquée deux fois : des étiquettes six fois trop grandes,
    qui recouvraient la figure.
    """
    f = QFont(widget.font().family())
    f.setPixelSize(int(px))
    f.setBold(bool(bold))
    return f


def jet(t: float) -> Tuple[int, int, int]:
    """Palette bleu → cyan → vert → jaune → rouge, celle des surfaces d'énergie publiées.

    Ce n'est pas une palette que l'on choisirait pour des données ordinaires : elle n'est pas perçue
    uniformément, et deux teintes voisines peuvent correspondre à des écarts très différents. Mais c'est
    celle qu'emploient les figures de profils réactionnels depuis trente ans, et sur une surface en relief
    son défaut devient un avantage : les transitions franches de teinte soulignent les lignes de niveau.
    """
    t = max(0.0, min(1.0, float(t)))
    stops = [(0.00, (20, 40, 190)), (0.25, (30, 150, 220)), (0.50, (60, 180, 75),),
             (0.75, (245, 215, 60)), (1.00, (215, 45, 35))]
    for k in range(len(stops) - 1):
        t0, c0 = stops[k]
        t1, c1 = stops[k + 1]
        if t <= t1:
            u = (t - t0) / max(1e-9, t1 - t0)
            return tuple(int(round(c0[m] + u * (c1[m] - c0[m]))) for m in range(3))
    return stops[-1][1]


def relative_kcal(E: np.ndarray, ref: str = "first") -> np.ndarray:
    """Énergies en kcal/mol RELATIVES au premier point optimisé (ou au minimum si on le demande).

    Une surface se lit en relatif : la valeur absolue en hartree ne dit rien et son ordre de grandeur
    (quelques centaines) écraserait les écarts, qui valent quelques dizaines de kcal/mol.

    Le zéro est le PREMIER point, c'est-à-dire la géométrie de départ. C'est ce qu'on veut lire sur un
    profil réactionnel : « combien ça coûte à partir d'ici », et non « de combien on est au-dessus du
    creux le plus profond », qui change de place dès qu'on étend la grille d'un cran. Avec cette
    référence, une partie de la surface peut passer sous zéro — c'est précisément l'information utile :
    ces régions sont plus stables que le point de départ.
    """
    a = np.asarray(E, float)
    z = float(np.nanmin(a)) if ref == "min" else float(np.asarray(a).ravel()[0])
    if not np.isfinite(z):
        z = float(np.nanmin(a))
    return (a - z) * HARTREE_KCAL


class Pes2D(QWidget):
    """Carte 2D d'une surface d'énergie : aplats colorés, courbes de niveau, et le chemin de moindre énergie."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.axis1: List[float] = []
        self.axis2: List[float] = []
        self.Z: Optional[np.ndarray] = None
        self.labels: List[dict] = []
        self.names = ["Couple bleu (Å)", "Couple rouge (Å)"]
        self.show_path = True
        self.setMinimumHeight(260)

    def set_data(self, axis1, axis2, energies, labels=None, names=None):
        self.axis1 = [float(x) for x in axis1]
        self.axis2 = [float(x) for x in axis2]
        self.Z = relative_kcal(np.asarray(energies, float))
        self.labels = list(labels or [])
        # Noms des deux axes. Par défaut les COULEURS des couples désignés : c'est sous cette forme qu'on
        # les a choisis à l'écran, et « bleu » se retrouve sans effort alors que « R₁ » demande de se
        # rappeler lequel des deux couples on avait cliqué en premier.
        # LES NOMS PAR DÉFAUT SONT TRADUITS ICI, au moment de les poser.
        #
        # Ce sont des chaînes PEINTES, rangées dans une donnée avant d'être tracées : le parcours
        # des widgets ne les voit pas, et le traducteur ne les a jamais atteintes. Elles restaient
        # donc en français au milieu d'une interface anglaise, sur le résultat d'un scan 2D.
        self.names = list(names or [_tr("Couple bleu (Å)"), _tr("Couple rouge (Å)")])
        self.update()

    # ----------------------------------------------------------------- tracé
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255))
        self.draw(p, self.width(), self.height())

    def draw(self, p: QPainter, w: int, h: int):
        if self.Z is None or self.Z.size == 0:
            p.setPen(QColor(120, 125, 135))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, _tr("Aucune grille à afficher."))
            return
        m_l, m_r, m_t, m_b = 64, 92, 24, 50
        pw, ph = max(10, w - m_l - m_r), max(10, h - m_t - m_b)
        n1, n2 = self.Z.shape
        zmin, zmax = float(np.nanmin(self.Z)), float(np.nanmax(self.Z))
        span = max(1e-9, zmax - zmin)

        def sx(j):
            return m_l + (j / max(1, n2 - 1)) * pw

        def sy(i):
            return m_t + ph - (i / max(1, n1 - 1)) * ph

        # ---- aplats : une case par maille, teinte moyenne de ses quatre sommets
        for i in range(n1 - 1):
            for j in range(n2 - 1):
                z = float(np.nanmean(self.Z[i:i + 2, j:j + 2]))
                p.fillRect(QRectF(sx(j), sy(i + 1), sx(j + 1) - sx(j), sy(i) - sy(i + 1)),
                           QColor(*jet((z - zmin) / span)))
        # ---- courbes de niveau, par la méthode des carrés marchants
        p.setPen(QPen(QColor(35, 35, 40, 170), 1.0))
        for level in self._levels(zmin, zmax):
            for seg in self._contour(level):
                (ia, ja), (ib, jb) = seg
                p.drawLine(QPointF(sx(ja), sy(ia)), QPointF(sx(jb), sy(ib)))
        # PAS DE « CHEMIN DE MOINDRE ÉNERGIE » TRACÉ ICI.
        #
        # Il y en avait un : le minimum de chaque colonne. Ce n'est pas un chemin réactionnel, et sur une
        # surface à deux vallées il saute de l'une à l'autre en plein milieu, ce qui donnait une marche
        # verticale franche au beau milieu de la figure. Un vrai chemin de moindre énergie se construit
        # par descente depuis le col, pas par un minimum colonne par colonne, et une ligne qui se fait
        # passer pour ce qu'elle n'est pas vaut moins que pas de ligne du tout. Les courbes de niveau
        # montrent les vallées et les cols sans rien prétendre de plus.
        # ---- cadre, graduations
        p.setPen(QPen(QColor(40, 42, 50), 1.2))
        p.drawRect(QRectF(m_l, m_t, pw, ph))
        p.setFont(_font(self, 11))
        for k in range(min(6, n2)):
            j = int(round(k * (n2 - 1) / max(1, min(6, n2) - 1)))
            p.drawLine(QPointF(sx(j), m_t + ph), QPointF(sx(j), m_t + ph + 4))
            p.drawText(QRectF(sx(j) - 28, m_t + ph + 5, 56, 14), Qt.AlignCenter, "%.2f" % self.axis2[j])
        for k in range(min(6, n1)):
            i = int(round(k * (n1 - 1) / max(1, min(6, n1) - 1)))
            p.drawLine(QPointF(m_l - 4, sy(i)), QPointF(m_l, sy(i)))
            p.drawText(QRectF(m_l - 58, sy(i) - 7, 52, 14), Qt.AlignRight | Qt.AlignVCenter,
                       "%.2f" % self.axis1[i])
        f = _font(self, 12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(192, 57, 43))
        p.drawText(QRectF(m_l, h - 18, pw, 16), Qt.AlignCenter, self.names[1])
        p.save()
        p.translate(14, m_t + ph / 2)
        p.rotate(-90)
        p.setPen(QColor(21, 101, 192))
        p.drawText(QRectF(-80, -8, 160, 16), Qt.AlignCenter, self.names[0])
        p.restore()
        # ---- échelle de couleur
        bx, by, bw2, bh2 = w - m_r + 16, m_t, 16, ph
        for k in range(int(bh2)):
            p.setPen(QColor(*jet(1.0 - k / max(1.0, bh2 - 1))))
            p.drawLine(int(bx), int(by + k), int(bx + bw2), int(by + k))
        p.setPen(QPen(QColor(40, 42, 50), 1.0))
        p.drawRect(QRectF(bx, by, bw2, bh2))
        p.setFont(_font(self, 11))
        for k in range(5):
            u = k / 4.0
            yy = by + (1.0 - u) * bh2
            p.drawText(QRectF(bx + bw2 + 3, yy - 7, 54, 14), Qt.AlignLeft | Qt.AlignVCenter,
                       "%.0f" % (zmin + u * span))
        p.drawText(QRectF(bx - 10, by - 18, 90, 14), Qt.AlignLeft, "kcal/mol")
        # ---- points remarquables
        for lb in self.labels:
            i, j = int(lb.get("i", 0)), int(lb.get("j", 0))
            x, y = sx(j), sy(i)
            p.setBrush(QColor(255, 255, 255))
            p.setPen(QPen(QColor(20, 20, 25), 1.5))
            p.drawEllipse(QPointF(x, y), 4.0, 4.0)
            p.setPen(QColor(20, 20, 25))
            p.drawText(QRectF(x + 6, y - 9, 90, 16), Qt.AlignLeft | Qt.AlignVCenter, str(lb.get("name", "")))

    def _levels(self, zmin: float, zmax: float, n: int = 14) -> List[float]:
        span = zmax - zmin
        if span < 1e-9:
            return []
        step = span / n
        nice = 10.0 ** math.floor(math.log10(step))
        for mult in (1, 2, 2.5, 5, 10):
            if nice * mult >= step:
                step = nice * mult
                break
        out, v = [], math.ceil(zmin / step) * step
        while v < zmax and len(out) < 60:
            out.append(v)
            v += step
        return out

    def _contour(self, level: float):
        """Segments de la courbe de niveau, par carrés marchants dans l'espace des INDICES."""
        Z = self.Z
        n1, n2 = Z.shape
        segs = []
        for i in range(n1 - 1):
            for j in range(n2 - 1):
                cell = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                pts = []
                for k in range(4):
                    a, b = cell[k], cell[(k + 1) % 4]
                    za, zb = Z[a], Z[b]
                    if (za - level) * (zb - level) < 0:
                        u = (level - za) / (zb - za)
                        pts.append((a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1])))
                for k in range(0, len(pts) - 1, 2):
                    segs.append((pts[k], pts[k + 1]))
        return segs

    def save_png(self, path: str, dpi: int = 600) -> bool:
        """Image haute définition : la taille logique est rendue à l'échelle demandée, pas agrandie après coup."""
        scale = max(1.0, dpi / 96.0)
        w, h = max(640, self.width()), max(420, self.height())
        img = QImage(int(w * scale), int(h * scale), QImage.Format_ARGB32)
        img.fill(QColor(255, 255, 255))
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(scale, scale)
        self.draw(p, w, h)
        p.end()
        return img.save(path)


class Pes3D(QWidget):
    """Surface d'énergie en relief, orientable à la souris.

    Rendu par le peintre : les mailles sont triées de la plus lointaine à la plus proche et peintes l'une
    après l'autre. Sur une grille de quelques centaines de mailles c'est instantané, et cela évite de
    dépendre d'un contexte graphique — cette vue doit pouvoir s'exporter en image sans écran.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.axis1: List[float] = []
        self.axis2: List[float] = []
        self.Z: Optional[np.ndarray] = None
        self.labels: List[dict] = []
        self.names = ["Couple bleu (Å)", "Couple rouge (Å)"]
        self.wire = True
        self._zoom_mult = 1.0
        self._R = np.eye(3)
        self._pan = np.zeros(2)
        self.set_view(elev=30.0, azim=-58.0)
        self._last = None
        self.setMinimumHeight(300)
        self.setMouseTracking(True)

    def set_view(self, elev: float, azim: float):
        """Oriente la vue par ÉLÉVATION et AZIMUT, et non par trois angles d'Euler.

        Pour une surface, les deux réglages qui ont un sens sont « de combien je surplombe le plan » et
        « de quel côté je regarde ». Exprimés en angles d'Euler, ils se mélangent : en les tâtonnant on
        obtenait soit une vue à la verticale où tout le relief est écrasé, soit un mur vu de profil. Ici
        la matrice est construite directement à partir des deux grandeurs voulues.

        `elev` = 0 place l'œil dans le plan des deux coordonnées, 90 juste au-dessus.
        """
        e, a = math.radians(elev), math.radians(azim)
        right = np.array([-math.sin(a), math.cos(a), 0.0])
        up = np.array([-math.cos(a) * math.sin(e), -math.sin(a) * math.sin(e), math.cos(e)])
        toward = np.array([math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)])
        # La matrice est gardée TELLE QUELLE, et non confiée à la classe Camera.
        #
        # Camera range l'orientation en trois angles d'Euler, ce qui suppose une rotation propre. Or le
        # triplet (droite, profondeur, haut) dont on a besoin ici a un déterminant de −1 : c'est un repère
        # indirect, parce que la verticale de l'écran est comptée vers le bas. En le forçant à devenir
        # direct, on retournait la ligne de profondeur — et la profondeur sert à DEUX choses : choisir les
        # arêtes d'axes tournées vers l'œil, et surtout trier les mailles de la plus lointaine à la plus
        # proche. Les mailles étaient donc peintes à l'envers, ce qui ne se voit pas sur une surface lisse
        # et convexe mais fausse tout dès qu'un pli en recouvre un autre.
        self._R = np.stack([right, toward, up])
        self.elev, self.azim = float(elev), float(azim)
        self.update()

    def set_data(self, axis1, axis2, energies, labels=None, names=None):
        self.axis1 = [float(x) for x in axis1]
        self.axis2 = [float(x) for x in axis2]
        self.Z = relative_kcal(np.asarray(energies, float))
        self.labels = list(labels or [])
        # LES NOMS PAR DÉFAUT SONT TRADUITS ICI, au moment de les poser.
        #
        # Ce sont des chaînes PEINTES, rangées dans une donnée avant d'être tracées : le parcours
        # des widgets ne les voit pas, et le traducteur ne les a jamais atteintes. Elles restaient
        # donc en français au milieu d'une interface anglaise, sur le résultat d'un scan 2D.
        self.names = list(names or [_tr("Couple bleu (Å)"), _tr("Couple rouge (Å)")])
        self.update()

    # --------------------------------------------------------- géométrie normalisée
    def _xyz(self):
        """Grille en coordonnées de scène : les deux axes sur [−1, 1], l'énergie sur [0, 1,1]."""
        Z = self.Z
        n1, n2 = Z.shape
        a1 = np.asarray(self.axis1, float)
        a2 = np.asarray(self.axis2, float)

        def norm(a):
            lo, hi = float(a.min()), float(a.max())
            return (a - (lo + hi) / 2.0) / max(1e-9, (hi - lo) / 2.0)
        x = norm(a1)[:, None] * np.ones((1, n2))
        y = np.ones((n1, 1)) * norm(a2)[None, :]
        # La hauteur se normalise par l'ÉTENDUE, et le creux se pose à zéro.
        #
        # Elle l'était par le maximum seul, ce qui supposait des énergies toutes positives — vrai tant que
        # le zéro était le minimum de la grille. Depuis que le zéro est le PREMIER point, une surface dont
        # le départ est un sommet est entièrement négative : le maximum valait alors ~0, la division
        # explosait, et la figure se réduisait à un point.
        zlo = float(np.nanmin(Z))
        zhi = float(np.nanmax(Z))
        span = max(1e-9, zhi - zlo)
        z = (Z - zlo) / span * 1.1
        return x, y, z, zhi, zlo

    def _fit(self, w: float, h: float) -> Tuple[float, float, float]:
        """(échelle, centre x, centre y) pour que la surface REMPLISSE le cadre qu'on lui donne.

        L'échelle ne peut pas être une constante en pixels. Elle était fixée à 46 px par unité, calée sur
        la taille du widget à l'écran ; à l'export en 600 dpi le peintre travaillait six fois plus grand
        et la surface se retrouvait minuscule au milieu d'une page blanche, avec des étiquettes énormes.
        Le cadrage est donc recalculé à partir de l'étendue réellement projetée, pour la taille demandée.
        """
        if self.Z is None or self.Z.size == 0:
            return 1.0, w / 2.0, h / 2.0
        x, y, z, _zmax, _zlo = self._xyz()
        R = self._R
        # on inclut les extrémités des axes, sinon leurs étiquettes sortent du cadre
        # Les coins étendus servent à réserver la place des axes et de leurs étiquettes, de quelque côté
        # qu'ils se placent après rotation.
        # Les huit coins de la boîte élargie, SOMMET COMPRIS pour chacun des quatre : l'axe vertical se
        # pose au coin le plus lointain, qui change avec la rotation, et sa tête sortait du cadre dès que
        # ce coin n'était pas celui qu'on avait prévu.
        cx4 = [-1.46, 1.46, -1.46, 1.46]
        cy4 = [-1.46, -1.46, 1.46, 1.46]
        ex = np.concatenate([x.ravel(), cx4, cx4])
        ey = np.concatenate([y.ravel(), cy4, cy4])
        ez = np.concatenate([z.ravel(), [0.0] * 4, [1.3] * 4])
        q = np.stack([ex, ey, ez], axis=1) @ R.T
        sx, sy = q[:, 0], -q[:, 2]
        dx = max(1e-6, float(sx.max() - sx.min()))
        dy = max(1e-6, float(sy.max() - sy.min()))
        k = min((w - 70.0) / dx, (h - 70.0) / dy) * self._zoom_mult
        cx = w / 2.0 - (float(sx.max() + sx.min()) / 2.0) * k
        cy = h / 2.0 - (float(sy.max() + sy.min()) / 2.0) * k
        return k, cx, cy

    def _project(self, x, y, z, w=None, h=None):
        if w is None:
            w, h = self.width(), self.height()
        k, cx, cy = self._fit(float(w), float(h))
        R = self._R
        pts = np.stack([x.ravel(), y.ravel(), z.ravel()], axis=1)
        q = pts @ R.T
        sx = cx + q[:, 0] * k + self._pan[0]
        sy = cy - q[:, 2] * k + self._pan[1]
        return sx.reshape(x.shape), sy.reshape(x.shape), q[:, 1].reshape(x.shape)

    # ----------------------------------------------------------------- tracé
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(255, 255, 255))
        self.draw(p, self.width(), self.height())

    def draw(self, p: QPainter, w: int, h: int):
        if self.Z is None or self.Z.size == 0:
            p.setPen(QColor(120, 125, 135))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, _tr("Aucune grille à afficher."))
            return
        x, y, z, zmax, zlo = self._xyz()
        SX, SY, D = self._project(x, y, z, w, h)
        n1, n2 = z.shape
        zmin_r, zmax_r = float(np.nanmin(self.Z)), float(np.nanmax(self.Z))
        span = max(1e-9, zmax_r - zmin_r)
        quads = []
        for i in range(n1 - 1):
            for j in range(n2 - 1):
                d = float(D[i, j] + D[i, j + 1] + D[i + 1, j + 1] + D[i + 1, j]) / 4.0
                quads.append((d, i, j))
        quads.sort(key=lambda t: t[0])              # du plus loin au plus près
        # Les axes se tracent AVANT la surface : ils courent le long des bords arrière, donc la surface
        # doit les masquer là où elle passe devant. Tracés après, leurs graduations s'imprimaient en
        # travers du relief, comme si elles flottaient au-dessus.
        self._draw_axes(p, w, h, zmax, zlo)
        pen = QPen(QColor(25, 25, 30, 200), 0.9) if self.wire else Qt.NoPen
        for _d, i, j in quads:
            poly = QPolygonF([QPointF(SX[i, j], SY[i, j]), QPointF(SX[i, j + 1], SY[i, j + 1]),
                              QPointF(SX[i + 1, j + 1], SY[i + 1, j + 1]),
                              QPointF(SX[i + 1, j], SY[i + 1, j])])
            e = float(np.nanmean(self.Z[i:i + 2, j:j + 2]))
            c = jet((e - zmin_r) / span)
            # Ombrage très léger selon l'inclinaison apparente : sans lui, deux versants d'un même col
            # prennent exactement la même teinte et le relief disparaît.
            n = self._face_normal(SX, SY, i, j)
            k = 0.86 + 0.14 * n
            p.setBrush(QColor(min(255, int(c[0] * k)), min(255, int(c[1] * k)), min(255, int(c[2] * k))))
            p.setPen(pen)
            p.drawPolygon(poly)
        self._draw_labels(p, SX, SY)

    @staticmethod
    def _face_normal(SX, SY, i, j) -> float:
        """Mesure d'inclinaison apparente d'une maille : son aire à l'écran, normalisée."""
        ax, ay = SX[i, j + 1] - SX[i, j], SY[i, j + 1] - SY[i, j]
        bx, by = SX[i + 1, j] - SX[i, j], SY[i + 1, j] - SY[i, j]
        area = abs(ax * by - ay * bx)
        return max(0.0, min(1.0, area / 400.0))

    def _draw_axes(self, p, w, h, zmax, zlo=0.0):
        """Trois axes gradués, posés sur les arêtes LES PLUS PROCHES de l'observateur.

        Les arêtes du fond sont cachées par la surface — à juste titre, puisqu'elles sont derrière — mais
        un axe invisible ne sert à rien. On choisit donc, pour chaque coordonnée, celle des deux arêtes
        opposées qui est tournée vers l'œil, et elle suit automatiquement la rotation.
        """
        corner = np.array([[-1.0, -1.0], [-1.0, 1.0], [1.0, -1.0], [1.0, 1.0]], float)
        CX, _CY, CD = self._project(corner[:, 0], corner[:, 1], np.zeros(4), w, h)
        d = {(float(corner[k, 0]), float(corner[k, 1])): float(CD[k]) for k in range(4)}
        # arête du R₁ : celle des deux valeurs de R₂ qui est devant ; et réciproquement
        y_edge = -1.0 if (d[(-1.0, -1.0)] + d[(1.0, -1.0)]) > (d[(-1.0, 1.0)] + d[(1.0, 1.0)]) else 1.0
        x_edge = -1.0 if (d[(-1.0, -1.0)] + d[(-1.0, 1.0)]) > (d[(1.0, -1.0)] + d[(1.0, 1.0)]) else 1.0
        off = 0.30
        # le pied de l'axe vertical va au coin le PLUS LOINTAIN : sinon il barre la surface de haut en bas
        far = min(d, key=lambda k: d[k])
        axes = {
            "x": ((np.array([-1.0, 1.0]), np.array([y_edge + off * -y_edge * -1.0] * 2), np.zeros(2)), "R₁ (Å)"),
            "y": ((np.array([x_edge - off * x_edge * -1.0] * 2), np.array([-1.0, 1.0]), np.zeros(2)), "R₂ (Å)"),
            "z": ((np.array([far[0] * 1.3] * 2), np.array([far[1] * 1.3] * 2), np.array([0.0, 1.1])),
                  _tr("Énergie (kcal/mol)")),
        }
        for key, ((xs, ys, zs), lab) in axes.items():
            SX, SY, _ = self._project(xs, ys, zs, w, h)
            p.setPen(QPen(QColor(60, 62, 70), 1.3))
            p.drawLine(QPointF(SX[0], SY[0]), QPointF(SX[1], SY[1]))
            p.setFont(_font(self, 12, True))
            p.setPen({"x": QColor(21, 101, 192), "y": QColor(192, 57, 43)}.get(key, QColor(35, 38, 46)))
            p.drawText(QRectF(SX[1] - 90, SY[1] - 20, 180, 16), Qt.AlignCenter, lab)
            p.setFont(_font(self, 11))
            for k in range(5):
                u = k / 4.0
                if key == "x":
                    vals = (np.array([-1.0 + 2 * u]), np.array([ys[0] + 0.16 * y_edge]), np.array([0.0]))
                    txt = "%.2f" % (min(self.axis1) + u * (max(self.axis1) - min(self.axis1)))
                elif key == "y":
                    vals = (np.array([xs[0] + 0.16 * x_edge]), np.array([-1.0 + 2 * u]), np.array([0.0]))
                    txt = "%.2f" % (min(self.axis2) + u * (max(self.axis2) - min(self.axis2)))
                else:
                    vals = (np.array([xs[0] * 1.12]), np.array([ys[0] * 1.12]), np.array([u * 1.1]))
                    txt = "%.0f" % (zlo + u * (zmax - zlo))
                TX, TY, _ = self._project(*vals, w, h)
                p.setPen(QColor(70, 74, 84))
                p.drawText(QRectF(TX[0] - 34, TY[0] - 8, 68, 16), Qt.AlignCenter, txt)

    def _draw_labels(self, p, SX, SY):
        f = _font(self, 12)
        f.setBold(True)
        p.setFont(f)
        for lb in self.labels:
            i, j = int(lb.get("i", 0)), int(lb.get("j", 0))
            if not (0 <= i < SX.shape[0] and 0 <= j < SX.shape[1]):
                continue
            x, y = float(SX[i, j]), float(SY[i, j])
            name = str(lb.get("name", ""))
            p.setBrush(QColor(255, 255, 255, 230))
            p.setPen(QPen(QColor(150, 30, 60), 1.2))
            tw = p.fontMetrics().horizontalAdvance(name) + 10
            p.drawRoundedRect(QRectF(x - tw / 2, y - 24, tw, 16), 3, 3)
            p.setPen(QColor(150, 30, 60))
            p.drawText(QRectF(x - tw / 2, y - 24, tw, 16), Qt.AlignCenter, name)
            p.setBrush(QColor(150, 30, 60))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(x, y), 2.6, 2.6)

    # ----------------------------------------------------------------- souris
    def mousePressEvent(self, e):
        self._last = (e.position().x(), e.position().y())

    def mouseMoveEvent(self, e):
        if self._last is None or not (e.buttons() & (Qt.LeftButton | Qt.MiddleButton)):
            return
        x, y = e.position().x(), e.position().y()
        dx, dy = x - self._last[0], y - self._last[1]
        self._last = (x, y)
        if e.buttons() & Qt.MiddleButton:
            self._pan = self._pan + np.array([dx, dy])
            self.update()
        else:
            # L'élévation est BORNÉE : passer sous le plan ou au-delà de la verticale retourne la figure
            # et met l'axe des énergies à l'envers, ce qui n'a aucun intérêt pour une surface.
            self.set_view(max(2.0, min(88.0, self.elev + dy * 0.35)), self.azim - dx * 0.45)

    def mouseReleaseEvent(self, _e):
        self._last = None

    def wheelEvent(self, e):
        from lilian.ui.zoom import delta_zoom
        self._zoom_mult = max(0.3, min(6.0, self._zoom_mult * (1.0 + delta_zoom(e) / 1200.0)))
        self.update()

    def save_png(self, path: str, dpi: int = 600) -> bool:
        scale = max(1.0, dpi / 96.0)
        w, h = max(700, self.width()), max(500, self.height())
        img = QImage(int(w * scale), int(h * scale), QImage.Format_ARGB32)
        img.fill(QColor(255, 255, 255))
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(scale, scale)
        self.draw(p, w, h)
        p.end()
        return img.save(path)

    # ----------------------------------------------------------------- export glTF
    def save_glb(self, path: str, with_axes: bool = True) -> bool:
        """Surface en glTF binaire : une maille = deux triangles, couleur par sommet.

        Les couleurs partent en COULEUR_0 par sommet plutôt qu'en matériaux séparés : une surface de
        plusieurs centaines de mailles donnerait autant de matériaux, ce qu'aucune visionneuse n'aime, et
        le dégradé serait en marches au lieu d'être continu.

        Avec `with_axes`, le fichier emporte aussi SES REPÈRES : les trois axes avec une encoche par
        graduation, et un plan au niveau zéro. Une surface colorée seule est jolie et ne se lit pas — on
        ne sait ni dans quel sens vont les distances, ni combien vaut un relief, ni où se trouve le point
        de départ. Comme un .glb ne porte pas de texte, les graduations sont des encoches dont l'espacement
        donne l'échelle, et le plan dit où est le zéro.
        """
        if self.Z is None or self.Z.size == 0:
            return False
        x, y, z, zmax, _zlo = self._xyz()
        n1, n2 = z.shape
        zmin_r, zmax_r = float(np.nanmin(self.Z)), float(np.nanmax(self.Z))
        span = max(1e-9, zmax_r - zmin_r)
        pos = np.stack([x.ravel(), z.ravel(), y.ravel()], axis=1).astype(np.float32)   # y = hauteur en glTF
        cols = np.array([_srgb_to_linear(jet((float(e) - zmin_r) / span)) for e in self.Z.ravel()],
                        dtype=np.float32)
        idx = []
        for i in range(n1 - 1):
            for j in range(n2 - 1):
                a = i * n2 + j
                b = i * n2 + j + 1
                c = (i + 1) * n2 + j + 1
                d = (i + 1) * n2 + j
                idx += [a, b, c, a, c, d]
        idx = np.asarray(idx, dtype=np.uint32)
        if with_axes:
            pos, cols, idx = _add_reference(pos, cols, idx, self.axis1, self.axis2, zmin_r, zmax_r)
        return _write_glb(path, pos, cols, idx)


def _add_reference(pos, col, idx, axis1, axis2, zmin, zmax):
    """Ajoute au maillage : trois axes, leurs encoches, et le plan de l'énergie de départ.

    Tout est en géométrie, car un glTF ne porte pas d'étiquettes de texte : l'axe des distances est une
    barre bleue (premier couple) ou rouge (second), l'axe des énergies une barre grise, les encoches sont
    régulières, et le plan translucide marque le zéro — c'est-à-dire la géométrie de départ.
    """
    verts, cols, tris = [list(pos)], [list(col)], [list(idx)]
    base = len(pos)

    def box(p0, p1, r, rgb):
        """Petite barre rectangulaire de p0 à p1, de demi-épaisseur r."""
        nonlocal base
        p0 = np.asarray(p0, float)
        p1 = np.asarray(p1, float)
        d = p1 - p0
        L = np.linalg.norm(d)
        if L < 1e-9:
            return
        d = d / L
        tmp = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(d, tmp)
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        pts = []
        for p in (p0, p1):
            for sa, sb in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
                pts.append(p + u * r * sa + w * r * sb)
        f = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6),
             (0, 4, 5), (0, 5, 1), (1, 5, 6), (1, 6, 2),
             (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
        verts.append(np.asarray(pts, np.float32))
        cols.append(np.tile(np.asarray(_srgb_to_linear(rgb), np.float32), (8, 1)))
        tris.append(np.asarray([[base + a, base + b, base + c] for a, b, c in f], np.uint32).ravel())
        base += 8

    thin = 0.012
    off = 1.18
    # axes (y est la hauteur en glTF : l'énergie)
    box((-1, 0, -off), (1, 0, -off), thin, (21, 101, 192))       # premier couple, bleu
    box((-off, 0, -1), (-off, 0, 1), thin, (192, 57, 43))        # second couple, rouge
    box((-off, 0, -off), (-off, 1.1, -off), thin, (90, 94, 104))  # énergie, gris
    # encoches : cinq par axe, régulières — leur espacement EST l'échelle
    for k in range(5):
        u = -1.0 + 2.0 * k / 4.0
        box((u, 0, -off - 0.05), (u, 0, -off + 0.05), thin * 0.8, (21, 101, 192))
        box((-off - 0.05, 0, u), (-off + 0.05, 0, u), thin * 0.8, (192, 57, 43))
        z = 1.1 * k / 4.0
        box((-off - 0.05, z, -off), (-off + 0.05, z, -off), thin * 0.8, (90, 94, 104))
    # plan du zéro : l'énergie du point de départ, donc le niveau auquel tout se compare
    if zmin <= 0.0 <= zmax:
        y0 = float((0.0 - zmin) / max(1e-9, zmax - zmin) * 1.1)
        q = np.array([[-1.05, y0, -1.05], [1.05, y0, -1.05], [1.05, y0, 1.05], [-1.05, y0, 1.05]],
                     np.float32)
        verts.append(q)
        cols.append(np.tile(np.asarray(_srgb_to_linear((150, 150, 158)), np.float32), (4, 1)))
        tris.append(np.asarray([base, base + 1, base + 2, base, base + 2, base + 3], np.uint32))
        base += 4
    return (np.concatenate([np.asarray(v, np.float32) for v in verts]),
            np.concatenate([np.asarray(c, np.float32) for c in cols]),
            np.concatenate([np.asarray(i, np.uint32).ravel() for i in tris]))


def _srgb_to_linear(c) -> Tuple[float, float, float]:
    """glTF attend des couleurs LINÉAIRES : une teinte donnée telle quelle sort délavée dans la visionneuse."""
    out = []
    for v in c:
        u = v / 255.0
        out.append(u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _write_glb(path: str, pos: np.ndarray, col: np.ndarray, idx: np.ndarray) -> bool:
    import json

    def pad4(b: bytes) -> bytes:
        return b + b"\x00" * ((4 - len(b) % 4) % 4)

    bpos = pos.astype("<f4").tobytes()
    bcol = col.astype("<f4").tobytes()
    bidx = idx.astype("<u4").tobytes()
    blob = pad4(bpos) + pad4(bcol) + pad4(bidx)
    o1 = 0
    o2 = len(pad4(bpos))
    o3 = o2 + len(pad4(bcol))
    gltf = {
        "asset": {"version": "2.0", "generator": "Lilian"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "indices": 2,
                                    "material": 0}]}],
        "materials": [{"pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0,
                                                "roughnessFactor": 0.85},
                       "doubleSided": True}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": o1, "byteLength": len(bpos), "target": 34962},
            {"buffer": 0, "byteOffset": o2, "byteLength": len(bcol), "target": 34962},
            {"buffer": 0, "byteOffset": o3, "byteLength": len(bidx), "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": int(len(pos)), "type": "VEC3",
             "min": [float(pos[:, k].min()) for k in range(3)],
             "max": [float(pos[:, k].max()) for k in range(3)]},
            {"bufferView": 1, "componentType": 5126, "count": int(len(col)), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": int(len(idx)), "type": "SCALAR"},
        ],
    }
    js = pad4(json.dumps(gltf).encode("utf-8")) if False else json.dumps(gltf).encode("utf-8")
    js = js + b" " * ((4 - len(js) % 4) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(blob), 0x004E4942))
        f.write(blob)
    return True
