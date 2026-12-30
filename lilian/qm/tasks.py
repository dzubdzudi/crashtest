"""Tâches de calcul (xtb et PySCF) : fonctions pures exécutées dans un thread, sans aucune dépendance à Qt.

Chaque tâche reçoit un contexte (`Ctx`) et renvoie un dict de résultats que l'interface applique ensuite à la molécule.
"""
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

from lilian.qm import pyscfrun, xtb
def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


HARTREE_EV = 27.211386245988


@dataclass
class Ctx:
    elements: List[str]
    coords: np.ndarray                              # (n, 3) Å
    bonds: List[Tuple[int, int]]
    workdir: Path
    log: Callable[[str], None] = lambda s: None
    progress: Callable[[float, str], None] = lambda f, s: None
    cancel: Callable[[], bool] = lambda: False
    holder: list = field(default_factory=list)      # processus en cours (pour l'arrêt)


def _xyz(ctx: Ctx, coords=None) -> str:
    return xtb.to_xyz(ctx.elements, ctx.coords if coords is None else coords, "Lilian")


def _read_xyz(path: Path, n: int) -> Optional[np.ndarray]:
    if not path.exists():
        return None
    atoms = xtb.parse_xyz_coords(path.read_text(encoding="utf-8", errors="replace"))
    return np.array([[a[1], a[2], a[3]] for a in atoms]) if len(atoms) == n else None


#: Écart maximal, en ångströms, sous lequel une contrainte est tenue POUR EXACTE.
#
# Le rappel est harmonique : sa pénalité vaut 0,5·k·Δ². Le profil s'affiche au dixième de kJ/mol
# près ; on exige que la pénalité reste sous le centième de cette précision, pour les DEUX unités
# dans lesquelles un moteur peut exprimer k — Eh/Å² et Eh/bohr². C'est ce qui rend le raisonnement
# valable sans connaître cette unité, et c'est pourquoi la tolérance est si serrée : une valeur
# confortable à lire, 2·10⁻³ Å, laissait déjà passer un cinquième de la dernière décimale.
TOLERANCE_CONTRAINTE_A = 3e-4
#: Écart maximal toléré, en hartree, entre l'énergie de l'optimisation et le point simple.
ECART_RESSORT_EH = 1e-6
#: Nombre d'images calculées des DEUX façons au début d'un scan, avant d'accorder sa confiance.
CONTROLES_DE_DEPART = 3


def _contraintes_tenues(geom, contraintes) -> bool:
    """Chaque distance imposée est-elle atteinte à `TOLERANCE_CONTRAINTE_A` près ?

    Sous cette tolérance, la pénalité du ressort est négligeable devant la précision affichée, et
    l'énergie de l'optimisation vaut celle du système seul. Au-dessus, elle ne la vaut pas, et
    aucune économie n'est permise.
    """
    g = np.asarray(geom, float)
    for i, j, cible in contraintes:
        if cible is None:
            return False
        d = float(np.linalg.norm(g[i] - g[j]))
        if abs(d - float(cible)) > TOLERANCE_CONTRAINTE_A:
            return False
    return True


def _tight(s: xtb.XtbSettings, key: str) -> List[str]:
    return [key, "tight"] if s.tight else [key]


def _chdict(q) -> Dict[str, List[float]]:
    """(Mulliken, CM5) -> {"Mulliken": [...], "CM5": [...]} sans les listes vides."""
    out = {}
    if q[0]:
        out["Mulliken"] = list(q[0])
    if q[1]:
        out["CM5"] = list(q[1])
    return out


def _energies(out: str) -> Dict[str, Optional[float]]:
    return {"E": xtb.grab(out, "TOTAL ENERGY"), "H": xtb.grab(out, "TOTAL ENTHALPY"),
            "G": xtb.grab(out, "TOTAL FREE ENERGY")}


def molden_after(ctx: Ctx, s: xtb.XtbSettings, coords=None) -> Optional[str]:
    """Fichier molden au terme de N'IMPORTE QUEL calcul xtb, pour que les lobes soient toujours disponibles.

    L'utilisateur ne devrait pas avoir à relancer un calcul « Orbitales » après une optimisation : un point simple
    supplémentaire avec `--molden` coûte une fraction de seconde à l'échelle de xtb. GFN-FF est un champ de force :
    il n'y a pas d'orbitales, on ne tente rien.
    """
    if "gfnff" in s.level:
        return None
    try:
        sub = ctx.workdir / "molden_final"
        r = xtb.run(sub, xtb.base_args(s, ctx.elements) + ["--molden"], _xyz(ctx, coords), {}, s.cores,
                    lambda _l: None, ctx.cancel, ctx.holder)
        f = sub / "molden.input"
        if r.code == 0 and f.exists():
            return f.read_text(encoding="utf-8", errors="replace")
    except Exception:
        pass
    return None


# =========================================================================== xtb
def xtb_opt(ctx: Ctx, s: xtb.XtbSettings, key: str = "--opt", molden: bool = True) -> Dict:
    args = xtb.base_args(s, ctx.elements) + _tight(s, key) + ["--input", "opt.inp"]
    r = xtb.run(ctx.workdir, args, _xyz(ctx), {"opt.inp": xtb.opt_input(s)}, s.cores, ctx.log, ctx.cancel, ctx.holder)
    new = _read_xyz(ctx.workdir / "xtbopt.xyz", len(ctx.elements))
    res = {"kind": "opt", "code": r.code, "out": r.out, "coords": new, "args": args, "dir": str(ctx.workdir)}
    res.update(_energies(r.out))
    res["charges"] = _chdict(xtb.parse_charges(r.out, ctx.workdir, len(ctx.elements)))
    res["converged"] = "GEOMETRY OPTIMIZATION CONVERGED" in r.out
    if r.code != 0 or new is None:
        res["error"] = _fail(r)
    elif molden:
        res["molden"] = molden_after(ctx, s, new)
    return res


# Causes d'arrêt connues de xtb, et ce qu'il faut en faire. Sans cette table, l'interface affichait les trois
# dernières lignes de la sortie, qui sont la pile d'appels du programme (« #5 0xc4d3dda6 in ??? ») : illisible,
# et surtout muet sur la cause réelle, écrite quelques dizaines de lignes plus haut.
XTB_REASONS = [
    ("SCF not converged",
     "le champ auto-cohérent n'a pas convergé. C'est fréquent pour un ion isolé en phase gaz : la densité est "
     "diffuse. Essaie un solvant implicite (ALPB) dans les réglages, ou relâche la convergence."),
    ("Electronic structure method terminated",
     "la méthode électronique s'est arrêtée : géométrie trop contrainte, atomes superposés, ou charge et "
     "multiplicité incompatibles."),
    ("could not be read", "fichier d'entrée illisible par xtb."),
    ("Number of electrons", "le nombre d'électrons ne s'accorde pas avec la multiplicité demandée : vérifie la "
                            "charge et la multiplicité dans Extras."),
    ("no atoms", "aucun atome transmis à xtb."),
    ("-1- restart_readRestart", "fichier de reprise d'un calcul précédent incompatible : relance le calcul."),
]


