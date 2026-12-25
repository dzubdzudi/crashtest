"""Rapport d'incident : tout ce qu'il faut pour comprendre une panne, en un seul texte.

Ce qui existait déjà. Un crochet d'exception attrape les erreurs Python, les écrit dans
`erreurs.log` et montre la trace dans une boîte. Un diagnostic des moteurs dit où Lilian cherche ses
exécutables et ce qu'il trouve. Les deux sont utiles, et les deux sont AILLEURS l'un de l'autre.

Ce qui manquait. Quand quelque chose tombe, les renseignements nécessaires sont dispersés : la
version est dans l'onglet Info, la plateforme nulle part, le diagnostic des moteurs dans un
sous-onglet, les réglages du dernier calcul dans son dossier, et le journal dans un troisième
endroit. Il faut donc les rassembler à la main, un par un, et la première chose qu'on demande à
quelqu'un qui signale une panne est précisément cette liste-là. Ce module la produit d'un coup.

CE QUI N'Y EST PAS, ET C'EST VOULU. Aucun chemin complet de fichier personnel : seul le nom. Un
rapport se colle dans un message public, et le chemin d'un dossier de travail dit où quelqu'un range
ses affaires sans rien apprendre sur la panne.
"""
from __future__ import annotations

import os
import platform
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

def _tr(s):
    """Traduit un libellé du rapport.

    Le rapport est fait pour être COLLÉ dans un message, souvent lu par quelqu'un qui ne parle pas
    français : c'est le premier texte qu'on envoie quand quelque chose ne marche pas, et le laisser
    en français revenait à demander à l'autre de deviner.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


def _ligne(libelle: str, valeur) -> str:
    """Une ligne « libellé : valeur », alignée APRÈS traduction.

    Les libellés portaient leurs espaces d'alignement dans le texte même (« système          : »).
    Traduits, ils n'ont plus la même longueur et la colonne se disloque — un rapport mal aligné se
    lit mal, et c'est le seul texte que lira celui qui dépanne.
    """
    return "%-17s: %s" % (_tr(libelle), valeur)


def _titre(nom: str, large: int = 78) -> str:
    """Un en-tête de section, traduit puis complété de tirets jusqu'à la même largeur."""
    tete = _tr(nom) + " "
    return tete + "-" * max(3, large - len(tete))


#: Combien de lignes de fin on garde de chaque journal. La panne est à la fin, jamais au début, et
#: un journal entier rendrait le rapport incollable.
LIGNES_JOURNAL = 60


def _fin(chemin, n: int = LIGNES_JOURNAL) -> str:
    """Les `n` dernières lignes d'un fichier, ou une phrase qui dit pourquoi il n'y en a pas."""
    try:
        p = Path(chemin)
        if not p.exists():
            return "(absent)"
        lignes = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not lignes:
            return "(vide)"
        garde = lignes[-n:]
        tete = ("… %d lignes précédentes non reproduites\n" % (len(lignes) - len(garde))
                if len(lignes) > len(garde) else "")
        return tete + "\n".join(garde)
    except OSError as e:
        return "(illisible : %s)" % e


def _versions_python() -> List[str]:
    out = ["Python           : " + sys.version.split()[0]]
    for nom, mod in (("PySide6", "PySide6"), ("NumPy", "numpy"), ("SciPy", "scipy"),
                     ("RDKit", "rdkit"), ("geomeTRIC", "geometric")):
        try:
            m = __import__(mod)
            v = getattr(m, "__version__", None)
            if v is None and mod == "PySide6":
                from PySide6 import __version__ as v2
                v = v2
            out.append("%-16s : %s" % (nom, v or "(version inconnue)"))
        except Exception:
            out.append(_ligne(nom, _tr("absent")))
    return out


def dossier_reglages() -> Optional[Path]:
    """Où Lilian range ses réglages et son journal d'erreurs."""
    try:
        from PySide6.QtCore import QStandardPaths
        d = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        return Path(d) / "Lilian" if d else None
    except Exception:
        return None


