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


#: Taille d'affichage demandée : 80 px de côté.
TAILLE = 80

#: La géométrie est écrite dans un carré de 100, puis mise à l'échelle. Dessiner directement en
#: 80 obligerait à retoucher chaque coordonnée, et un sprite qu'on voudra un jour plus grand
#: repartirait de zéro.
REFERENCE = 100.0

TRAIT = QColor(58, 42, 34)

POSES = ("assis", "marche", "saut", "chasse", "dort", "caresse", "porte")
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
    "porte": [(68, 68), (86, 76), (94, 56), (84, 60)],
    "saut": [(72, 54), (92, 44), (92, 22), (80, 28)],
}


def _point_sur_la_queue(pose, f):
    """Le point à la fraction `f` (0 = naissance, 1 = bout) de la queue, et sa tangente."""
    pts = _QUEUES.get(pose)
    if not pts:
        return None
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = pts
    u = 1.0 - f
    x = u ** 3 * x0 + 3 * u * u * f * x1 + 3 * u * f * f * x2 + f ** 3 * x3
    y = u ** 3 * y0 + 3 * u * u * f * y1 + 3 * u * f * f * y2 + f ** 3 * y3
    dx = 3 * u * u * (x1 - x0) + 6 * u * f * (x2 - x1) + 3 * f * f * (x3 - x2)
    dy = 3 * u * u * (y1 - y0) + 6 * u * f * (y2 - y1) + 3 * f * f * (y3 - y2)
    n = math.hypot(dx, dy) or 1.0
    return x, y, -dy / n, dx / n          # point, puis la NORMALE à la courbe


def _anneaux_de_queue(p, rb, pose):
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
        a = _point_sur_la_queue(pose, 0.88)
        b = _point_sur_la_queue(pose, 1.0)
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
    "porte": [((46, 54), (46, 62)), ((54, 53), (54, 62)), ((62, 54), (62, 62))],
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


def _oreille(p, rb, cx, cy, r, s, couche, plume):
    """Une oreille. Sa FORME dépend de la race, et c'est ce qui se voit en premier.

    `normales` : le triangle du chat domestique. `grandes` : plus hautes et plus écartées
    (siamois, abyssin, bleu russe). `touffues` : les mêmes, avec le plumet du maine coon ou du
    norvégien. `basses` : petites, ARRONDIES et posées bas sur les côtés du crâne — c'est la
    marque du manul, celle à laquelle on le reconnaît sans connaître le reste.
    """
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


def _oeil(p, rb, x, y, endormi):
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
    if rb.pupille == "ronde":
        p.setBrush(rb.yeux)
        p.drawPath(_e(x, y, 3.4, 3.4))
        p.setBrush(TRAIT)
        p.drawPath(_e(x, y, 1.7, 1.7))
    else:
        p.setBrush(rb.yeux)
        p.drawPath(_e(x, y, 3.0, 3.6))
        p.setBrush(TRAIT)
        p.drawPath(_e(x, y, 1.2, 3.1))
    p.setBrush(QColor(255, 255, 255))
    p.drawPath(_e(x + 1.1, y - 1.5, 0.9, 1.1))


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


