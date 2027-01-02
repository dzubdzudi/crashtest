"""Panneau « Calcul » : xtb et PySCF (niveau, mot-clé, solvatation, extras), résultats (IR, orbitales, charges, Fukui, scan, RMN)."""
import math
import os
import tempfile
import time
from pathlib import Path
import traceback
from typing import Callable, Dict, List, Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QSizePolicy, QSplitter,  # noqa: F401
                               QApplication, QCheckBox, QFileDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QSlider, QSpinBox, QTabWidget, QTextEdit, QToolButton, QVBoxLayout, QWidget, QTableWidget, QTableWidgetItem, QScrollArea, QGroupBox)

from lilian.chem import edit
from lilian.engines import manager
from lilian.qm import catalog as C
from lilian.qm import orbitals, pyscfrun, qtaim, spin, surfaces, tasks, xtb
from lilian.ui import panes
from lilian.ui.qm_setup import QmSetup
from lilian.ui.pes_views import Pes2D, Pes3D, HARTREE_KJ
from lilian.ui.scan_dialog import ScanDialog
from lilian.repro import code as repro

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _sans_grilles(res: Dict) -> Dict:
    """Le résultat, prêt à être écrit en JSON.

    Une grille ESP pèse plusieurs mégaoctets et vit déjà à côté en `.npy` ; ce qui est gardé ici,
    c'est le NOM de ces fichiers, que `relire.charger_grilles` sait remettre en place.

    RIEN NE DOIT FAIRE ÉCHOUER L'ÉCRITURE. Une seule valeur que `json` ne sait pas écrire — un
    objet `Vib`, par exemple — et c'est le FICHIER ENTIER qui n'était pas écrit : le calcul de
    fréquences n'en laissait aucun, et sa réouverture annonçait qu'il n'avait rien produit. Un
    calcul perdu parce qu'une de ses valeurs se range mal est le pire échange possible.

    Tout objet inconnu est donc converti par ses attributs, et à défaut écarté — en laissant trace
    de ce qui a été écarté, pour que la relecture puisse le dire au lieu de faire comme si de rien
    n'était.
    """
    import numpy as _np

    ecartes = []

    def propre(v, chemin=""):
        if v is None or isinstance(v, (bool, int, float, str)):
            return v
        if isinstance(v, _np.ndarray):
            return v.tolist() if v.size <= 20000 else None
        if isinstance(v, (_np.integer, _np.floating)):
            return v.item()
        if isinstance(v, dict):
            return {k: propre(x, "%s.%s" % (chemin, k)) for k, x in v.items()
                    if propre(x, "%s.%s" % (chemin, k)) is not None or x is None}
        if isinstance(v, (list, tuple)):
            return [propre(x, chemin) for x in v]
        # Un objet quelconque — un mode de vibration, un réglage. On l'écrit par ses attributs :
        # c'est ainsi que les modes survivent à la fermeture, et que l'onglet IR se remplit à la
        # réouverture au lieu de rester vide.
        champs = getattr(v, "__dict__", None) or {
            n: getattr(v, n) for n in getattr(v, "__slots__", ()) if hasattr(v, n)}
        if champs:
            return {k: propre(x, "%s.%s" % (chemin, k)) for k, x in champs.items()
                    if not k.startswith("_")}
        if hasattr(v, "_asdict"):
            return propre(dict(v._asdict()), chemin)
        ecartes.append(chemin.lstrip("."))
        return None

    out = {k: propre(v, k) for k, v in res.items() if propre(v, k) is not None or v is None}
    if ecartes:
        out["_ecartes"] = sorted(set(ecartes))
    return out


def _tr_journal(s) -> str:
    """Traduit une LIGNE DE JOURNAL avant de l'afficher.

    Les moteurs écrivent leurs messages en français, depuis une centaine d'endroits répartis dans
    `screen/`, `dock/`, `qm/` et `nmr/`. Les traduire un par un demanderait de toucher chacun de ces
    endroits, et le prochain message ajouté serait de nouveau en français sans que rien ne le
    signale. Ils convergent tous ici, au moment d'être affichés : un seul point à traduire, et ce
    qui s'y ajoutera plus tard passera par le même chemin. Les parties variables — un nombre, un nom
    de molécule, un chemin — traversent intactes, la traduction ne portant que sur les morceaux
    connus.
    """
    from lilian.traduction import tr_riche
    return tr_riche(str(s)) or str(s)


def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


STAR = "★"
EV = tasks.HARTREE_EV


def stars(n: int) -> str:
    return STAR * n + "☆" * (5 - n)


# (moteur, nom, charge utile, précision ★, remarque)
LEVELS = ([("xtb", n, opt, 1 if "FF" in n else 2, note) for (n, opt, r, note) in xtb.XTB_LEVELS] +
          [("pyscf", n, i, st, note) for i, (n, m, b, st, d3, note) in enumerate(pyscfrun.PYSCF_LEVELS)])

# Code couleur des charges et des descripteurs, identique à l'ESP : positif = bleu, négatif = rouge.
# Les teintes sont claires pour rester lisibles sur le fond noir de la vue 3D (et acceptables sur fond blanc).
POS_COLOR = (120, 175, 255)
NEG_COLOR = (255, 125, 120)
ZERO_COLOR = (205, 205, 205)


def charge_color(v: float, scale: float = 0.35):
    """Bleu clair (charge positive) -> gris (neutre) -> rouge clair (charge négative) ; `scale` = |q| saturant."""
    x = max(-1.0, min(1.0, float(v) / max(1e-6, scale)))
    ref = POS_COLOR if x >= 0 else NEG_COLOR
    a = abs(x)
    return tuple(int(round(ZERO_COLOR[k] + a * (ref[k] - ZERO_COLOR[k]))) for k in range(3))

XTB_TASKS = [("Point simple (charges)", "sp"), ("Optimisation", "opt"), ("Optimisation + fréquences (IR)", "freq"),
             ("Orbitales (molden)", "orb"), ("Fukui + charges", "fukui"), ("Calcul libre (options xtb)", "free")]


class JobThread(QThread):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)

    def __init__(self, fn: Callable, ctx: tasks.Ctx):
        super().__init__()
        self.fn, self.ctx, self._stop = fn, ctx, False

    def run(self):
        self.ctx.log = self.log.emit
        self.ctx.progress = self.progress.emit
        self.ctx.cancel = lambda: self._stop
        try:
            res = self.fn(self.ctx)
        except Exception:
            res = {"error": traceback.format_exc()}
        if self._stop:
            res = {"error": "Calcul arrêté."}
        self.done.emit(res)

    def stop(self):
        self._stop = True
        for p in list(self.ctx.holder):
            try:
                p.terminate()
            except Exception:
                pass


# ----------------------------------------------------------------------------- petits graphiques
class SpectrumWidget(QWidget):
    """Spectre IR : x = nombre d'onde (cm⁻¹, 4000 → 400), y = intensité IR (km/mol) ou transmittance (%) ; curseur suivant la souris."""
    picked = Signal(int)
    W0, H0 = 780, 420                                  # taille « logique » du dessin (aussi utilisée pour l'export 600 dpi)

    def __init__(self):
        super().__init__()
        self.vibs: List[xtb.Vib] = []
        self.sel = -1
        self.scale = 1.0                               # facteur d'échelle des fréquences (usage courant en DFT : 0,95–0,98)
        self.transmittance = True      # allure d'un spectre expérimental : c'est ce qu'on veut voir d'abord
        self.cursor_x: Optional[float] = None
        # La bande orange ne marque PAS « la ligne sélectionnée » mais « le mode en cours d'animation ».
        # Sans cette distinction, elle restait affichée une fois l'animation arrêtée et se retrouvait aussi
        # dans le PNG enregistré, où elle n'a aucun sens : l'image doit montrer le spectre, pas un curseur.
        self.animating = False
        self.setMinimumHeight(190)
        self.setMouseTracking(True)

    def set_vibs(self, vibs):
        self.vibs, self.sel = vibs, -1
        self.animating = False
        self.update()

    def set_animating(self, on: bool):
        if bool(on) != self.animating:
            self.animating = bool(on)
            self.update()

    def _fx(self, f, w, left, right):
        return left + (4000 - f) / 3600 * (w - left - right)

    def _curve(self):
        has_int = any(v.ir > 0 for v in self.vibs)
        mx = max([v.ir for v in self.vibs] + [1e-6]) if has_int else 1.0
        xs = np.linspace(400, 4000, 900)
        y = np.zeros_like(xs)
        for v in self.vibs:
            f = v.freq * self.scale
            if f > 0:
                y += (v.ir / mx if has_int else 1.0) / (1 + ((xs - f) / 18.0) ** 2)
        return xs, y, has_int, mx

    def draw(self, p, w, h, hover=True):
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(QRectF(0, 0, w, h), QColor("white"))
        left, right, top, bot = 62, 14, 16, 46
        base = h - bot
        p.setPen(QColor(60, 60, 60))
        p.drawLine(left, base, w - right, base)
        p.drawLine(left, top, left, base)
        # Taille en PIXELS, pas en points : dans l'image 600 dpi, le peintre est agrandi d'un facteur entier et
        # Qt convertit les points avec la résolution de l'image. Une police de 9 points devenait 9/72 × 600 × k,
        # soit des caractères énormes et coupés — c'est ce qui rendait le spectre enregistré illisible.
        f = QFont(self.font().family())
        f.setPixelSize(12)
        p.setFont(f)
        for fr in range(400, 4001, 400):
            x = self._fx(fr, w, left, right)
            p.drawLine(QPointF(x, base), QPointF(x, base + 4))
            p.drawText(QRectF(x - 24, base + 5, 48, 14), Qt.AlignCenter, str(fr))
        p.drawText(QRectF(left, h - 20, w - left - right, 16), Qt.AlignCenter, _tr("Nombre d'onde (cm⁻¹)"))
        p.save()
        p.translate(14, (top + base) / 2)
        p.rotate(-90)
        p.drawText(QRectF(-110, -10, 220, 18), Qt.AlignCenter, "Transmittance (%)" if self.transmittance else _tr("Intensité IR (km·mol⁻¹)"))
        p.restore()
        if not self.vibs:
            p.drawText(QRectF(left, top, w - left - right, base - top), Qt.AlignCenter, _tr("Lance « Optimisation + fréquences »"))
            return
        xs, y, has_int, mx = self._curve()
        ymax = max(float(y.max()), 1e-9)
        if self.transmittance:                         # T = 100·10^(−1,2·A) avec A normalisé : allure d'un spectre expérimental (qualitatif)
            val = 100.0 * 10 ** (-1.2 * y / ymax)
            pos = lambda v: top + (100 - v) / 100 * (base - top)
            ticks = [(0, "0"), (50, "50"), (100, "100")]
            ylab = lambda t: pos(t)
        else:
            val = y / ymax * (mx if has_int else 1.0)
            top_val = (mx if has_int else 1.0)
            pos = lambda v: base - v / top_val * (base - top - 6)
            ticks = [(0, "0"), (top_val / 2, f"{top_val / 2:.0f}" if has_int else ""), (top_val, f"{top_val:.0f}" if has_int else "")]
            ylab = pos
        for tv, tl in ticks:
            yy = ylab(tv)
            p.drawLine(QPointF(left - 4, yy), QPointF(left, yy))
            if tl:
                p.drawText(QRectF(left - 44, yy - 7, 38, 14), Qt.AlignRight | Qt.AlignVCenter, tl)
        path = QPainterPath(QPointF(self._fx(xs[0], w, left, right), pos(val[0])))
        for xv, vv in zip(xs, val):
            path.lineTo(self._fx(xv, w, left, right), pos(vv))
        p.setPen(QPen(QColor(30, 80, 190), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        for k, v in enumerate(self.vibs):
            fr = v.freq * self.scale
            if v.freq <= 0:                             # modes imaginaires : repères rouges
                x = self._fx(max(400, min(4000, abs(fr))), w, left, right)
                p.setPen(QPen(QColor(210, 50, 50), 1.4))
                p.drawLine(QPointF(x, base), QPointF(x, base - 14))
            if hover and self.animating and k == self.sel and v.freq > 0:
                x = self._fx(fr, w, left, right)
                p.setPen(QPen(QColor(230, 120, 0), 2))
                p.drawLine(QPointF(x, base), QPointF(x, top))
        if hover and self.cursor_x is not None and left <= self.cursor_x <= w - right:
            fr = 4000 - (self.cursor_x - left) / (w - left - right) * 3600
            p.setPen(QPen(QColor(120, 120, 120), 1, Qt.DashLine))
            p.drawLine(QPointF(self.cursor_x, top), QPointF(self.cursor_x, base))
            p.setPen(QColor(30, 30, 30))
            p.drawText(QRectF(min(self.cursor_x + 6, w - 96), top, 92, 16), Qt.AlignLeft, f"{fr:.0f} cm⁻¹")

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p, self.width(), self.height())

    def save_png(self, path: str, dpi: int = 600):
        """PNG à 600 dpi : 6,5 pouces de large (3900 px) ; le dessin logique 780×420 est agrandi d'un facteur entier."""
        k = int(round(6.5 * dpi / self.W0))
        img = QImage(self.W0 * k, self.H0 * k, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        p = QPainter(img)
        p.scale(k, k)
        self.draw(p, self.W0, self.H0, hover=False)
        p.end()
        return img.save(path, "PNG")

    def mouseMoveEvent(self, e):
        self.cursor_x = e.position().x()
        self.update()

    def leaveEvent(self, _):
        self.cursor_x = None
        self.update()

    def mousePressEvent(self, e):
        if not self.vibs:
            return
        w = self.width()
        fr = 4000 - (e.position().x() - 62) / (w - 62 - 14) * 3600
        pos = [(abs(v.freq * self.scale - fr), k) for k, v in enumerate(self.vibs) if v.freq > 0]
        if pos:
            self.sel = min(pos)[1]
            self.picked.emit(self.sel)
            self.update()


def pas_de_graduation(etendue: float, cibles: int = 7, candidats=()) -> float:
    """Un pas de graduation lisible pour une étendue donnée.

    Les deux axes du scan avaient un pas FIGÉ : 0,5 Å pour les distances, 50 kJ/mol pour les
    énergies. C'est juste pour l'étendue qu'on avait en tête en l'écrivant, et faux pour toutes les
    autres. Un scan de 2,5 à 1,5 Å — une étendue de 1 Å, ce qui est courant pour une liaison qu'on
    étire — ne pouvait donner que trois traits : 2,5, 2,0 et 1,5. On lisait la courbe en comptant
    les pixels. Une barrière de 20 kJ/mol, elle, n'avait aucune graduation du tout.

    Le pas est donc choisi d'après l'étendue, parmi des valeurs qu'un lecteur reconnaît au premier
    coup d'œil (1, 2, 2,5 et 5, et leurs multiples par une puissance de dix) : un pas de 0,3 ou de
    0,7 oblige à faire une addition pour lire une position.
    """
    etendue = abs(float(etendue))
    if not (etendue > 0) or etendue != etendue:
        return 1.0
    brut = etendue / max(1, cibles)
    expo = math.floor(math.log10(brut)) if brut > 0 else 0
    base = 10.0 ** expo
    for mult in (candidats or (1.0, 2.0, 2.5, 5.0, 10.0)):
        if base * mult >= brut:
            return base * mult
    return base * 10.0


class ScanWidget(QWidget):
    """Courbe du scan relaxé, en un ou DEUX panneaux selon le type de scan.

    Quatre choix dictés par l'usage :

    * **ΔE en kJ/mol**, avec une graduation tous les 50 kJ/mol : c'est l'unité dans laquelle on parle d'une barrière.
    * **l'axe des distances va de la valeur initiale à la valeur finale**, dans l'ordre du scan. Trié par ordre
      croissant, un rapprochement se lisait à l'envers.
    * **une graduation tous les 0,5 Å**, pour lire une distance sans compter les pixels.
    * le point courant est mis en évidence, et le maximum annoté : c'est la barrière.

    DEUX PANNEAUX pour un scan en deux étapes. Les deux étapes portent sur des couples d'atomes
    DIFFÉRENTS : leurs distances n'ont aucune raison de couvrir la même plage, ni même de désigner la même
    chose. Tracées sur un axe commun, elles se tassaient chacune sur une poignée de pixels et donnaient
    deux segments presque horizontaux à des hauteurs différentes — un graphe qui n'apprenait rien. Chaque
    étape a donc son panneau, son axe, et la couleur du couple qu'elle fait varier.
    """

    picked = Signal(int)

    #: couleur de chaque étape, la même que les pastilles de désignation des atomes
    #: Largeur maximale du panneau fusionné, en multiples de sa hauteur. Au-delà, les pentes
    #: s'aplatissent et le profil devient illisible.
    RAPPORT_MAX = 2.0

    LEG_COLORS = [QColor(58, 111, 216), QColor(214, 69, 58)]
    LEG_LIGHT = [QColor(79, 195, 247), QColor(240, 128, 118)]

    def __init__(self):
        super().__init__()
        self.d: List[float] = []
        self.e: List[float] = []            # en kJ/mol, relatif au PREMIER point du scan
        self.n_imag: List[Optional[int]] = []
        self.legs: List[int] = []
        self.leg_labels: List[str] = []
        self.cur = 0
        #: Vrai le temps d'un rendu destiné à une figure : les repères qui disent « où en est
        #: l'animation » et « quelle image est affichée en 3D » n'y ont pas leur place. Ils
        #: désignent un état de l'interface, pas un résultat, et sur une figure ils feraient croire
        #: à un point remarquable qui n'en est pas un.
        self._pour_figure = False
        #: Les deux séries en un seul graphe plutôt qu'en deux panneaux côte à côte.
        self.fusionner = False
        #: Grossissement de l'axe des rangs, et centre de la fenêtre visible (0 à 1).
        self.zoom = 1.0
        self.centre = 0.5
        self.hover: Optional[int] = None
        # Position du point qui suit l'animation. Entière, elle saute d'une image calculée à l'autre ; en
        # fraction d'image, elle glisse le long de la courbe au même rythme que la molécule bouge en 3D.
        self.curf: Optional[float] = None
        self.setMinimumHeight(190)
        self.setMouseTracking(True)         # l'infobulle suit le curseur sans qu'on ait à cliquer
        # LE PINCEMENT DOIT ÊTRE DEMANDÉ POUR ARRIVER. Sans cet appel, Qt ne compose jamais les
        # deux doigts en un geste et le widget ne reçoit rien ; les gestes natifs du pavé tactile,
        # eux, arrivent d'office, mais pas sur toutes les plateformes.
        from PySide6.QtCore import Qt as _Qt
        self.grabGesture(_Qt.PinchGesture)

    def set_data(self, d, e, n_imag=None, legs=None, leg_labels=None):
        self.d, self.e, self.n_imag, self.cur = list(d), list(e), n_imag or [], 0
        self.legs = [int(x) for x in (legs or [])]
        self.leg_labels = list(leg_labels or [])
        self.curf = None
        self.hover = None
        self.update()

    def vers_csv(self) -> str:
        """Les valeurs du scan, telles qu'on les reprendrait dans un tableur.

        Le graphe sert à voir la barrière ; le tableau sert à la refaire ailleurs, à la comparer à
        un autre scan, ou à la porter dans une figure d'article. Les deux énergies sont données :
        celle relative au premier point, qui est ce qu'on lit sur la courbe, et le nombre de
        fréquences imaginaires quand il a été calculé, qui dit si une image est un vrai minimum.
        """
        lignes = ["image;distance_A;E_relative_kJ_mol;frequences_imaginaires;etape"]
        for i, (d, e) in enumerate(zip(self.d, self.e)):
            n = ""
            if i < len(self.n_imag) and self.n_imag[i] is not None:
                n = str(int(self.n_imag[i]))
            etape = str(self.legs[i] + 1) if i < len(self.legs) else "1"
            lignes.append("%d;%.6f;%.6f;%s;%s" % (i + 1, float(d), float(e), n, etape))
        return "\n".join(lignes) + "\n"

    def image_du_graphe(self, echelle: float = 600.0 / 96.0, avec_curseur: bool = False):
        """Le graphe en image, SANS le point qui suit la molécule.

        Ce point dit où en est l'animation : il a sa place à l'écran et aucune dans une figure, où
        il ferait croire à un résultat particulier sur une image quelconque. On l'éteint le temps du
        rendu, puis on le remet — la vue à l'écran ne doit pas changer parce qu'on a exporté.
        """
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtCore import QPoint, QRect
        garde_cur, garde_hover = self.curf, self.hover
        if not avec_curseur:
            self.curf, self.hover = None, None
            self._pour_figure = True
        try:
            larg = max(1, int(self.width() * echelle))
            haut = max(1, int(self.height() * echelle))
            img = QImage(larg, haut, QImage.Format_RGB32)
            dpm = int(round(96.0 * echelle / 0.0254))
            img.setDotsPerMeterX(dpm)
            img.setDotsPerMeterY(dpm)
            img.fill(QColor(255, 255, 255))
            p = QPainter(img)
            p.setRenderHint(QPainter.Antialiasing, True)
            p.setRenderHint(QPainter.TextAntialiasing, True)
            p.scale(echelle, echelle)
            self.render(p, QPoint(0, 0), QRect(0, 0, self.width(), self.height()))
            p.end()
            return img
        finally:
            self.curf, self.hover = garde_cur, garde_hover
            self._pour_figure = False
            self.update()

    def set_cursor(self, f: Optional[float]):
        """Position continue du point d'animation, en index d'image (2,5 = entre la 3e et la 4e)."""
        self.curf = None if f is None else float(f)
        self.update()

    # ---- géométrie du tracé
    L, R, TOP, BOT = 58, 14, 16, 34
    GAP = 26                                 # blanc entre les deux panneaux

    def _spans(self):
        """Découpe les points en étapes : [(premier, dernier_inclus), …]. Une seule étape par défaut."""
        if not self.d:
            return []
        if len(self.legs) != len(self.d) or len(set(self.legs)) < 2:
            return [(0, len(self.d) - 1)]
        out, start = [], 0
        for k in range(1, len(self.legs) + 1):
            if k == len(self.legs) or self.legs[k] != self.legs[start]:
                out.append((start, k - 1))
                start = k
        return out

    def _rects(self, w, h):
        """Rectangle de tracé de chaque étape.

        En mode FUSIONNÉ, il n'y en a qu'un, qui porte les deux séries bout à bout : la courbe
        devient continue et l'on voit d'un coup d'œil le profil complet, au prix de l'axe des
        distances — deux liaisons différentes n'ont pas d'abscisse commune. C'est la bande de
        couleur, sous le graphe, qui dit alors quelle liaison est balayée sur quel intervalle.
        """
        spans = self._spans()
        if not spans:
            return []
        if self.fusionner and len(spans) > 1:
            # LA LARGEUR EST BORNÉE PAR LA HAUTEUR.
            #
            # Un seul panneau prend toute la largeur disponible ; dans un écran large, la courbe
            # s'étale alors sur plus de deux mille pixels pour trois cents de haut. Les pentes
            # s'aplatissent, un sommet devient un plateau, et le profil cesse de se lire d'un coup
            # d'œil — ce qui était pourtant la raison de le fusionner. On garde donc des
            # proportions voisines de celles d'une figure d'article, et on centre ce qui reste.
            dispo = float(w - self.L - self.R)
            # LA MARGE DU BAS EST PLUS HAUTE EN FUSIONNÉ : il faut y loger les numéros d'image,
            # puis les bandes, puis leurs étiquettes. Gardée telle quelle, la dernière ligne
            # tombait hors du widget et l'intervalle de chaque liaison disparaissait.
            haut = float(h - self.TOP - self.BOT - 24)
            large = min(dispo, max(360.0, haut * self.RAPPORT_MAX))
            gauche = float(self.L) + (dispo - large) / 2.0
            return [(spans[0][0], spans[-1][1],
                     QRectF(gauche, float(self.TOP), large, haut))]
        n = len(spans)
        total = w - self.L - self.R - self.GAP * (n - 1)
        # Chaque panneau reçoit une largeur proportionnelle à SON NOMBRE D'IMAGES : une étape de trois
        # points n'a pas besoin d'autant de place qu'une étape de trente.
        counts = [b - a + 1 for a, b in spans]
        tot = float(sum(counts)) or 1.0
        out, x = [], float(self.L)
        for k, (a, b) in enumerate(spans):
            ww = total * counts[k] / tot
            out.append((a, b, QRectF(x, float(self.TOP), ww, float(h - self.TOP - self.BOT))))
            x += ww + self.GAP
        return out

    def _fraction(self, k, a, b):
        """Position de l'image `k` dans le panneau, de 0 à 1, grossissement compris.

        Le zoom n'agit QUE sur l'axe des rangs. L'échelle des énergies reste entière, pour que
        deux lectures d'un même profil soient comparables : un sommet ne doit pas changer de
        hauteur apparente parce qu'on a regardé de plus près.
        """
        brut = (k - a) / float(max(1, b - a))
        if self.zoom <= 1.0:
            return brut
        demi = 0.5 / self.zoom
        gauche = min(max(self.centre - demi, 0.0), 1.0 - 2 * demi)
        return (brut - gauche) / (2 * demi)

    def _visible(self, k, a, b):
        """L'image `k` tombe-t-elle dans la fenêtre affichée ?"""
        f = self._fraction(k, a, b)
        return -0.02 <= f <= 1.02

    def wheelEvent(self, e):
        """La molette grossit l'axe des rangs autour du curseur, et seulement en fusionné.

        En panneaux séparés, chaque série a déjà son axe de distances à son échelle : il n'y a
        rien à rapprocher. Le grossissement se centre sous le curseur, parce qu'on zoome sur ce
        qu'on regarde et non sur le milieu de la figure.
        """
        if not (self.fusionner and len(self._spans()) > 1):
            e.ignore()
            return
        from lilian.ui import zoom as Z
        rects = self._rects(self.width(), self.height())
        if not rects:
            return
        _a, _b, r = rects[0]
        if r.width() > 0:
            sous = (e.position().x() - r.x()) / r.width()
            demi = 0.5 / max(1.0, self.zoom)
            gauche = min(max(self.centre - demi, 0.0), 1.0 - 2 * demi)
            self.centre = min(max(gauche + sous * 2 * demi, 0.0), 1.0)
        # UN ZOOM PROPORTIONNEL AU GESTE, ET DOUX.
        #
        # Le facteur était fixe : un cran de molette multipliait le grossissement par 1,25, et sur
        # un pavé tactile — qui envoie des dizaines d'événements par seconde — la figure passait de
        # la vue entière au grossissement maximal avant qu'on ait levé les doigts. On suit donc
        # l'amplitude réelle du geste, avec un pas assez petit pour qu'on puisse s'arrêter où l'on
        # veut : un cran de molette (120 unités) grossit d'environ 9 %.
        self._appliquer_zoom(Z.delta_zoom(e))
        e.accept()

    PAS_ZOOM = 1400.0        # plus ce nombre est grand, plus le zoom est progressif

    def _appliquer_zoom(self, delta: float):
        """Applique un grossissement proportionnel à `delta` (positif = agrandir)."""
        import math
        facteur = math.exp(float(delta) / self.PAS_ZOOM)
        self.zoom = min(20.0, max(1.0, self.zoom * facteur))
        if self.zoom <= 1.0:
            self.centre = 0.5
        self.update()

    def event(self, e):
        """Le pincement du pavé tactile zoome, comme la molette.

        C'est le geste naturel pour grossir une figure, et il arrive par un chemin à lui : selon la
        plateforme, Qt l'envoie comme geste natif (pavé tactile Windows et macOS) ou comme geste de
        pincement reconnu. On accepte les deux, et le pas est le même que celui de la molette pour
        que les deux façons de faire se ressemblent.
        """
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.NativeGesture:
            from PySide6.QtCore import Qt as _Qt
            if e.gestureType() == _Qt.ZoomNativeGesture and self.fusionner:
                # `value()` est un accroissement relatif : 0,1 veut dire « dix pour cent de plus ».
                self._appliquer_zoom(float(e.value()) * self.PAS_ZOOM)
                return True
        elif e.type() == QEvent.Gesture:
            from PySide6.QtCore import Qt as _Qt
            from PySide6.QtWidgets import QPinchGesture
            g = e.gesture(_Qt.PinchGesture)
            if g is not None and self.fusionner:
                if g.changeFlags() & QPinchGesture.ScaleFactorChanged:
                    import math
                    f = float(g.scaleFactor())
                    if f > 0:
                        self._appliquer_zoom(math.log(f) * self.PAS_ZOOM)
                return True
        return super().event(e)

    def mouseDoubleClickEvent(self, e):
        """Retour à la vue entière : un grossissement doit toujours pouvoir être défait."""
        if self.zoom != 1.0:
            self.zoom, self.centre = 1.0, 0.5
            self.update()
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def _dessiner_bandes(self, p, rect, w, h, emin, emax, step_e, yof):
        """Trace le graphe fusionné : grille, axe des rangs, et une bande par série.

        La bande remplace l'axe des distances, qui n'a plus de sens une fois les deux séries mises
        bout à bout. Elle porte la couleur de sa série, le nom de la liaison balayée et l'intervalle
        parcouru : on lit donc toujours quelle liaison varie et de combien, sans prétendre que les
        deux séries partagent une abscisse.
        """
        from PySide6.QtGui import QBrush
        y0, y1 = rect.top(), rect.bottom()
        # grille horizontale, comme en panneaux séparés
        p.setPen(QPen(QColor(226, 230, 236), 1))
        v = math.ceil(emin / step_e) * step_e
        while v <= emax + 1e-6:
            p.drawLine(QPointF(rect.x(), yof(v)), QPointF(rect.right(), yof(v)))
            v += step_e
        p.setPen(QColor(90, 95, 105))
        p.drawLine(QPointF(rect.x(), y1), QPointF(rect.right(), y1))
        p.drawLine(QPointF(rect.x(), y0), QPointF(rect.x(), y1))

        spans = self._spans()
        n_total = float(max(1, spans[-1][1] - spans[0][0]))
        # Les numéros d'image s'écrivent juste sous l'axe ; les bandes passent en dessous, sinon
        # les deux se superposent et aucun des deux ne se lit.
        haut_bande = 13.0
        y_bande = y1 + 19.0
        for idx, (a, b) in enumerate(spans):
            # Les bandes suivent le même grossissement que la courbe : sans cela elles
            # désigneraient des intervalles qui ne sont plus sous elles.
            x_a = rect.x() + self._fraction(a, spans[0][0], spans[-1][1]) * rect.width()
            x_b = rect.x() + self._fraction(b, spans[0][0], spans[-1][1]) * rect.width()
            x_a = min(max(x_a, rect.x()), rect.right())
            x_b = min(max(x_b, rect.x()), rect.right())
            if x_b - x_a < 1.0:
                continue
            col = self.LEG_COLORS[idx % len(self.LEG_COLORS)]
            # La bande est pleine mais discrète : elle situe, elle ne doit pas rivaliser avec la
            # courbe, qui porte le résultat.
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 56)))
            p.drawRect(QRectF(x_a, y_bande, max(1.0, x_b - x_a), haut_bande))
            p.setPen(QPen(col, 2.0))
            p.drawLine(QPointF(x_a, y_bande), QPointF(x_b, y_bande))
            # PAS DE TRAIT VERTICAL À LA JONCTION.
            #
            # Le changement de liaison est déjà porté deux fois : par la couleur de la courbe, qui
            # change au même endroit, et par celle de la bande sous l'axe. Une troisième marque
            # ajoutait un trait en travers du tracé sans rien apprendre, et coupait visuellement un
            # profil dont la continuité est justement ce qu'on vient regarder.
            lab = self.leg_labels[idx] if idx < len(self.leg_labels) else ""
            texte = "%s  %.2f → %.2f Å" % (lab, self.d[a], self.d[b]) if lab \
                else "%.2f → %.2f Å" % (self.d[a], self.d[b])
            p.setPen(col)
            p.drawText(QRectF(x_a, y_bande + haut_bande, max(1.0, x_b - x_a), 14),
                       Qt.AlignCenter, texte)
        # ---- GRADUATIONS DE L'AXE DES RANGS.
        #
        # Elles manquaient : la bande disait quelle liaison varie, jamais OÙ l'on se trouve dans
        # la série. Sans numéro d'image, une vue grossie ne se rattache à rien — on ne sait ni
        # quelle portion on regarde, ni comment revenir à ce qu'on vient de voir.
        premier, dernier = spans[0][0], spans[-1][1]
        total_images = dernier - premier + 1
        pas = max(1, int(round(total_images / max(1.0, self.zoom) / 8.0)))
        p.setPen(QColor(110, 115, 125))
        k = premier
        while k <= dernier:
            f = self._fraction(k, premier, dernier)
            if -0.001 <= f <= 1.001:
                x = rect.x() + f * rect.width()
                p.drawLine(QPointF(x, y1), QPointF(x, y1 + 3))
                p.drawText(QRectF(x - 24, y1 + 3, 48, 13), Qt.AlignCenter, str(k + 1))
            k += pas

        p.setPen(QColor(140, 145, 155))
        legende = _tr("images, dans l'ordre du calcul")
        if self.zoom > 1.0:
            # UNE VUE GROSSIE DOIT SE PRÉSENTER COMME TELLE. Sans cela on la prend pour un autre
            # calcul : l'échelle d'énergie a changé, une seule série est visible, et rien ne dit
            # que c'est un détail de la figure précédente.
            vus = [k for k in range(premier, dernier + 1)
                   if -0.001 <= self._fraction(k, premier, dernier) <= 1.001]
            if vus:
                legende = _tr("images %d à %d sur %d — grossi ×%.1f, double-clic pour tout voir") \
                    % (vus[0] + 1, vus[-1] + 1, total_images, self.zoom)
        p.drawText(QRectF(rect.x(), rect.top() - 15, rect.width(), 13),
                   Qt.AlignRight | Qt.AlignVCenter, legende)
        p.setBrush(Qt.NoBrush)

    def _bounds_of(self, a, b):
        """(départ, arrivée, borne gauche, borne droite) pour les points a..b.

        Les bornes suivent le SENS DU SCAN : si la distance diminue, la borne gauche est la plus grande
        valeur. Un rapprochement se lit donc de gauche à droite comme il s'est déroulé.
        """
        d0, d1 = self.d[a], self.d[b]
        pad = max(0.05, abs(d1 - d0) * 0.04)
        sign = 1.0 if d1 >= d0 else -1.0
        return d0, d1, d0 - sign * pad, d1 + sign * pad

    def _erange(self):
        """Échelle d'énergie COMMUNE aux deux panneaux : sans cela, deux marches de hauteurs très
        différentes paraîtraient identiques, ce qui est précisément ce qu'on cherche à comparer.

        GROSSIE, ELLE SUIT CE QUI EST VISIBLE. Garder l'échelle entière pendant un zoom rendait
        celui-ci inutile : une région plate de quelques kJ/mol restait écrasée dans un dixième de
        la hauteur, et l'on avait rapproché l'axe des rangs pour ne rien voir de plus. L'argument
        de comparabilité vaut entre deux profils, pas à l'intérieur d'un même profil qu'on examine
        de près — et la graduation dit à tout moment où l'on se trouve.
        """
        valeurs = self.e
        if self.fusionner and self.zoom > 1.0 and self.e:
            spans = self._spans()
            if spans:
                a, b = spans[0][0], spans[-1][1]
                dedans = [v for k, v in enumerate(self.e) if self._visible(k, a, b)]
                if len(dedans) >= 2:
                    valeurs = dedans
        hi = max(valeurs) if valeurs else 0.0
        lo = min(valeurs) if valeurs else 0.0
        etendue = hi - lo
        if self.fusionner and self.zoom > 1.0 and valeurs is not self.e:
            # Sur une fenêtre étroite on ne force pas un minimum de 50 kJ/mol : ce plancher est
            # là pour qu'un profil entier et plat ne soit pas grossi en bruit, pas pour empêcher
            # de regarder de près une région qu'on a choisi d'examiner.
            marge = max(etendue * 0.12, 0.5)
            return lo - marge, hi + marge
        span = max(50.0, etendue * 1.15)
        emin = lo - max(5.0, etendue * 0.07)
        return emin, emin + span

    def _bounds(self):
        """Compatibilité : bornes du premier panneau, plus l'échelle d'énergie."""
        if not self.d:
            return 0.0, 1.0, 0.0, 1.0, self._erange()
        a, b = self._spans()[0]
        d0, d1, left, right = self._bounds_of(a, b)
        return d0, d1, left, right, self._erange()

    def _emin_emax(self):
        return self._erange()

    def _pt(self, k, w=None, h=None):
        w = self.width() if w is None else w
        h = self.height() if h is None else h
        emin, emax = self._erange()
        for a, b, r in self._rects(w, h):
            if a <= k <= b:
                if self.fusionner and len(self._spans()) > 1:
                    # L'ABSCISSE DEVIENT LE NUMÉRO D'IMAGE.
                    #
                    # Les deux séries balaient des liaisons différentes : porter leurs distances
                    # sur un même axe ferait croire à une grandeur commune qui n'existe pas, et
                    # placerait côte à côte des points sans rapport. Le rang, lui, est le seul
                    # ordre que les deux séries partagent réellement — c'est celui du calcul.
                    x = r.x() + self._fraction(k, a, b) * r.width()
                    y = r.bottom() - (self.e[k] - self._erange()[0]) / \
                        ((self._erange()[1] - self._erange()[0]) or 1e-9) * r.height()
                    return x, y
                _d0, _d1, left, right = self._bounds_of(a, b)
                x = r.x() + (self.d[k] - left) / ((right - left) or 1e-9) * r.width()
                y = r.bottom() - (self.e[k] - emin) / ((emax - emin) or 1e-9) * r.height()
                return x, y
        return self.L, h - self.BOT

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.draw(p, self.width(), self.height())

    def draw(self, p: QPainter, w: int, h: int):
        p.fillRect(QRectF(0, 0, w, h), QColor(255, 255, 255))
        f = QFont(self.font().family())
        # LA POLICE SUIT LA TAILLE DU DESSIN.
        #
        # Elle était fixée à 12 pixels quelle que soit la figure : sur le graphe de scan, dont la
        # zone utile est plus petite que celle du spectre, les étiquettes mangeaient la courbe.
        # Rapportée à la hauteur, elle garde la même proportion à l'écran comme dans l'export.
        f.setPixelSize(max(8, min(12, int(round(h / 42.0)))))
        p.setFont(f)
        if not self.d:
            p.setPen(QColor(120, 120, 120))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter,
                       _tr("Scan relaxé : choisis deux atomes, puis lance le calcul."))
            return
        emin, emax = self._erange()
        rects = self._rects(w, h)
        y0, y1 = float(self.TOP), float(h - self.BOT)

        def yof(v):
            return y1 - (v - emin) / ((emax - emin) or 1e-9) * (y1 - y0)

        # ---- étiquettes de l'axe des énergies, une seule fois pour les deux panneaux
        # Le pas suit l'étendue : une barrière de 20 kJ/mol n'avait aucune graduation avec 50.
        step_e = pas_de_graduation(emax - emin, cibles=6)
        p.setPen(QColor(110, 115, 125))
        # LES GRADUATIONS SE POSENT CONTRE L'AXE, PAS DANS LA MARGE.
        #
        # En panneaux séparés le premier commence au bord gauche et les deux coïncident. Fusionné,
        # le graphe est centré et plus étroit que la place disponible : écrites dans la marge
        # fixe, les valeurs se retrouvaient à des centaines de pixels de l'axe qu'elles
        # gradueraient, et il fallait suivre une ligne des yeux pour les rattacher.
        bord = rects[0][2].x() if rects else float(self.L)
        v = math.ceil(emin / step_e) * step_e
        while v <= emax + 1e-6:
            fmt = "%.0f" if step_e >= 1 else ("%.1f" if step_e >= 0.1 else "%.2f")
            p.drawText(QRectF(max(0.0, bord - self.L), yof(v) - 8, self.L - 6, 16),
                       Qt.AlignRight | Qt.AlignVCenter, fmt % v)
            v += step_e
        p.save()
        p.translate(max(14.0, bord - self.L + 14.0), (y0 + y1) / 2)
        p.rotate(-90)
        p.setPen(QColor(90, 95, 105))
        p.drawText(QRectF(-80, -14, 160, 16), Qt.AlignCenter, "ΔE (kJ/mol)")
        p.restore()

        fusion = self.fusionner and len(self._spans()) > 1 and rects
        if fusion:
            self._dessiner_bandes(p, rects[0][2], w, h, emin, emax, step_e, yof)
            # LA COURBE EST DÉCOUPÉE AU CADRE.
            #
            # Grossie, elle déborde des deux côtés : les images sorties de la fenêtre se
            # dessinaient par-dessus l'axe des ordonnées et jusqu'au bord du widget, donnant à
            # lire des points qui ne sont plus dans la vue. On limite donc le tracé au rectangle,
            # ce qui rend aussi le bord franc là où la série continue hors champ.
            p.save()
            cadre = QRectF(rects[0][2])
            cadre.adjust(0, -6, 1, 6)
            p.setClipRect(cadre)
        for idx, (a, b, r) in enumerate(rects):
            if self.fusionner and len(self._spans()) > 1:
                continue                      # la bande a déjà tout dit
            d_start, d_end, left, right = self._bounds_of(a, b)
            lo, hi = min(left, right), max(left, right)

            def xof(val, r=r, left=left, right=right):
                return r.x() + (val - left) / ((right - left) or 1e-9) * r.width()

            p.setPen(QPen(QColor(226, 230, 236), 1))
            v = math.ceil(emin / step_e) * step_e
            while v <= emax + 1e-6:
                p.drawLine(QPointF(r.x(), yof(v)), QPointF(r.right(), yof(v)))
                v += step_e
            if emin < 0.0 < emax:                  # le zéro, origine du chemin, tracé plus net
                p.setPen(QPen(QColor(150, 156, 168), 1.4))
                p.drawLine(QPointF(r.x(), yof(0.0)), QPointF(r.right(), yof(0.0)))
                p.setPen(QPen(QColor(226, 230, 236), 1))
            # Le pas des distances suivait lui aussi une constante (0,5 Å) : pour un scan de
            # 2,5 à 1,5 Å cela faisait trois traits en tout. Il se calcule maintenant sur l'étendue
            # réellement balayée, et l'étiquette gagne une décimale quand le pas est fin.
            step_d = pas_de_graduation(hi - lo, cibles=7)
            dec_d = 1 if step_d >= 0.1 else 2
            first = math.floor(lo / step_d) * step_d
            v = first
            while v <= hi + 1e-9:
                if lo <= v <= hi:
                    p.drawLine(QPointF(xof(v), y0), QPointF(xof(v), y1))
                v += step_d
            p.setPen(QColor(110, 115, 125))
            v = first
            while v <= hi + 1e-9:
                if lo <= v <= hi:
                    p.drawText(QRectF(xof(v) - 24, y1 + 2, 48, 14), Qt.AlignCenter,
                               ("%%.%df" % dec_d) % v)
                v += step_d
            p.setPen(QColor(90, 95, 105))
            p.drawLine(QPointF(r.x(), y1), QPointF(r.right(), y1))
            p.drawLine(QPointF(r.x(), y0), QPointF(r.x(), y1))
            col = self.LEG_COLORS[idx % len(self.LEG_COLORS)]
            lab = (self.leg_labels[idx] if idx < len(self.leg_labels) else "")
            tail = "distance %.2f → %.2f (Å)" % (d_start, d_end)
            p.setPen(col if len(rects) > 1 else QColor(90, 95, 105))
            p.drawText(QRectF(r.x(), h - 15, r.width(), 14), Qt.AlignCenter,
                       ("%s — %s" % (lab, tail)) if lab else tail)

        # ---- courbes, une couleur par étape
        #
        # LA COULEUR SUIT LA SÉRIE, PAS LE PANNEAU.
        #
        # Elle était choisie d'après le rang du panneau. En panneaux séparés les deux coïncident,
        # mais fusionné il n'y a qu'un panneau : toute la courbe était tracée dans la couleur de
        # la première série, bleue de bout en bout, pendant que les points, eux, changeaient de
        # couleur à la jonction. On lisait donc une courbe bleue semée de points rouges sous une
        # bande rouge — trois signaux qui se contredisent. Or c'est précisément à la couleur de la
        # courbe qu'on demande de marquer le changement de liaison depuis qu'il n'y a plus de
        # trait vertical.
        pts = [self._pt(k, w, h) for k in range(len(self.d))]
        for k in range(len(pts) - 1):
            serie = self.legs[k] if k < len(self.legs) else 0
            suivante = self.legs[k + 1] if k + 1 < len(self.legs) else serie
            if suivante != serie and not fusion:
                # EN PANNEAUX SÉPARÉS, PAS DE SEGMENT ENTRE LES DEUX : chacun a son axe de
                # distances, et un trait les reliant traverserait un intervalle qui n'existe pas.
                # Fusionné c'est l'inverse : la continuité du profil est tout l'intérêt de la
                # mise bout à bout, et c'est là que la couleur bascule.
                continue
            p.setPen(QPen(self.LEG_LIGHT[suivante % len(self.LEG_LIGHT)], 2.0))
            p.drawLine(QPointF(*pts[k]), QPointF(*pts[k + 1]))
        kmax = max(range(len(self.e)), key=lambda k: self.e[k])
        for k, (x, y) in enumerate(pts):
            imag = self.n_imag[k] if k < len(self.n_imag) else None
            cur = (k == self.cur) and not self._pour_figure
            base = self.LEG_COLORS[(self.legs[k] if k < len(self.legs) else 0) % len(self.LEG_COLORS)]
            p.setBrush(QColor(255, 213, 79) if cur else (QColor(229, 57, 53) if imag else base))
            p.setPen(QPen(QColor(40, 44, 52), 1.0) if cur else Qt.NoPen)
            r = 5.5 if cur else 3.4
            p.drawEllipse(QPointF(x, y), r, r)
        if self.curf is not None and len(pts) > 1:
            # Point d'animation : il glisse entre deux images calculées, à la même cadence que la molécule
            # en 3D, pour qu'on lise l'énergie du moment où l'on regarde la géométrie du moment.
            f = max(0.0, min(float(len(pts) - 1), self.curf))
            k0 = min(int(f), len(pts) - 2)
            u = f - k0
            ax, ay = pts[k0]
            bx, by = pts[k0 + 1]
            if any(a <= k0 <= b and a <= k0 + 1 <= b for a, b, _r in rects):
                cx, cy = ax + (bx - ax) * u, ay + (by - ay) * u
            else:
                cx, cy = (ax, ay) if u < 0.5 else (bx, by)   # pas d'interpolation d'un panneau à l'autre
            p.setBrush(QColor(46, 204, 113))
            p.setPen(QPen(QColor(20, 40, 25), 1.4))
            p.drawEllipse(QPointF(cx, cy), 7.0, 7.0)
        if fusion:
            # La découpe s'arrête ici : l'étiquette du maximum et l'infobulle doivent pouvoir
            # s'écrire en marge du cadre sans être rognées.
            p.restore()
        p.setPen(QColor(60, 60, 60))
        x, y = pts[kmax]
        if not fusion or self._visible(kmax, rects[0][0], rects[0][1]):
            p.drawText(QPointF(min(x + 6, w - self.R - 92), max(y - 7, y0 + 12)),
                       "max %.1f kJ/mol" % self.e[kmax])
        # ---- infobulle du point survolé
        if self.hover is not None and 0 <= self.hover < len(pts):
            self._draw_hover(p, pts, w, h)

    def _draw_hover(self, p, pts, w, h):
        """Distance et énergie du point sous le curseur, écrites à côté de lui.

        C'est la question qu'on se pose en regardant une courbe de scan — « il vaut combien, ce point ? » —
        et la seule réponse possible était de compter les pixels entre deux graduations.
        """
        k = self.hover
        x, y = pts[k]
        txt = "%.3f Å   •   %+.1f kJ/mol" % (self.d[k], self.e[k])
        im = self.n_imag[k] if k < len(self.n_imag) else None
        if im:
            txt += _tr("   •   %d fréq. imaginaire%s") % (im, "s" if im > 1 else "")
        p.setFont(QFont(self.font().family(), 9, QFont.Bold))
        tw = p.fontMetrics().horizontalAdvance(txt) + 14
        bx = min(max(x - tw / 2, 2.0), w - tw - 2.0)
        by = y - 30 if y > 46 else y + 14
        p.setBrush(QColor(255, 255, 255, 242))
        p.setPen(QPen(QColor(120, 126, 138), 1.0))
        p.drawRoundedRect(QRectF(bx, by, tw, 20), 4, 4)
        p.setPen(QColor(30, 34, 42))
        p.drawText(QRectF(bx, by, tw, 20), Qt.AlignCenter, txt)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(90, 96, 108), 1.4))
        p.drawEllipse(QPointF(x, y), 7.5, 7.5)

    def _nearest(self, px, py):
        best, bd = None, 1e18
        for k in range(len(self.d)):
            x, y = self._pt(k)
            dd = (x - px) ** 2 + (y - py) ** 2
            if dd < bd:
                best, bd = k, dd
        return best, math.sqrt(bd) if best is not None else 1e9

    def save_png(self, path: str, dpi: int = 600) -> bool:
        k = max(1, round(dpi / 96.0))
        img = QImage(self.width() * k, self.height() * k, QImage.Format_ARGB32)
        img.fill(QColor(255, 255, 255))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.scale(k, k)
        hov, self.hover = self.hover, None          # pas d'infobulle dans une image exportée
        self.draw(p, self.width(), self.height())
        self.hover = hov
        p.end()
        img.setDotsPerMeterX(int(96 * k / 0.0254))
        img.setDotsPerMeterY(int(96 * k / 0.0254))
        return img.save(path, "PNG")

    def mouseMoveEvent(self, e):
        if not self.d:
            return
        k, dist = self._nearest(e.position().x(), e.position().y())
        new = k if (k is not None and dist < 26.0) else None
        if new != self.hover:
            self.hover = new
            self.update()

    def leaveEvent(self, _e):
        if self.hover is not None:
            self.hover = None
            self.update()

    def mousePressEvent(self, e):
        if not self.d:
            return
        best, _dd = self._nearest(e.position().x(), e.position().y())
        if best is None:
            return
        self.cur = best
        self.update()
        self.picked.emit(best)


