# -*- coding: utf-8 -*-
"""Glossaire des codes de calcul (lilian/repro/explain.py) — français -> anglais.

Cette page est celle qu'on ouvre pour relire un code trouvé dans la partie expérimentale
d'un article. La laisser en français la rendait inutile pour ses lecteurs.
"""

REPRO = {
    'étape conduite':
        'stage run',
    'prep, minimize, nvt, npt, production, smd, us, wham, analysis ou mmgbsa. Une dynamique se mène étape par étape et inscrit un résultat par étape : sans ce champ, deux codes du même calcul ne se distinguaient par rien.':
        'prep, minimize, nvt, npt, production, smd, us, wham, analysis or mmgbsa. A dynamics run is conducted one stage at a time and records one result per stage: without this field, two codes from the same run were told apart by nothing.',

    'tâche':
        'task',
    'réglage ':
        'setting ',
    'répliques':
        'replicas',
    'fréquences':
        'frequencies',
    'intégrateur':
        'integrator',
    'température':
        'temperature',
    'exhaustivité':
        'exhaustiveness',
    "modèle d'eau":
        'water model',
    'charge totale':
        'total charge',
    'force ionique':
        'ionic strength',
    'champ de forces':
        'force field',
    'classes de WHAM':
        'WHAM bins',
    'eaux conservées':
        'waters kept',
    'niveau ou cible':
        'level or target',
    'nombre de poses':
        'number of poses',
    'Calcul quantique':
        'Quantum calculation',
    'Criblage virtuel':
        'Virtual screening',
    'arguments libres':
        'free arguments',
    'chaînes retenues':
        'chains kept',
    'moteur de calcul':
        'calculation engine',
    'métaux conservés':
        'metals kept',
    'rayon de coupure':
        'cut-off radius',
    'terme métallique':
        'metal term',
    'champ positionnel':
        'positional field',
    'départ en douceur':
        'gentle start',
    "fenêtre d'énergie":
        'energy window',
    'fonction de score':
        'scoring function',
    'forme de la boîte':
        'shape of the box',
    'moteur de docking':
        'docking engine',
    'pH de préparation':
        'preparation pH',
    "pas d'intégration":
        'integration step',
    'tolérance de WHAM':
        'WHAM tolerance',
    'résidus retirés':
        'residues removed',
    "Résidus sans modèle dans le champ de force que le chercheur a décidé de retirer du système, "
    "notés « chaîne.nom.numéro ». Ils changent le système simulé, donc ils font partie du code.":
        'Residues with no force-field template that the researcher chose to remove from the '
        'system, written as "chain.name.number". They change the system being simulated, so they '
        'are part of the code.',
    'vitesse de tirage':
        'pulling speed',
    'élagage des poses':
        'pruning of the poses',
    'centre de la boîte':
        'centre of the box',
    'colonne des SMILES':
        'SMILES column',
    'distance de tirage':
        'pulling distance',
    'nombre de fenêtres':
        'number of windows',
    'plan de projection':
        'projection plane',
    'second groupe tiré':
        'second group pulled',
    'taille de la boîte':
        'size of the box',
    'tâche de dynamique':
        'dynamics task',
    'distance de contact':
        'contact distance',
    'durée de production':
        'production time',
    'ligand de référence':
        'reference ligand',
    'occupation minimale':
        'minimum occupancy',
    'pas de minimisation':
        'minimisation steps',
    'premier groupe tiré':
        'first group pulled',
    'structure de départ':
        'starting structure',
    'étiquette de format':
        'format tag',
    'La dernière fenêtre.':
        'The last window.',
    'cofacteurs conservés':
        'cofactors kept',
    'composants conservés':
        'components kept',
    'fichier de molécules':
        'file of molecules',
    'fin de la coordonnée':
        'end of the coordinate',
    'marge de solvatation':
        'solvation margin',
    'mode de la région QM':
        'mode of the QM region',
    'multiplicité de spin':
        'spin multiplicity',
    'raideur des fenêtres':
        'stiffness of the windows',
    'source des molécules':
        'source of the molecules',
    'Dynamique moléculaire':
        'Molecular dynamics',
    'boucles reconstruites':
        'loops rebuilt',
    'convergence resserrée':
        'tighter convergence',
    'hydrogènes du fichier':
        'hydrogens from the file',
    'nombre de conformères':
        'number of conformers',
    'rayon de la région QM':
        'radius of the QM region',
    'solvant implicite PCM':
        'PCM implicit solvent',
    'début de la coordonnée':
        'start of the coordinate',
    'graine des conformères':
        'conformer seed',
    'optimisation préalable':
        'optimisation beforehand',
    "paire d'atomes scannée":
        'pair of atoms scanned',
    'production par fenêtre':
        'production per window',
    'résolution des figures':
        'resolution of the figures',
    'solvant implicite ALPB':
        'ALPB implicit solvent',
    "Début d'un code Lilian.":
        'Start of a Lilian code.',
    'contenu du graphe QTAIM':
        'contents of the QTAIM graph',
    'distance finale du scan':
        'final distance of the scan',
    "nombre d'images du scan":
        'number of frames in the scan',
    'élagage des conformères':
        'pruning of the conformers',
    'équilibrage par fenêtre':
        'equilibration per window',
    'atomes manquants ajoutés':
        'missing atoms added',
    'enchaînement des filtres':
        'order of the filters',
    'openff-2.x, par exemple.':
        'openff-2.x, for instance.',
    'pondération de Boltzmann':
        'Boltzmann weighting',
    'champ de forces du ligand':
        'force field of the ligand',
    'colonnes du tableau final':
        'columns of the final table',
    'composants toujours en QM':
        'components always in QM',
    'md, smd, umbrella ou pmf.':
        'md, smd, umbrella or pmf.',
    'réglages de chaque figure':
        'settings of each figure',
    'chaînes latérales entières':
        'whole side chains',
    'génération des conformères':
        'generation of the conformers',
    "ligand pris dans l'éditeur":
        'ligand taken from the editor',
    'Réglage propre à ce moteur.':
        'Setting specific to this engine.',
    'contraintes supplémentaires':
        'extra constraints',
    'début de trajectoire ignoré':
        'start of trajectory discarded',
    "nombre maximal d'itérations":
        'maximum number of iterations',
    'raideur du ressort de tirage':
        'stiffness of the pulling spring',
    "empreinte du fichier d'entrée":
        'fingerprint of the input file',
    'fenêtres prises sur le tirage':
        'windows taken from the pulling run',
    'niveau de la région quantique':
        'level of the quantum region',
    'graine du générateur aléatoire':
        'seed of the random generator',
    'Nom du CSV lu, sans son chemin.':
        'Name of the CSV read, without its path.',
    'violations de Lipinski tolérées':
        'Lipinski violations allowed',
    "1 = l'eau du fichier est gardée.":
        '1 = the water from the file is kept.',
    "En bars, pour l'équilibrage NPT.":
        'In bars, for the NPT equilibration.',
    'eau cristallographique conservée':
        'crystallographic water kept',
    "masses d'hydrogène redistribuées":
        'hydrogen masses repartitioned',
    'Jeu de paramètres de la protéine.':
        'Parameter set of the protein.',
    'empreinte de la géométrie de départ':
        'fingerprint of the starting geometry',
    'Combien sont engendrés avant élagage.':
        'How many are generated before pruning.',
    "Les grandeurs retenues, dans l'ordre.":
        'The quantities kept, in order.',
    'dodécaèdre, octaèdre tronqué ou cube.':
        'dodecahedron, truncated octahedron or cube.',
    "durée d'équilibrage à volume constant":
        'constant-volume equilibration time',
    'gfn2, gfn1, gfnff ou un niveau PySCF.':
        'gfn2, gfn1, gfnff or a PySCF level.',
    "600 pour l'impression et les articles.":
        '600 for printing and for articles.',
    'Concentration en sel ajouté, en mol/L.':
        'Concentration of added salt, in mol/L.',
    'champ de forces de la région classique':
        'force field of the classical region',
    'Chaînes du PDB gardées pour le docking.':
        'Chains of the PDB kept for docking.',
    "L'autre extrémité du ressort de tirage.":
        'The other end of the pulling spring.',
    '1 = calcul de fréquences à chaque point.':
        '1 = frequencies computed at every point.',
    '1 = les segments manquants sont rebâtis.':
        '1 = the missing segments are rebuilt.',
    "durée d'équilibrage à pression constante":
        'constant-pressure equilibration time',
    "En nanosecondes : c'est la partie analysée.":
        'In nanoseconds: this is the part that is analysed.',
    'Ions gardés dans le récepteur ; ALL = tous.':
        'Ions kept in the receptor; ALL = every one.',
    'Témoin du CSV de départ, même rôle que XYZ.':
        'Witness of the starting CSV, the same role as XYZ.',
    'En nanomètres : le déplacement total imposé.':
        'In nanometres: the total displacement imposed.',
    'Valeur attendue à cette place par ce moteur.':
        'Value expected in this place by this engine.',
    '1 = critères stricts, 0 = critères par défaut.':
        '1 = strict criteria, 0 = default criteria.',
    "Critère d'arrêt de l'itération auto-cohérente.":
        'Stopping criterion of the self-consistent iteration.',
    'En picosecondes, avant de commencer à compter.':
        'In picoseconds, before counting begins.',
    'En nanomètres, pour les interactions non liées.':
        'In nanometres, for the non-bonded interactions.',
    'LangevinMiddle, Langevin, NoseHoover ou Verlet.':
        'LangevinMiddle, Langevin, NoseHoover or Verlet.',
    "Nombre de classes de l'histogramme reconstruit.":
        'Number of bins in the reconstructed histogram.',
    "Nombre maximal d'itérations avant la dynamique.":
        'Maximum number of iterations before the dynamics.',
    '1 = on garde ceux du PDB au lieu de les reposer.':
        '1 = those from the PDB are kept instead of being placed again.',
    "Blocs appliqués dans l'ordre, séparés par « > ».":
        'Blocks applied in order, separated by “>”.',
    'En ps⁻¹ : le couplage au thermostat de Langevin.':
        'In ps⁻¹: the coupling to the Langevin thermostat.',
    "Épaisseur d'eau autour du soluté, en nanomètres.":
        'Thickness of water around the solute, in nanometres.',
    'Nombre de règles que la molécule peut enfreindre.':
        'Number of rules the molecule is allowed to break.',
    'Celui qui décrit tout ce qui entoure la région QM.':
        'The one that describes everything around the QM region.',
    'Points calculés entre la distance de départ et D1.':
        'Points computed between the starting distance and D1.',
    'Code de résidu du ligand co-cristallisé à utiliser.':
        'Residue code of the co-crystallised ligand to use.',
    '1 = hèmes, nucléotides et autres cofacteurs restent.':
        '1 = haems, nucleotides and other cofactors stay.',
    '1 = retire les motifs connus pour fausser les tests.':
        '1 = removes the patterns known to confound assays.',
    "Plafond du cycle auto-cohérent ou de l'optimisation.":
        'Ceiling of the self-consistent cycle or of the optimisation.',
    '1 = smina ajoute un terme de coordination aux métaux.':
        '1 = smina adds a metal-coordination term.',
    'Métaux et cofacteurs forcés dans la région quantique.':
        'Metals and cofactors forced into the quantum region.',
    '« ligand », « protein », ou une sélection de résidus.':
        '“ligand”, “protein”, or a selection of residues.',
    'Vide = la première colonne qui ressemble à des SMILES.':
        'Empty = the first column that looks like SMILES.',
    '1 = Lilian les engendre, 0 = la géométrie telle quelle.':
        '1 = Lilian generates them, 0 = the geometry as it stands.',
    "En picosecondes : c'est elle qui remplit l'histogramme.":
        'In picoseconds: this is what fills the histogram.',
    '1 = le ligand dessiné dans Lilian, 0 = le fichier donné.':
        '1 = the ligand drawn in Lilian, 0 = the file supplied.',
    "En nanomètres : la première fenêtre d'umbrella sampling.":
        'In nanometres: the first umbrella-sampling window.',
    'Modèle de solvatation de xtb ; la valeur est le solvant.':
        'Solvation model of xtb; the value is the solvent.',
    '1 = PDBFixer complète les atomes absents de la structure.':
        '1 = PDBFixer fills in the atoms missing from the structure.',
    '1 = la géométrie est optimisée avant la tâche principale.':
        '1 = the geometry is optimised before the main task.',
    "1 = les poses sont pondérées par l'énergie du conformère.":
        '1 = the poses are weighted by the conformer energy.',
    'Arête du cube de recherche, en ångströms, centré sur CTR.':
        'Edge of the search cube, in ångströms, centred on CTR.',
    'Ce qui est demandé : OPT, FREQ, SCAN, NMR, DOCK, MD, RUN…':
        'What is asked for: OPT, FREQ, SCAN, NMR, DOCK, MD, RUN…',
    '« current » = la molécule dessinée, « csv » = un fichier.':
        '“current” = the molecule drawn, “csv” = a file.',
    'Combien de placements distincts sont conservés et classés.':
        'How many distinct placements are kept and ranked.',
    "« auto » = déduite du nombre d'électrons et des fragments.":
        '“auto” = worked out from the number of electrons and the fragments.',
    "Fixe l'état de protonation donné au récepteur et au ligand.":
        'Sets the protonation state given to the receptor and to the ligand.',
    'En kJ/mol/nm² : elle décide de la largeur de chaque fenêtre.':
        'In kJ/mol/nm²: it sets the width of each window.',
    "En nm/ps. Un tirage rapide biaise l'estimation de Jarzynski.":
        'In nm/ps. Fast pulling biases the Jarzynski estimate.',
    '1 = hème, NAD, FAD et autres HETATM non solvants sont gardés.':
        '1 = haem, NAD, FAD and other non-solvent HETATM are kept.',
    "En nanomètres : en deçà, un contact est compté dans l'analyse.":
        'In nanometres: below this, a contact is counted in the analysis.',
    'Transmis tels quels au moteur ; les espaces sont écrits « ~ ».':
        'Passed to the engine as they are; spaces are written “~”.',
    "vina, vinardo, ad4_scoring… Elle change les valeurs d'énergie.":
        'vina, vinardo, ad4_scoring… It changes the energy values.',
    '1 = permet un pas de temps plus grand sans perdre la stabilité.':
        '1 = allows a longer time step without losing stability.',
    'Modèle (C-PCM, IEF-PCM…) puis solvant, séparés par deux-points.':
        'Model (C-PCM, IEF-PCM…) then solvent, separated by a colon.',
    "Charge de l'édifice, en nombre d'électrons manquants ou en trop.":
        'Charge of the assembly, as a number of electrons missing or in excess.',
    'Nombre de simulations indépendantes, pour estimer la dispersion.':
        'Number of independent runs, to estimate the spread.',
    "En nanosecondes : l'équilibrage résiduel qu'on écarte de l'analyse.":
        'In nanoseconds: the residual equilibration discarded from the analysis.',
    "Distances imposées pendant l'optimisation, « atome1-atome2=valeur ».":
        'Distances held during the optimisation, “atom1-atom2=value”.',
    "1 = les molécules d'eau cristallographiques restent dans le récepteur.":
        '1 = the crystallographic waters stay in the receptor.',
    'En ångströms. La distance de DÉPART est celle de la géométrie fournie.':
        'In ångströms. The STARTING distance is that of the geometry supplied.',
    'Fraction du temps au-delà de laquelle une liaison hydrogène est retenue.':
        'Fraction of the time above which a hydrogen bond is kept.',
    'Numéros des deux atomes dont on fait varier la distance (à partir de 1).':
        'Numbers of the two atoms whose distance is varied (counting from 1).',
    'Deux poses plus proches que cette valeur en RMSD comptent pour une seule.':
        'Two poses closer than this RMSD value count as one.',
    'Écart maximal, en kcal/mol, entre la meilleure pose et la dernière gardée.':
        'Largest gap, in kcal/mol, between the best pose and the last one kept.',
    "Optimisation de géométrie avec xtb au niveau GFN2-xTB, dans l'eau implicite.":
        'Geometry optimisation with xtb at the GFN2-xTB level, in implicit water.',
    "1 = les points de départ de l'umbrella sampling viennent de la trajectoire SMD.":
        '1 = the umbrella-sampling starting points come from the SMD trajectory.',
    '1 = un résidu entre en QM avec toute sa chaîne latérale, plutôt que coupé au rayon.':
        '1 = a residue enters QM with its whole side chain, rather than cut at the radius.',
    'Deux conformères plus proches que cette valeur, en Å de RMSD, comptent pour un seul.':
        'Two conformers closer than this value, in Å of RMSD, count as one.',
    'Dix nanosecondes de production en trois répliques, boîte dodécaédrique, pas de 4 fs.':
        'Ten nanoseconds of production in three replicas, dodecahedral box, 4 fs step.',
    'Chaîne de filtres appliquée à un fichier de molécules : nettoyage, Lipinski, puis PAINS.':
        'Chain of filters applied to a file of molecules: cleaning, Lipinski, then PAINS.',
    'Les familles de points critiques et les éléments affichés, « clé=0 » pour ce qui est masqué.':
        'The families of critical points and the items shown, “key=0” for what is hidden.',
    'Programme qui fait le travail : XTB, PYSCF, VINA, SMINA, OPENMM, ou SCREEN pour le criblage.':
        'Program that does the work: XTB, PYSCF, VINA, SMINA, OPENMM, or SCREEN for screening.',
    'Les HETATM gardés dans le récepteur : eau, métaux, cofacteurs, écrits « RESN|chaîne|numéro ».':
        'The HETATM kept in the receptor: water, metals, cofactors, written “RESN|chain|number”.',
    'Docking AutoDock Vina sur la structure 3ERT, boîte de 20 Å centrée sur le ligand co-cristallisé.':
        'AutoDock Vina docking on structure 3ERT, 20 Å box centred on the co-crystallised ligand.',
    'Température du thermostat, en kelvins. 300 K correspond à peu près aux conditions de laboratoire.':
        'Temperature of the thermostat, in kelvins. 300 K is roughly laboratory conditions.',
    "En ångströms autour du ligand. C'est le réglage qui décide de la taille du calcul, donc de sa durée.":
        'In ångströms around the ligand. This is the setting that decides the size of the calculation, and therefore how long it takes.',
    'Des fenêtres qui ne se recouvrent pas donnent un PMF sans sens ; Lilian mesure ce recouvrement et le signale.':
        'Windows that do not overlap give a meaningless PMF; Lilian measures that overlap and reports it.',
    "Nom du fichier .pdb. Le chemin complet n'y figure pas : il ne regarde personne et changerait d'une machine à l'autre.":
        'Name of the .pdb file. The full path is not in it: it concerns nobody else and would differ from one machine to the next.',
    "Jeu de paramètres de la molécule d'eau : tip3p, tip4pew, spc/e. Il change la viscosité et la structure du solvant, donc la dynamique observée.":
        'Parameter set of the water molecule: tip3p, tip4pew, spc/e. It changes the viscosity and the structure of the solvent.',
    '1 = montée en température par paliers, le soluté retenu puis relâché, au lieu de lâcher tout le système à pleine énergie cinétique au premier pas.':
        '1 = heating in steps, the solute held then released, instead of letting the whole system go at once.',
    'Effort de recherche du moteur. Plus haut = plus de départs aléatoires explorés, donc plus de chances de trouver le meilleur placement, et plus de temps.':
        'Search effort of the engine. Higher = more random starts explored, so a better chance of finding the right pose, and a longer run.',
    "« adaptative » = une région par pose ; « comparative » = l'union des résidus de toutes les poses, la même pour toutes, seule façon de comparer des poses entre elles.":
        '“adaptive” = one region per pose; “comparative” = the union of the residues of every pose.',
    'Les moteurs de docking et la dynamique partent de nombres tirés au hasard. Fixer la graine rend le tirage reproductible : même graine, même suite de nombres, même résultat.':
        'The docking engines and the dynamics start from random numbers. Fixing the seed makes the run repeatable.',
    "dodecahedron, octahedron ou cube. Le dodécaèdre contient la même sphère de solvatation qu'un cube avec environ 29 % de volume en moins, donc autant d'eau en moins à intégrer.":
        'dodecahedron, octahedron or cube. The dodecahedron holds the same solvation shell '
        'as a cube with about 29 % less volume, and so that much less water to integrate.',
    "Graine du plongement des conformères. Elle valait 7 en dur : reproductible, mais invisible, donc impossible à faire varier pour vérifier qu'un résultat ne tient pas au tirage.":
        'Seed of the conformer embedding. It was hard-coded to 7: reproducible, but invisible, and therefore impossible to state.',
    'Pour un calcul quantique, le niveau de théorie. Pour un docking, la ou les structures visées (code PDB ou nom de fichier). Pour une dynamique, le champ de forces de la protéine.':
        'For a quantum calculation, the level of theory. For a docking, the structure or structures aimed at (PDB codes).',
    "Origine et deux vecteurs, choisis à la main dans la vue 3D. Sans lui, refaire la figure reprend le plan qui étale le plus l'agrégat, qui n'est pas forcément celui sous lequel on avait vu quelque chose.":
        'Origin and two vectors, picked by hand in the 3D view. Without it, redrawing the figure takes the automatic plane.',
    "Coordonnées x;y;z en ångströms. Sans ce champ, le centre est recalculé à partir du ligand co-cristallisé, qui peut changer d'une version de la structure à l'autre : c'est pourquoi Lilian l'inscrit après un calcul.":
        'Coordinates x;y;z in ångströms. Without this field, the centre is recomputed from the co-crystallised ligand.',
    "vina ou smina. smina lit directement un récepteur .pdb et un ligand .sdf, et accepte une fonction de score personnalisée : c'est lui que Lilian emploie pour les métalloprotéines, avec un terme de coordination explicite.":
        'vina or smina. smina reads a .pdb receptor and a .sdf ligand directly, and accepts a custom scoring function.',
    "Dit que la ligne est un code Lilian, version 1 du format. Elle sert à reconnaître un code collé au milieu d'un texte et à refuser un code écrit pour une version future. Ce n'est NI un réglage NI un identifiant de calcul.":
        'Says the line is a Lilian code, version 1 of the format. It is what lets a code be recognised when pasted in the middle of a text.',
    "Ressorts ajoutés entre paires d'atomes, « i-j=k@d » : les indices, la constante de force et la longueur d'équilibre. Sans elles dans le code, deux calculs portant la même référence pouvaient tirer sur des atomes différents.":
        'Springs added between pairs of atoms, “i-j=k@d”: the indices, the force constant and the target length.',
    "Une campagne entière : conformères, docking avec sa graine, région QM comparative de 4 Å, et les bornes du diagramme NCI. C'est le code le plus long de Lilian, et c'est voulu — la campagne est son calcul le plus coûteux, et le seul qu'on ne pouvait pas refaire avant.":
        'A whole campaign: conformers, docking with its seed, a comparative 4 Å QM region, and the figures with their settings.',
    "Écrit « figure[réglage=valeur|…] ». Ces réglages changent ce que la figure MONTRE — les bornes d'une carte, le seuil d'un graphe en bâtons, les bornes d'un diagramme NCI — donc ce qu'on en conclut : deux figures produites avec des bornes différentes sous la même référence diraient deux choses.":
        'Written “figure[setting=value|…]”. These settings change what the figure SHOWS — the bounds, the colours, what is drawn.',
    "Un <b>code de calcul</b> est une ligne qui contient tous les réglages d'un calcul. Avec le fichier de géométrie, il suffit à le refaire à l'identique — chez soi, des mois plus tard, ou sur la machine d'un relecteur. Les virgules séparent les champs ; chaque champ est soit une valeur à sa place (moteur, niveau, tâche), soit une paire <code>CLÉ:valeur</code>.":
        "A <b>calculation code</b> is a single line holding every setting of a run. With the geometry file, it is enough to repeat the run exactly — at home, months later, or on a reviewer's machine. Commas separate the fields; each field is either a value in its place (engine, level, task) or a <code>KEY:value</code> pair.",
    "Les huit premiers caractères d'une empreinte SHA-1 calculée sur les éléments et les coordonnées de la molécule AVANT le calcul. Ce n'est pas un réglage : c'est un témoin. Le code ne contient pas les coordonnées (ce serait trop long) ; on fournit donc le xyz séparément, et Lilian recalcule cette empreinte pour vérifier qu'on relance bien sur la MÊME molécule. Si elle diffère, il le signale au lieu de produire un résultat qu'on croirait comparable.":
        'The first eight characters of a SHA-1 fingerprint computed over the elements and the coordinates. Two runs sharing this witness started from the same geometry.',
}
