"""Images importées dans l'éditeur 2D : poser un PNG ou un JPEG, le déplacer, le redimensionner.

À quoi cela sert. On dessine une molécule d'après une figure d'article, une photo de cahier, un
spectre. Jusqu'ici il fallait garder l'image ouverte dans une autre fenêtre et faire l'aller-retour
des yeux. Posée derrière le dessin, elle sert de calque : on décalque, puis on la retire.

Pourquoi un module à part. Le moteur 2D marche et il n'y a aucune raison de le remuer. Tout ce qui
concerne les images vit ici — le modèle, le test de survol, les poignées, le dessin — et
`view2d.py` ne l'appelle qu'en trois endroits : au dessin, à l'appui et au relâchement de la souris.
Une image ne touche ni aux atomes, ni aux liaisons, ni à l'historique d'annulation de la molécule.

Les coordonnées sont celles du MONDE, comme les atomes, et non des pixels : l'image suit donc le
zoom et le déplacement de la page sans rien de particulier à écrire.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


#: Taille d'une poignée, en pixels d'écran. Les poignées ne suivent PAS le zoom : une poignée
#: devenue minuscule parce qu'on a dézoomé serait introuvable, et c'est l'inverse du but.
POIGNEE = 9.0

#: Les huit poignées : quatre coins et quatre milieux de bord. Les milieux de bord sont ce qui
#: permet de « changer que l'un des bords », demandé explicitement.
#: (nom, fraction en u, fraction en v) — (0,0) est le coin haut-gauche de l'image.
POIGNEES = (("nw", 0.0, 0.0), ("n", 0.5, 0.0), ("ne", 1.0, 0.0),
            ("e", 1.0, 0.5), ("se", 1.0, 1.0), ("s", 0.5, 1.0),
            ("sw", 0.0, 1.0), ("w", 0.0, 0.5))

#: Le curseur qui va avec chaque poignée.
CURSEURS = {"nw": Qt.SizeFDiagCursor, "se": Qt.SizeFDiagCursor,
            "ne": Qt.SizeBDiagCursor, "sw": Qt.SizeBDiagCursor,
            "n": Qt.SizeVerCursor, "s": Qt.SizeVerCursor,
            "e": Qt.SizeHorCursor, "w": Qt.SizeHorCursor}

#: Ce que l'on sait ouvrir. Qt en lit davantage, mais ce sont les deux formats demandés et les
#: seuls dont on puisse promettre qu'ils marcheront partout.
FORMATS = ("png", "jpg", "jpeg")

FILTRE = "Images (*.png *.jpg *.jpeg);;PNG (*.png);;JPEG (*.jpg *.jpeg)"

#: En dessous, l'image n'est plus manipulable : on ne retrouverait plus ses poignées.
MIN_MONDE = 0.25


@dataclass
class Image2D:
    """Une image posée sur la page.

    `x`, `y` : coin haut-gauche, en coordonnées du monde. `w`, `h` : largeur et hauteur, dans les
    mêmes unités. L'image est gardée telle qu'elle a été lue et redimensionnée au dessin : la
    redimensionner dans le modèle perdrait de la définition à chaque poignée tirée.
    """
    img: QImage
    x: float
    y: float
    w: float
    h: float
    chemin: str = ""
    opacite: float = 1.0
    verrouillee: bool = False
    #: Rapport largeur/hauteur d'origine, gardé pour la touche Maj.
    rapport: float = field(default=1.0)
    #: Octets du fichier d'origine, gardés pour pouvoir ÉCRIRE l'image dans le projet.
    #:
    #: Un projet doit pouvoir partir seul par courriel : garder le chemin reviendrait à ne rien
    #: garder, puisque le fichier n'existe pas chez le destinataire. On garde donc les octets tels
    #: qu'ils ont été lus — ré-encoder le QImage changerait la compression et abîmerait un peu
    #: l'image à chaque enregistrement.
    octets: bytes = field(default=b"", repr=False)

    def rect_monde(self) -> Tuple[float, float, float, float]:
        return (self.x, self.y, self.w, self.h)

    def contient(self, u: float, v: float) -> bool:
        """`u`, `v` en coordonnées du monde. L'axe v descend vers le bas de l'image."""
        return (self.x <= u <= self.x + self.w) and (self.y - self.h <= v <= self.y)


class CalqueImages:
    """Les images d'une page, dans l'ordre où elles sont dessinées (la dernière par-dessus).

    Le calque porte son propre historique : une image ajoutée ou déplacée s'annule avec les mêmes
    touches que le reste, sans mêler ces opérations à l'historique de la molécule, qui ne connaît
    que des atomes et des liaisons.
    """

    def __init__(self):
        self.images: List[Image2D] = []
        self.choisie: int = -1
        self._histo: List[List[Tuple]] = []
        self._geste = None          # ("deplacer"|nom de poignée, index, état de départ)

    # ------------------------------------------------------------------ historique
    def _etat(self) -> List[Tuple]:
        return [(im.img, im.x, im.y, im.w, im.h, im.chemin, im.opacite, im.verrouillee, im.rapport)
                for im in self.images]

    def _poser(self, etat: List[Tuple]):
        self.images = [Image2D(*e) for e in etat]
        self.choisie = min(self.choisie, len(self.images) - 1)

    def marquer(self):
        """À appeler AVANT une modification. Garde les cinquante derniers états."""
        self._histo.append(self._etat())
        del self._histo[:-50]

    def annuler(self) -> bool:
        if not self._histo:
            return False
        self._poser(self._histo.pop())
        return True

    # ------------------------------------------------------------------ contenu
    def ajouter(self, chemin, u: float, v: float, largeur_monde: float = 8.0) -> Optional[int]:
        """Charge une image et la pose, centrée sur (u, v). Rend son indice, ou None.

        La largeur de départ est donnée en unités du monde — environ huit longueurs de liaison —
        plutôt qu'en pixels : une capture de 2 000 pixels de large et une vignette de 120 arrivent
        ainsi à la même taille utile, au lieu d'être l'une gigantesque et l'autre invisible.
        """
        p = Path(chemin)
        if p.suffix.lower().lstrip(".") not in FORMATS:
            return None
        img = QImage(str(p))
        if img.isNull():
            return None
        # Les octets d'origine sont gardés pour pouvoir écrire l'image DANS le projet : un fichier
        # qui part par courriel n'emporte pas les images laissées sur le disque de l'expéditeur.
        try:
            octets = p.read_bytes()
        except OSError:
            octets = b""
        rap = img.width() / max(1, img.height())
        w = float(largeur_monde)
        h = w / max(rap, 1e-6)
        self.marquer()
        self.images.append(Image2D(img=img, x=u - w / 2, y=v + h / 2, w=w, h=h,
                                   chemin=str(p), rapport=rap, octets=octets))
        self.choisie = len(self.images) - 1
        return self.choisie

    def retirer(self, i: int) -> bool:
        if not (0 <= i < len(self.images)):
            return False
        self.marquer()
        del self.images[i]
        self.choisie = min(self.choisie, len(self.images) - 1)
        return True

    def vider(self):
        if self.images:
            self.marquer()
        self.images = []
        self.choisie = -1

    def devant(self, i: int) -> bool:
        """Passe l'image au-dessus des autres."""
        if not (0 <= i < len(self.images)) or i == len(self.images) - 1:
            return False
        self.marquer()
        self.images.append(self.images.pop(i))
        self.choisie = len(self.images) - 1
        return True

    def derriere(self, i: int) -> bool:
        if not (0 <= i < len(self.images)) or i == 0:
            return False
        self.marquer()
        self.images.insert(0, self.images.pop(i))
        self.choisie = 0
        return True

    # ------------------------------------------------------------------ désignation
    def sous(self, u: float, v: float) -> int:
        """Indice de l'image sous (u, v), la plus haute d'abord. −1 si aucune."""
        for i in range(len(self.images) - 1, -1, -1):
            if self.images[i].contient(u, v):
                return i
        return -1

    def poignee_sous(self, x: float, y: float, vers_ecran) -> str:
        """Nom de la poignée de l'image choisie sous le point écran, ou "".

        Le test se fait EN PIXELS, pas en unités du monde : une poignée doit rester attrapable
        quelle que soit l'échelle, et sa tolérance est donc une tolérance d'écran.
        """
        if not (0 <= self.choisie < len(self.images)):
            return ""
        im = self.images[self.choisie]
        if im.verrouillee:
            return ""
        tol = POIGNEE
        for nom, fu, fv in POIGNEES:
            px, py = vers_ecran(im.x + fu * im.w, im.y - fv * im.h)
            if abs(x - px) <= tol and abs(y - py) <= tol:
                return nom
        return ""

    # ------------------------------------------------------------------ gestes
    def commencer(self, quoi: str, i: int):
        """Ouvre un geste. L'état de départ sert à calculer le résultat depuis l'origine du
        mouvement plutôt que pas à pas : additionner des déplacements laisse dériver l'image."""
        if not (0 <= i < len(self.images)):
            return
        im = self.images[i]
        if im.verrouillee:
            return
        self.marquer()
        self._geste = (quoi, i, (im.x, im.y, im.w, im.h))

    def en_cours(self) -> bool:
        return self._geste is not None

    def avancer(self, du: float, dv: float, garder_rapport: bool = False):
        """Poursuit le geste. `du`, `dv` : déplacement total depuis le début, dans le monde."""
        if self._geste is None:
            return
        quoi, i, (x0, y0, w0, h0) = self._geste
        im = self.images[i]
        if quoi == "deplacer":
            im.x, im.y = x0 + du, y0 + dv
            return
        x, y, w, h = x0, y0, w0, h0
        # Chaque lettre de la poignée agit sur son bord, et sur lui seul : « n » ne change que le
        # bord haut, « e » que le bord droit. C'est ce qui permet de n'étirer qu'un côté.
        if "w" in quoi:
            x, w = x0 + du, w0 - du
        if "e" in quoi:
            w = w0 + du
        if "n" in quoi:
            y, h = y0 + dv, h0 + dv
        if "s" in quoi:
            h = h0 - dv
        if garder_rapport and quoi in ("nw", "ne", "se", "sw"):
            # Maj sur un coin : on garde les proportions. Le bord le plus déplacé commande, sinon
            # l'image sautille entre deux solutions dès que la souris change de direction.
            if abs(w - w0) >= abs(h - h0):
                h = w / max(im.rapport, 1e-6)
            else:
                w = h * im.rapport
            if "n" in quoi:
                y = y0 + (h - h0)
            if "w" in quoi:
                x = x0 + (w0 - w)
        if w < MIN_MONDE:
            w = MIN_MONDE
            if "w" in quoi:
                x = x0 + w0 - MIN_MONDE
        if h < MIN_MONDE:
            h = MIN_MONDE
            if "n" in quoi:
                y = y0 + MIN_MONDE - h0
        im.x, im.y, im.w, im.h = x, y, w, h

    def finir(self):
        self._geste = None

    # ------------------------------------------------------------------ dessin
    def peindre(self, p: QPainter, vers_ecran, choisie_visible: bool = True):
        """Dessine les images, puis les poignées de celle qui est choisie.

        Appelée AU DÉBUT du dessin de la page : les images sont un calque de fond, sur lequel on
        décalque. Les poignées, elles, sont dessinées par-dessus tout le reste par `peindre_poignees`,
        sans quoi un atome posé dessus les recouvrirait.
        """
        for im in self.images:
            x0, y0 = vers_ecran(im.x, im.y)
            x1, y1 = vers_ecran(im.x + im.w, im.y - im.h)
            cible = QRectF(QPointF(x0, y0), QPointF(x1, y1)).normalized()
            if cible.width() < 1 or cible.height() < 1:
                continue
            p.save()
            if im.opacite < 1.0:
                p.setOpacity(max(0.05, float(im.opacite)))
            p.setRenderHint(QPainter.SmoothPixmapTransform, True)
            p.drawImage(cible, im.img)
            p.restore()

    def peindre_poignees(self, p: QPainter, vers_ecran):
        """Cadre et poignées de l'image choisie, par-dessus le dessin."""
        if not (0 <= self.choisie < len(self.images)):
            return
        im = self.images[self.choisie]
        x0, y0 = vers_ecran(im.x, im.y)
        x1, y1 = vers_ecran(im.x + im.w, im.y - im.h)
        cadre = QRectF(QPointF(x0, y0), QPointF(x1, y1)).normalized()
        p.save()
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(60, 120, 220, 200), 1.4, Qt.DashLine))
        p.drawRect(cadre)
        if not im.verrouillee:
            p.setPen(QPen(QColor(30, 60, 120), 1.2))
            p.setBrush(QColor(255, 255, 255))
            for _nom, fu, fv in POIGNEES:
                px, py = vers_ecran(im.x + fu * im.w, im.y - fv * im.h)
                p.drawRect(QRectF(px - POIGNEE / 2, py - POIGNEE / 2, POIGNEE, POIGNEE))
        else:
            p.setPen(QPen(QColor(120, 126, 140)))
            p.drawText(QRectF(cadre.left(), cadre.top() - 16, 200, 14), Qt.AlignLeft,
                       _tr("verrouillée"))
        p.restore()
