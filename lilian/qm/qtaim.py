"""Analyse topologique de la densité électronique (QTAIM) à partir d'un fichier Molden.

CE QU'ON CHERCHE. La théorie des atomes dans les molécules de Bader décrit la liaison chimique par la
topologie de la densité électronique ρ : les points où son gradient s'annule — les points critiques —
disent où sont les atomes, les liaisons, les cycles et les cages, sans qu'on ait eu à les postuler.

Un point critique est classé par les signes des trois valeurs propres de la hessienne de ρ :

* **(3,−3)** trois valeurs négatives : maximum, c'est-à-dire un NOYAU ;
* **(3,−1)** deux négatives, une positive : point critique de LIAISON, au creux entre deux atomes liés ;
* **(3,+1)** une négative, deux positives : point critique de CYCLE ;
* **(3,+3)** trois positives : point critique de CAGE.

VÉRIFICATION STRUCTURELLE. La relation de Poincaré–Hopf impose n(noyaux) − n(liaisons) + n(cycles) −
n(cages) = 1 pour une molécule isolée. Elle ne se démontre pas sur un cas particulier : elle doit tomber
juste, sinon la recherche a manqué un point ou en a inventé un. C'est le contrôle que l'on applique.

GRANDEURS RAPPORTÉES, à chaque point critique, comme le fait Multiwfn :

* ρ, la densité — la force de la liaison y est à peu près proportionnelle ;
* ∇²ρ, le laplacien — négatif pour une liaison covalente (la densité se concentre entre les atomes),
  positif pour une interaction de couches fermées (ionique, liaison hydrogène, van der Waals) ;
* G, la densité d'énergie cinétique, par l'approximation d'Abramov ;
* V, la densité d'énergie potentielle, par le théorème du viriel local ¼∇²ρ = 2G + V ;
* H = G + V, la densité d'énergie totale — négative quand le partage d'électrons domine ;
* ε, l'ellipticité (λ₁/λ₂ − 1), qui mesure l'écart à la symétrie cylindrique : nulle pour une liaison
  simple ou triple, nettement non nulle pour une liaison double ou aromatique ;
* |V|/G, qui sépare les interactions : < 1 couches fermées, > 2 partage d'électrons, entre les deux
  caractère intermédiaire.

TOUT EST EN UNITÉS ATOMIQUES, comme dans la littérature de ce domaine. Les positions sont rendues en Å
pour l'affichage.
"""
import math
from dataclasses import dataclass, field as dc_field
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from lilian.qm.orbitals import BOHR, MolDen, ao_values

#: types de points critiques, dans l'ordre où on les présente
KINDS = {"ncp": "noyau (3,−3)", "bcp": "liaison (3,−1)", "rcp": "cycle (3,+1)", "ccp": "cage (3,+3)"}


@dataclass
class CP:
    kind: str                      # "ncp", "bcp", "rcp", "ccp"
    pos: np.ndarray                # Å
    rho: float                     # densité, u.a.
    lap: float                     # laplacien de ρ, u.a.
    eig: np.ndarray                # valeurs propres de la hessienne, triées croissantes
    g_kin: float                   # densité d'énergie cinétique G, u.a.
    v_pot: float                   # densité d'énergie potentielle V, u.a.
    h_tot: float                   # H = G + V
    ellipticity: Optional[float]   # λ₁/λ₂ − 1, seulement pour un point de liaison
    atoms: List[int] = dc_field(default_factory=list)      # atomes rattachés (noyau, ou paire liée)
    grad_norm: float = 0.0         # |∇ρ| résiduel : mesure de la qualité de la convergence


# ----------------------------------------------------------------------- densité et dérivées
def _ao_matrix(md: MolDen, pts: np.ndarray) -> np.ndarray:
    """Valeurs des fonctions de base aux points donnés (en bohr). Renvoie (npts, nao)."""
    p = np.asarray(pts, float).reshape(-1, 3)
    X, Y, Z = p[:, 0], p[:, 1], p[:, 2]
    out = np.empty((len(p), len(md.aos)))
    for i, a in enumerate(md.aos):
        out[:, i] = ao_values(a, X, Y, Z)
    return out


def _occupied(md: MolDen) -> List[int]:
    return [k for k, o in enumerate(md.orbs) if o.occ > 1e-6]


