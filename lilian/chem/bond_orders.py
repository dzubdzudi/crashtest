"""Ordres de liaison déduits des LONGUEURS, pour les structures qui ne les portent pas.

Un fichier PDB ne note aucun ordre de liaison, et ses ligands n'ont le plus souvent aucun hydrogène.
La perception de RDKit ne peut alors rien faire : elle raisonne sur les valences, et un azote à une
seule liaison sans hydrogène n'en a aucune de cohérente — elle s'arrête sur « Unable to determine
valence of atom 0 ». Résultat : le cycle d'une benzamidine ressortait en hexagone de simples liaisons
et l'amidine en chaîne plate, alors que la formule brute était juste.

La longueur, elle, est mesurée. C'est ainsi qu'on lit une structure cristalline : une C–C de 1,39 Å est
aromatique, une de 1,53 Å ne l'est pas, et l'écart est bien plus grand que l'incertitude d'une structure
à 2 Å de résolution. On classe donc chaque liaison par sa longueur, puis on redescend ce qui dépasse la
valence usuelle — ce second temps est ce qui kékulise un cycle aromatique, où toutes les liaisons sont
d'abord vues comme doubles.

LIMITES, à dire clairement : une structure à basse résolution, un ligand mal affiné ou une forme
tautomère inhabituelle peuvent donner un ordre faux. Ce qui sort d'ici sert à RECONNAÎTRE une molécule
d'un coup d'œil, pas à décrire son état électronique ; pour un calcul, on part d'un .sdf de référence.
"""
from typing import Dict, Tuple

import numpy as np

# Longueurs de référence (Å) : (simple, double, triple). None = cet ordre n'existe pas pour la paire.
# Valeurs usuelles des tables de cristallographie structurale (Allen et al., rayons covalents de
# Pyykkö pour les paires non tabulées).
REF: Dict[Tuple[str, str], tuple] = {
    ("C", "C"): (1.530, 1.335, 1.205),
    ("C", "N"): (1.465, 1.290, 1.160),
    # Pas de triple C≡O : elle n'existe qu'au monoxyde de carbone et aux carbonyles de métaux
    # (1,13 à 1,15 Å), à un cheveu des 1,16 Å d'un CO2 et des 1,25 Å d'un carboxylate. Garder cette
    # entrée faisait lire un CO2 comme un carbone à cinq liaisons, puis retomber de travers.
    ("C", "O"): (1.430, 1.225, None),
    ("C", "S"): (1.815, 1.670, None),
    ("C", "Se"): (1.950, 1.800, None),
    ("N", "N"): (1.450, 1.250, 1.130),
    ("N", "O"): (1.400, 1.215, None),
    ("N", "S"): (1.680, 1.540, None),
    ("O", "P"): (1.610, 1.480, None),
    ("O", "S"): (1.570, 1.440, None),
    ("N", "P"): (1.680, 1.580, None),
    ("C", "P"): (1.840, 1.660, None),
}

# Valence usuelle : somme des ordres au-delà de laquelle on redescend. Les hydrogènes absents du
# fichier occupent le reste, d'où l'inégalité et non l'égalité.
HYPERVALENTS = {"S", "P", "Se", "Si", "I", "Br", "Cl", "As", "Te"}

VALENCE = {"C": 4, "N": 3, "O": 2, "S": 6, "P": 5, "Se": 6, "B": 3, "Si": 4,
           "F": 1, "Cl": 1, "Br": 1, "I": 1, "H": 1}


def _ref(a: str, b: str):
    return REF.get((a, b)) or REF.get((b, a))


def guess_order(el_a: str, el_b: str, d: float) -> int:
    """Ordre le plus probable pour une liaison de longueur `d` entre deux éléments.

    La frontière est posée à MI-CHEMIN entre deux longueurs de référence : c'est le point où l'on
    cesse d'être plus proche de l'une que de l'autre, et il n'y a aucune raison de le placer ailleurs.
    """
    r = _ref(el_a, el_b)
    if not r or d <= 0:
        return 1
    simple, double, triple = r
    if triple and d < (triple + double) / 2.0:
        return 3
    if double and d < (double + simple) / 2.0:
        return 2
    return 1


