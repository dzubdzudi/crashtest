"""Cartes QTAIM pilotables : on choisit le plan, on le déplace, on l'oriente, on y coupe.

POURQUOI CE FICHIER EXISTE
--------------------------
Les cartes de densité et de laplacien étaient des images. Elles étaient justes, mais le plan de coupe
était choisi par le programme — celui du contact le plus fort — et rien ne permettait d'en changer :
ni le déplacer, ni l'incliner, ni couper ailleurs. Or une carte QTAIM ne se lit pas comme une
photographie : elle se lit en la promenant. On cherche le plan qui contient à la fois le doublet libre
et l'hydrogène, on glisse d'un demi-ångström pour voir si la concentration de charge suit, on bascule
de quinze degrés pour vérifier qu'un col n'est pas un artefact d'orientation. Une carte qu'on ne peut
pas bouger ne répond qu'à la question que le programme a posée.

CE QUI REND LA CHOSE POSSIBLE
-----------------------------
Une grille de 64 points se calcule en 0,11 s et une grille fine de 240 points en 1,4 s. On affiche donc
la grossière pendant qu'on manipule et la fine dès qu'on s'arrête, et le calcul se fait hors du fil de
l'interface. Le tout repose sur `plane_fields`, qui rend déjà ρ, ∇²ρ, |∇ρ|, le gradient réduit et le
hessien complet pour le prix d'une seule passe.

CE QUI N'EST PAS TOUCHÉ
-----------------------
Ni le moteur 2D, ni le moteur 3D, ni la vue sur laquelle on dessine. Ce fichier est un visualiseur à
part : il lit des champs et peint avec QPainter.
"""
from __future__ import annotations

import atexit
import math
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PySide6.QtCore import (QLineF, QPointF, QRectF, QSize, Qt, QThread, QTimer,
                            Signal)
from PySide6.QtGui import (QBrush, QColor, QFont, QImage, QKeySequence, QPainter, QPen, QPixmap,
                           QShortcut)
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy, QSlider, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)

from lilian.chem import elements
from lilian.dock import qtaimmm_figs as G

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


BOHR = 0.52917721092

#: Grille employée pendant qu'on manipule, puis à l'arrêt. La première doit tenir sous le dixième de
#: seconde, sinon le déplacement se fait par à-coups ; la seconde est celle qu'on regarde vraiment.
N_RAPIDE = 64
N_FINE = 240

#: Borne de l'échelle NCI, en unités atomiques. C'est celle des publications ; la changer rendrait
#: les cartes de Lilian incomparables aux leurs.
NCI_LIM = 0.05

#: Domaine du gradient réduit où la carte NCI porte de l'information. En deçà de `NCI_S_PLEIN` la
#: couleur est pleine ; au-delà de `NCI_S_FIN` il ne reste que du blanc. Le seuil de 0,5 est celui
#: qu'emploient les isosurfaces NCI publiées.
NCI_S_PLEIN = 0.5
NCI_S_FIN = 0.9

#: Et le second critère : au-delà de cette densité on n'est plus dans une interaction mais dans une
#: liaison. 0,05 u.a. est le seuil employé par NCIPLOT et par les articles.
NCI_RHO_PLEIN = 0.05
NCI_RHO_FIN = 0.08


# ===================================================================================================
#  Calcul des champs, hors du fil de l'interface
# ===================================================================================================
#: Fils de calcul en cours, gardés ici et NON par la vue.
#:
#: POURQUOI CE N'EST PAS UN DÉTAIL. Un QThread détruit alors qu'il tourne encore fait tomber tout le
#: processus — « QThread: Destroyed while thread is still running », puis un arrêt brutal, sans trace
#: Python exploitable et, sous Windows, avec une violation d'accès. Si le fil a la vue pour parent,
#: fermer la page pendant qu'une grille se calcule le détruit en plein travail : c'est le geste le
#: plus naturel du monde, et il suffisait à tuer Lilian. Le fil n'a donc pas de parent, il se
#: retire d'ici en terminant, et la vue peut disparaître sans l'emporter. Qt coupe de lui-même la
#: liaison vers une vue détruite, si bien que le résultat tombe simplement dans le vide.
_FILS: set = set()


class CalculChamps(QThread):
    """Calcule les champs d'un plan. Un jeton accompagne le résultat.

    Le jeton n'est pas une précaution de style : en bougeant la souris on lance plusieurs calculs, ils
    ne finissent pas dans l'ordre où ils ont été lancés, et sans lui une grille grossière arrivée en
    retard viendrait effacer la grille fine déjà affichée.
    """

    fini = Signal(object, int)

    def __init__(self, md, plane: Dict, hu: float, hv: float, n: int, jeton: int, parent=None):
        super().__init__(None)                 # SANS PARENT : voir _FILS ci-dessus
        self.md, self.plane = md, plane
        self.hu, self.hv, self.n, self.jeton = hu, hv, n, jeton

    def run(self):
        try:
            f = G.plane_fields(self.md, self.plane, self.hu, self.hv, self.n)
        except Exception as e:                      # un plan dégénéré ne doit pas tuer la fenêtre
            f = {"erreur": str(e)}
        self.fini.emit(f, self.jeton)


# ===================================================================================================
#  Géométrie du plan
# ===================================================================================================
def plan_depuis_trois_atomes(P: np.ndarray, i: int, j: int, k: int) -> Optional[Dict]:
    """Plan passant par trois atomes, centré sur leur barycentre.

    C'est la façon normale de définir une coupe en QTAIM, et celle qu'emploient les articles : « plan
    O–H···N ». Trois atomes alignés ne définissent pas de plan ; on le dit plutôt que de rendre un
    repère arbitraire qui donnerait une carte fausse sans prévenir.
    """
    a, b, c = P[i], P[j], P[k]
    u = b - a
    nu = np.linalg.norm(u)
    if nu < 1e-6:
        return None
    u = u / nu
    w = c - a
    w = w - np.dot(w, u) * u
    if np.linalg.norm(w) < 1e-3:
        return None
    v = w / np.linalg.norm(w)
    return {"origin": (a + b + c) / 3.0, "u": u, "v": v, "n": np.cross(u, v)}


def plan_principal(P: np.ndarray, masque: Optional[np.ndarray] = None) -> Dict:
    """Plan moyen d'un groupe d'atomes : les deux directions où ils s'étalent le plus.

    Pour un ligand plat — un cycle aromatique, une amide — c'est le plan de la molécule, et c'est
    presque toujours celui qu'on veut voir en premier.
    """
    Q = P[masque] if masque is not None and masque.any() else P
    c = Q.mean(axis=0)
    _w, vecs = np.linalg.eigh(np.cov((Q - c).T))
    u, v, n = vecs[:, 2], vecs[:, 1], vecs[:, 0]       # étalement décroissant ; n = normale
    return {"origin": c, "u": u, "v": v, "n": np.cross(u, v)}


def plan_axe(P: np.ndarray, axe: str) -> Dict:
    base = {"xy": ((1, 0, 0), (0, 1, 0)), "xz": ((1, 0, 0), (0, 0, 1)),
            "yz": ((0, 1, 0), (0, 0, 1))}[axe]
    u = np.array(base[0], float)
    v = np.array(base[1], float)
    return {"origin": P.mean(axis=0), "u": u, "v": v, "n": np.cross(u, v)}


def _rot(axe: np.ndarray, angle: float) -> np.ndarray:
    """Matrice de rotation d'un angle (radians) autour d'un axe unitaire (Rodrigues)."""
    a = np.asarray(axe, float)
    a = a / (np.linalg.norm(a) or 1.0)
    c, s = math.cos(angle), math.sin(angle)
    K = np.array([[0.0, -a[2], a[1]], [a[2], 0.0, -a[0]], [-a[1], a[0], 0.0]])
    return np.eye(3) * c + s * K + (1.0 - c) * np.outer(a, a)


def tourner_plan(plane: Dict, axe: str, angle_deg: float) -> Dict:
    """Fait tourner le repère du plan autour de l'un de ses propres axes.

    Autour de `n`, la carte tourne sur elle-même. Autour de `u` ou de `v`, elle BASCULE : c'est cela,
    orienter une coupe, et c'est le geste qui dit si un col de densité est réel ou s'il n'était qu'un
    effet de l'angle choisi.
    """
    a = {"u": plane["u"], "v": plane["v"], "n": plane["n"]}[axe]
    R = _rot(np.asarray(a, float), math.radians(angle_deg))
    out = dict(plane)
    for cle in ("u", "v", "n"):
        out[cle] = R @ np.asarray(plane[cle], float)
    return out


