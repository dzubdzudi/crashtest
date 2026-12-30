"""Vue « cartoon » d'une protéine : ruban du squelette, ligand en bâtons, métaux en sphères.

Pourquoi une vue à part, et pas la vue 3D habituelle : afficher une protéine entière dans l'éditeur moléculaire
produisait un enchevêtrement de traits gris, parce que l'éditeur relie les atomes par distance et dessine tout.
Ici on ne dessine que ce qui a un sens à l'échelle d'une protéine — le chemin du squelette — et le moteur 3D de
l'éditeur n'est pas touché.

Ce qui est dessiné :

* **le ruban du squelette** : la suite des carbones α, lissée par une courbe de Catmull-Rom, épaissie selon la
  structure locale, et teintée du bleu (début de chaîne) au rouge (fin), comme le font les visualiseurs ;
* **la structure secondaire, estimée** par un critère géométrique simple sur la distance Cα(i)→Cα(i+4) : environ
  6,2 Å pour une hélice α, plus de 11 Å pour un brin étendu. Ce n'est pas DSSP, qui s'appuie sur les liaisons
  hydrogène du squelette ; c'est une approximation assumée, indiquée comme telle, qui suffit à reconnaître d'un
  coup d'œil les hélices et les feuillets ;
* **le ligand** en bâtons colorés par élément, et les **métaux** en sphères, pour voir où la pose se place.

La vue se tourne à la souris et se zoome à la molette. Aucune dépendance en plus de numpy et de Qt.
"""
import math
from typing import Dict, List, Optional, Sequence

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

def _tr(s: str) -> str:
    """Traduit un texte PEINT, que le traducteur d'interface ne peut pas atteindre.

    Il parcourt les widgets et remplace leur propriété de texte ; un texte dessiné n'est la
    propriété de personne. Sans cet appel, sa traduction existe dans les tables et n'est jamais
    appliquée.
    """
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


# couleurs d'éléments de la version Android (CPK)
# Arc-en-ciel N-terminal (bleu) -> C-terminal (rouge), comme les rendus de la PDB, mais en teintes POSÉES :
# la version précédente montait à 0,72 de saturation et 0,95 de valeur, ce qui donne des couleurs criardes sur
# fond sombre. On reste à 0,55 / 0,80, et on quantifie en paliers pour dessiner une polyligne par palier au lieu
# d'un trait par segment.
BANDS = 32


def _rainbow():
    return [QColor.fromHsvF(max(0.0, 0.66 * (1.0 - k / float(BANDS - 1))), 0.55, 0.80) for k in range(BANDS)]


EL_COLORS = {"C": (144, 144, 144), "N": (48, 80, 248), "O": (255, 13, 13), "S": (255, 255, 48),
             "P": (255, 128, 0), "F": (144, 224, 80), "Cl": (31, 240, 31), "Br": (166, 41, 41),
             "I": (148, 0, 148), "H": (235, 235, 235)}
UNKNOWN_EL = (221, 119, 255)        # convention CPK pour un élément non répertorié
METALS = {"ZN": (160, 160, 180), "MG": (138, 255, 0), "MN": (156, 122, 199), "FE": (224, 102, 51),
          "CA": (61, 255, 0), "CU": (200, 128, 51), "NI": (80, 208, 80), "CO": (240, 144, 160),
          "NA": (171, 92, 242), "K": (143, 64, 212)}
HELIX, STRAND, COIL = "H", "E", "C"


RAINBOW = _rainbow()


def het_key(resn, chain, resi) -> str:
    """Identité d'un résidu HETATM, écrite pareil des deux côtés.

    La vue lit le PDB elle-même et le moteur de docking aussi : sans une écriture commune, « le ligand
    choisi » de l'un ne désigne pas le même résidu que celui de l'autre, et masquer le ligand ne masque
    rien.
    """
    return "%s|%s|%s" % (str(resn).strip().upper(), str(chain).strip(), str(resi).strip())


