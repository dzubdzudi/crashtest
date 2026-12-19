"""Orbitales moléculaires : lecture du fichier Molden, évaluation sur une grille, surfaces (tétraèdres marcheurs).

Port Python (numpy) de `parseMolden`, `aoVal`, `surf` et `buildMesh` de l'appli mobile. Limite : les fonctions de moment
angulaire l ≥ 3 (f, g…) sont comptées mais leur valeur est ignorée (contribution nulle).
"""
import math
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

BOHR = 0.52917721
_SPLIT = re.compile(r"\s+")


@dataclass
class Ao:
    c: Tuple[float, float, float]      # centre (bohr)
    l: int
    m: int
    cart: bool
    al: np.ndarray
    co: np.ndarray                     # coefficients déjà normalisés


@dataclass
class Orb:
    ene: float
    occ: float
    c: np.ndarray


@dataclass
class MolDen:
    aos: List[Ao]
    orbs: List[Orb]
    atoms: np.ndarray                  # (n, 3) en Å
    els: List[str] = None              # symboles chimiques, dans l'ordre du fichier


def _gam(l: int) -> float:
    return {0: 0.886226925, 1: 1.329340388, 2: 3.323350970}.get(l, 11.63172840)


def _n2(l: int, al: np.ndarray, co: np.ndarray) -> float:
    s = 0.0
    for a in range(len(al)):
        for b in range(len(al)):
            s += co[a] * co[b] * _gam(l) / (2 * (al[a] + al[b]) ** (l + 1.5))
    return s


def _cob(l: int, al: np.ndarray, co: np.ndarray) -> np.ndarray:
    return co * np.sqrt(2 * (2 * al) ** (l + 1.5) / _gam(l))


def _d(x: str) -> float:
    return float(x.replace("D", "E").replace("d", "e"))


def n_ao(l: int, sph: bool) -> int:
    return 2 * l + 1 if sph else (l + 1) * (l + 2) // 2


def parse_molden(text: str) -> Optional[MolDen]:
    try:
        return _parse(text)
    except Exception:
        return None


def _parse(text: str) -> Optional[MolDen]:
    L = text.splitlines()

    def idx(tag):
        for i, l in enumerate(L):
            if l.strip().lower().startswith(tag.lower()):
                return i
        return -1
    ia, ig, im = idx("[Atoms]"), idx("[GTO]"), idx("[MO]")
    if min(ia, ig, im) < 0:
        return None
    au = "au" in L[ia].lower()
    sph = any(l.strip().upper().startswith("[5D") for l in L)
    atomsB, atomsA, els = [], [], []
    k = ia + 1
    while k < len(L) and not L[k].strip().startswith("["):
        p = _SPLIT.split(L[k].strip())
        if len(p) >= 6:
            els.append(str(p[0]).capitalize())
            v = np.array([float(p[3]), float(p[4]), float(p[5])])
            if au:
                atomsB.append(v)
                atomsA.append(v * BOHR)
            else:
                atomsA.append(v)
                atomsB.append(v / BOHR)
        k += 1
    shells = []                                         # (atome, l, al, co)
    k, cur = ig + 1, -1
    while k < len(L) and not L[k].strip().startswith("["):
        p = _SPLIT.split(L[k].strip())
        if len(p) >= 2 and p[0].isdigit() and p[1] == "0":
            cur = int(p[0]) - 1
        elif len(p) >= 2 and len(p[0]) <= 2 and p[0][:1].isalpha() and p[1].isdigit():
            npr = int(p[1])
            al, co = np.zeros(npr), np.zeros(npr)
            for q in range(npr):
                k += 1
                z = _SPLIT.split(L[k].strip())
                al[q], co[q] = _d(z[0]), _d(z[1])
            l = {"s": 0, "p": 1, "d": 2, "f": 3, "g": 4}.get(p[0].lower(), 3)
            shells.append((cur, l, al, co))
        k += 1
    # les coefficients du fichier sont-ils déjà normalisés ? (test sur s et p, comme sur mobile)
    eA = eB = 0.0
    for (_, l, al, co) in shells:
        if l <= 1:
            eA += abs(_n2(l, al, co) - 1)
            eB += abs(_n2(l, al, _cob(l, al, co)) - 1)
    use_b = eB < eA
    aos: List[Ao] = []
    for (at, l, al, co) in shells:
        c0 = _cob(l, al, co) if use_b else co
        nn = math.sqrt(_n2(l, al, c0))
        kap = {0: math.sqrt(1 / (4 * math.pi)), 1: math.sqrt(3 / (4 * math.pi))}.get(l, math.sqrt(5 / (4 * math.pi)))
        c = c0 / nn * kap
        ctr = tuple(atomsB[at])
        for m in range(n_ao(l, sph)):
            aos.append(Ao(ctr, l, m, not sph, al, c))
    nao = len(aos)
    orbs: List[Orb] = []
    k = im + 1
    ene = occ = 0.0
    coef = None
    beta = False
    while k < len(L):
        line = L[k].strip()
        low = line.lower()
        if low.startswith("sym"):
            if coef is not None and not beta:
                orbs.append(Orb(ene, occ, coef))
            coef, beta = np.zeros(nao), False
        elif low.startswith("ene"):
            ene = _d(line.split("=")[1])
        elif low.startswith("spin"):
            beta = line.split("=")[1].strip().lower().startswith("beta")
        elif low.startswith("occup"):
            occ = _d(line.split("=")[1])
        else:
            p = _SPLIT.split(line)
            if len(p) >= 2 and coef is not None and p[0].isdigit():
                try:
                    i, v = int(p[0]), _d(p[1])
                except ValueError:
                    i, v = 0, 0.0
                if 1 <= i <= nao:
                    coef[i - 1] = v
        k += 1
    if coef is not None and not beta:
        orbs.append(Orb(ene, occ, coef))
    if not orbs or not aos:
        return None
    return MolDen(aos, orbs, np.array(atomsA), els)


