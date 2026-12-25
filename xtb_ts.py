"""Recherche d'état de transition avec GFN2-xTB — l'équivalent de l'OptTS d'ORCA.

Pourquoi c'est possible, et pourquoi ça ne l'était pas avant. xtb ne sait PAS chercher un point
selle : il optimise vers un minimum, et c'est tout. Mais Lilian embarque déjà **geomeTRIC**, qui
sait le faire — `transition=True` cherche un point selle d'ordre un, par la méthode du mode suivi
(partial rational function optimization en coordonnées internes). Il manquait seulement de quoi
faire parler les deux : geomeTRIC a des moteurs pour Psi4, Gaussian, QChem et quelques autres, mais
aucun pour xtb.

C'est ce que fait ce module : un moteur geomeTRIC qui lance xtb pour chaque énergie et chaque
gradient. Le reste — coordonnées internes, hessienne par différences finies, suivi du mode
imaginaire, critères de convergence — est le travail de geomeTRIC, déjà écrit et déjà éprouvé.

Ce que ça permet, et c'est le point. Une recherche d'état de transition demande une hessienne, donc
6N calculs de gradient rien que pour démarrer, puis un gradient par pas. En DFT c'est l'affaire
d'heures ; avec GFN2 c'est l'affaire de secondes. On peut donc chercher un état de transition à la
volée, vérifier qu'il n'a qu'une fréquence imaginaire, descendre l'IRC des deux côtés pour voir à
quels minima il relie — et seulement ensuite, si la chose tient debout, refaire le point en DFT.

LIMITE À DIRE D'EMBLÉE. Un état de transition GFN2 n'est pas un état de transition de référence :
GFN2 est une méthode semi-empirique, ses barrières sont couramment fausses de plusieurs kcal/mol, et
la géométrie du col peut être déplacée. Ce qu'il donne de fiable, c'est la TOPOLOGIE du chemin — quel
col relie quels minima — et un point de départ pour un calcul sérieux. Lilian l'écrit dans le compte
rendu de chaque recherche.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from lilian.qm import xtb as X

BOHR = 0.52917721092


# ===================================================================================================
#  Lecture de ce que xtb écrit
# ===================================================================================================
def lire_gradient(texte: str) -> Tuple[float, np.ndarray]:
    """Lit un fichier `gradient` au format Turbomole, celui que `xtb --grad` écrit.

    Le fichier a cette forme ::

        $grad          cartesian gradients
          cycle =      1    SCF energy =   -76.1234567890   |dE/dxyz| = 0.012345
             0.00000000  0.00000000  0.22000000      O
             …
          -0.1234E-02   0.5678E-03  -0.9012E-04
             …
        $end

    Les coordonnées sont en bohr et le gradient en hartree par bohr. Les deux blocs ont le même
    nombre de lignes : les atomes d'abord, les dérivées ensuite — la seule façon de les distinguer
    est que les lignes d'atomes se terminent par un symbole chimique. Rend (énergie, gradient
    aplati).
    """
    energie = None
    coords: List[List[float]] = []
    grads: List[List[float]] = []
    for ligne in texte.splitlines():
        s = ligne.strip()
        if not s or s.startswith("$"):
            continue
        if "SCF energy" in s:
            m = re.search(r"SCF energy\s*=\s*(-?\d+\.\d+)", s)
            if m:
                energie = float(m.group(1))
            continue
        morceaux = s.replace("D", "E").split()
        if len(morceaux) == 4 and not _nombre(morceaux[3]):
            # ligne d'atome : x y z El
            try:
                coords.append([float(x) for x in morceaux[:3]])
            except ValueError:
                pass
            continue
        if len(morceaux) == 3 and all(_nombre(x) for x in morceaux):
            grads.append([float(x) for x in morceaux])
    if energie is None:
        raise ValueError("le fichier gradient ne porte pas d'énergie")
    if not grads:
        raise ValueError("le fichier gradient ne porte aucune dérivée")
    if coords and len(coords) != len(grads):
        raise ValueError("le fichier gradient a %d atomes et %d dérivées"
                         % (len(coords), len(grads)))
    return energie, np.asarray(grads, float).ravel()


def _nombre(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


# ===================================================================================================
#  Le moteur geomeTRIC
# ===================================================================================================
def _base_engine():
    from geometric.engine import Engine
    return Engine


class MoteurXtb:
    """Moteur geomeTRIC qui fait calculer xtb. Construit par `moteur_xtb`, jamais directement.

    La classe de base de geomeTRIC n'est pas importée au chargement du module : elle ferait de
    `lilian.qm.xtb_ts` un module qui refuse de s'importer quand geomeTRIC manque, alors qu'il n'y a
    aucune raison — les tests de lecture de gradient, eux, n'en ont pas besoin.
    """


def moteur_xtb(molecule, reglages: X.XtbSettings, dossier: Path,
               log: Callable[[str], None] = lambda s: None,
               annule: Optional[Callable[[], bool]] = None):
    """Fabrique un moteur geomeTRIC qui lance xtb pour chaque énergie et chaque gradient."""
    Engine = _base_engine()

    class _Moteur(Engine):
        def __init__(self, mol):
            super().__init__(mol)
            self.appels = 0
            self.dossier = Path(dossier)
            self.reglages = reglages
            self.els = list(mol.elem)

        def calc_new(self, coords, dirname):
            """coords : (3N,) en BOHR. Rend énergie en hartree et gradient en hartree/bohr."""
            if annule is not None and annule():
                raise RuntimeError("calcul interrompu")
            self.appels += 1
            travail = self.dossier / ("grad_%05d" % self.appels)
            xyz_ang = np.asarray(coords, float).reshape(-1, 3) * BOHR
            texte = X.to_xyz(self.els, xyz_ang, "gradient %d" % self.appels)
            args = X.base_args(self.reglages, self.els) + ["--grad"]
            r = X.run(travail, args, texte, cores=self.reglages.cores,
                      log=lambda s: None, cancel=annule)
            f = travail / "gradient"
            if r.code != 0 or not f.exists():
                raise RuntimeError("xtb n'a pas produit de gradient (code %s). Dernières lignes :\n%s"
                                   % (r.code, "\n".join(r.out.splitlines()[-8:])))
            e, g = lire_gradient(f.read_text(encoding="utf-8", errors="replace"))
            if len(g) != len(coords):
                raise RuntimeError("gradient de %d valeurs pour %d coordonnées"
                                   % (len(g), len(coords)))
            # LE DOSSIER EST EFFACÉ APRÈS LECTURE. Une recherche d'état de transition demande
            # 6N + quelques dizaines d'appels : sur une molécule de trente atomes, cela fait plus de
            # deux cents dossiers, chacun avec la sortie complète de xtb. Garder le dernier suffit
            # pour comprendre un échec.
            if self.appels > 1:
                shutil.rmtree(self.dossier / ("grad_%05d" % (self.appels - 1)), ignore_errors=True)
            if self.appels % 10 == 0:
                log("  %d gradients calculés" % self.appels)
            return {"energy": float(e), "gradient": np.asarray(g, float)}

        def copy_scratch(self, src, dest):
            return                 # xtb ne garde rien entre deux appels : il n'y a rien à recopier

    return _Moteur(molecule)


# ===================================================================================================
#  Recherche d'état de transition
# ===================================================================================================
#: Ce que geomeTRIC accepte comme moment de calcul de la hessienne.
QUAND_HESSIENNE = ("never", "first", "last", "first+last", "each", "stop")


def molecule_geometric(els: Sequence[str], xyz_ang, dossier: Path):
    """Construit l'objet Molecule de geomeTRIC depuis un xyz écrit sur le disque.

    Passer par un fichier plutôt que de remplir l'objet à la main : geomeTRIC en déduit aussi les
    liaisons et les fragments, et le faire soi-même reviendrait à réécrire ce qu'il sait déjà.
    """
    from geometric.molecule import Molecule
    dossier.mkdir(parents=True, exist_ok=True)
    f = dossier / "depart.xyz"
    f.write_text(X.to_xyz(list(els), xyz_ang, "depart"), encoding="utf-8")
    return Molecule(str(f))


def chercher_ts(els: Sequence[str], xyz_ang, reglages: X.XtbSettings, dossier,
                maxiter: int = 300, hessienne: str = "first",
                contraintes: str = "", coords: str = "tric",
                log: Callable[[str], None] = lambda s: None,
                annule: Optional[Callable[[], bool]] = None) -> Dict:
    """Cherche un point selle d'ordre un à partir de `xyz_ang`, avec xtb pour moteur.

    C'est l'équivalent de l'OptTS d'ORCA : geomeTRIC suit le mode propre de plus basse courbure de la
    hessienne et monte dessus tout en descendant selon les autres. La hessienne de départ est
    calculée par différences finies du gradient — 6N appels à xtb, ce qui est précisément ce que
    GFN2 rend abordable.

    `contraintes` est un texte au format de geomeTRIC (`$freeze\\ndistance 1 2\\n`) ou vide.

    Rend {"ok", "xyz", "energie", "appels", "iterations", "message"}.
    """
    from geometric.internal import (CartesianCoordinates, DelocalizedInternalCoordinates,
                                    PrimitiveInternalCoordinates)
    from geometric.optimize import Optimize
    from geometric.params import OptParams

    if hessienne not in QUAND_HESSIENNE:
        raise ValueError("hessienne doit être l'une de %s" % (QUAND_HESSIENNE,))
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    mol = molecule_geometric(els, xyz_ang, d)
    moteur = moteur_xtb(mol, reglages, d, log=log, annule=annule)

    cons, cons_vals = None, None
    if contraintes.strip():
        from geometric.internal import parse_constraints
        cons, cons_vals = parse_constraints(mol, contraintes)

    params = OptParams(transition=True, hessian=hessienne, maxiter=int(maxiter),
                       xyzout=str(d / "optts.xyz"), check=0, verbose=0)
    fabrique = {"tric": DelocalizedInternalCoordinates,
                "prim": PrimitiveInternalCoordinates,
                "cart": CartesianCoordinates}[coords]
    if fabrique is DelocalizedInternalCoordinates:
        IC = fabrique(mol, build=True, connect=False, addcart=False,
                      constraints=cons, cvals=cons_vals[0] if cons_vals else None)
    else:
        IC = fabrique(mol, connect=False, addcart=False,
                      constraints=cons, cvals=cons_vals[0] if cons_vals else None)

    log("recherche d'état de transition : %d atomes, hessienne « %s », au plus %d pas"
        % (len(els), hessienne, maxiter))
    log("la hessienne de départ coûte %d gradients ; c'est ce que GFN2 rend abordable"
        % (6 * len(els)))
    xyz0 = np.asarray(mol.xyzs[0], float).ravel() / BOHR
    try:
        opt = Optimize(xyz0, mol, IC, moteur, str(d), params, print_info=False)
    except Exception as e:
        return {"ok": False, "xyz": None, "energie": None,
                "appels": int(getattr(moteur, "appels", 0)), "iterations": 0,
                "message": "%s : %s" % (type(e).__name__, e)}
    # `Optimize` rend la trajectoire ; la dernière image est le résultat.
    xyz = np.asarray(opt.xyzs[-1], float).reshape(-1, 3)
    energies = list(getattr(opt, "qm_energies", []) or [])
    return {"ok": True, "xyz": xyz, "energie": float(energies[-1]) if energies else None,
            "appels": int(moteur.appels), "iterations": len(opt.xyzs),
            "message": "point selle atteint en %d pas et %d gradients"
                       % (len(opt.xyzs), moteur.appels)}


def verifier_ts(els: Sequence[str], xyz_ang, reglages: X.XtbSettings, dossier,
                log: Callable[[str], None] = lambda s: None,
                annule: Optional[Callable[[], bool]] = None) -> Dict:
    """Calcule les fréquences au point trouvé et dit si c'est VRAIMENT un état de transition.

    Un point selle d'ordre un a exactement UNE fréquence imaginaire. Zéro veut dire qu'on est tombé
    sur un minimum, deux ou plus qu'on est sur un col d'ordre supérieur, qui ne relie rien de
    chimiquement sensé. Ne pas le vérifier, c'est publier un minimum en l'appelant état de
    transition — et cela se voit tout de suite quand quelqu'un refait le calcul.
    """
    d = Path(dossier) / "freq"
    args = X.base_args(reglages, list(els)) + ["--ohess"]
    if reglages.tight:
        args += ["tight"]
    r = X.run(d, args, X.to_xyz(list(els), xyz_ang, "verification"),
              cores=reglages.cores, log=log, cancel=annule)
    f = d / "g98.out"
    vibs = X.parse_g98(f.read_text(encoding="utf-8", errors="replace"),
                       len(els)) if f.exists() else []
    if not vibs:
        f2 = d / "vibspectrum"
        if f2.exists():
            vibs = X.parse_vibspectrum(f2.read_text(encoding="utf-8", errors="replace"))
    imag, molles = X.classify_imag(vibs)
    if imag == 1:
        verdict = "C'est un état de transition : une seule fréquence imaginaire."
    elif imag == 0:
        verdict = ("Ce n'est PAS un état de transition : aucune fréquence imaginaire. "
                   "La recherche est retombée sur un minimum.")
    else:
        verdict = ("Ce n'est pas un état de transition d'ordre un : %d fréquences imaginaires. "
                   "Un col d'ordre supérieur ne relie pas deux minima." % imag)
    return {"ok": r.code == 0, "vibs": vibs, "n_imag": int(imag), "n_molles": int(molles),
            "verdict": verdict,
            "frequence_imaginaire": float(vibs[0].freq) if vibs and vibs[0].freq < 0 else None}


def descendre_irc(els: Sequence[str], xyz_ang, reglages: X.XtbSettings, dossier,
                  direction: str = "both", maxiter: int = 100,
                  log: Callable[[str], None] = lambda s: None,
                  annule: Optional[Callable[[], bool]] = None) -> Dict:
    """Descend le chemin de réaction des deux côtés du col (IRC).

    C'est la vérification qui compte vraiment : un état de transition n'a de sens que par les deux
    minima qu'il relie. Une fréquence imaginaire dit qu'on est sur un col ; l'IRC dit sur le col de
    QUELLE réaction. geomeTRIC sait le faire, et avec GFN2 cela reste de l'ordre de la minute.
    """
    from geometric.internal import DelocalizedInternalCoordinates
    from geometric.optimize import Optimize
    from geometric.params import OptParams

    if direction not in ("forward", "backward", "both"):
        raise ValueError("direction doit être forward, backward ou both")
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    mol = molecule_geometric(els, xyz_ang, d)
    moteur = moteur_xtb(mol, reglages, d, log=log, annule=annule)
    params = OptParams(irc=True, irc_direction=direction, hessian="first",
                       maxiter=int(maxiter), xyzout=str(d / "irc.xyz"), check=0, verbose=0)
    IC = DelocalizedInternalCoordinates(mol, build=True, connect=False, addcart=False)
    log("IRC %s : la hessienne de départ coûte %d gradients" % (direction, 6 * len(els)))
    try:
        opt = Optimize(np.asarray(mol.xyzs[0], float).ravel() / BOHR, mol, IC, moteur,
                       str(d), params, print_info=False)
    except Exception as e:
        return {"ok": False, "chemin": None, "appels": int(getattr(moteur, "appels", 0)),
                "message": "%s : %s" % (type(e).__name__, e)}
    chemin = [np.asarray(x, float).reshape(-1, 3) for x in opt.xyzs]
    energies = [float(e) for e in (getattr(opt, "qm_energies", []) or [])]
    return {"ok": True, "chemin": chemin, "energies": energies,
            "appels": int(moteur.appels),
            "message": "chemin de %d images" % len(chemin)}
