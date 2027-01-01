"""Canevas de briques emboîtables, façon Blueprints d'Unreal Engine 5.

Ce que le canevas fait, et pourquoi :

* **les briques portent leur contenu.** Chaque paramètre, chaque grandeur calculée, chaque borne min/max est écrite
  sur la pièce. Une capture du canevas décrit donc la stratégie complète : c'est fait pour aller dans une figure, et
  c'est la raison pour laquelle il n'y a plus de panneau de réglages sur le côté. Les réglages s'ouvrent dans une
  petite fenêtre, au double-clic sur la brique.
* **aucune liaison automatique.** Les briques posées ne sont liées à rien : on tire un fil à la main depuis le tenon
  (à droite) jusqu'à la brique suivante. Un bouton « lier les blocs proches » fait le travail d'un coup quand on a
  aligné les pièces à vue.
* **déplacer une brique déplace tout ce qui est à sa droite**, et rien à sa gauche : on ouvre de la place dans la
  suite du traitement sans défaire le début. Le critère est géométrique (abscisse), pas l'ordre de la liste.
* **le zoom va dans le sens du geste** : vers le haut on zoome, vers le bas on dézoome. Le sens peut être inversé
  (`invert_zoom`) parce que les pavés tactiles ne rapportent pas tous le même signe.
* **export en 600 dpi** du plan entier, pour un article ou un rapport.

Le canevas ne connaît rien au criblage : il reçoit des dictionnaires et émet des signaux. C'est la fenêtre de
criblage qui décide ce que les briques veulent dire.
"""
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QImage, QLinearGradient, QPainter, QPainterPath,
                           QPen)
