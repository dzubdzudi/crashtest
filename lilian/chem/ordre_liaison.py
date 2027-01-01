# -*- coding: utf-8 -*-
"""Déduire l'ordre des liaisons d'une géométrie 3D seule.

POURQUOI UN MODULE, ET POURQUOI IL A FALLU TROIS ESSAIS
=======================================================
Quand on anime un scan de réaction, la table des liaisons du fichier de départ ne décrit plus
ce qu'on regarde : des liaisons se forment, d'autres se rompent, et leur ORDRE change. Il faut
donc le relire sur la géométrie.

Les deux premières versions comparaient la longueur mesurée à la somme des rayons covalents et
coupaient à deux rapports fixes, calibrés sur le couple C–C : en deçà de 0,822 un triple, en
deçà de 0,941 un double, au-delà un simple. C'est faux pour deux raisons, et les deux ont été
rapportées depuis l'usage.

1. UN RAPPORT UNIQUE NE VAUT PAS POUR TOUS LES COUPLES. Le seuil « triple » à 0,822 place la
   frontière du couple C–O à 0,822 × 1,42 = 1,167 Å. Or le dioxyde de carbone a ses deux C=O à
   1,16 Å : à la fin d'une combustion ou d'une décarboxylation, le logiciel dessinait donc deux
   TRIPLES liaisons sur un carbone, soit une valence de six. Le rapport longueur/rayons n'est
   pas constant d'un couple à l'autre ; il fallait des longueurs de référence par couple.

2. LA LONGUEUR SEULE NE SUFFIT PAS. Le benzène a ses six liaisons à 1,39 Å, une valeur qui
   n'est ni celle d'un simple ni celle d'un double : la règle la plus fine du monde, appliquée
   liaison par liaison, en fera six doubles et donnera cinq liaisons à chaque carbone. Aucun
   seuil ne peut trancher, parce qu'il n'y a rien à trancher — la délocalisation est justement
   le fait que l'ordre n'est pas entier.

Ce module raisonne donc en trois temps, du plus local au plus global :

  a. une PREMIÈRE LECTURE par couple d'éléments, sur des longueurs de référence tabulées ;
  b. une détection des CYCLES AROMATIQUES, qui court-circuite la lecture locale là où elle ne
     peut pas avoir raison ;
  c. un contrôle de VALENCE qui rétrograde les liaisons les moins sûres jusqu'à ce que chaque
     atome soit chimiquement possible.

C'est le troisième temps qui rattrape le dioxyde de carbone : deux triples sur un carbone font
six, donc l'une au moins est fausse, et comme les deux sont également peu sûres elles sont
rétrogradées toutes les deux — ce qui donne O=C=O.

AVERTIR, JAMAIS INTERDIRE
-------------------------
Le contrôle de valence rétrograde ce qu'il peut, mais il ne refuse JAMAIS de rendre un
résultat, et il ne modifie pas la molécule : il décrit ce qu'il voit. Une géométrie aberrante
produit un ordre aberrant, et c'est au chercheur d'en juger — le logiciel suit.
"""
from typing import Dict, List, Optional, Sequence, Tuple

__all__ = ["ordres_des_liaisons", "longueur_de_reference", "AROMATIQUE"]

#: Ordre conventionnel d'une liaison aromatique. La valeur 4 est celle qu'emploie le reste du
#: logiciel (et MDL avant lui) ; on la reprend pour ne pas avoir deux conventions en vol.
AROMATIQUE = 4

