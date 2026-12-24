# -*- coding: utf-8 -*-
"""Fenêtre de dynamique moléculaire : avertissements d'enchaînement et rapports de fin d'étape.

Ces textes sont écrits par l'interface elle-même (`ui/md_window.py`), et non par le sous-processus.
Ils apparaissent au moment où l'on décide de lancer une étape, et à la fin de chacune — c'est-à-dire
aux deux instants où l'on regarde la fenêtre.
"""

MD = {
    # ---- avertissements d'enchaînement
    "Choisis d'abord un complexe .pdb en haut de la fenêtre.":
        "Choose a .pdb complex at the top of the window first.",
    "Cette étape est déjà passée, mais sous d'autres réglages : son résultat ne correspond plus à "
    "ce qui est affiché. Relance-la avant de continuer.":
        "This stage has already run, but under different settings: its result no longer matches "
        "what is shown. Run it again before going on.",
    "L'étape « %s » n'est pas encore passée. Celle-ci sera refusée : elle n'aurait aucun état à "
    "reprendre, et une structure non équilibrée part en NaN au premier pas.":
        "Stage \u201c%s\u201d has not run yet. This one will be refused: it would have no state to "
        "take up, and an unequilibrated structure goes to NaN on the first step.",

    # ---- dossier de travail et inscription du résultat
    "Dossier de travail : %s": "Working folder: %s",
    "Résultat non inscrit dans le projet : %s": "Result not recorded in the project: %s",

    # ---- avancement, avec le débit
    "%s : %d/%d pas (reste ≈ %.0f s)": "%s: %d/%d steps (about %.0f s left)",
    "%s : %d/%d pas (reste ≈ %.0f s) — %.1f ns/jour":
        "%s: %d/%d steps (about %.0f s left) — %.1f ns/day",

    # ---- rapports de fin d'étape
    "=== %s terminée en %s ===": "=== %s finished in %s ===",
    "Système construit%s.": "System built%s.",
    "Énergie %.0f → %.0f kJ/mol (elle doit chuter franchement).":
        "Energy %.0f \u2192 %.0f kJ/mol (it should drop sharply).",
    "ÉCHEC : ": "FAILED: ",
    "ÉCHEC : %s": "FAILED: %s",
    "Dossier de résultats": "Results folder",
    "présent": "present",
    "ΔH ≈ %.1f ± %.1f kcal/mol sur %d images — sans entropie, à ne comparer qu'à d'autres ligands "
    "du même protocole.":
        "\u0394H \u2248 %.1f \u00b1 %.1f kcal/mol over %d frames — no entropy term, to be compared "
        "only with other ligands run through the same protocol.",

    # ---- description du complexe lu
    "Protéine : %d résidus (chaînes %s)": "Protein: %d residues (chains %s)",
    " : %s atomes": ": %s atoms",
    " • aucun ligand reconnu dans le fichier": " \u2022 no ligand recognised in the file",
    " • Ligand : %s, %d atomes lourds, %d H": " \u2022 Ligand: %s, %d heavy atoms, %d H",
    "ligand détecté écrit en %s : %s (%d atomes, %d liaisons dont %d multiples)":
        "ligand found, written as %s: %s (%d atoms, %d bonds of which %d multiple)",
    "ligand détecté : impossible de l'écrire en .sdf (%s) — le champ de force devra le deviner, ce "
    "qui finit souvent en « Particle position is NaN ». Donne un .sdf de référence pour lever le "
    "doute.":
        "ligand found: it cannot be written as .sdf (%s) — the force field will have to guess it, "
        "which often ends in \u201cParticle position is NaN\u201d. Supply a reference .sdf to "
        "settle it.",
    "Reconstruit à partir des coordonnées du PDB : les ordres de liaison sont déduits des "
    "distances. Si la molécule ne ressemble pas à ce que tu attends, donne plutôt un fichier .sdf "
    "de référence.":
        "Rebuilt from the PDB coordinates: the bond orders are worked out from the distances. If "
        "the molecule does not look like what you expect, supply a reference .sdf file instead.",
}