def pct_label(k: int, n: int, elapsed: float) -> str:
    """« 37/120 — 31 % — reste ≈ 4 min », le même libellé pour tous les scans.

    Un scan long et un calcul bloqué se ressemblent beaucoup quand rien n'avance à l'écran. Le
    pourcentage dit que ça progresse, l'estimation dit s'il faut attendre ou aller faire autre chose.
    """
    # CHAQUE GABARIT EST TRADUIT PUIS FORMATÉ.
    #
    # Formatés d'abord, ces textes portaient déjà un nombre : plus aucune entrée de table ne leur
    # correspondait, et « reste ≈ 40 s » restait français sous une interface anglaise.
    frac = k / max(1, n)
    rest = ""
    if k:
        left = elapsed / k * (n - k)
        duree = (_tr("%.0f s") % left) if left < 90 else (_tr("%.0f min") % (left / 60.0))
        rest = _tr(" — reste ≈ %s") % duree
    return _tr("%d/%d — %.0f %%%s") % (k, n, 100.0 * frac, rest)


def _fail(r: xtb.RunResult) -> str:
    out = r.out or ""
    for key, why in XTB_REASONS:
        if key in out:
            return "xtb n'a pas pu finir : %s" % why
    # Aucune cause connue : on remonte les dernières lignes UTILES, en écartant la pile d'appels, qui n'apprend
    # rien à l'utilisateur.
    skip = ("#", "at ../", "Backtrace", "Error termination", "ERROR STOP")
    useful = [l.strip() for l in out.splitlines()
              if l.strip() and not l.strip().startswith(skip)]
    return "xtb : code %d — %s" % (r.code, " | ".join(useful[-3:]) if useful else "aucun message exploitable")


def xtb_freq(ctx: Ctx, s: xtb.XtbSettings) -> Dict:
    res = xtb_opt(ctx, s, "--ohess")      # produit déjà le molden de la géométrie finale
    n = len(ctx.elements)
    g98 = ctx.workdir / "g98.out"
    vibs = xtb.parse_g98(g98.read_text(encoding="utf-8", errors="replace"), n) if g98.exists() else []
    if not vibs and (ctx.workdir / "vibspectrum").exists():
        vibs = xtb.parse_vibspectrum((ctx.workdir / "vibspectrum").read_text(encoding="utf-8", errors="replace"))
    res["kind"] = "freq"
    res["vibs"] = vibs
    res["n_imag"] = xtb.count_imag(vibs)
    return res


def xtb_esp_freq(ctx: Ctx, s: xtb.XtbSettings, n_pot: int = 64) -> Dict:
    """Optimisation, fréquences ET carte ESP — les trois, parce que les trois ont été demandés.

    POURQUOI CETTE TÂCHE EXISTE. Les mots-clés cochés sont ramenés à UNE tâche de moteur, et la
    règle qui faisait cette réduction examinait « esp » avant « freq » : cocher optimisation,
    fréquences et ESP donnait donc `esp_opt`, et les fréquences étaient abandonnées EN SILENCE. On
    lançait un hessien, on attendait, et il n'y avait pas de spectre — sans le moindre message pour
    dire qu'on ne l'avait jamais calculé. Un calcul qui ne fait pas ce qu'on lui a demandé doit au
    minimum le dire ; ici il peut faire mieux, et le faire.

    L'ordre est celui qui coûte le moins : `--ohess` optimise et calcule le hessien en une seule
    exécution, puis la carte ESP se construit sur la géométrie finale, SANS la réoptimiser — elle
    l'est déjà, et la refaire serait payer deux fois la même chose.
    """
    f = xtb_freq(ctx, s)
    if f.get("error"):
        return f
    ctx2 = Ctx(ctx.elements, f.get("coords", ctx.coords), ctx.bonds, ctx.workdir, ctx.log,
               ctx.progress, ctx.cancel, ctx.holder)
    e = xtb_esp(ctx2, s, preopt=False, n_pot=n_pot)
    if e.get("error"):
        # La carte a échoué, les fréquences sont bonnes : on rend ce qui a été obtenu, en le disant.
        f["esp_error"] = e["error"]
        f.setdefault("notes", []).append(
            "La carte ESP n'a pas pu être construite ; les fréquences, elles, sont valides : %s"
            % e["error"])
        return f
    # Le résultat porte LES DEUX : l'affichage se règle sur les clés présentes, pas sur un nom de
    # tâche, si bien qu'un résultat composé remplit l'onglet ESP et l'onglet infrarouge.
    e.update({k: v for k, v in f.items() if k in ("vibs", "n_imag", "thermo", "zpe", "gibbs")})
    e["kind"] = "esp"
    e["aussi"] = "freq"
    return e


def xtb_orbitals(ctx: Ctx, s: xtb.XtbSettings, preopt: bool = True) -> Dict:
    if preopt:
        ctx.progress(-1, "Optimisation préalable…")
        o = xtb_opt(ctx, s, molden=False)
        if o.get("error"):
            return o
        ctx = Ctx(ctx.elements, o["coords"], ctx.bonds, ctx.workdir, ctx.log, ctx.progress, ctx.cancel, ctx.holder)
    ctx.progress(-1, "Point simple (molden)…")
    r = xtb.run(ctx.workdir, xtb.base_args(s, ctx.elements) + ["--molden"], _xyz(ctx), {}, s.cores,
                ctx.log, ctx.cancel, ctx.holder)
    f = ctx.workdir / "molden.input"
    res = {"kind": "orbitals", "code": r.code, "out": r.out, "coords": ctx.coords,
           "molden": f.read_text(encoding="utf-8", errors="replace") if f.exists() else None, "charges": _chdict(xtb.parse_charges(r.out, ctx.workdir, len(ctx.elements)))}
    res.update(_energies(r.out))
    if r.code != 0 or not res["molden"]:
        res["error"] = "Orbitales : fichier molden illisible. " + _fail(r)
    return res


def xtb_esp(ctx: Ctx, s: xtb.XtbSettings, preopt: bool = True, n_pot: int = 64) -> Dict:
    """Carte du potentiel électrostatique au niveau GFN2.

    POURQUOI C'EST NOUVEAU. L'ESP demandait PySCF, dont les intégrales à trois centres coûtent des
    minutes. Ici la fonction d'onde arrive en une fraction de seconde et le potentiel se calcule par
    convolution de Fourier sur la grille : la carte est là avant qu'on ait fini de la demander. Elle
    est moins exacte qu'une carte DFT — GFN2 est semi-empirique — mais elle sort du même rendu, avec
    la même échelle de couleurs, et elle suffit largement à voir OÙ la molécule est riche et où elle
    est pauvre, ce qui est la question qu'on pose à une carte ESP.

    Le résultat a exactement la forme de celui de PySCF : l'affichage n'a rien à savoir de la
    différence.
    """
    from lilian.qm import xtb_esp as E
    if preopt:
        ctx.progress(-1, "Optimisation préalable…")
        o = xtb_opt(ctx, s, molden=False)
        if o.get("error"):
            return o
        ctx = Ctx(ctx.elements, o["coords"], ctx.bonds, ctx.workdir, ctx.log, ctx.progress,
                  ctx.cancel, ctx.holder)
    ctx.progress(-1, "Fonction d'onde (molden)…")
    r = xtb.run(ctx.workdir, xtb.base_args(s, ctx.elements) + ["--molden"], _xyz(ctx), {}, s.cores,
                ctx.log, ctx.cancel, ctx.holder)
    f = ctx.workdir / "molden.input"
    res = {"kind": "esp", "code": r.code, "out": r.out, "coords": ctx.coords}
    res.update(_energies(r.out))
    if r.code != 0 or not f.exists():
        res["error"] = "Carte ESP : xtb n'a pas écrit de fonction d'onde. " + _fail(r)
        return res
    res["molden"] = f.read_text(encoding="utf-8", errors="replace")
    from lilian.qm.orbitals import parse_molden
    md = parse_molden(res["molden"])
    if md is None:
        res["error"] = "Carte ESP : fichier molden illisible."
        return res
    ctx.progress(-1, "Potentiel électrostatique…")
    try:
        carte = E.carte_esp(md, n_pot=int(n_pot), log=ctx.log)
    except ValueError as e:
        res["error"] = str(e)
        return res
    res["esp"] = E.ecrire(ctx.workdir, carte)
    ctx.log("ESP GFN2 : de %.1f à %.1f kcal/mol sur la grille"
            % (carte["pot_min"] * 627.5094740631, carte["pot_max"] * 627.5094740631))
    ctx.log("Rappel : GFN2 est semi-empirique. La carte situe correctement les régions riches et "
            "pauvres en électrons ; ses valeurs absolues ne valent pas celles d'un calcul DFT.")
    return res


