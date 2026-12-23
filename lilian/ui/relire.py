"""Relecture d'un résultat déjà calculé, sans relancer quoi que ce soit.

POURQUOI CE FICHIER EXISTE
--------------------------
Un calcul qui a duré quatre heures doit pouvoir être rouvert en une seconde. C'était déjà l'intention
— chaque moteur écrit son `result.json` dans le dossier du calcul — mais un seul panneau savait le
relire, et le chemin enregistré ne permettait de toute façon pas de retrouver le dossier : il était
écrit en absolu alors que la moitié du programme qui déplace les projets le traitait comme relatif.
Un double-clic sur un résultat ne rouvrait donc rien.

LE PRINCIPE
-----------
Chaque panneau sait déjà afficher un résultat : c'est sa méthode `_finished`, appelée quand le calcul
se termine. Rouvrir, ce n'est pas écrire un second affichage — ce serait deux codes à maintenir et
deux occasions de diverger — c'est relire le fichier et appeler le MÊME affichage. Ce qui est montré
après une réouverture est donc exactement ce qui était montré à la fin du calcul.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np


def dossier_du_resultat(record: Dict) -> Tuple[Optional[Path], str]:
    """Dossier d'un résultat, ou la raison pour laquelle il est introuvable."""
    folder = (record or {}).get("folder") or ""
    if not folder:
        return None, ("ce résultat n'a pas gardé de dossier de travail.\n\n"
                      "Les calculs lancés avant la version 0.42 n'en gardaient pas toujours ; "
                      "seuls leur résumé et leur code de reproductibilité sont disponibles.")
    base = Path(folder)
    if not base.exists():
        return None, ("le dossier de ce calcul est introuvable :\n%s\n\n"
                      "S'il a été déplacé, rouvre le projet depuis son nouvel emplacement." % base)
    return base, ""


def lire_resultat(record: Dict) -> Tuple[Optional[Dict], str]:
    """`result.json` du calcul, avec ses grilles binaires s'il y en a."""
    base, pourquoi = dossier_du_resultat(record)
    if base is None:
        return None, pourquoi
    f = base / "result.json"
    if not f.exists():
        return None, ("le dossier existe mais ne contient pas de fichier de résultat :\n%s\n\n"
                      "Le calcul n'est probablement jamais allé à son terme." % base)
    try:
        res = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        return None, "fichier de résultat illisible : %s" % e
    charger_grilles(res, base)
    res.setdefault("dir", str(base))
    return res, ""


def charger_grilles(res: Dict, base: Path):
    """Remet en place les grilles volumiques, qui sont stockées à côté en binaire.

    Elles ne tiennent pas dans un JSON — une grille ESP pèse plusieurs mégaoctets — et sont donc
    écrites en `.npy`. Sans cette étape, un résultat rouvert afficherait ses nombres mais pas ses
    surfaces, et l'on croirait à un calcul incomplet.
    """
    for cle in ("esp", "fukui", "density", "orbitals"):
        meta = res.get(cle)
        if not isinstance(meta, dict):
            continue
        grilles = {}
        for nom, fichier in list(meta.items()):
            if isinstance(fichier, str) and fichier.endswith(".npy") and (base / fichier).exists():
                try:
                    grilles[nom.replace("_file", "")] = np.load(base / fichier)
                except Exception:
                    pass
        if grilles:
            meta["grids"] = grilles


def rejouer(panneau, record: Dict, avant=None) -> str:
    """Relit le résultat et le fait afficher par le panneau, via son affichage habituel.

    `avant` reçoit le résultat avant l'affichage, pour que le panneau rétablisse l'état dont son
    `_finished` a besoin (les paramètres employés, le dossier, l'horodatage). Rend "" si tout s'est
    bien passé, sinon la raison, telle qu'on peut la montrer à l'utilisateur.
    """
    res, pourquoi = lire_resultat(record)
    if res is None:
        return pourquoi
    try:
        if avant is not None:
            avant(res)
        panneau._finished(res)
    except Exception as e:
        import traceback
        return "le résultat a été relu mais n'a pas pu être affiché :\n%s\n\n%s" % (
            e, traceback.format_exc()[-800:])
    return ""


def parametres(record: Dict) -> Dict:
    """Paramètres enregistrés avec le résultat, quelle que soit la façon dont ils l'ont été."""
    p = (record or {}).get("params")
    if isinstance(p, str):
        try:
            p = json.loads(p)
        except Exception:
            p = {}
    return p if isinstance(p, dict) else {}
