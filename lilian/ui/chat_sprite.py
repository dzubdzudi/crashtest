"""Le chat : une forme, trois styles de dessin, et un catalogue de robes.

POURQUOI UNE SEULE GÉOMÉTRIE
----------------------------
Chaque robe pourrait être dessinée à part. Ce serait une erreur : corriger une oreille
demanderait alors de la corriger vingt fois, et la vingtième serait oubliée. La forme est donc
écrite une fois, et tout ce qui distingue un chat d'un autre — couleurs, motif, morphologie —
tient dans une `Robe`.

LES TROIS STYLES
----------------
* **A — rond, uni** : silhouette pleine, couleur à plat, aucun cerne.
* **B — contour net** : la même silhouette, cernée d'un trait.
* **C — rond, tigré** : la silhouette pleine, avec les rayures de la robe.

Le style et la robe sont INDÉPENDANTS : un manul en style B est un manul cerné. C'est ce qui
permet d'alterner les trois styles sans perdre la race, et c'est ce que demande la variation.

LE MANUL (CHAT DE PALLAS)
-------------------------
Il ne se distingue pas par sa couleur mais par sa CHARPENTE, et le dessiner comme un chat
domestique gris raterait tout ce qui le fait reconnaître : oreilles petites, rondes et posées
BAS SUR LES CÔTÉS du crâne — c'est sa marque la plus sûre —, face large et aplatie, pupilles
RONDES là où le chat domestique a une fente, corps trapu, queue très touffue à bout noir. Ces
traits sont des champs de `Robe`, pas un dessin à part, pour que le manul hérite des poses et
des styles comme les autres.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

def _tr(s: str) -> str:
    """Traduit un texte d'interface. Importé tard : ce module est aussi chargé par des outils
    hors application (planches de contrôle), qui n'ont pas de table de traduction en mémoire."""
    try:
        from lilian.traduction import tr_texte
    except Exception:
        return s
    return tr_texte(s)


@dataclass
class Anim:
    """Ce qui bouge quand le chat ne se déplace pas.

    UN CHAT IMMOBILE N'EST PAS UNE IMAGE FIXE. Assis, il respire, sa queue balaie lentement le
    sol, une oreille pivote vers un bruit, il cligne des yeux. Sans cela le sprite a l'air
    collé sur l'écran, et deux chats affichés côte à côte sont exactement le même dessin.

    Tout part d'un temps en secondes et d'une GRAINE. La graine décale les phases : sans elle,
    deux chats battraient de la queue à l'unisson, ce qui se remarque immédiatement et détruit
    l'illusion plus sûrement que l'immobilité.

    Les périodes sont INCOMMENSURABLES entre elles (7,3 s, 11,7 s, 4,3 s…). Des périodes en
    rapport simple se resynchroniseraient régulièrement et l'on verrait revenir un même « bloc »
    de gestes ; avec des périodes sans rapport, le motif complet ne se répète pas avant des
    heures.
    """

    t: float = 0.0
    graine: int = 0

    def _ph(self, periode: float, decalage: float = 0.0) -> float:
        """Phase dans [0,1) pour une période donnée, décalée par la graine."""
        return ((self.t / periode) + decalage + (self.graine % 97) / 97.0) % 1.0

    def queue(self) -> float:
        """Balancement de la queue, en degrés. Lent et ample : c'est le geste le plus visible."""
        return 9.0 * math.sin(2 * math.pi * self._ph(7.3))

    def souffle(self) -> float:
        """Respiration : facteur vertical appliqué au corps, autour de 1."""
        return 1.0 + 0.012 * math.sin(2 * math.pi * self._ph(4.3))

    def oreille(self) -> float:
        """Frémissement d'oreille, en degrés. Bref et rare : l'oreille pivote, puis revient.

        Une oscillation continue donnerait un chat nerveux ; ce qu'on veut est un mouvement
        qui survient, dure un tiers de seconde et s'arrête. D'où un coup bref dans une longue
        période plutôt qu'un sinus.
        """
        ph = self._ph(11.7)
        if ph > 0.05:
            return 0.0
        return 14.0 * math.sin(math.pi * ph / 0.05)

    def clin(self) -> bool:
        """Les yeux sont-ils fermés à cet instant ? Un clin dure environ 120 ms."""
        return self._ph(5.9, 0.37) < 0.022

    def balance(self) -> float:
        """Balancement de la pose « porté », en degrés autour de la nuque.

        Un chat tenu par la peau du cou ne pend pas droit : il oscille doucement, et l'oscillation
        s'amortit puis repart au moindre mouvement de la main. On rend cela par deux sinus de
        périodes différentes, ce qui donne un balancement qui ne paraît jamais mécanique.
        """
        return (4.5 * math.sin(2 * math.pi * self._ph(2.9))
                + 1.8 * math.sin(2 * math.pi * self._ph(1.7, 0.21)))


#: Point d'accroche de chaque pose, en coordonnées de référence : l'endroit du dessin qui doit
#: tomber sous le curseur. Pour la pose « porté », c'est LA NUQUE — le chat est tenu là, et c'est
#: ce point, et non le centre du sprite, qui doit suivre la souris. Pour les autres poses, le
#: point d'accroche est le milieu du corps.
ANCRAGES = {"porte": (50.0, 12.0)}
DEFAUT_ANCRAGE = (50.0, 50.0)


def ancrage(pose: str, taille: int = 80) -> Tuple[float, float]:
    """Le point d'accroche de `pose`, en pixels pour un sprite de `taille`."""
    ax, ay = ANCRAGES.get(pose, DEFAUT_ANCRAGE)
    return ax * taille / REFERENCE, ay * taille / REFERENCE


#: Taille d'affichage demandée : 80 px de côté.
TAILLE = 80

#: La géométrie est écrite dans un carré de 100, puis mise à l'échelle. Dessiner directement en
#: 80 obligerait à retoucher chaque coordonnée, et un sprite qu'on voudra un jour plus grand
#: repartirait de zéro.
REFERENCE = 100.0

TRAIT = QColor(58, 42, 34)

#: Toutes les poses. L'ordre n'a pas d'importance ; ce qui compte est que chacune ait sa
#: queue dans `_QUEUES` et ses marques dans `_RAYURES`, faute de quoi elle sera dessinée sans.
POSES = ("assis", "debout", "marche", "course", "saut", "chasse", "affut",
         "dort", "boule", "etire", "toilette", "regarde", "miaule",
         "grimpe", "accroche", "tombe", "atterrit", "caresse", "porte")
STYLES = ("A", "B", "C")


@dataclass
class Robe:
    """Tout ce qui distingue un chat d'un autre, sans toucher à ses poses."""

    cle: str
    nom: str                                      # nom français, traduit à l'affichage
    corps: QColor
    marques: QColor                               # rayures, taches, anneaux de queue
    ventre: QColor                                # museau, poitrail, pattes claires
    yeux: QColor = field(default_factory=lambda: QColor(74, 140, 86))
    motif: str = "tigre"                          # tigre uni smoking tache tricolore colorpoint
                                                  # manul rosettes tiquete ecaille
    contour: Optional[QColor] = None              # cerne propre à la robe (sauf style B)
    nez: QColor = field(default_factory=lambda: QColor(238, 146, 156))
    oreille_interne: QColor = field(default_factory=lambda: QColor(238, 146, 156))
    # ---- morphologie : ce qui change la CHARPENTE et non la couleur
    oreilles: str = "normales"                    # normales | basses | grandes | touffues
    joues: float = 0.0                            # 0 = face ordinaire, 1 = face large (manul)
    trapu: float = 0.0                            # 0 = ordinaire, 1 = corps massif (manul)
    queue_touffue: float = 0.0                    # épaisseur ajoutée à la queue
    pupille: str = "fente"                        # fente | ronde (le manul a la pupille ronde)
    cerne_oeil: Optional[QColor] = None           # anneau clair autour de l'œil (manul)
    sauvage: bool = False                         # n'est pas un chat domestique : dit à l'écran