def decaler_plan(plane: Dict, d: float) -> Dict:
    out = dict(plane)
    out["origin"] = np.asarray(plane["origin"], float) + d * np.asarray(plane["n"], float)
    return out


def glisser_plan(plane: Dict, du: float, dv: float) -> Dict:
    out = dict(plane)
    out["origin"] = (np.asarray(plane["origin"], float)
                     + du * np.asarray(plane["u"], float) + dv * np.asarray(plane["v"], float))
    return out


# ===================================================================================================
#  Champs affichables
# ===================================================================================================
#: clé → (nom affiché, unité, aide courte)
CHAMPS = [
    ("rho", "Densité ρ", "u.a.",
     "Là où il y a des électrons. Échelle logarithmique : ρ varie d'un facteur mille entre un noyau "
     "et une interface, et en linéaire tout ce qui n'est pas un noyau serait noir."),
    ("lap", "Laplacien ∇²ρ", "u.a.",
     "La courbure de la densité. Rouge : charge concentrée (doublets libres, liaisons covalentes). "
     "Bleu : charge dépeuplée (couches fermées, liaisons hydrogène). Le trait noir est ∇²ρ = 0."),
    ("nci", "NCI — sign(λ₂)·ρ", "u.a.",
     "La nature de l'interaction, et non sa seule présence. Bleu : attractif et dirigé. Vert : van "
     "der Waals. Rouge : gêne stérique. C'est le signe de λ₂ qui fait la distinction."),
    ("s", "Gradient réduit s", "—",
     "Il s'effondre vers zéro là où la densité devient plate entre deux fragments, c'est-à-dire "
     "exactement là où ils interagissent sans être liés."),
    ("grad", "Norme du gradient |∇ρ|", "u.a.",
     "Nulle aux points critiques et aux noyaux. Utile pour situer les points critiques à l'œil : ils "
     "sont les creux de cette carte."),
]


def champ_valeurs(cle: str, fields: Dict) -> np.ndarray:
    if cle == "nci":
        return np.sign(G.lambda2_plan(fields)) * fields["rho"]
    return fields[cle]


def champ_couleurs(cle: str, val: np.ndarray, fields: Dict, plane: Dict, cl: Dict,
                   borne: Optional[float] = None) -> np.ndarray:
    if cle == "rho":
        return G.couleurs_log(val)
    if cle == "grad":
        return G.couleurs_log(val, lo=1e-3, hi=2.0)
    if cle == "s":
        # Seul le domaine bas porte de l'information : au-delà de 2 on est dans la queue de la
        # densité, qui occupe la quasi-totalité de l'image et n'apprend rien.
        t = np.clip(np.asarray(val, float) / 2.0, 0.0, 1.0)
        out = np.empty(t.shape + (3,))
        out[..., 0] = 40 + 215 * t
        out[..., 1] = 60 + 195 * t
        out[..., 2] = 120 + 135 * t
        return out.astype(np.uint8)
    if cle == "nci":
        # ±0,05 u.a., la borne consacrée des figures NCI, et non un percentile. Une borne tirée des
        # données serait fixée par les noyaux, où sign(λ₂)·ρ vaut l'unité : toute la zone
        # d'interaction, qui vit entre 0,001 et 0,03, tomberait dans le même blanc. En gardant la
        # borne de la littérature, une carte de Lilian se compare directement à celle d'un article.
        rgb = G.couleurs_div(-np.asarray(val, float), borne or NCI_LIM).astype(float)
        # ON MASQUE CE QUI N'EST PAS UNE INTERACTION. Sans ce masque la carte est entièrement
        # saturée : sign(λ₂)·ρ dépasse 0,05 partout autour des noyaux et dans les liaisons
        # covalentes, qui occupent presque toute l'image, et il ne reste que deux aplats. En trois
        # dimensions, la figure NCI ne montre que l'isosurface du gradient réduit, c'est-à-dire
        # exactement le domaine où s est faible ; dans un plan, la même restriction s'écrit comme un
        # fondu vers le blanc. Ce qui subsiste est ce dont la figure parle.
        s = np.asarray(fields["s"], float)
        rho = np.asarray(fields["rho"], float)
        garde = np.clip((NCI_S_FIN - s) / max(NCI_S_FIN - NCI_S_PLEIN, 1e-6), 0.0, 1.0)
        # ET densité faible : c'est le second critère, et il est indispensable. Le gradient réduit
        # s'effondre aussi AU MILIEU D'UNE LIAISON COVALENTE, où la densité est plate par symétrie :
        # avec le seul critère sur s, les liaisons du ligand ressortent en bleu intense et occupent
        # la carte, alors qu'une figure NCI parle de ce qui n'est PAS une liaison. Le seuil de
        # 0,05 u.a. est celui des publications.
        garde = garde * np.clip((NCI_RHO_FIN - rho) / max(NCI_RHO_FIN - NCI_RHO_PLEIN, 1e-9), 0.0, 1.0)
        garde = garde[..., None]
        return (rgb * garde + 255.0 * (1.0 - garde)).astype(np.uint8)
    lim = borne or G.field_limit(val, plane, cl, fields)
    # Le laplacien se lit rouge pour une charge CONCENTRÉE, donc pour ∇²ρ négatif : l'échelle est
    # prise à l'envers, comme dans la figure fixe, pour que les deux se comparent.
    return G.couleurs_div(val if cle == "lap" else -val, lim)


def niveaux_pour(cle: str, jeu: str, val: np.ndarray) -> List[float]:
    if jeu == "aucun":
        return []
    if cle == "rho":
        return [0.002, 0.01, 0.05, 0.1, 0.2] if jeu != "serre" else \
            [0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.4]
    if cle == "lap":
        return list(G.BADER_LEVELS)
    if cle == "nci":
        # PAS DE NIVEAU ZÉRO ICI. Sur une carte de sign(λ₂)·ρ, le zéro est le lieu où λ₂ change de
        # signe : il passe partout, y compris dans le vide entre les fragments, et le tracer couvrait
        # la carte d'un lacis noir qui masquait justement les interactions qu'on vient d'isoler. Sur
        # une carte de laplacien, au contraire, la ligne ∇²ρ = 0 sépare concentration et déplétion
        # de charge : elle y est l'information principale. Même tracé, sens opposé.
        return [-0.02, -0.01, 0.01, 0.02] if jeu == "serre" else []
    if cle == "s":
        return [0.3, 0.5, 1.0]
    fini = np.asarray(val, float)
    fini = fini[np.isfinite(fini)]
    if not fini.size:
        return []
    return list(np.percentile(fini, [20, 40, 60, 80]))


