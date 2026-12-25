"""Surfaces colorées par une grandeur : carte ESP et fonctions de Fukui.

LE PROBLÈME À RÉSOUDRE. Le moteur de rendu de Lilian accepte une couleur par maillage, pas une couleur par
sommet. Peindre une surface selon la valeur locale du potentiel électrostatique demanderait donc de
modifier le moteur 3D — ce qu'il n'est pas question de faire, il fonctionne. La solution retenue découpe la
plage de valeurs en bandes et produit UN MAILLAGE PAR BANDE, chacun d'une couleur unie : vingt-quatre
bandes suffisent pour que l'œil voie un dégradé continu, et le moteur n'a rien à savoir de tout cela.

Les valeurs sont interpolées trilinéairement depuis la grille, sommet par sommet, puis moyennées par
triangle — un triangle appartient à une bande et une seule.

UNITÉS. Le potentiel sort de PySCF en unités atomiques (hartree/e). On l'affiche en kcal/mol, qui est
l'unité dans laquelle on lit ces cartes : 1 u.a. = 627,5 kcal/mol.
"""
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from lilian.qm.orbitals import isosurface

HARTREE_KCAL = 627.5094740631

#: Isovaleur de densité sur laquelle on peint l'ESP. 0,002 e/bohr³ est la valeur d'usage : elle correspond
#: à peu près à la surface de van der Waals, donc à ce qu'« voit » une molécule qui s'approche.
DEFAULT_ISO = 0.002

#: Palettes : liste de (position 0→1, couleur). La position 0 est la valeur la PLUS NÉGATIVE.
#: Convention universelle des cartes ESP : le rouge marque le potentiel négatif (riche en électrons, donc
#: attaqué par un électrophile), le bleu le potentiel positif. L'inverser rendrait les cartes de Lilian
#: incomparables à toute la littérature.
PALETTES: Dict[str, List[Tuple[float, Tuple[int, int, int]]]] = {
    # Le blanc central est resserré et les extrêmes sont plus francs : avec un blanc étalé sur toute la
    # partie centrale, une molécule dont le potentiel varie peu sortait presque entièrement blanchâtre et
    # l'on devinait à peine le rouge. Les jalons à 0,15 et 0,85 donnent une couleur pleine dès qu'on
    # s'écarte du neutre.
    "Rouge–blanc–bleu (standard)": [
        # Les extrêmes restent CLAIRS : l'éclairage multiplie la couleur par 0,38 à 1,00 selon l'angle, et
        # un rouge déjà sombre au départ devient presque noir sur les bords de la surface.
        (0.00, (214, 28, 32)), (0.15, (240, 58, 58)), (0.40, (252, 206, 206)),
        (0.50, (250, 250, 250)), (0.60, (203, 214, 252)), (0.85, (58, 96, 238)),
        (1.00, (32, 66, 214))],
    "Arc-en-ciel (rouge→bleu)": [
        (0.00, (190, 20, 20)), (0.25, (245, 130, 32)), (0.50, (245, 225, 60)),
        (0.75, (60, 180, 90)), (1.00, (30, 70, 200))],
    "Rouge–jaune–vert–bleu": [
        (0.00, (200, 30, 30)), (0.33, (240, 220, 70)), (0.66, (70, 180, 110)), (1.00, (40, 80, 200))],
    "Bleu–blanc–rouge (inversé)": [
        (0.0, (31, 72, 214)), (0.5, (248, 248, 248)), (1.0, (214, 39, 40))],
    "Chaud (noir→jaune)": [
        (0.0, (20, 10, 40)), (0.4, (150, 30, 60)), (0.75, (235, 120, 40)), (1.0, (250, 240, 150))],
    "Niveaux de gris": [(0.0, (40, 40, 40)), (1.0, (240, 240, 240))],
}
DEFAULT_PALETTE = "Rouge–blanc–bleu (standard)"