def xtb_optts(ctx: Ctx, s: xtb.XtbSettings, maxiter: int = 300, verifier: bool = True,
              irc: str = "") -> Dict:
    """Recherche d'état de transition au niveau GFN2, puis vérification par les fréquences.

    xtb ne sait pas chercher un point selle ; geomeTRIC, déjà embarqué, le sait. Ce sont les deux
    que ce module fait parler ensemble. La hessienne de départ coûte 6N gradients, ce qui est
    précisément ce que GFN2 rend abordable.

    `verifier` enchaîne les fréquences : un état de transition non vérifié n'en est pas un. `irc`
    vaut "", "forward", "backward" ou "both" pour descendre ensuite le chemin de réaction.
    """
    # LE CALCUL PART DANS L'ENVIRONNEMENT DES MOTEURS, où geomeTRIC se trouve.
    #
    # Il était fait dans le processus de Lilian, qui n'embarque que PySide6, numpy et RDKit :
    # l'import de geomeTRIC y réussissait sur une machine de développement et échouait sur toute
    # installation réelle, avec « No module named 'geometric' ».
    from lilian.qm import cheminrun
    ctx.progress(-1, "Recherche de l'état de transition…")
    found = cheminrun.run("optts", ctx.elements, ctx.coords, s, ctx.workdir / "ts",
                          log=ctx.log, annule=ctx.cancel, maxiter=int(maxiter))
    energies = found.get("energies") or []
    res = {"kind": "optts", "code": 0 if found.get("ok") else 1, "out": found.get("message", ""),
           "coords": (np.asarray(found["coords"], float) if found.get("ok") and found.get("coords")
                      is not None else ctx.coords),
           "E": float(energies[-1]) if energies else None, "appels_xtb": found.get("appels"),
           "iterations": found.get("iterations")}
    found = dict(found)
    found["ok"] = bool(found.get("ok"))
    found.setdefault("message", "")
    if not found["ok"]:
        res["error"] = "Recherche d'état de transition : " + found["message"]
        return res
    ctx.log(found["message"])
    if verifier:
        ctx.progress(-1, "Fréquences : est-ce vraiment un état de transition ?")
        v = T.verifier_ts(ctx.elements, res["coords"], s, ctx.workdir / "ts",
                          log=ctx.log, annule=ctx.cancel)
        res["vibs"] = v.get("vibs") or []
        res["n_imag"] = v.get("n_imag")
        res["verdict"] = v.get("verdict")
        ctx.log(v.get("verdict", ""))
        # ON NE CACHE PAS UN ÉCHEC DE NATURE. Si le point n'a pas exactement une fréquence
        # imaginaire, ce n'est pas un état de transition, et le dire est tout l'intérêt de la
        # vérification. Le résultat reste consultable : la géométrie peut servir de départ ailleurs.
        if v.get("n_imag") != 1:
            res["avertissement"] = v.get("verdict")
    if irc:
        ctx.progress(-1, "Chemin de réaction (IRC)…")
        p = T.descendre_irc(ctx.elements, res["coords"], s, ctx.workdir / "irc",
                            direction=irc, log=ctx.log, annule=ctx.cancel)
        if p.get("ok"):
            res["irc"] = {"energies": p.get("energies"), "n_images": len(p.get("chemin") or [])}
            ctx.log("IRC : " + p["message"])
        else:
            ctx.log("IRC non abouti : " + str(p.get("message")))
    ctx.log("Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas "
            "une barrière de référence. Refaire le point en DFT avant d'annoncer une énergie "
            "d'activation.")
    return res


def _longueurs_cumulees(chemin) -> List[float]:
    """Abscisse curviligne du chemin, en ångströms.

    Un chemin de réaction n'a pas de « distance » unique à porter en abscisse : c'est toute la
    géométrie qui change. On prend donc la longueur parcourue depuis le réactif — la somme des
    écarts quadratiques entre images successives — qui est la coordonnée de réaction naturelle et
    se lit comme une distance.
    """
    out = [0.0]
    for a, b in zip(chemin, chemin[1:]):
        d = np.asarray(b, float) - np.asarray(a, float)
        out.append(out[-1] + float(np.sqrt(np.mean(np.sum(d * d, axis=1)))))
    return out


def _chemin_en_scan(kind: str, chemin, energies_kcal, extra=None) -> Dict:
    """Met un chemin de réaction sous la FORME D'UN SCAN.

    Un chemin de réaction est un scan le long d'une coordonnée de réaction : même courbe, même
    animation image par image, mêmes exports. Lui donner la forme d'un scan lui fait hériter de
    tout cela d'un coup, au lieu de redessiner un graphe, un curseur et trois boutons qui existent
    déjà et que l'utilisateur sait déjà employer.
    """
    res = {"kind": "scan", "frames": [np.asarray(x, float) for x in chemin],
           "energies": [float(e) / 627.509474 for e in energies_kcal],
           "dists": _longueurs_cumulees(chemin),
           "converged": len(chemin), "failed": 0, "out": "", "chemin_kind": kind}
    res.update(extra or {})
    return res


def xtb_neb(ctx: Ctx, s: xtb.XtbSettings, produit, n_images: int = 11, maxcyc: int = 100,
            ressort: float = 1.0, grimpante: bool = True) -> Dict:
    """Bande élastique entre la géométrie affichée (réactif) et un produit fourni.

    Rend le chemin sous la forme d'un scan : la courbe, l'animation et les exports sont ceux du
    scan relaxé. Le sommet de la bande est le col approché, à resserrer ensuite par OptTS.
    """
    from lilian.qm import cheminrun
    from lilian.qm.xtb_chemin import interpoler
    ctx.progress(-1, "Bande élastique : chemin de moindre énergie…")
    try:
        images = interpoler(ctx.coords, produit, int(n_images))
    except ValueError as e:
        return {"kind": "scan", "error": "Bande élastique : %s" % e}
    r = cheminrun.run("neb", ctx.elements, ctx.coords, s, ctx.workdir / "neb",
                      log=ctx.log, annule=ctx.cancel, images=images,
                      maxcyc=int(maxcyc), ressort=float(ressort), grimpante=bool(grimpante))
    if r.get("ok"):
        # Les énergies arrivent en hartree : la forme de scan les attend relatives, en kcal/mol.
        from lilian.qm.xtb_chemin import relatives_kcal, sommet_de
        r["energies"] = relatives_kcal(r["energies"])
        r["sommet"] = sommet_de(r["chemin"], r["energies"])[0]
    if not r.get("ok"):
        return {"kind": "scan", "error": "Bande élastique : " + str(r.get("message"))}
    ctx.log(r["message"])
    ctx.log("Rappel : la bande donne un col APPROCHÉ. Passe-le en OptTS pour le resserrer, puis "
            "vérifie-le par ses fréquences.")
    notes = ["Le sommet de la bande est l'image %d : c'est le col approché."
             % ((r.get("sommet") or 0) + 1)]
    notes.extend(_mise_en_garde_barriere(r["energies"], ctx.elements))
    # LES ÉLÉMENTS VOYAGENT AVEC LE CHEMIN.
    #
    # Un scan ordinaire porte sur la molécule affichée : ses coordonnées suffisent, l'écran sait
    # déjà de quels atomes il s'agit. Une bande élastique, elle, part de deux structures dessinées
    # dans SON propre éditeur — l'écran principal peut n'avoir rien, ou tout autre chose. Des
    # coordonnées sans atomes ne dessinent rien, et c'est ainsi que le résultat s'affichait vide.
    return _chemin_en_scan("neb", r["chemin"], r["energies"],
                           {"sommet": r.get("sommet"), "appels_xtb": r.get("appels"),
                            "elements": list(ctx.elements), "notes": notes})


