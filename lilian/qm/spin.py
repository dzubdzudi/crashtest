"""Multiplicité de spin : valeur par défaut 1 (singulet) et petit algorithme de reconnaissance.

La multiplicité n'est JAMAIS devinée en silence quand le cas est douteux : `guess()` renvoie aussi une explication et un
indicateur de confiance, que l'interface affiche. Règles appliquées, dans cet ordre :

1. électrons célibataires dessinés explicitement (radicaux du 2D) -> M = n + 1 ;
2. cas particuliers connus (O2 triplet, NO, NO2, carbènes…) ;
3. métaux de transition : configuration d du métal -> état haut spin le plus courant, signalé comme « à vérifier » ;
4. sinon parité des électrons : pair -> 1 (singulet), impair -> 2 (doublet).
"""
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from lilian.qm.xtb import ATOMIC_NUMBER

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


# métaux de transition (3d, 4d, 5d) et nombre d'électrons d pour l'état d'oxydation courant
TRANSITION = set("Sc Ti V Cr Mn Fe Co Ni Cu Zn Y Zr Nb Mo Tc Ru Rh Pd Ag Cd Hf Ta W Re Os Ir Pt Au Hg".split())
# {(élément, degré d'oxydation) : (électrons d, multiplicité haut spin la plus fréquente)}
D_CONFIG: Dict[Tuple[str, int], Tuple[int, int]] = {
    ("Ti", 3): (1, 2), ("Ti", 4): (0, 1), ("V", 2): (3, 4), ("V", 3): (2, 3), ("V", 4): (1, 2), ("V", 5): (0, 1),
    ("Cr", 2): (4, 5), ("Cr", 3): (3, 4), ("Cr", 6): (0, 1),
    ("Mn", 2): (5, 6), ("Mn", 3): (4, 5), ("Mn", 4): (3, 4), ("Mn", 7): (0, 1),
    ("Fe", 2): (6, 5), ("Fe", 3): (5, 6),
    ("Co", 2): (7, 4), ("Co", 3): (6, 5),
    ("Ni", 2): (8, 3), ("Cu", 1): (10, 1), ("Cu", 2): (9, 2), ("Zn", 2): (10, 1),
    ("Mo", 6): (0, 1), ("Ru", 2): (6, 1), ("Ru", 3): (5, 2), ("Rh", 3): (6, 1), ("Pd", 2): (8, 1),
    ("Ag", 1): (10, 1), ("Cd", 2): (10, 1), ("W", 6): (0, 1), ("Re", 7): (0, 1), ("Os", 4): (4, 3),
    ("Ir", 3): (6, 1), ("Pt", 2): (8, 1), ("Pt", 4): (6, 1), ("Au", 1): (10, 1), ("Au", 3): (8, 1), ("Hg", 2): (10, 1),
}


@dataclass
class Spin:
    mult: int                  # multiplicité proposée (1 = singulet)
    reason: str                # explication en français, affichée dans l'interface
    sure: bool = True          # False = cas douteux, l'utilisateur doit vérifier

    @property
    def unpaired(self) -> int:
        return self.mult - 1


def n_electrons(elements: Sequence[str], charge: int = 0) -> int:
    return sum(ATOMIC_NUMBER.get(e, 0) for e in elements) - int(charge)


def _formula_key(elements: Sequence[str]) -> str:
    from collections import Counter
    c = Counter(elements)
    return "".join(f"{k}{c[k]}" for k in sorted(c))


# molécules dont l'état fondamental n'est pas le singulet / doublet attendu par simple parité
SPECIAL: Dict[str, Tuple[int, str]] = {
    "O2": (3, "O₂ : l'état fondamental est un triplet (deux électrons célibataires dans les orbitales π*)"),
    "S2": (3, "S₂ : état fondamental triplet, comme O₂"),
    "C1": (3, "atome de carbone : état fondamental triplet (³P)"),
    "O1": (3, "atome d'oxygène : état fondamental triplet (³P)"),
    "S1": (3, "atome de soufre : état fondamental triplet (³P)"),
    "N1": (4, "atome d'azote : état fondamental quadruplet (⁴S)"),
}


def metal_oxidation(elements: Sequence[str], charge: int, metal: str) -> Optional[int]:
    """Degré d'oxydation grossier du métal : charge totale moins la somme des charges formelles supposées des ligands.

    Faute d'information sur les ligands (le modèle de Lilian ne porte pas de charges de ligand fiables), on ne retient que
    le cas simple d'un ion isolé ou d'un complexe dont la charge totale vient du métal.
    """
    others = [e for e in elements if e != metal]
    if not others:                                   # ion métallique seul : le degré d'oxydation est la charge
        return int(charge)
    return None