def ao_values(a: Ao, X: np.ndarray, Y: np.ndarray, Z: np.ndarray) -> np.ndarray:
    """Valeur de l'AO sur des points (bohr)."""
    dx, dy, dz = X - a.c[0], Y - a.c[1], Z - a.c[2]
    r2 = dx * dx + dy * dy + dz * dz
    rad = np.zeros_like(r2)
    for al, co in zip(a.al, a.co):
        rad += co * np.exp(-al * r2)
    rad = np.where(r2 > 150.0, 0.0, rad)
    s3 = math.sqrt(3.0)
    if a.l == 0:
        ang = 1.0
    elif a.l == 1:
        ang = (dx, dy, dz)[a.m] if a.m < 3 else 0.0
    elif a.l == 2:
        if a.cart:
            ang = (dx * dx, dy * dy, dz * dz, dx * dy, dx * dz, dy * dz)[a.m]
        else:
            ang = ((3 * dz * dz - r2) / 2, s3 * dx * dz, s3 * dy * dz, (s3 / 2) * (dx * dx - dy * dy), s3 * dx * dy)[a.m]
    else:
        return np.zeros_like(r2)
    return rad * ang


def homo_index(md: MolDen) -> int:
    idx = [i for i, o in enumerate(md.orbs) if o.occ > 0.5]
    return idx[-1] if idx else 0


def field(md: MolDen, oi: int, density: bool = False, margin: float = 3.5, target: int = 0, hmin: float = 0.3,
          cap: int = 420_000):
    """Orbitale (ou densité) sur une grille. Renvoie (v[nx,ny,nz] float32, origine Å, pas Å).

    `hmin` est le pas visé (finesse de la surface) et `cap` le nombre maximal de points de grille : sur une grosse
    molécule, c'est le pas qui s'élargit, pour que le temps de calcul reste borné.
    """
    orb = md.orbs[oi]
    mn, mx = md.atoms.min(axis=0) - margin, md.atoms.max(axis=0) + margin
    vol = float(np.prod(mx - mn))
    # `hmin` est le pas DEMANDÉ : c'est lui qui décide de la finesse, et le plafond de points ne sert qu'à borner
    # le temps de calcul sur une grosse molécule. Auparavant un nombre de points visé l'emportait toujours, et les
    # trois réglages de finesse donnaient en pratique la même surface.
    # Le BUDGET DE POINTS accompagne la finesse demandée : c'est le même réglage de qualité qui fixe les
    # deux. Il était figé à 420 000 points quelle que soit la qualité choisie, si bien que « fin » (pas de
    # 0,06 Å) retombait sur le même pas que « normal » — mesuré sur CO₂ : 0,103 Å dans les deux cas. Le
    # réglage existait, s'affichait, et ne changeait rien.
    budget = int(target) if target else int(cap)
    h = hmin
    if vol / (h ** 3) > budget:                            # trop de points : on élargit le pas
        h = (vol / budget) ** (1 / 3)
    nx, ny, nz = (int((mx[k] - mn[k]) / h) + 1 for k in range(3))
    gx = (mn[0] + np.arange(nx) * h) / BOHR
    gy = (mn[1] + np.arange(ny) * h) / BOHR
    gz = (mn[2] + np.arange(nz) * h) / BOHR
    X, Y, Z = np.meshgrid(gx, gy, gz, indexing="ij")
    v = np.zeros(X.shape)
    for i, a in enumerate(md.aos):
        if abs(orb.c[i]) > 1e-4:
            v += orb.c[i] * ao_values(a, X, Y, Z)
    if density:
        v = v * v
    return v.astype(np.float32), mn, h


