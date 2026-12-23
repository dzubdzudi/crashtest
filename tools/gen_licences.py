#!/usr/bin/env python3
"""Fabrique THIRD-PARTY-LICENSES.md à partir de la table `SOFTWARE` de lilian/changelog.py.

Pourquoi un générateur plutôt qu'un fichier écrit à la main : parce qu'un fichier écrit à la main
ment au bout de trois versions. La table est déjà ce que l'onglet Info affiche ; en faisant sortir
le fichier de licences de la même table, les deux ne peuvent plus se contredire. Un test
(tests/test_licences.py) vérifie que le fichier présent dans le dépôt est bien celui que ce script
produit, de sorte qu'oublier de le régénérer fait échouer la suite au lieu de passer inaperçu.

Usage :
    python3 tools/gen_licences.py              # écrit THIRD-PARTY-LICENSES.md
    python3 tools/gen_licences.py --verifier   # ne récrit rien, dit si le fichier est à jour
"""
from __future__ import annotations

import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from lilian.changelog import SOFTWARE                                    # noqa: E402

CIBLE = RACINE / "THIRD-PARTY-LICENSES.md"

#: Composants dont la licence est un copyleft fort SANS exception : ce sont eux, et eux seuls, qui
#: imposent de fournir la source en redistribuant un binaire. PyInstaller est aussi sous GPL-2.0,
#: mais avec une exception explicite autorisant la distribution des exécutables produits, donc il
#: n'entre pas ici.
COPYLEFT_FORT = ("smina", "Open Babel")


def _famille(licence: str) -> str:
    """Regroupe les licences par ce qu'elles IMPOSENT, pas par leur nom."""
    l = licence.upper()
    if "AGPL" in l:
        return "AGPL"
    if "GPL" in l and "LGPL" not in l:
        return "GPL avec exception" if "EXCEPTION" in l else "GPL"
    if "LGPL" in l:
        return "LGPL"
    return "permissive"


