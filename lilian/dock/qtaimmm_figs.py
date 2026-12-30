"""Figures d'une campagne QtaiM/MM, dessinées au QPainter et exportables à 600 dpi.

Six figures, et le choix du plan de coupe qui les conditionne toutes.

**Le plan.** Une carte 2D ne montre qu'une tranche : mal choisie, elle coupe à côté de l'interaction et
donne une figure vide mais d'apparence sérieuse. Le plan retenu ici passe par les deux atomes du contact
dominant et par le point critique qui les relie — c'est le plan où l'interaction est entièrement visible,
et le seul qu'on puisse justifier en légende.

**Les six figures.** Graphe topologique, carte de ρ, carte de ∇²ρ, carte de densité de déformation,
surface 3D de ρ, et graphe en radar. Les trois cartes partagent le même plan et la même grille : elles se
lisent superposées mentalement, ce qui n'est possible que si rien ne bouge d'une figure à l'autre.
"""
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import re

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF

from lilian.qm import qtaim

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


BG = QColor(255, 255, 255)
INK = QColor(26, 28, 34)
GRID = QColor(214, 218, 226)

# Couleurs des points critiques : celles de la convention la plus répandue dans la littérature QTAIM,
# pour qu'une figure de Lilian se lise sans réapprendre un code.
CP_COLORS = {"ncp": (90, 96, 110), "bcp": (214, 56, 56), "rcp": (242, 170, 44), "ccp": (62, 132, 214)}
EL_COLORS = {"H": (242, 242, 242), "C": (96, 100, 108), "N": (56, 96, 220), "O": (214, 56, 56),
             "S": (228, 190, 60), "P": (236, 140, 54), "F": (120, 210, 120), "Cl": (90, 200, 110),
             "Br": (170, 90, 50), "I": (150, 80, 190), "Zn": (130, 140, 160), "Mg": (120, 200, 120)}


def _font(px: int, bold: bool = False) -> QFont:
    """Police en PIXELS et non en points : à l'export 600 dpi, les points doubleraient d'échelle."""
    f = QFont("Segoe UI")
    f.setPixelSize(max(6, int(px)))
    f.setBold(bold)
    return f


#: Plafond du nombre de pixels d'une figure. 60 millions font déjà 240 Mo en mémoire, auxquels
#: s'ajoutent les copies internes de Qt et le tampon d'encodage du PNG. Au-delà, l'allocation est
#: refusée par Windows — en silence, en emportant le processus au milieu d'une campagne. Une figure
#: de 60 Mpx imprimée sur une page A4 dépasse déjà 900 points par pouce : le plafond ne retire rien
#: de visible, il écarte l'absurde.
_PIXELS_MAX = 60_000_000


def _canvas(w: int, h: int, scale: float = 1.0) -> Tuple[QImage, QPainter]:
    if float(w) * float(h) * scale * scale > _PIXELS_MAX:
        scale = float(np.sqrt(_PIXELS_MAX / (float(w) * float(h))))
    img = QImage(int(w * scale), int(h * scale), QImage.Format_RGB32)
    # La RÉSOLUTION est inscrite dans le fichier : sans elle, un PNG de 5000 pixels de large est tout
    # de même importé à 96 dpi par un traitement de texte, qui l'étale sur un mètre. L'échelle 1
    # correspond à 96 dpi ; 6,25 donne donc 600 dpi.
    dpm = int(round(96.0 * scale / 0.0254))
    img.setDotsPerMeterX(dpm)
    img.setDotsPerMeterY(dpm)
    img.fill(BG)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(scale, scale)
    return img, p


# ------------------------------------------------------------------------------ plan de coupe
def contact_plane(cl: Dict, contact: Dict, cps: Sequence) -> Dict:
    """Repère orthonormé du plan passant par les deux atomes du contact et par son point critique.

    Trois points définissent un plan ; si le point critique est presque aligné avec les deux atomes — ce
    qui est le cas d'une liaison H bien droite — le troisième vecteur est dégénéré. On prend alors un
    atome voisin du site pour fixer l'orientation, faute de quoi l'axe vertical serait arbitraire et la
    carte tournerait d'une pose à l'autre.
    """
    P = np.asarray(cl["xyz"], float)
    a, b = int(contact["i_lig"]), int(contact["i_rec"])
    o = 0.5 * (P[a] + P[b])
    u = P[b] - P[a]
    u = u / (np.linalg.norm(u) or 1.0)
    cp_pos = np.asarray(cps[contact["cp"]].pos, float) if 0 <= contact["cp"] < len(cps) else o
    w = cp_pos - o
    w = w - np.dot(w, u) * u
    if np.linalg.norm(w) < 1e-3:
        for k in np.argsort(np.linalg.norm(P - o, axis=1)):
            if k in (a, b):
                continue
            w = P[k] - o
            w = w - np.dot(w, u) * u
            if np.linalg.norm(w) > 1e-3:
                break
    if np.linalg.norm(w) < 1e-3:
        w = np.cross(u, [0.0, 0.0, 1.0])
        if np.linalg.norm(w) < 1e-3:
            w = np.cross(u, [0.0, 1.0, 0.0])
    v = w / (np.linalg.norm(w) or 1.0)
    return {"origin": o, "u": u, "v": v, "n": np.cross(u, v), "pair": (a, b)}


def cadre_ligand(cl: Dict, plane: Dict, marge: float = 3.0, mini: float = 4.5,
                 maxi: float = 9.0) -> Dict:
    """Recentre et élargit le plan pour que le LIGAND ENTIER y tienne.

    POURQUOI. Le plan était celui du contact, centré sur son milieu et large de 3,2 Å : on y voyait
    les deux atomes du contact et un ou deux voisins, c'est-à-dire trois ronds dans un dégradé. Sans
    le reste du ligand, rien ne dit de quelle partie de la molécule on parle, et la carte ne se lit
    pas — fût-elle juste.

    On garde l'ORIENTATION du plan, qui vient du contact et qui est ce qui donne son sens à la carte :
    le contact y est contenu, donc son point critique aussi. On ne change que le cadrage — centre et
    demi-largeurs — pour couvrir le ligand et le contact, avec une marge. Le plafond évite qu'un grand
    ligand ne dilue la carte au point qu'on n'y distingue plus rien.
    """
    P = np.asarray(cl["xyz"], float)
    lig = np.asarray(cl["is_ligand"], bool)
    sel = P[lig] if lig.any() else P
    q = _project(plane, sel)
    if q.size == 0:
        return {"plane": plane, "half_u": mini, "half_v": mini * 0.8}
    cu = 0.5 * (float(q[:, 0].min()) + float(q[:, 0].max()))
    cv = 0.5 * (float(q[:, 1].min()) + float(q[:, 1].max()))
    hu = 0.5 * (float(q[:, 0].max()) - float(q[:, 0].min())) + marge
    hv = 0.5 * (float(q[:, 1].max()) - float(q[:, 1].min())) + marge
    hu = max(mini, min(maxi, hu))
    hv = max(mini * 0.8, min(maxi, hv))
    u = np.asarray(plane["u"], float)
    v = np.asarray(plane["v"], float)
    neuf = dict(plane)
    neuf["origin"] = np.asarray(plane["origin"], float) + cu * u + cv * v
    return {"plane": neuf, "half_u": float(hu), "half_v": float(hv)}


def plane_grid(plane: Dict, half_u: float = 3.2, half_v: float = 2.6, n: int = 240):
    """Grille régulière dans le plan ; renvoie (points 3D, forme, étendues)."""
    su = np.linspace(-half_u, half_u, n)
    sv = np.linspace(-half_v, half_v, max(8, int(n * half_v / half_u)))
    U, V = np.meshgrid(su, sv)
    pts = (plane["origin"][None, None, :] + U[..., None] * plane["u"][None, None, :]
           + V[..., None] * plane["v"][None, None, :])
    return pts.reshape(-1, 3), U.shape, (su[0], su[-1], sv[0], sv[-1])


def plane_fields(md, plane: Dict, half_u: float = 3.2, half_v: float = 2.6, n: int = 240) -> Dict:
    """ρ et ∇²ρ sur la grille du plan, en une passe.

    Le laplacien est calculé par différences finies sur la grille elle-même plutôt que point par point :
    une hessienne analytique en chaque point coûterait neuf évaluations de densité par pixel.
    """
    pts, shape, extent = plane_grid(plane, half_u, half_v, n)
    rho = qtaim.density(md, pts).reshape(shape)
    du = (extent[1] - extent[0]) / (shape[1] - 1)
    dv = (extent[3] - extent[2]) / (shape[0] - 1)
    # Dérivée seconde hors du plan : deux tranches décalées le long de la normale. Le décalage suit le pas
    # de la grille, il n'est pas figé : avec un pas hors-plan différent du pas dans le plan, les trois
    # dérivées secondes seraient lissées différemment et le contour ∇²ρ = 0 — qui sépare concentration et
    # déplétion de charge, donc toute la lecture de la carte — se déplacerait.
    off = max(du, dv)
    up = qtaim.density(md, pts + plane["n"][None, :] * off).reshape(shape)
    dn = qtaim.density(md, pts - plane["n"][None, :] * off).reshape(shape)
    d2n = (up - 2.0 * rho + dn) / (off ** 2)
    d2u = np.gradient(np.gradient(rho, du, axis=1), du, axis=1)
    d2v = np.gradient(np.gradient(rho, dv, axis=0), dv, axis=0)
    # Les pas de grille sont en Å, la densité en unités atomiques : le laplacien se ramène en u.a.
    lap = (d2u + d2v + d2n) * (0.52917721092 ** 2)
    # Le reste ne coûte AUCUNE évaluation de densité de plus : tout se déduit des trois grilles déjà
    # calculées (le plan et ses deux tranches voisines). C'est ce qui permet d'afficher le gradient
    # réduit et le signe de λ₂ — donc une carte NCI — aussi vite qu'une carte de densité.
    B = 0.52917721092
    gu = np.gradient(rho, du, axis=1)
    gv = np.gradient(rho, dv, axis=0)
    gn = (up - dn) / (2.0 * off)
    grad = np.sqrt(gu ** 2 + gv ** 2 + gn ** 2) * B          # en u.a. (ρ par bohr)
    denom = 2.0 * (3.0 * np.pi ** 2) ** (1.0 / 3.0) * np.maximum(rho, 1e-10) ** (4.0 / 3.0)
    s = grad / denom
    # Hessien complet, dans le repère du plan. Les termes croisés hors plan se tirent des mêmes
    # tranches : la dérivée en u de la tranche du haut moins celle de la tranche du bas.
    duv = np.gradient(gu, dv, axis=0)
    dun = (np.gradient(up, du, axis=1) - np.gradient(dn, du, axis=1)) / (2.0 * off)
    dvn = (np.gradient(up, dv, axis=0) - np.gradient(dn, dv, axis=0)) / (2.0 * off)
    H = np.empty(rho.shape + (3, 3))
    H[..., 0, 0] = d2u
    H[..., 1, 1] = d2v
    H[..., 2, 2] = d2n
    H[..., 0, 1] = H[..., 1, 0] = duv
    H[..., 0, 2] = H[..., 2, 0] = dun
    H[..., 1, 2] = H[..., 2, 1] = dvn
    return {"rho": rho, "lap": lap, "extent": extent, "shape": shape,
            "grad": grad, "s": s, "hess": H * (B ** 2), "pas": (du, dv, off)}


def lambda2_plan(fields: Dict) -> np.ndarray:
    """Deuxième valeur propre du hessien en chaque point du plan.

    C'est elle qui distingue une interaction attractive et dirigée d'une gêne stérique : ρ seule ne le
    peut pas, et sans elle une carte de gradient réduit ne dit presque rien. Les valeurs propres de
    toute la grille sont calculées d'un coup — un appel LAPACK sur un tableau de matrices 3 × 3, et
    non une boucle Python de cinquante mille tours.
    """
    H = fields.get("hess")
    if H is None:
        return np.zeros(fields["rho"].shape)
    w = np.linalg.eigvalsh(H)                     # déjà triées par ordre croissant
    return w[..., 1]