# ----------------------------------------------------------------------------- rayons
# Rayons covalents de Pyykkö et Atsumi, en ångströms, pour les liaisons simple, double et
# triple. La longueur de référence d'une liaison est la SOMME des deux rayons de l'ordre voulu.
#
# Pourquoi ceux-là plutôt que les rayons covalents ordinaires : ce sont les seuls qui soient
# tabulés SÉPARÉMENT pour chaque ordre. Avec un rayon unique, on ne peut que poser un rapport
# et espérer qu'il vaille partout — c'est l'erreur que ce module corrige. Avec trois jeux, la
# longueur attendue d'un C=O se calcule comme celle d'un C=C, sans supposer qu'ils se
# ressemblent.
#
# Contrôle sur des molécules connues, longueur calculée contre longueur mesurée :
#   C–C 1,50 / 1,54 (éthane)      C=C 1,34 / 1,34 (éthène)     C≡C 1,20 / 1,20 (éthyne)
#   C–O 1,38 / 1,43 (méthanol)    C=O 1,24 / 1,21 (méthanal)   C≡O 1,13 / 1,13 (monoxyde)
#   C–N 1,46 / 1,47 (méthylamine) C=N 1,27 / 1,28              C≡N 1,14 / 1,16 (cyanure)
#   C–H 1,07 / 1,09               O–H 0,95 / 0,96              N–H 1,03 / 1,01
_SIMPLE: Dict[str, float] = {
    "H": 0.32, "He": 0.46, "Li": 1.33, "Be": 1.02, "B": 0.85, "C": 0.75, "N": 0.71,
    "O": 0.63, "F": 0.64, "Ne": 0.67, "Na": 1.55, "Mg": 1.39, "Al": 1.26, "Si": 1.16,
    "P": 1.11, "S": 1.03, "Cl": 0.99, "Ar": 0.96, "K": 1.96, "Ca": 1.71, "Sc": 1.48,
    "Ti": 1.36, "V": 1.34, "Cr": 1.22, "Mn": 1.19, "Fe": 1.16, "Co": 1.11, "Ni": 1.10,
    "Cu": 1.12, "Zn": 1.18, "Ga": 1.24, "Ge": 1.21, "As": 1.21, "Se": 1.16, "Br": 1.14,
    "Kr": 1.17, "Rb": 2.10, "Sr": 1.85, "Ag": 1.28, "Cd": 1.36, "In": 1.42, "Sn": 1.40,
    "Sb": 1.40, "Te": 1.36, "I": 1.33, "Xe": 1.31, "Ba": 1.96, "Pt": 1.23, "Au": 1.24,
    "Hg": 1.33, "Pb": 1.44, "Bi": 1.51,
}
_DOUBLE: Dict[str, float] = {
    "B": 0.78, "C": 0.67, "N": 0.60, "O": 0.57, "F": 0.59, "Mg": 1.34, "Al": 1.13,
    "Si": 1.07, "P": 1.02, "S": 0.94, "Cl": 0.95, "Ca": 1.47, "Ti": 1.17, "V": 1.12,
    "Cr": 1.11, "Mn": 1.05, "Fe": 1.09, "Co": 1.03, "Ni": 1.01, "Cu": 1.15, "Zn": 1.20,
    "Ga": 1.17, "Ge": 1.11, "As": 1.14, "Se": 1.07, "Br": 1.09, "Sn": 1.30, "Sb": 1.33,
    "Te": 1.28, "I": 1.29, "Pt": 1.12, "Au": 1.21, "Hg": 1.42, "Pb": 1.37, "Bi": 1.35,
}
_TRIPLE: Dict[str, float] = {
    "B": 0.73, "C": 0.60, "N": 0.54, "O": 0.53, "Al": 1.11, "Si": 1.02, "P": 0.94,
    "S": 0.95, "Cl": 0.93, "Ti": 1.08, "V": 1.06, "Cr": 1.03, "Mn": 1.03, "Fe": 1.02,
    "Co": 0.96, "Ni": 1.01, "Ga": 1.21, "Ge": 1.14, "As": 1.06, "Se": 1.07, "Br": 1.10,
    "Sn": 1.32, "Sb": 1.27, "Te": 1.21, "I": 1.25, "Pt": 1.10, "Au": 1.23, "Bi": 1.35,
}

#: Ce qu'un atome peut porter au total, en somme d'ordres. Volontairement GÉNÉREUX : le rôle de
#: cette table est d'écarter l'absurde (un carbone à six liaisons), pas d'imposer une chimie.
#: L'azote est à 4 pour admettre l'ammonium et le nitro, le soufre à 6 pour les sulfones, le
#: phosphore à 5 pour les phosphates. Un atome absent de la table n'est jamais contraint : mieux
#: vaut ne rien dire d'un métal de transition que d'en dire une sottise.
#:
#: L'OXYGÈNE EST À 3, ET NON À 2. Posé à 2, le plafond rétrogradait le monoxyde de carbone en
#: double liaison — alors que C≡O est bel et bien triple, son oxygène portant une charge
#: positive formelle. L'oxygène à trois liaisons n'est pas une curiosité : on le retrouve dans
#: tout ion oxonium et dans les oxydes de carbonyle. La table doit écarter l'impossible, pas
#: le rare ; chaque plafond abaissé d'un cran transforme des molécules justes en erreurs
#: silencieuses, et une erreur silencieuse coûte plus cher qu'une tolérance.
_VALENCE_MAX: Dict[str, int] = {
    "H": 1, "B": 4, "C": 4, "N": 4, "O": 3, "F": 1, "Si": 4, "P": 5, "S": 6, "Cl": 1,
    "Br": 1, "I": 1, "Se": 6, "Te": 6, "As": 5,
}

