# -*- coding: utf-8 -*-
"""Multiplicité des signaux ¹H au PREMIER ORDRE, et intégration (nombre de hydrogènes).

CE QUE CE MODULE FAIT, ET CE QU'IL NE FAIT PAS. Il applique la règle du n+1 : un hydrogène voisin de
`n` hydrogènes équivalents donne `n+1` raies, d'intensités relatives données par la ligne `n` du
triangle de Pascal. Le CH₃ d'un éthyle, voisin des deux hydrogènes du CH₂, sort donc en triplet
1:2:1 ; le CH₂, voisin des trois hydrogènes du CH₃, en quadruplet 1:3:3:1.

Il ne CALCULE PAS les constantes de couplage. Obtenir un J par la mécanique quantique demande les
termes de contact de Fermi, un jeu de base adapté aux noyaux et un calcul de perturbation : rien à
voir avec l'écran magnétique que produit un calcul GIAO. Les écartements dessinés emploient donc
une valeur NOMINALE, affichée comme telle. La forme du massif — combien de raies, dans quelles
proportions — est juste ; l'écartement est indicatif.

Trois limites, dites franchement parce qu'elles décident de la lecture :

* **Premier ordre seulement.** La règle du n+1 suppose que l'écart entre deux signaux est grand
  devant leur couplage (Δν ≫ J). Quand ce n'est pas le cas — hydrogènes de déplacements voisins —
  le massif réel n'est plus un multiplet de Pascal : les intensités se déforment (effet de toit),
  des raies apparaissent. Le module signale ce cas plutôt que de dessiner un motif faux.
* **Hydrogènes échangeables.** O–H, N–H et S–H échangent assez vite, dans les conditions usuelles,
  pour ne pas coupler : c'est pourquoi le CH₂ de l'éthanol se lit en quadruplet et non en
  quintuplet. Ils sont donc exclus des partenaires par défaut — et comme l'échange dépend du
  solvant, de la température et de la pureté, cela se règle.
* **Équivalence.** Deux hydrogènes comptent ensemble s'ils appartiennent à la même classe
  d'équivalence, celle-là même qui a regroupé les signaux du tableau. Les six hydrogènes des deux
  méthyles d'un isopropyle n'en font qu'un seul partenaire à six hydrogènes : septuplet.
"""
from typing import Dict, List, Optional, Sequence, Tuple

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s

#: Constante de couplage NOMINALE, en Hz : valeur typique d'un couplage vicinal ³J(H,H) dans une
#: chaîne saturée libre. Elle ne sort d'aucun calcul — elle sert uniquement à écarter les raies
#: d'un massif pour qu'il se lise.
J_NOMINAL_HZ = 7.0

#: Au-delà de ce nombre de partenaires, on n'annonce plus un nom : « multiplet ».
MAX_RAIES_NOMMEES = 7

#: Rapport Δν/J en dessous duquel le premier ordre ne vaut plus. En deçà, le massif réel se
#: déforme (effet de toit) et le motif de Pascal devient trompeur : on le dit.
SEUIL_PREMIER_ORDRE = 6.0

NOMS = {1: "singulet", 2: "doublet", 3: "triplet", 4: "quadruplet", 5: "quintuplet",
        6: "sextuplet", 7: "septuplet"}

#: Abréviations usuelles, celles qu'on écrit dans une partie expérimentale.
#:
#: « SEPT » A ÉTÉ REMPLACÉ PAR « hept ».
#: C'est l'abréviation conventionnelle de « septuplet », et elle est la même en anglais, où
#: « sept » abrège *septet*. Elle a pourtant dû partir : sur un spectre, au-dessus d'un massif,
#: « sept » se lit d'abord comme le nombre SEPT — l'utilisateur l'a signalé comme un mot
#: français resté dans l'interface anglaise, et il avait raison de le signaler, puisque c'est
#: bien ainsi qu'on le lit. Une étiquette juste mais ambiguë vaut moins qu'une étiquette sans
#: ambiguïté : « hept » renvoie à *heptuplet*, terme également reçu, et ne se confond avec
#: aucun nombre.
ABREGES = {1: "s", 2: "d", 3: "t", 4: "q", 5: "quint", 6: "sext", 7: "hept"}

POLAIRES = ("O", "N", "S")


