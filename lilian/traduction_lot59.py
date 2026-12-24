"""Traductions du lot 59 : les textes qui restaient français une fois leurs valeurs
posées.

Ce sont des MODÈLES : le texte fixe se traduit, puis les valeurs y entrent. Soudés à leur
valeur, ils ne correspondaient plus à aucune entrée et restaient dans leur langue d'origine —
c'est ainsi qu'une interface se retrouve à moitié traduite sans que rien ne le signale.

L'anglais est écrit en premier, par convention.
"""
from typing import Dict

LOT59: Dict[str, str] = {
    '\n\nCe code contient la chaîne complète':
        '\n\nThis code holds the whole chain: the blocks, their settings and their bounds. Reading it back rebuilds exactly the same screening.',
    '\n\nCe code contient la chaîne complète : les blocs, leurs réglages et leurs bornes. Le relire reconstruit exactement le même criblage.':
        '\n\nThis code holds the whole chain: the blocks, their settings and their bounds. Reading it back rebuilds exactly the same screening.',
    "\n\nIl contient la version, la machine, l'état des moteurs":
        '\n\nIt holds the version, the machine, the state of the engines, the last run and the tail of the logs. No personal file path: only names.',
    "\n\nIl contient la version, la machine, l'état des moteurs, le dernier calcul et la fin des journaux. Aucun chemin de fichier personnel : seulement des noms.":
        '\n\nIt holds the version, the machine, the state of the engines, the last run and the tail of the logs. No personal file path: only names.',
    '\n\nIl contient la version, la machine, les bibliothèques':
        '\n\nIt holds the version, the machine, the libraries, the state of the engines, the last run started and the tail of the logs. No personal file path: only names.',
    "\n\nIl contient la version, la machine, les bibliothèques, l'état des moteurs, le dernier calcul lancé et la fin des journaux. Aucun chemin de fichier personnel : seulement des noms.":
        '\n\nIt holds the version, the machine, the libraries, the state of the engines, the last run started and the tail of the logs. No personal file path: only names.',
    '\n\nLes orbitales, les fonctions de Fukui':
        '\n\nOrbitals, Fukui functions, ESP maps and densities are affected.\nRendering on the processor gives exactly the same picture, simply more slowly.',
    '\n\nLes orbitales, les fonctions de Fukui, les cartes ESP et les densités sont concernées.\nLe rendu par le processeur donne exactement la même image, mais beaucoup plus lentement.':
        '\n\nOrbitals, Fukui functions, ESP maps and densities are affected.\nRendering on the processor gives exactly the same picture, simply more slowly.',
    '\n\nÊtes-vous sûr ?':
        '\n\nAre you sure?',
    '\n(texte du journal copié':
        '\n(log text copied to the clipboard)',
    '\n(texte du journal copié dans le presse-papiers)':
        '\n(log text copied to the clipboard)',
    '\n--- rapport de compilation ---\n':
        '\n--- BUILD REPORT ---\n',
    '\n--- résumé ---\n':
        '\n--- SUMMARY ---\n',
    '\nDossier : ':
        '\nFolder: ',
    '\nRapport non écrit : %s':
        '\nReport not written: %s',
    '\nRapport écrit : %s':
        '\nReport written: %s',
    '\nÀ SAVOIR : ':
        '\nWORTH KNOWING: ',
    '  %s : %6.1f ms par image  (%.0f images/s)':
        '  %s: %6.1f ms per frame  (%.0f frames/s)',
    "  (l'image à l'arrêt n'est calculée":
        '  (the still frame is computed only once: it is then kept in memory)',
    "  (l'image à l'arrêt n'est calculée qu'une fois : elle est ensuite gardée en mémoire)":
        '  (the still frame is computed only once: it is then kept in memory)',
    '  géométrie 3D par %s%s':
        '  3D geometry by %s%s',
    ' (imaginaire)':
        ' (imaginary)',
    ' (indisponible : aucune fenêtre principale)':
        ' (not available: no main window)',
    ' (masquée)':
        ' (hidden)',
    ' ; meilleur score %s kcal/mol (%s)':
        ' ; best score %s kcal/mol (%s)',
    ' ; sans référence TMS : valeurs = écrans σ':
        ' ; without a TMS reference: the values are σ shieldings',
    ' ; TMS σC %.2f, σH %.2f (%s)':
        ' ; TMS σC %.2f, σH %.2f (%s)',
    ' ; échec : ':
        ' ; failed: ',
    ' Cliquer pour le diagnostic complet.':
        ' Click for the full diagnostic.',
    ' et dans « %s ».':
        ' and in “%s”.',
    ' Voir le journal.':
        ' See the log.',
    ' · pastilles jaunes':
        ' · yellow dots: interface bond points (value of ρ)',
    " · pastilles jaunes : points de liaison d'interface (valeur de ρ)":
        ' · yellow dots: interface bond points (value of ρ)',
    ' · pastilles vertes':
        ' · green dots: residues of the site',
    ' · pastilles vertes : résidus du site':
        ' · green dots: residues of the site',
    ' — barème %s':
        ' — %s scoring',
    ' — « Animer » pour le voir':
        ' — “Animate” to see it',
    '%d atomes et la boîte enregistrés.':
        '%d atoms and the box saved.',
    '%d conformère(s) de départ ; niveau %s ; milieu %s / %s (ε = %g)':
        '%d starting conformer(s) ; level %s ; medium %s / %s (ε = %g)',
    '%d entrées :':
        '%d entries:',
    '%d images enregistrées dans %s.':
        '%d frames saved in %s.',
    '%d liaison(s) créée(s).':
        '%d link(s) created.',
    '%d lignes enregistrées.':
        '%d rows saved.',
    '%d modes ; vraies fréquences imaginaires (< %d cm⁻¹) : %d%s':
        '%d modes; genuinely imaginary frequencies (< %d cm⁻¹): %d%s',
    "%d molécule(s), %d conformère(s), jusqu'à %d poses.\n\nMoteur %s, exhaustivité %d, boîte de %.0f Å.\n\nLe tableau des scores sera écrit dans le dossier de sortie ; l'analyse QTAIM viendra ensuite, depuis l'onglet 5.":
        '%d molecule(s), %d conformer(s), up to %d poses.\n\nEngine %s, exhaustiveness %d, box of %.0f Å.\n\nThe table of scores will be written in the output folder; the QTAIM analysis comes next, from tab 5.',
    '%d orbitales disponibles':
        '%d orbitals available (“Orbitals” tab).',
    '%d orbitales disponibles (onglet « Orbitales »).':
        '%d orbitals available (“Orbitals” tab).',
    '%d orbitales lues (%d occupées)':
        '%d orbitals read (%d occupied). HOMO and LUMO are in the middle of the list; pick one and the lobes are drawn in 3D (blue = positive amplitude, red = negative).',
    '%d orbitales lues (%d occupées). HOMO et LUMO sont au milieu de la liste ; choisis-en une et les lobes se dessinent en 3D (bleu = amplitude positive, rouge = négative).':
        '%d orbitals read (%d occupied). HOMO and LUMO are in the middle of the list; pick one and the lobes are drawn in 3D (blue = positive amplitude, red = negative).',
    '%d points critiques écrits dans :\n%s':
        '%d critical points written in:\n%s',
    '%d pose(s) sur %d cible(s)':
        '%d pose(s) on %d target(s)',
    '%d triangles écrits dans :\n%s':
        '%d triangles written in:\n%s',
    '%s\n\nRésultats dans :\n%s':
        '%s\n\nResults in:\n%s',
    '%s %s%s (%d atomes)':
        '%s %s%s (%d atoms)',
    '%s (%s) : bleu = valeur positive, rouge = négative (saturation à ±%.2f).':
        '%s (%s): blue = positive value, red = negative (saturated at ±%.2f).',
    '%s : %d célibataire(s)':
        '%s: %d unpaired',
    '%s : %d pose(s) gardée(s) sur %d':
        '%s: %d pose(s) kept out of %d',
    '%s : %s a échoué — %s':
        '%s: %s failed — %s',
    '%s : %s entrée(s) → %s restante(s) (%s écartée(s), %s erreur(s))':
        '%s: %s entry(ies) → %s left (%s dropped, %s error(s))',
    '%s conformère %d : %s':
        '%s conformer %d: %s',
    '%s est absent de cette installation.':
        '%s is missing from this installation.\nInfo → Engines → Check for the detail of the bundled components.',
    '%s est absent de cette installation.\nInfo → Moteurs → Vérifier pour le détail des composants embarqués.':
        '%s is missing from this installation.\nInfo → Engines → Check for the detail of the bundled components.',
    '%s écarté : RMSD %.2f Å (< %.2f) avec %s, score %.2f contre %.2f':
        '%s left out: RMSD %.2f Å (< %.2f) with %s, score %.2f against %.2f',
    '%s — résultat non inscrit au projet (%s)':
        '%s — result not recorded in the project (%s)',
    '(intensités IR non disponibles':
        '(IR intensities not available for this run)',
    '(intensités IR non disponibles pour ce calcul)':
        '(IR intensities not available for this run)',
    '). Voir le journal.':
        '). See the log.',
    ', chaînes latérales entières':
        ', whole side chains',
    '--- BUILD_REPORT.txt (écrit à la compilation) ---':
        '--- BUILD_REPORT.txt (written at build) ---',
    '.\nInfo → Moteurs → Vérifier pour le détail ; le journal':
        '.\nInfo → Engines → Check for the detail; the build log (“engines” step) holds the report of the bundled tools.',
    '.\nInfo → Moteurs → Vérifier pour le détail ; le journal de compilation (étape « moteurs ») contient le rapport des outils embarqués.':
        '.\nInfo → Engines → Check for the detail; the build log (“engines” step) holds the report of the bundled tools.',
    '.\nRetire-les de la chaîne':
        '.\nTake them out of the chain, or look at Info → Engines for the detail.',
    '.\nRetire-les de la chaîne, ou regarde Info → Moteurs pour le détail.':
        '.\nTake them out of the chain, or look at Info → Engines for the detail.',
    '<b>Entrée</b> : enregistrer et quitter':
        '<b>Enter</b>: save and quit &nbsp;·&nbsp; <b>Del</b>: quit without saving &nbsp;·&nbsp; <b>Esc</b>: cancel',
    '<b>Entrée</b> : enregistrer et quitter &nbsp;·&nbsp; <b>Suppr</b> : quitter sans enregistrer &nbsp;·&nbsp; <b>Échap</b> : annuler':
        '<b>Enter</b>: save and quit &nbsp;·&nbsp; <b>Del</b>: quit without saving &nbsp;·&nbsp; <b>Esc</b>: cancel',
    '<b>non</b> — elle sera calculée une seule fois':
        '<b>no</b> — it will be computed once, then reused',
    '<b>non</b> — elle sera calculée une seule fois, puis réutilisée':
        '<b>no</b> — it will be computed once, then reused',
    '<b>oui</b> (σC %.2f ppm, σH %.2f ppm, calculée le %s)':
        '<b>yes</b> (σC %.2f ppm, σH %.2f ppm, computed on %s)',
    '<b>Sans référence TMS</b>':
        '<b>Without a TMS reference</b>: the values in the table are σ shieldings, not δ shifts.',
    '<b>Sans référence TMS</b> : les valeurs du tableau sont des écrans σ, pas des déplacements δ.':
        '<b>Without a TMS reference</b>: the values in the table are σ shieldings, not δ shifts.',
    "<b>Une séance de travail ne s'est pas terminée normalement.</b>":
        '<b>A working session did not end normally.</b><br><br>Lilian kept the state of the project as it was at that moment, and it is more recent than the saved file.',
    "<b>Une séance de travail ne s'est pas terminée normalement.</b><br><br>Lilian a gardé l'état du projet tel qu'il était à ce moment-là, et il est plus récent que le fichier. Veux-tu le récupérer ?<br><br><b>Oui</b> : ouvrir cet état (rien n'est écrit tant que tu n'enregistres pas).<br><b>Non</b> : ouvrir le fichier tel qu'il est, et oublier cet état.":
        '<b>A working session did not end normally.</b><br><br>Lilian kept the state of the project as it was at that moment, and it is more recent than the saved file.',
    "<span style='color:#0E6FB8'><b>Bleu : %d/2 atomes</b></span>":
        "<span style='color:#0E6FB8'><b>Blue: %d/2 atoms</b></span>",
    "<span style='color:#C0392B'><b>Rouge : %d/2 atomes</b> — à désigner</span>":
        "<span style='color:#C0392B'><b>Red: %d/2 atoms</b> — to be picked</span>",
    "<span style='color:#C77A14'>Départ indicatif":
        "<span style='color:#C77A14'>Indicative start: this step carries on from the geometry obtained at the END of the first one, where this distance will have changed. The value shown is the one measured now.</span>",
    "<span style='color:#C77A14'>Départ indicatif : cette étape reprend la géométrie obtenue à la FIN de la première, où cette distance aura changé. La valeur réelle sera relevée à ce moment-là et le graphe partira de là.</span>":
        "<span style='color:#C77A14'>Indicative start: this step carries on from the geometry obtained at the END of the first one, where this distance will have changed. The value shown is the one measured now.</span>",
    "<span style='color:#FF8A80'>Échec : %s</span>":
        "<span style='color:#FF8A80'>Failed: %s</span>",
    'Accepteurs de liaison H':
        'H-bond acceptors',
    'Accessibilité synthétique':
        'Synthetic accessibility',
    'acide acétique':
        'acetic acid',
    'Acide acétique':
        'Acetic acid',
    'acidité : %s':
        'acidity: %s',
    "acétate d'éthyle":
        'ethyl acetate',
    'Acétone':
        'Acetone',
    'Acétonitrile':
        'Acetonitrile',
    'Affinité (score opposé)':
        'Affinity (score with the sign flipped)',
    'affinité pour le récepteur':
        'affinity for the receptor',
    'ajusté de 1 pour respecter la parité de %d électrons':
        'adjusted by 1 to match the parity of %d electrons',
    'Alcool (OH sur carbone sp3)':
        'Alcohol (OH on an sp3 carbon)',
    'Alternative à Amber':
        'An alternative to Amber, often preferred for membranes.',
    'Alternative à Amber, souvent préférée pour les membranes.':
        'An alternative to Amber, often preferred for membranes.',
    'Analyse QTAIM des poses retenues':
        'QTAIM analysis of the poses kept',
    'Ancien mais très utilisé':
        'Old but widely used; handy for reproducing published work.',
    'Ancien mais très utilisé ; utile pour reproduire un travail publié.':
        'Old but widely used; handy for reproducing published work.',
    'Archive écrite :\n%s':
        'Archive written:\n%s',
    'Atomes en QM':
        'Atoms in QM',
    'Atomes lourds':
        'Heavy atoms',
    'ATTENTION : ce(s) dossier(s) ne sont PAS':
        'WARNING: this folder (or these folders) are NOT on the search path: ',
    'ATTENTION : ce(s) dossier(s) ne sont PAS dans le chemin de recherche : ':
        'WARNING: this folder (or these folders) are NOT on the search path: ',
    'Aucun atome de la protéine dans le rayon':
        'No protein atom within the radius: the centre of the box is probably misplaced, or the structure holds no site at that spot.',
    'Aucun atome de la protéine dans le rayon : le centre de la boîte est probablement mal placé, ou la structure ne contient pas de site à cet endroit.':
        'No protein atom within the radius: the centre of the box is probably misplaced, or the structure holds no site at that spot.',
    "Aucun atome de la protéine à moins de %.1f Å du ligand. Vérifie le centre de la boîte : à cette distance, le ligand n'est pas dans le site.":
        'No protein atom within %.1f Å of the ligand. Check the centre of the box: at that distance, the ligand is not in a site.',
    'Aucun dossier de résultats':
        'No results folder: run a calculation first.',
    "Aucun dossier de résultats : lance d'abord un calcul.":
        'No results folder: run a calculation first.',
    "Aucun fichier d'orbitales disponible":
        'No orbital file available: run a calculation first. Every task produces one.',
    "Aucun fichier d'orbitales disponible : lance un calcul d'abord. Toutes les tâches en produisent un.":
        'No orbital file available: run a calculation first. Every task produces one.',
    'aucun groupe ionisable modifié':
        'no ionisable group changed',
    'Aucun PAINS détecté':
        'No PAINS found (PAINS A/B/C filters).',
    'Aucun PAINS détecté (filtres PAINS A/B/C).':
        'No PAINS found (PAINS A/B/C filters).',
    'aucune bibliothèque OpenMM trouvée dans %s : le paquet est absent ou incomplet.':
        'no OpenMM library found in %s: the package is missing or incomplete.',
    'Aucune brique assez proche':
        'No brick close enough to another on its right.',
    "Aucune brique assez proche d'une autre à sa droite.":
        'No brick close enough to another on its right.',
    'aucune carte produite':
        'no map produced',
    'Aucune corrélation électronique':
        'No electron correlation, no dispersion. Useful as a starting point or as a reference, rarely comparable to experiment.',
    'Aucune corrélation électronique, aucune dispersion. Utile comme point de départ ou comme référence, rarement comme résultat.':
        'No electron correlation, no dispersion. Useful as a starting point or as a reference, rarely comparable to experiment.',
    'Augmentée de fonctions diffuses.':
        'Augmented with diffuse functions.',
    'Augmentée triple-zêta':
        'Augmented triple-zeta: the basis for electrical properties and excited states.',
    'Augmentée triple-zêta : la base des propriétés électriques et des états excités.':
        'Augmented triple-zeta: the basis for electrical properties and excited states.',
    'AutoDock Vina est absent de cette compilation.':
        'AutoDock Vina is missing from this build.',
    'Automatique → %s (%d atomes lourds)':
        'Automatic → %s (%d heavy atoms)',
    'Base — imposée par la méthode':
        'Basis — set by the method',
    'BCP satisfaisant les critères':
        'BCP meeting the usual topological criteria.',
    'BCP satisfaisant les critères topologiques usuels.':
        'BCP meeting the usual topological criteria.',
    'beaucoup de médicaments':
        'many drugs',
    'Benzène':
        'Benzene',
    'benzène, toluène…':
        'benzene, toluene…',
    'bibliothèque OpenMM trouvée dans : ':
        'OpenMM library found in: ',
    'bleu : attractif et dirigé':
        'blue: attractive and directed (λ₂ < 0) · green: van der Waals (λ₂ ≈ 0) · red: steric hindrance (λ₂ > 0)',
    'bleu : attractif et dirigé (λ₂ < 0) · vert : van der Waals (λ₂ ≈ 0) · rouge : gêne stérique (λ₂ > 0)':
        'blue: attractive and directed (λ₂ < 0) · green: van der Waals (λ₂ ≈ 0) · red: steric hindrance (λ₂ > 0)',
    'Calcul en cours… (dossier : ':
        'Running… (folder: ',
    'Calcul en phase gaz (aucun solvant implicite)':
        'Gas-phase calculation (no implicit solvent). If the path separates charges — substitution, a halide leaving, a nucleophile attacking — nothing will stabilise them, and the barrier will come out far too high.',
    "Calcul en phase gaz (aucun solvant implicite). Si le chemin sépare des charges — substitution, départ d'un halogénure, attaque d'un nucléophile —, rien ne les stabilise : la barrière est surestimée et xtb peut préférer un chemin qui évite la séparation de charges, comme un transfert de proton. Relance avec ALPB pour une barrière comparable à une mesure en solution.":
        'Gas-phase calculation (no implicit solvent). If the path separates charges — substitution, a halide leaving, a nucleophile attacking — nothing will stabilise them, and the barrier will come out far too high.',
    'Calculer les fréquences':
        'Compute the frequencies',
    'Carte du potentiel sur la surface':
        'Map of the potential on the isodensity surface: where the molecule is rich and where it is poor in electrons. Says which way it will be attacked.',
    "Carte du potentiel sur la surface d'isodensité : où la molécule est riche et où elle est pauvre en électrons. Disponible aussi en GFN2, et c'est là qu'elle est la plus utile : la fonction d'onde arrive en une fraction de seconde et le potentiel se calcule par convolution de Fourier, si bien que la carte est là presque aussitôt. Moins exacte qu'une carte DFT, mais elle situe correctement les régions riches et pauvres.":
        'Map of the potential on the isodensity surface: where the molecule is rich and where it is poor in electrons. Says which way it will be attacked.',
    'carte graphique indisponible':
        'graphics card not available',
    'Carte écrite :\n%s':
        'Map written:\n%s',
    'Catalogue':
        'Catalogue',
    'CDCl3 (chloroforme deutéré)':
        'CDCl3 (deuterated chloroform)',
    'Centres stéréogènes':
        'Stereogenic centres',
    'Ces blocs ont besoin de composants absents : ':
        'These blocks need missing components: ',
    "Ces numéros d'atomes ne sont pas dans la région QM (elle en compte %d).":
        'These atom numbers are not in the QM region (it holds %d).',
    'Ces trois atomes sont alignés':
        'These three atoms are in line, or two of them are at the same place: they do not define a plane. Pick a third one off the axis.',
    "Ces trois atomes sont alignés, ou deux d'entre eux sont confondus : ils ne définissent pas de plan. Prends-en un troisième hors de l'axe.":
        'These three atoms are in line, or two of them are at the same place: they do not define a plane. Pick a third one off the axis.',
    "cette version d'OpenMM ne connaît pas":
        'this version of OpenMM does not know the box shape you asked for: choose “Cube”.',
    "cette version d'OpenMM ne connaît pas la forme de boîte demandée : choisis « Cube ».":
        'this version of OpenMM does not know the box shape you asked for: choose “Cube”.',
    'Champ de forces générique':
        'Generic force field. Pre-optimisation of very large structures; no electronic quantity.',
    'Champ de forces générique. Pré-optimisation de très grosses structures ; aucune grandeur électronique.':
        'Generic force field. Pre-optimisation of very large structures; no electronic quantity.',
    'Charges %s : bleu = positif, rouge = négatif (saturation à ±%.2f e).':
        '%s charges: blue = positive, red = negative (saturated at ±%.2f e).',
    'chemin complet, ex. C:\\travail\\ligands.csv':
        'full path, e.g. C:\\work\\ligands.csv',
    'Chemin du fichier CSV':
        'Path to the CSV file',
    'chlorobenzène':
        'chlorobenzene',
    'Chloroforme':
        'Chloroform',
    'Choisir le fichier CSV':
        'Choose the CSV file',
    'Choisir un fichier PDB':
        'Choose a PDB file',
    'Choisir un ligand':
        'Choose a ligand',
    'Choisir une structure':
        'Choose a structure',
    'Cibles (codes PDB ou fichiers':
        'Targets (PDB codes or files, separated by “;”)',
    'Cibles (codes PDB ou fichiers, séparés par « ; »)':
        'Targets (PDB codes or files, separated by “;”)',
    'Classement':
        'Ranking',
    'clic pour analyser':
        'click to analyse',
    'Code de calcul :':
        'Calculation code:',
    'Code de calcul, par exemple : ':
        'Calculation code, for example: ',
    "Code Vina appliqué : choisis la molécule à docker dans l'éditeur (empreinte attendue : %s) puis clique sur Lancer.":
        'Vina code applied: pick the molecule to dock in the editor (expected fingerprint: %s) then click Run.',
    'Colonne de tri':
        'Column to sort by',
    'Colonnes lues : %s (séparateur %r).':
        'Columns read: %s (separator %r).',
    'compter seulement':
        'count only',
    'conformere':
        'conformer',
    'Conformère':
        'Conformer',
    'Conformères (MMFF94)':
        'Conformers (MMFF94)',
    'Conformères demandés':
        'Conformers requested',
    'Conformères distincts':
        'Distinct conformers',
    'Construction du système : hydrogènes':
        'Building the system: hydrogens added at the chosen pH, box, solvent, ions. No dynamics. Worth looking at before a long run.',
    'Construction du système : hydrogènes ajoutés au pH choisi, boîte, solvant, ions. Aucune dynamique. À regarder avant tout le reste.':
        'Building the system: hydrogens added at the chosen pH, box, solvent, ions. No dynamics. Worth looking at before a long run.',
    'Contrôle : un par atome':
        'A check: one per atom of the QM region.',
    'Contrôle : un par atome de la région QM.':
        'A check: one per atom of the QM region.',
    'Convergence géométrique resserrée':
        'Tighter geometric convergence',
    'Convergence SCF resserrée':
        'Tighter SCF convergence',
    'Convergence « tight »':
        '“tight” convergence',
    'Copier le rapport complet':
        'Copy the whole report',
    'Correction de point zéro (Eh)':
        'Zero-point correction (Eh)',
    'Corrélation au second ordre':
        'Second-order correlation, dispersion included by the method itself. Expensive and very sensitive to the size of the basis.',
    'Corrélation au second ordre, dispersion incluse par la méthode. Coût élevé et très sensible à la taille de la base.':
        'Second-order correlation, dispersion included by the method itself. Expensive and very sensitive to the size of the basis.',
    'couleur par λ₂ désactivée':
        'colour by λ₂ turned off: only the shape of the cloud can be read',
    'couleur par λ₂ désactivée : seule la forme du nuage est lisible':
        'colour by λ₂ turned off: only the shape of the cloud can be read',
    'Courbe enregistrée (600 dpi).':
        'Curve saved (600 dpi).',
    'Coûteux. Réservé aux petites molécules':
        'Expensive. For small reference molecules only.',
    'Coûteux. Réservé aux petites molécules servant de référence.':
        'Expensive. For small reference molecules only.',
    'Criblage':
        'Screening',
    'Criblage arrêté (reprise possible : relance avec le même dossier).':
        'Screening stopped (it can be resumed: start again with the same folder).',
    'Critère de convergence plus sévère':
        'A stricter convergence criterion. Turn it on for frequencies, for NMR and for anything that differentiates the energy: a loosely converged geometry gives imaginary frequencies that do not exist.',
    "Critère de convergence plus sévère. À activer pour les fréquences, la RMN et tout ce qui dérive l'énergie : une SCF relâchée produit des dérivées bruitées.":
        'A stricter convergence criterion. Turn it on for frequencies, for NMR and for anything that differentiates the energy: a loosely converged geometry gives imaginary frequencies that do not exist.',
    "Critères employés : liaison H ≤ %g Å et angle ≥ %g° ; hydrophobe ≤ %g Å ; π ≤ %g Å ; π–cation ≤ %g Å ; pont salin ≤ %g Å ; halogène ≤ %g Å ; métal ≤ %g Å. Les liaisons hydrogène dont l'angle n'a pas pu être vérifié (pas d'hydrogène explicite) sont signalées dans la dernière colonne.":
        'Criteria used: H bond ≤ %g Å and angle ≥ %g° ; hydrophobic ≤ %g Å ; π ≤ %g Å ; π–cation ≤ %g Å ; salt bridge ≤ %g Å ; halogen ≤ %g Å ; metal ≤ %g Å. Hydrogen bonds whose angle could not be checked (no explicit hydrogen) are marked in the last column.',
    'CSV (*.csv *.txt *.tsv);;Tous (*)':
        'CSV (*.csv *.txt *.tsv);;All (*)',
    'CSV lu : %s ligne(s), %s SMILES illisible(s), %s doublon(s) ; séparateur %s':
        'CSV read: %s row(s), %s unreadable SMILES, %s duplicate(s) ; separator %s',
    'Cycle benzénique':
        'Benzene ring',
    'Cycle à 3 atomes (tension)':
        'Three-membered ring (strain)',
    'Cyclohexane':
        'Cyclohexane',
    'Cœurs par molécule':
        'Cores per molecule',
    'D2O (eau deutérée)':
        'D2O (heavy water)',
    'def2-SVP avec fonctions diffuses.':
        'def2-SVP with diffuse functions.',
    'def2-SVP « minimalement augmentée »':
        '“Minimally augmented” def2-SVP: the effect of diffuse functions for a fraction of the cost.',
    "def2-SVP « minimalement augmentée » : l'effet des diffuses pour une fraction du coût.":
        '“Minimally augmented” def2-SVP: the effect of diffuse functions for a fraction of the cost.',
    'Demi-largeur':
        'Half-width',
    'Dernier incident signalé : ':
        'Last incident reported: ',
    "Dernière image : envoi de la géométrie %.1f ms, dessin %.1f ms, relecture de l'image %.1f ms":
        'Last frame: sending the geometry %.1f ms, drawing %.1f ms, reading the image back %.1f ms',
    "Descend jusqu'au minimum le plus proche":
        'Goes down to the nearest minimum. To be done before any property meant to be compared with experiment.',
    "Descend jusqu'au minimum le plus proche. À faire avant toute propriété qui se veut comparable à l'expérience.":
        'Goes down to the nearest minimum. To be done before any property meant to be compared with experiment.',
    "Descente d'énergie : enlève les mauvais contacts":
        'Energy descent: removes the bad contacts of the starting structure. The energy must drop sharply, then settle.',
    "Descente d'énergie : enlève les mauvais contacts de la structure de départ. L'énergie doit chuter franchement.":
        'Energy descent: removes the bad contacts of the starting structure. The energy must drop sharply, then settle.',
    'Diagramme enregistré (600 dpi).':
        'Diagram saved (600 dpi).',
    'Dichlorométhane':
        'Dichloromethane',
    'difficulté à fabriquer':
        'how hard it is to make',
    'Docking de tous les conformères':
        'Docking of every conformer',
    'Doit valoir 1 : contrôle de cohérence':
        'Must be 1: a consistency check on the topology found.',
    'Doit valoir 1 : contrôle de cohérence de la topologie trouvée.':
        'Must be 1: a consistency check on the topology found.',
    'Donneurs de liaison H':
        'H-bond donors',
    'dont ligand–protéine':
        'of which ligand–protein',
    'dossiers cherchés : ':
        'folders looked in: ',
    'Double-zêta corrélation-consistante.':
        'Correlation-consistent double-zeta.',
    'Double-zêta polarisée : le minimum raisonnable':
        'Polarised double-zeta: the reasonable minimum for an organic geometry.',
    'Double-zêta polarisée : le minimum raisonnable pour une géométrie organique.':
        'Polarised double-zeta: the reasonable minimum for an organic geometry.',
    'Double-zêta polarisée. Le compromis courant':
        'Polarised double-zeta. The usual compromise for optimising.',
    'Double-zêta polarisée. Le compromis courant pour optimiser.':
        'Polarised double-zeta. The usual compromise for optimising.',
    'Double-zêta sans polarisation.':
        'Double-zeta without polarisation.',
    'Dynamique':
        'Dynamics',
    'débordement de pile':
        'stack overflow: the structure is too large for preparation as it stands.',
    "débordement de pile : structure trop grande pour la préparation en l'état.":
        'stack overflow: the structure is too large for preparation as it stands.',
    'Déplacements chimiques (GIAO)':
        'Chemical shifts (GIAO)',
    'Dérivées secondes : spectre infrarouge':
        'Second derivatives: infrared spectrum, zero-point energy, and a check on the nature of the point found (minimum or transition state).',
    'Dérivées secondes : spectre infrarouge, énergie de point zéro, et vérification de la nature du point trouvé (aucune fréquence imaginaire pour un minimum, une seule pour un état de transition).':
        'Second derivatives: infrared spectrum, zero-point energy, and a check on the nature of the point found (minimum or transition state).',
    "Désigne d'abord les deux atomes":
        'Pick the two atoms whose distance will vary first: the “Choose the two atoms…” button in the Scan tab.',
    "Désigne d'abord les deux atomes dont la distance va varier : bouton « Choisir les deux atomes… » de l'onglet Scan.":
        'Pick the two atoms whose distance will vary first: the “Choose the two atoms…” button in the Scan tab.',
    'Eau':
        'Water',
    'Emplacement du dossier de sortie':
        'Where to put the output folder',
    'Enregistrer et quitter':
        'Save and quit',
    "Enregistrer l'animation":
        'Save the animation',
    "Enregistrer l'image":
        'Save the image',
    'Enregistrer la courbe':
        'Save the curve',
    'Enregistrer la figure':
        'Save the figure',
    'Enregistrer le canevas':
        'Save the canvas',
    'Enregistrer le complexe':
        'Save the complex',
    'Enregistrer le diagramme':
        'Save the diagram',
    'Enregistrer le modèle':
        'Save the model',
    'Enregistrer le scan':
        'Save the scan',
    'Enregistrer le spectre IR':
        'Save the IR spectrum',
    'Enregistrer le tableau':
        'Save the table',
    'Enregistrer les déplacements':
        'Save the shifts',
    'Enregistrer les surfaces':
        'Save the surfaces',
    'Enregistré.':
        'Saved.',
    'Enthalpie de liaison en solvant implicite':
        'Binding enthalpy in implicit solvent over the production trajectory. Without an entropy term: it serves to rank, not to predict an affinity.',
    "Enthalpie de liaison en solvant implicite sur la trajectoire de production. Sans terme d'entropie : sert à classer des ligands, pas à donner une énergie libre absolue.":
        'Binding enthalpy in implicit solvent over the production trajectory. Without an entropy term: it serves to rank, not to predict an affinity.',
    'Entrée CSV':
        'CSV input',
    'Essais effectués':
        'Attempts made',
    'Essais maximum':
        'Maximum attempts',
    'exige ou interdit un motif':
        'requires or forbids a pattern',
    'Exporter la carte':
        'Export the map',
    'Famille optimisée pour les propriétés RMN.':
        'A family optimised for NMR properties.',
    'Fiche enregistrée :\n%s':
        'Sheet saved:\n%s',
    'Fichier : %s<br><br>':
        'File: %s<br><br>',
    'Fichier introuvable : %s':
        'File not found: %s',
    'Fichier PDB (*.pdb)':
        'PDB file (*.pdb)',
    'Figure remplacée :\n%s\n\nElle reste avec la pose.':
        'Figure replaced:\n%s\n\nIt stays with the pose.',
    'Fonctions de Fukui':
        'Fukui functions',
    'Fonctions de Fukui en volume calculées':
        'Volume Fukui functions computed: the “Fukui 3D” tab for the lobes.',
    'Fonctions de Fukui en volume calculées : onglet « Fukui 3D » pour les lobes.':
        'Volume Fukui functions computed: the “Fukui 3D” tab for the lobes.',
    'Fonctions diffuses : indispensables':
        'Diffuse functions: indispensable for anions and lone pairs.',
    'Fonctions diffuses : indispensables pour les anions et les paires libres.':
        'Diffuse functions: indispensable for anions and lone pairs.',
    'Force moyenne des interactions.':
        'Mean strength of the interactions.',
    "Fort taux d'échange exact":
        'A high fraction of exact exchange. Sometimes used for excited states and radicals.',
    "Fort taux d'échange exact. Parfois employée pour les états excités et les radicaux.":
        'A high fraction of exact exchange. Sometimes used for excited states and radicals.',
    'Fraction de carbones sp³':
        'Fraction of sp³ carbons',
    "Fragments dans l'entrée":
        'Fragments in the input',
    'Fréquences imaginaires':
        'Imaginary frequencies',
    'Fréquences imaginaires restantes':
        'Imaginary frequencies left',
    'Fukui condensées par atome':
        'Fukui condensed per atom (dual descriptor shown on the atoms).',
    'Fukui condensées par atome (descripteur dual affiché sur les atomes).':
        'Fukui condensed per atom (dual descriptor shown on the atoms).',
    'garde les N meilleures':
        'keeps the best N',
    "Garder l'eau":
        'Keep the water',
    'Garder le plus gros fragment (dessaler)':
        'Keep the largest fragment (desalt)',
    'GGA classique. Sans D3':
        'A classic GGA. Without D3 it badly underestimates weak interactions.',
    'GGA classique. Sans D3 elle sous-estime fortement les interactions faibles.':
        'A classic GGA. Without D3 it badly underestimates weak interactions.',
    'GGA de référence, rapide':
        'The reference GGA, fast. Decent geometries, middling energies.',
    'GGA de référence, rapide. Géométries convenables, énergies moyennes.':
        'The reference GGA, fast. Decent geometries, middling energies.',
    'Graine (0 = tirée et notée)':
        'Seed (0 = drawn and recorded)',
    'Graphe du scan écrit : %s (%d × %d, 600 dpi)':
        'Scan graph written: %s (%d × %d, 600 dpi)',
    "Grille d'intégration fine":
        'Fine integration grid',
    'Grille DFT plus dense':
        'A denser DFT grid. Needed for meta-GGAs (SCAN, r²SCAN, M06-2X), whose energies wobble on a standard grid.',
    'Grille DFT plus dense. Nécessaire pour les méta-GGA (SCAN, r²SCAN, M06-2X), dont les énergies oscillent sur une grille standard.':
        'A denser DFT grid. Needed for meta-GGAs (SCAN, r²SCAN, M06-2X), whose energies wobble on a standard grid.',
    'géométrie et fréquences précises':
        'accurate geometry and frequencies',
    'Géométrie mise à jour (Ctrl+Z':
        'Geometry updated (Ctrl+Z to undo).',
    'Géométrie mise à jour (Ctrl+Z pour annuler).':
        'Geometry updated (Ctrl+Z to undo).',
    'géométrie semi-empirique':
        'semi-empirical geometry',
    'géométries 3D':
        '3D geometries',
    'Halogène':
        'Halogen',
    'Hamiltonien serré semi-empirique':
        'A semi-empirical tight-binding Hamiltonian. Decent geometries in a fraction of a second.',
    'Hamiltonien serré semi-empirique. Géométries correctes en une fraction de seconde.':
        'A semi-empirical tight-binding Hamiltonian. Decent geometries in a fraction of a second.',
    'Historiquement employée pour les fréquences':
        'Historically used for vibrational frequencies and metals.',
    'Historiquement employée pour les fréquences de vibration et les métaux.':
        'Historically used for vibrational frequencies and metals.',
    'Hybride sans paramètre ajusté':
        'A hybrid with no fitted parameter. Very good for NMR shieldings and for energies.',
    'Hybride sans paramètre ajusté. Très bonne pour les écrans RMN et les énergies.':
        'A hybrid with no fitted parameter. Very good for NMR shieldings and for energies.',
    'Hétéroatomes':
        'Heteroatoms',
    'Il manque dans cette compilation : ':
        'Missing from this build: ',
    "Il n'a pas encore de fichier":
        'It has no file yet: you will have to choose where to put it.<br><br>',
    "Il n'a pas encore de fichier : il faudra choisir où le mettre.<br><br>":
        'It has no file yet: you will have to choose where to put it.<br><br>',
    'Image enregistrée (600 dpi).':
        'Image saved (600 dpi).',
    'indisponible en semi-empirique':
        'not available at the semi-empirical level',
    "Interactions d'allure liaison H":
        'Interactions that look like H bonds',
    "interrompu par l'utilisateur (Ctrl+C).":
        'interrupted by the user (Ctrl+C).',
    "L'enregistrement a échoué.":
        'Saving failed.',
    "L'hybride la plus utilisée en chimie organique":
        'The most widely used hybrid in organic chemistry. With D3(BJ), an excellent starting point for almost everything.',
    "L'hybride la plus utilisée en chimie organique. Avec D3(BJ), un excellent point de départ pour presque tout.":
        'The most widely used hybrid in organic chemistry. With D3(BJ), an excellent starting point for almost everything.',
    "L'interaction la plus serrée.":
        'The tightest interaction.',
    "l'énergie est devenue indéfinie":
        'the energy became undefined: the same cause as a divergence, see above.',
    "l'énergie est devenue indéfinie : même cause qu'une divergence, voir ci-dessus.":
        'the energy became undefined: the same cause as a divergence, see above.',
    "la boîte périodique n'a pas été construite":
        'the periodic box was not built: check the solvation.',
    "la boîte périodique n'a pas été construite : vérifie la solvatation.":
        'the periodic box was not built: check the solvation.',
    'La chaîne doit COMMENCER par le bloc':
        'The chain must START with the “Input: CSV file” block.\n\nThe order follows the links you drew; without a link, it follows the position of the blocks.',
    "La chaîne doit COMMENCER par le bloc « Entrée : fichier CSV ».\n\nL'ordre suit les liaisons que tu as tirées ; sans liaison, il suit la position horizontale des briques. Place donc le bloc CSV le plus à gauche, ou relie-le au premier filtre.":
        'The chain must START with the “Input: CSV file” block.\n\nThe order follows the links you drew; without a link, it follows the position of the blocks.',
    'la dynamique a divergé':
        'the dynamics diverged — the forces became infinite. In order of frequency: TWO ATOMS ON TOP OF EACH OTHER, a time step too long, or a badly prepared structure.',
    "la dynamique a divergé — les forces sont devenues infinies. Dans l'ordre de fréquence : DEUX ATOMES SUPERPOSÉS dans la structure de départ, le plus souvent parce qu'un ligand arrivait avec plusieurs atomes portant le même nom (le journal de préparation le signale et les renomme désormais) ; un ligand mal paramétré, dont la charge nette ou les ordres de liaison ne correspondent pas à sa géométrie ; une minimisation trop courte ; un pas d'intégration trop grand pour le système. À regarder en premier : la fin du journal de préparation, puis le complexe de départ dans la vue 3D.":
        'the dynamics diverged — the forces became infinite. In order of frequency: TWO ATOMS ON TOP OF EACH OTHER, a time step too long, or a badly prepared structure.',
    "La dynamique moléculaire n'a pas pu aboutir : ":
        'The molecular dynamics could not finish: ',
    'La dynamique moléculaire ne peut pas démarrer':
        'Molecular dynamics cannot start: these modules do not load in the engine environment.\n\n',
    "La dynamique moléculaire ne peut pas démarrer : ces modules ne se chargent pas dans l'environnement des moteurs.\n\n":
        'Molecular dynamics cannot start: these modules do not load in the engine environment.\n\n',
    "la plateforme graphique demandée n'est pas disponible":
        'the graphics platform you asked for is not available: choose the CPU platform.',
    "la plateforme graphique demandée n'est pas disponible : choisis la plateforme CPU.":
        'the graphics platform you asked for is not available: choose the CPU platform.',
    'La référence xtb actuelle':
        'The current xtb reference: geometries, charges and approximate frequencies very quickly. It gives neither orbitals nor reliable energies at chemical accuracy.',
    'La référence xtb actuelle : géométries, charges et fréquences approchées très vite. Ne donne ni orbitales canoniques exploitables ni carte ESP.':
        'The current xtb reference: geometries, charges and approximate frequencies very quickly. It gives neither orbitals nor reliable energies at chemical accuracy.',
    'La simulation dont on exploite les résultats':
        'The run whose results are used: trajectory, RMSD, RMSF, radius of gyration.',
    'La simulation dont on exploite les résultats : trajectoire, RMSD, RMSF, rayon de giration.':
        'The run whose results are used: trajectory, RMSD, RMSF, radius of gyration.',
    "La simulation n'a rien produit (code %s).%s":
        'The run produced nothing (code %s).%s',
    "Lance d'abord l'analyse.":
        'Run the analysis first.',
    "Lance d'abord un calcul « Carte ESP »":
        'Run an “ESP map” calculation first: it produces the density and the potential on one and the same grid.',
    "Lance d'abord un calcul « Carte ESP » : il produit la densité et le potentiel sur une même grille.":
        'Run an “ESP map” calculation first: it produces the density and the potential on one and the same grid.',
    "Lance d'abord un calcul « Fukui »":
        'Run a “Fukui” calculation with a PySCF level first: it computes the three charge states on the same grid.',
    "Lance d'abord un calcul « Fukui » avec un niveau PySCF : il calcule les trois états de charge sur la même grille.":
        'Run a “Fukui” calculation with a PySCF level first: it computes the three charge states on the same grid.',
    "Lance d'abord un docking.":
        'Run a docking first.',
    'Lancer le scan':
        'Run the scan',
    'Le choix habituel pour la TDDFT':
        'The usual choice for TDDFT: it corrects the collapse of B3LYP on charge-transfer states.',
    "Le choix habituel pour la TDDFT : corrige l'effondrement de B3LYP sur les états à transfert de charge.":
        'The usual choice for TDDFT: it corrects the collapse of B3LYP on charge-transfer states.',
    "Le docking n'a pas encore été lancé depuis cette fenêtre.":
        'No docking has been run from this window yet.\n\nThe analysis will therefore dock and analyse in one go, without your being able to look at the poses in between.',
    "Le docking n'a pas encore été lancé depuis cette fenêtre.\n\nL'analyse va donc docker puis analyser d'un seul tenant, sans que tu aies pu regarder les poses. Continuer quand même ?":
        'No docking has been run from this window yet.\n\nThe analysis will therefore dock and analyse in one go, without your being able to look at the poses in between.',
    "Le docking n'a rien produit (code ":
        'The docking produced nothing (code ',
    'Le dossier de cette pose ne contient pas le travail de figures':
        'The folder of this pose holds no figure job (figures_job_*.pkl), which carries the QM region and its critical points. A pose computed before this version does not have one.',
    "Le dossier de cette pose ne contient pas le travail de figures (figures_job_*.pkl), qui porte la région QM et ses points critiques. Une pose calculée avant cette version ne l'a pas ; relance la pose pour en disposer.":
        'The folder of this pose holds no figure job (figures_job_*.pkl), which carries the QM region and its critical points. A pose computed before this version does not have one.',
    'le paquet OpenFF, qui paramètre le ligand':
        'the OpenFF package, which parameterises the ligand, cannot be loaded. Dynamics WITHOUT a ligand (the “protein alone” box) still works.',
    "le paquet OpenFF, qui paramètre le ligand, n'est pas chargeable. Une dynamique SANS ligand (case « protéine seule ») fonctionne malgré tout.":
        'the OpenFF package, which parameterises the ligand, cannot be loaded. Dynamics WITHOUT a ligand (the “protein alone” box) still works.',
    'Le rapport est dans le presse-papiers':
        'The report is in the clipboard',
    'Le relevé des licences est écrit à la compilation':
        'The licence listing is written at build time (engines/THIRD_PARTY_LICENSES.txt) and is not present here. The licence of each component is in the Credits tab.',
    "Le relevé des licences est écrit à la compilation (engines/THIRD_PARTY_LICENSES.txt) et n'est pas présent ici. Les licences de chaque composant sont listées ci-dessus, et le détail complet est dans Info → Détails.":
        'The licence listing is written at build time (engines/THIRD_PARTY_LICENSES.txt) and is not present here. The licence of each component is in the Credits tab.',
    'Le score changé de signe':
        'The score with its sign flipped: larger = better, handy for a radar plot where you want the top to mean the best.',
    "Le score changé de signe : plus grand = meilleur, pratique pour un graphe en radar où l'on veut que le haut soit bon.":
        'The score with its sign flipped: larger = better, handy for a radar plot where you want the top to mean the best.',
    "Le système a <b>%d électrons</b> (nombre %s) et la multiplicité demandée est <b>%d</b>, qui suppose %d électron(s) célibataire(s) : c'est arithmétiquement impossible, et le moteur s'arrêterait sur une erreur fatale.<br><br><b>Multiplicité proposée : %d</b><br><small>%s</small><br><br>Corriger et lancer le calcul ?":
        'The system has <b>%d electrons</b> (an %s number) and the multiplicity you asked for is <b>%d</b>, which assumes %d unpaired electron(s): that is arithmetically impossible, and the engine would stop on a fatal error.<br><br><b>Multiplicity suggested: %d</b><br><small>%s</small><br><br>Correct it and run the calculation?',
    'Le travail de figures de cette pose est absent':
        'The figure job of this pose is missing. A pose computed before this version does not carry one; run it again to have it.',
    'Le travail de figures de cette pose est absent. Une pose calculée avant cette version ne le porte pas ; relance-la pour en disposer.':
        'The figure job of this pose is missing. A pose computed before this version does not carry one; run it again to have it.',
    'Lecture des versions (lancement du python des moteurs)…':
        'Reading the versions (starting the engine python)…',
    'les molécules à cribler':
        'the molecules to screen',
    'Les seuls qui décrivent la liaison au site.':
        'The only ones that describe binding to the site.',
    'Liaison triple':
        'Triple bond',
    'Liaisons rotables':
        'Rotatable bonds',
    'ligand plat (dessin 2D)':
        'flat ligand (2D drawing): building the 3D geometry before docking',
    'ligand plat (dessin 2D) : construction de la géométrie 3D avant docking':
        'flat ligand (2D drawing): building the 3D geometry before docking',
    'ligand seul en solution':
        'ligand alone in solution',
    'Limites signalées par le calcul :':
        'Limits reported by the calculation:',
    'Liste de SMILES':
        'List of SMILES',
    'Liste des acides aminés portant':
        'List of the amino acids carrying at least one interface BCP.',
    "Liste des acides aminés portant au moins un BCP d'interface.":
        'List of the amino acids carrying at least one interface BCP.',
    'long — plusieurs dizaines de minutes par pose':
        'long — several tens of minutes per pose',
    'Longueurs de liaison imposées.':
        'Bond lengths set.',
    'Longueurs de liaison libres':
        'Bond lengths free: the bond goes exactly where you let go.',
    'Longueurs de liaison libres : la liaison va exactement où tu relâches.':
        'Bond lengths free: the bond goes exactly where you let go.',
    'lxml (nécessaire au ligand)':
        'lxml (needed for the ligand)',
    "MDTraj n'est pas chargeable":
        'MDTraj cannot be loaded: trajectory analyses are not available.',
    "MDTraj n'est pas chargeable : les analyses de trajectoire sont indisponibles.":
        'MDTraj cannot be loaded: trajectory analyses are not available.',
    'Mettre de côté les SMILES illisibles':
        'Set the unreadable SMILES aside',
    'Michael (accepteur α,β-insaturé)':
        'Michael (α,β-unsaturated acceptor)',
    'Milieu':
        'Medium',
    'Minimale':
        'Minimal',
    'Minimale. Pour un essai instantané':
        'Minimal. For an instant try or a starting sketch, never for a result.',
    'Minimale. Pour un essai instantané ou un dessin de départ, jamais pour un résultat.':
        'Minimal. For an instant try or a starting sketch, never for a result.',
    "minimisation d'énergie et rapport":
        'energy minimisation and a report on the system built: useful before a long run',
    "minimisation d'énergie et rapport sur le système construit : utile avant une longue simulation":
        'energy minimisation and a report on the system built: useful before a long run',
    'Mode imaginaire':
        'Imaginary mode',
    'Modèle 3D glTF binaire (*.glb);;Image PNG 600 dpi (*.png)':
        'Binary glTF 3D model (*.glb);;600 dpi PNG image (*.png)',
    'molécule':
        'molecule',
    'Molécules (*.sdf *.mol *.mol2);;Tous (*)':
        'Molecules (*.sdf *.mol *.mol2);;All (*)',
    'Monte vers le point selle':
        'Climbs towards the saddle point instead of going down. It needs a starting geometry already close to the col, and must be confirmed by frequencies.',
    "Monte vers le point selle au lieu de descendre. Demande une géométrie de départ déjà proche du col, et doit TOUJOURS être suivie de Freq : un vrai état de transition a exactement une fréquence imaginaire — Lilian le vérifie et le dit. Disponible aussi en GFN2 : la hessienne coûte 6N gradients, ce qui prend des secondes au lieu d'heures, et l'on peut donc chercher un col, le vérifier et descendre son chemin de réaction avant d'engager un calcul DFT. Un col GFN2 donne la topologie du chemin, pas une barrière de référence.":
        'Climbs towards the saddle point instead of going down. It needs a starting geometry already close to the col, and must be confirmed by frequencies.',
    'Montée en température à volume constant':
        'Heating at constant volume. The temperature must settle around the set point.',
    'Montée en température à volume constant. La température doit se stabiliser autour de la consigne.':
        'Heating at constant volume. The temperature must settle around the set point.',
    'Motif obligatoire ou interdit (SMARTS)':
        'Required or forbidden pattern (SMARTS)',
    'Motif SMARTS':
        'SMARTS pattern',
    'Motifs PAINS trouvés':
        'PAINS patterns found',
    'Méta-GGA moderne':
        'A modern meta-GGA, accurate but numerically demanding: it needs a fine grid.',
    'Méta-GGA moderne, précise mais numériquement exigeante : demande une grille fine.':
        'A modern meta-GGA, accurate but numerically demanding: it needs a fine grid.',
    'Méta-GGA sans paramètre empirique ajusté.':
        'A meta-GGA with no fitted empirical parameter.',
    'Méta-hybride pour la cinétique':
        'A meta-hybrid for kinetics and non-covalent interactions. DO NOT add D3: the functional already contains part of it.',
    'Méta-hybride pour la cinétique et le non-covalent. NE PAS ajouter de D3 : la fonctionnelle en contient déjà une part.':
        'A meta-hybrid for kinetics and non-covalent interactions. DO NOT add D3: the functional already contains part of it.',
    "Méta-hybride à faible taux d'échange exact":
        'A meta-hybrid with a low fraction of exact exchange: useful for transition-metal complexes.',
    "Méta-hybride à faible taux d'échange exact : utile pour les complexes de métaux de transition.":
        'A meta-hybrid with a low fraction of exact exchange: useful for transition-metal complexes.',
    'Métaux gardés (ex. ZN;MG)':
        'Metals kept (e.g. ZN;MG)',
    'Méthanol':
        'Methanol',
    'méthylvinylcétone':
        'methyl vinyl ketone',
    "N'importe quel cycle aromatique":
        'Any aromatic ring',
    'Ne traiter que les N premières molécules':
        'Process only the first N molecules (0 = all)',
    'Ne traiter que les N premières molécules (0 = toutes)':
        'Process only the first N molecules (0 = all)',
    'Nettoyage':
        'Cleaning',
    'Nettoyage des structures':
        'Cleaning the structures',
    'Neutraliser les charges isolées':
        'Neutralise isolated charges',
    'nitrobenzène':
        'nitrobenzene',
    'Niveau %s, rayon %.1f Å%s.%s':
        'Level %s, radius %.1f Å%s.%s\n\nOne single point and one search for critical points per pose kept: that is the expensive part.',
    "Niveau %s, rayon %.1f Å%s.%s\n\nUn point simple et une recherche de points critiques par pose retenue : c'est la partie coûteuse. Lancer ?":
        'Level %s, radius %.1f Å%s.%s\n\nOne single point and one search for critical points per pose kept: that is the expensive part.',
    'Niveau : %s ; milieu : %s.':
        'Level: %s ; medium: %s.',
    'Niveau : <b>%s</b> — milieu : <b>%s</b> — %s/%s conformère(s) retenu(s) à %g K.':
        'Level: <b>%s</b> — medium: <b>%s</b> — %s/%s conformer(s) kept at %g K.',
    'Niveau semi-empirique':
        'Semi-empirical level',
    'Nom ou identifiant de la molécule.':
        'Name or identifier of the molecule.',
    "Nombre d'interactions au sens topologique.":
        'Number of interactions in the topological sense.',
    'Nombre gardé (0 = toutes)':
        'Number kept (0 = all)',
    'non précisée':
        'not given',
    'Nouveau projet Lilian':
        'New Lilian project',
    'Numéro du conformère docké.':
        'Number of the docked conformer.',
    'Occurrences du motif':
        'Occurrences of the pattern',
    'on tire sur le ligand':
        'the ligand is pulled (or two groups are pulled apart) at a set speed: maximum force, work, force/distance curve',
    'on tire sur le ligand (ou entre deux groupes) à vitesse imposée : force maximale, travail, courbe force/distance':
        'the ligand is pulled (or two groups are pulled apart) at a set speed: maximum force, work, force/distance curve',
    'OpenMM est absent de cette installation':
        'OpenMM is missing from this installation (Info → Engines for the detail).',
    'OpenMM est absent de cette installation (Info → Moteurs pour le détail).':
        'OpenMM is missing from this installation (Info → Engines for the detail).',
    "OpenMM n'est pas chargeable":
        'OpenMM cannot be loaded in the engine environment (Info → Engines → Check).',
    "OpenMM n'est pas chargeable dans l'environnement des moteurs (Info → Moteurs → Vérifier).":
        'OpenMM cannot be loaded in the engine environment (Info → Engines → Check).',
    'Optimisation + fréquences (xtb)':
        'Optimisation + frequencies (xtb), repeated until a genuine minimum',
    "Optimisation + fréquences (xtb), reprise jusqu'à un vrai minimum":
        'Optimisation + frequencies (xtb), repeated until a genuine minimum',
    'Optimisation + fréquences DFT (PySCF)':
        'DFT optimisation + frequencies (PySCF)',
    "Optimisation d'état de transition":
        'Transition-state optimisation',
    'Optimisation xtb':
        'xtb optimisation',
    'Optimisation xtb (GFN2)':
        'xtb optimisation (GFN2)',
    'Ordre croissant (coche pour un score plus bas':
        'Ascending order (tick when a lower score is better)',
    'Ordre croissant (coche pour un score plus bas = meilleur)':
        'Ascending order (tick when a lower score is better)',
    'Ouvrir un fichier':
        'Open a file',
    'Ouvrir un projet Lilian':
        'Open a Lilian project',
    'paracétamol':
        'paracetamol',
    'Paragraphe indisponible : %s':
        'Paragraph not available: %s',
    'pcseg triple-zêta':
        'pcseg triple-zeta: good-quality NMR shieldings.',
    'pcseg triple-zêta : écrans RMN de bonne qualité.':
        'pcseg triple-zeta: good-quality NMR shieldings.',
    'PDB (*.pdb *.ent);;Tous (*)':
        'PDB (*.pdb *.ent);;All (*)',
    'PDB (*.pdb *.PDB);;Tous (*)':
        'PDB (*.pdb *.PDB);;All (*)',
    "PDBFixer n'est pas chargeable":
        'PDBFixer cannot be loaded: the structure cannot be prepared.',
    "PDBFixer n'est pas chargeable : impossible de préparer la structure.":
        'PDBFixer cannot be loaded: the structure cannot be prepared.',
    'Physico-chimie':
        'Physicochemistry',
    'Phénol':
        'Phenol',
    'Pipérazine':
        'Piperazine',
    'pKaH : %s':
        'pKaH: %s',
    'Plus négatif = meilleure affinité prédite.':
        'The more negative, the better the predicted affinity.',
    'Poids de Boltzmann : ':
        'Boltzmann weights: ',
    'Poids du conformère à la température choisie.':
        'Weight of the conformer at the chosen temperature.',
    'Point simple':
        'Single point',
    'Points critiques de cage.':
        'Cage critical points.',
    'Points critiques de cycle.':
        'Ring critical points.',
    'Points de liaison (3,−1)':
        'Bond points (3,−1)',
    'Polarisation aussi sur les hydrogènes.':
        'Polarisation on the hydrogens as well.',
    'Polarisation renforcée.':
        'Stronger polarisation.',
    'Population de Boltzmann (%)':
        'Boltzmann population (%)',
    'pose sans coordonnées':
        'pose with no coordinates: neither “xyz” nor “coords”',
    'pose sans coordonnées : ni « xyz » ni « coords »':
        'pose with no coordinates: neither “xyz” nor “coords”',
    'Poses gardées':
        'Poses kept',
    'Potentiel électrostatique':
        'Electrostatic potential',
    'Pression imposée par barostat':
        'Pressure held by a barostat: the density must settle around 1 g/cm³ for water.',
    "Pression imposée par barostat : la densité doit se stabiliser autour de 1 g/cm³ pour de l'eau.":
        'Pressure held by a barostat: the density must settle around 1 g/cm³ for water.',
    'Protons échangeables (O–H, N–H, S–H)':
        'Exchangeable protons (O–H, N–H, S–H): their experimental shift comes in large part from INTERMOLECULAR hydrogen bonds, which a calculation on a lone molecule does not see.',
    "Protons échangeables (O–H, N–H, S–H) : leur déplacement expérimental provient en grande partie de liaisons hydrogène INTERMOLÉCULAIRES, qu'un calcul sur molécule isolée — même avec un solvant implicite — ne contient pas. Mesuré sur l'éthanol à PBE0/def2-SVP : le OH ressort à +0,14 ppm avec C-PCM/CDCl₃ et à −0,52 ppm sans solvant, contre environ 2,6 ppm observé, tandis que CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) sont justes. Ces lignes sont marquées d'un ⚠ dans le tableau. Le bouton « Calibrer les H échangeables… » permet de recaler à partir d'un déplacement mesuré dans vos conditions, qui dépendent du solvant, de la concentration et de la température.":
        'Exchangeable protons (O–H, N–H, S–H): their experimental shift comes in large part from INTERMOLECULAR hydrogen bonds, which a calculation on a lone molecule does not see.',
    'Protéine et boîte':
        'Protein and box',
    'Protéines et acides nucléiques':
        'Proteins and nucleic acids. The default choice.',
    'Protéines et acides nucléiques. Le choix par défaut.':
        'Proteins and nucleic acids. The default choice.',
    'Protéines seules, version la plus employée':
        'Proteins alone, the most widely used version of Amber.',
    "Protéines seules, version la plus employée d'Amber.":
        'Proteins alone, the most widely used version of Amber.',
    'Pyridine':
        'Pyridine',
    'pyridine, benzène, thiophène fusionné…':
        'pyridine, benzene, fused thiophene…',
    'Python des moteurs absent (compilation sans moteurs).':
        'Engine python missing (built without engines).',
    'Python des moteurs absent.':
        'Engine python missing.',
    'QED (« qualité médicamenteuse »)':
        'QED (“drug-likeness”)',
    'Quadruple-zêta : extrapolation':
        'Quadruple-zeta: extrapolation to the basis-set limit.',
    'Quadruple-zêta : extrapolation à la limite de base.':
        'Quadruple-zeta: extrapolation to the basis-set limit.',
    'Quadruple-zêta. Très coûteuse.':
        'Quadruple-zeta. Very expensive.',
    'Quitter sans enregistrer':
        'Quit without saving',
    'retire les faux positifs':
        'removes the false positives',
    'Retirer cette brique':
        'Remove this brick',
    'Retirer les doublons (même structure canonique)':
        'Remove duplicates (same canonical structure)',
    'Retirer les isotopes':
        'Remove isotopes',
    'Retirer les PAINS':
        'Remove PAINS',
    'RMN : %d/%d conformère(s) retenu(s)':
        'NMR: %d/%d conformer(s) kept',
    'RMSD de la protéine ET du ligand':
        'RMSD of the protein AND of the ligand, RMSF per residue, contacts and hydrogen bonds, plots and report. This is where the stability of a pose is judged.',
    "RMSD de la protéine ET du ligand, RMSF par résidu, contacts et liaisons hydrogène, graphiques et rapport. Se relance seule sur la trajectoire déjà produite : aucune dynamique n'est refaite.":
        'RMSD of the protein AND of the ligand, RMSF per residue, contacts and hydrogen bonds, plots and report. This is where the stability of a pose is judged.',
    'Règle':
        'Rule',
    'Réfractivité molaire':
        'Molar refractivity',
    'Référence TMS calculée au même niveau : σ(C) = %.2f ppm, σ(H) = %.2f ppm (%s) ; δ = σ(TMS) − σ(atome).':
        'TMS reference computed at the same level: σ(C) = %.2f ppm, σ(H) = %.2f ppm (%s) ; δ = σ(TMS) − σ(atom).',
    'référence TMS indisponible (%s)':
        'TMS reference not available (%s): the values shown are σ shieldings, not δ',
    'référence TMS indisponible (%s) : les valeurs affichées sont des écrans σ, pas des δ':
        'TMS reference not available (%s): the values shown are σ shieldings, not δ',
    'Région QM : <b>%d atomes</b> du récepteur (%d résidus%s) plus le ligand. Coût attendu par pose : %s.':
        'QM region: <b>%d atoms</b> of the receptor (%d residues%s) plus the ligand. Expected cost per pose: %s.',
    'Résidus en interaction':
        'Residues in interaction',
    'résultat illisible : ':
        'result unreadable: ',
    "S'arrêter dès qu'il n'y a plus de fréquence imaginaire":
        'Stop as soon as there is no imaginary frequency left',
    'Scan — distances à balayer':
        'Scan — distances to sweep',
    "Score d'accessibilité synthétique":
        'Synthetic accessibility score',
    'Score de docking (kcal/mol)':
        'Docking score (kcal/mol)',
    'SDF/MOL (*.sdf *.mol);;Tous (*)':
        'SDF/MOL (*.sdf *.mol);;All (*)',
    'Seuils de gradient et de déplacement plus sévères':
        'Stricter gradient and displacement thresholds. Indispensable before clean frequencies on a flexible molecule.',
    'Seuils de gradient et de déplacement plus sévères. Indispensable avant des fréquences propres sur une molécule souple.':
        'Stricter gradient and displacement thresholds. Indispensable before clean frequencies on a flexible molecule.',
    'Simulation en cours… (dossier : ':
        'Simulation running… (folder: ',
    'SMILES de la molécule :':
        'SMILES of the molecule:',
    'Solvant ALPB (vide = phase gaz)':
        'ALPB solvent (empty = gas phase)',
    "Somme des énergies d'interaction estimées":
        'Sum of the interaction energies estimated by E ≈ ½·V.',
    "Somme des énergies d'interaction estimées par E ≈ ½·V.":
        'Sum of the interaction energies estimated by E ≈ ½·V.',
    'Structure verrouillée après optimisation':
        'Structure locked after optimisation (red button to unlock it).',
    'Structure verrouillée après optimisation (bouton rouge pour la déverrouiller).':
        'Structure locked after optimisation (red button to unlock it).',
    'Surface prête (%d triangles':
        'Surface ready (%d triangles, smoothed normals).',
    'Surface prête (%d triangles, normales lissées).':
        'Surface ready (%d triangles, smoothed normals).',
    'Surface prête.':
        'Surface ready.',
    'Surfaces dessinées par la carte graphique.':
        'Surfaces drawn by the graphics card.',
    'Surfaces dessinées par le PROCESSEUR : %s':
        'Surfaces drawn by the PROCESSOR: %s',
    'Synthèse':
        'Synthesis',
    'Séparation de portée stricte':
        'Strict range separation. Correct behaviour at long range.',
    'Séparation de portée stricte. Comportement correct à longue distance.':
        'Strict range separation. Correct behaviour at long range.',
    'Taille de boîte (Å)':
        'Box size (Å)',
    'Taille réelle du modèle réduit.':
        'Actual size of the reduced model.',
    'teinte froide : côté site':
        'cool tint: site side · warm tint: ligand side · the seam marks the contact',
    'teinte froide : côté site · teinte chaude : côté ligand · la couture marque le contact':
        'cool tint: site side · warm tint: ligand side · the seam marks the contact',
    'Terminé en %.0f s : %d/%d cible(s)':
        'Done in %.0f s: %d/%d target(s)',
    'Terminé en %.0f s : %s molécule(s) retenue(s) sur %s. Fichiers « resultats.csv » (toutes, avec la raison de leur sortie) et « survivantes.csv » dans %s':
        'Done in %.0f s: %s molecule(s) kept out of %s. Files “resultats.csv” (all of them, with the reason they were dropped) and “survivantes.csv” in %s',
    'Terminé en %.0f s — onglets':
        'Done in %.0f s — “Curves” and “Report” tabs.',
    'Terminé en %.0f s — onglets « Courbes » et « Rapport ».':
        'Done in %.0f s — “Curves” and “Report” tabs.',
    'Terminé en %.1f s.':
        'Done in %.1f s.',
    'Texte à placer :':
        'Text to place:',
    'Toluène':
        'Toluene',
    'Tous les fichiers (*)':
        'All files (*)',
    'Tout enregistrer':
        'Save everything',
    'Toutes les cibles (%d)':
        'All targets (%d)',
    'tri : biodisponibilité orale':
        'filter: oral bioavailability',
    'tri : règle de cinq':
        'filter: rule of five',
    'Triple-zêta diffuse':
        'Diffuse triple-zeta: anions, polarisabilities, excited states.',
    'Triple-zêta diffuse : anions, polarisabilités, états excités.':
        'Diffuse triple-zeta: anions, polarisabilities, excited states.',
    'Triple-zêta polarisée et diffuse.':
        'Polarised and diffuse triple-zeta.',
    'Triple-zêta polarisée.':
        'Polarised triple-zeta.',
    'Triple-zêta polarisée. La base de référence':
        'Polarised triple-zeta. The reference basis for an energy in organic chemistry.',
    'Triple-zêta polarisée. La base de référence pour une énergie en chimie organique.':
        'Polarised triple-zeta. The reference basis for an energy in organic chemistry.',
    'Triple-zêta. Le choix habituel':
        'Triple-zeta. The usual choice with post-HF methods.',
    'Triple-zêta. Le choix habituel avec les méthodes post-HF.':
        'Triple-zeta. The usual choice with post-HF methods.',
    'Trois calculs (N, N+1, N−1)':
        'Three calculations (N, N+1, N−1) to locate the nucleophilic and electrophilic sites. At the semi-empirical level one gets the condensed indices; with PySCF, the volume functions as well.',
    'Trois calculs (N, N+1, N−1) pour situer les sites nucléophiles et électrophiles. En semi-empirique on obtient les indices condensés par atome, en DFT les lobes volumiques.':
        'Three calculations (N, N+1, N−1) to locate the nucleophilic and electrophilic sites. At the semi-empirical level one gets the condensed indices; with PySCF, the volume functions as well.',
    'Très bonne sur les interactions faibles':
        'Very good on weak interactions and charge transfer. The “D” of ωB97X-D denotes a dispersion already included: do not add D3.',
    "Très bonne sur les interactions faibles et les transferts de charge. Le « D » de ωB97X-D désigne une dispersion D2 qui n'existe pas dans PySCF : on ajoute D3(BJ).":
        'Very good on weak interactions and charge transfer. The “D” of ωB97X-D denotes a dispersion already included: do not add D3.',
    'TRÈS long : au-delà de 300 atomes':
        'VERY long: beyond 300 atoms, one quantum calculation per pose is no longer reasonable',
    "TRÈS long : au-delà de 300 atomes, un calcul quantique par pose n'est plus raisonnable":
        'VERY long: beyond 300 atoms, one quantum calculation per pose is no longer reasonable',
    'Très petite. Dépannage uniquement.':
        'Very small. Troubleshooting only.',
    'Un bloc lourd est placé AVANT un bloc rapide':
        'A heavy block sits BEFORE a fast one: you will pay for the expensive calculation on molecules the fast filter would have left out.\n\nRun anyway?',
    'Un bloc lourd est placé AVANT un bloc rapide : tu vas payer le calcul coûteux sur des molécules que le filtre rapide aurait écartées.\n\nLancer quand même ?':
        'A heavy block sits BEFORE a fast one: you will pay for the expensive calculation on molecules the fast filter would have left out.\n\nRun anyway?',
    "un résidu de la structure n'a pas de modèle":
        'a residue of the structure has no template in the force field: a non-standard residue, a cofactor or a modification.',
    "un résidu de la structure n'a pas de modèle dans le champ de forces : résidu non standard, cofacteur ou modification chimique. Retire-le, ou coche « garder les cofacteurs » et fournis-en les paramètres.":
        'a residue of the structure has no template in the force field: a non-standard residue, a cofactor or a modification.',
    "une DLL n'a pas pu s'initialiser":
        'a DLL could not initialise, most often two versions of the same library loaded together. Restart Lilian.',
    "une DLL n'a pas pu s'initialiser, le plus souvent deux versions de la même bibliothèque chargées ensemble. Réinstaller les moteurs.":
        'a DLL could not initialise, most often two versions of the same library loaded together. Restart Lilian.',
    'une DLL nécessaire est introuvable':
        'a required DLL cannot be found: the engine installation is incomplete. Info → Engines → Reinstall.',
    "une DLL nécessaire est introuvable : l'installation des moteurs est incomplète. Info → Moteurs → Réinstaller.":
        'a required DLL cannot be found: the engine installation is incomplete. Info → Engines → Reinstall.',
    'une fenêtre par valeur de la coordonnée':
        'one window per value of the coordinate, with a spring: histograms and overlap',
    'une fenêtre par valeur de la coordonnée, avec un ressort : histogrammes et recouvrement':
        'one window per value of the coordinate, with a spring: histograms and overlap',
    "une violation d'accès mémoire":
        'a memory access violation in a native library (OpenMM, NumPy or one of their DLLs). The process stopped on the spot.',
    "une violation d'accès mémoire dans une bibliothèque native (OpenMM, NumPy ou l'une de leurs DLL). Le processus a été arrêté par Windows avant d'avoir pu écrire la moindre ligne : c'est pourquoi le journal est muet. Dans l'ordre : relancer « Vérifier l'environnement » ; réinstaller les moteurs (Info → Moteurs), ce qui remet des DLL cohérentes entre elles ; choisir la plateforme CPU plutôt que CUDA/OpenCL.":
        'a memory access violation in a native library (OpenMM, NumPy or one of their DLLs). The process stopped on the spot.',
    'Valeurs du scan écrites : %s':
        'Scan values written: %s',
    'Valeurs séparées (*.csv)':
        'Comma-separated values (*.csv)',
    'Variante de PBE souvent préférée':
        'A variant of PBE often preferred for adsorption and hydrogen bonds.',
    "Variante de PBE souvent préférée pour l'adsorption et les liaisons hydrogène.":
        'A variant of PBE often preferred for adsorption and hydrogen bonds.',
    'Version régularisée de SCAN':
        'A regularised version of SCAN, far more stable numerically. Note: this is NOT r²SCAN-3c, whose composite correction is not included here.',
    "Version régularisée de SCAN, bien plus stable numériquement. Attention : ce n'est PAS r²SCAN-3c, dont la correction gCP n'est pas disponible ici.":
        'A regularised version of SCAN, far more stable numerically. Note: this is NOT r²SCAN-3c, whose composite correction is not included here.',
    'Violations tolérées':
        'Violations allowed',
    "vrai minimum d'énergie":
        'a genuine energy minimum',
    "Vue 3D : <span style='color:rgb(220,40,200)'>":
        "3D view: <span style='color:rgb(220,40,200)'><b>magenta</b></span> = selected pose ; grey = pocket residues ; orange = metals.",
    "Vue 3D : <span style='color:rgb(220,40,200)'><b>magenta</b></span> = pose sélectionnée ; gris = résidus de la poche ; orange = métal.":
        "3D view: <span style='color:rgb(220,40,200)'><b>magenta</b></span> = selected pose ; grey = pocket residues ; orange = metals.",
    "Vue 3D : <span style='color:rgb(40,110,240)'>":
        "3D view: <span style='color:rgb(40,110,240)'><b>blue</b></span> = co-crystallised ligand ; <span style='color:rgb(220,40,200)'><b>magenta</b></span> = selected pose ; grey = pocket residues ; orange = metals.",
    "Vue 3D : <span style='color:rgb(40,110,240)'><b>bleu</b></span> = ligand co-cristallisé ; <span style='color:rgb(220,40,200)'><b>magenta</b></span> = pose redockée ; gris = résidus de la poche ; orange = métal.":
        "3D view: <span style='color:rgb(40,110,240)'><b>blue</b></span> = co-crystallised ligand ; <span style='color:rgb(220,40,200)'><b>magenta</b></span> = selected pose ; grey = pocket residues ; orange = metals.",
    'xtb + fréquences':
        'xtb + frequencies',
    'xtb ne sait pas faire « %s »':
        'xtb cannot do “%s”. It optimises, computes frequencies, orbitals, Fukui indices, an ESP map and a transition-state search.',
    "xtb ne sait pas faire « %s ». Il optimise, calcule des fréquences, des orbitales, des indices de Fukui, une carte ESP et une recherche d'état de transition ; la RMN et la TDDFT demandent une fonctionnelle PySCF.":
        'xtb cannot do “%s”. It optimises, computes frequencies, orbitals, Fukui indices, an ESP map and a transition-state search.',
    '« %s » : appuie sur « Télécharger »':
        '“%s”: press “Download” to fetch the structure.',
    '« %s » : appuie sur « Télécharger » pour récupérer la structure.':
        '“%s”: press “Download” to fetch the structure.',
    "« %s » n'a pas de réglage.":
        '“%s” has no setting.',
    '« Étalon-or » pour les énergies':
        'The “gold standard” for energies, on very small systems only.',
    '« Étalon-or » pour les énergies, sur de très petits systèmes seulement.':
        'The “gold standard” for energies, on very small systems only.',
    'Écarter les composés qui gardent une fréquence imaginaire':
        'Drop the compounds that keep an imaginary frequency',
    'Écarter les molécules touchées':
        'Drop the molecules concerned',
    'Échantillons (lissage) : %d  |  profondeur : %d bits':
        'Samples (smoothing): %d  |  depth: %d bits',
    "Échec de l'enregistrement.":
        'Saving failed.',
    'échec sans message exploitable':
        'failed with no usable message',
    'écrans calculés avec les orbitales solvatées':
        'shieldings computed with solvated orbitals but gas-phase magnetic operators (the response of the continuum to the magnetic field is not implemented)',
    "écrans calculés avec les orbitales solvatées mais des opérateurs magnétiques en phase gaz (la réponse du continuum au champ magnétique n'est pas implémentée dans PySCF)":
        'shieldings computed with solvated orbitals but gas-phase magnetic operators (the response of the continuum to the magnetic field is not implemented)',
    'Écrans RMN ¹H et ¹³C':
        '¹H and ¹³C NMR shieldings by the GIAO method. It needs an optimised geometry to mean anything, and a basis suited to the property.',
    'Écrans RMN ¹H et ¹³C par la méthode GIAO. Demande une géométrie optimisée pour avoir un sens, et une base correcte : avec une base minimale les valeurs sont fantaisistes.':
        '¹H and ¹³C NMR shieldings by the GIAO method. It needs an optimised geometry to mean anything, and a basis suited to the property.',
    'Énergie (Eh)':
        'Energy (Eh)',
    'Énergie GFN2 (Eh)':
        'GFN2 energy (Eh)',
    'Énergie libre G (Eh)':
        'Free energy G (Eh)',
    'énergie libre le long de la coordonnée':
        'free energy along the coordinate, rebuilt by WHAM from the windows',
    'énergie libre le long de la coordonnée, reconstruite par WHAM à partir des fenêtres':
        'free energy along the coordinate, rebuilt by WHAM from the windows',
    'Énergie MMFF94 du plus bas':
        'MMFF94 energy of the lowest',
    'Énergie à la géométrie actuelle':
        'Energy at the current geometry, moving nothing. The shortest calculation there is.',
    'Énergie à la géométrie actuelle, sans rien déplacer. Le calcul le plus court.':
        'Energy at the current geometry, moving nothing. The shortest calculation there is.',
    "Énergies et forces d'oscillateur":
        'Energies and oscillator strengths of the first transitions: UV-visible spectrum. Prefer a range-separated functional (CAM-B3LYP): B3LYP collapses on charge-transfer states.',
    "Énergies et forces d'oscillateur des premières transitions : spectre UV-visible. Préférez une fonctionnelle à séparation de portée (CAM-B3LYP) : B3LYP s'effondre sur les états à transfert de charge.":
        'Energies and oscillator strengths of the first transitions: UV-visible spectrum. Prefer a range-separated functional (CAM-B3LYP): B3LYP collapses on charge-transfer states.',
    'Épaisseur (px) :':
        'Thickness (px):',
    'Étapes déjà faites dans ce dossier : %s':
        'Steps already done in this folder: %s. The next ones will carry on from the state left.',
    "Étapes déjà faites dans ce dossier : %s. Les suivantes reprendront l'état laissé.":
        'Steps already done in this folder: %s. The next ones will carry on from the state left.',
    'État : contexte créé mais impossible à activer.':
        'State: context created but impossible to activate.',
    'État : rendu par la CARTE GRAPHIQUE.':
        'State: rendered by the GRAPHICS CARD.',
    'État : rendu par le PROCESSEUR':
        'State: rendered by the PROCESSOR (the graphics card is not used).',
    "État : rendu par le PROCESSEUR (la carte graphique n'est pas utilisée).":
        'State: rendered by the PROCESSOR (the graphics card is not used).',
    'États excités (TD-DFT)':
        'Excited states (TD-DFT)',
    'éthanol':
        'ethanol',
    'Éthanol':
        'Ethanol',
    'Éther diéthylique':
        'Diethyl ether',
    'éthylamine':
        'ethylamine',
    'δ expérimental':
        'experimental δ',
    "ρ moyen aux BCP d'interface (u.a.)":
        'mean ρ at the interface BCPs (a.u.)',
    '— aucun réglage enregistré avec ce résultat':
        '— no setting saved with this result',
    '— bloc %d/%d : %s (difficulté %s/5)':
        '— block %d/%d: %s (difficulty %s/5)',
    '• … et %d autre(s)':
        '• … and %d more',
    '−G/V < 0,5':
        '−G/V < 0.5: worth watching, it is unusual in a site.',
    "−G/V < 0,5 : à surveiller, c'est inhabituel dans un site.":
        '−G/V < 0.5: worth watching, it is unusual in a site.',
    '⚠ %s points non convergés':
        '⚠ %s points did not converge: the surface has artificial dips',
    '⚠ %s points non convergés : la surface a des creux artificiels':
        '⚠ %s points did not converge: the surface has artificial dips',
    "⚠ la première colonne doit s'appeler":
        '⚠ the first column must be called “ID” and the second “SMILES”.',
    "⚠ la première colonne doit s'appeler « ID » et la deuxième « SMILES ».":
        '⚠ the first column must be called “ID” and the second “SMILES”.',
    '⚠ optimisations non convergées':
        '⚠ optimisations did not converge: the barrier is unreliable',
    '⚠ optimisations non convergées : barrière peu fiable':
        '⚠ optimisations did not converge: the barrier is unreliable',
}