#: Éléments qui n'ont, en pratique, qu'une liaison simple à offrir. On ne leur propose même pas
#: un ordre supérieur : un « H=C » n'existe pas, et l'autoriser ne ferait qu'ouvrir la porte à
#: une erreur de mesure.
_TOUJOURS_SIMPLE = frozenset({"H", "He", "F", "Ne", "Ar", "Kr", "Xe", "Li", "Na", "K", "Rb"})


#: Longueurs MESURÉES, en ångströms, pour les couples de la chimie organique courante. Elles
#: priment sur la somme des rayons.
#:
#: POURQUOI UNE TABLE PAR-DESSUS LES RAYONS
#: ----------------------------------------
#: Les rayons de Pyykkö sont un ajustement global : ils rendent bien la tendance générale, et se
#: trompent sur quelques couples. Le plus net est O–O, pour lequel ils prédisent 1,26 Å là où le
#: peroxyde d'hydrogène en mesure 1,475 — deux dixièmes d'ångström d'écart, de quoi confondre
#: une liaison simple et une double. Le dioxygène, à 1,208 Å, était lu comme un O–O SIMPLE,
#: c'est-à-dire un peroxyde, ce qui est faux de bout en bout.
#:
#: Là où la mesure existe, on la prend ; ailleurs, les rayons prennent le relais. Une valeur
#: expérimentale vaut toujours mieux qu'un modèle qui l'approche, et une table de trente lignes
#: couvre à peu près toute la chimie organique.
#:
#: Sources des valeurs : géométries expérimentales de référence (éthane, éthène, éthyne,
#: méthanol, méthanal, monoxyde de carbone, méthylamine, cyanure d'hydrogène, hydrazine,
#: diazène, diazote, peroxyde d'hydrogène, dioxygène, hydroxylamine, sulfure de diméthyle).
_MESURES: Dict[Tuple[str, str], Dict[int, float]] = {
    ("C", "C"): {1: 1.535, 2: 1.339, 3: 1.203},
    ("C", "N"): {1: 1.471, 2: 1.279, 3: 1.157},
    ("C", "O"): {1: 1.427, 2: 1.215, 3: 1.128},
    ("C", "S"): {1: 1.815, 2: 1.600},
    ("C", "H"): {1: 1.090},
    ("N", "N"): {1: 1.449, 2: 1.252, 3: 1.098},
    ("N", "O"): {1: 1.400, 2: 1.210},
    ("N", "H"): {1: 1.010},
    ("O", "O"): {1: 1.475, 2: 1.208},
    ("O", "H"): {1: 0.960},
    ("S", "O"): {1: 1.570, 2: 1.430},
    ("S", "S"): {1: 2.055, 2: 1.890},
    ("S", "H"): {1: 1.340},
    ("P", "O"): {1: 1.630, 2: 1.480},
    ("P", "C"): {1: 1.840, 2: 1.660},
    ("Si", "O"): {1: 1.630, 2: 1.510},
    ("Si", "C"): {1: 1.870, 2: 1.700},
}


def _sym(e: str) -> str:
    """Normalise un symbole : « cl », « CL » et « Cl » sont le même élément."""
    e = (e or "").strip()
    return e[:1].upper() + e[1:].lower() if e else ""


_CACHE_REF: Dict[Tuple[str, str, int], Optional[float]] = {}


def longueur_de_reference(a: str, b: str, ordre: int) -> Optional[float]:
    """Longueur attendue, en ångströms, pour cette liaison à cet ordre. None si indisponible.

    Mémorisée : il n'y a qu'une poignée de couples dans une molécule, et la fonction est
    appelée une fois par liaison et par ordre, à chaque image d'animation.
    """
    cle = (a, b, int(ordre))
    if cle in _CACHE_REF:
        return _CACHE_REF[cle]
    _CACHE_REF[cle] = v = _longueur_de_reference(a, b, ordre)
    return v