def guess(elements: Sequence[str], charge: int = 0, radicals: int = 0,
          user_mult: int = 0) -> Spin:
    """Multiplicité à employer. `user_mult` > 0 : choix explicite de l'utilisateur, respecté sans discussion.

    `radicals` : nombre total d'électrons célibataires dessinés sur la molécule (2D).
    """
    if user_mult and user_mult > 0:
        return Spin(int(user_mult), "multiplicité imposée dans Extras", True)
    ne = n_electrons(elements, charge)
    if ne <= 0:
        return Spin(1, "aucun électron : singulet par défaut", True)
    parity_mult = 1 if ne % 2 == 0 else 2

    if radicals > 0:
        m = radicals + 1
        if (m - 1) % 2 == ne % 2:                    # cohérent avec la parité des électrons
            # GABARIT TRADUIT PUIS FORMATÉ, et non l'inverse.
            #
            # Une f-string est assemblée avant toute traduction : la phrase qui en sort est unique
            # (le nombre change) et ne figure dans aucune table, si bien qu'elle traversait en
            # français jusque dans l'interface anglaise. On traduit le gabarit, puis on y met les
            # valeurs.
            return Spin(m, _tr("%d électron(s) célibataire(s) dessiné(s) : multiplicité %d")
                        % (radicals, m), True)
        return Spin(parity_mult,
                    _tr("%d électron(s) célibataire(s) dessiné(s), mais incompatible avec %d "
                        "électrons : multiplicité %d retenue") % (radicals, ne, parity_mult), False)

    key = _formula_key(elements)
    if key in SPECIAL:
        m, why = SPECIAL[key]
        return Spin(m, why, True)

    metals = sorted({e for e in elements if e in TRANSITION})
    if metals:
        met = metals[0]
        ox = metal_oxidation(elements, charge, met)
        if ox is not None and (met, ox) in D_CONFIG:
            nd, m = D_CONFIG[(met, ox)]
            if (m - 1) % 2 == ne % 2:
                return Spin(m, _tr("%s(%d+) : configuration d%d, état haut spin usuel -> "
                                   "multiplicité %d. À vérifier : champ des ligands et état de "
                                   "spin réel") % (met, ox, nd, m), False)
        return Spin(parity_mult,
                    _tr("métal de transition (%s) : multiplicité %d par parité des électrons, mais "
                        "l'état de spin dépend des ligands — vérifie-la dans Extras")
                    % (", ".join(metals), parity_mult), False)

    if ne % 2 == 0:
        return Spin(1, _tr("%d électrons (nombre pair), aucun radical : singulet") % ne, True)
    return Spin(2, _tr("%d électrons (nombre impair) : doublet") % ne, True)


def fragments(m) -> List[List[int]]:
    """Indices des atomes, regroupés par fragment (composantes connexes du graphe de liaisons)."""
    n = len(m.atoms)
    parent = list(range(n))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k
    for b in m.bonds:
        ra, rb = find(b.a), find(b.b)
        if ra != rb:
            parent[ra] = rb
    groups: Dict[int, List[int]] = {}
    for k in range(n):
        groups.setdefault(find(k), []).append(k)
    return list(groups.values())


def from_molecule(m, charge: int = 0, user_mult: int = 0) -> Spin:
    """Comme `guess()` mais à partir d'une molécule de Lilian (radicaux dessinés, et plusieurs fragments).

    **Plusieurs molécules à l'écran** : la multiplicité du système entier n'est pas celle d'une molécule. Un mélange
    qui contient O₂ (triplet) et NO₂ (radical) a au moins trois électrons célibataires ; proposer un singulet
    conduisait xtb à s'arrêter sur une erreur fatale (« ERROR STOP », nombre d'électrons impair incompatible avec
    zéro électron célibataire). On somme donc les électrons célibataires fragment par fragment.
    """
    els = [a.el for a in m.atoms]
    rad = sum(int(getattr(a, "radical", 0) or 0) for a in m.atoms)
    # La charge PORTÉE PAR LA MOLÉCULE fait foi quand l'appelant n'en impose pas. Sans cela, un HO⁻ dessiné à
    # l'écran était compté comme neutre, donc comme le radical hydroxyle, et la multiplicité proposée était
    # fausse — xtb s'arrêtait alors sur « code 1 ».
    drawn = sum(int(getattr(a, "charge", 0) or 0) for a in m.atoms)
    if not charge:
        charge = drawn
    frags = fragments(m)
    if len(frags) <= 1:
        return guess(els, charge, rad, user_mult)
    if user_mult and user_mult > 0:
        return Spin(int(user_mult), "multiplicité imposée dans Extras", True)
    ne = n_electrons(els, charge)
    unpaired, why, sure = 0, [], True
    for idx in frags:
        sub = [m.atoms[i].el for i in idx]
        r = sum(int(getattr(m.atoms[i], "radical", 0) or 0) for i in idx)
        # Chaque fragment reçoit SA PROPRE charge, somme des charges formelles de ses atomes. Un fragment
        # chargé est un édifice à couches fermées, pas un radical : HO⁻ (10 électrons) est un singulet, alors
        # que le même fragment compté neutre (9 électrons) passait pour un radical et ajoutait un électron
        # célibataire au système entier. C'est ce qui faisait proposer un triplet pour HO⁻ + CH₃CH₂I.
        q = sum(int(getattr(m.atoms[i], "charge", 0) or 0) for i in idx)
        s = guess(sub, q, r, 0)
        if s.unpaired:
            unpaired += s.unpaired
            why.append(_tr("%s : %d célibataire(s)") % (_formula_key(sub), s.unpaired))
        sure = sure and s.sure
    if (unpaired % 2) != (ne % 2):
        # Il reste un désaccord de parité : un fragment est mal décrit. On recale d'un électron, et on le
        # signale comme douteux plutôt que de laisser xtb s'arrêter sur un nombre d'électrons impossible.
        unpaired += 1
        why.append(_tr("ajusté de 1 pour respecter la parité de %d électrons") % ne)
        sure = False
    m_tot = unpaired + 1
    txt = ("%d fragments, %d électrons au total : multiplicité %d" % (len(frags), ne, m_tot)
           + (" (" + " ; ".join(why) + ")" if why else " — aucun électron célibataire"))
    return Spin(m_tot, txt, sure)