# ------------------------------------------------------------------------------ échelles
def _log_color(x: float, lo: float = 1e-3, hi: float = 0.5) -> Tuple[int, int, int]:
    """Échelle logarithmique pour ρ : la densité varie sur quatre ordres de grandeur entre un contact
    faible et un cœur atomique. En linéaire, tout ce qui n'est pas un noyau est noir."""
    if not np.isfinite(x) or x <= 0:
        return (255, 255, 255)
    t = (math.log10(max(x, lo)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    t = min(1.0, max(0.0, t))
    stops = [(0.00, (255, 255, 255)), (0.25, (176, 214, 244)), (0.50, (86, 160, 220)),
             (0.72, (240, 196, 72)), (0.88, (226, 108, 52)), (1.00, (138, 24, 24))]
    for k in range(len(stops) - 1):
        t0, c0 = stops[k]
        t1, c1 = stops[k + 1]
        if t <= t1:
            f = (t - t0) / (t1 - t0 or 1.0)
            return tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
    return stops[-1][1]


def _diverge(x: float, lim: float) -> Tuple[int, int, int]:
    """Échelle divergente centrée sur zéro, pour le laplacien et la densité de déformation.

    Le zéro doit rester blanc : c'est lui qui sépare concentration et déplétion de charge, et un zéro
    coloré ferait lire un excès là où il n'y a rien.
    """
    t = 0.0 if lim <= 0 else max(-1.0, min(1.0, x / lim))
    if t >= 0:                                    # vers le bleu : on retire du rouge et du vert
        return (int(255 - 190 * t), int(255 - 110 * t), int(255 - 15 * t))
    s = -t                                        # vers le rouge : on retire du vert et du bleu
    return (int(255 - 20 * s), int(255 - 190 * s), int(255 - 200 * s))


# ------------------------------------------------------------------------------ cartes 2D
def field_limit(field: np.ndarray, plane: Dict, cl: Dict, fields: Dict, skin: float = 0.4,
                pct: float = 98.0) -> float:
    """Borne de l'échelle divergente, calculée LOIN DES NOYAUX.

    Au contact d'un noyau le laplacien atteint plusieurs unités atomiques, contre quelques centièmes dans
    la zone d'interaction. Une borne prise sur le champ entier écrase donc exactement ce qu'on cherche à
    voir : la carte devient deux taches et du blanc. On masque un disque autour de chaque atome du plan,
    et on prend un percentile élevé de ce qui reste.
    """
    ext = fields["extent"]
    h, w = field.shape
    U, V = np.meshgrid(np.linspace(ext[0], ext[1], w), np.linspace(ext[2], ext[3], h))
    mask = np.ones_like(field, bool)
    P = _project(plane, np.asarray(cl["xyz"], float))
    for q in P:
        if abs(q[2]) > 1.0:
            continue
        mask &= ((U - q[0]) ** 2 + (V - q[1]) ** 2) > skin ** 2
    rest = np.abs(field[mask])
    if rest.size < 20:
        rest = np.abs(field)
    return float(np.percentile(rest, pct)) or 1.0


# Jeu de niveaux classique des cartes de laplacien : puissances de 10 multipliées par 2, 4 et 8. Il est
# repris tel quel de la littérature QTAIM pour qu'une carte de Lilian se compare à celles d'un article.
BADER_LEVELS = [s * m * 10.0 ** k for k in (-3, -2, -1, 0) for m in (2.0, 4.0, 8.0) for s in (-1.0, 1.0)]


#: Paliers de l'échelle logarithmique de ρ, repris tels quels de `_log_color`.
_PALIERS_LOG = [(0.00, (255, 255, 255)), (0.25, (176, 214, 244)), (0.50, (86, 160, 220)),
                (0.72, (240, 196, 72)), (0.88, (226, 108, 52)), (1.00, (138, 24, 24))]


def couleurs_log(field: np.ndarray, lo: float = 1e-3, hi: float = 0.5) -> np.ndarray:
    """Le même dégradé que `_log_color`, mais sur tout un tableau d'un coup.

    POURQUOI. La version point par point appelait une fonction Python par pixel : sur une carte de
    240 × 195, cela fait 47 000 appels, soit près d'une seconde — par carte, et à chaque fois qu'on
    bouge le plan. C'est ce coût qui interdisait de piloter les cartes à la souris. Le résultat est
    identique au pixel près ; seule la manière de le calculer change.
    """
    f = np.asarray(field, float)
    t = (np.log10(np.maximum(np.where(np.isfinite(f) & (f > 0), f, lo), lo)) - math.log10(lo)) \
        / (math.log10(hi) - math.log10(lo))
    t = np.clip(t, 0.0, 1.0)
    out = np.zeros(f.shape + (3,), float)
    for k in range(len(_PALIERS_LOG) - 1):
        t0, c0 = _PALIERS_LOG[k]
        t1, c1 = _PALIERS_LOG[k + 1]
        m = (t > t0) & (t <= t1) if k else (t <= t1)
        g = (t - t0) / ((t1 - t0) or 1.0)
        for i in range(3):
            out[..., i] = np.where(m, c0[i] + (c1[i] - c0[i]) * g, out[..., i])
    # Hors du domaine : blanc, comme la version point par point pour x ≤ 0 ou non fini.
    blanc = ~(np.isfinite(f) & (f > 0))
    out[blanc] = 255.0
    return out.astype(np.uint8)


def couleurs_div(field: np.ndarray, lim: float) -> np.ndarray:
    """Échelle divergente vectorisée, strictement celle de `_diverge`."""
    f = np.asarray(field, float)
    t = np.zeros_like(f) if lim <= 0 else np.clip(f / lim, -1.0, 1.0)
    out = np.zeros(f.shape + (3,), float)
    pos = t >= 0
    s = -t
    out[..., 0] = np.where(pos, 255 - 190 * t, 255 - 20 * s)
    out[..., 1] = np.where(pos, 255 - 110 * t, 255 - 190 * s)
    out[..., 2] = np.where(pos, 255 - 15 * t, 255 - 200 * s)
    return out.astype(np.uint8)


def image_depuis_couleurs(rgb: np.ndarray) -> QImage:
    """QImage à partir d'un tableau (h, w, 3) uint8, ligne du bas en premier comme nos champs.

    La copie est indispensable : QImage ne possède pas la mémoire qu'on lui passe, et un tableau
    temporaire libéré juste après laisserait l'image pointer sur du vide.
    """
    arr = np.ascontiguousarray(rgb[::-1])
    h, w = arr.shape[:2]
    return QImage(arr.data, w, h, 3 * w, QImage.Format_RGB888).copy()


def _draw_map(p: QPainter, field: np.ndarray, extent, rect: QRectF, colorer) -> None:
    """Dessine un champ. `colorer` peut être scalaire (ancienne forme) ou vectoriel.

    Un coloriseur vectoriel se signale par l'attribut `vectoriel` ; sans lui on retombe sur la boucle
    point par point, qui reste juste et sert de référence aux tests.
    """
    if getattr(colorer, "vectoriel", False):
        img = image_depuis_couleurs(colorer(field))
    else:
        h, w = field.shape
        img = QImage(w, h, QImage.Format_RGB32)
        for j in range(h):
            for i in range(w):
                r, g, b = colorer(float(field[j, i]))
                img.setPixel(i, h - 1 - j, (0xFF << 24) | (r << 16) | (g << 8) | b)
    # Sans interpolation, chaque case de la grille devient un carré visible une fois l'image agrandie au
    # format de la figure : c'est l'escalier qui trahit une carte faite à la va-vite.
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.drawImage(rect, img)


def _vectoriel(fn):
    fn.vectoriel = True
    return fn


def segments_niveau(field: np.ndarray, level: float):
    """Carrés marchants vectorisés : rend (n, 4) en coordonnées d'INDICE (i0, j0, i1, j1).

    La boucle Python d'origine parcourait chaque case pour chaque niveau : 47 000 cases × 5 niveaux
    = un quart de million de tours par carte. Ici, chacun des quatre côtés de toutes les cases est
    traité en une opération.

    Les cases à quatre traversées sont des cols : deux segments y passent, et les apparier autrement
    donne l'autre branche du col. On retient l'appariement (0,1) et (2,3), le même que faisait la
    boucle d'origine en tombant sur ses deux premiers points.
    """
    f = np.asarray(field, float)
    h, w = f.shape
    if h < 2 or w < 2:
        return np.zeros((0, 4))
    coins = [f[:-1, :-1], f[:-1, 1:], f[1:, 1:], f[1:, :-1]]
    I, J = np.meshgrid(np.arange(w - 1), np.arange(h - 1))
    idx = [(I, J), (I + 1, J), (I + 1, J + 1), (I, J + 1)]
    pi = np.full((h - 1, w - 1, 4), np.nan)
    pj = np.full((h - 1, w - 1, 4), np.nan)
    for k in range(4):
        a, b = coins[k], coins[(k + 1) % 4]
        m = (a - level) * (b - level) < 0
        d = b - a
        g = np.where(m, (level - a) / np.where(d == 0, 1.0, d), np.nan)
        (ia, ja), (ib, jb) = idx[k], idx[(k + 1) % 4]
        pi[..., k] = ia + (ib - ia) * g
        pj[..., k] = ja + (jb - ja) * g
    ok = ~np.isnan(pi)
    n = ok.sum(axis=2)
    sortie = []
    for attendu, paires in ((2, ((0, 1),)), (4, ((0, 1), (2, 3)))):
        cases = np.argwhere(n == attendu)
        if not len(cases):
            continue
        a = pi[cases[:, 0], cases[:, 1], :]
        b = pj[cases[:, 0], cases[:, 1], :]
        ordre = np.argsort(np.isnan(a), axis=1, kind="stable")
        a = np.take_along_axis(a, ordre, axis=1)
        b = np.take_along_axis(b, ordre, axis=1)
        for k0, k1 in paires:
            sortie.append(np.stack([a[:, k0], b[:, k0], a[:, k1], b[:, k1]], axis=1))
    return np.concatenate(sortie) if sortie else np.zeros((0, 4))


def _contours(p: QPainter, field: np.ndarray, extent, rect: QRectF, levels, color: QColor,
              width: float = 1.0, dashed: bool = False) -> None:
    """Courbes de niveau par carrés marchants, tracées sur le même cadre que la carte."""
    h, w = field.shape
    sx = rect.width() / (w - 1)
    sy = rect.height() / (h - 1)
    pen = QPen(color, width)
    if dashed:
        pen.setStyle(Qt.DashLine)
    p.setPen(pen)

    def xy(i, j):
        return QPointF(rect.left() + i * sx, rect.bottom() - j * sy)

    for lv in levels:
        for j in range(h - 1):
            for i in range(w - 1):
                v = [field[j, i], field[j, i + 1], field[j + 1, i + 1], field[j + 1, i]]
                idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                pts = []
                for k in range(4):
                    a, b = v[k], v[(k + 1) % 4]
                    if (a - lv) * (b - lv) < 0:
                        f = (lv - a) / (b - a)
                        p0, p1 = idx[k], idx[(k + 1) % 4]
                        pts.append(xy(p0[0] + (p1[0] - p0[0]) * f, p0[1] + (p1[1] - p0[1]) * f))
                if len(pts) == 2:
                    p.drawLine(pts[0], pts[1])


def _project(plane: Dict, P: np.ndarray) -> np.ndarray:
    d = P - plane["origin"][None, :]
    return np.stack([d @ plane["u"], d @ plane["v"], d @ plane["n"]], axis=1)


def _frame(p: QPainter, rect: QRectF, extent, title: str, sub: str = "") -> None:
    # Sans pinceau vide, ce drawRect REMPLIT le cadre : il effacerait la carte qu'on vient de dessiner,
    # avec la couleur laissée par le dernier atome tracé. L'état du QPainter se transmet d'un appel à
    # l'autre, et un contour n'est un contour que si le pinceau est vide.
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 1.2))
    p.drawRect(rect)
    p.setFont(_font(15, True))
    p.drawText(QRectF(rect.left(), rect.top() - 42, rect.width(), 20), Qt.AlignLeft, _tr(title))
    if sub:  # le sous-titre est peint lui aussi, donc traduit ici
        p.setFont(_font(11))
        p.setPen(QPen(QColor(92, 97, 112)))
        p.drawText(QRectF(rect.left(), rect.top() - 22, rect.width(), 18), Qt.AlignLeft,
                   _tr(sub))
    p.setFont(_font(10))
    p.setPen(QPen(QColor(92, 97, 112)))
    p.drawText(QRectF(rect.left(), rect.bottom() + 3, rect.width(), 16), Qt.AlignHCenter,
               _tr("%.1f Å ↔ %.1f Å dans le plan du contact") % (extent[0], extent[1]))


def _atoms_on_plane(p: QPainter, cl: Dict, plane: Dict, rect: QRectF, extent,
                    tol: float = 0.45, etiquettes: bool = True):
    """Atomes de la coupe, et le SQUELETTE du ligand projeté derrière eux.

    Le dessin ne montrait que les atomes à moins d'un demi-ångström du plan : trois ou quatre ronds
    dans un dégradé, dont rien ne disait à quelle molécule ils appartenaient. On ajoute donc, en trait
    pâle, la projection du ligand entier — c'est un repère, pas une mesure, et il est dessiné assez
    discrètement pour qu'on ne le confonde pas avec la densité.

    Les atomes gardent leur règle : pleins dans la coupe, estompés au-delà, avec leur distance au plan
    écrite à côté. Un atome hors du plan ne porte pas la densité qu'on voit sous lui, et le laisser
    croire serait faux ; le faire disparaître l'était tout autant, puisqu'on perdait la molécule.
    """
    P = _project(plane, np.asarray(cl["xyz"], float))
    lig = np.asarray(cl["is_ligand"], bool)
    sx = rect.width() / (extent[1] - extent[0])
    sy = rect.height() / (extent[3] - extent[2])

    def ecran(q):
        return QPointF(rect.left() + (q[0] - extent[0]) * sx, rect.bottom() - (q[1] - extent[2]) * sy)

    dedans = [k for k, q in enumerate(P)
              if extent[0] <= q[0] <= extent[1] and extent[2] <= q[1] <= extent[3]]
    # Le squelette, d'abord, pour qu'il passe sous tout le reste.
    p.setBrush(Qt.NoBrush)
    for a, b in _covalent_pairs(np.asarray(cl["xyz"], float), cl["els"]):
        if a not in dedans or b not in dedans:
            continue
        if not (lig[a] and lig[b]):
            continue
        p.setPen(QPen(QColor(60, 66, 80, 90), 2.0))
        p.drawLine(ecran(P[a]), ecran(P[b]))
    p.setFont(_font(11, True))
    for k in dedans:
        q = P[k]
        hors = abs(float(q[2]))
        if hors > 2.2:
            continue                      # trop loin : même en repère, cela n'aiderait plus
        proche = hors <= tol
        pt = ecran(q)
        el = cl["els"][k]
        col = QColor(*EL_COLORS.get(el, (150, 150, 150)))
        if not proche:
            col.setAlpha(70)
        r = 7.0 if el != "H" else 5.0
        p.setPen(QPen(INK if proche else QColor(90, 96, 110, 90), 1.0))
        p.setBrush(col)
        p.drawEllipse(pt, r, r)
        p.setPen(QPen((INK if el == "H" else QColor(255, 255, 255)) if proche
                      else QColor(90, 96, 110, 120)))
        if etiquettes:
            p.drawText(QRectF(pt.x() - 14, pt.y() - 8, 28, 16), Qt.AlignCenter, el)
            if not proche:
                p.setFont(_font(8))
                p.setPen(QPen(QColor(120, 126, 140, 170)))
                p.drawText(QRectF(pt.x() - 22, pt.y() + 5, 44, 12), Qt.AlignCenter, "%.1f Å" % hors)
                p.setFont(_font(11, True))
    p.setBrush(Qt.NoBrush)