def read_backbone(pdb_text: str):
    """Carbones α par chaîne, dans l'ordre du fichier, plus les hétéro-atomes utiles."""
    chains: Dict[str, List[np.ndarray]] = {}
    names: Dict[str, List[str]] = {}
    het: List[tuple] = []
    metals: List[tuple] = []
    for line in pdb_text.splitlines():
        if len(line) < 54:
            continue
        if line.startswith("ATOM  ") and line[12:16].strip() == "CA":
            ch = line[21] or "A"
            try:
                p = np.array([float(line[30:38]), float(line[38:46]), float(line[46:54])])
            except ValueError:
                continue
            chains.setdefault(ch, []).append(p)
            names.setdefault(ch, []).append(line[17:20].strip())
        elif line.startswith("HETATM"):
            res = line[17:20].strip().upper()
            el = (line[76:78].strip() or line[12:16].strip()[:1]).capitalize()
            try:
                p = (float(line[30:38]), float(line[38:46]), float(line[46:54]))
            except ValueError:
                continue
            if res in ("HOH", "DOD", "WAT"):
                continue
            if res in METALS or el.upper() in METALS:
                metals.append((res if res in METALS else el.upper(), np.array(p)))
            elif el != "H":
                het.append((el, np.array(p), het_key(res, line[21], line[22:26])))
    return {c: np.array(v) for c, v in chains.items() if len(v) >= 3}, names, het, metals


def secondary(ca: np.ndarray) -> List[str]:
    """Structure secondaire approchée, d'après deux distances du squelette.

    Dans une hélice α, Cα(i)→Cα(i+3) vaut environ 5,3 Å et Cα(i)→Cα(i+4) environ 6,2 Å ; dans un brin étendu, ces
    mêmes distances valent près de 10 et 13 Å. Exiger les deux à la fois évite de prendre une boucle allongée pour
    un brin, ce qu'un seul critère faisait massivement. Ce n'est toujours pas DSSP — qui regarde les liaisons
    hydrogène du squelette — et c'est annoncé comme une estimation.
    """
    n = len(ca)
    out = [COIL] * n
    hits = []
    for i in range(n - 4):
        d3 = float(np.linalg.norm(ca[i + 3] - ca[i]))
        d4 = float(np.linalg.norm(ca[i + 4] - ca[i]))
        if 4.6 <= d3 <= 6.3 and 5.3 <= d4 <= 7.2:
            hits.append((i, HELIX))
        elif d3 >= 9.4 and d4 >= 12.2:
            hits.append((i, STRAND))
    # Deux fenêtres consécutives au minimum : une seule fenêtre « étendue » est presque toujours une boucle qui
    # s'allonge, pas un brin. Réglé contre les enregistrements HELIX/SHEET d'une structure réelle (80 % d'accord
    # résidu par résidu sur 5DPV ; voir le test de non-régression).
    k = 0
    while k < len(hits):
        j = k
        while j + 1 < len(hits) and hits[j + 1][0] == hits[j][0] + 1 and hits[j + 1][1] == hits[j][1]:
            j += 1
        if j - k + 1 >= 2:
            for q in range(k, j + 1):
                for z in range(hits[q][0], hits[q][0] + 5):
                    if out[z] == COIL:
                        out[z] = hits[q][1]
        k = j + 1
    return out


def spline(points: np.ndarray, per: int = 6) -> np.ndarray:
    """Courbe de Catmull-Rom passant par tous les points : le ruban suit le squelette sans angles vifs."""
    if len(points) < 3:
        return points
    p = np.vstack([points[0], points, points[-1]])
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for q in range(per):
            s = q / float(per)
            s2, s3 = s * s, s * s * s
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s2
                              + (-p0 + 3 * p1 - 3 * p2 + p3) * s3))
    out.append(points[-1])
    return np.array(out)


