"""Rastérisation logicielle des surfaces (orbitales, densités, Fukui) avec dégradé continu par sommet.

Pourquoi ce module existe : QPainter ne sait remplir un triangle que d'une couleur unie. Une surface faite de
milliers de facettes peintes chacune d'un ton différent se voit comme un assemblage de polygones, quel que soit le
soin mis à l'éclairage — c'est le défaut que montrait la version précédente.

La version mobile de Lilian passe par `Canvas.drawVertices(TRIANGLES, …)` : une **couleur par sommet**, interpolée
à l'intérieur de chaque triangle. On reproduit exactement ce rendu ici, en calculant nous-mêmes les pixels :

* éclairage identique à la version mobile — lumière (−0,35 ; 0,45 ; 0,82), intensité = 0,38 + 0,62·max(0, n·L),
  avec les normales interpolées du gradient de la fonction d'onde ;
* couleur interpolée par coordonnées barycentriques, donc continue d'un triangle au suivant ;
* **tampon de profondeur** par pixel : plus de tri approximatif par facette, les intersections sont exactes ;
* tout est vectorisé par numpy, les triangles étant regroupés par taille de boîte englobante.

Le résultat est une image RGBA que l'appelant superpose à la scène. Le moteur 3D (atomes, liaisons, outils) n'est
pas touché : seules les surfaces passent par ici.
"""
from typing import Dict, List, Optional, Sequence

import numpy as np

LIGHT = np.array([-0.35, 0.45, 0.82])        # même direction que la version mobile
AMBIENT, DIFFUSE = 0.38, 0.62                # intensité = AMBIENT + DIFFUSE · max(0, n·L)
# Paliers rapprochés : un triangle de 5 px rastérisé dans une tuile de 8 px gaspille les deux tiers
# des pixels calculés. Avec ces paliers, le gaspillage reste sous 40 %.
BUCKETS = (2, 3, 4, 6, 8, 11, 16, 22, 32, 45, 64, 91, 128, 181, 256)


def shade(normals_cam: np.ndarray) -> np.ndarray:
    """Intensité par sommet à partir des normales exprimées dans le repère de la caméra.

    ÉCLAIRAGE À DEUX FACES, comme le nuanceur de la carte graphique, qui retourne la normale quand elle
    pointe à l'opposé de l'observateur. Une surface d'isodensité est fermée : pour chaque point visible il
    y a aussi la paroi du fond, orientée en sens inverse. Sans ce retournement, ces facettes du fond
    recevaient `max(0, n·L)` = 0, donc l'ambiante seule, et ressortaient sombres — or le lobe est
    translucide, si bien qu'elles se voyaient À TRAVERS la paroi de devant. Comme la paroi du fond est
    découpée en triangles par la décomposition tétraédrique, cela dessinait un treillis régulier de
    losanges sur toute la surface : exactement l'« aspect triangle » qu'on croyait venir d'un maillage
    trop grossier, et qu'aucune grille plus fine n'aurait fait disparaître.
    """
    lam = np.abs(np.asarray(normals_cam) @ LIGHT)
    return (AMBIENT + DIFFUSE * np.clip(lam, 0.0, 1.0)).astype(np.float32)


def carte_d_occultation(occulteurs, w: int, h: int) -> Optional[np.ndarray]:
    """Profondeur de la surface des boules, pixel par pixel. Plus grand = plus près.

    POURQUOI ELLE MANQUAIT. Les surfaces sont rastérisées dans une image à part, puis posées sur la
    molécule déjà peinte : les deux ne partagent aucune profondeur, et un lobe se dessinait donc
    par-dessus un atome situé DEVANT lui. Le chemin de la carte graphique recevait les atomes comme
    occulteurs depuis longtemps ; le chemin du processeur, lui, ne les a jamais reçus — et c'est
    celui qu'emploie toute machine sans carte dédiée. Un commentaire affirmait pourtant qu'il
    partageait « un seul tampon de profondeur ». C'était faux, et cette phrase a sans doute
    découragé d'aller y voir.

    `occulteurs` : (N, 5) — x écran, y écran, rayon en pixels, profondeur du CENTRE, rayon dans le
    repère de la molécule. On reconstruit la demi-sphère avant, car un disque plat posé à la
    profondeur du centre laisse passer tout ce qui traverse la moitié avant de la boule : l'atome
    paraît alors transparent au lieu d'être opaque.
    """
    if occulteurs is None or len(occulteurs) == 0 or w <= 0 or h <= 0:
        return None
    occ = np.asarray(occulteurs, dtype=np.float64)
    zmax = np.full((h, w), -np.inf, dtype=np.float64)
    for sx, sy, rpx, zc, rmod in occ:
        if not np.isfinite(zc) or rpx < 0.5:
            continue
        x0, x1 = int(np.floor(sx - rpx)), int(np.ceil(sx + rpx))
        y0, y1 = int(np.floor(sy - rpx)), int(np.ceil(sy + rpx))
        x0, y0 = max(0, x0), max(0, y0)
        x1, y1 = min(w - 1, x1), min(h - 1, y1)
        if x1 < x0 or y1 < y0:
            continue
        xs = np.arange(x0, x1 + 1, dtype=np.float64) - sx
        ys = np.arange(y0, y1 + 1, dtype=np.float64) - sy
        d2 = (ys[:, None] ** 2 + xs[None, :] ** 2) / (rpx * rpx)
        dedans = d2 <= 1.0
        if not dedans.any():
            continue
        zz = zc + rmod * np.sqrt(np.maximum(0.0, 1.0 - d2))
        bloc = zmax[y0:y1 + 1, x0:x1 + 1]
        np.maximum(bloc, np.where(dedans, zz, -np.inf), out=bloc)
    return zmax if np.isfinite(zmax).any() else None