_TET = [(0, 5, 1, 6), (0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6)]
_CORNER = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]


def isosurface(v: np.ndarray, origin: np.ndarray, h: float, iso: float, sign: float = 1.0):
    """Surface sign·v = iso : triangles (T,3,3) ET normales par sommet (T,3,3), en coordonnées Å.

    Deux choix expliquent l'aspect et la vitesse :

    * **Tout est vectorisé.** L'ancienne version parcourait les cellules de la grille une par une en Python ; sur
      une grille fine cela demandait des dizaines de secondes et faisait ramer la rotation. Ici on sélectionne
      d'abord les seules cellules traversées par la surface, puis on traite les 6 tétraèdres × 14 configurations
      par opérations numpy : environ 80 passes, quelle que soit la taille de la grille.
    * **Les normales viennent du gradient du champ, pas des facettes.** Une normale par facette donne l'aspect
      « petits carrés » : chaque triangle a sa propre teinte. En interpolant le gradient de la fonction d'onde aux
      sommets, l'éclairage devient continu d'un triangle à l'autre — c'est ce qui donne la surface lisse des
      logiciels de chimie quantique. La normale sortante est −∇(sign·v), puisque l'intérieur du lobe est la région
      où sign·v dépasse l'isovaleur.
    """
    f = (sign * np.asarray(v, dtype=np.float32)) - np.float32(iso)
    nx, ny, nz = f.shape
    if min(nx, ny, nz) < 2:
        return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3, 3), np.float32)
    s = f >= 0
    cnt = np.zeros((nx - 1, ny - 1, nz - 1), dtype=np.int8)
    for dx, dy, dz in _CORNER:
        cnt += s[dx:nx - 1 + dx, dy:ny - 1 + dy, dz:nz - 1 + dz]
    act = np.argwhere((cnt > 0) & (cnt < 8)).astype(np.int32)
    if len(act) == 0:
        return np.zeros((0, 3, 3), np.float32), np.zeros((0, 3, 3), np.float32)
    ci, cj, ck = act[:, 0], act[:, 1], act[:, 2]
    FV = np.stack([f[ci + dx, cj + dy, ck + dz] for dx, dy, dz in _CORNER], axis=1)          # (M,8)
    G = np.gradient(f)                                                                        # 3 × (nx,ny,nz)
    GV = np.stack([np.stack([G[0][ci + dx, cj + dy, ck + dz],
                             G[1][ci + dx, cj + dy, ck + dz],
                             G[2][ci + dx, cj + dy, ck + dz]], axis=1)
                   for dx, dy, dz in _CORNER], axis=1)                                        # (M,8,3)
    base = (np.asarray(origin, np.float32) + h * act.astype(np.float32))                      # (M,3)
    CORN = np.asarray(_CORNER, np.float32) * np.float32(h)                                    # (8,3)
    tris, nors = [], []

    def edge(a, b, sel):
        fa, fb = FV[sel, a], FV[sel, b]
        den = fa - fb
        tt = np.where(np.abs(den) < 1e-12, 0.5, fa / np.where(np.abs(den) < 1e-12, 1.0, den))
        tt = np.clip(tt, 0.0, 1.0)[:, None]
        pa, pb = base[sel] + CORN[a], base[sel] + CORN[b]
        ga, gb = GV[sel, a], GV[sel, b]
        return pa + tt * (pb - pa), ga + tt * (gb - ga)

    for tet in _TET:
        St = FV[:, list(tet)] >= 0
        code = St[:, 0].astype(np.int8) | (St[:, 1] << 1) | (St[:, 2] << 2) | (St[:, 3] << 3)
        for c in range(1, 15):
            sel = np.flatnonzero(code == c)
            if len(sel) == 0:
                continue
            ins = [tet[q] for q in range(4) if (c >> q) & 1]
            outs = [tet[q] for q in range(4) if not ((c >> q) & 1)]
            if len(ins) == 1:
                a = ins[0]
                ps, gs = zip(*(edge(a, b, sel) for b in outs))
                tris.append(np.stack(ps, axis=1))
                nors.append(np.stack(gs, axis=1))
            elif len(ins) == 3:
                b = outs[0]
                ps, gs = zip(*(edge(b, a, sel) for a in ins))
                tris.append(np.stack(ps, axis=1))
                nors.append(np.stack(gs, axis=1))
            else:
                p1, g1 = edge(ins[0], outs[0], sel)
                p2, g2 = edge(ins[0], outs[1], sel)
                p3, g3 = edge(ins[1], outs[1], sel)
                p4, g4 = edge(ins[1], outs[0], sel)
                tris.append(np.stack([p1, p2, p3], axis=1))
                nors.append(np.stack([g1, g2, g3], axis=1))
                tris.append(np.stack([p1, p3, p4], axis=1))
                nors.append(np.stack([g1, g3, g4], axis=1))
    T = np.concatenate(tris, axis=0).astype(np.float32)
    N = -np.concatenate(nors, axis=0).astype(np.float32)                 # sortante = −∇f
    ln = np.linalg.norm(N, axis=2, keepdims=True)
    N = N / np.maximum(ln, 1e-12)
    # ------------------------------------------------------------------ enroulement cohérent
    # Les marching tetrahedra émettent leurs sommets dans l'ordre où les arêtes sont coupées, qui dépend de la
    # configuration du tétraèdre : mesuré sur une sphère analytique, 45 % des facettes se retrouvaient enroulées
    # à l'envers. Le rendu élimine les faces arrière d'après l'orientation à l'écran ; il jetait donc au hasard
    # presque une facette sur deux, ce qui PERCE la surface de trous — c'est ce qu'on voyait, et aucun lissage
    # n'y changeait rien. On retourne ici chaque facette dont la normale géométrique s'oppose à la normale
    # physique (−∇f), de sorte que toute la surface tourne dans le même sens.
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    flip = (fn * N.mean(axis=1)).sum(axis=1) < 0.0
    if flip.any():
        T[flip] = T[flip][:, ::-1]
        N[flip] = N[flip][:, ::-1]
    return T, N