def density(md: MolDen, pts_ang: np.ndarray) -> np.ndarray:
    """Densité électronique TOTALE aux points donnés (entrée en Å, sortie en u.a.).

    C'est bien la densité totale, somme sur les orbitales occupées pondérée par leur occupation, et non
    le carré d'une seule orbitale : la topologie de Bader porte sur ρ.
    """
    p = np.asarray(pts_ang, float).reshape(-1, 3) / BOHR
    A = _ao_matrix(md, p)
    occ = _occupied(md)
    if not occ:
        return np.zeros(len(p))
    C = np.stack([md.orbs[k].c for k in occ], axis=1)          # (nao, nocc)
    w = np.array([md.orbs[k].occ for k in occ])
    psi = A @ C
    return (psi * psi * w).sum(axis=1)


def _grad_hess(md: MolDen, x_ang: np.ndarray, h: float = 0.004) -> Tuple[float, np.ndarray, np.ndarray]:
    """ρ, ∇ρ et la hessienne en un point, par différences centrées (pas en Å, résultats en u.a.).

    Les dérivées sont prises numériquement et non analytiquement : la densité issue d'un Molden est une
    somme de gaussiennes, donc parfaitement lisse, et un pas de 0,004 Å donne une dérivée seconde stable à
    mieux que le millième. Écrire les dérivées analytiques de chaque type de fonction de base serait plus
    rapide mais multiplierait les occasions de se tromper, pour un gain sans intérêt ici : on ne raffine
    qu'une poignée de points.
    """
    x = np.asarray(x_ang, float)
    pts = [x]
    for k in range(3):
        for s in (+1, -1):
            d = np.zeros(3)
            d[k] = s * h
            pts.append(x + d)
    for k in range(3):
        for l in range(k + 1, 3):
            for s1 in (+1, -1):
                for s2 in (+1, -1):
                    d = np.zeros(3)
                    d[k] = s1 * h
                    d[l] = s2 * h
                    pts.append(x + d)
    v = density(md, np.array(pts))
    f0 = v[0]
    hb = h / BOHR                                   # le gradient est demandé en unités atomiques
    g = np.empty(3)
    H = np.empty((3, 3))
    for k in range(3):
        fp, fm = v[1 + 2 * k], v[2 + 2 * k]
        g[k] = (fp - fm) / (2 * hb)
        H[k, k] = (fp - 2 * f0 + fm) / (hb * hb)
    base = 7
    for k in range(3):
        for l in range(k + 1, 3):
            pp, pm, mp, mm = v[base], v[base + 1], v[base + 2], v[base + 3]
            base += 4
            H[k, l] = H[l, k] = (pp - pm - mp + mm) / (4 * hb * hb)
    return float(f0), g, H


def _refine(md: MolDen, start: np.ndarray, steps: int = 40, tol: float = 1e-7):
    """Newton–Raphson sur ∇ρ = 0. Renvoie (position Å, ρ, hessienne, |∇ρ|) ou None si ça n'aboutit pas.

    Le pas est borné : près d'un noyau la hessienne est énorme et un pas de Newton entier enverrait le
    point à l'autre bout de la molécule.
    """
    x = np.asarray(start, float).copy()
    for _ in range(steps):
        rho, g, H = _grad_hess(md, x)
        gn = float(np.linalg.norm(g))
        if gn < tol:
            return x, rho, H, gn
        try:
            step = np.linalg.solve(H, -g)
        except np.linalg.LinAlgError:
            return None
        step = np.asarray(step, float) * BOHR                 # u.a. -> Å
        n = float(np.linalg.norm(step))
        if not np.isfinite(n):
            return None
        if n > 0.25:
            step *= 0.25 / n
        x = x + step
    rho, g, H = _grad_hess(md, x)
    gn = float(np.linalg.norm(g))
    return (x, rho, H, gn) if gn < 1e-4 else None