#: Hauteur, en kJ/mol, au-delà de laquelle une barrière GFN2 cesse d'être une estimation utile.
#
# GFN2 est paramétré sur des géométries et des énergies d'interaction, pas sur des états de
# transition : il rend la TOPOLOGIE d'un chemin — quel col relie quels minima — bien mieux que sa
# hauteur. L'écart au calcul de référence se compte en dizaines de kJ/mol sur une barrière
# ordinaire, et davantage dès qu'une liaison σ se rompt. Au-delà du seuil ci-dessous, on est dans
# le domaine où le chiffre ne doit plus être cité tel quel.
BARRIERE_DOUTEUSE_KJ = 150.0


def _mise_en_garde_barriere(energies_kcal, elements) -> List[str]:
    """Dit ce qu'une barrière semi-empirique haute vaut, et ce qu'elle ne vaut pas.

    POURQUOI CETTE PHRASE. Une barrière s'affiche en gras, en kJ/mol, avec une décimale : elle a
    toutes les apparences d'une mesure. Rien ne disait que ce nombre vient d'une méthode qui n'est
    pas paramétrée pour les états de transition, et qu'au-delà d'une certaine hauteur il n'est
    plus qu'un ordre de grandeur. Un chercheur qui le reporte tel quel dans un rapport n'a commis
    aucune erreur de manipulation : on ne lui a rien dit.
    """
    try:
        haut = max(float(x) for x in energies_kcal) * 4.184
    except (TypeError, ValueError):
        return []
    if haut < BARRIERE_DOUTEUSE_KJ:
        return []
    return ["Barrière de %.0f kJ/mol obtenue en semi-empirique. GFN2 est paramétré sur des "
            "géométries et des énergies d'interaction, pas sur des états de transition : "
            "au-delà de %.0f kJ/mol, lis ce nombre comme un ordre de grandeur et non comme une "
            "barrière. Pour une valeur citable, reprends le sommet en OptTS puis fais-en un "
            "point simple au niveau DFT voulu."
            % (haut, BARRIERE_DOUTEUSE_KJ),
            "Une barrière très haute peut aussi dire que les deux bouts ne sont PAS reliés par "
            "une étape élémentaire : une bande élastique relie toujours ce qu'on lui donne, même "
            "s'il faut rompre et former plusieurs liaisons à la fois. Le chemin obtenu est alors "
            "le moins coûteux de ceux que la bande pouvait emprunter, pas un mécanisme."]


def xtb_irc(ctx: Ctx, s: xtb.XtbSettings, direction: str = "both", maxiter: int = 100) -> Dict:
    """Descend le chemin de réaction depuis la géométrie affichée, supposée être un col.

    C'est la vérification qui compte : un col n'a de sens que par les deux minima qu'il relie.
    """
    from lilian.qm import cheminrun
    ctx.progress(-1, "Chemin de réaction intrinsèque (IRC)…")
    r = cheminrun.run("irc", ctx.elements, ctx.coords, s, ctx.workdir / "irc",
                      log=ctx.log, annule=ctx.cancel, maxiter=int(maxiter))
    if not r.get("ok"):
        return {"kind": "scan", "error": "IRC : " + str(r.get("message"))}
    e = [float(x) for x in (r.get("energies") or [])]
    if not e:
        return {"kind": "scan", "error": "IRC : le chemin ne porte aucune énergie"}
    # Relatives au PLUS BAS du chemin, et non au premier point : pour une descente des deux côtés,
    # le premier point est déjà un minimum, et c'est la hauteur du col au-dessus des minima qu'on
    # veut lire sur la courbe.
    bas = min(e)
    rel = [(x - bas) * 627.509474 for x in e]
    sommet = int(np.argmax(rel))
    ctx.log(r["message"])
    ctx.log("Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas "
            "une barrière de référence.")
    return _chemin_en_scan("irc", r["chemin"], rel,
                           {"sommet": sommet, "appels_xtb": r.get("appels"),
                            "elements": list(ctx.elements),
                            "notes": ["Le col est à l'image %d ; les deux bouts sont les minima "
                                      "qu'il relie." % (sommet + 1)]})


def xtb_fukui(ctx: Ctx, s: xtb.XtbSettings, preopt: bool = True, lobes: bool = True) -> Dict:
    n = len(ctx.elements)
    coords = ctx.coords
    if preopt:
        ctx.progress(-1, "Optimisation (neutre)…")
        o = xtb_opt(ctx, s)
        if o.get("error"):
            return o
        coords = o["coords"]
    xyz = _xyz(ctx, coords)
    base = xtb.run(ctx.workdir, xtb.base_args(s, ctx.elements), xyz, {}, s.cores, ctx.log, ctx.cancel, ctx.holder)
    q0 = xtb.parse_charges(base.out, ctx.workdir, n)
    ctx.progress(0.35, "Point simple du cation (N−1)…")
    ra = xtb.run(ctx.workdir / "cation", xtb.base_args(s, ctx.elements, +1), xyz, {}, s.cores, ctx.log, ctx.cancel, ctx.holder)
    if ra.code != 0:
        return {"kind": "fukui", "error": _fail(ra)}
    qa = xtb.parse_charges(ra.out, ctx.workdir / "cation", n)
    ctx.progress(0.65, "Point simple de l'anion (N+1)…")
    rb = xtb.run(ctx.workdir / "anion", xtb.base_args(s, ctx.elements, -1), xyz, {}, s.cores, ctx.log, ctx.cancel, ctx.holder)
    if rb.code != 0:
        return {"kind": "fukui", "error": _fail(rb)}
    qb = xtb.parse_charges(rb.out, ctx.workdir / "anion", n)
    res = {"kind": "fukui", "coords": coords, "charges": _chdict(q0), "code": 0}
    res["fukui"] = {}
    for name, idx in (("Mulliken", 0), ("CM5", 1)):
        a, b, c = q0[idx], qa[idx], qb[idx]
        if len(a) == n and len(b) == n and len(c) == n:
            fm = [b[k] - a[k] for k in range(n)]                  # f⁻ = q(N−1) − q(N)
            fp = [a[k] - c[k] for k in range(n)]                  # f⁺ = q(N) − q(N+1)
            res["fukui"][name] = {"f-": fm, "f+": fp, "f0": [(fm[k] + fp[k]) / 2 for k in range(n)],
                                  "dual": [fp[k] - fm[k] for k in range(n)]}
    if not res["fukui"]:
        res["error"] = "Fukui : charges indisponibles"
    if lobes and "gfnff" not in s.level:
        ctx.progress(0.85, "Orbitales frontières (lobes)…")
        r = xtb.run(ctx.workdir / "molden", xtb.base_args(s, ctx.elements) + ["--molden"], xyz, {}, s.cores,
                    ctx.log, ctx.cancel, ctx.holder)
        f = ctx.workdir / "molden" / "molden.input"
        res["molden"] = f.read_text(encoding="utf-8", errors="replace") if f.exists() else None
    return res