def density_map(md, cl: Dict, plane: Dict, fields: Dict, path: str, scale: float = 1.0,
                title: str = "Densité électronique", sous: str = "", opts: Optional[Dict] = None) -> str:
    """Carte de ρ dans le plan du contact, avec les niveaux usuels en pointillés.

    `opts` : bornes de l'échelle, lignes de niveau, atomes, étiquettes, légende — voir
    `OPTIONS_FIGURES["densite"]`. Les bornes sont le réglage qui compte : la densité d'un contact
    faible vaut cent fois moins que celle d'une liaison covalente, si bien qu'une échelle réglée sur
    les liaisons ne montre rien des contacts, qui sont pourtant le sujet de la figure.
    """
    o = options_figure("densite", opts)
    lo, hi = float(o["rho_lo"]), float(o["rho_hi"])
    if hi <= lo:                            # réglage incohérent : on revient aux bornes usuelles
        lo, hi = 1e-3, 0.5
    img, p = _canvas(760, 560, scale)
    rect = QRectF(70, 70, 620, 420)
    ext = fields["extent"]
    _draw_map(p, fields["rho"], ext, rect, lambda v: _log_color(v, lo, hi))
    niveaux = [n for n in (0.002, 0.01, 0.05, 0.1, 0.2) if lo <= n <= hi]
    if o["contours"] and niveaux:
        _contours(p, fields["rho"], ext, rect, niveaux, QColor(40, 44, 54, 150), 0.9, dashed=True)
    if o["atomes"]:
        _atoms_on_plane(p, cl, plane, rect, ext, etiquettes=bool(o["etiquettes"]))
    detail = ("échelle logarithmique de %g à %g u.a." % (lo, hi)
              + (" ; niveaux " + " · ".join(("%g" % n).replace(".", ",") for n in niveaux)
                 if o["contours"] and niveaux else ""))
    _frame(p, rect, ext, title, detail + (" · " + sous if sous else ""))
    if o["legende"]:
        _legend_log(p, QRectF(70, 510, 620, 16), lo, hi)
    p.end()
    img.save(path)
    return path


def laplacian_map(md, cl: Dict, plane: Dict, fields: Dict, path: str, scale: float = 1.0,
                  sous: str = "", opts: Optional[Dict] = None) -> str:
    """Carte de ∇²ρ. Le signe est l'information : négatif = charge concentrée (liaison covalente, paire
    libre), positif = charge déplétée (liaison H, contact ionique).

    `opts["lap_lim"]` fixe la borne de l'échelle ; à 0, Lilian la déduit des données comme avant.
    C'est le réglage décisif de cette carte : trop large, tout paraît neutre ; trop étroite, tout
    sature. Aucune valeur ne convient à tous les systèmes, et c'est pourquoi elle se règle.
    """
    o = options_figure("laplacien", opts)
    img, p = _canvas(760, 560, scale)
    rect = QRectF(70, 70, 620, 420)
    ext = fields["extent"]
    lap = fields["lap"]
    lim = float(o["lap_lim"]) or field_limit(lap, plane, cl, fields)
    _draw_map(p, lap, ext, rect, lambda v: _diverge(v, lim))
    if o["contours"]:
        _contours(p, lap, ext, rect, BADER_LEVELS, QColor(40, 44, 54, 110), 0.7)
    if o["zero"]:
        _contours(p, lap, ext, rect, [0.0], QColor(20, 20, 20, 220), 1.5)
    if o["atomes"]:
        _atoms_on_plane(p, cl, plane, rect, ext, etiquettes=bool(o["etiquettes"]))
    _frame(p, rect, ext, "Laplacien de la densité ∇²ρ",
           "rouge : charge concentrée (∇²ρ < 0) · bleu : déplétée (∇²ρ > 0) · échelle ±%g u.a." % lim
           + (" · " + sous if sous else ""))
    if o["legende"]:
        _legend_div(p, QRectF(70, 510, 620, 16), lim, "u.a.")
    p.end()
    img.save(path)
    return path


def deformation_map(md, cl: Dict, plane: Dict, fields: Dict, path: str, basis: str = "",
                    scale: float = 1.0, opts: Optional[Dict] = None) -> str:
    """Densité de déformation : ρ(molécule) − Σ ρ(atomes libres), dans le même plan.

    Elle montre ce que la liaison a DÉPLACÉ, et non ce qui est là : c'est la figure qui répond à « où
    l'électron est-il allé en formant ce contact ? ». Elle exige les densités des atomes isolés, calculées
    dans la même base — sans quoi la différence ne voudrait rien dire.
    """
    pro = promolecule_density(cl, plane, fields, basis)
    if pro is None:
        return ""
    diff = fields["rho"] - pro
    img, p = _canvas(760, 560, scale)
    rect = QRectF(70, 70, 620, 420)
    ext = fields["extent"]
    # Un masque de 0,3 Å laisse passer la queue du pic nucléaire, qui vaut dix fois la déformation de
    # valence : l'échelle serait fixée par le cœur des atomes et la figure ne montrerait plus rien de la
    # liaison. À 0,5 Å on ne garde que la zone de valence, la seule que cette carte sert à lire.
    o = options_figure("deformation", opts)
    lim = float(o["def_lim"]) or field_limit(diff, plane, cl, fields, skin=0.5)
    _draw_map(p, diff, ext, rect, lambda v: _diverge(-v, lim))
    if o["contours"]:
        _contours(p, diff, ext, rect, [0.0], QColor(30, 30, 30, 170), 1.2)
    if o["atomes"]:
        _atoms_on_plane(p, cl, plane, rect, ext, etiquettes=bool(o["etiquettes"]))
    _frame(p, rect, ext, "Densité de déformation",
           "ρ(agrégat) − Σ ρ(atomes libres) · rouge : densité gagnée · bleu : densité perdue "
           "· échelle ±%g u.a." % lim)
    if o["legende"]:
        _legend_div(p, QRectF(70, 510, 620, 16), lim, "u.a.", flip=True)
    p.end()
    img.save(path)
    return path


_ATOM_CACHE: Dict[Tuple[str, str], object] = {}


def promolecule_density(cl: Dict, plane: Dict, fields: Dict, basis: str = "") -> Optional[np.ndarray]:
    """Somme des densités d'atomes isolés sur la grille du plan.

    Chaque atome est calculé une fois par élément et par base, puis réutilisé : un agrégat de cent atomes
    ne compte qu'une poignée d'éléments. Sans PySCF il n'y a pas de référence atomique cohérente, et la
    figure est honnêtement refusée plutôt que dessinée à partir d'une approximation tabulée.
    """
    try:
        from pyscf import dft, gto
    except Exception:
        return None
    b = basis or "6-31G*"
    pts, shape, _ext = plane_grid(plane, abs(fields["extent"][0]), abs(fields["extent"][2]),
                                  fields["shape"][1])
    total = np.zeros(pts.shape[0], float)
    for el, pos in zip(cl["els"], np.asarray(cl["xyz"], float)):
        key = (el, b)
        if key not in _ATOM_CACHE:
            try:
                at = gto.M(atom=[(el, (0.0, 0.0, 0.0))], basis=b, spin=None, verbose=0)
                at.build()
                mf = dft.UKS(at)
                mf.xc = "pbe"
                mf.kernel()
                dm = mf.make_rdm1()
                _ATOM_CACHE[key] = (at, dm[0] + dm[1] if np.ndim(dm) == 3 else dm)
            except Exception:
                return None
        at, dm = _ATOM_CACHE[key]
        local = (pts - pos[None, :]) / 0.52917721092         # la grille d'AO est en bohr
        ao = dft.numint.eval_ao(at, local)
        total += dft.numint.eval_rho(at, ao, dm)
    return total.reshape(shape)


def _legend_log(p: QPainter, rect: QRectF, lo: float = 1e-3, hi: float = 0.5):
    """Barre de correspondance couleur / densité.

    Les bornes sont passées : la barre annonçait « 0,001 … 0,5 » en dur, de sorte qu'une carte
    resserrée sur les contacts faibles se lisait avec une échelle qui n'était pas la sienne — une
    légende fausse est pire qu'une absence de légende.
    """
    l10, h10 = math.log10(max(lo, 1e-12)), math.log10(max(hi, lo * 10))
    for i in range(int(rect.width())):
        u = i / max(1.0, rect.width() - 1)
        v = 10 ** (l10 + u * (h10 - l10))
        p.setPen(QPen(QColor(*_log_color(v, lo, hi))))
        p.drawLine(QPointF(rect.left() + i, rect.top()), QPointF(rect.left() + i, rect.bottom()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 1.0))
    p.drawRect(rect)
    p.setFont(_font(10))

    def _ecrit(x: float) -> str:
        s = ("%g" % float("%.3g" % x)).replace(".", ",")
        return s

    for u in (0.0, 0.33, 0.66, 1.0):
        lab = _ecrit(10 ** (l10 + u * (h10 - l10)))
        p.drawText(QRectF(rect.left() + u * rect.width() - 24, rect.bottom() + 2, 48, 14),
                   Qt.AlignHCenter, lab)
    p.drawText(QRectF(rect.left(), rect.bottom() + 16, rect.width(), 14), Qt.AlignHCenter,
               "ρ (u.a.)")


def _legend_div(p: QPainter, rect: QRectF, lim: float, unit: str, flip: bool = False):
    """`flip` pour la carte de déformation, dont le rouge est le GAIN : sans lui, la barre afficherait un
    signe moins du côté rouge alors que la légende du titre y annonce un gain."""
    for i in range(int(rect.width())):
        t = i / max(1.0, rect.width() - 1)
        p.setPen(QPen(QColor(*_diverge((t * 2 - 1) * lim, lim))))
        p.drawLine(QPointF(rect.left() + i, rect.top()), QPointF(rect.left() + i, rect.bottom()))
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 1.0))
    p.drawRect(rect)
    p.setFont(_font(10))
    sgn = ("+", "−") if flip else ("−", "+")
    for t, lab in ((0.0, "%s%.3g" % (sgn[0], lim)), (0.5, "0"), (1.0, "%s%.3g" % (sgn[1], lim))):
        p.drawText(QRectF(rect.left() + t * rect.width() - 34, rect.bottom() + 2, 68, 14),
                   Qt.AlignHCenter, lab)
    p.drawText(QRectF(rect.left(), rect.bottom() + 16, rect.width(), 14), Qt.AlignHCenter, unit)


# ------------------------------------------------------------------------------ graphe topologique
def _covalent_pairs(P: np.ndarray, els: Sequence[str], marge: float = 0.45):
    """Paires liées d'après les rayons covalents. C'est le squelette chimique, pas la topologie."""
    from lilian.chem.elements import cov as covalent_radius
    n = len(P)
    if n < 2:
        return []
    R = np.array([covalent_radius(e) for e in els], float)
    out = []
    for i in range(n):
        d = np.linalg.norm(P[i + 1:] - P[i], axis=1)
        lim = R[i] + R[i + 1:] + marge
        for j in np.nonzero(d < lim)[0]:
            out.append((i, i + 1 + int(j)))
    return out


#: Nom de résidu : des lettres puis un numéro (SER102, HIS57, ALA1).
_RES_RE = re.compile(r"^[A-Za-z]{1,4}\d+$")


def _residue_labels(cl: Dict, Q: np.ndarray) -> Dict[str, np.ndarray]:
    """Un nom par résidu du site (« SER102 »), placé au centre de ses atomes projetés."""
    labels = cl.get("labels") or []
    lig = cl["is_ligand"]
    groupes = {}
    for i in range(min(len(Q), len(labels))):
        if lig[i]:
            continue
        morceaux = str(labels[i]).split()
        if len(morceaux) < 2:
            continue
        res = morceaux[1].split(":")[0]
        # UN RÉSIDU, PAS UN MOT. Les hydrogènes ajoutés pour refermer les liaisons coupées en bord de
        # région QM portent l'étiquette « H de rebouchage » : le deuxième mot en est « de », que l'on
        # prenait pour un nom de résidu. Quatorze de ces atomes se retrouvaient réunis sous une
        # étiquette « de » posée au milieu du graphe, là où leur centre tombait. On exige donc la forme
        # d'un vrai résidu — trois lettres et un numéro, comme SER102 — ce que « de » n'est pas.
        if not _RES_RE.match(res):
            continue
        groupes.setdefault(res, []).append(Q[i][:2])
    return {k: np.mean(v, axis=0) for k, v in groupes.items() if len(v) >= 2}


#: DÉGRADÉ DE VERT POUR LE SITE. Les atomes du récepteur étaient gris, tous pareils : on ne pouvait pas
#: dire si un contact touchait un carbone ou un oxygène sans revenir au tableau. Une seule teinte, dont
#: la valeur suit l'électronégativité — hydrogène très clair, carbone franc, azote et oxygène sombres —
#: garde le site en arrière-plan tout en rendant chaque atome lisible. Le ligand, lui, garde les
#: couleurs usuelles : c'est le sujet de la figure, il doit trancher.
GREEN_EL = {
    "H": (176, 219, 168), "C": (88, 168, 98), "N": (28, 104, 72), "O": (16, 82, 58),
    "S": (138, 170, 62), "P": (112, 150, 70), "F": (120, 186, 120), "Cl": (96, 158, 92),
    "Br": (76, 132, 78), "I": (62, 110, 70), "Se": (120, 150, 80), "Mg": (150, 200, 150),
    "Zn": (130, 180, 140), "Fe": (110, 160, 110), "Na": (170, 210, 170), "K": (170, 210, 170),
}

#: Ce que la figure montre. Chaque entrée est un interrupteur, et c'est le seul moyen de rendre un
#: graphe chargé lisible : masquer ce dont on ne parle pas. Le nom est celui qui s'affiche dans la
#: fenêtre de réglages ; l'explication est ce que la légende écrit.
GRAPH_OPTIONS = [
    ("bcp", "Points de liaison (3,−1)", "une liaison ou un contact", "bcp"),
    ("rcp", "Points de cycle (3,+1)", "au centre d'un cycle", "rcp"),
    ("ccp", "Points de cage (3,+3)", "au centre d'une cage", "ccp"),
    ("ncp", "Points de noyau (3,−3)", "sur un noyau", "ncp"),
    ("contacts", "Contacts ligand–site", "trait tireté, passant par son point critique", None),
    ("hbonds", "Allures de liaison H", "en vert parmi les contacts", None),
    ("squelette", "Liaisons internes", "trait gris fin, déduit des rayons covalents", None),
    ("residus", "Noms des résidus", "écrits au milieu de leurs atomes", None),
    ("lettres_site", "Lettres sur les atomes du site", "l'élément écrit dans la pastille", None),
    ("legende", "Légende", "hors du cadre, à droite", None),
]

#: Tout est montré tant qu'on n'a rien décoché.
GRAPH_DEFAUT = {k: True for k, _n, _e, _c in GRAPH_OPTIONS}


