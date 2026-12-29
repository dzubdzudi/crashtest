# -*- coding: utf-8 -*-
"""Fenêtre de dynamique moléculaire : avertissements d'enchaînement et rapports de fin d'étape.

Ces textes sont écrits par l'interface elle-même (`ui/md_window.py`), et non par le sous-processus.
Ils apparaissent au moment où l'on décide de lancer une étape, et à la fin de chacune — c'est-à-dire
aux deux instants où l'on regarde la fenêtre.
"""

MD = {
    "ANALYSE DE TRAJECTOIRE INTERROMPUE : %s — l'écart du ligand, les contacts et les liaisons hydrogène manqueront au rapport.":
        'TRAJECTORY ANALYSIS INTERRUPTED: %s — ligand RMSD, contacts and hydrogen bonds will be missing from the report.',

    'Analyse de trajectoire refaite : celle qui était en mémoire datait de la version %s, le logiciel est en %s.':
        'Trajectory analysis redone: the one in store was made by version %s, the software is at %s.',
    "Analyse de trajectoire refaite : la version qui l'a produite n'est pas connue.":
        'Trajectory analysis redone: the version that produced it is not known.',

    "Aucun repère de superposition : le système ne contient que le ligand. L'écart du ligand dans la poche n'a pas de sens ici ; le reste est calculé.":
        "No reference to superpose on: the system holds only the ligand. The ligand's movement inside the site is meaningless here; the rest is computed.",
    'Superposition sur : %s (%d atomes).':
        'Superposed on: %s (%d atoms).',
    'Aucun ligand identifié : écart du ligand, contacts et liaisons hydrogène sont sans objet pour ce système.':
        'No ligand identified: ligand RMSD, contacts and hydrogen bonds do not apply to this system.',
    'squelette de la protéine':
        'protein backbone',
    'atomes lourds de la protéine':
        'protein heavy atoms',
    "tout ce qui n'est ni le ligand, ni le solvant":
        'everything that is neither the ligand nor the solvent',

    'Calculation code':
        'Calculation code',
    'Copy':
        'Copy',
    'Close':
        'Close',
    'Code copied.':
        'Code copied.',
    'This code plus the starting structure is enough to run exactly this simulation again. Paste it into the Reproducibility tab.':
        'This code plus the starting structure is enough to run exactly this simulation again. Paste it into the Reproducibility tab.',
    'Full screen':
        'Full screen',
    'Switch between full screen and a window.':
        'Switch between full screen and a window.',
    'How these numbers are computed':
        'How these numbers are computed',
    'No explanation available.':
        'No explanation available.',
    'No explanation available for this figure.':
        'No explanation available for this figure.',
    'Save the whole report (PNG 600 dpi)':
        'Save the whole report (PNG 600 dpi)',
    'Save (PNG 600 dpi)':
        'Save (PNG 600 dpi)',
    'What this figure shows, and how to read it':
        'What this figure shows, and how to read it',
    'Save the figure':
        'Save the figure',
    'Figure saved':
        'Figure saved',
    'Figure':
        'Figure',
    'Saving failed.':
        'Saving failed.',
    'No data.':
        'No data.',
    'Open the HTML report':
        'Open the HTML report',
    'Molecular dynamics report':
        'Molecular dynamics report',
    '%d × %d pixels, 600 dpi — ready for publication.':
        '%d × %d pixels, 600 dpi — ready for publication.',

    "ns skipped for RMSD": "ns skipped for RMSD",
    "Images du PDB de visualisation": "Frames in the viewing PDB",

    "Tester l'environnement": "Test the environment",
    " • Ligand : %s, %d atomes lourds, %d H": " - Ligand: %s, %d heavy atoms, %d H",
    " • aucun ligand reconnu dans le fichier": " - no ligand recognised in the file",
    "Lecture impossible : %s": "Could not read the file: %s",

    "construction du système…": "building the system…",

    # ---- gabarits du moteur de dynamique, formatés pendant le calcul (lot 69) ----
    "\n  (décomposition des forces impossible : %s)":
        "\n  (force decomposition not possible: %s)",
    "\n  (les forces du dernier état sain n'ont pas pu être relues : %s)":
        "\n  (the forces of the last healthy state could not be read back: %s)",
    "    %s (%s) de %s%s — force %.3g kJ/mol/nm ; atome EXTÉRIEUR le plus proche : %s de %s%s à %.3f Å":
        "    %s (%s) of %s%s — force %.3g kJ/mol/nm; nearest OUTSIDE atom: %s of %s%s at %.3f A",
    "    %s (%s) de %s%s — force %.3g kJ/mol/nm, aucun voisin extérieur":
        "    %s (%s) of %s%s — force %.3g kJ/mol/nm, no outside neighbour",
    "    (état du système illisible : %s)":
        "    (system state unreadable: %s)",
    "    boîte : %.3f × %.3f × %.3f nm":
        "    box: %.3f x %.3f x %.3f nm",
    "    coupure des interactions non liées : %.3f nm":
        "    non-bonded cutoff: %.3f nm",
    "    masse des hydrogènes : %.3f à %.3f u (%s)":
        "    hydrogen mass: %.3f to %.3f u (%s)",
    "    pas de temps : %.3f fs":
        "    time step: %.3f fs",
    "%.3f ns demandés en écart de début, soit %d image(s) : la trajectoire n'en compte que %d, rien n'a été écarté.":
        "%.3f ns requested as the initial skip, that is %d frame(s): the trajectory only has %d, so nothing was skipped.",
    "Divergence pendant « %s », au pas %d.\n%s\n":
        "Divergence during “%s”, at step %d.\n%s\n",
    "ajout des hydrogènes à pH %.2f…":
        "adding hydrogens at pH %.2f…",
    "aucun ligand trouvé dans la trajectoire (résidus cherchés : %s). MM-GBSA n'a de sens que pour un complexe.":
        "no ligand found in the trajectory (residues looked for: %s). MM-GBSA only makes sense for a complex.",
    "construction du champ de forces (%d atomes)…":
        "building the force field (%d atoms)…",
    "estimation de Jarzynski sur %d tirages : elle est biaisée quand les tirages sont peu nombreux ou rapides":
        "Jarzynski estimate over %d pulls: it is biased when the pulls are few or fast",
    "fenêtre %d/%d : %d/%d pas":
        "window %d/%d: %d/%d steps",
    "fenêtre %d/%d : centre %.2f nm (tirage vers la fenêtre)":
        "window %d/%d: centre %.2f nm (pulling towards the window)",
    "la minimisation fait MONTER l'énergie (%.3g → %.3g kJ/mol)":
        "minimisation RAISES the energy (%.3g -> %.3g kJ/mol)",
    "la simulation a divergé pendant « %s », au pas %d : une coordonnée est devenue NaN.%s":
        "the simulation diverged during “%s”, at step %d: a coordinate became NaN.%s",
    "le pas de temps est de %.1f fs : au-delà de 2 fs, la répartition de masse est requise.":
        "the time step is %.1f fs: beyond 2 fs, hydrogen mass repartitioning is required.",

    "Résidus sans modèle…": "Residues with no template…",
    "Montre les résidus que le champ de force ne sait pas décrire, et permet de choisir\n"
    "lesquels retirer.":
        "Show the residues the force field cannot describe, and choose which to remove.",
    "\n%d résidu(s) n'ont pas de modèle dans le champ de force. "
    "Utilisez « Résidus sans modèle… » pour les voir et décider.":
        "\n%d residue(s) have no force-field template. "
        "Use \u201cResidues with no template…\u201d to see them and decide.",
    "Aucun résidu retiré : la construction s'arrêtera de nouveau sur eux.":
        "No residue removed: the build will stop on them again.",
    "%d résidu(s) seront retirés du système au prochain lancement.":
        "%d residue(s) will be removed from the system on the next run.",

    # ---- résidus sans modèle dans le champ de force (lot 67) ----
    "Résidus sans modèle dans le champ de force":
        "Residues with no force-field template",
    "Le champ de force n'a pas de modèle pour les résidus ci-dessous : le système ne peut pas "
    "être construit tel quel. Décidez pour chacun : le garder demande des paramètres que le "
    "champ de force ne fournit pas, le retirer l'efface du système simulé.\n\n"
    "Il n'y a pas de bonne réponse générale : un cofacteur dans le site actif doit être "
    "gardé et paramétré, un cryoprotecteur posé en surface se retire sans dommage.":
        "The force field has no template for the residues below, so the system cannot be built as "
        "it stands. Decide for each one: keeping it requires parameters the force field does not "
        "provide, removing it deletes it from the simulated system.\n\n"
        "There is no general right answer: a cofactor in the active site must be kept and "
        "parametrised, a cryoprotectant left on the surface can be removed without harm.",
    "Retirer": "Remove",
    "Résidu": "Residue",
    "Chaîne": "Chain",
    "Numéro": "Number",
    "Atomes": "Atoms",
    "Coché : ce résidu est effacé du système avant la solvatation.":
        "Checked: this residue is deleted from the system before solvation.",
    "Appliquer et reconstruire": "Apply and rebuild",
    "Rien n'est retiré : la construction s'arrêtera de nouveau sur ces résidus, sauf si "
    "le champ de force ou un jeu de paramètres supplémentaire les couvre.":
        "Nothing removed: the build will stop again on these residues unless the force field or an "
        "extra parameter set covers them.",
    "%d résidu(s) seront effacés du système, %d gardés. Retirer un résidu change le "
    "système simulé : dites-le en rapportant les résultats.":
        "%d residue(s) will be deleted from the system, %d kept. Removing a residue changes the "
        "system being simulated: say so when you report the results.",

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

    # ---- conduite pas à pas imposée, et réouverture d'un résultat
    "Conduire pas à pas…": "Run step by step…",
    "Conduite par étapes…": "Step-by-step run…",
    "Cette tâche se mène pas à pas : chaque étape — préparation, minimisation, chauffage, "
    "équilibrage, puis l'étape propre à la tâche — se lance et se vérifie séparément. La fenêtre "
    "s'ouvre d'elle-même.":
        "This task is run step by step: each stage — preparation, minimisation, heating, "
        "equilibration, then the stage particular to the task — is launched and checked on its own. "
        "The window opens by itself.",
    "Ce résultat est bien là, mais une partie n'a pas pu être affichée : %s\nLes fichiers du "
    "calcul sont intacts dans %s — rien n'est perdu.":
        "This result is there, but part of it could not be displayed: %s\nThe calculation's files "
        "are intact in %s — nothing is lost.",
    "Ce calcul n'a pas pu être rouvert : %s\n\nSes fichiers sont intacts dans %s — rien n'est "
    "perdu.":
        "This calculation could not be reopened: %s\n\nIts files are intact in %s — nothing is "
        "lost.",
    "Tâche « %s » inconnue dans ce code de calcul.":
        "Task “%s” unknown in this calculation code.",
    "Code Vina appliqué, molécule dessinée (%d atomes).":
        "Vina code applied, molecule drawn (%d atoms).",
    " ⚠ Son empreinte (%s) diffère de celle du code (%s) : ce n'est pas la géométrie de départ "
    "d'origine.":
        " ⚠ Its fingerprint (%s) differs from the code's (%s): this is not the original "
        "starting geometry.",
    " Clique sur Lancer pour relancer le docking.": " Click Run to start the docking again.",
    "O 0.0 0.0 0.117\nH 0.0 0.757 -0.469\nH 0.0 -0.757 -0.469\n\n(les coordonnées seules "
    "suffisent — en-tête .xyz accepté aussi ; laisser vide : on utilise la molécule actuelle)":
        "O 0.0 0.0 0.117\nH 0.0 0.757 -0.469\nH 0.0 -0.757 -0.469\n\n(the coordinates alone are "
        "enough — an .xyz header is accepted too; leave empty: the current molecule is used)",

    # ---- rapport final et fenêtre de résultats
    "Rapport de dynamique moléculaire": "Molecular dynamics report",
    "Dynamique OpenMM — jusqu'à « %s »": "OpenMM dynamics — up to \u201c%s\u201d",
    "Molecular dynamics report": "Molecular dynamics report",
    "Comment ces chiffres sont calculés": "How these figures are computed",
    "Enregistrer la figure (PNG 600 dpi)": "Save the figure (600 dpi PNG)",
    "Ouvrir le rapport HTML": "Open the HTML report",
    "Enregistrer la figure": "Save the figure",
    "Figure enregistrée": "Figure saved",
    "%d × %d pixels, 600 dpi — prête pour une publication.":
        "%d × %d pixels, 600 dpi — ready for publication.",
    "L'enregistrement a échoué.": "Saving failed.",
    "Pas d'explication disponible.": "No explanation available.",
    "Pas de données.": "No data.",
    "Rapport final écrit : %s": "Final report written: %s",
    "Rapport final non écrit (%s)": "Final report not written (%s)",
    "Fenêtre de rapport indisponible (%s)": "Report window unavailable (%s)",
    "Réglages du calcul repris depuis le dossier (%d valeurs).":
        "Run settings taken back from the folder (%d values).",
    "Étapes déjà franchies dans ce dossier : %s":
        "Stages already completed in this folder: %s",
    "Dossier de travail : %s": "Working folder: %s",
    "Simulation arrêtée.": "Simulation stopped.",
    "une simulation est déjà en cours": "a simulation is already running",
    "%s — reste environ %s": "%s — about %s left",

    # ---- grandeurs des rapports d'étape
    "Analyse de trajectoire": "Trajectory analysis",
    "Atomes du soluté": "Solute atoms",
    "Atomes solvatés": "Solvated atoms",
    "Durée réelle": "Wall-clock time",
    "Résidus": "Residues",
    "Résidus sans modèle": "Residues with no template",
    "Tâche": "Task",
    "Fenêtres": "Windows",
    "Rayon de giration moyen (Å)": "Mean radius of gyration (Å)",
    "Énergie avant minimisation (kJ/mol)": "Energy before minimisation (kJ/mol)",
    "Énergie après minimisation (kJ/mol)": "Energy after minimisation (kJ/mol)",
    "Profondeur du PMF (kJ/mol)": "PMF depth (kJ/mol)",
    "Profondeur du PMF (kcal/mol)": "PMF depth (kcal/mol)",
    "Recouvrement minimal entre fenêtres voisines": "Smallest overlap between adjacent windows",
    "Travail moyen ± écart-type (kJ/mol)": "Mean work ± standard deviation (kJ/mol)",
    "ΔG estimé (Jarzynski, kJ/mol)": "Estimated ΔG (Jarzynski, kJ/mol)",
    "distance entre centres de masse (nm)": "distance between centres of mass (nm)",
    "distance moyenne par fenêtre": "mean distance per window",
    "centre de la fenêtre (nm)": "window centre (nm)",
    "coordonnée (nm)": "coordinate (nm)",
    "temps (ps)": "time (ps)",
    "énergie (kJ/mol)": "energy (kJ/mol)",
    "énergie potentielle": "potential energy",
    "énergie potentielle (kJ/mol)": "potential energy (kJ/mol)",
    "%s atomes": "%s atoms",
    "etapes": "stages",
    "fichiers": "files",
    "journal": "log",
    "\n\nRelevé des bibliothèques :\n": "\n\nLibrary versions:\n",
    "\nERREUR :\n": "\nERROR:\n",

    # ---- SMD, umbrella sampling, PMF
    "SMD, tirage à vitesse constante — OpenMM": "SMD, constant-velocity pulling — OpenMM",
    "Umbrella sampling — OpenMM": "Umbrella sampling — OpenMM",
    "PMF par WHAM — OpenMM": "PMF by WHAM — OpenMM",
    "Minimisation — OpenMM": "Minimisation — OpenMM",
    "Tirage SMD": "SMD pulling",
    "Fenêtres d'umbrella": "Umbrella windows",
    "PMF par WHAM": "PMF by WHAM",
    "Groupe tiré": "Group pulled",
    "Groupe de référence": "Reference group",
    "Vitesse de tirage": "Pulling speed",
    "Raideur du ressort": "Spring stiffness",
    "Distance totale": "Total distance",
    "Tirages répétés": "Repeated pulls",
    "Nombre de classes": "Number of bins",
    "Tolérance": "Tolerance",
    "Points de départ pris sur la trajectoire SMD":
        "Starting points taken from the SMD trajectory",
    "On éloigne le groupe 1 du groupe 2 à vitesse imposée, par un ressort dont on mesure la "
    "tension : force maximale, travail, courbe force/distance. C'est l'étape qui fait le SMD ; les "
    "précédentes ne font que rendre le système tenable.":
        "Group 1 is drawn away from group 2 at an imposed speed, by a spring whose tension is "
        "measured: largest force, work, force/distance curve. This is the stage that makes it an "
        "SMD; the earlier ones only make the system hold together.",
    "Une simulation par valeur de la coordonnée, chacune retenue par un ressort. Ce sont les "
    "histogrammes de ces fenêtres, et leur recouvrement, qui décideront de la qualité du PMF.":
        "One simulation per value of the coordinate, each held by a spring. It is the histograms of "
        "these windows, and their overlap, that will decide the quality of the PMF.",
    "Reconstruction de l'énergie libre le long de la coordonnée à partir des fenêtres. Aucune "
    "dynamique : se relance autant qu'on veut pour changer le nombre de classes ou la tolérance.":
        "Reconstruction of the free energy along the coordinate from the windows. No dynamics: it "
        "can be rerun as often as you like to change the number of bins or the tolerance.",
    "« ligand », « protein », ou une liste de résidus (« 45,78A »). La vitesse décide de tout : "
    "trop vite, le travail mesuré s'éloigne de l'énergie libre et l'estimation de Jarzynski devient "
    "fausse. Plusieurs tirages donnent la dispersion.":
        "“ligand”, “protein”, or a list of residues (“45,78A”). The "
        "speed decides everything: too fast, and the measured work drifts away from the free energy "
        "while the Jarzynski estimate becomes wrong. Several pulls give the spread.",
    "Chaque fenêtre est une simulation : le total vaut le nombre de fenêtres multiplié par leur "
    "durée. Des fenêtres qui ne se recouvrent pas donnent un PMF dénué de sens — le recouvrement "
    "est mesuré et rapporté à la fin de l'étape.":
        "Each window is a simulation: the total is the number of windows times their length. "
        "Windows that do not overlap give a meaningless PMF — the overlap is measured and reported "
        "at the end of the stage.",
    "Aucune dynamique : la reconstruction relit les fenêtres déjà écrites dans le dossier de "
    "travail. On peut donc la relancer autant qu'on veut pour changer ces deux réglages, sans "
    "refaire une seule fenêtre.":
        "No dynamics: the reconstruction reads the windows already written in the working folder. "
        "So it can be rerun as often as you like to change these two settings, without redoing a "
        "single window.",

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
    "Ligand ramené dans l'image périodique de la protéine sur %d image(s) : il avait traversé la "
    "boîte. Sans cette correction, son écart aurait été lu comme un déplacement de plusieurs "
    "nanomètres.":
        "Ligand brought back into the periodic image of the protein on %d frame(s): it had "
        "crossed the box. Without this correction its deviation would have been read as a "
        "displacement of several nanometres.",
    "Recollage périodique du ligand impossible (%s) — analyse poursuivie telle quelle.":
        "Periodic re-gluing of the ligand failed (%s) — analysis continued as is.",
}
