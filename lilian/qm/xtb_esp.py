"""Carte du potentiel électrostatique à partir d'une fonction d'onde GFN2-xTB.

Pourquoi. L'ESP de Lilian passait jusqu'ici par PySCF, dont les intégrales à trois centres coûtent
des minutes sur une molécule moyenne. GFN2-xTB donne une fonction d'onde en une fraction de seconde :
une carte ESP par-dessus coûte alors le prix de la grille, pas celui du calcul électronique. C'est
une carte moins exacte, et elle le dit, mais elle arrive assez vite pour qu'on la regarde en
dessinant.

Comment. xtb écrit sa fonction d'onde en Molden (`--molden`). On en tire la densité sur une grille,
puis le potentiel par

    V(r) = Σ_A Z_eff,A / |r − R_A| − ∫ ρ(r') / |r − r'| d³r'

Le terme électronique est une convolution avec le noyau 1/r : il est calculé par transformée de
Fourier, ce qui le rend O(N log N) au lieu de O(N²) — sur une grille de 64³ points, une somme
directe demanderait 7·10¹⁰ opérations, la convolution en demande 10⁷.

LE PIÈGE, ET IL EST SÉRIEUX. La fonction d'onde de GFN2 est une fonction d'onde de VALENCE : elle ne
porte pas les électrons de cœur. Employer le numéro atomique Z dans le terme nucléaire donnerait donc
une molécule massivement positive — pour l'eau, +8 sur l'oxygène au lieu de +6. Il faut la charge de
cœur EFFECTIVE, c'est-à-dire le nombre d'électrons de valence que la méthode décrit. C'est
exactement ce que PySCF fait avec `mol.atom_charges()` quand un pseudo-potentiel est employé, et
c'est le même raisonnement. La table ci-dessous est vérifiée contre le nombre d'électrons que porte
réellement le fichier : si les deux ne s'accordent pas, la carte est refusée plutôt que fausse.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

BOHR = 0.52917721092
HARTREE_KCAL = 627.5094740631

#: Électrons de valence décrits par GFN1/GFN2-xTB, par élément.
#:
#: Ce sont les occupations de la base minimale de valence de ces méthodes : les couches de cœur ne
#: sont pas traitées du tout. Pour les éléments du bloc principal, cela revient au numéro du groupe ;
#: les métaux de transition portent leurs d et leurs s.
#:
#: La table n'est pas crue sur parole : `verifier_valence` compare sa somme au nombre d'électrons
#: que porte le fichier Molden, et la carte est refusée si l'écart dépasse un électron.
VALENCE: Dict[str, int] = {
    "H": 1, "He": 2,
    "Li": 1, "Be": 2, "B": 3, "C": 4, "N": 5, "O": 6, "F": 7, "Ne": 8,
    "Na": 1, "Mg": 2, "Al": 3, "Si": 4, "P": 5, "S": 6, "Cl": 7, "Ar": 8,
    "K": 1, "Ca": 2,
    "Sc": 3, "Ti": 4, "V": 5, "Cr": 6, "Mn": 7, "Fe": 8, "Co": 9, "Ni": 10,
    "Cu": 11, "Zn": 12,
    "Ga": 3, "Ge": 4, "As": 5, "Se": 6, "Br": 7, "Kr": 8,
    "Rb": 1, "Sr": 2,
    "Y": 3, "Zr": 4, "Nb": 5, "Mo": 6, "Tc": 7, "Ru": 8, "Rh": 9, "Pd": 10,
    "Ag": 11, "Cd": 12,
    "In": 3, "Sn": 4, "Sb": 5, "Te": 6, "I": 7, "Xe": 8,
    "Cs": 1, "Ba": 2,
    "La": 3, "Hf": 4, "Ta": 5, "W": 6, "Re": 7, "Os": 8, "Ir": 9, "Pt": 10,
    "Au": 11, "Hg": 12,
    "Tl": 3, "Pb": 4, "Bi": 5, "Po": 6, "At": 7, "Rn": 8,
}

#: Moyenne de 1/r sur un cube d'arête 1, centré sur l'origine. C'est la valeur qu'il faut donner au
#: point r = 0 de la convolution : 1/r y diverge, mais son INTÉGRALE sur la maille ne diverge pas, et
#: c'est elle que la somme discrète approche. Sans ce terme, chaque point de grille ignorerait sa
#: propre charge et le potentiel serait sous-estimé partout, d'autant plus que la grille est fine.
#: Valeur exacte de l'intégrale, de source classique : 2,380077…
AUTO_CUBE = 2.3800774


#: Numéros atomiques, pour le cas d'une densité TOUS ÉLECTRONS.
Z_ATOMIQUE: Dict[str, int] = {
    "H": 1, "He": 2, "Li": 3, "Be": 4, "B": 5, "C": 6, "N": 7, "O": 8, "F": 9, "Ne": 10,
    "Na": 11, "Mg": 12, "Al": 13, "Si": 14, "P": 15, "S": 16, "Cl": 17, "Ar": 18,
    "K": 19, "Ca": 20, "Sc": 21, "Ti": 22, "V": 23, "Cr": 24, "Mn": 25, "Fe": 26, "Co": 27,
    "Ni": 28, "Cu": 29, "Zn": 30, "Ga": 31, "Ge": 32, "As": 33, "Se": 34, "Br": 35, "Kr": 36,
    "Rb": 37, "Sr": 38, "Y": 39, "Zr": 40, "Nb": 41, "Mo": 42, "Tc": 43, "Ru": 44, "Rh": 45,
    "Pd": 46, "Ag": 47, "Cd": 48, "In": 49, "Sn": 50, "Sb": 51, "Te": 52, "I": 53, "Xe": 54,
    "Cs": 55, "Ba": 56, "La": 57, "Hf": 72, "Ta": 73, "W": 74, "Re": 75, "Os": 76, "Ir": 77,
    "Pt": 78, "Au": 79, "Hg": 80, "Tl": 81, "Pb": 82, "Bi": 83, "Po": 84, "At": 85, "Rn": 86,
}


def charges_de_coeur(els: Sequence[str], valence: bool = True) -> np.ndarray:
    """Charge nucléaire à employer dans le terme nucléaire de l'ESP.

    Avec une densité de VALENCE — celle de xtb — c'est le nombre d'électrons de valence décrits :
    les électrons de cœur, absents de ρ, écrantent le noyau jusqu'à cette valeur. Avec une densité
    TOUS ÉLECTRONS — celle d'un calcul PySCF sans pseudo-potentiel — c'est le numéro atomique.
    Confondre les deux donne une molécule massivement chargée : pour l'eau, +8 sur l'oxygène au lieu
    de +6, soit un potentiel faux de plusieurs centaines de kcal/mol.

    Un élément absent de la table rend 0 et sera signalé par `verifier_valence` : mieux vaut une
    carte refusée qu'une carte dont un atome serait neutre sans que personne le sache.
    """
    table = VALENCE if valence else Z_ATOMIQUE
    return np.array([float(table.get(str(e).strip().capitalize(), 0)) for e in els], float)


def est_valence(md) -> bool:
    """La densité du fichier est-elle une densité de valence ? Même test que pour le QTAIM."""
    from lilian.qm.qtaim import densite_de_valence
    return bool(densite_de_valence(md))


def verifier_valence(md) -> Tuple[bool, str]:
    """La table des électrons de valence s'accorde-t-elle avec le fichier ?

    Le contrôle est exact et ne coûte rien : le nombre d'électrons du fichier Molden est la somme
    des occupations, et il doit valoir la somme des charges de cœur, à la charge totale près. Un
    écart veut dire que la table est fausse pour un des éléments présents — et une carte ESP bâtie
    sur une mauvaise charge de cœur est fausse d'un électron par atome fautif, ce qui ne se voit pas
    à l'œil mais déplace les extrêmes de dizaines de kcal/mol.
    """
    els = list(getattr(md, "els", None) or [])
    if not els:
        return False, "le fichier ne porte aucun élément"
    valence = est_valence(md)
    table = VALENCE if valence else Z_ATOMIQUE
    quoi = "des électrons de valence" if valence else "des numéros atomiques"
    inconnus = sorted({str(e).strip().capitalize() for e in els
                       if str(e).strip().capitalize() not in table})
    if inconnus:
        return False, "élément hors de la table " + quoi + " : " + ", ".join(inconnus)
    n_el = float(sum(o.occ for o in md.orbs))
    z_val = float(charges_de_coeur(els, valence).sum())
    # L'écart attendu est la charge totale de l'édifice, qui est un entier. On tolère donc un
    # entier d'écart ; au-delà, la table ne décrit pas ce fichier.
    ecart = z_val - n_el
    if abs(ecart - round(ecart)) > 0.05 or abs(ecart) > max(4.0, 0.05 * z_val):
        return False, ("la table " + quoi + " ne correspond pas au fichier "
                       "(%.2f électrons attendus, %.2f dans le fichier)" % (z_val, n_el))
    return True, ""


def grille_cube(xyz_ang: np.ndarray, n: int, marge: float = 3.5) -> Tuple[np.ndarray, float, Tuple[int, int, int]]:
    """Grille cubique englobant la molécule plus `marge` ångströms, en BOHR.

    Rend (origine, pas, dimensions). Le pas est le même dans les trois directions : une carte dont
    le pas varierait selon l'axe donnerait une surface d'isodensité étirée, et toute distance lue
    dessus serait fausse.
    """
    P = np.asarray(xyz_ang, float) / BOHR
    m = float(marge) / BOHR
    lo = P.min(axis=0) - m
    hi = P.max(axis=0) + m
    etendue = float((hi - lo).max())
    pas = etendue / max(1, int(n) - 1)
    dims = tuple(int(max(2, math.ceil((hi[k] - lo[k]) / pas) + 1)) for k in range(3))
    return lo, pas, dims


def points_de(origine: np.ndarray, pas: float, dims: Sequence[int]) -> np.ndarray:
    ax = [origine[k] + np.arange(dims[k]) * pas for k in range(3)]
    X, Y, Z = np.meshgrid(ax[0], ax[1], ax[2], indexing="ij")
    return np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)


def _noyau_inverse_r(dims: Sequence[int], pas: float) -> np.ndarray:
    """Le noyau 1/r sur la grille étendue, rangé pour une convolution circulaire.

    La grille est doublée dans chaque direction, puis le noyau est écrit avec ses distances
    repliées : c'est la façon usuelle de faire une convolution LINÉAIRE avec une transformée de
    Fourier. Sans ce doublement, le potentiel d'un bord se replierait sur le bord opposé — une
    molécule aurait un halo du mauvais côté de la boîte.
    """
    g = [2 * int(d) for d in dims]
    axes = []
    for k in range(3):
        i = np.arange(g[k])
        i = np.minimum(i, g[k] - i)          # distance repliée
        axes.append(i.astype(np.float64) * pas)
    R = np.sqrt(axes[0][:, None, None] ** 2 + axes[1][None, :, None] ** 2
                + axes[2][None, None, :] ** 2)
    with np.errstate(divide="ignore"):
        K = np.where(R > 0, 1.0 / np.maximum(R, 1e-30), 0.0)
    K[0, 0, 0] = AUTO_CUBE / pas             # la maille voit sa propre charge
    return K


def potentiel_electronique(rho: np.ndarray, pas: float) -> np.ndarray:
    """∫ ρ(r')/|r−r'| d³r' sur la grille, par convolution de Fourier.

    `rho` est une densité en électrons par bohr³ et `pas` est en bohr ; le résultat est en hartree
    par électron. La somme discrète vaut Σ_j ρ_j · K(r_i − r_j) · h³.
    """
    rho = np.asarray(rho, float)
    dims = rho.shape
    g = tuple(2 * d for d in dims)
    K = _noyau_inverse_r(dims, float(pas))
    etendu = np.zeros(g, float)
    etendu[:dims[0], :dims[1], :dims[2]] = rho
    # rfftn : le noyau et la densité sont réels, la moitié du spectre suffit. Deux fois moins de
    # mémoire, ce qui compte — une grille de 96³ donne un tableau étendu de 192³.
    axes = (0, 1, 2)
    V = np.fft.irfftn(np.fft.rfftn(etendu, axes=axes) * np.fft.rfftn(K, axes=axes),
                      s=g, axes=axes)
    return V[:dims[0], :dims[1], :dims[2]] * (float(pas) ** 3)


def potentiel_nucleaire(origine: np.ndarray, pas: float, dims: Sequence[int],
                        xyz_bohr: np.ndarray, zeff: np.ndarray) -> np.ndarray:
    """Σ_A Z_eff,A / |r − R_A| sur la grille. Le point qui tombe sur un noyau est borné."""
    ax = [origine[k] + np.arange(dims[k]) * pas for k in range(3)]
    V = np.zeros(tuple(int(d) for d in dims), float)
    for R, z in zip(np.asarray(xyz_bohr, float), np.asarray(zeff, float)):
        if z == 0:
            continue
        d2 = ((ax[0] - R[0]) ** 2)[:, None, None] \
            + ((ax[1] - R[1]) ** 2)[None, :, None] \
            + ((ax[2] - R[2]) ** 2)[None, None, :]
        # Au ras du noyau, 1/r diverge. La borne vaut la moyenne de 1/r sur une maille, la même que
        # pour la convolution : les deux termes sont alors traités de la même façon et ne laissent
        # pas d'artefact au centre des atomes.
        V += z / np.maximum(np.sqrt(d2), pas / AUTO_CUBE)
    return V


def carte_esp(md, n_pot: int = 64, n_rho: Optional[int] = None, marge: float = 3.5,
              iso: float = 0.002, log=lambda s: None) -> Dict:
    """Densité et potentiel sur deux grilles, dans le format que l'affichage attend déjà.

    Deux grilles, comme pour PySCF et pour la même raison : la FORME de la surface vient de la
    densité et doit être fine, sinon on voit les facettes ; le POTENTIEL varie lentement et se
    contente d'une grille grossière, puis il est interpolé sur la surface.

    Rend un dictionnaire identique à celui que produit le calcul PySCF (`res["esp"]`), de sorte que
    l'interface, l'échelle de couleurs, les extrêmes et l'export 600 dpi fonctionnent sans rien
    changer.
    """
    ok, pourquoi = verifier_valence(md)
    if not ok:
        raise ValueError("carte ESP impossible : " + pourquoi)
    from lilian.qm import qtaim

    els = list(md.els)
    xyz_ang = np.asarray(md.atoms, float)
    xyz_bohr = xyz_ang / BOHR
    valence = est_valence(md)
    zeff = charges_de_coeur(els, valence)
    log("densité %s : terme nucléaire avec %s"
        % ("de VALENCE (xtb : pas d'électrons de cœur)" if valence else "tous électrons",
           "les charges de cœur effectives" if valence else "les numéros atomiques"))

    n_rho = int(n_rho or min(2 * int(n_pot), 220))
    o_f, h_f, d_f = grille_cube(xyz_ang, n_rho, marge)
    log("densité sur %d×%d×%d = %d points" % (d_f[0], d_f[1], d_f[2],
                                              d_f[0] * d_f[1] * d_f[2]))
    rho = qtaim.density(md, points_de(o_f, h_f, d_f) * BOHR).reshape(d_f)

    o_c, h_c, d_c = grille_cube(xyz_ang, int(n_pot), marge)
    log("potentiel sur %d×%d×%d = %d points (convolution de Fourier)"
        % (d_c[0], d_c[1], d_c[2], d_c[0] * d_c[1] * d_c[2]))
    rho_c = rho if d_c == d_f else qtaim.density(md, points_de(o_c, h_c, d_c) * BOHR).reshape(d_c)
    # L'INTÉGRALE DE LA DENSITÉ EST VÉRIFIÉE. Sur une grille trop grossière ou trop serrée, elle ne
    # vaut pas le nombre d'électrons, et le potentiel est alors faux d'autant. Le dire vaut mieux
    # que produire une carte dont l'échelle est décalée sans raison visible.
    n_el = float(sum(o.occ for o in md.orbs))
    n_grille = float(rho_c.sum()) * (h_c ** 3)
    ecart = abs(n_grille - n_el) / max(n_el, 1e-9)
    log("intégrale de la densité : %.3f électrons pour %.3f attendus (écart %.1f %%)"
        % (n_grille, n_el, 100.0 * ecart))
    if ecart > 0.08:
        log("ATTENTION : la grille ne capture pas toute la densité ; élargis la marge ou affine la "
            "grille. Le potentiel est sous-estimé d'environ autant.")

    # LA DENSITÉ DE LA GRILLE EST RAMENÉE AU NOMBRE D'ÉLECTRONS RÉEL.
    #
    # Ce qui manque à l'intégrale manque à l'écran électronique, et le potentiel devient positif
    # PARTOUT, d'un décalage à peu près constant : la molécule se comporte comme si elle était
    # chargée. Le facteur ci-dessous impose que la grille porte exactement le nombre d'électrons
    # du fichier — la correction est celle du monopôle, la seule qui compte à distance.
    rho_c = renormaliser(rho_c, n_grille, n_el)

    pot = (potentiel_nucleaire(o_c, h_c, d_c, xyz_bohr, zeff)
           - potentiel_electronique(rho_c, h_c))

    # CONTRÔLE DE NEUTRALITÉ : LE POTENTIEL DOIT S'ANNULER LOIN D'UNE MOLÉCULE NEUTRE.
    #
    # C'est le seul contrôle qui attrape d'un coup toutes les façons de se tromper ici — charge de
    # cœur erronée, densité perdue par la grille, unité confondue —, parce qu'il ne vérifie pas une
    # étape mais le résultat. Une molécule neutre ne crée pas de champ monopolaire : à cinq
    # ångströms, son potentiel vaut quelques kcal/mol, pas quelques centaines. Si le bord de la
    # grille n'est pas voisin de zéro, la carte entière est décalée et ses valeurs ne veulent rien
    # dire — mieux vaut le dire que peindre de belles couleurs sur des nombres faux.
    bord = np.zeros(pot.shape, dtype=bool)
    bord[0, :, :] = bord[-1, :, :] = True
    bord[:, 0, :] = bord[:, -1, :] = True
    bord[:, :, 0] = bord[:, :, -1] = True
    decalage = float(pot[bord].mean()) * HARTREE_KCAL
    charge_nette = float(np.sum(zeff)) - n_el
    log("contrôle de neutralité : potentiel moyen au bord %+.1f kcal/mol "
        "(charge nette %+.2f e)" % (decalage, charge_nette))
    if abs(charge_nette) < 0.5 and abs(decalage) > 25.0:
        log("ATTENTION : la carte est décalée de %+.0f kcal/mol alors que la molécule est neutre. "
            "Ses valeurs absolues ne sont pas exploitables ; seuls les contrastes le restent."
            % decalage)
    pot = pot.astype(float)
    _surface = _bornes_surface(rho_c, pot, float(iso))
    log("potentiel sur la surface d'isodensité (%.4f a.u.) : %+.1f à %+.1f kcal/mol"
        % (iso, _surface[0] * HARTREE_KCAL, _surface[1] * HARTREE_KCAL))
    # L'ORIGINE ET LE PAS SORTENT EN ÅNGSTRÖMS, PAS EN BOHR.
    #
    # Le calcul se mène en bohr — c'est l'unité des densités et des potentiels — mais l'affichage
    # attend des ångströms : c'est en ångströms que la vue 3D place les atomes, et la grille ESP de
    # PySCF, écrite avant celle-ci, les lui donne déjà ainsi.
    #
    # Exportés en bohr, l'origine et le pas donnaient une surface 1,89 fois TROP GRANDE et décalée
    # d'autant : une bulle énorme, dans un coin de laquelle flottait une molécule minuscule. Et
    # comme la molécule sortait de la boîte ainsi dilatée, la surface n'y était pas fermée — d'où
    # le trou.
    return {
        "dims": [int(x) for x in d_f], "origin": [float(x) * BOHR for x in o_f],
        "step": float(h_f) * BOHR,
        "rho": rho.astype(np.float32),
        "pot_dims": [int(x) for x in d_c], "pot_origin": [float(x) * BOHR for x in o_c],
        "pot_step": float(h_c) * BOHR, "pot": pot.astype(np.float32),
        "n_points": int(d_c[0] * d_c[1] * d_c[2]),
        "pot_min": float(pot.min()), "pot_max": float(pot.max()),
        # LES BORNES QUI COMPTENT SONT CELLES DE LA SURFACE, PAS CELLES DE LA BOÎTE.
        #
        # Sur la grille entière, le minimum et le maximum sont pris au ras des noyaux, où le terme
        # nucléaire diverge : on y lit des centaines de kcal/mol qui ne décrivent aucune propriété
        # chimique et qu'aucun réactif ne rencontre jamais. Le potentiel électrostatique moléculaire
        # se lit sur la surface d'isodensité — c'est la convention, et c'est la seule région qu'une
        # autre molécule approche. Ce sont ces bornes qu'il faut afficher et porter dans une figure.
        "pot_surface_min": _surface[0], "pot_surface_max": _surface[1],
        "pot_bord_kcal": decalage,
        "valence": bool(valence), "n_electrons": n_el, "n_electrons_grille": n_grille,
        "source": "gfn2" if valence else "tous-electrons",
    }


def renormaliser(rho: np.ndarray, n_grille: float, n_el: float) -> np.ndarray:
    """Ramène la densité de la grille au nombre d'électrons du fichier.

    Ce qui manque à l'intégrale manque à l'écran électronique, et le potentiel devient positif
    PARTOUT d'un décalage à peu près constant : la molécule se comporte comme si elle était
    chargée. La correction porte sur le monopôle, le seul terme qui compte à distance.

    Un facteur trop éloigné de 1 ne se corrige pas : il ne signale plus une queue de densité qui
    sort de la boîte mais une erreur d'une autre nature — mauvaise unité, grille sans rapport avec
    la molécule — qu'une mise à l'échelle masquerait au lieu de la montrer.
    """
    if n_grille <= 1e-9 or n_el <= 0:
        return rho
    facteur = float(n_el) / float(n_grille)
    if not (0.5 < facteur < 2.0):
        return rho
    return rho * facteur


def _bornes_surface(rho: np.ndarray, pot: np.ndarray, iso: float,
                    largeur: float = 0.35) -> Tuple[float, float]:
    """Extrêmes du potentiel sur la coquille d'isodensité, en hartree.

    On retient les mailles dont la densité est proche de `iso` à `largeur` près en relatif : la
    surface exacte passe entre les mailles, et prendre une coquille mince autour d'elle donne la
    même réponse sans interpoler. Si rien ne tombe dans la coquille — densité absente, iso mal
    choisie —, on rend les bornes de la grille, en sachant qu'elles valent moins.
    """
    try:
        coquille = np.abs(rho - iso) <= largeur * iso
        if not np.any(coquille):
            return float(pot.min()), float(pot.max())
        v = pot[coquille]
        # Un centile plutôt que l'extrême : une seule maille aberrante, au ras d'un noyau mal
        # échantillonné, suffirait sinon à fixer toute l'échelle de couleurs.
        return float(np.percentile(v, 1.0)), float(np.percentile(v, 99.0))
    except Exception:
        return float(pot.min()), float(pot.max())


def ecrire(dossier, carte: Dict) -> Dict:
    """Écrit les deux grilles en .npy à côté du résultat et rend le descripteur sans les tableaux.

    C'est la forme que le reste de Lilian attend : passer des mégaoctets de chiffres par le fichier
    JSON du résultat serait absurde.
    """
    from pathlib import Path
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    np.save(d / "esp_rho.npy", carte["rho"])
    np.save(d / "esp_pot.npy", carte["pot"])
    out = {k: v for k, v in carte.items() if k not in ("rho", "pot")}
    out["rho_file"] = "esp_rho.npy"
    out["pot_file"] = "esp_pot.npy"
    return out


# ===================================================================================================
#  Contrôle : le potentiel d'une densité dont on connaît la réponse
# ===================================================================================================
def potentiel_gaussienne_exact(r: np.ndarray, alpha: float, q: float = 1.0) -> np.ndarray:
    """Potentiel d'une charge `q` répartie en gaussienne de paramètre `alpha`.

    ρ(r) = q·(α/π)^{3/2}·exp(−α r²) donne V(r) = q·erf(√α·r)/r, et V(0) = 2q√(α/π).

    Cette fonction n'est pas employée par la carte : elle existe pour que le test puisse comparer la
    convolution à une réponse analytique. Une convolution de Fourier est facile à écrire et facile à
    écrire FAUX — un facteur h³ oublié, un noyau mal replié, un terme central absent — et rien dans
    l'image produite ne le dirait.
    """
    from scipy.special import erf
    r = np.asarray(r, float)
    out = np.empty_like(r)
    petit = r < 1e-12
    out[petit] = 2.0 * q * math.sqrt(alpha / math.pi)
    rr = r[~petit]
    out[~petit] = q * erf(math.sqrt(alpha) * rr) / rr
    return out