def _longueur_de_reference(a: str, b: str, ordre: int) -> Optional[float]:
    ordre = int(ordre)
    sa, sb = _sym(a), _sym(b)
    mesure = _MESURES.get((sa, sb)) or _MESURES.get((sb, sa))
    if mesure is not None:
        # La table mesurée fait autorité, Y COMPRIS quand elle ne liste pas l'ordre demandé :
        # l'absence du triple pour C–S n'est pas un trou à combler par les rayons, c'est le
        # constat qu'un C≡S ne se rencontre pas. Retomber sur les rayons ici rouvrirait la porte
        # à l'ordre improbable que toute cette table sert à écarter.
        return mesure.get(ordre)
    table = {1: _SIMPLE, 2: _DOUBLE, 3: _TRIPLE}.get(ordre)
    if table is None:
        return None
    ra, rb = table.get(sa), table.get(sb)
    if ra is None or rb is None:
        return None
    return ra + rb


def _ordres_possibles(a: str, b: str) -> List[int]:
    if _sym(a) in _TOUJOURS_SIMPLE or _sym(b) in _TOUJOURS_SIMPLE:
        return [1]
    return [o for o in (1, 2, 3) if longueur_de_reference(a, b, o) is not None] or [1]


def _lecture_locale(a: str, b: str, d: float) -> Tuple[int, float]:
    """Ordre le plus proche de la longueur mesurée, et la MARGE de ce choix.

    La marge est l'écart entre le meilleur candidat et le suivant, rapporté à l'écart entre
    leurs longueurs de référence. Elle vaut 1 quand la mesure tombe pile sur une référence et
    0 quand elle tombe à mi-chemin entre deux. C'est elle, et non la longueur, qui dira plus
    bas quelle liaison rétrograder lorsqu'un atome est surchargé : on défait d'abord ce dont on
    est le moins sûr, ce qui est la seule façon honnête de répartir un doute.
    """
    choix = _ordres_possibles(a, b)
    if len(choix) == 1:
        return choix[0], 1.0
    ecarts = [(abs(d - longueur_de_reference(a, b, o)), o) for o in choix]
    ecarts.sort()
    (e1, o1), (e2, o2) = ecarts[0], ecarts[1]
    separation = abs(longueur_de_reference(a, b, o1) - longueur_de_reference(a, b, o2))
    marge = 1.0 if separation <= 1e-9 else max(0.0, min(1.0, (e2 - e1) / separation))
    return o1, marge


def _voisins(n: int, paires: Sequence[Tuple[int, int]]) -> List[List[int]]:
    v: List[List[int]] = [[] for _ in range(n)]
    for i, j in paires:
        if 0 <= i < n and 0 <= j < n and i != j:
            v[i].append(j)
            v[j].append(i)
    return v


#: Cycles déjà calculés, indexés par la connectivité. Voir `_cycles_courts`.
_CACHE_CYCLES: Dict[Tuple, List[List[int]]] = {}


def _cycles_courts(n: int, paires: Sequence[Tuple[int, int]], tmax: int = 6) -> List[List[int]]:
    """Les cycles de 5 et 6 atomes. Suffit pour l'aromaticité qui nous intéresse.

    On ne cherche pas l'ensemble des cycles indépendants : un parcours en profondeur borné à six
    pas donne les cycles aromatiques usuels — benzène, pyridine, furane, imidazole — pour un
    coût négligeable, et l'on n'a pas besoin des autres. Chaque cycle n'est retenu qu'une fois,
    grâce à la règle « le plus petit indice ouvre le cycle ».
    """
    # LE RÉSULTAT EST MIS EN CACHE SUR LA CONNECTIVITÉ, ET C'EST NÉCESSAIRE.
    #
    # Mesure sur un feuillet de graphène, qui est le pire cas raisonnable : 144 atomes et 362
    # liaisons demandaient 45 ms par appel — trois fois le budget d'une image à soixante par
    # seconde. Or, pendant l'animation d'un scan, on rappelle cette fonction à CHAQUE image
    # avec, presque toujours, exactement les mêmes liaisons : seules les coordonnées bougent.
    # Les cycles, eux, ne dépendent que de la connectivité. Les recalculer soixante fois par
    # seconde revenait à refaire le même travail pour le même résultat.
    #
    # Le cache est borné : une animation qui casse et reforme des liaisons engendre des
    # connectivités nouvelles, et sans borne la table grossirait sans fin sur une longue séance.
    cle = (n, tuple(sorted((min(i, j), max(i, j)) for i, j in paires)), tmax)
    en_cache = _CACHE_CYCLES.get(cle)
    if en_cache is not None:
        return en_cache
    if len(_CACHE_CYCLES) > 64:
        _CACHE_CYCLES.clear()
    vois = _voisins(n, paires)
    trouves: Dict[frozenset, List[int]] = {}

    def marcher(depart: int, courant: int, chemin: List[int], vus: set):
        for s in vois[courant]:
            if s == depart and len(chemin) >= 5:
                cle = frozenset(chemin)
                if cle not in trouves:
                    trouves[cle] = list(chemin)
            elif s not in vus and s > depart and len(chemin) < tmax:
                vus.add(s)
                chemin.append(s)
                marcher(depart, s, chemin, vus)
                chemin.pop()
                vus.discard(s)

    for d in range(n):
        marcher(d, d, [d], {d})
    res = [c for c in trouves.values() if len(c) in (5, 6)]
    _CACHE_CYCLES[cle] = res
    return res


