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


def apply_notes(m: Molecule, preds: List[Dict], noyaux=None, selection=None):
    """Écrit les déplacements sur les atomes : C sur le carbone, H sur chaque hydrogène.

    `noyaux` restreint l'écriture à certains noyaux (« 1H », « 13C »). Un spectre ¹H et un spectre
    ¹³C ne se lisent pas au même moment : tout afficher ensemble sur une molécule un peu grande
    donne un nuage de nombres où l'on ne trouve plus rien.
    """
    garder = None if noyaux is None else set(noyaux)
    #: `selection` restreint l'écriture à certains atomes. Sur une molécule de cinquante atomes,
    #: tout afficher donne un nuage de nombres superposés où l'on ne lit plus rien : on veut
    #: pouvoir ne garder que les atomes qu'on vient de cliquer.
    vus = None if selection is None else set(selection)
    for a in m.atoms:
        a.note, a.note_color = "", None
    for p in preds:
        if garder is not None and p.get("nucleus") not in garder:
            continue
        col = COLORS.get(p.get("conf", "qm"), COLORS["qm"])
        # LE PORTE-PAROLE SE DÉDUIT, IL NE S'EXIGE PAS.
        #
        # « atom » et « hs » étaient lus en accès direct. Un résultat enregistré par une
        # version antérieure, ou importé, n'a pas forcément ces clés — et l'absence de l'une
        # d'elles faisait remonter une `KeyError` nue jusqu'à la réouverture, qui échouait
        # alors tout entière alors que les déplacements étaient là, lisibles, sur le disque.
        # Écrire les valeurs sur la molécule est un CONFORT ; ce n'est pas une raison de
        # refuser de montrer un résultat.
        porte_parole = p.get("atom")
        if porte_parole is None:
            grp = p.get("atoms") or p.get("hs") or []
            porte_parole = grp[0] if grp else None
        if p.get("nucleus") == "13C":
            # TOUS LES CARBONES DU GROUPE, PAS SEULEMENT LE REPRÉSENTANT.
            #
            # Un signal ¹³C vaut pour une CLASSE d'équivalence magnétique : les deux méthyles du
            # propane donnent une seule raie, et la prédiction ne retient qu'un atome comme
            # porte-parole du groupe — tout en gardant la liste complète dans « atoms ». Écrire
            # la valeur sur le seul porte-parole laissait donc ses équivalents nus : sur le
            # propane, un carbone sur trois restait sans chiffre, et rien n'expliquait lequel
            # ni pourquoi. Le signal est le même pour tous : il s'écrit sur tous.
            for j in (p.get("atoms") or ([porte_parole] if porte_parole is not None else [])):
                if 0 <= j < len(m.atoms) and (vus is None or j in vus):
                    a = m.atoms[j]
                    a.note, a.note_color = f"{p['shift']:.1f}", col
        else:
            for j in (p.get("hs") or p.get("atoms")
                      or ([porte_parole] if porte_parole is not None else [])):
                if vus is not None and j not in vus:
                    continue
                if not (0 <= j < len(m.atoms)):
                    continue
                a = m.atoms[j]
                txt = f"{p['shift']:.2f}"
                if j == porte_parole and a.note:
                    a.note += f" | {txt}"
                else:
                    a.note, a.note_color = txt, col
    m.changed("geom")