def surface(v: np.ndarray, origin: np.ndarray, h: float, iso: float, sign: float = 1.0) -> np.ndarray:
    """Triangles seuls (compatibilité) : voir `isosurface` pour les normales."""
    return isosurface(v, origin, h, iso, sign)[0]


def build_mesh(md: MolDen, oi: int, density: bool = False, quality: str = "normal"):
    """Renvoie [(triangles, signe)] — forme historique, conservée pour les appels existants."""
    return [(m["tris"], m["sign"]) for m in build_lobes(md, oi, density, quality)]


# Pas de grille visé, et plafond de points pour borner le temps sur une grosse molécule.
# MESURÉ sur CO2 : à 0,20 Å le champ se calcule en 0,02 s et la surface en 0,01 s — autant dire que la
# finesse ne coûtait rien, alors que les arêtes des triangles se voyaient à l'œil nu. Les pas ont donc été
# resserrés d'un facteur deux : une arête de 0,05 Å à l'écran est sous le pixel, et la surface paraît
# lisse comme dans les visualiseurs du domaine.
QUALITY = {"rapide": (0.18, 600_000), "normal": (0.10, 3_000_000), "fin": (0.06, 9_000_000)}


def smooth_field(v: np.ndarray, passes: int = 1) -> np.ndarray:
    """Lissage léger du champ avant extraction de la surface.

    Deux triangles voisins reçoivent des normales calculées sur des arêtes différentes ; là où la fonction d'onde
    varie vite d'une maille à l'autre, cela laisse une arête visible — l'« aspect polygone » qui subsistait malgré
    l'ombrage continu. Une moyenne sur les premiers voisins supprime ces variations à l'échelle de la maille, qui
    ne sont pas de l'information physique mais de la discrétisation. La surface elle-même bouge de bien moins que
    le pas de grille : vérifié sur une sphère analytique (écart de rayon inférieur à 0,01 Å).
    """
    out = v
    for _ in range(max(0, passes)):
        a = out
        s = a.copy()
        s[1:] += a[:-1]
        s[:-1] += a[1:]
        s[:, 1:] += a[:, :-1]
        s[:, :-1] += a[:, 1:]
        s[:, :, 1:] += a[:, :, :-1]
        s[:, :, :-1] += a[:, :, 1:]
        out = (s / 7.0).astype(np.float32)
    return out


def build_lobes(md: MolDen, oi: int, density: bool = False, quality: str = "normal"):
    """Lobes + et − d'une orbitale (ou lobe unique d'une densité), avec normales lissées.

    `quality` fixe le pas de grille : « rapide » pour tourner la molécule sans ralentissement sur une grosse
    structure, « fin » pour une figure. Le nombre de points est plafonné afin qu'une grande molécule ne fasse pas
    exploser le temps de calcul : le pas est agrandi plutôt que de laisser la grille grossir sans limite.
    """
    hmin, cap = QUALITY.get(quality, QUALITY["normal"])
    v, org, h = field(md, oi, density, hmin=hmin, cap=cap)
    v = smooth_field(v, 1)
    mx = float(np.abs(v).max())
    if mx < 1e-9:
        return []
    iso = 0.12 * mx if density else min(0.03, 0.4 * mx)
    out = []
    for sign in ((1,) if density else (1, -1)):
        tris, nors = isosurface(v, org, h, iso, float(sign))
        if len(tris):
            out.append({"tris": tris, "normals": nors, "sign": sign})
    return out