def rapport_incident(trace: str = "", dernier: Optional[Dict] = None,
                     journal: str = "", moteurs: bool = True) -> str:
    """Rassemble tout en un texte à copier-coller.

    `trace` : la trace Python s'il y en a une. `dernier` : ce qu'on sait du dernier calcul lancé
    (moteur, niveau, tâche, réglages, code de reproductibilité, dossier). `journal` : la fin du
    journal de ce calcul, quand le panneau la connaît. `moteurs` : joindre le diagnostic des moteurs,
    qui est long mais qui est la réponse dans la moitié des cas.
    """
    import lilian
    o: List[str] = []
    a = o.append

    a("=" * 78)
    a(_tr("RAPPORT D'INCIDENT LILIAN"))
    a("=" * 78)
    a(_ligne("date", datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    a(_ligne("version", str(getattr(lilian, "__version__", "?"))))
    a(_ligne("compilé (gelé)", _tr("oui") if getattr(sys, "frozen", False)
             else _tr("non (sources)")))
    a("")
    a(_titre("--- MACHINE"))
    a(_ligne("système", "%s %s" % (platform.system(), platform.release())))
    a(_ligne("version détaillée", platform.version()))
    a(_ligne("architecture", platform.machine()))
    a(_ligne("processeurs", str(os.cpu_count() or "?")))
    a("")
    a(_titre("--- BIBLIOTHÈQUES"))
    o.extend(_versions_python())
    a("")

    # --- langue et réglages d'affichage -------------------------------------------------------
    try:
        from lilian import i18n
        a(_titre("--- RÉGLAGES"))
        a(_ligne("langue", str(i18n.lang())))
    except Exception:
        pass
    d = dossier_reglages()
    if d is not None:
        # Les deux espaces de séparation restent HORS du texte traduit : des espaces en tête d'une
        # chaîne se perdent au premier copier-coller d'un dictionnaire, et la traduction cesse
        # alors de correspondre sans que rien ne le signale.
        a(_ligne("dossier réglages",
                 d.name + "  " + _tr("(sous le dossier d'application de l'utilisateur)")))
    a("")

    # --- dernier calcul -------------------------------------------------------------------------
    a(_titre("--- DERNIER CALCUL"))
    if not dernier:
        a(_tr("(aucun calcul lancé dans cette session, ou le panneau ne l'a pas transmis)"))
    else:
        for cle in ("engine", "level", "task", "solvent", "charge", "mult", "cores", "code"):
            if cle in dernier and dernier[cle] not in (None, ""):
                a(_ligne(cle, dernier[cle]))
        # LE DOSSIER PAR SON NOM, PAS PAR SON CHEMIN. Un rapport se colle dans un message public, et
        # le chemin complet dit où quelqu'un range ses affaires sans rien apprendre sur la panne.
        if dernier.get("dir"):
            a(_ligne("dossier", Path(str(dernier["dir"])).name))
        autres = {k: v for k, v in dernier.items()
                  if k not in ("engine", "level", "task", "solvent", "charge", "mult", "cores",
                               "code", "dir")}
        if autres:
            a(_ligne("autres réglages", ", ".join("%s=%s" % (k, _court(v))
                                                  for k, v in sorted(autres.items()))))
    a("")

    # --- trace ------------------------------------------------------------------------------------
    if trace:
        a(_titre("--- TRACE PYTHON"))
        a(trace.rstrip())
        a("")

    # --- journaux -----------------------------------------------------------------------------------
    if journal:
        a(_titre("--- FIN DU JOURNAL DU CALCUL"))
        a(journal.rstrip())
        a("")
    if d is not None:
        a(_titre("--- FIN DE erreurs.log"))
        a(_fin(d / "erreurs.log"))
        a("")

    # --- moteurs --------------------------------------------------------------------------------------
    if moteurs:
        a(_titre("--- MOTEURS"))
        try:
            from lilian.engines import manager
            a(_tr("état :") + " " + ", ".join("%s=%s" % (k, _tr("oui") if v else _tr("NON"))
                                              for k, v in sorted(manager.status().items())))
            a("")
            a(manager.diagnostic())
        except Exception as e:
            a(_tr("diagnostic des moteurs impossible : %s") % e)
        a("")

    a("=" * 78)
    a(_tr("Fin du rapport. Il ne contient aucun chemin de fichier personnel, seulement des noms."))
    a("=" * 78)
    return "\n".join(o)


def _court(v, n: int = 60) -> str:
    s = str(v)
    return s if len(s) <= n else s[:n - 1] + "…"


def ecrire(dossier=None, **kw) -> Optional[Path]:
    """Écrit le rapport à côté des réglages et rend son chemin.

    Utile quand l'interface est déjà tombée et qu'aucune boîte ne peut plus s'afficher : le fichier,
    lui, est écrit.
    """
    d = Path(dossier) if dossier else dossier_reglages()
    if d is None:
        return None
    try:
        d.mkdir(parents=True, exist_ok=True)
        f = d / ("rapport_%s.txt" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        f.write_text(rapport_incident(**kw), encoding="utf-8")
        return f
    except OSError:
        return None