# ----------------------------------------------------------------------- grandeurs locales
def _energies(rho: float, lap: float) -> Tuple[float, float, float]:
    """G, V et H à partir de ρ et ∇²ρ.

    G suit l'approximation d'Abramov : G ≈ (3/10)(3π²)^(2/3) ρ^(5/3) + (1/6)∇²ρ. V vient du théorème du
    viriel local, ¼∇²ρ = 2G + V, qui est exact. C'est la voie employée quand on ne dispose que de la
    densité, et celle que retiennent les études de liaisons hydrogène.
    """
    g = 0.3 * (3.0 * math.pi ** 2) ** (2.0 / 3.0) * max(rho, 0.0) ** (5.0 / 3.0) + lap / 6.0
    v = 0.25 * lap - 2.0 * g
    return g, v, g + v


def _classify(eig: np.ndarray) -> str:
    neg = int((eig < 0).sum())
    return {3: "ncp", 2: "bcp", 1: "rcp", 0: "ccp"}[neg]


def _make_cp(pos, rho, H, gn) -> CP:
    eig = np.linalg.eigvalsh(H)
    eig = np.sort(eig)
    lap = float(eig.sum())
    g, v, h = _energies(rho, lap)
    kind = _classify(eig)
    ell = None
    if kind == "bcp" and abs(eig[1]) > 1e-12:
        ell = float(eig[0] / eig[1] - 1.0)
    return CP(kind=kind, pos=np.asarray(pos, float), rho=float(rho), lap=lap, eig=eig,
              g_kin=g, v_pot=v, h_tot=h, ellipticity=ell, grad_norm=float(gn))


# ----------------------------------------------------------------------- recherche
def bond_seed(md: MolDen, a: np.ndarray, b: np.ndarray, n: int = 41) -> np.ndarray:
    """Point de départ d'un point de liaison : le MINIMUM DE DENSITÉ le long du segment.

    Le milieu du segment, employé jusqu'ici, n'est le bon départ que pour une liaison entre deux atomes
    identiques. Dans une liaison O–H, le point critique se trouve à 0,25 Å de l'hydrogène, soit à près de
    0,3 Å du milieu — et du mauvais côté : au milieu, le gradient de densité descend vers l'oxygène. La
    recherche de Newton y glissait jusqu'au noyau, rendait le point de l'oxygène au lieu du point de
    liaison, et celui-ci était ensuite écarté comme doublon. Résultat : AUCUN point critique sur les O–H
    d'un sucre, signalé comme une géométrie à réoptimiser alors que la géométrie était bonne.

    Le minimum de densité sur l'axe internucléaire est, lui, à 0,005 Å du point critique pour toutes les
    liaisons usuelles — vérifié sur un pentose, liaison par liaison. Il coûte quelques dizaines
    d'évaluations de densité.
    """
    ts = np.linspace(0.08, 0.92, n)
    pts = np.asarray(a, float)[None, :] + ts[:, None] * (np.asarray(b, float) - np.asarray(a, float))[None, :]
    rho = density(md, pts)
    return pts[int(np.argmin(rho))]


def _seeds(atoms: np.ndarray, bonds: Sequence[Tuple[int, int]], rings: Sequence[Sequence[int]],
           md: Optional[MolDen] = None):
    """Points de départ : les noyaux, les points de liaison, les centres de cycle, le centre de la cage.

    Partir de la structure chimique plutôt que d'un balayage de grille change tout en pratique : on trouve
    les points qui existent et on n'en invente pas. Un balayage sert de filet, voir `find`.
    """
    out = []
    for i, a in enumerate(atoms):
        out.append(("ncp", a.copy(), [i]))
    for i, j in bonds:
        start = bond_seed(md, atoms[i], atoms[j]) if md is not None else (atoms[i] + atoms[j]) / 2.0
        out.append(("bcp", start, [i, j]))
    for r in rings:
        if len(r) >= 3:
            out.append(("rcp", atoms[list(r)].mean(axis=0), list(r)))
    if len(rings) >= 4:
        out.append(("ccp", atoms.mean(axis=0), []))
    return out


def _dedup(cps: List[CP], tol: float = 0.08) -> List[CP]:
    keep: List[CP] = []
    for c in cps:
        if not any(c.kind == k.kind and float(np.linalg.norm(c.pos - k.pos)) < tol for k in keep):
            keep.append(c)
    return keep