# ===================================================================================================
#  Réglages de CHAQUE figure
# ===================================================================================================
#: Ce que chaque figure accepte comme réglage.
#:
#: LE BOUTON « PERSONNALISER » NE CONCERNAIT QUE LE GRAPHE. Les huit autres figures ouvraient le même
#: panneau — familles de points critiques, contacts, résidus — qui ne veut rien dire pour un
#: diagramme NCI ou un graphe en bâtons. On réglait donc une figure en croyant en régler une autre,
#: et les seules figures qu'on aurait vraiment voulu reprendre (les bornes d'une carte, l'isovaleur
#: d'une surface, le seuil d'un graphe en bâtons) n'étaient pas réglables du tout.
#:
#: Chaque entrée : (clé, libellé, explication, type, défaut, mini, maxi, pas)
#: Types : "bool" (case à cocher), "float" et "int" (valeur bornée), "choix" (liste, bornes = options).
OPTIONS_FIGURES: Dict[str, List[Tuple]] = {
    # Le graphe garde ses familles de points critiques : elles sont déjà dans GRAPH_OPTIONS, reprises
    # telles quelles pour que le panneau soit construit de la même façon que les autres.
    "graphe": [(k, n, e, "bool", True, 0, 0, 0) for k, n, e, _c in GRAPH_OPTIONS],

    "densite": [
        ("rho_lo", "Densité minimale affichée", "Borne basse de l'échelle, en u.a. Monter cette "
         "valeur efface le fond diffus et ne garde que les zones denses.",
         "float", 1e-3, 1e-5, 1e-1, 1e-4),
        ("rho_hi", "Densité maximale affichée", "Borne haute, en u.a. La descendre sature le cœur "
         "des liaisons et fait ressortir les contacts faibles, qui sont cent fois moins denses.",
         "float", 0.5, 1e-2, 5.0, 1e-2),
        ("contours", "Lignes de niveau", "Les niveaux usuels de la littérature, en pointillés.",
         "bool", True, 0, 0, 0),
        ("atomes", "Atomes du plan", "Les atomes à moins d'un demi-ångström du plan, en pastilles.",
         "bool", True, 0, 0, 0),
        ("etiquettes", "Noms des atomes", "L'élément et le numéro dans la pastille.",
         "bool", True, 0, 0, 0),
        ("legende", "Échelle de couleurs", "La barre de correspondance couleur / densité.",
         "bool", True, 0, 0, 0),
    ],

    "laplacien": [
        ("lap_lim", "Borne de l'échelle", "L'échelle va de −borne à +borne, en u.a. Trop large, "
         "tout paraît neutre ; trop étroite, tout sature. C'est le réglage qui décide de ce qu'on "
         "voit sur cette carte.", "float", 0.0, 0.0, 5.0, 0.01),
        ("zero", "Contour ∇²ρ = 0", "La frontière entre charge concentrée et charge déplétée. "
         "C'est la ligne qui sépare le covalent de l'électrostatique.", "bool", True, 0, 0, 0),
        ("contours", "Autres lignes de niveau", "Les niveaux intermédiaires.", "bool", True, 0, 0, 0),
        ("atomes", "Atomes du plan", "", "bool", True, 0, 0, 0),
        ("etiquettes", "Noms des atomes", "", "bool", True, 0, 0, 0),
        ("legende", "Échelle de couleurs", "", "bool", True, 0, 0, 0),
    ],

    "deformation": [
        ("def_lim", "Borne de l'échelle", "En u.a. 0 laisse Lilian la choisir sur les données.",
         "float", 0.0, 0.0, 1.0, 0.005),
        ("contours", "Lignes de niveau", "", "bool", True, 0, 0, 0),
        ("atomes", "Atomes du plan", "", "bool", True, 0, 0, 0),
        ("etiquettes", "Noms des atomes", "", "bool", True, 0, 0, 0),
        ("legende", "Échelle de couleurs", "", "bool", True, 0, 0, 0),
    ],

    "surface": [
        ("iso", "Isovaleur", "En u.a. 0,02 est l'ordre de grandeur d'une liaison hydrogène ; "
         "0,001 donne la surface de van der Waals, bien plus ample.",
         "float", 0.02, 0.001, 0.30, 0.001),
        ("step", "Pas de la grille", "En ångströms. Plus fin donne une surface plus lisse et coûte "
         "le cube du gain : 0,12 Å coûte plus de trois fois 0,18 Å.",
         "float", 0.18, 0.08, 0.40, 0.01),
        ("elev", "Élévation", "Angle de vue au-dessus du plan, en degrés.",
         "float", 18.0, -90.0, 90.0, 1.0),
        ("azim", "Azimut", "Rotation autour de l'axe vertical, en degrés.",
         "float", -40.0, -180.0, 180.0, 1.0),
        ("cps", "Points de liaison d'interface", "Les points critiques des contacts, posés sur la "
         "surface.", "bool", True, 0, 0, 0),
        ("residus", "Noms des résidus", "Les acides aminés du site, écrits sur de grosses pastilles "
         "vertes.", "bool", True, 0, 0, 0),
        ("legende", "Légende", "", "bool", True, 0, 0, 0),
    ],

    "barres": [
        ("n_max", "Nombre de contacts", "Les plus forts d'abord. Au-delà d'une quinzaine, les "
         "bâtons deviennent des traits.", "int", 14, 3, 40, 1),
        ("seuil", "Seuil d'énergie", "En kcal/mol : les contacts plus faibles que cela ne sont pas "
         "tracés. 0 les garde tous.", "float", 0.0, 0.0, 20.0, 0.1),
        ("valeurs", "Valeurs écrites", "Le nombre au bout de chaque bâton.", "bool", True, 0, 0, 0),
        ("tri", "Tri", "Par énergie décroissante, ou dans l'ordre des atomes du ligand.",
         "choix", "energie", ("energie", "ligand"), 0, 0),
        ("couleur_type", "Couleur par type de contact", "Liaison H, halogène, van der Waals, "
         "stérique — plutôt qu'une seule couleur.", "bool", True, 0, 0, 0),
        ("note_methode", "Phrase d'explication sur la figure", "La phrase qui rappelle comment la figure est construite. DÉSACTIVÉE par défaut : une figure se télécharge pour être publiée, et le texte d'explication se met dans la légende de l'article, pas dans l'image. L'explication reste disponible par « Comment lire ces figures ».", "bool", False, 0, 0, 0),
    ],

    "correlation": [
        ("ajustement", "Droite d'ajustement", "La régression sur les points, avec son coefficient.",
         "bool", True, 0, 0, 0),
        ("equation", "Équation et R²", "Écrites dans le coin de la figure.", "bool", True, 0, 0, 0),
        ("etiquettes", "Noms des contacts", "À côté de chaque point. Utile en dessous d'une "
         "vingtaine de contacts, illisible au-delà.", "bool", True, 0, 0, 0),
        ("hbond_seul", "Liaisons hydrogène seules", "La corrélation ρ–E est établie pour les "
         "liaisons hydrogène ; y mêler des contacts de van der Waals dégrade l'ajustement sans que "
         "cela veuille dire quoi que ce soit.", "bool", False, 0, 0, 0),
        ("note_methode", "Phrase d'explication sur la figure", "La phrase qui rappelle comment la figure est construite. DÉSACTIVÉE par défaut : une figure se télécharge pour être publiée, et le texte d'explication se met dans la légende de l'article, pas dans l'image. L'explication reste disponible par « Comment lire ces figures ».", "bool", False, 0, 0, 0),
    ],

    "nci": [
        ("s_max", "Gradient réduit maximal", "Sans unité. Au-delà de 2, on ne voit plus que le "
         "nuage de fond ; en dessous de 0,5, les pointes sont coupées.",
         "float", 2.0, 0.3, 5.0, 0.1),
        ("rho_max", "Densité maximale", "En u.a. Les interactions non covalentes vivent en dessous "
         "de 0,05 ; au-delà on entre dans le covalent, qui n'a rien à faire sur ce diagramme.",
         "float", 0.05, 0.01, 0.30, 0.005),
        ("n_points", "Nombre de points tirés", "Le diagramme échantillonne un volume : plus de "
         "points donne un nuage plus net et coûte proportionnellement.",
         "int", 20000, 2000, 120000, 1000),
        # ÉTEINTES PAR DÉFAUT. Elles inondaient tout le fond de bleu, de vert et de rouge, alors
        # que l'information qu'elles portent — où sont les trois domaines — est déjà dans la couleur
        # des POINTS, qui vient du même signe de λ₂. Le fond teinté ne faisait donc que répéter la
        # figure en plus pâle, et il écrasait le nuage, qui est ce qu'on vient regarder. Les
        # diagrammes NCI publiés ont un fond blanc et des points colorés : c'est ce qu'on rend.
        ("bandes", "Bandes des trois domaines",
         "Teinte le fond en bleu, vert et rouge derrière les trois domaines. Le fond reste blanc "
         "par défaut : la couleur des points dit déjà la même chose.",
         "bool", False, 0, 0, 0),
        ("couleur_lambda", "Couleur par signe de λ₂", "Bleu, vert, rouge. Décoché, tout est gris et "
         "seule la forme du nuage reste.", "bool", True, 0, 0, 0),
    ],

    "radar": [
        ("normalise", "Normaliser chaque axe", "Chaque descripteur est ramené à l'étendue de la "
         "campagne. Décoché, un descripteur qui vaut 40 écrase celui qui vaut 0,03.",
         "bool", True, 0, 0, 0),
        ("etiquettes", "Noms des molécules", "", "bool", True, 0, 0, 0),
        ("valeurs", "Valeurs sur les axes", "Les graduations chiffrées.", "bool", False, 0, 0, 0),
        ("remplir", "Polygones remplis", "Remplis à moitié, ou seulement contournés. Au-delà de "
         "quatre molécules, le contour seul se lit mieux.", "bool", True, 0, 0, 0),
        ("note_methode", "Phrase d'explication sur la figure", "La phrase qui rappelle comment la "
         "figure est construite. DÉSACTIVÉE par défaut : une figure se télécharge pour être "
         "publiée, et le texte d'explication se met dans la légende de l'article, pas dans "
         "l'image. L'explication reste disponible par « Comment lire ces figures ».",
         "bool", False, 0, 0, 0),
    ],
}


def options_figure(cle: str, opts: Optional[Dict] = None) -> Dict:
    """Complète les réglages d'une figure. Ce qui n'est pas dit prend sa valeur par défaut.

    Les réglages inconnus sont ignorés plutôt que recopiés : un travail enregistré par une version
    précédente peut porter des clés qui n'existent plus, et elles ne doivent pas se retrouver passées
    à une fonction de dessin qui ne les attend pas.
    """
    spec = OPTIONS_FIGURES.get(cle, [])
    o = {k: d for k, _n, _e, _t, d, _mi, _ma, _p in spec}
    if opts:
        for k, v in opts.items():
            if k not in o:
                continue
            typ = next(s[3] for s in spec if s[0] == k)
            try:
                if typ == "bool":
                    o[k] = bool(v)
                elif typ == "int":
                    o[k] = int(v)
                elif typ == "float":
                    o[k] = float(v)
                else:
                    o[k] = v
            except (TypeError, ValueError):
                pass                      # valeur illisible : on garde le défaut
    return o


def figures_reglables() -> List[str]:
    """Les figures qui ont des réglages. Sert aux tests et au panneau."""
    return sorted(OPTIONS_FIGURES)


def options_graphe(opts: Optional[Dict] = None) -> Dict:
    """Complète un jeu d'options partiel. Ce qui n'est pas dit est montré."""
    o = dict(GRAPH_DEFAUT)
    if opts:
        o.update({k: bool(v) for k, v in opts.items() if k in GRAPH_DEFAUT})
    return o


