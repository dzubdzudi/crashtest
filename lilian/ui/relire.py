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
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr(s):
    """Traduit un MODÈLE de message, avant que les chemins et les nombres n'y entrent.

    Ces phrases sont ce que lit quelqu'un dont le calcul ne se rouvre pas : c'est le moment où il
    a le plus besoin d'être compris, et c'est justement là que la traduction échouait — le chemin
    était soudé à la phrase avant qu'elle ne soit traduite, si bien qu'elle ne correspondait plus
    à rien et restait française au milieu d'une interface anglaise.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s



def projet_de(widget):
    """Remonte la hiérarchie des fenêtres jusqu'au projet ouvert.

    Les panneaux de calcul n'ont pas de référence au projet : ils sont des enfants de la fenêtre
    principale, qui, elle, la détient. Un `getattr(self, "project", None)` y vaut donc toujours
    None — et un correctif qui s'appuierait dessus ne corrigerait rien du tout. On remonte donc
    les parents, puis la fenêtre de plus haut niveau, jusqu'à trouver qui tient le projet : un
    panneau détaché dans sa propre fenêtre (la dynamique pas à pas) reste ainsi relié.
    """
    vu = set()
    n = widget
    while n is not None and id(n) not in vu:
        vu.add(id(n))
        pr = getattr(n, "project", None)
        if pr is not None:
            return pr
        suivant = None
        for nom in ("parent", "window"):
            f = getattr(n, nom, None)
            if callable(f):
                try:
                    cand = f()
                except Exception:
                    cand = None
                if cand is not None and id(cand) not in vu:
                    suivant = cand
                    break
        n = suivant
    return None


def dossier_du_resultat(record: Dict, projet=None) -> Tuple[Optional[Path], str]:
    """Dossier d'un résultat, ou la raison pour laquelle il est introuvable.

    LE CHEMIN ENREGISTRÉ EST RELATIF, ET SEUL LE PROJET SAIT À QUOI.

    Un résultat garde « runs/20261225_190553_qm » — relatif au dossier « <projet>.lilian.files/ »,
    que le projet est le seul à connaître. Résolu ici avec `Path(folder)`, ce chemin était pris
    pour relatif au RÉPERTOIRE COURANT du programme : il n'existait donc jamais, et rouvrir un
    calcul après avoir enregistré répondait invariablement « le dossier de ce calcul est
    introuvable ». Le dossier était pourtant là, à côté du projet.

    Passer par le projet répare aussi autre chose : c'est lui qui reconstitue le dossier à partir
    des fichiers rangés dans le .lilian quand il manque — un projet reçu par courriel, par exemple.
    Sans cela, les octets embarqués ne servaient à rien au moment précis où ils devaient servir.
    """
    folder = (record or {}).get("folder") or ""
    if not folder:
        return None, _tr("ce résultat n'a pas gardé de dossier de travail.\n\n"
                         "Les calculs lancés avant la version 0.42 n'en gardaient pas toujours ; "
                         "seuls leur résumé et leur code de reproductibilité sont disponibles.")
    base = None
    if projet is not None:
        try:
            base = projet.result_folder(record)
        except Exception:
            base = None
    if base is None:
        base = Path(folder)
    if not base.exists():
        return None, _tr("le dossier de ce calcul est introuvable :\n%s\n\n"
                         "S'il a été déplacé, rouvre le projet depuis son nouvel "
                         "emplacement.") % base
    return base, ""


def lire_resultat(record: Dict, projet=None) -> Tuple[Optional[Dict], str]:
    """`result.json` du calcul, avec ses grilles binaires s'il y en a."""
    base, pourquoi = dossier_du_resultat(record, projet)
    if base is None:
        return None, pourquoi
    f = base / "result.json"
    if not f.exists():
        # DERNIÈRE CHANCE AVANT DE RENDRE LA MAIN : relire la sortie du moteur lui-même.
        #
        # Jusqu'à la version 0.49, seul PySCF écrivait `result.json` ; tous les calculs xtb faits
        # avant n'en ont donc pas, et ils sont nombreux. Le message d'alors — « le calcul n'est
        # probablement jamais allé à son terme » — était faux pour eux, et c'est le pire genre de
        # faux : il accuse le calcul alors que c'est le logiciel qui n'avait rien écrit, et il
        # décourage de chercher plus loin un résultat qui est pourtant là, sur le disque.
        res = reconstruire(base)
        if res is not None:
            charger_grilles(res, base)
            rebatir_objets(res)
            recoller_les_chemins(res, base)
            res.setdefault("dir", str(base))
            return res, ""
        return None, (_tr("le dossier existe mais ne contient pas de fichier de résultat :")
                      + "\n%s\n\n%s" % (base, _ce_qu_il_y_a(base)))
    try:
        res = json.loads(f.read_text(encoding="utf-8"))
    except Exception as e:
        return None, _tr("fichier de résultat illisible : %s") % tr_erreur(e)
    charger_grilles(res, base)
    rebatir_objets(res)
    # Les chemins écrits dans le fichier sont ceux de la machine qui a calculé : on les ramène sur
    # le dossier d'où l'on relit, sans quoi la protéine, les poses et les figures sont introuvables.
    recoller_les_chemins(res, base)
    res.setdefault("dir", str(base))
    return res, ""


