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
            out.append("%-16s : absent" % nom)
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
    a("RAPPORT D'INCIDENT LILIAN")
    a("=" * 78)
    a("date             : " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    a("version          : " + str(getattr(lilian, "__version__", "?")))
    a("compilé (gelé)   : " + ("oui" if getattr(sys, "frozen", False) else "non (sources)"))
    a("")
    a("--- MACHINE " + "-" * 66)
    a("système          : %s %s" % (platform.system(), platform.release()))
    a("version détaillée: " + platform.version())
    a("architecture     : " + platform.machine())
    a("processeurs      : " + str(os.cpu_count() or "?"))
    a("")
    a("--- BIBLIOTHÈQUES " + "-" * 60)
    o.extend(_versions_python())
    a("")

    # --- langue et réglages d'affichage -------------------------------------------------------
    try:
        from lilian import i18n
        a("--- RÉGLAGES " + "-" * 65)
        a("langue           : " + str(i18n.lang()))
    except Exception:
        pass
    d = dossier_reglages()
    if d is not None:
        a("dossier réglages : " + d.name + "  (sous le dossier d'application de l'utilisateur)")
    a("")

    # --- dernier calcul -------------------------------------------------------------------------
    a("--- DERNIER CALCUL " + "-" * 59)
    if not dernier:
        a("(aucun calcul lancé dans cette session, ou le panneau ne l'a pas transmis)")
    else:
        for cle in ("engine", "level", "task", "solvent", "charge", "mult", "cores", "code"):
            if cle in dernier and dernier[cle] not in (None, ""):
                a("%-16s : %s" % (cle, dernier[cle]))
        # LE DOSSIER PAR SON NOM, PAS PAR SON CHEMIN. Un rapport se colle dans un message public, et
        # le chemin complet dit où quelqu'un range ses affaires sans rien apprendre sur la panne.
        if dernier.get("dir"):
            a("%-16s : %s" % ("dossier", Path(str(dernier["dir"])).name))
        autres = {k: v for k, v in dernier.items()
                  if k not in ("engine", "level", "task", "solvent", "charge", "mult", "cores",
                               "code", "dir")}
        if autres:
            a("autres réglages  : " + ", ".join("%s=%s" % (k, _court(v))
                                                for k, v in sorted(autres.items())))
    a("")

    # --- trace ------------------------------------------------------------------------------------
    if trace:
        a("--- TRACE PYTHON " + "-" * 61)
        a(trace.rstrip())
        a("")

    # --- journaux -----------------------------------------------------------------------------------
    if journal:
        a("--- FIN DU JOURNAL DU CALCUL " + "-" * 49)
        a(journal.rstrip())
        a("")
    if d is not None:
        a("--- FIN DE erreurs.log " + "-" * 55)
        a(_fin(d / "erreurs.log"))
        a("")

    # --- moteurs --------------------------------------------------------------------------------------
    if moteurs:
        a("--- MOTEURS " + "-" * 66)
        try:
            from lilian.engines import manager
            a("état : " + ", ".join("%s=%s" % (k, "oui" if v else "NON")
                                    for k, v in sorted(manager.status().items())))
            a("")
            a(manager.diagnostic())
        except Exception as e:
            a("diagnostic des moteurs impossible : %s" % e)
        a("")

    a("=" * 78)
    a("Fin du rapport. Il ne contient aucun chemin de fichier personnel, seulement des noms.")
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