def _queue_balancee(pts, degres):
    """Les points de contrôle de la queue, pivotés autour de sa NAISSANCE.

    Pivoter autour du milieu ou de la pointe ferait décoller la queue du corps ou la ferait
    coulisser ; seule la naissance est fixe sur l'animal. Le premier point ne bouge donc pas, et
    les suivants tournent d'autant plus qu'ils sont loin — d'où le facteur croissant : une queue
    est souple, elle ne pivote pas d'un bloc comme une aiguille.
    """
    if not degres:
        return pts
    (x0, y0) = pts[0]
    out = [(x0, y0)]
    for k, (x, y) in enumerate(pts[1:], start=1):
        a = math.radians(degres * (k / float(len(pts) - 1)))
        dx, dy = x - x0, y - y0
        out.append((x0 + dx * math.cos(a) - dy * math.sin(a),
                    y0 + dx * math.sin(a) + dy * math.cos(a)))
    return out


def _e(cx, cy, rx, ry) -> QPainterPath:
    """Une ellipse, donnée par son centre et ses deux demi-axes."""
    ch = QPainterPath()
    ch.addEllipse(QRectF(cx - rx, cy - ry, 2 * rx, 2 * ry))
    return ch


def _ligne(p, pts, coul, ep):
    """Une courbe (quatre points de contrôle) ou une polyligne, tracée à la plume `ep`."""
    p.setPen(QPen(coul, ep, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    ch = QPainterPath()
    ch.moveTo(*pts[0])
    if len(pts) == 4:
        ch.cubicTo(pts[1][0], pts[1][1], pts[2][0], pts[2][1], pts[3][0], pts[3][1])
    else:
        for x, y in pts[1:]:
            ch.lineTo(x, y)
    p.drawPath(ch)


#: La courbe de la queue, pose par pose — les mêmes quatre points de contrôle que trace le corps.
#: Elle est relevée ici pour que les ANNEAUX sachent où se poser : un anneau calculé à part de la
#: courbe qu'il orne finit toujours par s'en détacher d'un pixel ou deux, et ça se voit.
_QUEUES = {
    "assis": [(66, 84), (88, 82), (86, 54), (74, 58)],
    "caresse": [(66, 84), (90, 80), (84, 52), (74, 58)],
    "chasse": [(82, 66), (98, 58), (96, 34), (86, 40)],
    "dort": [(80, 74), (98, 66), (92, 88), (58, 84)],
    "marche": [(82, 58), (98, 50), (94, 30), (84, 36)],
    "porte": [(58, 62), (74, 70), (80, 86), (66, 90)],
    "debout": [(78, 56), (94, 48), (92, 28), (82, 34)],
    "course": [(74, 58), (92, 58), (98, 42), (88, 42)],
    "etire": [(78, 52), (94, 46), (96, 26), (86, 32)],
    "toilette": [(66, 84), (88, 84), (90, 58), (78, 62)],
    "boule": [(72, 76), (82, 64), (60, 54), (42, 60)],
    "regarde": [(66, 84), (88, 80), (86, 50), (74, 56)],
    "grimpe": [(58, 78), (74, 84), (82, 68), (72, 64)],
    "accroche": [(26, 48), (12, 40), (10, 22), (20, 26)],
    "tombe": [(50, 74), (52, 86), (46, 96), (38, 92)],
    "atterrit": [(76, 76), (92, 72), (92, 54), (82, 58)],
    "miaule": [(66, 84), (88, 80), (86, 50), (74, 56)],
    "affut": [(76, 62), (94, 58), (96, 36), (86, 42)],
    "saut": [(72, 54), (92, 44), (92, 22), (80, 28)],
}


def _point_sur_la_queue(pose, f, degres=0.0):
    """Le point à la fraction `f` (0 = naissance, 1 = bout) de la queue, et sa tangente.

    `degres` applique le MÊME balancement que celui du tracé : sans cela les anneaux resteraient
    sur la position au repos et se décolleraient de la queue dès qu'elle bouge.
    """
    pts = _QUEUES.get(pose)
    if not pts:
        return None
    pts = _queue_balancee(pts, degres)
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts
    u = 1.0 - f
    x = u ** 3 * x0 + 3 * u * u * f * x1 + 3 * u * f * f * x2 + f ** 3 * x3
    y = u ** 3 * y0 + 3 * u * u * f * y1 + 3 * u * f * f * y2 + f ** 3 * y3
    dx = 3 * u * u * (x1 - x0) + 6 * u * f * (x2 - x1) + 3 * f * f * (x3 - x2)
    dy = 3 * u * u * (y1 - y0) + 6 * u * f * (y2 - y1) + 3 * f * f * (y3 - y2)
    n = math.hypot(dx, dy) or 1.0
    return x, y, -dy / n, dx / n          # point, puis la NORMALE à la courbe


def _anneaux_de_queue(p, rb, pose, degres=0.0):
    """Les anneaux. Un tigré en a trois ; le manul en a plusieurs et un BOUT NOIR, qui est l'un
    de ses signes les plus sûrs."""
    ep = 8.0 * (1.0 + 0.10 * rb.queue_touffue)
    if rb.motif in ("tigre", "rosettes"):
        fractions, demi = (0.35, 0.58, 0.80), ep * 0.42
    elif rb.motif == "manul":
        fractions, demi = (0.30, 0.48, 0.66, 0.84), ep * 0.40
    else:
        return
    p.setPen(QPen(rb.marques, 2.4, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    for f in fractions:
        r = _point_sur_la_queue(pose, f)
        if r is None:
            continue
        x, y, nx, ny = r
        p.drawLine(QPointF(x - nx * demi, y - ny * demi), QPointF(x + nx * demi, y + ny * demi))
    if rb.motif == "manul":
        # LE BOUT NOIR, tracé LE LONG de la courbe et non en un point.
        #
        # Posé comme un point à l'épaisseur de la queue, il faisait une boule noire collée au
        # bout — on y voyait un objet tenu dans la queue plutôt que la queue elle-même. Un bout
        # noir est un SEGMENT : le dernier dixième de la queue, à l'épaisseur de la queue.
        a = _point_sur_la_queue(pose, 0.88, degres)
        b = _point_sur_la_queue(pose, 1.0, degres)
        if a is not None and b is not None:
            p.setPen(QPen(QColor(52, 48, 44), ep * 0.82, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(QPointF(a[0], a[1]), QPointF(b[0], b[1]))
    p.setPen(Qt.NoPen)


#: Les marques du CORPS, par pose. Une barre par rayure, en coordonnées de la géométrie de
#: référence. Elles sont posées par-dessus le corps une fois celui-ci dessiné : c'est ce qui
#: permet à toutes les robes de partager les mêmes silhouettes.
_RAYURES = {
    "assis": [((42, 56), (58, 56)), ((40, 64), (60, 64)), ((42, 72), (58, 72))],
    "marche": [((50, 52), (50, 60)), ((58, 51), (58, 60)), ((66, 52), (66, 60))],
    "saut": [((46, 47), (44, 55)), ((54, 46), (53, 55)), ((62, 47), (61, 55))],
    "chasse": [((50, 60), (50, 68)), ((58, 60), (58, 70)), ((66, 62), (66, 72))],
    "dort": [((44, 56), (44, 64)), ((54, 55), (54, 64)), ((64, 56), (64, 64))],
    "caresse": [((42, 58), (58, 58)), ((40, 66), (60, 66)), ((42, 74), (58, 74))],
    "porte": [((44, 44), (56, 44)), ((43, 52), (57, 52)), ((44, 60), (56, 60))],
    "debout": [((48, 52), (48, 60)), ((56, 51), (56, 60)), ((64, 52), (64, 60))],
    "course": [((46, 54), (46, 62)), ((54, 53), (54, 62)), ((62, 54), (62, 62))],
    "etire": [((44, 62), (46, 70)), ((54, 58), (56, 67)), ((64, 55), (66, 64))],
    "toilette": [((42, 58), (58, 58)), ((40, 66), (60, 66)), ((42, 74), (58, 74))],
    "boule": [((40, 66), (44, 78)), ((52, 62), (54, 78)), ((64, 64), (64, 78))],
    "regarde": [((42, 54), (58, 54)), ((40, 64), (60, 64)), ((42, 74), (58, 74))],
    "miaule": [((42, 56), (58, 56)), ((40, 66), (60, 66)), ((42, 76), (58, 76))],
    "grimpe": [((42, 46), (58, 46)), ((41, 56), (59, 56)), ((42, 66), (58, 66))],
    "accroche": [((40, 44), (40, 56)), ((50, 43), (50, 56)), ((60, 44), (60, 56))],
    "tombe": [((44, 54), (44, 66)), ((52, 53), (52, 67)), ((60, 54), (60, 66))],
    "atterrit": [((40, 72), (40, 80)), ((50, 71), (50, 81)), ((60, 72), (60, 80))],
    "affut": [((42, 74), (44, 82)), ((54, 70), (56, 80)), ((66, 66), (68, 76))],
}


def _marques_du_corps(p, rb, pose):
    """Les marques du corps, selon le motif de la robe.

    Le manul n'est PAS rayé : son dos porte quelques barres courtes et très espacées, presque
    effacées, rien à voir avec les anneaux nets d'un tigré. Le bengal porte des rosettes — des
    taches cernées, non pleines —, et l'abyssin ne porte rien du tout : son pelage est « tiqueté »,
    chaque poil étant barré de sombre, ce qui ne se dessine pas en traits à cette taille.
    """
    barres = _RAYURES.get(pose, [])
    if rb.motif == "tigre":
        p.setPen(QPen(rb.marques, 3.2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for (x0, y0), (x1, y1) in barres:
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
    elif rb.motif == "manul":
        p.setPen(QPen(rb.marques, 2.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for (x0, y0), (x1, y1) in barres[::2]:          # une barre sur deux, et raccourcie
            mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            p.drawLine(QPointF(mx + (x0 - mx) * 0.45, my + (y0 - my) * 0.45),
                       QPointF(mx + (x1 - mx) * 0.45, my + (y1 - my) * 0.45))
    elif rb.motif == "rosettes":
        p.setPen(QPen(rb.marques, 1.6))
        p.setBrush(Qt.NoBrush)
        for (x0, y0), (x1, y1) in barres:
            for f in (0.25, 0.75):
                p.drawPath(_e(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 2.6, 2.2))
    elif rb.motif == "ecaille":
        p.setPen(Qt.NoPen)
        p.setBrush(rb.marques)
        for k, ((x0, y0), (x1, y1)) in enumerate(barres):
            f = 0.3 + 0.2 * k
            p.drawPath(_e(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 4.4 - 0.6 * k, 3.6))
    p.setPen(Qt.NoPen)
    p.setBrush(Qt.NoBrush)


def _oreille(p, rb, cx, cy, r, s, couche, plume, frem=0.0):
    """Une oreille. Sa FORME dépend de la race, et c'est ce qui se voit en premier.

    `normales` : le triangle du chat domestique. `grandes` : plus hautes et plus écartées
    (siamois, abyssin, bleu russe). `touffues` : les mêmes, avec le plumet du maine coon ou du
    norvégien. `basses` : petites, ARRONDIES et posées bas sur les côtés du crâne — c'est la
    marque du manul, celle à laquelle on le reconnaît sans connaître le reste.
    """
    if frem:
        p.save()
        p.translate(cx + s * r * 0.55, cy - r * 0.35)
        p.rotate(frem * s)
        p.translate(-(cx + s * r * 0.55), -(cy - r * 0.35))
    if rb.oreilles == "basses":
        # Posée sur le FLANC du crâne, presque à hauteur des yeux, et arrondie.
        ox = cx + s * (r * 0.92)
        oy = cy - r * 0.10
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(ox, oy, r * 0.30, r * 0.26))
        p.setPen(Qt.NoPen)
        p.setBrush(rb.oreille_interne)
        p.drawPath(_e(ox + s * 0.6, oy + 0.4, r * 0.17, r * 0.14))
        if frem:
            p.restore()
        return
    haut = {"normales": 24.0, "grandes": 29.0, "touffues": 26.0}[rb.oreilles]
    ecart = {"normales": 13.0, "grandes": 15.0, "touffues": 14.0}[rb.oreilles]
    base = QPointF(cx + s * 9, cy - 9)
    pointe = QPointF(cx + s * (ecart - 5 * couche), cy - haut + (haut * 0.5) * couche)
    bord = QPointF(cx + s * 2, cy - 14)
    o = QPainterPath()
    o.moveTo(base)
    o.lineTo(pointe)
    o.lineTo(bord)
    o.closeSubpath()
    p.setPen(plume)
    p.setBrush(rb.corps)
    p.drawPath(o)
    interne = QPainterPath()
    interne.moveTo(QPointF(base.x() + s * -1, base.y() - 2))
    interne.lineTo(QPointF(pointe.x() + s * -2.5, pointe.y() + 4))
    interne.lineTo(QPointF(bord.x() + s * 1.5, bord.y() - 1))
    interne.closeSubpath()
    p.setPen(Qt.NoPen)
    p.setBrush(rb.oreille_interne)
    p.drawPath(interne)
    if rb.oreilles == "touffues":
        p.setPen(QPen(rb.ventre, 1.0, Qt.SolidLine, Qt.RoundCap))
        for k in (-1.2, 0.0, 1.2):
            p.drawLine(QPointF(pointe.x() + k, pointe.y() + 1),
                       QPointF(pointe.x() + k * 1.8 + s * 1.5, pointe.y() - 4.5))
        p.setPen(Qt.NoPen)
    if frem:
        p.restore()


def _oeil(p, rb, x, y, endormi, regard=(0.0, 0.0)):
    """Un œil. La PUPILLE distingue le manul : ronde, là où le chat domestique a une fente."""
    if endormi:
        p.setPen(QPen(TRAIT, 2.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(x - 4, y - 2, 8, 7), 200 * 16, 140 * 16)
        p.setPen(Qt.NoPen)
        return
    p.setPen(Qt.NoPen)
    if rb.cerne_oeil is not None:
        p.setBrush(rb.cerne_oeil)
        p.drawPath(_e(x, y, 4.6, 4.6))
    # LA PUPILLE SUIT LE REGARD, l'iris non : c'est la pupille qui bouge dans l'œil, et le
    # déplacement est petit — un tiers du rayon de l'iris. Davantage et le chat louche.
    rx, ry = float(regard[0]), float(regard[1])
    if rb.pupille == "ronde":
        p.setBrush(rb.yeux)
        p.drawPath(_e(x, y, 3.4, 3.4))
        p.setBrush(TRAIT)
        p.drawPath(_e(x + rx * 1.3, y + ry * 1.3, 1.7, 1.7))
    else:
        p.setBrush(rb.yeux)
        p.drawPath(_e(x, y, 3.0, 3.6))
        p.setBrush(TRAIT)
        p.drawPath(_e(x + rx * 1.2, y + ry * 1.4, 1.2, 3.1))
    p.setBrush(QColor(255, 255, 255))
    p.drawPath(_e(x + 1.1 + rx * 0.8, y - 1.5 + ry * 0.8, 0.9, 1.1))


def _marques_du_visage(p, rb, cx, cy, r):
    """Les marques propres au motif. Sans elles un manul n'est qu'un chat gris."""
    p.setPen(Qt.NoPen)
    if rb.motif == "manul":
        # Front : les petits points sombres, en deux rangs. Joues : les deux barres obliques.
        p.setBrush(rb.marques)
        for s in (-1, 1):
            for dx, dy in ((3.0, -10.5), (6.6, -9.0), (4.6, -7.0)):
                p.drawPath(_e(cx + s * dx, cy + dy, 0.95, 0.95))
        p.setPen(QPen(rb.marques, 1.7, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for s in (-1, 1):
            p.drawLine(QPointF(cx + s * (r * 0.60), cy + 1.5),
                       QPointF(cx + s * (r * 0.95), cy + 5.5))
            p.drawLine(QPointF(cx + s * (r * 0.52), cy + 5.0),
                       QPointF(cx + s * (r * 0.88), cy + 8.5))
        p.setPen(Qt.NoPen)
    elif rb.motif in ("tigre", "rosettes", "tiquete"):
        p.setPen(QPen(rb.marques, 2.4, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for s in (-1, 1):
            p.drawLine(QPointF(cx + s * 5, cy - 11), QPointF(cx + s * 7, cy - 7))
        p.drawLine(QPointF(cx, cy - 13), QPointF(cx, cy - 8))
        p.setPen(Qt.NoPen)
    elif rb.motif == "tache":
        p.setBrush(rb.marques)
        p.drawPath(_e(cx - 7, cy - 3, 7, 6.5))
    elif rb.motif in ("tricolore", "ecaille"):
        p.setBrush(rb.marques)
        d = QPainterPath()
        d.moveTo(cx - 3, cy - 14)
        d.cubicTo(cx - 14, cy - 10, cx - 14, cy + 2, cx - 6, cy + 4)
        d.cubicTo(cx - 2, cy - 4, cx - 1, cy - 9, cx - 3, cy - 14)
        p.drawPath(d)
    elif rb.motif == "colorpoint":
        p.setBrush(rb.marques)
        p.drawPath(_e(cx, cy + 3, r * 0.72, r * 0.58))


def _tete(p, rb, cx, cy, r=15.0, contour=None, endormi=False, bouche=None,
          oreilles=0.0, anim=None, regard=(0.0, 0.0)):
    """Tête commune à tous les styles ronds. `oreilles` : 0 dressées, 1 couchées.

    `rb.joues` élargit le crâne sans le grandir : le manul et le british ont une face LARGE et
    non une grosse tête, et les agrandir toutes les deux donnerait un chaton, pas un manul.
    """
    plume = QPen(contour, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if contour else Qt.NoPen
    # LA TÊTE SUIT LE REGARD, d'un quart de son rayon. C'est ce qui fait qu'on voit le chat
    # « lever la tête vers » quelque chose au lieu de simplement rouler des yeux : le crâne se
    # déplace, les oreilles avec, et le cou se devine.
    cx += float(regard[0]) * r * 0.22
    cy += float(regard[1]) * r * 0.22
    rx = r * (1.0 + 0.26 * rb.joues)
    ry = r * (0.92 - 0.10 * rb.joues)
    frem = anim.oreille() if anim is not None else 0.0
    for s in (-1, 1):
        # Une SEULE oreille frémit à la fois — celle du côté droit ici. Les deux ensemble
        # donnent un chat qui secoue la tête ; une seule donne un chat qui écoute.
        _oreille(p, rb, cx, cy, r, s, oreilles, plume, frem if s > 0 else 0.0)
    p.setPen(plume)
    p.setBrush(rb.corps)
    p.drawPath(_e(cx, cy, rx, ry))
    if rb.joues > 0.5:                      # la collerette du manul : deux touffes sur les côtés
        p.setPen(Qt.NoPen)
        p.setBrush(rb.ventre)
        for s in (-1, 1):
            p.drawPath(_e(cx + s * rx * 0.80, cy + ry * 0.34, rx * 0.22, ry * 0.30))
    _marques_du_visage(p, rb, cx, cy, r)
    p.setPen(Qt.NoPen)
    p.setBrush(rb.ventre)
    p.drawPath(_e(cx, cy + ry * 0.44, rx * 0.54, ry * 0.36))
    ecart = 6.0 + 1.6 * rb.joues
    ferme = endormi or (anim.clin() if anim is not None else False)
    for s in (-1, 1):
        _oeil(p, rb, cx + s * ecart, cy - 2, ferme, regard)
    p.setBrush(rb.nez)
    p.setPen(Qt.NoPen)
    n = QPainterPath()
    n.moveTo(cx - 2.4, cy + ry * 0.30)
    n.lineTo(cx + 2.4, cy + ry * 0.30)
    n.lineTo(cx, cy + ry * 0.30 + 2.6)
    n.closeSubpath()
    p.drawPath(n)
    if bouche == "miaou":
        p.setBrush(QColor(170, 80, 90))
        p.drawPath(_e(cx, cy + ry * 0.66, 3.2, 3.8))
    # Les moustaches RACCOURCISSENT sur une face large, au lieu de s'allonger. Un manul n'a pas
    # de longues moustaches de chat siamois : sur sa face aplatie, des traits qui dépassent
    # autant que le crâne est large donnent un insecte plutôt qu'un félin.
    p.setPen(QPen(TRAIT, 1.1 - 0.3 * rb.joues, Qt.SolidLine, Qt.RoundCap))
    for s in (-1, 1):
        for dy in (-1.5, 1.5):
            p.drawLine(QPointF(cx + s * (6 + 2 * rb.joues), cy + ry * 0.44 + dy * 0.5),
                       QPointF(cx + s * (17 - 2.5 * rb.joues), cy + ry * 0.44 + dy * 2.2))
    p.setPen(Qt.NoPen)


def _corps(p, rb, pose, contour=None, anim=None, regard=(0.0, 0.0)):
    plume = QPen(contour, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if contour else Qt.NoPen
    # LA QUEUE EST DE LA COULEUR DU CORPS.
    #
    # Elle était tracée avec `marques`, la couleur des rayures. Sur l'esquisse d'origine, qui
    # n'avait qu'une robe rousse, « marques » était un roux à peine plus foncé : la queue passait
    # pour une ombre. Avec un brun tigré, `marques` vaut un brun presque noir — le chat se
    # retrouvait avec une queue d'une autre bête. Les anneaux, eux, sont bien en `marques`, et
    # c'est `_anneaux_de_queue` qui les pose.
    q_coul = rb.corps
    q_ep = 1.0 + 0.10 * rb.queue_touffue
    _sway = anim.queue() if anim is not None else 0.0

    if pose == "assis":
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 60, 38, 48, 50, 48)
        c.cubicTo(62, 48, 72, 60, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, _queue_balancee([(66, 84), (88, 82), (86, 54), (74, 58)], _sway), q_coul, 8 * q_ep)
        p.setPen(plume)
        p.setBrush(rb.ventre)
        for dx in (-9, 3):
            p.drawPath(_e(50 + dx + 3, 84, 6, 4.4))
        _tete(p, rb, 50, 40, 15, contour, anim=anim, regard=regard)

    elif pose == "marche":
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(58, 62, 25, 14))
        # LES PATTES SONT DU CORPS, PAS DU TRAIT. Tracées en noir plein, elles faisaient quatre
        # bâtons sombres sous un chat clair ; cernées et remplies comme le reste, elles
        # appartiennent à l'animal.
        for x0, x1 in ((42, 39), (52, 55), (68, 72), (76, 77)):
            if contour is not None:
                p.setPen(QPen(contour, 6.8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x0, 72), QPointF(x1, 84))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, 72), QPointF(x1, 84))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee([(82, 58), (98, 50), (94, 30), (84, 36)], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 30, 52, 15, contour, anim=anim, regard=regard)

    elif pose == "saut":
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((62, 62), (78, 70), (88, 62)), ((58, 64), (70, 76), (82, 78)),
                         ((40, 60), (28, 52), (20, 42)), ((44, 62), (32, 66), (22, 62))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.8)
            _ligne(p, [a, b, c2], rb.corps, 4.2 if contour is not None else 5.5)
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 58)
        c.cubicTo(42, 44, 66, 44, 74, 58)
        c.cubicTo(66, 70, 42, 70, 34, 58)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, _queue_balancee([(72, 54), (92, 44), (92, 22), (80, 28)], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 28, 44, 14, contour, anim=anim, regard=regard)

    elif pose == "dort":
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(54, 70, 30, 18))
        _ligne(p, _queue_balancee([(80, 74), (98, 66), (92, 88), (58, 84)], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 32, 64, 14, contour, endormi=True, oreilles=0.75, anim=anim, regard=regard)
        p.setPen(QPen(TRAIT, 1.6))
        p.setFont(QFont("DejaVu Sans", 10, QFont.Bold))
        p.drawText(QRectF(50, 26, 40, 18), Qt.AlignLeft, "z")
        p.setFont(QFont("DejaVu Sans", 7, QFont.Bold))
        p.drawText(QRectF(42, 36, 30, 14), Qt.AlignLeft, "z")

    elif pose == "chasse":
        # tapi, arrière-train relevé, prêt à bondir
        p.setBrush(Qt.NoBrush)
        for x in (70, 78):
            if contour is not None:
                p.setPen(QPen(contour, 6.8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, 72), QPointF(x + 2, 86))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, 72), QPointF(x + 2, 86))
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 80)
        c.cubicTo(36, 62, 58, 56, 76, 62)
        c.cubicTo(86, 66, 84, 84, 78, 86)
        c.lineTo(36, 86)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, _queue_balancee([(82, 66), (98, 58), (96, 34), (86, 40)], _sway), q_coul, 7 * q_ep)
        p.setPen(plume)
        p.setBrush(rb.ventre)
        p.drawPath(_e(38, 84, 6, 4))
        _tete(p, rb, 34, 66, 14, contour, anim=anim, regard=regard)

    elif pose == "porte":
        # SOULEVÉ PAR LA NUQUE, D'APRÈS PHOTO.
        #
        # Ce que montre la photo, et que le dessin précédent ratait : le corps PEND À LA
        # VERTICALE, allongé, et non replié en boule. Les pattes avant tombent droit, un peu en
        # avant, les pattes arrière plus bas et plus molles, et la queue s'enroule d'un côté.
        # Le chat est long, pas rond : c'est sa colonne qui s'étire sous son propre poids.
        #
        # ET IL N'Y A PLUS DE MAIN DANS LE SPRITE. La main, c'est le CURSEUR : le point
        # d'accroche `ANCRAGES["porte"]` est la nuque, et l'appelant pose le sprite de façon que
        # cette nuque tombe sous la souris. Dessiner en plus une main dans l'image donnerait deux
        # mains — celle du dessin et le curseur juste à côté — ce qui est pire que pas de main.
        # Le balancement est appliqué par `dessiner`, autour de ce même point.
        #
        # La nuque : le pli de peau pincé, en haut, juste au-dessus du crâne.
        p.setPen(plume)
        p.setBrush(rb.corps)
        pli = QPainterPath()
        pli.moveTo(43, 22)
        pli.cubicTo(45, 10, 55, 10, 57, 22)
        pli.cubicTo(54, 19, 46, 19, 43, 22)
        pli.closeSubpath()
        p.drawPath(pli)
        # Les pattes arrière, les plus basses : molles, légèrement écartées.
        for x, d in ((44, -3), (57, 3)):
            if contour is not None:
                _ligne(p, [(x, 62), (x + d, 76), (x + d * 1.4, 90)], contour, 8.0)
            _ligne(p, [(x, 62), (x + d, 76), (x + d * 1.4, 90)], rb.corps, 5.2)
            p.setPen(Qt.NoPen)
            p.setBrush(rb.ventre)
            p.drawPath(_e(x + d * 1.4, 90, 3.4, 2.6))       # la patte claire, comme sur la photo
        # La queue s'enroule vers la droite, sous le corps.
        _ligne(p, _queue_balancee([(58, 62), (74, 70), (80, 86), (66, 90)], _sway), q_coul, 7 * q_ep)
        # Le corps : un ovale ALLONGÉ verticalement, de la nuque au bassin.
        p.setPen(plume)
        p.setBrush(rb.corps)
        corps = QPainterPath()
        corps.moveTo(40, 36)
        corps.cubicTo(33, 52, 36, 70, 50, 70)
        corps.cubicTo(64, 70, 67, 52, 60, 36)
        corps.closeSubpath()
        p.drawPath(corps)
        # Le poitrail clair, bien visible sur un chat tenu de face.
        p.setPen(Qt.NoPen)
        p.setBrush(rb.ventre)
        poitrail = QPainterPath()
        poitrail.moveTo(45, 38)
        poitrail.cubicTo(41, 52, 44, 66, 50, 66)
        poitrail.cubicTo(56, 66, 59, 52, 55, 38)
        poitrail.closeSubpath()
        p.drawPath(poitrail)
        # Les pattes avant : elles tombent droit le long du corps, pattes claires vers l'avant.
        for x, d in ((43, -1), (58, 1)):
            if contour is not None:
                _ligne(p, [(x, 44), (x + d, 56), (x + d * 2, 66)], contour, 7.0)
            _ligne(p, [(x, 44), (x + d, 56), (x + d * 2, 66)], rb.corps, 4.6)
            p.setPen(Qt.NoPen)
            p.setBrush(rb.ventre)
            p.drawPath(_e(x + d * 2, 66, 3.2, 2.4))
        _tete(p, rb, 50, 28, 14.0, contour, oreilles=0.25, anim=anim, regard=regard)

    elif pose == "caresse":
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 62, 38, 50, 50, 50)
        c.cubicTo(62, 50, 72, 62, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, _queue_balancee([(66, 84), (90, 80), (84, 52), (74, 58)], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 50, 42, 15, contour, endormi=True, anim=anim, regard=regard)
        # petits cœurs
        p.setPen(Qt.NoPen)
        p.setBrush(rb.oreille_interne)
        for (cx, cy, s) in ((76, 26, 1.0), (86, 16, 0.7)):
            h = QPainterPath()
            h.moveTo(cx, cy + 4 * s)
            h.cubicTo(cx - 6 * s, cy - 2 * s, cx - 2 * s, cy - 7 * s, cx, cy - 3 * s)
            h.cubicTo(cx + 2 * s, cy - 7 * s, cx + 6 * s, cy - 2 * s, cx, cy + 4 * s)
            p.drawPath(h)

    elif pose == "debout":
        # DEBOUT, EN ALERTE. Quatre pattes au sol, dos droit, tête haute. C'est la pose de
        # transition entre l'assis et la marche : sans elle, le chat passait d'assis à marchant
        # d'une image à l'autre, ce qui se voit comme un saut.
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(56, 60, 24, 13))
        for x0, x1 in ((40, 40), (50, 50), (66, 66), (74, 74)):
            if contour is not None:
                p.setPen(QPen(contour, 6.8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x0, 70), QPointF(x1, 86))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, 70), QPointF(x1, 86))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["debout"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 28, 44, 15, contour, anim=anim, regard=regard)

    elif pose == "etire":
        # L'ÉTIREMENT. L'avant s'écrase au sol, l'arrière reste haut, le dos se creuse. C'est le
        # geste du réveil, et il ne ressemble à aucun autre : sans le creux du dos, on lit un
        # chat qui rampe.
        p.setPen(plume)
        p.setBrush(rb.corps)
        dos = QPainterPath()
        dos.moveTo(24, 76)
        dos.cubicTo(40, 58, 60, 52, 76, 48)
        dos.cubicTo(84, 56, 82, 74, 70, 78)
        dos.cubicTo(54, 82, 36, 84, 24, 76)
        dos.closeSubpath()
        p.drawPath(dos)
        for x0, y0, x1, y1 in ((30, 76, 22, 86), (40, 78, 36, 86), (68, 70, 72, 86), (76, 66, 80, 84)):
            if contour is not None:
                p.setPen(QPen(contour, 6.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["etire"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 22, 70, 13, contour, anim=anim, regard=regard)

    elif pose == "toilette":
        # LA TOILETTE. Assis, une patte arrière levée, la tête penchée dessus. Ce qui fait lire
        # la pose, c'est que la tête DESCEND vers la patte : une tête droite au-dessus d'une
        # patte levée donne un chat qui montre son ventre.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 62, 38, 50, 50, 50)
        c.cubicTo(62, 50, 72, 62, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        if contour is not None:
            p.setPen(QPen(contour, 7.0, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(58, 78), QPointF(50, 62))
        p.setPen(QPen(rb.corps, 4.6 if contour is not None else 5.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(58, 78), QPointF(50, 62))
        p.setPen(Qt.NoPen)
        p.setBrush(rb.ventre)
        p.drawPath(_e(50, 60, 4.4, 3.4))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["toilette"], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 44, 46, 14, contour, anim=anim, regard=(0.2, 0.9))

    elif pose == "boule":
        # EN BOULE. Le chat dort roulé, la tête rentrée contre le flanc, la queue ramenée devant
        # le nez. Plus serré que la pose « dort », qui est un chat couché sur le côté.
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 72, 27, 17))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["boule"], _sway * 0.3), q_coul, 8 * q_ep)
        _tete(p, rb, 36, 68, 12.5, contour, endormi=True, anim=anim, oreilles=0.55)
        p.setPen(QPen(TRAIT, 1.6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for k, (zx, zy, zs) in enumerate(((66, 44, 1.0), (74, 34, 0.75))):
            p.drawLine(QPointF(zx - 3 * zs, zy - 3 * zs), QPointF(zx + 3 * zs, zy - 3 * zs))
            p.drawLine(QPointF(zx + 3 * zs, zy - 3 * zs), QPointF(zx - 3 * zs, zy + 3 * zs))
            p.drawLine(QPointF(zx - 3 * zs, zy + 3 * zs), QPointF(zx + 3 * zs, zy + 3 * zs))
        p.setPen(Qt.NoPen)

    elif pose == "regarde":
        # ASSIS, LA TÊTE LEVÉE. La pose que prend le chat quand quelque chose bouge à l'écran.
        # Le corps est celui de l'assis, mais la tête monte et le cou s'étire : c'est le
        # redressement qui se lit, pas le regard lui-même, qui ne fait que deux pixels.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 58, 38, 44, 50, 44)
        c.cubicTo(62, 44, 72, 58, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(rb.ventre)
        for dx in (-9, 3):
            p.drawPath(_e(50 + dx + 3, 84, 6, 4.4))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["regarde"], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 50, 32, 15, contour, anim=anim, regard=regard)

    elif pose == "course":
        # LA COURSE. Les quatre pattes quittent le sol en même temps — c'est le galop du chat,
        # et c'est ce qui le distingue de la marche : pattes avant tendues devant, arrière
        # rejetées derrière, dos allongé.
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((62, 62), (76, 64), (88, 58)), ((60, 66), (72, 74), (84, 76)),
                         ((40, 62), (26, 58), (14, 50)), ((42, 66), (30, 72), (18, 70))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.8)
            _ligne(p, [a, b, c2], rb.corps, 4.4)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 60, 26, 12))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["course"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 24, 52, 14, contour, anim=anim, oreilles=0.35, regard=regard)

    elif pose == "grimpe":
        # À LA VERTICALE, CONTRE UN BORD. Le corps est debout, les pattes avant AU-DESSUS de la
        # tête — c'est ainsi qu'un chat s'accroche : il plante ses griffes plus haut que lui et
        # se tire. Des pattes le long du corps donneraient un chat dressé, pas un grimpeur.
        p.setBrush(Qt.NoBrush)
        for y0, y1, dx in ((34, 18, -4), (40, 22, 4)):
            if contour is not None:
                _ligne(p, [(50 + dx, y0), (50 + dx * 1.6, (y0 + y1) / 2), (50 + dx * 2, y1)], contour, 6.8)
            _ligne(p, [(50 + dx, y0), (50 + dx * 1.6, (y0 + y1) / 2), (50 + dx * 2, y1)], rb.corps, 4.4)
        p.setPen(plume)
        p.setBrush(rb.corps)
        corps = QPainterPath()
        corps.moveTo(38, 36)
        corps.cubicTo(32, 58, 36, 80, 50, 80)
        corps.cubicTo(64, 80, 68, 58, 62, 36)
        corps.closeSubpath()
        p.drawPath(corps)
        for x, d in ((42, -3), (58, 3)):
            if contour is not None:
                _ligne(p, [(x, 66), (x + d, 78), (x + d * 1.5, 88)], contour, 6.8)
            _ligne(p, [(x, 66), (x + d, 78), (x + d * 1.5, 88)], rb.corps, 4.4)
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["grimpe"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 50, 30, 14, contour, anim=anim, regard=(regard[0], -0.6))

    elif pose == "accroche":
        # ACCROCHÉ LA TÊTE EN BAS. Les quatre pattes montent vers le plafond, le corps pend, la
        # tête est EN BAS — donc les oreilles pointent vers le bas de l'image et les yeux sont
        # sous le museau. C'est le dessin entier qui est retourné, pas seulement la tête : un
        # corps à l'endroit sous des pattes levées se lit comme un chat qui s'étire.
        p.save()
        p.translate(REFERENCE / 2.0, REFERENCE / 2.0)
        p.rotate(180.0)
        p.translate(-REFERENCE / 2.0, -REFERENCE / 2.0)
        p.setBrush(Qt.NoBrush)
        for x in (36, 46, 56, 66):
            if contour is not None:
                _ligne(p, [(x, 56), (x, 72), (x - 2, 84)], contour, 6.4)
            _ligne(p, [(x, 56), (x, 72), (x - 2, 84)], rb.corps, 4.2)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 50, 24, 13))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee([(26, 48), (12, 40), (10, 22), (20, 26)], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 76, 42, 14, contour, anim=anim, oreilles=0.2)
        p.restore()

    elif pose == "tombe":
        # LA CHUTE. Pattes écartées, queue droite, oreilles rabattues. Un chat qui tombe n'est
        # pas un chat qui saute : il n'a pas d'élan, il s'ouvre pour freiner.
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((62, 56), (76, 50), (86, 42)), ((62, 66), (76, 72), (86, 80)),
                         ((40, 56), (26, 50), (16, 42)), ((40, 66), (26, 72), (16, 80))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.6)
            _ligne(p, [a, b, c2], rb.corps, 4.2)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 60, 21, 15))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["tombe"], _sway * 0.4), q_coul, 7 * q_ep)
        _tete(p, rb, 50, 32, 14, contour, anim=anim, oreilles=0.85, bouche="miaou",
              regard=(0.0, -0.7))

    elif pose == "atterrit":
        # L'ATTERRISSAGE. Tout s'écrase : le corps est bas et large, les pattes pliées, la tête
        # rentrée. C'est l'image qui absorbe le choc, et elle ne dure que deux dixièmes de
        # seconde — sans elle, le chat passe de la chute à l'assis d'un coup, ce qui donne un
        # rebond de ressort.
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 76, 28, 11))
        for x in (34, 44, 58, 68):
            if contour is not None:
                p.setPen(QPen(contour, 6.4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, 80), QPointF(x - 2, 88))
            p.setPen(QPen(rb.corps, 4.0 if contour is not None else 5.2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, 80), QPointF(x - 2, 88))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["atterrit"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 40, 62, 13, contour, anim=anim, oreilles=0.6, regard=regard)

    elif pose == "miaule":
        # LE MIAULEMENT. L'assis, tête levée, gueule ouverte. Le signe qui compte est la bouche :
        # sans elle, c'est la pose « regarde ».
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 58, 38, 46, 50, 46)
        c.cubicTo(62, 46, 72, 58, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["miaule"], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 50, 34, 15, contour, bouche="miaou", anim=anim, regard=(regard[0], -0.5))

    elif pose == "affut":
        # À L'AFFÛT. Le corps colle au sol, l'arrière-train se soulève, la queue fouette. C'est
        # la pose qui précède le bond, et elle se lit à ce que l'ARRIÈRE est plus haut que
        # l'avant — l'inverse de l'étirement.
        p.setPen(plume)
        p.setBrush(rb.corps)
        dos = QPainterPath()
        dos.moveTo(26, 80)
        dos.cubicTo(38, 70, 58, 62, 74, 60)
        dos.cubicTo(82, 68, 80, 82, 68, 84)
        dos.cubicTo(52, 86, 36, 86, 26, 80)
        dos.closeSubpath()
        p.drawPath(dos)
        for x0, y0, x1, y1 in ((36, 82, 34, 88), (46, 84, 46, 88), (66, 80, 70, 88), (74, 76, 78, 88)):
            if contour is not None:
                p.setPen(QPen(contour, 6.4, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
            p.setPen(QPen(rb.corps, 4.0 if contour is not None else 5.2, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, y0), QPointF(x1, y1))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["affut"], _sway * 2.2), q_coul, 7 * q_ep)
        _tete(p, rb, 24, 74, 13, contour, anim=anim, oreilles=0.3, regard=regard)