def _ce_qu_il_y_a(base: Path) -> str:
    """Ce que le dossier contient vraiment, pour que le message dise où regarder.

    Mieux vaut nommer les fichiers présents qu'affirmer une cause : celui qui lit le message
    reconnaîtra tout de suite un dossier vide d'un dossier plein de sorties de moteur, et saura
    s'il doit relancer le calcul ou signaler le défaut.
    """
    try:
        noms = sorted(p.name for p in base.iterdir() if p.is_file())
    except Exception as e:
        return _tr("contenu du dossier illisible : %s") % tr_erreur(e)
    if not noms:
        return _tr("Le dossier est vide : le calcul s'est arrêté avant d'écrire quoi que ce "
                   "soit.")
    apercu = ", ".join(noms[:12]) + (", …" if len(noms) > 12 else "")
    return _tr("Le dossier contient %d fichier(s) : %s\n\n"
               "Aucun n'a permis de reconstituer le résultat. Le calcul s'est peut-être arrêté "
               "en route, ou il a été produit par une version trop ancienne.") % (len(noms), apercu)


def reconstruire(base: Path) -> Optional[Dict]:
    """Reconstitue un résultat à partir de la sortie du moteur, faute de `result.json`.

    On ne devine rien : on relit la sortie que le moteur a lui-même écrite, avec le lecteur qui
    sert déjà pendant le calcul (`xtb.grab`). Ce qu'on en tire est donc exactement ce que le calcul
    a donné — simplement moins complet que `result.json`, qui portait aussi les grilles et les
    tableaux. Le panneau affiche alors ce qui a été retrouvé, et rien de plus.

    Renvoie None si rien d'exploitable n'a été trouvé — jamais un résultat inventé : un chiffre
    plausible mais faux dans un logiciel de chimie est pire que pas de chiffre du tout.
    """
    sortie = base / "xtb.out"
    if not sortie.exists():
        return None
    try:
        texte = sortie.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    from lilian.qm import xtb as _xtb
    e = _xtb.grab(texte, "TOTAL ENERGY")
    if e is None:
        return None
    res: Dict = {"E": e, "reconstruit": True}
    for cle, motif in (("H", "TOTAL ENTHALPY"), ("G", "TOTAL FREE ENERGY"),
                       ("gap", "HOMO-LUMO GAP")):
        v = _xtb.grab(texte, motif)
        if v is not None:
            res[cle] = v
    # Les fréquences, quand la sortie en porte : c'est ce qui distingue un « opt » d'un « optfreq »,
    # et c'est la première chose qu'on regarde pour savoir si la géométrie est bien un minimum.
    freqs = [float(x) for x in re.findall(r"(?:eigval|projected vibrational frequencies).*", texte)
             for x in re.findall(r"-?\d+\.\d+", x)]
    if freqs:
        res["freqs"] = freqs
        res["n_imag"] = sum(1 for f in freqs if f < -1.0)
        res["kind"] = "freq"
    else:
        res["kind"] = "opt"
    # La convergence n'est affirmée que si la sortie le dit. Sinon la clé reste ABSENTE, et non
    # mise à « faux » : un calcul mono-point n'a jamais convergé ni divergé, la question ne se pose
    # pas pour lui, et répondre « non » reviendrait à signaler un échec qui n'a pas eu lieu.
    if "GEOMETRY OPTIMIZATION CONVERGED" in texte.upper():
        res["converged"] = True
    elif "FAILED TO CONVERGE" in texte.upper() or "NOT CONVERGED" in texte.upper():
        res["converged"] = False
    return res


#: Extensions des fichiers qu'un résultat désigne par son chemin et qu'on doit savoir retrouver.
EXTENSIONS_DE_FICHIER = {
    ".pdb", ".pdbqt", ".sdf", ".mol", ".mol2", ".xyz", ".cube", ".molden", ".log", ".out",
    ".json", ".csv", ".png", ".html", ".dcd", ".npy", ".npz", ".txt", ".chk", ".fchk", ".wfn",
}


