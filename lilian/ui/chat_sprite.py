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
    #: Où en est le bond, de 0 (décollage) à 1 (réception). Posé par la fenêtre à chaque image.
    #: Sans lui, la pose « saut » est une image FIXE : le chat traverse l'air dans la même
    #: position du début à la fin, ce qui se lit comme une silhouette allongée qui glisse — et
    #: c'est exactement ce que l'utilisateur a décrit.
    saut: float = 0.0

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

    def pas(self, vite: bool = False) -> float:
        """Phase du pas, dans [0, 1). C'est l'horloge de la marche.

        Sans elle, un chat qui se déplace garde les pattes figées et l'on voit une image qui
        GLISSE. L'utilisateur l'a dit d'un mot : « il glisse en moonwalk ». Une cadence suffit à
        tout changer, parce que l'œil lit le mouvement des pattes bien avant la silhouette.

        La course est deux fois plus rapide que la marche, ce qui est à peu près le rapport réel,
        et surtout ce qui empêche de confondre les deux à l'écran.
        """
        periode = 0.34 if vite else 0.62
        return (self.t / periode) % 1.0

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


#: Drapeau interne : la tête en cours de dessin est-elle celle d'un chaton ? Posé par
#: `dessiner` le temps du tracé, parce que la géométrie des poses appelle `_tete` à
#: huit endroits et qu'ajouter un paramètre à chacun ferait huit occasions de l'oublier.
_CHATON = False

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
         "tombe", "atterrit", "caresse", "porte",
         "freine", "baille", "patte", "rate", "attrape", "joie", "surprise",
         "agace", "reveil")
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
    # Rentré de quatre unités : le trajet atteignait 98 sur une géométrie de référence qui va
    # de 0 à 100, ce qui ne laissait rien pour l'ÉPAISSEUR du trait. Une queue touffue — le
    # manul, le maine coon — est tracée plus large que les autres et sortait de la case,
    # d'autant plus que le balancement la déporte encore. Un trajet doit laisser la place de sa
    # propre épaisseur ; c'est la troisième fois que ce genre d'oubli se paie, après la
    # dilatation depuis l'origine et la queue de grimpe.
    "chasse": [(80, 66), (94, 58), (92, 34), (83, 40)],
    "dort": [(80, 74), (98, 66), (92, 88), (58, 84)],
    "marche": [(82, 58), (98, 50), (94, 30), (84, 36)],
    "porte": [(58, 62), (74, 70), (80, 86), (66, 90)],
    "debout": [(78, 56), (94, 48), (92, 28), (82, 34)],
    "course": [(74, 58), (92, 58), (98, 42), (88, 42)],
    "etire": [(78, 52), (94, 46), (96, 26), (86, 32)],
    "toilette": [(66, 84), (88, 84), (90, 58), (78, 62)],
    "boule": [(72, 76), (82, 64), (60, 54), (42, 60)],
    "regarde": [(66, 84), (88, 80), (86, 50), (74, 56)],
    "tombe": [(50, 74), (52, 86), (46, 96), (38, 92)],
    "atterrit": [(76, 76), (92, 72), (92, 54), (82, 58)],
    "miaule": [(66, 84), (88, 80), (86, 50), (74, 56)],
    "affut": [(76, 62), (94, 58), (96, 36), (86, 42)],
    "saut": [(72, 54), (92, 44), (92, 22), (80, 28)],
    "freine": [(74, 60), (92, 64), (98, 46), (88, 42)],
    "baille": [(66, 84), (88, 82), (86, 54), (74, 58)],
    "patte": [(66, 84), (90, 78), (88, 52), (76, 56)],
    "rate": [(70, 66), (88, 74), (96, 58), (86, 52)],
    "attrape": [(76, 72), (94, 66), (92, 44), (82, 48)],
    # LA QUEUE DE LA JOIE EST DROITE ET HAUTE. C'est le signe le plus lisible du chat content,
    # bien plus que la tête ou les oreilles — un chat qui arrive la queue en l'air est content,
    # et aucune autre pose ne met la queue à la verticale.
    "joie": [(64, 82), (70, 58), (68, 30), (66, 18)],
    # LA QUEUE DE LA SURPRISE est droite aussi, mais RAIDE et hérissée, et le dos est rond :
    # c'est la combinaison qui distingue la frayeur de la joie.
    "surprise": [(70, 70), (84, 52), (86, 26), (82, 14)],
    "agace": [(66, 84), (92, 86), (96, 62), (84, 66)],
    "reveil": [(74, 78), (94, 76), (92, 54), (80, 58)],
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
        # `degres` ÉTAIT OUBLIÉ ICI, et passé plus bas pour le bout noir. Les anneaux se
        # plaçaient donc sur la queue au repos pendant que le bout suivait la queue balancée :
        # dès que le chat bougeait, les traits se détachaient de la queue et s'alignaient en
        # travers, ce qui donnait le « peigne » visible quand on le tient par la nuque.
        r = _point_sur_la_queue(pose, f, degres)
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
    "tombe": [((44, 54), (44, 66)), ((52, 53), (52, 67)), ((60, 54), (60, 66))],
    "atterrit": [((40, 72), (40, 80)), ((50, 71), (50, 81)), ((60, 72), (60, 80))],
    "affut": [((42, 74), (44, 82)), ((54, 70), (56, 80)), ((66, 66), (68, 76))],
    # Les neuf poses ajoutées. Chaque trait suit le FLANC de la silhouette correspondante : un
    # jeu de rayures recopié d'une autre pose se retrouve dans le vide ou en travers du corps,
    # et un chat tigré dont les rayures flottent à côté de lui se voit immédiatement.
    "freine": [((36, 60), (34, 70)), ((46, 56), (44, 70)), ((58, 56), (58, 70))],
    "baille": [((42, 56), (58, 56)), ((40, 64), (60, 64)), ((42, 72), (58, 72))],
    "patte": [((44, 58), (60, 58)), ((42, 66), (62, 66)), ((44, 74), (60, 74))],
    "rate": [((44, 56), (42, 68)), ((54, 54), (52, 68)), ((64, 56), (62, 68))],
    "attrape": [((42, 62), (40, 76)), ((54, 58), (52, 74)), ((66, 56), (66, 72))],
    "joie": [((42, 56), (58, 56)), ((40, 64), (60, 64)), ((42, 72), (58, 72))],
    "surprise": [((38, 52), (36, 66)), ((50, 44), (50, 60)), ((62, 50), (64, 64))],
    "agace": [((42, 58), (58, 58)), ((40, 66), (60, 66)), ((42, 74), (58, 74))],
    "reveil": [((44, 62), (44, 76)), ((56, 60), (56, 78)), ((68, 62), (68, 76))],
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
        # DES ANNEAUX OUVERTS ET IRRÉGULIERS, ET NON DES OVALES FERMÉS EN GRILLE.
        #
        # Premier dessin : deux ovales fermés, aux fractions 0,25 et 0,75 de chaque barre. Sur
        # une pose où le corps est horizontal et les barres régulièrement espacées, cela fait
        # une grille de trois colonnes par deux rangées — et l'œil y lit « 888 ». L'utilisateur
        # l'a signalé comme un chat portant des chiffres, ce qui décrit très exactement ce qu'on
        # voit : aucune autre lecture ne s'impose devant trois anneaux alignés.
        #
        # La correction est aussi la plus juste : une rosette de bengal n'est pas un anneau
        # fermé mais une tache cernée d'un arc INCOMPLET, et deux rosettes voisines ne sont
        # jamais de même taille ni exactement alignées. On ouvre donc l'anneau, et l'on décale
        # chaque rosette d'un peu — de façon déterministe, calculée sur ses indices, pour que le
        # même chat garde les mêmes taches d'une image à l'autre et ne scintille pas.
        p.setPen(QPen(rb.marques, 1.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for i, ((x0, y0), (x1, y1)) in enumerate(barres):
            for j, f in enumerate((0.22, 0.58, 0.88)):
                # Un décalage propre à chaque rosette, tiré d'un sinus de ses indices : cela se
                # recalcule à l'identique et n'a besoin d'aucun état conservé.
                g = math.sin(i * 2.7 + j * 5.1)
                h = math.cos(i * 3.9 + j * 1.7)
                if j == 2 and i % 2 == 0:
                    continue             # une rosette sur six manque : c'est ce qui casse la grille
                fx = x0 + (x1 - x0) * (f + 0.06 * g)
                fy = y0 + (y1 - y0) * (f + 0.06 * g) + 1.1 * h
                rx, ry = 2.5 + 0.7 * h, 2.1 + 0.5 * g
                # L'arc laisse un quart de tour ouvert, et l'ouverture tourne avec la rosette.
                depart = int((60.0 + 90.0 * g) * 16)
                p.drawArc(QRectF(fx - rx, fy - ry, 2 * rx, 2 * ry), depart, 290 * 16)
                p.setBrush(rb.marques)
                p.setPen(Qt.NoPen)
                p.drawPath(_e(fx, fy, rx * 0.34, ry * 0.34))   # le cœur sombre de la rosette
                p.setPen(QPen(rb.marques, 1.5, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
    elif rb.motif == "ecaille":
        p.setPen(Qt.NoPen)
        p.setBrush(rb.marques)
        for k, ((x0, y0), (x1, y1)) in enumerate(barres):
            f = 0.3 + 0.2 * k
            p.drawPath(_e(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, 4.4 - 0.6 * k, 3.6))
    p.setPen(Qt.NoPen)
    p.setBrush(Qt.NoBrush)


def _oreille(p, rb, cx, cy, r, s, couche, plume, frem=0.0, demi_largeur=None):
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
        # Posée sur le BORD du crâne, à hauteur des yeux, et bien arrondie. L'abscisse part de
        # la demi-largeur réelle du crâne : sur une face large, 0,92 fois le RAYON tombait en
        # plein dans le visage, et l'oreille disparaissait sous lui.
        # PLUS HAUT QUE LE MILIEU DU CRÂNE, ET PEU DE ROSE.
        #
        # Premier placement : à hauteur des yeux et largement remplies d'oreille interne. Le
        # résultat se lisait comme deux JOUES ROSES et non comme des oreilles — la couleur
        # attirait l'œil au mauvais endroit, et la hauteur ne disait rien. Une oreille, même
        # basse, se tient au-dessus de la ligne des yeux ; et le rose n'en occupe qu'un tiers.
        # L'ENVERGURE TOTALE RESTE CELLE D'AVANT, ET C'EST UNE CONTRAINTE RÉELLE.
        #
        # La marge du sprite (`MARGE`) a été mesurée sur l'ancienne silhouette : l'oreille
        # partait alors à 0,92 rayon et mesurait 0,30, soit 1,22 rayon en tout. Mon premier
        # placement corrigé atteignait 1,31, et la pose de traque du manul débordait d'un pixel
        # par la droite — ce qu'un test de cadre a relevé aussitôt. Élargir une silhouette sans
        # reprendre la marge revient à rogner le dessin par son propre bord, défaut déjà
        # rencontré et corrigé une fois. On reste donc sous 1,22.
        dl = demi_largeur if demi_largeur else r
        ox = cx + s * (dl * 0.74)
        oy = cy - r * 0.34
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(ox, oy, r * 0.36, r * 0.32))
        p.setPen(Qt.NoPen)
        p.setBrush(rb.oreille_interne)
        p.drawPath(_e(ox + s * 1.6, oy + 1.2, r * 0.15, r * 0.13))
        if frem:
            p.restore()
        return
    # LES OREILLES RACCOURCIES D'UN QUART.
    #
    # « les chats ont des oreilles aussi trop longues, ça fait lapin ». C'est la LONGUEUR qui
    # compte, pas la hauteur du sommet : l'oreille part de la base, à neuf unités au-dessus du
    # centre du crâne, et monte jusqu'à `haut`. Sa longueur vaut donc `haut − 9`, et c'est
    # cette différence qu'il faut réduire d'un quart — diviser `haut` lui-même aurait enfoncé
    # l'oreille dans le crâne au lieu de la raccourcir.
    #   normales : 24 → 9 + 0,75 × 15 = 20,25
    #   grandes  : 29 → 9 + 0,75 × 20 = 24,00
    #   touffues : 26 → 9 + 0,75 × 17 = 21,75
    haut = {"normales": 20.25, "grandes": 24.0, "touffues": 21.75}[rb.oreilles]
    ecart = {"normales": 13.0, "grandes": 15.0, "touffues": 14.0}[rb.oreilles]
    base = QPointF(cx + s * 9, cy - 9)
    pointe = QPointF(cx + s * (ecart - 5 * couche), cy - haut + (haut * 0.5) * couche)
    bord = QPointF(cx + s * 2, cy - 14)
    # LE BOUT EST ARRONDI, ET NON EN POINTE.
    #
    # Trois segments droits font un triangle, et un triangle fait une oreille de renard ou de
    # diable, pas de chat — « ils ont en général tous des oreilles trop pointues ». Une oreille
    # de chat a un sommet NET mais légèrement émoussé, et des bords très légèrement convexes.
    # On remplace donc le sommet par une courte courbe passant par la pointe, ce qui émousse
    # sans raccourcir : la silhouette reste celle d'une oreille dressée.
    vx, vy = pointe.x() - base.x(), pointe.y() - base.y()
    lv = max(1e-6, (vx * vx + vy * vy) ** 0.5)
    vx, vy = vx / lv, vy / lv
    wx, wy = pointe.x() - bord.x(), pointe.y() - bord.y()
    lw = max(1e-6, (wx * wx + wy * wy) ** 0.5)
    wx, wy = wx / lw, wy / lw
    emousse = lv * 0.18
    a1 = QPointF(pointe.x() - vx * emousse, pointe.y() - vy * emousse)
    a2 = QPointF(pointe.x() - wx * emousse, pointe.y() - wy * emousse)
    o = QPainterPath()
    o.moveTo(base)
    o.lineTo(a1)
    o.quadTo(pointe, a2)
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


def _oeil(p, rb, x, y, endormi, regard=(0.0, 0.0), ouverture="normal"):
    """Un œil. La PUPILLE distingue le manul : ronde, là où le chat domestique a une fente.

    `ouverture` dit l'HUMEUR, et c'est le signal le plus fort du petit visage :
      * « grands »  — la frayeur : l'iris occupe tout l'œil et la pupille se dilate. Même un
        chat domestique a la pupille ronde quand il a peur, donc la fente disparaît ici.
      * « fendus »  — l'agacement : les paupières se referment horizontalement. Le chat
        mécontent plisse les yeux avant de griffer, et c'est ce plissement qu'on lit.
      * « mi-clos » — le plaisir : la paupière supérieure descend à moitié. C'est l'œil du chat
        qui ronronne, et il ne faut surtout pas le confondre avec l'œil fermé du sommeil, qui
        est un simple arc.
    """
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
    if ouverture == "grands":
        p.setBrush(rb.yeux)
        p.drawPath(_e(x, y, 4.2, 4.6))
        p.setBrush(TRAIT)
        p.drawPath(_e(x + rx * 1.1, y + ry * 1.2, 2.6, 2.8))   # la pupille dilatée par la peur
        p.setBrush(QColor(255, 255, 255))
        p.drawPath(_e(x + 1.4, y - 2.0, 1.0, 1.2))
        return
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
    # LES PAUPIÈRES. Elles sont peintes de la couleur du CORPS par-dessus l'œil fini : c'est la
    # façon la plus simple de refermer un œil sans redessiner l'iris, et elle reste juste quelle
    # que soit la robe, puisque la paupière d'un chat est de la couleur de son poil.
    if ouverture in ("fendus", "mi-clos"):
        p.setBrush(rb.corps)
        if ouverture == "fendus":
            p.drawPath(_e(x, y - 3.4, 4.6, 2.6))
            p.drawPath(_e(x, y + 3.4, 4.6, 2.6))
        else:
            p.drawPath(_e(x, y - 3.0, 4.6, 3.0))
        p.setPen(QPen(TRAIT, 1.2, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        haut = y - (1.0 if ouverture == "fendus" else 0.2)
        p.drawLine(QPointF(x - 3.8, haut), QPointF(x + 3.8, haut))
        p.setPen(Qt.NoPen)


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
          oreilles=0.0, anim=None, regard=(0.0, 0.0), yeux="normal"):
    """Tête commune à tous les styles ronds. `oreilles` : 0 dressées, 1 couchées.

    `rb.joues` élargit le crâne sans le grandir : le manul et le british ont une face LARGE et
    non une grosse tête, et les agrandir toutes les deux donnerait un chaton, pas un manul.
    """
    plume = QPen(contour, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin) if contour else Qt.NoPen
    # LA TÊTE SUIT LE REGARD, d'un quart de son rayon. C'est ce qui fait qu'on voit le chat
    # « lever la tête vers » quelque chose au lieu de simplement rouler des yeux : le crâne se
    # déplace, les oreilles avec, et le cou se devine.
    if _CHATON:
        r *= 1.34                       # la grosse tête, seul signe fiable du jeune âge
    cx += float(regard[0]) * r * 0.22
    cy += float(regard[1]) * r * 0.22
    # DE 1,26 × 0,82 À 1,16 × 0,89, soit un rapport qui tombe de 1,54 à 1,30. La face du manul
    # est large, elle n'est pas écrasée : au premier réglage l'utilisateur l'a trouvée
    # « beaucoup trop aplatie », et il avait raison — une tête une fois et demie plus large que
    # haute ne se lit plus comme un crâne de chat.
    rx = r * (1.0 + 0.16 * rb.joues)
    ry = r * (0.92 - 0.03 * rb.joues)
    frem = anim.oreille() if anim is not None else 0.0
    # L'ORDRE DE DESSIN DÉPEND DE LA FORME DE L'OREILLE, et c'est ce qui manquait.
    #
    # Les oreilles dressées se dessinent AVANT le crâne : elles dépassent largement et doivent
    # passer derrière. Les oreilles BASSES du manul, elles, sont posées sur le flanc du crâne —
    # et le crâne du manul est justement le plus LARGE de tous. Dessinées avant, elles étaient
    # intégralement recouvertes : le manul n'avait pas d'oreilles du tout, ce que l'utilisateur
    # a vu avant moi. Elles passent donc après, et leur abscisse se calcule sur `rx`, la
    # demi-largeur RÉELLE du crâne, et non sur `r`.
    basses = (rb.oreilles == "basses")
    if not basses:
        for s in (-1, 1):
            # Une SEULE oreille frémit à la fois — celle du côté droit ici. Les deux ensemble
            # donnent un chat qui secoue la tête ; une seule donne un chat qui écoute.
            _oreille(p, rb, cx, cy, r, s, oreilles, plume, frem if s > 0 else 0.0)
    p.setPen(plume)
    p.setBrush(rb.corps)
    p.drawPath(_e(cx, cy, rx, ry))
    if basses:
        for s in (-1, 1):
            _oreille(p, rb, cx, cy, r, s, oreilles, plume, frem if s > 0 else 0.0,
                     demi_largeur=rx)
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
        _oeil(p, rb, cx + s * ecart, cy - 2, ferme, regard, yeux)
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
    elif bouche == "baille":
        # LE BÂILLEMENT. La gueule est GRANDE — deux fois le miaulement — et on voit la langue
        # au fond. C'est la taille qui fait lire le bâillement : une petite bouche ouverte est
        # un miaulement, et un chat qui bâille à mi-ouverture a simplement l'air étonné.
        # LA GUEULE RESTE DANS LE MENTON. Première version : demi-hauteur 7, centrée à 0,62·ry
        # — sur un crâne dont le rayon vertical EST ry, elle descendait deux unités sous le
        # bord du visage et se lisait comme une langue pendante. Le bas de la bouche doit rester
        # au-dessus du menton, d'où le centre à 0,44·ry et la demi-hauteur 4,6.
        mb = cy + ry * 0.44
        p.setBrush(QColor(150, 66, 78))
        p.drawPath(_e(cx, mb, 4.4, 4.6))
        p.setBrush(QColor(224, 130, 140))
        p.drawPath(_e(cx, mb + 1.8, 2.4, 2.4))
        p.setBrush(QColor(255, 255, 255))
        for s in (-1, 1):                                     # les deux canines
            d = QPainterPath()
            d.moveTo(cx + s * 2.6, mb - 4.0)
            d.lineTo(cx + s * 1.0, mb - 4.0)
            d.lineTo(cx + s * 1.8, mb - 1.2)
            d.closeSubpath()
            p.drawPath(d)
    elif bouche == "content":
        # LA BOUCHE CONTENTE : deux courbes qui remontent. Discrète, mais c'est elle qui sépare
        # la réaction joyeuse de la pose « regarde ».
        p.setPen(QPen(TRAIT, 1.3, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for s in (-1, 1):
            a = QPainterPath()
            a.moveTo(cx, cy + ry * 0.44)
            a.quadTo(cx + s * 3.0, cy + ry * 0.60, cx + s * 5.4, cy + ry * 0.40)
            p.drawPath(a)
        p.setPen(Qt.NoPen)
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
        # LES PATTES MARCHENT.
        #
        # Elles étaient immobiles : le chat traversait l'écran en glissant. Chaque patte suit la
        # même oscillation, décalée d'un quart de période par rapport à sa voisine — c'est la
        # marche en DIAGONALE du chat : avant-gauche et arrière-droite avancent ensemble, puis
        # les deux autres. Le pied se lève ET avance en même temps, sinon on voit quatre
        # essuie-glaces.
        ph = anim.pas() if anim is not None else 0.0
        for k, (x0, x1) in enumerate(((42, 39), (52, 55), (68, 72), (76, 77))):
            a = 2.0 * math.pi * (ph + (0.0, 0.5, 0.5, 0.0)[k])
            avance = 5.5 * math.sin(a)
            leve = max(0.0, 4.5 * math.sin(a))
            if contour is not None:
                p.setPen(QPen(contour, 6.8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x0, 72), QPointF(x1 + avance, 84 - leve))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x0, 72), QPointF(x1 + avance, 84 - leve))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee([(82, 58), (98, 50), (94, 30), (84, 36)], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 30, 52, 15, contour, anim=anim, regard=regard)

    elif pose == "saut":
        # LE BOND SE DÉROULE : il n'est plus une image fixe.
        #
        # Trois moments, interpolés par `anim.saut` : au DÉCOLLAGE les pattes poussent encore en
        # arrière et le corps est ramassé ; au SOMMET tout est tendu, pattes avant en avant ;
        # à la RÉCEPTION les pattes avant descendent chercher le sol et le corps se redresse.
        # Un chat qui garde la même silhouette pendant tout son vol ne saute pas, il glisse.
        u = max(0.0, min(1.0, anim.saut if anim is not None else 0.5))
        tendu = math.sin(math.pi * u) ** 0.7               # 0 aux deux bouts, 1 au sommet
        descente = max(0.0, (u - 0.55) / 0.45)             # ce qui tend vers le sol à la fin
        # LE CORPS BASCULE AVEC LA TRAJECTOIRE.
        #
        # C'est le signe le plus lisible du bond, et il manquait : à la montée le chat pointe
        # le nez vers le HAUT, au sommet il est à plat, à la descente il pique vers le BAS.
        # Sans cette bascule, l'allongement du corps et le jeu des pattes se voient à peine sur
        # quatre-vingts pixels, et les images du début et de la fin se ressemblaient trop —
        # c'est ce que montrait la planche de contrôle. L'angle suit la PENTE de la parabole,
        # donc il est maximal aux deux bouts et nul au sommet, exactement comme la trajectoire.
        # Le sprite regardant vers la gauche, une montée vers la gauche est une rotation
        # horaire, d'où le signe.
        pente = 1.0 - 2.0 * u                              # +1 à la montée, −1 à la descente
        p.save()
        p.translate(50, 58)
        p.rotate(18.0 * pente)
        p.translate(-50, -58)
        p.setBrush(Qt.NoBrush)
        pattes = (((62, 62), (78, 70), (88, 62)), ((58, 64), (70, 76), (82, 78)),
                  ((40, 60), (28, 52), (20, 42)), ((44, 62), (32, 66), (22, 62)))
        for k, (a, b, c2) in enumerate(pattes):
            # Les arrière (k < 2) se tendent au décollage et se replient ensuite ; les avant
            # font l'inverse et descendent à l'approche du sol.
            f = (0.45 + 0.75 * (1.0 - u)) if k < 2 else (0.45 + 0.75 * tendu + 0.5 * descente)
            b2 = (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f + 6.0 * descente * (k >= 2))
            c3 = (a[0] + (c2[0] - a[0]) * f, a[1] + (c2[1] - a[1]) * f + 12.0 * descente * (k >= 2))
            if contour is not None:
                _ligne(p, [a, b2, c3], contour, 6.8)
            _ligne(p, [a, b2, c3], rb.corps, 4.2 if contour is not None else 5.5)
        p.setPen(plume)
        p.setBrush(rb.corps)
        demi = 20.0 + 6.0 * tendu                           # le corps s'allonge au sommet
        haut = 14.0 - 2.5 * tendu
        c = QPainterPath()
        c.moveTo(54 - demi, 58)
        c.cubicTo(54 - demi + 8, 58 - haut, 54 + demi - 8, 58 - haut, 54 + demi, 58)
        c.cubicTo(54 + demi - 8, 58 + haut, 54 - demi + 8, 58 + haut, 54 - demi, 58)
        c.closeSubpath()
        p.drawPath(c)
        _ligne(p, _queue_balancee([(72, 54), (92, 44 - 8 * tendu), (92, 22), (80, 28)], _sway),
               q_coul, 7 * q_ep)
        _tete(p, rb, 54 - demi - 6, 46 + 5.0 * descente, 14, contour, anim=anim,
              oreilles=0.25 * (1.0 - tendu), regard=regard)
        p.restore()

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
        # LA TÊTE QUI SE FROTTE.
        #
        # Un chat caressé ne subit pas la main : il POUSSE sa tête contre elle, en va-et-vient
        # lent. Le mouvement est latéral et ample (trois unités sur cent), à un rythme plus lent
        # que la respiration pour qu'on ne confonde pas les deux. C'est ce geste, et non les
        # cœurs, qui fait lire la caresse.
        frot = 3.0 * math.sin(2.0 * math.pi * (anim.t / 1.7)) if anim is not None else 0.0
        # Les yeux MI-CLOS, pas fermés : l'œil fermé est celui du sommeil. Le chat qui ronronne
        # garde une fente ouverte, et c'est la différence entre « il dort » et « il aime ça ».
        _tete(p, rb, 50 + frot, 42 - abs(frot) * 0.25, 15, contour, anim=anim,
              yeux="mi-clos", bouche="content", regard=regard)
        # PAS D'ONDES SONORES.
        #
        # Il y en avait : trois arcs partant de la gorge, censés figurer le ronronnement. L'idée
        # était de rendre audible ce qu'on ne peut pas entendre. L'utilisateur les a fait
        # retirer, et il a raison sur le fond : ce sprite est un petit animal dessiné, pas une
        # bande dessinée, et des symboles de son posés à côté de lui cassent ce registre. Le
        # plaisir se lit déjà aux yeux mi-clos et à la tête qui pousse contre la main — des
        # signes que le chat DONNE, là où une onde est une annotation du dessinateur.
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
        # LE GALOP : les pattes se replient puis se détendent, toutes ensemble à l'avant et
        # toutes ensemble à l'arrière. Ce n'est pas la marche accélérée — un chat qui court
        # rassemble ses quatre pattes sous lui, puis les projette.
        phc = anim.pas(vite=True) if anim is not None else 0.0
        etal = 1.0 + 0.45 * math.sin(2.0 * math.pi * phc)
        for k, (a, b, c2) in enumerate((((62, 62), (76, 64), (88, 58)), ((60, 66), (72, 74), (84, 76)),
                                        ((40, 62), (26, 58), (14, 50)), ((42, 66), (30, 72), (18, 70)))):
            s = etal if k < 2 else (2.0 - etal)
            b2 = (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)
            c3 = (a[0] + (c2[0] - a[0]) * s, a[1] + (c2[1] - a[1]) * s)
            if contour is not None:
                _ligne(p, [a, b2, c3], contour, 6.8)
            _ligne(p, [a, b2, c3], rb.corps, 4.4)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(50, 60, 26, 12))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["course"], _sway), q_coul, 7 * q_ep)
        _tete(p, rb, 24, 52, 14, contour, anim=anim, oreilles=0.35, regard=regard)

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

    elif pose == "freine":
        # L'ARRÊT PROGRESSIF. Le chat ne s'arrête pas net : il plante ses pattes AVANT et son
        # arrière-train continue, donc le corps se tasse vers l'avant et la tête se relève.
        # Sans cette image, la course se termine sur une disparition du mouvement, ce qui se lit
        # comme un bug d'affichage plutôt que comme un arrêt.
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((62, 64), (74, 74), (80, 86)), ((58, 68), (66, 78), (70, 88)),
                         ((40, 62), (30, 72), (22, 84)), ((44, 64), (36, 74), (30, 86))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.8)
            _ligne(p, [a, b, c2], rb.corps, 4.3 if contour is not None else 5.5)
        p.setPen(plume)
        p.setBrush(rb.corps)
        dos = QPainterPath()
        dos.moveTo(22, 70)
        dos.cubicTo(34, 54, 60, 52, 76, 58)
        dos.cubicTo(82, 68, 78, 78, 66, 78)
        dos.cubicTo(48, 80, 30, 78, 22, 70)
        dos.closeSubpath()
        p.drawPath(dos)
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["freine"], _sway * 1.6), q_coul, 7 * q_ep)
        _tete(p, rb, 22, 56, 14, contour, anim=anim, oreilles=0.45, regard=regard)

    elif pose == "baille":
        # LE BÂILLEMENT. L'assis, la tête rejetée EN ARRIÈRE et la gueule grande ouverte. Le
        # rejet de la tête compte autant que la bouche : un chat qui bâille lève le menton.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 58, 38, 46, 50, 46)
        c.cubicTo(62, 46, 72, 58, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["baille"], _sway), q_coul, 8 * q_ep)
        _tete(p, rb, 52, 32, 15, contour, endormi=True, bouche="baille", anim=anim,
              oreilles=0.3, regard=(regard[0], -0.4))

    elif pose == "patte":
        # LE COUP DE PATTE. Assis, une patte avant LANCÉE vers l'avant, griffes sorties. Le
        # geste doit dépasser franchement la silhouette, sinon on ne voit qu'un chat assis :
        # c'est l'écart entre la patte et le corps qui porte toute la lecture.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(36, 86)
        c.cubicTo(30, 62, 40, 50, 52, 50)
        c.cubicTo(64, 50, 74, 62, 68, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(Qt.NoBrush)
        bras = [(42, 64), (28, 62), (14, 64)]
        if contour is not None:
            _ligne(p, bras, contour, 7.4)
        _ligne(p, bras, rb.corps, 4.8 if contour is not None else 6.0)
        # LE COUSSINET AU BOUT. Sans lui le bras est un bâton ; avec lui c'est une patte, et
        # c'est sur ce petit rond qu'on accroche les griffes.
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(13, 64, 5.4, 4.8))
        p.setPen(QPen(TRAIT, 1.3, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        for dy in (-2.8, 0.4, 3.6):                                # trois griffes, courtes
            p.drawLine(QPointF(9.0, 64 + dy * 0.8), QPointF(4.0, 64 + dy * 1.5))
        p.setPen(Qt.NoPen)
        _ligne(p, _queue_balancee(_QUEUES["patte"], _sway * 1.8), q_coul, 8 * q_ep)
        _tete(p, rb, 52, 34, 15, contour, anim=anim, oreilles=0.35, yeux="fendus",
              regard=(-0.8, 0.2))

    elif pose == "rate":
        # IL A RATÉ. Le corps part de travers, une patte bat l'air, les oreilles tombent. C'est
        # le DÉSÉQUILIBRE qui raconte l'échec : un chat droit qui n'a rien attrapé ne se lit
        # pas, il faut qu'il soit en train de se rattraper.
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((62, 64), (76, 72), (84, 84)), ((56, 68), (62, 80), (62, 88)),
                         ((42, 58), (28, 48), (16, 44)), ((44, 66), (34, 76), (26, 86))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.6)
            _ligne(p, [a, b, c2], rb.corps, 4.2 if contour is not None else 5.4)
        # LE CORPS ET LA TÊTE BASCULENT ENSEMBLE.
        #
        # Première version : seul le corps était tourné, la tête restait posée à l'horizontale
        # en haut à gauche — on voyait un chat couché avec une tête détachée flottant à côté.
        # La rotation enveloppe maintenant les deux, donc le cou reste cousu quoi qu'il arrive.
        p.save()
        p.translate(52, 64)
        p.rotate(-16.0)
        p.translate(-52, -64)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(54, 64, 22, 13))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["rate"], _sway * 2.4), q_coul, 7 * q_ep)
        _tete(p, rb, 30, 56, 14, contour, anim=anim, oreilles=0.8, bouche="miaou",
              yeux="grands", regard=(-0.5, -0.5))
        p.restore()

    elif pose == "attrape":
        # IL A ATTRAPÉ. Les deux pattes avant PLAQUENT la proie au sol, la tête descend dessus,
        # l'arrière-train reste haut. C'est la pose la plus basse du jeu avec l'affût, et ce qui
        # la distingue est que les pattes avant sont JOINTES et tendues vers l'avant-bas.
        # L'ARRIÈRE HAUT, LA TÊTE BASSE.
        #
        # Première version : dos plat et tête au niveau du corps — c'était un chat couché, pas
        # un chat qui plaque sa proie. Ce qui raconte la prise, c'est la DIAGONALE : croupe en
        # haut à droite, épaules au sol à gauche, et les deux pattes avant tendues devant la
        # tête, jointes, comme deux mains qui retiennent quelque chose.
        p.setBrush(Qt.NoBrush)
        for a, b, c2 in (((68, 62), (76, 74), (80, 86)), ((62, 66), (68, 76), (70, 86))):
            if contour is not None:
                _ligne(p, [a, b, c2], contour, 6.6)
            _ligne(p, [a, b, c2], rb.corps, 4.2 if contour is not None else 5.4)
        p.setPen(plume)
        p.setBrush(rb.corps)
        dos = QPainterPath()
        dos.moveTo(28, 80)
        dos.cubicTo(40, 62, 62, 52, 78, 56)
        dos.cubicTo(86, 66, 82, 82, 70, 84)
        dos.cubicTo(52, 88, 36, 86, 28, 80)
        dos.closeSubpath()
        p.drawPath(dos)
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["attrape"], _sway * 1.4), q_coul, 7 * q_ep)
        _tete(p, rb, 30, 66, 13, contour, anim=anim, oreilles=0.25, yeux="fendus",
              regard=(-0.4, 0.8))
        # LES DEUX PATTES AVANT, À PLAT SUR LE SOL, SOUS LA TÊTE.
        #
        # Deuxième essai : elles partaient à la hauteur du museau et se mélangeaient à lui —
        # on lisait un chat à long groin. Elles descendent maintenant au niveau du sol, et la
        # tête les regarde d'en haut : c'est la superposition verticale (tête AU-DESSUS de ce
        # qu'elle tient) qui raconte la prise, pas les pattes elles-mêmes.
        for dy in (0.0, 4.0):
            patte_av = [(34, 80 + dy), (22, 85 + dy), (12, 86 + dy)]
            if contour is not None:
                _ligne(p, patte_av, contour, 7.0)
            _ligne(p, patte_av, rb.corps, 4.5 if contour is not None else 5.6)
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(12, 88, 5.2, 4.2))

    elif pose == "joie":
        # LA RÉACTION JOYEUSE. Queue droite en l'air, oreilles en avant, corps légèrement
        # redressé sur les pattes avant. Le signe qui porte est la QUEUE VERTICALE : c'est le
        # salut du chat content, et aucune autre pose ne la met à la verticale.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 58, 38, 46, 50, 46)
        c.cubicTo(62, 46, 72, 58, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(rb.ventre)
        for dx in (-9, 3):
            p.drawPath(_e(50 + dx + 3, 84, 6, 4.4))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["joie"], _sway * 0.8), q_coul, 8 * q_ep)
        _tete(p, rb, 50, 32, 15, contour, bouche="content", anim=anim, regard=regard)

    elif pose == "surprise":
        # LA SURPRISE. Le dos s'arrondit, les pattes se raidissent, la queue se hérisse et se
        # dresse, les oreilles partent sur les côtés. C'est la silhouette en ARCHE qui se lit de
        # loin — la tête effarée toute seule ne se voit pas à quatre-vingts pixels.
        p.setBrush(Qt.NoBrush)
        for x in (34, 44, 62, 72):
            if contour is not None:
                p.setPen(QPen(contour, 6.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(x, 64), QPointF(x, 86))
            p.setPen(QPen(rb.corps, 4.2 if contour is not None else 5.4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x, 64), QPointF(x, 86))
        p.setPen(plume)
        p.setBrush(rb.corps)
        arche = QPainterPath()
        arche.moveTo(28, 68)
        arche.cubicTo(32, 38, 68, 38, 72, 68)
        arche.cubicTo(62, 74, 38, 74, 28, 68)
        arche.closeSubpath()
        p.drawPath(arche)
        p.setBrush(Qt.NoBrush)
        # La queue hérissée est tracée PLUS ÉPAISSE : le poil qui se dresse double son diamètre,
        # et c'est un signe qu'on lit sans savoir qu'on le lit.
        _ligne(p, _queue_balancee(_QUEUES["surprise"], _sway * 0.5), q_coul, 11 * q_ep)
        # LA TÊTE EST COUSUE À L'AVANT DE L'ARCHE. Première version : posée à (26, 52), elle
        # flottait à côté du dos rond sans le toucher. Le chat effrayé rentre la tête dans les
        # épaules : elle vient donc contre le haut de l'arche, pas à côté d'elle.
        _tete(p, rb, 30, 58, 14, contour, anim=anim, oreilles=0.5, yeux="grands",
              bouche="miaou", regard=(-0.3, -0.4))

    elif pose == "agace":
        # AGACÉ. Assis, mais les oreilles RABATTUES en arrière et la queue qui fouette le sol.
        # Le chat agacé ne bouge presque pas — tout est dans les oreilles couchées, qui sont le
        # signal que l'animal donne avant de griffer.
        p.setPen(plume)
        p.setBrush(rb.corps)
        c = QPainterPath()
        c.moveTo(34, 86)
        c.cubicTo(28, 62, 38, 50, 50, 50)
        c.cubicTo(62, 50, 72, 62, 66, 86)
        c.closeSubpath()
        p.drawPath(c)
        p.setBrush(Qt.NoBrush)
        # `_sway` est multiplié par quatre : le fouettement de la queue est nerveux et ample,
        # c'est lui qui dit l'agacement quand le reste du corps est immobile.
        _ligne(p, _queue_balancee(_QUEUES["agace"], _sway * 4.0), q_coul, 8 * q_ep)
        _tete(p, rb, 50, 38, 15, contour, anim=anim, oreilles=1.0, yeux="fendus",
              regard=regard)

    elif pose == "reveil":
        # LE RÉVEIL. Encore couché, mais la tête se lève et les yeux s'entrouvrent. C'est
        # l'image entre « dort » et « assis » : sans elle, le chat passe du sommeil à la station
        # assise d'une image à l'autre, ce qui donne un sursaut plutôt qu'un réveil.
        p.setPen(plume)
        p.setBrush(rb.corps)
        p.drawPath(_e(54, 72, 29, 16))
        p.setBrush(Qt.NoBrush)
        _ligne(p, _queue_balancee(_QUEUES["reveil"], _sway * 0.6), q_coul, 8 * q_ep)
        _tete(p, rb, 30, 52, 14, contour, endormi=True, anim=anim, oreilles=0.35,
              regard=regard)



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
    Robe("blanc-tache", "blanc, tache à l'œil", QColor(240, 240, 246), QColor(96, 92, 104),
         QColor(252, 252, 255), QColor(110, 168, 200), "tache", contour=QColor(84, 80, 94)),
    Robe("tricolore", "tricolore", QColor(243, 240, 236), QColor(232, 150, 70),
         QColor(253, 252, 250), QColor(120, 160, 96), "tricolore", contour=QColor(92, 84, 80)),
    Robe("ecaille", "écaille de tortue", QColor(92, 74, 66), QColor(226, 146, 52),
         QColor(214, 186, 150), QColor(196, 150, 70), "ecaille", nez=QColor(150, 110, 104)),
    # ---- races
    Robe("siamois", "siamois", QColor(234, 219, 189), QColor(104, 86, 78), QColor(247, 238, 219),
         QColor(96, 168, 212), "colorpoint", oreilles="grandes",
         contour=QColor(146, 130, 110)),
    Robe("ragdoll", "ragdoll", QColor(238, 229, 213), QColor(132, 114, 126),
         QColor(250, 245, 236), QColor(88, 150, 226), "colorpoint", queue_touffue=2.0,
         contour=QColor(128, 118, 124)),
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
    Robe("manul-hiver", "manul, pelage d'hiver", QColor(208, 202, 189), QColor(120, 112, 102),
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
             regard: Tuple[float, float] = (0.0, 0.0), chaton: bool = False) -> None:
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
    # LA MARGE TIENT COMPTE DE L'ÉPAISSEUR DE LA QUEUE.
    #
    # 0,88 a été mesuré sur une queue ORDINAIRE. Une queue touffue — le manul, le maine coon,
    # le ragdoll — est tracée avec un trait sensiblement plus large, et ce surcroît déborde
    # d'un côté du trajet : sur un balayage complet de vingt-deux robes, vingt-huit poses et
    # huit instants de balancement, vingt-sept images sortaient de leur case, TOUTES à queue
    # touffue. Rentrer les trajets un par un ne traite que les cas qu'on a vus, et la prochaine
    # pose ajoutée rouvrirait le défaut ; c'est la marge qui doit connaître l'épaisseur.
    # Le corps TRAPU entre dans le calcul pour la même raison : il est élargi de onze pour cent
    # juste en dessous, et le chaton l'élargit encore. Le balayage complet — vingt-deux mille
    # images, toutes robes, poses, styles, instants et âges — ne laissait plus qu'un seul
    # débordement, celui du chaton british, dont les deux élargissements se composaient.
    MARGE = 0.88 - 0.035 * rb.queue_touffue - 0.030 * rb.trapu
    sx = 1.0 + 0.11 * rb.trapu
    sy = 1.0 - 0.06 * rb.trapu
    if chaton:
        # UN CHATON N'EST PAS UN CHAT RÉDUIT.
        #
        # Réduire la taille du sprite donne un chat lointain, pas un petit. Ce qui fait lire
        # « jeune » est la PROPORTION : la tête est énorme par rapport au corps, les pattes sont
        # courtes, le corps est rond. On garde donc la même géométrie et l'on grossit la tête
        # (voir `_tete`), en tassant légèrement le corps.
        sx *= 1.04
        sy *= 0.93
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
    # L'OMBRE AU SOL.
    #
    # Elle ne dit rien de la robe et change tout au rendu : sans elle, un chat clair sur un fond
    # clair est un dessin au trait qui flotte. Une tache douce sous les pattes le POSE, et elle
    # fonctionne aussi bien sur un fond sombre, où elle ne se voit simplement pas. On l'omet
    # pour les poses qui ne touchent pas le sol — un chat accroché au plafond ou en pleine chute
    # n'a pas d'ombre à ses pieds.
    if pose not in ("tombe", "porte", "saut"):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 26))
        p.drawPath(_e(50, 88, 26, 5.0))
        p.setBrush(QColor(0, 0, 0, 20))
        p.drawPath(_e(50, 88, 18, 3.4))
    cerne = TRAIT if style == "B" else rb.contour
    vue = _robe_du_style(rb, style)
    global _CHATON
    _CHATON = bool(chaton)
    try:
        _corps(p, vue, pose, cerne, anim, regard)
    finally:
        _CHATON = False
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