# --------------------------------------------------------------------------- catalogue des robes
#: Les robes. L'ordre n'a pas d'importance : un chat affiché en tire une au hasard.
ROBES: List[Robe] = [
    # ---- chats domestiques, robes communes
    Robe("roux-tigre", "roux tigré", QColor(244, 164, 78), QColor(214, 124, 44),
         QColor(255, 243, 228), QColor(96, 150, 72), "tigre"),
    Robe("gris-tigre", "gris tigré", QColor(166, 174, 184), QColor(112, 122, 136),
         QColor(240, 243, 247), QColor(196, 160, 60), "tigre"),
    Robe("brun-tigre", "brun tigré", QColor(166, 130, 92), QColor(108, 80, 54),
         QColor(240, 228, 210), QColor(150, 180, 86), "tigre"),
    Robe("creme-tigre", "crème tigré", QColor(238, 214, 176), QColor(206, 172, 126),
         QColor(255, 250, 242), QColor(110, 168, 200), "tigre"),
    Robe("argente-tigre", "argenté tigré", QColor(206, 212, 220), QColor(96, 104, 116),
         QColor(252, 253, 255), QColor(120, 176, 110), "tigre"),
    Robe("noir", "noir", QColor(74, 72, 80), QColor(52, 50, 58), QColor(120, 118, 126),
         QColor(214, 176, 66), "uni", nez=QColor(92, 84, 92),
         oreille_interne=QColor(132, 110, 116)),
    Robe("smoking", "smoking", QColor(70, 70, 78), QColor(50, 50, 58), QColor(250, 250, 252),
         QColor(96, 160, 210), "smoking", nez=QColor(214, 160, 170)),
    Robe("blanc-tache", "blanc, tache à l'œil", QColor(250, 250, 252), QColor(96, 92, 104),
         QColor(255, 255, 255), QColor(110, 168, 200), "tache", contour=QColor(96, 92, 106)),
    Robe("tricolore", "tricolore", QColor(250, 248, 246), QColor(232, 150, 70),
         QColor(255, 255, 255), QColor(120, 160, 96), "tricolore", contour=QColor(104, 96, 92)),
    Robe("ecaille", "écaille de tortue", QColor(92, 74, 66), QColor(226, 146, 52),
         QColor(214, 186, 150), QColor(196, 150, 70), "ecaille", nez=QColor(150, 110, 104)),
    # ---- races
    Robe("siamois", "siamois", QColor(238, 224, 196), QColor(104, 86, 78), QColor(250, 242, 226),
         QColor(96, 168, 212), "colorpoint", oreilles="grandes"),
    Robe("ragdoll", "ragdoll", QColor(246, 238, 224), QColor(132, 114, 126),
         QColor(252, 248, 240), QColor(88, 150, 226), "colorpoint", queue_touffue=2.0,
         contour=QColor(150, 140, 146)),
    Robe("bleu-russe", "bleu russe", QColor(148, 164, 180), QColor(110, 128, 146),
         QColor(214, 226, 238), QColor(120, 186, 120), "uni", oreilles="grandes"),
    Robe("chartreux", "chartreux", QColor(134, 150, 166), QColor(104, 120, 138),
         QColor(186, 200, 214), QColor(226, 164, 56), "uni", joues=0.45),
    Robe("british", "british shorthair", QColor(150, 166, 182), QColor(120, 136, 154),
         QColor(196, 210, 224), QColor(224, 150, 48), "uni", joues=0.7, trapu=0.5),
    Robe("maine-coon", "maine coon", QColor(150, 116, 80), QColor(92, 68, 46),
         QColor(236, 222, 202), QColor(180, 160, 70), "tigre", oreilles="touffues",
         queue_touffue=3.2, trapu=0.35),
    Robe("norvegien", "norvégien", QColor(196, 168, 136), QColor(130, 102, 74),
         QColor(246, 238, 226), QColor(120, 170, 96), "tigre", oreilles="touffues",
         queue_touffue=3.0),
    Robe("bengal", "bengal", QColor(226, 176, 96), QColor(74, 58, 44), QColor(248, 236, 214),
         QColor(118, 180, 102), "rosettes"),
    Robe("abyssin", "abyssin", QColor(198, 140, 86), QColor(132, 86, 52), QColor(240, 214, 182),
         QColor(170, 146, 60), "tiquete", oreilles="grandes"),
    # ---- le manul, trois robes : c'est une espèce sauvage, pas une race domestique
    Robe("manul", "manul (chat de Pallas)", QColor(186, 178, 164), QColor(96, 88, 78),
         QColor(240, 236, 228), QColor(176, 154, 86), "manul",
         oreilles="basses", joues=1.0, trapu=1.0, queue_touffue=4.0, pupille="ronde",
         cerne_oeil=QColor(250, 248, 242), nez=QColor(74, 68, 62), sauvage=True),
    Robe("manul-hiver", "manul, pelage d'hiver", QColor(214, 208, 196), QColor(120, 112, 102),
         QColor(250, 248, 244), QColor(184, 162, 92), "manul",
         oreilles="basses", joues=1.0, trapu=1.0, queue_touffue=5.0, pupille="ronde",
         cerne_oeil=QColor(252, 251, 248), nez=QColor(78, 72, 66), sauvage=True),
    Robe("manul-roux", "manul, pelage roussi", QColor(196, 164, 126), QColor(108, 88, 68),
         QColor(242, 232, 216), QColor(186, 158, 84), "manul",
         oreilles="basses", joues=0.9, trapu=1.0, queue_touffue=4.0, pupille="ronde",
         cerne_oeil=QColor(250, 246, 238), nez=QColor(84, 72, 64), sauvage=True),
]