def colormap(name: str, t: float) -> Tuple[int, int, int]:
    """Couleur à la position `t` (0→1) d'une palette, par interpolation entre les jalons."""
    stops = PALETTES.get(name) or PALETTES[DEFAULT_PALETTE]
    t = float(min(1.0, max(0.0, t)))
    for k in range(len(stops) - 1):
        p0, c0 = stops[k]
        p1, c1 = stops[k + 1]
        if p0 <= t <= p1:
            u = 0.0 if p1 <= p0 else (t - p0) / (p1 - p0)
            return tuple(int(round(c0[i] + u * (c1[i] - c0[i]))) for i in range(3))
    return stops[-1][1]


def sample(grid: np.ndarray, origin: Sequence[float], step: float, pts: np.ndarray) -> np.ndarray:
    """Interpolation trilinéaire d'une grille aux points donnés (Å). Hors grille : valeur du bord."""
    g = np.asarray(grid)
    o = np.asarray(origin, float)
    f = (np.asarray(pts, float).reshape(-1, 3) - o) / float(step)
    n = np.array(g.shape) - 1
    f = np.clip(f, 0.0, n.astype(float))
    i0 = np.floor(f).astype(int)
    i0 = np.minimum(i0, np.maximum(n - 1, 0))
    d = f - i0
    out = np.zeros(len(f))
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = ((1 - d[:, 0]) if dx == 0 else d[:, 0]) * \
                    ((1 - d[:, 1]) if dy == 0 else d[:, 1]) * \
                    ((1 - d[:, 2]) if dz == 0 else d[:, 2])
                out += w * g[np.minimum(i0[:, 0] + dx, n[0]),
                             np.minimum(i0[:, 1] + dy, n[1]),
                             np.minimum(i0[:, 2] + dz, n[2])]
    return out


def two_slope(value: np.ndarray, vmin: float, vmax: float) -> np.ndarray:
    """Place `value` sur 0→1 avec le ZÉRO exactement au milieu, chaque côté à sa propre pente.

    C'est ce qui manquait aux cartes ESP. Une échelle symétrique ±max(|min|, |max|) garde bien le zéro au
    centre, mais le côté le moins étendu n'atteint jamais sa couleur pleine : sur l'eau, le potentiel va
    de −47 à +59 kcal/mol, donc le creux le plus négatif ne parcourt que 47/59 du dégradé et ressort rose
    pâle au lieu de rouge — précisément la zone qu'on regarde en premier. Avec deux pentes, −47 arrive au
    rouge plein, +59 au bleu plein, et le blanc reste sur le zéro, qui est la seule frontière à ne pas
    déplacer. L'échelle de couleur affiche les mêmes bornes, donc la lecture reste exacte.
    """
    v = np.asarray(value, float)
    lo, hi = float(vmin), float(vmax)
    if not (lo < 0.0 < hi):                       # pas de changement de signe : une seule pente suffit
        span = max(1e-12, hi - lo)
        return np.clip((v - lo) / span, 0.0, 1.0)
    out = np.where(v < 0.0, 0.5 * (1.0 - np.clip(v / lo, 0.0, 1.0)),
                   0.5 + 0.5 * np.clip(v / hi, 0.0, 1.0))
    return np.clip(out, 0.0, 1.0)


def two_slope_value(t: float, vmin: float, vmax: float) -> float:
    """L'inverse de `two_slope` : quelle valeur porte la position `t` de l'échelle."""
    lo, hi = float(vmin), float(vmax)
    if not (lo < 0.0 < hi):
        return lo + t * (hi - lo)
    return lo * (1.0 - 2.0 * t) if t < 0.5 else hi * (2.0 * t - 1.0)


