"""Fonctions de score pour smina, dont le terme de coordination métallique de Lilian.

smina (fork libre d'AutoDock Vina ; la base de Vina est sous Apache-2.0, smina lui-même sous GPL-2.0) accepte un fichier de score personnalisé : une ligne par terme, sous la
forme « poids terme(paramètres) ». Les poids de base reproduits ici sont **exactement ceux qu'imprime smina** pour Vina
et pour Vinardo, de sorte qu'une fonction « métallo » ne diffère de Vina que par le terme ajouté.

Le terme ajouté est `atom_type_gaussian(t1=<métal>,t2=<accepteur>,o=…,w=…)` : une gaussienne sur la **distance de
surface** (distance entre noyaux moins la somme des rayons xs), comme tous les termes gaussiens de Vina.

Calibration vérifiée en exécutant smina : avec un rayon xs de 1,2 Å pour les métaux et 1,7 Å pour un oxygène
accepteur, un décalage o = −0,85 Å place le maximum du terme à **2,0–2,1 Å** entre le métal et le donneur, ce qui est
la distance de coordination usuelle.

**Honnêteté sur le poids** : −0,5 kcal/mol par contact idéal est une valeur *choisie par Lilian*, pas un paramètre
ajusté sur un jeu de complexes ni publié. Elle est réglable dans l'interface, et Lilian affiche **toujours** à côté le
score Vina standard du même complexe, pour qu'on voie ce que le terme a changé.
"""
from typing import Dict, List, Optional

def _tr(s):
    """Traduit un gabarit AVANT que les valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(s) if s else s

# Poids imprimés par smina pour sa fonction « vina » (AutoDock Vina 1.1)
VINA_TERMS: List[str] = [
    "-0.035579 gauss(o=0,_w=0.5,_c=8)",
    "-0.005156 gauss(o=3,_w=2,_c=8)",
    "0.840245 repulsion(o=0,_c=8)",
    "-0.035069 hydrophobic(g=0.5,_b=1.5,_c=8)",
    "-0.587439 non_dir_h_bond(g=-0.7,_b=0,_c=8)",
    "1.923 num_tors_div",
]
# Poids imprimés par smina pour sa fonction « vinardo »
VINARDO_TERMS: List[str] = [
    "-0.045 gauss(o=0,_w=0.8,_c=8)",
    "0.8 repulsion(o=0,_c=8)",
    "-0.035 hydrophobic(g=0,_b=2.5,_c=8)",
    "-0.6 non_dir_h_bond(g=-0.6,_b=0,_c=8)",
    "0 num_tors_div",
]

# Types d'atomes de smina (voir « smina --print_atom_types »)
METAL_TYPES = ["Zinc", "Magnesium", "Manganese", "Calcium", "Iron", "GenericMetal"]
DONOR_TYPES = ["OxygenXSAcceptor", "OxygenXSDonorAcceptor", "NitrogenXSAcceptor", "NitrogenXSDonorAcceptor",
               "SulfurAcceptor"]

DEFAULT_METAL = {"weight": -0.5, "offset": -0.85, "width": 0.4, "cutoff": 8}

# Les cases à cocher de l'interface donnent des noms de résidus PDB (ZN, MG…) ; smina veut ses noms de types.
PDB_TO_SMINA = {"ZN": "Zinc", "MG": "Magnesium", "MN": "Manganese", "CA": "Calcium",
                "FE": "Iron", "FE2": "Iron", "FE3": "Iron"}


def smina_types(metals: Optional[List[str]]) -> List[str]:
    """Types d'atomes smina correspondant aux métaux demandés ; tout métal non reconnu passe par GenericMetal.

    Sans liste (ou avec « ALL »), on prend tous les types métalliques : c'est le cas le plus courant, car on ne sait
    pas d'avance quel métal porte la structure téléchargée.
    """
    if not metals or any(str(m).upper() == "ALL" for m in metals):
        return list(METAL_TYPES)
    out: List[str] = []
    for m in metals:
        name = PDB_TO_SMINA.get(str(m).upper())
        if name is None:
            name = "GenericMetal"
        if name not in out:
            out.append(name)
    if "GenericMetal" not in out:
        out.append("GenericMetal")          # un métal typé autrement par Open Babel reste pris en compte
    return out


def metal_terms(weight: float = -0.5, offset: float = -0.85, width: float = 0.4,
                metals: Optional[List[str]] = None, cutoff: int = 8) -> List[str]:
    """Un terme gaussien par couple (métal, atome donneur du ligand)."""
    out = []
    for m in smina_types(metals):
        for a in DONOR_TYPES:
            out.append(f"{weight:g} atom_type_gaussian(t1={m},t2={a},o={offset:g},_w={width:g},_c={cutoff:d})")
    return out


def scoring_file(base: str = "vina", metal: Optional[Dict] = None, metals: Optional[List[str]] = None) -> str:
    """Contenu d'un fichier `--custom_scoring` : base Vina ou Vinardo, plus le terme métal si demandé."""
    lines = list(VINARDO_TERMS if base == "vinardo" else VINA_TERMS)
    if metal:
        o = dict(DEFAULT_METAL)
        o.update({k: v for k, v in metal.items() if v is not None})
        lines += metal_terms(float(o["weight"]), float(o["offset"]), float(o["width"]), metals, int(o["cutoff"]))
    return "\n".join(lines) + "\n"


def describe(base: str, metal: Optional[Dict]) -> str:
    """Phrase affichée dans l'interface et reprise dans le Mat & Meth."""
    name = "Vinardo" if base == "vinardo" else "Vina"
    if not metal:
        return _tr("fonction de score %s standard (telle que smina la fournit)") % name
    o = dict(DEFAULT_METAL)
    o.update({k: v for k, v in metal.items() if v is not None})
    return _tr("fonction %s + terme de coordination métallique de Lilian (%g kcal/mol par contact "
               "idéal, maximum à %.2f Å entre le métal et un donneur N/O/S, largeur %g Å). Ce poids "
               "est un choix de Lilian, pas un paramètre publié : le score Vina standard est donné "
               "à côté.") % (name, o["weight"], 2.9 + float(o["offset"]), o["width"])