# ===================================================================================================
#  La vue
# ===================================================================================================
class VueCarte(QWidget):
    """Peint un champ dans un plan, et se laisse piloter à la souris.

    Souris, dans l'ordre d'usage :
      · glisser            → déplacer la coupe dans son propre plan
      · molette            → zoom
      · Maj + glisser      → faire tourner la carte sur elle-même
      · Ctrl + glisser     → BASCULER le plan (c'est l'orientation, pas la rotation)
      · Maj + molette      → avancer ou reculer la coupe le long de sa normale
      · clic sur un point critique → il est désigné

    Le retour visuel est immédiat même quand le calcul ne l'est pas : tant qu'une nouvelle grille
    n'est pas arrivée, l'ancienne image est redessinée à sa vraie place dans le nouveau cadrage. Pour
    un déplacement ou un zoom, c'est exact — c'est la même coupe, vue par une autre fenêtre ; seule
    la bande nouvellement découverte reste vide, et elle se remplit à l'arrivée du calcul.
    """

    plan_change = Signal()
    survole = Signal(object)
    cp_designe = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 340)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.md = None
        self.cl: Dict = {}
        self.cps: List = []
        self.iface: List = []
        self.plane: Optional[Dict] = None
        self.hu, self.hv = 4.0, 3.2
        self.champ = "rho"
        self.jeu_niveaux = "usuel"
        self.borne: Optional[float] = None
        self.n_fine = N_FINE
        self.montrer_atomes = True
        self.montrer_cps = True
        self.montrer_squelette = True
        self.cp_choisi = -1
        self.fields: Optional[Dict] = None
        self._img: Optional[QImage] = None
        self._img_ext = None                 # étendue à laquelle l'image correspond
        self._img_origin = None              # origine du plan au moment du calcul
        self._segments: List[Tuple[float, float, float, float]] = []
        self._fil: Optional[CalculChamps] = None
        self._jeton = 0
        self._attendu = -1
        self._n_courant = 0
        self._souris = None
        self._depart = None
        self._glisse = False
        self._cp_candidat = -1
        self._mode = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.recalculer(self.n_fine))
        self.occupe = False
        # ÉTRANGLEMENT DU RECALCUL PENDANT UN GESTE. Une main produit soixante évènements de souris
        # par seconde ; la version précédente relançait une grille dès que la précédente était
        # finie, soit vingt-neuf fils pour un geste d'une seconde. Sur de l'eau la grille grossière
        # coûte 7 ms et cela passait ; sur une région QM elle en coûte bien davantage et la carte
        # décrochait. On mesure donc ce que la grille coûte VRAIMENT, et on n'en relance une que
        # lorsque autant de temps s'est écoulé : la carte ne prend jamais plus de la moitié du
        # processeur, quelle que soit la taille du système. L'affichage ne décroche pas pour autant,
        # puisque `_rect_image` replace l'image existante d'après son étendue à chaque repeinture.
        self._cout_rapide = 0.0          # secondes, mesuré au dernier calcul grossier
        self._t_lance = 0.0              # instant du dernier lancement
        self._n_lance = 0                # sa finesse, pour ne mesurer que les grilles grossières
        self._geste_en_attente = False   # un recalcul a été refusé : il reste à faire
        self._timer_geste = QTimer(self)
        self._timer_geste.setSingleShot(True)
        self._timer_geste.timeout.connect(self._rattraper_geste)

    # ------------------------------------------------------------------ données
    def poser(self, md, cl: Dict, cps, iface, plane: Dict, hu: float, hv: float):
        self.md, self.cl, self.cps, self.iface = md, cl, cps, iface
        self.plane = plane
        self.hu, self.hv = float(hu), float(hv)
        self._img = None
        self.recalculer(N_RAPIDE)

    def recalculer(self, n: int = N_FINE):
        if self.md is None or self.plane is None:
            return
        self._jeton += 1
        self._attendu = self._jeton
        self._n_courant = int(n)
        self.occupe = True
        self._t_lance = time.monotonic()
        self._n_lance = int(n)
        fil = CalculChamps(self.md, self.plane, self.hu, self.hv, n, self._jeton)
        fil.fini.connect(self._arrivee)
        _FILS.add(fil)
        fil.finished.connect(lambda f=fil: _FILS.discard(f))
        self._fil = fil
        fil.start()
        self.update()

    def _arrivee(self, fields, jeton: int):
        # Le coût est relevé même pour une grille périmée : elle a bel et bien occupé le processeur,
        # et c'est ce coût-là qui doit régler l'étranglement.
        if self._n_lance == N_RAPIDE and self._t_lance:
            mesure = time.monotonic() - self._t_lance
            # Moyenne glissante : une mesure isolée peut être faussée par un autre calcul en cours.
            self._cout_rapide = (0.7 * self._cout_rapide + 0.3 * mesure
                                 if self._cout_rapide else mesure)
        if jeton != self._attendu:
            return                            # une grille plus récente est déjà demandée
        if "erreur" in fields:
            self.occupe = False
            self.update()
            return
        self.fields = fields
        self._refaire_image()
        self.occupe = False
        self.update()
        # LA GRILLE FINE DOIT ARRIVER MÊME SI PLUS RIEN NE BOUGE. La grossière n'existe que pour
        # accompagner le geste ; sans ce rappel, une carte ouverte et laissée tranquille restait à
        # 64 points — le défaut le plus facile à ne pas voir, puisque la carte s'affiche et paraît
        # juste. Elle l'est, mais au quart de la résolution.
        if self._n_courant < self.n_fine:
            self._timer.start(120)

    def _refaire_image(self):
        if not self.fields:
            return
        val = champ_valeurs(self.champ, self.fields)
        rgb = champ_couleurs(self.champ, val, self.fields, self.plane, self.cl, self.borne)
        self._img = G.image_depuis_couleurs(rgb)
        self._img_ext = self.fields["extent"]
        self._img_origin = np.asarray(self.plane["origin"], float).copy()
        niv = niveaux_pour(self.champ, self.jeu_niveaux, val)
        ext = self.fields["extent"]
        h, w = val.shape
        self._segments = []
        for lv in niv:
            seg = G.segments_niveau(val, lv)
            if not len(seg):
                continue
            # indices → coordonnées du plan (Å)
            su = (ext[1] - ext[0]) / (w - 1)
            sv = (ext[3] - ext[2]) / (h - 1)
            uu = ext[0] + seg[:, [0, 2]] * su
            vv = ext[2] + seg[:, [1, 3]] * sv
            self._segments.append((lv, uu, vv))

    # ------------------------------------------------------------------ repères
    def _cadre(self) -> QRectF:
        m = 10.0
        larg, haut = self.width() - 2 * m, self.height() - 2 * m
        # Le cadre garde le rapport du plan : sans cela un ångström mesurerait plus en largeur qu'en
        # hauteur, et toute distance lue sur la carte serait fausse.
        rap = self.hv / max(self.hu, 1e-6)
        if haut / max(larg, 1e-6) > rap:
            haut = larg * rap
        else:
            larg = haut / max(rap, 1e-6)
        return QRectF(m + (self.width() - 2 * m - larg) / 2.0,
                      m + (self.height() - 2 * m - haut) / 2.0, larg, haut)

    def _ecran(self, u: float, v: float) -> QPointF:
        r = self._cadre()
        return QPointF(r.left() + (u + self.hu) / (2 * self.hu) * r.width(),
                       r.bottom() - (v + self.hv) / (2 * self.hv) * r.height())

    def _plan_depuis_ecran(self, x: float, y: float) -> Tuple[float, float]:
        r = self._cadre()
        u = (x - r.left()) / max(r.width(), 1e-6) * 2 * self.hu - self.hu
        v = (r.bottom() - y) / max(r.height(), 1e-6) * 2 * self.hv - self.hv
        return u, v

    def _par_pixel(self) -> float:
        r = self._cadre()
        return 2 * self.hu / max(r.width(), 1e-6)

    # ------------------------------------------------------------------ peinture
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor(252, 252, 253))
        r = self._cadre()
        if self.plane is None:
            p.setPen(QPen(QColor(120, 126, 140)))
            p.drawText(self.rect(), Qt.AlignCenter, _tr("Aucun plan : choisis-en un dans le panneau."))
            return
        if self._img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.drawImage(self._rect_image(), self._img)
        p.setBrush(Qt.NoBrush)
        self._peindre_contours(p)
        if self.montrer_squelette or self.montrer_atomes:
            self._peindre_atomes(p)
        if self.montrer_cps:
            self._peindre_cps(p)
        p.setPen(QPen(QColor(40, 44, 54), 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)
        self._peindre_echelle(p, r)
        if self.occupe:
            p.setPen(QPen(QColor(120, 126, 140)))
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(r.left() + 6, r.top() + 4, 200, 16), Qt.AlignLeft, _tr("calcul…"))

    def _rect_image(self) -> QRectF:
        """Place l'image dans le cadre, d'après l'étendue à laquelle elle correspond.

        Quand le cadrage a changé depuis le calcul — on vient de déplacer ou de zoomer — l'image
        n'occupe plus tout le cadre : elle occupe la part du cadre qui lui revient, et le reste
        attend. C'est ce qui rend le déplacement exact plutôt que seulement fluide.
        """
        r = self._cadre()
        if self._img_ext is None or self._img_origin is None:
            return r
        d = np.asarray(self.plane["origin"], float) - self._img_origin
        # Décalage de l'ancienne origine, exprimé dans le repère ACTUEL.
        ou = float(np.dot(d, np.asarray(self.plane["u"], float)))
        ov = float(np.dot(d, np.asarray(self.plane["v"], float)))
        e = self._img_ext
        hg = self._ecran(e[0] - ou, e[3] - ov)
        bd = self._ecran(e[1] - ou, e[2] - ov)
        return QRectF(hg, bd)

    def _peindre_contours(self, p: QPainter):
        """Trace les lignes de niveau.

        UN APPEL DE DESSIN PAR NIVEAU, PAS UN PAR SEGMENT. La version précédente appelait
        `drawLine` pour chacun des segments — 482 sur une molécule d'eau, plusieurs milliers sur
        une région QM — et chaque appel passait par `_ecran`, qui recalculait le cadre à chaque
        point. Une repeinture coûtait donc 482 appels de dessin et 964 recalculs de cadre, soit
        7,4 ms sur de l'eau : la moitié du budget d'une image à 60 par seconde, consommée avant
        d'avoir dessiné un seul atome. La conversion vers l'écran est maintenant faite en une
        opération numpy sur tout le niveau, et les segments partent en un seul `drawLines`.
        """
        if not self._segments:
            return
        d = np.asarray(self.plane["origin"], float) - (self._img_origin
                                                       if self._img_origin is not None
                                                       else np.asarray(self.plane["origin"], float))
        ou = float(np.dot(d, np.asarray(self.plane["u"], float)))
        ov = float(np.dot(d, np.asarray(self.plane["v"], float)))
        r = self._cadre()
        # Le cadre ne bouge pas d'un segment à l'autre : les facteurs de passage sont établis une
        # fois ici, au lieu d'être redéduits du cadre à chaque point.
        ax = r.width() / (2 * self.hu)
        ay = r.height() / (2 * self.hv)
        bx = r.left() + self.hu * ax
        by = r.bottom() + self.hv * ay
        p.save()
        p.setClipRect(r)
        for lv, uu, vv in self._segments:
            if len(uu) == 0:
                continue
            if self.champ == "lap":
                col = QColor(20, 20, 20, 220) if abs(lv) < 1e-12 else QColor(40, 44, 54, 110)
                larg = 1.5 if abs(lv) < 1e-12 else 0.7
            elif self.champ == "nci":
                col = QColor(40, 44, 54, 110)
                larg = 0.8
            else:
                col = QColor(40, 44, 54, 150)
                larg = 0.9
            pen = QPen(col, larg)
            if self.champ == "rho":
                pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            # (u, v) du plan -> (x, y) de l'écran, pour les deux bouts de tous les segments d'un coup.
            x = (uu - ou) * ax + bx
            y = by - (vv - ov) * ay
            lignes = [QLineF(float(x[k, 0]), float(y[k, 0]), float(x[k, 1]), float(y[k, 1]))
                      for k in range(len(x))]
            p.drawLines(lignes)
        p.restore()

    def _liaisons(self, P: np.ndarray, els) -> List[Tuple[int, int]]:
        """Paires covalentes, calculées une fois et retenues.

        `_covalent_pairs` compare toutes les paires d'atomes : sur une poche de six cents atomes
        cela représente cent quatre-vingt mille distances, et c'était refait À CHAQUE REPEINTURE,
        donc soixante fois par seconde pendant un geste, alors que ni les coordonnées ni les
        éléments ne bougent. Le résultat ne dépend que d'eux : il est donc gardé, et refait
        seulement si l'un des deux change.
        """
        cle = (P.shape, P[:4].tobytes() if len(P) else b"", P[-4:].tobytes() if len(P) else b"",
               float(P.sum()) if len(P) else 0.0, len(els))
        if getattr(self, "_cle_liaisons", None) != cle:
            self._cle_liaisons = cle
            self._cache_liaisons = G._covalent_pairs(P, els)
        return self._cache_liaisons

    def _peindre_atomes(self, p: QPainter):
        """Squelette et atomes projetés sur le plan.

        UN CHANGEMENT D'ÉTAT DU PEINTRE PAR GROUPE, PAS PAR ATOME. La version précédente appelait
        `setBrush` et `setPen` pour chacun des atomes et recalculait le cadre à chaque conversion
        de coordonnées. Mesuré : 1,3 ms de repeinture sur trois atomes, mais 17 ms sur trois cents
        et 56 ms sur six cents — dix-sept images par seconde, c'est-à-dire la carte qui colle aux
        doigts. Les atomes sont maintenant regroupés par aspect (élément, opacité, rayon) : le
        peintre ne change d'état qu'une fois par groupe, et les coordonnées écran sont converties
        en une seule opération numpy.
        """
        P = np.asarray(self.cl["xyz"], float)
        if not len(P):
            return
        q = G._project(self.plane, P)
        lig = np.asarray(self.cl["is_ligand"], bool)
        els = list(self.cl["els"])
        r = self._cadre()
        # Facteurs de passage plan -> écran, établis une fois (voir `_peindre_contours`).
        ax = r.width() / (2 * self.hu)
        ay = r.height() / (2 * self.hv)
        X = q[:, 0] * ax + (r.left() + self.hu * ax)
        Y = (r.bottom() + self.hv * ay) - q[:, 1] * ay
        p.save()
        p.setClipRect(r)
        # Masque vectorisé : la liste en compréhension extrayait quatre scalaires numpy par atome.
        dans = (np.abs(q[:, 0]) <= self.hu) & (np.abs(q[:, 1]) <= self.hv)
        if self.montrer_squelette:
            paires = self._liaisons(P, els)
            if paires:
                pa = np.asarray(paires, int)
                garde = dans[pa[:, 0]] & dans[pa[:, 1]]
                pa = pa[garde]
                if len(pa):
                    prof = np.maximum(np.abs(q[pa[:, 0], 2]), np.abs(q[pa[:, 1], 2]))
                    alpha = np.maximum(25, (150 - 90 * prof).astype(int))
                    epais = np.where(lig[pa[:, 0]] & lig[pa[:, 1]], 2.6, 1.6)
                    # L'OPACITÉ N'EST PAS ARRONDIE. Les regrouper par crans d'opacité aurait réuni
                    # les liaisons en moins de groupes ; mesuré, cela ne changeait rien au temps de
                    # repeinture (6,4 ms contre 7,4 ms sur six cents atomes, dans le bruit). Le gain
                    # vient d'ailleurs — du masque vectorisé, du cadre calculé une fois et du dessin
                    # groupé — et il n'y a aucune raison de toucher au rendu pour rien.
                    cran = alpha
                    for (cr, ep) in sorted(set(zip(cran.tolist(), epais.tolist()))):
                        sel = (cran == cr) & (epais == ep)
                        p.setPen(QPen(QColor(60, 66, 80, int(cr)), float(ep)))
                        p.drawLines([QLineF(float(X[i]), float(Y[i]), float(X[j]), float(Y[j]))
                                     for i, j in pa[sel]])
        if self.montrer_atomes:
            p.setFont(QFont("Segoe UI", 8, QFont.Bold))
            prof = np.abs(q[:, 2])
            visible = dans & (prof <= 1.6)
            if visible.any():
                # Un atome loin du plan ne porte pas la densité qu'on voit sous lui : il s'estompe
                # avec la distance, et cette distance est écrite dès qu'elle n'est plus négligeable.
                alpha = np.maximum(45, (235 - 120 * prof).astype(int))
                cran = alpha
                idx = np.nonzero(visible)[0]
                groupes: Dict[Tuple[str, int, float], List[int]] = {}
                for k in idx:
                    groupes.setdefault((els[k], int(cran[k]), 5.5 if lig[k] else 3.8), []).append(k)
                for (el, cr, rayon), ks in groupes.items():
                    c = QColor(*elements.color(el))
                    c.setAlpha(cr)
                    p.setBrush(QBrush(c))
                    p.setPen(QPen(QColor(30, 34, 44, cr), 1.0))
                    for k in ks:
                        p.drawEllipse(QPointF(float(X[k]), float(Y[k])), rayon, rayon)
                # Les étiquettes en dernier : elles changent le stylo, et elles ne concernent que
                # les atomes du ligand tout près du plan — une poignée, pas des centaines.
                etiq = np.nonzero(visible & (prof < 0.5) & lig)[0]
                if len(etiq):
                    p.setPen(QPen(QColor(25, 28, 36, 220)))
                    for k in etiq:
                        p.drawText(QRectF(float(X[k]) + 7, float(Y[k]) - 9, 70, 14), Qt.AlignLeft,
                                   "%d%s" % (k + 1, els[k]))
        p.restore()

    def _peindre_cps(self, p: QPainter):
        if not self.cps:
            return
        r = self._cadre()
        p.save()
        p.setClipRect(r)
        pos = np.array([np.asarray(c.pos, float) for c in self.cps])
        q = G._project(self.plane, pos)
        for k in range(len(q)):
            if not (-self.hu <= q[k, 0] <= self.hu and -self.hv <= q[k, 1] <= self.hv):
                continue
            prof = abs(q[k, 2])
            if prof > 0.8:
                continue
            rang = getattr(self.cps[k], "kind", "") or ""
            col = {"bcp": QColor(214, 56, 56), "rcp": QColor(240, 170, 40),
                   "ccp": QColor(60, 120, 220), "ncp": QColor(90, 96, 110)}.get(rang,
                                                                                QColor(214, 56, 56))
            col.setAlpha(int(max(70, 240 - 190 * prof)))
            e = self._ecran(q[k, 0], q[k, 1])
            choisi = (k == self.cp_choisi)
            if choisi:
                p.setPen(QPen(QColor(255, 255, 255), 3.0))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(e, 9.0, 9.0)
                p.setPen(QPen(QColor(20, 24, 32), 2.0))
                p.drawEllipse(e, 9.0, 9.0)
            p.setPen(QPen(QColor(255, 255, 255, col.alpha()), 1.2))
            p.setBrush(QBrush(col))
            p.drawEllipse(e, 4.2 if choisi else 3.0, 4.2 if choisi else 3.0)
        p.restore()

    def _peindre_echelle(self, p: QPainter, r: QRectF):
        """Une règle d'un ångström, plutôt que des graduations.

        Sur une carte qu'on zoome sans arrêt, une règle dit la taille d'un coup d'œil ; des
        graduations obligent à faire une soustraction.
        """
        px = 1.0 / self._par_pixel()
        lg = 1.0
        while px * lg < 40 and lg < 10:
            lg += 1.0
        x0 = r.left() + 12
        y0 = r.bottom() - 14
        p.setPen(QPen(QColor(30, 34, 44), 2.0))
        p.drawLine(QPointF(x0, y0), QPointF(x0 + px * lg, y0))
        p.drawLine(QPointF(x0, y0 - 4), QPointF(x0, y0 + 4))
        p.drawLine(QPointF(x0 + px * lg, y0 - 4), QPointF(x0 + px * lg, y0 + 4))
        p.setFont(QFont("Segoe UI", 8))
        p.drawText(QRectF(x0, y0 - 22, 120, 16), Qt.AlignLeft, "%.0f Å" % lg)

    # ------------------------------------------------------------------ souris
    def mousePressEvent(self, ev):
        self._souris = ev.position()
        mod = ev.modifiers()
        if mod & Qt.ShiftModifier:
            self._mode = "tourner"
        elif mod & Qt.ControlModifier:
            self._mode = "basculer"
        else:
            self._mode = "glisser"
        # UN CLIC N'EST PAS UN DÉPART DE GLISSEMENT, et on ne le sait qu'au relâchement. Désigner
        # le point critique dès l'appui annulait le déplacement : il suffisait d'en avoir un sous le
        # curseur — ils sont nombreux — pour que la carte refuse de bouger, sans que rien ne le dise.
        # On retient donc le candidat et on tranche au relâchement, d'après la distance parcourue.
        self._depart = ev.position()
        self._glisse = False
        self._cp_candidat = self._cp_sous(ev.position()) if ev.button() == Qt.LeftButton else -1

    def mouseMoveEvent(self, ev):
        if self._souris is None or self.plane is None:
            self._emettre_survol(ev.position())
            return
        # RIEN NE BOUGE TANT QU'ON N'A PAS DÉPASSÉ LE SEUIL DU CLIC. Une main n'est jamais tout à
        # fait immobile : un clic porte presque toujours un ou deux pixels de mouvement, et les
        # appliquer déplaçait la carte au moment même où l'on désignait un point critique.
        if self._depart is not None and not self._glisse:
            dd = ev.position() - self._depart
            if math.hypot(dd.x(), dd.y()) <= 4.0:
                return
            self._glisse = True
            self._souris = self._depart
        d = ev.position() - self._souris
        self._souris = ev.position()
        if self._mode == "glisser":
            pp = self._par_pixel()
            self.plane = glisser_plan(self.plane, -d.x() * pp, d.y() * pp)
        elif self._mode == "tourner":
            self.plane = tourner_plan(self.plane, "n", d.x() * 0.4)
            self._img = None
        elif self._mode == "basculer":
            self.plane = tourner_plan(self.plane, "v", d.x() * 0.3)
            self.plane = tourner_plan(self.plane, "u", -d.y() * 0.3)
            self._img = None
        else:
            return
        self.plan_change.emit()
        self._apres_geste()

    def mouseReleaseEvent(self, ev):
        bouge = 99.0
        if self._depart is not None:
            d = ev.position() - self._depart
            bouge = math.hypot(d.x(), d.y())
        self._souris = None
        self._mode = None
        self._depart = None
        self._glisse = False
        if self._cp_candidat >= 0 and bouge <= 4.0:
            self.cp_choisi = self._cp_candidat
            self.cp_designe.emit(self._cp_candidat)
            self._cp_candidat = -1
            self.update()
            return
        self._cp_candidat = -1
        if bouge > 1.0:
            self._apres_geste(fin=True)

    def wheelEvent(self, ev):
        if self.plane is None:
            return
        from lilian.ui.zoom import delta_zoom
        pas = delta_zoom(ev) / 120.0
        if ev.modifiers() & Qt.ShiftModifier:
            self.plane = decaler_plan(self.plane, 0.15 * pas)
            self._img = None
        else:
            f = 0.88 ** pas
            self.hu = float(np.clip(self.hu * f, 0.6, 30.0))
            self.hv = float(np.clip(self.hv * f, 0.5, 30.0))
        self.plan_change.emit()
        self._apres_geste()

    #: Délai minimal entre deux grilles grossières, même quand la grille est quasi gratuite. En
    #: dessous, on relancerait plus souvent que l'écran ne se rafraîchit : du travail pour rien.
    MS_MIN_GESTE = 60

    def _apres_geste(self, fin: bool = False):
        """Grille grossière pendant le geste, grille fine quand il s'arrête.

        La grille grossière est ÉTRANGLÉE : on n'en relance une que si la précédente a eu le temps
        de finir au moins une fois son propre coût. Sans quoi, sur un système lourd, chaque
        mouvement de souris met un calcul de plus en file et l'affichage attend derrière. Le geste
        reste fluide sans elles : l'image déjà calculée est replacée à chaque repeinture d'après son
        étendue, donc elle suit la souris même si aucune nouvelle grille n'arrive.
        """
        self.update()
        self._timer.stop()
        if fin:
            self._timer_geste.stop()
            self._geste_en_attente = False
            self.recalculer(N_FINE)
            return
        self._demander_grossier()
        self._timer.start(350)

    def _demander_grossier(self):
        """Lance une grille grossière, ou la met en attente s'il est trop tôt."""
        attente = max(self.MS_MIN_GESTE / 1000.0, self._cout_rapide)
        reste = attente - (time.monotonic() - self._t_lance)
        if self.occupe or reste > 0:
            self._geste_en_attente = True
            if not self._timer_geste.isActive():
                self._timer_geste.start(max(10, int(reste * 1000)) if reste > 0 else 10)
            return
        self._geste_en_attente = False
        self.recalculer(N_RAPIDE)

    def _rattraper_geste(self):
        """Le délai est écoulé : on lance la grille qu'on avait refusée, si elle sert encore."""
        if not self._geste_en_attente:
            return
        if self.occupe:
            self._timer_geste.start(max(10, int(self._cout_rapide * 1000)))
            return
        self._geste_en_attente = False
        self.recalculer(N_RAPIDE)

    def _cp_sous(self, pos) -> int:
        if not self.cps or not self.montrer_cps:
            return -1
        q = G._project(self.plane, np.array([np.asarray(c.pos, float) for c in self.cps]))
        best, bd = -1, 10.0
        for k in range(len(q)):
            if abs(q[k, 2]) > 0.8:
                continue
            e = self._ecran(q[k, 0], q[k, 1])
            d = math.hypot(e.x() - pos.x(), e.y() - pos.y())
            if d < bd:
                best, bd = k, d
        return best

    def _emettre_survol(self, pos):
        if self.fields is None or self.plane is None:
            return
        u, v = self._plan_depuis_ecran(pos.x(), pos.y())
        if not (-self.hu <= u <= self.hu and -self.hv <= v <= self.hv):
            self.survole.emit(None)
            return
        lect = {"u": u, "v": v}
        ext = self.fields["extent"]
        for cle in ("rho", "lap", "s"):
            lect[cle] = _interp(self.fields[cle], ext, u, v)
        P = np.asarray(self.cl["xyz"], float)
        if len(P):
            q = G._project(self.plane, P)
            d = np.hypot(q[:, 0] - u, q[:, 1] - v) + np.abs(q[:, 2])
            k = int(np.argmin(d))
            lect["atome"] = (k, str(self.cl["els"][k]), float(np.linalg.norm(
                P[k] - (np.asarray(self.plane["origin"], float)
                        + u * np.asarray(self.plane["u"], float)
                        + v * np.asarray(self.plane["v"], float)))))
        self.survole.emit(lect)

    def leaveEvent(self, ev):
        self.survole.emit(None)

    def closeEvent(self, ev):
        self._arreter()
        super().closeEvent(ev)

    def _arreter(self):
        """Cesse d'attendre les résultats. Les fils en cours finissent seuls, sans être détruits."""
        self._attendu = -1
        self._timer.stop()
        self._fil = None


