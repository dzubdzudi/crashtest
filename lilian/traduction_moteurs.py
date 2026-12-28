# -*- coding: utf-8 -*-
"""Journaux et rapports des sources EMBARQUÉES (md/, dock/, qm/) — français -> anglais.

`md/worker_src.py`, `dock/worker_src.py` et `qm/pyscfrun.py` portent le programme du sous-processus
dans un littéral de plusieurs centaines de lignes. Les scanners y voyaient une seule chaîne et
annonçaient zéro message français : d'où des journaux de dynamique restés entièrement français,
rapport de fin compris, alors que les autres moteurs étaient traduits depuis plusieurs lots.

Ces messages arrivent dans l'interface par `on_log`, qui les traduit à l'affichage.
"""

MOTEURS = {
    '  %d gradients calculés — %d %%':
        '  %d gradients computed — %d %%',
    'au plus %s':
        'at most %s',
    '%d min %02d s':
        '%d min %02d s',
    '%d h %02d min':
        '%d h %02d min',
    '%d s':
        '%d s',

    "Mémoire insuffisante pendant la construction des termes de Coulomb et d'échange%s. Le calcul a déjà été repris une fois avec une promesse de mémoire réduite, sans succès. Trois parades, de la plus simple à la plus radicale : réduire le nombre de fils de calcul dans « Extras » — chaque fil réserve sa propre place —, prendre une base plus petite, dont la taille des tableaux suit la quatrième puissance, ou fermer les autres applications. Pour un scan, un niveau semi-empirique (GFN2-xTB) fait le même travail sans ce coût.":
        'Not enough memory while building the Coulomb and exchange terms%s. The calculation was already retried once with a smaller memory promise, without success. Three ways out, from the simplest to the most drastic: reduce the number of compute threads in “Extras” — each thread reserves its own space —, choose a smaller basis set, whose array sizes follow the fourth power, or close other applications. For a scan, a semi-empirical level (GFN2-xTB) does the same job without this cost.',
    'Mémoire refusée par le système : on reprend le calcul en promettant %d Go au lieu de %d.':
        'The system refused the memory: retrying with a promise of %d GB instead of %d.',

    'image %d/%d':
        'image %d of %d',
    '%s : Meeko (ligand)':
        '%s: Meeko (ligand)',

    'MM-GBSA : ligand retenu, résidu %s, %d atomes.':
        'MM-GBSA: ligand selected, residue %s, %d atoms.',
    "le groupe retenu comme ligand (%s) est lié par covalence à la protéine (%d liaison(s)) : MM-GBSA ne s'applique pas à un ligand covalent.":
        'the group selected as the ligand (%s) is covalently bound to the protein (%d bond(s)): MM-GBSA does not apply to a covalent ligand.',
    "aucun ligand trouvé dans la trajectoire (résidus cherchés : %s, puis par exclusion du solvant et des ions). MM-GBSA n'a de sens que pour un complexe.":
        'no ligand found in the trajectory (residues searched: %s, then by excluding solvent and ions). MM-GBSA only makes sense for a complex.',

    "Ligand retenu pour l'analyse : résidu %s, %d atomes.":
        'Ligand used for the analysis: residue %s, %d atoms.',

    "RMSD interne du ligand non calculé (%s) ; le reste de l'analyse est intact.":
        'Ligand internal RMSD not computed (%s); the rest of the analysis is intact.',

    'Temps du scan : %.0f s pour %d images, soit %.1f s par image en moyenne ; la plus longue a pris %.1f s (image %d).':
        'Scan timing: %.0f s for %d images, i.e. %.1f s per image on average; the longest took %.1f s (image %d).',

    '%s : préparation de repli (%s)':
        '%s: fallback preparation (%s)',
    'lecture de la structure…':
        'reading the structure…',
    'résidus et atomes manquants…':
        'missing residues and atoms…',
    "solvatation (boîte + ions)… c'est l'étape la plus longue de la préparation":
        'solvation (box + ions)… this is the longest preparation step',
    'analyse de la trajectoire…':
        'analysing the trajectory…',
    'MM-GBSA sur la trajectoire…':
        'MM-GBSA over the trajectory…',
    'calcul électronique…':
        'electronic calculation…',
    'optimisation de la géométrie…':
        'geometry optimisation…',
    'fréquences harmoniques…':
        'harmonic frequencies…',
    'Point simple (molden)…':
        'Single point (molden)…',
    'Point simple du cation (N−1)…':
        'Single point of the cation (N−1)…',
    "Point simple de l'anion (N+1)…":
        'Single point of the anion (N+1)…',
    'Optimisation préalable…':
        'Preliminary optimisation…',
    'Fréquences : est-ce vraiment un état de transition ?':
        'Frequencies: is this really a transition state?',
    'Optimisation (neutre)…':
        'Optimisation (neutral)…',
    'Orbitales frontières (lobes)…':
        'Frontier orbitals (lobes)…',
    'contrôle de neutralité : potentiel moyen au bord %+.1f kcal/mol (charge nette %+.2f e)':
        'neutrality check: mean potential at the box edge %+.1f kcal/mol (net charge %+.2f e)',
    "potentiel sur la surface d'isodensité (%.4f a.u.) : %+.1f à %+.1f kcal/mol":
        'potential on the isodensity surface (%.4f a.u.): %+.1f to %+.1f kcal/mol',
    'ATTENTION : la carte est décalée de %+.0f kcal/mol alors que la molécule est neutre. Ses valeurs absolues ne sont pas exploitables ; seuls les contrastes le restent.':
        'WARNING: the map is offset by %+.0f kcal/mol although the molecule is neutral. Its absolute values cannot be used; only the contrasts remain meaningful.',
    "Tout ce qu'il faut pour la dynamique est présent. Détail dans le journal.":
        'Everything needed for the dynamics is present. Details in the log.',
    'Analyse QTAIM':
        'QTAIM analysis',
    'Collage annulé.':
        'Paste cancelled.',
    'Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quoi à quoi — et non une barrière publiable. Reprends le col en DFT pour la valeur.':
        'Reminder: a GFN2 saddle gives the TOPOLOGY of the path — which saddle links what to what — not a publishable barrier. Re-run the saddle in DFT for the value.',

    "MM-GBSA : ligand ramené dans l'image la plus proche de la protéine sur %d image(s) — il avait traversé la boîte périodique.":
        'MM-GBSA: ligand moved back into the periodic image nearest the protein on %d frame(s) — it had crossed the periodic box.',
    'MM-GBSA : recentrage périodique impossible (%s) — calcul poursuivi tel quel.':
        'MM-GBSA: periodic re-centring not possible (%s) — calculation continued as is.',

    "Image %d : distance demandée %.3f Å, obtenue %.3f Å — la contrainte n'a pas tenu contre la répulsion.":
        'Image %d: requested distance %.3f Å, obtained %.3f Å — the restraint did not hold against the repulsion.',

    '%s : préparation du récepteur (pdbfixer, pH %.1f)':
        '%s: receptor preparation (pdbfixer, pH %.1f)',
    "Impossible d'obtenir la structure %s.\n":
        'Could not obtain structure %s.\n',
    "xtb n'a pas pu finir : %s":
        'xtb could not finish: %s',
    'Dossier       : %s':
        'Folder        : %s',
    'image illisible : %s':
        'unreadable image: %s',
    'Image illisible : %s':
        'Unreadable image: %s',
    'Air : %d molécule(s) ajoutée(s) — %s':
        'Air: %d molecule(s) added — %s',
    'Point critique n° %d — %s · %s · ρ = %.4f · ∇²ρ = %+.4f · E ≈ %.2f kcal/mol':
        'Critical point no. %d — %s · %s · ρ = %.4f · ∇²ρ = %+.4f · E ≈ %.2f kcal/mol',
    '# bloc %d : %s (difficulté %s/5) — %d molécule(s) écartée(s)':
        '# block %d: %s (difficulty %s/5) — %d molecule(s) discarded',
    "Mémoire insuffisante pendant les intégrales sur grille%s. Cette version taille les blocs sur la mémoire et non sur le nombre de points, ce qui supprime la cause : si le message revient, c'est qu'il reste vraiment trop peu de place. Réduis le nombre de fils de calcul dans « Extras », prends une base plus petite, ou ferme les autres applications. Pour un scan, un niveau semi-empirique (GFN2-xTB) fait le même travail sans ce coût.":
        'Not enough memory during the grid integrals%s. This version sizes the blocks on available memory rather than on the number of points, which removes that cause: if the message comes back, there really is too little room left. Reduce the number of compute threads in “Extras”, choose a smaller basis set, or close other applications. For a scan, a semi-empirical level (GFN2-xTB) does the same job without this cost.',
    "Mémoire insuffisante%s. Le système a refusé une allocation et le calcul s'est arrêté. Trois parades, de la plus simple à la plus radicale : réduire le nombre de fils de calcul dans « Extras » (chaque fil réserve sa propre place), prendre une base plus petite — c'est elle qui fixe la taille des tableaux, qui croissent comme sa quatrième puissance —, ou fermer les autres applications. Pour un scan, un niveau semi-empirique (GFN2-xTB) fait le même travail sans ce coût.":
        'Not enough memory%s. The system refused an allocation and the calculation stopped. Three remedies, from the simplest to the most drastic: reduce the number of compute threads in “Extras” (each thread reserves its own room), choose a smaller basis set — it sets the size of the arrays, which grow as its fourth power —, or close other applications. For a scan, a semi-empirical level (GFN2-xTB) does the same job without this cost.',

    'Zéro est correct : le ligand a quitté la poche (%.2f nm).':
        'Zero is correct: the ligand has left the pocket (%.2f nm).',
    'Résultat faux, à ne pas utiliser : ligand au contact (%.2f nm).':
        'Wrong result, do not use: ligand in contact (%.2f nm).',

    'Résultat inexploitable : distance protéine–ligand non mesurable.':
        'Unusable result: protein-ligand distance could not be measured.',
    "Zéro est ici correct : le ligand a quitté la poche (au plus près %.2f nm), il n'y a plus d'interaction à mesurer.":
        'Zero is correct here: the ligand has left the pocket (closest approach %.2f nm), there is no interaction left to measure.',
    "Résultat faux, à ne pas utiliser : le ligand est au contact (%.2f nm) et l'énergie d'interaction ressort pourtant nulle.":
        'Wrong result, do not use: the ligand is in contact (%.2f nm) yet the interaction energy comes out as zero.',

    "L'énergie d'interaction est nulle et la distance protéine–ligand n'a pas pu être mesurée : ce résultat n'est pas exploitable.":
        'The interaction energy is zero and the protein-ligand distance could not be measured: this result cannot be used.',
    "Le ligand s'est éloigné de la protéine (au plus près : %.2f nm) : il n'y a plus d'interaction à mesurer, et une énergie nulle est ici le résultat correct, non une panne de calcul.":
        'The ligand has moved away from the protein (closest approach: %.2f nm): there is no interaction left to measure, and a zero energy is the correct result here, not a failed calculation.',
    "Le ligand est au contact de la protéine (au plus près : %.2f nm) et l'énergie d'interaction ressort pourtant nulle : ce résultat est faux, il ne faut pas s'en servir.":
        'The ligand is in contact with the protein (closest approach: %.2f nm) yet the interaction energy comes out as zero: this result is wrong and must not be used.',

    "Géométrie non calculable (%d/12) : l'optimiseur est repoussé vers une zone calculable.":
        'Geometry cannot be computed (%d/12): the optimiser is pushed back towards a computable region.',

    "Axe du temps : les réglages annoncent %.3f ps entre images, la trajectoire en montre %.3f ps. C'est la trajectoire qui fait foi.":
        'Time axis: the settings announce %.3f ps between frames, the trajectory shows %.3f ps. The trajectory is what counts.',

    "xtb n'a pas produit de gradient (code %s).%s Dernières lignes :\n%s":
        'xtb produced no gradient (exit code %s).%s Last lines:\n%s',
    "\nLa SCF n'a pas convergé, même en relâchant les réglages. Cela vient presque toujours de la géométrie de départ (atomes trop proches, liaison à moitié dessinée) ou d'une charge ou d'une multiplicité qui ne correspondent pas à la molécule.":
        '\nThe SCF did not converge, even with the settings relaxed. This almost always comes from the starting geometry (atoms too close, a half-drawn bond) or from a charge or a multiplicity that does not match the molecule.',

    '  %d gradients calculés':
        '  %d gradients computed',
    'Chemin de réaction intrinsèque : hessienne initiale (%d gradients)…':
        'Intrinsic reaction coordinate: initial Hessian (%d gradients)…',
    "Bande élastique : %d cycle(s) d'optimisation":
        'Elastic band: %d optimisation cycle(s)',
    'point selle atteint en %d pas et %d gradients':
        'saddle point reached in %d steps and %d gradients',
    'chemin de %d images':
        'path of %d images',
    'ESP GFN2 : de %.1f à %.1f kcal/mol sur la grille':
        'GFN2 ESP: from %.1f to %.1f kcal/mol over the grid',
    "Rappel : GFN2 est semi-empirique. La carte situe correctement les régions riches et pauvres en électrons ; ses valeurs absolues ne valent pas celles d'une DFT.":
        'Reminder: GFN2 is semi-empirical. The map places the electron-rich and electron-poor regions correctly; its absolute values do not match those of a DFT calculation.',
    "Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas une barrière de référence. Refais le point en DFT avant d'annoncer une énergie d'activation.":
        'Reminder: a GFN2 saddle point gives the TOPOLOGY of the path - which saddle links which minima - not a reference barrier. Redo the point in DFT before quoting an activation energy.',
    "Rappel : la bande donne un col APPROCHÉ. Passe-le en OptTS pour le resserrer, puis en fréquences pour vérifier qu'il n'a qu'une seule fréquence imaginaire.":
        'Reminder: the band gives an APPROXIMATE saddle point. Refine it with OptTS, then run frequencies to check that it has exactly one imaginary frequency.',
    "départ demandé %.3f Å ; la molécule est à %.3f Å : elle est d'abord amenée au départ":
        'requested start %.3f A; the molecule is at %.3f A: it is first brought to the start',
    'optimisation initiale terminée ; distance %.3f Å (imposée : %.3f Å)':
        'initial optimisation done; distance %.3f A (constrained to %.3f A)',
    'optimisation initiale sans résultat exploitable : scan lancé sur la géométrie telle quelle':
        'initial optimisation gave nothing usable: the scan starts from the geometry as it is',
    "départ demandé %.3f Å ; la molécule est à %.3f Å : la première image l'y amène":
        'requested start %.3f A; the molecule is at %.3f A: the first image brings it there',
    "recherche d'état de transition : %d atomes, hessienne « %s », au plus %d pas":
        'transition-state search: %d atoms, Hessian « %s », at most %d steps',
    "la hessienne de départ coûte %d gradients ; c'est ce que GFN2 rend abordable":
        'the initial Hessian costs %d gradients; that is what GFN2 makes affordable',
    'IRC %s : la hessienne de départ coûte %d gradients':
        'IRC %s: the initial Hessian costs %d gradients',
    'NEB : %d images, %d cycles au plus — chaque cycle coûte %d gradients':
        'NEB: %d images, at most %d cycles - each cycle costs %d gradients',

    'SCF non convergée : reprise avec %s':
        'SCF did not converge: retrying with %s',

    "ATTENTION : charges du ligand calculées par Gasteiger directement avec RDKit. AM1-BCC (%s), NAGL (%s) et Gasteiger via OpenFF (%s) ont tous échoué. Gasteiger ignore la conformation : l'électrostatique du ligand n'est qu'approchée, bon pour dégrossir, pas pour un résultat publiable.":
        'WARNING: ligand charges computed by Gasteiger directly with RDKit. AM1-BCC (%s), NAGL (%s) and Gasteiger through OpenFF (%s) all failed. Gasteiger ignores the conformation: the ligand electrostatics is only approximate, fine for a first look, not for a publishable result.',
    "MM-GBSA : l'ordre des atomes du ligand ne correspond pas : liaisons non reposées.":
        'MM-GBSA: the ligand atom order does not match: bonds not restored.',

    'MM-GBSA : le ligand relu compte %d atomes pour %d dans la molécule : liaisons non reposées.':
        'MM-GBSA: the ligand read back has %d atoms against %d in the molecule: bonds not restored.',
    'MM-GBSA : %d liaisons reposées sur le ligand (le fichier PDB ne les porte pas).':
        'MM-GBSA: %d bonds restored on the ligand (a PDB file does not carry them).',
    "aucune méthode de charges partielles n'a abouti pour le ligand : AM1-BCC (%s), NAGL (%s), Gasteiger (%s)":
        'no partial-charge method succeeded for the ligand: AM1-BCC (%s), NAGL (%s), Gasteiger (%s)',
    'analyse de la trajectoire impossible (%s)':
        'could not analyse the trajectory (%s)',
    "Recherche d'état de transition : hessienne initiale (%d gradients)…":
        'Transition-state search: initial Hessian (%d gradients)…',
    'Chemin de réaction intrinsèque : hessienne initiale (%d gradients)…':
        'Intrinsic reaction coordinate: initial Hessian (%d gradients)…',
    'Bande élastique%s : %d images, %d cycles au plus — chaque cycle coûte %d gradients':
        'Elastic band%s: %d images, at most %d cycles - each cycle costs %d gradients',
    ' avec image grimpante':
        ' with a climbing image',
    "Bande élastique : %d cycle(s) d'optimisation":
        'Elastic band: %d optimisation cycle(s)',
    "le calcul s'est arrêté sans produire de résultat (code %s).%s":
        'the calculation stopped without producing a result (code %s).%s',
    'résultat illisible : %s':
        'unreadable result: %s',
    'Bande élastique : %s':
        'Elastic band: %s',
    "Seconde branche : de %.3f Å (où la première s'est arrêtée) à %.3f Å":
        'Second leg: from %.3f A (where the first one stopped) to %.3f A',

    # ---- recherche du ligand pour MM-GBSA (lot 70) ----
    "ligand lu depuis le %s": "ligand read from the %s",
    "réglages": "settings",
    "dossier de travail": "working folder",
    "ligand déduit de la structure : %s (charge totale %+d, %d atomes) — AUCUN fichier de ligand "
    "n'a été fourni, la chimie est donc supposée":
        "ligand inferred from the structure: %s (total charge %+d, %d atoms) — NO ligand file was "
        "supplied, so the chemistry is an assumption",
    "ligand : aucune charge totale essayée (%s) ne donne de molécule cohérente":
        "ligand: none of the total charges tried (%s) gives a consistent molecule",
    "ligand : déduction depuis la structure impossible (%s)":
        "ligand: cannot be inferred from the structure (%s)",
    "le ligand n'a pas pu être recopié dans le dossier de travail (%s)":
        "the ligand could not be copied into the working folder (%s)",
    "MM-GBSA : molécule du ligand indisponible (%s) ; on tentera sans.":
        "MM-GBSA: ligand molecule unavailable (%s); we will try without it.",

    # ---- multiplicité de spin, gabarits (lot 69) ----
    "%d électron(s) célibataire(s) dessiné(s) : multiplicité %d":
        "%d unpaired electron(s) drawn: multiplicity %d",
    "%d électron(s) célibataire(s) dessiné(s), mais incompatible avec %d électrons : multiplicité %d retenue":
        "%d unpaired electron(s) drawn, but inconsistent with %d electrons: multiplicity %d kept",
    "%s(%d+) : configuration d%d, état haut spin usuel -> multiplicité %d. À vérifier : champ des ligands et état de spin réel":
        "%s(%d+): d%d configuration, usual high-spin state -> multiplicity %d. To be checked: ligand field and actual spin state",
    "métal de transition (%s) : multiplicité %d par parité des électrons, mais l'état de spin dépend des ligands — vérifie-la dans Extras":
        "transition metal (%s): multiplicity %d from electron parity, but the spin state depends on the ligands — check it in Extras",
    "%d électrons (nombre pair), aucun radical : singulet":
        "%d electrons (even number), no radical: singlet",
    "%d électrons (nombre impair) : doublet":
        "%d electrons (odd number): doublet",

    # ---- gabarits des moteurs quantiques, formatés pendant le calcul (lot 69) ----
    " (%.1f Go demandés d'un coup)":
        " (%.1f GB requested at once)",
    "--- réglages du calcul ---\n%s\n--- journal du moteur ---\n":
        "--- calculation settings ---\n%s\n--- engine log ---\n",
    "Le moteur s'est arrêté sans produire de résultat (code %d).":
        "The engine stopped without producing a result (code %d).",
    "Le moteur s'est arrêté sans produire de résultat (code %d). Fin du journal :\n  %s":
        "The engine stopped without producing a result (code %d). End of the log:\n  %s",
    "PySCF n'a rien produit (code %s).\n%s\n\nJournal complet, réglages compris, dans :\n%s":
        "PySCF produced nothing (code %s).\n%s\n\nThe full log, settings included, is in:\n%s",
    "densité sur %dx%dx%d = %d points…":
        "density on %dx%dx%d = %d points…",
    "potentiel électrostatique sur %d points (la partie coûteuse)…":
        "electrostatic potential on %d points (the expensive part)…",
    "résultat PySCF illisible : ":
        "PySCF result unreadable: ",
    "étape %d — %s":
        "step %d — %s",
    "Fréquences de l'image /…":
        "Frequencies of frame /…",
    "Recherche d'état de transition : %s : %s":
        "Transition-state search: %s: %s",
    "Scan : optimisation initiale à distance imposée (%.3f Å)…":
        "Scan: initial optimisation at the imposed distance (%.3f A)…",
    "Ce n'est pas un état de transition d'ordre un : %d fréquences imaginaires. Un col d'ordre supérieur ne relie pas deux minima.":
        "This is not a first-order transition state: %d imaginary frequencies. A higher-order saddle does not connect two minima.",
    "point selle atteint en %d pas et %d gradients":
        "saddle point reached in %d steps and %d gradients",
    "%d liaison(s) de la géométrie sans point critique : %s. Il peut s'agir d'une liaison déduite à tort de la seule distance, ou d'une géométrie à réoptimiser.":
        "%d bond(s) of the geometry have no critical point: %s. These may be bonds wrongly inferred from distance alone, or the geometry may need reoptimising.",
    "La relation de Poincaré–Hopf donne %d au lieu de 1 : la recherche a probablement manqué un point critique, ou en a retenu un de trop. Les valeurs ci-dessous restent justes point par point, mais la liste n'est pas forcément complète.":
        "The Poincare-Hopf relation gives %d instead of 1: the search probably missed a critical point, or kept one too many. The values below remain correct point by point, but the list is not necessarily complete.",
    " ne correspond pas au fichier (%.2f électrons attendus, %.2f dans le fichier)":
        " does not match the file (%.2f electrons expected, %.2f in the file)",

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
    "attention : sans fichier de ligand, l'étape MM-GBSA échouera sur ces résidus — "
    "fournissez le ligand en SDF dans la préparation si vous comptez la lancer":
        "warning: without a ligand file, the MM-GBSA stage will fail on these residues — supply "
        "the ligand as an SDF file in the preparation step if you intend to run it",
    "MM-GBSA : aucun fichier de ligand fourni pour ce calcul.":
        "MM-GBSA: no ligand file was supplied for this run.",
    "MM-GBSA : paramètres du ligand indisponibles (%s).":
        "MM-GBSA: ligand parameters unavailable (%s).",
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
    'activée': 'enabled',
    'désactivée': 'disabled',
    'activé': 'enabled',
    'désactivé': 'disabled',
    'eau': 'water',
    'aucune': 'none',
    'aucun': 'none',
    'inconnu': 'unknown',
    'inconnue': 'unknown',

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