def qtaim_graph(cl: Dict, cps: Sequence, iface: Sequence[Dict], path: str, plane: Optional[Dict] = None,
                scale: float = 1.0, title: str = "Graphe moléculaire QTAIM",
                opts: Optional[Dict] = None) -> str:
    """Le graphe moléculaire : noyaux, chemins de liaison, points critiques.

    C'est la figure qui résume tout le reste. Les contacts ligand–site y sont en traits forts et colorés,
    les liaisons internes en gris fin : sans cette hiérarchie, l'œil ne distingue pas ce qu'on a calculé
    (quelques contacts) de ce qu'on connaissait déjà (la structure du ligand).

    `plane` impose l'angle de vue ; sans lui, on prend celui qui étale le plus l'agrégat. `opts` dit ce
    qu'on montre — voir GRAPH_OPTIONS.
    """
    o = options_graphe(opts)
    P = np.asarray(cl["xyz"], float)
    if plane is None:
        plane = _best_view(P)
    Q = _project(plane, P)
    pts = [np.asarray(c.pos, float) for c in cps]
    C = _project(plane, np.asarray(pts, float)) if pts else np.zeros((0, 3))
    allx = np.vstack([Q[:, :2], C[:, :2]]) if len(C) else Q[:, :2]
    # LA LÉGENDE SORT DU CADRE. Posée dessus, elle cachait toujours quelque chose — et dans un graphe
    # moléculaire, ce qu'elle cache est précisément ce qu'on veut lire. Elle a donc sa bande à droite,
    # et le dessin n'empiète jamais dessus.
    largeur_leg = 300 if o["legende"] else 0
    img, p = _canvas(860 + largeur_leg, 660, scale)
    rect = QRectF(60, 86, 740, 520)
    lo, hi = allx.min(axis=0), allx.max(axis=0)
    # Une seule échelle pour les deux axes — un graphe moléculaire étiré ne veut plus rien dire — mais
    # calculée sur CHAQUE étendue : prendre la plus grande des deux laisserait la moitié du cadre vide
    # dès que l'agrégat est plus large que haut, ce qui est le cas courant d'un ligand dans sa poche.
    span = np.maximum(hi - lo, 1e-6) * 1.12
    cx, cy = (lo + hi) / 2.0
    k = min(rect.width() / span[0], rect.height() / span[1])

    def xy(q):
        return QPointF(rect.center().x() + (q[0] - cx) * k, rect.center().y() - (q[1] - cy) * k)

    iface_cp = {int(c["cp"]) for c in iface}
    lig = cl["is_ligand"]
    # LIAISONS DÉDUITES DES DISTANCES, et non des points critiques. Un chemin de liaison QTAIM n'est pas
    # une liaison chimique : il en manque là où la densité est plate, et il en apparaît entre atomes
    # éloignés dès qu'un transfert de charge se produit. Le graphe montrait donc des carbones isolés et
    # des C–H d'une longueur impossible. Le squelette est maintenant celui de la chimie — rayons
    # covalents — et les points critiques se posent PAR-DESSUS, ce qui est bien leur rôle : dire ce qui
    # se passe sur une liaison, pas la définir.
    if o["squelette"]:
        for a, b in _covalent_pairs(P, cl["els"]):
            if bool(lig[a]) != bool(lig[b]):
                continue
            epais = 2.0 if (lig[a] and lig[b]) else 1.3
            p.setPen(QPen(QColor(120, 126, 140) if lig[a] and lig[b] else QColor(188, 206, 190), epais))
            p.drawLine(xy(Q[a]), xy(Q[b]))
    # contacts d'interface : trait fort, passant par le point critique
    for c in iface:
        hb = bool(c["allure_liaison_H"])
        if not (o["hbonds"] if hb else o["contacts"]):
            continue
        a, b, n = int(c["i_lig"]), int(c["i_rec"]), int(c["cp"])
        col = QColor(28, 160, 90) if hb else QColor(214, 56, 56)
        pen = QPen(col, 2.6)
        pen.setStyle(Qt.DashLine)
        p.setPen(pen)
        if 0 <= n < len(C):
            p.drawLine(xy(Q[a]), xy(C[n]))
            p.drawLine(xy(C[n]), xy(Q[b]))
        else:
            p.drawLine(xy(Q[a]), xy(Q[b]))
    # points critiques
    for n, cp in enumerate(cps):
        if n >= len(C) or not o.get(cp.kind, True):
            continue
        if cp.kind == "ncp" and not o["ncp"]:
            continue
        col = QColor(*CP_COLORS.get(cp.kind, (120, 120, 120)))
        r = 5.0 if n in iface_cp else 3.4
        p.setPen(QPen(QColor(255, 255, 255), 1.2))
        p.setBrush(col)
        p.drawEllipse(xy(C[n]), r, r)
    # noyaux : le ligand DOIT se distinguer du site au premier coup d'œil
    for i, q in enumerate(Q):
        el = cl["els"][i]
        if lig[i]:
            col = QColor(*EL_COLORS.get(el, (150, 150, 150)))
            r = 12.0 if el != "H" else 8.5
            p.setPen(QPen(QColor(20, 24, 32), 2.2))
            p.setBrush(col)
            p.drawEllipse(xy(q), r, r)
            p.setFont(_font(11, True))
            p.setPen(QPen(INK if el == "H" else QColor(255, 255, 255)))
            p.drawText(QRectF(xy(q).x() - 15, xy(q).y() - 8, 30, 16), Qt.AlignCenter, el)
        else:
            col = QColor(*GREEN_EL.get(el, (150, 170, 150)))
            r = 9.5 if el != "H" else 7.0
            p.setPen(QPen(QColor(236, 244, 236), 1.0))
            p.setBrush(col)
            p.drawEllipse(xy(q), r, r)
            if o["lettres_site"]:
                p.setFont(_font(9, True))
                # Lettre sombre sur les verts clairs, claire sur les verts foncés : la lisibilité suit
                # la luminance, elle ne se décrète pas par élément.
                clair = (col.red() * 299 + col.green() * 587 + col.blue() * 114) / 1000.0 > 150
                p.setPen(QPen(QColor(18, 42, 28) if clair else QColor(242, 250, 242)))
                p.drawText(QRectF(xy(q).x() - 12, xy(q).y() - 7, 24, 14), Qt.AlignCenter, el)
    # ÉTIQUETTES DE RÉSIDU : « SER102 » écrit une fois par résidu, au milieu de ses atomes. Sans elles,
    # le site n'est qu'un nuage de ronds et l'on ne peut rien dire de ce qu'on voit.
    if o["residus"]:
        p.setFont(_font(12, True))
        for nom, centre in _residue_labels(cl, Q).items():
            pt = xy(centre)
            largeur = 9.0 * len(nom) + 12
            boite = QRectF(pt.x() - largeur / 2, pt.y() - 10, largeur, 20)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 225))
            p.drawRoundedRect(boite, 5, 5)
            p.setPen(QPen(QColor(44, 62, 102)))
            p.drawText(boite, Qt.AlignCenter, nom)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(INK, 1.2))
    p.drawRect(rect)
    p.setFont(_font(16, True))
    p.drawText(QRectF(rect.left(), 30, rect.width(), 22), Qt.AlignLeft, _tr(title))
    p.setFont(_font(11))
    p.setPen(QPen(QColor(92, 97, 112)))
    p.drawText(QRectF(rect.left(), 54, rect.width() + largeur_leg - 20, 18), Qt.AlignLeft,
               _tr("ligand en couleurs usuelles, contour sombre · site en vert, d'autant plus "
                   "foncé que l'élément est électronégatif"))
    if o["legende"]:
        _graph_legend(p, QRectF(rect.right() + 24, rect.top(), largeur_leg - 44, rect.height()),
                      iface, cps, o)
    p.end()
    img.save(path)
    return path


def _graph_legend(p: QPainter, rect: QRectF, iface: Sequence[Dict], cps: Sequence, o: Dict):
    """La légende, HORS du cadre : ce que vaut chaque couleur, puis les contacts dominants.

    Elle dit explicitement à quoi correspond chaque pastille. On s'en doute, mais une figure destinée à
    être lue par quelqu'un d'autre — ou par soi-même dans six mois — ne doit rien laisser à deviner.
    Seules les familles RÉELLEMENT présentes et affichées y figurent : une légende qui annonce des
    points de cage là où il n'y en a aucun fait chercher pour rien.
    """
    presents0 = {}
    for c in cps:
        presents0[c.kind] = presents0.get(c.kind, 0) + 1
    # HAUTEUR MESURÉE AVANT DE PEINDRE. Un cadre dessiné à la hauteur du graphe laissait les deux tiers
    # vides : on sait compter ses propres lignes, autant le faire.
    haut = 12 + 20 + 32 * sum(1 for c, _n, _e, k in GRAPH_OPTIONS
                              if k and o.get(c, True) and presents0.get(k))
    haut += 6 + 20 + 20 * sum(1 for m in (o["hbonds"], o["contacts"], o["squelette"]) if m)
    if iface:
        haut += 8 + 20 + 20 * len(iface[:4])
    haut += 12
    rect = QRectF(rect.left(), rect.top(), rect.width(), min(rect.height(), haut))
    p.setBrush(QColor(252, 253, 254))
    p.setPen(QPen(QColor(205, 210, 220), 1.0))
    p.drawRoundedRect(rect, 8, 8)
    p.setBrush(Qt.NoBrush)
    x, y = rect.left() + 14, rect.top() + 12
    larg = rect.width() - 28
    p.setFont(_font(11, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(x, y, larg, 16), Qt.AlignLeft, "Points critiques")
    y += 20
    presents = {}
    for c in cps:
        presents[c.kind] = presents.get(c.kind, 0) + 1
    p.setFont(_font(10))
    for cle, nom, expl, kind in GRAPH_OPTIONS:
        if kind is None or not o.get(cle, True) or not presents.get(kind):
            continue
        p.setPen(QPen(QColor(255, 255, 255), 1.0))
        p.setBrush(QColor(*CP_COLORS[kind]))
        p.drawEllipse(QPointF(x + 7, y + 8), 5, 5)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(50, 54, 66)))
        p.drawText(QRectF(x + 20, y, larg - 20, 15), Qt.AlignLeft, "%s — %d" % (nom, presents[kind]))
        p.setPen(QPen(QColor(122, 128, 142)))
        p.setFont(_font(9))
        p.drawText(QRectF(x + 20, y + 14, larg - 20, 14), Qt.AlignLeft, expl)
        p.setFont(_font(10))
        y += 32
    y += 6
    p.setFont(_font(11, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(x, y, larg, 16), Qt.AlignLeft, "Traits")
    y += 20
    p.setFont(_font(10))
    for montre, col, nom in ((o["hbonds"], QColor(28, 160, 90), "allure de liaison H"),
                             (o["contacts"], QColor(214, 56, 56), "autre contact ligand–site"),
                             (o["squelette"], QColor(120, 126, 140), "liaison interne")):
        if not montre:
            continue
        pen = QPen(col, 2.4)
        if col.green() == 126:
            p.setPen(QPen(col, 1.6))
        else:
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
        p.drawLine(QPointF(x + 1, y + 8), QPointF(x + 16, y + 8))
        p.setPen(QPen(QColor(50, 54, 66)))
        p.drawText(QRectF(x + 24, y, larg - 24, 16), Qt.AlignLeft, nom)
        y += 20
    if iface:
        y += 8
        p.setFont(_font(11, True))
        p.setPen(QPen(INK))
        p.drawText(QRectF(x, y, larg, 16), Qt.AlignLeft, "Contacts dominants")
        y += 20
        p.setFont(_font(10))
        for c in iface[:4]:
            p.setBrush(QColor(28, 160, 90) if c["allure_liaison_H"] else QColor(214, 56, 56))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(x + 7, y + 8), 4, 4)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(60, 64, 76)))
            p.drawText(QRectF(x + 20, y, larg - 20, 16), Qt.AlignLeft,
                       "%.2f Å · ρ %.4f · %.1f kcal/mol"
                       % (c["distance"], c["rho"], c["E_espinosa_kcal"]))
            y += 20


def _best_view(P: np.ndarray) -> Dict:
    """Plan de projection qui étale le plus les atomes : les deux premiers axes principaux.

    Une projection selon un axe quelconque superpose des atomes et le graphe devient illisible. Les axes
    principaux donnent la vue la plus dépliée de l'agrégat, sans rien choisir à la main.
    """
    o = P.mean(axis=0)
    _u, _s, vt = np.linalg.svd(P - o, full_matrices=False)
    return {"origin": o, "u": vt[0], "v": vt[1], "n": np.cross(vt[0], vt[1])}


# ------------------------------------------------------------------------------ radar
# Sens de lecture de chaque descripteur. Un radar n'a de sens que si « vers l'extérieur » veut dire la
# même chose sur tous les axes : sinon un ligand médiocre partout sauf sur un axe inversé dessine une
# étoile flatteuse. Les énergies d'interaction sont d'autant meilleures qu'elles sont NÉGATIVES, comme le
# score de docking ; une interaction covalente dans un site est une anomalie à surveiller, pas un mérite.
BETTER_LOW = {"e_espinosa", "score_dock", "n_covalent"}

# Noms courts : les libellés du tableau sont faits pour une colonne, pas pour tenir autour d'un radar.
RADAR_SHORT = {
    "affinite": "Affinité", "score_dock": "Score de docking", "boltzmann": "Population",
    "rho_moy": "ρ moyen", "rho_max": "ρ maximal", "e_espinosa": "Σ E(Espinosa)",
    "n_bcp_inter": "Contacts ligand–site", "n_hbond": "Liaisons H", "n_bcp": "Points de liaison",
    "n_covalent": "Contacts covalents", "n_qm": "Atomes en QM",
}


def radar(rows: Sequence[Dict], keys: Sequence[str], path: str, labels: Optional[Dict] = None,
          scale: float = 1.0, title: str = "Comparaison des molécules",
          opts: Optional[Dict] = None) -> str:
    """Graphe en radar : une molécule par polygone, un axe par descripteur.

    Chaque axe est normalisé séparément sur l'ensemble des molécules comparées. Sans cela, un descripteur
    qui vaut 0,03 (ρ) et un qui vaut 40 (une énergie) ne tiendraient pas sur la même figure, et le radar
    ne montrerait que le plus grand. Conséquence à garder en tête : les rayons se comparent **entre
    molécules**, pas entre axes.

    L'affinité remplace le score : un score de docking est d'autant meilleur qu'il est négatif, et un
    radar où un grand rayon serait mauvais se lirait à l'envers de tous les autres axes.
    """
    labels = labels or {}
    keys = [k for k in keys if any(_num(r.get(k)) is not None for r in rows)]
    if not rows or len(keys) < 3:
        return ""
    img, p = _canvas(820, 760, scale)
    cx, cy, R = 410.0, 400.0, 250.0
    n = len(keys)
    o = options_figure("radar", opts)
    ang = [(-math.pi / 2 + 2 * math.pi * i / n) for i in range(n)]
    lo, hi = {}, {}
    for k in keys:
        vals = [v for v in (_num(r.get(k)) for r in rows) if v is not None]
        if o["normalise"]:
            lo[k], hi[k] = (min(vals), max(vals)) if vals else (0.0, 1.0)
        else:
            # SANS NORMALISATION, tous les axes partagent la même étendue : c'est exactement ce que
            # la normalisation évite, et c'est pourquoi elle est cochée par défaut. On l'offre quand
            # même, parce que comparer des descripteurs de même nature a un sens.
            tous = [v for kk in keys for v in (_num(r.get(kk)) for r in rows) if v is not None]
            lo[k], hi[k] = (min(tous), max(tous)) if tous else (0.0, 1.0)
        if hi[k] - lo[k] < 1e-12:
            hi[k] = lo[k] + 1.0
    # toile
    p.setPen(QPen(GRID, 1.0))
    for f in (0.25, 0.5, 0.75, 1.0):
        poly = QPolygonF([QPointF(cx + R * f * math.cos(a), cy + R * f * math.sin(a)) for a in ang])
        p.drawPolygon(poly)
    for a in ang:
        p.drawLine(QPointF(cx, cy), QPointF(cx + R * math.cos(a), cy + R * math.sin(a)))
    # polygones
    palette = [(214, 56, 56), (46, 128, 214), (28, 160, 90), (236, 150, 36), (150, 86, 200),
               (0, 160, 168), (200, 90, 150), (120, 128, 90)]
    for idx, r in enumerate(rows):
        col = QColor(*palette[idx % len(palette)])
        pts = []
        for i, k in enumerate(keys):
            v = _num(r.get(k))
            f = 0.0 if v is None else (v - lo[k]) / (hi[k] - lo[k])
            if k in BETTER_LOW:
                f = 1.0 - f                                # vers l'extérieur = meilleur, sur tous les axes
            f = 0.12 + 0.88 * min(1.0, max(0.0, f))        # un zéro au centre exact serait invisible
            pts.append(QPointF(cx + R * f * math.cos(ang[i]), cy + R * f * math.sin(ang[i])))
        poly = QPolygonF(pts)
        if o["remplir"]:
            fill = QColor(col)
            fill.setAlpha(46)
            p.setBrush(fill)
        else:
            p.setBrush(Qt.NoBrush)
        p.setPen(QPen(col, 2.2))
        p.drawPolygon(poly)
        p.setBrush(col)
        p.setPen(QPen(QColor(255, 255, 255), 1.0))
        for q in pts:
            p.drawEllipse(q, 3.6, 3.6)
    p.setBrush(Qt.NoBrush)
    # axes
    p.setFont(_font(11, True))
    p.setPen(QPen(QColor(60, 64, 76)))
    for i, k in enumerate(keys):
        a = ang[i]
        x, y = cx + (R + 26) * math.cos(a), cy + (R + 26) * math.sin(a)
        al = Qt.AlignHCenter
        if math.cos(a) > 0.3:
            al = Qt.AlignLeft
        elif math.cos(a) < -0.3:
            al = Qt.AlignRight
        p.drawText(QRectF(x - 100, y - 12, 200, 24), al | Qt.AlignVCenter,
                   _short(RADAR_SHORT.get(k, labels.get(k, k)), 22))
        p.setFont(_font(9))
        p.setPen(QPen(QColor(140, 146, 158)))
        # Le sens est écrit sur l'axe : la valeur au centre, puis celle au bord. Un lecteur qui ne connaît
        # pas la convention la lit sur la figure au lieu de la supposer.
        a0, a1 = (hi[k], lo[k]) if k in BETTER_LOW else (lo[k], hi[k])
        if o["valeurs"]:
            p.drawText(QRectF(x - 100, y + 6, 200, 14), al, "%.3g → %.3g" % (a0, a1))
        p.setFont(_font(11, True))
        p.setPen(QPen(QColor(60, 64, 76)))
    # titre et légende
    p.setFont(_font(16, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(40, 24, 740, 22), Qt.AlignLeft, _tr(title))
    if o.get("note_methode"):
        p.setFont(_font(10))
        p.setPen(QPen(QColor(92, 97, 112)))
        p.drawText(QRectF(40, 46, 740, 16), Qt.AlignLeft,
                   _tr("chaque axe est normalisé sur les molécules comparées et orienté « vers "
                       "l'extérieur = meilleur » · les rayons se comparent entre molécules, jamais "
                       "entre axes"))
    p.setFont(_font(11))
    for idx, r in enumerate(rows[:8]):
        col = QColor(*palette[idx % len(palette)])
        y = 690 + (idx // 3) * 20
        x = 60 + (idx % 3) * 250
        p.setBrush(col)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(x, y + 7), 5, 5)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(60, 64, 76)))
        p.drawText(QRectF(x + 12, y, 230, 17), Qt.AlignLeft, str(r.get("molecule", "?"))[:30])
    p.end()
    img.save(path)
    return path


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else f