def _interp(field: np.ndarray, extent, u: float, v: float) -> float:
    """Valeur bilinéaire d'un champ au point (u, v) du plan."""
    h, w = field.shape
    fi = (u - extent[0]) / max(extent[1] - extent[0], 1e-9) * (w - 1)
    fj = (v - extent[2]) / max(extent[3] - extent[2], 1e-9) * (h - 1)
    i0, j0 = int(np.clip(math.floor(fi), 0, w - 2)), int(np.clip(math.floor(fj), 0, h - 2))
    a, b = fi - i0, fj - j0
    return float((1 - a) * (1 - b) * field[j0, i0] + a * (1 - b) * field[j0, i0 + 1]
                 + (1 - a) * b * field[j0 + 1, i0] + a * b * field[j0 + 1, i0 + 1])


# ===================================================================================================
#  La page : réglages + vue
# ===================================================================================================
def attendre_les_calculs(ms: int = 20000) -> bool:
    """Attend que les grilles en cours s'achèvent. Pour la fermeture de l'application et les tests."""
    for fil in list(_FILS):
        try:
            if fil.isRunning():
                fil.wait(ms)
        except RuntimeError:                   # objet C++ déjà parti : il n'y a plus rien à attendre
            pass
    return not any(f.isRunning() for f in _FILS if _vivant(f))