def _tete(p, rb, cx, cy, r=15.0, contour=None, endormi=False, bouche=None, oreilles=0.0):
    """Tête commune à tous les styles ronds. `oreilles` : 0 dressées, 1 couchées.

    `rb.joues` élargit le crâne sans le grandir : le manul et le british ont une face LARGE et
    non une grosse tête, et les agrandir toutes les deux donnerait un chaton, pas un manul.
    """
    plume = QPen(contour, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if contour else Qt.NoPen
    rx = r * (1.0 + 0.26 * rb.joues)
    ry = r * (0.92 - 0.10 * rb.joues)
    for s in (-1, 1):
        _oreille(p, rb, cx, cy, r, s, oreilles, plume)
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
    for s in (-1, 1):
        _oeil(p, rb, cx + s * ecart, cy - 2, endormi)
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


def _corps(p, rb, pose, contour=None):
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

    if pose == "assis":
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 60, 38, 48, 50, 48)
        c.cubicTo(62, 48, 72, 60, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, [(66, 84), (88, 82), (86, 54), (74, 58)], q_coul, 8 * q_ep)
        p.setPen(plume)
        p.setBrush(rb.ventre)
        for dx in (-9, 3):
            p.drawPath(_e(50 + dx + 3, 84, 6, 4.4))
        _tete(p, rb, 50, 40, 15, contour)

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
        _ligne(p, [(82, 58), (98, 50), (94, 30), (84, 36)], q_coul, 7 * q_ep)
        _tete(p, rb, 30, 52, 15, contour)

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
        _ligne(p, [(72, 54), (92, 44), (92, 22), (80, 28)], q_coul, 7 * q_ep)
        _tete(p, rb, 28, 44, 14, contour)

    elif pose == "dort":
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(54, 70, 30, 18))
        _ligne(p, [(80, 74), (98, 66), (92, 88), (58, 84)], q_coul, 8 * q_ep)
        _tete(p, rb, 32, 64, 14, contour, endormi=True, oreilles=0.75)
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
        _ligne(p, [(82, 66), (98, 58), (96, 34), (86, 40)], q_coul, 7 * q_ep)
        p.setPen(plume)
        p.setBrush(rb.ventre)
        p.drawPath(_e(38, 84, 6, 4))
        _tete(p, rb, 34, 66, 14, contour)

    elif pose == "porte":
        # SOULEVÉ PAR LA NUQUE. Deux choses font lire la pose : la main PINCE derrière la tête,
        # elle ne se pose pas dessus — posée, elle ressemblait à une assiette —, et le corps PEND,
        # c'est-à-dire que les quatre pattes tombent molles au lieu de chercher le sol.
        # Les pattes PENDENT : molles, rapprochées, légèrement rentrées. Écartées et raides,
        # elles faisaient un chat debout sous un chapeau.
        for x, d in ((45, -2), (52, -1), (59, 1), (66, 2)):
            if contour is not None:
                _ligne(p, [(x, 72), (x + d, 84), (x + d - 1, 94)], contour, 7.0)
            _ligne(p, [(x, 72), (x + d, 84), (x + d - 1, 94)], rb.corps, 4.4)
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(42, 46)
        c.cubicTo(34, 62, 42, 78, 56, 76)
        c.cubicTo(70, 74, 72, 56, 64, 44)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, [(68, 68), (86, 76), (94, 56), (84, 60)], q_coul, 7 * q_ep)
        # LA MAIN PASSE DERRIÈRE LA TÊTE, ET ELLE ARRIVE DE BIAIS.
        #
        # Deux essais ont échoué pour la même raison : posée au-dessus du crâne et symétrique,
        # la forme se lit comme un bonnet ou un nœud, quoi qu'on dessine dedans. Ce qui fait
        # comprendre « soulevé par la nuque », c'est que la main vienne de CÔTÉ, qu'elle soit
        # en partie CACHÉE par la tête, et qu'on voie le pli de peau pincé entre les doigts.
        # L'AVANT-BRAS TIENT DANS LA CASE.
        #
        # Il montait jusqu'à y = -26 autour d'un centre à 26 : il sortait donc du carré par le
        # haut et se faisait trancher net par le bord du sprite. Sur une planche de contrôle on
        # voit un rectangle beige coupé, pas une main. Le sprite doit être AUTONOME : il sera
        # posé n'importe où à l'écran, et rien ne garantit qu'il y ait de la place au-dessus.
        p.save()
        p.translate(62, 32)
        p.rotate(28)
        p.scale(0.86, 0.86)
        p.setPen(QPen(TRAIT if contour else rb.marques, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QColor(250, 214, 186))
        avant = QPainterPath()
        avant.moveTo(-7, -26)
        avant.lineTo(9, -26)
        avant.cubicTo(13, -8, 11, 4, 1, 4)
        avant.cubicTo(-9, 4, -11, -8, -7, -26)
        avant.closeSubpath()
        p.drawPath(avant)
        p.setBrush(QColor(246, 204, 176))
        for dx in (-4, 3):
            p.drawPath(_e(dx, 2, 3.4, 4.2))
        p.restore()
        _tete(p, rb, 50, 36, 13, contour, oreilles=0.55)
        # le pli de peau tiré vers le haut, derrière la nuque
        p.setPen(QPen(contour or rb.marques, 2.2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        pli = QPainterPath()
        pli.moveTo(58, 30)
        pli.cubicTo(63, 26, 66, 30, 64, 36)
        p.drawPath(pli)

    elif pose == "caresse":
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 62, 38, 50, 50, 50)
        c.cubicTo(62, 50, 72, 62, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, [(66, 84), (90, 80), (84, 52), (74, 58)], q_coul, 8 * q_ep)
        _tete(p, rb, 50, 42, 15, contour, endormi=True)
        # petits cœurs
        p.setPen(Qt.NoPen)
        p.setBrush(rb.oreille_interne)
        for (cx, cy, s) in ((76, 26, 1.0), (86, 16, 0.7)):
            h = QPainterPath()
            h.moveTo(cx, cy + 4 * s)
            h.cubicTo(cx - 6 * s, cy - 2 * s, cx - 2 * s, cy - 7 * s, cx, cy - 3 * s)
            h.cubicTo(cx + 2 * s, cy - 7 * s, cx + 6 * s, cy - 2 * s, cx, cy + 4 * s)
            p.drawPath(h)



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
             taille: int = TAILLE, x: float = 0.0, y: float = 0.0) -> None:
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
    cerne = TRAIT if style == "B" else rb.contour
    vue = _robe_du_style(rb, style)
    _corps(p, vue, pose, cerne)
    _marques_du_corps(p, vue, pose)
    _anneaux_de_queue(p, vue, pose)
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