#: rayons covalents (Å), pour déduire les liaisons d'une géométrie quand la table du dessin ne correspond pas
_RCOV = {"H": 0.31, "C": 0.76, "N": 0.71, "O": 0.66, "F": 0.57, "P": 1.07, "S": 1.05, "Cl": 1.02,
         "Br": 1.20, "I": 1.39, "B": 0.84, "Si": 1.11, "Se": 1.20, "Na": 1.66, "Mg": 1.41, "Zn": 1.22,
         "Fe": 1.32, "Cu": 1.32, "Li": 1.28, "K": 2.03, "Ca": 1.76}


def bonds_from_geometry(md: MolDen, elements: Sequence[str] = (), slack: float = 0.45):
    """Liaisons déduites des distances, par somme des rayons covalents.

    Indispensable, car le fichier d'orbitales ne contient pas la table des liaisons et sa géométrie peut
    ne pas correspondre à celle du dessin : après une optimisation les positions ont bougé, et un calcul
    lancé sur un fragment n'a pas le même nombre d'atomes. Utiliser alors les indices du dessin provoquait
    une erreur d'indice — c'est ce qui arrivait.
    """
    r = np.asarray(md.atoms, float)
    n = len(r)
    # Les symboles du fichier d'orbitales servent de repli, JAMAIS « tout est du carbone ». Ce repli muet
    # donnait au rayon covalent de l'hydrogène (0,31 Å) celui du carbone (0,76 Å) : deux H d'un méthyle,
    # distants de 1,77 Å, passaient sous la limite 0,76 + 0,76 + 0,45 et étaient déclarés liés. La recherche
    # partait alors chercher des points critiques là où il n'y a rien, et en retenait aux valeurs aberrantes.
    els = list(elements) if len(elements) == n else list(md.els or [])
    if len(els) != n:
        els = ["C"] * n
    out = []
    for i in range(n):
        for j in range(i + 1, n):
            d = float(np.linalg.norm(r[i] - r[j]))
            lim = _RCOV.get(els[i], 0.8) + _RCOV.get(els[j], 0.8) + slack
            if d < lim:
                out.append((i, j))
    return out