def banded(tris: np.ndarray, nors: np.ndarray, value: np.ndarray, palette: str, bands: int,
           vmin: float, vmax: float, alpha: int = 255, slopes: int = 1) -> List[dict]:
    """Découpe une surface en `bands` maillages, chacun d'une couleur unie.

    `value` donne une valeur par TRIANGLE. Les bandes vides ne produisent pas de maillage. Avec
    `slopes=2`, le zéro est placé au milieu de l'échelle et chaque côté sature à sa propre borne.
    """
    if not len(tris):
        return []
    span = max(1e-12, vmax - vmin)
    if slopes == 2:
        tt = two_slope(value, vmin, vmax)
        idx = np.clip((tt * bands).astype(int), 0, bands - 1)
    else:
        idx = np.clip(((value - vmin) / span * bands).astype(int), 0, bands - 1)
    out = []
    for b in range(bands):
        sel = idx == b
        if not sel.any():
            continue
        mid = (b + 0.5) / bands
        out.append({"tris": tris[sel], "normals": nors[sel],
                    "color": colormap(palette, mid), "alpha": int(alpha),
                    "value": (two_slope_value(mid, vmin, vmax) if slopes == 2
                              else float(vmin + mid * span))})
    return out


def esp_meshes(rho: np.ndarray, pot: np.ndarray, origin: Sequence[float], step: float,
               iso: float = DEFAULT_ISO, palette: str = DEFAULT_PALETTE, bands: int = 48,
               vmin: Optional[float] = None, vmax: Optional[float] = None,
               alpha: int = 255, pot_origin: Optional[Sequence[float]] = None,
               pot_step: Optional[float] = None, coarse: int = 1) -> Tuple[List[dict], float, float]:
    """Surface d'isodensité peinte selon le potentiel électrostatique.

    Renvoie (maillages, vmin, vmax) en kcal/mol. Les bornes sont calculées sur la surface elle-même, et
    non sur toute la grille : près d'un noyau le potentiel diverge en 1/r, et prendre le maximum de la
    grille écraserait toute la carte dans une seule couleur.
    """
    # SURFACE ALLÉGÉE pour les rotations. `coarse=2` ne prend qu'un point de grille sur deux dans
    # chaque direction : quatre fois moins de triangles pour une surface au contour un peu bosselé, que
    # personne ne lit sur une image qui bouge. L'indice 0 est conservé, donc l'origine ne change pas et
    # seul le pas double. C'est ce qui manquait à l'ESP : les orbitales avaient leur version lâche
    # depuis longtemps, l'ESP non, et il se dessinait donc en entier à chaque image.
    rho_a = np.asarray(rho, float)
    pas = float(step)
    k = max(1, int(coarse))
    if k > 1:
        rho_a = rho_a[::k, ::k, ::k]
        pas = pas * k
    tris, nors = isosurface(rho_a, np.asarray(origin, float), pas, float(iso), 1.0)
    if not len(tris):
        return [], 0.0, 0.0
    # Le potentiel peut vivre sur une grille plus grossière que la densité : c'est le but, puisque c'est
    # lui qui coûte. L'interpolation trilinéaire sur une grandeur aussi régulière ne se voit pas.
    v = sample(np.asarray(pot, float),
               origin if pot_origin is None else pot_origin,
               step if pot_step is None else pot_step,
               tris.reshape(-1, 3)).reshape(-1, 3)
    per_tri = v.mean(axis=1) * HARTREE_KCAL
    # Centiles 5 et 95, et non 1 et 99 : quelques triangles extrêmes suffisaient à étirer l'échelle, si
    # bien que toute la surface utile se retrouvait tassée autour du blanc. On accepte de saturer 10 % des
    # triangles pour que les 90 % restants aient une couleur lisible.
    lo = float(np.percentile(per_tri, 5)) if vmin is None else float(vmin)
    hi = float(np.percentile(per_tri, 95)) if vmax is None else float(vmax)
    if hi - lo < 1e-9:
        lo, hi = lo - 1.0, hi + 1.0
    # Les bornes restent celles qu'on a MESURÉES, et c'est l'échelle qui place le zéro en son milieu
    # (`slopes=2`). L'ancienne symétrisation à ±max(|lo|, |hi|) gardait bien le blanc sur le zéro, mais
    # au prix du côté le moins étendu, qui n'atteignait jamais sa couleur pleine et ressortait délavé.
    return banded(tris, nors, per_tri, palette, bands, lo, hi, alpha, slopes=2), lo, hi