def rasterize(meshes: Sequence[Dict], w: int, h: int, occulteurs=None) -> Optional[np.ndarray]:
    """Peint les surfaces dans une image RGBA (h, w, 4) uint8. `None` s'il n'y a rien à dessiner.

    Chaque maille est un dictionnaire : `screen` (T,3,2), `depth` (T,3), `shade` (T,3), `color` (3,), `alpha`.

    `occulteurs` donne les boules des atomes : tout fragment de surface situé DERRIÈRE l'une
    d'elles est jeté, de sorte qu'un atome placé devant un lobe le cache, comme il le ferait de
    n'importe quel objet.
    """
    if w <= 0 or h <= 0:
        return None
    idx_all: List[np.ndarray] = []
    z_all: List[np.ndarray] = []
    rgb_all: List[np.ndarray] = []
    a_all: List[np.ndarray] = []
    for ms in meshes:
        S, Z, SH = ms["screen"], ms["depth"], ms["shade"]
        if len(S) == 0:
            continue
        base = np.asarray(ms["color"], dtype=np.float32)
        col = SH[:, :, None] * base[None, None, :]                      # (T,3,3) couleur par sommet
        alpha = float(ms.get("alpha", 255))
        x0 = np.floor(S[:, :, 0].min(axis=1)).astype(np.int32)
        x1 = np.ceil(S[:, :, 0].max(axis=1)).astype(np.int32)
        y0 = np.floor(S[:, :, 1].min(axis=1)).astype(np.int32)
        y1 = np.ceil(S[:, :, 1].max(axis=1)).astype(np.int32)
        keep = (x1 >= 0) & (y1 >= 0) & (x0 < w) & (y0 < h) & (x1 > x0 - 1) & (y1 > y0 - 1)
        if ms.get("cull", True):
            # Faces tournées vers l'arrière : avec un tampon de profondeur, elles sont de toute façon recouvertes
            # par les faces avant d'une surface fermée. Les écarter divise le travail par deux.
            front = ms.get("front")
            if front is not None:
                keep = keep & front
        if not keep.any():
            continue
        x0, x1, y0, y1 = np.clip(x0, 0, w - 1), np.clip(x1, 0, w - 1), np.clip(y0, 0, h - 1), np.clip(y1, 0, h - 1)
        bw, bh = (x1 - x0 + 1), (y1 - y0 + 1)
        # Tuiles RECTANGULAIRES : un triangle long et plat (30 × 3 pixels) tenait dans une tuile carrée de 31 × 31,
        # soit dix fois trop de pixels calculés. On classe la largeur et la hauteur séparément.
        wb = _buckets(bw)
        hb = _buckets(bh)
        for cw in sorted(set(wb[keep].tolist())):
            for ch in sorted(set(hb[keep & (wb == cw)].tolist())):
                sel = np.flatnonzero(keep & (wb == cw) & (hb == ch))
                if len(sel) == 0:
                    continue
                _tile(sel, cw, ch, S, Z, col, x0, y0, w, h, idx_all, z_all, rgb_all, a_all, alpha)
    if not idx_all:
        return None
    idx = np.concatenate(idx_all)
    z = np.concatenate(z_all)
    rgb = np.concatenate(rgb_all)
    av = np.concatenate(a_all)
    # ---- LES ATOMES CACHENT CE QU'ILS ONT DERRIÈRE EUX.
    carte = carte_d_occultation(occulteurs, w, h)
    if carte is not None and len(idx):
        plat = carte.reshape(-1)
        devant = plat[idx]
        # `+ 1e-6` : une surface qui AFFLEURE la boule — un lobe tangent — ne doit pas clignoter
        # selon l'arrondi. On ne jette que ce qui est franchement derrière.
        garde = ~(np.isfinite(devant) & (z < devant - 1e-6))
        if not garde.all():
            idx, z, rgb, av = idx[garde], z[garde], rgb[garde], av[garde]
        if len(idx) == 0:
            return None
    # Tampon de profondeur : pour chaque pixel on garde le fragment le plus proche. Le tri lexicographique sur
    # deux tableaux séparés revenait à deux passes de tri ; on fabrique ici une CLÉ ENTIÈRE UNIQUE qui range
    # d'abord par pixel, puis par profondeur décroissante, et une seule passe suffit. La profondeur est
    # quantifiée sur 20 bits, soit un million de niveaux sur l'étendue de la scène : très au-delà de ce qu'un
    # écran peut montrer, donc l'image est identique.
    if len(z):
        zmin = float(z.min())
        zspan = float(z.max()) - zmin
        q = ((z - zmin) * (1_048_575.0 / zspan)).astype(np.int64) if zspan > 1e-12 \
            else np.zeros(len(z), dtype=np.int64)
        key = (idx.astype(np.int64) << 20) | (1_048_575 - q)
        order = np.argsort(key, kind="stable")
        idx, rgb, av = idx[order], rgb[order], av[order]
        first = np.empty(len(idx), dtype=bool)
        first[0] = True
        np.not_equal(idx[1:], idx[:-1], out=first[1:])
        idx, rgb, av = idx[first], rgb[first], av[first]
    img = np.zeros((h * w, 4), dtype=np.uint8)
    img[idx, :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    img[idx, 3] = np.clip(av, 0, 255).astype(np.uint8)
    return img.reshape(h, w, 4)


_BUCKET_ARR = np.asarray(BUCKETS, dtype=np.int32)


def _bucket(n: int) -> int:
    for s in BUCKETS:
        if n <= s:
            return s
    return int(n)


def _buckets(n: np.ndarray) -> np.ndarray:
    """Taille de tuile de chaque triangle, d'un coup. La version par élément coûtait un appel Python PAR
    TRIANGLE — plus de dix mille par image, soit, à elle seule, une part mesurable du temps de rendu."""
    k = np.searchsorted(_BUCKET_ARR, n, side="left")
    out = np.where(k < len(_BUCKET_ARR), _BUCKET_ARR[np.minimum(k, len(_BUCKET_ARR) - 1)], n)
    return out.astype(np.int32)


def _tile(sel, cw, ch, S, Z, col, x0, y0, w, h, idx_all, z_all, rgb_all, a_all, alpha):
    """Rastérise un paquet de triangles de boîte comparable, sur une tuile cw × ch."""
    cw, ch = max(1, int(cw)), max(1, int(ch))
    gx, gy = np.meshgrid(np.arange(cw, dtype=np.float32), np.arange(ch, dtype=np.float32), indexing="xy")
    px = x0[sel][:, None, None] + gx[None]                               # (N,s,s)
    py = y0[sel][:, None, None] + gy[None]
    v = S[sel].astype(np.float32)                                        # (N,3,2)
    ax0, ay0 = v[:, 0, 0][:, None, None], v[:, 0, 1][:, None, None]
    bx0, by0 = v[:, 1, 0][:, None, None], v[:, 1, 1][:, None, None]
    cx0, cy0 = v[:, 2, 0][:, None, None], v[:, 2, 1][:, None, None]
    area = (bx0 - ax0) * (cy0 - ay0) - (by0 - ay0) * (cx0 - ax0)
    sgn = np.where(area >= 0, 1.0, -1.0)
    area = np.abs(area)
    pxc, pyc = px + 0.5, py + 0.5
    w0 = ((bx0 - pxc) * (cy0 - pyc) - (by0 - pyc) * (cx0 - pxc)) * sgn
    w1 = ((cx0 - pxc) * (ay0 - pyc) - (cy0 - pyc) * (ax0 - pxc)) * sgn
    w2 = ((ax0 - pxc) * (by0 - pyc) - (ay0 - pyc) * (bx0 - pxc)) * sgn
    inside = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (area > 1e-9) & (px >= 0) & (py >= 0) & (px < w) & (py < h)
    if not inside.any():
        return
    inv = 1.0 / np.where(area > 1e-9, area, 1.0)
    # ---- LA PROFONDEUR ET LA COULEUR NE SONT CALCULÉES QUE POUR LES PIXELS RETENUS.
    #
    # Elles l'étaient pour toute la tuile, puis les pixels extérieurs étaient jetés. Un triangle n'occupe
    # jamais plus de la moitié de sa boîte englobante, et souvent bien moins quand il est oblique : la
    # couleur, qui est le plus gros tableau (trois canaux par pixel de tuile), était donc calculée au
    # moins deux fois pour rien. On applique le masque AVANT l'interpolation, ce qui ramène le travail au
    # nombre de pixels réellement peints.
    m = inside
    npix = int(m.sum())
    if npix == 0:
        return
    tri = np.broadcast_to(np.arange(len(sel), dtype=np.int32)[:, None, None], m.shape)[m]
    l0m = (w0 * inv)[m].astype(np.float32)
    l1m = (w1 * inv)[m].astype(np.float32)
    l2m = (w2 * inv)[m].astype(np.float32)
    zt = Z[sel]
    ct = col[sel]
    zz = l0m * zt[tri, 0] + l1m * zt[tri, 1] + l2m * zt[tri, 2]
    cc = (l0m[:, None] * ct[tri, 0] + l1m[:, None] * ct[tri, 1] + l2m[:, None] * ct[tri, 2])
    idx_all.append((py[m].astype(np.int64) * w + px[m].astype(np.int64)))
    z_all.append(zz.astype(np.float32))
    rgb_all.append(cc)
    a_all.append(np.full(npix, alpha, dtype=np.float32))