def pascal(n: int) -> List[int]:
    """Ligne `n` du triangle de Pascal : les intensités relatives de `n+1` raies.

    pascal(0) = [1] (singulet), pascal(2) = [1, 2, 1] (triplet), pascal(3) = [1, 3, 3, 1].
    """
    if n < 0:
        raise ValueError(_tr("un nombre de voisins ne peut pas être négatif : %r") % (n,))
    ligne = [1]
    for k in range(n):
        ligne = [a + b for a, b in zip([0] + ligne, ligne + [0])]
    return ligne


def _atome_porteur(m, h: int) -> Optional[int]:
    """L'atome lourd qui porte ce hydrogène."""
    for b in m.bonds:
        for i, j in ((b.a, b.b), (b.b, b.a)):
            if i == h and m.atoms[j].el != "H":
                return j
    return None


def _voisins_lourds(m, i: int) -> List[int]:
    out = []
    for b in m.bonds:
        for a, c in ((b.a, b.b), (b.b, b.a)):
            if a == i and m.atoms[c].el != "H" and c not in out:
                out.append(c)
    return out


def _hydrogènes_de(m, i: int) -> List[int]:
    out = []
    for b in m.bonds:
        for a, c in ((b.a, b.b), (b.b, b.a)):
            if a == i and m.atoms[c].el == "H" and c not in out:
                out.append(c)
    return out


def partenaires(m, pred: Dict, preds: Sequence[Dict],
                echangeables_couplent: bool = False) -> List[Tuple[int, float]]:
    """Partenaires de couplage d'un signal ¹H : [(nombre de hydrogènes, déplacement du partenaire)].

    Les hydrogènes sont comptés PAR CLASSE D'ÉQUIVALENCE — celle qui a regroupé les signaux du
    tableau — et non un par un : les six hydrogènes des deux méthyles d'un isopropyle forment un
    seul partenaire à six hydrogènes, d'où un septuplet et non deux quadruplets.

    Le couplage retenu est le couplage VICINAL, à trois liaisons (H–C–C–H) : c'est celui qui
    structure un spectre de routine. Les hydrogènes portés par le MÊME atome que le signal ne
    couplent pas entre eux — ils sont équivalents — et ne sont donc jamais comptés.
    """
    hs = list(pred.get("hs") or [])
    if pred.get("nucleus") != "1H" or not hs:
        return []
    # L'ÉCHANGE EMPÊCHE LE COUPLAGE DANS LES DEUX SENS. Un O–H qui change de molécule mille fois
    # par seconde ne voit pas ses voisins, et ses voisins ne le voient pas : il sort en singulet
    # large, et non en triplet. N'exclure que les PARTENAIRES échangeables donnait au OH de
    # l'éthanol un triplet qu'aucun spectre ne montre.
    if not echangeables_couplent and pred.get("polar"):
        return []
    siens = set(pred.get("atoms") or hs)
    porteurs = {p for p in (_atome_porteur(m, h) for h in hs) if p is not None}
    if not porteurs:
        return []

    # Hydrogènes situés à trois liaisons : portés par un VOISIN de l'atome porteur.
    voisins_h = set()
    for porteur in porteurs:
        for v in _voisins_lourds(m, porteur):
            if not echangeables_couplent and m.atoms[v].el in POLAIRES:
                # Un O–H ou un N–H échange trop vite pour coupler dans les conditions usuelles :
                # c'est ce qui fait du CH₂ de l'éthanol un quadruplet et non un quintuplet.
                continue
            for h in _hydrogènes_de(m, v):
                if h not in siens:
                    voisins_h.add(h)
    if not voisins_h:
        return []

    # Regroupement par classe d'équivalence, telle que les signaux l'ont établie.
    par_groupe: Dict[int, List[int]] = {}
    deplacement: Dict[int, float] = {}
    for k, q in enumerate(preds):
        if q.get("nucleus") != "1H":
            continue
        communs = [h for h in (q.get("hs") or []) if h in voisins_h]
        if communs:
            par_groupe[k] = communs
            deplacement[k] = float(q.get("shift") or 0.0)
    # Un hydrogène qu'aucun signal ne revendique — cas d'un jeu de signaux partiel — compte quand
    # même : l'ignorer donnerait un multiplet trop pauvre, ce qui est pire qu'un regroupement
    # approximatif.
    revendiques = {h for v in par_groupe.values() for h in v}
    orphelins = sorted(voisins_h - revendiques)
    sortie = [(len(v), deplacement[k]) for k, v in sorted(par_groupe.items())]
    if orphelins:
        sortie.append((len(orphelins), float("nan")))
    return sortie