def fukui_meshes(f: np.ndarray, origin: Sequence[float], step: float, iso: float = 0.01,
                 alpha: int = 235, coarse: int = 1) -> List[dict]:
    """Lobes d'une fonction de Fukui : vert là où elle est positive, rouge foncé là où elle est négative.

    Une fonction de Fukui change de signe : les régions positives sont celles où la densité augmente
    (f⁺) ou diminue (f⁻) lors du transfert d'un électron, et ce sont elles qui désignent les sites
    réactifs. Les régions négatives sont plus petites mais réelles, on les montre aussi.
    """
    a = np.asarray(f, float)
    o = np.asarray(origin, float)
    pas = float(step)
    k = max(1, int(coarse))
    if k > 1:                       # même allègement que pour l'ESP, pour les rotations
        a = a[::k, ::k, ::k]
        pas = pas * k
    out = []
    for sign, color in ((+1.0, (46, 158, 69)), (-1.0, (150, 24, 24))):
        tris, nors = isosurface(a, o, pas, float(iso), sign)
        if len(tris):
            out.append({"tris": tris, "normals": nors, "color": color, "alpha": int(alpha),
                        "sign": sign})
    return out


def scale_ticks(vmin: float, vmax: float, n: int = 5) -> List[Tuple[float, str]]:
    """Graduations de l'échelle : (position 0→1, étiquette).

    Les bornes sont données telles quelles — ce sont les valeurs de saturation, elles comptent — et le
    nombre de décimales suit l'étendue : une carte qui va de −2 à +2 kcal/mol affichait « −2, −1, +0, +1,
    +2 » et semblait sans relief alors qu'elle en a.
    """
    span = abs(vmax - vmin)
    fmt = "%+.0f" if span >= 20 else ("%+.1f" if span >= 2 else "%+.2f")
    out = []
    for k in range(n):
        t = k / (n - 1)
        val = two_slope_value(t, vmin, vmax)
        # le zéro d'une échelle symétrique s'écrit « 0 », pas « +0 » : c'est la frontière, pas un positif
        out.append((t, "0" if abs(val) < 1e-9 else fmt % val))
    return out


def esp_extrema(meshes: List[dict], pad: float = 0.0) -> List[dict]:
    """Un point représentatif du minimum et du maximum de la carte : [{"xyz", "value", "color"}].

    Une carte ESP se lit d'abord par ses deux extrêmes — « le creux vaut combien ? ». La barre de couleur
    seule oblige à comparer une teinte à un dégradé à l'œil, ce qui ne donne jamais mieux que « très
    rouge ». On pose donc la valeur directement sur la surface, aux deux endroits qui la portent.

    Le point choisi est le MÉDOÏDE de la bande extrême (le centre de triangle le plus proche du centre de
    gravité des triangles de cette bande), et non ce centre de gravité : une bande éparpillée en deux
    taches opposées a son centre de gravité au MILIEU, c'est-à-dire dans le vide entre les deux, où
    l'étiquette ne désignerait rien. Le médoïde, lui, est toujours sur la surface.
    """
    useful = [m for m in meshes if len(m.get("tris", [])) and "value" in m]
    if not useful:
        return []
    out = []
    for m in (min(useful, key=lambda z: z["value"]), max(useful, key=lambda z: z["value"])):
        c = np.asarray(m["tris"], float).mean(axis=1)             # un centre par triangle
        if not len(c):
            continue
        d = np.linalg.norm(c - c.mean(axis=0), axis=1)
        q = c[int(np.argmin(d))]
        if pad:                                                   # décalage vers l'extérieur, pour le texte
            n = q - np.asarray(m["tris"], float).reshape(-1, 3).mean(axis=0)
            ln = float(np.linalg.norm(n))
            if ln > 1e-6:
                q = q + n / ln * pad
        out.append({"xyz": (float(q[0]), float(q[1]), float(q[2])),
                    "value": float(m["value"]), "color": tuple(m.get("color", (120, 120, 120)))})
    if len(out) == 2 and out[0]["value"] > out[1]["value"]:
        out.reverse()
    return out