def from_geometry(mol, tol: float = 0.45) -> int:
    """Pose les liaisons par distance, puis leur ordre par longueur. Renvoie le nombre de multiples.

    `mol` est modifiée sur place. Les liaisons déjà présentes sont refaites : cette fonction s'emploie
    sur une molécule qui n'en a pas encore, ou dont on sait qu'elles sont toutes à un.
    """
    mol.perceive_bonds(tol=tol)
    if not mol.bonds:
        return 0
    at = mol.atoms
    for b in mol.bonds:
        a1, a2 = at[b.a], at[b.b]
        d = ((a1.x - a2.x) ** 2 + (a1.y - a2.y) ** 2 + (a1.z - a2.z) ** 2) ** 0.5
        b.order = guess_order(a1.el, a2.el, d)
    _demote(mol)
    _aromatic_rings(mol)
    _demote(mol)
    return sum(1 for b in mol.bonds if b.order > 1)


def _demote(mol) -> None:
    """Redescend les ordres jusqu'à ce que plus aucun atome ne dépasse sa valence usuelle.

    C'est ce passage qui KÉKULISE : dans un benzène, les six liaisons mesurent 1,39 Å et sont donc
    toutes vues comme doubles ; chaque carbone porte alors une valence de 4 pour ses seules liaisons de
    cycle, hydrogène non compris. On redescend d'abord la liaison la PLUS LONGUE — la moins double de
    toutes — ce qui laisse en place celles qui méritent le mieux leur ordre et aboutit à l'alternance
    attendue.
    """
    at = mol.atoms
    # LES HYDROGÈNES PRÉSENTS SERRENT DÉJÀ LA VALENCE, sans rien de particulier : leurs liaisons
    # comptent dans la somme ci-dessous, donc un carbone qui porte un H n'a plus que trois unités pour
    # son cycle. Les retrancher EN PLUS de la valence usuelle reviendrait à les compter deux fois, et
    # un benzène hydrogéné ressortait alors sans aucune double liaison.
    def longueur(b):
        a1, a2 = at[b.a], at[b.b]
        return ((a1.x - a2.x) ** 2 + (a1.y - a2.y) ** 2 + (a1.z - a2.z) ** 2) ** 0.5

    for _tour in range(len(mol.bonds) * 2 + 8):
        if _cumulene(mol, longueur):
            continue
        charge = [0] * len(at)
        for b in mol.bonds:
            charge[b.a] += b.order
            charge[b.b] += b.order
        trop = [i for i, v in enumerate(charge) if v > VALENCE.get(at[i].el, 4)]
        if not trop:
            return
        # L'atome le plus en faute d'abord : c'est lui qui contraint le plus le reste.
        i = max(trop, key=lambda k: charge[k] - VALENCE.get(at[k].el, 4))
        cands = [b for b in mol.bonds if (b.a == i or b.b == i) and b.order > 1]
        if not cands:
            return
        pire = max(cands, key=longueur)
        pire.order -= 1


def _cumulene(mol, longueur) -> bool:
    """Redescend une liaison là où deux liaisons multiples se rejoignent SANS géométrie linéaire.

    C'est ce qui kékulise un cycle aromatique NON SUBSTITUÉ. Dans un benzène, les six liaisons
    mesurent 1,39 Å et sont toutes vues comme doubles ; chaque carbone est alors à une valence de
    quatre, qui est sa valence usuelle — la règle de valence ne voit donc rien à redire, et l'hexagone
    restait entièrement double. Il y manquait une contrainte de FORME : porter deux doubles liaisons
    exige une hybridation sp, donc un angle de 180° (c'est un allène, le CO2, un cétène). À 120°, c'est
    impossible, et l'une des deux doit redescendre.

    Renvoie True si quelque chose a été corrigé, pour que l'appelant refasse un tour.
    """
    import math
    at = mol.atoms
    for i in range(len(at)):
        # LES HYPERVALENTS SONT HORS DE CETTE RÈGLE. Un soufre de sulfone porte deux doubles liaisons à
        # 119°, un phosphate de même : chez eux, deux doubles sur un atome n'exigent aucune linéarité.
        # La règle ne vaut que pour les éléments de la deuxième période, où deux doubles imposent sp.
        if at[i].el in HYPERVALENTS:
            continue
        mult = [b for b in mol.bonds if (b.a == i or b.b == i) and b.order > 1]
        if len(mult) < 2:
            continue
        voisins = [(b.b if b.a == i else b.a) for b in mult]
        droit = False
        for k in range(len(voisins)):
            for l in range(k + 1, len(voisins)):
                u = np.array([at[voisins[k]].x - at[i].x, at[voisins[k]].y - at[i].y,
                              at[voisins[k]].z - at[i].z])
                v = np.array([at[voisins[l]].x - at[i].x, at[voisins[l]].y - at[i].y,
                              at[voisins[l]].z - at[i].z])
                nu, nv = np.linalg.norm(u), np.linalg.norm(v)
                if nu < 1e-6 or nv < 1e-6:
                    continue
                ang = math.degrees(math.acos(max(-1.0, min(1.0, float(u @ v) / (nu * nv)))))
                if ang > 150.0:
                    droit = True
        if not droit:
            max(mult, key=longueur).order -= 1
            return True
    return False


