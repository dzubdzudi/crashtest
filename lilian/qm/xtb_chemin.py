# -*- coding: utf-8 -*-
"""Chemin de réaction en GFN2-xTB : bande élastique (NEB) et chemin de réaction intrinsèque (IRC).

CE QUE CHACUN RÉPOND, ET POURQUOI LES DEUX.

Un état de transition trouvé par OptTS est un point selle, et une fréquence imaginaire dit qu'on est
bien sur un col. Mais sur le col de QUELLE réaction ? Les deux outils d'ici répondent chacun à une
moitié de la question, et dans deux situations différentes :

  * la NEB part de DEUX MINIMA — le réactif et le produit — et cherche le chemin de moindre énergie
    qui les relie, donc le col entre eux. On l'emploie quand on connaît les deux bouts et qu'on
    cherche ce qu'il y a au milieu ; elle donne un bon état de transition approché, à raffiner
    ensuite par OptTS.
  * l'IRC part d'UN COL déjà trouvé et descend des deux côtés. On l'emploie dans l'autre sens :
    pour vérifier qu'un col relie bien les minima qu'on croyait, et non deux autres.

En pratique on enchaîne : NEB pour obtenir un col approché, OptTS pour le resserrer, IRC pour
vérifier ce qu'il relie. Avec GFN2 chaque étape coûte des secondes à des minutes là où une DFT
coûterait des heures, ce qui rend l'enchaînement complet praticable.

COMMENT. Ni l'un ni l'autre n'est réécrit ici : geomeTRIC sait faire les deux, et le moteur xtb
existe déjà dans `xtb_ts`. Ce module ne fait que les présenter l'un à l'autre, et rapporter le
résultat sous une forme que l'interface sait afficher et enregistrer.

LIMITE À DIRE D'EMBLÉE, la même que pour OptTS. GFN2 est semi-empirique : ses barrières sont
couramment fausses de plusieurs kcal/mol et la position du col peut être déplacée. Ce que ces
calculs donnent de solide, c'est la TOPOLOGIE du chemin — quel col relie quels minima, et par où le
système y passe. Le chiffre de la barrière, lui, demande un calcul sérieux ensuite.
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

from lilian.qm import xtb as X
from lilian.qm.xtb_ts import BOHR, moteur_xtb, molecule_geometric


def _molecule_multi(els: Sequence[str], images, dossier: Path, nom: str):
    """Objet Molecule de geomeTRIC portant PLUSIEURS images, écrit puis relu.

    Passer par un fichier plutôt que de remplir l'objet à la main : geomeTRIC en déduit aussi les
    liaisons et les fragments, et les refaire soi-même reviendrait à réécrire ce qu'il sait déjà.
    """
    from geometric.molecule import Molecule
    dossier.mkdir(parents=True, exist_ok=True)
    f = dossier / ("%s.xyz" % nom)
    blocs = []
    for k, xyz in enumerate(images):
        blocs.append(X.to_xyz(list(els), xyz, "%s image %d" % (nom, k + 1)))
    f.write_text("".join(blocs), encoding="utf-8")
    return Molecule(str(f))


def interpoler(depart, arrivee, n_images: int) -> List[np.ndarray]:
    """Images intermédiaires en ligne droite entre deux géométries.

    C'est le point de départ le plus grossier qui soit : une interpolation linéaire traverse
    volontiers les atomes les uns à travers les autres. La NEB s'en sort parce que sa première
    tâche est précisément de défaire cela ; mais sur une réaction où un cycle se forme, mieux vaut
    fournir soi-même des images intermédiaires plausibles.
    """
    a = np.asarray(depart, float).reshape(-1, 3)
    b = np.asarray(arrivee, float).reshape(-1, 3)
    if a.shape != b.shape:
        raise ValueError("le réactif et le produit n'ont pas le même nombre d'atomes : %d et %d"
                         % (len(a), len(b)))
    n = max(3, int(n_images))
    return [a + (b - a) * (k / float(n - 1)) for k in range(n)]


def bande_elastique(els: Sequence[str], depart, arrivee, reglages: X.XtbSettings, dossier,
                    n_images: int = 11, maxcyc: int = 100, ressort: float = 1.0,
                    images_fournies=None,
                    log: Callable[[str], None] = lambda s: None,
                    annule: Optional[Callable[[], bool]] = None) -> Dict:
    """Cherche le chemin de moindre énergie entre deux minima (NEB avec image grimpante).

    Rend un dictionnaire : `ok`, `chemin` (liste d'images), `energies` (kcal/mol, relatives au
    premier point), `sommet` (indice de l'image la plus haute), `appels` (nombre de calculs xtb) et
    `message`.
    """
    # `ElasticBand` ET NON `Chain`.
    #
    # `OptimizeChain` appelle `respace()`, qui demande `calc_spacings()` : cette méthode n'existe
    # que sur `ElasticBand`. Construire un `Chain` nu fait donc tomber l'optimisation au premier
    # réespacement, sur une erreur d'attribut qui ne dit rien du problème.
    from geometric.neb import ElasticBand, OptimizeChain
    from geometric.params import NEBParams

    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    images = list(images_fournies) if images_fournies else interpoler(depart, arrivee, n_images)
    mol = _molecule_multi(els, images, d, "bande")
    moteur = moteur_xtb(molecule_geometric(els, images[0], d), reglages, d, log=log, annule=annule)
    params = NEBParams(images=len(images), maxcyc=int(maxcyc), nebk=float(ressort),
                       prefix=str(d / "neb"), verbose=0)
    log("NEB : %d images, %d cycles au plus — chaque cycle coûte %d gradients"
        % (len(images), int(maxcyc), len(images)))
    try:
        depart_bande = ElasticBand(mol, moteur, str(d), params,
                                   plain=int(getattr(params, "plain", 0)))
        # LA BANDE OPTIMISÉE EST CELLE QUE `OptimizeChain` REND, pas celle qu'on lui passe.
        #
        # Elle travaille sur des copies et renvoie la dernière : lire l'objet de départ revenait à
        # lire l'interpolation linéaire telle quelle. Sur une rotation d'éthane, cela annonçait une
        # barrière de 545 kcal/mol — les images se traversent — au lieu des 3 attendues, et rien ne
        # signalait que l'optimisation n'avait pas eu lieu.
        chaine, cycles = OptimizeChain(depart_bande, moteur, params)
        log("NEB : %d cycle(s) d'optimisation" % int(cycles))
    except Exception as e:
        return {"ok": False, "chemin": None, "energies": [], "sommet": None,
                "appels": int(getattr(moteur, "appels", 0)),
                "message": "%s : %s" % (type(e).__name__, e)}
    return _resultat_chaine(chaine, moteur)


def _resultat_chaine(chaine, moteur) -> Dict:
    """Met une bande optimisée sous la forme que l'interface attend."""
    chemin, energies = [], []
    for image in getattr(chaine, "Structures", []) or []:
        xyz = np.asarray(image.M.xyzs[0], float).reshape(-1, 3)
        chemin.append(xyz)
        energies.append(float(getattr(image, "energy", 0.0)))
    if not chemin:
        return {"ok": False, "chemin": None, "energies": [], "sommet": None,
                "appels": int(getattr(moteur, "appels", 0)),
                "message": "la bande n'a produit aucune image"}
    rel = relatives_kcal(energies)
    sommet = int(np.argmax(rel)) if len(rel) else None
    return {"ok": True, "chemin": chemin, "energies": rel, "sommet": sommet,
            "appels": int(getattr(moteur, "appels", 0)),
            "message": "chemin de %d images, sommet à l'image %d"
                       % (len(chemin), (sommet or 0) + 1)}


def relatives_kcal(energies_hartree) -> List[float]:
    """Énergies relatives au PREMIER point, en kcal/mol.

    Relatives au premier et non au minimum : sur un chemin de réaction, le premier point est le
    réactif, et c'est de lui qu'on compte la barrière. Prendre le minimum déplacerait l'origine dès
    qu'un creux du chemin descend sous le réactif, et la barrière lue sur le graphe ne serait plus
    celle qu'on cite.
    """
    e = [float(x) for x in (energies_hartree or [])]
    if not e:
        return []
    return [(x - e[0]) * 627.509474 for x in e]


def sommet_de(chemin, energies):
    """Image la plus haute du chemin : le col approché, à raffiner par OptTS."""
    if not chemin or not energies:
        return None, None
    k = int(np.argmax(np.asarray(energies, float)))
    return k, chemin[k]