def _vivant(fil) -> bool:
    try:
        return fil.isRunning()
    except RuntimeError:
        return False


@atexit.register
def _attendre_a_la_sortie():
    """Dernier filet avant la fin du processus.

    À la fermeture, Python détruit ce qu'il reste ; un QThread détruit en plein travail fait tomber
    le processus au lieu de le laisser se terminer, et l'utilisateur voit un plantage là où il
    venait simplement de fermer la fenêtre. Cinq secondes suffisent largement à une grille, et
    au-delà on préfère laisser filer plutôt que de retenir l'application.
    """
    attendre_les_calculs(5000)


class PageCartes(QWidget):
    """Tout ce qu'il faut pour promener une coupe dans la région QM.

    La disposition suit l'ordre dans lequel on s'en sert : d'abord QUOI regarder, puis OÙ couper, puis
    comment y naviguer, et enfin l'exportation. Le relevé sous le curseur est en bas, toujours
    visible : c'est lui qui transforme une image en mesure.
    """

    cp_designe = Signal(int)

    def closeEvent(self, ev):
        self.vue._arreter()
        attendre_les_calculs(8000)
        super().closeEvent(ev)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.md = None
        self.cl: Dict = {}
        self.cps: List = []
        self.iface: List = []
        self.dossier: Optional[Path] = None
        self._maj = False
        self._bati()

    # ------------------------------------------------------------------ construction
    def _bati(self):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        split = QSplitter(Qt.Horizontal, self)
        lay.addWidget(split)

        self.vue = VueCarte(self)
        self.vue.plan_change.connect(self._plan_a_bouge)
        self.vue.survole.connect(self._survol)
        self.vue.cp_designe.connect(self.cp_designe)

        droite = QWidget(self)
        dl = QVBoxLayout(droite)
        dl.setContentsMargins(10, 10, 10, 10)
        dl.setSpacing(10)

        # --- ce qu'on regarde
        g1 = QGroupBox("Champ")
        f1 = QVBoxLayout(g1)
        self.cb_champ = QComboBox()
        for cle, nom, unite, _aide in CHAMPS:
            self.cb_champ.addItem(nom, cle)
        self.cb_champ.currentIndexChanged.connect(self._champ_change)
        f1.addWidget(self.cb_champ)
        self.lab_aide = QLabel("")
        self.lab_aide.setWordWrap(True)
        self.lab_aide.setStyleSheet("color:#5c6170;font-size:11px;")
        f1.addWidget(self.lab_aide)
        r = QHBoxLayout()
        r.addWidget(QLabel("Niveaux"))
        self.cb_niv = QComboBox()
        for nom, cle in (("usuels", "usuel"), ("serrés", "serre"), ("aucun", "aucun")):
            self.cb_niv.addItem(nom, cle)
        self.cb_niv.currentIndexChanged.connect(self._champ_change)
        r.addWidget(self.cb_niv, 1)
        f1.addLayout(r)
        rs = QHBoxLayout()
        self.ch_borne = QCheckBox("Saturation")
        self.ch_borne.setToolTip(
            "Par défaut l'échelle est celle des publications pour le NCI (±0,05 u.a.) et calculée "
            "loin des noyaux pour le laplacien. Un complexe faiblement lié mérite une échelle plus "
            "serrée : la carte reste juste, elle devient lisible.")
        self.ch_borne.toggled.connect(self._champ_change)
        rs.addWidget(self.ch_borne)
        self.sp_borne = QDoubleSpinBox()
        self.sp_borne.setRange(0.0005, 5.0)
        self.sp_borne.setDecimals(4)
        self.sp_borne.setSingleStep(0.005)
        self.sp_borne.setValue(NCI_LIM)
        self.sp_borne.setSuffix(" u.a.")
        self.sp_borne.valueChanged.connect(self._champ_change)
        rs.addWidget(self.sp_borne, 1)
        f1.addLayout(rs)
        dl.addWidget(g1)

        # --- où couper
        g2 = QGroupBox("Plan de coupe")
        f2 = QVBoxLayout(g2)
        self.cb_plan = QComboBox()
        self.cb_plan.currentIndexChanged.connect(self._plan_choisi)
        f2.addWidget(self.cb_plan)
        ra = QHBoxLayout()
        ra.addWidget(QLabel("3 atomes"))
        self.sp_a = [QSpinBox() for _ in range(3)]
        for sp in self.sp_a:
            sp.setRange(1, 99999)
            sp.setMaximumWidth(64)
            ra.addWidget(sp)
        self.b_a3 = QPushButton("Poser")
        self.b_a3.setToolTip("Place le plan sur ces trois atomes, numérotés comme dans le tableau.")
        self.b_a3.clicked.connect(self._plan_trois_atomes)
        ra.addWidget(self.b_a3)
        f2.addLayout(ra)
        dl.addWidget(g2)

        # --- navigation
        g3 = QGroupBox("Déplacer et orienter")
        f3 = QFormLayout(g3)
        f3.setSpacing(5)
        self.sl_coupe = self._glissiere(-60, 60, 0, self._coupe_change)
        self.lab_coupe = QLabel("0,00 Å")
        f3.addRow(self._avec_valeur("Coupe", self.sl_coupe, self.lab_coupe))
        self.sl_rot = self._glissiere(-180, 180, 0, self._orient_change)
        self.lab_rot = QLabel("0°")
        f3.addRow(self._avec_valeur("Rotation", self.sl_rot, self.lab_rot))
        self.sl_incu = self._glissiere(-90, 90, 0, self._orient_change)
        self.lab_incu = QLabel("0°")
        f3.addRow(self._avec_valeur("Bascule ↕", self.sl_incu, self.lab_incu))
        self.sl_incv = self._glissiere(-90, 90, 0, self._orient_change)
        self.lab_incv = QLabel("0°")
        f3.addRow(self._avec_valeur("Bascule ↔", self.sl_incv, self.lab_incv))
        self.sp_demi = QDoubleSpinBox()
        self.sp_demi.setRange(0.6, 30.0)
        self.sp_demi.setSingleStep(0.5)
        self.sp_demi.setDecimals(1)
        self.sp_demi.setSuffix(" Å")
        self.sp_demi.setValue(4.0)
        self.sp_demi.valueChanged.connect(self._demi_change)
        f3.addRow(_tr("Demi-largeur"), self.sp_demi)
        rb = QHBoxLayout()
        for nom, fn in (("Cadrer le ligand", self._cadrer_ligand),
                        ("Tout cadrer", self._cadrer_tout),
                        ("Remettre à plat", self._remettre)):
            b = QPushButton(nom)
            b.clicked.connect(fn)
            rb.addWidget(b)
        f3.addRow(rb)
        dl.addWidget(g3)

        # --- calques
        g4 = QGroupBox("Afficher")
        f4 = QVBoxLayout(g4)
        self.ch_atomes = self._case("Atomes de la coupe", True, f4)
        self.ch_squelette = self._case("Squelette projeté", True, f4)
        self.ch_cps = self._case("Points critiques", True, f4)
        dl.addWidget(g4)

        rq = QHBoxLayout()
        rq.addWidget(QLabel("Finesse"))
        self.cb_fin = QComboBox()
        # La durée est écrite dans le libellé : « très fine » coûte vingt secondes sur une région
        # QM de cette taille, et une attente qu'on n'a pas choisie passe pour un blocage.
        for nom, n in (("normale (~1 s)", 240), ("fine (~3 s)", 340), ("très fine (~20 s)", 460),
                       ("rapide (~0,5 s)", 160)):
            self.cb_fin.addItem(nom, n)
        self.cb_fin.currentIndexChanged.connect(self._finesse_change)
        rq.addWidget(self.cb_fin, 1)
        dl.addLayout(rq)

        rx = QHBoxLayout()
        self.b_png = QPushButton("Exporter en PNG 600 dpi…")
        self.b_png.clicked.connect(self._exporter)
        rx.addWidget(self.b_png)
        self.b_fig = QPushButton("Remplacer la figure")
        self.b_fig.setToolTip("Refait la figure de la galerie avec ce plan, pour qu'elle reste "
                              "avec la pose.")
        self.b_fig.clicked.connect(self._remplacer_figure)
        rx.addWidget(self.b_fig)
        dl.addLayout(rx)
        dl.addStretch(1)

        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(droite)
        zone.setMinimumWidth(300)
        zone.setMaximumWidth(430)

        gauche = QWidget(self)
        gl = QVBoxLayout(gauche)
        gl.setContentsMargins(0, 0, 0, 0)
        gl.setSpacing(0)
        gl.addWidget(self.vue, 1)
        self.lab_lect = QLabel(" ")
        self.lab_lect.setStyleSheet(
            "background:#f3f4f7;border-top:1px solid #dcdfe6;padding:5px 9px;"
            "font-family:Consolas,monospace;font-size:11px;color:#2b2f3a;")
        gl.addWidget(self.lab_lect)
        self.lab_aide_souris = QLabel(
            "glisser : déplacer · molette : zoom · Maj+glisser : tourner · Ctrl+glisser : basculer · "
            "Maj+molette : avancer la coupe · clic sur un point critique : le désigner")
        self.lab_aide_souris.setWordWrap(True)
        self.lab_aide_souris.setStyleSheet(
            "background:#fbfbfc;border-top:1px solid #e6e8ee;padding:4px 9px;"
            "font-size:10px;color:#6b7080;")
        gl.addWidget(self.lab_aide_souris)

        split.addWidget(gauche)
        split.addWidget(zone)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 0)
        self._champ_change()

    def _glissiere(self, lo, hi, val, fn):
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        s.valueChanged.connect(fn)
        return s

    def _avec_valeur(self, titre, slider, label):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        t = QLabel(titre)
        t.setMinimumWidth(74)
        h.addWidget(t)
        h.addWidget(slider, 1)
        label.setMinimumWidth(52)
        label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(label)
        return w

    def _case(self, titre, coche, lay):
        c = QCheckBox(titre)
        c.setChecked(coche)
        c.toggled.connect(self._calques)
        lay.addWidget(c)
        return c

    # ------------------------------------------------------------------ données
    def poser(self, md, cl: Dict, cps, iface, dossier=None):
        self.md, self.cl, self.cps, self.iface = md, cl, cps, iface
        self.dossier = Path(dossier) if dossier else None
        self._remplir_plans()
        self.cb_plan.setCurrentIndex(0)
        self._plan_choisi()

    def _remplir_plans(self):
        self._maj = True
        self.cb_plan.clear()
        for k, c in enumerate(sorted(self.iface, key=lambda x: x["E_espinosa_kcal"])):
            self.cb_plan.addItem("Contact %s ⋯ %s  (%.2f kcal/mol)"
                                 % (self._nom(c["i_lig"]), self._nom(c["i_rec"]),
                                    c["E_espinosa_kcal"]), ("contact", k))
        self.cb_plan.addItem("Plan moyen du ligand", ("ligand", 0))
        self.cb_plan.addItem("Plan moyen de toute la région", ("tout", 0))
        for a in ("xy", "xz", "yz"):
            self.cb_plan.addItem("Plan %s" % a.upper(), ("axe", a))
        self._maj = False

    def _nom(self, i) -> str:
        i = int(i)
        lab = list(self.cl.get("labels") or [])
        if i < len(lab):
            mots = str(lab[i]).split()
            if len(mots) > 1:
                return "%s %s" % (mots[0], mots[1].split(":")[0])
        els = list(self.cl["els"])
        return "%d%s" % (i + 1, els[i] if i < len(els) else "?")

    # ------------------------------------------------------------------ réglages
    def _plan_choisi(self):
        if self._maj or self.md is None:
            return
        quoi = self.cb_plan.currentData()
        if not quoi:
            return
        P = np.asarray(self.cl["xyz"], float)
        genre, arg = quoi
        if genre == "contact":
            ordre = sorted(self.iface, key=lambda x: x["E_espinosa_kcal"])
            c = ordre[arg]
            pl = G.contact_plane(self.cl, c, self.cps)
            cad = G.cadre_ligand(self.cl, pl)
            self._base = cad["plane"]
            hu, hv = cad["half_u"], cad["half_v"]
            self.vue.cp_choisi = int(c.get("cp", -1))
        elif genre == "ligand":
            self._base = plan_principal(P, np.asarray(self.cl["is_ligand"], bool))
            hu = hv = 5.0
        elif genre == "tout":
            self._base = plan_principal(P)
            hu = hv = 7.0
        else:
            self._base = plan_axe(P, arg)
            hu = hv = 7.0
        self._maj = True
        for s in (self.sl_coupe, self.sl_rot, self.sl_incu, self.sl_incv):
            s.setValue(0)
        self.sp_demi.setValue(round(float(hu), 1))
        self._maj = False
        self.vue.poser(self.md, self.cl, self.cps, self.iface, dict(self._base), hu, hv)
        self._etiquettes()

    def _plan_trois_atomes(self):
        P = np.asarray(self.cl["xyz"], float)
        i, j, k = (sp.value() - 1 for sp in self.sp_a)
        if not all(0 <= x < len(P) for x in (i, j, k)):
            QMessageBox.information(self, "Plan", _tr("Ces numéros d'atomes ne sont pas dans la région QM "
                                                  "(elle en compte %d).") % len(P))
            return
        pl = plan_depuis_trois_atomes(P, i, j, k)
        if pl is None:
            QMessageBox.information(
                self, "Plan",
                _tr("Ces trois atomes sont alignés, ou deux d'entre eux sont confondus : ils ne "
                "définissent pas de plan. Prends-en un troisième hors de l'axe."))
            return
        self._base = pl
        self._maj = True
        self.cb_plan.setCurrentIndex(-1)
        for s in (self.sl_coupe, self.sl_rot, self.sl_incu, self.sl_incv):
            s.setValue(0)
        self._maj = False
        self.vue.poser(self.md, self.cl, self.cps, self.iface, dict(pl),
                       self.sp_demi.value(), self.sp_demi.value() * 0.8)
        self._etiquettes()

    def poser_plan(self, plane: Dict, hu: float = None, hv: float = None):
        """Pose un plan venu d'ailleurs — typiquement l'angle de la vue 3D."""
        self._base = dict(plane)
        self._maj = True
        self.cb_plan.setCurrentIndex(-1)
        for s in (self.sl_coupe, self.sl_rot, self.sl_incu, self.sl_incv):
            s.setValue(0)
        self._maj = False
        self.vue.poser(self.md, self.cl, self.cps, self.iface, dict(plane),
                       hu or self.sp_demi.value(), hv or self.sp_demi.value() * 0.8)
        self._etiquettes()

    def _recomposer(self):
        """Reconstruit le plan courant depuis le plan de base et les quatre réglages.

        Les réglages s'appliquent TOUJOURS au plan de base, jamais au plan courant : sinon chaque
        petit mouvement de glissière s'ajouterait au précédent, la remise à zéro ne reviendrait nulle
        part, et l'inclinaison dériverait à force d'aller-retours.
        """
        pl = dict(self._base)
        if self.sl_rot.value():
            pl = tourner_plan(pl, "n", self.sl_rot.value())
        if self.sl_incu.value():
            pl = tourner_plan(pl, "u", self.sl_incu.value())
        if self.sl_incv.value():
            pl = tourner_plan(pl, "v", self.sl_incv.value())
        if self.sl_coupe.value():
            pl = decaler_plan(pl, self.sl_coupe.value() / 10.0)
        return pl

    def _coupe_change(self):
        if self._maj:
            return
        self.lab_coupe.setText(("%.2f Å" % (self.sl_coupe.value() / 10.0)).replace(".", ","))
        self._appliquer()

    def _orient_change(self):
        if self._maj:
            return
        self.lab_rot.setText("%d°" % self.sl_rot.value())
        self.lab_incu.setText("%d°" % self.sl_incu.value())
        self.lab_incv.setText("%d°" % self.sl_incv.value())
        self._appliquer()

    def _appliquer(self):
        self.vue.plane = self._recomposer()
        self.vue._img = None
        self.vue._apres_geste()
        self._etiquettes()

    def _demi_change(self):
        if self._maj:
            return
        h = float(self.sp_demi.value())
        self.vue.hu, self.vue.hv = h, h * 0.8
        self.vue._apres_geste()

    def _champ_change(self):
        cle = self.cb_champ.currentData() or "rho"
        for k, nom, unite, aide in CHAMPS:
            if k == cle:
                self.lab_aide.setText(aide)
        self.vue.champ = cle
        self.vue.jeu_niveaux = self.cb_niv.currentData() or "usuel"
        divergent = cle in ("lap", "nci")
        self.ch_borne.setEnabled(divergent)
        self.sp_borne.setEnabled(divergent and self.ch_borne.isChecked())
        self.vue.borne = float(self.sp_borne.value()) if (divergent and self.ch_borne.isChecked()) \
            else None
        self.vue._refaire_image()
        self.vue.update()

    def _finesse_change(self):
        self.vue.n_fine = int(self.cb_fin.currentData() or N_FINE)
        self.vue.recalculer(self.vue.n_fine)

    def _calques(self):
        self.vue.montrer_atomes = self.ch_atomes.isChecked()
        self.vue.montrer_squelette = self.ch_squelette.isChecked()
        self.vue.montrer_cps = self.ch_cps.isChecked()
        self.vue.update()

    def _cadrer_ligand(self):
        cad = G.cadre_ligand(self.cl, self.vue.plane)
        self._base = cad["plane"]
        self._maj = True
        self.sp_demi.setValue(round(float(cad["half_u"]), 1))
        self._maj = False
        self.vue.plane = self._recomposer()
        self.vue.hu, self.vue.hv = cad["half_u"], cad["half_v"]
        self.vue._img = None
        self.vue._apres_geste(fin=True)

    def _cadrer_tout(self):
        P = np.asarray(self.cl["xyz"], float)
        q = G._project(self.vue.plane, P)
        h = float(max(np.abs(q[:, 0]).max(), np.abs(q[:, 1]).max())) + 1.5
        self._maj = True
        self.sp_demi.setValue(round(min(h, 30.0), 1))
        self._maj = False
        self.vue.hu = self.vue.hv = min(h, 30.0)
        self.vue._apres_geste(fin=True)

    def _remettre(self):
        self._maj = True
        for s in (self.sl_coupe, self.sl_rot, self.sl_incu, self.sl_incv):
            s.setValue(0)
        self._maj = False
        self._orient_change()
        self._coupe_change()

    def _plan_a_bouge(self):
        """La souris a bougé le plan : le plan de base le suit, pour que les glissières restent justes.

        Sans cela, un déplacement à la souris puis un coup de glissière feraient sauter la carte à
        l'ancien endroit — les glissières partent du plan de base, qui n'aurait pas suivi.
        """
        self._base = dict(self.vue.plane)
        self._maj = True
        for s in (self.sl_coupe, self.sl_rot, self.sl_incu, self.sl_incv):
            s.setValue(0)
        self.sp_demi.setValue(round(float(self.vue.hu), 1))
        self._maj = False
        self.lab_coupe.setText("0,00 Å")
        for lab in (self.lab_rot, self.lab_incu, self.lab_incv):
            lab.setText("0°")
        self._etiquettes()

    def _etiquettes(self):
        pl = self.vue.plane
        if pl is None:
            return
        n = np.asarray(pl["n"], float)
        self.lab_aide_souris.setText(
            _tr("normale (%.2f, %.2f, %.2f) · origine (%.2f, %.2f, %.2f) Å    |    "
            "glisser : déplacer · molette : zoom · Maj+glisser : tourner · Ctrl+glisser : basculer · "
            "Maj+molette : avancer la coupe")
            % (n[0], n[1], n[2], *np.asarray(pl["origin"], float)))

    def _survol(self, lect):
        if not lect:
            self.lab_lect.setText(" ")
            return
        txt = ("u %+6.2f  v %+6.2f Å   |   ρ %8.5f   ∇²ρ %+9.5f   s %6.2f"
               % (lect["u"], lect["v"], lect["rho"], lect["lap"], lect["s"]))
        if "atome" in lect:
            k, el, d = lect["atome"]
            txt += _tr("   |   atome le plus proche : %d%s à %.2f Å") % (k + 1, el, d)
        self.lab_lect.setText(txt)

    # ------------------------------------------------------------------ sorties
    def _exporter(self):
        if self.vue.fields is None:
            return
        dest, _f = QFileDialog.getSaveFileName(self, _tr("Exporter la carte"), "carte.png",
                                               "Image PNG (*.png)")
        if not dest:
            return
        try:
            chemin = self.rendre_figure(dest, scale=600.0 / 96.0)
        except Exception as e:
            QMessageBox.warning(self, "Export", _tr("La carte n'a pas pu être écrite :\n%s") % tr_erreur(e))
            return
        QMessageBox.information(self, "Export", _tr("Carte écrite :\n%s") % chemin)

    def rendre_figure(self, dest: str, scale: float = 1.0) -> str:
        """Écrit la carte courante au format de la galerie, avec son cadre et sa légende.

        On repasse par les fonctions de figure plutôt que de recopier la vue : une figure qui part
        dans un article doit porter son titre, son échelle et ses niveaux, et doit ressembler trait
        pour trait à celles de la galerie.
        """
        pl = self.vue.plane
        f = G.plane_fields(self.md, pl, self.vue.hu, self.vue.hv,
                           max(N_FINE, int(self.cb_fin.currentData() or N_FINE)))
        cle = self.vue.champ
        sous = "plan choisi à la main"
        if cle == "lap":
            return G.laplacian_map(self.md, self.cl, pl, f, dest, scale=scale, sous=sous)
        if cle == "rho":
            return G.density_map(self.md, self.cl, pl, f, dest, scale=scale, sous=sous)
        return G.carte_champ(self.md, self.cl, pl, f, cle, dest, scale=scale, sous=sous,
                             borne=self.vue.borne)

    def _remplacer_figure(self):
        if self.dossier is None:
            QMessageBox.information(self, "Figure", "Cette carte n'est rattachée à aucun dossier de "
                                                    "pose : exporte-la plutôt en PNG.")
            return
        nom = {"rho": "carte_densite.png", "lap": "carte_laplacien.png"}.get(
            self.vue.champ, "carte_%s.png" % self.vue.champ)
        try:
            chemin = self.rendre_figure(str(self.dossier / nom), scale=2.0)
        except Exception as e:
            QMessageBox.warning(self, "Figure", _tr("La figure n'a pas pu être refaite :\n%s") % tr_erreur(e))
            return
        QMessageBox.information(self, "Figure",
                                _tr("Figure remplacée :\n%s\n\nElle reste avec la pose.") % chemin)