AROMATIC_RANGE = (1.31, 1.45)


def rings(mol, sizes=(5, 6)) -> list:
    """Cycles simples de 5 ou 6 atomes lourds, chacun comme une liste d'indices dans l'ordre du tour.

    Une recherche exhaustive serait inutile ici : seuls les cycles de cette taille s'aromatisent, et un
    ligand n'en porte qu'une poignée. On part de chaque atome et on cherche un chemin qui revient.
    """
    at = mol.atoms
    adj = {}
    for b in mol.bonds:
        if at[b.a].el == "H" or at[b.b].el == "H":
            continue
        adj.setdefault(b.a, set()).add(b.b)
        adj.setdefault(b.b, set()).add(b.a)
    vus, out = set(), []
    for depart in adj:
        pile = [(depart, [depart])]
        while pile:
            cur, chemin = pile.pop()
            for v in adj.get(cur, ()):
                if v == depart and len(chemin) in sizes:
                    cle = frozenset(chemin)
                    if cle not in vus:
                        vus.add(cle)
                        out.append(list(chemin))
                elif v not in chemin and len(chemin) < max(sizes):
                    pile.append((v, chemin + [v]))
    return out


def _aromatic_rings(mol) -> int:
    """Rétablit l'alternance dans les cycles dont TOUTES les arêtes sont de longueur aromatique.

    Sans ce passage, il suffit qu'une arête du cycle soit un peu longue — une structure affinée à 2 Å,
    un ligand contraint — pour qu'elle soit lue comme simple ; le cycle se résout alors avec deux
    doubles liaisons au lieu de trois, et le dessin n'est plus celui d'un benzène. La longueur de
    CHAQUE arête est incertaine, mais le fait que les six soient toutes entre 1,31 et 1,45 Å ne l'est
    pas : c'est la signature d'un cycle délocalisé, et un tel cycle alterne.

    Renvoie le nombre de cycles rétablis.
    """
    at = mol.atoms
    par_paire = {}
    for b in mol.bonds:
        par_paire[frozenset((b.a, b.b))] = b

    def long_b(b):
        a1, a2 = at[b.a], at[b.b]
        return ((a1.x - a2.x) ** 2 + (a1.y - a2.y) ** 2 + (a1.z - a2.z) ** 2) ** 0.5

    n = 0
    for cycle in rings(mol):
        k = len(cycle)
        aretes = [par_paire.get(frozenset((cycle[i], cycle[(i + 1) % k]))) for i in range(k)]
        if any(b is None for b in aretes):
            continue
        if not all(AROMATIC_RANGE[0] <= long_b(b) <= AROMATIC_RANGE[1] for b in aretes):
            continue
        if sum(1 for b in aretes if b.order > 1) >= k // 2:
            continue                      # l'alternance est déjà là, ne rien casser
        # Budget de chaque atome du cycle, liaisons HORS cycle comprises : un carbone qui porte déjà un
        # C=O exocyclique ne peut pas recevoir de double dans le cycle.
        dedans = set(id(b) for b in aretes)
        reste = {}
        for i in cycle:
            pris = sum(b.order for b in mol.bonds
                       if (b.a == i or b.b == i) and id(b) not in dedans)
            reste[i] = VALENCE.get(at[i].el, 4) - pris - 1   # −1 : l'autre arête du cycle, simple
        for depart in range(k):           # essayer les deux alternances possibles
            essai = [1] * k
            for i in range(depart, depart + k, 2):
                essai[i % k] = 2
            ok = True
            for pos, o in enumerate(essai):
                if o < 2:
                    continue
                a, b_ = cycle[pos], cycle[(pos + 1) % k]
                if reste[a] < 1 or reste[b_] < 1:
                    ok = False
                    break
            if ok and essai.count(2) >= k // 2:
                for b, o in zip(aretes, essai):
                    b.order = o
                n += 1
                break
    return n