def xtb_scan(ctx: Ctx, s: xtb.XtbSettings, i: int, j: int, d1: float, n_img: int, preopt: bool = True,
             freq: bool = False, d0: Optional[float] = None) -> Dict:
    n = len(ctx.elements)
    coords = ctx.coords
    # Le scan part de la distance DEMANDÉE, pas de celle qui se trouve être dans la molécule.
    #
    # Il partait de la distance mesurée : on demandait un balayage de 4,8 à 1,4 Å sur une géométrie où
    # les deux atomes étaient à 2,5 Å, et c'est un balayage de 2,5 à 1,4 qui se lançait. La moitié du
    # chemin manquait sans que rien ne le dise, et la courbe n'était pas celle qu'on avait demandée.
    # Quand un départ est indiqué, on commence par amener la molécule à cette distance : c'est
    # exactement ce à quoi sert l'optimisation initiale à distance imposée, qui existait déjà.
    d_mes = float(np.linalg.norm(coords[i] - coords[j]))
    d0 = d_mes if d0 is None else float(d0)
    if abs(d0 - d_mes) > 1e-3:
        ctx.log("départ demandé %.3f Å ; la molécule est à %.3f Å : elle est d'abord amenée au départ"
                % (d0, d_mes))
        preopt = True           # sans cette étape, la géométrie ne serait jamais à la distance voulue
    if preopt:
        ctx.progress(-1, "Scan : optimisation initiale à distance imposée (%.3f Å)…" % d0)
        pre = ("$opt\n  maxcycle=%d\n$constrain\n  force constant=1.0\n  distance: %d, %d, %.4f\n$end\n"
               % (s.maxiter, i + 1, j + 1, d0))
        args0 = xtb.base_args(s, ctx.elements) + _tight(s, "--opt") + ["--input", "pre.inp"]
        r0 = xtb.run(ctx.workdir / "preopt", args0, _xyz(ctx, coords), {"pre.inp": pre}, s.cores,
                     ctx.log, ctx.cancel, ctx.holder)
        got = _read_xyz(ctx.workdir / "preopt" / "xtbopt.xyz", n)
        if got is not None:
            coords = got
            d_new = float(np.linalg.norm(coords[i] - coords[j]))
            ctx.log("optimisation initiale terminée ; distance %.3f Å (imposée : %.3f Å)" % (d_new, d0))
        else:
            ctx.log("optimisation initiale sans résultat exploitable : scan lancé sur la géométrie telle quelle")
            ctx.log(_fail(r0)[:200])
    inp = (f"$opt\n  maxcycle={s.maxiter}\n$constrain\n  force constant=1.0\n  distance: {i + 1}, {j + 1}, auto\n"
           f"$scan\n  1: {d0:.3f}, {d1:.3f}, {n_img}\n$end\n")
    args = xtb.base_args(s, ctx.elements) + _tight(s, "--opt") + ["--input", "scan.inp"]
    t0 = time.time()

    def tick(d: Path):
        f = d / "xtbscan.log"
        if f.exists():
            k = f.read_text(encoding="utf-8", errors="replace").count("energy:")
            el = time.time() - t0
            ctx.progress(min(1.0, k / n_img), pct_label(k, n_img, el))
    r = xtb.run(ctx.workdir, args, _xyz(ctx, coords), {"scan.inp": inp}, s.cores, ctx.log, ctx.cancel, ctx.holder, tick)
    f = ctx.workdir / "xtbscan.log"
    frames, energies = xtb.parse_scan(f.read_text(encoding="utf-8", errors="replace") if f.exists() else "", n)
    if not frames:
        return {"kind": "scan", "error": _fail(r), "out": r.out}
    conv = r.out.count("GEOMETRY OPTIMIZATION CONVERGED")
    fail = r.out.count("FAILED TO CONVERGE")
    # Avertissement sur le milieu. Un chemin de substitution fait apparaître des charges partielles ; en
    # l'absence de solvant implicite, rien ne les stabilise, et xtb trouve alors un chemin de moindre énergie
    # qui les évite — typiquement un transfert de proton. C'est physiquement correct en phase gaz, mais ce
    # n'est pas la réaction qu'on voulait regarder, et la barrière obtenue n'est pas comparable à une mesure
    # en solution. Le cas est assez fréquent pour mériter une phrase dans le compte rendu.
    notes = []
    if not (s.solvent or "").strip():
        notes.append(_tr("Calcul en phase gaz (aucun solvant implicite). Si le chemin sépare des charges — "
                     "substitution, départ d'un halogénure, attaque d'un nucléophile —, rien ne les stabilise : "
                     "la barrière est surestimée et xtb peut préférer un chemin qui évite la séparation de "
                     "charges, comme un transfert de proton. Relance avec ALPB pour une barrière comparable à "
                     "une mesure en solution."))
    res = {"kind": "scan", "notes": notes,
           "frames": [np.array([[a[1], a[2], a[3]] for a in fr]) for fr in frames],
           "energies": energies, "pair": (i, j), "converged": conv, "failed": fail, "out": r.out, "input": inp, "args": args,
           "dists": [float(np.linalg.norm(np.array(fr[i][1:]) - np.array(fr[j][1:]))) for fr in frames]}
    if freq:
        nim = []
        for k, fr in enumerate(frames):
            ctx.progress(k / len(frames),
                         _tr("Fréquences de l'image %d/%d…") % (k + 1, len(frames)))
            sub = ctx.workdir / f"freq_{k:03d}"
            rr = xtb.run(sub, xtb.base_args(s, ctx.elements) + ["--hess"],
                         xtb.to_xyz([a[0] for a in fr], [a[1:] for a in fr]), {}, s.cores, lambda x: None, ctx.cancel, ctx.holder)
            vf = sub / "vibspectrum"
            nim.append(xtb.count_imag(xtb.parse_vibspectrum(vf.read_text(encoding="utf-8", errors="replace"))) if vf.exists() else None)
        res["n_imag"] = nim
    return res


def xtb_free(ctx: Ctx, s: xtb.XtbSettings, free_args: str, free_inp: str = "") -> Dict:
    a0 = free_args.split()
    files = {"xc.inp": free_inp} if free_inp.strip() else {}
    args = a0 + (["--input", "xc.inp"] if files else [])
    r = xtb.run(ctx.workdir, args, _xyz(ctx), files, s.cores, ctx.log, ctx.cancel, ctx.holder)
    new = _read_xyz(ctx.workdir / "xtbopt.xyz", len(ctx.elements))
    return {"kind": "free", "code": r.code, "out": r.out, "coords": new, "args": args,
            "molden": molden_after(ctx, s, new) if r.code == 0 else None}