class CartoonView(QWidget):
    """Ruban de la protéine, avec le ligand. Tourner : glisser ; zoomer : molette."""

    def __init__(self):
        super().__init__()
        self.chains: Dict[str, np.ndarray] = {}
        self.ss: Dict[str, List[str]] = {}
        self.het: List[tuple] = []
        self.metals: List[tuple] = []
        self.ligand: Optional[np.ndarray] = None
        self.ligand_els: Sequence[str] = []
        self.ligand_bonds: Sequence[tuple] = ()
        self.note = ""
        # Ruban et teintes préparés une fois pour toutes à l'ouverture de la structure. Ils étaient
        # recalculés à CHAQUE image — spline comprise — ce qui rendait la rotation poussive sur une protéine
        # de quelques centaines de résidus, puisqu'on refaisait le même travail soixante fois par seconde.
        self._ribbon: List[tuple] = []           # (chaîne, indices du morceau, structure, teinte)
        self._curves: Dict[str, np.ndarray] = {}
        self._yaw, self._pitch, self._zoom = 0.4, 0.2, 1.0
        self._last = None
        self._center = np.zeros(3)
        self._span = 30.0
        self.setMinimumHeight(150)
        self.setMouseTracking(True)

    # ------------------------------------------------------------ données
    def load_pdb(self, path: str) -> bool:
        try:
            txt = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            return False
        self.chains, _names, self.het, self.metals = read_backbone(txt)
        self.ss = {c: secondary(v) for c, v in self.chains.items()}
        pts = [v for v in self.chains.values()]
        if not pts:
            self.note = "aucun carbone α : ce fichier n'est pas une protéine"
            self.update()
            return False
        allp = np.vstack(pts)
        self._center = allp.mean(axis=0)
        self._span = float(max(allp.max(axis=0) - allp.min(axis=0)).max()) or 30.0
        n_res = sum(len(v) for v in self.chains.values())
        helix = sum(1 for c in self.ss for k in self.ss[c] if k == HELIX)
        strand = sum(1 for c in self.ss for k in self.ss[c] if k == STRAND)
        # Traduit ICI, et pas dessiné brut : ce texte est PEINT dans la vue, et un texte peint ne
        # traverse aucun traducteur — sa traduction pouvait exister sans jamais être appliquée.
        self.note = (_tr("%d chaîne(s), %d résidus — environ %d%% d'hélice et %d%% de brin "
                         "(estimation géométrique)")
                     % (len(self.chains), n_res, round(100 * helix / max(1, n_res)),
                        round(100 * strand / max(1, n_res))))
        self._build_ribbon()
        self.update()
        return True

    def export_scene(self):
        """Construit la scène 3D exportable : ruban de la protéine, ligand, métaux.

        Le ruban est fait de tubes successifs le long de la courbe, le ligand de tubes et de boules. C'est la
        même géométrie que celle affichée, avec les mêmes couleurs : le fichier .glb montre ce qu'on voit.
        """
        from lilian.export3d import Scene
        sc = Scene()
        W = {HELIX: 0.55, STRAND: 0.42, COIL: 0.18}
        for ch, idx, kind, col in self._ribbon:
            curve = self._curves.get(ch)
            if curve is None:
                continue
            c = (col.red(), col.green(), col.blue())
            for a, b in zip(idx[:-1], idx[1:]):
                sc.tube(curve[a], curve[b], W[kind], c)
        if self.ligand is not None and len(self.ligand):
            # Le ligand prend les couleurs normales d'une molécule (carbone gris, H blanc, O rouge, N bleu…)
            # et non une teinte unique : chaque liaison est coupée en son milieu, chaque moitié portant la
            # couleur de son atome. C'est la convention de tous les visualiseurs, et c'est ce qui rend un
            # ligand lisible une fois le fichier ouvert dans PowerPoint.
            def _col(i):
                el = self.ligand_els[i] if i < len(self.ligand_els) else "C"
                return EL_COLORS.get(str(el).capitalize(), UNKNOWN_EL)

            for a, b in (self.ligand_bonds or []):
                if a < len(self.ligand) and b < len(self.ligand):
                    qa, qb = np.asarray(self.ligand[a], float), np.asarray(self.ligand[b], float)
                    mid = (qa + qb) / 2.0
                    sc.tube(qa, mid, 0.16, _col(a))
                    sc.tube(mid, qb, 0.16, _col(b))
            for i, q in enumerate(self.ligand):
                el = self.ligand_els[i] if i < len(self.ligand_els) else "C"
                r = 0.17 if str(el).capitalize() == "H" else 0.26
                sc.ball(q, r, _col(i))
        for name, q in self.metals:
            sc.ball(q, 0.6, METALS.get(str(name), (200, 200, 210)))
        return sc

    def _build_ribbon(self):
        """Prépare le ruban : spline, structure secondaire et couleur par morceau. Appelé à l'ouverture.

        La densité de la spline s'adapte à la taille de la protéine : six points par résidu sur une petite
        structure, deux sur une grosse. Au-delà de quelques milliers de segments, l'œil ne voit plus la
        différence mais la machine, si.
        """
        self._ribbon, self._curves = [], {}
        n_res = sum(len(v) for v in self.chains.values())
        per = 6 if n_res < 250 else (4 if n_res < 600 else 2)
        for ch, ca in self.chains.items():
            if len(ca) < 2:
                continue
            ss = self.ss.get(ch, [COIL] * len(ca))
            curve = spline(ca, per)
            n = len(curve)
            runs = []
            for k in range(n - 1):
                t = k / max(1, n - 1)
                kind = ss[min(len(ss) - 1, int(t * (len(ss) - 1)))]
                band = int(t * (BANDS - 1))                 # teinte par paliers : un trait par palier, pas par segment
                if runs and runs[-1][0] == kind and runs[-1][1] == band:
                    runs[-1][2].append(k + 1)
                else:
                    runs.append((kind, band, [k, k + 1]))
            for kind, band, idx in runs:
                self._ribbon.append((ch, np.asarray(idx, dtype=np.int32), kind, RAINBOW[band]))
            self._curves[ch] = curve

    box_center = None
    box_side = 0.0
    extra: list = []
    _extra_bonds_cache = None

    hidden_het: set = frozenset()

    def set_ligand(self, xyz, els=(), bonds=(), hide_key=None):
        """Ligand en bâtons. `hide_key` retire ce résidu du semis d'hétéro-atomes.

        Les deux chemins dessinaient le même ligand : les bâtons ici, et le semis de pastilles là-bas.
        Décocher « montrer le ligand co-cristallisé » ne coupait que le premier, et les atomes restaient
        à l'écran sans leurs liaisons — exactement l'inverse de ce qu'on demandait.
        """
        self.ligand = None if xyz is None else np.asarray(xyz, float)
        self.ligand_els = list(els)
        self.ligand_bonds = list(bonds)
        self.hidden_het = frozenset([hide_key]) if hide_key else frozenset()
        self.update()

    def set_box(self, center, side: float):
        """Boîte de docking, en fil de fer.

        La voir POSÉE SUR LE RUBAN est le seul moyen de juger d'un centrage avant de lancer des heures
        de calcul : un centre recopié d'un article, ou pris sur le mauvais ligand d'une structure qui en
        compte plusieurs, donne une boîte dans le solvant et un docking qui ne trouve rien.
        """
        self.box_center = None if center is None else np.asarray(center, float)
        self.box_side = float(side or 0.0)
        self.update()

    def set_extra(self, atoms):
        """Atomes supplémentaires à montrer : (x, y, z, élément). Les composants qu'on a cochés."""
        self.extra = list(atoms or [])
        self._extra_bonds_cache = None
        self.update()

    def _extra_bonds(self, pts):
        """Liaisons entre atomes supplémentaires, déduites des distances et mises en cache.

        Les recalculer à chaque image coûterait cher pour un résultat qui ne change jamais tant que la
        liste des composants cochés est la même.
        """
        if getattr(self, "_extra_bonds_cache", None) is not None:
            return self._extra_bonds_cache
        out = []
        n = len(pts)
        if n > 1:
            d = np.linalg.norm(pts[:, None, :] - pts[None, :, :], axis=2)
            for i in range(n):
                for j in range(i + 1, n):
                    if 0.4 < d[i, j] < 1.95:      # au-delà, ce ne sont plus des atomes liés
                        out.append((i, j))
        self._extra_bonds_cache = out
        return out

    # ------------------------------------------------------------ projection
    def _matrix(self):
        cy, sy = math.cos(self._yaw), math.sin(self._yaw)
        cp, sp = math.cos(self._pitch), math.sin(self._pitch)
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        return rx @ ry

    def _project(self, pts: np.ndarray):
        w, h = self.width(), self.height()
        k = 0.78 * min(w, h) / max(self._span, 1e-6) * self._zoom
        q = (np.asarray(pts, float) - self._center) @ self._matrix().T
        return np.column_stack([w / 2 + q[:, 0] * k, h / 2 - q[:, 1] * k]), q[:, 2]

    # ------------------------------------------------------------ dessin
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(14, 17, 21))
        self._paint_extra_and_box(p)
        if not self.chains:
            p.setPen(QColor(150, 155, 165))
            f = QFont(self.font().family())
            f.setPixelSize(12)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter,
                       self.note or _tr("Aucune protéine chargée.\nLance un docking : la cible s'affiche ici."))
            return
        # ---- ruban : une polyligne par palier de couleur, et non un trait par segment.
        # La protéine est dessinée d'abord, en teintes posées ; le ligand passe ensuite, par-dessus tout, avec
        # un halo : c'est lui qu'on vient regarder, il ne doit pas se perdre dans le ruban.
        W = {HELIX: 6.4, STRAND: 5.0, COIL: 2.2}
        order = []
        for ch, idx, kind, col in self._ribbon:
            curve = self._curves.get(ch)
            if curve is None:
                continue
            S, Z = self._project(curve[idx])
            order.append((float(Z.mean()), S, kind, col))
        shown = [h for h in self.het if (h[2] if len(h) > 2 else "") not in self.hidden_het]
        if shown:
            H = np.array([h[1] for h in shown], dtype=float)
            S, Z = self._project(H)
            for i, h in enumerate(shown):
                order.append((float(Z[i]), S[i:i + 1], "het", h[0]))
        for name, q in self.metals:
            S, Z = self._project(q.reshape(1, 3))
            order.append((float(Z[0]), S, "metal", name))
        order.sort(key=lambda s: s[0])
        for _z, S, kind, extra in order:
            if kind in (HELIX, STRAND, COIL):
                # SANS PINCEAU : un QPainterPath est REMPLI si un pinceau est actif, et le pinceau reste
                # celui qu'a laissé le métal ou l'atome dessiné juste avant. Le ruban se remplissait donc
                # d'un aplat gris translucide qui barrait l'espace entre les chaînes — on croyait à une
                # densité de surface alors que c'était une fuite d'état du QPainter.
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(extra, W[kind] * min(1.8, self._zoom), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                path = QPainterPath(QPointF(*S[0]))
                for q in S[1:]:
                    path.lineTo(QPointF(*q))
                p.drawPath(path)
            elif kind == "metal":
                c = METALS.get(str(extra), (200, 200, 210))
                a = S[0]
                g = QLinearGradient(a[0] - 6, a[1] - 6, a[0] + 6, a[1] + 6)
                g.setColorAt(0.0, QColor(*c).lighter(150))
                g.setColorAt(1.0, QColor(*c).darker(130))
                p.setPen(QPen(QColor(20, 22, 26), 1.0))
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(*a), 6.0, 6.0)
            else:
                c = EL_COLORS.get(str(extra).capitalize(), (170, 170, 175))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(*c, 140))
                p.drawEllipse(QPointF(*S[0]), 2.0, 2.0)
        # ---- ligand, toujours au premier plan, avec un halo
        if self.ligand is not None and len(self.ligand):
            S, _Z = self._project(self.ligand)
            p.setPen(QPen(QColor(255, 235, 150, 70), 11.0, Qt.SolidLine, Qt.RoundCap))
            for a, b in (self.ligand_bonds or []):
                if a < len(S) and b < len(S):
                    p.drawLine(QPointF(*S[a]), QPointF(*S[b]))
            p.setPen(QPen(QColor(255, 213, 79), 3.4, Qt.SolidLine, Qt.RoundCap))
            for a, b in (self.ligand_bonds or []):
                if a < len(S) and b < len(S):
                    p.drawLine(QPointF(*S[a]), QPointF(*S[b]))
            p.setPen(QPen(QColor(25, 28, 34), 1.0))
            for i in range(len(S)):
                el = self.ligand_els[i] if i < len(self.ligand_els) else "C"
                p.setBrush(QColor(*EL_COLORS.get(str(el).capitalize(), (255, 213, 79))))
                p.drawEllipse(QPointF(*S[i]), 3.6, 3.6)
        f = QFont(self.font().family())
        f.setPixelSize(11)
        p.setFont(f)
        p.setPen(QColor(154, 163, 178))
        p.drawText(QRectF(6, self.height() - 17, self.width() - 12, 14), Qt.AlignLeft, self.note)
        p.setPen(QColor(120, 128, 142))
        p.drawText(QRectF(6, 3, self.width() - 12, 14), Qt.AlignRight,
                   _tr("glisser : tourner · molette : zoom"))

    # ------------------------------------------------------------ souris
    def mousePressEvent(self, e):
        self._last = e.position()

    def mouseMoveEvent(self, e):
        if self._last is None or not (e.buttons() & Qt.LeftButton):
            return
        d = e.position() - self._last
        self._last = e.position()
        self._yaw += d.x() * 0.01
        self._pitch = max(-1.4, min(1.4, self._pitch + d.y() * 0.01))
        self.update()

    def mouseReleaseEvent(self, _):
        self._last = None

    def wheelEvent(self, e):
        # Cette vue était la seule à inverser le signe chez elle : le sens vient maintenant du
        # point de passage unique, comme dans les six autres.
        from lilian.ui.zoom import delta_zoom
        self._zoom = max(0.3, min(6.0, self._zoom * (1.0015 ** delta_zoom(e))))
        self.update()

    def save_png(self, path: str, dpi: int = 600) -> bool:
        from PySide6.QtGui import QImage
        k = max(1, round(dpi / 96.0))
        img = QImage(self.width() * k, self.height() * k, QImage.Format_ARGB32)
        img.fill(QColor(14, 17, 21))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(k, k)
        self.render(p)
        p.end()
        img.setDotsPerMeterX(int(96 * k / 0.0254))
        img.setDotsPerMeterY(int(96 * k / 0.0254))
        return img.save(path, "PNG")

    def _unused(self):
        return QPainterPath()

    def _paint_extra_and_box(self, p):
        """Composants cochés et boîte de docking, par-dessus le ruban."""
        from PySide6.QtGui import QPen
        extra = getattr(self, "extra", None)
        if extra:
            pts = np.array([[a[0], a[1], a[2]] for a in extra], float)
            s, _z = self._project(pts)
            # ---- LIAISONS, et pas seulement des points.
            #
            # Un semis de pastilles ne se lit pas : on ne distingue ni une eau d'un ion, ni la forme
            # d'un cofacteur. Les liaisons sont déduites des distances, comme partout ailleurs dans
            # Lilian, et déduites UNE FOIS puis gardées tant que les atomes ne changent pas.
            for i, j in self._extra_bonds(pts):
                p.setPen(QPen(QColor(220, 198, 150), 2.2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(*s[i]), QPointF(*s[j]))
            p.setPen(QPen(QColor(30, 30, 30), 1.0))
            for (x, y), a in zip(s, extra):
                p.setBrush(QColor(*EL_COLORS.get(str(a[3]).capitalize(), (255, 176, 48))))
                p.drawEllipse(QPointF(float(x), float(y)), 3.6, 3.6)
            p.setBrush(Qt.NoBrush)
        c = getattr(self, "box_center", None)
        side = float(getattr(self, "box_side", 0.0) or 0.0)
        if c is None or side <= 0:
            return
        half = side / 2.0
        corners = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
                           float) * half + np.asarray(c, float)
        s, _z = self._project(corners)
        pen = QPen(QColor(80, 200, 255, 210), 1.6)
        p.setPen(pen)
        for i in range(8):
            for j in range(i + 1, 8):
                if np.count_nonzero(np.abs(corners[i] - corners[j]) > 1e-6) == 1:
                    p.drawLine(QPointF(*s[i]), QPointF(*s[j]))