def _short(s: str, n: int = 26) -> str:
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


# ------------------------------------------------------------------------------ surface 3D
def density_grid(md, cl: Dict, pad: float = 3.0, step: float = 0.18):
    """Grille cartésienne de ρ autour de l'agrégat. Renvoie (valeurs, origine, pas).

    Le pas commande tout : la mémoire, le temps, et la finesse de la surface. 0,18 Å donne une surface
    lisse pour une région QM de la taille usuelle ; au-delà de 0,25 Å les facettes se voient.
    """
    P = np.asarray(cl["xyz"], float)
    lo = P.min(axis=0) - pad
    hi = P.max(axis=0) + pad
    # PAS ADAPTÉ À LA TAILLE DE L'AGRÉGAT. Le nombre de points croît comme le cube de l'étendue : une
    # région quantique de soixante atomes couvre environ 25 Å de côté, soit 2,7 millions de points au
    # pas de 0,18 Å. Chacun demande l'évaluation de toutes les fonctions de base, et l'allocation qui
    # en résultait dépassait plusieurs gigaoctets — Windows tuait alors le processus sans un mot, en
    # pleine production de figures. On plafonne donc le nombre de points et on le dit.
    BUDGET = 1_500_000
    n = np.maximum(((hi - lo) / step).astype(int) + 1, 4)
    if int(np.prod(n.astype(float))) > BUDGET:
        facteur = (float(np.prod(n.astype(float))) / BUDGET) ** (1.0 / 3.0)
        step = step * facteur
        n = np.maximum(((hi - lo) / step).astype(int) + 1, 4)
    ax = [lo[k] + np.arange(n[k]) * step for k in range(3)]
    # PLAN PAR PLAN, et jamais la grille entière. `meshgrid` suivi d'un empilement faisait naître
    # quatre tableaux de la taille de la grille — trois coordonnées et la densité — soit près de cent
    # mégaoctets à eux seuls, avant même le premier calcul. On ne matérialise plus qu'un plan.
    #
    # Et le bloc d'évaluation est taillé sur la MÉMOIRE, non sur un nombre de points fixe : le tableau
    # intermédiaire vaut points × fonctions de base, et cent mille points avec une base de deux cent
    # trente fonctions font déjà cent quatre-vingts mégaoctets d'un seul tenant. C'est la même erreur
    # que celle qui faisait échouer PySCF, au même endroit : une taille comptée en points.
    nao = max(1, len(getattr(md, "aos", []) or [1]))
    bloc = int(max(2_000, min(200_000, 96e6 / (nao * 8.0))))
    rho = np.empty((n[0], n[1], n[2]), float)
    Y2, Z2 = np.meshgrid(ax[1], ax[2], indexing="ij")
    plan = np.empty((n[1] * n[2], 3), float)
    plan[:, 1] = Y2.ravel()
    plan[:, 2] = Z2.ravel()
    for i in range(int(n[0])):
        plan[:, 0] = ax[0][i]
        v = np.empty(len(plan), float)
        for k in range(0, len(plan), bloc):
            v[k:k + bloc] = qtaim.density(md, plan[k:k + bloc])
        rho[i] = v.reshape(n[1], n[2])
    return rho, lo, step


def side_value(tris: np.ndarray, cl: Dict) -> np.ndarray:
    """Par triangle : −1 du côté du ligand, +1 du côté du site, intermédiaire entre les deux.

    Peindre la surface d'après le noyau le plus proche fait apparaître la zone de contact comme une
    COUTURE entre deux teintes. C'est la seule façon de voir, sur une surface d'isodensité, où le ligand
    touche réellement le site : une surface d'une seule couleur ne montre qu'une silhouette.
    """
    if not len(tris):
        return np.zeros(0)
    cen = tris.mean(axis=1)
    P = np.asarray(cl["xyz"], float)
    lig = np.asarray(cl["is_ligand"], bool)
    # PAR TRANCHES. La matrice triangles × atomes était formée d'un seul tenant : sur la région QM de
    # l'utilisateur, 230 000 triangles et 76 atomes font 140 Mo, et cela croît avec les deux. C'est la
    # même erreur qu'ailleurs — une allocation dont la taille dépend des données sans plafond — et
    # c'est le genre d'allocation que Windows refuse en silence, en emportant le processus.
    dl = np.empty(len(cen))
    dr = np.empty(len(cen))
    bloc = max(2_000, int(32e6 / max(1, len(P)) / 8))
    for i in range(0, len(cen), bloc):
        c = cen[i:i + bloc]
        d = np.linalg.norm(c[:, None, :] - P[None, :, :], axis=2)
        dl[i:i + bloc] = d[:, lig].min(axis=1) if lig.any() else np.inf
        dr[i:i + bloc] = d[:, ~lig].min(axis=1) if (~lig).any() else np.inf
    # Différence relative : la couture tombe là où les deux fragments sont à égale distance. Le signe est
    # posé pour que le ligand sorte en teinte CHAUDE avec la palette « coolwarm » de Lilian, qui va du
    # chaud au froid — l'inverse de la convention habituelle. Le facteur 1,5 laisse à la couture une
    # largeur visible : amplifier davantage donnerait deux aplats collés et plus aucune zone de contact.
    return np.clip((dl - dr) / np.maximum(dr + dl, 1e-9) * 1.5, -1.0, 1.0)


def density_surface(md, cl: Dict, iface: Sequence[Dict], cps: Sequence, path: str,
                    iso: float = 0.02, step: float = 0.18, w: int = 900, h: int = 700,
                    elev: float = 18.0, azim: float = -40.0, glb: str = "",
                    scale: float = 1.0, opts: Optional[Dict] = None) -> Dict:
    """Surface d'isodensité de l'agrégat, teintée par fragment, avec les points de liaison d'interface.

    `iso = 0,02 u.a.` par défaut : c'est l'ordre de grandeur de la densité dans une liaison hydrogène, si
    bien que la surface passe au ras des contacts et que la couture entre les deux teintes tombe
    exactement là où l'interaction se produit. À 0,002 (la surface « de van der Waals » usuelle) on verrait
    la silhouette de l'agrégat, pas ses contacts.
    """
    from lilian.qm import orbitals as O
    from lilian.qm import surfaces as S
    from lilian.ui import raster

    # LES RÉGLAGES L'EMPORTENT SUR LES PARAMÈTRES. `iso`, `step`, `elev` et `azim` existaient déjà
    # comme paramètres de la fonction ; ils sont maintenant aussi dans le panneau de personnalisation,
    # et c'est le panneau qui doit gagner quand les deux sont donnés — sinon le réglage paraît
    # n'avoir aucun effet, ce qui est le pire des cas.
    _o_surf = options_figure("surface", opts)
    if opts:
        iso = float(_o_surf["iso"])
        step = float(_o_surf["step"])
        elev = float(_o_surf["elev"])
        azim = float(_o_surf["azim"])

    rho, origin, st = density_grid(md, cl, 2.5, step)
    tris, nors = O.isosurface(rho, np.asarray(origin, float), float(st), float(iso), 1.0)
    if not len(tris):
        return {"path": "", "triangles": 0}
    val = side_value(tris, cl)
    # 96 bandes et non 24 : chaque bande est un aplat uni, et à 24 le dégradé se lit en rayures. Le coût
    # est nul — on découpe les mêmes triangles autrement, on n'en calcule pas davantage.
    meshes = S.banded(tris, nors, val, "coolwarm", 96, -1.0, 1.0, alpha=255)
    R = _rot(elev, azim)
    P = np.asarray(cl["xyz"], float)
    cen = P.mean(axis=0)
    allp = tris.reshape(-1, 3)
    rad = float(np.linalg.norm(allp - cen, axis=1).max()) or 1.0

    # L'ÉCHELLE EST DÉCIDÉE AVANT DE RASTÉRISER, et non après.
    #
    # C'EST ICI QUE LA FIGURE TOMBAIT SOUS WINDOWS, avec le code 3221225477 — une violation d'accès.
    # La surface était peinte à la taille d'écran (900 × 700), puis w et h étaient multipliés par
    # l'échelle, et le tampon obtenu était ensuite relu comme s'il mesurait 1800 × 1400 avec un pas
    # de ligne de 7200 octets. L'image réclamait quatre fois plus d'octets qu'il n'en existait :
    # Qt lisait au-delà du tampon. Selon ce qui se trouvait derrière, cela donnait une figure
    # bariolée — la surface répétée trois fois avec des bandes de bruit, ce qu'on voit en
    # reproduisant le défaut — ou l'arrêt net du processus.
    #
    # On rastérise donc directement à la taille finale. Le dessin par-dessus (titres, pastilles)
    # reste en coordonnées logiques grâce à `p.scale`, comme dans toutes les autres figures, si bien
    # que les textes gardent leur taille relative au lieu de rétrécir avec l'échelle.
    ech_rendu = max(1.0, min(float(scale), 3.0))
    if float(w) * float(h) * ech_rendu * ech_rendu > _PIXELS_MAX:
        ech_rendu = max(1.0, float(np.sqrt(_PIXELS_MAX / (float(w) * float(h)))))
    wp, hp = int(w * ech_rendu), int(h * ech_rendu)
    k = 0.46 * min(w, h) / rad                      # en coordonnées LOGIQUES

    def to_screen(Pxyz):
        q = (np.asarray(Pxyz, float) - cen) @ R.T
        return np.stack([w / 2 + q[..., 0] * k, h / 2 - q[..., 1] * k], axis=-1), q[..., 2]

    draw = []
    for ms in meshes:
        s, z = to_screen(ms["tris"])
        ncam = ms["normals"] @ R.T
        draw.append({"screen": (s * ech_rendu).astype(np.float32), "depth": z.astype(np.float32),
                     "shade": raster.shade(ncam).astype(np.float32),
                     "color": np.asarray(ms["color"], np.float32), "alpha": 255})
    rgba = raster.rasterize(draw, wp, hp)
    # Cette vue-ci est rastérisée par le PROCESSEUR, triangle par triangle : la grossir coûte
    # linéairement en pixels. On monte jusqu'à trois fois la taille d'écran — au-delà, une figure
    # mettrait des minutes pour un gain que l'œil ne voit plus — et l'on inscrit la résolution
    # demandée dans le fichier, si bien que la figure sort simplement plus petite en centimètres,
    # jamais floue.
    img = QImage(wp, hp + int(96 * ech_rendu), QImage.Format_RGB32)
    _dpm = int(round(96.0 * scale / 0.0254))
    img.setDotsPerMeterX(_dpm)
    img.setDotsPerMeterY(_dpm)
    img.fill(BG)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(ech_rendu, ech_rendu)
    if rgba is not None:
        # CECI ÉTAIT LA FIGURE QUI TOMBAIT SOUS WINDOWS, avec le code 3221225477 — une violation
        # d'accès, c'est-à-dire une lecture de mémoire libérée.
        #
        # `QImage` construit sur un tampon NE COPIE PAS les octets : elle en garde l'adresse. Le
        # tampon était ici un `bytes(...)` fabriqué dans l'appel même, que plus rien ne référençait
        # une fois le constructeur rendu. Python pouvait donc le libérer avant le `drawImage`, qui
        # lisait alors de la mémoire rendue au système. Rien ne garantit QUAND cela arrive : le
        # ramasse-miettes passe quand il passe, et l'allocateur ne réemploie pas tout de suite le
        # bloc, si bien que la même figure sortait tantôt juste, tantôt pas du tout. Ici, elle
        # sortait toujours ; chez lui, jamais.
        #
        # `.copy()` règle la question pour de bon : l'image devient propriétaire de ses pixels, et
        # la durée de vie du tampon n'entre plus en jeu. Le même piège est évité au-dessus, dans
        # `image_depuis_couleurs`, et dans le moteur 3D — qui, lui, garde une référence explicite.
        tampon = np.ascontiguousarray(rgba)
        src = QImage(tampon.data, wp, hp, 4 * wp, QImage.Format_RGBA8888).copy()
        # Dans le RECTANGLE LOGIQUE : le pinceau est à l'échelle, l'image y tombe pixel pour pixel.
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawImage(QRectF(0, 70, w, h), src)
    # points critiques d'interface par-dessus, avec leur ρ
    p.setFont(_font(11, True))
    # LES ÉTIQUETTES SONT ÉCARTÉES AVANT D'ÊTRE ÉCRITES. Les points de liaison d'interface sont
    # voisins par nature — ils marquent les contacts d'une même poche — et leurs valeurs de ρ se
    # superposaient en un paquet illisible juste là où la figure doit être la plus précise. On garde
    # la pastille sur le point, qui est la mesure, et l'on ne déplace que le texte, relié par un
    # trait fin quand il s'écarte.
    pastilles = []
    for c in (iface[:6] if _o_surf["cps"] else []):
        n = int(c["cp"])
        if not (0 <= n < len(cps)):
            continue
        s, _z = to_screen(np.asarray(cps[n].pos, float)[None, :])
        pastilles.append([float(s[0][0]), float(s[0][1]) + 70.0, float(c["rho"])])
    pastilles.sort(key=lambda q: q[1])
    textes = []
    dernier = -1e9
    for x, y, rho in pastilles:
        ty = max(y, dernier + 17.0)
        textes.append((x, y, ty, rho))
        dernier = ty
    for x, y, ty, rho in textes:
        p.setBrush(QColor(255, 236, 120))
        p.setPen(QPen(QColor(40, 40, 40), 1.4))
        p.drawEllipse(QPointF(x, y), 5.5, 5.5)
        p.setBrush(Qt.NoBrush)
        if abs(ty - y) > 1.0:
            p.setPen(QPen(QColor(90, 94, 108), 0.9))
            p.drawLine(QPointF(x + 6, y), QPointF(x + 9, ty))
        p.setPen(QPen(QColor(30, 32, 40)))
        p.drawText(QRectF(x + 11, ty - 9, 120, 18), Qt.AlignLeft, "%.4f" % rho)
    # LES NOMS DES RÉSIDUS, sur de grosses pastilles vertes. Une surface d'isodensité montre une
    # forme ; sans le nom des acides aminés qui la bordent, on ne sait pas de quelle poche il s'agit,
    # ce qui est pourtant la première question qu'on se pose devant la figure.
    if _o_surf["residus"]:
        try:
            Pall = np.asarray(cl["xyz"], float)
            Secr, _zz = to_screen(Pall)
            noms = _residue_labels(cl, Secr)
            p.setFont(_font(12, True))
            for nom_res, centre in sorted(noms.items()):
                x, y = float(centre[0]), float(centre[1]) + 70.0
                if not (0 <= x <= w and 70 <= y <= h + 70):
                    continue
                p.setBrush(QColor(74, 190, 118, 230))
                p.setPen(QPen(QColor(24, 96, 56), 1.6))
                p.drawEllipse(QPointF(x, y), 17.0, 17.0)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255)))
                p.drawText(QRectF(x - 32, y - 9, 64, 18), Qt.AlignCenter, _short(nom_res, 7))
        except Exception:
            pass                       # une figure sans noms vaut mieux que pas de figure
    p.setBrush(Qt.NoBrush)
    p.setFont(_font(16, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(24, 18, w - 48, 22), Qt.AlignLeft, _tr("Surface d'isodensité ρ = %.3f u.a.") % iso)
    p.setFont(_font(11))
    p.setPen(QPen(QColor(92, 97, 112)))
    if _o_surf["legende"]:
        p.drawText(QRectF(24, 42, w - 48, 18), Qt.AlignLeft,
                   _tr("teinte froide : côté site · teinte chaude : côté ligand · la couture "
                       "marque le contact")
                   + (_tr(" · pastilles jaunes : points de liaison d'interface (valeur de ρ)")
                      if _o_surf["cps"] else "")
                   + (_tr(" · pastilles vertes : résidus du site") if _o_surf["residus"] else ""))
    p.setFont(_font(10))
    p.drawText(QRectF(24, h + 74, w - 48, 16), Qt.AlignLeft,
               _tr("%d triangles · pas de grille %.2f Å") % (len(tris), st))
    p.end()
    img.save(path)
    out = {"path": path, "triangles": int(len(tris)), "iso": float(iso), "step": float(st)}
    if glb:
        out["glb"] = _surface_glb(glb, meshes)
    return out


def _rot(elev: float, azim: float) -> np.ndarray:
    """Matrice de vue gardée en propre, jamais reconstruite depuis des angles d'Euler : un déterminant
    qui bascule à −1 inverserait la profondeur, donc l'ordre de peinture des facettes."""
    e, a = math.radians(elev), math.radians(azim)
    Ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, math.cos(e), -math.sin(e)], [0, math.sin(e), math.cos(e)]])
    return Rx @ Ry