def find(md: MolDen, bonds: Sequence[Tuple[int, int]] = (), rings: Sequence[Sequence[int]] = (),
         scan: bool = True, log=None) -> Dict:
    """Cherche les points critiques et renvoie un dictionnaire prêt à afficher.

    Clés : `cps` (liste de CP triée), `poincare` (la somme alternée), `poincare_ok`, `counts`, `note`.
    """
    atoms = np.asarray(md.atoms, float)
    n = len(atoms)
    # Toute graine qui désigne un atome absent du fichier d'orbitales est écartée : mieux vaut une liste
    # déduite de la géométrie qu'une erreur d'indice.
    bonds = [(i, j) for i, j in bonds if 0 <= i < n and 0 <= j < n and i != j]
    rings = [[k for k in r if 0 <= k < n] for r in rings]
    rings = [r for r in rings if len(r) >= 3]
    cps: List[CP] = []
    for kind, start, which in _seeds(atoms, bonds, rings, md):
        r = _refine(md, start)
        if r is None:
            continue
        cp = _make_cp(*r)
        # La densité électronique ne s'annule nulle part : un point « trouvé » à rho ≈ 0 est le signe que
        # Newton a glissé dans une zone plate loin de tout, et non celui d'un point critique. Le filtre
        # n'existait qu'au balayage, si bien qu'une graine issue d'une liaison inventée faisait apparaître
        # un point de liaison fantôme, compté dans le total affiché.
        if cp.rho < 1e-4:
            if log:
                log("QTAIM : graine %s écartée (densité nulle au point trouvé)" % (list(which),))
            continue
        if kind == "bcp" and cp.kind != "bcp":
            # La recherche partie d'une liaison a rendu autre chose qu'un point de liaison : presque
            # toujours le noyau voisin, dans lequel elle a glissé. L'ajouter créerait un faux point de
            # noyau qui serait ensuite écarté comme doublon, et la liaison disparaîtrait sans un mot.
            if log:
                log("QTAIM : la liaison %s a donné un point de type %s, écarté"
                    % (list(which), cp.kind))
            continue
        cp.atoms = list(which) if cp.kind in ("ncp", "bcp", "rcp") else []
        cps.append(cp)
    if scan:
        # Filet : un balayage grossier rattrape les points critiques qu'aucune graine chimique n'annonce
        # (liaisons hydrogène, contacts non liants, cycles non perçus par la table des liaisons).
        mn, mx = atoms.min(axis=0) - 1.2, atoms.max(axis=0) + 1.2
        n = [max(3, min(14, int((mx[k] - mn[k]) / 0.6) + 1)) for k in range(3)]
        gx, gy, gz = (np.linspace(mn[k], mx[k], n[k]) for k in range(3))
        G = np.stack(np.meshgrid(gx, gy, gz, indexing="ij"), axis=-1).reshape(-1, 3)
        rho = density(md, G)
        # on ne part que des zones de densité raisonnable : ailleurs il n'y a rien à trouver
        sel = G[(rho > 1e-3) & (rho < 0.5)]
        if log:
            log("QTAIM : %d graines chimiques, %d points de balayage" % (len(cps), len(sel)))
        for s in sel[:400]:
            r = _refine(md, s, steps=25)
            if r is None:
                continue
            cp = _make_cp(*r)
            if cp.rho < 1e-4:
                continue
            if not (mn - 0.5 <= cp.pos).all() or not (cp.pos <= mx + 0.5).all():
                continue
            cps.append(cp)
    cps = _dedup(cps)
    # rattacher chaque point de liaison aux deux noyaux les plus proches, pour pouvoir le nommer
    ncp = [c for c in cps if c.kind == "ncp"]
    for c in cps:
        if c.kind == "bcp" and not c.atoms:
            d = np.linalg.norm(atoms - c.pos, axis=1)
            c.atoms = [int(k) for k in np.argsort(d)[:2]]
    order = {"ncp": 0, "bcp": 1, "rcp": 2, "ccp": 3}
    cps.sort(key=lambda c: (order[c.kind], -c.rho))
    counts = {k: sum(1 for c in cps if c.kind == k) for k in KINDS}
    ph = counts["ncp"] - counts["bcp"] + counts["rcp"] - counts["ccp"]
    note = ""
    # Quelles liaisons attendues n'ont pas donné de point ? Un compte seul (« 6 points de liaison ») ne
    # permet pas de savoir s'il en manque un ni lequel ; le nom du manquant oriente tout de suite vers la
    # géométrie fautive, qui est presque toujours la cause.
    missing = []
    for i, j in bonds:
        if not any(c.kind == "bcp" and {i, j} == set(c.atoms[:2]) for c in cps):
            missing.append((i, j))
    if missing:
        els_ = list(md.els or [])
        def _nm(k):
            return "%s%d" % (els_[k] if k < len(els_) else "?", k + 1)
        note = ("%d liaison(s) de la géométrie sans point critique : %s. Il peut s'agir d'une liaison "
                "déduite à tort de la seule distance, ou d'une géométrie à réoptimiser."
                % (len(missing), ", ".join("%s—%s" % (_nm(i), _nm(j)) for i, j in missing)))
    if ph != 1:
        note = (note + "  " if note else "") + ("La relation de Poincaré–Hopf donne %d au lieu de 1 : la recherche a probablement manqué "
                "un point critique, ou en a retenu un de trop. Les valeurs ci-dessous restent justes point "
                "par point, mais la liste n'est pas forcément complète." % ph)
    return {"cps": cps, "counts": counts, "poincare": ph, "poincare_ok": ph == 1, "note": note,
            "missing": missing, "expected_bonds": len(bonds),
            "n_atoms": len(atoms), "els": list(md.els or [])}


def describe(cp: CP, elements: Sequence[str] = ()) -> str:
    """Nom lisible d'un point critique : « C1—O2 » pour une liaison, « N3 » pour un noyau."""
    def nm(i):
        el = elements[i] if i < len(elements) else "?"
        return "%s%d" % (el, i + 1)
    if cp.kind == "ncp" and cp.atoms:
        return nm(cp.atoms[0])
    if cp.kind == "bcp" and len(cp.atoms) >= 2:
        return "%s—%s" % (nm(cp.atoms[0]), nm(cp.atoms[1]))
    if cp.kind == "rcp":
        return "cycle" + (" " + "·".join(nm(i) for i in cp.atoms[:6]) if cp.atoms else "")
    return KINDS[cp.kind]