# =========================================================================== PySCF
def pyscf_task(ctx: Ctx, p: "pyscfrun.PyscfSettings") -> Dict:
    job = pyscfrun.build_job(p, ctx.elements, ctx.coords.tolist())
    ctx.progress(-1, "PySCF en cours…")

    def log(line: str):
        if line.startswith("PROGRESS"):
            parts = line.split(None, 3)
            try:
                ctx.progress(int(parts[1]) / max(1, int(parts[2])), parts[3] if len(parts) > 3 else "")
            except (ValueError, IndexError):
                pass
        ctx.log(line)
    r = pyscfrun.run(ctx.workdir, job, log, ctx.cancel, ctx.holder)
    if not r.get("ok"):
        return {"kind": "pyscf", "error": r.get("error", "échec de PySCF"), "task": p.task}
    n = len(ctx.elements)
    res = {"kind": "pyscf", "task": p.task, "E": r.get("energy"), "H": r.get("enthalpy"),
            "G": r.get("gibbs_free_energy"), "ZPE": r.get("zpe"), "version": r.get("pyscf_version"),
            "E_disp": r.get("e_dispersion"), "converged": r.get("converged")}
    if r.get("geometry"):
        res["coords"] = np.array(r["geometry"])
    if r.get("mulliken"):
        res["charges"] = {"Mulliken": r["mulliken"]}
        if r.get("lowdin"):
            res["charges"]["Löwdin"] = r["lowdin"]
    if r.get("dipole"):
        res["dipole"] = r["dipole"]
    if r.get("molden"):
        f = ctx.workdir / r["molden"]
        res["molden"] = f.read_text(encoding="utf-8", errors="replace") if f.exists() else None
    if r.get("shieldings"):
        res["shieldings"] = r["shieldings"]
        res["nmr_gas_operators"] = r.get("nmr_gas_operators", False)
    if r.get("freqs") is not None:
        modes = r.get("freq_modes") or []
        ir = r.get("ir_intensities") or []
        vibs = []
        for k, w in enumerate(r["freqs"]):
            d = []
            if k < len(modes) and len(modes[k]) == 3 * n:
                arr = np.array(modes[k]).reshape(n, 3)
                mx = max(1e-6, float(np.linalg.norm(arr, axis=1).max()))
                d = (arr / mx).tolist()
            vibs.append(xtb.Vib(float(w), float(ir[k]) if k < len(ir) else 0.0, d))
        res["vibs"] = [v for v in vibs if abs(v.freq) > 1.0]
        res["n_imag"] = xtb.count_imag(res["vibs"])      # seuil -50 cm⁻¹ : voir xtb.classify_imag
        res["no_intensity"] = not ir
    for key in ("esp", "fukui"):
        if r.get(key):
            meta = dict(r[key])
            # Les grilles sont volumineuses : le worker les a écrites en binaire à côté du résultat, on les
            # charge ici au lieu de les faire passer par le JSON.
            grids = {}
            for name, fname in list(meta.items()):
                if isinstance(fname, str) and fname.endswith(".npy"):
                    f = ctx.workdir / fname
                    if f.exists():
                        grids[name.replace("_file", "")] = np.load(f)
            meta["grids"] = grids
            res[key] = meta
    if r.get("scan"):
        res["frames"] = [np.array(pt["geom"]) for pt in r["scan"]]
        res["energies"] = [pt["E"] for pt in r["scan"]]
        res["dists"] = [pt["d"] for pt in r["scan"]]
        res["converged"] = sum(1 for pt in r["scan"] if pt.get("converged"))
        res["failed"] = sum(1 for pt in r["scan"] if not pt.get("converged"))
        if any("n_imag" in pt for pt in r["scan"]):
            res["n_imag"] = [pt.get("n_imag") for pt in r["scan"]]
        res["kind"] = "scan"
    return res


def pyscf_scan(ctx: Ctx, p: "pyscfrun.PyscfSettings", i: int, j: int, d1: float, n_img: int,
               freq: bool = False, d0: Optional[float] = None) -> Dict:
    # Même règle que pour xtb : la série part du départ demandé. Ici elle est construite point par
    # point, donc il suffit de la commencer au bon endroit ; la première image porte la contrainte et
    # amène elle-même la molécule à cette distance.
    d_mes = float(np.linalg.norm(ctx.coords[i] - ctx.coords[j]))
    d0 = d_mes if d0 is None else float(d0)
    if abs(d0 - d_mes) > 1e-3:
        ctx.log("départ demandé %.3f Å ; la molécule est à %.3f Å : la première image l'y amène"
                % (d0, d_mes))
    targets = [d0 + (d1 - d0) * k / max(1, n_img - 1) for k in range(n_img)]
    job = pyscfrun.build_job(p, ctx.elements, ctx.coords.tolist(),
                             {"task": "scan", "scan_pair": [i, j], "scan_targets": targets, "scan_freq": freq,
                              "scan_fragment": pyscfrun.fragment_of(len(ctx.elements), ctx.bonds, i, j)})
    ctx.progress(0.0, "Scan PySCF…")

    def log(line: str):
        if line.startswith("PROGRESS"):
            parts = line.split(None, 3)
            try:
                ctx.progress(int(parts[1]) / max(1, int(parts[2])), parts[3] if len(parts) > 3 else "")
            except (ValueError, IndexError):
                pass
        ctx.log(line)
    r = pyscfrun.run(ctx.workdir, job, log, ctx.cancel, ctx.holder)
    if not r.get("ok"):
        return {"kind": "scan", "error": r.get("error", "échec de PySCF")}
    pts = r["scan"]
    res = {"kind": "scan", "frames": [np.array(pt["geom"]) for pt in pts], "energies": [pt["E"] for pt in pts],
           "dists": [pt["d"] for pt in pts], "pair": (i, j),
           "converged": sum(1 for pt in pts if pt.get("converged")),
           "failed": sum(1 for pt in pts if not pt.get("converged")),
           "out": "", "input": json_dump(job), "args": ["pyscf"]}
    if freq:
        res["n_imag"] = [pt.get("n_imag") for pt in pts]
    return res