def _surface_glb(path: str, meshes: Sequence[Dict]) -> str:
    """Même surface en glTF binaire, couleurs par sommet en espace LINÉAIRE."""
    from lilian.ui.pes_views import _srgb_to_linear, _write_glb
    verts, cols, idx = [], [], []
    base = 0
    for ms in meshes:
        t = np.asarray(ms["tris"], np.float32).reshape(-1, 3)
        verts.append(t)
        cols.append(np.tile(np.asarray(_srgb_to_linear(ms["color"]), np.float32), (len(t), 1)))
        idx.append(np.arange(base, base + len(t), dtype=np.uint32))
        base += len(t)
    if not verts:
        return ""
    _write_glb(path, np.concatenate(verts), np.concatenate(cols), np.concatenate(idx))
    return path


# =====================================================================================
#  Analyse NCI (interactions non covalentes) et graphes de corrélation
# =====================================================================================
#
# Ce que ces figures ajoutent au graphe moléculaire : le graphe dit OÙ sont les contacts ; le
# diagramme NCI dit DE QUELLE NATURE ils sont, et le fait sur la totalité du volume plutôt qu'aux
# seuls points critiques. C'est la figure qu'on attend aujourd'hui dans une étude d'interface.

def rdg_et_signe(md, pts: np.ndarray, h: float = 0.012):
    """Gradient de densité réduit s = |∇ρ| / (2(3π²)^⅓ ρ^(4/3)), et le signe de λ₂.

    Le gradient réduit mesure l'écart à un gaz d'électrons homogène : il s'effondre vers zéro là où la
    densité devient plate entre deux fragments, c'est-à-dire exactement là où ils interagissent sans
    être liés. Porté en fonction de ρ, il dessine des pointes qui descendent vers l'axe, une par
    interaction.

    Le SIGNE de la deuxième valeur propre du hessien distingue ce que ρ seule ne peut pas : λ₂ < 0
    pour une interaction attractive et dirigée — liaison hydrogène, halogène — λ₂ > 0 pour une gêne
    stérique, et λ₂ ≈ 0 pour une dispersion de van der Waals. C'est ce signe qui donne aux figures NCI
    leur lecture en trois couleurs, et sans lui le diagramme ne dit presque rien.

    On ne calcule le hessien que là où il sert : sur les points de densité faible et de gradient
    réduit bas. Partout ailleurs il coûterait douze évaluations de densité pour une information dont
    on ne fera rien.
    """
    from lilian.qm import qtaim
    pts = np.asarray(pts, float)
    rho = qtaim.density(md, pts)
    g = np.zeros((len(pts), 3))
    for k in range(3):
        d = np.zeros(3)
        d[k] = h
        g[:, k] = (qtaim.density(md, pts + d) - qtaim.density(md, pts - d)) / (2.0 * h)
    gn = np.linalg.norm(g, axis=1)
    denom = 2.0 * (3.0 * np.pi ** 2) ** (1.0 / 3.0) * np.maximum(rho, 1e-10) ** (4.0 / 3.0)
    s = gn / denom
    return rho, s


def lambda2(md, pts: np.ndarray, h: float = 0.02) -> np.ndarray:
    """Deuxième valeur propre du hessien de ρ, pour un petit nombre de points."""
    from lilian.qm import qtaim
    out = np.zeros(len(pts))
    for i, p in enumerate(np.asarray(pts, float)):
        try:
            _rho, _g, H = qtaim._grad_hess(md, p, h=h)
            out[i] = float(np.sort(np.linalg.eigvalsh(H))[1])
        except Exception:
            out[i] = 0.0
    return out


def nci_points(md, cl: Dict, pas: float = 0.20, marge: float = 2.6, budget: int = 260_000,
               rho_max: float = 0.06, s_max: float = 2.0, n_points: int = 6000):
    """Échantillonne le volume autour du ligand et rend les points qui portent une interaction.

    La boîte couvre le ligand et sa première couche de voisins : c'est là que se jouent les contacts,
    et étendre à toute la région QM noierait le diagramme sous les liaisons covalentes du site.
    """
    P = np.asarray(cl["xyz"], float)
    lig = np.asarray(cl["is_ligand"], bool)
    sel = P[lig] if lig.any() else P
    lo, hi = sel.min(axis=0) - marge, sel.max(axis=0) + marge
    n = np.maximum(((hi - lo) / pas).astype(int) + 1, 4)
    if int(np.prod(n.astype(float))) > budget:
        pas = pas * (float(np.prod(n.astype(float))) / budget) ** (1.0 / 3.0)
        n = np.maximum(((hi - lo) / pas).astype(int) + 1, 4)
    ax = [lo[k] + np.arange(n[k]) * pas for k in range(3)]
    X, Y, Z = np.meshgrid(ax[0], ax[1], ax[2], indexing="ij")
    pts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
    rho, s = rdg_et_signe(md, pts)
    # On ne garde que le domaine des interactions faibles : densité basse, gradient réduit bas.
    garde = (rho < float(rho_max)) & (rho > 1e-4) & (s < float(s_max))
    pts, rho, s = pts[garde], rho[garde], s[garde]
    if len(pts) > int(n_points):
        # AU HASARD, et non les plus bas. Garder les points de plus faible gradient réduit paraît
        # malin — ce sont eux qui forment les pointes — mais cela choisit l'échantillon d'après ce
        # qu'on veut y voir : les domaines les mieux fournis écrasent les autres, et le diagramme perd
        # justement les pointes attractives qu'on cherchait. Un tirage sans biais garde la forme.
        pris = np.random.default_rng(0).choice(len(pts), int(n_points), replace=False)
        pts, rho, s = pts[pris], rho[pris], s[pris]
    l2 = lambda2(md, pts)
    return {"pts": pts, "rho": rho, "s": s, "l2": l2, "pas": float(pas)}


