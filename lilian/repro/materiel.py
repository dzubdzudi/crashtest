# -*- coding: utf-8 -*-
"""Rédige le « Materials and Methods » d'un calcul À PARTIR DE SON SEUL CODE.

POURQUOI. Un code de reproductibilité tient en une ligne et porte tout ce qui définit un calcul :
moteur, niveau de théorie, tâche, solvant, charge, multiplicité, empreinte de la géométrie. C'est
exactement ce qu'un article doit déclarer — mais sous une forme que seul Lilian sait lire. Le
paragraphe existait déjà pour les calculs de la session en cours ; il manquait pour un code reçu
d'ailleurs : celui d'un collègue, celui d'un article, celui d'un résultat qu'on n'a plus sous la
main. On tapait alors le paragraphe à la main, en relisant le code champ par champ.

CE QUI EST ÉCRIT, ET CE QUI NE L'EST PAS. Le texte ne dit que ce que le code porte réellement. Un
code ne contient pas le nom de la molécule, ni le nombre de conformères retenus, ni la machine qui
a tourné : ces trous sont SIGNALÉS plutôt que comblés, car un paragraphe de méthodes qui invente
est pire qu'un paragraphe incomplet.
"""
from typing import Dict, List, Tuple


def _tr(s: str) -> str:
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


# À quelle famille de méthodes appartient un moteur : c'est elle qui choisit la rédaction.
FAMILLE = {
    "XTB": "dft", "PYSCF": "dft", "ORCA": "dft",
    "VINA": "dock", "SMINA": "dock", "QTAIMMM": "dock",
    "MD": "md", "OPENMM": "md",
    "SCREEN": "screen",
}

# Ce que chaque tâche demande, en toutes lettres, pour le titre du paragraphe.
TACHES = {
    "sp": "a single-point energy evaluation",
    "opt": "a geometry optimisation",
    "optfreq": "a geometry optimisation followed by a frequency analysis",
    "freq": "a harmonic frequency analysis",
    "optts": "a transition-state search",
    "irc": "an intrinsic reaction coordinate calculation",
    "neb": "a nudged elastic band calculation",
    "scan": "a relaxed potential energy surface scan",
    "nmr": "a GIAO NMR shielding calculation",
    "esp": "an electrostatic potential map",
    "fukui": "a Fukui function analysis",
    "qtaim": "a QTAIM topological analysis of the electron density",
    "dock": "molecular docking",
    "md": "a molecular dynamics simulation",
    "run": "a virtual screening run",
}


def _resultat_depuis(params: Dict, code: str) -> Dict:
    """Met le dictionnaire décodé dans la forme que `lilian.methods` attend d'un résultat."""
    moteur = str(params.get("engine") or "").upper()
    famille = FAMILLE.get(moteur, "dft")
    tache = str(params.get("task") or "").lower()
    titre = TACHES.get(tache, tache or "a calculation")
    return {"kind": famille, "title": titre, "params": dict(params), "code": code,
            "summary": {}}


def manques(params: Dict) -> List[str]:
    """Ce qu'un article doit déclarer et qu'un code ne porte pas : à compléter à la main."""
    moteur = str(params.get("engine") or "").upper()
    trous = [_tr("le nom ou la structure de départ du système étudié"),
             _tr("la version exacte des programmes employés, si elle doit être citée")]
    if FAMILLE.get(moteur) == "dft":
        trous.append(_tr("le critère de convergence retenu, s'il s'écarte du réglage par défaut"))
        if str(params.get("task") or "").lower() in ("opt", "optfreq", "freq", "optts"):
            trous.append(_tr("la température et la pression des corrections thermochimiques"))
    if FAMILLE.get(moteur) == "dock":
        trous.append(_tr("l'origine de la structure réceptrice (code PDB, résolution, traitement)"))
    if FAMILLE.get(moteur) == "md":
        trous.append(_tr("la durée totale simulée et le nombre de répétitions indépendantes"))
    return trous


def depuis_code(code: str) -> Tuple[str, List[str]]:
    """Rend (paragraphe de méthodes, liste des points à compléter à la main).

    Lève `ValueError` si le code n'est pas lisible : mieux vaut le dire que rédiger un paragraphe
    sur des réglages devinés.
    """
    from lilian import methods
    from lilian.repro import code as C
    params = C.decode(code)              # lève ValueError sur un code invalide
    texte = methods.generate([_resultat_depuis(params, code)])
    return texte, manques(params)


def texte_complet(code: str) -> str:
    """Le paragraphe, suivi de ce qu'il reste à compléter — prêt à coller dans un manuscrit."""
    texte, trous = depuis_code(code)
    if not trous:
        return texte
    lignes = [texte, "", _tr("TO BE COMPLETED BY HAND (a calculation code does not carry these):")]
    lignes += ["  - " + t for t in trous]
    return "\n".join(lignes)