def xtb_scan2d(ctx: Ctx, s: xtb.XtbSettings, pairs, targets, mode: str = "grid") -> Dict:
    """Scan à deux coordonnées avec xtb : une optimisation contrainte par point de la grille.

    xtb sait faire un scan à deux coordonnées lui-même, mais sa syntaxe mêle les deux séries selon un mode
    (concerté ou séquentiel) qu'il faut deviner, et le journal ne dit pas à quel couple appartient chaque
    image. On préfère piloter la boucle ici : chaque point est une optimisation ordinaire avec les DEUX
    distances imposées, et l'on sait exactement ce qu'on obtient.

    Le parcours est en SERPENTIN et chaque point repart de la géométrie du précédent. En revenant au bord
    opposé à chaque ligne, on demanderait à la molécule un saut brutal : l'optimisation tomberait dans une
    autre vallée et la surface prendrait une marche en plein milieu.
    """
    n = len(ctx.elements)
    (a1, b1), (a2, b2) = [tuple(x) for x in pairs]
    g1, g2 = [list(map(float, g)) for g in targets]
    cur = np.array(ctx.coords, float)
    total = len(g1) * len(g2) if mode == "grid" else len(g1) + len(g2)
    done = 0
    t0 = time.time()

    def _energie_sans_contrainte(ctx, s, geom, tag):
        """Énergie du point simple sur `geom`, sans aucun ressort. None si le calcul échoue."""
        try:
            args = xtb.base_args(s, ctx.elements)
            r = xtb.run(ctx.workdir / (tag + "_sp"), args, _xyz(ctx, geom), {}, s.cores,
                        lambda _m: None, ctx.cancel, ctx.holder)
            return xtb.grab(r.out, "TOTAL ENERGY")
        except Exception:
            return None

    controle = {"faits": 0, "desaccord": False, "evites": 0}

    def one(c, d_a, d_b, tag):
        """Une optimisation avec les deux distances imposées. Renvoie (géométrie, énergie, convergé)."""
        inp = ("$opt\n  maxcycle=%d\n$constrain\n  force constant=1.0\n"
               "  distance: %d, %d, %.4f\n  distance: %d, %d, %.4f\n$end\n"
               % (s.maxiter, a1 + 1, b1 + 1, d_a, a2 + 1, b2 + 1, d_b))
        args = xtb.base_args(s, ctx.elements) + _tight(s, "--opt") + ["--input", "pt.inp"]
        r = xtb.run(ctx.workdir / tag, args, _xyz(ctx, c), {"pt.inp": inp}, s.cores,
                    ctx.log, ctx.cancel, ctx.holder)
        got = _read_xyz(ctx.workdir / tag / "xtbopt.xyz", n)
        ok = "GEOMETRY OPTIMIZATION CONVERGED" in r.out
        geom = got if got is not None else c
        # L'ÉNERGIE RAPPORTÉE PENDANT UNE OPTIMISATION SOUS CONTRAINTE CONTIENT LE RESSORT.
        #
        # Le rappel harmonique qui impose la distance est ajouté au hamiltonien : « TOTAL ENERGY »
        # est donc l'énergie du système PLUS la pénalité du ressort. Or cette pénalité dépend de
        # l'écart entre la distance visée et celle que la molécule accepte, et cet écart change
        # d'une image à l'autre. Les points d'un profil ne sont alors plus comparables entre eux,
        # et les valeurs enflent : on a lu des dizaines de milliers de kJ/mol sur un simple
        # étirement de liaison.
        #
        # Pire au changement de branche : la cible du premier couple devient sa valeur courante,
        # sa pénalité tombe à zéro d'un coup, et la courbe chute verticalement sans qu'aucune
        # géométrie n'ait changé. C'est un artefact de la méthode, pas de la chimie.
        #
        # On reprend donc l'énergie par un POINT SIMPLE sur la géométrie obtenue, sans contrainte :
        # c'est la seule valeur qui décrive la molécule et non le dispositif qui la maintient. Un
        # point simple coûte une fraction d'une optimisation, donc le profil reste rapide.
        # L'HYPOTHÈSE QUI PERMET D'ÉVITER LE SECOND APPEL EST MESURÉE, PAS SUPPOSÉE.
        #
        # Si le ressort est le seul terme ajouté par le moteur, alors sur une image où la
        # contrainte est exactement satisfaite la pénalité est nulle et « TOTAL ENERGY » vaut déjà
        # l'énergie sans ressort : le point simple est un appel pour rien, et il y en a un par
        # image. Cette hypothèse ne se vérifie pas dans la documentation — mais elle se MESURE :
        # il suffit, sur quelques images, de faire les deux calculs et de comparer.
        #
        # C'est ce que fait le contrôle ci-dessous. Les premières images, puis une sur dix, sont
        # calculées des deux façons. Tant que les deux valeurs coïncident, les autres images se
        # contentent de l'énergie de l'optimisation, ce qui divise par deux le nombre de
        # lancements de xtb — et c'est ce nombre, et non la chimie, qui fait la durée d'un scan
        # sur une petite molécule. Au premier désaccord, on revient au point simple pour tout le
        # reste du scan et on le dit. Une image dont la contrainte n'est PAS satisfaite porte une
        # pénalité non nulle : celle-là passe toujours par le point simple.
        e_opt = xtb.grab(r.out, "TOTAL ENERGY")
        tenue = _contraintes_tenues(geom, ((a1, b1, d_a), (a2, b2, d_b)))
        controler = (not controle["desaccord"]
                     and (controle["faits"] < CONTROLES_DE_DEPART
                          or controle["faits"] % 10 == 0))
        # UNE FOIS LE DÉSACCORD CONSTATÉ, PLUS AUCUNE ÉCONOMIE.
        #
        # `controler` tombe à faux dès qu'un désaccord est établi — c'est voulu, on ne refait plus
        # de contrôle. Mais s'en servir seul pour décider d'économiser inversait exactement la
        # conclusion : le moteur dont on venait de prouver qu'il ajoute le ressort à son énergie
        # était le seul à qui on faisait confiance. Les deux questions sont distinctes et doivent
        # le rester : « faut-il contrôler » n'est pas « peut-on se passer du point simple ».
        if tenue and not controler and not controle["desaccord"] and e_opt is not None:
            controle["evites"] += 1
            return geom, e_opt, ok
        e = _energie_sans_contrainte(ctx, s, geom, tag)
        if tenue and e is not None and e_opt is not None:
            controle["faits"] += 1
            if abs(e - e_opt) > ECART_RESSORT_EH and not controle["desaccord"]:
                controle["desaccord"] = True
                ctx.log(_tr("Contrôle : sur une image dont la contrainte est tenue, l'énergie de "
                            "l'optimisation et le point simple diffèrent de %.2e Eh. Le point "
                            "simple est donc refait à chaque image pour le reste du scan.")
                        % abs(e - e_opt))
        if e is None:
            e = e_opt
        return geom, e, ok

    def tick():
        ctx.progress(done / max(1, total), pct_label(done, total, time.time() - t0))

    if mode == "grid":
        rows, cvg = [], []
        for ia, da in enumerate(g1):
            line, line_cv = [None] * len(g2), [False] * len(g2)
            order = list(enumerate(g2))
            if ia % 2:
                order = order[::-1]
            for ib, db in order:
                if ctx.cancel and ctx.cancel():
                    return {"kind": "scan2d", "error": "Scan interrompu."}
                cur, e, ok = one(cur, da, db, "p%03d_%03d" % (ia, ib))
                line[ib], line_cv[ib] = (e if e is not None else float("nan")), ok
                done += 1
                tick()
            rows.append(line)
            cvg.append(line_cv)
        return {"kind": "scan2d", "axis1": g1, "axis2": g2, "energies": rows, "converged_grid": cvg,
                "pairs": [(a1, b1), (a2, b2)], "frames": [],
                "converged": sum(1 for l in cvg for q in l if q),
                "failed": sum(1 for l in cvg for q in l if not q),
                "out": "", "input": "scan 2D xtb (%d x %d)" % (len(g1), len(g2)), "args": ["xtb"]}

    frames, energies, dists, legs, nconv = [], [], [], [], 0
    temps_images: List[float] = []
    for leg, (pair, grid) in enumerate(((pairs[0], g1), (pairs[1], g2))):
        pa, pb = int(pair[0]), int(pair[1])
        keep = float(np.linalg.norm(cur[a2] - cur[b2])) if leg == 0 else float(np.linalg.norm(cur[a1] - cur[b1]))
        if leg == 1:
            # LA SECONDE BRANCHE PART D'OÙ LA PREMIÈRE S'EST ARRÊTÉE.
            #
            # Sa grille était construite d'après une distance de départ saisie dans l'interface. Or
            # à la fin de la première branche, le second couple se trouve où il se trouve : la
            # première image de la seconde branche ARRACHAIT donc la molécule de cette valeur vers
            # la valeur saisie, parfois de plusieurs ångströms d'un coup. Les atomes se
            # rapprochaient à des distances absurdes et les énergies partaient à des dizaines de
            # milliers de kJ/mol, sans que la courbe ait plus aucun sens.
            #
            # Seule la distance d'ARRIVÉE est demandée à l'utilisateur ; le départ est celui de la
            # géométrie, ce qui rend les deux branches continues par construction.
            depart_reel = float(np.linalg.norm(cur[pa] - cur[pb]))
            arrivee = float(grid[-1])
            n2 = max(2, len(grid))
            grid = [depart_reel + (arrivee - depart_reel) * k / (n2 - 1) for k in range(n2)]
            ctx.log(_tr("Seconde branche : de %.3f Å (où la première s'est arrêtée) à %.3f Å")
                    % (depart_reel, arrivee))
        for k, d in enumerate(grid):
            if ctx.cancel and ctx.cancel():
                break
            da, db = (d, keep) if leg == 0 else (keep, d)
            _t0 = time.perf_counter()
            cur, e, ok = one(cur, da, db, "s%d_%03d" % (leg, k))
            # CHAQUE IMAGE EST CHRONOMÉTRÉE.
            #
            # « C'est lent » ne se corrige pas tant qu'on ignore OÙ part le temps. Une image coûte
            # une optimisation sous contrainte entière, donc plusieurs dizaines d'appels au moteur.
            # Si une seule s'éternise — contrainte difficile à satisfaire, SCF qui peine — elle
            # tire toute la série à elle seule, et une moyenne ne le montrerait pas.
            temps_images.append(time.perf_counter() - _t0)
            frames.append(np.array(cur))
            energies.append(e if e is not None else float("nan"))
            obtenue = float(np.linalg.norm(cur[pa] - cur[pb]))
            # LA DISTANCE OBTENUE N'EST PAS TOUJOURS CELLE DEMANDÉE, ET IL FAUT LE DIRE.
            #
            # La contrainte est un rappel harmonique, pas une tenaille : elle tire vers la valeur
            # visée sans la garantir. Contre la répulsion de deux atomes qu'on force à se
            # rapprocher bien en deçà de leur liaison, elle cède — on demande 1,0 Å et la série
            # s'arrête à 2,2 Å. Le point est alors porté au graphe sous une abscisse qui n'est pas
            # celle qu'on croit lire, ce qui fausse tout le profil en silence.
            vise = float(d)
            if abs(obtenue - vise) > 0.05:
                ctx.log(_tr("Image %d : distance demandée %.3f Å, obtenue %.3f Å — la contrainte "
                            "n'a pas tenu contre la répulsion.") % (k + 1, vise, obtenue))
            dists.append(obtenue)
            legs.append(leg)
            nconv += 1 if ok else 0
            done += 1
            tick()
    if not frames:
        return {"kind": "scan", "error": "Scan interrompu avant la première image."}
    if temps_images:
        total = sum(temps_images)
        pire = max(temps_images)
        ctx.log(_tr("Temps du scan : %.0f s pour %d images, soit %.1f s par image en moyenne ; la "
                    "plus longue a pris %.1f s (image %d).")
                % (total, len(temps_images), total / len(temps_images), pire,
                   temps_images.index(pire) + 1))
    return {"kind": "scan", "frames": frames, "energies": energies, "dists": dists, "legs": legs,
            "pairs": [(a1, b1), (a2, b2)], "pair": (a1, b1), "converged": nconv,
            "failed": len(frames) - nconv, "out": "",
            "input": "scan 1D+1D xtb (%d + %d)" % (len(g1), len(g2)), "args": ["xtb"]}