def construire() -> str:
    o = []
    a = o.append

    a("# Third-party licenses — Lilian")
    a("")
    a("**English summary.** The source code of Lilian is under the MIT License (see `LICENSE`).")
    a("A Lilian installation also bundles the third-party programs listed below, each of which")
    a("remains under its own license. Lilian does not link any GPL-licensed component: it runs")
    a("`smina` and `obabel` as separate processes and exchanges data through files. Anyone")
    a("redistributing a built Lilian installer must ship the licenses below and, for the GPL-2.0")
    a("components, must also provide their corresponding source code.")
    a("")
    a("---")
    a("")
    a("Ce fichier est **produit** par `tools/gen_licences.py` depuis la table `SOFTWARE` de")
    a("`lilian/changelog.py`, celle-là même qu'affiche l'onglet Info. Ne pas le modifier à la main :")
    a("corriger la table, puis relancer le script. `tests/test_licences.py` échoue si les deux")
    a("divergent.")
    a("")

    # ------------------------------------------------------------------ situation de Lilian
    a("## Ce qui est sous quelle licence")
    a("")
    a("Le **code de Lilian** — les fichiers de ce dépôt — est sous licence MIT, au nom de Lilian")
    a("Rouillé. Voir `LICENSE`.")
    a("")
    a("Une **installation de Lilian** est autre chose : c'est le code ci-dessus plus une trentaine")
    a("de programmes tiers que l'installateur dépose à côté. L'ensemble n'est donc pas « sous MIT ».")
    a("C'est une collection sous licences mixtes, et chaque pièce garde la sienne.")
    a("")
    a("La formulation exacte, celle à reprendre telle quelle :")
    a("")
    a("> Le code source de Lilian est distribué sous licence MIT. Lilian embarque des logiciels")
    a("> tiers qui restent soumis à leurs licences respectives, listées dans")
    a("> THIRD-PARTY-LICENSES.md. Lilian ne lie aucun de ces logiciels : elle les exécute dans des")
    a("> processus séparés et communique avec eux par fichiers.")
    a("")

    # ------------------------------------------------------------------ pourquoi MIT tient
    a("## Pourquoi MIT reste possible malgré deux composants sous GPL")
    a("")
    a("Parce que Lilian **n'édite de lien avec aucun des deux**. Elle lance `smina` et `obabel`")
    a("comme des exécutables, dans des processus séparés, et leur passe des fichiers. C'est de")
    a("l'agrégation, pas un travail dérivé, et la FAQ d'Open Babel désigne explicitement cet usage")
    a("comme permis sans contaminer le logiciel appelant.")
    a("")
    a("Si Lilian faisait `import openbabel` ou `import pybel`, la conclusion s'inverserait :")
    a("l'ensemble deviendrait un travail dérivé et devrait passer sous GPL. `tests/test_licences.py`")
    a("vérifie à chaque exécution qu'aucun de ces imports n'est présent dans l'arbre. Ce test n'est")
    a("pas décoratif : c'est lui qui maintient vraie la phrase ci-dessus.")
    a("")
    a("Même raisonnement pour **PyMuPDF**, qui rendrait très bien les fiches d'apprentissage mais")
    a("est sous **AGPL-3.0** : l'importer ferait basculer Lilian entière sous AGPL-3.0. Le rendu")
    a("passe donc par Qt PDF, déjà livré avec PySide6 et sous LGPL-3.0. Le test vérifie aussi")
    a("l'absence de cet import.")
    a("")

    # ------------------------------------------------------------------ obligations
    a("## Ce qu'il faut faire en redistribuant un installateur")
    a("")
    a("Ces obligations pèsent sur **celui qui distribue les binaires**, c'est-à-dire sur quiconque")
    a("publie une release de Lilian — à commencer par son auteur.")
    a("")
    a("| Famille | Composants concernés | Ce qu'il faut joindre |")
    a("|---|---|---|")
    fam = {}
    for s in SOFTWARE:
        fam.setdefault(_famille(s.licence), []).append(s.name)
    LIGNES = [
        ("GPL", "**le texte complet de la GPL-2.0** et **la source correspondante** de la version "
                "exacte embarquée — ou une offre écrite de la fournir, valable trois ans. Joindre "
                "l'archive source à la release est plus simple et clôt la question."),
        ("LGPL", "le texte de la licence, et la possibilité pour l'utilisateur de **remplacer la "
                 "bibliothèque** par une autre version. Satisfait tel quel : ces composants sont "
                 "livrés comme bibliothèques séparées, remplaçables sur place."),
        ("GPL avec exception", "le texte de la licence et de son exception. L'exception autorise "
                               "expressément la distribution des exécutables produits, y compris "
                               "non libres ; aucune obligation de source pour Lilian."),
        ("permissive", "le texte de la licence et les mentions de copyright. Pour Apache-2.0, "
                       "également le fichier NOTICE s'il existe, et la mention des modifications "
                       "le cas échéant."),
    ]
    for f, quoi in LIGNES:
        noms = fam.get(f, [])
        if noms:
            a(f"| {f} | {', '.join(sorted(noms))} | {quoi} |")
    a("")
    a("Et dans tous les cas : **ne jamais retirer les mentions de copyright** des composants.")
    a("")

    # ------------------------------------------------------------------ le couple GPL
    a("### Les deux composants sous GPL vont ensemble")
    a("")
    a("`smina` et Open Babel ne se séparent pas. smina lit les formats chimiques (PDB, SDF, MOL2)")
    a("**en éditant un lien avec Open Babel**, de sorte que retirer Open Babel seul ne sert à rien :")
    a("il revient aussitôt comme dépendance de smina. L'un ne part pas sans l'autre.")
    a("")
    a("Une installation **sans aucun composant sous GPL** est néanmoins possible :")
    a("`lilian.engines.manager.paquets_a_installer(sans_gpl=True)` retire les deux. Ce qu'on y perd :")
    a("le docking des métalloprotéines (c'est smina qui porte le terme de coordination métallique)")
    a("et les rattrapages de préparation quand Meeko refuse une structure. Tout le reste —")
    a("AutoDock Vina, xtb, PySCF, OpenMM, Meeko, PDBFixer, RDKit — fonctionne à l'identique.")
    a("")
    a("Un détail qui a longtemps été faux dans ce dépôt : **smina est sous GPL-2.0, pas Apache-2.0**.")
    a("C'est un fork d'AutoDock Vina, dont la base reste bien sous Apache-2.0, et certains canaux de")
    a("paquets reprennent cette étiquette-là ; mais le projet smina se déclare sous GPL-2.0, et")
    a("c'est cette licence qui gouverne l'ensemble une fois distribué.")
    a("")

    # ------------------------------------------------------------------ la table
    a("## Les composants, un par un")
    a("")
    a("« Version » vaut `voir Info` quand elle est fixée à la compilation : l'onglet Info de Lilian")
    a("affiche alors la version réellement installée, qui est celle qui compte pour reproduire un")
    a("calcul.")
    a("")
    a("| Composant | Version | Licence | Auteurs | Rôle dans Lilian | Source |")
    a("|---|---|---|---|---|---|")
    for s in sorted(SOFTWARE, key=lambda x: x.name.lower()):
        src = f"[source]({s.source})" if s.source else "—"
        role = s.role.replace("|", "\\|")
        lic = s.licence.replace("|", "\\|")
        a(f"| {s.name} | {s.version} | {lic} | {s.authors} | {role} | {src} |")
    a("")

    # ------------------------------------------------------------------ références
    a("## Références à citer")
    a("")
    a("Un logiciel scientifique se cite. Les articles correspondants, repris de la même table :")
    a("")
    for s in sorted(SOFTWARE, key=lambda x: x.name.lower()):
        if s.reference and not s.reference.startswith("http"):
            a(f"- **{s.name}** — {s.reference}")
    a("")
    return "\n".join(o) + "\n"


def main() -> int:
    texte = construire()
    if "--verifier" in sys.argv:
        actuel = CIBLE.read_text(encoding="utf-8") if CIBLE.exists() else ""
        if actuel == texte:
            print("THIRD-PARTY-LICENSES.md est à jour.")
            return 0
        print("THIRD-PARTY-LICENSES.md NE CORRESPOND PLUS à la table SOFTWARE.")
        print("Relancer : python3 tools/gen_licences.py")
        return 1
    CIBLE.write_text(texte, encoding="utf-8")
    print(f"écrit : {CIBLE}  ({len(texte.splitlines())} lignes, {len(SOFTWARE)} composants)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