def coeurs_par_defaut() -> int:
    """Nombre de fils de calcul à proposer au premier lancement.

    CE N'EST PAS « LA MOITIÉ DES CŒURS ». C'était la règle précédente — `cpu_count() // 2` — et
    elle vise en réalité les cœurs PHYSIQUES : sur une machine à hyperthreading, les deux coïncident
    et le compte est bon. Sur une machine qui n'en a pas, elle laissait la moitié du processeur
    inutilisée sans raison, et un scan paraissait deux fois trop lent.

    Les cœurs physiques sont ce qu'il faut viser : au-delà, deux fils se partagent les mêmes unités
    de calcul flottant et une diagonalisation n'y gagne rien, quand elle n'y perd pas. On les
    demande donc quand la machine sait les compter, et on retombe sur l'ancienne règle sinon.
    """
    return _coeurs_depuis(_coeurs_physiques(), os.cpu_count())


def _coeurs_physiques():
    """Nombre de cœurs physiques, ou None si la machine ne sait pas les compter."""
    try:
        import psutil
        return psutil.cpu_count(logical=False) or None
    except Exception:
        return None


def _coeurs_depuis(physiques, logiques):
    """La règle, séparée de la mesure pour être vérifiable sur n'importe quelle machine."""
    if physiques:
        return max(1, int(physiques))
    return max(1, (int(logiques or 2)) // 2)


class BoutonEtroit(QPushButton):
    """Un bouton qui accepte d'être plus étroit que son libellé.

    POURQUOI. Un QPushButton refuse de descendre sous la largeur de son texte. Trois d'entre eux
    côte à côte — « Désigner les atomes… », « Annuler la sélection », « Enregistrer en CSV… » —
    imposaient donc une largeur minimale à TOUT le panneau de scan, qui débordait de son volet :
    le troisième bouton et le troisième mode sortaient de l'écran, et aucun réglage de la fenêtre
    ne les ramenait. Raccourcir les libellés ne règle rien durablement, puisque la traduction
    anglaise, allemande ou espagnole les rallonge à nouveau.

    Ici le libellé complet reste la vérité — il part dans l'infobulle et revient dès qu'il y a de
    la place —, mais il est raccourci à l'affichage quand la place manque. Le panneau suit alors
    la largeur qu'on lui donne, au lieu de l'imposer.
    """

    def __init__(self, texte: str = "", parent=None):
        super().__init__(texte, parent)
        self._plein = texte
        self._aide = ""
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def setText(self, texte):                      # noqa: N802 (API Qt)
        self._plein = texte or ""
        super().setText(self._plein)
        self._ajuster()

    def setToolTip(self, texte):                   # noqa: N802 (API Qt)
        self._aide = texte or ""
        super().setToolTip(self._aide)

    def minimumSizeHint(self):                     # noqa: N802 (API Qt)
        s = super().minimumSizeHint()
        s.setWidth(min(s.width(), 54))
        return s

    def resizeEvent(self, e):                      # noqa: N802 (API Qt)
        super().resizeEvent(e)
        self._ajuster()

    def _libelle(self):
        """Le libellé complet, TRADUIT, d'où part le raccourcissement.

        POURQUOI TRADUIRE ICI PLUTÔT QUE DE LAISSER FAIRE LE TRADUCTEUR D'INTERFACE. Celui-ci
        parcourt les widgets et remplace leur texte en le cherchant dans les tables. Or ce
        bouton-ci ne porte pas son libellé : il porte sa VERSION RACCOURCIE — « Affiner autour du
        m… » — qui ne figure évidemment dans aucune table. La recherche échouait donc, et le
        bouton restait en français dans une interface anglaise alors que sa traduction existait,
        écrite et vérifiée, à quelques lignes de là.

        C'est une famille de fuite à elle seule : tout widget qui TRANSFORME son texte avant de
        l'afficher se rend introuvable. Celui-ci traduit donc lui-même, avant de raccourcir, et ne
        dépend plus du moment où le traducteur passe.
        """
        from lilian.traduction import tr_texte
        return tr_texte(self._plein) or self._plein

    def _aide_traduite(self):
        from lilian.traduction import tr_texte
        return (tr_texte(self._aide) or self._aide) if self._aide else ""

    def _ajuster(self):
        dispo = self.width() - 16
        if dispo <= 0 or not self._plein:
            return
        plein, aide = self._libelle(), self._aide_traduite()
        fm = self.fontMetrics()
        if fm.horizontalAdvance(plein) <= dispo:
            if super().text() != plein:
                super().setText(plein)
            # Le libellé tient : l'infobulle reprend celle qu'on lui a donnée, rien de plus.
            super().setToolTip(aide)
            return
        court = fm.elidedText(plein, Qt.ElideRight, dispo)
        if super().text() != court:
            super().setText(court)
        # RACCOURCI À L'ÉCRAN, JAMAIS PERDU : le libellé entier passe dans l'infobulle.
        super().setToolTip((plein + ("\n" + aide if aide else "")) if aide != plein else plein)

    def changeEvent(self, e):                      # noqa: N802 (API Qt)
        """Un changement de langue refait le libellé, sans quoi il resterait figé."""
        from PySide6.QtCore import QEvent
        super().changeEvent(e)
        if e.type() in (QEvent.LanguageChange, QEvent.Polish):
            self._ajuster()


class ExtrasDialog(QDialog):
    def __init__(self, parent, d: Dict, get_mol: Optional[Callable] = None):
        super().__init__(parent)
        self.get_mol = get_mol
        self._tabs_resultat = []
        self.setWindowTitle("Extras du calcul")
        f = QFormLayout(self)
        self.charge = QSpinBox(); self.charge.setRange(-6, 6); self.charge.setValue(d["charge"])
        self.mult = QSpinBox(); self.mult.setRange(1, 11); self.mult.setValue(max(1, d["mult"]))
        self.mult.setToolTip("1 = singulet (valeur par défaut). « Détecter » propose la multiplicité de la molécule.")
        self.b_mult = QPushButton("Détecter")
        self.b_mult.setToolTip("Reconnaît la multiplicité : radicaux dessinés, cas particuliers (O₂…), métaux de transition, "
                               "parité des électrons")
        self.b_mult.clicked.connect(self._detect_mult)
        self.mult_note = QLabel("")
        self.mult_note.setWordWrap(True)
        mrow = QHBoxLayout()
        mrow.addWidget(self.mult); mrow.addWidget(self.b_mult)
        self.mult_row = QWidget(); self.mult_row.setLayout(mrow)
        self.cores = QSpinBox(); self.cores.setRange(1, os.cpu_count() or 8); self.cores.setValue(d["cores"])
        self.mem = QSpinBox(); self.mem.setRange(1, 256); self.mem.setValue(d["mem"]); self.mem.setSuffix(" Go")
        self.maxiter = QSpinBox(); self.maxiter.setRange(10, 5000); self.maxiter.setValue(d["maxiter"])
        self.tight = QCheckBox("Convergence « tight »"); self.tight.setChecked(d["tight"])
        self.preopt = QCheckBox("Optimiser d'abord (orbitales, Fukui, scan)"); self.preopt.setChecked(d["preopt"])
        self.cons = QPlainTextEdit(d["cons"]); self.cons.setMaximumHeight(70)
        self.cons.setPlaceholderText("une contrainte par ligne : i-j=d   (atomes numérotés à partir de 1, d en Å ; sans =d : distance actuelle)")
        self.fargs = QPlainTextEdit(d["free_args"]); self.fargs.setMaximumHeight(46)
        self.finp = QPlainTextEdit(d["free_inp"]); self.finp.setMaximumHeight(70)
        f.addRow("Charge totale", self.charge)
        f.addRow("Multiplicité", self.mult_row)
        f.addRow("", self.mult_note)
        f.addRow("Cœurs (CPU)", self.cores)
        f.addRow("Mémoire (PySCF)", self.mem)
        f.addRow("Itérations max.", self.maxiter)
        f.addRow(self.tight)
        f.addRow(self.preopt)
        f.addRow("Liaisons / distances contraintes", self.cons)
        f.addRow("xtb libre : options", self.fargs)
        f.addRow("xtb libre : fichier d'entrée", self.finp)
        self.scan_asked = False
        b_scan = QPushButton("Scan relaxé : choisir les deux atomes…")
        b_scan.setToolTip("Ferme cette fenêtre et demande de désigner les deux atomes qui se rapprochent ou "
                          "s'éloignent. Ils seront cerclés de bleu et la distance actuelle s'affichera.")
        b_scan.clicked.connect(self._ask_scan)
        f.addRow(b_scan)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _ask_scan(self):
        self.scan_asked = True
        self.accept()

    def _detect_mult(self):
        m = self.get_mol() if callable(self.get_mol) else None
        if m is None or not m.atoms:
            self.mult_note.setText("Molécule vide : rien à détecter.")
            return
        s = spin.from_molecule(m, self.charge.value(), 0)
        self.mult.setValue(s.mult)
        self.mult_note.setText(("⚠ " if not s.sure else "✔ ") + s.reason)
        self.mult_note.setStyleSheet("color:#b26a00;" if not s.sure else "color:#2e7d32;")

    def values(self) -> Dict:
        return {"charge": self.charge.value(), "mult": self.mult.value(), "cores": self.cores.value(),
                "mem": self.mem.value(), "maxiter": self.maxiter.value(), "tight": self.tight.isChecked(),
                "preopt": self.preopt.isChecked(), "cons": self.cons.toPlainText(),
                "free_args": self.fargs.toPlainText(), "free_inp": self.finp.toPlainText()}


def parse_constraints(text: str, coords: np.ndarray):
    """« i-j=d » (1-based) -> [(i, j, d)] 0-based ; sans d : distance actuelle."""
    out = []
    for line in text.splitlines():
        line = line.strip().replace(" ", "")
        if not line:
            continue
        pair, _, d = line.partition("=")
        a, _, b = pair.partition("-")
        i, j = int(a) - 1, int(b) - 1
        out.append((i, j, float(d) if d else float(np.linalg.norm(coords[i] - coords[j]))))
    return out


# ----------------------------------------------------------------------------- panneau
def _wrapped(html: str) -> QLabel:
    """Étiquette explicative qui s'enroule.

    Une QLabel non enroulée réclame toute sa longueur en largeur préférée, et un panneau ancré ne peut pas
    descendre sous la somme de ces demandes : trois phrases d'explication suffisaient à imposer 917 pixels
    de large au panneau de calcul, qu'on ne pouvait alors plus rétrécir.
    """
    lab = QLabel(html)
    lab.setWordWrap(True)
    lab.setMinimumWidth(120)
    lab.setTextFormat(Qt.RichText)
    return lab


def _etiquette_de(widget):
    """Rend le QLabel que le formulaire a placé à gauche de ce widget, ou None.

    Masquer un champ sans masquer son étiquette laisse un « De » orphelin en face du vide, ce qui
    se remarque plus qu'un champ de trop.
    """
    try:
        from PySide6.QtWidgets import QFormLayout
        parent = widget.parentWidget()
        while parent is not None:
            mise_en_page = parent.layout()
            if isinstance(mise_en_page, QFormLayout):
                for i in range(mise_en_page.rowCount()):
                    item = mise_en_page.itemAt(i, QFormLayout.FieldRole)
                    if item is not None and item.widget() is widget:
                        gauche = mise_en_page.itemAt(i, QFormLayout.LabelRole)
                        return gauche.widget() if gauche is not None else None
            parent = parent.parentWidget()
    except Exception:
        pass
    return None


class CalcPanel(QWidget):
    def __init__(self, get_mol: Callable, get_view: Callable, make_workdir: Callable, on_result: Optional[Callable] = None, parent=None):
        super().__init__(parent)
        # APRÈS `super().__init__`, jamais avant : poser un attribut sur un widget Qt dont la part
        # C++ n'existe pas encore est refusé.
        self._tabs_resultat = []          # propre à CE panneau, jamais partagée
        self.get_mol, self.get_view, self.make_workdir = get_mol, get_view, make_workdir
        self.on_result = on_result
        self._last = {}
        self.level = 2                       # index dans LEVELS (GFN2-xTB)
        self.task = "opt"
        # Solvatation par défaut : jamais le vide. Pour PySCF : C-PCM dans l'air (ε = 1,00059), explicite dans le rapport.
        self.solvent = ("C-PCM", pyscfrun.DEFAULT_SOLVENT)
        self.extra = {"charge": 0, "mult": 1, "cores": coeurs_par_defaut(), "mem": 4, "maxiter": 500,
                      "tight": False, "preopt": True, "cons": "", "free_args": "--gfn 2 --opt", "free_inp": ""}
        self.thread: Optional[JobThread] = None
        self.vibs: List[xtb.Vib] = []
        self.md: Optional[orbitals.MolDen] = None
        self._mesh_cache: dict = {}                      # (molden, orbitale, densité, finesse) -> lobes
        self.charges: Dict[str, List[float]] = {}
        self.fukui: Dict = {}
        self.scan_frames: List[np.ndarray] = []
        self.scan_pair = (0, 1)
        self.scan_smooth: List[np.ndarray] = []
        self._scan_picking = False
        self._scan_timer = QTimer(self)
        self._scan_timer.timeout.connect(self._refresh_scan_pick)
        self._play_timer = QTimer(self)                  # lecture du scan : 3D + barre + point, ensemble
        self._play_timer.timeout.connect(self._play_tick)
        self._play_seq: List = []
        self._play_i = 0
        self._nmr_settings = None
        self._build()

    # ------------------------------------------------------------ interface
    def _build(self):
        """Disposition : configuration en grand en haut, résultats au milieu, journal en bas.

        Les trois zones sont dans un séparateur réglable. Tant qu'aucun calcul n'a tourné, la configuration occupe
        l'essentiel de la hauteur — c'est là qu'on travaille. Dès qu'un résultat arrive, `_give_room_to_results`
        resserre la configuration pour laisser la place aux onglets de résultats, sans jamais empêcher de reprendre
        la main : les poignées du séparateur restent libres.
        """
        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(3)
        self.split = QSplitter(Qt.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(6)
        cfg = QWidget()
        v = QVBoxLayout(cfg)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.setup = QmSetup()
        self.setup.changed.connect(self._refresh_buttons)
        self.setup.extras_asked.connect(self._extras)
        v.addWidget(self.setup)
        self.b_cfg_again = QPushButton("Modifier la configuration du calcul")
        self.b_cfg_again.setVisible(False)
        self.b_cfg_again.clicked.connect(lambda: self._show_calc_config(True))
        self.b_solv = QToolButton(); self.b_solv.setPopupMode(QToolButton.InstantPopup)
        self.b_solv.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.b_solv.setMinimumHeight(30)
        self.b_solv.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Pas de couleur en dur ici : le thème de l'application s'en charge, et un fond clair écrit en dur
        # donnait, en mode sombre, un texte clair sur un fond clair — des rectangles blancs vides.
        self.b_solv.setStyleSheet("QToolButton{font-size:12px;padding:5px 8px;text-align:left;}")
        rowb = QHBoxLayout()
        rowb.addWidget(self.b_solv, 1)
        v.addLayout(rowb)
        v.addWidget(self.b_cfg_again)
        row2 = QHBoxLayout()
        self.b_run = QPushButton("▶ Lancer")
        # Taille imposée : par défaut ces deux boutons se réduisaient à la largeur de leur texte et il
        # fallait élargir le panneau à la main pour les rendre confortables.
        self.b_run.setMinimumHeight(34)
        self.b_run.setMinimumWidth(150)
        self.b_run.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # Vert = démarrer, rouge = arrêter, et RIEN D'AUTRE n'est vert dans ce panneau : le bouton « Animer »
        # du spectre IR était vert lui aussi, et on cliquait dessus en croyant lancer un calcul.
        self.b_run.setStyleSheet("QPushButton{background:#2E9E4F;color:white;font-weight:600;border-radius:5px;"
                                 "padding:5px 12px}QPushButton:disabled{background:#9ec6a9;color:#eef}")
        self.b_run.clicked.connect(self.run_current)
        self.b_code = QPushButton("Code")
        self.b_code.setToolTip("Afficher le code de calcul (reproductibilité) avant de lancer")
        self.b_code.clicked.connect(self.show_code)
        self.b_stop = QPushButton("■ Arrêter")
        self.b_stop.setMinimumHeight(34)
        self.b_stop.setMinimumWidth(110)
        self.b_stop.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.b_stop.setStyleSheet("QPushButton{background:#C0392B;color:white;font-weight:600;border-radius:5px;"
                                  "padding:5px 12px}QPushButton:disabled{background:#d9a49e;color:#fee}")
        self.b_stop.clicked.connect(self.stop)
        self.b_stop.setEnabled(False)
        self.bar = QProgressBar(); self.bar.setRange(0, 1000); self.bar.setTextVisible(True)
        row2.addWidget(self.b_run); row2.addWidget(self.b_code); row2.addWidget(self.b_stop); row2.addWidget(self.bar, 1)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        v.addStretch(1)
        # ---- LA ZONE DE LANCEMENT EST ÉPINGLÉE, hors de la zone défilante.
        #
        # Elle y était avec le reste de la configuration : dès qu'un résultat arrivait et que le panneau
        # se resserrait pour lui faire de la place, le bouton « Lancer » passait sous le bord et il
        # fallait faire défiler pour le retrouver — autant dire qu'il avait disparu. Un bouton d'action
        # ne défile pas : il reste collé en bas, quelle que soit la hauteur accordée au reste.
        self.launch = QWidget()
        lw = QVBoxLayout(self.launch)
        lw.setContentsMargins(0, 4, 0, 0)
        lw.setSpacing(3)
        lw.addLayout(row2)
        lw.addWidget(self.lbl)
        self.tabs = QTabWidget()
        # Onglet d'attente : les onglets de résultats sont masqués tant qu'aucun calcul n'a abouti, et une
        # barre d'onglets vide n'explique rien.
        self._waiting = QLabel("Les résultats (spectre IR, orbitales, charges, scan) apparaîtront ici une fois "
                               "le calcul terminé.")
        self._waiting.setWordWrap(True)
        self._waiting.setAlignment(Qt.AlignCenter)
        self._wait_w = self._waiting
        self.tabs.addTab(self._waiting, _tr("Résultats"))
        self.logbox = QPlainTextEdit(); self.logbox.setReadOnly(True)
        self.logbox.setFont(QFont("Consolas", 8))
        self.logbox.setStyleSheet("background:#1e2028;color:#d8dce6;border:1px solid #42465a;border-radius:4px;")
        logw = QWidget()
        lv = QVBoxLayout(logw)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(2)
        cap = QLabel("Journal")
        cap.setStyleSheet("color:#3a3a45;font-size:11px;font-weight:bold;")
        lv.addWidget(cap)
        lv.addWidget(self.logbox, 1)
        # LA POIGNÉE NE BOUGEAIT PAS. Le séparateur existait, mais ses trois blocs réclamaient chacun
        # toute leur hauteur : aucun ne pouvait rétrécir, donc rien ne pouvait bouger — on voyait le
        # curseur changer sans le moindre effet. La configuration passe dans une zone défilante, les
        # hauteurs minimales tombent à zéro, et la poignée devient visible et large de sept pixels.
        scroll = QScrollArea()
        scroll.setWidget(cfg)
        # GARDÉS SOUS LA MAIN POUR MESURER LA HAUTEUR RÉELLEMENT UTILE DU BANDEAU.
        # Le `sizeHint` d'une zone défilante ne dit rien de ce qu'elle contient : c'est pour cela
        # que le partage se rabattait sur une fraction forfaitaire de la fenêtre.
        self._cfg_scroll, self._cfg_inner = scroll, cfg
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setMinimumHeight(0)
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(2)
        tv.addWidget(scroll, 1)
        tv.addWidget(self.launch, 0)      # épinglé : ne défile jamais, ne se laisse jamais comprimer
        self.launch.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        top.setMinimumHeight(self.launch.sizeHint().height() + 40)
        self.split.addWidget(top)
        self.split.addWidget(self.tabs)
        self.split.addWidget(logw)
        # ---- LA PARTIE RÉSULTATS EST MASQUÉE TANT QU'IL N'Y A RIEN À MONTRER.
        #
        # Elle occupait la moitié basse du panneau pour n'afficher que des onglets vides, pendant que la
        # configuration — la seule chose utile avant de lancer — était comprimée au point qu'il fallait
        # la faire défiler. Tant qu'aucun calcul n'a abouti, toute la place va donc à la configuration ;
        # les onglets et le journal reparaissent au premier résultat, et restent ensuite.
        self.tabs.setVisible(False)
        logw.setVisible(False)
        self._logw = logw
        self.split.setStretchFactor(0, 0)
        self.split.setStretchFactor(1, 1)
        self.split.setStretchFactor(2, 0)
        self.split.setHandleWidth(7)
        self.split.setChildrenCollapsible(True)
        self.split.setStyleSheet(panes.HANDLE)
        for _k in range(self.split.count()):
            self.split.widget(_k).setMinimumHeight(0)
        self.tabs.setMinimumHeight(0)
        # Position de départ du séparateur : toute la configuration visible d'emblée. Sans cela, le
        # panneau s'ouvrait avec les mots-clés tronqués au milieu de la deuxième ligne.
        QTimer.singleShot(0, self._initial_split)
        logw.setMinimumHeight(0)
        self.logbox.setMinimumHeight(0)
        outer.addWidget(self.split, 1)
        self._results_room = False
        # IR
        w = QWidget(); l = QVBoxLayout(w)
        self.ir_info = QLabel("Aucune fréquence calculée.")
        self.ir_info.setWordWrap(True)
        self.spec = SpectrumWidget(); self.spec.picked.connect(self._mode_picked)
        row = QHBoxLayout()
        self.ir_scale = QDoubleSpinBox(); self.ir_scale.setRange(0.5, 1.2); self.ir_scale.setSingleStep(0.01); self.ir_scale.setDecimals(3)
        self.ir_scale.setValue(1.0); self.ir_scale.setToolTip("Facteur d'échelle des fréquences (1,00 = brut ; en DFT on utilise souvent 0,95–0,98)")
        self.ir_scale.valueChanged.connect(self._ir_scale)
        self.ir_trans = QCheckBox("Transmittance")
        self.ir_trans.setToolTip("Axe des ordonnées en transmittance (%), comme un spectre expérimental (allure qualitative)")
        self.ir_trans.toggled.connect(self._ir_trans)
        row.addWidget(QLabel("Échelle")); row.addWidget(self.ir_scale); row.addWidget(self.ir_trans); row.addStretch()
        self.modes = QListWidget(); self.modes.currentRowChanged.connect(self._mode_picked)
        self.modes.setMaximumHeight(110)
        row2 = QHBoxLayout()
        self.b_anim = QPushButton("▶ Animer")
        self.b_anim.setStyleSheet("QPushButton{background:#2e9e45;color:white;font-weight:bold;padding:4px 10px;"
                                  "border-radius:5px}")
        self.b_anim.clicked.connect(self._animate)
        self.b_stopanim = QPushButton("■ Arrêter")
        self.b_stopanim.setStyleSheet("QPushButton{background:#d32f2f;color:white;font-weight:bold;padding:4px 10px;}")
        self.b_stopanim.clicked.connect(lambda: (self.get_view().stop_frames(), self.spec.set_animating(False)))
        self.amp = QSlider(Qt.Horizontal); self.amp.setRange(2, 60); self.amp.setValue(15)
        self.amp.setToolTip("Amplitude de l'animation (déplacement maximal d'un atome, en 1/100 Å) : réduis-la si le mouvement semble exagéré")
        self.amp.valueChanged.connect(lambda _: self._animate(restart_only=True))
        self.amp_lbl = QLabel("0,15 Å")
        row2.addWidget(self.b_anim); row2.addWidget(self.b_stopanim); row2.addWidget(QLabel("Amplitude")); row2.addWidget(self.amp, 1); row2.addWidget(self.amp_lbl)
        row3 = QHBoxLayout()
        b = QPushButton("Enregistrer l'image (PNG 600 dpi)"); b.clicked.connect(self._save_ir)
        self.b_follow = QPushButton("⟲ Suivre le mode imaginaire et ré-optimiser")
        self.b_follow.setStyleSheet("QPushButton{background:#b26a00;color:white;font-weight:bold;padding:5px 10px;}"
                                    "QPushButton:disabled{background:#9e9e9e;color:#efefef;}")
        self.b_follow.setToolTip("Déforme la géométrie le long du mode imaginaire le plus bas puis relance « optimisation + fréquences » en tight")
        self.b_follow.clicked.connect(self._follow_imag)
        self.b_follow.setEnabled(False)
        row3.addWidget(b)
        l_follow = QVBoxLayout()
        l_follow.addWidget(self.b_follow)
        row3.addLayout(l_follow)
        l.addWidget(self.ir_info); l.addWidget(self.spec); l.addLayout(row); l.addWidget(self.modes); l.addLayout(row2); l.addLayout(row3)
        # On retient l'INDICE de cet onglet. Le code marquait l'onglet « IR » en écrivant à l'indice 0,
        # qui était le bon quand l'IR était le premier onglet ; depuis l'ajout de « Résultats » devant, il
        # renommait « Résultats » en « IR » et on se retrouvait avec deux onglets IR.
        self._tabs_resultat.append(w)
        self._ir_tab = self.tabs.addTab(w, "IR")
        # orbitales
        w = QWidget(); l = QVBoxLayout(w)
        self.orb_list = QListWidget(); self.orb_list.currentRowChanged.connect(self._orb_row_changed)
        self.orb_dens = QCheckBox("Afficher la densité (φ²) au lieu de l'amplitude")
        self.orb_dens.toggled.connect(lambda _: self._show_lobes())
        self.orb_info = QLabel("Lance un calcul (xtb « Orbitales », ou n'importe quel niveau PySCF) : les orbitales "
                               "apparaissent ici et les lobes se dessinent en 3D.")
        self.orb_info.setWordWrap(True)
        self.b_lobes = QPushButton("◉ Afficher les lobes de l'orbitale choisie")
        self.b_lobes.setStyleSheet("QPushButton{background:#2f6fd0;color:white;font-weight:bold;padding:5px 10px;}"
                                   "QPushButton:disabled{background:#9e9e9e;color:#efefef;}")
        self.b_lobes.clicked.connect(self._show_lobes)
        self.b_lobes.setEnabled(False)
        b = QPushButton("Masquer les lobes"); b.clicked.connect(lambda: self.get_view().set_meshes([]))
        self.orb_quality = QComboBox()
        for label, key in (("surface rapide", "rapide"), ("surface normale", "normal"), ("surface fine (figure)", "fin")):
            self.orb_quality.addItem(label, key)
        self.orb_quality.setCurrentIndex(1)
        self.orb_quality.setToolTip(
            "Finesse de la grille, mesurée sur l'orbitale frontière de CO₂ : « rapide » ≈ 12 000 triangles, "
            "« normale » ≈ 41 000, « fine » ≈ 113 000. Le temps d'affichage suit à peu près ce nombre, donc "
            "« fine » est faite pour une image à exporter, pas pour tourner la molécule à la main.")
        self.orb_quality.currentIndexChanged.connect(lambda _: self._show_lobes())
        rowq = QHBoxLayout(); rowq.addWidget(QLabel("Finesse :")); rowq.addWidget(self.orb_quality, 1)
        # Transparence des lobes : opaques, ils cachent la molécule ; on veut souvent voir les atomes dessous.
        self.orb_alpha = QSlider(Qt.Horizontal)
        self.orb_alpha.setRange(0, 100)
        self.orb_alpha.setValue(92)
        self.orb_alpha.setToolTip("0 % : surfaces invisibles. 100 % : complètement opaques.")
        self.orb_alpha_lbl = QLabel("92 %")
        self.orb_alpha.valueChanged.connect(self._set_orb_alpha)
        rowa = QHBoxLayout()
        rowa.addWidget(QLabel("Transparence :"))
        rowa.addWidget(self.orb_alpha, 1)
        rowa.addWidget(self.orb_alpha_lbl)
        l.addWidget(self.orb_info); l.addWidget(self.orb_list); l.addWidget(self.orb_dens)
        l.addLayout(rowq); l.addLayout(rowa); l.addWidget(self.b_lobes); l.addWidget(b)
        self._tabs_resultat.append(w)
        self.tabs.addTab(w, _tr("Orbitales"))
        # charges / Fukui
        w = QWidget(); l = QVBoxLayout(w)
        self.ch_type = QComboBox()
        l.addWidget(QLabel("Type de charges :")); l.addWidget(self.ch_type)
        for txt, fn in (("Afficher les charges", lambda: self._show_charges()),
                        ("Afficher f⁻ (attaque électrophile)", lambda: self._show_fukui("f-")),
                        ("Afficher f⁺ (attaque nucléophile)", lambda: self._show_fukui("f+")),
                        ("Afficher f⁰ (radicalaire)", lambda: self._show_fukui("f0")),
                        ("Afficher le descripteur dual (f⁺ − f⁻)", lambda: self._show_fukui("dual")),
                        ("Lobes f⁻ (vert) / f⁺ (orange)", self._show_fukui_lobes),
                        ("Effacer les annotations", self._clear_notes)):
            b = QPushButton(txt); b.clicked.connect(lambda _=False, f=fn: f()); l.addWidget(b)
        l.addStretch()
        self._tabs_resultat.append(w)
        self.tabs.addTab(w, _tr("Charges / Fukui"))
        # ---------------------------------------------------------------- carte ESP
        w = QWidget(); l = QVBoxLayout(w)
        # L'AVERTISSEMENT « IL FAUT PySCF » A ÉTÉ RETIRÉ.
        #
        # Il datait d'avant la carte ESP calculée par GFN2 : il annonçait que xtb ne sait pas la
        # faire, alors que le calcul tourne et rend sa carte. Un message qui contredit ce que le
        # logiciel vient de produire fait conclure à un échec.
        l.addWidget(_wrapped("<b>Potentiel électrostatique</b> peint sur la surface d'isodensité. "
                             "Rouge : potentiel négatif, riche en électrons — attaqué par un "
                             "électrophile. Bleu : potentiel positif."))
        f = QFormLayout()
        self.esp_iso = QDoubleSpinBox(); self.esp_iso.setDecimals(4); self.esp_iso.setRange(0.0002, 0.05)
        self.esp_iso.setSingleStep(0.0005); self.esp_iso.setValue(surfaces.DEFAULT_ISO)
        self.esp_iso.setToolTip("Isovaleur de densité sur laquelle le potentiel est peint. 0,002 e/bohr³ "
                                "correspond à peu près à la surface de van der Waals : c'est la valeur "
                                "d'usage.")
        self.esp_palette = QComboBox()
        for name in surfaces.PALETTES:
            self.esp_palette.addItem(name, name)
        self.esp_bands = QSpinBox(); self.esp_bands.setRange(8, 160); self.esp_bands.setValue(48)
        self.esp_bands.setToolTip("Nombre de bandes de couleur. Le moteur 3D accepte une couleur par "
                                  "maillage : le dégradé est obtenu en découpant la surface en bandes.")
        self.esp_alpha = QSpinBox(); self.esp_alpha.setRange(40, 255); self.esp_alpha.setValue(255)
        self.esp_range = QDoubleSpinBox(); self.esp_range.setRange(0.0, 500.0); self.esp_range.setDecimals(0)
        self.esp_range.setValue(0.0)
        self.esp_range.setToolTip("Borne de l'échelle en kcal/mol, symétrique autour de zéro. 0 = calculée "
                                  "sur la surface elle-même (centiles 1 et 99).")
        self.esp_grid = QSpinBox(); self.esp_grid.setRange(24, 160); self.esp_grid.setValue(64)
        self.esp_grid.setToolTip(
            "Points sur la plus grande dimension — le pas en découle, et il est le même dans les trois "
            "directions.\n\nRepères : 40 ≈ brouillon (quelques secondes), 56 ≈ correct, 64 ≈ défaut, "
            "80 ≈ figure soignée, au-delà c'est du luxe.\n\nLe coût est CUBIQUE : passer de 64 à 128 "
            "multiplie le nombre de points par huit, donc le temps aussi. C'est le potentiel "
            "électrostatique qui coûte, pas la densité. À régler AVANT de lancer le calcul.")
        f.addRow("Grille (avant calcul)", self.esp_grid)
        f.addRow("Isovaleur ρ", self.esp_iso)
        f.addRow("Palette", self.esp_palette)
        f.addRow("Bandes", self.esp_bands)
        f.addRow("Opacité", self.esp_alpha)
        f.addRow("Borne ±", self.esp_range)
        self.esp_marks = QCheckBox("Écrire les valeurs extrêmes sur la surface")
        self.esp_marks.setChecked(True)
        self.esp_marks.setToolTip("Pose « −47,2 » et « +58,9 » aux deux endroits qui portent ces valeurs. "
                                  "À décocher pour une image sans texte.")
        self.esp_marks.toggled.connect(self._toggle_esp_marks)
        f.addRow("", self.esp_marks)
        l.addLayout(f)
        self.b_esp_show = QPushButton("Afficher / masquer la carte")
        self.b_esp_show.clicked.connect(self._toggle_esp)
        self.b_esp_scale = QPushButton("Afficher / masquer l'échelle")
        self.b_esp_scale.clicked.connect(self._toggle_esp_scale)
        for b in (self.b_esp_show, self.b_esp_scale):
            l.addWidget(b)
        self.esp_info = QLabel("")
        self.esp_info.setWordWrap(True)
        self.esp_info.setTextFormat(Qt.RichText)
        l.addWidget(self.esp_info)
        l.addStretch()
        self._tabs_resultat.append(w)
        self.tabs.addTab(w, "ESP")

        # ---------------------------------------------------------------- Fukui 3D
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(_wrapped("<b>Fonctions de Fukui</b> par trois états de charge sur la même géométrie. "
                             "Vert : région positive, le site réactif. Rouge foncé : région négative."
                             "<br><span style='color:#FFB74D'>Demande un niveau PySCF. En GFN-xtb, "
                             "l'onglet « Charges / Fukui » donne les indices condensés par atome.</span>"))
        f = QFormLayout()
        self.fk_which = QComboBox()
        # Libellés courts : un élément de liste large impose la largeur de tout le panneau, et le panneau
        # ne peut alors plus être rétréci. Le détail est dans l'infobulle.
        self.fk_which.addItem("f⁻ électrophile", "minus")
        self.fk_which.addItem("f⁺ nucléophile", "plus")
        self.fk_which.addItem("f⁰ radicalaire", "zero")
        self.fk_which.setToolTip("f⁻ : où la molécule donne un électron, donc où un électrophile attaque. "
                                 "f⁺ : où elle en accepte un, donc où un nucléophile attaque. "
                                 "f⁰ : moyenne des deux, attaque radicalaire.")
        self.fk_iso = QDoubleSpinBox(); self.fk_iso.setDecimals(4); self.fk_iso.setRange(0.0005, 0.2)
        self.fk_iso.setSingleStep(0.002); self.fk_iso.setValue(0.01)
        self.fk_alpha = QSpinBox(); self.fk_alpha.setRange(40, 255); self.fk_alpha.setValue(235)
        self.fk_grid = QSpinBox(); self.fk_grid.setRange(24, 140); self.fk_grid.setValue(56)
        self.fk_grid.setToolTip("Points sur la plus grande dimension de la grille, à régler AVANT de "
                                "lancer le calcul.")
        f.addRow("Grille (avant calcul)", self.fk_grid)
        f.addRow("Fonction", self.fk_which)
        f.addRow("Isovaleur", self.fk_iso)
        f.addRow("Opacité", self.fk_alpha)
        l.addLayout(f)
        b = QPushButton("Afficher / masquer les lobes")
        b.clicked.connect(self._toggle_fukui3d)
        l.addWidget(b)
        self.fk_info = QLabel("")
        self.fk_info.setWordWrap(True)
        self.fk_info.setTextFormat(Qt.RichText)
        l.addWidget(self.fk_info)
        l.addStretch()
        self._tabs_resultat.append(w)
        self.tabs.addTab(w, _tr("Fukui 3D"))

        # ---------------------------------------------------------------- QTAIM
        w = QWidget(); l = QVBoxLayout(w)
        l.addWidget(_wrapped("<b>Analyse topologique de la densité (QTAIM)</b> — points critiques de ρ, "
                             "classés par les signes des valeurs propres de sa hessienne."))
        row = QHBoxLayout()
        self.b_qtaim = QPushButton("▶ Analyser la densité")
        self.b_qtaim.setObjectName("go")
        self.b_qtaim.clicked.connect(self._run_qtaim)
        self.chk_cp = QCheckBox("Afficher en 3D")
        self.chk_cp.toggled.connect(self._refresh_cps)
        self.chk_cp_num = QCheckBox("Numéros")
        self.chk_cp_num.setChecked(True)
        self.chk_cp_num.toggled.connect(self._refresh_cps)
        row.addWidget(self.b_qtaim)
        row.addWidget(self.chk_cp)
        row.addWidget(self.chk_cp_num)
        row.addStretch()
        l.addLayout(row)

        # Filtres par type : une molécule un peu grosse a autant de points critiques que de liaisons, et
        # tout afficher d'un coup masque la molécule elle-même.
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Afficher :"))
        self.cp_filters = {}
        for key, label, default in (("bcp", "liaisons", True), ("rcp", "cycles", True),
                                    ("ccp", "cages", True), ("ncp", "noyaux", False)):
            cb = QCheckBox(label)
            cb.setChecked(default)
            cb.toggled.connect(self._refresh_cps)
            self.cp_filters[key] = cb
            row2.addWidget(cb)
        row2.addStretch()
        l.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("Taille"))
        self.cp_size = QDoubleSpinBox()
        self.cp_size.setRange(0.2, 5.0)
        self.cp_size.setSingleStep(0.2)
        self.cp_size.setValue(1.0)
        self.cp_size.valueChanged.connect(lambda _: self._refresh_cps())
        row3.addWidget(self.cp_size)
        self.cp_colors = {"bcp": (70, 200, 110), "rcp": (240, 180, 60), "ccp": (200, 90, 220),
                          "ncp": (235, 235, 235)}
        for key, label in (("bcp", "Couleur liaisons"), ("rcp", "cycles"), ("ccp", "cages"),
                           ("ncp", "noyaux")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, k=key: self._pick_cp_color(k))
            self._paint_cp_button(b, key)
            setattr(self, "b_cpcol_" + key, b)
            row3.addWidget(b)
        row3.addStretch()
        self.b_cp_csv = QPushButton("Enregistrer le tableau (.csv)")
        self.b_cp_csv.clicked.connect(self._export_cp_csv)
        row3.addWidget(self.b_cp_csv)
        l.addLayout(row3)
        self.qtaim_info = QLabel("Lance d'abord un calcul : l'analyse part du fichier d'orbitales qu'il "
                                 "produit, quel que soit le moteur.")
        self.qtaim_info.setWordWrap(True)
        self.qtaim_info.setTextFormat(Qt.RichText)
        l.addWidget(self.qtaim_info)
        self.cp_table = QTableWidget(0, 10)
        self.cp_table.setHorizontalHeaderLabels(["Type", "Atomes", "ρ (u.a.)", "∇²ρ", "G", "V", "H = G+V",
                                                 "|V|/G", "ε", "Caractère"])
        self.cp_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cp_table.setEditTriggers(QTableWidget.NoEditTriggers)
        # Dix colonnes : la table doit pouvoir défiler plutôt qu'imposer sa largeur au panneau entier.
        self.cp_table.setMinimumWidth(0)
        self.cp_table.horizontalHeader().setStretchLastSection(False)
        self.cp_table.itemSelectionChanged.connect(self._cp_selected)
        l.addWidget(self.cp_table, 1)
        self._tabs_resultat.append(w)
        self.tabs.addTab(w, "QTAIM")

        # scan
        w = QWidget(); l = QVBoxLayout(w)
        self.scan_info = QLabel("Scan relaxé : commence par <b>choisir les deux atomes</b> dont la distance va "
                                "varier (bouton ci-dessous, ou « Extras → Scan relaxé »).")
        self.scan_info.setTextFormat(Qt.RichText)
        self.scan_info.setWordWrap(True)
        # ---- TOUTE LA CONFIGURATION EST DANS L'ONGLET, aucune fenêtre à ouvrir.
        #
        # Le type de scan passait par une fenêtre, et les distances par une seconde qui se rouvrait au
        # moment de lancer — si bien que « Lancer » ne lançait pas mais reposait des questions, et que ce
        # qu'on venait de saisir dans l'onglet était ignoré. Un bouton de lancement doit lancer ; les
        # réglages se voient en permanence au-dessus de lui.
        self.scan_mode = "simple"
        rowm = QHBoxLayout()
        rowm.setSpacing(4)
        self.scan_mode_btns = {}
        # DES LIBELLÉS COURTS : CES TROIS BOUTONS FIXAIENT LA LARGEUR DE TOUT LE PANNEAU.
        #
        # Étirés pour se partager la ligne, « 2D (surface) » imposait sa longueur aux deux autres
        # et le panneau devenait plus large que la place disponible : le troisième mode sortait de
        # l'écran et il fallait faire défiler pour l'atteindre. Le sens tient dans « 2D », et
        # l'infobulle dit le reste sans occuper de place en permanence.
        for key, lab, tip in (("simple", "1D", "Une distance varie."),
                              ("grid", "2D",
                               "Surface d'énergie : les deux distances balayent toute leur grille."),
                              ("seq", "1D+1D",
                               "Deux scans enchaînés, le second partant de la géométrie d'arrivée du "
                               "premier. Un seul calcul, un seul graphe, une seule animation.")):
            b = QToolButton()
            b.setText(lab)
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setMinimumHeight(26)
            b.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
            b.clicked.connect(lambda _c=False, k=key: self._set_scan_mode(k))
            self.scan_mode_btns[key] = b
            rowm.addWidget(b)
        self.scan_legs = []
        rowl = QHBoxLayout()
        rowl.setSpacing(6)
        for k, (nom, col) in enumerate(((_tr("Couple BLEU"), "#1565C0"),
                                        (_tr("Couple ROUGE"), "#C0392B"))):
            box = QGroupBox(nom)
            box.setStyleSheet("QGroupBox{font-weight:600;color:%s;}" % col)
            ff = QFormLayout(box)
            ff.setContentsMargins(8, 6, 8, 6)
            ff.setSpacing(3)
            d0 = QDoubleSpinBox(); d0.setRange(0.4, 15.0); d0.setDecimals(3); d0.setSuffix(" Å")
            d1b = QDoubleSpinBox(); d1b.setRange(0.4, 15.0); d1b.setDecimals(3); d1b.setSuffix(" Å")
            nn = QSpinBox(); nn.setRange(2, 400); nn.setValue(12 if k else 30)
            d0.setValue(1.5); d1b.setValue(3.0)
            # CES TROIS CHAMPS NE DOIVENT PAS FIXER LA LARGEUR DU PANNEAU.
            #
            # Une boîte à flèches réclame d'office la place de sa plus grande valeur, suffixe et
            # flèches compris. Côte à côte dans deux cadres, les six imposaient au volet de scan
            # une largeur minimale supérieure à celle du volet lui-même : une barre de défilement
            # horizontale apparaissait, le cadre rouge était tronqué et le texte d'explication,
            # pourtant replié, se coupait en bout de ligne. Trois chiffres et un suffixe tiennent
            # dans 72 pixels ; le reste n'est que confort, et le confort cède à la lisibilité.
            for sp in (d0, d1b, nn):
                sp.setMinimumWidth(72)
                sp.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            if k == 0:
                ff.addRow(_tr("De"), d0)
            else:
                # LE COUPLE ROUGE N'A PAS DE DISTANCE DE DÉPART.
                #
                # Sa branche commence là où la branche bleue s'est arrêtée : le second couple se
                # trouve alors où il se trouve, et lui imposer une valeur saisie arrachait la
                # molécule d'un coup, parfois de plusieurs ångströms. On ne demande donc que
                # l'arrivée, et la continuité des deux branches est garantie par construction.
                # LE DÉPART DU COUPLE ROUGE DÉPEND DU TYPE DE SCAN.
                #
                # En séquentiel, sa branche commence là où la bleue s'est arrêtée : le second
                # couple se trouve alors où il se trouve, et lui imposer une valeur saisie
                # arracherait la molécule d'un coup, parfois de plusieurs ångströms.
                #
                # En grille, rien de tel : les deux séries ne se suivent pas, elles se croisent.
                # Chaque point de la surface combine une valeur de l'axe bleu et une de l'axe
                # rouge, et l'axe rouge doit donc être défini de bout en bout comme le bleu. Lui
                # refuser son départ obligeait à subir 1,5 Å, sans rapport avec la liaison qu'on
                # voulait explorer. Les deux présentations existent, et on montre celle qui
                # correspond au mode choisi.
                depart = QLabel(_tr("là où la branche bleue s'arrête"))
                depart.setStyleSheet("font-size:10px;font-style:italic;")
                ff.addRow(_tr("De"), d0)
                ff.addRow(_tr("De"), depart)
                self._depart_rouge = d0
                self._depart_rouge_note = depart
            ff.addRow(_tr("À"), d1b); ff.addRow(_tr("Images"), nn)
            note = QLabel("")
            note.setWordWrap(True)
            note.setTextFormat(Qt.RichText)
            note.setStyleSheet("font-size:10px;")
            ff.addRow(note)
            self.scan_legs.append({"box": box, "from": d0, "to": d1b, "n": nn, "note": note})
            rowl.addWidget(box)
            for sp in (d0, d1b, nn):
                sp.valueChanged.connect(self._refresh_scan_cost)
        # Le scan simple garde ses deux réglages historiques, qui sont ceux du premier couple.
        self._appliquer_depart_rouge(self.scan_mode)
        self.scan_d = self.scan_legs[0]["to"]
        self.scan_n = self.scan_legs[0]["n"]
        self.scan_freq = QCheckBox("Fréquences à chaque image")
        self.scan_cost = QLabel("")
        self.scan_cost.setWordWrap(True)
        self.scan_cost.setStyleSheet("font-size:11px;color:#5c6170;")
        f = QVBoxLayout()
        f.addLayout(rowm)
        f.addLayout(rowl)
        f.addWidget(self.scan_freq)
        f.addWidget(self.scan_cost)
        self.b_scan = BoutonEtroit("▶ Lancer le scan relaxé")
        self.b_scan.setObjectName("go")
        self.b_scan.setEnabled(False)
        self.b_scan.clicked.connect(self.run_scan)
        self.b_cancel_pick = BoutonEtroit("Annuler la sélection")
        self.b_cancel_pick.setEnabled(False)
        self.b_cancel_pick.clicked.connect(self.cancel_scan_pick)
        self.b_pick = BoutonEtroit("Désigner les atomes…")
        self.b_pick.setToolTip("Deux atomes pour un scan 1D, quatre pour un scan 2D ou 1D+1D.")
        self.b_pick.clicked.connect(self.choose_scan)
        self.b_csv = BoutonEtroit("Enregistrer en CSV…")
        self.b_csv.setToolTip("Distance (Å) et énergie relative (kJ/mol) de chaque image.")
        self.b_csv.setEnabled(False)
        self.b_csv.clicked.connect(self._export_scan_csv)
        rowp = QHBoxLayout()
        rowp.addWidget(self.b_pick); rowp.addWidget(self.b_cancel_pick); rowp.addWidget(self.b_csv)
        self.scan_plot = ScanWidget(); self.scan_plot.picked.connect(self._scan_pick)
        # UN PLAFOND, PAS SEULEMENT UN PLANCHER. Sans maximum, le graphe prend toute la hauteur
        # que l'étirement lui accorde et repousse tout ce qui le suit. Quatre cent quatre-vingts
        # pixels suffisent largement à lire une courbe d'énergie d'une dizaine d'images, et ce
        # qui reste profite à la surface d'énergie et aux boutons.
        # DE 480 À 240 PIXELS. Le plafond posé à la version précédente était encore le double
        # de ce qu'il faut : l'utilisateur ne voyait toujours rien sous le graphe. Une courbe
        # d'énergie sur une dizaine d'images se lit parfaitement sur deux cent quarante pixels,
        # et tout ce qu'on prend au-delà, on le prend à ce qui vient dessous.
        self.scan_plot.setMaximumHeight(self.HAUTEUR_MINIMALE_DU_GRAPHE)
        self.scan_slider = QSlider(Qt.Horizontal); self.scan_slider.valueChanged.connect(self._scan_pick)
        hb = QHBoxLayout()
        self.b_play = BoutonEtroit("▶ Animer"); self.b_play.clicked.connect(self._scan_play)
        # UN BOUTON POUR SAUTER AU SOMMET DU CHEMIN.
        #
        # Sur une bande élastique, la géométrie qui intéresse est celle du col — et accessoirement
        # celles des creux de part et d'autre. Les retrouver au curseur parmi onze images demande
        # de les essayer une à une ; le calcul, lui, sait déjà laquelle c'est.
        self.b_sommet = BoutonEtroit(_tr("Sommet"))
        self.b_sommet.clicked.connect(self._aller_au_sommet)
        self.b_sommet.setVisible(False)
        self._sommet_image = None
        self.b_play.setObjectName("play")        # vert dans les deux thèmes
        # RÉGLAGE DE VITESSE.
        #
        # Vingt-cinq images par seconde conviennent pour saisir l'allure d'ensemble, mais pas pour
        # regarder franchir un sommet : à cette cadence le passage dure un dixième de seconde. Le
        # facteur multiplie la durée d'affichage de chaque image, sans rien changer au calcul.
        self.scan_vitesse = QComboBox()
        self.scan_vitesse.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.scan_vitesse.setMinimumWidth(68)
        for etiquette, facteur in (("×4 ralenti", 4.0), ("×2 ralenti", 2.0), ("normal", 1.0),
                                   ("×2 rapide", 0.5), ("×4 rapide", 0.25)):
            self.scan_vitesse.addItem(_tr(etiquette), facteur)
        self.scan_vitesse.setCurrentIndex(2)
        self.scan_vitesse.setToolTip(_tr("Vitesse de l'animation. N'influence que l'affichage."))
        self.scan_vitesse.currentIndexChanged.connect(self._scan_vitesse_changee)
        b2 = BoutonEtroit("Appliquer cette image"); b2.clicked.connect(self._scan_apply)
        self.scan_vitesse.setMaximumWidth(110)
        # UN SEUL GRAPHE OU DEUX PANNEAUX.
        #
        # Deux panneaux gardent l'axe des distances, exact mais coupé en deux ; un seul graphe
        # donne le profil d'un trait, au prix de cet axe. Les deux lectures servent, à des moments
        # différents : on choisit.
        self.chk_fusion = QCheckBox(_tr("Un seul graphe"))
        self.chk_fusion.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.chk_fusion.setToolTip(_tr("Met les deux séries bout à bout dans un seul graphe. "
                                       "Une bande de couleur indique la liaison balayée."))
        self.chk_fusion.toggled.connect(self._basculer_fusion)
        self.b_refine = BoutonEtroit("Affiner autour du maximum")
        self.b_refine.setToolTip("Repart de l'image juste avant le sommet et refait 50 images jusqu'à celle "
                                 "juste après : le maximum est alors connu au millième d'ångström.")
        self.b_refine.clicked.connect(self._scan_refine)
        self.b_anim_save = BoutonEtroit("Enregistrer l'animation…")
        self.b_anim_save.setToolTip("Enregistre le chemin complet en GIF animé, ou en MP4 si le codeur "
                                    "vidéo est présent.")
        self.b_anim_save.clicked.connect(self._export_animation)
        hb.addWidget(self.b_play); hb.addWidget(self.b_sommet)
        hb.addWidget(self.scan_vitesse); hb.addWidget(self.chk_fusion)
        hb.addWidget(b2); hb.addWidget(self.b_refine)
        hb.addWidget(self.b_anim_save)
        # Blocs de configuration qu'on replie une fois le scan terminé : à ce moment-là on regarde la
        # courbe et on anime, on ne règle plus rien. Un bouton les fait revenir pour relancer.
        # ---- Niveau de théorie, DANS l'onglet Scan.
        #
        # Il n'existait que dans la zone de configuration du calcul, laquelle se replie dès qu'un calcul a
        # tourné : depuis l'onglet Scan on ne pouvait plus ni le voir ni le changer, alors que c'est le
        # premier réglage d'un scan — le même balayage coûte trois secondes en GFN2 et trois heures en
        # DFT. Les deux listes sont liées à celles de la configuration : changer ici change là, et
        # l'inverse, pour qu'il n'y ait jamais deux niveaux différents à l'écran.
        self.scan_level = QWidget()
        lv = QHBoxLayout(self.scan_level)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(QLabel("Niveau"))
        self.scan_fn = QComboBox()
        self.scan_bs = QComboBox()
        for fn in C.FUNCTIONALS:
            self.scan_fn.addItem("%s — %s" % (fn.name, _tr(fn.family)), fn.key)
        for bs in C.BASES:
            self.scan_bs.addItem(bs.name, bs.key)
        lv.addWidget(self.scan_fn, 3)
        lv.addWidget(self.scan_bs, 2)
        self.scan_fn.currentIndexChanged.connect(self._scan_level_to_setup)
        self.scan_bs.currentIndexChanged.connect(self._scan_level_to_setup)
        self.setup.changed.connect(self._setup_level_to_scan)
        self._setup_level_to_scan()

        # LE NIVEAU N'EST PAS RÉPÉTÉ DANS L'ONGLET SCAN.
        #
        # Fonctionnelle et base sont déjà choisies en haut du panneau, et les deux jeux de listes
        # sont tenus synchronisés dans les deux sens : la rangée d'ici n'ajoutait rien et donnait
        # à croire qu'un scan se règle à part, voire qu'il faut remplir deux fois la même chose.
        # Les listes restent construites et branchées, car la synchronisation lit leur contenu ;
        # seules leur présence à l'écran et leur place dans la configuration disparaissent.
        self.scan_level.setVisible(False)
        self.scan_cfg_widgets = [self.scan_legs[0]["box"], self.scan_legs[1]["box"],
                                 self.scan_freq, self.scan_cost]
        self.scan_mode_row = rowm
        self.b_scan_again = QPushButton("Modifier la configuration")
        self.b_scan_again.setVisible(False)
        self.b_scan_again.clicked.connect(lambda: self._show_scan_config(True))
        # ---- Avancement et journal DANS l'onglet Scan.
        #
        # La barre de progression et le journal vivent dans la zone du haut, que le partage de hauteur
        # réduit à presque rien dès qu'il y a des résultats. Or pendant un scan on regarde l'onglet Scan :
        # on n'y voyait ni le pourcentage ni le journal, et il fallait retirer la poignée à la main pour
        # savoir si le calcul avançait. Ils sont donc redonnés ici, alimentés par les mêmes signaux.
        # L'AVANCEMENT ET LE JOURNAL SONT SÉPARÉS, et c'est ce qui rend l'un fiable.
        #
        # Ils ne faisaient qu'un : un bloc contenant la barre, le pourcentage, puis un journal
        # de quatre-vingt-seize pixels. Épingler ce bloc sous la zone défilante épinglait donc
        # aussi le journal, et l'ensemble devenait assez haut pour que la barre — qui est en
        # haut du bloc — se retrouve malgré tout hors de la fenêtre. « On ne voit toujours pas
        # le pourcentage d'avancement ni le temps restant. »
        #
        # Ce sont deux choses de nature différente : l'avancement tient en une ligne et doit
        # être TOUJOURS visible, le journal est un texte qu'on consulte et qui peut défiler.
        # Les réunir obligeait à les traiter pareil. L'avancement est donc son propre widget,
        # épinglé, minuscule ; le journal reste dans la page, où il a la place de s'étendre.
        self.scan_avancement = QWidget()
        ra = QHBoxLayout(self.scan_avancement)
        ra.setContentsMargins(0, 0, 0, 0)
        ra.setSpacing(6)
        self.scan_bar = QProgressBar()
        self.scan_bar.setRange(0, 1000)
        self.scan_bar.setMaximumHeight(16)
        self.scan_lbl = QLabel("")
        self.scan_lbl.setStyleSheet("color:#5c6170;font-size:11px;")
        ra.addWidget(self.scan_bar, 2)
        ra.addWidget(self.scan_lbl, 3)
        self.scan_avancement.setVisible(False)

        self.scan_run = QWidget()
        rv = QVBoxLayout(self.scan_run)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(2)
        self.scan_log = QPlainTextEdit()
        self.scan_log.setReadOnly(True)
        self.scan_log.setFont(QFont("Consolas", 8))
        self.scan_log.setMaximumHeight(96)
        self.scan_log.setStyleSheet("background:#1e2028;color:#d8dce6;border:1px solid #42465a;"
                                    "border-radius:4px;")
        rv.addWidget(self.scan_log)
        self.scan_run.setVisible(False)

        l.addWidget(self.scan_info); l.addLayout(rowp); l.addLayout(f)
        l.addWidget(self.b_scan); l.addWidget(self.b_scan_again)
        # Le journal du scan reste DANS la page : c'est un texte qu'on consulte, pas un
        # indicateur qu'on surveille, et il a ici la place de s'étendre.
        l.addWidget(self.scan_run)
        # `self.scan_run` — la barre d'avancement, le pourcentage, le nombre d'images et le
        # temps restant — N'EST PLUS AJOUTÉ ICI. Il rejoint les commandes d'animation sous la
        # zone défilante ; voir l'assemblage de la page, plus bas.
        l.addWidget(self.scan_plot, 1)
        # Les deux sorties d'un scan : les nombres pour les reprendre, l'image pour la figure.
        rs = QHBoxLayout()
        self.b_scan_csv = BoutonEtroit("Enregistrer les valeurs (.csv)")
        self.b_scan_csv.setToolTip("Distance, énergie relative et nombre de fréquences imaginaires "
                                   "de chaque image, séparés par des points-virgules.")
        self.b_scan_csv.clicked.connect(self._scan_csv)
        rs.addWidget(self.b_scan_csv)
        self.b_scan_png = BoutonEtroit("Enregistrer le graphe (PNG 600 dpi)")
        self.b_scan_png.setToolTip("Le graphe seul, sans le point qui suit l'animation : "
                                   "il n'a pas sa place dans une figure.")
        self.b_scan_png.clicked.connect(self._scan_png)
        rs.addWidget(self.b_scan_png)
        # LA TRAJECTOIRE, pour rejouer l'animation ailleurs.
        #
        # Le graphe dit la hauteur de la barrière, mais pas ce que fait la molécule pour y arriver.
        # Un XYZ multi-images se relit dans n'importe quel visualiseur et sert aussi bien à vérifier
        # un mécanisme qu'à faire une figure animée.
        self.b_scan_xyz = BoutonEtroit(_tr("Enregistrer la trajectoire (.xyz)"))
        self.b_scan_xyz.setToolTip(_tr(
            "Les géométries de toutes les images à la suite, au format XYZ multi-images : "
            "la ligne de commentaire de chaque image porte la distance et l'énergie relative."))
        self.b_scan_xyz.clicked.connect(self._scan_xyz)
        rs.addWidget(self.b_scan_xyz)
        l.addLayout(rs)
        # ---- surface d'énergie : carte 2D et relief, côte à côte, masqués tant qu'il n'y a pas de grille
        self.pes_box = QWidget()
        pv = QVBoxLayout(self.pes_box)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(3)
        self.pes2d = Pes2D()
        self.pes3d = Pes3D()
        # La carte et le relief sont CÔTE À CÔTE, et non dans deux onglets : les deux se lisent ensemble,
        # la carte pour situer précisément un col, le relief pour comprendre d'un coup d'œil la forme de
        # la vallée qui y mène. La poignée reste libre pour donner toute la place à l'une des deux.
        pv.addWidget(panes.split_tabs(self.pes_box, self.pes2d, self.pes3d, 0.5), 1)
        rowx = QHBoxLayout()
        for lab, fn in (("PNG 2D (600 dpi)", lambda: self._export_pes("2d")),
                        ("PNG 3D (600 dpi)", lambda: self._export_pes("3d")),
                        ("Relief en .glb", lambda: self._export_pes("glb"))):
            b = QPushButton(lab)
            b.clicked.connect(fn)
            rowx.addWidget(b)
        pv.addLayout(rowx)
        self.pes_box.setVisible(False)
        l.addWidget(self.pes_box, 2)
        # UN RESSORT EN FIN DE PAGE. Sans lui, quand plus rien ne peut s'étirer — le graphe est
        # plafonné, la surface d'énergie est masquée — Qt répartit la place en trop ENTRE les
        # lignes : un grand blanc sous la barre d'onglets, un autre avant les boutons. Le ressort
        # recueille ce qui reste, en bas, où il ne sépare rien.
        l.addStretch(0)
        self._ressort_du_scan = l.itemAt(l.count() - 1)
        # LES COMMANDES D'ANIMATION NE DÉFILENT PAS. Voir l'assemblage juste en dessous.
        # ---- L'onglet Scan DÉFILE.
        #
        # Sans cela, sa hauteur minimale est la somme de tout ce qu'il contient, et Qt prend la place
        # manquante au bloc du dessus : ajouter deux lignes ici écrasait la configuration, le sélecteur de
        # composition et la sphère 3D, qui disparaissaient par le bas. Dans une zone défilante, l'onglet
        # ne réclame plus que quelques dizaines de pixels et ce qu'il contient reste atteignable.
        scan_scroll = QScrollArea()
        scan_scroll.setWidgetResizable(True)
        scan_scroll.setFrameShape(QFrame.NoFrame)
        scan_scroll.setWidget(w)
        scan_scroll.setMinimumHeight(0)
        self._scan_scroll = scan_scroll     # la partie qui DÉFILE, pour y remonter après coup
        # ---- LES COMMANDES D'ANIMATION SONT ÉPINGLÉES SOUS LA ZONE DÉFILANTE.
        #
        # LE DÉFAUT : « le graphe est trop grand, je vois pas le bouton animer, et je peux pas
        # scroll ». Le curseur d'images et les boutons d'animation étaient À L'INTÉRIEUR de la
        # zone qui défile, tout en bas, après le graphe du scan et après la surface d'énergie.
        # Or ces deux-là s'étirent — le graphe avec un facteur 1, la surface avec un facteur 2 —
        # et ils occupent donc toute la hauteur disponible. Les commandes se retrouvaient
        # repoussées sous le bord, atteignables en théorie par le défilement, et introuvables en
        # pratique puisque rien n'indique qu'il y a quelque chose plus bas.
        #
        # Ce sont des commandes de TRANSPORT : on s'en sert en REGARDANT le graphe et la
        # molécule bouger. Les mettre dans la zone défilante obligeait à choisir entre voir le
        # résultat et pouvoir l'animer. Elles sortent donc du défilement et restent collées en
        # bas, exactement comme le bouton « Lancer » du calcul ordinaire, pour la même raison.
        page_scan = QWidget()
        ps = QVBoxLayout(page_scan)
        ps.setContentsMargins(0, 0, 0, 0)
        ps.setSpacing(3)
        ps.addWidget(scan_scroll, 1)
        # L'AVANCEMENT EST ÉPINGLÉ AVEC LES COMMANDES, pour la même raison qu'elles.
        #
        # « t'as enlevé le pourcentage d'avancement, le nombre d'images et le temps restant » :
        # rien n'avait été enlevé. La barre se trouvait dans la zone défilante, après le graphe
        # et la surface d'énergie, qui s'étirent tous les deux — elle était donc poussée sous
        # le bord, au moment précis où l'on en a besoin, c'est-à-dire pendant que le calcul
        # tourne. Un indicateur d'avancement qu'il faut aller chercher n'indique rien.
        ps.addWidget(self.scan_avancement)
        ps.addWidget(self.scan_slider)
        ps.addLayout(hb)
        # LE REPÈRE DÉSIGNE LE WIDGET POSÉ DANS L'ONGLET, et c'est maintenant le conteneur.
        #
        # `SCAN_TAB` se calcule par `indexOf(self._scan_w)` précisément pour ne pas dépendre
        # d'un index écrit à la main. Le laisser pointer sur la zone défilante, qui n'est plus
        # le widget de l'onglet mais son contenu, aurait rendu −1 : tout ce qui veut aller au
        # scan — l'ouverture, la désignation des atomes, le lancement, la fin du calcul — serait
        # parti nulle part. Le remède à un index en dur ne vaut que si le repère suit.
        self._scan_w = page_scan
        self.tabs.addTab(page_scan, _tr("Scan"))
        # Les fichiers du calcul, en dernier : on y va quand on veut vérifier ou emporter, pas
        # quand on regarde le résultat.
        from lilian.ui.fichiers import PanneauFichiers
        self.files_tab = PanneauFichiers()
        self.tabs.addTab(self.files_tab, "Files")
        # CHOISIR L'ONGLET SCAN AMORCE LA DÉSIGNATION DES ATOMES.
        #
        # L'onglet s'ouvrait sur une page muette : aucun atome désigné, aucune distance affichée, le
        # bouton de lancement grisé, et rien pour dire quoi faire. Il fallait repasser par le menu
        # pour que la désignation commence. Venir sur l'onglet, c'est vouloir faire un scan.
        self.tabs.currentChanged.connect(self._onglet_change)
        # Onglets de RÉSULTATS masqués tant qu'aucun calcul n'a abouti : à l'ouverture on ne doit voir que la
        # configuration. Ils revenaient sinon vides, et on y cherchait des boutons qui ne servaient à rien.
        # « Scan » n'est PAS un onglet de résultat : c'est là qu'on choisit les deux atomes, la distance et
        # le nombre d'images. Le masquer rendait le scan relaxé impossible à lancer.
        # LES ONGLETS SE REPÈRENT PAR LEUR WIDGET, jamais par leur libellé.
        #
        # Ces deux lignes cherchaient les onglets par le texte affiché : `tabText(i) == "Résultats"`.
        # Cela ne pouvait marcher qu'en français, et rien ne le disait : en anglais le libellé est
        # « Results », la recherche ne trouvait rien et la construction du panneau s'arrêtait net.
        # Un widget, lui, ne change pas de nom avec la langue — et son index peut changer sans
        # qu'on s'en aperçoive, ce que `indexOf` suit tout seul.
        self._result_tabs = [self.tabs.indexOf(w) for w in self._tabs_resultat
                             if self.tabs.indexOf(w) >= 0]
        self._wait_tab = self.tabs.indexOf(self._wait_w)
        self.show_result_tabs(False)
        self._refresh_buttons()


    #: état des affichages posés sur la vue 3D par ce panneau (valeurs de classe : toujours définies,
    #: même avant le premier calcul et même si la remise à zéro n'est pas passée)
    result: dict = {}

    #: Les widgets des onglets de RÉSULTAT, dans l'ordre où ils sont ajoutés. On garde les widgets
    #: et non leurs index : un onglet inséré ou retiré décale les index, pas les widgets.
    #:
    #: DÉCLARÉE ICI POUR EXISTER TOUJOURS, MAIS REMPLACÉE PAR INSTANCE dans `__init__`. Une liste
    #: posée au niveau de la classe est UNIQUE et partagée par tous les panneaux : chacun y ajoutait
    #: ses onglets, si bien qu'après la fermeture du premier panneau elle contenait encore ses
    #: widgets détruits. Le panneau suivant demandait alors l'index d'un objet C++ disparu, et Qt
    #: levait « Internal C++ object already deleted » au beau milieu de sa construction.
    _tabs_resultat: list = []
    _esp_shown = False
    _fukui_shown = False
    _qtaim = None

    def _poser_fichiers(self, res, record=None):
        """Remplit l'onglet Files à partir du dossier du calcul."""
        f = getattr(self, "files_tab", None)
        if f is None:
            return
        d = (res or {}).get("dir") or (record or {}).get("folder") or ""
        try:
            f.poser(d, record or {"title": "", "kind": "dft",
                                  "params": getattr(self, "_last_params", {}),
                                  "code": (res or {}).get("code", "")}, res)
        except Exception:
            pass

    def _scan_csv(self):
        if not self.scan_plot.d:
            QMessageBox.information(self, "Scan", "Lance d'abord un scan.")
            return
        dest, _f = QFileDialog.getSaveFileName(self, "Valeurs du scan", "scan.csv",
                                               "Tableur (*.csv)")
        if not dest:
            return
        try:
            # Avec la marque d'ordre des octets : sans elle, un tableur ouvre « ångström » en
            # « Ã¥ngstrÃ¶m », et le fichier a l'air abîmé alors qu'il est juste.
            Path(dest).write_text(self.scan_plot.vers_csv(), encoding="utf-8-sig")
        except Exception as e:
            QMessageBox.warning(self, "Scan", _tr("Le fichier n'a pas pu être écrit :\n%s") % tr_erreur(e))
            return
        self.logbox.appendPlainText(_tr("Valeurs du scan écrites : %s") % dest)

    def _scan_png(self):
        if not self.scan_plot.d:
            QMessageBox.information(self, "Scan", "Lance d'abord un scan.")
            return
        dest, _f = QFileDialog.getSaveFileName(self, "Graphe du scan", "scan.png",
                                               "Image PNG (*.png)")
        if not dest:
            return
        img = self.scan_plot.image_du_graphe()
        if not img.save(dest):
            QMessageBox.warning(self, "Scan", "L'image n'a pas pu être écrite.")
            return
        self.logbox.appendPlainText(_tr("Graphe du scan écrit : %s (%d × %d, 600 dpi)")
                                    % (dest, img.width(), img.height()))

    def _demander_produit(self, n_atomes: int):
        """Demande la géométrie du produit pour une bande élastique. None si on renonce."""
        chemin, _f = QFileDialog.getOpenFileName(
            self, _tr("Géométrie du produit (fin de la réaction)"), "",
            _tr("Molécules (*.xyz *.mol *.sdf *.pdb)"))
        if not chemin:
            return None
        try:
            from lilian.chem import rdkit_bridge as _rb
            m = _rb.read_molecule(Path(chemin))
        except Exception as e:
            QMessageBox.warning(self, "NEB", _tr("Le produit n'a pas pu être lu :\n%s") % tr_erreur(e))
            return None
        if len(m.atoms) != int(n_atomes):
            # Une bande relie DEUX ÉTATS DU MÊME SYSTÈME : un produit qui n'a pas les mêmes atomes
            # décrit une autre molécule, et l'interpolation n'aurait aucun sens.
            QMessageBox.warning(self, "NEB", _tr(
                "Le produit a %d atomes, le réactif %d : une bande élastique relie deux états du "
                "MÊME système, dans le même ordre d'atomes.") % (len(m.atoms), int(n_atomes)))
            return None
        import numpy as _np
        return _np.array([[a.x, a.y, a.z] for a in m.atoms], float)

    def _scan_xyz(self):
        """Écrit la suite des géométries du scan en XYZ multi-images."""
        frames = list(getattr(self, "scan_frames", []) or [])
        if not frames:
            QMessageBox.information(self, "Scan", _tr("Lance d'abord un scan."))
            return
        m = self.get_mol() if callable(getattr(self, "get_mol", None)) else None
        els = [a.el for a in m.atoms] if m is not None else []
        if len(els) != len(frames[0]):
            # La molécule affichée a changé depuis le calcul : on ne peut plus nommer les atomes,
            # et un XYZ aux mauvais éléments serait pire qu'aucun fichier.
            QMessageBox.warning(self, "Scan", _tr(
                "La molécule affichée ne correspond plus au scan (%d atomes contre %d) : "
                "rouvre le résultat du scan avant d'enregistrer sa trajectoire.")
                % (len(els), len(frames[0])))
            return
        dest, _f = QFileDialog.getSaveFileName(self, _tr("Trajectoire du scan"), "scan_trj.xyz",
                                               _tr("Trajectoire XYZ (*.xyz)"))
        if not dest:
            return
        try:
            Path(dest).write_text(self._texte_trajectoire(els, frames), encoding="utf-8")
        except Exception as e:
            QMessageBox.warning(self, "Scan", _tr("Le fichier n'a pas pu être écrit :\n%s") % tr_erreur(e))
            return
        self.logbox.appendPlainText(_tr("Trajectoire du scan écrite : %s (%d images)")
                                    % (dest, len(frames)))

    def _texte_trajectoire(self, els, frames) -> str:
        """XYZ multi-images : un bloc par image, en ångströms.

        Même disposition que les trajectoires des moteurs courants — nombre d'atomes, ligne de
        commentaire, puis les atomes — pour qu'un visualiseur l'ouvre sans rien convertir.
        """
        d = list(getattr(self.scan_plot, "d", []) or [])
        e = list(getattr(self.scan_plot, "e", []) or [])
        out = []
        for k, fr in enumerate(frames):
            out.append("%d" % len(els))
            bout = []
            if k < len(d):
                bout.append("d %.4f A" % float(d[k]))
            if k < len(e):
                bout.append("E %+.4f kJ/mol" % float(e[k]))
            out.append("Lilian scan image %d/%d%s"
                       % (k + 1, len(frames), (" — " + ", ".join(bout)) if bout else ""))
            for el, xyz in zip(els, fr):
                out.append("  %-2s %14.6f %14.6f %14.6f"
                           % (el, float(xyz[0]), float(xyz[1]), float(xyz[2])))
        return "\n".join(out) + "\n"

    def restore(self, record: dict) -> str:
        """Rouvre un résultat déjà calculé à partir de son dossier de travail.

        Relire coûte une lecture de fichier, là où relancer coûtait plusieurs minutes — six, pour
        revoir une carte ESP déjà calculée.
        """
        from lilian.ui import relire
        res, pourquoi = relire.lire_resultat(record, relire.projet_de(self))
        if res is None:
            return pourquoi
        self.result = res
        self.show_result_tabs(True)
        self._poser_fichiers(res, record)
        # LES MÊMES VUES QU'APRÈS UN CALCUL. Sans cet appel, les onglets apparaissaient mais
        # restaient vides : le résultat était sur le disque, complet, et l'écran n'en montrait
        # rien. Croire son travail perdu alors qu'il est intact est le pire défaut possible dans
        # un logiciel de calcul — on relance des heures de calcul pour rien, ou on abandonne.
        #
        # `dt=0` : la durée appartient au calcul, pas à sa relecture. La ligne « Terminé en … »
        # n'aurait aucun sens ici ; `afficher_resultat` l'omet quand la durée est nulle.
        # L'AFFICHAGE NE DOIT JAMAIS ÊTRE TOUT OU RIEN.
        #
        # Une seule section en défaut — un champ d'une forme inattendue dans un fichier ancien —
        # interrompait tout l'affichage, et l'exception s'échappait de `restore` sans passer par le
        # mécanisme qui explique les échecs. On obtenait donc le panneau ouvert sur sa page de
        # réglages, sans résultat et sans message : c'est-à-dire exactement l'apparence d'un calcul
        # perdu, alors qu'il est intact sur le disque. Ce qui peut s'afficher s'affiche, et ce qui
        # a échoué est écrit dans le journal du panneau, avec le défaut exact.
        try:
            self.afficher_resultat(res, 0.0)
        except Exception as e:
            import traceback
            self.show_result_tabs(True)
            self._append_log(_tr(
                "Ce résultat est bien là, mais une partie n'a pas pu être affichée : %s\n"
                "Les fichiers du calcul sont intacts dans %s — rien n'est perdu.")
                % (tr_erreur(e), res.get("dir", "")))
            self._append_log(traceback.format_exc())
        # Le modèle se traduit AVANT que le chemin n'y entre : soudé à sa valeur, il ne
        # correspondait plus à rien et la ligne restait française.
        self._append_log(_tr("Résultat rouvert depuis %s") % res.get("dir", ""))
        if res.get("reconstruit"):
            # DIRE QUE C'EST UNE RECONSTITUTION. Le résultat est juste — il sort de la sortie que
            # le moteur a lui-même écrite — mais il est moins complet que le fichier d'origine :
            # ni grilles, ni tableaux. Laisser croire le contraire exposerait à chercher une carte
            # qui n'a jamais été enregistrée, et à conclure à un défaut du logiciel.
            self._append_log(
                "Ce résultat a été reconstitué à partir de la sortie du moteur (xtb.out) : le "
                "calcul est antérieur à la version 0.49, qui n'écrivait pas encore de fichier de "
                "résultat pour xtb. Les valeurs affichées sont celles du calcul ; en revanche les "
                "grilles et les tableaux détaillés n'ont pas été enregistrés à l'époque. Relance "
                "le calcul si tu en as besoin.")
        if res.get("esp", {}).get("grids"):
            self._esp_shown = False
            self._toggle_esp()
        elif res.get("fukui", {}).get("grids"):
            self._fukui_shown = False
            self._toggle_fukui3d()
        return ""

    # ------------------------------------------------------------------ carte ESP
    def _esp_data(self):
        """Descripteur de la carte ESP et ses deux grilles, d'où qu'elles viennent.

        POURQUOI LA CARTE NE S'AFFICHAIT QU'APRÈS RÉOUVERTURE. Les grilles pèsent plusieurs
        mégaoctets : le calcul les écrit en `.npy` à côté du résultat et ne garde que leurs NOMS
        dans le descripteur. La relecture d'un résultat enregistré les rechargeait depuis ces
        fichiers — mais le chemin qui suit un calcul qui vient de finir, lui, ne le faisait pas.
        La carte était donc bel et bien calculée, les fichiers étaient là, et le logiciel
        répondait « lance d'abord un calcul Carte ESP ». Il fallait fermer le résultat et le
        rouvrir pour la voir.

        Les grilles sont maintenant chargées à la demande, une seule fois, et mises en cache dans
        le descripteur : les deux chemins aboutissent au même endroit.
        """
        g = (self.result or {}).get("esp") or {}
        grids = g.get("grids") or {}
        if "rho" in grids and "pot" in grids:
            return g, grids["rho"], grids["pot"]
        rho_f, pot_f = g.get("rho_file"), g.get("pot_file")
        if rho_f and pot_f:
            from pathlib import Path
            dossiers = [d for d in (self.result.get("folder"),
                                    (getattr(self, "_last", None) or {}).get("folder")) if d]
            for d in dossiers:
                a, b = Path(d) / rho_f, Path(d) / pot_f
                if a.exists() and b.exists():
                    try:
                        rho, pot = np.load(a), np.load(b)
                    except Exception as e:
                        self.log(_tr("Carte ESP : grilles illisibles (%s)") % tr_erreur(e))
                        break
                    g["grids"] = {"rho": rho, "pot": pot}
                    return g, rho, pot
        return None, None, None

    def _toggle_esp(self):
        """Affiche ou masque la carte ESP. Reconstruit les bandes à chaque affichage : la palette, le
        nombre de bandes et l'isovaleur peuvent avoir changé entre-temps."""
        if self._esp_shown:
            self._esp_shown = False
            v = self.get_view()
            v.set_meshes([])
            v.set_esp_scale(None)
            if hasattr(v, "set_esp_labels"):
                v.set_esp_labels([])          # les valeurs s'en vont avec la surface qui les portait
            return
        meta, rho, pot = self._esp_data()
        if meta is None:
            QMessageBox.information(self, "Carte ESP",
                                    _tr("Lance d'abord un calcul « Carte ESP » : il produit la densité et le "
                                    "potentiel sur une même grille."))
            return
        bound = float(self.esp_range.value()) or None
        meshes, lo, hi = surfaces.esp_meshes(
            rho, pot, meta["origin"], meta["step"], iso=float(self.esp_iso.value()),
            palette=self.esp_palette.currentData(), bands=int(self.esp_bands.value()),
            vmin=(-bound if bound else None), vmax=(bound if bound else None),
            alpha=int(self.esp_alpha.value()),
            pot_origin=meta.get("pot_origin"), pot_step=meta.get("pot_step"))
        if not meshes:
            QMessageBox.information(self, "Carte ESP",
                                    "Aucune surface à cette isovaleur. Essaie une valeur plus petite "
                                    "(0,002 est l'usage).")
            return
        v = self.get_view()
        # La MÊME surface sur une grille deux fois plus lâche, affichée pendant les rotations. Sans
        # elle, l'ESP se redessinait en entier à chaque image — c'est ce qui le tenait à cinq images
        # par seconde, alors que les orbitales, qui ont cette version depuis longtemps, sont fluides.
        try:
            rapide, _lo2, _hi2 = surfaces.esp_meshes(
                rho, pot, meta["origin"], meta["step"], iso=float(self.esp_iso.value()),
                palette=self.esp_palette.currentData(), bands=int(self.esp_bands.value()),
                vmin=lo, vmax=hi, alpha=int(self.esp_alpha.value()),
                pot_origin=meta.get("pot_origin"), pot_step=meta.get("pot_step"), coarse=2)
        except Exception:
            rapide = []
        v.set_meshes(meshes, rapide)
        v.set_esp_scale({"vmin": lo, "vmax": hi, "palette": self.esp_palette.currentData(),
                         "unit": "kcal/mol"})
        # la valeur écrite aux deux extrêmes : c'est la première chose qu'on cherche sur une carte ESP
        if hasattr(v, "set_esp_labels"):
            v.set_esp_labels(surfaces.esp_extrema(meshes) if self.esp_marks.isChecked() else [])
        self._esp_shown = True
        ntri = sum(len(m["tris"]) for m in meshes)
        self.esp_info.setText(
            _tr("Échelle de <b>%+.0f</b> à <b>%+.0f kcal/mol</b> — %d bandes, %d triangles, isovaleur %.4f "
            "e/bohr³.<br>Grille du calcul : %s points, pas %.3f Å.")
            % (lo, hi, len(meshes), ntri, self.esp_iso.value(),
               "×".join(str(x) for x in meta.get("dims", [])), meta.get("step", 0.0)))

    def _toggle_esp_scale(self):
        v = self.get_view()
        if getattr(v, "esp_scale", None):
            v.set_esp_scale(None)
        elif self._esp_shown:
            meta, rho, pot = self._esp_data()
            bound = float(self.esp_range.value()) or None
            _m, lo, hi = surfaces.esp_meshes(rho, pot, meta["origin"], meta["step"],
                                             iso=float(self.esp_iso.value()),
                                             palette=self.esp_palette.currentData(),
                                             bands=int(self.esp_bands.value()),
                                             vmin=(-bound if bound else None),
                                             vmax=(bound if bound else None))
            v.set_esp_scale({"vmin": lo, "vmax": hi, "palette": self.esp_palette.currentData(),
                             "unit": "kcal/mol"})
        else:
            QMessageBox.information(self, "Échelle", "Affiche d'abord la carte ESP.")

    def _toggle_esp_marks(self, on: bool):
        """Valeurs posées sur la surface : on peut les enlever pour une image sans texte."""
        v = self.get_view()
        if not hasattr(v, "set_esp_labels"):
            return
        # Les extrema se relisent sur les maillages DÉJÀ posés : inutile de refaire la carte, et surtout
        # impossible de se tromper de surface si l'utilisateur a changé de palette entre-temps.
        v.set_esp_labels(surfaces.esp_extrema(v.meshes) if (on and self._esp_shown) else [])

    # ------------------------------------------------------------------ Fukui en 3D
    def _toggle_fukui3d(self):
        g = (self.result or {}).get("fukui") or {}
        grids = g.get("grids") or {}
        if self._fukui_shown:
            self._fukui_shown = False
            self.get_view().set_meshes([])
            return
        which = self.fk_which.currentData()
        arr = grids.get(which)
        if arr is None:
            QMessageBox.information(self, "Fukui",
                                    _tr("Lance d'abord un calcul « Fukui » avec un niveau PySCF : il calcule "
                                    "les trois états de charge sur la même grille."))
            return
        meshes = surfaces.fukui_meshes(arr, g["origin"], g["step"], iso=float(self.fk_iso.value()),
                                       alpha=int(self.fk_alpha.value()))
        if not meshes:
            QMessageBox.information(self, "Fukui", "Aucun lobe à cette isovaleur : essaie plus petit.")
            return
        try:
            rapide = surfaces.fukui_meshes(arr, g["origin"], g["step"],
                                           iso=float(self.fk_iso.value()),
                                           alpha=int(self.fk_alpha.value()), coarse=2)
        except Exception:
            rapide = []
        self.get_view().set_meshes(meshes, rapide)
        self._fukui_shown = True
        ip = g.get("ip")
        ea = g.get("ea")
        extra = ""
        if ip is not None and ea is not None:
            extra = (_tr("<br>Potentiel d'ionisation %.2f eV, affinité électronique %.2f eV (différences "
                     "d'énergie entre états, pas le théorème de Koopmans).") % (ip * 27.2114, ea * 27.2114))
        self.fk_info.setText(_tr("Lobes de <b>%s</b> à l'isovaleur %.4f — %d maillage(s), %d triangles.%s")
                             % (self.fk_which.currentText().split("—")[0].strip(), self.fk_iso.value(),
                                len(meshes), sum(len(m["tris"]) for m in meshes), extra))

    # ------------------------------------------------------------------ QTAIM
    def _run_qtaim(self):
        """Lance l'analyse topologique sur le fichier d'orbitales du dernier calcul."""
        text = (self.result or {}).get("molden")
        if not text:
            QMessageBox.information(self, "QTAIM",
                                    _tr("Aucun fichier d'orbitales disponible : lance un calcul d'abord. "
                                    "Toutes les tâches en produisent un."))
            return
        md = orbitals.parse_molden(text)
        if md is None:
            QMessageBox.warning(self, "QTAIM", "Le fichier d'orbitales n'a pas pu être relu.")
            return
        m = self.get_mol()
        els = [a.el for a in m.atoms] if m else []
        # La table des liaisons du dessin ne vaut que si le fichier d'orbitales décrit LA MÊME molécule :
        # un calcul lancé sur un fragment, ou une géométrie optimisée dont on a changé le dessin depuis,
        # n'ont pas le même nombre d'atomes. Dans ce cas on déduit les liaisons de la géométrie du fichier.
        same = m is not None and len(m.atoms) == len(md.atoms)
        if same:
            bonds = [(b.a, b.b) for b in m.bonds]
        else:
            bonds = qtaim.bonds_from_geometry(md, md.els or els)
        rings = []
        if same:
            try:
                rings = [list(r) for r in m.rings()] if hasattr(m, "rings") else []
            except Exception:
                rings = []
        self.b_qtaim.setEnabled(False)
        self.qtaim_info.setText("Recherche des points critiques…")
        QApplication.processEvents()
        try:
            self._qtaim = qtaim.find(md, bonds, rings, log=self.logbox.appendPlainText)
        except Exception as e:
            self.qtaim_info.setText(_tr("<span style='color:#FF8A80'>Échec : %s</span>") % tr_erreur(e))
            self.b_qtaim.setEnabled(True)
            return
        self.b_qtaim.setEnabled(True)
        self._fill_cp_table()

    def _fill_cp_table(self):
        r = self._qtaim or {}
        cps = r.get("cps") or []
        # Les symboles viennent du FICHIER D'ORBITALES, pas du dessin : c'est la molécule qui a été
        # calculée, et elle peut ne pas être celle qui est dessinée en ce moment.
        els = self._qtaim.get("els") or []
        self.cp_table.setRowCount(len(cps))
        for row, c in enumerate(cps):
            ratio = abs(c.v_pot) / c.g_kin if c.g_kin > 1e-12 else float("inf")
            vals = [qtaim.KINDS[c.kind], qtaim.describe(c, els), "%.4f" % c.rho, "%+.4f" % c.lap,
                    "%.4f" % c.g_kin, "%+.4f" % c.v_pot, "%+.4f" % c.h_tot,
                    ("%.2f" % ratio) if ratio < 99 else "—",
                    ("%.3f" % c.ellipticity) if c.ellipticity is not None else "—",
                    qtaim.character(c)]
            for col, v in enumerate(vals):
                self.cp_table.setItem(row, col, QTableWidgetItem(v))
        self.cp_table.resizeColumnsToContents()
        k = r.get("counts", {})
        msg = (_tr("<b>%d noyaux, %d liaisons, %d cycles, %d cages.</b> Relation de Poincaré–Hopf : "
               "%d − %d + %d − %d = <b>%d</b> %s")
               % (k.get("ncp", 0), k.get("bcp", 0), k.get("rcp", 0), k.get("ccp", 0),
                  k.get("ncp", 0), k.get("bcp", 0), k.get("rcp", 0), k.get("ccp", 0),
                  r.get("poincare", 0),
                  "(valeur attendue : la liste est complète)" if r.get("poincare_ok")
                  else "— attendu 1"))
        if r.get("note"):
            msg += "<br><span style='color:#FFB74D'>%s</span>" % r["note"]
        msg += ("<br><i>∇²ρ &lt; 0 et H &lt; 0 : liaison covalente. |V|/G &lt; 1 : couches fermées "
                "(ionique, liaison hydrogène). ε mesure l'écart à la symétrie cylindrique : nul pour une "
                "liaison simple, non nul pour une double ou une aromatique.</i>")
        self.qtaim_info.setText(msg)
        if self.chk_cp.isChecked():
            self._refresh_cps()

    def _paint_cp_button(self, b, key):
        c = self.cp_colors[key]
        dark = (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) < 140
        b.setStyleSheet("QPushButton{background:rgb(%d,%d,%d);color:%s;padding:3px 8px;border-radius:4px}"
                        % (c[0], c[1], c[2], "#fff" if dark else "#111"))

    def _pick_cp_color(self, key):
        from PySide6.QtWidgets import QColorDialog
        cur = QColor(*self.cp_colors[key])
        c = QColorDialog.getColor(cur, self, "Couleur des points critiques")
        if c.isValid():
            self.cp_colors[key] = (c.red(), c.green(), c.blue())
            self._paint_cp_button(getattr(self, "b_cpcol_" + key), key)
            self._refresh_cps()

    def _refresh_cps(self, *_a):
        """Pose ou retire les points critiques, selon les filtres, la taille et les couleurs choisies."""
        v = self.get_view()
        if not self.chk_cp.isChecked() or not self._qtaim:
            v.set_points([])
            return
        els = self._qtaim.get("els") or []
        pts = []
        for i, c in enumerate(self._qtaim.get("cps", [])):
            cb = self.cp_filters.get(c.kind)
            if cb is not None and not cb.isChecked():
                continue
            pts.append((float(c.pos[0]), float(c.pos[1]), float(c.pos[2]),
                        self.cp_colors.get(c.kind, (255, 255, 255)),
                        "%d %s" % (i + 1, qtaim.describe(c, els))))
        v.set_points(pts, scale=float(self.cp_size.value()),
                     labels=self.chk_cp_num.isChecked())

    def _export_cp_csv(self):
        """Tableau des points critiques en CSV, séparateur point-virgule et décimale française.

        Le point-virgule et la virgule décimale sont ce qu'attend un tableur configuré en français : un
        fichier à virgules s'y ouvrirait sur une seule colonne.
        """
        import csv
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        if not self._qtaim or not self._qtaim.get("cps"):
            QMessageBox.information(self, "QTAIM", _tr("Lance d'abord l'analyse."))
            return
        path, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le tableau"), "qtaim.csv",
                                              _tr("Valeurs séparées (*.csv)"))
        if not path:
            return
        els = self._qtaim.get("els") or []
        cols = ["n", "Type", "Atomes", "x (A)", "y (A)", "z (A)", "rho (u.a.)", "lap rho", "G", "V",
                "H = G+V", "|V|/G", "ellipticite", "l1", "l2", "l3", "Caractere"]

        def fr(x):
            return ("%.6f" % float(x)).replace(".", ",")

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh, delimiter=";")
                w.writerow(cols)
                for i, c in enumerate(self._qtaim["cps"]):
                    ratio = abs(c.v_pot) / c.g_kin if c.g_kin > 1e-12 else float("nan")
                    w.writerow([i + 1, qtaim.KINDS[c.kind], qtaim.describe(c, els),
                                fr(c.pos[0]), fr(c.pos[1]), fr(c.pos[2]), fr(c.rho), fr(c.lap),
                                fr(c.g_kin), fr(c.v_pot), fr(c.h_tot), fr(ratio),
                                fr(c.ellipticity) if c.ellipticity is not None else "",
                                fr(c.eig[0]), fr(c.eig[1]), fr(c.eig[2]), qtaim.character(c)])
        except Exception as e:
            QMessageBox.warning(self, "QTAIM", _tr("Écriture impossible : %s") % tr_erreur(e))
            return
        QMessageBox.information(self, "QTAIM", _tr("%d points critiques écrits dans :\n%s")
                                % (len(self._qtaim["cps"]), path))

    def _cp_selected(self):
        """Met en évidence le point critique sélectionné dans le tableau."""
        if not self._qtaim or not self.chk_cp.isChecked():
            return
        rows = self.cp_table.selectionModel().selectedRows() if self.cp_table.selectionModel() else []
        if not rows:
            return
        k = rows[0].row()
        cps = self._qtaim.get("cps", [])
        if k >= len(cps):
            return
        c = cps[k]
        els = self._qtaim.get("els") or []
        pts = [(float(q.pos[0]), float(q.pos[1]), float(q.pos[2]),
                (255, 240, 60) if q is c else self.cp_colors.get(q.kind, (255, 255, 255)),
                "%d %s" % (i + 1, qtaim.describe(q, els)))
               for i, q in enumerate(cps)
               if q is c or (self.cp_filters.get(q.kind) is not None
                             and self.cp_filters[q.kind].isChecked())]
        self.get_view().set_points(pts, scale=float(self.cp_size.value()),
                                   labels=self.chk_cp_num.isChecked())

    def show_result_tabs(self, on: bool):
        """Montre ou cache les onglets de résultats (IR, Orbitales, Charges, Scan)."""
        for i in getattr(self, "_result_tabs", []):
            self.tabs.setTabVisible(i, bool(on))
        w = getattr(self, "_wait_tab", None)
        if w is not None:
            self.tabs.setTabVisible(w, not on)
            if not on:
                self.tabs.setCurrentIndex(w)
            elif self._result_tabs:
                self._goto_tab(self._result_tabs[0])

    def reset_panel(self) -> bool:
        """Remet le panneau à neuf quand on le referme : les résultats sont déjà enregistrés dans l'onglet
        « Résultats » de la session, et rouvrir le panneau doit offrir une page blanche prête pour un nouveau
        calcul. Renvoie False si un calcul tourne — dans ce cas on ne touche à rien."""
        if self.thread and self.thread.isRunning():
            return False
        self.clear_3d()
        self.reset_results()
        self.show_result_tabs(False)
        self.logbox.clear()
        return True

    def clear_3d(self):
        """Enlève de la vue 3D TOUT ce que ce panneau y a posé : lobes d'orbitales, lobes de Fukui, carte
        ESP, densité, et les étiquettes de charges écrites sur les atomes.

        Fermer un panneau doit tout emporter avec lui. Sinon des lobes restent affichés sur une molécule
        qu'on est en train de redessiner, sans plus aucun panneau ouvert pour les enlever. Pour les revoir,
        on reprend le calcul dans l'onglet « Résultats ».
        """
        try:
            v = self.get_view()
        except Exception:
            return
        if v is None:
            return
        v.set_meshes([])
        if hasattr(v, "set_esp_scale"):
            v.set_esp_scale(None)
        if hasattr(v, "set_esp_labels"):
            v.set_esp_labels([])
        if hasattr(v, "set_points"):
            v.set_points([])
        self._esp_shown = False
        self._fukui_shown = False
        m = self.get_mol()
        if m is not None and any(a.note for a in m.atoms):
            for a in m.atoms:
                a.note, a.note_color = "", None
            m.changed("geom")

    def reset_results(self):
        """Vide les résultats affichés : appelé au changement de session (chaque session est indépendante)."""
        self.b_lobes.setEnabled(False)
        self.orb_info.setText("Lance un calcul (xtb « Orbitales », ou n'importe quel niveau PySCF) : les orbitales "
                              "apparaissent ici et les lobes se dessinent en 3D.")
        self.vibs, self.md, self.charges, self.fukui, self.scan_frames = [], None, {}, {}, []
        self.result = {}
        self._esp_shown = False          # carte ESP posée sur la vue 3D
        self._fukui_shown = False        # lobes de Fukui posés sur la vue 3D
        self._qtaim = None               # dernier résultat d'analyse topologique
        if hasattr(self, "cp_table"):
            self.cp_table.setRowCount(0)
        if hasattr(self, "chk_cp"):
            self.chk_cp.setChecked(False)
        self.spec.set_vibs([])
        self.modes.clear()
        self.orb_list.clear()
        self.ch_type.clear()
        self.scan_plot.set_data([], [])
        if hasattr(self, "scan_cfg_widgets"):
            self._show_scan_config(True)
        if hasattr(self, "b_cfg_again"):
            self._show_calc_config(True)
        self.logbox.clear()
        self.lbl.setText("")
        self.ir_info.setText("Aucune fréquence calculée.")
        self.ir_info.setStyleSheet("")
        self.b_follow.setEnabled(False)
        self.tabs.setTabText(self._ir_tab, "IR")
        self._last = {}

    # ------------------------------------------------------------ menus
    def _refresh_buttons(self):
        """Met à jour ce qui dépend du moteur : solvatation, et étiquette du bouton de lancement."""
        eng = self.setup.engine()
        sm = QMenu(self)
        if eng == "xtb":
            sm.addAction("Phase gaz (xtb n'a pas de modèle « air »)").triggered.connect(lambda: self._set_solvent("", ""))
            sub = sm.addMenu("ALPB (xtb)")
            for s in xtb.ALPB_SOLVENTS:
                sub.addAction(s).triggered.connect(lambda _=False, ss=s: self._set_solvent("ALPB", ss))
        else:
            for model in pyscfrun.PCM_MODELS:
                sub = sm.addMenu(model)
                for fr in pyscfrun.SOLVENTS:
                    eps = pyscfrun.eps_of(fr)
                    a = sub.addAction(f"{_tr(fr)}   (ε = {eps:g})")
                    a.triggered.connect(lambda _=False, m=model, s=fr: self._set_solvent(m, s))
            sm.addSeparator()
            gz = sm.addAction("Phase gaz (le vide n'est pas un défaut : préfère « Air »)")
            gz.triggered.connect(lambda: self._set_solvent("", ""))
        self.b_solv.setMenu(sm)
        mod, sol = self.solvent
        if eng == "xtb" and mod not in ("", "ALPB"):
            self.solvent = ("", "")
        if eng == "pyscf" and mod == "ALPB":
            self.solvent = ("C-PCM", pyscfrun.DEFAULT_SOLVENT)
        mod, sol = self.solvent
        if mod and eng == "pyscf":
            self.b_solv.setText(f"{_tr('Milieu :')} {mod} · {_tr(sol)} "
                                f"(ε = {pyscfrun.eps_of(sol):g})")
        else:
            self.b_solv.setText("Solvatation : " + (f"{mod} · {sol}" if mod else "phase gaz"))
        self.task = self.setup.task()
        self.b_run.setToolTip(_tr("Lancer : %s — %s") % (self.setup.slug(), self.task))

    def _set_solvent(self, m, s):
        self.solvent = (m, s)
        self._refresh_buttons()

    def _extras(self):
        d = ExtrasDialog(self, self.extra, self.get_mol)
        if d.exec():
            self.extra = d.values()
            if getattr(d, "scan_asked", False):
                self.begin_scan_pick()           # « Extras → Scan relaxé » enchaîne sur la désignation des atomes

    # ------------------------------------------------------------ lancement
    def _snapshot(self):
        m = self.get_mol()
        if not m.atoms:
            QMessageBox.information(self, "Calcul", "La molécule est vide.")
            return None
        if m.no_h:
            edit.add_all_h(m)
            m.changed("topo")
        els = [a.el for a in m.atoms]
        coords = m.coords().copy()
        bonds = [(b.a, b.b) for b in m.bonds]
        charge = self.extra["charge"] if self.extra["charge"] else sum(a.charge for a in m.atoms)
        if not self._check_multiplicity(m, els, charge):
            return None
        return m, els, coords, bonds, charge

    def _check_multiplicity(self, m, els, charge) -> bool:
        """Refuse une multiplicité impossible AVANT de lancer un moteur, et propose la bonne.

        Sans ce contrôle, xtb s'arrête sur « ERROR STOP / abnormal termination » avec une trace d'adresses
        mémoire illisible : c'est ce qui arrivait en optimisant les molécules de l'air (199 électrons, donc un
        nombre impair, avec une multiplicité 1 qui suppose zéro électron célibataire).
        """
        ne = spin.n_electrons(els, charge)
        mult = max(1, int(self.extra["mult"]))
        if (mult - 1) % 2 == ne % 2:
            return True
        s = spin.from_molecule(m, charge)
        prop = s.mult if (s.mult - 1) % 2 == ne % 2 else (2 if ne % 2 else 1)
        r = QMessageBox.question(
            self, "Multiplicité impossible",
            _tr("Le système a <b>%d électrons</b> (nombre %s) et la multiplicité demandée est <b>%d</b>, qui suppose "
            "%d électron(s) célibataire(s) : c'est arithmétiquement impossible, et le moteur s'arrêterait sur une "
            "erreur fatale.<br><br><b>Multiplicité proposée : %d</b><br><small>%s</small><br><br>Corriger et "
            "lancer le calcul ?") % (ne, "impair" if ne % 2 else "pair", mult, mult - 1, prop, s.reason),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if r != QMessageBox.Yes:
            return False
        self.extra["mult"] = prop
        self.mult.setValue(prop)
        self.mult_note.setText(("⚠ " if not s.sure else "✔ ") + s.reason)
        self.lbl.setText(_tr("Multiplicité corrigée à %d avant le lancement.") % prop)
        return True

    # ------------------------------------------------------------ passerelle vers l'ancien modèle
    #
    # Le reste du panneau (scan, criblage, codes de reproductibilité, enchaînements) raisonne encore en
    # « niveau » au sens de LEVELS : un couple tout fait. La configuration, elle, est maintenant un couple
    # libre. Plutôt que de réécrire tous ces appels, on traduit ici, en un seul endroit.
    XTB_PAYLOAD = {"gfnff": "--gfnff", "gfn1": "--gfn 1", "gfn2": "--gfn 2"}

    def _level_tuple(self):
        """(moteur, nom affiché, charge utile, étoiles, note) — équivalent d'une entrée de LEVELS."""
        f = self.setup.functional()
        if f is None:
            return ("pyscf", "B3LYP-D3BJ/def2-SVP", 2, 3, "")
        if f.engine == "xtb":
            return ("xtb", f.name, self.XTB_PAYLOAD.get(f.key, "--gfn 2"), f.cost, f.note)
        return ("pyscf", self.setup.slug(), self._nearest_level_index(), f.cost, f.note)

    def _nearest_level_index(self) -> int:
        """Index du couple tout fait le plus proche, pour les appels qui en réclament encore un."""
        f = self.setup.functional()
        want_b = self.setup.basis_key()
        best, score = 3, -1
        for i, (_n, m, b, _s, _d3, _nt) in enumerate(pyscfrun.PYSCF_LEVELS):
            sc = (2 if f is not None and m == f.key else 0) + (1 if b == want_b else 0)
            if sc > score:
                best, score = i, sc
        return best

    def _xtb_settings(self, charge, coords) -> xtb.XtbSettings:
        eng, name, payload, st, note = self._level_tuple()
        e = self.extra
        s = xtb.XtbSettings(level=payload if eng == "xtb" else "--gfn 2", solvent=self.solvent[1] if self.solvent[0] == "ALPB" else "",
                            charge=charge, multiplicity=e["mult"], cores=e["cores"], tight=e["tight"], maxiter=e["maxiter"])
        try:
            s.constraints = parse_constraints(e["cons"], coords)
        except Exception:
            QMessageBox.warning(self, "Contraintes", "Format attendu : i-j=d (par ligne).")
        return s

    def _pyscf_settings(self, charge, coords) -> pyscfrun.PyscfSettings:
        eng, name, payload, st, note = self._level_tuple()
        e = self.extra
        f = self.setup.functional()
        mods = self.setup.modifiers()
        p = pyscfrun.PyscfSettings(level_index=payload, task=self.task,
                                   method=(f.key if f and f.engine == "pyscf" else ""),
                                   basis=self.setup.basis_key(), d3=self.setup.d3(),
                                   level_name=self.setup.slug(),
                                   want=sorted(self.setup.selected),
                                   tightscf=mods["tightscf"], tightopt=mods["tightopt"],
                                   finegrid=mods["finegrid"],
                                   pcm_model=self.solvent[0] if self.solvent[0] in pyscfrun.PCM_MODELS else "",
                                   solvent=self.solvent[1] or pyscfrun.DEFAULT_SOLVENT, charge=charge,
                                   multiplicity=max(1, e["mult"]), threads=e["cores"], memory_gb=e["mem"],
                                   maxiter=e["maxiter"],
                                   esp_grid=int(self.esp_grid.value()) if hasattr(self, "esp_grid") else 64,
                                   fukui_grid=int(self.fk_grid.value()) if hasattr(self, "fk_grid") else 56)
        try:
            p.constraints = [(i, j) for i, j, d in parse_constraints(e["cons"], coords)]
        except Exception:
            pass
        return p

    # ------------------------------------------------------------ codes de calcul (reproductibilité)
    def _level_slug(self) -> str:
        eng, name, payload, st, note = self._level_tuple()
        if eng == "xtb":
            return repro.XTB_SLUG.get(payload, "gfn2")
        # Le nom vient du couple RÉELLEMENT choisi, pas du couple tout fait le plus proche : sans cela le
        # compte rendu annoncerait « B3LYP/def2-TZVP » pour un calcul lancé en M06-2X/cc-pVTZ.
        return self.setup.slug()

    def build_code(self, els, coords, charge, scan=None) -> str:
        eng = self._level_tuple()[0]
        e = self.extra
        solv = ""
        if self.solvent[0] == "ALPB" and eng == "xtb":
            solv = "ALPB:" + self.solvent[1]
        elif self.solvent[0] in pyscfrun.PCM_MODELS and eng == "pyscf":
            solv = f"PCM:{self.solvent[0]}:{self.solvent[1]}"
        try:
            cons = parse_constraints(e["cons"], np.asarray(coords))
        except Exception:
            cons = []
        p = {"engine": eng.upper(), "level": self._level_slug(), "task": "scan" if scan else self.task, "solvent": solv,
             "charge": charge, "mult": e["mult"], "tight": e["tight"], "maxiter": e["maxiter"], "preopt": e["preopt"],
             "cons": cons, "scan": scan, "xyz": repro.xyz_hash(els, coords)}
        if eng == "xtb" and self.task == "free" and not scan:
            p["args"] = e["free_args"]
        return repro.encode(p)

    def apply_code(self, code: str) -> Dict:
        """Règle le panneau comme le code l'indique (niveau, mot-clé, solvant, extras). Renvoie le code décodé."""
        p = repro.decode(code)
        eng = p["engine"].lower()
        idx = None
        for i, (e, name, payload, st, note) in enumerate(LEVELS):
            if e != eng:
                continue
            if eng == "xtb" and repro.XTB_SLUG.get(payload) == p["level"]:
                idx = i
            if eng == "pyscf" and pyscfrun.level_slug(payload) == p["level"]:
                idx = i
        if idx is None:
            raise ValueError(_tr("Niveau « %s » inconnu pour %s") % (p["level"], p["engine"]))
        self.level = idx
        # La configuration visible doit refléter le code appliqué, sinon l'écran annonce un niveau et le
        # calcul en lance un autre.
        #
        # Il y avait ici un dépaquetage en six noms de « ("xtb",) + LEVELS[idx][1:] ». Or une entrée
        # de LEVELS compte CINQ champs — c'est d'ailleurs ainsi qu'elle est lue dix lignes plus haut :
        # « for i, (e, name, payload, st, note) in enumerate(LEVELS) ». Appliquer un code xtb levait
        # donc « not enough values to unpack (expected 6, got 5) », c'est-à-dire que l'onglet
        # Reproducibility ne fonctionnait pour aucun code xtb — le moteur le plus utilisé. Aucune des
        # six variables n'était lue ensuite : la ligne ne calculait rien et ne faisait que planter.
        # Ce qui suit lit LEVELS[idx] directement.
        if LEVELS[idx][0] == "xtb":
            key = {"--gfnff": "gfnff", "--gfn 1": "gfn1", "--gfn 2": "gfn2"}.get(LEVELS[idx][2], "gfn2")
            self.setup.set_state(functional=key)
        else:
            _nm, meth, bas, _st, _d3, _no = pyscfrun.level(LEVELS[idx][2])
            self.setup.set_state(functional=meth, basis=bas)
        # LA TÂCHE EST POSÉE DANS LES RÉGLAGES, PAS SEULEMENT SUR LE PANNEAU.
        #
        # `self.task` est dérivé des mots-clés cochés : la première resynchronisation le recalcule à
        # partir d'eux. L'affecter ici ne tenait donc pas — un code « OPTFREQ » repartait en simple
        # « opt », sans erreur affichée, c'est-à-dire sans que rien ne le signale. On coche les
        # mots-clés qui PRODUISENT la tâche ; l'affectation directe ne reste que pour un scan, qui
        # n'est pas un mot-clé mais un mode de lancement.
        voulue = "opt" if p["task"] == "scan" else p["task"]
        mots = C.keywords_for_task(voulue)
        if mots is None:
            raise ValueError(_tr("Tâche « %s » inconnue dans ce code de calcul.") % voulue)
        self.setup.set_state(keywords=mots)
        self.task = voulue
        s = p["solvent"].split(":")
        self.solvent = (s[0], s[1]) if s[0] == "ALPB" else ((s[1], s[2]) if s[0] == "PCM" and len(s) >= 3 else ("", ""))
        e = self.extra
        e.update({"charge": p["charge"], "mult": p["mult"], "tight": p["tight"], "maxiter": p["maxiter"], "preopt": p["preopt"],
                  "cons": "\n".join(f"{i + 1}-{j + 1}={d:.3f}" for i, j, d in p["cons"])})
        if p["args"]:
            e["free_args"] = p["args"]
        if p["scan"]:
            self.scan_d.setValue(p["scan"]["d1"])
            self.scan_n.setValue(p["scan"]["n"])
            self.scan_freq.setChecked(p["scan"].get("freq", False))
        self._refresh_buttons()
        return p

    def show_code(self):
        snap = self._snapshot()
        if not snap:
            return
        m, els, coords, bonds, charge = snap
        code = self.build_code(els, coords, charge)
        d = QDialog(self)
        d.setWindowTitle("Code de calcul")
        v = QVBoxLayout(d)
        v.addWidget(QLabel("Ce code + le xyz suffisent pour relancer exactement ce calcul (onglet Reproducibility) :"))
        box = QPlainTextEdit(code)
        box.setMaximumHeight(90)
        box.setReadOnly(True)
        v.addWidget(box)
        b = QPushButton("Copier")
        b.clicked.connect(lambda: QApplication.clipboard().setText(code))
        v.addWidget(b)
        d.resize(620, 220)
        d.exec()

    def _need_engine(self, eng: str) -> bool:
        ok = manager.status().get(eng, False)
        if not ok:
            QMessageBox.information(
                self, "Moteurs de calcul",
                _tr("%s est absent de cette installation.\nInfo → Moteurs → Vérifier pour le "
                    "détail des composants embarqués.") % eng)
        return ok

    def run_current(self):
        if not self._need_engine(self._level_tuple()[0]):
            return
        snap = self._snapshot()
        if not snap:
            return
        m, els, coords, bonds, charge = snap
        eng, name, payload, st, note = self._level_tuple()
        if eng == "pyscf" and self.task == "nmr":
            self.run_qm_nmr(m, els, coords, bonds, charge)
            return
        label = f"{eng}_{self.task}"
        if eng == "xtb":
            s = self._xtb_settings(charge, coords)
            pre = self.extra["preopt"]
            # ---- TRADUCTION DES MOTS-CLÉS VERS CE QUE xtb SAIT FAIRE.
            #
            # Les mots-clés cochés produisent un ensemble de tâches plus riche que celui d'origine
            # (« optfreq », « props », « fukui_opt »…), alors que cette table n'en connaissait que six :
            # toute combinaison nouvelle sortait en KeyError, c'est-à-dire en plantage, sans rien dire.
            # « Opt + Freq » est d'ailleurs une seule commande pour xtb — `--ohess` optimise puis calcule
            # la hessienne —, donc la traduction est directe.
            table = {
                "sp": lambda c: _xtb_sp(c, s),
                "props": lambda c: _xtb_sp(c, s),
                "opt": lambda c: tasks.xtb_opt(c, s),
                "freq": lambda c: tasks.xtb_freq(c, s),
                "optfreq": lambda c: tasks.xtb_freq(c, s),          # --ohess : optimisation + hessienne
                "orb": lambda c: tasks.xtb_orbitals(c, s, pre),
                "fukui": lambda c: tasks.xtb_fukui(c, s, pre),
                "fukui_opt": lambda c: tasks.xtb_fukui(c, s, True),
                "free": lambda c: tasks.xtb_free(c, s, self.extra["free_args"], self.extra["free_inp"]),
                # ESP et OptTS en semi-empirique : ils demandaient PySCF jusqu'ici. L'ESP passe par
                # la fonction d'onde Molden et une convolution de Fourier ; l'OptTS par geomeTRIC,
                # déjà embarqué, que xtb ne savait pas faire parler.
                "esp": lambda c: tasks.xtb_esp(c, s, pre,
                                               n_pot=int(getattr(self, "esp_grid", None).value()
                                                         if hasattr(self, "esp_grid") else 64)),
                "esp_optfreq": lambda c: tasks.xtb_esp_freq(
                    c, s, n_pot=int(getattr(self, "esp_grid", None).value()
                                    if hasattr(self, "esp_grid") else 64)),
                "esp_opt": lambda c: tasks.xtb_esp(c, s, True,
                                                   n_pot=int(getattr(self, "esp_grid", None).value()
                                                             if hasattr(self, "esp_grid") else 64)),
                "optts": lambda c: tasks.xtb_optts(c, s),
                "optts_freq": lambda c: tasks.xtb_optts(c, s, verifier=True),
                # Chemins de réaction : la bande élastique part du couple réactif/produit, l'IRC
                # d'un col déjà trouvé. Les deux rendent leur résultat sous la forme d'un scan.
                "neb": lambda c: tasks.xtb_neb(c, s, produit_neb, n_images=int(n_img_neb)),
                "irc": lambda c: tasks.xtb_irc(c, s, direction="both"),
            }
            # LE PRODUIT EST DEMANDÉ AVANT DE LANCER, pas pendant.
            #
            # Une bande élastique sans produit n'a pas de sens, et s'en apercevoir après coup
            # gâcherait le calcul. On le demande donc ici, et on renonce proprement s'il manque.
            produit_neb, n_img_neb = None, 11
            if self.task == "neb":
                produit_neb = self._demander_produit(len(els))
                if produit_neb is None:
                    return
                n_img_neb = int(getattr(self, "neb_images", None).value()
                                if hasattr(self, "neb_images") else 11)
            fn = table.get(self.task)
            if fn is None:
                QMessageBox.information(
                    self, _tr("Niveau semi-empirique"),
                    _tr("xtb ne sait pas faire « %s ». Il optimise, calcule des fréquences, des "
                    "orbitales, des indices de Fukui, une carte ESP et une recherche d'état de "
                    "transition ; la RMN et la TDDFT demandent une fonctionnelle PySCF.")
                    % self.task)
                return
            params = {"engine": "xtb", "level": payload, "solvent": s.solvent, "task": self.task, "charge": charge,
                      "tight": s.tight, "maxiter": s.maxiter, "cores": s.cores}
        else:
            p = self._pyscf_settings(charge, coords)
            fn = lambda c: tasks.pyscf_task(c, p)
            params = {"engine": "pyscf", "level": name, "solvent": list(self.solvent), "task": self.task,
                      "charge": charge, "mult": p.multiplicity, "maxiter": p.maxiter, "threads": p.threads}
        params["code"] = self.build_code(els, coords, charge)
        self._start(fn, label, params, els, coords, bonds, params["code"])

    #: configuration du scan choisie dans la fenêtre « Type de scan… »
    scan_cfg: dict = {"mode": "simple"}

    def _replier_journal(self):
        """Replie la console une fois le scan fini, pour laisser la place à la courbe.

        Pendant le calcul, le journal est ce qu'on regarde. Une fois fini, c'est la courbe — et le
        journal lui prenait le tiers de la hauteur pour afficher des lignes déjà lues. Il n'est pas
        perdu : la poignée le ramène d'un geste, et rien n'y est effacé.
        """
        s = getattr(self, "split", None)
        if s is None or s.count() < 3:
            return
        tailles = s.sizes()
        if tailles[2] <= 0:
            return                               # déjà replié : on ne touche à rien
        self._journal_avant = list(tailles)
        h = sum(tailles)
        s.setSizes([tailles[0], h - tailles[0], 0])

    def _deplier_journal(self):
        """Ramène la console à la hauteur qu'elle avait avant le repli."""
        s = getattr(self, "split", None)
        avant = getattr(self, "_journal_avant", None)
        if s is None or not avant or s.count() < 3:
            return
        s.setSizes(avant)

    def _show_scan_config(self, on: bool, en_cours: bool = True):
        """Replie ou déplie les réglages du scan (type, distances, images).

        Déplier la configuration veut dire qu'on prépare un nouveau scan : l'avancement et le journal du
        précédent n'ont plus lieu d'être et laissent la place aux réglages.

        `en_cours` dit si un calcul tourne. La zone d'avancement — barre et journal — ne se montre
        que dans ce cas. Elle restait affichée APRÈS la fin, ce qui faisait deux défauts d'un coup :
        le journal se lisait en double, puisque celui du bas est là aussi, et ses cent douze pixels
        étaient pris sur la courbe, de sorte que le résultat du scan — la seule chose qu'on regarde
        une fois le calcul fini — se retrouvait à l'étroit ou hors champ. Le journal n'est pas perdu
        pour autant : celui du bas garde tout, et « Modifier la configuration » ramène la zone.
        """
        if on:
            self._proposer_xtb_pour_le_scan()
            self._deplier_journal()              # on prépare un calcul : le journal reprend sa place
            # Et la place, comme pour la configuration du calcul ordinaire : on prépare un scan.
            if getattr(self, "_results_room", False):
                self._give_room_to_results(force=True, pour_configuration=True)
            # ET ON REMONTE EN HAUT DE LA PAGE.
            #
            # Les réglages reparaissaient au-dessus du bouton de lancement, mais la page restait
            # défilée là où elle était : on retombait sur un bas de page vide, avec le bouton
            # « Lancer » seul, et il fallait deviner qu'il fallait remonter.
            barre = getattr(self, "_scan_scroll", None)
            if barre is not None:
                from PySide6.QtCore import QTimer
                QTimer.singleShot(0, lambda: barre.verticalScrollBar().setValue(0))
        if hasattr(self, "scan_run"):
            self.scan_run.setVisible((not on) and bool(en_cours))
        if hasattr(self, "scan_avancement"):
            self.scan_avancement.setVisible((not on) and bool(en_cours))
        # LE JOURNAL DU BAS SE REPLIE PENDANT ET APRÈS LE SCAN.
        #
        # Pendant : l'onglet Scan a le sien, et les deux ensemble donnaient le même texte deux fois.
        # Après : on regarde la courbe, pas le journal, et ses deux cents pixels lui manquaient.
        # Le journal n'est pas perdu — il a tout reçu, et il suffit de tirer la poignée du bas pour
        # le rouvrir.
        if getattr(self, "_logw", None) is not None and not on:
            # On MASQUE seulement, on n'impose jamais l'affichage : c'est `_give_room_to_results`
            # qui décide quand la zone du bas revient. Forcer son retour ici la faisait réapparaître
            # au moment où l'on reprépare un scan, c'est-à-dire quand elle gêne le plus.
            self._logw.setVisible(False)
        for w in getattr(self, "scan_cfg_widgets", []):
            w.setVisible(bool(on) and (w is not self.scan_legs[1]["box"]
                                       or getattr(self, "scan_mode", "simple") in ("grid", "seq")))
        for b in self.scan_mode_btns.values():
            b.setVisible(bool(on))
        self.b_pick.setVisible(bool(on))
        self.b_cancel_pick.setVisible(bool(on))
        self.b_scan.setVisible(bool(on))
        self.b_scan_again.setVisible(not on)
        # ON FORCE LE RECALCUL DU CALQUE, ET CE N'EST PAS UNE PRÉCAUTION.
        #
        # Masquer un widget suffit d'ordinaire à le retirer du calcul des tailles. Pas ici :
        # mesure faite, la rangée des réglages — deux boîtes de couple, une case, une étiquette
        # — gardait exactement 207 pixels alors que tout son contenu était caché, et ne tombait
        # à zéro qu'après `invalidate()` puis `activate()` explicites. La page étant dans une
        # zone défilante, Qt ne repropage pas de lui-même l'invalidation jusqu'au calque
        # intérieur.
        #
        # Ces 207 pixels sont la bande vide que l'utilisateur voit au-dessus du graphe une fois
        # le scan terminé : de la place réservée à des réglages qui ne sont plus là, prise sur
        # le résultat qu'on est venu regarder.
        page = getattr(self, "_scan_scroll", None)
        page = page.widget() if page is not None else None
        if page is not None and page.layout() is not None:
            page.layout().invalidate()
            page.layout().activate()
            page.adjustSize()
        # ET REPLIER REND LA PLACE AU RÉSULTAT, symétriquement du dépliage.
        #
        # Déplier puis replier laissait le bandeau à la hauteur donnée aux réglages : la courbe se
        # retrouvait plus à l'étroit APRÈS un aller-retour qu'avant, ce qui n'a aucun sens. Un
        # repli libère de la place ; elle doit être rendue à ce qu'on regarde.
        if not on and getattr(self, "_results_room", False):
            self._repartager(pour_lecture=bool(getattr(self, "scan_frames", None)))

    _level_sync = False

    def _proposer_xtb_pour_le_scan(self):
        """Propose GFN2-xTB la première fois qu'on ouvre les réglages d'un scan.

        POURQUOI CHANGER LE DÉFAUT ICI, ET ICI SEULEMENT. Le défaut du logiciel est B3LYP-D3 avec
        une base def2 : c'est le bon choix pour UN point, et le mauvais pour un scan, qui en
        enchaîne des dizaines — une grille de 30 × 12 fait 360 optimisations complètes. Le niveau
        semi-empirique donne le même profil pour une fraction du coût, et c'est ce qu'on veut en
        explorant une surface. On ne touche pas au défaut général, qui sert ailleurs.

        PROPOSÉ, PAS IMPOSÉ : une seule fois par session, et jamais par-dessus un choix fait à la
        main. Le chercheur décide, le logiciel suit.
        """
        if getattr(self, "_xtb_propose_au_scan", False):
            return
        self._xtb_propose_au_scan = True
        try:
            f = self.setup.functional()
            if f is not None and f.engine == "xtb":
                return                      # déjà sur un niveau semi-empirique : rien à proposer
            self.setup.set_state(functional="gfn2")
        except Exception:
            pass

    def _scan_level_to_setup(self):
        """Le niveau choisi dans l'onglet Scan devient celui de la configuration."""
        if self._level_sync:
            return
        self._level_sync = True
        try:
            self.setup.set_state(functional=self.scan_fn.currentData(Qt.UserRole) or "",
                                 basis=self.scan_bs.currentData(Qt.UserRole) or "")
        finally:
            self._level_sync = False
        self._refresh_scan_cost()

    def _setup_level_to_scan(self):
        """…et réciproquement. Le drapeau empêche les deux de se renvoyer la balle sans fin."""
        if self._level_sync:
            return
        self._level_sync = True
        try:
            fn = self.setup.functional()
            if fn is not None:
                k = self.scan_fn.findData(fn.key)
                if k >= 0:
                    self.scan_fn.setCurrentIndex(k)
            k = self.scan_bs.findData(self.setup.basis_key())
            if k >= 0:
                self.scan_bs.setCurrentIndex(k)
            self.scan_bs.setEnabled(self.setup.engine() == "pyscf")
        finally:
            self._level_sync = False

    def _preset_leg(self, k: int, d_now: float, sequel: bool = False):
        """Remplit un bloc de distances, sans écraser un réglage déjà fait.

        `sequel` : la valeur mesurée ne sert que de repère, car cette étape ne commencera pas sur la
        géométrie actuelle mais sur celle où la première se sera arrêtée. On la laisse, mais on le dit.
        """
        leg = self.scan_legs[k]
        if leg.get("auto_for") == round(d_now, 3):
            return
        # ON N'ÉCRASE PAS CE QUI A ÉTÉ TAPÉ. Le remplissage automatique rend service tant que les
        # champs sont au réglage par défaut : il évite de mesurer la distance à la main. Mais il
        # s'appliquait aussi par-dessus des valeurs choisies, et à chaque nouvelle mesure : on
        # demandait un balayage de 4,8 à 1,4 Å, et c'est un balayage de 2,5 à 4,0 qui partait. Un
        # champ que l'utilisateur a touché lui appartient.
        for cle, valeur in (("from", round(d_now, 3)), ("to", round(d_now + 1.5, 3))):
            sp = leg[cle]
            ecrit = leg.get("auto_" + cle)
            touche = ecrit is not None and abs(sp.value() - ecrit) > 1e-6
            if touche or leg.get("fige_" + cle):
                leg["fige_" + cle] = True       # définitivement : il a choisi
                continue
            sp.blockSignals(True)
            sp.setValue(valeur)
            sp.blockSignals(False)
            leg["auto_" + cle] = valeur
        leg["auto_for"] = round(d_now, 3)
        self._refresh_scan_cost()
        note = leg.get("note")
        if note is not None:
            note.setText(
                _tr("<span style='color:#C77A14'>Départ indicatif : cette étape reprend la géométrie "
                "obtenue à la FIN de la première, où cette distance aura changé. La valeur réelle sera "
                "relevée à ce moment-là et le graphe partira de là.</span>") if sequel else "")
        self._refresh_scan_cost()

    def _set_scan_mode(self, key: str):
        """Change le type de scan sans rien ouvrir, et met à jour ce qui en dépend."""
        self.scan_mode = key
        self.scan_cfg = dict(self.scan_cfg or {}, mode=key)
        for k, b in self.scan_mode_btns.items():
            b.setChecked(k == key)
        two = key in ("grid", "seq")
        self.scan_legs[1]["box"].setVisible(two)
        self._appliquer_depart_rouge(key)
        # « UN SEUL GRAPHE » NE VEUT RIEN DIRE AVEC UNE SEULE SÉRIE.
        #
        # Il n'y a que le mode enchaîné qui produise deux séries à mettre bout à bout : en 1D il
        # n'y en a qu'une, et en grille le résultat est une surface, pas des courbes. Laisser la
        # case partout invitait à cliquer sur un réglage sans effet.
        if hasattr(self, "chk_fusion"):
            self.chk_fusion.setVisible(key == "seq")
        self._refresh_scan_cost()

    def _appliquer_depart_rouge(self, mode: str) -> None:
        """Montre le départ saisissable en grille, la mention de continuité en séquentiel."""
        champ = getattr(self, "_depart_rouge", None)
        note = getattr(self, "_depart_rouge_note", None)
        if champ is None or note is None:
            return
        libre = (mode == "grid")
        champ.setVisible(libre)
        note.setVisible(not libre)
        for etiquette, visible in ((_etiquette_de(champ), libre), (_etiquette_de(note), not libre)):
            if etiquette is not None:
                etiquette.setVisible(visible)

    def _avis_distances(self):
        """Prévient quand une distance demandée sort de ce que les deux atomes peuvent tenir.

        LE CHERCHEUR DÉCIDE, LE LOGICIEL PRÉVIENT. On n'interdit rien : comprimer une liaison bien
        au-delà du raisonnable est parfois exactement ce qu'on veut voir. Mais il faut savoir ce
        qu'on demande, car la contrainte est un rappel élastique et non une tenaille : ou bien elle
        tient, et l'énergie monte à des milliers de kcal/mol qui écrasent tout le profil ; ou bien
        elle cède, et la courbe est tracée sous des abscisses qui ne sont pas celles qu'on a
        choisies. Les deux se sont produits, et rien ne le disait avant le lancement.
        """
        try:
            from lilian.chem.elements import COV
            mol = self.get_mol() if callable(getattr(self, "get_mol", None)) else None
            pa, pb = getattr(self, "scan_pair", (None, None))
            if mol is None or pa is None or pb is None:
                return ""
            atomes = getattr(mol, "atoms", [])
            if not (0 <= pa < len(atomes) and 0 <= pb < len(atomes)):
                return ""
            normale = COV.get(atomes[pa].el, 0.8) + COV.get(atomes[pb].el, 0.8)
            bornes = []
            for leg in getattr(self, "scan_legs", []):
                if leg.get("box") is None or not leg["box"].isVisibleTo(self):
                    continue
                for cle in ("from", "to"):
                    champ = leg.get(cle)
                    # La branche rouge n'a pas de départ saisi : il vient de la branche bleue.
                    if champ is None or not champ.isVisibleTo(self):
                        continue
                    try:
                        bornes.append(float(champ.value()))
                    except Exception:
                        pass
            if not bornes:
                return ""
            serre = min(bornes)
            # 70 % de la liaison normale : à ce point la répulsion domine déjà franchement, et
            # c'est le seuil qui attrape une demande à 1,0 Å sur une liaison C–C de 1,52 Å.
            if serre < 0.70 * normale:
                return (_tr("%.2f Å est très en deçà de la liaison %s–%s habituelle (%.2f Å) : "
                            "attends-toi à des énergies de plusieurs milliers de kcal/mol, ou à une "
                            "contrainte qui cède et une distance obtenue différente.")
                        % (serre, atomes[pa].el, atomes[pb].el, normale))
            large = max(bornes)
            if large > 4.0 * normale:
                return (_tr("%.2f Å est très au-delà de la liaison %s–%s habituelle (%.2f Å) : "
                            "les deux fragments seront dissociés sur une bonne partie du profil.")
                        % (large, atomes[pa].el, atomes[pb].el, normale))
            return ""
        except Exception:
            return ""

    def _refresh_scan_cost(self):
        """Nombre d'images annoncé en permanence : une grille coûte le PRODUIT des deux séries, deux
        étapes enchaînées leur SOMME. Confondre les deux fait lancer cent fois trop de calculs."""
        if not getattr(self, "scan_legs", None):
            return
        n1 = int(self.scan_legs[0]["n"].value())
        n2 = int(self.scan_legs[1]["n"].value())
        mode = getattr(self, "scan_mode", "simple")
        # CHAQUE MORCEAU EST TRADUIT AVANT D'ÊTRE ASSEMBLÉ.
        #
        # TROISIÈME FAÇON DE LAISSER PASSER DU FRANÇAIS, après le gabarit formaté trop tôt et le
        # texte qui ne traverse aucun traducteur : le texte assemblé. Posé d'un bloc, il ne
        # ressemble à aucune entrée de table — c'est une concaténation, et aucune table ne peut
        # contenir toutes les combinaisons. Le balayage ne le voit pas davantage, puisqu'il lit un
        # nom de variable et non un littéral. On traduit donc chaque morceau là où il est écrit.
        if mode == "simple":
            txt = _tr("%d optimisations sous contrainte.") % n1
        elif mode == "grid":
            txt = _tr("%d × %d = <b>%d</b> optimisations : le coût d'une grille est le PRODUIT des "
                      "deux séries.") % (n1, n2, n1 * n2)
        else:
            txt = _tr("%d + %d = <b>%d</b> optimisations : la SOMME des deux séries, et non leur "
                      "produit.") % (n1, n2, n1 + n2)
        n = n1 if mode == "simple" else (n1 * n2 if mode == "grid" else n1 + n2)
        if n > 150:
            txt += ("<br><span style='color:#C0392B'>"
                    + _tr("Au-delà d'une centaine d'images, prends un niveau semi-empirique : "
                          "chaque image est une optimisation complète.")
                    + "</span>")
        avis = self._avis_distances()
        if avis:
            txt += "<br><span style='color:#C0392B'>" + avis + "</span>"
        self.scan_cost.setText(txt)
        self.scan_cost.setTextFormat(Qt.RichText)

    def scan_targets(self):
        """Les deux séries de distances, telles que réglées dans l'onglet."""
        out = []
        for leg in self.scan_legs:
            a, b, n = leg["from"].value(), leg["to"].value(), max(2, int(leg["n"].value()))
            step = (b - a) / (n - 1)
            out.append([a + k * step for k in range(n)])
        return out

    def choose_scan(self):
        """Désignation des atomes. Le type de scan est déjà choisi dans l'onglet, au-dessus."""
        self.scan_cfg = dict(self.scan_cfg or {}, mode=getattr(self, "scan_mode", "simple"))
        self.begin_scan_pick(two_pairs=(self.scan_mode in ("grid", "seq")))

    def _onglet_change(self, index: int):
        """Amorce la désignation des atomes quand on vient sur l'onglet Scan.

        UN SIGNAL SURVIT AU PANNEAU QU'IL CONCERNE. `currentChanged` se déclenche encore pendant la
        destruction d'un panneau, et tout ce qu'on y touche peut déjà avoir disparu côté C++ : Qt
        lève alors « Internal C++ object already deleted » depuis l'intérieur du signal, ce qui fait
        tomber ce que l'application était en train de faire par ailleurs. On ne fait donc rien d'un
        panneau en train de disparaître.
        """
        # LA ZONE DE LANCEMENT DU CALCUL ORDINAIRE DISPARAÎT SUR L'ONGLET SCAN.
        #
        # Les deux coexistaient : en haut « ▶ Lancer » et « ■ Arrêter », qui lancent le calcul
        # quantique ORDINAIRE sur la molécule entière, et en bas « ▶ Lancer le scan relaxé ».
        # Deux boutons verts nommés « Lancer » dans la même fenêtre, dont un seul fait ce qu'on
        # est venu faire, et l'autre part pour un calcul long et sans rapport. C'est une faute
        # d'interface, pas une préférence : le bouton qui ne s'applique pas à la page affichée
        # ne doit pas y être. On masque, on ne désactive pas — un bouton grisé laisse croire
        # qu'il existe une condition à remplir pour s'en servir, alors qu'il n'a ici aucun sens.
        try:
            sur_le_scan = (index == self.SCAN_TAB)
            if getattr(self, "launch", None) is not None:
                avant = self.launch.isVisible()
                self.launch.setVisible(not sur_le_scan)
                # LE PARTAGE SE REFAIT QUAND LE CONTENU DU BANDEAU CHANGE, ET SEULEMENT ALORS.
                #
                # Masquer le bouton libère sa hauteur, mais le répartiteur garde la taille qu'il
                # avait donnée au bandeau : la place libérée restait vide au lieu de revenir au
                # résultat. Le refaire à CHAQUE changement d'onglet serait pire — cela effacerait
                # la séparation que l'utilisateur vient peut-être de déplacer à la main.
                if avant != (not sur_le_scan) and getattr(self, "_results_room", False):
                    self._repartager(pour_lecture=bool(getattr(self, "scan_frames", None)))
        except RuntimeError:
            return
        try:
            if index < 0 or index != self.SCAN_TAB:
                return
        except RuntimeError:
            return
        # GARDE DE RÉENTRANCE.
        #
        # `begin_scan_pick` bascule elle-même sur l'onglet, ce qui rappelle ce gestionnaire AVANT
        # qu'elle ait posé son drapeau : il relançait donc la désignation en mode un seul couple, et
        # un scan à deux coordonnées perdait son couple rouge en chemin.
        if getattr(self, "_scan_en_amorce", False) or getattr(self, "_scan_picking", False):
            return                       # déjà en cours : on ne réinitialise pas le choix en cours
        # UN RÉSULTAT AFFICHÉ N'EST PAS UNE PAGE VIERGE.
        #
        # Arriver sur l'onglet relançait la désignation des atomes, ce qui remplaçait le résumé du
        # scan — « 8 images, 1,50 → 2,20 Å, barrière ≈ … » — par l'invite de départ. En rouvrant un
        # résultat, on atterrissait donc sur la courbe accompagnée d'un texte disant de dessiner une
        # molécule, comme si rien n'avait été calculé.
        if getattr(self, "scan_frames", None):
            # ON VIENT LIRE UN RÉSULTAT, PAS EN PRÉPARER UN. Le partage « configuration » donnait
            # 58 % de la hauteur à des réglages repliés, et le reste — la courbe, les boutons
            # d'animation, le tableau — se retrouvait comprimé sous la fenêtre.
            self._repartager(pour_lecture=True)
            return
        try:
            m = self.get_mol() if callable(getattr(self, "get_mol", None)) else None
            if m is None or not m.atoms:
                self.scan_info.setText(
                    _tr("Dessine d'abord une molécule, puis reviens sur cet onglet."))
                return
            self.begin_scan_pick(two_pairs=False)
        except RuntimeError:
            return

    def begin_scan_pick(self, two_pairs: bool = False):
        """Demande explicitement de désigner les atomes du scan.

        L'outil de mesure de la vue 3D est activé : les atomes désignés sont cerclés de bleu et la distance
        s'affiche en direct, comme sur mobile. Le bouton de lancement ne s'active qu'une fois les deux atomes
        choisis — on ne peut donc plus lancer un scan « sur rien » et tomber sur un message d'erreur.
        """
        self._scan_en_amorce = True
        # LA ZONE RÉSULTATS DOIT ÊTRE VISIBLE : LA CONFIGURATION DU SCAN EST DEDANS.
        #
        # Cette zone reste masquée tant qu'aucun calcul n'a abouti, pour laisser toute la place à
        # la configuration. Mais l'onglet « Scan » en fait partie : sur une session neuve, demander
        # un scan relaxé sélectionnait un onglet à l'intérieur d'un widget masqué. Le panneau
        # s'ouvrait sur la configuration de calcul, la consigne « désigne deux atomes » n'était
        # affichée nulle part, et aucun scan ne pouvait être préparé — ce qu'il fallait comprendre
        # comme « cliquer sur scan ouvre l'onglet calcul ».
        self._give_room_to_results(force=True, pour_configuration=True)
        # LA CONFIGURATION REVIENT, PUISQU'ON PRÉPARE UN NOUVEAU SCAN.
        #
        # Après un scan, `_show_scan_config(False)` replie les réglages pour laisser la place à la
        # courbe — et seul le bouton « Modifier la configuration » les ramenait. Demander les deux
        # atomes depuis le menu DFT menait donc à un onglet où il n'y avait PLUS RIEN à régler :
        # la fenêtre du scan paraissait avoir disparu.
        if hasattr(self, "scan_cfg_widgets"):
            self._show_scan_config(True)
        # ON FORCE LA PAGE DU SCAN, et l'on dit quoi faire.
        #
        # Arriver sur la page du calcul après avoir demandé un scan relaxé laisse croire que la
        # commande n'a rien fait. Le changement d'onglet est donc forcé — c'est une demande
        # explicite de la personne — et l'instruction est écrite là où elle regarde.
        if self.SCAN_TAB >= 0:
            self._goto_tab(self.SCAN_TAB, force=True)
        view = self.get_view()
        view.measure_ids = []
        view.measure_ids2 = []
        view.measure_slot = 0
        self._two_pairs = bool(two_pairs)
        if hasattr(view, "set_tool"):
            view.set_tool("measure")
        else:
            view.tool = "measure"
        view.update()
        # L'ONGLET DU SCAN, cherché et non écrit en dur. Il valait 3, qui est « Charges / Fukui » : on
        # désignait les atomes d'un scan et l'écran basculait sur les charges.
        self._goto_tab(self.SCAN_TAB)
        self._scan_picking = True
        if two_pairs:
            self.scan_info.setText(
                "<b>Désigne d'abord les DEUX atomes du couple bleu</b> dans la vue 3D (première "
                "coordonnée). Dès qu'ils sont choisis, le couple ROUGE prend la suite automatiquement.")
        else:
            self.scan_info.setText("<b>Désigne deux atomes</b> dans la vue 3D : ceux dont la distance va "
                                   "varier. Ils se cerclent de bleu et la distance actuelle s'affiche ici.")
        self.scan_info.setTextFormat(Qt.RichText)
        self._scan_timer.start(200)
        self._scan_en_amorce = False
        self._refresh_scan_pick()

    def cancel_scan_pick(self):
        view = self.get_view()
        view.measure_ids = []
        view.measure_ids2 = []
        view.measure_slot = 0
        view.update()
        self._scan_picking = False
        self._scan_timer.stop()
        self.scan_info.setText("Sélection annulée. « Extras → Scan relaxé » pour recommencer.")
        self._refresh_scan_pick()

    def ouvrir_neb(self):
        """Ouvre la bande élastique dans SA PROPRE FENÊTRE, aussi grande que l'écran le permet.

        POURQUOI PAS UN ONGLET. Le NEB demande de comparer DEUX structures en trois dimensions,
        côte à côte : c'est le geste même du réglage. Dans un onglet du panneau de calcul, large
        d'un tiers d'écran, les deux vues tombaient à moins de deux cents pixels chacune — on n'y
        distinguait rien, et régler une géométrie y était impossible.
        """
        from lilian.ui.neb_window import FenetreNEB
        f = getattr(self, "_neb_fen", None)
        if f is None:
            f = FenetreNEB(lambda: (self.get_mol() if callable(getattr(self, "get_mol", None))
                                    else None), self.window())
            f.panneau.demande.connect(self._lancer_neb)
            self._neb_fen = f
            self.neb_panel = f.panneau
        f.show()
        f.raise_()
        f.activateWindow()
        return f

    def _lancer_neb(self, d: dict):
        """Lance la bande élastique décrite par la page NEB.

        Le panneau NEB ne lance rien lui-même : le fil d'exécution, le dossier de travail et le
        code de reproductibilité sont ici, et deux chemins de lancement finiraient par diverger.

        LE CODE COUVRE LES DEUX BOUTS. Un chemin dépend autant du produit que du réactif : un code
        qui n'empreinte que le départ désignerait le même calcul pour deux produits différents, et
        ne prouverait plus rien.
        """
        depart, arrivee = d["depart"], d["arrivee"]
        els = [a.el for a in depart.atoms]
        coords = np.array([[a.x, a.y, a.z] for a in depart.atoms], float)
        produit = np.array([[a.x, a.y, a.z] for a in arrivee.atoms], float)
        bonds = [(b.a, b.b) for b in depart.bonds]
        charge = int(self.extra.get("charge", 0))
        s = self._xtb_settings(charge, coords)
        s.level = {"gfn2": "--gfn 2", "gfn1": "--gfn 1", "gfnff": "--gfnff"}.get(
            str(d.get("methode", "gfn2")), "--gfn 2")
        decrit = {"neb": {"images": int(d["n_images"]), "maxcyc": int(d["maxcyc"]),
                          "ressort": float(d["ressort"]), "grimpante": bool(d["grimpante"]),
                          "produit": repro.xyz_hash(els, produit)}}
        code = self.build_code(els, coords, charge, scan=decrit)
        params = dict(decrit["neb"], task="neb", method=str(d.get("methode", "gfn2")))
        fn = (lambda c, _s=s, _p=produit, _d=d:
              tasks.xtb_neb(c, _s, _p, n_images=int(_d["n_images"]), maxcyc=int(_d["maxcyc"]),
                            ressort=float(_d["ressort"]), grimpante=bool(_d["grimpante"])))
        fen = getattr(self, "_neb_fen", None)
        if fen is not None:
            fen.panneau.vider_journal()
            fen.panneau.dire(_tr("Lancement de la bande élastique…"))
        self._start(fn, "NEB", params, els, coords, bonds, code)

    @property
    def SCAN_TAB(self) -> int:
        """Index de l'onglet Scan, CHERCHÉ et non codé en dur.

        Il valait 3 en dur. Or les onglets sont ajoutés dans l'ordre Résultats, IR, Orbitales,
        Charges/Fukui, ESP, Fukui 3D, QTAIM, Scan : l'index 3 est « Charges / Fukui ». Tout ce qui
        voulait aller au scan — l'ouverture, la désignation des atomes, le lancement, la fin du calcul —
        atterrissait donc sur les charges, et la protection censée garder l'utilisateur sur le scan
        protégeait l'onglet des charges. Un index écrit à la main se décale au premier onglet ajouté ;
        le widget, lui, reste le même.
        """
        w = getattr(self, "_scan_w", None)
        return self.tabs.indexOf(w) if w is not None else -1

    def _show_calc_config(self, on: bool):
        """Replie la configuration du calcul pendant et après le calcul.

        Une fois le calcul lancé, les deux listes, les onze pastilles de mots-clés et la ligne de
        disponibilité n'ont plus rien à dire : ils décrivent un réglage qui est déjà parti. Les garder à
        l'écran encombre la seule chose qu'on regarde alors, le résultat. Un bouton les ramène.
        """
        self.setup.setVisible(bool(on))
        self.b_solv.setVisible(bool(on))
        self.b_cfg_again.setVisible(not on)
        # RAMENER LES RÉGLAGES, C'EST AUSSI LEUR RAMENER LEUR PLACE.
        #
        # Le bandeau est réduit dès qu'on regarde un résultat : le rendre à nouveau visible sans
        # lui rendre sa hauteur le laissait à l'étroit dans une zone défilante de quelques
        # dizaines de pixels, et il fallait tirer la séparation à la main pour s'en servir. Le
        # bouton promet de ramener la configuration ; il doit la ramener utilisable.
        if on and getattr(self, "_results_room", False):
            self._give_room_to_results(force=True, pour_configuration=True)
        if not on:
            self.b_cfg_again.setText(_tr("Modifier la configuration  (%s · %s)")
                                     % (self.setup.slug(), self.task))

    def _goto_tab(self, idx: int, force: bool = False):
        """Change d'onglet, SAUF si l'utilisateur est en train de travailler sur le scan.

        `force` sert aux changements DEMANDÉS par la personne — le choix du genre de calcul. La
        protection ci-dessous existe pour que le programme ne l'éjecte pas de la page du scan ; la
        retourner contre un clic explicite l'y enfermerait.

        Le panneau basculait sur « Résultats » au lancement de chaque calcul et à chaque résultat reçu.
        Pendant un scan, cela veut dire qu'on est éjecté de l'onglet au moment précis où l'on règle les
        distances, puis une seconde fois quand le scan se termine — c'est-à-dire quand on veut justement
        regarder la courbe. Un changement d'onglet décidé par le programme doit céder devant ce que la
        personne est en train de faire.
        """
        if force or idx == self.SCAN_TAB:
            self.tabs.setCurrentIndex(idx)
            return
        if self.tabs.currentIndex() == self.SCAN_TAB and self.tabs.isTabVisible(self.SCAN_TAB):
            return
        self.tabs.setCurrentIndex(idx)

    def _refresh_scan_pick(self):
        """Suit la désignation : distances en direct, et bouton de lancement actif quand tout est choisi.

        Pour un scan à deux coordonnées, le passage du couple bleu au couple rouge est AUTOMATIQUE dès que
        le premier est complet. Demander un clic sur un bouton « maintenant le second couple » revient à
        faire la même chose en une étape de plus, et on oublie de le faire.
        """
        view, m = self.get_view(), self.get_mol()
        ids = [i for i in list(view.measure_ids) if i < len(m.atoms)][:2]
        ids2 = [i for i in list(getattr(view, "measure_ids2", [])) if i < len(m.atoms)][:2]
        two = bool(getattr(self, "_two_pairs", False))
        if two and len(ids) == 2 and int(getattr(view, "measure_slot", 0)) == 0:
            view.measure_slot = 1                     # le couple rouge prend la suite tout seul
        ready = (len(ids) == 2) and (not two or len(ids2) == 2)
        self.b_scan.setEnabled(ready)
        self.b_cancel_pick.setEnabled(bool(ids or ids2))
        if not self._scan_picking:
            return

        def nm(k):
            return "%s%d" % (m.atoms[k].el, k + 1)

        def dist(a, b):
            return float(np.linalg.norm(m.coords()[a] - m.coords()[b]))

        if len(ids) == 2:
            self.scan_pair = (ids[0], ids[1])
            # Départ = distance RÉELLEMENT mesurée. Saisie à la main, elle ne correspond presque jamais à
            # la géométrie, et la première image du scan commence alors par un saut.
            self._preset_leg(0, dist(*ids))
        if len(ids2) == 2:
            # ---- MODE SÉQUENTIEL : la deuxième étape part de l'état où la PREMIÈRE s'arrête.
            #
            # Dans un scan 1D+1D, la seconde étape reprend la géométrie finale de la première : la
            # distance du couple rouge n'est donc plus celle qu'on mesure maintenant, puisque la
            # molécule aura bougé entre-temps. Proposer la valeur mesurée revenait à annoncer un point
            # de départ que le calcul n'emploierait jamais, et le graphe final semblait partir d'ailleurs.
            if getattr(self, "scan_mode", "simple") == "seq":
                self._preset_leg(1, dist(*ids2), sequel=True)
            else:
                self._preset_leg(1, dist(*ids2))
        if not two:
            if ready:
                i, j = ids
                if abs(self.scan_d.value() - 3.0) < 1e-9:   # valeur par défaut : on propose un écartement
                    self.scan_d.setValue(round(dist(i, j) + 1.5, 3))
                self.scan_info.setText(
                    _tr("Atomes choisis : <b>%s</b> et <b>%s</b> — distance actuelle <b>%.3f Å</b>. "
                    "Indique la distance finale, puis lance le scan.") % (nm(i), nm(j), dist(i, j)))
                self.scan_info.setTextFormat(Qt.RichText)
            return
        parts = []
        if len(ids) == 2:
            parts.append("<span style='color:#0E6FB8'><b>Bleu : %s–%s</b> (%.3f Å)</span>"
                         % (nm(ids[0]), nm(ids[1]), dist(*ids)))
        else:
            parts.append(_tr("<span style='color:#0E6FB8'><b>Bleu : %d/2 atomes</b></span>") % len(ids))
        if len(ids2) == 2:
            parts.append("<span style='color:#C0392B'><b>Rouge : %s–%s</b> (%.3f Å)</span>"
                         % (nm(ids2[0]), nm(ids2[1]), dist(*ids2)))
        elif len(ids) == 2:
            parts.append(_tr("<span style='color:#C0392B'><b>Rouge : %d/2 atomes</b> — à désigner</span>")
                         % len(ids2))
        tail = ""
        if ready:
            # Les réglages sont dans l'onglet : on les relit, sans supposer qu'une fenêtre les a posés.
            # C'est cette hypothèse qui levait une exception au quatrième clic, figeant l'affichage sur
            # « Rouge : 1/2 atomes » alors que les deux atomes étaient bien désignés.
            n1 = int(self.scan_legs[0]["n"].value())
            n2 = int(self.scan_legs[1]["n"].value())
            mode_ = getattr(self, "scan_mode", "grid")
            tail = (_tr("<br>%s : <b>%d</b> images au total. Règle les distances ci-dessous, puis lance.")
                    % ("Grille" if mode_ == "grid" else "Deux étapes",
                       n1 * n2 if mode_ == "grid" else n1 + n2))
        self.scan_info.setText(" &nbsp;·&nbsp; ".join(parts) + tail)
        self.scan_info.setTextFormat(Qt.RichText)

    def run_scan(self):
        if not self._need_engine(self._level_tuple()[0]):
            return
        self.scan_log.clear()
        self.scan_lbl.setText("")
        self.scan_bar.setValue(0)
        self._show_scan_config(False)      # fait apparaître l'avancement et le journal du scan
        snap = self._snapshot()
        if not snap:
            return
        m, els, coords, bonds, charge = snap
        view = self.get_view()
        ids = list(view.measure_ids)[:2] if len(view.measure_ids) >= 2 else sorted(view.selected)[:2]
        if len(ids) != 2:
            QMessageBox.information(self, "Scan relaxé",
                                    _tr("Désigne d'abord les deux atomes dont la distance va varier : bouton "
                                    "« Choisir les deux atomes… » de l'onglet Scan."))
            self.begin_scan_pick()
            return
        self._scan_picking = False
        self._scan_timer.stop()
        # LA RÈGLE REDEVIENT LIBRE UNE FOIS LES ATOMES DU SCAN CHOISIS.
        #
        # Le choix d'un scan à deux couples laissait la série ROUGE active : tout ce qu'on mesurait
        # ensuite — pendant l'animation du résultat, par exemple, pour suivre une AUTRE distance
        # que celle qu'on balaye — partait dans cette série-là. On remet la série bleue, qui est
        # celle d'une mesure ordinaire.
        vue = self.get_view()
        if hasattr(vue, "measure_slot"):
            vue.measure_slot = 0
        i, j = ids
        d1, n_img, freq = self.scan_d.value(), self.scan_n.value(), self.scan_freq.isChecked()
        # Le champ « De » du premier couple est le départ demandé : il part au moteur, qui amène la
        # molécule à cette distance au lieu de commencer là où elle se trouve.
        d0 = float(self.scan_legs[0]["from"].value())
        eng, name, payload, st, note = self._level_tuple()
        self.scan_pair = (i, j)
        mode = getattr(self, "scan_mode", "simple")
        if mode in ("grid", "seq"):
            return self._run_scan_2c(mode, m, els, coords, bonds, charge, eng, name)
        if eng == "xtb":
            s = self._xtb_settings(charge, coords)
            fn = lambda c: tasks.xtb_scan(c, s, i, j, d1, n_img, self.extra["preopt"], freq, d0=d0)
        else:
            p = self._pyscf_settings(charge, coords)
            fn = lambda c: tasks.pyscf_scan(c, p, i, j, d1, n_img, freq, d0=d0)
        params = {"engine": eng, "level": name, "pair": [i + 1, j + 1], "d_depart": d0,
                  "d_final": d1, "images": n_img, "freq": freq,
                  "tight": self.extra["tight"], "solvent": list(self.solvent), "charge": charge}
        params["code"] = self.build_code(els, coords, charge, {"pair": (i, j), "d1": d1, "n": n_img, "freq": freq})
        self._start(fn, f"{eng}_scan", params, els, coords, bonds, params["code"])

    def _run_scan_2c(self, mode, m, els, coords, bonds, charge, eng, name):
        """Lance un scan à deux coordonnées (grille ou deux étapes enchaînées).

        Réservé à PySCF : xtb ne sait pas optimiser avec deux distances gelées par l'intermédiaire de
        Lilian. Le dire tout de suite évite de laisser lancer un calcul qui finirait en erreur après
        plusieurs minutes.
        """
        view = self.get_view()
        ids2 = [k for k in list(getattr(view, "measure_ids2", [])) if k < len(m.atoms)][:2]
        if len(ids2) != 2:
            QMessageBox.information(self, "Scan", "Désigne aussi les deux atomes du couple ROUGE.")
            return
        pairs = [tuple(self.scan_pair), (ids2[0], ids2[1])]
        targets = self.scan_targets()
        n1, n2 = len(targets[0]), len(targets[1])
        if eng == "xtb":
            # xtb fait très bien ce travail : chaque point est une optimisation ordinaire avec les deux
            # distances imposées. C'est même le moteur à préférer pour une grille, où le nombre de points
            # compte bien plus que la finesse de chacun.
            sx = self._xtb_settings(charge, coords)
            fn = lambda c, s=sx: tasks.xtb_scan2d(c, s, pairs, targets, mode)
        else:
            p = self._pyscf_settings(charge, coords)
            fn = lambda c, pp=p: tasks.pyscf_scan2d(c, pp, pairs, targets, mode)
        params = {"engine": eng, "level": name, "scan_mode": mode,
                  "pairs": [[pairs[0][0] + 1, pairs[0][1] + 1], [pairs[1][0] + 1, pairs[1][1] + 1]],
                  "grid": [n1, n2], "images": n1 * n2 if mode == "grid" else n1 + n2,
                  "range1": [targets[0][0], targets[0][-1]], "range2": [targets[1][0], targets[1][-1]],
                  "solvent": list(self.solvent), "charge": charge}
        params["code"] = self.build_code(els, coords, charge,
                                         {"pair": pairs[0], "d1": targets[0][-1], "n": n1, "freq": False})
        self._start(fn, "pyscf_scan2d", params, els, coords, bonds, params["code"])

    # ------------------------------------------------------------ exports du scan
    pes_data: dict = {}

    def _export_scan_csv(self):
        """Tableau du scan : distance en Å, énergie relative en kJ/mol.

        Séparateur point-virgule et virgule décimale : un tableur configuré en français ouvre autrement
        tout le fichier dans une seule colonne, et lit « 1.234 » comme mille deux cent trente-quatre.
        """
        from PySide6.QtWidgets import QFileDialog
        res = self._last_res if hasattr(self, "_last_res") else None
        rows = []
        if self.pes_data and self.pes_data.get("kind") == "scan2d":
            g = self.pes_data
            E = np.asarray(g["energies"], float)
            # Même référence que l'affichage : le premier point optimisé.
            ref = float(np.asarray(E).ravel()[0])
            rel = (E - (ref if np.isfinite(ref) else np.nanmin(E))) * HARTREE_KJ
            head = ["R1 (A)", "R2 (A)", "E relative (kJ/mol)", "E absolue (hartree)", "converge"]
            cv = g.get("converged_grid") or [[True] * E.shape[1]] * E.shape[0]
            for a in range(E.shape[0]):
                for b in range(E.shape[1]):
                    rows.append([g["axis1"][a], g["axis2"][b], float(rel[a, b]), float(E[a, b]),
                                 "oui" if cv[a][b] else "non"])
        elif getattr(self, "scan_plot", None) is not None and self.scan_plot.d:
            head = ["distance (A)", "E relative (kJ/mol)"]
            rows = [[d, e] for d, e in zip(self.scan_plot.d, self.scan_plot.e)]
        if not rows:
            QMessageBox.information(self, "CSV", "Lance d'abord un scan.")
            return
        path, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le scan"), "scan.csv",
                                              "Tableur (*.csv)")
        if not path:
            return

        def fr(x):
            return ("%.6f" % x).replace(".", ",") if isinstance(x, float) else str(x)
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            f.write(";".join(head) + "\n")
            for r in rows:
                f.write(";".join(fr(x) for x in r) + "\n")
        QMessageBox.information(self, "CSV", _tr("%d lignes enregistrées.") % len(rows))

    def _export_pes(self, what: str):
        """Exporte la surface : image 2D, image 3D ou relief en glTF binaire."""
        from PySide6.QtWidgets import QFileDialog
        if not self.pes_data:
            QMessageBox.information(self, "Export", "Lance d'abord un scan à deux coordonnées.")
            return
        spec = {"2d": ("surface_2d.png", "Image (*.png)"), "3d": ("surface_3d.png", "Image (*.png)"),
                "glb": ("surface.glb", "glTF binaire (*.glb)")}[what]
        path, _ = QFileDialog.getSaveFileName(self, "Enregistrer", spec[0], spec[1])
        if not path:
            return
        ok = (self.pes2d.save_png(path, 600) if what == "2d"
              else self.pes3d.save_png(path, 600) if what == "3d"
              else self.pes3d.save_glb(path))
        QMessageBox.information(self, "Export", _tr("Enregistré.") if ok else _tr("L'enregistrement a échoué."))

    def run_qm_nmr(self, m, els, coords, bonds, charge):
        """RMN quantique : fenêtre d'options, puis conformères + Boltzmann + écrans GIAO + référence TMS."""
        from lilian.nmr import qmnmr
        from lilian.ui.qmnmr_dialog import QmNmrDialog
        eng, name, payload, st, note = self._level_tuple()
        s0 = self._nmr_settings or qmnmr.NmrSettings(
            level_index=payload, pcm_model=self.solvent[0] or "C-PCM",
            solvent=self.solvent[1] or pyscfrun.DEFAULT_SOLVENT)
        d = QmNmrDialog(self, s0, cores=self.extra["cores"], mem=self.extra["mem"], charge=charge,
                        mult=max(1, self.extra["mult"]))
        if not d.exec():
            return
        s = d.values()
        self._nmr_settings = s
        params = {"engine": "pyscf", "task": "nmr", "level": pyscfrun.level_slug(s.level_index),
                  "solvent": [s.pcm_model, s.solvent], "charge": s.charge, "mult": s.multiplicity,
                  "conformers": s.conformers, "n_conf_max": s.n_conf_max, "boltzmann_cut": s.boltzmann_cut,
                  "temperature": s.temperature, "optimize": s.optimize, "tms": s.tms_reference,
                  "polar_correction": s.polar_correction, "polar_shifts": dict(s.polar_shifts),
                  "average_equivalent": s.average_equivalent}
        params["code"] = repro.encode_nmr(params, repro.xyz_hash(els, coords))
        mol = m

        def fn(ctx):
            return qmnmr.run_nmr(mol, ctx.workdir, s, ctx.log, ctx.progress, ctx.cancel, ctx.holder)
        self._start(fn, "pyscf_nmr", params, els, coords, bonds, params["code"])

    def _start(self, fn, label, params, els, coords, bonds, code=""):
        # ---- UN CALCUL DÉJÀ EN COURS SE DIT, IL NE SE TAIT PAS.
        #
        # C'était un `return` muet. Tous les lancements du logiciel passent ici : dès qu'un fil
        # tourne encore — y compris un fil resté debout après l'échec du calcul précédent —, TOUT
        # bouton « Lancer » devenait inerte, sans message, sans trace, sans la moindre différence
        # visible avec un bouton cassé. C'est ce qui a été signalé pour la bande élastique : un
        # rectangle vert sur lequel on clique et qui ne fait rien.
        #
        # On nomme donc ce qui occupe la place, et on propose de l'arrêter — le chercheur décide.
        if self.thread and self.thread.isRunning():
            from PySide6.QtWidgets import QMessageBox
            en_cours = (self._last or {}).get("label") or _tr("un calcul")
            b = QMessageBox(self)
            b.setIcon(QMessageBox.Information)
            b.setWindowTitle(_tr("Un calcul occupe déjà la place"))
            b.setText(_tr("« %s » n'a pas été lancé : « %s » est encore en cours.")
                      % (label, en_cours))
            b.setInformativeText(_tr("Un seul calcul à la fois. Attends la fin, ou arrête celui "
                                     "qui tourne pour lancer celui-ci."))
            arreter = b.addButton(_tr("Arrêter le calcul en cours"), QMessageBox.ActionRole)
            b.addButton(QMessageBox.Ok)
            b.exec()
            if b.clickedButton() is arreter:
                self.stop()
            return
        workdir = self.make_workdir(label, params)
        self._last = {"params": params, "code": code, "folder": workdir, "label": label,
                      "elements": list(els)}
        # LE RAPPORT D'INCIDENT DOIT CONNAÎTRE LE CALCUL EN COURS, pas seulement les calculs finis.
        # Un plantage arrive PENDANT un calcul — c'est même le cas le plus fréquent — et à ce
        # moment-là aucun résultat n'a été enregistré : la section « dernier calcul » du rapport
        # serait vide précisément quand elle est utile.
        fen = self.window()
        if fen is not None and hasattr(fen, "dernier_calcul"):
            fen.dernier_calcul = dict(params, dir=str(workdir), label=label, etat="en cours")
        self.logbox.clear()
        if code:
            self.logbox.appendPlainText(_tr("Code de calcul :") + " " + code + "\n")
        # Le journal apparaît DÈS LE LANCEMENT : c'est la trace de ce qui tourne, pas un résultat, et
        # c'est là qu'on lit ce qui se passe quand un calcul traîne. Les onglets de résultats, eux,
        # restent masqués tant qu'il n'y a rien dedans.
        if getattr(self, "_logw", None) is not None and not self._logw.isVisible():
            self._logw.setVisible(True)
            h = max(360, self.split.height())
            self.split.setSizes([int(h * 0.68), 0, int(h * 0.32)])
        self._show_calc_config(False)
        self._goto_tab(0)
        ctx = tasks.Ctx(els, coords, bonds, Path(workdir))
        self.thread = JobThread(fn, ctx)
        self.thread.log.connect(self._append_log)
        self.thread.progress.connect(self._progress)
        self.thread.done.connect(self._finished)
        self.b_run.setEnabled(False); self.b_scan.setEnabled(False); self.b_stop.setEnabled(True)
        self.t0 = time.time()
        self.lbl.setText(_tr("Calcul en cours… (dossier : ") + str(workdir) + ")")
        self.thread.start()

    def stop(self):
        if self.thread:
            self.thread.stop()

    def _append_log(self, s: str):
        """Une ligne de journal, écrite dans les DEUX vues mais visible dans UNE SEULE.

        Les deux vues existent parce qu'on ne regarde pas au même endroit selon ce qu'on fait :
        pendant un scan on est dans l'onglet Scan, et le reste du temps dans la zone du bas. Les
        deux étaient cependant AFFICHÉES en même temps pendant un scan, ce qui donnait le même
        journal deux fois à l'écran et prenait la place de la courbe.

        Elles reçoivent donc toutes deux les lignes — rien n'est perdu, et basculer de l'une à
        l'autre ne fait pas apparaître un journal tronqué —, mais `_show_scan_config` n'en montre
        qu'une à la fois.
        """
        s = _tr_journal(s)
        # ON NE DESCEND QUE SI LE LECTEUR SUIVAIT DÉJÀ.
        #
        # La vue était ramenée en bas à chaque ligne. Remonter pour relire un message devenait
        # donc impossible pendant qu'un calcul tourne : le geste était annulé par la ligne
        # suivante, et l'on croyait que la molette ou le pavé tactile ne fonctionnaient pas.
        from lilian.ui import journal as J
        J.ajouter(self.logbox, s)
        J.ajouter(self.scan_log, s)
        # ET LA FENÊTRE DE LA BANDE ÉLASTIQUE, quand elle est ouverte.
        #
        # Elle occupe tout l'écran et masque la fenêtre principale : sans cette ligne, le journal
        # existe mais derrière, et un calcul lancé depuis elle ne donne aucun signe de vie.
        fen = getattr(self, "_neb_fen", None)
        if fen is not None and fen.isVisible():
            fen.panneau.dire(s)

    def _progress(self, f, text):
        if f < 0:
            self.bar.setRange(0, 0)
            self.scan_bar.setRange(0, 0)
        else:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(f * 1000))
            self.scan_bar.setRange(0, 1000)
            self.scan_bar.setValue(int(f * 1000))
        self.lbl.setText(text)
        self.scan_lbl.setText(text)

    # ------------------------------------------------------------ résultats
    def _ecrire_resultat(self, res: Dict):
        """Écrit `result.json` dans le dossier du calcul, QUEL QUE SOIT LE MOTEUR.

        C'est ce fichier que lit la réouverture d'un résultat. Or un seul moteur l'écrivait :
        PySCF, parce que son script de travail le produit lui-même. Tout calcul xtb — c'est-à-dire
        la plus grande partie de ce qu'on lance, puisque GFN2 est le moteur rapide — n'en laissait
        aucun. Double-cliquer sur un résultat xtb terminé répondait donc « le dossier existe mais
        ne contient pas de fichier de résultat », en ajoutant que le calcul n'était probablement
        pas allé à son terme : c'était faux, et c'est ce qui rendait le message si déroutant.

        Le résultat est en mémoire au moment où il arrive ici : il suffit de l'écrire. Les grilles
        volumiques en sont retirées — elles vivent déjà à côté en `.npy` et pèsent des mégaoctets —
        et leurs noms de fichiers restent, ce que `charger_grilles` sait relire.
        """
        import json
        dossier = (self._last or {}).get("folder") or res.get("dir")
        if not dossier:
            return
        d = Path(dossier)
        if not d.is_dir():
            return
        f = d / "result.json"
        if f.exists():
            return                      # PySCF a déjà écrit le sien : on ne l'écrase pas
        # LES SYMBOLES PARTENT AVEC LE RÉSULTAT.
        #
        # Un résultat rouvert doit se suffire à lui-même : les étiquettes d'un scan à deux étapes
        # nommaient les atomes d'après la molécule AFFICHÉE, qui n'est pas forcément celle du
        # calcul — ni même présente. Écrits ici, les symboles rendent la relecture indépendante de
        # ce qu'il y a à l'écran.
        res = dict(res)
        if not res.get("elements"):
            els = (self._last or {}).get("elements")
            if not els:
                mm = self.get_mol() if callable(getattr(self, "get_mol", None)) else None
                els = [a.el for a in mm.atoms] if (mm is not None and mm.atoms) else []
            if els:
                res["elements"] = list(els)
        try:
            f.write_text(json.dumps(_sans_grilles(res), ensure_ascii=False), encoding="utf-8")
        except Exception as e:          # ne jamais perdre un calcul à cause de son classement
            self.logbox.appendPlainText(_tr_journal(
                "résultat non enregistré sur le disque (%s) : la réouverture ne marchera pas "
                "pour ce calcul.") % e)

    def afficher_resultat(self, res: Dict, dt: float = 0.0) -> None:
        """Remplit TOUTES les vues à partir d'un résultat : résumé, spectre, orbitales, cartes.

        POURQUOI CETTE FONCTION EXISTE
        ------------------------------
        Il y a deux façons d'obtenir un résultat : le calculer, ou le rouvrir. Seule la première
        remplissait les vues ; la seconde posait `self.result` et rendait les onglets visibles,
        rien de plus. On voyait donc apparaître « Résultats », « IR », « Orbitales »… tous VIDES,
        sans aucun moyen de deviner que le calcul était pourtant là, sur le disque, intact. On en
        concluait, très raisonnablement, que le résultat avait été perdu.

        Les deux chemins passent maintenant par ici. C'est la seule façon qu'ils ne divergent plus :
        une vue ajoutée demain apparaîtra dans les deux cas sans que personne ait à y penser.
        """
        view, m = self.get_view(), self.get_mol()
        kind = res.get("kind")
        # La durée n'a de sens que pour un calcul qu'on vient de faire. À la relecture d'un
        # résultat ancien, annoncer « Terminé en 0,0 s » laisserait croire qu'on a recalculé.
        lines = [_tr("Terminé en %.1f s.") % dt] if dt > 0 else [_tr("Résultat rouvert.")]
        geometrie_refaite = False
        if res.get("E") is not None:
            lines.append(f"E = {res['E']:.6f} Eh")
        if res.get("H") is not None:
            lines.append(f"H = {res['H']:.6f} Eh")
        if res.get("G") is not None:
            lines.append(f"G = {res['G']:.6f} Eh")
        if res.get("coords") is not None and kind in ("opt", "freq", "pyscf", "free", "fukui", "orbitals"):
            c = np.asarray(res["coords"])
            if len(c) == len(m.atoms) and not np.allclose(c, m.coords(), atol=1e-6):
                m.push_undo()
                m.set_coords(c)
                m.changed("geom")
                geometrie_refaite = True
                lines.append(_tr("Géométrie mise à jour (Ctrl+Z pour annuler)."))
        if res.get("charges"):
            # UN RÉSULTAT ROUVERT A TRAVERSÉ JSON. Les moteurs écrivent un dictionnaire
            # « type -> charges », mais un fichier ancien, écrit à la main ou produit par une version
            # antérieure peut n'avoir qu'une simple liste. Lue telle quelle, elle faisait lever
            # « 'list' object has no attribute 'values' » au milieu de l'affichage — et comme
            # `restore` ne rattrapait rien, le panneau s'ouvrait sur sa page de réglages, sans
            # résultat et sans la moindre explication.
            brut = res["charges"]
            self.charges = brut if isinstance(brut, dict) else {"Mulliken": list(brut)}
            if all(len(q) == len(m.atoms) for q in self.charges.values()):
                m.charges = dict(self.charges)
            self.ch_type.clear()
            self.ch_type.addItems(list(self.charges.keys()))
        # LE CRITÈRE SÛR EST CE QUE LE CALCUL A PRODUIT, PAS SON NOM.
        #
        # `_lock_after` énumère des types de calcul et oubliait donc les combinaisons non prévues :
        # une carte ESP demandée avec une optimisation en GFN2 rendait une géométrie optimisée sans
        # la verrouiller, et un clic de trop la défaisait. Si la géométrie vient d'être remplacée
        # par celle qui sort du calcul, elle se verrouille, quel que soit le mot-clé déclencheur.
        if self._lock_after(res, kind) or geometrie_refaite:
            m.set_locked(True)
            lines.append(_tr("Structure verrouillée après optimisation (bouton rouge pour la déverrouiller)."))
        if res.get("vibs") is not None:
            self.vibs = res["vibs"]
            self.spec.set_vibs(self.vibs)
            # Un calcul de fréquences DOIT finir sur le spectre : c'est son résultat. L'onglet était
            # simplement laissé où il était, et il fallait aller le chercher.
            for _i in range(self.tabs.count()):
                if _i == self._ir_tab:
                    self.tabs.setTabVisible(_i, True)
                    self._goto_tab(_i)
                    break
            self.modes.clear()
            for v in self.vibs:
                self.modes.addItem(f"{v.freq:8.1f} cm⁻¹" + (f"   IR {v.ir:6.1f} km/mol" if v.ir else ""))
            n_true, n_soft = xtb.classify_imag(self.vibs)
            neg = sorted(v.freq for v in self.vibs if v.freq < xtb.IMAG_LIMIT)
            lines.append(_tr("%d modes ; vraies fréquences imaginaires (< %d cm⁻¹) : %d%s")
                         % (len(self.vibs), int(xtb.SOFT_LIMIT), n_true,
                            _tr(" ; modes mous (entre %d et %d cm⁻¹) : %d")
                            % (int(xtb.SOFT_LIMIT), int(xtb.IMAG_LIMIT), n_soft) if n_soft else ""))
            self.b_follow.setEnabled(bool(n_true))
            if n_true:
                self.ir_info.setText(
                    _tr("⚠ <b>%d vraie(s) fréquence(s) imaginaire(s)</b> : %s — la structure n'est pas un minimum : "
                    "c'est un point selle (état de transition) ou un conformère mal placé. Le bouton orange "
                    "ci-dessous déforme la géométrie le long du mode le plus bas et relance le calcul.")
                    % (n_true, ", ".join("%.0f cm⁻¹" % x for x in neg if x < xtb.SOFT_LIMIT)))
                self.ir_info.setStyleSheet("color:#b71c1c;font-weight:bold;")
                self.tabs.setTabText(self._ir_tab, "IR  ⚠")
            elif n_soft:
                self.ir_info.setText(
                    _tr("<b>%d mode(s) mou(s)</b> : %s. Ce ne sont <b>pas</b> de vraies fréquences imaginaires et il "
                    "n'y a rien à corriger : en dessous de %d cm⁻¹ en valeur absolue, le signe d'une fréquence "
                    "n'est plus significatif. Cela vient d'une coordonnée très plate — pseudo-rotation d'un cycle "
                    "(le cyclopentane en est l'exemple classique), rotation libre d'un méthyle, ou mouvement "
                    "relatif de plusieurs molécules posées côte à côte. « Suivre le mode imaginaire » n'y change "
                    "rien, par construction : la déformation revient à une structure équivalente. Pour les faire "
                    "disparaître il faut une grille et une convergence plus serrées (option <i>tight</i>), ou un "
                    "niveau de calcul supérieur.")
                    % (n_soft, ", ".join("%.1f cm⁻¹" % x for x in neg), int(abs(xtb.SOFT_LIMIT))))
                self.ir_info.setStyleSheet("color:#3a6fd8;")
                self.tabs.setTabText(self._ir_tab, "IR  ~")
            else:
                self.ir_info.setText("✔ Aucune fréquence imaginaire : minimum local confirmé.")
                self.ir_info.setStyleSheet("color:#2e7d32;font-weight:bold;")
                self.tabs.setTabText(self._ir_tab, "IR")
            if res.get("no_intensity"):
                lines.append(_tr("(intensités IR non disponibles pour ce calcul)"))
            self._goto_tab(0)
        if res.get("molden"):
            try:
                self.md = orbitals.parse_molden(res["molden"])
            except Exception as e:
                self.md = None
                self.orb_info.setText(_tr("Fichier d'orbitales illisible : ") + tr_erreur(str(e))[:160])
            if self.md:
                self._fill_orbitals(m)
                n_occ = sum(1 for o in self.md.orbs if o.occ > 0)
                self.orb_info.setText(
                    _tr("%d orbitales lues (%d occupées). HOMO et LUMO sont au milieu de la "
                        "liste ; choisis-en une et les lobes se dessinent en 3D (bleu = amplitude "
                        "positive, rouge = négative).") % (len(self.md.orbs), n_occ))
                self.b_lobes.setEnabled(True)
                lines.append(_tr("%d orbitales disponibles (onglet « Orbitales »).")
                             % len(self.md.orbs))
                # On NE dessine PAS les lobes d'office : ils sont disponibles, l'utilisateur les affiche s'il le
                # souhaite. Les faire apparaître à chaque calcul masque la molécule sans qu'on l'ait demandé.
                if kind == "orbitals":
                    self._goto_tab(1)                     # calcul demandé exprès pour les orbitales
        if res.get("fukui"):
            # DEUX CHOSES PORTENT LE MÊME NOM. La tâche xtb renvoie des indices de Fukui CONDENSÉS PAR
            # ATOME — {type de charge : {"f+": [...], "f-": [...]}} — tandis que la tâche PySCF renvoie les
            # fonctions de Fukui en VOLUME, c'est-à-dire des métadonnées de grille et des tableaux. Les
            # faire passer par le même attribut faisait chercher une clé texte dans une liste de
            # coordonnées : « list indices must be integers ». On distingue donc les deux par leur forme.
            fk = res["fukui"]
            if isinstance(fk, dict) and fk.get("grids"):
                self.fk_info.setText("Fonctions de Fukui en volume disponibles — onglet « Fukui 3D ».")
                lines.append(_tr("Fonctions de Fukui en volume calculées : onglet « Fukui 3D » pour les lobes."))
                self._toggle_fukui3d()
            elif isinstance(fk, dict) and fk and all(isinstance(v, dict) for v in fk.values()):
                self.fukui = fk
                self.ch_type.clear()
                self.ch_type.addItems(list(self.fukui.keys()))
                self._goto_tab(2)
                self._show_fukui("dual")
                lines.append(_tr("Fukui condensées par atome (descripteur dual affiché sur les atomes)."))
        if kind == "scan2d":
            # ---- SURFACE D'ÉNERGIE : carte et relief, et les images gardées pour l'animation.
            self.scan_frames = res["frames"]
            self.pes_data = res
            self.pes2d.set_data(res["axis1"], res["axis2"], res["energies"])
            self.pes3d.set_data(res["axis1"], res["axis2"], res["energies"])
            self._replier_journal()
            self.pes_box.setVisible(True)
            self.scan_plot.setVisible(False)
            self.b_csv.setEnabled(True)
            self.scan_slider.setRange(0, max(0, len(self.scan_frames) - 1))
            self._show_scan_config(False, en_cours=False)
            # PAS D'ANIMATION SUR UNE SURFACE.
            #
            # Animer suit un CHEMIN : les images d'un scan à une dimension se succèdent le long
            # d'une coordonnée, et les faire défiler montre la réaction. Une grille n'a pas de
            # chemin — ses images balaient deux axes en zigzag — et les dérouler dans l'ordre où
            # elles ont été calculées ne montre rien de physique. Le curseur, lui, garde son sens :
            # il désigne un point de la surface.
            self.b_play.setVisible(False)
            self.scan_vitesse.setVisible(False)
            self._give_room_to_results(force=True, pour_lecture=True)
            self._ecran_de_lecture_du_scan()
            E = np.asarray(res["energies"], float)
            # Zéro sur le PREMIER point optimisé, c'est-à-dire la géométrie de départ : « combien ça
            # coûte à partir d'ici ». Des valeurs négatives sont donc normales et signifient simplement
            # que la région est plus stable que le point de départ.
            from lilian.ui.pes_views import relative_kcal
            rel = relative_kcal(E)
            self.scan_info.setText(
                _tr("Grille %d × %d = %d images ; de <b>%.1f</b> à <b>%+.1f kcal/mol</b> par rapport au "
                "premier point (%.1f à %+.1f kJ/mol) ; optimisations convergées : %s, non convergées : %s")
                % (E.shape[0], E.shape[1], E.size, float(np.nanmin(rel)), float(np.nanmax(rel)),
                   float(np.nanmin(rel)) * 4.184, float(np.nanmax(rel)) * 4.184,
                   res.get("converged", "?"), res.get("failed", "?")))
            self.scan_info.setTextFormat(Qt.RichText)
            if res.get("failed"):
                lines.append(_tr("⚠ %s points non convergés : la surface a des creux artificiels") % res["failed"])
            self._goto_tab(self.SCAN_TAB)      # on reste sur le scan : c'est là qu'on travaille
            if self.scan_frames:
                view.show_frame(self.scan_frames[0])
        if kind == "scan":
            self.scan_frames = res["frames"]
            self.pes_box.setVisible(False)
            self.scan_plot.setVisible(True)
            self.b_play.setVisible(True)            # un chemin, donc une animation qui a un sens
            self.scan_vitesse.setVisible(True)
            self.b_csv.setEnabled(True)
            e = tasks.rel_kj(res["energies"], origin="first")
            leg_labels = []
            if res.get("legs") and res.get("pairs"):
                # LES ÉTIQUETTES NE DOIVENT PAS DÉPENDRE DE CE QUI EST À L'ÉCRAN.
                #
                # Elles lisaient les symboles dans la molécule COURANTE. À la réouverture d'un
                # résultat, l'écran peut être vide ou porter une autre molécule : l'accès partait
                # en IndexError, l'affichage entier s'arrêtait là, et l'onglet du scan apparaissait
                # VIDE — un scan à deux étapes ne se rouvrait donc jamais. Les symboles viennent
                # maintenant du résultat lui-même, et seulement à défaut de la molécule.
                symboles = list(res.get("elements") or [])
                if not symboles and m is not None and getattr(m, "atoms", None):
                    symboles = [a.el for a in m.atoms]
                for k, pr in enumerate(res["pairs"][:2]):
                    couleur = _tr("Bleu") if k == 0 else _tr("Rouge")
                    try:
                        leg_labels.append("%s %s%d–%s%d" % (couleur, symboles[pr[0]], pr[0] + 1,
                                                            symboles[pr[1]], pr[1] + 1))
                    except (IndexError, TypeError):
                        leg_labels.append("%s %d–%d" % (couleur, pr[0] + 1, pr[1] + 1))
            for note in (res.get("notes") or []):
                self.logbox.appendPlainText(_tr("\nÀ SAVOIR : ") + note)
            self.scan_plot.set_data(res["dists"], e, res.get("n_imag"), res.get("legs"), leg_labels)
            # On vient revoir un scan : sa configuration n'a rien à faire à l'écran, et les
            # figures prennent toute la place disponible.
            self._show_scan_config(False, en_cours=False)
            self._give_room_to_results(force=True, pour_lecture=True)
            self._ecran_de_lecture_du_scan()
            self._replier_journal()
            self.scan_slider.setRange(0, len(self.scan_frames) - 1)
            self.scan_smooth = self._interpolate(self.scan_frames, 4)
            d0, d1 = res["dists"][0], res["dists"][-1]
            legs = res.get("legs")
            extra = ""
            if legs:
                # Deux étapes enchaînées : on dit où passe la jointure, sinon le graphe a l'air d'un seul
                # scan dont la distance repartirait en arrière au milieu sans raison.
                cut = sum(1 for z in legs if z == 0)
                extra = _tr(" — deux étapes, la seconde commence à l'image %d") % (cut + 1)
            # L'ABSCISSE D'UN CHEMIN DE RÉACTION N'EST PAS UNE DISTANCE ENTRE DEUX ATOMES.
            #
            # Dans un scan ordinaire, « 1,20 → 2,60 Å » se lit sans hésiter : c'est la liaison
            # qu'on étire. Dans une bande élastique, toute la géométrie change à la fois, et
            # l'abscisse est la longueur PARCOURUE depuis le réactif — la somme des écarts
            # quadratiques d'une image à la suivante. Le même mot pour deux choses différentes
            # fait chercher quelle liaison mesure 6,7 Å, et il n'y en a aucune. On dit donc
            # laquelle des deux on affiche.
            # « UN SEUL GRAPHE » SUIT LE RÉSULTAT AFFICHÉ, ET PLUS SEULEMENT LE MODE CHOISI.
            #
            # La case était masquée à la configuration quand le mode n'était pas l'enchaîné, mais
            # l'écran de RÉSULTAT ne la remettait jamais à jour : en rouvrant un scan 1D après
            # avoir configuré un 1D1D, elle réapparaissait sur un graphe qui n'a qu'une série,
            # où elle ne peut rien mettre bout à bout.
            if hasattr(self, "chk_fusion"):
                self.chk_fusion.setVisible(len(self.scan_plot._spans()) > 1)
            if res.get("chemin_kind"):
                modele = _tr("%d images, coordonnée de réaction 0 → %.2f Å (chemin parcouru, "
                             "écart quadratique cumulé) ; barrière ≈ <b>%.1f kJ/mol</b> "
                             "(%.1f kcal/mol) ; optimisations convergées : %s, non "
                             "convergées : %s%s")
                self.scan_info.setText(modele % (len(self.scan_frames), d1, max(e),
                                                 max(e) / 4.184, res.get("converged", "?"),
                                                 res.get("failed", "?"), extra))
            else:
                self.scan_info.setText(
                    _tr("%d images, %.2f → %.2f Å ; barrière ≈ <b>%.1f kJ/mol</b> (%.1f kcal/mol) ; optimisations "
                    "convergées : %s, non convergées : %s%s")
                    % (len(self.scan_frames), d0, d1, max(e), max(e) / 4.184,
                       res.get("converged", "?"), res.get("failed", "?"), extra))
            self.scan_info.setTextFormat(Qt.RichText)
            if res.get("failed"):
                lines.append(_tr("⚠ optimisations non convergées : barrière peu fiable"))
            # ---- LA BANDE ÉLASTIQUE REND LA MAIN À LA FENÊTRE PRINCIPALE.
            #
            # Son éditeur occupe tout l'écran : le graphe s'ouvrait donc DERRIÈRE lui, et le calcul
            # semblait finir sans rien produire. La fenêtre de dessin a fait son travail dès que le
            # chemin existe ; on la referme pour montrer le résultat, après l'avoir dit dans son
            # propre journal — qui est l'endroit que l'utilisateur regarde à ce moment-là.
            if res.get("chemin_kind") == "neb":
                fen = getattr(self, "_neb_fen", None)
                if fen is not None and fen.isVisible():
                    fen.panneau.dire(_tr("Chemin obtenu : la fenêtre se referme pour afficher le "
                                         "graphe et l'animation."))
                    fen.close()
                try:
                    self.window().raise_()
                    self.window().activateWindow()
                except Exception:
                    pass
                self._adopter_la_molecule_du_chemin(view, res)
                # LA DISPOSITION DE LECTURE EST REFAITE APRÈS LA FERMETURE, pas avant.
                #
                # Elle avait déjà été demandée plus haut — mais à ce moment-là l'éditeur de la
                # bande occupait encore tout l'écran et le volet de résultat était masqué derrière
                # lui : la disposition renonçait, et l'on se retrouvait devant une 3D plein cadre
                # et vide. L'ordre compte : on referme, puis on dispose.
                self._ecran_de_lecture_du_scan()
            # LA PREMIÈRE IMAGE EST MISE À L'ÉCRAN TOUT DE SUITE.
            #
            # Le curseur partait à zéro mais la vue 3D gardait la molécule d'avant : on appuyait
            # sur « Animer » sans savoir d'où l'on partait, et les géométries du sommet et des
            # creux — la seule chose qu'on veuille vraiment regarder — n'étaient jamais montrées.
            self.scan_slider.setValue(0)
            self._scan_pick(0)
            self._sommet_image = res.get("sommet")
            self.b_sommet.setVisible(self._sommet_image is not None)
            if self._sommet_image is not None:
                self.b_sommet.setToolTip(_tr("Montre l'image %d, le point le plus haut du chemin.")
                                         % (int(self._sommet_image) + 1))
            self._goto_tab(self.SCAN_TAB)      # on reste sur le scan : c'est là qu'on travaille
            view.show_frame(self.scan_frames[0])
        if res.get("preds") is not None:                       # RMN quantique
            from lilian.ui.nmr_dialog import NmrDialog
            from lilian.nmr import display
            preds = res["preds"]
            m.push_undo()
            display.apply_notes(m, preds)
            NmrDialog(self, preds, m, qm=res).show()
            ref = res.get("reference")
            lines.append(
                _tr("RMN : %d/%d conformère(s) retenu(s)") % (res["n_kept"], res["n_conf"])
                + (_tr(" ; TMS σC %.2f, σH %.2f (%s)")
                   % (ref["C"], ref["H"], res.get("reference_how")) if ref else
                   _tr(" ; sans référence TMS : valeurs = écrans σ")))
            for nt in res.get("notes", []):
                self.logbox.appendPlainText("Remarque : " + nt)
        if kind == "free":
            lines.append(_tr("Commande : xtb mol.xyz %s") % " ".join(res.get("args", [])))
        self.lbl.setText(" · ".join(lines[:3]))
        self.logbox.appendPlainText(_tr("\n--- résumé ---\n") + "\n".join(lines))

    def _finished(self, res: Dict):
        self.b_run.setEnabled(True); self.b_scan.setEnabled(True); self.b_stop.setEnabled(False)
        self.bar.setRange(0, 1000); self.bar.setValue(0)
        dt = time.time() - self.t0
        if res.get("error"):
            self.lbl.setText("⚠ " + str(res["error"])[:300])
            self.logbox.appendPlainText("\n" + _tr("ERREUR : %s") % tr_erreur(res["error"]))
            return
        # On garde le résultat ENTIER : les onglets ESP, Fukui 3D et QTAIM y puisent leurs grilles et le
        # fichier d'orbitales, sans avoir à recopier chaque clé dans un attribut dédié.
        self.result = dict(res)
        # Le dossier voyage AVEC le résultat : les grilles ESP vivent à côté en `.npy`, et sans
        # lui on ne sait plus où les prendre une fois le calcul fini.
        self.result.setdefault("folder", str((getattr(self, "_last", None) or {}).get("folder") or ""))
        self._ecrire_resultat(res)
        view, m = self.get_view(), self.get_mol()
        kind = res.get("kind")
        self.show_result_tabs(True)        # le calcul a abouti : les onglets de résultats peuvent apparaître
        self._poser_fichiers(res)
        if kind != "mesh":
            # ON REFAIT LE PARTAGE À CHAQUE RÉSULTAT, pas seulement au premier : en rouvrant un
            # résultat plus tard, les proportions du moment écrasaient les figures tout en bas.
            # `dt == 0` signale une réouverture — on vient alors LIRE, pas configurer.
            self._give_room_to_results(force=True, pour_lecture=(dt <= 0.0))
        if self.on_result and self._last:
            eng = str(self._last["params"].get("engine", "")).lower()
            summ = {k: res.get(k) for k in ("E", "H", "G", "n_imag", "converged") if res.get(k) is not None}
            self.on_result("dft", f"{eng} {self._last['params'].get('task', kind)} {self._last['params'].get('level', '')}".strip(),
                           self._last["params"], summ, self._last["code"], self._last["folder"])
        self.afficher_resultat(res, dt)

    def _lock_after(self, res: Dict, kind: str) -> bool:
        """Après opt, opt+freq, freq (qui optimise d'abord) ou PySCF opt : on verrouille pour ne pas casser la géométrie."""
        if kind in ("opt", "freq"):
            return True
        if kind in ("orbitals", "fukui"):
            return bool(self.extra.get("preopt"))
        if kind == "pyscf" and res.get("task") in ("opt", "optfreq", "nmr_opt"):
            return True
        return False

    def _fill_orbitals(self, m):
        self.orb_list.clear()
        if not self.md:
            return
        h = orbitals.homo_index(self.md)
        for k, o in enumerate(self.md.orbs):
            if abs(k - h) > 12:
                continue
            rel = k - h
            tag = "HOMO" if rel == 0 else "LUMO" if rel == 1 else (f"HOMO{rel:+d}" if rel < 0 else f"LUMO{rel - 1:+d}")
            it = QListWidgetItem(f"{tag:8s}  {o.ene * EV:8.2f} eV   occ {o.occ:.0f}")
            it.setData(Qt.UserRole, k)
            self.orb_list.addItem(it)
            if rel == 0:
                self.orb_list.setCurrentItem(it)

    def _mesh_job(self, oi: int, density: bool, colors, shift, quality: str = "normal"):
        md = self.md
        cache = self._mesh_cache

        def fn(ctx):
            key = (id(md), oi, density, quality)
            lobes = cache.get(key)
            if lobes is None:
                lobes = orbitals.build_lobes(md, oi, density, quality)
                if len(cache) > 12:                      # revenir à une orbitale déjà vue doit être instantané
                    cache.clear()
                cache[key] = lobes
            # ---- seconde surface, sur une grille volontairement lâche, affichée PENDANT les rotations.
            #
            # Elle ne coûte presque rien (un champ sur 80 000 points au lieu de 470 000, soit deux
            # centièmes de seconde) et divise par cinq le nombre de triangles à peindre à chaque image.
            # Son contour est un peu bosselé, mais personne ne lit le contour d'une surface qui tourne ;
            # dès que la main s'arrête, c'est la surface fine qui s'affiche.
            fast_key = (id(md), oi, density, "rapide")
            fast = cache.get(fast_key)
            if fast is None and quality != "rapide":
                try:
                    fast = orbitals.build_lobes(md, oi, density, "rapide")
                    cache[fast_key] = fast
                except Exception:
                    fast = None

            def pack(src):
                return [{"tris": l["tris"] + shift.astype(np.float32), "normals": l["normals"],
                         "color": colors[0 if l["sign"] > 0 else 1], "alpha": 235} for l in src]
            meshes = pack(lobes)
            return {"kind": "mesh", "meshes": meshes, "meshes_fast": pack(fast) if fast else [],
                    "n_tri": sum(len(l["tris"]) for l in lobes)}
        return fn

    def _set_orb_alpha(self, val: int):
        self.orb_alpha_lbl.setText("%d %%" % val)
        v = self.get_view()
        if v is not None:
            v.mesh_opacity = int(val)
            v.update()

    def _orb_row_changed(self, row):
        """Sélection d'une orbitale.

        On ne dessine QUE si des lobes sont déjà affichés : changer d'orbitale met alors la surface à jour. Sinon
        rien n'apparaît. C'est ce qui faisait surgir les lobes après une optimisation : remplir la liste des
        orbitales sélectionnait l'orbitale occupée la plus haute, ce qui déclenchait le tracé.
        """
        it = self.orb_list.item(row) if row >= 0 else None
        if it is None or not self.md:
            return
        self.b_lobes.setEnabled(True)
        if self.thread and self.thread.isRunning():
            return                                       # un calcul est en cours : le bouton reste disponible
        if self.get_view().meshes:
            self._show_lobes()

    def _initial_split(self):
        h = max(420, self.split.height())
        need = min(self.split.widget(0).sizeHint().height(), int(h * 0.62))
        self.split.setSizes([need, h - need - 110, 110])

    def _adopter_la_molecule_du_chemin(self, view, res):
        """Donne à l'écran principal la molécule du chemin, quand ce n'est pas déjà la sienne.

        POURQUOI C'EST NÉCESSAIRE ICI ET NULLE PART AILLEURS. Un scan porte sur la molécule
        affichée : ses images n'ont besoin que de coordonnées, l'écran sait de quels atomes il
        s'agit. Une bande élastique part de deux structures dessinées dans SON propre éditeur :
        l'écran principal peut être vide, ou montrer tout autre chose. Or une image dont le nombre
        d'atomes ne correspond pas à la molécule en place est écartée sans un mot — la vue garde
        la sienne, ou rien. On voyait donc une 3D vide après un calcul réussi, sans animation et
        sans molécule de départ, et il n'y avait rien à en conclure.

        On ne remplace QUE si c'est nécessaire : une molécule déjà juste garde ses liaisons, ses
        charges et tout ce que l'utilisateur y a mis, qu'un rebâtissage depuis de simples
        coordonnées perdrait.
        """
        els = list(res.get("elements") or [])
        frames = res.get("frames") or []
        if not els or not len(frames):
            return
        try:
            mol = getattr(view, "mol", None)
            if mol is not None and len(getattr(mol, "atoms", []) or []) == len(els):
                return
            from lilian.chem.molecule import Molecule
            neuve = Molecule()
            neuve.name = _tr("Chemin de réaction")
            depart = np.asarray(frames[0], float).reshape(-1, 3)
            for el, p in zip(els, depart):
                neuve.add_atom(str(el), float(p[0]), float(p[1]), float(p[2]))
            view.set_molecule(neuve)
            # Les liaisons sont déduites des distances : un chemin de réaction en rompt et en
            # forme, et aucune table de liaisons fixe ne pourrait le suivre image par image.
            if hasattr(view, "dynamic_bonds"):
                view.dynamic_bonds = True
                # SANS RÉFÉRENCE, « cette liaison a-t-elle changé ? » n'a pas de réponse, et la
                # vue garde alors l'ordre inscrit dans la table : les liaisons rompues restent
                # doubles pendant que les nouvelles se forment. C'est le chemin qui donnait des
                # carbones à cinq liaisons.
                if hasattr(view, "poser_reference"):
                    view.poser_reference(frames[0] if len(frames) else None)
        except Exception:
            pass

    def _ecran_de_lecture_du_scan(self):
        """Demande à la fenêtre de se disposer pour LIRE le scan qui vient de finir.

        Le panneau ne connaît pas la fenêtre et n'a pas à la connaître : il demande, elle décide.
        Si l'hôte n'a pas cette disposition — un panneau isolé dans un test, par exemple —, il ne
        se passe rien, et c'est très bien ainsi.
        """
        fen = self.window()
        fn = getattr(fen, "ecran_fin_de_scan", None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass

    def _hauteur_utile_du_haut(self) -> int:
        """Hauteur dont le bandeau du haut a RÉELLEMENT besoin, ici et maintenant.

        `self.split.widget(0).sizeHint()` ne peut pas répondre : ce bandeau contient une zone
        défilante, dont le `sizeHint` vaut à peu près la même chose qu'elle soit vide ou pleine.
        C'est la raison pour laquelle le partage se rabattait sur « au moins 30 % de la fenêtre »,
        et c'est ce plancher forfaitaire qui réservait, sur l'onglet Scan, une grande bande vide
        au-dessus des onglets : la configuration y est repliée et le bouton de lancement masqué,
        de sorte que le bandeau n'a plus qu'un bouton à montrer — mais il gardait 30 % de la
        hauteur, prise sur le résultat qu'on était venu regarder.

        On additionne donc ce qui est VISIBLE : le contenu de la zone défilante, puis le bouton de
        lancement s'il est encore là. Un widget masqué n'apporte rien, ce qui est précisément la
        propriété qui manquait.
        """
        h = 0
        inner = getattr(self, "_cfg_inner", None)
        if inner is not None:
            try:
                h += inner.sizeHint().height()
            except RuntimeError:
                return self.split.widget(0).sizeHint().height()
        lanceur = getattr(self, "launch", None)
        if lanceur is not None:
            try:
                if lanceur.isVisible():
                    h += lanceur.sizeHint().height()
            except RuntimeError:
                pass
        return h + 12           # les marges et l'espacement du bandeau

    HAUTEUR_MINIMALE_DU_GRAPHE = 240

    def _ajuster_le_plafond_du_graphe(self) -> None:
        """Le graphe du scan prend la place disponible, sans jamais repousser ce qui le suit.

        DEUX DÉFAUTS OPPOSÉS, ET UNE SEULE CAUSE : UN PLAFOND ÉCRIT EN DUR.

        Sans plafond, le graphe s'étirait et poussait le curseur et les boutons d'animation sous
        le bord — « le graphe est trop grand, je vois pas le bouton animer ». Un plafond de 240
        pixels l'a réglé, tant que le volet des résultats ne faisait que quatre cents pixels. Dès
        qu'il en a fait sept cents, le même plafond a produit le défaut inverse : le graphe ne
        pouvait plus grandir, et les trois cents pixels rendus au résultat sont partis en blancs
        répartis entre les lignes.

        Une hauteur fixe ne peut pas être juste dans les deux cas. On mesure donc ce que les
        AUTRES lignes demandent, et le graphe reçoit le reste — jamais moins que ce qu'il faut
        pour lire une courbe.
        """
        barre = getattr(self, "_scan_scroll", None)
        graphe = getattr(self, "scan_plot", None)
        if barre is None or graphe is None:
            return
        try:
            page = barre.widget()
            mise = page.layout() if page is not None else None
            if mise is None:
                return
            autres = 0
            for k in range(mise.count()):
                item = mise.itemAt(k)
                w = item.widget()
                if w is None or w is graphe or not w.isVisible():
                    continue
                autres += w.sizeHint().height()
            marges = mise.contentsMargins()
            autres += marges.top() + marges.bottom() + mise.spacing() * max(0, mise.count() - 1)
            dispo = barre.viewport().height() - autres
            graphe.setMaximumHeight(max(self.HAUTEUR_MINIMALE_DU_GRAPHE, dispo))
        except RuntimeError:
            return

    def _repartager(self, pour_lecture: bool = False) -> None:
        """Refait le partage des volets SANS rien montrer ni masquer.

        `_give_room_to_results` fait deux choses à la fois : elle fait APPARAÎTRE la zone des
        résultats et le journal du bas, et elle répartit les hauteurs. La première est ce qu'il
        faut au tout premier résultat ; la seconde est tout ce qu'il faut quand on se contente de
        rendre une place libérée.

        Les appeler ensemble a ramené le journal du bas pendant un scan, alors que la page du scan
        montre déjà le sien : deux journaux à l'écran, dont l'un répète l'autre. L'affichage et la
        répartition sont donc séparés ici, et ce qui était visible le reste.
        """
        etat_tabs = self.tabs.isVisible()
        logw = getattr(self, "_logw", None)
        etat_log = logw.isVisible() if logw is not None else None
        self._give_room_to_results(force=True, pour_lecture=pour_lecture)
        self.tabs.setVisible(etat_tabs)
        if logw is not None and etat_log is not None:
            logw.setVisible(etat_log)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._ajuster_le_plafond_du_graphe)

    def _give_room_to_results(self, force: bool = False, pour_lecture: bool = False,
                              pour_configuration: bool = False):
        """Fait apparaître la partie résultats et lui donne sa place.

        `force` REFAIT le partage même s'il a déjà été fait. Sans lui, la place n'était donnée
        qu'une fois par session : en rouvrant un résultat ensuite, le partage gardait les
        proportions du moment — le plus souvent la configuration dépliée en haut — et le scan se
        retrouvait écrasé tout en bas de la fenêtre. Il fallait le savoir et aller tirer la
        séparation à la main, ce que personne ne devine.

        `pour_lecture` dit qu'on vient REGARDER un résultat, pas en préparer un : la configuration
        n'a alors plus besoin que du minimum, et tout le reste va aux figures.
        """
        if self._results_room and not force:
            return
        self._results_room = True
        self.tabs.setVisible(True)
        if getattr(self, "_logw", None) is not None:
            self._logw.setVisible(True)
        h = max(360, self.split.height())
        if pour_configuration:
            # ON PRÉPARE UN CALCUL : C'EST LA CONFIGURATION QU'IL FAUT VOIR.
            #
            # Rendre la zone résultats visible était nécessaire — l'onglet Scan vit dedans — mais
            # lui donner aussitôt toute la place repliait la configuration que l'on venait
            # d'ouvrir pour la remplir. Désigner les atomes faisait disparaître les champs de
            # distances, qu'il fallait aller rechercher à la main.
            top = max(260, int(h * 0.58))
            rest = max(0, h - top)
            self.split.setSizes([top, int(rest * 0.75), rest - int(rest * 0.75)])
            return
        if pour_lecture:
            # La configuration garde de quoi rester identifiable, et les figures prennent le reste.
            # 18 % DE LA FENÊTRE, MAIS JAMAIS PLUS QUE CE QUE LE BANDEAU A À MONTRER.
            #
            # Quand la configuration est repliée il ne lui reste qu'un bouton, et la fraction
            # réserve alors une centaine de pixels de gris. Mesuré : ces pixels ne sont pas pris
            # au journal du bas, qui reçoit au contraire 142 px au lieu de 131 — les trois volets
            # se partagent ce qui reste, donc rétrécir le premier les sert tous les deux.
            top = max(90, min(self._hauteur_utile_du_haut(), max(120, int(h * 0.18))))
            rest = h - top
            self.split.setSizes([top, int(rest * 0.82), int(rest * 0.18)])
            return
        # La configuration ne descend jamais sous la hauteur qu'il lui faut pour être LISIBLE EN ENTIER :
        # les deux listes, les mots-clés et la ligne « vous pourrez ensuite voir ». En dessous, on ne voit
        # plus que la moitié des mots-clés et il faut faire défiler pour savoir ce qu'on a coché.
        # `max(30 % de la fenêtre, …)` réservait de la place à un contenu qui pouvait ne plus
        # être affiché. La hauteur utile, elle, se mesure : elle suit le repli de la configuration
        # et la disparition du bouton de lancement.
        need = max(self._hauteur_utile_du_haut(), 90)
        top = min(need, int(h * 0.55))
        rest = h - top
        self.split.setSizes([top, int(rest * 0.74), int(rest * 0.26)])

    def _show_lobes(self):
        """Construit et affiche les lobes de l'orbitale choisie.

        Appelé par le bouton, par le changement de sélection et, après un calcul, par un `singleShot` : au moment où
        `_finished` tourne, le fil du calcul est encore marqué « en cours » et le maillage serait silencieusement
        sauté (c'était le bug qui empêchait les lobes d'apparaître après un calcul).
        """
        row = self.orb_list.currentRow()
        it = self.orb_list.item(row) if row >= 0 else None
        if it is None or not self.md:
            self.lbl.setText("Choisis d'abord une orbitale dans la liste.")
            return
        if self.thread and self.thread.isRunning():
            QTimer.singleShot(250, self._show_lobes)      # on réessaie dès que le fil est libre
            return
        m = self.get_mol()
        shift = m.coords().mean(axis=0) - self.md.atoms.mean(axis=0)
        fn = self._mesh_job(it.data(Qt.UserRole), self.orb_dens.isChecked(), [(74, 134, 245), (240, 80, 80)], shift,
                             self.orb_quality.currentData() or "normal")
        self._run_mesh(fn)

    def _run_mesh(self, fn):
        ctx = tasks.Ctx([], np.zeros((0, 3)), [], Path(tempfile.gettempdir()))
        self.thread = JobThread(fn, ctx)
        self.lbl.setText("Construction de la surface…")
        self.thread.done.connect(self._mesh_done)
        self.thread.start()

    def _mesh_done(self, res):
        if res.get("meshes") is not None:
            self.get_view().set_meshes(res["meshes"], res.get("meshes_fast"))
            n = res.get("n_tri") or 0
            self.lbl.setText(_tr("Surface prête (%d triangles, normales lissées).") % n if n else _tr("Surface prête."))
        elif res.get("error"):
            self.lbl.setText("⚠ " + res["error"][:200])

    def _show_charges(self):
        t = self.ch_type.currentText()
        q = self.charges.get(t)
        m = self.get_mol()
        if not q or len(q) != len(m.atoms):
            self.lbl.setText("Pas de charges disponibles : lance d'abord un calcul.")
            return
        scale = max(0.05, max(abs(float(v)) for v in q))
        for a, v in zip(m.atoms, q):
            a.note = f"{v:+.2f}"
            a.note_color = charge_color(v, scale)
        m.changed("geom")
        self.lbl.setText(_tr("Charges %s : bleu = positif, rouge = négatif (saturation à "
                             "±%.2f e).") % (t, scale))

    def _show_fukui(self, key):
        t = self.ch_type.currentText()
        d = self.fukui.get(t) or (next(iter(self.fukui.values())) if self.fukui else None)
        m = self.get_mol()
        if not isinstance(d, dict) or key not in d or len(d[key]) != len(m.atoms):
            self.lbl.setText("Pas de Fukui : lance « Fukui + charges ».")
            return
        vals = d[key]
        scale = max(0.02, max(abs(float(v)) for v in vals))
        for a, v in zip(m.atoms, vals):
            a.note = f"{v:+.2f}"
            a.note_color = charge_color(v, scale)
        m.changed("geom")
        self.lbl.setText(_tr("%s (%s) : bleu = valeur positive, rouge = négative (saturation à "
                             "±%.2f).") % (key, t, scale))

    def _show_fukui_lobes(self):
        if not self.md:
            self.lbl.setText("Lobes : il faut un fichier molden (xtb GFN1/GFN2).")
            return
        m = self.get_mol()
        shift = m.coords().mean(axis=0) - self.md.atoms.mean(axis=0)
        md, h = self.md, orbitals.homo_index(self.md)

        def fn(ctx):
            meshes = []
            for oi, col in ((h, (57, 181, 74)), (h + 1, (255, 152, 0))):
                for lobe in orbitals.build_lobes(md, oi, True):
                    meshes.append({"tris": lobe["tris"] + shift.astype(np.float32), "normals": lobe["normals"],
                                   "color": col, "alpha": 215})
            return {"kind": "mesh", "meshes": meshes}
        self._run_mesh(fn)

    def _clear_notes(self):
        m = self.get_mol()
        for a in m.atoms:
            a.note, a.note_color = "", None
        m.changed("geom")
        self.get_view().set_meshes([])

    # ------------------------------------------------------------ IR : sélection, animation, export, mode imaginaire
    def _ir_scale(self, v):
        self.spec.scale = v
        self.spec.update()

    def _ir_trans(self, on):
        self.spec.transmittance = on
        self.spec.update()

    def _mode_picked(self, k):
        if k is None or k < 0 or k >= len(self.vibs):
            return
        self.spec.sel = k
        self.spec.update()
        self.modes.blockSignals(True)
        self.modes.setCurrentRow(k)
        self.modes.blockSignals(False)
        v = self.vibs[k]
        self.lbl.setText(f"Mode {v.freq * self.spec.scale:.1f} cm⁻¹" + (_tr(" (imaginaire)") if v.freq < 0 else "") + _tr(" — « Animer » pour le voir"))
        if self.get_view()._anim_timer.isActive():              # animation en cours : on passe directement au mode choisi
            self.get_view().stop_frames()
            self._animate()

    def _animate(self, restart_only: bool = False):
        k = self.spec.sel
        self.amp_lbl.setText(f"{self.amp.value() / 100:.2f} Å".replace(".", ","))
        if restart_only and not self.get_view()._anim_timer.isActive():
            return
        if k < 0 or k >= len(self.vibs):
            self.lbl.setText("Choisis d'abord un mode (clic sur le spectre ou dans la liste).")
            return
        v = self.vibs[k]
        m = self.get_mol()
        x0 = m.coords()
        d = np.array(v.disp)
        if not v.disp or d.shape != x0.shape:
            self.lbl.setText("Pas de déplacements pour ce mode.")
            return
        a = self.amp.value() / 100.0
        frames = [x0 + a * d * math.sin(2 * math.pi * t / 24) for t in range(24)]
        self.get_view().play_frames(frames, 24)
        self.spec.set_animating(True)

    def _save_ir(self):
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le spectre IR"), "spectre_IR.png", "Image PNG (*.png)")
        if f:
            ok = self.spec.save_png(f, 600)
            self.lbl.setText(_tr("Image enregistrée (600 dpi).") if ok else _tr("Échec de l'enregistrement."))

    def _follow_imag(self):
        neg = [v for v in self.vibs if v.freq < -5.0 and v.disp]
        if not neg:
            QMessageBox.information(self, _tr("Mode imaginaire"), "Aucune fréquence imaginaire avec déplacements disponibles.")
            return
        v = min(neg, key=lambda x: x.freq)
        m = self.get_mol()
        d = np.array(v.disp)
        if d.shape != m.coords().shape:
            return
        m.push_undo()
        m.set_coords(m.coords() + 0.35 * d)                 # on quitte le point selle, puis on ré-optimise en tight
        m.changed("geom")
        self.extra["tight"] = True
        self.task = "freq" if self._level_tuple()[0] == "xtb" else "optfreq"
        self._refresh_buttons()
        self.run_current()

    # ------------------------------------------------------------ scan : image courante / animation
    def _scan_pick(self, k):
        if not self.scan_frames or k < 0 or k >= len(self.scan_frames):
            return
        self.scan_plot.cur = k
        self.scan_plot.update()
        self.scan_slider.blockSignals(True)
        self.scan_slider.setValue(k)
        self.scan_slider.blockSignals(False)
        v = self.get_view()
        if getattr(v, "_anim", None):
            v.stop_frames()
            self.b_play.setText("▶ Animer")
        # LES LIAISONS SUIVENT AUSSI QUAND ON DÉPLACE LE CURSEUR À LA MAIN.
        #
        # Elles ne le faisaient que pendant l'animation automatique : en poussant le curseur
        # jusqu'au bout, on voyait la géométrie finale avec les liaisons du DÉBUT du scan — une
        # molécule dont les bâtons ne correspondent plus à rien, et c'est justement la position du
        # curseur où l'on regarde le plus attentivement.
        if hasattr(v, "dynamic_bonds"):
            v.dynamic_bonds = True
            if hasattr(v, "poser_reference") and self.scan_frames:
                v.poser_reference(self.scan_frames[0])
        v.show_frame(self.scan_frames[k])

    @staticmethod
    def _interpolate(frames, per: int = 4):
        """Insère `per` structures entre deux images calculées.

        Un scan de 30 images jouées à la suite saute d'une géométrie à l'autre ; l'œil voit des à-coups. En
        interpolant linéairement les coordonnées, le mouvement devient continu — c'est ce que fait la version
        mobile. Ces structures intermédiaires ne servent QU'À l'animation : elles ne sont jamais présentées comme
        des géométries calculées, et le curseur comme le graphique restent sur les images réelles.
        """
        if len(frames) < 2:
            return list(frames)
        # Le type est forcé ICI AUSSI : cette fonction est appelée depuis plusieurs chemins, et
        # celui qui relit un résultat du disque rendait des listes.
        frames = [np.asarray(f, float) for f in frames]
        out = []
        for a, b in zip(frames[:-1], frames[1:]):
            for q in range(per):
                f = q / float(per)
                out.append(a * (1.0 - f) + b * f)
        out.append(frames[-1])
        return out

    def _export_animation(self):
        """Enregistre le chemin du scan en GIF animé (ou en MP4 si un codeur vidéo est disponible).

        Les images sont prises DANS LA VUE 3D telle qu'elle est réglée — style, couleurs, orbitales
        affichées, angle choisi — pour que le film ressemble à ce qu'on a sous les yeux plutôt qu'à un
        rendu générique. Le GIF ne demande rien d'autre que Pillow, déjà embarqué ; le MP4 réclame un
        codeur vidéo, et n'est proposé que s'il répond.
        """
        from PySide6.QtWidgets import QFileDialog
        if not self.scan_frames:
            QMessageBox.information(self, "Animation", "Lance d'abord un scan.")
            return
        has_mp4 = False
        try:
            import imageio_ffmpeg                      # noqa: F401
            import imageio                             # noqa: F401
            has_mp4 = True
        except Exception:
            pass
        filt = _tr("GIF animé (*.gif)") + (";;Vidéo MP4 (*.mp4)" if has_mp4 else "")
        path, chosen = QFileDialog.getSaveFileName(self, _tr("Enregistrer l'animation"), "scan.gif", filt)
        if not path:
            return
        mp4 = path.lower().endswith(".mp4") or "MP4" in (chosen or "")
        if mp4 and not path.lower().endswith(".mp4"):
            path += ".mp4"
        if not mp4 and not path.lower().endswith(".gif"):
            path += ".gif"
        view = self.get_view()
        keep = int(self.scan_slider.value())
        frames = []
        prog = self.bar
        prog.setRange(0, len(self.scan_frames))
        try:
            for k, fr in enumerate(self.scan_frames):
                view.show_frame(fr)
                self.scan_plot.cur = k
                QApplication.processEvents()
                view.repaint()          # on force le redessin : sans cela deux images peuvent être prises
                img = view.grab().toImage().convertToFormat(QImage.Format_RGB888)
                # Les codeurs vidéo veulent des dimensions multiples de 16 ; sinon ils redimensionnent
                # eux-mêmes et l'image sort étirée.
                step = 16 if mp4 else 2
                w = img.width() - img.width() % step
                h = img.height() - img.height() % step
                buf = img.copy(0, 0, w, h)
                arr = np.frombuffer(buf.constBits(), dtype=np.uint8,
                                    count=buf.sizeInBytes()).reshape(h, buf.bytesPerLine() // 3, 3)
                frames.append(np.ascontiguousarray(arr[:, :w, :]))
                prog.setValue(k + 1)
            if mp4:
                import imageio
                imageio.mimwrite(path, frames, fps=12, quality=8)
            else:
                from PIL import Image
                # ---- GIF : 256 couleurs, et UNE SEULE palette pour toutes les images.
                #
                # Quantifiée séparément, chaque image reçoit sa propre palette : deux images voisines
                # peuvent alors tomber sur des octets identiques, et l'enregistreur les fusionne — dix
                # images calculées ressortaient en sept, c'est-à-dire que des étapes du chemin
                # disparaissaient du film. Une palette commune, tirée de l'ensemble des images, évite la
                # fusion et supprime au passage le scintillement de teinte d'une image à l'autre.
                ims = [Image.fromarray(a) for a in frames]
                ref = Image.fromarray(np.concatenate(frames[:: max(1, len(frames) // 8)], axis=0))
                pal = ref.convert("P", palette=Image.ADAPTIVE, colors=255)
                ims = [im.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for im in ims]
                ims[0].save(path, save_all=True, append_images=ims[1:], duration=80, loop=0,
                            optimize=False, disposal=2)
        except Exception as e:
            QMessageBox.warning(self, "Animation", _tr("L'enregistrement a échoué : %s") % tr_erreur(e))
            return
        finally:
            prog.setRange(0, 1)
            prog.setValue(0)
            self.scan_slider.setValue(keep)
            self._scan_pick(keep)
        QMessageBox.information(self, "Animation",
                                _tr("%d images enregistrées dans %s.") % (len(frames), Path(path).name))

    def _basculer_fusion(self, actif: bool):
        """Passe le graphe de scan d'un panneau par série à un graphe unique, ou l'inverse."""
        self.scan_plot.fusionner = bool(actif)
        self.scan_plot.update()

    #: Sous cette durée, raccourcir l'intervalle n'accélère plus rien : le temps est pris par le
    #: redessin de la vue 3D et du graphe, pas par l'attente. C'est le plancher au-delà duquel il
    #: faut sauter des images plutôt que battre plus vite.
    PLANCHER_ANIMATION = 25

    def _facteur_animation(self):
        try:
            return float(self.scan_vitesse.currentData() or 1.0)
        except Exception:
            return 1.0

    def _pas_animation(self):
        """Durée d'affichage d'une image, en millisecondes.

        Au ralenti, on allonge simplement l'attente. En accéléré on ne descend pas sous le
        plancher : demander 10 ms à un cycle qui en met 30 à se dessiner ne change rien, ce qui
        donnait un « quatre fois plus vite » sans effet visible alors que le ralenti fonctionnait.
        L'accélération se fait alors en sautant des images — voir `_saut_animation`.
        """
        facteur = self._facteur_animation()
        # L'INTERVALLE SE RÈGLE AVEC LE SAUT, pour que la durée totale suive exactement le
        # facteur demandé. Les fixer séparément donnait un « deux fois plus vite » qui allait en
        # fait 3,2 fois plus vite, le plancher ayant allongé l'attente pendant que le saut la
        # raccourcissait : deux corrections appliquées au même réglage sans se connaître.
        return max(1, int(round(40.0 * facteur * self._saut_animation())))

    def _saut_animation(self):
        """Nombre d'images avancées à chaque battement : 1 au ralenti, davantage en accéléré.

        Sauter des images raccourcit réellement la durée du défilement, ce que l'intervalle ne
        pouvait plus faire. Le mouvement reste lisible : à deux images par battement on garde
        douze positions par seconde, assez pour suivre une déformation.
        """
        import math
        facteur = self._facteur_animation()
        vise = 40.0 * facteur
        if vise >= self.PLANCHER_ANIMATION:
            return 1
        return max(1, int(math.ceil(self.PLANCHER_ANIMATION / vise)))

    def _scan_vitesse_changee(self):
        """Change la cadence SANS interrompre l'animation en cours."""
        if getattr(self, "_play_timer", None) is not None and self._play_timer.isActive():
            self._play_timer.setInterval(self._pas_animation())

    def _aller_au_sommet(self):
        """Met le curseur sur l'image la plus haute du chemin, et la montre en 3D."""
        if self._sommet_image is None:
            return
        i = max(0, min(int(self._sommet_image), self.scan_slider.maximum()))
        self.scan_slider.setValue(i)
        self._scan_pick(i)

    def _scan_play(self):
        """Joue le chemin comme une vidéo : la 3D, le curseur et le point sur la courbe avancent ensemble.

        Avant, l'animation était confiée au minuteur de la vue 3D : la molécule bougeait, mais la barre restait
        immobile et le point d'énergie aussi, si bien qu'on ne savait pas où l'on en était sur le profil. Ici,
        c'est le panneau qui mène la danse et qui pousse chaque image aux trois endroits à la fois.
        """
        view = self.get_view()
        if self._play_timer.isActive():
            self._scan_stop_play()
            return
        if len(self.scan_frames) < 2:
            return
        self._play_seq = self._scan_sequence()
        if len(self._play_seq) < 2:
            return
        # L'ANIMATION REPREND OÙ ELLE S'EST ARRÊTÉE.
        #
        # Elle repartait de la première image à chaque relance : s'arrêter sur le sommet pour le
        # regarder, puis relancer, ramenait au début du chemin — c'est-à-dire exactement à l'endroit
        # qu'on ne voulait pas revoir. On cherche donc dans la suite densifiée la position qui
        # correspond à l'image affichée, et l'on repart de là.
        courante = int(getattr(self.scan_plot, "cur", 0) or 0)
        self._play_i = 0
        if 0 < courante < len(self.scan_frames) - 1:
            for j, (_c, pos) in enumerate(self._play_seq):
                if pos >= courante:
                    self._play_i = j
                    break
        view.stop_frames()
        view.dynamic_bonds = True                 # les liaisons suivent les distances de chaque image
        if hasattr(view, "poser_reference") and self.scan_frames:
            view.poser_reference(self.scan_frames[0])
        self.b_play.setText("■ Arrêter l'animation")
        self._play_timer.start(self._pas_animation())

    def _scan_stop_play(self):
        self._play_timer.stop()
        v = self.get_view()
        # On NE repasse PAS en liaisons figées : l'image affichée reste celle du scan, et ses
        # liaisons doivent continuer de lui correspondre. Les remettre à celles du départ au moment
        # où l'on arrête l'animation pour regarder de près est exactement le contraire de ce qu'on
        # veut à cet instant.
        v.stop_frames()
        self.scan_plot.set_cursor(None)
        self.b_play.setText("▶ Animer")
        if self.scan_frames:
            v.show_frame(self.scan_frames[min(self.scan_plot.cur, len(self.scan_frames) - 1)])

    def _play_tick(self):
        if not self._play_seq:
            self._scan_stop_play()
            return
        coords, pos = self._play_seq[self._play_i]
        v = self.get_view()
        v.show_frame(coords)
        self.scan_plot.set_cursor(pos)
        k = int(round(pos))
        if 0 <= k < len(self.scan_frames) and k != self.scan_slider.value():
            self.scan_slider.blockSignals(True)
            self.scan_slider.setValue(k)
            self.scan_slider.blockSignals(False)
            self.scan_plot.cur = k
        self._play_i = (self._play_i + self._saut_animation()) % len(self._play_seq)

    def _scan_sequence(self):
        """Suite (coordonnées, position en index d'image) de l'aller-retour, densifiée là où ça change vite.

        Un pas constant donne une vidéo qui paraît saccadée exactement là où elle est intéressante : à la
        chute d'énergie, deux images calculées voisines sont très éloignées géométriquement. On insère donc
        d'autant plus d'images intermédiaires que le saut d'énergie — ou de géométrie — est grand entre deux
        images réelles.
        """
        F = self.scan_frames
        e = list(self.scan_plot.e) or [0.0] * len(F)
        de = [abs(e[i + 1] - e[i]) for i in range(len(F) - 1)] or [0.0]
        # On mesure aussi le mouvement des atomes AUTRES que la paire scannée : celle-ci avance d'un pas
        # constant par construction, donc elle ne distingue rien. Ce sont les réarrangements du reste de la
        # molécule — ceux qui accompagnent la chute d'énergie — qui demandent des images supplémentaires.
        pair = set(getattr(self, "scan_pair", ()) or ())
        rest = [k for k in range(len(F[0])) if k not in pair] or list(range(len(F[0])))
        dg = [float(np.abs(F[i + 1][rest] - F[i][rest]).max()) for i in range(len(F) - 1)]
        emax, gmax = max(de) or 1.0, max(dg) or 1.0
        seq = []
        for i in range(len(F) - 1):
            share = max(de[i] / emax, dg[i] / gmax)
            n = int(round(3 + 12 * share))                 # de 3 à 15 images intermédiaires
            for q in range(n):
                f = q / float(n)
                seq.append((F[i] * (1.0 - f) + F[i + 1] * f, i + f))
        seq.append((F[-1], float(len(F) - 1)))
        # La lecture REPART DU DÉBUT, elle ne se rejoue pas à l'envers. Un chemin de réaction a un sens : le
        # dérouler en marche arrière montre une réaction qui n'a pas lieu et brouille ce qu'on regarde. On
        # marque juste un temps d'arrêt sur la dernière image avant de reprendre au départ.
        return seq + [seq[-1]] * 12

    def _scan_refine(self):
        """Relance un scan serré autour du point le plus haut, pour isoler le maximum.

        Le profil donne la position du sommet à la résolution du scan : avec 30 images entre 1,5 et 3 Å, on ne
        sait pas mieux que ±0,05 Å. En repartant de l'image qui précède le sommet et en demandant 50 images
        jusqu'à celle qui le suit, on obtient le même sommet à quelques millièmes d'ångström.
        """
        e = list(self.scan_plot.e)
        d = list(self.scan_plot.d)
        if len(e) < 3 or not self.scan_frames:
            QMessageBox.information(self, "Affiner", "Lance d'abord un scan complet.")
            return
        k = int(np.argmax(e))
        k0, k1 = max(0, k - 1), min(len(e) - 1, k + 1)
        if k0 == k1:
            return
        m = self.get_mol()
        m.push_undo()
        m.set_coords(self.scan_frames[k0])
        m.changed("geom")
        self.scan_d.setValue(round(float(d[k1]), 3))
        self.scan_n.setValue(50)
        self.scan_info.setText(
            _tr("Affinage : sommet repéré vers <b>%.3f Å</b> (%.1f kJ/mol). Nouveau scan de <b>%.3f</b> à "
            "<b>%.3f Å</b> en 50 images.") % (d[k], e[k], d[k0], d[k1]))
        self.scan_info.setTextFormat(Qt.RichText)
        self.run_scan()

    def _scan_apply(self):
        if not self.scan_frames:
            return
        m = self.get_mol()
        k = self.scan_plot.cur
        vue = self.get_view()
        # LES LIAISONS DE L'IMAGE APPLIQUÉE, ET NON CELLES DU DÉPART.
        #
        # On les demande AVANT d'arrêter l'animation : c'est elle qui porte la référence d'où se
        # déduit ce qui a changé. Sans cela, on applique la géométrie de l'arrivée en gardant la
        # table du départ, et le produit se retrouve avec une double liaison entre deux carbones à
        # 1,54 Å, en plus de celle qui vient de se former — un carbone à cinq liaisons.
        liaisons = None
        try:
            if hasattr(vue, "liaisons_de_l_image"):
                liaisons = vue.liaisons_de_l_image(self.scan_frames[k])
        except Exception:
            liaisons = None
        vue.stop_frames()
        m.push_undo()
        m.set_coords(self.scan_frames[k])
        if liaisons is not None:
            m.bonds = liaisons
            m.changed("bonds")
        m.changed("geom")


def _xtb_sp(ctx: tasks.Ctx, s: xtb.XtbSettings) -> Dict:
    r = xtb.run(ctx.workdir, xtb.base_args(s, ctx.elements), tasks._xyz(ctx), {}, s.cores, ctx.log, ctx.cancel, ctx.holder)
    res = {"kind": "sp", "code": r.code, "out": r.out, "charges": tasks._chdict(xtb.parse_charges(r.out, ctx.workdir, len(ctx.elements)))}
    res.update(tasks._energies(r.out))
    if r.code != 0:
        res["error"] = tasks._fail(r)
    return res