PAR_CLE = {r.cle: r for r in ROBES}


def robe(cle: str) -> Robe:
    """La robe de clé `cle`, ou la première du catalogue si la clé est inconnue."""
    return PAR_CLE.get(cle, ROBES[0])


def au_hasard(rng: Optional[random.Random] = None) -> Tuple[Robe, str]:
    """Une robe et un style tirés au sort — ce qu'on fait à chaque fois qu'on montre un chat.

    Le tirage porte sur les DEUX : sinon on verrait toujours le même style changer de couleur,
    ce qui se remarque tout de suite et ne ressemble plus à de la variation.
    """
    r = rng or random
    return r.choice(ROBES), r.choice(list(STYLES))


def dessiner(p: QPainter, rb: Robe, style: str = "C", pose: str = "assis",
             taille: int = TAILLE, x: float = 0.0, y: float = 0.0,
             anim: Optional["Anim"] = None, miroir: bool = False,
             regard: Tuple[float, float] = (0.0, 0.0)) -> None:
    """Dessine le chat dans `p`, coin haut-gauche en (x, y), sur `taille` pixels de côté."""
    if style not in STYLES:
        raise ValueError(_tr("style inconnu : %r (attendus : %s)") % (style, ", ".join(STYLES)))
    if pose not in POSES:
        raise ValueError(_tr("pose inconnue : %r (attendues : %s)") % (pose, ", ".join(POSES)))
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(x, y)
    # LE TRAPU EST UNE ÉCHELLE, PAS UN DESSIN À PART.
    #
    # Un manul ou un british n'est pas un chat ordinaire avec de gros traits : il est plus LARGE
    # et plus BAS. Dilater la silhouette entière de quelques pour cent dit cela d'un coup, et
    # surtout le dit dans les sept poses sans en redessiner une seule. Le produit des deux
    # facteurs reste proche de 1, donc l'animal garde sa surface et ne paraît pas grossi.
    # LA MISE À L'ÉCHELLE EST CENTRÉE SUR LA CASE, ET LA MARGE EST MESURÉE.
    #
    # Première version : la dilatation des races massives partait de l'ORIGINE, et le décalage
    # qui la recentrait était calculé pour un contenu de 0 à 100. Or la géométrie va jusqu'à 98
    # et le manul l'étire encore : le débordement à droite ne bougeait pas quand on réduisait la
    # marge, parce que le même décalage poussait vers la droite exactement ce que la réduction
    # faisait rentrer. Les pieds étaient par ailleurs posés sur le bord bas de la case, donc le
    # chat touchait TOUJOURS le bord du bas, quelle que soit la marge. Deux façons différentes
    # de se faire trancher, toutes deux invisibles tant qu'on ne mesure pas les pixels.
    #
    # Version actuelle : on se place au CENTRE de la case, on dilate, et on revient du centre de
    # la géométrie de référence. La dilatation est alors symétrique, et réduire la marge réduit
    # vraiment le débordement — c'est d'ailleurs la preuve que le recentrage était le correctif :
    # avant lui, passer de 0,92 à 0,86 ne changeait RIEN au nombre de sprites rognés.
    # La valeur 0,88 est mesurée sur les 462 combinaisons à 80 px, style B compris — son cerne
    # est un trait de plume, qui déborde de la moitié de son épaisseur. Un test garde le
    # résultat : une robe future qui déborde le dira.
    MARGE = 0.88
    sx = 1.0 + 0.11 * rb.trapu
    sy = 1.0 - 0.06 * rb.trapu
    k = taille / REFERENCE * MARGE
    p.translate(taille / 2.0, taille / 2.0)
    p.scale(k * sx, k * sy)
    p.translate(-REFERENCE / 2.0, -REFERENCE / 2.0)
    # Style B : le cerne net. A et C gardent le cerne propre à la robe, s'il y en a un — c'est
    # lui qui rend visible un chat blanc sur un fond clair.
    if anim is not None:
        # LA RESPIRATION, et le balancement de la pose « porté ».
        #
        # La respiration est une dilatation verticale d'un pour cent autour du bas du corps : au
        # niveau de la poitrine elle se voit, au niveau des pattes elle ne déplace rien, ce qui
        # est exactement ce qu'on veut — un chat qui respire ne décolle pas du sol.
        s = anim.souffle()
        p.translate(0.0, REFERENCE)
        p.scale(1.0, s)
        p.translate(0.0, -REFERENCE)
        if pose == "porte":
            ax, ay = ANCRAGES["porte"]
            p.translate(ax, ay)
            p.rotate(anim.balance())
            p.translate(-ax, -ay)
    if miroir:
        # LE MIROIR EST UNE SYMÉTRIE, PAS UN SECOND JEU DE DESSINS.
        #
        # Un chat qui marche vers la gauche est le même chat que celui qui marche vers la
        # droite, vu de l'autre côté. Redessiner chaque pose dans les deux sens doublerait la
        # géométrie et, surtout, garantirait qu'une correction soit faite d'un côté seulement.
        p.translate(REFERENCE, 0.0)
        p.scale(-1.0, 1.0)
        regard = (-regard[0], regard[1])
    cerne = TRAIT if style == "B" else rb.contour
    vue = _robe_du_style(rb, style)
    _corps(p, vue, pose, cerne, anim, regard)
    _marques_du_corps(p, vue, pose)
    _anneaux_de_queue(p, vue, pose, anim.queue() if anim is not None else 0.0)
    p.restore()


def _robe_du_style(rb: Robe, style: str) -> Robe:
    """La robe telle que ce style la dessine.

    Le style A est « uni » : il efface le MOTIF, pas la couleur. Un bengal en style A reste un
    bengal doré, sans ses rosettes. Le style C garde le motif de la robe. Le style B garde aussi
    le motif et n'ajoute qu'un cerne — autrement « contour net » et « rond uni » donneraient deux
    fois le même chat pour les robes unies.
    """
    if style != "A" or rb.motif == "uni":
        return rb
    plat = Robe(**{k: getattr(rb, k) for k in rb.__dataclass_fields__})
    plat.motif = "uni"
    return plat


def taille_de_la_planche(n: int, cols: int, cote: int, marge: int) -> Tuple[int, int]:
    """Dimensions d'une planche de `n` chats — sert à la planche de contrôle et aux tests."""
    lignes = (n + cols - 1) // cols
    return marge * 2 + cols * cote, marge * 2 + lignes * cote