def _plan(xyz, idx) -> float:
    """Écart maximal des atomes du cycle à leur plan, en ångströms.

    EN PYTHON SIMPLE, ET NON PAR DÉCOMPOSITION EN VALEURS SINGULIÈRES.
    La première version appelait `numpy.linalg.svd` pour obtenir le plan moyen. C'est la
    méthode la plus juste, et c'était le mauvais choix ici : appelée pour chaque cycle et à
    chaque image d'animation, elle coûtait à elle seule l'essentiel du temps — 18 ms par image
    sur un feuillet de trois cents atomes, au-dessus du budget d'une image. Pour cinq ou six
    points, monter une matrice numpy coûte déjà plus cher que tout le calcul.

    On prend donc la normale au triangle formé par trois atomes BIEN ÉCARTÉS du cycle — pour un
    cycle à six, les sommets 0, 2 et 4 — et l'on mesure l'écart des autres à ce plan. Sur un
    cycle quasi plan les deux méthodes s'accordent à mieux que le centième d'ångström, et le
    seuil employé plus bas est dix fois plus large que cet écart.
    """
    m = len(idx)
    if m < 3:
        return 0.0
    pa, pb, pc = xyz[idx[0]], xyz[idx[m // 3]], xyz[idx[2 * m // 3]]
    ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
    vx, vy, vz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    norme = (nx * nx + ny * ny + nz * nz) ** 0.5
    if norme < 1e-9:
        return 99.0          # trois points alignés : on ne sait rien du plan, donc on s'abstient
    nx, ny, nz = nx / norme, ny / norme, nz / norme
    pire = 0.0
    for i in idx:
        q = xyz[i]
        e = abs((q[0] - pa[0]) * nx + (q[1] - pa[1]) * ny + (q[2] - pa[2]) * nz)
        if e > pire:
            pire = e
    return pire


def ordres_des_liaisons(symboles: Sequence[str],
                        xyz,
                        paires: Sequence[Tuple[int, int]],
                        aromatiques_connues: Optional[Sequence[int]] = None) -> List[float]:
    """L'ordre de chaque liaison, dans l'ordre où les paires sont données.

    Rend 1, 2, 3 ou `AROMATIQUE`. `aromatiques_connues` permet de passer les indices de liaisons
    déjà déclarées aromatiques par le fichier ou par RDKit : on les respecte sans les remettre
    en cause, car une information chimique vaut mieux qu'une déduction géométrique.
    """
    import math
    n = len(symboles)
    # LES SYMBOLES SONT NORMALISÉS UNE FOIS POUR TOUTES.
    #
    # Le profilage l'a montré sans ambiguïté : `_sym` était appelée vingt-trois mille fois par
    # image sur un feuillet de graphène, et pesait à elle seule le quart du temps total. Elle ne
    # fait pourtant qu'une mise en forme de chaîne — mais dans la boucle des cycles, où chaque
    # cycle revérifie la nature de ses six atomes, ce travail minuscule se répète sans fin.
    # Le remède n'est pas de rendre la fonction plus rapide, c'est de ne pas l'appeler.
    sy = [_sym(s) for s in symboles]
    paires = [(int(i), int(j)) for i, j in paires]
    longueurs: List[float] = []
    for i, j in paires:
        ax, ay, az = xyz[i][0], xyz[i][1], xyz[i][2]
        bx, by, bz = xyz[j][0], xyz[j][1], xyz[j][2]
        longueurs.append(math.sqrt((ax - bx) ** 2 + (ay - by) ** 2 + (az - bz) ** 2))

    # --- a. lecture locale, liaison par liaison
    ordres: List[float] = []
    marges: List[float] = []
    for k, (i, j) in enumerate(paires):
        o, m = _lecture_locale(sy[i], sy[j], longueurs[k])
        ordres.append(o)
        marges.append(m)

    # --- b. les cycles aromatiques, qui priment sur la lecture locale
    fige = set(int(k) for k in (aromatiques_connues or []))
    for k in fige:
        if 0 <= k < len(ordres):
            ordres[k] = AROMATIQUE
            marges[k] = 1.0
    index = {(min(i, j), max(i, j)): k for k, (i, j) in enumerate(paires)}
    for cycle in _cycles_courts(n, paires):
        liens = []
        ok = True
        for p in range(len(cycle)):
            a, b = cycle[p], cycle[(p + 1) % len(cycle)]
            k = index.get((min(a, b), max(a, b)))
            if k is None:
                ok = False
                break
            liens.append(k)
        if not ok:
            continue
        if any(sy[i] not in ("C", "N", "O", "S") for i in cycle):
            continue
        dl = [longueurs[k] for k in liens]
        # Trois conditions, et il les faut toutes : des longueurs HOMOGÈNES (la délocalisation
        # les égalise), INTERMÉDIAIRES entre simple et double (sinon c'est un vrai cycle saturé
        # ou un vrai diène), et un cycle PLAN (sans quoi il n'y a pas de recouvrement possible).
        if max(dl) - min(dl) > 0.06:
            continue
        intermediaire = True
        for p, k in enumerate(liens):
            a, b = cycle[p], cycle[(p + 1) % len(cycle)]
            l1 = longueur_de_reference(sy[a], sy[b], 1)
            l2 = longueur_de_reference(sy[a], sy[b], 2)
            if l1 is None or l2 is None or not (l2 + 0.015 < longueurs[k] < l1 - 0.015):
                intermediaire = False
                break
        if not intermediaire:
            continue
        if _plan(xyz, cycle) > 0.10:
            continue
        for k in liens:
            if k not in fige:
                ordres[k] = AROMATIQUE
                marges[k] = 1.0

    # --- c. le contrôle de valence, qui rattrape ce que la géométrie seule ne peut pas voir
    # L'INCIDENCE EST CALCULÉE UNE FOIS. La version précédente rebalayait la liste complète des
    # liaisons pour chaque atome et à chaque tour, soit un coût en carré du nombre de liaisons
    # là où une simple table d'adjacence suffit. Sur les grosses molécules aromatiques, c'était
    # l'autre moitié du temps perdu.
    incidentes: List[List[int]] = [[] for _ in range(n)]
    for k, (i, j) in enumerate(paires):
        if 0 <= i < n:
            incidentes[i].append(k)
        if 0 <= j < n:
            incidentes[j].append(k)
    plafonds = [_VALENCE_MAX.get(s) for s in sy]

    def total(atome: int) -> float:
        return sum(1.5 if ordres[k] == AROMATIQUE else ordres[k] for k in incidentes[atome])

    for _tour in range(len(paires) * 2 + 4):
        fautif = None
        for a in range(n):
            if plafonds[a] is not None and total(a) > plafonds[a] + 1e-9:
                fautif = a
                break
        if fautif is None:
            break
        # On rétrograde la liaison la MOINS SÛRE de cet atome — celle dont la longueur mesurée
        # tranchait le moins nettement. Les aromatiques sont laissées tranquilles : elles ne
        # viennent pas d'une mesure douteuse mais d'un faisceau d'indices concordants.
        candidates = [k for k in incidentes[fautif] if ordres[k] in (2, 3)]
        if not candidates:
            break
        k = min(candidates, key=lambda k: (marges[k], -longueurs[k]))
        ordres[k] -= 1
        marges[k] = 1.0          # une fois rétrogradée, on n'y revient pas à ce tour
    return ordres