def motif(partenaires_: Sequence[Tuple[int, float]]) -> List[float]:
    """Intensités relatives des raies, pour UN SEUL couplage nominal.

    Un seul partenaire à `n` hydrogènes donne la ligne `n` de Pascal.

    Avec plusieurs partenaires inéquivalents, le massif réel dépend de leurs J — un doublet de
    quadruplets fait huit raies quand les deux couplages diffèrent, et cinq quand ils sont
    égaux, les raies se superposant deux à deux. Nous n'avons PAS ces valeurs : un calcul GIAO
    ne donne aucun J. Dessiner huit raies reviendrait à inventer un écart entre deux couplages
    dont nous ne savons rien, et à le faire mesurer sur l'image.

    On compose donc les motifs à couplage égal — leur convolution — ce qui est la seule forme
    cohérente avec une constante unique, et `nom()` refuse en conséquence d'appeler cela un
    « doublet de quadruplets » : c'est un multiplet, et le dire est plus juste que de le nommer.
    """
    raies = [1.0]
    for n, _dep in partenaires_:
        ligne = pascal(int(n))
        combine = [0.0] * (len(raies) + len(ligne) - 1)
        for i, a in enumerate(raies):
            for j, b in enumerate(ligne):
                combine[i + j] += a * b
        raies = combine
    total = sum(raies) or 1.0
    return [r / total for r in raies]


def nom(partenaires_: Sequence[Tuple[int, float]], langue_courte: bool = False) -> str:
    """Nom du massif : « triplet », « doublet de quadruplets », « multiplet »."""
    utiles = [(int(n), d) for n, d in partenaires_ if int(n) > 0]
    if not utiles:
        return ABREGES[1] if langue_courte else NOMS[1]
    if len(utiles) == 1:
        n = utiles[0][0] + 1
        if n <= MAX_RAIES_NOMMEES:
            return ABREGES[n] if langue_courte else NOMS[n]
        return "m" if langue_courte else "multiplet"
    # PLUSIEURS PARTENAIRES INÉQUIVALENTS : « multiplet », et rien de plus précis.
    #
    # Nommer « doublet de quadruplets » suppose deux constantes de couplage DIFFÉRENTES, donc
    # huit raies ; « quintuplet » suppose qu'elles sont égales, donc cinq. Nous n'avons aucune
    # des deux valeurs — un calcul GIAO ne donne pas de J — et trancher reviendrait à choisir au
    # hasard entre deux spectres qui ne se ressemblent pas. On dit ce qu'on sait.
    return "m" if langue_courte else "multiplet"


def premier_ordre_douteux(pred: Dict, partenaires_: Sequence[Tuple[int, float]],
                          frequence_mhz: float = 400.0) -> bool:
    """Le massif est-il hors du domaine où la règle du n+1 vaut ?

    La règle suppose Δν ≫ J. Quand deux hydrogènes couplés ont des déplacements voisins, le massif
    réel n'est plus un multiplet de Pascal : les intensités penchent l'une vers l'autre (effet de
    toit) et des raies supplémentaires apparaissent. Dessiner Pascal dans ce cas serait montrer
    un spectre qui n'existe pas.
    """
    mien = float(pred.get("shift") or 0.0)
    for _n, dep in partenaires_:
        if dep != dep:                                  # NaN : partenaire sans déplacement connu
            continue
        dnu = abs(mien - dep) * float(frequence_mhz)    # ppm -> Hz
        if dnu < SEUIL_PREMIER_ORDRE * J_NOMINAL_HZ:
            return True
    return False


def integration(pred: Dict) -> int:
    """Nombre de hydrogènes que porte le signal — ce qu'on écrit « 3H » au-dessus du massif."""
    if pred.get("nucleus") != "1H":
        return 0
    return max(1, len(pred.get("hs") or []))


def decrire(m, pred: Dict, preds: Sequence[Dict], frequence_mhz: float = 400.0,
            echangeables_couplent: bool = False) -> Dict:
    """Tout ce qu'il faut pour dessiner et nommer un massif."""
    part = partenaires(m, pred, preds, echangeables_couplent)
    raies = motif(part)
    return {"partenaires": part,
            "n_raies": len(raies),
            "intensites": raies,
            "nom": nom(part),
            "abrege": nom(part, langue_courte=True),
            "integration": integration(pred),
            "premier_ordre_douteux": premier_ordre_douteux(pred, part, frequence_mhz),
            "j_nominal_hz": J_NOMINAL_HZ}