def pyscf_scan2d(ctx: Ctx, p: "pyscfrun.PyscfSettings", pairs, targets, mode: str = "grid") -> Dict:
    """Scan à deux coordonnées : grille complète (`mode="grid"`) ou deux étapes enchaînées (`"seq"`).

    Les deux partagent le même chemin de calcul parce qu'ils partagent tout sauf la façon de parcourir les
    deux séries : c'est le moteur qui décide, à partir du nom de la tâche.
    """
    n = len(ctx.elements)
    frags = [pyscfrun.fragment_of(n, ctx.bonds, pairs[k][0], pairs[k][1]) for k in range(2)]
    task = "scan2d" if mode == "grid" else "scan_seq"
    job = pyscfrun.build_job(p, ctx.elements, ctx.coords.tolist(),
                             {"task": task, "scan_pairs": [list(x) for x in pairs],
                              "scan_fragments": [list(f) for f in frags],
                              "scan_grids": [list(map(float, g)) for g in targets]})
    ctx.progress(0.0, "Scan à deux coordonnées…")

    def log(line: str):
        if line.startswith("PROGRESS"):
            parts = line.split(None, 3)
            try:
                ctx.progress(int(parts[1]) / max(1, int(parts[2])), parts[3] if len(parts) > 3 else "")
            except (ValueError, IndexError):
                pass
        ctx.log(line)
    r = pyscfrun.run(ctx.workdir, job, log, ctx.cancel, ctx.holder)
    if not r.get("ok"):
        return {"kind": "scan2d", "error": r.get("error", "échec de PySCF")}
    if mode == "grid":
        g = r["scan2d"]
        return {"kind": "scan2d", "axis1": g["axis1"], "axis2": g["axis2"], "energies": g["energies"],
                "converged_grid": g["converged"], "pairs": [tuple(x) for x in g["pairs"]],
                "frames": [np.array(q) for line in g["geoms"] for q in line],
                "converged": sum(1 for line in g["converged"] for q in line if q),
                "failed": sum(1 for line in g["converged"] for q in line if not q),
                "out": "", "input": json_dump(job), "args": ["pyscf"]}
    pts = r["scan"]
    return {"kind": "scan", "frames": [np.array(pt["geom"]) for pt in pts],
            "energies": [pt["E"] for pt in pts], "dists": [pt["d"] for pt in pts],
            "legs": [pt.get("leg", 0) for pt in pts], "pairs": [tuple(x) for x in r["scan_seq"]["pairs"]],
            "pair": tuple(r["scan_seq"]["pairs"][0]),
            "converged": sum(1 for pt in pts if pt.get("converged")),
            "failed": sum(1 for pt in pts if not pt.get("converged")),
            "out": "", "input": json_dump(job), "args": ["pyscf"]}


def json_dump(d) -> str:
    import json
    return json.dumps(d, indent=1)


def rel_kcal(energies: List[float], origin: str = "min") -> List[float]:
    """Énergies relatives. `origin` : « min » (le point le plus bas) ou « first » (le premier point)."""
    if not energies:
        return []
    e0 = energies[0] if origin == "first" else min(energies)
    return [(e - e0) * xtb.HARTREE_TO_KCAL for e in energies]


def rel_kj(energies: List[float], origin: str = "min") -> List[float]:
    """Énergies relatives en kJ/mol : l'unité dans laquelle on parle d'une barrière.

    Pour un SCAN, l'origine est le PREMIER point, pas le minimum. Un chemin de réaction se lit depuis les
    réactifs : commencer la courbe à 40 kJ/mol pour finir à 0 parce que les produits sont plus bas n'a aucun
    sens — on veut lire la barrière depuis le départ, et voir que les produits sont au-dessous de zéro.
    """
    return [x * 4.184 for x in rel_kcal(energies, origin)]