def nci_diagram(data: Dict, path: str, scale: float = 1.0,
                title: str = "Diagramme NCI — interactions non covalentes",
                opts: Optional[Dict] = None) -> str:
    """Le diagramme classique : gradient réduit en fonction de sign(λ₂)·ρ.

    Trois domaines, de gauche à droite : attractif et dirigé (bleu), van der Waals (vert), stérique
    (rouge). Chaque pointe qui descend vers l'axe est une interaction ; sa position horizontale dit sa
    force, sa couleur dit sa nature.
    """
    o = options_figure("nci", opts)
    img, p = _canvas(900, 640, scale)
    rect = QRectF(90, 80, 760, 480)
    x = np.sign(data["l2"]) * data["rho"]
    y = data["s"]
    # Les bornes viennent des réglages et non plus des données : un nuage dont une poignée de points
    # s'écarte étirait l'axe et tassait tout le reste contre l'origine.
    xm = max(1e-3, float(o["rho_max"]))
    ym = max(0.1, float(o["s_max"]))
    p.setPen(QPen(INK, 1.2))
    p.setBrush(Qt.NoBrush)
    # Les bandes des trois domaines, EN FOND, avant la grille et les points.
    if o["bandes"]:
        for x0, x1, col in ((-xm, -0.02, QColor(40, 90, 210, 22)),
                            (-0.02, 0.02, QColor(40, 160, 80, 22)),
                            (0.02, xm, QColor(210, 50, 50, 22))):
            a = rect.left() + (max(x0, -xm) + xm) / (2 * xm) * rect.width()
            b = rect.left() + (min(x1, xm) + xm) / (2 * xm) * rect.width()
            if b > a:
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawRect(QRectF(a, rect.top(), b - a, rect.height()))
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(INK, 1.2))
    p.drawRect(rect)
    # PAS DE QUADRILLAGE DERRIÈRE LE NUAGE.
    #
    # Le diagramme NCI ne se lit pas en relevant des valeurs : on y regarde la FORME des pointes et
    # leur couleur, c'est-à-dire où elles tombent sur l'axe du signe de λ₂. Un quadrillage ne sert
    # donc à rien ici, et il traverse un nuage de plusieurs milliers de points dont beaucoup sont
    # pâles : les traits se confondent avec les données. Les graduations restent — ce sont elles
    # qui portent l'échelle — mais sous la forme de courtes marques sur le cadre, qui ne recouvrent
    # rien.
    MARQUE = 5.0
    for v in np.linspace(-xm, xm, 9):
        sx = rect.left() + (v + xm) / (2 * xm) * rect.width()
        p.setPen(QPen(QColor(150, 156, 170), 1.0))
        p.drawLine(QPointF(sx, rect.bottom()), QPointF(sx, rect.bottom() - MARQUE))
        p.setPen(QPen(QColor(110, 116, 130)))
        p.setFont(_font(9))
        p.drawText(QRectF(sx - 34, rect.bottom() + 4, 68, 14), Qt.AlignCenter, "%+.3f" % v)
    for v in np.linspace(0, ym, 5):
        sy = rect.bottom() - v / ym * rect.height()
        p.setPen(QPen(QColor(150, 156, 170), 1.0))
        p.drawLine(QPointF(rect.left(), sy), QPointF(rect.left() + MARQUE, sy))
        p.setPen(QPen(QColor(110, 116, 130)))
        p.drawText(QRectF(rect.left() - 46, sy - 8, 40, 16), Qt.AlignRight | Qt.AlignVCenter,
                   "%.1f" % v)
    for xi, yi, li in zip(x, y, data["l2"]):
        if yi > ym:
            continue
        sx = rect.left() + (xi + xm) / (2 * xm) * rect.width()
        sy = rect.bottom() - yi / ym * rect.height()
        # Bleu : attractif et dirigé. Vert : van der Waals. Rouge : gêne stérique.
        if not o["couleur_lambda"]:
            col = QColor(90, 96, 110)
        elif li < -0.02:
            col = QColor(40, 90, 210)
        elif li > 0.02:
            col = QColor(210, 50, 50)
        else:
            col = QColor(40, 160, 80)
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(sx, sy), 2.0, 2.0)
    p.setBrush(Qt.NoBrush)
    p.setFont(_font(16, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(rect.left(), 28, rect.width(), 22), Qt.AlignLeft, _tr(title))
    p.setFont(_font(11))
    p.setPen(QPen(QColor(92, 97, 112)))
    p.drawText(QRectF(rect.left(), 52, rect.width(), 18), Qt.AlignLeft,
               (_tr("bleu : attractif et dirigé (λ₂ < 0) · vert : van der Waals (λ₂ ≈ 0) · "
                "rouge : gêne stérique (λ₂ > 0)") if o["couleur_lambda"]
                else _tr("couleur par λ₂ désactivée : seule la forme du nuage est lisible"))
               + " · %d points" % len(x))
    p.setFont(_font(12, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(rect.left(), rect.bottom() + 24, rect.width(), 18), Qt.AlignCenter,
               "sign(λ₂)·ρ  (u.a.)")
    p.save()
    p.translate(rect.left() - 62, rect.center().y())
    p.rotate(-90)
    p.drawText(QRectF(-120, -16, 240, 18), Qt.AlignCenter, _tr("gradient réduit s"))
    p.restore()
    p.end()
    img.save(path)
    return path


def contacts_barres(iface: Sequence[Dict], cl: Dict, path: str, scale: float = 1.0,
                    title: str = "Énergie des contacts ligand–site",
                    opts: Optional[Dict] = None) -> str:
    """Un bâton par contact, trié du plus fort au plus faible.

    Le tableau donne les mêmes nombres ; le bâton donne la HIÉRARCHIE d'un coup d'œil, et c'est elle
    qu'on cherche quand on compare deux ligands.

    `opts` : nombre de contacts, seuil d'énergie, tri, valeurs écrites, couleur par type. Le seuil et
    le nombre ne sont pas du confort : une interface de protéine porte facilement quarante contacts,
    dont trente sous le demi-kcal/mol, et les tracer tous écrase les cinq qui portent la liaison.
    """
    o = options_figure("barres", opts)
    seuil = float(o["seuil"])
    gardes = [c for c in iface if abs(c["E_espinosa_kcal"]) >= seuil] if seuil > 0 else list(iface)
    if not gardes:                 # le seuil a tout coupé : on garde le plus fort, pour dire pourquoi
        gardes = sorted(iface, key=lambda c: c["E_espinosa_kcal"])[:1]
    if o["tri"] == "ligand":
        gardes = sorted(gardes, key=lambda c: int(c["i_lig"]))
    else:
        gardes = sorted(gardes, key=lambda c: c["E_espinosa_kcal"])
    rows = gardes[:int(o["n_max"])]
    # LA HAUTEUR SUIT LE CONTENU, sans plancher.
    #
    # Le plancher de 320 px laissait une large bande blanche sous les bâtons dès qu'il y en avait
    # peu — trois contacts donnaient presque un tiers d'image vide. Dans l'application cela ne se
    # remarque guère ; dans une figure qu'on télécharge pour la publier, cela oblige à recadrer.
    # 70 px au-dessus pour le titre et la légende, 34 par bâton, et la place de la note sur les
    # contacts écartés SEULEMENT s'il y en a une à écrire.
    note_en_bas = (len(gardes) - len(rows)) > 0 or seuil > 0
    img, p = _canvas(900, 70 + 34 * max(1, len(rows)) + (46 if note_en_bas else 16), scale)
    # La barre s'arrête AVANT le bord : son libellé s'écrit à sa droite et doit tenir dans l'image.
    rect = QRectF(260, 70, 420, 34 * max(1, len(rows)))
    emin = min([c["E_espinosa_kcal"] for c in rows] + [-0.1])
    lab = list(cl.get("labels") or [])
    els = list(cl["els"])

    def nom(i):
        i = int(i)
        mots = str(lab[i]).split() if i < len(lab) else []
        if len(mots) > 1:
            return "%s %s" % (mots[0], mots[1].split(":")[0])
        return "%d%s" % (i + 1, els[i])

    p.setFont(_font(16, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(60, 26, 800, 22), Qt.AlignLeft, _tr(title))
    # L'EXPLICATION DE MÉTHODE NE S'ÉCRIT PLUS SUR L'IMAGE PAR DÉFAUT.
    #
    # Une figure se télécharge pour être publiée : la phrase qui rappelle d'où vient l'estimation
    # appartient à la légende de l'article, et imprimée dans l'image elle oblige à la recadrer ou
    # à la refaire. Elle reste accessible par « Comment lire ces figures », et l'option
    # « note_methode » la remet sur l'image pour qui la veut.
    #
    # Ce qui RESTE, en revanche : la légende des couleurs et l'ordre de tri. Ce ne sont pas des
    # explications mais la clé de lecture — sans elles, le vert ne veut plus rien dire et on ne
    # sait plus si les bâtons sont triés par énergie ou par atome.
    bandeau = []
    if o.get("note_methode"):
        bandeau.append(_tr("estimation d'Espinosa, E ≈ ½·V au point critique du contact"))
    if o["couleur_type"]:
        bandeau.append(_tr("vert : allure de liaison hydrogène"))
    if o["tri"] == "ligand":
        bandeau.append(_tr("triés par atome du ligand"))
    if bandeau:
        p.setFont(_font(11))
        p.setPen(QPen(QColor(92, 97, 112)))
        p.drawText(QRectF(60, 50, 800, 16), Qt.AlignLeft, " · ".join(bandeau))
    for k, c in enumerate(rows):
        y = rect.top() + k * 34
        larg = abs(c["E_espinosa_kcal"]) / abs(emin) * rect.width()
        col = ((QColor(28, 160, 90) if c["allure_liaison_H"] else QColor(214, 56, 56))
               if o["couleur_type"] else QColor(92, 104, 140))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(rect.left(), y + 6, max(2.0, larg), 20), 3, 3)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(50, 54, 66)))
        p.setFont(_font(11))
        p.drawText(QRectF(40, y + 6, 210, 20), Qt.AlignRight | Qt.AlignVCenter,
                   "%s ⋯ %s" % (nom(c["i_lig"]), nom(c["i_rec"])))
        if o["valeurs"]:
            p.setFont(_font(11, True))
            p.drawText(QRectF(rect.left() + larg + 8, y + 6, 180, 20),
                       Qt.AlignLeft | Qt.AlignVCenter,
                       "%.2f kcal/mol · %.2f Å" % (c["E_espinosa_kcal"], c["distance"]))
    # Dire ce qui a été écarté : une figure tronquée sans le dire est un mensonge par omission.
    reste = len(gardes) - len(rows)
    if reste > 0 or seuil > 0:
        p.setFont(_font(10))
        p.setPen(QPen(QColor(120, 126, 140)))
        bouts = []
        if seuil > 0:
            bouts.append(_tr("contacts sous %.1f kcal/mol écartés") % seuil)
        if reste > 0:
            bouts.append(_tr("%d contact(s) de plus non tracé(s)") % reste)
        p.drawText(QRectF(60, rect.bottom() + 14, 800, 16), Qt.AlignLeft, " · ".join(bouts))
    p.end()
    img.save(path)
    return path


def correlation_rho_energie(iface: Sequence[Dict], path: str, scale: float = 1.0,
                            title: str = "Densité au point critique et énergie du contact",
                            opts: Optional[Dict] = None) -> str:
    """ρ contre E : la droite attendue, et ce qui s'en écarte.

    La relation entre la densité au point critique et l'énergie d'interaction est l'un des résultats
    les mieux établis de l'analyse QTAIM des liaisons hydrogène. La porter explicitement permet deux
    choses : vérifier que la série se tient, et repérer le contact qui sort du lot — lequel est
    souvent le plus intéressant.
    """
    o = options_figure("correlation", opts)
    # « Liaisons hydrogène seules » : la corrélation ρ–E est établie POUR ELLES. Y mêler des contacts
    # de van der Waals dégrade l'ajustement sans que cela signifie quoi que ce soit sur le système.
    points = [c for c in iface if c["allure_liaison_H"]] if o["hbond_seul"] else list(iface)
    if o["hbond_seul"] and not points:
        points = list(iface)                # aucune liaison H : on montre tout plutôt que rien
    img, p = _canvas(820, 620, scale)
    rect = QRectF(96, 80, 680, 460)
    xs = np.array([c["rho"] for c in points], float)
    ys = np.array([abs(c["E_espinosa_kcal"]) for c in points], float)
    if not len(xs):
        p.end()
        img.save(path)
        return path
    xm, ym = max(1e-4, float(xs.max()) * 1.1), max(0.1, float(ys.max()) * 1.15)
    p.setPen(QPen(INK, 1.2))
    p.setBrush(Qt.NoBrush)
    p.drawRect(rect)
    for k in range(6):
        sx = rect.left() + k / 5.0 * rect.width()
        sy = rect.bottom() - k / 5.0 * rect.height()
        p.setPen(QPen(QColor(230, 234, 242), 1.0))
        p.drawLine(QPointF(sx, rect.top()), QPointF(sx, rect.bottom()))
        p.drawLine(QPointF(rect.left(), sy), QPointF(rect.right(), sy))
        p.setPen(QPen(QColor(110, 116, 130)))
        p.setFont(_font(9))
        p.drawText(QRectF(sx - 40, rect.bottom() + 4, 80, 14), Qt.AlignCenter,
                   "%.4f" % (k / 5.0 * xm))
        p.drawText(QRectF(rect.left() - 52, sy - 8, 46, 16), Qt.AlignRight | Qt.AlignVCenter,
                   "%.1f" % (k / 5.0 * ym))
    # Droite des moindres carrés, quand il y a de quoi la tracer.
    if len(xs) >= 3 and (o["ajustement"] or o["equation"]):
        a, b = np.polyfit(xs, ys, 1)
        if o["ajustement"]:
            p.setPen(QPen(QColor(150, 158, 175), 1.6, Qt.DashLine))
            x0, x1 = 0.0, xm
            p.drawLine(QPointF(rect.left(), rect.bottom() - (a * x0 + b) / ym * rect.height()),
                       QPointF(rect.right(), rect.bottom() - (a * x1 + b) / ym * rect.height()))
        if o["equation"]:
            r = float(np.corrcoef(xs, ys)[0, 1])
            p.setFont(_font(11))
            p.setPen(QPen(QColor(110, 116, 130)))
            p.drawText(QRectF(rect.left() + 12, rect.top() + 10, 360, 16), Qt.AlignLeft,
                       "|E| ≈ %.1f·ρ %+.2f   ·   r = %.3f   ·   R² = %.3f" % (a, b, r, r * r))
    for c in points:
        sx = rect.left() + c["rho"] / xm * rect.width()
        sy = rect.bottom() - abs(c["E_espinosa_kcal"]) / ym * rect.height()
        p.setPen(QPen(QColor(255, 255, 255), 1.2))
        p.setBrush(QColor(28, 160, 90) if c["allure_liaison_H"] else QColor(214, 56, 56))
        p.drawEllipse(QPointF(sx, sy), 6, 6)
        if o["etiquettes"]:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(90, 96, 110)))
            p.setFont(_font(9))
            p.drawText(QRectF(sx + 8, sy - 8, 110, 14), Qt.AlignLeft,
                       "%d⋯%d" % (int(c["i_lig"]) + 1, int(c["i_rec"]) + 1))
    if o["hbond_seul"] and len(points) != len(iface):
        p.setBrush(Qt.NoBrush)
        p.setFont(_font(10))
        p.setPen(QPen(QColor(120, 126, 140)))
        p.drawText(QRectF(rect.left() + 12, rect.top() + 28, 420, 14), Qt.AlignLeft,
                   _tr("liaisons hydrogène seules — %d contact%s écarté%s")
                   % (len(iface) - len(points), "s" if len(iface) - len(points) > 1 else "",
                      "s" if len(iface) - len(points) > 1 else ""))
    p.setBrush(Qt.NoBrush)
    p.setFont(_font(16, True))
    p.setPen(QPen(INK))
    p.drawText(QRectF(rect.left(), 28, rect.width(), 22), Qt.AlignLeft, _tr(title))
    p.setFont(_font(12, True))
    p.drawText(QRectF(rect.left(), rect.bottom() + 24, rect.width(), 18), Qt.AlignCenter,
               _tr("ρ au point critique (u.a.)"))
    p.save()
    p.translate(rect.left() - 66, rect.center().y())
    p.rotate(-90)
    p.drawText(QRectF(-140, -16, 280, 18), Qt.AlignCenter, "|E| (kcal/mol)")
    p.restore()
    p.end()
    img.save(path)
    return path


def carte_champ(md, cl: Dict, plane: Dict, fields: Dict, cle: str, path: str, scale: float = 1.0,
                sous: str = "", borne=None) -> str:
    """Figure d'un champ quelconque du plan — NCI, gradient réduit, norme du gradient.

    Les deux cartes historiques (ρ et ∇²ρ) gardent leur fonction propre, parce qu'elles ont leur
    légende, leurs niveaux et leur échelle établis par l'usage. Celle-ci sert aux champs qui n'en ont
    pas de consacrée : elle leur donne le même cadre, pour que les figures d'une même étude se
    ressemblent.
    """
    from lilian.ui import cartes as C                     # import tardif : la figure peut tourner sans Qt
    img, p = _canvas(760, 560, scale)
    rect = QRectF(70, 70, 620, 420)
    ext = fields["extent"]
    val = C.champ_valeurs(cle, fields)
    rgb = C.champ_couleurs(cle, val, fields, plane, cl, borne)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.drawImage(rect, image_depuis_couleurs(rgb))
    niv = C.niveaux_pour(cle, "usuel", val)
    if niv:
        _contours(p, val, ext, rect, niv, QColor(40, 44, 54, 130), 0.8)
    _atoms_on_plane(p, cl, plane, rect, ext)
    titres = {"nci": ("Interactions non covalentes — sign(λ₂)·ρ",
                      "bleu : attractif et dirigé · vert : van der Waals · rouge : gêne stérique"),
              "s": ("Gradient de densité réduit s",
                    "il s'effondre vers zéro là où deux fragments interagissent sans être liés"),
              "grad": ("Norme du gradient |∇ρ|",
                       "nulle aux noyaux et aux points critiques — leurs creux situent la topologie")}
    titre, legende = titres.get(cle, (cle, ""))
    _frame(p, rect, ext, titre, legende + (" · " + sous if sous else ""))
    if cle == "nci":
        _legend_div(p, QRectF(70, 510, 620, 16), borne or C.NCI_LIM, "u.a.")
    p.end()
    img.save(path)
    return path