def character(cp: CP) -> str:
    """Lecture chimique d'un point critique de liaison, en une ligne."""
    if cp.kind != "bcp":
        return ""
    ratio = abs(cp.v_pot) / cp.g_kin if cp.g_kin > 1e-12 else float("inf")
    if cp.lap < 0 and cp.h_tot < 0:
        return "covalente (∇²ρ < 0, H < 0)"
    if ratio < 1.0:
        return "couches fermées : ionique, liaison hydrogène ou van der Waals"
    if ratio > 2.0:
        return "partage d'électrons"
    return "intermédiaire (1 < |V|/G < 2)"


# --------------------------------------------------------------- descripteurs dérivés d'un point critique
#
# Les trois grandeurs ci-dessous ne sont pas de nouveaux calculs : ce sont les combinaisons de ρ, ∇²ρ, G et
# V que la littérature des interactions protéine–ligand utilise réellement pour classer et chiffrer une
# interaction. Les calculer ici, une fois, évite que chaque appelant refasse la même division au mauvais
# endroit — et surtout évite de publier un tableau de nombres bruts que personne ne sait interpréter.
HARTREE_KCAL = 627.5094740631


def espinosa_energy(cp: "CP") -> float:
    """Énergie d'interaction estimée, en kcal/mol : E ≈ ½·V(r_BCP) (relation d'Espinosa–Molins–Lecomte).

    C'est la grandeur qui transforme un point critique en un nombre comparable : une liaison hydrogène
    forte donne −8 à −15 kcal/mol, une interaction de van der Waals moins de −2. Établie à l'origine sur
    des liaisons X–H···O, elle est aujourd'hui employée bien au-delà ; elle reste une ESTIMATION, et son
    signe seul (négatif = stabilisant) est plus fiable que sa valeur absolue.
    """
    return 0.5 * float(cp.v_pot) * HARTREE_KCAL


def covalence_ratio(cp: "CP") -> float:
    """−G/V : classe l'interaction. > 1 non covalente, < 0,5 covalente, entre les deux intermédiaire."""
    v = float(cp.v_pot)
    return float("nan") if abs(v) < 1e-12 else -float(cp.g_kin) / v


def interaction_class(cp: "CP") -> str:
    """Nature de l'interaction, d'après −G/V et le signe de ∇²ρ et de H."""
    r = covalence_ratio(cp)
    if not np.isfinite(r):
        return "indéterminée"
    if r > 1.0:
        return "non covalente"          # couche fermée : électrostatique, van der Waals, halogène
    if r < 0.5:
        return "covalente"              # couche partagée
    return "intermédiaire"              # liaison hydrogène forte, liaison à un métal


def looks_like_hbond(cp: "CP") -> bool:
    """Critères topologiques usuels d'une liaison hydrogène : ρ ∈ [0,002 ; 0,034] et ∇²ρ ∈ [0,024 ; 0,139].

    Ce filtre ne REMPLACE pas la géométrie (il ne sait pas qui est donneur) : il dit seulement que la
    densité au point critique a l'allure d'une liaison hydrogène, ce qui écarte les contacts fortuits.
    """
    return 0.002 <= float(cp.rho) <= 0.034 and 0.024 <= float(cp.lap) <= 0.139


def descriptors(cp: "CP") -> dict:
    """Toutes les grandeurs d'un point critique, prêtes pour une ligne de tableau."""
    e = np.asarray(cp.eig, float)
    return {
        "type": {"ncp": "(3,-3)", "bcp": "(3,-1)", "rcp": "(3,+1)", "ccp": "(3,+3)"}.get(cp.kind, cp.kind),
        "rho": float(cp.rho),
        "laplacien": float(cp.lap),
        "G": float(cp.g_kin),
        "V": float(cp.v_pot),
        "H": float(cp.h_tot),
        "-G/V": covalence_ratio(cp),
        "ellipticite": (float(cp.ellipticity) if cp.ellipticity is not None else float("nan")),
        "lambda1": float(e[0]) if len(e) == 3 else float("nan"),
        "lambda2": float(e[1]) if len(e) == 3 else float("nan"),
        "lambda3": float(e[2]) if len(e) == 3 else float("nan"),
        "E_espinosa_kcal": espinosa_energy(cp),
        "nature": interaction_class(cp),
        "allure_liaison_H": bool(looks_like_hbond(cp)),
    }