def recoller_les_chemins(res: Dict, base) -> int:
    """Ramène sur `base` les chemins d'un résultat relu. Rend le nombre de chemins recollés.

    POURQUOI C'EST NÉCESSAIRE. `result.json` garde des chemins ABSOLUS : « C:/Users/…/dock_17/
    receptor_fixed.pdb ». Ils sont justes sur la machine et dans le dossier où le calcul a tourné,
    et faux partout ailleurs — un projet envoyé à quelqu'un d'autre, un `.lilian` dont les
    fichiers sont ré-extraits dans un dossier temporaire, un dossier de travail déplacé.

    Le résultat se rouvrait quand même, puisque `result.json` lui-même est retrouvé par le projet
    et que les scores et les poses y sont écrits. Mais tout ce qui demandait un FICHIER échouait
    en silence : la protéine ne se chargeait pas dans la vue 3D, et l'analyse des interactions,
    qui relit le récepteur et le fichier de poses, ne rendait rien. On voyait la liste des poses
    avec leurs scores, et plus une seule interaction — un résultat qui a l'air complet et ne
    l'est pas.

    On ne touche à un chemin que s'il ne mène nulle part ET qu'un fichier du même nom existe sous
    `base` : un chemin encore valable est laissé tel quel, et un fichier réellement absent le
    reste — il ne s'agit pas de faire croire qu'on l'a retrouvé.
    """
    base = Path(base)
    if not base.is_dir():
        return 0
    # Un index par nom de fichier, construit une seule fois : un dossier de docking contient
    # facilement quelques milliers de fichiers, et un résultat porte des dizaines de chemins.
    index = {}
    for f in base.rglob("*"):
        if f.is_file():
            index.setdefault(f.name, f)

    recolles = [0]

    def peut_etre_un_chemin(v):
        if not isinstance(v, str) or len(v) < 5 or "\n" in v:
            return False
        return Path(v).suffix.lower() in EXTENSIONS_DE_FICHIER

    def refaire(v):
        if not peut_etre_un_chemin(v):
            return v
        try:
            if Path(v).exists():
                return v
        except OSError:
            pass
        # Le nom seul suffit : les fichiers d'un résultat sont dans son propre dossier.
        trouve = index.get(Path(v.replace("\\", "/")).name)
        if trouve is None:
            return v
        recolles[0] += 1
        return str(trouve)

    def descendre(n):
        if isinstance(n, dict):
            for k, v in list(n.items()):
                if isinstance(v, (dict, list)):
                    descendre(v)
                else:
                    n[k] = refaire(v)
        elif isinstance(n, list):
            for i, v in enumerate(n):
                if isinstance(v, (dict, list)):
                    descendre(v)
                else:
                    n[i] = refaire(v)

    descendre(res)
    return recolles[0]


def rebatir_objets(res: Dict) -> None:
    """Rend aux modes de vibration leur forme d'objet, perdue par le passage en JSON.

    Un JSON ne connaît que des dictionnaires. Les modes relus sont donc des dictionnaires, et
    l'onglet IR, qui attend des objets avec `.freq` et `.ir`, n'en faisait rien : le spectre
    restait vide après réouverture alors que les fréquences étaient bien dans le fichier.
    """
    # LES GÉOMÉTRIES REDEVIENNENT DES TABLEAUX.
    #
    # Un JSON ne connaît que des listes. Les images d'un scan relues depuis le disque arrivaient
    # donc en listes de listes, là où tout le panneau les traite comme des tableaux numpy :
    # l'interpolation de l'animation faisait « can't multiply sequence by non-int of type
    # 'float' », l'affichage du scan s'arrêtait à cet endroit précis, et l'onglet apparaissait
    # VIDE alors que le résultat était entier sur le disque. C'est ce qui rendait tout scan
    # irrouvrable, et son animation inutilisable.
    import numpy as _np
    for cle in ("frames", "chemin", "coords"):
        v = res.get(cle)
        if isinstance(v, list) and v and isinstance(v[0], list):
            try:
                res[cle] = [_np.asarray(x, float) for x in v]
            except (TypeError, ValueError):
                pass
    if isinstance(res.get("coords"), list):
        try:
            res["coords"] = _np.asarray(res["coords"], float)
        except (TypeError, ValueError):
            pass

    vibs = res.get("vibs")
    if not vibs or not isinstance(vibs, list) or not isinstance(vibs[0], dict):
        return
    try:
        from lilian.qm.xtb import Vib
        res["vibs"] = [Vib(freq=float(v.get("freq", 0.0)), ir=float(v.get("ir", 0.0)),
                           disp=v.get("disp") or []) for v in vibs]
    except Exception:
        # Mieux vaut un onglet IR vide qu'un résultat qui refuse de s'ouvrir : tout le reste —
        # énergies, géométrie, orbitales — doit rester consultable.
        res.pop("vibs", None)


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
        return _tr("le résultat a été relu mais n'a pas pu être affiché :\n%s\n\n%s") % (
            tr_erreur(e), traceback.format_exc()[-800:])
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
