# -*- coding: utf-8 -*-
"""Journaux et rapports des sources EMBARQUÉES (md/, dock/, qm/) — français -> anglais.

`md/worker_src.py`, `dock/worker_src.py` et `qm/pyscfrun.py` portent le programme du sous-processus
dans un littéral de plusieurs centaines de lignes. Les scanners y voyaient une seule chaîne et
annonçaient zéro message français : d'où des journaux de dynamique restés entièrement français,
rapport de fin compris, alors que les autres moteurs étaient traduits depuis plusieurs lots.

Ces messages arrivent dans l'interface par `on_log`, qui les traduit à l'affichage.
"""

MOTEURS = {
    # ---- dynamique moléculaire : construction du système
    "système construit et solvaté — aucune dynamique lancée à cette étape":
        "system built and solvated — no dynamics run at this stage",
    "système enregistré (system.xml) : les étapes suivantes le reprendront tel quel":
        "system saved (system.xml): the following stages will take it as it is",
    "système non enregistré (%s) : les étapes suivantes devront le reconstruire":
        "system not saved (%s): the following stages will have to rebuild it",
    "système repris de la préparation : %d particules, aucune reconstruction":
        "system taken from the preparation: %d particles, nothing rebuilt",
    "système enregistré illisible (%s) : reconstruction":
        "saved system unreadable (%s): rebuilding",
    "état repris de l'étape précédente (state.xml)":
        "state taken from the previous stage (state.xml)",
    "ATTENTION : aucun état précédent trouvé, cette étape repart de la structure de départ":
        "WARNING: no previous state found, this stage restarts from the starting structure",
    "ni structure .pdb ni ligand : rien à simuler":
        "neither a .pdb structure nor a ligand: nothing to simulate",
    "tâche inconnue : %s": "unknown task: %s",
    "%d atomes portaient un nom déjà pris dans leur résidu : renommés (c'est la cause habituelle "
    "d'un « Particle position is NaN » plus tard)":
        "%d atoms carried a name already taken in their residue: renamed (this is the usual cause "
        "of a \u201cParticle position is NaN\u201d later on)",
    "résidus sans modèle dans le champ de force (ils feront échouer la construction si rien ne les "
    "couvre) :":
        "residues with no template in the force field (they will make the build fail if nothing "
        "covers them):",
    "résidus retirés du système à votre demande : %d":
        "residues removed from the system at your request: %d",
    "boîte de solvatation : %s": "solvation box: %s",
    "boîte de solvatation : cubique (cette version d'OpenMM ne propose pas d'autre forme)":
        "solvation box: cubic (this version of OpenMM offers no other shape)",

    # ---- paramétrage du ligand
    "charges du ligand : AM1-BCC": "ligand charges: AM1-BCC",
    "charges du ligand : NAGL (%s) — AM1-BCC indisponible ici (%s)":
        "ligand charges: NAGL (%s) — AM1-BCC not available here (%s)",
    "ATTENTION : charges du ligand calculées par Gasteiger. AM1-BCC (%s) et NAGL (%s) ont tous "
    "deux échoué. Gasteiger ignore la conformation : l'électrostatique du ligand n'est qu'approchée, "
    "bon pour dégrossir, pas pour un résultat publiable.":
        "WARNING: ligand charges computed by Gasteiger. AM1-BCC (%s) and NAGL (%s) both failed. "
        "Gasteiger ignores the conformation: the ligand electrostatics are only approximate — fine "
        "for a first look, not for a publishable result.",
    "aucun moyen de paramétrer le ligand : ni openmmforcefields ni OpenFF Interchange ne sont "
    "disponibles (%s). La MD de la structure SEULE, sans ligand, fonctionne.":
        "no way to parametrise the ligand: neither openmmforcefields nor OpenFF Interchange is "
        "available (%s). MD of the structure ALONE, without the ligand, does work.",
    "le ligand ne peut pas être paramétré : openmmforcefields ne s'importe pas dans "
    "l'environnement des moteurs. Il y est pourtant embarqué depuis la version 0.25 — reconstruis "
    "les moteurs depuis « Info → Moteurs », ou lance la dynamique sans ligand.":
        "the ligand cannot be parametrised: openmmforcefields will not import in the engine "
        "environment. It has been shipped there since version 0.25 — rebuild the engines from "
        "\u201cInfo \u2192 Engines\u201d, or run the dynamics without the ligand.",
    "le champ de force GAFF demande AmberTools, qui n'existe pas pour Windows : choisis un champ "
    "de force OpenFF (openff-2.x) pour le ligand":
        "the GAFF force field needs AmberTools, which does not exist for Windows: choose an OpenFF "
        "force field (openff-2.x) for the ligand",
    "générateur de modèle inattendu (%d arguments au lieu de 2) : version d'openmmforcefields "
    "incompatible":
        "unexpected template generator (%d arguments instead of 2): incompatible version of "
        "openmmforcefields",

    # ---- minimisation
    "minimisation : %.1f -> %.1f kJ/mol": "minimisation: %.1f -> %.1f kJ/mol",
    "énergie après minimisation : %.1f kJ/mol — le système est tenable":
        "energy after minimisation: %.1f kJ/mol — the system will hold",
    "contact le plus serré après minimisation : %.3f nm (atomes %d et %d)":
        "closest contact after minimisation: %.3f nm (atoms %d and %d)",
    "des positions sont déjà NaN après la minimisation.":
        "some positions are already NaN after the minimisation.",
    "deux atomes sont à %.3f nm l'un de l'autre après minimisation (atomes %d et %d). Aucune "
    "dynamique ne survit à cela : les forces y sont déjà colossales et deviendront infinies dès "
    "les premiers pas. Le système est à reconstruire, pas à simuler plus doucement.":
        "two atoms are %.3f nm apart after minimisation (atoms %d and %d). No dynamics survives "
        "that: the forces there are already enormous and will become infinite within the first few "
        "steps. The system needs rebuilding, not simulating more gently.",
    "énergie non finie après minimisation : le système est intenable tel qu'il est construit. "
    "Causes habituelles, dans l'ordre : ligand mal paramétré (ordres de liaison ou charge nette "
    "faux — donne le SMILES du ligand dans les réglages pour lever le doute), atomes superposés, "
    "résidu sans modèle dans le champ de force.":
        "non-finite energy after minimisation: the system will not hold as it is built. The usual "
        "causes, in order: a badly parametrised ligand (wrong bond orders or net charge — give the "
        "ligand SMILES in the settings to settle it), overlapping atoms, a residue with no "
        "template in the force field.",

    # ---- umbrella conduit pas à pas
    "aucune fenêtre d'umbrella dans ce dossier de travail : lance l'étape « Fenêtres d'umbrella » "
    "avant le PMF.":
        "no umbrella window in this working folder: run the “Umbrella windows” stage "
        "before the PMF.",
    "fenêtres non enregistrées (%s) : le PMF devra être relancé avec elles":
        "windows not saved (%s): the PMF will have to be rerun together with them",

    "MM-GBSA : molécule du ligand indisponible (%s) ; on tentera sans.":
        "MM-GBSA: ligand molecule unavailable (%s); we will try without it.",
    "MM-GBSA : paramètres du ligand indisponibles (%s).":
        "MM-GBSA: ligand parameters unavailable (%s).",
    "la sélection protéine/ligand se recouvre encore : %d atomes pour %d distincts.":
        "the protein/ligand selection still overlaps: %d atoms for %d distinct ones.",

    # ---- traces laissées sur le disque
    "point de reprise indisponible (%s) : la trajectoire reste écrite au fil de l'eau":
        "no checkpoint available (%s): the trajectory is still written as it goes",
    "fichiers écrits dans %s :": "files written in %s:",
    "ATTENTION : le dossier de travail est vide — cette étape n'a produit aucun fichier":
        "WARNING: the working folder is empty — this stage produced no file at all",

    # ---- plateformes et greffons
    "greffons OpenMM chargés depuis %s": "OpenMM plugins loaded from %s",
    "chargement des greffons depuis %s impossible : %s":
        "could not load the plugins from %s: %s",
    "dossier de greffons par défaut : %s (%s)": "default plugin folder: %s (%s)",
    "greffon non chargé : %s": "plugin not loaded: %s",
    "... et %d autres": "... and %d more",
    "plateformes illisibles : %s": "platforms unreadable: %s",
    "plateformes OpenMM disponibles : %s": "OpenMM platforms available: %s",
    "plateforme %s indisponible (%s) : on choisit automatiquement.":
        "platform %s not available (%s): choosing automatically.",
    "plateforme %s écartée après essai : %s": "platform %s set aside after trying it: %s",
    "plateforme : %s (%s) ; fils de calcul : %s (cœurs disponibles : %s)%s":
        "platform: %s (%s); compute threads: %s (cores available: %s)%s",
    "(aucune carte graphique utilisable n'a été trouvée : sur un système solvaté, une carte en "
    "fournirait dix à vingt fois plus. Les lignes « plateforme … écartée » ci-dessus, s'il y en "
    "a, disent pourquoi.)":
        "(no usable graphics card was found: on a solvated system, a card would give ten to twenty "
        "times more. The \u201cplatform … set aside\u201d lines above, if there are any, say why.)",
    "ATTENTION : la plateforme CPU manque. Il reste %s, qui ne convient pas à un système solvaté : "
    "c'est l'implémentation de référence, écrite pour vérifier les autres. Les greffons ci-dessus "
    "disent ce qui a échoué — presque toujours une DLL absente ou en conflit. Réinstaller les "
    "moteurs (Info → Moteurs) remet un jeu cohérent.":
        "WARNING: the CPU platform is missing. What is left is %s, which is not suited to a "
        "solvated system: it is the reference implementation, written to check the others. The "
        "plugins above say what failed — almost always a missing or conflicting DLL. Reinstalling "
        "the engines (Info \u2192 Engines) restores a consistent set.",
    "seule la plateforme « Reference » est disponible. C'est l'implémentation de référence "
    "d'OpenMM, écrite pour vérifier les autres : elle est de l'ordre de cent fois plus lente et "
    "n'est pas prévue pour un système solvaté. Les lignes « greffon non chargé » ci-dessus disent "
    "ce qui a empêché la plateforme CPU de se charger. Réinstalle les moteurs (Info → Moteurs) : "
    "cela remet un jeu de DLL cohérent.":
        "only the \u201cReference\u201d platform is available. It is OpenMM's reference "
        "implementation, written to check the others: it is on the order of a hundred times slower "
        "and is not meant for a solvated system. The \u201cplugin not loaded\u201d lines above say "
        "what stopped the CPU platform from loading. Rebuild the engines (Info \u2192 Engines): "
        "that restores a consistent set of DLLs.",

    # ---- étapes, retenues, avertissements d'enchaînement
    "%s : %.1f ps en %s, soit %.1f ns/jour": "%s: %.1f ps in %s, that is %.1f ns/day",
    "%s progressif : %d atomes lourds du soluté retenus, relâchés en %d paliers ; %.1f ps ajoutés "
    "aux %.1f ps demandés":
        "%s in steps: %d heavy atoms of the solute restrained, released over %d stages; %.1f ps "
        "added to the %.1f ps asked for",
    "%s terminé, retenues retirées": "%s finished, restraints removed",
    "retenues impossibles (%s) : départ direct à %.0f K":
        "restraints not possible (%s): starting straight at %.0f K",
    "état de départ de « %s » : force maximale %.3g kJ/mol/nm":
        "starting state of \u201c%s\u201d: largest force %.3g kJ/mol/nm",
    "ATTENTION avant « %s » : l'état de départ porte déjà une force de %.3g kJ/mol/nm (un système "
    "sain reste sous 1e4). Ce n'est donc pas cette étape qui a cassé quelque chose, c'est ce "
    "qu'elle a reçu.":
        "WARNING before \u201c%s\u201d: the starting state already carries a force of %.3g "
        "kJ/mol/nm (a healthy system stays below 1e4). So it is not this stage that broke "
        "something, it is what it was given.",
    "cette étape ne peut pas être lancée : %s n'%s pas encore %s dans ce dossier de travail. Une "
    "structure qui sort de la solvatation porte des contacts que personne n'a défaits ; la lancer "
    "en dynamique ne donne pas une trajectoire médiocre, elle n'en donne aucune — les forces y "
    "valent couramment 10⁵ kJ/mol/nm et la trajectoire part en NaN au premier pas. Lance %s "
    "d'abord.":
        "this stage cannot be run: %s %s not been %s yet in this working folder. A structure fresh "
        "out of solvation carries contacts that nobody has undone; running dynamics on it does not "
        "give a poor trajectory, it gives none at all — the forces there commonly reach 10\u2075 "
        "kJ/mol/nm and the trajectory goes to NaN on the first step. Run %s first.",

    # ---- umbrella, PMF, MM-GBSA
    "ATTENTION : recouvrement insuffisant entre les fenêtres %s — le PMF sera peu fiable à ces "
    "endroits":
        "WARNING: not enough overlap between windows %s — the PMF will be unreliable there",
    "groupes vides pour la coordonnée (groupe 1 : %d atomes, groupe 2 : %d atomes) — vérifie les "
    "sélections":
        "empty groups for the coordinate (group 1: %d atoms, group 2: %d atoms) — check the "
        "selections",
    "MM-GBSA : %d images retenues (1 sur %d)": "MM-GBSA: %d frames kept (1 in %d)",
    "MM-GBSA : le champ de forces n'accepte pas ce sous-système (%s). Un ligand non protéique "
    "demande ses propres paramètres.":
        "MM-GBSA: the force field does not accept this subsystem (%s). A non-protein ligand needs "
        "parameters of its own.",

    # ---- docking : structures et préparation
    "%s : reprise de la copie déjà téléchargée (%s)":
        "%s: reusing the copy already downloaded (%s)",
    "%s : structure obtenue depuis %s et gardée pour les prochaines fois":
        "%s: structure obtained from %s and kept for next time",
    "%s : téléchargement depuis %s…": "%s: downloading from %s…",
    "%s a échoué (%s)": "%s failed (%s)",
    "Impossible d'obtenir la structure %s.\n\n\nLes trois banques ont été essayées. Si la machine "
    "n'a pas accès à Internet, téléchargez le fichier %s.pdb depuis rcsb.org sur un autre poste, "
    "puis donnez son CHEMIN à la place du code : le docking fonctionne entièrement hors ligne à "
    "partir d'un fichier local.":
        "Could not obtain structure %s.\n\n\nAll three banks were tried. If the machine has no "
        "access to the internet, download the file %s.pdb from rcsb.org on another computer, then "
        "give its PATH instead of the code: docking works entirely offline from a local file.",
    "fichier PDB vide ou illisible": "PDB file empty or unreadable",
    "aucun ligand co-cristallisé trouvé pour le redocking":
        "no co-crystallised ligand found for the redocking",
    "récepteur : %d atomes de protéine, %d eau, %d métaux, %d atomes de cofacteurs (%s)":
        "receptor: %d protein atoms, %d water, %d metals, %d cofactor atoms (%s)",
    "recepteur deja prepare : reutilise (%s)": "receptor already prepared: reused (%s)",
    "reconstruction des résidus manquants demandée : %d boucle(s)":
        "rebuilding of the missing residues asked for: %d loop(s)",
    "mode métalloprotéine : aucun métal coché, on garde tous les métaux présents":
        "metalloprotein mode: no metal ticked, every metal present is kept",
    "PDBFixer indisponible (%s : %s) -> repli": "PDBFixer not available (%s: %s) -> fallback",
    "ligand préparé par l'interface Python de Meeko":
        "ligand prepared by the Meeko Python interface",
    "Meeko a échoué : ligand préparé par Open Babel":
        "Meeko failed: ligand prepared by Open Babel",
    "Meeko a refusé le récepteur : préparation par Open Babel (récepteur rigide)":
        "Meeko refused the receptor: prepared by Open Babel (rigid receptor)",
    "Ni Meeko ni Open Babel n'ont pu préparer le récepteur (voir le journal)":
        "Neither Meeko nor Open Babel could prepare the receptor (see the log)",
    "préparation du ligand impossible ()": "ligand preparation failed ()",
    "conversion des poses impossible ()": "pose conversion failed ()",
    "réponse sans coordonnées": "reply with no coordinates",
    "récepteur PDBQT : %d ligne(s) de commentaire ôtée(s) (%s) — Vina les refuse":
        "PDBQT receptor: %d comment line(s) removed (%s) — Vina refuses them",
    "modèle idéal de %s : %s a échoué (%s)": "ideal template for %s: %s failed (%s)",
    "modèle idéal de %s indisponible : ordres de liaison déduits des distances (l'écart "
    "quadratique de redocking, mesuré sur les atomes lourds, n'en dépend pas)":
        "ideal template for %s not available: bond orders worked out from the distances (the "
        "redocking root-mean-square deviation, measured on the heavy atoms, does not depend on "
        "them)",
    "ordres de liaison du modèle idéal inapplicables (%s) : perception à partir des distances":
        "bond orders of the ideal template cannot be applied (%s): perceived from the distances",
    "Vina a échoué :": "Vina failed:",
    "smina a échoué :": "smina failed:",
    "smina est absent de cette installation": "smina is missing from this installation",

    # ---- PySCF
    "ATTENTION : %d fréquence(s) imaginaire(s) trouvée(s), %d attendue(s) pour %s.":
        "WARNING: %d imaginary frequency/frequencies found, %d expected for %s.",
    "ATTENTION : l'optimisation n'a pas convergé en %d cycles":
        "WARNING: the optimisation did not converge in %d cycles",
    "D3 indisponible (%s) : calcul SANS dispersion":
        "D3 not available (%s): calculation WITHOUT dispersion",
    "grille d'intégration : construction impossible (%s)":
        "integration grid: could not be built (%s)",
    "les fréquences sont calculées parce que la tâche choisie est « %s » ; ni l'ESP ni les "
    "fonctions de Fukui n'en ont besoin — une tâche « Optimisation » seule suffirait et ferait "
    "l'économie du hessien, de loin la partie la plus chère de ce calcul.":
        "the frequencies are computed because the task chosen is \u201c%s\u201d; neither the ESP "
        "nor the Fukui functions need them — an \u201cOptimisation\u201d task alone would do and "
        "would save the Hessian, by far the most expensive part of this calculation.",
}


#: Messages dont une valeur est CONCATÉNÉE à la suite (« Vina a échoué : » + le texte de l'erreur).
#: Aucune clé exacte ne peut les attraper, puisque la ligne affichée contient la valeur. Ils sont
#: donc traduits comme fragments, à l'intérieur de la ligne composée.
MORCEAUX_MOTEURS = {
    # les noms d'étape, tels que le worker les écrit dans ses phrases
    "chauffage NVT": "NVT heating", "équilibrage NPT": "NPT equilibration",
    "chauffage": "heating", "équilibrage": "equilibration",
    "minimisation": "minimisation", "préparation": "preparation",
    "Vina a échoué :": "Vina failed:",
    "smina a échoué :": "smina failed:",
    "résidus sans modèle dans le champ de force (ils feront échouer la construction si rien ne les "
    "couvre) :":
        "residues with no template in the force field (they will make the build fail if nothing "
        "covers them):",
}