from PySide6.QtWidgets import QMenu, QWidget

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` : ce texte n'est le
    texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


BRICK_W = 244.0                       # largeur d'une brique, en unités du plan
HEAD_H = 30.0                         # bandeau du titre
LINE_H = 15.0                         # hauteur d'une ligne d'information
MIN_H = 64.0
NOTCH = 13.0                          # profondeur de l'encoche / du tenon
GAP_X, GAP_Y = 92.0, 30.0
GRID = 32.0
BG = (37, 39, 44)


def brick_height(n_lines: int) -> float:
    return max(MIN_H, HEAD_H + 8.0 + LINE_H * max(0, n_lines))


class BlueprintCanvas(QWidget):
    selected = Signal(int)
    removed = Signal(int)
    edit_asked = Signal(int)
    moved = Signal()
    links_changed = Signal()
    dropped_kind = Signal(str, float, float)      # brique déposée depuis le catalogue, position dans le plan

    def __init__(self, describe: Optional[Callable[[Dict], Tuple[str, List[str], int, Tuple[int, int, int]]]] = None):
        super().__init__()
        self.blocks: List[Dict] = []
        self.links: List[Tuple[str, str]] = []     # liaisons par identifiant de brique, jamais par indice
        self.current = 0
        self.describe = describe or (lambda b: (str(b.get("kind", "")), [], 1, (150, 150, 150)))
        self.zoom = 1.0
        self.offset = QPointF(28.0, 40.0)
        self.invert_zoom = True                    # pavé tactile : vers le haut = zoomer
        self._drag_block: Optional[int] = None
        self._drag_start: Optional[QPointF] = None
        self._orig_pos: List[Tuple[float, float]] = []
        self._drag_set: List[int] = []
        self._panning = False
        self._pan_start = QPointF()
        self._pan_offset = QPointF()
        self._wire_from: Optional[int] = None      # tirage d'un fil en cours
        self._wire_to = QPointF()
        self.setMinimumHeight(300)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setContextMenuPolicy(Qt.DefaultContextMenu)

    # ------------------------------------------------------------ données
    def set_blocks(self, blocks: List[Dict], current: int = 0, links: Optional[List] = None, relayout: bool = False):
        self.blocks = blocks
        for b in self.blocks:
            b.setdefault("id", "")
        if links is not None:
            self.links = [(str(a), str(b)) for a, b in links]
        self.current = max(0, min(current, len(blocks) - 1)) if blocks else 0
        if relayout or any(not b.get("pos") for b in blocks):
            self.layout_chain(keep_existing=not relayout)
        self.prune_links()
        self.update()

    def prune_links(self):
        ids = {b.get("id") for b in self.blocks}
        self.links = [(a, b) for a, b in self.links if a in ids and b in ids and a != b]

    def index_of(self, bid: str) -> Optional[int]:
        for i, b in enumerate(self.blocks):
            if b.get("id") == bid:
                return i
        return None

    def layout_chain(self, keep_existing: bool = False):
        """Pose les briques en escalier de gauche à droite (sans créer de liaison)."""
        x, y = 20.0, 36.0
        for b in self.blocks:
            if keep_existing and b.get("pos"):
                x = max(x, float(b["pos"][0]))
                continue
            b["pos"] = [x, y]
            x += BRICK_W + GAP_X
            y += GAP_Y
        if not keep_existing:
            x, y = 20.0, 36.0
            for b in self.blocks:
                b["pos"] = [x, y]
                x += BRICK_W + GAP_X
                y += GAP_Y
        self.update()

    def world_bounds(self) -> QRectF:
        if not self.blocks:
            return QRectF(0, 0, 400, 300)
        xs = [float(b["pos"][0]) for b in self.blocks]
        ys = [float(b["pos"][1]) for b in self.blocks]
        hs = [self._height(b) for b in self.blocks]
        return QRectF(min(xs) - 30, min(ys) - 34, max(xs) + BRICK_W - min(xs) + 60,
                      max(y + h for y, h in zip(ys, hs)) - min(ys) + 70)

    def fit(self):
        r = self.world_bounds()
        if r.width() <= 0 or r.height() <= 0:
            return
        self.zoom = max(0.2, min(2.0, min(self.width() / r.width(), self.height() / r.height())))
        self.offset = QPointF(-r.left() * self.zoom, -r.top() * self.zoom)
        self.update()

    # ------------------------------------------------------------ conversions plan <-> écran
    def to_screen(self, x: float, y: float) -> QPointF:
        return QPointF(x * self.zoom + self.offset.x(), y * self.zoom + self.offset.y())

    def to_world(self, p: QPointF) -> QPointF:
        return QPointF((p.x() - self.offset.x()) / self.zoom, (p.y() - self.offset.y()) / self.zoom)

    def _height(self, b: Dict) -> float:
        # On compte les lignes APRÈS repliage : une brique dont un réglage tient sur deux lignes doit être
        # plus haute d'autant, sinon le texte replié déborderait et se ferait couper comme avant.
        return brick_height(self._n_lines(b))

    def _n_lines(self, b: Dict) -> int:
        from PySide6.QtGui import QFontMetricsF
        lines = self.describe(b)[1]
        f = QFont(self.font().family(), 8)          # même police que le dessin à zoom 1
        fm = QFontMetricsF(f)
        avail = BRICK_W - 18.0 - NOTCH * 0.55       # marges, encoche de gauche comprise
        n = 0
        for txt in lines:
            if fm.horizontalAdvance(txt) <= avail:
                n += 1
                continue
            cur, k = "", 0
            for word in txt.split(" "):
                trial = (cur + " " + word).strip() if cur else word
                if cur and fm.horizontalAdvance(("" if k == 0 else "   ") + trial) > avail:
                    k += 1
                    cur = word
                else:
                    cur = trial
            n += k + 1
        return n

    def rect_of(self, i: int, zoom: Optional[float] = None, off: Optional[QPointF] = None) -> QRectF:
        z = self.zoom if zoom is None else zoom
        o = self.offset if off is None else off
        x, y = self.blocks[i]["pos"]
        return QRectF(float(x) * z + o.x(), float(y) * z + o.y(), BRICK_W * z, self._height(self.blocks[i]) * z)

    def block_at(self, p: QPointF) -> Optional[int]:
        for i in range(len(self.blocks) - 1, -1, -1):
            if self.rect_of(i).contains(p):
                return i
        return None

    def tenon_at(self, p: QPointF) -> Optional[int]:
        """Index de la brique dont le tenon (demi-cercle de droite) est sous le curseur : départ d'un fil."""
        for i in range(len(self.blocks) - 1, -1, -1):
            r = self.rect_of(i)
            c = QPointF(r.right() + NOTCH * self.zoom * 0.5, r.center().y())
            if (p - c).manhattanLength() < 18 * max(0.6, self.zoom):
                return i
        return None

    # ------------------------------------------------------------ liaisons
    def add_link(self, a: int, b: int) -> bool:
        if a == b or not (0 <= a < len(self.blocks)) or not (0 <= b < len(self.blocks)):
            return False
        ia, ib = self.blocks[a].get("id"), self.blocks[b].get("id")
        if (ia, ib) in self.links:
            return False
        if self._creates_cycle(ia, ib):
            return False
        self.links.append((ia, ib))
        self.links_changed.emit()
        self.update()
        return True

    def _creates_cycle(self, a: str, b: str) -> bool:
        """Une chaîne de traitement ne peut pas revenir sur elle-même."""
        seen, stack = set(), [b]
        while stack:
            cur = stack.pop()
            if cur == a:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(y for x, y in self.links if x == cur)
        return False

    def link_close_blocks(self, tol: float = 150.0) -> int:
        """Relie chaque brique à la plus proche à sa droite, si l'écart est inférieur à `tol` (unités du plan)."""
        made = 0
        for i, b in enumerate(self.blocks):
            bx, by = float(b["pos"][0]), float(b["pos"][1]) + self._height(b) / 2
            best, bd = None, 1e9
            for j, c in enumerate(self.blocks):
                if i == j:
                    continue
                cx, cy = float(c["pos"][0]), float(c["pos"][1]) + self._height(c) / 2
                if cx <= bx:
                    continue
                d = ((cx - (bx + BRICK_W)) ** 2 + (cy - by) ** 2) ** 0.5
                if d < bd:
                    best, bd = j, d
            if best is not None and bd <= tol and self.add_link(i, best):
                made += 1
        return made

    def clear_links(self):
        self.links = []
        self.links_changed.emit()
        self.update()

    def order(self) -> List[int]:
        """Ordre d'exécution : tri topologique des liaisons ; les briques non liées suivent, par abscisse."""
        ids = [b.get("id") for b in self.blocks]
        succ: Dict[str, List[str]] = {i: [] for i in ids}
        deg: Dict[str, int] = {i: 0 for i in ids}
        for a, b in self.links:
            succ[a].append(b)
            deg[b] += 1
        ready = sorted([i for i in ids if deg[i] == 0],
                       key=lambda bid: float(self.blocks[self.index_of(bid)]["pos"][0]))
        out: List[str] = []
        while ready:
            cur = ready.pop(0)
            out.append(cur)
            for nxt in succ[cur]:
                deg[nxt] -= 1
                if deg[nxt] == 0:
                    ready.append(nxt)
            ready.sort(key=lambda bid: float(self.blocks[self.index_of(bid)]["pos"][0]))
        for i in ids:                                    # sécurité : rien ne doit disparaître
            if i not in out:
                out.append(i)
        return [self.index_of(i) for i in out]

    # ------------------------------------------------------------ dessin
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(*BG))
        self._draw_grid(p, self.zoom, self.offset, self.width(), self.height())
        if not self.blocks:
            p.setPen(QColor(150, 155, 165))
            p.setFont(QFont(self.font().family(), 10))
            p.drawText(self.rect(), Qt.AlignCenter,
                       _tr("Canevas vide.\n\nChoisis une catégorie à gauche, puis glisse une "
                           "brique depuis le catalogue.\nDouble-clic sur une brique = ses "
                           "réglages. Suppr = la retirer. Ctrl+Z = annuler.\nTire un fil depuis le "
                           "tenon droit d'une brique vers la suivante pour les lier."))
            return
        self._paint_world(p, self.zoom, self.offset)
        if self._wire_from is not None:
            r = self.rect_of(self._wire_from)
            self._wire(p, QPointF(r.right() + NOTCH * self.zoom, r.center().y()), self._wire_to,
                       QColor(255, 220, 110), self.zoom)

    def _paint_world(self, p: QPainter, zoom: float, off: QPointF):
        for a, b in self.links:
            ia, ib = self.index_of(a), self.index_of(b)
            if ia is None or ib is None:
                continue
            _t, _l, _d, col = self.describe(self.blocks[ia])
            ra, rb = self.rect_of(ia, zoom, off), self.rect_of(ib, zoom, off)
            self._wire(p, QPointF(ra.right() + NOTCH * zoom, ra.center().y()),
                       QPointF(rb.left() - NOTCH * zoom, rb.center().y()), QColor(*col).lighter(135), zoom)
        for i, b in enumerate(self.blocks):
            self._draw_brick(p, i, b, zoom, off)

    def render_image(self, dpi: int = 600, dark: bool = False) -> QImage:
        """Image du plan entier à la résolution demandée (600 dpi par défaut, pour une figure)."""
        r = self.world_bounds()
        scale = max(1.0, dpi / 96.0)
        w = max(1, int(r.width() * scale))
        h = max(1, int(r.height() * scale))
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(QColor(*BG) if dark else QColor(255, 255, 255))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        off = QPointF(-r.left() * scale, -r.top() * scale)
        if dark:
            self._draw_grid(p, scale, off, w, h)
        self._paint_world(p, scale, off)
        p.end()
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        return img

    def _draw_grid(self, p: QPainter, zoom: float, off: QPointF, w: int, h: int):
        step = GRID * zoom
        if step < 6:
            return
        p.setPen(QPen(QColor(48, 51, 58), 1))
        x = off.x() % step
        while x < w:
            p.drawLine(int(x), 0, int(x), h)
            x += step
        y = off.y() % step
        while y < h:
            p.drawLine(0, int(y), w, int(y))
            y += step

    def _piece(self, r: QRectF, zoom: float, left_notch: bool = True) -> QPainterPath:
        """Pièce de puzzle : encoche ronde à gauche, tenon rond à droite.

        `left_notch=False` donne un bord gauche droit : c'est le cas du bloc d'entrée CSV, qui n'a rien avant lui.
        Une encoche qui n'attend personne laisse croire qu'il manque une pièce.
        """
        n = NOTCH * zoom
        radius = 7.0 * zoom
        path = QPainterPath()
        path.moveTo(r.left() + radius, r.top())
        path.lineTo(r.right() - radius, r.top())
        path.quadTo(r.right(), r.top(), r.right(), r.top() + radius)
        cy = r.center().y()
        path.lineTo(r.right(), cy - n)
        path.arcTo(QRectF(r.right() - n, cy - n, 2 * n, 2 * n), 90, -180)
        path.lineTo(r.right(), r.bottom() - radius)
        path.quadTo(r.right(), r.bottom(), r.right() - radius, r.bottom())
        path.lineTo(r.left() + radius, r.bottom())
        path.quadTo(r.left(), r.bottom(), r.left(), r.bottom() - radius)
        if left_notch:
            path.lineTo(r.left(), cy + n)
            path.arcTo(QRectF(r.left() - n, cy - n, 2 * n, 2 * n), -90, 180)
        path.lineTo(r.left(), r.top() + radius)
        path.quadTo(r.left(), r.top(), r.left() + radius, r.top())
        path.closeSubpath()
        return path

    def _wire(self, p: QPainter, start: QPointF, end: QPointF, col: QColor, zoom: float):
        dx = max(30.0 * zoom, abs(end.x() - start.x()) * 0.45)
        path = QPainterPath(start)
        path.cubicTo(QPointF(start.x() + dx, start.y()), QPointF(end.x() - dx, end.y()), end)
        p.setPen(QPen(col, max(1.6, 2.6 * zoom), Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(col)
        p.setPen(Qt.NoPen)
        p.drawEllipse(end, 3.4 * zoom, 3.4 * zoom)

    def _draw_brick(self, p: QPainter, i: int, b: Dict, zoom: float, off: QPointF):
        title, lines, diff, rgb = self.describe(b)
        r = self.rect_of(i, zoom, off)
        col = QColor(*rgb)
        is_cur = i == self.current and zoom == self.zoom and off == self.offset
        grad = QLinearGradient(r.topLeft(), r.bottomLeft())
        grad.setColorAt(0.0, col.lighter(116))
        grad.setColorAt(0.30, QColor(250, 250, 252))
        grad.setColorAt(1.0, QColor(234, 236, 242))
        path = self._piece(r, zoom, left_notch=not b.get("no_left"))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(255, 255, 255, 235) if is_cur else col.darker(150), max(1.4, (3.0 if is_cur else 1.8) * zoom)))
        p.drawPath(path)
        if zoom < 0.3:
            return
        # bandeau de difficulté au-dessus
        p.setFont(QFont(self.font().family(), max(5, int(7.5 * zoom)), QFont.Bold))
        p.setPen(col.lighter(150) if off == self.offset and zoom == self.zoom else col.darker(130))
        p.drawText(QRectF(r.left(), r.top() - 16 * zoom, r.width(), 15 * zoom), Qt.AlignLeft | Qt.AlignVCenter,
                   _tr("difficulté %d/5") % diff)
        # titre sur fond coloré
        head = QRectF(r.left() + 2 * zoom, r.top() + 2 * zoom, r.width() - 4 * zoom, HEAD_H * zoom - 4 * zoom)
        p.setBrush(col.darker(108))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(head, 4 * zoom, 4 * zoom)
        p.setFont(QFont(self.font().family(), max(6, int(9.5 * zoom)), QFont.Bold))
        p.setPen(QColor(20, 22, 26))
        pad = 9 * zoom
        p.drawText(head.adjusted(pad, 0, -pad, 0), Qt.AlignLeft | Qt.AlignVCenter, "%d. %s" % (i + 1, title))
        if zoom < 0.45 or not lines:
            return
        # lignes d'information : ce qui rend la capture d'écran suffisante
        f = QFont(self.font().family(), max(5, int(8.0 * zoom)))
        p.setFont(f)
        fm = QFontMetricsF(f)
        y = r.top() + (HEAD_H + 3) * zoom
        # Les lignes trop longues étaient TRONQUÉES (« même structure can… ») : l'information disparaissait,
        # alors que la brique a justement pour but de porter tous les réglages, lisibles sur une capture.
        # On les coupe maintenant aux espaces et on continue à la ligne suivante, légèrement en retrait.
        # L'encoche de gauche mord sur la zone de texte : sans marge supplémentaire, la première lettre de
        # chaque ligne passe dessous (« Violations » amputé de son V).
        lpad = pad + (NOTCH * zoom * 0.55 if not b.get("no_left") else 0.0)
        avail0 = r.width() - pad - lpad
        wrapped: List[str] = []
        for txt in lines:
            if fm.horizontalAdvance(txt) <= avail0:
                wrapped.append(txt)
                continue
            cur = ""
            first = True
            for word in txt.split(" "):
                trial = (cur + " " + word).strip() if cur else word
                head = trial if first else "   " + trial
                if cur and fm.horizontalAdvance(head) > avail0:
                    wrapped.append(cur if first else "   " + cur)
                    first = False
                    cur = word
                else:
                    cur = trial
            if cur:
                wrapped.append(cur if first else "   " + cur)
        lines = wrapped
        for txt in lines:
            if y + LINE_H * zoom > r.bottom() - 2 * zoom:
                break
            p.setPen(QColor(90, 92, 104) if txt.startswith(("☐", "☑")) else QColor(40, 42, 50))
            # LE PRÉFIXE EST COMPARÉ DANS LA LANGUE AFFICHÉE, PAS EN FRANÇAIS.
            #
            # Ces deux lignes testaient « filtre » et « calcule » en dur. Tant que les briques
            # parlaient français, cela marchait par accident. Une fois leurs intitulés traduits,
            # la ligne anglaise commence par « filters: » ou « computes: » : aucun des deux tests
            # ne reconnaissait plus rien et les deux couleurs disparaissaient — une faute que la
            # traduction elle-même venait d'introduire, invisible à tout contrôle de langue.
            if txt.startswith(_tr("filtre :").split()[0]):
                p.setPen(QColor(150, 60, 10))
            elif txt.startswith(_tr("calcule :").split()[0]):
                p.setPen(QColor(20, 90, 60))
            p.drawText(QRectF(r.left() + lpad, y, avail0, LINE_H * zoom), Qt.AlignLeft | Qt.AlignVCenter,
                       txt if fm.horizontalAdvance(txt) <= avail0 else fm.elidedText(txt, Qt.ElideRight, avail0))
            y += LINE_H * zoom

    # ------------------------------------------------------------ souris et clavier
    def wheelEvent(self, e):
        """Zoom centré sur le curseur. Le geste vers le haut agrandit (voir `invert_zoom`)."""
        # L'INVERSION EST FAITE UNE FOIS, DANS `lilian.ui.zoom`, ET PLUS ICI.
        #
        # Cette vue portait son propre `invert_zoom`, posé à True. Le point de passage commun
        # inversant déjà le signe, l'appliquer une seconde fois annulait le réglage : le geste
        # repartait dans le mauvais sens précisément là où il était bon. L'attribut reste lisible
        # pour qui le consulte, mais il ne décide plus du sens.
        from lilian.ui.zoom import delta_zoom
        d = delta_zoom(e)
        before = self.to_world(e.position())
        self.zoom = max(0.15, min(3.5, self.zoom * (1.0015 ** d)))
        after = self.to_world(e.position())
        self.offset += (after - before) * self.zoom
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            t = self.tenon_at(e.position())
            if t is not None:                            # départ d'un fil
                self._wire_from = t
                self._wire_to = e.position()
                self.update()
                return
        i = self.block_at(e.position())
        if e.button() == Qt.MiddleButton or (e.button() == Qt.LeftButton and i is None):
            self._panning = True
            self._pan_start = e.position()
            self._pan_offset = QPointF(self.offset)
            self.setCursor(Qt.ClosedHandCursor)
            return
        if e.button() == Qt.LeftButton and i is not None:
            self.current = i
            self.selected.emit(i)
            self._drag_block = i
            self._drag_start = e.position()
            self._orig_pos = [(float(b["pos"][0]), float(b["pos"][1])) for b in self.blocks]
            self._drag_set = self.drag_group(i)
            self.update()

    def drag_group(self, i: int) -> List[int]:
        """Briques qui suivent la brique `i` quand on la glisse : **elle seule**.

        Cette méthode emportait autrefois deux choses de plus — tout l'aval par les fils, et les
        briques posées à droite sur la même ligne. L'intention était d'épargner le rangement d'une
        chaîne entière. Le résultat vécu était l'inverse : on prenait une brique pour la décaler de
        deux centimètres et la moitié du plan partait avec elle, **y compris des briques qu'aucun
        fil ne reliait** — le critère « à droite sur la même ligne » n'a jamais demandé de lien.

        Un déplacement doit faire ce qu'il annonce. Ce qui est relié reste relié : les fils sont
        redessinés, pas rompus. Déplacer une chaîne entière se fait en sélectionnant ses briques.
        """
        return [i]

    def mouseMoveEvent(self, e):
        if self._wire_from is not None:
            self._wire_to = e.position()
            self.update()
            return
        if self._panning:
            self.offset = self._pan_offset + (e.position() - self._pan_start)
            self.update()
            return
        if self._drag_block is None or self._drag_start is None:
            over = self.tenon_at(e.position())
            if over is not None:
                self.setCursor(Qt.CrossCursor)
            else:
                self.setCursor(Qt.OpenHandCursor if self.block_at(e.position()) is not None else Qt.ArrowCursor)
            return
        d = (e.position() - self._drag_start) / self.zoom
        for k in self._drag_set:
            x0, y0 = self._orig_pos[k]
            self.blocks[k]["pos"] = [x0 + d.x(), y0 + d.y()]
        self.update()

    def mouseReleaseEvent(self, e):
        if self._wire_from is not None:
            target = self.block_at(e.position())
            src, self._wire_from = self._wire_from, None
            if target is not None and target != src:
                self.add_link(src, target)
            self.update()
            return
        if self._panning:
            self._panning = False
            self.setCursor(Qt.ArrowCursor)
            return
        if self._drag_block is not None:
            moved = any(tuple(b["pos"]) != self._orig_pos[k] for k, b in enumerate(self.blocks))
            self._drag_block = None
            self._drag_start = None
            if moved:
                self.moved.emit()

    def mouseDoubleClickEvent(self, e):
        i = self.block_at(e.position())
        if i is not None:
            self.current = i
            self.edit_asked.emit(i)                      # double-clic = réglages (et non plus suppression)

    def contextMenuEvent(self, e):
        i = self.block_at(e.position())
        menu = QMenu(self)
        if i is not None:
            menu.addAction("Réglages de cette brique…", lambda: self.edit_asked.emit(i))
            menu.addAction(_tr("Retirer cette brique"), lambda: self.removed.emit(i))
            menu.addSeparator()
            bid = self.blocks[i].get("id")
            out = [(a, b) for a, b in self.links if a == bid or b == bid]
            if out:
                menu.addAction("Couper les liaisons de cette brique", lambda: self._cut(bid))
        menu.addAction("Ajuster la vue (F)", self.fit)
        menu.exec(e.globalPos())

    def _cut(self, bid: str):
        self.links = [(a, b) for a, b in self.links if a != bid and b != bid]
        self.links_changed.emit()
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.blocks:
            self.removed.emit(self.current)
        elif e.key() == Qt.Key_F11:
            # FILET POUR F11, EN PLUS DU RACCOURCI DE LA FENÊTRE.
            #
            # La fenêtre de criblage installe bien un QShortcut F11, et je le vois fonctionner ici.
            # Mais l'utilisateur rapporte qu'il ne marche pas chez lui, et un raccourci de fenêtre
            # dépend du contexte : fenêtre réellement active, absence d'un autre F11 ailleurs dans
            # l'application ou pris par le gestionnaire de fenêtres. Le canevas est l'endroit où
            # l'on travaille, donc celui qui a le focus quand on appuie : traiter la touche ici
            # aussi rend le raccourci indépendant de tout cela. `basculer_canevas_seul` est posé
            # par la fenêtre ; sans elle, la touche retombe simplement au parent.
            bascule = getattr(self, "basculer_canevas_seul", None)
            if callable(bascule):
                bascule()
            else:
                super().keyPressEvent(e)
        elif e.key() == Qt.Key_F:
            self.fit()
        elif e.key() == Qt.Key_Plus:
            self.zoom = min(3.5, self.zoom * 1.15)
            self.update()
        elif e.key() == Qt.Key_Minus:
            self.zoom = max(0.15, self.zoom / 1.15)
            self.update()
        else:
            super().keyPressEvent(e)

    # ------------------------------------------------------------ dépôt depuis le catalogue
    def dragEnterEvent(self, e):
        if e.mimeData().hasText():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        kind = e.mimeData().text()
        if not kind:
            return
        pos = e.position() if hasattr(e, "position") else QPointF(e.pos())
        w = self.to_world(QPointF(pos))
        self.dropped_kind.emit(kind, w.x(), w.y())
        e.acceptProposedAction()

    def _unused(self):
        return QPoint()
