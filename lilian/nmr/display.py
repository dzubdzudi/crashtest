"""Affichage des résultats de RMN : couleurs de confiance et écriture des déplacements sur les atomes.

La prédiction empirique par table (NMRShiftDB2) a été retirée à l'étape 16 : seule la RMN quantique (GIAO, PySCF)
subsiste. Ce module garde donc uniquement ce qui sert à présenter des déplacements déjà calculés.
"""
from typing import Dict, List

from lilian.chem.molecule import Molecule

COLORS = {"qm": (40, 110, 200), "green": (30, 150, 60), "orange": (230, 130, 0), "grey": (130, 130, 130)}


def clear_notes(m: Molecule):
    """Efface les déplacements écrits sur les atomes.

    Sans cela, les valeurs en ppm restaient collées à la molécule après la fermeture du panneau RMN et se
    retrouvaient par-dessus un docking ou un calcul suivant, sans qu'on sache d'où elles venaient.
    """
    for a in m.atoms:
        a.note, a.note_color = "", None
    m.changed("geom")


def apply_notes(m: Molecule, preds: List[Dict], noyaux=None):
    """Écrit les déplacements sur les atomes : C sur le carbone, H sur chaque hydrogène.

    `noyaux` restreint l'écriture à certains noyaux (« 1H », « 13C »). Un spectre ¹H et un spectre
    ¹³C ne se lisent pas au même moment : tout afficher ensemble sur une molécule un peu grande
    donne un nuage de nombres où l'on ne trouve plus rien.
    """
    garder = None if noyaux is None else set(noyaux)
    for a in m.atoms:
        a.note, a.note_color = "", None
    for p in preds:
        if garder is not None and p.get("nucleus") not in garder:
            continue
        col = COLORS.get(p.get("conf", "qm"), COLORS["qm"])
        if p["nucleus"] == "13C":
            a = m.atoms[p["atom"]]
            a.note, a.note_color = f"{p['shift']:.1f}", col
        else:
            for j in (p["hs"] or [p["atom"]]):
                a = m.atoms[j]
                txt = f"{p['shift']:.2f}"
                if j == p["atom"] and a.note:
                    a.note += f" | {txt}"
                else:
                    a.note, a.note_color = txt, col
    m.changed("geom")
