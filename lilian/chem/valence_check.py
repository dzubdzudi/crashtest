"""Repère les valences inhabituelles — et se contente de les signaler.

La philosophie est celle que Lilian suit partout : **le chercheur décide, le logiciel suit.** Un azote à
quatre liaisons sans charge, un oxygène à trois, un carbone à cinq : ce sont des états que l'on dessine
parfois exprès — un intermédiaire, une structure de résonance, une forme limite, un oxyde d'amine dont on
n'a pas encore noté les charges. Rien n'est donc interdit, rien n'est corrigé d'office. Un simple
pictogramme apparaît dans un coin, et il dit lesquels des atomes sont concernés.

Le cas qui a motivé ce module : un nitrobenzène dessiné sans noter les charges donne le SMILES
`O=N(O)c1ccccc1`, azote neutre à quatre liaisons. Relu par un autre logiciel, il devient tout autre
chose — un azote portant un hydrogène, lié à un =O et à un OH. Le dessin n'était pas faux, mais ce qu'il
signifie une fois exporté ne correspondait plus à l'intention. Un avertissement visible évite de
découvrir l'écart après coup.
"""
from typing import Dict, List, Optional, Sequence

from lilian.chem import elements as E
def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


#: Valence usuelle de l'élément NEUTRE. Au-delà, on signale.
USUAL: Dict[str, int] = {"H": 1, "B": 3, "C": 4, "N": 3, "O": 2, "F": 1,
                         "Si": 4, "P": 3, "S": 2, "Cl": 1, "Br": 1, "I": 1, "Se": 2}

#: Éléments qui dépassent couramment leur valence usuelle sans que ce soit une anomalie : le soufre d'un
#: sulfone ou d'un sulfoxyde, le phosphore d'un phosphate, l'iode hypervalent. Les signaler ferait
#: clignoter l'avertissement sur des molécules parfaitement ordinaires, et on cesserait de le regarder.
HYPERVALENT_OK = {"S": 6, "P": 5, "Se": 6, "I": 7, "Br": 5, "Cl": 7, "Si": 6}


class Odd:
    """Un atome à la valence inhabituelle."""

    def __init__(self, index: int, el: str, charge: int, used: int, usual: int, radical: int = 0):
        self.index, self.el, self.charge = index, el, charge
        self.used, self.usual, self.radical = used, usual, radical

    @property
    def label(self) -> str:
        chg = "" if not self.charge else (" %+d" % self.charge)
        return "%s%d%s" % (self.el, self.index + 1, chg)

    def __repr__(self) -> str:
        return "<Odd %s : %d liaisons, %d attendues>" % (self.label, self.used, self.usual)

    def phrase(self) -> str:
        """Une ligne pour l'infobulle, qui dit le fait et non ce qu'il faudrait faire."""
        # CHAQUE MORCEAU EST TRADUIT AVANT D'ÊTRE ASSEMBLÉ.
        #
        # La phrase était bâtie en français puis affichée telle quelle : assemblée, elle ne
        # correspondait plus à aucune entrée de table, et l'infobulle restait française sous une
        # interface anglaise.
        mot = _tr({1: "une liaison", 2: "deux liaisons", 3: "trois liaisons",
                   4: "quatre liaisons", 5: "cinq liaisons", 6: "six liaisons",
                   7: "sept liaisons"}.get(self.used, "%d liaisons")) 
        if "%d" in mot:
            mot = mot % self.used
        etat = _tr("neutre") if not self.charge else _tr("chargé %+d") % self.charge
        return _tr("%s : %s %s en porte %s (%d d'ordinaire)") % (
            self.label, self.el, etat, mot, self.usual)


def check(mol) -> List[Odd]:
    """Liste les atomes dont le nombre de liaisons s'écarte de la valence usuelle de leur état de charge.

    On compte les liaisons par leur ORDRE : une double compte pour deux. C'est bien le nombre que la
    valence contraint, et compter les voisins laisserait passer un carbone à deux doubles et une simple.
    Les hydrogènes implicites ne sont pas comptés : ils sont justement ce que la valence restante décide.
    """
    out: List[Odd] = []
    for i, a in enumerate(getattr(mol, "atoms", [])):
        el = a.el
        usual = USUAL.get(el)
        if usual is None:
            continue                                   # métal ou élément hors table : rien à dire
        charge = int(getattr(a, "charge", 0) or 0)
        used = int(mol.valence_used(i))
        expected = usual + _charge_shift(el, charge)
        if used <= expected:
            continue
        ceiling = HYPERVALENT_OK.get(el)
        if ceiling is not None and used <= ceiling:
            continue                                   # hypervalence courante : sulfone, phosphate, iode
        out.append(Odd(i, el, charge, used, expected, int(getattr(a, "radical", 0) or 0)))
    return out


def _charge_shift(el: str, charge: int) -> int:
    """De combien la charge déplace la valence attendue — même convention que l'éditeur."""
    if charge == 0:
        return 0
    if el in ("N", "P", "O", "S", "Se"):
        return charge
    if el in ("F", "Cl", "Br", "I"):
        return charge
    if el in ("C", "Si"):
        return -abs(charge)
    if el == "B":
        return -charge
    return 0


def summary(odds: Sequence[Odd], limit: int = 6) -> str:
    """Texte de l'infobulle : ce qui est inhabituel, et pourquoi on n'empêche rien."""
    if not odds:
        return ""
    lines = ["<b>" + _tr("Valence inhabituelle") + "</b>", ""]
    for o in odds[:limit]:
        lines.append("• " + o.phrase())
    if len(odds) > limit:
        lines.append(_tr("• … et %d autre(s)") % (len(odds) - limit))
    lines += ["", _tr("Ce n'est pas une erreur : c'est peut-être voulu — une forme limite, un "
                      "intermédiaire, ou des charges qu'il reste à noter. Rien n'est modifié ni "
                      "interdit."),
              "", _tr("À savoir : exporté en SMILES, un tel atome peut être relu autrement par un "
                      "autre logiciel. Un azote neutre à quatre liaisons, par exemple, se relit "
                      "souvent comme un azote portant un hydrogène.")]
    return "<br>".join(lines)


def indices(odds: Sequence[Odd]) -> List[int]:
    return [o.index for o in odds]
