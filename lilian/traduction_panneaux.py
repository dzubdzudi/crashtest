"""Traductions des PANNEAUX, fusionnées dans `FR_EN` au chargement de `traduction`.

POURQUOI UN FICHIER À PART
--------------------------
Le dictionnaire de `traduction.py` couvrait la fenêtre principale, parce que le test ne regardait
qu'elle : il ouvrait `MainWindow`, parcourait les widgets VISIBLES et s'arrêtait là. Un onglet non
sélectionné, un panneau jamais ouvert et une info-bulle n'étaient donc jamais examinés — et c'est
exactement là que tout le français était resté. En ouvrant chaque panneau et en lisant aussi les
widgets cachés, il en restait 884.

Les voici, rangés par panneau. L'anglais est écrit en premier, par convention.

CE QUI SE TRADUIT MAL, ET QU'ON NE TRADUIT PAS
----------------------------------------------
Les symboles (ρ, ∇²ρ, λ₂, Å, −G/V), les noms de champs de forces (Amber14, CHARMM36), les noms de
programmes et les formats de fichier restent tels quels : ce sont les mêmes dans les deux langues,
et un lecteur les cherche sous cette forme. En revanche les nombres décimaux changent de séparateur
— « 0,5 » devient « 0.5 » —, car un anglophone lit « 0,5 » comme un millier mal écrit.
"""
from __future__ import annotations

from typing import Dict

#: Dock QTAIM/MM. Le panneau que l'utilisateur a signalé comme « quasiment tout en français ».
QTAIMMM: Dict[str, str] = {
    'Sommet':
        'Summit',
    "Montre l'image %d, le point le plus haut du chemin.":
        'Shows image %d, the highest point of the path.',
    "Chemin obtenu : la fenêtre se referme pour afficher le graphe et l'animation.":
        'Path obtained: this window is closing to show the plot and the animation.',
    'Appliquer cette image': "Apply this frame",
    'Affiner autour du maximum':
        'Refine around the maximum',
    "Enregistrer l'animation…":
        'Save the animation…',

    'gardée':
        'kept',
    'écartée : la case était pleine':
        'dropped: the bin was full',
    "Largeur d'une case en masse molaire (g/mol)":
        'Bin width in molecular weight (g/mol)',
    "Largeur d'une case en logP":
        'Bin width in logP',
    "Largeur d'une case en TPSA (Å²)":
        'Bin width in TPSA (Å²)',
    "Chaque molécule a trois nombres : sa masse molaire, son logP et sa TPSA. Ces trois nombres la placent en un point d'un espace à trois dimensions — c'est le cube du schéma. On découpe ce cube en petits cubes réguliers, et <b>on ne garde qu'un petit nombre de molécules par petit cube</b> : les autres sont écartées, si serrées soient-elles autour d'un bon score.<br><br><b>Pourquoi.</b> Garder « les mille meilleures » d'un criblage donne mille analogues du même squelette : le score récompense une famille, et la liste finale n'explore rien. Sur le schéma, cela revient à prendre tous les points d'un seul petit cube en laissant les autres vides. Le tri force la variété là où elle compte — ce qu'on peut formuler, doser et faire entrer dans une cellule.<br><br><b>Tu règles la largeur d'un petit cube</b>, pas ses bornes : « 50 g/mol », « 0,5 unité de logP », « 10 Å² ». Une largeur se dit en une fois, se comprend sans tableau, et découpe n'importe quelle chimiothèque de la même façon — là où une liste de bornes posée sur des fragments n'a plus de sens sur des composés entiers. Le bouton « Combien en reste-t-il ? » montre en même temps les repères de ton lot (minimum, quartiles, maximum) pour choisir ces largeurs en connaissance de cause.":
        'Every molecule has three numbers: its molecular weight, its logP and its TPSA. Those three numbers place it at a point of a three-dimensional space — the cube in the diagram. That cube is cut into regular small cubes, and <b>only a small number of molecules is kept per small cube</b>: the others are dropped, however tightly packed around a good score.<br><br><b>Why.</b> Keeping “the best thousand” of a screen gives a thousand analogues of the same scaffold: the score rewards one family, and the final list explores nothing. On the diagram, that amounts to taking every point of a single small cube and leaving the others empty. The sorting forces variety where it counts — what you can formulate, dose and get into a cell.<br><br><b>You set the width of a small cube</b>, not its bounds: “50 g/mol”, “0.5 logP unit”, “10 Å²”. A width is stated once, understood without a table, and cuts any library the same way — where a list of bounds placed on fragments no longer makes sense on whole compounds. The “How many compounds are left?” button shows the reference points of your batch (minimum, quartiles, maximum) at the same time, so you can choose those widths knowingly.',

    'Somme des charges formelles après application des règles de pKa par famille. Un acide carboxylique donne −1 au-dessus de pH 4,2 ; une amine aliphatique +1 au-dessous de pH 10.':
        'Sum of the formal charges after the pKa rules for each family are applied. A carboxylic acid gives −1 above pH 4.2; an aliphatic amine +1 below pH 10.',
    "Nombre de formes tautomères dénombrées par RDKit. La forme retenue est le tautomère canonique ; ce compte dit seulement combien d'autres existent — plus il est élevé, plus le choix de la forme compte pour le docking.":
        'Number of tautomeric forms enumerated by RDKit. The form kept is the canonical tautomer; this count only says how many others exist — the higher it is, the more the choice of form matters for docking.',
    'Score QED de Bickerton (2012) : combine huit descripteurs — masse, logP, polarité, donneurs, accepteurs, cycles aromatiques, rotables, alertes — en une note de 0 à 1 par une moyenne géométrique de fonctions de désirabilité ajustées sur des médicaments commercialisés. Une note élevée dit « ressemble à un médicament oral », pas « sera actif ».':
        "Bickerton's QED score (2012): combines eight descriptors — weight, logP, polarity, donors, acceptors, aromatic rings, rotatable bonds, alerts — into a 0-to-1 mark, as a geometric mean of desirability functions fitted on marketed drugs. A high mark says “looks like an oral drug”, not “will be active”.",
    "Équation ESOL de Delaney (2004), une régression publiée sur 2 874 composés : logS = 0,16 − 0,63·clogP − 0,0062·MW + 0,066·rotables − 0,74·(fraction d'atomes aromatiques). Quatre descripteurs, pas de modèle appris : estimation grossière, reproductible et vérifiable ligne à ligne.":
        "Delaney's ESOL equation (2004), a regression published on 2,874 compounds: logS = 0.16 − 0.63·clogP − 0.0062·MW + 0.066·rotatable − 0.74·(fraction of aromatic atoms). Four descriptors, no trained model: a rough estimate, reproducible and checkable line by line.",
    "logP corrigé de la charge nette au pH : une unité de log retirée par charge. C'est la correction la plus simple qui soit, et elle ne prétend à rien de plus — elle évite seulement de présenter le logP d'une forme neutre pour une molécule qui est ionisée au pH du test. Exige la brique « Protonation » en amont pour connaître la charge.":
        'logP corrected for the net charge at that pH: one log unit removed per charge. It is the simplest correction there is, and claims nothing more — it only avoids presenting the logP of a neutral form for a molecule that is ionised at the pH of the test. Needs the “Protonation” block upstream to know the charge.',
    "Proportion de carbones hybridés sp³ parmi tous les carbones (RDKit). Mesure le caractère « tridimensionnel » d'une molécule : une valeur basse signale un composé plat, souvent moins soluble et plus promiscue.":
        'Proportion of sp³-hybridised carbons among all carbons (RDKit). Measures how “three-dimensional” a molecule is: a low value flags a flat compound, often less soluble and more promiscuous.',
    'Réfractivité molaire de Crippen et Wildman (1999), somme de contributions atomiques. Approche le volume polarisable ; elle figure dans le filtre de Ghose, borné à 40–130.':
        'Molar refractivity of Crippen and Wildman (1999), a sum of atomic contributions. Approximates the polarisable volume; it appears in the Ghose filter, bounded to 40–130.',
    "Centres chiraux comptés par RDKit, attribués ou non. Un composé à plusieurs centres non attribués demandera une séparation ou une synthèse stéréosélective : c'est un coût réel, pas une propriété.":
        'Chiral centres counted by RDKit, assigned or not. A compound with several unassigned centres will need a separation or a stereoselective synthesis: that is a real cost, not a property.',
    "Règle de cinq (Lipinski, 1997) : MW ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. On compte les conditions enfreintes plutôt que de trancher, parce qu'une violation est tolérée en pratique et que la règle décrit l'absorption orale, pas l'activité.":
        'Rule of five (Lipinski, 1997): MW ≤ 500, logP ≤ 5, donors ≤ 5, acceptors ≤ 10. Breached conditions are counted rather than decided, because one violation is tolerated in practice and the rule describes oral absorption, not activity.',
    'Veber (2002) : rotables ≤ 10 et TPSA ≤ 140 Å². Deux descripteurs liés à la biodisponibilité orale chez le rat, mesurée sur 1 100 composés.':
        'Veber (2002): rotatable bonds ≤ 10 and TPSA ≤ 140 Å². Two descriptors tied to oral bioavailability in the rat, measured on 1,100 compounds.',
    'Ghose (1999) : 160 ≤ MW ≤ 480, −0,4 ≤ logP ≤ 5,6, 20 ≤ atomes lourds ≤ 70, 40 ≤ réfractivité ≤ 130. Un intervalle, et non un plafond : trop petit compte aussi.':
        'Ghose (1999): 160 ≤ MW ≤ 480, −0.4 ≤ logP ≤ 5.6, 20 ≤ heavy atoms ≤ 70, 40 ≤ refractivity ≤ 130. A range, not a ceiling: too small counts too.',
    "Egan (2000) : TPSA ≤ 131,6 Å² et −1 ≤ logP ≤ 5,88, deux bornes tirées d'un modèle de l'absorption intestinale passive.":
        'Egan (2000): TPSA ≤ 131.6 Å² and −1 ≤ logP ≤ 5.88, two bounds drawn from a model of passive intestinal absorption.',
    'Muegge (2001), sept conditions : 200 ≤ MW ≤ 600, −2 ≤ logP ≤ 5, TPSA ≤ 150 Å², cycles ≤ 7, donneurs ≤ 5, accepteurs ≤ 10, rotables ≤ 15.':
        'Muegge (2001), seven conditions: 200 ≤ MW ≤ 600, −2 ≤ logP ≤ 5, TPSA ≤ 150 Å², rings ≤ 7, donors ≤ 5, acceptors ≤ 10, rotatable bonds ≤ 15.',
    'Règle de trois (Congreve, 2003), pour les FRAGMENTS : MW ≤ 300, logP ≤ 3, donneurs ≤ 3, accepteurs ≤ 3, rotables ≤ 3. Sans objet si tu cribles des composés entiers.':
        'Rule of three (Congreve, 2003), for FRAGMENTS: MW ≤ 300, logP ≤ 3, donors ≤ 3, acceptors ≤ 3, rotatable bonds ≤ 3. Not applicable if you are screening whole compounds.',
    'Tête de série : 250 ≤ MW ≤ 350, logP ≤ 3,5, rotables ≤ 7. Plus serré que Lipinski, à dessein : un composé optimisé grossit, donc on part plus petit.':
        'Lead-likeness: 250 ≤ MW ≤ 350, logP ≤ 3.5, rotatable bonds ≤ 7. Tighter than Lipinski, deliberately: an optimised compound grows, so you start smaller.',
    "CE N'EST PAS UNE PRÉDICTION, c'est un seuil sur quatre descripteurs : TPSA ≤ 90 Å², MW ≤ 450, donneurs ≤ 3 et 1 ≤ logP ≤ 4. Ces bornes viennent des intervalles observés chez les médicaments du système nerveux central (Egan, Lanevskij et les travaux sur le CNS MPO). Elles décrivent une tendance de population : une molécule qui les respecte n'entrera pas forcément dans le cerveau, et le transport actif — notamment l'efflux par la P-glycoprotéine, que AUCUN de ces quatre nombres ne voit — suffit à exclure un composé par ailleurs conforme.":
        'THIS IS NOT A PREDICTION, it is a threshold on four descriptors: TPSA ≤ 90 Å², MW ≤ 450, donors ≤ 3 and 1 ≤ logP ≤ 4. These bounds come from the ranges observed among central-nervous-system drugs (Egan, Lanevskij, and the CNS MPO work). They describe a population tendency: a molecule that respects them will not necessarily enter the brain, and active transport — notably P-glycoprotein efflux, which NONE of these four numbers sees — is enough to rule out an otherwise compliant compound.',
    'Nombre de motifs reconnus par les catalogues choisis : BRENK (fonctions indésirables en tête de série), NIH (motifs réactifs ou perturbateurs de dosage), PAINS (Baell et Holloway, 2010 — composés qui ressortent actifs dans des essais sans rapport). Une alerte est un signalement à vérifier, pas une condamnation.':
        'Number of patterns recognised by the chosen catalogues: BRENK (functions unwanted in a lead), NIH (reactive or assay-interfering motifs), PAINS (Baell and Holloway, 2010 — compounds that come out active in unrelated assays). An alert is something to check, not a conviction.',
    'Plus forte similarité de Tanimoto aux références, sur empreinte circulaire de Morgan (rayon et taille réglables). 1 signifie empreintes identiques — pas forcément molécules identiques, deux structures pouvant partager tous leurs environnements.':
        'Highest Tanimoto similarity to the references, on a Morgan circular fingerprint (radius and size adjustable). 1 means identical fingerprints — not necessarily identical molecules, since two structures can share every environment.',
    '1 si AU MOINS UN conformère satisfait TOUTES les contraintes de distance à la fois. Les conformères sont engendrés par ETKDGv3 avec la graine indiquée, donc le résultat est reproductible ; en demander davantage rend le filtre plus permissif, pas plus juste.':
        '1 if AT LEAST ONE conformer satisfies ALL the distance constraints at once. Conformers are generated by ETKDGv3 with the given seed, so the result is reproducible; asking for more makes the filter more permissive, not more correct.',

    'glisser : déplacer · molette : zoom · Maj+glisser : tourner · Ctrl+glisser : basculer · Maj+molette : avancer la coupe · clic sur un point critique : le désigner':
        'drag: move · wheel: zoom · Shift+drag: rotate · Ctrl+drag: tilt · Shift+wheel: advance the slice · click a critical point: select it',

    'figure « %s » non produite : %s':
        'figure “%s” not produced: %s',
    'équilibrage NVT…':
        'NVT equilibration…',
    'équilibrage NPT…':
        'NPT equilibration…',
    'équilibrage NPT (%g ps)…':
        'NPT equilibration (%g ps)…',
    'référence TMS…':
        'TMS reference…',
    'états excités (TD-DFT)…':
        'excited states (TD-DFT)…',
    'écrans RMN (GIAO)…':
        'NMR shieldings (GIAO)…',
    'état neutre…':
        'neutral state…',
    'cation (N−1 électrons)…':
        'cation (N−1 electrons)…',
    'anion (N+1 électrons)…':
        'anion (N+1 electrons)…',
    'Potentiel électrostatique…':
        'Electrostatic potential…',
    "Recherche de l'état de transition…":
        'Searching for the transition state…',
    'Chemin de réaction (IRC)…':
        'Reaction path (IRC)…',
    'Scan à deux coordonnées…':
        'Two-coordinate scan…',
    "Optimiser d'abord (orbitales, Fukui, scan)":
        'Optimise first (orbitals, Fukui, scan)',
    'glisser : déplacer · molette : zoom · Maj+glisser : tourner · Ctrl':
        'drag: move · wheel: zoom · Shift+drag: rotate · Ctrl',
    "Ce code rejoue le docking à l'identique. L'onglet « Reproductibilité » explique chaque partie.":
        'This code replays the docking exactly. The “Reproducibility” tab explains every part.',
    'Projet enregistré : %s':
        'Project saved: %s',
    "<span style='color:rgb(30,150,60)'>■ vert : fiable</span> &nbsp; <span style='color:rgb(230,130,0)'>■ orange : moyen</span> &nbsp; <span style='color:rgb(130,130,130)'>■ gris : pas assez d'information</span> &nbsp;&nbsp; Méthode et limites : Info → Détails.":
        "<span style='color:rgb(30,150,60)'>■ green: reliable</span> &nbsp; <span style='color:rgb(230,130,0)'>■ orange: fair</span> &nbsp; <span style='color:rgb(130,130,130)'>■ grey: not enough information</span> &nbsp;&nbsp; Method and limits: Info → Details.",
    "Le déplacement d'un proton échangeable dépend du solvant, de la concentration et de la température : il n'existe pas de correction universelle. Donne la valeur <b>mesurée</b> pour un de ces protons, dans tes conditions, et Lilian en déduit le décalage à appliquer aux protons du même type.":
        'The shift of an exchangeable proton depends on the solvent, the concentration and the temperature: there is no universal correction. Give the <b>measured</b> value for one of these protons, under your conditions, and Lilian derives the offset to apply to protons of the same kind.',
    '<b>Points critiques</b> — contacts ligand–site en premier':
        '<b>Critical points</b> — ligand–site contacts first',
    "Un SMARTS décrit un <b>motif</b>, pas une molécule : les minuscules désignent un atome aromatique, <code>[OX2H]</code> un oxygène à deux liaisons portant un H, <code>[#7]</code> n'importe quel azote, <code>[r3]</code> un atome dans un cycle à trois.":
        'A SMARTS describes a <b>pattern</b>, not a molecule: lower case means an aromatic atom, <code>[OX2H]</code> an oxygen with two bonds carrying an H, <code>[#7]</code> any nitrogen, <code>[r3]</code> an atom in a three-membered ring.',
    "Coche une grandeur pour la calculer. Coche « filtrer » pour imposer une restriction : les bornes min et max apparaissent alors. Tout ce qui est coché s'écrit sur la brique.":
        'Tick a quantity to compute it. Tick “filter” to impose a restriction: the min and max bounds then appear. Everything ticked is written on the block.',
    'colonne « calculer » :':
        '“compute” column:',
    'colonne « filtrer » :':
        '“filter” column:',
    "Un fichier par étape. Chaque ligne donne l'<b>ID</b>, le SMILES, la <b>raison du retrait</b> et les valeurs calculées à cette étape.":
        'One file per step. Each line gives the <b>ID</b>, the SMILES, the <b>reason for removal</b> and the values computed at that step.',

    'CSV entier':
        'Full CSV',
    'CSV entier — toutes les molécules':
        'Full CSV — every molecule',
    "Toutes les molécules, retirées comprises ; les propriétés manquent là où le calcul n'a pas été fait": "Every molecule, dropped ones included; properties are missing where the calculation was not done",

    '%d/5\n%d briques':
        '%d/5\n%d blocks',

    'Masse molaire':
        'Molecular weight',

    '%s–%s : caractéristique absente':
        '%s–%s: feature absent',
    '%s : pH à %.1f unité du pKa, les deux formes coexistent':
        '%s: pH within %.1f unit of the pKa, both forms coexist',
    "règle inapplicable, forme d'entrée conservée":
        'rule not applicable, input form kept',
    'aucun conformère engendré':
        'no conformer generated',
    'aucune contrainte':
        'no constraint',
    'aucun conformère ne satisfait les distances':
        'no conformer satisfies the distances',
    'SMILES illisible':
        'unreadable SMILES',

    'États de protonation et tautomère au pH':
        'Protonation and tautomer states at a given pH',
    'Protonation':
        'Protonation',
    'forme majoritaire au pH':
        'major form at that pH',
    'pH':
        'pH',
    'Prendre aussi le tautomère canonique':
        'Also take the canonical tautomer',
    'Utiliser cette forme pour la suite de la chaîne':
        'Use this form for the rest of the chain',
    'décoché, la forme au pH est seulement notée dans une colonne':
        'unchecked, the form at that pH is only recorded in a column',
    'Charge nette au pH':
        'Net charge at that pH',
    'Tautomères dénombrés':
        'Tautomers enumerated',
    'Descripteurs et règles ADMET':
        'ADMET descriptors and rules',
    'ADMET':
        'ADMET',
    'devenir : règles publiées':
        'fate: published rules',
    'pH pour le logD':
        'pH for logD',
    "Catalogues d'alertes":
        'Alert catalogues',
    'QED (attrait pharmaceutique, 0–1)':
        'QED (drug-likeness, 0–1)',
    'log S estimé (ESOL)':
        'estimated log S (ESOL)',
    'logD au pH':
        'logD at that pH',
    'Fraction de carbones sp³':
        'Fraction of sp³ carbons',
    'Réfractivité molaire':
        'Molar refractivity',
    'Centres stéréogènes': "Stereogenic centres",
    'Violations de Lipinski':
        'Lipinski violations',
    'Violations de Veber':
        'Veber violations',
    'Violations de Ghose':
        'Ghose violations',
    "Violations d'Egan":
        'Egan violations',
    'Violations de Muegge':
        'Muegge violations',
    'Violations de la règle de trois':
        'Rule-of-three violations',
    'Violations de « lead-likeness »':
        'Lead-likeness violations',
    'Franchit probablement la barrière hémato-encéphalique':
        'Likely to cross the blood–brain barrier',
    'Alertes structurales':
        'Structural alerts',
    'Similarité de Tanimoto à une référence':
        'Tanimoto similarity to a reference',
    'Similarité':
        'Similarity',
    "proche d'une référence":
        'close to a reference',
    'Références (SMILES séparés par « ; »)':
        'References (SMILES separated by “;”)',
    'chaque référence peut être écrite « nom=SMILES » pour être nommée dans le résultat':
        'each reference can be written “name=SMILES” to be named in the result',
    '…ou fichier CSV de références (ID, SMILES)':
        '…or a CSV file of references (ID, SMILES)',
    'Rayon de Morgan':
        'Morgan radius',
    "Taille de l'empreinte":
        'Fingerprint size',
    'Similarité maximale':
        'Highest similarity',
    'Tri par diversité physico-chimique':
        'Physicochemical diversity binning',
    'Diversité':
        'Diversity',
    "répartit dans l'espace chimique":
        'spreads across chemical space',
    'Bornes de masse molaire (Å séparées par « ; »)':
        'Molecular-weight bounds (separated by “;”)',
    'Bornes de logP':
        'logP bounds',
    'Bornes de TPSA (Å²)':
        'TPSA bounds (Å²)',
    'Molécules gardées par case':
        'Molecules kept per bin',
    "Choisir les meilleures d'après":
        'Pick the best by',
    'laissé vide, le choix dans une case est tiré au sort avec une graine fixe, donc reproductible':
        'left empty, the pick inside a bin is drawn with a fixed seed, so it is reproducible',
    'Une valeur plus GRANDE est meilleure':
        'A LARGER value is better',
    'Graine du tirage':
        'Draw seed',
    'Case de masse molaire':
        'Molecular-weight bin',
    'Case de logP':
        'logP bin',
    'Case de TPSA':
        'TPSA bin',
    'Filtre pharmacophorique (distances 3D)':
        'Pharmacophore filter (3D distances)',
    'Pharmacophore':
        'Pharmacophore',
    'exige une géométrie':
        'requires a geometry',
    'Contraintes (A-B:dmin-dmax, séparées par « ; »)':
        'Constraints (A-B:dmin-dmax, separated by “;”)',
    'familles : Aromatic, Donor, Acceptor, Hydrophobe, PosIonizable, NegIonizable':
        'families: Aromatic, Donor, Acceptor, Hydrophobe, PosIonizable, NegIonizable',
    'Conformères essayés':
        'Conformers tried',
    'Graine':
        'Seed',
    'Écarter celles qui ne satisfont pas':
        'Drop those that do not satisfy it',
    'Satisfait le pharmacophore':
        'Satisfies the pharmacophore',
    'Combien en reste-t-il ?':
        'How many compounds are left?',
    "Fait tourner la chaîne jusqu'à cette brique incluse, sur un échantillon, et dit combien de molécules survivent.":
        'Runs the chain up to and including this block, on a sample, and says how many molecules survive.',
    'La chaîne doit commencer par une entrée CSV.':
        'The chain must start with a CSV input.',
    "Indique d'abord le fichier CSV d'entrée.":
        'Point to the input CSV file first.',
    "Le comptage n'a pas abouti : %s":
        'The count did not complete: %s',
    'Compter coûtera le prix du calcul':
        'Counting will cost what the calculation costs',
    'Compter quand même':
        'Count anyway',
    'Annuler':
        'Cancel',
    'Étape':
        'Step',
    'Entrées': "Inputs",
    'Restantes':
        'Left',
    "%d molécule(s) sur %d survivent à l'échantillon — %.1f %%":
        '%d of %d molecules survive the sample — %.1f %%',
    'Repères de ta chimiothèque, pour poser les bornes':
        'Reference points of your library, to help you place the bounds',
    'Grandeur':
        'Quantity',
    'médiane':
        'median',
    "Échantillon traité dans un dossier temporaire ; ton criblage n'a pas été lancé.":
        'The sample was processed in a temporary folder; your screening was not started.',
    'Fermer':
        'Close',
    'diversité : %d case(s) occupée(s), %d molécule(s) gardée(s) sur %d':
        'diversity: %d bin(s) occupied, %d molecule(s) kept out of %d',
    'similarité : aucune référence lisible, le bloc est sans effet':
        'similarity: no readable reference, this block does nothing',
    'diversité : la case (%s, %s, %s) était déjà pleine':
        'diversity: bin (%s, %s, %s) was already full',
    'pharmacophore : %s':
        'pharmacophore: %s',
    'non satisfait':
        'not satisfied',
    "Met chaque molécule sous la forme qu'elle a VRAIMENT au pH choisi : acides déprotonés, bases protonées, et tautomère canonique. C'est la forme qui est ensuite dockée et décrite. Les pKa sont tabulés par famille chimique — un acide carboxylique, une amine aliphatique, un imidazole — et non calculés : la question posée est binaire (à ce pH, ce groupe est-il chargé ?) et la réponse ne change pas dans l'incertitude, sauf tout près du pKa, où la molécule est signalée plutôt que tranchée.":
        'Puts each molecule into the form it REALLY has at the chosen pH: acids deprotonated, bases protonated, and the canonical tautomer. That is the form that is then docked and described. The pKa values are tabulated by chemical family — a carboxylic acid, an aliphatic amine, an imidazole — and not computed: the question asked is binary (at this pH, is this group charged?) and the answer does not change within the uncertainty, except very close to the pKa, where the molecule is flagged rather than decided.',
    "Descripteurs et <b>règles publiées</b>, chacune citable : Lipinski, Veber, Ghose, Egan, Muegge, règle de trois, « lead-likeness », QED, solubilité estimée par l'équation ESOL de Delaney, logD au pH, et les catalogues d'alertes structurales BRENK, NIH et PAINS. <b>Ce ne sont pas des prédictions au sens des modèles appris.</b> Une règle dit pourquoi elle écarte ; un modèle entraîné sur une autre chimie que la vôtre se trompe sans le dire. Coche « filtrer » sur une grandeur pour en faire une condition.":
        "Descriptors and <b>published rules</b>, each citable: Lipinski, Veber, Ghose, Egan, Muegge, rule of three, lead-likeness, QED, solubility estimated by Delaney's ESOL equation, logD at the chosen pH, and the BRENK, NIH and PAINS structural-alert catalogues. <b>These are not predictions in the sense of trained models.</b> A rule says why it rejects; a model trained on a chemistry other than yours is wrong without saying so. Tick “filter” on a quantity to turn it into a condition.",
    "Compare chaque molécule à une ou plusieurs références, par empreinte circulaire de Morgan. La valeur gardée est la <b>plus forte</b> similarité, et la référence qui la porte est notée. Sert dans les deux sens : garder ce qui ressemble à un composé actif connu (borne minimale), ou au contraire écarter les analogues trop proches de ce qu'on a déjà (borne maximale).":
        'Compares each molecule with one or more references, by Morgan circular fingerprint. The value kept is the <b>highest</b> similarity, and the reference carrying it is recorded. Useful both ways: keep what resembles a known active (lower bound), or drop analogues too close to what you already have (upper bound).',
    "Découpe l'espace (masse molaire, logP, TPSA) en cases et ne garde qu'un petit nombre de molécules par case. <b>Pourquoi :</b> garder « les mille meilleures » d'un criblage donne mille analogues du même squelette — le score récompense une famille, et la liste n'explore rien. Les bornes sont fixes et réglables, et le bouton « Combien en reste-t-il ? » affiche en même temps les repères de ta chimiothèque (minimum, quartiles, maximum) pour que tu saches où les poser.":
        'Cuts the space (molecular weight, logP, TPSA) into bins and keeps only a small number of molecules per bin. <b>Why:</b> keeping “the best thousand” of a screen gives a thousand analogues of the same scaffold — the score rewards one family, and the list explores nothing. The bounds are fixed and adjustable, and the “How many compounds are left?” button shows the reference points of your library (minimum, quartiles, maximum) at the same time, so you know where to place them.',
    "Exige des caractéristiques — cycle aromatique, donneur, accepteur, hydrophobe, chargé positivement ou négativement — <b>et des distances entre elles</b>. Exemple : « Aromatic–Acceptor entre 4 et 7 Å ». Les contraintes sont vérifiées sur un <b>même</b> conformère : exiger deux distances mesurées sur deux formes différentes n'aurait aucun sens, puisque la molécule ne peut pas adopter les deux à la fois. Une molécule passe dès qu'un conformère satisfait tout.":
        'Requires features — aromatic ring, donor, acceptor, hydrophobe, positively or negatively charged — <b>and distances between them</b>. For example: “Aromatic–Acceptor between 4 and 7 Å”. The constraints are checked on a <b>single</b> conformer: requiring two distances measured on two different forms would mean nothing, since the molecule cannot adopt both at once. A molecule passes as soon as one conformer satisfies everything.',
    'quelques millisecondes par molécule':
        'a few milliseconds per molecule',
    'instantané — le tri porte sur le lot entier, pas molécule par molécule':
        'instant — the sorting is over the whole batch, not molecule by molecule',
    'dixièmes de seconde par molécule : il faut engendrer des conformères':
        'tenths of a second per molecule: conformers have to be generated',

    "Les messages du calcul s'afficheront ici.":
        "The calculation's messages will appear here.",
    'Lancement de la bande élastique…':
        'Starting the elastic band…',

    'Un calcul occupe déjà la place':
        'A calculation already has the floor',
    "« %s » n'a pas été lancé : « %s » est encore en cours.":
        '“%s” was not started: “%s” is still running.',
    'Un seul calcul à la fois. Attends la fin, ou arrête celui qui tourne pour lancer celui-ci.':
        'One calculation at a time. Wait for it to finish, or stop the running one to start this.',
    'Arrêter le calcul en cours':
        'Stop the running calculation',
    'un calcul':
        'a calculation',
    'Bande élastique':
        'Elastic band',
    "La bande ne peut pas partir pour l'instant.":
        'The band cannot start yet.',


    'Couple bleu (Å)':
        'Blue pair (Å)',
    'Couple rouge (Å)':
        'Red pair (Å)',
    'Énergie (kcal/mol)':
        'Energy (kcal/mol)',

    'images %d à %d sur %d — grossi ×%.1f, double-clic pour tout voir':
        'images %d to %d of %d — zoomed ×%.1f, double-click to see all',

    "Surface d'énergie : les deux distances balayent toute leur grille.":
        'Energy surface: both distances sweep their whole grid.',

    '(les atomes de la structure finale ont été renumérotés pour correspondre à ceux de la structure initiale)':
        '(the atoms of the final structure were renumbered to match those of the initial structure)',
    "Les atomes ne sont pas dans le même ordre : le n° %d est %s d'un côté et %s de l'autre, et l'appariement automatique n'a pas abouti. Vérifie que les deux structures décrivent bien la même molécule.":
        'The atoms are not in the same order: no. %d is %s on one side and %s on the other, and automatic matching did not succeed. Check that both structures describe the same molecule.',

    '%d atome(s) copié(s).': '%d atom(s) copied.',
    '%d atome(s) collé(s).': '%d atom(s) pasted.',
    'Rien à coller.': 'Nothing to paste.',

    'Un seul graphe':
        'Single graph',
    'Met les deux séries bout à bout dans un seul graphe. Une bande de couleur indique la liaison balayée.':
        'Puts the two series end to end in a single graph. A coloured band shows which bond is being scanned.',

    "images, dans l'ordre du calcul": 'images, in calculation order',

    'conformère %d': 'conformer %d',
    'minimum': 'minimum',

    'Transparence :': 'Transparency:',
    'Transparence': 'Transparency',

    '%d optimisations sous contrainte.':
        '%d constrained optimisations.',
    "%d × %d = <b>%d</b> optimisations : le coût d'une grille est le PRODUIT des deux séries.":
        '%d × %d = <b>%d</b> optimisations: the cost of a grid is the PRODUCT of the two series.',
    '%d + %d = <b>%d</b> optimisations : la SOMME des deux séries, et non leur produit.':
        '%d + %d = <b>%d</b> optimisations: the SUM of the two series, not their product.',
    "Au-delà d'une centaine d'images, prends un niveau semi-empirique : chaque image est une optimisation complète.":
        'Beyond about a hundred images, choose a semi-empirical level: each image is a full optimisation.',

    'Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas une barrière de référence.':
        'Reminder: a GFN2 saddle gives the TOPOLOGY of the path — which saddle links which minima — not a reference barrier.',
    'Environnement':
        'Environment',
    "Tout ce qu'il faut pour la dynamique est présent.\nDétail dans le journal du moteur.":
        'Everything needed for the dynamics is present.\nDetails in the engine log.',
    '%s %s%s — %d atome(s)%s':
        '%s %s%s — %d atom(s)%s',

    '×4 ralenti': '4x slower',
    '×2 ralenti': '2x slower',
    'normal': 'normal',
    '×2 rapide': '2x faster',
    '×4 rapide': '4x faster',
    "Vitesse de l'animation. N'influence que l'affichage.": 'Animation speed. Affects display only.',

    '%.2f Å est très en deçà de la liaison %s–%s habituelle (%.2f Å) : attends-toi à des énergies de plusieurs milliers de kcal/mol, ou à une contrainte qui cède et une distance obtenue différente.':
        '%.2f Å is far below the usual %s–%s bond (%.2f Å): expect energies of several thousand kcal/mol, or a restraint that gives way and an obtained distance that differs.',
    '%.2f Å est très au-delà de la liaison %s–%s habituelle (%.2f Å) : les deux fragments seront dissociés sur une bonne partie du profil.':
        '%.2f Å is far beyond the usual %s–%s bond (%.2f Å): the two fragments will be dissociated over much of the profile.',

    'Click the TWO atoms whose distance you want to scan, in the 3D view.':
        'Click the TWO atoms whose distance you want to scan, in the 3D view.',
    'ns skipped':
        'ns skipped',
    'Drop the beginning of the trajectory from the averages and the curves. Nothing is recomputed: the frames are already here.':
        'Drop the beginning of the trajectory from the averages and the curves. Nothing is recomputed: the frames are already here.',
    '%d frames kept · max %.2f':
        '%d frames kept · max %.2f',

    'Structures biologiques':
        'Biological structures',
    'Carbones :':
        'Carbons:',
    'Insaturations :':
        'Unsaturations:',
    'Squelette :':
        'Backbone:',
    'ADN (A, T, G, C)':
        'DNA (A, T, G, C)',
    'ARN (A, U, G, C)':
        'RNA (A, U, G, C)',
    'ADN':
        'DNA',
    'ARN':
        'RNA',
    '–CH₂–O–PO₃H₂ (6-phosphate)':
        '–CH₂–O–PO₃H₂ (6-phosphate)',
    '–CH₂–O–SO₃H (6-sulfate)':
        '–CH₂–O–SO₃H (6-sulfate)',
    '–COOH (acide uronique)':
        '–COOH (uronic acid)',
    'Insaturations espacées de 3 carbones (acides gras naturels)':
        'Unsaturations spaced by 3 carbons (natural fatty acids)',
    "Configurer une séquence d'ADN ou d'ARN":
        'Set up a DNA or RNA sequence',
    'Configurer un sucre':
        'Set up a sugar',

    "Code de calcul invalide (il doit commencer par LIL1,MOTEUR,NIVEAU,TÂCHE)":
        "Invalid calculation code (it must start with LIL1,ENGINE,LEVEL,TASK)",

    'Build Mat & Meth from a code':
        'Build Mat & Meth from a code',
    'Rédige le paragraphe « Materials and Methods » du calcul que ce code décrit, avec ses références, prêt à coller dans un manuscrit.':
        'Writes the Materials and Methods paragraph for the calculation this code describes, with its references, ready to paste into a manuscript.',
    "Le paragraphe « Materials and Methods » s'écrira ici.":
        'The Materials and Methods paragraph will be written here.',
    'Copier le paragraphe':
        'Copy the paragraph',
    "Colle d'abord un code de calcul.":
        'Paste a calculation code first.',
    'Code illisible : %s':
        'Unreadable code: %s',
    "Paragraphe écrit d'après le code seul : relis les points à compléter à la main, en bas.":
        'Written from the code alone: read the points to complete by hand, at the bottom.',
    'Paragraphe copié.':
        'Paragraph copied.',
    'le nom ou la structure de départ du système étudié':
        'the name or starting structure of the system studied',
    'la version exacte des programmes employés, si elle doit être citée':
        'the exact version of the programs used, if it must be cited',
    "le critère de convergence retenu, s'il s'écarte du réglage par défaut":
        'the convergence criterion used, if it differs from the default',
    'la température et la pression des corrections thermochimiques':
        'the temperature and pressure of the thermochemical corrections',
    "l'origine de la structure réceptrice (code PDB, résolution, traitement)":
        'the origin of the receptor structure (PDB code, resolution, preparation)',
    'la durée totale simulée et le nombre de répétitions indépendantes':
        'the total simulated time and the number of independent replicates',
    'TO BE COMPLETED BY HAND (a calculation code does not carry these):':
        'TO BE COMPLETED BY HAND (a calculation code does not carry these):',

    "Carte ESP : grilles illisibles (%s)": "ESP map: grids could not be read (%s)",

    "indisponible en semi-empirique": "not available with a semi-empirical method",

    'Texte…':
        'Text…',
    'Texte':
        'Text',
    'Classique (CPK/Jmol)':
        'Classic (CPK/Jmol)',
    'Fond clair (impression)':
        'Light background (printing)',
    'Carbone clair':
        'Light carbon',
    'Monochrome (gris)':
        'Monochrome (grey)',
    'Fort contraste':
        'High contrast',
    'Fil':
        'Wireframe',
    'Mat & Meth':
        'Mat & Meth',
    'noyaux':
        'cores',
    'Fonction':
        'Function',
    'f⁰ radicalaire':
        'f⁰ radical',
    'Isovaleur':
        'Isovalue',
    'Isovaleur ρ':
        'Isovalue ρ',
    'Rouge–blanc–bleu (standard)':
        'Red–white–blue (standard)',
    'Rouge–jaune–vert–bleu':
        'Red–yellow–green–blue',
    'Chaud (noir→jaune)':
        'Hot (black→yellow)',
    'Bandes':
        'Bands',
    'Borne ±':
        'Bound ±',
    'Lobes f⁻ (vert) / f⁺ (orange)':
        'Lobes f⁻ (green) / f⁺ (orange)',
    'Finesse :':
        'Fineness:',
    'surface normale':
        'standard surface',
    "Garder l'eau cristallographique":
        'Keep crystallographic water',
    "Vina (poids d'origine)":
        'Vina (original weights)',
    'Sel':
        'Salt',
    'Contraintes':
        'Restraints',
    'Plateforme':
        'Platform',
    'Fils (CPU)':
        'Threads (CPU)',
    'Enregistrement':
        'Recording',

    'Outils':
        'Tools',
    'Verrouiller':
        'Lock',
    'Shaping : la molécule suit quand on déplace un atome (vert = actif)':
        'Shaping: the molecule follows when an atom is moved (green = on)',

    'Bande élastique (NEB) — structure initiale et finale…':
        'Elastic band (NEB) - initial and final structure…',
    'Bande élastique (NEB)':
        'Elastic band (NEB)',

    'Rendu par le processeur (choix forcé). Le diagnostic complet est dans Réglages.':
        'Rendered by the processor (forced choice). The full diagnostic is in Settings.',

    'Gomme':
        'Eraser',
    'Pinceau : dessin libre':
        'Brush: free drawing',
    'Nettoyer : redessiner proprement (RDKit)':
        'Clean up: redraw neatly (RDKit)',
    'Sans titre':
        'Untitled',
    'logP (Crippen) %.2f   ·   MR %.1f   ·   TPSA %.1f Å²':
        'logP (Crippen) %.2f   ·   MR %.1f   ·   TPSA %.1f A2',
    'M %.2f   ·   HBD %d   ·   HBA %d   ·   liaisons rotatives %d':
        'M %.2f   ·   HBD %d   ·   HBA %d   ·   rotatable bonds %d',
    'SMILES : ':
        'SMILES: ',
    'RDKit indisponible ou structure invalide : ':
        'RDKit unavailable or invalid structure: ',
    'amine libre (H₂N–)':
        'free amine (H₂N–)',
    'N-acétylée (Ac–)':
        'N-acetylated (Ac–)',
    'acide libre (–COOH)':
        'free acid (–COOH)',
    'amide (–CONH₂)':
        'amide (–CONH₂)',
    'ester méthylique (–COOCH₃)':
        'methyl ester (–COOCH₃)',
    'Extrémité N :':
        'N terminus:',
    'Extrémité C :':
        'C terminus:',

    'Valence inhabituelle':
        'Unusual valence',
    'une liaison':
        'one bond',
    'deux liaisons':
        'two bonds',
    'trois liaisons':
        'three bonds',
    'quatre liaisons':
        'four bonds',
    'cinq liaisons':
        'five bonds',
    'six liaisons':
        'six bonds',
    'sept liaisons':
        'seven bonds',
    '%d liaisons':
        '%d bonds',
    'neutre':
        'neutral',
    'chargé %+d':
        'charged %+d',
    "%s : %s %s en porte %s (%d d'ordinaire)":
        '%s: %s %s carries %s (%d usually)',
    '• … et %d autre(s)': "• … and %d more",
    "Ce n'est pas une erreur : c'est peut-être voulu — une forme limite, un intermédiaire, ou des charges qu'il reste à noter. Rien n'est modifié ni interdit.":
        'This is not an error: it may well be deliberate - a resonance form, an intermediate, or charges still to be written in. Nothing is changed and nothing is forbidden.',
    'À savoir : exporté en SMILES, un tel atome peut être relu autrement par un autre logiciel. Un azote neutre à quatre liaisons, par exemple, se relit souvent comme un azote portant un hydrogène.':
        'Worth knowing: exported as SMILES, such an atom may be read back differently by another program. A neutral nitrogen with four bonds, for instance, is often read back as a nitrogen carrying a hydrogen.',

    " — deux étapes, la seconde commence à l'image %d":
        " - two legs, the second one starts at image %d",
    "Bleu": "Blue",
    "Rouge": "Red",

    "Renommer le résultat": "Rename the result",
    "Nom (la date et l'heure restent ajoutées) :": "Name (the date and time are still appended):",

    'vide':
        'empty',
    'Reprendre le dessin':
        'Take the drawing',
    'Copie ici la molécule actuellement dessinée en 2D.':
        'Copies the molecule currently drawn in 2D here.',
    'Fichier…':
        'File…',
    'Structure':
        'Structure',
    'Structures (*.xyz *.sdf *.mol *.pdb);;Tous (*)':
        'Structures (*.xyz *.sdf *.mol *.pdb);;All (*)',
    '%d atomes (%s)%s':
        '%d atoms (%s)%s',
    'repris du dessin':
        'taken from the drawing',
    "Rien n'est dessiné pour l'instant.":
        'Nothing is drawn yet.',
    'NEB-CI (image grimpante)':
        'NEB-CI (climbing image)',
    'NEB (bande simple)':
        'NEB (plain band)',
    "L'image grimpante abandonne le ressort au sommet et remonte jusqu'au col : elle rend une géométrie utilisable comme départ d'une recherche d'état de transition. Sans elle, le col tombe entre deux images.":
        'The climbing image drops the spring at the top and climbs to the saddle point: it returns a geometry you can use as the starting point of a transition-state search. Without it, the saddle point falls between two images.',
    'Méthode':
        'Method',
    'Niveau de théorie':
        'Level of theory',
    'Structure initiale':
        'Initial structure',
    'Structure finale':
        'Final structure',
    'Réglages de la bande':
        'Band settings',
    "Nombre d'images le long du chemin, extrémités comprises. Chaque cycle coûte un gradient par image.":
        'Number of images along the path, endpoints included. Each cycle costs one gradient per image.',
    "Nombre maximal de cycles d'optimisation de la bande.":
        'Largest number of band optimisation cycles.',
    'Raideur du ressort qui garde les images réparties le long du chemin. Trop faible, elles glissent vers les minima ; trop forte, elles coupent le virage au sommet.':
        'Stiffness of the spring that keeps the images spread along the path. Too soft and they slide into the minima; too stiff and they cut the corner at the top.',
    'Images':
        'Images',
    'Cycles maximum':
        'Maximum cycles',
    'Ressort (kcal/mol/Å²)':
        'Spring (kcal/mol/A2)',
    'Lancer la bande élastique':
        'Run the elastic band',
    'Chemin obtenu':
        'Path obtained',
    'Remplis les deux extrémités : la bande relie une structure initiale à une structure finale.':
        'Fill in both ends: the band links an initial structure to a final one.',
    "Les deux structures n'ont pas le même nombre d'atomes (%d et %d) : la bande interpole atome par atome.":
        'The two structures do not have the same number of atoms (%d and %d): the band interpolates atom by atom.',
    "Les atomes ne sont pas dans le même ordre : le n° %d est %s d'un côté et %s de l'autre. Reprends la structure finale à partir de l'initiale, en la déformant, plutôt que de la redessiner.":
        'The atoms are not in the same order: number %d is %s on one side and %s on the other. Build the final structure from the initial one by deforming it, rather than drawing it again.',
    "Les deux structures sont identiques : il n'y a aucun chemin à chercher.":
        'The two structures are identical: there is no path to look for.',
    'Prêt : %d images, soit %d gradients par cycle.':
        'Ready: %d images, that is %d gradients per cycle.',
    'initiale':
        'initial',
    'finale':
        'final',
    'Genre de calcul':
        'Kind of calculation',
    'Calcul':
        'Calculation',
    'RMN':
        'NMR',
    'Énergie, optimisation, fréquences, orbitales — tout ce qui porte sur UNE géométrie.':
        'Energy, optimisation, frequencies, orbitals - everything that bears on ONE geometry.',
    'Déplacements chimiques calculés sur la géométrie courante.':
        'Chemical shifts computed on the current geometry.',
    "Énergie le long d'une ou deux distances qu'on impose.":
        'Energy along one or two distances that you impose.',
    'Chemin de moindre énergie entre DEUX géométries, et le col qui les sépare.':
        'Minimum-energy path between TWO geometries, and the saddle point that separates them.',

    " — reste ≈ %s": " - remaining ~%s",
    "%.0f s": "%.0f s",
    "%.0f min": "%.0f min",
    "%d/%d — %.0f %%%s": "%d/%d - %.0f %%%s",

    "là où la branche bleue s'arrête": "where the blue leg stops",
    "Couple BLEU": "BLUE pair",
    "Couple ROUGE": "RED pair",

    "Seconde branche : de %.3f Å (où la première s'est arrêtée) à %.3f Å":
        "Second leg: from %.3f A (where the first one stopped) to %.3f A",

    "Bande élastique : %s : %s": "Elastic band: %s: %s",
    "Bande élastique : ": "Elastic band: ",
    "IRC : %s : %s": "IRC: %s: %s",
    "IRC : ": "IRC: ",
    "IRC : le chemin ne porte aucune énergie": "IRC: the path carries no energy",

    # ---- chemins de réaction : NEB et IRC (lot 70) ----
    "Chemin de moindre énergie entre deux minima":
        "Minimum-energy path between two minima",
    "Part du réactif ET du produit, et cherche le chemin de moindre énergie qui les relie — donc le col entre eux. C'est l'outil à employer quand on connaît les deux bouts et qu'on cherche ce qu'il y a au milieu : il donne un col APPROCHÉ, à resserrer ensuite par OptTS. Le produit se choisit dans un fichier au moment du lancement. Chaque cycle coûte un gradient par image, ce que GFN2 rend abordable.":
        "Starts from BOTH the reactant and the product and looks for the minimum-energy path between them, hence the saddle between them. Use it when you know both ends and want what lies in between: it gives an APPROXIMATE saddle, to be tightened afterwards with OptTS. The product is picked from a file when you launch. Each cycle costs one gradient per image, which GFN2 makes affordable.",
    "Chemin de réaction intrinsèque":
        "Intrinsic reaction coordinate",
    "Part d'un col déjà trouvé et descend des DEUX côtés, pour voir à quels minima il mène. C'est la vérification qui compte : une fréquence imaginaire dit qu'on est sur un col, l'IRC dit sur le col de quelle réaction. La géométrie affichée doit donc être celle d'un état de transition. La hessienne de départ coûte 6N gradients.":
        "Starts from a saddle you already have and goes down BOTH sides, to see which minima it leads to. This is the check that matters: an imaginary frequency says you are on a saddle, the IRC says on the saddle of which reaction. The geometry on screen must therefore be a transition state. The initial Hessian costs 6N gradients.",
    "Géométrie du produit (fin de la réaction)":
        "Product geometry (end of the reaction)",
    "Molécules (*.xyz *.mol *.sdf *.pdb)":
        "Molecules (*.xyz *.mol *.sdf *.pdb)",
    "Le produit n'a pas pu être lu :\n%s":
        "The product could not be read:\n%s",
    "Le produit a %d atomes, le réactif %d : une bande élastique relie deux états du MÊME système, dans le même ordre d'atomes.":
        "The product has %d atoms, the reactant %d: an elastic band connects two states of the SAME system, with the atoms in the same order.",
    "Bande élastique : chemin de moindre énergie…":
        "Elastic band: minimum-energy path…",
    "Chemin de réaction intrinsèque (IRC)…":
        "Intrinsic reaction coordinate (IRC)…",
    "NEB : %d images, %d cycles au plus — chaque cycle coûte %d gradients": "NEB: %d images, at most %d cycles — each cycle costs %d gradients",
    "NEB : %d cycle(s) d'optimisation":
        "NEB: %d optimisation cycle(s)",
    "chemin de %d images, sommet à l'image %d":
        "path of %d images, highest point at image %d",
    "chemin de %d images":
        "path of %d images",
    "la bande n'a produit aucune image":
        "the band produced no image",
    "Le sommet de la bande est l'image %d : c'est le col approché.":
        "The highest point of the band is image %d: that is the approximate saddle.",
    "Le col est à l'image %d ; les deux bouts sont les minima qu'il relie.":
        "The saddle is at image %d; the two ends are the minima it connects.",
    "Rappel : la bande donne un col APPROCHÉ. Passe-le en OptTS pour le resserrer, puis vérifie-le par ses fréquences.":
        "Reminder: the band gives an APPROXIMATE saddle. Run it through OptTS to tighten it, then check it with its frequencies.",
    "le réactif et le produit n'ont pas le même nombre d'atomes : %d et %d":
        "the reactant and the product do not have the same number of atoms: %d and %d",

    # ---- exports du scan (lot 70) ----
    "Enregistrer la trajectoire (.xyz)": "Save the trajectory (.xyz)",
    "Les géométries de toutes les images à la suite, au format XYZ multi-images : "
    "la ligne de commentaire de chaque image porte la distance et l'énergie relative.":
        "The geometries of every frame one after another, as a multi-frame XYZ file: each frame's "
        "comment line carries the distance and the relative energy.",
    "Trajectoire du scan": "Scan trajectory",
    "Trajectoire XYZ (*.xyz)": "XYZ trajectory (*.xyz)",
    "Lance d'abord un scan.": "Run a scan first.",
    "Trajectoire du scan écrite : %s (%d images)": "Scan trajectory written: %s (%d frames)",
    "La molécule affichée ne correspond plus au scan (%d atomes contre %d) : "
    "rouvre le résultat du scan avant d'enregistrer sa trajectoire.":
        "The molecule on screen no longer matches the scan (%d atoms against %d): reopen the scan "
        "result before saving its trajectory.",
    "Le fichier n'a pas pu être écrit :\n%s": "The file could not be written:\n%s",

    # ---- onglets du panneau de calcul (lot 70) ----
    "Résultats": "Results",
    "Orbitales": "Orbitals",
    "Charges / Fukui": "Charges / Fukui",
    "Fukui 3D": "Fukui 3D",
    "Scan": "Scan",
    "Dessine d'abord une molécule, puis reviens sur cet onglet.":
        "Draw a molecule first, then come back to this tab.",

    "Le dessin enregistré n'a pas pu être relu : %s":
        "The saved drawing could not be read back: %s",

    # ---- libellés d'un intervalle (lot 69) ----
    "De": "From",
    "À": "To",

    # ---- bouton d'une étape de dynamique (lot 69) ----
    #
    # « ▶ Lancer » était traduit, « ↻ Relancer » non : le glyphe fait partie du texte posé sur le
    # bouton, si bien que les deux états demandent chacun leur entrée.
    "↻ Relancer": "↻ Re-run",
    "Relancer": "Re-run",

    # ---- derniers gabarits réécrits (lot 69) ----
    "Session « %s » : les molécules et les résultats sont propres à cette session.":
        "Session “%s”: the molecules and results belong to this session.",
    "%s : %.1f°":
        "%s: %.1f°",
    "%s : %.1f° (dièdre)":
        "%s: %.1f° (dihedral)",
    "fonction de score %s standard (telle que smina la fournit)":
        "standard %s scoring function (exactly as smina provides it)",
    " ⚠ L'empreinte du xyz (%s) diffère de celle du code (%s) : géométrie de départ différente.":
        " ⚠ The xyz fingerprint (%s) differs from the one in the code (%s): different starting geometry.",
    " %d molécules : seule la première est chargée ; relance le code pour chacune (traitement en série à venir).":
        " %d molecules: only the first is loaded; run the code again for each one (batch processing is coming).",
    "fonction %s + terme de coordination métallique de Lilian (%g kcal/mol par contact idéal, maximum à %.2f Å entre le métal et un donneur N/O/S, largeur %g Å). Ce poids est un choix de Lilian, pas un paramètre publié : le score Vina standard est donné à côté.":
        "%s function + Lilian's metal-coordination term (%g kcal/mol per ideal contact, maximum at %.2f A between the metal and an N/O/S donor, width %g A). This weight is a choice made by Lilian, not a published parameter: the standard Vina score is given alongside.",

    # ---- anciennes f-strings, réécrites en gabarits (lot 69) ----
    "motif interdit présent (%s, %d×)":
        "forbidden pattern present (%s, %dx)",
    "fréquence imaginaire persistante après %d essai(s)":
        "imaginary frequency persists after %d attempt(s)",
    "%s : %d violation(s) (toléré : %s) — ":
        "%s: %d violation(s) (tolerated: %s) — ",
    "classement : hors des %s meilleures sur %s":
        "ranking: outside the top %s by %s",
    "Supprimer %d résultat(s) de la liste ?":
        "Remove %d result(s) from the list?",
    "Le docking n'a rien produit (code %s). Voir le journal.":
        "Docking produced nothing (code %s). See the log.",
    "conformère %d/%d : démarrage…":
        "conformer %d/%d: starting…",
    "Molécules (%s)":
        "Molecules (%s)",

    # ---- gabarits formatés pendant le calcul, toutes surfaces (lot 69) ----
    "   |   atome le plus proche : %d%s à %.2f Å":
        "   |   nearest atom: %d%s at %.2f A",
    "   •   %d fréq. imaginaire%s":
        "   •   %d imaginary freq.%s",
    " — deux étapes, la seconde commence à l'image %d":
        " — two stages, the second starts at frame %d",
    " — à %.2f Å du ligand":
        " — %.2f A from the ligand",
    "%d + %d = <b>%d</b> optimisations : la SOMME des deux séries, et non leur produit.":
        "%d + %d = <b>%d</b> optimisations: the SUM of the two series, not their product.",
    "%d + %d = <b>%d</b> optimisations sous contrainte — la SOMME des deux séries, et non leur produit.":
        "%d + %d = <b>%d</b> constrained optimisations — the SUM of the two series, not their product.",
    "%d : %s%d (%s) — calculé %.2f ppm":
        "%d: %s%d (%s) — computed %.2f ppm",
    "%d chaîne(s), %d résidus — environ %d%% d'hélice et %d%% de brin (estimation géométrique)":
        "%d chain(s), %d residues — about %d%% helix and %d%% strand (geometric estimate)",
    "%d fragments, %d électrons au total : multiplicité %d":
        "%d fragments, %d electrons in total: multiplicity %d",
    "%d images enregistrées":
        "%d frames saved",
    "%d × %d = <b>%d</b> optimisations : le coût d'une grille est le PRODUIT des deux séries.":
        "%d x %d = <b>%d</b> optimisations: the cost of a grid is the PRODUCT of the two series.",
    "%s %s%s — à %.1f Å%s":
        "%s %s%s — at %.1f A%s",
    "%s : Meeko (récepteur)":
        "%s: Meeko (receptor)",
    "%s : téléchargement du PDB":
        "%s: downloading the PDB",
    "%s conformère %d":
        "%s conformer %d",
    "%s — conformère %d : docking":
        "%s — conformer %d: docking",
    "%s — pose %d/%d : région QM et densité":
        "%s — pose %d/%d: QM region and density",
    "<b>%d noyaux, %d liaisons, %d cycles, %d cages.</b> Relation de Poincaré–Hopf : %d − %d + %d − %d = <b>%d</b> %s":
        "<b>%d nuclei, %d bonds, %d rings, %d cages.</b> Poincare-Hopf relation: %d - %d + %d - %d = <b>%d</b> %s",
    "<br>%s : <b>%d</b> images au total. Règle les distances ci-dessous, puis lance.":
        "<br>%s: <b>%d</b> frames in total. Set the distances below, then launch.",
    "<br>Potentiel d'ionisation %.2f eV, affinité électronique %.2f eV (différences d'énergie entre états, pas le théorème de Koopmans).":
        "<br>Ionisation potential %.2f eV, electron affinity %.2f eV (energy differences between states, not Koopmans' theorem).",
    "Capture copiée dans le presse-papiers (%d × %d, 600 dpi).":
        "Capture copied to the clipboard (%d x %d, 600 dpi).",
    "Capture écrite (%d × %d, 600 dpi) et copiée : %s":
        "Capture written (%d x %d, 600 dpi) and copied: %s",
    "Complétion automatique des H : %s.":
        "Automatic H completion: %s.",
    "Conformères : %d calculé(s), %d retenu(s) — poids %s.":
        "Conformers: %d computed, %d kept — weights %s.",
    "Lilian : surfaces rendues par le processeur (%s)":
        "Lilian: surfaces rendered by the processor (%s)",
    "Nombre d'atomes incohérent : %d annoncé(s), %d trouvé(s)":
        "Inconsistent atom count: %d declared, %d found",
    "REMARK   2 %d atomes : %d du ligand, %d du recepteur, %d H de rebouchage":
        "REMARK   2 %d atoms: %d from the ligand, %d from the receptor, %d capping H",
    "RÉSUMÉ DU CALCUL — Lilian %s":
        "CALCULATION SUMMARY — Lilian %s",
    "Récepteur préparé sans PDBFixer (%s) : atomes lourds manquants non reconstruits.":
        "Receptor prepared without PDBFixer (%s): missing heavy atoms were not rebuilt.",
    "Référence : %s.":
        "Reference: %s.",
    "Un RMSD inférieur à <b>2 Å</b> par rapport à la meilleure pose signifie le même mode de liaison. Ici, %d pose(s) sur %d s'en écartent : %s":
        "An RMSD below <b>2 A</b> from the best pose means the same binding mode. Here, %d pose(s) out of %d differ from it: %s",
    "chargé %+d":
        "charged %+d",
    "conformère %d/%d : %s":
        "conformer %d/%d: %s",
    "conformère %d/%d : reprise (%s)…":
        "conformer %d/%d: resuming (%s)…",
    "jusqu'à %d conformères":
        "up to %d conformers",
    "la carte graphique renvoie une image vide (%d pixels peints)":
        "the graphics card returns an empty image (%d pixels painted)",
    "maximum %.2f Å · seconde moitié %.2f Å":
        "maximum %.2f A · second half %.2f A",
    "optimisation, étape %d":
        "optimisation, step %d",
    "ordres de liaison non rétablis : %s":
        "bond orders not restored: %s",
    "plan contenant le contact %s ⋯ %s et son point critique":
        "plane containing the contact %s ⋯ %s and its critical point",
    "processus arrêté (code %s) ; figures perdues : %s":
        "process stopped (code %s); figures lost: %s",
    "site métallique (%s)":
        "metal site (%s)",
    "uniforme « %s » refusé (type passé : %s) : %s":
        "uniform “%s” refused (type passed: %s): %s",
    "⚠ %s échangeable":
        "⚠ %s exchangeable",
    "\n\nLes trois banques ont été essayées. Si la machine n'a pas accès à Internet, téléchargez le fichier %s.pdb depuis rcsb.org sur un autre poste, puis donnez son CHEMIN à la place du code : le docking fonctionne entièrement hors ligne à partir d'un fichier local.":
        "\n\nAll three banks were tried. If the machine has no Internet access, download the file %s.pdb from rcsb.org on another computer, then give its PATH instead of the code: docking works entirely offline from a local file.",
    "# %s — projet quitté sans enregistrer ; ces dossiers restent sur le disque\n":
        "# %s — project closed without saving; these folders remain on disk\n",
    "%d × %d = <b>%d</b> optimisations sous contrainte. Le coût d'une grille est le PRODUIT des deux séries : doubler la finesse d'un axe double le temps total.":
        "%d x %d = <b>%d</b> constrained optimisations. The cost of a grid is the PRODUCT of the two series: doubling the resolution of one axis doubles the total time.",
    "<span style='color:#5DADE2'>■</span> <b>ligand co-cristallisé</b> (pose expérimentale)   &nbsp;&nbsp; <span style='color:#EC7063'>■</span> <b>pose calculée</b> n° %s<br>Écart quadratique : <b>%s</b> sur les atomes lourds, <b>%s</b> hydrogènes compris. Glisser avec la souris pour tourner.":
        "<span style='color:#5DADE2'>■</span> <b>co-crystallised ligand</b> (experimental pose)   &nbsp;&nbsp; <span style='color:#EC7063'>■</span> <b>computed pose</b> no. %s<br>Root-mean-square deviation : <b>%s</b> over the heavy atoms, <b>%s</b> including hydrogens. Drag with the mouse to rotate.",
    "le résultat a été relu mais n'a pas pu être affiché :\n%s\n\n%s":
        "the result was read back but could not be displayed:\n%s\n\n%s",

    # ---- barre de menus (lot 69) ----
    "Nouveau projet (.lilian)…": "New project (.lilian)…",
    "Ouvrir un projet (.lilian)…": "Open project (.lilian)…",
    "Enregistrer le projet": "Save project",
    "Enregistrer le projet sous…": "Save project as…",
    "Ouvrir un fichier (.mol, .sdf, .xyz, .pdb, .lilian)…":
        "Open file (.mol, .sdf, .xyz, .pdb, .lilian)…",
    "Importer une image (PNG, JPEG)…": "Import an image (PNG, JPEG)…",
    "Pose une image derrière le dessin : on décalque une figure "
    "d'article ou une photo de cahier, puis on la retire.":
        "Places an image behind the drawing: you trace over a figure from a paper or a photo "
        "of a notebook page, then remove it.",
    "RMN quantique (GIAO) — conformères, Boltzmann, TMS…":
        "Quantum NMR (GIAO) — conformers, Boltzmann weighting, TMS…",
    "Scan relaxé — choisir les deux atomes…": "Relaxed scan — pick the two atoms…",
    "smina est absent de cette installation — voir Info → Moteurs": "smina is missing from this installation — see Info → Engines",
    "Docking puis analyse topologique de la densité sur un modèle réduit "
    "du site : conformères, région QM figée, descripteurs par point "
    "critique.":
        "Docking, then topological analysis of the density on a reduced model of the site: "
        "conformers, frozen QM region, descriptors per critical point.",
    "Interactions de la pose choisie": "Interactions of the selected pose",
    "Panneau MD": "MD panel",
    "Ouvrir le criblage et le calcul de propriétés…":
        "Open virtual screening and property calculation…",
    "Apparence": "Appearance",
    "Mode clair": "Light mode",
    "Mode sombre": "Dark mode",
    "Capture d'écran haute qualité (P)": "High-quality screen capture (P)",
    "Choisis un rectangle : l'image est redessinée à 600 dpi, "
    "enregistrée en PNG et copiée dans le presse-papiers. "
    "Raccourci : la touche P.":
        "Pick a rectangle: the image is redrawn at 600 dpi, saved as PNG and copied to the "
        "clipboard. Shortcut: the P key.",
    "Calcul": "Calculation",
    "RMN quantique": "Quantum NMR",
    # libellés des tâches de dynamique
    "Dynamique classique (équilibrage + production)":
        "Classical MD (equilibration + production)",
    "SMD — tirage à vitesse constante": "SMD — constant-velocity pulling",
    "Umbrella sampling (fenêtres le long d'une coordonnée)":
        "Umbrella sampling (windows along a coordinate)",
    "PMF par WHAM (à partir d'un umbrella sampling)":
        "PMF by WHAM (from an umbrella sampling run)",
    "Minimisation seule (vérifier un système)": "Minimisation only (check a system)",

    # ---- diagnostic du rendu des surfaces (lot 69) ----
    "Rendu des surfaces": "Surface rendering",
    "Cause : ": "Cause: ",
    "inconnue": "unknown",
    "aucun": "none",
    "compatibilité": "compatibility",
    "Version OpenGL obtenue : %d.%d, profil %s":
        "OpenGL version obtained: %d.%d, %s profile",
    "Pilote : %s": "Driver: %s",
    "Temps de rendu : aucune surface affichée pour l'instant — affiche "
    "une orbitale, puis rouvre ce diagnostic.":
        "Render time: no surface is displayed yet — show an orbital, then reopen this diagnostic.",
    "Temps de rendu mesuré à l'instant (fenêtre %d x %d) :":
        "Render time measured just now (window %d x %d):",
    "  triangles : %d (surface affichée) / %d (version allégée des rotations)":
        "  triangles: %d (surface displayed) / %d (reduced version used while rotating)",
    "en rotation": "while rotating",
    "à l'arrêt  ": "at rest     ",

    # --- onglets et titres
    "Lilian — docking QtaiM/MM": "Lilian — QTAIM/MM docking",
    "1 · Molécules": "1 · Molecules",
    "2 · Conformères": "2 · Conformers",
    "3 · Docking": "3 · Docking",
    "4 · Région QM": "4 · QM region",
    "5 · Résultats et figures": "5 · Results and figures",
    "Molécule": "Molecule",
    "Molécules": "Molecules",
    "<b>Molécules</b>": "<b>Molecules</b>",
    "<b>Molécules retenues</b>": "<b>Selected molecules</b>",
    "Conformères": "Conformers",
    "<b>Conformères</b>": "<b>Conformers</b>",
    "Région QM": "QM region",
    "Niveaux de théorie": "Levels of theory",
    "Que teste-t-on ?": "What is being tested?",
    # --- molécules et conformères
    "La molécule actuellement dessinée": "The molecule currently drawn",
    "Une liste de SMILES dans un fichier CSV": "A list of SMILES in a CSV file",
    "Choisir le CSV…": "Choose CSV…",
    "aucun fichier choisi": "no file chosen",
    "Fichier…": "File…",
    "Le CSV accepte la virgule comme le point-virgule, avec ou sans ligne d'entête. Une colonne "
    "« nom » est reprise si elle existe.":
        "The CSV may use commas or semicolons, with or without a header row. A \u201cname\u201d "
        "column is used if present.",
    "0 molécule(s), 0 conformère(s) au total.": "0 molecule(s), 0 conformer(s) in total.",
    "Générer des conformères": "Generate conformers",
    "Générer les conformères": "Generate conformers",
    "Au plus, par molécule": "At most, per molecule",
    "Supprimer ce conformère": "Delete this conformer",
    "Calculer les populations de Boltzmann": "Compute Boltzmann populations",
    "Un conformère manifestement tordu, ou replié d'une façon que la molécule n'adopte pas en "
    "solution, ne mérite pas qu'on docke dessus.":
        "A conformer that is visibly strained, or folded in a way the molecule never adopts in "
        "solution, is not worth docking.",
    "Graine des conformères": "Conformer seed",
    "Graine du plongement des conformères. La changer vérifie qu'un résultat ne tient pas au "
    "tirage des conformères.":
        "Seed of the conformer embedding. Changing it checks that a result does not hinge on which "
        "conformers happened to be drawn.",
    # --- docking
    "Graine du docking": "Docking seed",
    "Graine du docking. Deux campagnes avec la même graine et les mêmes réglages donnent "
    "exactement les mêmes poses.":
        "Docking seed. Two campaigns with the same seed and the same settings give exactly the "
        "same poses.",
    "vide = tirée au hasard, puis écrite dans le code":
        "empty = drawn at random, then written into the code",
    "Exhaustivité": "Exhaustiveness",
    "Poses par conformère": "Poses per conformer",
    "Poses jugées identiques en dessous de": "Poses treated as identical below",
    "Élagage RMSD": "RMSD pruning",
    "Centre de la boîte": "Box centre",
    "Côté de la boîte": "Box side",
    "Taille déduite de la plus grande molécule à tester":
        "Size derived from the largest molecule to be tested",
    "Coordonnées choisies à la main": "Coordinates set by hand",
    "Sur le ligand co-cristallisé": "On the co-crystallised ligand",
    "Montrer le ligand co-cristallisé": "Show the co-crystallised ligand",
    "code PDB à 4 caractères (ex. 1HVR) ou chemin d'un fichier":
        "4-character PDB code (e.g. 1HVR) or path to a file",
    "Un code à 4 caractères est téléchargé depuis RCSB, PDBe ou PDBj et gardé pour les fois "
    "suivantes — le même cache que l'onglet de docking habituel.":
        "A 4-character code is downloaded from RCSB, PDBe or PDBj and kept for next time — the "
        "same cache as the ordinary docking tab.",
    "Deux conformères plus proches que l'élagage sont considérés comme le même : les garder tous "
    "deux compterait deux fois la même interaction.":
        "Two conformers closer than the pruning threshold count as one: keeping both would count "
        "the same interaction twice.",
    "RMSD des atomes lourds <b>sur place</b>, sans superposer : deux poses aux deux bouts de la "
    "poche se superposeraient parfaitement et passeraient pour la même. Les poses écartées sont "
    "notées dans un fichier texte.":
        "Heavy-atom RMSD <b>in place</b>, without superposition: two poses at opposite ends of the "
        "pocket would superpose perfectly and pass for the same one. Discarded poses are listed in "
        "a text file.",
    # --- champ de forces et structure
    "Champ de forces": "Force field",
    "Amber14 — Protéines et acides nucléiques. Le choix par défaut.":
        "Amber14 — Proteins and nucleic acids. The default choice.",
    "Amber99SB-ILDN — Ancien mais très utilisé ; utile pour reproduire un travail publié.":
        "Amber99SB-ILDN — Older but widely used; handy for reproducing published work.",
    "ff14SB — Protéines seules, version la plus employée d'Amber.":
        "ff14SB — Proteins only, the most widely used Amber version.",
    "CHARMM36 — Alternative à Amber, souvent préférée pour les membranes.":
        "CHARMM36 — An alternative to Amber, often preferred for membranes.",
    "Composants de la structure à conserver": "Parts of the structure to keep",
    "Eaux, ions, solvants de cristallisation et autres molécules présentes dans le fichier. Une "
    "eau de structure peut porter une interaction essentielle ; une eau de surface n'ajoute que du "
    "bruit.":
        "Waters, ions, crystallisation solvents and other molecules present in the file. A "
        "structural water can carry an essential interaction; a surface water only adds noise.",
    # --- région QM
    "<b>Résidus inclus dans la région QM</b>": "<b>Residues inside the QM region</b>",
    "<b>Résidus proches, à inclure si besoin</b>": "<b>Nearby residues, to include if needed</b>",
    "Rayon autour du ligand": "Radius around the ligand",
    "Toujours en QM": "Always QM",
    "Chaîne latérale entière des résidus concernés": "Whole side chain of the residues involved",
    "Définition de la région QM (figée)": "QM region definition (frozen)",
    "Adaptative — chaque pose a sa propre région": "Adaptive — each pose has its own region",
    "Comparative — tous les résidus vus par au moins une pose":
        "Comparative — every residue seen by at least one pose",
    "Test QM : compter les atomes et lister les résidus":
        "QM test: count the atoms and list the residues",
    "Atomes en QM — Taille réelle du modèle réduit.":
        "QM atoms — Actual size of the reduced model.",
    "Charge une structure dans l'onglet 3, puis reviens ici pour compter.":
        "Load a structure in tab 3, then come back here to count.",
    "— charge une structure dans l'onglet 3 —": "— load a structure in tab 3 —",
    "<b>Adaptative</b> : le rayon est appliqué autour de CHAQUE ligand, conformère et pose, "
    "chacun recevant la région qui lui correspond. C'est le plus économique et le plus juste pour "
    "décrire une pose isolée. Le risque est de comparer ce qui ne l'est pas : deux ligands qui ne "
    "se posent pas tout à fait au même endroit se retrouvent entourés d'acides aminés différents, "
    "et leurs énergies d'interaction ne portent plus sur le même objet.<br><b>Comparative</b> : on "
    "relève d'abord les résidus proches de chaque pose, puis l'UNION de tous est traitée en QM "
    "pour toutes. Chaque ligand est alors décrit dans le même environnement, ce qui est la "
    "condition d'une comparaison rigoureuse. Le coût monte nettement — le temps d'un calcul croît "
    "bien plus vite que le nombre d'atomes — et il faut surveiller le compte annoncé par le test "
    "ci-dessous.":
        "<b>Adaptive</b>: the radius is applied around EVERY ligand, conformer and pose, each "
        "getting the region that matches it. It is the cheapest and the fairest way to describe a "
        "single pose. The risk is comparing things that are not comparable: two ligands that do "
        "not sit in quite the same place end up surrounded by different amino acids, and their "
        "interaction energies no longer describe the same object.<br><b>Comparative</b>: the "
        "residues near each pose are collected first, then the UNION of all of them is treated "
        "quantum-mechanically for every pose. Each ligand is then described in the same "
        "environment, which is what a rigorous comparison requires. The cost rises sharply — the "
        "time of a run grows far faster than the number of atoms — so keep an eye on the count "
        "reported by the test below.",
    "Cochés, ils entrent dans la région pour TOUS les ligands : la règle reste la même d'une "
    "molécule à l'autre, sans quoi les colonnes du tableau ne se compareraient plus.":
        "When ticked, they enter the region for ALL ligands: the rule stays the same from one "
        "molecule to the next, otherwise the table columns would no longer be comparable.",
    "Sans cela, le rayon coupe au milieu d'un groupe fonctionnel : on garderait un oxygène de "
    "carboxylate sans l'autre, et la densité ne décrirait plus le groupe qui interagit.":
        "Without it the radius cuts through the middle of a functional group: one carboxylate "
        "oxygen would be kept and not the other, and the density would no longer describe the "
        "group that interacts.",
    "<b>L'analyse topologique ne voit que la région QM.</b> Un résidu traité par le champ de "
    "forces n'a pas de densité électronique : aucune de ses interactions n'apparaîtra, si proche "
    "soit-il. La région est <b>figée</b> — mêmes règles pour tous les ligands — afin que les "
    "colonnes du tableau restent comparables d'une molécule à l'autre.":
        "<b>The topological analysis only sees the QM region.</b> A residue handled by the force "
        "field has no electron density: none of its interactions will show up, however close it "
        "is. The region is <b>frozen</b> — the same rules for every ligand — so that the table's "
        "columns stay comparable from one molecule to the next.",
    "Un ion métallique traité classiquement n'a pas de densité : aucune de ses liaisons de "
    "coordination n'apparaîtrait.":
        "A metal ion handled classically has no density: none of its coordination bonds would "
        "show up.",
    # --- sortie
    "Dossier de sortie": "Output folder",
    "Nom du dossier": "Folder name",
    "nom du dossier à créer": "name of the folder to create",
    "Cœurs de calcul": "Compute cores",
    "Résolution des figures": "Figure resolution",
    "Enregistrer la protéine et la boîte en .glb": "Save the protein and the box as .glb",
    "Le code de reproductibilité de la campagne : les deux graines, la boîte, le pH, la région QM "
    "et les réglages de chaque figure.":
        "The campaign's reproducibility code: both seeds, the box, the pH, the QM region and every "
        "figure's settings.",
    "On y trouvera : le tableau des molécules et de leurs conformères, un sous-dossier par "
    "molécule avec les <code>.xyz</code> de chaque conformère retenu, les <code>.pdbqt</code> du "
    "docking, les fichiers cube, les géométries optimisées, et le journal des conformères "
    "écartés.":
        "It will hold: the table of molecules and their conformers, one sub-folder per molecule "
        "with the <code>.xyz</code> of every conformer kept, the docking <code>.pdbqt</code> "
        "files, the cube files, the optimised geometries, and the log of discarded conformers.",
    # --- figures
    "<b>Figures produites pour chaque pose</b>": "<b>Figures produced for each pose</b>",
    "Carte de densité ρ": "ρ density map",
    "Carte du laplacien ∇²ρ": "∇²ρ Laplacian map",
    "Carte de densité de déformation": "Deformation density map",
    "Surface d'isodensité (PNG et .glb)": "Isodensity surface (PNG and .glb)",
    "Graphe moléculaire QTAIM": "QTAIM molecular graph",
    "Énergies des contacts (bâtons)": "Contact energies (bars)",
    "Densité contre énergie du contact": "Density against contact energy",
    "Diagramme NCI (interactions non covalentes)": "NCI diagram (non-covalent interactions)",
    "Graphe en radar de la campagne": "Campaign radar chart",
    "Coupe dans le plan du contact dominant, échelle logarithmique.":
        "Slice in the plane of the dominant contact, logarithmic scale.",
    "Concentration et déplétion de charge, avec le jeu de niveaux classique.":
        "Charge concentration and depletion, with the usual set of levels.",
    "Ce que la liaison a déplacé. Demande PySCF pour les atomes de référence.":
        "What binding has displaced. Requires PySCF for the reference atoms.",
    "Teintée par fragment : la couture entre les deux teintes marque l'endroit du contact.":
        "Tinted by fragment: the seam between the two tints marks where the contact is.",
    "Noyaux, chemins de liaison et points critiques ; les contacts ligand–site ressortent en "
    "trait fort.":
        "Nuclei, bond paths and critical points; ligand–site contacts stand out in a heavy line.",
    "Un bâton par contact, trié du plus fort au plus faible : la hiérarchie d'un coup d'œil.":
        "One bar per contact, sorted from strongest to weakest: the hierarchy at a glance.",
    "La relation ρ–E attendue pour les liaisons hydrogène, avec sa droite et le contact qui en "
    "sort.":
        "The ρ–E relation expected for hydrogen bonds, with its fitted line and the contact that "
        "falls off it.",
    "Gradient de densité réduit contre sign(λ₂)·ρ. Bleu : attractif et dirigé. Vert : van der "
    "Waals. Rouge : gêne stérique. La figure attendue aujourd'hui dans une étude d'interface — "
    "elle décrit tout le volume, et non les seuls points critiques.":
        "Reduced density gradient against sign(λ₂)·ρ. Blue: attractive and directional. Green: "
        "van der Waals. Red: steric clash. The figure expected nowadays in an interface study — it "
        "describes the whole volume, not just the critical points.",
    "Une molécule par polygone ; tous les axes orientés « vers l'extérieur = meilleur ».":
        "One polygon per molecule; every axis oriented \u201coutward = better\u201d.",
    # --- colonnes du tableau final
    "<b>Colonnes du tableau final</b>": "<b>Columns of the final table</b>",
    "Molécule — Nom ou identifiant de la molécule.": "Molecule — Name or identifier of the molecule.",
    "Conformère — Numéro du conformère docké.": "Conformer — Number of the docked conformer.",
    "Score de docking (kcal/mol) — Plus négatif = meilleure affinité prédite.":
        "Docking score (kcal/mol) — More negative = better predicted affinity.",
    "Affinité (score opposé) — Le score changé de signe : plus grand = meilleur, pratique pour un "
    "graphe en radar où l'on veut que le haut soit bon.":
        "Affinity (negated score) — The score with its sign flipped: larger = better, convenient "
        "for a radar chart where up should mean good.",
    "Population de Boltzmann (%) — Poids du conformère à la température choisie.":
        "Boltzmann population (%) — Weight of the conformer at the chosen temperature.",
    "Points de liaison (3,−1) — Nombre d'interactions au sens topologique.":
        "Bond critical points (3,−1) — Number of interactions in the topological sense.",
    "Noyaux (3,−3) — Contrôle : un par atome de la région QM.":
        "Nuclei (3,−3) — A check: one per atom of the QM region.",
    "Cycles (3,+1) — Points critiques de cycle.": "Rings (3,+1) — Ring critical points.",
    "Cages (3,+3) — Points critiques de cage.": "Cages (3,+3) — Cage critical points.",
    "Poincaré–Hopf — Doit valoir 1 : contrôle de cohérence de la topologie trouvée.":
        "Poincaré–Hopf — Must equal 1: a consistency check on the topology found.",
    "dont ligand–protéine — Les seuls qui décrivent la liaison au site.":
        "of which ligand–protein — The only ones that describe binding to the site.",
    "Interactions d'allure liaison H — BCP satisfaisant les critères topologiques usuels.":
        "H-bond-like interactions — BCPs meeting the usual topological criteria.",
    "Interactions covalentes — −G/V < 0,5 : à surveiller, c'est inhabituel dans un site.":
        "Covalent interactions — −G/V < 0.5: worth watching, unusual in a binding site.",
    "Résidus en interaction — Liste des acides aminés portant au moins un BCP d'interface.":
        "Interacting residues — List of amino acids carrying at least one interface BCP.",
    "ρ maximal (u.a.) — L'interaction la plus serrée.": "Maximum ρ (a.u.) — The tightest interaction.",
    "ρ moyen aux BCP d'interface (u.a.) — Force moyenne des interactions.":
        "Mean ρ at interface BCPs (a.u.) — Average strength of the interactions.",
    "Σ E(Espinosa) (kcal/mol) — Somme des énergies d'interaction estimées par E ≈ ½·V.":
        "Σ E(Espinosa) (kcal/mol) — Sum of the interaction energies estimated by E ≈ ½·V.",
    # --- boutons de lancement
    "▶ Lancer le docking de tous les conformères": "▶ Run the docking of every conformer",
    "▶ Lancer l'analyse QTAIM sur les poses retenues":
        "▶ Run the QTAIM analysis on the selected poses",
    "Semi-empirique : quelques secondes par pose. Le bon choix pour une série ; les valeurs de ρ "
    "sont qualitativement correctes.":
        "Semi-empirical: a few seconds per pose. The right choice for a series; the ρ values are "
        "qualitatively correct.",
}


#: Dessin 2D — les deux catalogues « AIR » et « BIO ».
DESSIN_2D: Dict[str, str] = {
    # --- air
    "Proportions de l'air sec au niveau de la mer (ordres de grandeur). CO₂ et CH₄ augmentent "
    "d'année en année ; les espèces notées « variable » dépendent du lieu et de la météo.":
        "Proportions of dry air at sea level (orders of magnitude). CO₂ and CH₄ rise year on year; "
        "the species marked \u201cvariable\u201d depend on place and weather.",
    "Ajouter tout (add all)": "Add all",
    "Chaque molécule cochée est ajoutée <b>en un seul exemplaire</b>, posée à côté du dessin "
    "existant sans rien recouvrir.":
        "Each ticked molecule is added <b>once</b>, placed beside the existing drawing without "
        "covering anything.",
    "N₂ — Diazote": "N₂ — Dinitrogen",
    "O₂ — Dioxygène": "O₂ — Dioxygen",
    "H₂ — Dihydrogène": "H₂ — Dihydrogen",
    "CO₂ — Dioxyde de carbone": "CO₂ — Carbon dioxide",
    "CO — Monoxyde de carbone": "CO — Carbon monoxide",
    "CH₄ — Méthane": "CH₄ — Methane",
    "SO₂ — Dioxyde de soufre": "SO₂ — Sulfur dioxide",
    "NO₂ — Dioxyde d'azote": "NO₂ — Nitrogen dioxide",
    "N₂O — Protoxyde d'azote": "N₂O — Nitrous oxide",
    "O₃ — Ozone": "O₃ — Ozone",
    "He — Hélium": "He — Helium",
    "Ne — Néon": "Ne — Neon",
    "Ar — Argon": "Ar — Argon",
    "Kr — Krypton": "Kr — Krypton",
    "Xe — Xénon": "Xe — Xenon",
    "H₂O — Eau": "H₂O — Water",
    "≈ 420 ppm, en hausse": "≈ 420 ppm, rising",
    "≈ 1,9 ppm, en hausse": "≈ 1.9 ppm, rising",
    "0 à 4 % — variable": "0 to 4% — variable",
    "0,05 à 0,2 ppm — variable": "0.05 to 0.2 ppm — variable",
    "0,1 à 10 ppb — variable": "0.1 to 10 ppb — variable",
    "pollution : 1 à 100 ppb — variable": "pollution: 1 to 100 ppb — variable",
    "pollution : 1 à 50 ppb — variable": "pollution: 1 to 50 ppb — variable",
    "troposphère : 10 à 100 ppb — variable": "troposphere: 10 to 100 ppb — variable",
    # --- bio
    "Acides aminés": "Amino acids",
    "Acides gras et lipides": "Fatty acids and lipids",
    "Acides nucléiques": "Nucleic acids",
    "Sucres": "Sugars",
    "Vitamines et cofacteurs": "Vitamins and cofactors",
    "Hormones et neurotransmetteurs": "Hormones and neurotransmitters",
    "Médicaments": "Drugs",
    "Ajouter au dessin": "Add to drawing",
    "Configurer un peptide": "Set up a peptide",
    "Configurer un acide gras": "Set up a fatty acid",
    "Configurer un sucre": "Set up a sugar",
    "Configurer une séquence d'ADN ou d'ARN": "Set up a DNA or RNA sequence",
    "Double-clic sur une molécule pour l'ajouter, ou sélection (plusieurs possibles) puis "
    "<b>Entrée</b>.":
        "Double-click a molecule to add it, or select one or more and press <b>Enter</b>.",
    "Séquence écrite de l'extrémité N vers l'extrémité C. En code à trois lettres, les résidus "
    "peuvent être séparés par un tiret, une virgule ou une espace.":
        "Sequence written from the N terminus to the C terminus. In three-letter code, residues "
        "may be separated by a hyphen, a comma or a space.",
    "–CH₂OH (inchangé)": "–CH₂OH (unchanged)",
    "–CH₃ (6-désoxy)": "–CH₃ (6-deoxy)",
    "–H (2-désoxy)": "–H (2-deoxy)",
    "–NH–C(=O)CH₃ (N-acétylé)": "–NH–C(=O)CH₃ (N-acetylated)",
    "–OH (inchangé)": "–OH (unchanged)",
}

#: Calcul quantique : mots-clés, extras, spectres. C'est là que se trouvaient les « demande » et
#: « indisponible » signalés par l'utilisateur.
QUANTIQUE: Dict[str, str] = {
    "demande": "requires", "(demande ESP)": "(requires ESP)", "(demande Fukui)": "(requires Fukui)",
    "(demande Freq)": "(requires Freq)", "(demande NMR)": "(requires NMR)",
    "(demande TDDFT)": "(requires TDDFT)", "(demande Opt)": "(requires Opt)",
    "(demande QTAIM)": "(requires QTAIM)", "(demande OptTS)": "(requires OptTS)",
    "indisponible": "unavailable", "Indisponible": "Unavailable",
    "disponible": "available", "Disponible": "Available",
    "Orbitales moléculaires": "Molecular orbitals", "Carte ESP": "ESP map",
    "Fukui (lobes f⁺ f⁻)": "Fukui (f⁺ f⁻ lobes)", "Spectre IR": "IR spectrum",
    "QTAIM (points critiques)": "QTAIM (critical points)", "Spectre RMN": "NMR spectrum",
    "Charges atomiques": "Atomic charges", "Spectre UV-visible": "UV-visible spectrum",
    "Géométrie optimisée": "Optimised geometry",
    "Atomes": "Atoms", "liaisons": "bonds", "Niveau": "Level", "Caractère": "Character",
    "Couleur liaisons": "Bond colour", "Grille (avant calcul)": "Grid (before the run)",
    "Relief en .glb": "Relief as .glb", "surface rapide": "fast surface",
    "Transmittance": "Transmittance", "Nombre d'onde": "Wavenumber",
    "Nombre d'onde (cm⁻¹)": "Wavenumber (cm⁻¹)", "Transmittance (%)": "Transmittance (%)",
    "Intensité": "Intensity", "Intensité (km/mol)": "Intensity (km/mol)",
    "▶ Animer": "▶ Animate", "Animer": "Animate", "■ Arrêter": "■ Stop",
    "Afficher f⁰ (radicalaire)": "Show f⁰ (radical)",
    "Appliquer cette image": "Apply this frame",
    "Arc-en-ciel (rouge→bleu)": "Rainbow (red→blue)",
    "Une distance varie.": "One distance varies.",
    "Axe des ordonnées en transmittance (%), comme un spectre expérimental (allure qualitative)":
        "Y axis in transmittance (%), like an experimental spectrum (qualitative shape)",
    "Repart de l'image juste avant le sommet et refait 50 images jusqu'à celle juste après : le "
    "maximum est alors connu au millième d'ångström.":
        "Restarts from the frame just before the top and redoes 50 frames up to the one just "
        "after: the maximum is then known to a thousandth of an ångström.",
    "Points sur la plus grande dimension — le pas en découle, et il est le même dans les trois "
    "directions.\n\nRepères : 40 ≈ brouillon (quelques secondes), 56 ≈ correct, 64 ≈ défaut, "
    "80 ≈ figure soignée, au-delà c'est du luxe.\n\nLe coût est CUBIQUE : passer de 64 à 128 "
    "multiplie le nombre de points par huit, donc le temps aussi. C'est le potentiel "
    "électrostatique qui coûte, pas la densité. À régler AVANT de lancer le calcul.":
        "Points along the longest dimension — the step follows from it, and is the same in all "
        "three directions.\n\nRough guide: 40 ≈ draft (a few seconds), 56 ≈ decent, 64 ≈ default, "
        "80 ≈ publication figure, beyond that is luxury.\n\nThe cost is CUBIC: going from 64 to "
        "128 multiplies the number of points by eight, and the time with it. It is the "
        "electrostatic potential that costs, not the density. Set it BEFORE starting the run.",
    "<b>Grille d'intégration fine</b><br>Grille DFT plus dense. Nécessaire pour les méta-GGA "
    "(SCAN, r²SCAN, M06-2X), dont les énergies oscillent sur une grille standard.":
        "<b>Fine integration grid</b><br>A denser DFT grid. Needed for meta-GGAs (SCAN, r²SCAN, "
        "M06-2X), whose energies wobble on a standard grid.",
    "<b>Optimisation d'état de transition</b><br>Monte vers le point selle au lieu de descendre. "
    "Demande une géométrie de départ déjà proche du col, et doit TOUJOURS être suivie de Freq : un "
    "vrai état de transition a exactement une fréquence imaginaire — Lilian le vérifie et le dit. "
    "Disponible aussi en GFN2 : la hessienne coûte 6N gradients, ce qui prend des secondes au lieu "
    "d'heures, et l'on peut donc chercher un col, le vérifier et descendre son chemin de réaction "
    "avant d'engager un calcul DFT. Un col GFN2 donne la topologie du chemin, pas une barrière de "
    "référence.":
        "<b>Transition-state optimisation</b><br>Climbs towards the saddle point instead of going "
        "down. Needs a starting geometry already close to the col, and must ALWAYS be followed by "
        "Freq: a true transition state has exactly one imaginary frequency — Lilian checks this "
        "and says so. Available in GFN2 too: the Hessian costs 6N gradients, which takes seconds "
        "instead of hours, so a col can be found, checked and its reaction path followed before "
        "committing to a DFT run. A GFN2 col gives the topology of the path, not a reference "
        "barrier.",
    "<b>Potentiel électrostatique</b><br>Carte du potentiel sur la surface d'isodensité : où la "
    "molécule est riche et où elle est pauvre en électrons. Disponible aussi en GFN2, et c'est là "
    "qu'elle est la plus utile : la fonction d'onde arrive en une fraction de seconde et le "
    "potentiel se calcule par convolution de Fourier, si bien que la carte est là presque "
    "aussitôt. Moins exacte qu'une carte DFT, mais elle situe correctement les régions riches et "
    "pauvres.":
        "<b>Electrostatic potential</b><br>Map of the potential on the isodensity surface: where "
        "the molecule is rich and where it is poor in electrons. Available in GFN2 too, and that "
        "is where it is most useful: the wavefunction arrives in a fraction of a second and the "
        "potential is computed by Fourier convolution, so the map is there almost at once. Less "
        "accurate than a DFT map, but it places the rich and poor regions correctly.",
    "<b>États excités (TD-DFT)</b><br>Énergies et forces d'oscillateur des premières transitions : "
    "spectre UV-visible. Préférez une fonctionnelle à séparation de portée (CAM-B3LYP) : B3LYP "
    "s'effondre sur les états à transfert de charge.":
        "<b>Excited states (TD-DFT)</b><br>Energies and oscillator strengths of the first "
        "transitions: UV-visible spectrum. Prefer a range-separated functional (CAM-B3LYP): B3LYP "
        "collapses on charge-transfer states.",
    # --- extras
    "Cœurs (CPU)": "Cores (CPU)", "Itérations max.": "Max iterations",
    "Mémoire (PySCF)": "Memory (PySCF)",
    "Liaisons / distances contraintes": "Constrained bonds / distances",
    "xtb libre : fichier d'entrée": "Free-form xtb: input file",
    "Ferme cette fenêtre et demande de désigner les deux atomes qui se rapprochent ou s'éloignent. "
    "Ils seront cerclés de bleu et la distance actuelle s'affichera.":
        "Closes this window and asks you to pick the two atoms that move together or apart. They "
        "will be ringed in blue and the current distance shown.",
    "Reconnaît la multiplicité : radicaux dessinés, cas particuliers (O₂…), métaux de transition, "
    "parité des électrons":
        "Works out the multiplicity: drawn radicals, special cases (O₂…), transition metals, "
        "electron parity",
    "une contrainte par ligne : i-j=d   (atomes numérotés à partir de 1, d en Å ; sans =d : "
    "distance actuelle)":
        "one constraint per line: i-j=d   (atoms numbered from 1, d in Å; without =d: the current "
        "distance)",
}


#: Docking (Vina / smina) et diagramme d'interactions 2D.
DOCKING: Dict[str, str] = {
    "Docking — options": "Docking — options",
    "Docking — résultats": "Docking — results",
    "Nouveau docking": "New docking",
    "Dock poussé": "Advanced docking",
    "AutoDock Vina — dock simple (un PDB + le ligand de l'éditeur)":
        "AutoDock Vina — simple docking (one PDB + the ligand from the editor)",
    "AutoDock Vina — dock poussé (on choisit ce qu'on garde de la structure)":
        "AutoDock Vina — advanced docking (you choose what to keep from the structure)",
    "AutoDock Vina — redocking (ligand co-cristallisé, RMSD)":
        "AutoDock Vina — redocking (co-crystallised ligand, RMSD)",
    "smina (métalloprotéines) — dock simple": "smina (metalloproteins) — simple docking",
    "smina (métalloprotéines) — dock poussé": "smina (metalloproteins) — advanced docking",
    "ligand co-cristallisé et RMSD, avec le terme métal":
        "co-crystallised ligand and RMSD, with the metal term",
    "on redocke le ligand co-cristallisé et on mesure le RMSD":
        "the co-crystallised ligand is redocked and the RMSD measured",
    "Préparation du récepteur, métaux, score, métalloprotéines, redocking":
        "Receptor preparation, metals, scoring, metalloproteins, redocking",
    "Revenir au choix du moteur et du type de docking.":
        "Back to the choice of engine and docking type.",
    "Taille de la boîte autour du ligand co-cristallisé (détecté automatiquement)":
        "Box size around the co-crystallised ligand (detected automatically)",
    "Superposition : pose calculée vs ligand co-cristallisé":
        "Overlay: computed pose vs co-crystallised ligand",
    "RMSD réf. avec H (Å)": "Ref. RMSD with H (Å)",
    "RMSD réf. sans H (Å)": "Ref. RMSD without H (Å)",
    "Écart entre poses": "Spread between poses",
    "Résidus retirés": "Residues removed",
    "toutes (ex. A,B)": "all (e.g. A,B)",
    "Reprendre ce code": "Load this code",
    "Code de reproductibilité de ce docking : centre de la boîte, empreinte du ligand de départ, "
    "et tous les réglages":
        "Reproducibility code for this docking: box centre, fingerprint of the starting ligand, "
        "and every setting",
    "Enregistre un seul fichier .pdb contenant la protéine préparée ET la meilleure pose du "
    "ligand : utilisable tel quel dans un autre logiciel, ou comme point de départ d'une dynamique "
    "moléculaire":
        "Saves a single .pdb file holding the prepared protein AND the best ligand pose: usable "
        "as is in another program, or as the starting point of a molecular dynamics run",
    "Tous les fichiers produits par ce docking : récepteur préparé, PDBQT, poses, journal, résumé. "
    "De quoi refaire ou vérifier le calcul ailleurs":
        "Every file this docking produced: prepared receptor, PDBQT, poses, log, summary. Enough "
        "to redo or check the calculation elsewhere",
    # --- diagramme d'interactions 2D
    "Atome du ligand": "Ligand atom",
    "Atome du récepteur": "Receptor atom",
    "Résidu": "Residue",
    "Résidu du ligand": "Ligand residue",
    "Contacts métal": "Metal contacts",
    "Empilement π–π (en T)": "π–π stacking (T-shaped)",
    "Empilement π–π (parallèle)": "π–π stacking (parallel)",
    "Liaison hydrogène": "Hydrogen bond",
    "Liaison halogène": "Halogen bond",
    "Pont salin": "Salt bridge",
    "Contact hydrophobe": "Hydrophobic contact",
    "Choisis une pose dans le tableau du docking pour voir ses interactions.":
        "Pick a pose in the docking table to see its interactions.",
    "Reconstruit les hydrogènes portés par les carbones, absents du fichier de docking (le format "
    "PDBQT ne garde que les H polaires). Décocher allège le diagramme.":
        "Rebuilds the hydrogens on carbons, which the docking file lacks (the PDBQT format keeps "
        "only polar H). Unticking lightens the diagram.",
}

#: Dynamique moléculaire : la fenêtre étape par étape et le panneau.
DYNAMIQUE: Dict[str, str] = {
    "Préparation": "Preparation",
    "Minimisation": "Minimisation",
    "Chauffage NVT": "NVT heating",
    "Équilibrage NVT": "NVT equilibration",
    "Équilibrage NPT": "NPT equilibration",
    "Production": "Production",
    "Panneau MD": "MD panel",
    "Complexe PDB (protéine + ligand) :": "PDB complex (protein + ligand):",
    "complexe protéine + ligand au format .pdb, ou code PDB à 4 caractères":
        "protein + ligand complex in .pdb format, or a 4-character PDB code",
    "Ligand séparé (facultatif) :": "Separate ligand (optional):",
    "ligand séparé (.sdf/.mol2) — seulement si le PDB n'en contient pas":
        "separate ligand (.sdf/.mol2) — only if the PDB does not contain one",
    "…ou SMILES du ligand (facultatif)": "…or ligand SMILES (optional)",
    "Ligand à simuler": "Ligand to simulate",
    "Ligand (fichier)": "Ligand (file)",
    "ligand": "ligand",
    "Aucun ligand (structure seule)": "No ligand (structure only)",
    "ou un .sdf / .mol de ligand": "or a ligand .sdf / .mol",
    "Prendre le ligand dessiné dans l'éditeur": "Use the ligand drawn in the editor",
    "Détecter le ligand inclus dans le PDB": "Detect the ligand inside the PDB",
    "Voir le ligand détecté en 2D": "View the detected ligand in 2D",
    "Choisis un fichier PDB de complexe protéine-ligand.":
        "Choose a PDB file of a protein–ligand complex.",
    "<i>Choisis d'abord un complexe .pdb en haut de la fenêtre.</i>":
        "<i>First choose a .pdb complex at the top of the window.</i>",
    "Champ de force ligand": "Ligand force field",
    "Champ de force protéine": "Protein force field",
    "Champ de force du ligand": "Ligand force field",
    "Télécharger": "Download",
    "Durée": "Duration", "Durée totale": "Total duration",
    "Durée par réplique": "Duration per replica",
    "Température de départ": "Starting temperature",
    "Nombre de paliers": "Number of stages",
    "Nombre de répliques": "Number of replicas",
    "Tolérance": "Tolerance",
    "Itérations max (0 = jusqu'à convergence)": "Max iterations (0 = until convergence)",
    "Marge boîte": "Box margin",
    "Coupure non liée": "Nonbonded cutoff",
    "Distance de contact": "Contact distance",
    "Diélectrique du solvant": "Solvent dielectric",
    "Diélectrique interne": "Internal dielectric",
    "Fréquence du barostat (pas)": "Barostat frequency (steps)",
    "Graine aléatoire": "Random seed",
    "Cœurs CPU (0 = auto)": "CPU cores (0 = auto)",
    "Plateforme de calcul": "Compute platform",
    "Contraintes de position": "Position restraints",
    "Calendrier des contraintes": "Restraint schedule",
    "Ignorer les premières": "Skip the first",
    "Image enregistrée tous les": "Frame saved every",
    "Images analysées (max)": "Frames analysed (max)",
    "Images du PDB de visualisation": "Frames in the viewing PDB",
    "Pression": "Pressure", "Valeur": "Value", "Vitesse": "Speed",
    "HMR (masse des H = 3 u) — pris en compte à la Préparation":
        "HMR (H mass = 3 u) — applied at the Preparation step",
    "« ligand », « protein », « backbone », ou des numéros de résidus séparés par des virgules":
        "\u201cligand\u201d, \u201cprotein\u201d, \u201cbackbone\u201d, or residue numbers "
        "separated by commas",
    "fichier .pdb — protéine, acides nucléiques, lipides, polysaccharides… (laisser vide = ligand "
    "seul en solution)":
        ".pdb file — protein, nucleic acids, lipids, polysaccharides… (leave empty = ligand alone "
        "in solution)",
    "Valeurs communes à plusieurs étapes : thermostat, pas de temps, contraintes de position et "
    "matériel de calcul.":
        "Values shared by several steps: thermostat, time step, position restraints and compute "
        "hardware.",
    "Ouvre une fenêtre plein écran où l'on lance une étape à la fois : préparation, minimisation, "
    "chauffage NVT, équilibrage NPT, production, MM-GBSA. Chaque étape reprend l'état laissé par "
    "la précédente, ce qui permet de vérifier avant de continuer.":
        "Opens a full-screen window where one step is run at a time: preparation, minimisation, "
        "NVT heating, NPT equilibration, production, MM-GBSA. Each step picks up the state the "
        "previous one left, so you can check before carrying on.",
    "Le ligand est paramétré par <b>OpenFF</b> (SMIRNOFF) via OpenFF Interchange. GAFF n'est pas "
    "proposé : il exige AmberTools, qui n'a aucun binaire Windows. La MD de la structure "
    "<b>seule</b> (protéine, acides nucléiques, lipides, polysaccharides) n'a besoin de rien de "
    "tout cela.":
        "The ligand is parameterised by <b>OpenFF</b> (SMIRNOFF) through OpenFF Interchange. GAFF "
        "is not offered: it requires AmberTools, which has no Windows binary. MD of the structure "
        "<b>alone</b> (protein, nucleic acids, lipids, polysaccharides) needs none of this.",
    "Une structure qui sort de minimisation est immobile. Lui donner d'un coup les vitesses\nde "
    "300 K suffit souvent à faire diverger la production : une chaîne un peu tendue, un\nangle du "
    "ligand mal paramétré, et un atome part à l'autre bout de la boîte.\n\nAvec cette option, la "
    "température monte en six paliers pendant que les atomes lourds du\nsoluté sont tenus par un "
    "ressort qu'on desserre à chaque palier : le solvant s'organise\nautour, et plus rien n'est "
    "tendu quand on relâche. Coûte une douzaine de picosecondes.":
        "A structure fresh out of minimisation is motionless. Handing it 300 K velocities all at "
        "once\nis often enough to make production diverge: a slightly strained chain, a badly "
        "parameterised\nligand angle, and an atom shoots to the far side of the box.\n\nWith this "
        "option the temperature rises in six stages while the solute's heavy atoms are\nheld by a "
        "spring that is loosened at each stage: the solvent arranges itself around them,\nand "
        "nothing is strained when the spring is let go. Costs about a dozen picoseconds.",
}


#: Criblage virtuel : les briques, le canevas, les bilans.
CRIBLAGE: Dict[str, str] = {
    "Lilian — criblage virtuel et calcul de propriétés":
        "Lilian — virtual screening and property calculation",
    "Criblage — bilan par bloc": "Screening — report by block",
    "Criblage — console": "Screening — console",
    "Bilan par bloc": "Report by block",
    "Entrée : fichier CSV": "Input: CSV file",
    "Entrées": "Inputs", "Écartées": "Discarded", "Erreurs": "Errors",
    "Difficulté": "Difficulty", "difficulté 1/5": "difficulty 1/5",
    "CSV intermédiaires": "Intermediate CSVs",
    "Fichier des retirées": "File of discarded molecules",
    "Voir les résultats": "View the results",
    "Copier tout": "Copy all",
    "Couper toutes les liaisons": "Cut every link",
    "Lier les blocs proches": "Link nearby blocks",
    "masquer le catalogue": "hide the catalogue",
    "zoom inversé": "inverted zoom",
    "Classer et garder les N meilleures": "Rank and keep the best N",
    "Propriétés physico-chimiques": "Physico-chemical properties",
    "Règle de cinq (Lipinski)": "Rule of five (Lipinski)",
    "Règles de Veber (biodisponibilité orale)": "Veber rules (oral bioavailability)",
    "↶ Annuler (Ctrl+Z)": "↶ Undo (Ctrl+Z)",
    "▶ Lancer le script": "▶ Run the script",
    "⛶ Canevas seul (F11)": "⛶ Canvas only (F11)",
    "reprendre où ça s'était arrêté": "resume where it stopped",
    "instantané — quelques microsecondes par molécule":
        "instant — a few microseconds per molecule",
    "rapide — quelques millisecondes par molécule": "fast — a few milliseconds per molecule",
    "moyen — dixièmes de seconde à secondes par molécule":
        "moderate — tenths of a second to seconds per molecule",
    "lourd — secondes à minutes par molécule": "heavy — seconds to minutes per molecule",
    "très lourd — plusieurs minutes par molécule": "very heavy — several minutes per molecule",
    "criblage : CSV → standardiser → physico-chimie → Lipinski → PAINS → classement → docking":
        "screening: CSV → standardise → physico-chemistry → Lipinski → PAINS → ranking → docking",
    "propriétés : CSV → standardiser → physico-chimie → accessibilité":
        "properties: CSV → standardise → physico-chemistry → accessibility",
    "Place les briques du moins cher au plus cher : un docking lancé avant un filtre de masse "
    "coûte des heures pour rien.":
        "Place the blocks from cheapest to dearest: a docking run before a mass filter costs hours "
        "for nothing.",
    "Entrées, restantes, écartées et erreurs pour chaque brique":
        "Inputs, survivors, discards and errors for each block",
    "Tout ce que le criblage a écrit : avancement, avertissements, plantages":
        "Everything the screening wrote: progress, warnings, crashes",
    "Les molécules retenues, avec toutes les propriétés calculées":
        "The molecules kept, with every property computed",
    "Toutes les molécules, retirées comprises ; les propriétés manquent là où le calcul n'a pas "
    "été fait":
        "Every molecule, dropped ones included; properties are missing where the calculation "
        "was not done",
    "Un fichier par étape : les molécules retirées, la raison du retrait et leur ID, pour les "
    "retrouver dans le fichier d'origine":
        "One file per step: the molecules discarded, why they were discarded and their ID, so they "
        "can be found again in the original file",
    "Tous les fichiers du criblage, avec ce que chacun contient, et de quoi les enregistrer un par "
    "un ou en archive":
        "Every file of the screening, with what each one holds, and a way to save them one by one "
        "or as an archive",
    "Image du canevas entier en 600 dpi — directement utilisable comme figure de « Materials and "
    "Methods »":
        "Image of the whole canvas at 600 dpi — usable as is for a \u201cMaterials and "
        "Methods\u201d figure",
    "Masque les bandes latérales et le catalogue : tout l'écran pour les briques":
        "Hides the side panels and the catalogue: the whole screen for the blocks",
    "Coché : vers le haut on zoome, vers le bas on dézoome (pavé tactile). Décoche si ton matériel "
    "fait l'inverse.":
        "Ticked: scrolling up zooms in, down zooms out (trackpad). Untick if your hardware does "
        "the opposite.",
    "Crée une liaison entre chaque brique et la plus proche à sa droite. Par défaut, aucune brique "
    "n'est liée : les fils se tirent à la main.":
        "Links each block to the nearest one on its right. By default no block is linked: the "
        "wires are drawn by hand.",
    "Chaîne complète (blocs, réglages, bornes, graines) en une ligne : la recoller reconstruit "
    "exactement le même criblage":
        "The whole chain (blocks, settings, bounds, seeds) on one line: pasting it back rebuilds "
        "exactly the same screening",
    "Le fichier doit avoir « ID » en première colonne et « SMILES » en deuxième. Le séparateur est "
    "détecté (virgule, point-virgule ou tabulation). Les lignes dont le SMILES est illisible sont "
    "mises de côté et comptées, jamais supprimées en silence.\n\nDifficulté 1/5 — instantané — "
    "quelques microsecondes par molécule\nCoût : lecture du fichier seulement\n\nGlisse-la sur le "
    "canevas.":
        "The file must have \u201cID\u201d as its first column and \u201cSMILES\u201d as its "
        "second. The separator is detected (comma, semicolon or tab). Rows whose SMILES cannot be "
        "read are set aside and counted, never dropped silently.\n\nDifficulty 1/5 — instant — a "
        "few microseconds per molecule\nCost: reading the file only\n\nDrag it onto the canvas.",
    "Masse molaire ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. Tu peux changer chaque borne, "
    "et choisir combien de violations sont tolérées (l'usage courant en accepte une).\n\n"
    "Difficulté 1/5 — instantané — quelques microsecondes par molécule\nCoût : instantané\n\n"
    "Glisse-la sur le canevas.":
        "Molar mass ≤ 500, logP ≤ 5, donors ≤ 5, acceptors ≤ 10. You can change each bound, and "
        "choose how many violations are tolerated (common practice allows one).\n\nDifficulty 1/5 "
        "— instant — a few microseconds per molecule\nCost: instant\n\nDrag it onto the canvas.",
    "0 ligne(s) affichée(s)": "0 row(s) shown",
    "Catégorie 1/5 — instantané — quelques microsecondes par molécule   (glisse une brique sur le "
    "canevas, ou double-clique dessus)":
        "Category 1/5 — instant — a few microseconds per molecule   (drag a block onto the canvas, "
        "or double-click it)",
}

#: Scan de coordonnées, reproductibilité, moteurs, Info, fichiers.
DIVERS: Dict[str, str] = {
    # --- scan
    "Scan simple — une coordonnée": "Simple scan — one coordinate",
    "Scan 2D — deux coordonnées (surface)": "2D scan — two coordinates (surface)",
    "Scan 1D puis 1D — deux étapes enchaînées": "1D then 1D scan — two steps in sequence",
    "Scan relaxé — choisir les deux atomes": "Relaxed scan — pick the two atoms",
    "Couple BLEU — 1ʳᵉ coordonnée": "BLUE pair — 1st coordinate",
    "Couple ROUGE — 2ᵉ coordonnée": "RED pair — 2nd coordinate",
    "Vous désignerez ensuite DEUX atomes dans la vue 3D.":
        "You will then pick TWO atoms in the 3D view.",
    "12 optimisations sous contrainte.": "12 constrained optimisations.",
    "Une distance varie. Profil d'énergie, animation, et recherche du maximum.":
        "One distance varies. Energy profile, animation, and a search for the maximum.",
    "Les deux distances balayent toute leur grille. Donne une surface d'énergie potentielle, en "
    "carte 2D et en relief 3D, l'une et l'autre exportables.":
        "Both distances sweep their whole grid. Gives a potential energy surface, as a 2D map and "
        "as 3D relief, both exportable.",
    "Un premier scan sur le couple BLEU, puis un second sur le couple ROUGE à partir de la "
    "géométrie d'arrivée. Un seul calcul, un seul graphe, une seule animation.":
        "A first scan on the BLUE pair, then a second on the RED pair starting from the geometry "
        "it ends on. One run, one plot, one animation.",
    # --- reproductibilité
    "<b>Relancer un calcul à l'identique.</b> Colle un ou plusieurs xyz (séparés par une ligne "
    "vide) et le code de calcul. Le code est affiché dans le journal de chaque calcul et via le "
    "bouton « Code » du panneau DFT.":
        "<b>Re-run a calculation exactly.</b> Paste one or more xyz blocks (separated by a blank "
        "line) and the calculation code. The code is shown in each run's log and through the "
        "\u201cCode\u201d button of the quantum panel.",
    "Code de calcul, par exemple : LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,"
    "MAXITER:500,PREOPT:1,XYZ:3fa9c1d0":
        "Calculation code, for example: LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,"
        "MAXITER:500,PREOPT:1,XYZ:3fa9c1d0",
    "3\neau\nO 0.0 0.0 0.117\nH 0.0 0.757 -0.469\nH 0.0 -0.757 -0.469\n\n(laisser vide : on "
    "utilise la molécule actuelle)":
        "3\nwater\nO 0.0 0.0 0.117\nH 0.0 0.757 -0.469\nH 0.0 -0.757 -0.469\n\n(leave empty: the "
        "current molecule is used)",
    # --- moteurs
    "Relevé brut de ce que contient le dossier des moteurs : c'est ce texte qu'il faut envoyer "
    "quand un composant manque":
        "Raw listing of what the engines folder holds: this is the text to send when a component "
        "is missing",
    "Lilian ne trouve pas son dossier <code>engines</code> : tu l'exécutes depuis les sources. Dans "
    "l'installeur Windows tout est déjà là ; depuis les sources, lance une fois <code>python "
    "tools/build_engines.py engines</code> (c'est le script qu'utilise la compilation, à "
    "l'identique).":
        "Lilian cannot find its <code>engines</code> folder: you are running it from source. In "
        "the Windows installer everything is already there; from source, run <code>python "
        "tools/build_engines.py engines</code> once (it is the very script the build uses).",
    "semi-empirique GFN-FF / GFN1 / GFN2": "semi-empirical GFN-FF / GFN1 / GFN2",
    "DFT, HF, MP2, CCSD(T), RMN GIAO": "DFT, HF, MP2, CCSD(T), GIAO NMR",
    "correction de dispersion D3(BJ)": "D3(BJ) dispersion correction",
    "optimisation de géométrie en coordonnées internes":
        "geometry optimisation in internal coordinates",
    "écrans RMN (GIAO)": "NMR shieldings (GIAO)",
    "docking (exécutable embarqué)": "docking (bundled executable)",
    "docking des métalloprotéines (fork de Vina, score personnalisable) — base AutoDock Vina sous "
    "Apache-2.0":
        "metalloprotein docking (a Vina fork with customisable scoring) — AutoDock Vina base under "
        "Apache-2.0",
    "filet de secours : employé seulement si Meeko refuse une structure, ou si PDBFixer est absent":
        "safety net: used only if Meeko refuses a structure, or if PDBFixer is missing",
    "préparation récepteur / ligand en PDBQT (Vina)":
        "receptor / ligand preparation as PDBQT (Vina)",
    "complétion et protonation des structures": "structure completion and protonation",
    "dynamique moléculaire, SMD, umbrella sampling":
        "molecular dynamics, SMD, umbrella sampling",
    "paramétrage des ligands pour la MD": "ligand parameterisation for MD",
    "construction du système MD protéine + ligand": "building the protein + ligand MD system",
    "lecture et analyse des trajectoires": "reading and analysing trajectories",
    "modèle de résidu du ligand pour OpenMM": "ligand residue template for OpenMM",
    "écriture du modèle de résidu (exigé par openmmforcefields)":
        "writing the residue template (required by openmmforcefields)",
    "charges partielles du ligand quand AM1-BCC est indisponible":
        "ligand partial charges when AM1-BCC is unavailable",
    "Manquant": "Missing", "facultatif": "optional", "(facultatif)": "(optional)",
    "Le diagnostic ci-dessous dit où Lilian cherche et ce qu'il trouve réellement. Si tu compiles "
    "sur GitHub, l'artefact <b>Lilian-build-logs</b> contient <code>logs/engines.txt</code> et "
    "<code>engines/BUILD_REPORT.txt</code> : c'est là qu'est écrite la raison exacte.":
        "The diagnostic below says where Lilian looks and what it actually finds. If you build on "
        "GitHub, the <b>Lilian-build-logs</b> artifact holds <code>logs/engines.txt</code> and "
        "<code>engines/BUILD_REPORT.txt</code>: that is where the exact reason is written.",
    # --- Info : boutons de navigation
    "Aller voir le calcul quantique": "Go to the quantum panel",
    "Aller voir le docking": "Go to docking",
    "Aller voir la dynamique": "Go to molecular dynamics",
    "Rapport d'incident…": "Incident report…",
    "Ouvre le panneau de chimie quantique (xtb, PySCF, orbitales, Fukui, IR, scan). "
    "(indisponible : aucune fenêtre principale)":
        "Opens the quantum chemistry panel (xtb, PySCF, orbitals, Fukui, IR, scan). (unavailable: "
        "no main window)",
    "Ouvre le panneau de docking (Vina, smina, poses, interactions). (indisponible : aucune "
    "fenêtre principale)":
        "Opens the docking panel (Vina, smina, poses, interactions). (unavailable: no main window)",
    "Ouvre le panneau de dynamique moléculaire (préparation, équilibrage, production). "
    "(indisponible : aucune fenêtre principale)":
        "Opens the molecular dynamics panel (preparation, equilibration, production). "
        "(unavailable: no main window)",
    "Rassemble en un texte la version, la machine, l'état des moteurs, le dernier calcul lancé et "
    "la fin des journaux. C'est ce qu'il faut joindre pour signaler une panne — et il n'y a aucun "
    "chemin de fichier personnel dedans, seulement des noms.":
        "Gathers into one text the version, the machine, the state of the engines, the last run "
        "started and the tail of the logs. This is what to attach when reporting a fault — and it "
        "holds no personal file path, only names.",
}


#: Fenêtre « Files » : les colonnes et les descriptions de fichiers.
FICHIERS: Dict[str, str] = {
    "Fichier": "File", "Ce que c'est": "What it is", "Taille": "Size", "Rôle": "Role",
    "Comment lire cette figure": "How to read this figure",
    "Tout enregistrer…": "Save all…", "Enregistrer en archive…": "Save as archive…",
    "Résumé du calcul": "Run summary",
    "Code de reproductibilité": "Reproducibility code",
    "Géométrie de départ": "Starting geometry",
    "Géométrie finale": "Final geometry",
    "Géométrie finale (xtb)": "Final geometry (xtb)",
    "Géométrie de l'état de transition": "Transition-state geometry",
    "Chemin de réaction (IRC)": "Reaction path (IRC)",
    "Conformère envoyé au docking": "Conformer sent to docking",
    "Fonction d'onde (Molden)": "Wavefunction (Molden)",
    "Fonction d'onde (ORCA)": "Wavefunction (ORCA)",
    "Fonction d'onde (formatted checkpoint)": "Wavefunction (formatted checkpoint)",
    "Structure 3D (SDF)": "3D structure (SDF)",
    "Structure 3D (MOL2)": "3D structure (MOL2)",
    "Structure pour le docking (PDBQT)": "Structure for docking (PDBQT)",
    "Récepteur préparé": "Prepared receptor",
    "Complexe protéine + pose": "Protein + pose complex",
    "Structure (PDB)": "Structure (PDB)",
    "Toutes les molécules du criblage": "Every molecule of the screening",
    "Molécules retenues": "Molecules kept",
    "Points critiques (QTAIM)": "Critical points (QTAIM)",
    "Poses du docking": "Docking poses",
    "Tableau de valeurs": "Table of values",
    "Système OpenMM": "OpenMM system",
    "Trajectoire": "Trajectory",
    "Grille de densité (carte ESP)": "Density grid (ESP map)",
    "Grille du potentiel (carte ESP)": "Potential grid (ESP map)",
    "Grille volumique": "Volumetric grid",
    "Figure": "Figure", "Modèle 3D": "3D model",
    "Chaîne de criblage": "Screening chain",
    "Travail de figures": "Figure job",
    "Résultat complet (JSON)": "Full result (JSON)",
    "Entrée du moteur": "Engine input",
    "Gradient (format Turbomole)": "Gradient (Turbomole format)",
    "Journal du moteur": "Engine log",
    "Sortie du moteur": "Engine output",
    "Journal": "Log",
    "Coordonnées (XYZ)": "Coordinates (XYZ)",
    # --- les explications
    "Tout ce qui a été employé, en clair : moteur, niveau, base, solvant, charge, graine, "
    "exhaustivité, et le code de reproductibilité. À joindre à un rapport.":
        "Everything that was used, in plain words: engine, level, basis, solvent, charge, seed, "
        "exhaustiveness, and the reproducibility code. Attach this to a report.",
    "Une ligne qui contient tout ce qui change le résultat. Le coller dans Lilian relance le même "
    "calcul à l'identique.":
        "One line holding everything that changes the result. Pasting it into Lilian re-runs the "
        "same calculation exactly.",
    "Les coordonnées telles qu'elles ont été envoyées au moteur.":
        "The coordinates exactly as they were sent to the engine.",
    "Les coordonnées envoyées au moteur.": "The coordinates sent to the engine.",
    "Le résultat de l'optimisation, en ångströms.":
        "The result of the optimisation, in ångströms.",
    "La géométrie optimisée rendue par xtb.": "The optimised geometry returned by xtb.",
    "Le point selle trouvé. À vérifier par les fréquences : un vrai état de transition en a "
    "exactement une imaginaire. C'est aussi le point de départ à reprendre pour un calcul DFT, car "
    "un col GFN2 donne la topologie du chemin, pas une barrière de référence.":
        "The saddle point found. Check it with the frequencies: a true transition state has "
        "exactly one imaginary frequency. It is also the starting point to carry over to a DFT "
        "run, since a GFN2 col gives the topology of the path, not a reference barrier.",
    "La descente du col des deux côtés, une image par pas. C'est elle qui dit sur le col de "
    "QUELLE réaction on se trouve : une fréquence imaginaire prouve un col, pas lequel. S'ouvre "
    "comme une animation dans VMD ou PyMOL.":
        "The descent from the col on both sides, one frame per step. This is what says WHICH "
        "reaction's col you are on: an imaginary frequency proves a col, not which one. Opens as "
        "an animation in VMD or PyMOL.",
    "La géométrie exacte d'un conformère avant son docking.":
        "The exact geometry of a conformer before it was docked.",
    "Les orbitales et la base. C'est le fichier à ouvrir dans Multiwfn, Avogadro ou GaussView pour "
    "refaire les orbitales, l'ESP ou une analyse QTAIM de son côté.":
        "The orbitals and the basis set. This is the file to open in Multiwfn, Avogadro or "
        "GaussView to redo the orbitals, the ESP or a QTAIM analysis yourself.",
    "Les orbitales et la base, lisibles par Multiwfn, Avogadro ou GaussView.":
        "The orbitals and the basis set, readable by Multiwfn, Avogadro or GaussView.",
    "Fichier binaire d'orbitales d'ORCA.": "ORCA's binary orbital file.",
    "Orbitales au format texte de Gaussian, lisible par la plupart des analyseurs.":
        "Orbitals in Gaussian's text format, readable by most analysers.",
    "Géométrie avec les ordres de liaison. S'ouvre dans PyMOL, Discovery Studio, Avogadro.":
        "Geometry with bond orders. Opens in PyMOL, Discovery Studio, Avogadro.",
    "Géométrie avec types d'atomes et charges.": "Geometry with atom types and charges.",
    "Récepteur ou ligand au format d'AutoDock, avec les types d'atomes et les torsions.":
        "Receptor or ligand in AutoDock's format, with atom types and torsions.",
    "La protéine après complétion et protonation : c'est ELLE qui a servi au docking, et non le "
    "fichier d'origine.":
        "The protein after completion and protonation: THIS is what was docked, not the original "
        "file.",
    "Protéine préparée et meilleure pose dans un seul fichier.":
        "Prepared protein and best pose in a single file.",
    "Coordonnées au format PDB.": "Coordinates in PDB format.",
    "Chaque molécule avec ses valeurs ET la raison exacte de sa sortie, s'il y en a une. C'est le "
    "fichier qui permet de défendre un filtre : rien n'est écarté en silence.":
        "Every molecule with its values AND the exact reason it was dropped, if it was. This is "
        "the file that lets a filter be defended: nothing is discarded silently.",
    "Celles qui ont passé toute la chaîne de filtres.":
        "Those that made it through the whole chain of filters.",
    "Un point critique par ligne, avec sa position, sa nature, ρ, ∇²ρ et l'énergie d'Espinosa. Les "
    "positions sont en ångströms, les dérivées en unités atomiques.":
        "One critical point per row, with its position, its type, ρ, ∇²ρ and the Espinosa energy. "
        "Positions are in ångströms, derivatives in atomic units.",
    "Chaque pose avec son score, son conformère et sa molécule, avant l'analyse topologique.":
        "Each pose with its score, its conformer and its molecule, before the topological "
        "analysis.",
    "Les nombres, séparés par des virgules ou des points-virgules.":
        "The numbers, separated by commas or semicolons.",
    "Le système sérialisé : champ de force, contraintes, barostat. Avec le PDB de départ, il "
    "suffit à refaire la trajectoire avec n'importe quel OpenMM.":
        "The serialised system: force field, constraints, barostat. With the starting PDB it is "
        "enough to redo the trajectory with any OpenMM.",
    "Les positions au cours du temps, lisibles par VMD, PyMOL ou MDAnalysis.":
        "The positions over time, readable by VMD, PyMOL or MDAnalysis.",
    "La densité électronique sur la grille fine : c'est elle qui donne la FORME de la surface "
    "d'isodensité sur laquelle le potentiel est peint.":
        "The electron density on the fine grid: this is what gives the SHAPE of the isodensity "
        "surface the potential is painted on.",
    "Le potentiel électrostatique sur la grille grossière, en unités atomiques. Il varie lentement "
    "et se contente d'une grille plus lâche, puis il est interpolé sur la surface. Multiplier par "
    "627,5095 pour l'avoir en kcal/mol.":
        "The electrostatic potential on the coarse grid, in atomic units. It varies slowly and a "
        "looser grid is enough, then it is interpolated onto the surface. Multiply by 627.5095 to "
        "get kcal/mol.",
    "Valeurs sur une grille 3D (densité, potentiel, Fukui).":
        "Values on a 3D grid (density, potential, Fukui).",
    "Image produite par le calcul.": "Image produced by the run.",
    "Surface ou molécule en 3D, ouvrable dans PowerPoint, Word ou un navigateur.":
        "Surface or molecule in 3D, openable in PowerPoint, Word or a browser.",
    "Les blocs, leurs réglages et leurs bornes, dans l'ordre. C'est de quoi refaire le même "
    "criblage ailleurs.":
        "The blocks, their settings and their bounds, in order. Enough to redo the same screening "
        "elsewhere.",
    "Ce qu'il faut pour refaire les figures d'une pose : région QM, points critiques, plan de "
    "projection et réglages. C'est lui que lit le bouton « Personnaliser cette figure ».":
        "What is needed to redo a pose's figures: QM region, critical points, projection plane and "
        "settings. This is what the \u201cCustomise this figure\u201d button reads.",
    "Tout ce que Lilian a retenu du calcul. C'est ce fichier qui permet de rouvrir le résultat "
    "sans rien relancer.":
        "Everything Lilian kept from the run. This is the file that lets a result be reopened "
        "without running anything again.",
    "Le fichier d'entrée exact donné au moteur.": "The exact input file given to the engine.",
    "Énergie et dérivées premières d'un pas d'optimisation. Coordonnées en bohr, gradient en "
    "hartree par bohr.":
        "Energy and first derivatives of one optimisation step. Coordinates in bohr, gradient in "
        "hartree per bohr.",
    "Ce que le moteur a écrit pendant le calcul, mot pour mot.":
        "What the engine wrote during the run, word for word.",
    "La sortie brute du moteur de calcul.": "The raw output of the compute engine.",
    "Journal d'exécution.": "Execution log.",
    "Géométrie en ångströms.": "Geometry in ångströms.",
}

#: Réglages de figure du dock QTAIM/MM.
REGLAGES_FIGURES: Dict[str, str] = {
    "Valeurs par défaut": "Default values",
    "Ces réglages ne concernent que « Diagramme NCI ». Chaque figure a les siens.":
        "These settings apply only to \u201cNCI diagram\u201d. Each figure has its own.",
    "Bandes des trois domaines": "Bands of the three domains",
    "Couleur par signe de λ₂": "Colour by the sign of λ₂",
    "Densité maximale": "Maximum density",
    "Gradient réduit maximal": "Maximum reduced gradient",
    "Nombre de points tirés": "Number of points drawn",
    "Attractif, van der Waals, stérique, en fond.":
        "Attractive, van der Waals, steric, in the background.",
    "Bleu, vert, rouge. Décoché, tout est gris et seule la forme du nuage reste.":
        "Blue, green, red. Unticked, everything is grey and only the shape of the cloud remains.",
    "En u.a. Les interactions non covalentes vivent en dessous de 0,05 ; au-delà on entre dans le "
    "covalent, qui n'a rien à faire sur ce diagramme.":
        "In a.u. Non-covalent interactions live below 0.05; above that you enter covalent "
        "territory, which has no place on this diagram.",
    "Sans unité. Au-delà de 2, on ne voit plus que le nuage de fond ; en dessous de 0,5, les "
    "pointes sont coupées.":
        "Dimensionless. Above 2 only the background cloud is visible; below 0.5 the spikes are cut "
        "off.",
    "Le diagramme échantillonne un volume : plus de points donne un nuage plus net et coûte "
    "proportionnellement.":
        "The diagram samples a volume: more points give a cleaner cloud and cost proportionally "
        "more.",
    "Le même graphe, en trois dimensions, qu'on tourne à la souris.\nUn graphe projeté superpose "
    "des atomes, et le plan calculé automatiquement est le moins\nmauvais en moyenne — pas "
    "forcément celui qui montre le contact dont tu veux parler.\nTourne jusqu'à l'angle qui dit "
    "quelque chose, puis refais la figure 2D sous cet angle.":
        "The same graph, in three dimensions, turned with the mouse.\nA projected graph overlaps "
        "atoms, and the automatically computed plane is the least bad\non average — not "
        "necessarily the one that shows the contact you want to discuss.\nTurn it to the angle "
        "that says something, then redo the 2D figure at that angle.",
    "Tous les fichiers de cette pose, avec ce que chacun contient : fonction d'onde, points "
    "critiques, grilles, figures, et le résumé du calcul. De quoi refaire l'analyse ailleurs.":
        "Every file of this pose, with what each one holds: wavefunction, critical points, grids, "
        "figures, and the run summary. Enough to redo the analysis elsewhere.",
}

#: Textes vraiment manquants, relevés au dernier passage.
DERNIERS: Dict[str, str] = {
    "Le point simple et la recherche des points critiques sont les deux parties lourdes, et "
    "toutes deux se répartissent sur plusieurs cœurs. <b>Automatique</b> prend tous les cœurs sauf "
    "un, pour que la machine reste utilisable pendant le calcul. Sur une machine partagée ou si tu "
    "veux continuer à travailler, mets une valeur plus basse ; au-delà du nombre de cœurs "
    "physiques, rien n'est gagné.":
        "The single point and the search for critical points are the two heavy parts, and both "
        "spread across several cores. <b>Automatic</b> takes every core but one, so the machine "
        "stays usable while the run goes on. On a shared machine, or if you want to keep working, "
        "set a lower value; beyond the number of physical cores nothing is gained.",
    "pH auquel le récepteur est protoné avant toute chose.\n\nUne structure cristallographique ne "
    "contient presque jamais d'hydrogènes : les rayons X ne\nles voient pas. PDBFixer les ajoute, "
    "et l'état des chaînes acides et basiques — aspartate,\nglutamate, histidine, lysine — dépend "
    "du pH choisi.\n\nLa région quantique est découpée dans ce récepteur protoné. En QTAIM, cela "
    "décide de\nl'existence même des liaisons hydrogène du site.":
        "pH at which the receptor is protonated before anything else.\n\nA crystallographic "
        "structure almost never contains hydrogens: X-rays do not\nsee them. PDBFixer adds them, "
        "and the state of the acidic and basic chains — aspartate,\nglutamate, histidine, lysine — "
        "depends on the pH chosen.\n\nThe quantum region is cut out of this protonated receptor. "
        "In QTAIM, that decides the\nvery existence of the site's hydrogen bonds.",
    "Vina ne balaie pas la boîte : il lance plusieurs recherches INDÉPENDANTES, chacune partant "
    "d'une orientation tirée au sort et descendant vers le minimum le plus proche, puis garde les "
    "meilleures. L'exhaustivité est le NOMBRE DE CES DÉPARTS. Avec peu de départs on trouve le "
    "minimum de la région où l'on est tombé, et deux exécutions de la même molécule peuvent rendre "
    "deux poses différentes ; en multipliant les départs, la probabilité de manquer le meilleur "
    "mode diminue. Ce n'est donc ni une finesse de grille ni une précision d'énergie : la fonction "
    "de score ne change pas, seule la recherche est plus large.<br><b>8</b> est la valeur par "
    "défaut de Vina et suffit pour un ligand ordinaire — moins d'une dizaine de liaisons "
    "tournantes, poche bien définie. <b>16 à 32</b> pour un ligand souple ou une poche ouverte, et "
    "quand on veut que deux exécutions donnent la même réponse. Le temps croît à peu près "
    "proportionnellement : de 8 à 32, c'est quatre fois plus long.":
        "Vina does not sweep the box: it launches several INDEPENDENT searches, each starting from "
        "a randomly drawn orientation and descending to the nearest minimum, then keeps the best "
        "ones. Exhaustiveness is the NUMBER OF THESE STARTS. With few starts you find the minimum "
        "of whichever region you landed in, and two runs of the same molecule can return two "
        "different poses; multiplying the starts lowers the chance of missing the best mode. So it "
        "is neither a grid resolution nor an energy accuracy: the scoring function does not "
        "change, only the search is wider.<br><b>8</b> is Vina's default and is enough for an "
        "ordinary ligand — fewer than about ten rotatable bonds, a well-defined pocket. "
        "<b>16 to 32</b> for a flexible ligand or an open pocket, and when you want two runs to "
        "give the same answer. The time grows roughly in proportion: from 8 to 32 is four times "
        "longer.",
    "Repart de l'image juste avant le sommet et refait 50 images jusqu'à celle juste après : le "
    "maximum est alors connu au millième d'ångström.":
        "Restarts from the frame just before the top and redoes 50 frames up to the one just "
        "after: the maximum is then known to a thousandth of an ångström.",
    "Un point critique par ligne, avec sa position, sa nature, ρ, ∇²ρ et l'énergie d'Espinosa. Les "
    "positions sont en ångströms, les dérivées en unités atomiques.":
        "One critical point per row, with its position, its type, ρ, ∇²ρ and the Espinosa energy. "
        "Positions are in ångströms, derivatives in atomic units.",
    # --- menus et fenêtre principale
    "Bâtons": "Sticks", "Équilibre  ⇌": "Equilibrium  ⇌",
    "Copier l'image (600 dpi)": "Copy image (600 dpi)",
    "Exporter en .xyz": "Export as .xyz",
    "Nouveau projet (.lilian)": "New project (.lilian)",
    "Ouvrir un projet (.lilian)": "Open project (.lilian)",
    "Ouvrir un fichier (.mol, .sdf, .xyz, .pdb, .lilian)":
        "Open a file (.mol, .sdf, .xyz, .pdb, .lilian)",
    "Décocher pour revenir au rendu logiciel. État : indisponible":
        "Untick to fall back to software rendering. State: unavailable",
    "contexte OpenGL refusé par le système": "OpenGL context refused by the system",
    # --- couleurs
    "<i>Colorer un élément agit aussi sur les atomes dessinés plus tard, et sur les images et "
    "modèles 3D exportés.</i>":
        "<i>Colouring an element also affects atoms drawn later, and exported images and 3D "
        "models.</i>",
}

#: Morceaux traduits À L'INTÉRIEUR d'un texte fabriqué pendant l'exécution. Une phrase composée
#: — « 6 résidu(s) », « 0 atome(s) sélectionné(s) », la liste des moteurs manquants — ne peut pas
#: figurer en entier dans un dictionnaire : son contenu change à chaque appel. Ses morceaux fixes,
#: eux, se retrouvent.
MORCEAUX_PANNEAUX: Dict[str, str] = {
    " résidu(s)": " residue(s)",
    " atome(s) sélectionné(s)": " atom(s) selected",
    " molécule(s)": " molecule(s)",
    " conformère(s)": " conformer(s)",
    " ligne(s) affichée(s)": " row(s) shown",
    "Couleur : ": "Colour: ",
    "Manquant : ": "Missing: ",
    "(facultatif)": "(optional)",
    "semi-empirique ": "semi-empirical ",
    "correction de dispersion ": "dispersion correction ",
    "optimisation de géométrie en coordonnées internes":
        "geometry optimisation in internal coordinates",
    "écrans RMN (GIAO)": "NMR shieldings (GIAO)",
    "docking (exécutable embarqué)": "docking (bundled executable)",
    "docking des métalloprotéines (fork de Vina, score personnalisable) — base AutoDock Vina sous ":
        "metalloprotein docking (a Vina fork with customisable scoring) — AutoDock Vina base under ",
    "filet de secours : employé seulement si Meeko refuse une structure, ou si PDBFixer est absent":
        "safety net: used only if Meeko refuses a structure, or if PDBFixer is missing",
    "préparation récepteur / ligand en PDBQT (Vina)":
        "receptor / ligand preparation as PDBQT (Vina)",
    "complétion et protonation des structures": "structure completion and protonation",
    "dynamique moléculaire, SMD, umbrella sampling": "molecular dynamics, SMD, umbrella sampling",
    "paramétrage des ligands pour la MD": "ligand parameterisation for MD",
    "construction du système MD protéine + ligand": "building the protein + ligand MD system",
    "lecture et analyse des trajectoires": "reading and analysing trajectories",
    "modèle de résidu du ligand pour OpenMM": "ligand residue template for OpenMM",
    "écriture du modèle de résidu (exigé par openmmforcefields)":
        "writing the residue template (required by openmmforcefields)",
    "charges partielles du ligand quand AM1-BCC est indisponible":
        "ligand partial charges when AM1-BCC is unavailable",
    "Orbitales moléculaires": "Molecular orbitals",
    "Carte ESP": "ESP map",
    "Fukui (lobes f⁺ f⁻)": "Fukui (f⁺ f⁻ lobes)",
    "Spectre IR": "IR spectrum",
    "Spectre RMN": "NMR spectrum",
    "Spectre UV-visible": "UV-visible spectrum",
    "QTAIM (points critiques)": "QTAIM (critical points)",
    "Charges atomiques": "Atomic charges",
    "Géométrie optimisée": "Optimised geometry",
    " (demande ": " (requires ",
    "Le diagnostic ci-dessous dit où Lilian cherche et ce qu'il trouve réellement.":
        "The diagnostic below says where Lilian looks and what it actually finds.",
    "Si tu compiles sur GitHub, l'artefact ": "If you build on GitHub, the ",
    "État : ": "State: ", "État : indisponible": "State: unavailable",

    "Décocher pour revenir au rendu logiciel.": "Untick to return to software rendering.",
    # --- fiche de réglages, phrase bâtie avec le nom de la figure
    "Ces réglages ne concernent que « ": "These settings apply only to \u201c",
    " ». Chaque figure a les siens.": "\u201d. Each figure has its own.",
    # --- briques du criblage, infobulle bâtie à l'exécution
    "Difficulté ": "Difficulty ",
    "Coût : ": "Cost: ",
    "Glisse-la sur le canevas.": "Drag it onto the canvas.",
    # Les infobulles des briques sont faites de PARAGRAPHES assemblés : `tr_riche` les traite ligne
    # par ligne, donc c'est le paragraphe seul qui doit figurer ici, et non l'infobulle entière —
    # celle-ci change dès qu'un réglage change, et ne correspondrait jamais.
    "Le fichier doit avoir « ID » en première colonne et « SMILES » en deuxième. Le séparateur est "
    "détecté (virgule, point-virgule ou tabulation). Les lignes dont le SMILES est illisible sont "
    "mises de côté et comptées, jamais supprimées en silence.":
        "The file must have \u201cID\u201d as its first column and \u201cSMILES\u201d as its "
        "second. The separator is detected (comma, semicolon or tab). Rows whose SMILES cannot be "
        "read are set aside and counted, never dropped silently.",
    "Masse molaire ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. Tu peux changer chaque borne, "
    "et choisir combien de violations sont tolérées (l'usage courant en accepte une).":
        "Molar mass ≤ 500, logP ≤ 5, donors ≤ 5, acceptors ≤ 10. You can change each bound, and "
        "choose how many violations are tolerated (common practice allows one).",
    # Morceaux GÉNÉRIQUES, utiles quel que soit l'ordre d'application : un morceau plus court
    # appliqué avant (« microsecondes » → « microseconds ») laissait le reste de la phrase en
    # français, et la phrase n'était alors plus reconnaissable par son entrée complète.
    " par molécule": " per molecule",
    "microsecondes": "microseconds", "millisecondes": "milliseconds",
    "dixièmes de seconde à secondes": "tenths of a second to seconds",
    "secondes à minutes": "seconds to minutes",
    "plusieurs minutes": "several minutes",
    "instantané — quelques microsecondes par molécule": "instant — a few microseconds per molecule",
    "instantané : tout est calculé en un passage RDKit":
        "instant: everything is computed in a single RDKit pass",
    "lecture du fichier seulement": "reading the file only",
    "Liaisons rotables ≤ 10 et TPSA ≤ 140 Å².": "Rotatable bonds ≤ 10 and TPSA ≤ 140 Å².",
    "Trie les molécules restantes sur une colonne et n'en garde que les N premières. À placer "
    "juste avant un bloc coûteux.":
        "Sorts the remaining molecules on one column and keeps only the first N. To be placed just "
        "before an expensive block.",
    "Coche les grandeurs à calculer. Pour imposer une restriction, coche « filtrer » : les bornes "
    "minimale et maximale apparaissent alors à côté de la grandeur. Une molécule hors bornes est "
    "écartée et la raison est écrite dans la colonne « écartée par ».":
        "Tick the quantities to compute. To impose a restriction, tick \u201cfilter\u201d: the "
        "lower and upper bounds then appear beside the quantity. A molecule outside the bounds is "
        "discarded and the reason is written in the \u201cdiscarded by\u201d column.",
}



#: Textes PEINTS (QPainter.drawText) et CHAÎNES DE FORMAT remplies à l'exécution.
#:
#: Ni les uns ni les autres ne sont le texte d'un widget : le parcours de l'arbre ne les voit pas.
#: Les premiers sont tracés à chaque repeinture ; les secondes produisent un texte différent à
#: chaque appel, si bien que seul le FORMAT peut figurer ici. Les deux sont traduits à la source par
#: `_tr(...)`, juste avant d'être tracés ou remplis. Les marques de format (%s, %d, %.2f) sont
#: reprises telles quelles, et DANS LE MÊME ORDRE : les inverser poserait les valeurs aux mauvais
#: endroits.
PEINTS: Dict[str, str] = {
    # --- axes et légendes de figures
    "Nombre d'onde (cm⁻¹)": "Wavenumber (cm⁻¹)",
    "Intensité IR (km·mol⁻¹)": "IR intensity (km·mol⁻¹)",
    "gradient réduit s": "reduced gradient s",
    "ρ au point critique (u.a.)": "ρ at the critical point (a.u.)",
    "ΔE (kJ/mol)": "ΔE (kJ/mol)",
    "%.1f Å ↔ %.1f Å dans le plan du contact": "%.1f Å ↔ %.1f Å in the plane of the contact",
    "Surface d'isodensité ρ = %.3f u.a.": "Isodensity surface ρ = %.3f a.u.",
    "%d triangles · pas de grille %.2f Å": "%d triangles · grid step %.2f Å",
    "liaisons hydrogène seules — %d contact%s écarté%s":
        "hydrogen bonds only — %d contact%s discarded%s",
    "ligand en couleurs usuelles, contour sombre · site en vert, d'autant plus foncé que l'élément "
    "est électronégatif":
        "ligand in the usual colours with a dark outline · site in green, the darker the more "
        "electronegative the element",
    "chaque axe est normalisé sur les molécules comparées et orienté « vers l'extérieur = "
    "meilleur » · les rayons se comparent entre molécules, jamais entre axes":
        "each axis is normalised over the molecules compared and oriented \u201coutward = "
        "better\u201d · radii compare between molecules, never between axes",
    # --- écrans vides
    "Lance « Optimisation + fréquences »": "Run \u201cOptimisation + frequencies\u201d",
    "Scan relaxé : choisis deux atomes, puis lance le calcul.":
        "Relaxed scan: pick two atoms, then start the run.",
    "Aucun plan : choisis-en un dans le panneau.": "No plane: pick one in the panel.",
    "calcul…": "computing…",
    "Aucune grille à afficher.": "No grid to show.",
    "Aucune interaction à afficher.\nLance un docking puis choisis une pose.":
        "No interaction to show.\nRun a docking, then pick a pose.",
    "Lance une simulation pour voir les courbes.": "Run a simulation to see the curves.",
    "Molécule vide — outil Dessiner (crayon), puis clique ici":
        "Empty molecule — Draw tool (pencil), then click here",
    "Choisis un élément à gauche ou un cycle à droite, puis clique ici":
        "Pick an element on the left or a ring on the right, then click here",
    "Clique un coin, puis le coin opposé.\nÉchap annule.":
        "Click one corner, then the opposite one.\nEsc cancels.",
    "%d × %d px  →  %d × %d à 600 dpi": "%d × %d px  →  %d × %d at 600 dpi",
    "verrouillée": "locked",
    "Dessiner avec": "Draw with",
    "Canevas vide.\n\nChoisis une catégorie à gauche, puis glisse une brique depuis le catalogue.\n"
    "Double-clic sur une brique = ses réglages. Suppr = la retirer. Ctrl+Z = annuler.\n"
    "Tire un fil depuis le tenon droit d'une brique vers la suivante pour les lier.":
        "Empty canvas.\n\nPick a category on the left, then drag a block from the catalogue.\n"
        "Double-click a block = its settings. Del = remove it. Ctrl+Z = undo.\n"
        "Drag a wire from a block's right stud to the next one to link them.",
    "%d centre(s) asymétrique(s) sans configuration précisée : trace une liaison en coin pour "
    "choisir l'énantiomère.":
        "%d stereocentre(s) with no configuration given: draw a wedge bond to choose the "
        "enantiomer.",
    # --- calcul quantique
    "⚠ <b>%d vraie(s) fréquence(s) imaginaire(s)</b> : %s — la structure n'est pas un minimum : "
    "c'est un point selle (état de transition) ou un conformère mal placé. Le bouton orange "
    "ci-dessous déforme la géométrie le long du mode le plus bas et relance le calcul.":
        "⚠ <b>%d genuine imaginary frequency/frequencies</b>: %s — the structure is not a minimum: "
        "it is a saddle point (transition state) or a badly placed conformer. The orange button "
        "below distorts the geometry along the lowest mode and restarts the run.",
    "✔ Aucune fréquence imaginaire : minimum local confirmé.":
        "✔ No imaginary frequency: local minimum confirmed.",
    "<b>%d mode(s) mou(s)</b> : %s. Ce ne sont <b>pas</b> de vraies fréquences imaginaires et il "
    "n'y a rien à corriger : en dessous de %d cm⁻¹ en valeur absolue, le signe d'une fréquence "
    "n'est plus significatif. Cela vient d'une coordonnée très plate — pseudo-rotation d'un cycle "
    "(le cyclopentane en est l'exemple classique), rotation libre d'un méthyle, ou mouvement "
    "relatif de plusieurs molécules posées côte à côte. « Suivre le mode imaginaire » n'y change "
    "rien, par construction : la déformation revient à une structure équivalente. Pour les faire "
    "disparaître il faut une grille et une convergence plus serrées (option <i>tight</i>), ou un "
    "niveau de calcul supérieur.":
        "<b>%d soft mode(s)</b>: %s. These are <b>not</b> genuine imaginary frequencies and there "
        "is nothing to fix: below %d cm⁻¹ in absolute value the sign of a frequency is no longer "
        "meaningful. It comes from a very flat coordinate — ring pseudo-rotation (cyclopentane is "
        "the classic example), free rotation of a methyl group, or the relative motion of several "
        "molecules sitting side by side. \u201cFollow the imaginary mode\u201d changes nothing "
        "here, by construction: the distortion leads back to an equivalent structure. Making them "
        "go away takes a tighter grid and convergence (the <i>tight</i> option), or a higher level "
        "of theory.",
    "<b>%s</b><br>%s<br><i>Indisponible en semi-empirique.</i>":
        "<b>%s</b><br>%s<br><i>Not available in semi-empirical mode.</i>",
    "<b>Désigne deux atomes</b> dans la vue 3D : ceux dont la distance va varier. Ils se cerclent "
    "de bleu et la distance actuelle s'affiche ici.":
        "<b>Pick two atoms</b> in the 3D view: the ones whose distance will vary. They are ringed "
        "in blue and the current distance is shown here.",
    "<b>Désigne d'abord les DEUX atomes du couple bleu</b> dans la vue 3D (première coordonnée). "
    "Dès qu'ils sont choisis, le couple ROUGE prend la suite automatiquement.":
        "<b>First pick the TWO atoms of the blue pair</b> in the 3D view (first coordinate). As "
        "soon as they are chosen, the RED pair follows automatically.",
    "Atomes choisis : <b>%s</b> et <b>%s</b> — distance actuelle <b>%.3f Å</b>. Indique la "
    "distance finale, puis lance le scan.":
        "Atoms picked: <b>%s</b> and <b>%s</b> — current distance <b>%.3f Å</b>. Give the final "
        "distance, then start the scan.",
    "Modifier la configuration  (%s · %s)": "Change the configuration  (%s · %s)",
    "Multiplicité corrigée à %d avant le lancement.":
        "Multiplicity corrected to %d before starting.",
    "Fichier d'orbitales illisible :": "Orbital file unreadable:",
    "occupées). HOMO et LUMO sont au milieu de la liste ; choisis-en une et les lobes se dessinent "
    "en 3D (bleu = amplitude positive, rouge = négative).":
        "occupied). HOMO and LUMO are in the middle of the list; pick one and the lobes are drawn "
        "in 3D (blue = positive amplitude, red = negative).",
    "Lobes de <b>%s</b> à l'isovaleur %.4f — %d maillage(s), %d triangles.%s":
        "Lobes of <b>%s</b> at isovalue %.4f — %d mesh(es), %d triangles.%s",
    "Échelle de <b>%+.0f</b> à <b>%+.0f kcal/mol</b> — %d bandes, %d triangles, isovaleur "
    "%.4f e/bohr³.<br>Grille du calcul : %s points, pas %.3f Å.":
        "Scale from <b>%+.0f</b> to <b>%+.0f kcal/mol</b> — %d bands, %d triangles, isovalue "
        "%.4f e/bohr³.<br>Grid of the run: %s points, step %.3f Å.",
    ") : bleu = valeur positive, rouge = négative (saturation à ±":
        "): blue = positive value, red = negative (saturated at ±",
    ": bleu = positif, rouge = négatif (saturation à ±":
        ": blue = positive, red = negative (saturated at ±",
    "Grille %d × %d = %d images ; de <b>%.1f</b> à <b>%+.1f kcal/mol</b> par rapport au premier "
    "point (%.1f à %+.1f kJ/mol) ; optimisations convergées : %s, non convergées : %s":
        "Grid %d × %d = %d frames; from <b>%.1f</b> to <b>%+.1f kcal/mol</b> relative to the first "
        "point (%.1f to %+.1f kJ/mol); optimisations converged: %s, not converged: %s",
    "%d images, %.2f → %.2f Å ; barrière ≈ <b>%.1f kJ/mol</b> (%.1f kcal/mol) ; optimisations "
    "convergées : %s, non convergées : %s%s":
        "%d frames, %.2f → %.2f Å; barrier ≈ <b>%.1f kJ/mol</b> (%.1f kcal/mol); optimisations "
        "converged: %s, not converged: %s%s",
    "Affinage : sommet repéré vers <b>%.3f Å</b> (%.1f kJ/mol). Nouveau scan de <b>%.3f</b> à "
    "<b>%.3f Å</b> en 50 images.":
        "Refinement: top located near <b>%.3f Å</b> (%.1f kJ/mol). New scan from <b>%.3f</b> to "
        "<b>%.3f Å</b> in 50 frames.",
    "Le premier point du scan sera la géométrie actuelle : c'est lui qui servira de zéro aux "
    "énergies relatives.":
        "The first point of the scan will be the current geometry: it is the zero of the relative "
        "energies.",
    "■ Arrêter l'animation": "■ Stop the animation",
}

#: Suite : docking, dynamique, RMN, criblage, QTAIM 3D, dock QTAIM/MM.
PEINTS.update({
    # --- docking
    "<b>Redocking %s</b> — écart à la pose cristallographique : <b>%.2f Å</b> sur les atomes "
    "lourds, <b>%s</b> hydrogènes compris. %s":
        "<b>Redocking %s</b> — deviation from the crystallographic pose: <b>%.2f Å</b> on heavy "
        "atoms, <b>%s</b> including hydrogens. %s",
    "Analyse des interactions impossible :": "Interaction analysis not possible:",
    "Complexe écrit : %s (%d atomes de ligand).": "Complex written: %s (%d ligand atoms).",
    "Image enregistrée : %s": "Image saved: %s",
    "Tableau enregistré : %s": "Table saved: %s",
    "Une seule pose : rien à comparer.": "Only one pose: nothing to compare.",
    "Échec — le journal ci-dessous dit à quelle étape.":
        "Failed — the log below says at which step.",
    "Modèle 3D enregistré : %s (%d triangles). Il s'ouvre directement dans PowerPoint, Word ou "
    "l'explorateur Windows.":
        "3D model saved: %s (%d triangles). It opens directly in PowerPoint, Word or Windows "
        "Explorer.",
    "Score du moteur, en kcal/mol%s. Plus il est négatif, meilleur est l'ajustement.":
        "The engine's score, in kcal/mol%s. The more negative, the better the fit.",
    "RMSD entre poses (Å, atomes lourds)": "RMSD between poses (Å, heavy atoms)",
    "Critères employés : liaison H ≤": "Criteria used: H bond ≤",
    "Å et angle ≥": "Å and angle ≥", "Å ; halogène ≤": "Å; halogen ≤", "Å ; métal ≤": "Å; metal ≤",
    "Å. Les liaisons hydrogène dont l'angle n'a pas pu être vérifié (pas d'hydrogène explicite) "
    "sont signalées dans la dernière colonne.":
        "Å. Hydrogen bonds whose angle could not be checked (no explicit hydrogen) are flagged in "
        "the last column.",
    # --- dynamique
    "%s terminée en %s.%s": "%s finished in %s.%s",
    "Échec de « %s » : %s": "\u201c%s\u201d failed: %s",
    "écoulé %s": "elapsed %s", "écoulé %s — reste ≈ %s": "elapsed %s — about %s left",
    "journal enregistré : %s": "log saved: %s", "journal non enregistré : %s": "log not saved: %s",
    "Terminé en": "Finished in", "s — onglets « Courbes » et « Rapport ».":
        "s — \u201cCurves\u201d and \u201cReport\u201d tabs.",
    "Vérification des moteurs…": "Checking the engines…",
    "Ligand détecté : %s %s%s": "Ligand detected: %s %s%s",
    "⚠ %.1f fs est au-delà de ce que la répartition de masse permet (4 fs).":
        "⚠ %.1f fs is beyond what mass repartitioning allows (4 fs).",
    "⚠ %.1f fs sans répartition de masse des hydrogènes : la trajectoire divergera. Reviens à 2 fs, "
    "ou coche « HMR » ci-dessous ET refais la Préparation — l'alourdissement se décide à la "
    "construction du système.":
        "⚠ %.1f fs without hydrogen mass repartitioning: the trajectory will diverge. Go back to "
        "2 fs, or tick \u201cHMR\u201d below AND redo the Preparation — the extra mass is decided "
        "when the system is built.",
    # --- RMN
    "Calcul lancé : %s, %s%s.": "Run started: %s, %s%s.",
    "Terminé : %d signal(s). Référence : %s.": "Finished: %d signal(s). Reference: %s.",
    "Enregistré : %s": "Saved: %s",
    "Décalage %s réglé à %+.2f ppm d'après ta mesure. Relance le calcul pour l'appliquer.":
        "Offset %s set to %+.2f ppm from your measurement. Restart the run to apply it.",
    "Référence TMS déjà en cache pour ce niveau et ce milieu :":
        "TMS reference already cached for this level and medium:",
    "Proton échangeable (%s) : son déplacement réel vient surtout des liaisons hydrogène entre "
    "molécules, absentes d'un calcul sur molécule isolée. Compte plusieurs ppm d'écart, et utilise "
    "« Calibrer les H échangeables… » pour recaler sur une valeur mesurée dans TES conditions.":
        "Exchangeable proton (%s): its real shift comes mostly from hydrogen bonds between "
        "molecules, absent from a calculation on an isolated molecule. Expect several ppm of "
        "deviation, and use \u201cCalibrate exchangeable H…\u201d to rescale against a value "
        "measured under YOUR conditions.",
    "Écrit chaque déplacement à côté de son atome dans la vue 3D. Les valeurs disparaissent aussi "
    "quand on referme ce panneau":
        "Writes each shift beside its atom in the 3D view. The values also disappear when this "
        "panel is closed",
    # --- criblage
    "%d. %s — difficulté %d/5. Double-clic = réglages.":
        "%d. %s — difficulty %d/5. Double-click = settings.",
    "Catégorie %d/5 — %s   (glisse une brique sur le canevas, ou double-clique dessus)":
        "Category %d/5 — %s   (drag a block onto the canvas, or double-click it)",
    "difficulté %d/5": "difficulty %d/5",
    "« %s » ajoutée. Double-clique dessus pour ses réglages.":
        "\u201c%s\u201d added. Double-click it for its settings.",
    "« %s » ne peut figurer qu'une fois.": "\u201c%s\u201d can only appear once.",
    "« %s » posée. Double-clique dessus pour ses réglages, tire un fil depuis son tenon pour la "
    "relier.":
        "\u201c%s\u201d placed. Double-click it for its settings, drag a wire from its stud to "
        "link it.",
    "« %s » retirée — Ctrl+Z pour la remettre.": "\u201c%s\u201d removed — Ctrl+Z to put it back.",
    "Toutes les liaisons sont coupées.": "Every link is cut.",
    "Ordre d'exécution :": "Execution order:",
    "se rencontre dans :": "occurs in:",
    "fichier vide": "empty file",
    "Figure enregistrée en 600 dpi (%d × %d pixels).": "Figure saved at 600 dpi (%d × %d pixels).",
    "Tableau exporté :": "Table exported:",
    "molécule(s) retenue(s) sur": "molecule(s) kept out of",
    ". Fichiers « resultats.csv » (toutes, avec la raison de leur sortie) et « survivantes.csv » "
    "dans":
        ". Files \u201cresultats.csv\u201d (all of them, with the reason each was dropped) and "
        "\u201csurvivantes.csv\u201d in",
    # --- QTAIM 3D et dock QTAIM/MM
    "%d objets affichés, %d traits.%s\nTourne avec le bouton gauche, zoome à la molette.":
        "%d objects shown, %d lines.%s\nTurn with the left button, zoom with the wheel.",
    "Figure refaite sous cet angle :\n%s": "Figure redone at this angle:\n%s",
    "graphe QTAIM en trois dimensions — %s": "QTAIM graph in three dimensions — %s",
    "Aucun travail de figures trouvé dans ce dossier : la région QM ne peut pas être reconstruite.":
        "No figure job found in this folder: the QM region cannot be rebuilt.",
    "Le point critique n° %d n'est pas dans le tableau : il est écarté par l'un des filtres cochés "
    "à gauche. Remets le filtre correspondant pour le voir listé.":
        "Critical point no. %d is not in the table: it is excluded by one of the filters ticked on "
        "the left. Restore that filter to see it listed.",
    "Les cartes de densité et de laplacien sont des COUPES : tout dépend du plan choisi.\nIl était "
    "imposé par le premier contact, ce qui ne montre pas forcément ce qu'on cherche.\nCe bouton "
    "prend le plan de l'écran, tel que tu l'as orienté.":
        "The density and Laplacian maps are SLICES: everything depends on the plane chosen.\nIt "
        "was imposed by the first contact, which does not necessarily show what you are after.\n"
        "This button takes the plane of the screen, as you have oriented it.",
    "Par défaut l'échelle est celle des publications pour le NCI (±0,05 u.a.) et calculée loin des "
    "noyaux pour le laplacien. Un complexe faiblement lié mérite une échelle plus serrée : la carte "
    "reste juste, elle devient lisible.":
        "By default the scale is the published one for NCI (±0.05 a.u.) and computed away from the "
        "nuclei for the Laplacian. A weakly bound complex deserves a tighter scale: the map stays "
        "correct and becomes readable.",
    "normale (%.2f, %.2f, %.2f) · origine (%.2f, %.2f, %.2f) Å    |    glisser : déplacer · "
    "molette : zoom · Maj+glisser : tourner · Ctrl+glisser : basculer · Maj+molette : avancer la "
    "coupe":
        "normal (%.2f, %.2f, %.2f) · origin (%.2f, %.2f, %.2f) Å    |    drag: pan · wheel: zoom · "
        "Shift+drag: rotate · Ctrl+drag: tilt · Shift+wheel: advance the slice",
    "%d molécule(s), %d conformère(s) au total.": "%d molecule(s), %d conformer(s) in total.",
    "%s Tableau et fichiers dans %s. Choisis les poses à analyser.":
        "%s Table and files in %s. Pick the poses to analyse.",
    "Docking en échec : %s": "Docking failed: %s",
    "Aucune figure pour cette pose.": "No figure for this pose.",
    "Taille fixée à la main.": "Size set by hand.",
    "structure chargée : %d atomes, %d composant(s) hétéro":
        "structure loaded: %d atoms, %d hetero component(s)",
    "Ligand co-cristallisé : <b>%s</b> %s%s — centre %.3f, %.3f, %.3f Å":
        "Co-crystallised ligand: <b>%s</b> %s%s — centre %.3f, %.3f, %.3f Å",
    "%.0f Å : la plus grande molécule (<i>%s</i>) mesure %.1f Å, plus 10 Å de marge pour ses "
    "rotations.":
        "%.0f Å: the largest molecule (<i>%s</i>) measures %.1f Å, plus 10 Å of margin for its "
        "rotations.",
    "%s<br>Essai fait avec <i>%s</i>, la plus grosse molécule, posée au centre de la boîte.%s":
        "%s<br>Test run with <i>%s</i>, the largest molecule, placed at the centre of the box.%s",
    "Tout sera écrit dans <code>%s</code>%s": "Everything will be written in <code>%s</code>%s",
    "Ce code contient TOUT ce qui change le résultat de la campagne : les deux graines, la boîte, "
    "le pH, les composants conservés, la région QM et les réglages de chaque figure.\n\nIl est déjà "
    "copié dans le presse-papiers.":
        "This code holds EVERYTHING that changes the campaign's result: both seeds, the box, the "
        "pH, the components kept, the QM region and every figure's settings.\n\nIt is already "
        "copied to the clipboard.",
    "Cette pose n'a pas de travail de figures : relance-la pour disposer du graphe en trois "
    "dimensions.":
        "This pose has no figure job: run it again to get the three-dimensional graph.",
    "Cette pose n'a pas gardé sa fonction d'onde : les cartes pilotables demandent le fichier "
    "Molden, que porte le travail de figures. Relance la pose pour en disposer.":
        "This pose did not keep its wavefunction: the interactive maps need the Molden file, which "
        "the figure job carries. Run the pose again to get it.",
    "<span style='color:#C0392B'><b>Attention au coût.</b></span> Une fonctionnelle DFT sur un "
    "agrégat de cent atomes et plus, répétée pour chaque pose de chaque conformère de chaque "
    "molécule, se compte en heures. GFN2-xTB donne la même topologie qualitative en quelques "
    "secondes ; garde la DFT pour les quelques poses qui comptent.":
        "<span style='color:#C0392B'><b>Mind the cost.</b></span> A DFT functional on a cluster of "
        "a hundred atoms or more, repeated for every pose of every conformer of every molecule, is "
        "measured in hours. GFN2-xTB gives the same qualitative topology in a few seconds; keep "
        "DFT for the few poses that matter.",
    # --- divers
    "<b>Projet</b> : aucun": "<b>Project</b>: none",
    "Texte « Materials and Methods » des résultats cochés (avec références)":
        "\u201cMaterials and Methods\u201d text for the ticked results (with references)",
    "Lilian — erreur interne": "Lilian — internal error",
    "Une action n'a pas pu aboutir.\n\n%s": "An action could not be completed.\n\n%s",
    "Tableau périodique": "Periodic table",
    "Verrouiller la structure : plus aucune modification (après une optimisation, elle se "
    "verrouille seule)":
        "Lock the structure: no further change (after an optimisation it locks itself)",
    "Élément utilisé par l'outil Dessiner. Le tableau périodique complet est en bas de cette "
    "liste.":
        "Element used by the Draw tool. The full periodic table is at the bottom of this list.",
    "Une archive contenant l'ensemble du dossier de ce calcul.":
        "An archive holding the whole folder of this run.",
    "Aucun lecteur de PDF n'est disponible dans cette installation : le fichier ne peut pas être "
    "affiché ici. Les deux boutons ci-dessus permettent de l'enregistrer ou de l'ouvrir dans le "
    "lecteur du système.":
        "No PDF reader is available in this installation: the file cannot be displayed here. The "
        "two buttons above let you save it or open it in the system reader.",
    "Code Vina appliqué : choisis la molécule à docker dans l'éditeur (empreinte attendue :":
        "Vina code applied: pick the molecule to dock in the editor (expected fingerprint:",
    ") puis clique sur Lancer.": ") then click Run.",
})



#: Les MESSAGES DE JOURNAL écrits par les moteurs pendant un calcul.
#:
#: Ils ne viennent d'aucun widget : `screen/`, `dock/`, `qm/` et `nmr/` les écrivent avec `log(...)`
#: et ils arrivent dans la fenêtre par les puits de journal, où `_tr_journal` les traduit. C'est le
#: texte qu'on lit pendant que le calcul tourne, et souvent le seul qui explique un échec.
JOURNAUX: Dict[str, str] = {
    # --- xtb, ESP, état de transition
    "convergence obtenue avec --etemp 1000": "converged with --etemp 1000",
    "le champ auto-cohérent n'a pas convergé : reprise avec une température électronique plus "
    "élevée (--etemp 1000), remède usuel pour les espèces chargées en phase gazeuse":
        "the self-consistent field did not converge: retrying with a higher electronic temperature "
        "(--etemp 1000), the usual remedy for charged species in the gas phase",
    "densité %s : terme nucléaire avec %s": "density %s: nuclear term with %s",
    "densité sur %d×%d×%d = %d points": "density on %d×%d×%d = %d points",
    "potentiel sur %d×%d×%d = %d points (convolution de Fourier)":
        "potential on %d×%d×%d = %d points (Fourier convolution)",
    "intégrale de la densité : %.3f électrons pour %.3f attendus (écart %.1f %%)":
        "density integral: %.3f electrons against %.3f expected (%.1f %% deviation)",
    "ATTENTION : la grille ne capture pas toute la densité ; élargis la marge ou affine la grille. "
    "Le potentiel est sous-estimé d'environ autant.":
        "WARNING: the grid does not capture the whole density; widen the margin or refine the grid. "
        "The potential is underestimated by about as much.",
    "ESP GFN2 : de %.1f à %.1f kcal/mol sur la grille": "GFN2 ESP: from %.1f to %.1f kcal/mol over the grid",
    "Rappel : GFN2 est semi-empirique. La carte situe correctement les régions riches et pauvres en "
    "électrons ; ses valeurs absolues ne valent pas celles d'un calcul DFT.":
        "Reminder: GFN2 is semi-empirical. The map places the electron-rich and electron-poor "
        "regions correctly; its absolute values are not those of a DFT calculation.",
    "recherche d'état de transition : %d atomes, hessienne « %s », au plus %d pas": "transition-state search: %d atoms, “%s” Hessian, at most %d steps",
    "la hessienne de départ coûte %d gradients ; c'est ce que GFN2 rend abordable":
        "the initial Hessian costs %d gradients; that is what GFN2 makes affordable",
    "IRC %s : la hessienne de départ coûte %d gradients":
        "IRC %s: the initial Hessian costs %d gradients",
    "%d gradients calculés": "%d gradients computed",
    "Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas une "
    "barrière de référence. Refaire le point en DFT avant d'annoncer une énergie.":
        "Reminder: a GFN2 col gives the TOPOLOGY of the path — which col links which minima — not a "
        "reference barrier. Redo the point in DFT before quoting an energy.",
    "calcul interrompu": "run interrupted",
    "xtb n'a pas produit de gradient (code %s). Dernières lignes :\n%s":
        "xtb produced no gradient (code %s). Last lines:\n%s",
    "xtb a renvoyé le code %s": "xtb returned code %s",
    "le fichier gradient ne porte pas d'énergie": "the gradient file carries no energy",
    "le fichier gradient ne porte aucune dérivée": "the gradient file carries no derivative",
    "le fichier gradient a %d atomes et %d dérivées":
        "the gradient file has %d atoms and %d derivatives",
    "gradient de %d valeurs pour %d coordonnées": "gradient of %d values for %d coordinates",
    "hessienne doit être l'une de %s": "hessian must be one of %s",
    "direction doit être forward, backward ou both": "direction must be forward, backward or both",
    # --- scan
    "départ demandé %.3f Å ; la molécule est à %.3f Å : elle est d'abord amenée au départ": "start requested at %.3f Å; the molecule is at %.3f Å: it is first brought to the start",
    "départ demandé %.3f Å ; la molécule est à %.3f Å : la première image l'y amène": "start requested at %.3f Å; the molecule is at %.3f Å: the first frame brings it there",
    "optimisation initiale terminée ; distance %.3f Å (imposée : %.3f Å)": "initial optimisation finished; distance %.3f Å (imposed: %.3f Å)",
    "optimisation initiale sans résultat exploitable : scan lancé sur la géométrie telle quelle":
        "initial optimisation gave nothing usable: the scan starts from the geometry as it is",
    # --- QTAIM
    "QTAIM : %d graines chimiques, %d points de balayage":
        "QTAIM: %d chemical seeds, %d sweep points",
    "QTAIM : graine %s écartée (densité nulle au point trouvé)":
        "QTAIM: seed %s discarded (zero density at the point found)",
    "QTAIM : la liaison %s a donné un point de type %s, écarté":
        "QTAIM: bond %s gave a point of type %s, discarded",
    # --- docking QTAIM/MM
    "%s : %d pose(s) gardée(s) sur %d": "%s: %d pose(s) kept out of %d",
    "%s : le docking n'a produit AUCUNE pose — l'élagage n'y est pour rien.":
        "%s: the docking produced NO pose — pruning is not to blame.",
    "DOCKING IMPOSSIBLE — %s conformère %d : %s": "DOCKING FAILED — %s conformer %d: %s",
    "%s pose %d : %d atomes en QM (%d du ligand, %d du récepteur, %d de rebouchage) — point simple "
    "%.1f s, topologie %.1f s":
        "%s pose %d: %d QM atoms (%d from the ligand, %d from the receptor, %d capping) — single "
        "point %.1f s, topology %.1f s",
    "point simple quantique (%d atomes)": "quantum single point (%d atoms)",
    "point simple échoué (%s pose %d) : %s": "single point failed (%s pose %d): %s",
    "recherche des points critiques": "searching for critical points",
    "fichier d'orbitales illisible (%s pose %d)": "orbital file unreadable (%s pose %d)",
    "figures manquantes pour cette pose : %s": "figures missing for this pose: %s",
    "le groupe « %s » s'est arrêté (code %s)%s ; %s. Les autres figures sont quand même produites.":
        "group \u201c%s\u201d stopped (code %s)%s; %s. The other figures are produced all the same.",
    "région QM comparative : %d résidus imposés à toutes les poses (%s)":
        "comparative QM region: %d residues imposed on every pose (%s)",
    "récepteur protoné illisible (%s) : on garde le fichier d'origine.":
        "protonated receptor unreadable (%s): keeping the original file.",
    "la pose a %d atomes, le ligand %d : coordonnées et éléments ne correspondent pas":
        "the pose has %d atoms, the ligand %d: coordinates and elements do not match",
    "le moteur n'a produit aucune cible exploitable — voir le journal":
        "the engine produced no usable target — see the log",
    "le processus des figures s'est arrêté (code %s).%s":
        "the figures process stopped (code %s).%s",
    "aucun travail de figures dans %s": "no figure job in %s",
    # --- téléchargement de structures
    "téléchargement de %s depuis %s…": "downloading %s from %s…",
    "structure %s déjà téléchargée : reprise du cache":
        "structure %s already downloaded: taken from the cache",
    "structure %s reçue de %s (%.1f Mo)": "structure %s received from %s (%.1f MB)",
    "réponse vide ou sans coordonnées": "empty response, or without coordinates",
    "« %s » n'est ni un fichier existant ni un code PDB à 4 caractères.":
        "\u201c%s\u201d is neither an existing file nor a 4-character PDB code.",
    # --- criblage
    "%d molécule(s) écartée(s) par ce bloc → %s": "%d molecule(s) discarded by this block → %s",
    "molécule(s) encore en course": "molecule(s) still in the running",
    "plus aucune molécule en course : on s'arrête ici":
        "no molecule left in the running: stopping here",
    "aucun conformère généré": "no conformer generated",
    "bloc non exécutable :": "block cannot be run:",
    "SMILES illisible pour": "unreadable SMILES for",
    "il faut au moins deux colonnes (ID puis SMILES) ; en-tête lu :":
        "at least two columns are needed (ID then SMILES); header read:",
    "la première colonne doit s'appeler « ID » et la deuxième « SMILES » ; ici : «":
        "the first column must be called \u201cID\u201d and the second \u201cSMILES\u201d; here: \u201c",
    "score d'accessibilité synthétique indisponible :": "synthetic accessibility score unavailable:",
    # --- RMN
    "Référence TMS : optimisation puis écrans GIAO au même niveau (une seule fois, puis mise en "
    "cache)…":
        "TMS reference: optimisation then GIAO shieldings at the same level (once, then cached)…",
    "Référence TMS : reprise du cache (": "TMS reference: taken from the cache (",
    "allocation refusée : nouvelle tentative avec %s": "allocation refused: retrying with %s",
    # --- moteurs
    "Les moteurs sont déjà inclus dans Lilian : rien à installer.":
        "The engines are already bundled with Lilian: nothing to install.",
    "Téléchargement de micromamba :": "Downloading micromamba:",
    "ERREUR : téléchargement de micromamba impossible (": "ERROR: micromamba download failed (",
    "). Vérifie ta connexion Internet.": "). Check your Internet connection.",
    "Installation d'openmmforcefields (archive GitHub, sans ses dépendances)":
        "Installing openmmforcefields (GitHub archive, without its dependencies)",
    # --- lecture de fichiers et bibliothèque
    "RDKit est nécessaire pour lire ce format": "RDKit is needed to read this format",
    "RDKit est nécessaire pour lire un SMILES": "RDKit is needed to read a SMILES string",
    "RDKit est nécessaire pour écrire un .sdf": "RDKit is needed to write an .sdf file",
    "RDKit est nécessaire pour estimer un pKa": "RDKit is needed to estimate a pKa",
    "RDKit est nécessaire pour détecter les PAINS": "RDKit is needed to detect PAINS",
    "Fichier illisible": "Unreadable file",
    "Format non géré :": "Unsupported format:",
    "Format non géré pour l'édition :": "Unsupported format for editing:",
    "Ce fichier n'est pas un projet Lilian valide": "This file is not a valid Lilian project",
    "Nombre d'atomes incohérent": "Inconsistent atom count",
    "XYZ trop court": "XYZ too short",
    "indices lourds incohérents": "inconsistent heavy-atom indices",
    "Code de calcul invalide (il doit commencer par LIL1,MOTEUR,NIVEAU,TÂCHE)":
        "Invalid calculation code (it must start with LIL1,ENGINE,LEVEL,TASK)",
    "Code(s) à trois lettres inconnu(s) : %s": "Unknown three-letter code(s): %s",
    "Aucun résidu reconnu.": "No residue recognised.",
    "Séquence vide.": "Empty sequence.",
    "Il faut au moins 2 carbones.": "At least 2 carbons are needed.",
    "Squelette inattendu : aucun cycle contenant un oxygène.":
        "Unexpected skeleton: no ring containing an oxygen.",
    "Ce squelette n'a pas d'hydroxyle en position 2.":
        "This skeleton has no hydroxyl at position 2.",
    "Ce squelette n'a pas de carbone 6 hydroxylé.": "This skeleton has no hydroxylated carbon 6.",
    "Peptide trop long pour rester lisible en 2D (%d résidus, maximum 30).":
        "Peptide too long to stay readable in 2D (%d residues, maximum 30).",
    "Séquence trop longue pour rester lisible en 2D (%d bases, maximum 30). Dessine-la en morceaux.":
        "Sequence too long to stay readable in 2D (%d bases, maximum 30). Draw it in pieces.",
    "Impossible : %d insaturation(s) ω-%d ne tiennent pas dans une chaîne de %d carbones (il faut "
    "au moins %d).":
        "Not possible: %d ω-%d unsaturation(s) do not fit in a chain of %d carbons (at least %d are "
        "needed).",
    # --- interface : messages brefs
    "Rien à copier : sélectionne d'abord des atomes.":
        "Nothing to copy: select some atoms first.",
    "Presse-papier vide : copie d'abord une sélection (Ctrl+C) ou un SMILES.":
        "Clipboard empty: copy a selection (Ctrl+C) or a SMILES string first.",
    "%d atome(s) copié(s) — Ctrl+V pour coller, puis clic pour poser.":
        "%d atom(s) copied — Ctrl+V to paste, then click to place.",
    "Fragment collé (%d atomes).": "Fragment pasted (%d atoms).",
    "Clic pour poser le fragment — Échap pour annuler.":
        "Click to place the fragment — Esc to cancel.",
    "SMILES copié.": "SMILES copied.",
    "Stéréochimie appliquée à la 3D.": "Stereochemistry applied to the 3D view.",
    "Structure verrouillée (bouton « Verrouiller ») : déverrouille-la pour la modifier.":
        "Structure locked (\u201cLock\u201d button): unlock it to make changes.",
    "Structure verrouillée : déverrouille-la (bouton rouge) pour la modifier.":
        "Structure locked: unlock it (red button) to make changes.",
    "Structure verrouillée : déverrouille-la pour annuler / rétablir.":
        "Structure locked: unlock it to undo or redo.",
    "Structure verrouillée : déverrouille-la pour changer les H.":
        "Structure locked: unlock it to change the hydrogens.",
    "Relax %s : %.2f Å de déplacement moyen en %.2f s.":
        "Relax %s: %.2f Å mean displacement in %.2f s.",
    "Relax %s : la géométrie est déjà au minimum, rien n'a bougé (%.2f s).":
        "Relax %s: the geometry is already at the minimum, nothing moved (%.2f s).",
    "Relax : MMFF94 et UFF n'ont pas tous les paramètres de cette structure — repli sur les "
    "ressorts, qui ne corrigent que grossièrement (%.2f Å de déplacement moyen, %.2f s).":
        "Relax: MMFF94 and UFF lack some parameters for this structure — falling back to springs, "
        "which only correct roughly (%.2f Å mean displacement, %.2f s).",
    # --- échecs d'écriture et de rendu
    "Le fichier n'a pas pu être écrit :\n%s": "The file could not be written:\n%s",
    "Le fichier n'a pas pu être copié :\n%s": "The file could not be copied:\n%s",
    "L'archive n'a pas pu être écrite :\n%s": "The archive could not be written:\n%s",
    "Les fichiers n'ont pas pu être listés :\n%s": "The files could not be listed:\n%s",
    "L'enregistrement a échoué : %s": "Saving failed: %s",
    "L'image n'a pas pu être écrite.": "The image could not be written.",
    "La capture a échoué :\n%s": "The screenshot failed:\n%s",
    "La carte n'a pas pu être écrite :\n%s": "The map could not be written:\n%s",
    "La figure n'a pas pu être refaite :\n%s": "The figure could not be redone:\n%s",
    "Les cartes n'ont pas pu être refaites :\n%s": "The maps could not be redone:\n%s",
    "Écriture impossible : %s": "Cannot write: %s",
    "L'exécution s'est arrêtée :\n\n%s": "The run stopped:\n\n%s",
    "Projet de travail impossible :": "Working project could not be created:",
    "Format attendu : i-j=d (par ligne).": "Expected format: i-j=d (one per line).",
    "La molécule est encore plate et la géométrie 3D a échoué (%s). Relaxe-la dans l'éditeur avant "
    "de docker.":
        "The molecule is still flat and the 3D geometry failed (%s). Relax it in the editor before "
        "docking.",
    "aucun écran disponible": "no display available",
    "contexte OpenGL impossible à activer": "OpenGL context could not be made current",
    "surface hors écran refusée": "offscreen surface refused",
    "tampon de rendu invalide": "invalid render buffer",
    "aucune pose lisible dans %s": "no readable pose in %s",
    "aucune pose lisible dans le fichier SDF": "no readable pose in the SDF file",
    # --- les messages longs, repris sur le texte EXACT de la source
    "le champ auto-cohérent n'a pas convergé : reprise avec une température électronique plus "
    "élevée (--etemp 1000), remède usuel pour les espèces chargées en phase gaz":
        "the self-consistent field did not converge: retrying with a higher electronic temperature "
        "(--etemp 1000), the usual remedy for charged species in the gas phase",
    "Rappel : un col GFN2 donne la TOPOLOGIE du chemin — quel col relie quels minima — pas une "
    "barrière de référence. Refaire le point en DFT avant d'annoncer une énergie d'activation.":
        "Reminder: a GFN2 col gives the TOPOLOGY of the path — which col links which minima — not a "
        "reference barrier. Redo the point in DFT before quoting an activation energy.",
    "QTAIM : densité de VALENCE (sans électrons de cœur). Les points de noyau et de cage n'ont pas "
    "de sens pour une telle densité, et le balayage qui les cherche ne rend que du bruit : il est "
    "désactivé. Les points de liaison, eux, restent valides — ils vivent justement dans la région "
    "que ces méthodes décrivent.":
        "QTAIM: VALENCE density (no core electrons). Nuclear and cage critical points make no sense "
        "on such a density, and the sweep that looks for them returns nothing but noise: it is "
        "switched off. Bond critical points remain valid — they live precisely in the region these "
        "methods describe.",
    "QTAIM : densité de VALENCE (sans électrons de cœur). Sur une telle densité le noyau n'est pas "
    "un maximum — mesuré : ρ = 0,017 sur un carbone contre 0,345 à 0,3 Å. Les points de noyau et de "
    "cage n'y ont donc pas de sens et ne sont pas rendus ; les points de LIAISON, eux, restent "
    "valides, et ce sont eux qui portent l'interaction.":
        "QTAIM: VALENCE density (no core electrons). On such a density the nucleus is not a maximum "
        "— measured: ρ = 0.017 on a carbon against 0.345 at 0.3 Å. Nuclear and cage critical points "
        "therefore make no sense here and are not returned; BOND critical points remain valid, and "
        "they are the ones that carry the interaction.",
    "région QM découpée dans le récepteur PROTONÉ (%d hydrogènes contre %d dans le fichier "
    "d'origine). Sans eux, les liaisons hydrogène du site n'existent pas pour l'analyse "
    "topologique.":
        "QM region cut out of the PROTONATED receptor (%d hydrogens against %d in the original "
        "file). Without them the site's hydrogen bonds do not exist as far as the topological "
        "analysis is concerned.",
    "Aucune pose : le docking a échoué sur %d conformère(s).\n\n%s\n\nLe journal complet est dans "
    "l'écran de chargement.":
        "No pose: the docking failed on %d conformer(s).\n\n%s\n\nThe full log is in the loading "
        "screen.",
    "Il manque : %s.\n\nReconstruis les moteurs depuis « Info → Moteurs ».":
        "Missing: %s.\n\nRebuild the engines from \u201cInfo → Engines\u201d.",
    "Impossible de télécharger %s.\n\n%s\n\nSi le réseau de ton établissement bloque ces sites, "
    "récupère le fichier %s.pdb depuis rcsb.org sur un autre poste et donne son chemin à la place "
    "du code.":
        "Cannot download %s.\n\n%s\n\nIf your institution's network blocks these sites, fetch the "
        "%s.pdb file from rcsb.org on another machine and give its path instead of the code.",
}

#: Morceaux de journal : les lignes que les moteurs ASSEMBLENT à partir de bouts. `screen/pipeline`
#: écrit « 128 molécule(s) notées, 31 écartée(s) » en collant quatre fragments autour de deux
#: nombres : aucun de ces textes n'existe en entier dans le code, seuls les bouts se retrouvent.
MORCEAUX_JOURNAUX: Dict[str, str] = {
    "molécule(s) notées,": "molecule(s) scored,",
    "molécule(s) encore en course": "molecule(s) still in the running",
    "écartée(s),": "discarded,", "écartée(s)": "discarded",
    "entrée(s) →": "input(s) →", "erreur(s))": "error(s))",
    "classement sur «": "ranked on \u201c",
    "doublon(s) ; séparateur": "duplicate(s); separator",
    "bloc(s) déjà faits,": "block(s) already done,",
    "a échoué —": "failed —",
    "bloc non exécutable :": "block cannot be run:",
    "fréquence(s) imaginaire(s) à l'essai": "imaginary frequency/frequencies on this attempt",
    ", on suit le mode": ", following mode",
    "conformère(s) de départ ; niveau": "starting conformer(s); level",
    ", calculée le": ", computed on",
    "%d gradients calculés": "%d gradients computed",
    "ouvert dans la session «": "opened in session \u201c",
    "Téléchargement de micromamba :": "Downloading micromamba:",
    "score d'accessibilité synthétique indisponible :":
        "synthetic accessibility score unavailable:",
    "Format non géré :": "Unsupported format:",
    "Format non géré pour l'édition :": "Unsupported format for editing:",
    "il faut au moins deux colonnes (ID puis SMILES) ; en-tête lu :":
        "at least two columns are needed (ID then SMILES); header read:",
    "Projet de travail impossible :": "Working project could not be created:",
    "CAT ajouté au dessin.": "CAT added to the drawing.",
    "(difficulté ": "(difficulty ",
    " : échec (": ": failed (",
    "Niveau « ": "Level “ ",
    " reprise : ": " resuming: ",
    " » et « ": "” and “",
    " » inconnu pour ": "” unknown for ",
    # --- familles de méthodes du catalogue quantique (libellés des listes déroulantes)
    "Fonction d'onde": "Wavefunction", "Hybride": "Hybrid", "Méta-GGA": "Meta-GGA",
    "Séparation de portée": "Range-separated", "Semi-empirique (xtb)": "Semi-empirical (xtb)",
    "Sauvegarde auto (minutes)": "Auto-save (minutes)",
    "Supprimer cette session": "Delete this session",
    "Fermer la session": "Close the session",
    "Fermer cette session": "Close this session",
    "Fermer le panneau": "Close the panel",
    # --- textes ajoutés au lot 56
    "%s — résultat non inscrit au projet (%s)": "%s — result not recorded in the project (%s)",
    "Campagne rouverte : %d pose(s) relues sur le disque.":
        "Campaign reopened: %d pose(s) read back from disk.",
    "Teinte le fond en bleu, vert et rouge derrière les trois domaines. Le fond reste blanc par "
    "défaut : la couleur des points dit déjà la même chose.":
        "Tints the background blue, green and red behind the three domains. The background stays "
        "white by default: the colour of the points already says the same thing.",
    "Ce résultat ne garde ni dossier de calcul ni code de reproductibilité : il n'y a rien à "
    "rouvrir.":
        "This result keeps neither a calculation folder nor a reproducibility code: there is nothing to "
        "reopen.",
    "Le dossier de cette campagne ne contient aucune figure à relire.\n\nSon code de "
    "reproductibilité reste disponible par le clic droit, pour la refaire.":
        "This campaign's folder holds no figure to read back.\n\nIts reproducibility code is "
        "still available from the right-click menu, to run it again.",
    "Les dossiers de calcul de cette séance restent sur le disque dans les deux cas : quitter sans "
    "enregistrer ne perd aucun calcul, seulement le projet qui les référence.":
        "This session's calculation folders stay on disk either way: quitting without saving loses no "
        "calculation, only the project that references them.",
    "Renommer le résultat": "Rename the result",
    "Rouvrir le résultat": "Reopen the result",
    "Nom :": "Name:",
    "Peptide trop long pour rester lisible en 2D": "Peptide too long to stay readable in 2D",
    "Séquence trop longue pour rester lisible en 2D": "Sequence too long to stay readable in 2D",
    "Dessine-la en morceaux.": "Draw it in pieces.",
    "résidus, maximum 30": "residues, maximum 30",
    "bases, maximum 30": "bases, maximum 30",
}


#: Textes relevés au lot 57, une fois la traduction faite à la source.
#:
#: Beaucoup sont des DONNÉES — noms de solvants, notes des fonctionnelles — assemblées dans un
#: libellé au moment de l'affichage. Le libellé entier ne peut pas figurer ici : « Benzène (ε =
#: 2.2706) » change avec la permittivité, et « B3LYP-D3BJ ★★★☆☆ — … » avec le nombre d'étoiles.
#: Ce sont donc les parties fixes qui sont traduites, juste avant l'assemblage.
LOT57: Dict[str, str] = {
    # --- solvants (le nom seul : la permittivité est un nombre, elle ne se traduit pas)
    "Eau": "Water", "Méthanol": "Methanol", "Éthanol": "Ethanol", "Acétonitrile": "Acetonitrile",
    "Acétone": "Acetone", "Dichlorométhane": "Dichloromethane", "Chloroforme": "Chloroform",
    "Toluène": "Toluene", "Benzène": "Benzene", "Éther diéthylique": "Diethyl ether",
    "Acide acétique": "Acetic acid", "Acétate d'éthyle": "Ethyl acetate",
    "CDCl3 (chloroforme deutéré)": "CDCl3 (deuterated chloroform)",
    "D2O (eau deutérée)": "D2O (deuterated water)",
    "Milieu :": "Medium:",
    # --- notes des niveaux de calcul
    "hybride classique + D3(BJ), petite base ; bon compromis pour commencer":
        "classic hybrid + D3(BJ), small basis; a good compromise to start with",
    "hybride classique + D3(BJ), base triple-zêta ; la référence courante en chimie organique":
        "classic hybrid + D3(BJ), triple-zeta basis; the current reference in organic chemistry",
    "GGA + dispersion D3(BJ) ; rapide, géométries correctes":
        "GGA + D3(BJ) dispersion; fast, sound geometries",
    "hybride + D3(BJ) ; bon pour les énergies et pour les écrans RMN":
        "hybrid + D3(BJ); good for energies and for NMR shieldings",
    "méta-hybride ; cinétique et non-covalent. Pas de dispersion ajoutée : M06-2X en contient déjà "
    "une partie":
        "meta-hybrid; kinetics and non-covalent. No dispersion added: M06-2X already contains part "
        "of it",
    "méta-hybride + D3(BJ) ; utile pour les complexes de métaux de transition":
        "meta-hybrid + D3(BJ); useful for transition-metal complexes",
    "méta-GGA moderne + D3(BJ). Ce n'est PAS r²SCAN-3c : la correction gCP de la famille « 3c » "
    "est indisponible":
        "modern meta-GGA + D3(BJ). This is NOT r²SCAN-3c: the gCP correction of the \u201c3c\u201d "
        "family is unavailable",
    "GGA + D3(BJ) ; souvent employée pour l'adsorption et les liaisons hydrogène":
        "GGA + D3(BJ); often used for adsorption and hydrogen bonds",
    "séparation de portée + D3(BJ) ajoutée (ωB97X-D d'origine, à dispersion D2, n'existe pas dans "
    "PySCF)":
        "range-separated + D3(BJ) added (the original ωB97X-D, with D2 dispersion, does not exist "
        "in PySCF)",
    "idem en triple-zêta ; très bon pour les interactions faibles":
        "the same in triple-zeta; very good for weak interactions",
    "Hartree–Fock, petite base ; très rapide, aucune corrélation, aucune dispersion":
        "Hartree–Fock, small basis; very fast, no correlation, no dispersion",
    "corrélation post-HF ; coût bien plus élevé, dispersion incluse par la méthode":
        "post-HF correlation; far more expensive, dispersion included by the method",
    "référence « étalon or » ; très petites molécules seulement":
        "\u201cgold standard\u201d reference; very small molecules only",
    # --- flèches et outils de dessin
    "Flèche de réaction  →": "Reaction arrow  →",
    "Flèche pointillée  ⇢": "Dashed arrow  ⇢",
    "Équilibre  ⇌": "Equilibrium  ⇌",
    "Résonance  ↔": "Resonance  ↔",
    "Rétrosynthèse  ⇒": "Retrosynthesis  ⇒",
    "Pas de réaction (barrée)": "No reaction (struck through)",
    "Flèche courbe (paire d'électrons)": "Curly arrow (electron pair)",
    "Demi-flèche courbe (radical)": "Fishhook arrow (radical)",
    # --- info-bulles
    "Choisis un rectangle : l'image est redessinée à 600 dpi, enregistrée en PNG et copiée dans le "
    "presse-papiers. Raccourci : la touche P.":
        "Pick a rectangle: the image is redrawn at 600 dpi, saved as PNG and copied to the "
        "clipboard. Shortcut: the P key.",
    "Pose une image derrière le dessin : on décalque une figure d'article ou une photo de cahier, "
    "puis on la retire.":
        "Places an image behind the drawing: you trace over a figure from a paper or a photo "
        "of a notebook page, then remove it.",
    "Docking puis analyse topologique de la densité sur un modèle réduit du site : conformères, "
    "région QM figée, descripteurs par point critique.":
        "Docking, then topological analysis of the density on a reduced model of the site: "
        "conformers, frozen QM region, descriptors per critical point.",
    "Décocher pour garder exactement les atomes posés (HO⁻, radicaux, intermédiaires de "
    "réaction).":
        "Untick to keep exactly the atoms placed (HO⁻, radicals, reaction intermediates).",
    "smina est absent de cette installation — voir Info → Moteurs": "smina is missing from this installation — see Info → Engines",
    "Vous pourrez ensuite voir": "You will then be able to see",
    "Décocher pour revenir au rendu logiciel. État :": "Untick to return to software rendering. State:",
    "carte graphique utilisée": "graphics card in use",
    "cause inconnue": "cause unknown",
    "demande": "requires", "ou": "or",
    "Renommer…": "Rename…", "Rouvrir": "Reopen",
    "Couple BLEU": "BLUE pair", "Couple ROUGE": "RED pair",
    "Comment lire ces figures": "How to read these figures",
    # Les familles de méthodes du catalogue quantique. Elles étaient rangées parmi les MORCEAUX, où
    # `tr_texte` — qui ne traduit que sur correspondance exacte — ne pouvait pas les trouver.
    "Fonction d'onde": "Wavefunction", "Hybride": "Hybrid", "Méta-GGA": "Meta-GGA",
    "Séparation de portée": "Range-separated", "Semi-empirique (xtb)": "Semi-empirical (xtb)",
    # « Personnalisée » est la famille d'un niveau ajouté par l'utilisateur : elle n'apparaît
    # qu'une fois qu'il en a créé un, ce qui la rendait facile à oublier.
    "Personnalisée": "Custom", "Spécialisées": "Specialised",
    "Donner un nom parlant au résultat choisi — « Eau — opt GFN2 » plutôt que « xtb opt ». "
    "Raccourci : F2.":
        "Give the chosen result a meaningful name — \u201cWater — opt GFN2\u201d rather than "
        "\u201cxtb opt\u201d. Shortcut: F2.",
    "Rouvrir le résultat choisi, sans rien relancer. Double-clic dans la liste fait la même chose.":
        "Reopen the chosen result, without running anything. Double-clicking in the list does the "
        "same.",
    "résultat non enregistré sur le disque (%s) : la réouverture ne marchera pas pour ce calcul.":
        "result not saved to disk (%s): reopening will not work for this run.",
    # --- sous-catégories du catalogue BIO (clés de `library.TREE`)
    "Protéinogènes (22)": "Proteinogenic (22)",
    "Non protéinogènes et bactériens": "Non-proteinogenic and bacterial",
    "Acides gras": "Fatty acids",
    "Glycérolipides et phospholipides": "Glycerolipids and phospholipids",
    "Sphingolipides et stérols": "Sphingolipids and sterols",
    "Bases": "Bases", "Nucléosides": "Nucleosides",
    "Nucléotides et dérivés": "Nucleotides and derivatives",
    "Modifications et sucres": "Modifications and sugars",
    "Usuels": "Common",
    "Dérivés (acétylés, sulfatés, phosphorylés, uroniques)":
        "Derivatives (acetylated, sulfated, phosphorylated, uronic)",
    "Stéroïdes": "Steroids",
    "Amines et dérivés d'acides aminés": "Amines and amino-acid derivatives",
    "Eicosanoïdes": "Eicosanoids",
    "Hydrosolubles": "Water-soluble", "Liposolubles": "Fat-soluble",
    "Anti-inflammatoires et antalgiques": "Anti-inflammatories and analgesics",
    "Anti-infectieux": "Anti-infectives", "Anticancéreux": "Anticancer agents",
    "Autres": "Others",
    "<h3 style='color:#2a9d3f'>Tous les composants sont présents.</h3>":
        "<h3 style='color:#2a9d3f'>Every component is present.</h3>",
    "<p>Le diagnostic ci-dessous dit où Lilian cherche et ce qu'il trouve réellement. Si tu "
    "compiles sur GitHub, l'artefact <b>Lilian-build-logs</b> contient "
    "<code>logs/engines.txt</code> et <code>engines/BUILD_REPORT.txt</code> : c'est là qu'est "
    "écrite la raison exacte.</p>":
        "<p>The diagnostic below says where Lilian looks and what it actually finds. If you build "
        "on GitHub, the <b>Lilian-build-logs</b> artifact holds <code>logs/engines.txt</code> and "
        "<code>engines/BUILD_REPORT.txt</code>: that is where the exact reason is written.</p>",
    "Open Babel (facultatif)": "Open Babel (optional)",
    "Catégorie %d/5 — %s   (glisse une brique sur le canevas, ou double-clique dessus)":
        "Category %d/5 — %s   (drag a block onto the canvas, or double-click it)",
    "contexte OpenGL refusé par le système": "OpenGL context refused by the system",
    "Lancer : %s — %s": "Run: %s — %s",
    "Couleur : %s": "Colour: %s",
    "<b>%d atom(s) selected</b>": "<b>%d atom(s) selected</b>",
    "Ces réglages ne concernent que « %s ». Chaque figure a les siens.":
        "These settings apply only to \u201c%s\u201d. Each figure has its own.",
    "<b>%s</b> — %d résidu(s)<br><code>%s</code>":
        "<b>%s</b> — %d residue(s)<br><code>%s</code>",
    # --- les moules des infobulles du criblage : traduits SANS ce qu'on y verse, qui l'est à part
    "%s\n\nDifficulté %d/5 — %s\nCoût : %s\n\nGlisse-la sur le canevas.":
        "%s\n\nDifficulty %d/5 — %s\nCost: %s\n\nDrag it onto the canvas.",
    "<p style='color:rgb%s'><b>Difficulté %d/5 — %s</b><br>Coût : %s</p><p>%s</p>":
        "<p style='color:rgb%s'><b>Difficulty %d/5 — %s</b><br>Cost: %s</p><p>%s</p>",
    "Catégorie %d/5 — %s   (glisse une brique sur le canevas, ou double-clique dessus)":
        "Category %d/5 — %s   (drag a block onto the canvas, or double-click it)",
    "Teinte le fond en bleu, vert et rouge derrière les trois domaines. Le fond reste blanc par "
    "défaut : la couleur des points dit déjà la même chose.":
        "Tints the background blue, green and red behind the three domains. The background stays "
        "white by default: the colour of the points already says the same thing.",
}


#: Données du criblage : libellés de difficulté, coûts et aides des blocs.
#:
#: Ce sont des DONNÉES, dans `screen/blocks.py`, insérées dans une infobulle au moment de
#: l'affichage. Traduire le moule sans traduire ce qu'on y verse donne une phrase à moitié
#: française, ce qui est pire que rien.
CRIBLAGE_DONNEES: Dict[str, str] = {
    # --- difficulté
    "instantané — quelques microsecondes par molécule": "instant — a few microseconds per molecule",
    "rapide — quelques millisecondes par molécule": "fast — a few milliseconds per molecule",
    "moyen — dixièmes de seconde à secondes par molécule":
        "moderate — tenths of a second to seconds per molecule",
    "lourd — secondes à minutes par molécule": "heavy — seconds to minutes per molecule",
    "très lourd — plusieurs minutes par molécule": "very heavy — several minutes per molecule",
    # --- coût
    "instantané": "instant",
    "instantané : tout est calculé en un passage RDKit":
        "instant: everything is computed in a single RDKit pass",
    "lecture du fichier seulement": "reading the file only",
    "quelques millisecondes par molécule": "a few milliseconds per molecule",
    "dixièmes de seconde à quelques secondes par molécule":
        "tenths of a second to a few seconds per molecule",
    "secondes à minutes par molécule": "seconds to minutes per molecule",
    "minutes par molécule (une passe par essai)": "minutes per molecule (one pass per attempt)",
    "dizaines de secondes à minutes par molécule et par cible":
        "tens of seconds to minutes per molecule and per target",
    "de l'ordre de la minute par molécule (la cible n'est préparée qu'une fois)":
        "of the order of a minute per molecule (the target is prepared only once)",
}

#: Les AIDES des blocs de criblage, telles qu'elles figurent dans `screen/blocks.py`.
CRIBLAGE_AIDES: Dict[str, str] = {
    'Le fichier doit avoir « ID » en première colonne et « SMILES » en deuxième. Le séparateur est détecté (virgule, point-virgule ou tabulation). Les lignes dont le SMILES est illisible sont mises de côté et comptées, jamais supprimées en silence.':
        'The file must have “ID” as its first column and “SMILES” as its second. The separator is detected (comma, semicolon or tab). Rows whose SMILES cannot be read are set aside and counted, never dropped silently.',
    'chemin complet, ex. C:\\\\\\\\travail\\\\\\\\ligands.csv':
        'full path, e.g. C:\\\\work\\\\ligands.csv',
    "Retire les contre-ions et les fragments de sel, neutralise les charges isolées quand on le demande, et garde le plus gros fragment. Le SMILES d'origine est conservé à côté du SMILES nettoyé.":
        'Removes counter-ions and salt fragments, neutralises isolated charges when asked, and keeps the largest fragment. The original SMILES is kept beside it, so nothing is lost.',
    'Coche les grandeurs à calculer. Pour imposer une restriction, coche « filtrer » : les bornes minimale et maximale apparaissent alors à côté de la grandeur. Une molécule hors bornes est écartée et la raison est écrite dans la colonne « écartée par ».':
        'Tick the quantities to compute. To impose a restriction, tick “filter”: the lower and upper bounds then appear beside the quantity. A molecule outside the bounds is discarded and the reason is written in the “discarded by” column.',
    "Masse molaire ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. Tu peux changer chaque borne, et choisir combien de violations sont tolérées (l'usage courant en accepte une).":
        'Molar mass ≤ 500, logP ≤ 5, donors ≤ 5, acceptors ≤ 10. You can change each bound, and choose how many violations are tolerated (common practice allows one).',
    'Liaisons rotables ≤ 10 et TPSA ≤ 140 Å².':
        'Rotatable bonds ≤ 10 and TPSA ≤ 140 Å².',
    "Score d'accessibilité synthétique (1 = facile à synthétiser, 10 = difficile), calculé par le module de contribution de RDKit.":
        "Synthetic accessibility score (1 = easy to make, 10 = hard), computed by RDKit's contribution module.",
    "Cherche les motifs d'interférence des tests biologiques (filtres PAINS de RDKit). Par défaut la molécule est écartée ; tu peux au contraire seulement compter les motifs et tout garder.":
        "Looks for assay-interference motifs (RDKit's PAINS filters). By default the molecule is discarded; you can instead merely count the motifs and keep it.",
    "Donne un SMARTS : soit la molécule doit le contenir, soit elle est écartée si elle le contient. Un SMARTS est une écriture de motif, cousine du SMILES : <code>c1ccccc1</code> veut dire « un cycle benzénique », <code>[OX2H]</code> « un oxygène d'alcool », <code>[#7]</code> « n'importe quel azote ». Les exemples ci-dessous sont utilisables tels quels.":
        'Give a SMARTS: either the molecule must contain it, or it is discarded if it does. A SMARTS is a pattern notation, a cousin of SMILES: <code>c1ccccc1</code> is an aromatic ring.',
    'exemples : voir la liste juste en dessous':
        'examples: see the list just below',
    "Génère des conformères (ETKDGv3) et les optimise en MMFF94. Donne l'énergie du plus bas et le nombre de conformères distincts : utile avant un calcul quantique ou un docking.":
        'Generates conformers (ETKDGv3) and optimises them in MMFF94. Gives the energy of the lowest one and the number of distinct conformers: useful before a quantum calculation or a docking run.',
    "Optimise la géométrie en GFN2-xTB et donne l'énergie totale. Le milieu est choisi explicitement (ALPB ou phase gaz).":
        'Optimises the geometry in GFN2-xTB and gives the total energy. The medium is chosen explicitly (ALPB or gas phase).',
    "Optimise, calcule les fréquences, et si une fréquence imaginaire apparaît, déforme la géométrie le long du mode imaginaire puis recommence — jusqu'au nombre d'essais demandé, ou jusqu'à ce qu'il n'y en ait plus. Tu peux écarter les composés qui gardent une fréquence imaginaire.":
        'Optimises, computes the frequencies, and if an imaginary frequency appears, distorts the geometry along the imaginary mode and starts again — up to the number of attempts requested.',
    'Même chose au niveau DFT. À mettre en toute fin de chaîne, sur le petit nombre de molécules qui ont survécu aux filtres rapides.':
        'The same at DFT level. To be placed at the very end of the chain, on the few molecules that survived the fast filters.',
    'indice dans la liste des niveaux PySCF (2 = B3LYP-D3BJ/def2-SVP)':
        'index in the list of PySCF levels (2 = B3LYP-D3BJ/def2-SVP)',
    "Docke chaque molécule survivante sur une ou plusieurs cibles. La graine est enregistrée dans le code de calcul : le criblage est reproductible à l'identique.":
        'Docks each surviving molecule onto one or more targets. The seed is recorded in the calculation code: the screening is reproducible exactly.',
    "Trie les molécules restantes sur une colonne et n'en garde que les N premières. À placer juste avant un bloc coûteux.":
        'Sorts the remaining molecules on one column and keeps only the first N. To be placed just before an expensive block.',
    'La liste ne propose que les colonnes réellement produites par les blocs placés avant celui-ci.':
        'The list offers only the columns actually produced by the blocks placed before this one.',
}


#: Le RAPPORT D'INCIDENT. C'est le premier texte qu'on envoie quand quelque chose ne marche pas,
#: souvent à quelqu'un qui ne parle pas français : le laisser dans une seule langue revenait à
#: demander à l'autre de deviner.
RAPPORT: Dict[str, str] = {
    "RAPPORT D'INCIDENT LILIAN": "LILIAN INCIDENT REPORT",
    "--- MACHINE": "--- MACHINE",
    "--- BIBLIOTHÈQUES": "--- LIBRARIES",
    "--- RÉGLAGES": "--- SETTINGS",
    "--- DERNIER CALCUL": "--- LAST RUN",
    "--- TRACE PYTHON": "--- PYTHON TRACEBACK",
    "--- FIN DU JOURNAL DU CALCUL": "--- TAIL OF THE RUN LOG",
    "--- FIN DE erreurs.log": "--- TAIL OF erreurs.log",
    "--- MOTEURS": "--- ENGINES",
    "date": "date", "version": "version", "compilé (gelé)": "frozen build",
    "système": "system", "version détaillée": "detailed version",
    "architecture": "architecture", "processeurs": "processors",
    "langue": "language", "dossier réglages": "settings folder",
    "autres réglages": "other settings", "dossier": "folder",
    "oui": "yes", "non (sources)": "no (from source)", "NON": "NO", "absent": "missing",
    "état :": "state:",
    "(sous le dossier d'application de l'utilisateur)":
        "(under the user's application data folder)",
    "(aucun calcul lancé dans cette session, ou le panneau ne l'a pas transmis)":
        "(no run started in this session, or the panel did not report it)",
    "diagnostic des moteurs impossible : %s": "engine diagnostic not possible: %s",
    "Fin du rapport. Il ne contient aucun chemin de fichier personnel, seulement des noms.":
        "End of report. It holds no personal file path, only names.",
    "(absent)": "(missing)", "(vide)": "(empty)", "(version inconnue)": "(version unknown)",
    # --- diagnostic des moteurs, qui est joint au rapport
    "Lilian cherche ses moteurs dans :": "Lilian looks for its engines in:",
    "dossier présent": "folder present", "environnement (env)": "environment (env)",
    "python du moteur": "engine python", "moteurs embarqués": "bundled engines",
    "non (lancement depuis les sources ?)": "no (running from source?)",
    "(non défini)": "(not set)", "ABSENT": "MISSING",
    "Exécutables attendus :": "Expected executables:",
    "(cherché dans %s)": "(looked for in %s)",
    "dossier absent": "folder missing", "illisible (%s)": "unreadable (%s)",
    "(%d entrées) :": "(%d entries):",
    "INTROUVABLE (l'environnement n'a pas été construit)":
        "NOT FOUND (the environment was not built)",
    "Contenu de engines/": "Contents of engines/",
    "Contenu de engines/env/": "Contents of engines/env/",
    "Contenu de engines/vina/": "Contents of engines/vina/",
    "Exécutables de env/Library/bin/": "Executables in env/Library/bin/",
    "Exécutables": "Executables",
    "BUILD_REPORT.txt ABSENT du dossier des moteurs : la construction des moteurs n'est pas allée jusqu'au bout, ou le fichier n'a pas été copié dans l'installeur. Regarde l'artefact « Lilian-build-logs » de la compilation GitHub.":
        'BUILD_REPORT.txt MISSING from the engines folder: the engine build did not run to the end, or the file was not copied into the installer. Look at the \\u201cLilian-build-logs\\u201d artifact of the GitHub build.',
    "(illisible : %s)": "(unreadable: %s)",
    # Onglet « Moteurs ».
    "=== DIAGNOSTIC DES MOTEURS ===": "=== ENGINE DIAGNOSTIC ===",
    "--- VÉRIFICATION PAR IMPORT RÉEL ---": "--- CHECKED BY ACTUALLY IMPORTING ---",
    "s'importe": "imports fine",
    # Le libellé du bouton UNE FOIS VERROUILLÉ. Le « ✕ » collé devant en fait une chaîne distincte
    # de « Verrouillée », qui était traduite, elle : d'où un bouton resté français en pleine vue,
    # en 2D comme en 3D, alors que tout le reste de la barre était passé à l'anglais.
    "✕ Verrouillée": "✕ Locked",
    # Réouverture d'un calcul reconstitué depuis la sortie du moteur.
    "Ce résultat a été reconstitué à partir de la sortie du moteur (xtb.out) : le calcul est "
    "antérieur à la version 0.49, qui n'écrivait pas encore de fichier de résultat pour xtb. Les "
    "valeurs affichées sont celles du calcul ; en revanche les grilles et les tableaux détaillés "
    "n'ont pas été enregistrés à l'époque. Relance le calcul si tu en as besoin.":
        "This result was rebuilt from the engine output (xtb.out): the run predates version 0.49, "
        "which did not yet write a result file for xtb. The values shown are those of the run; the "
        "grids and the detailed tables, however, were not saved at the time. Run the calculation "
        "again if you need them.",
    "le dossier existe mais ne contient pas de fichier de résultat :":
        "the folder exists but holds no result file:",
    "Le dossier est vide : le calcul s'est arrêté avant d'écrire quoi que ce soit.":
        "The folder is empty: the run stopped before writing anything at all.",
    "contenu du dossier illisible : %s": "folder contents unreadable: %s",
    "Résultat rouvert depuis %s": "Result reopened from %s",
    # Les messages de la RÉOUVERTURE d'un calcul : ce que lit quelqu'un dont le résultat refuse de
    # s'ouvrir, c'est-à-dire au moment où il a le plus besoin d'être compris.
    "Impossible de rouvrir ce calcul :\n\n%s": "Cannot reopen this calculation:\n\n%s",
    "ce résultat n'a pas gardé de dossier de travail.\n\nLes calculs lancés avant la version 0.42 "
    "n'en gardaient pas toujours ; seuls leur résumé et leur code de reproductibilité sont "
    "disponibles.":
        "this result kept no working folder.\n\nRuns started before version 0.42 did not always "
        "keep one; only their summary and their reproducibility code are available.",
    "le dossier de ce calcul est introuvable :\n%s\n\nS'il a été déplacé, rouvre le projet depuis "
    "son nouvel emplacement.":
        "the folder of this calculation cannot be found:\n%s\n\nIf it has been moved, reopen the "
        "project from its new location.",
    "fichier de résultat illisible : %s": "result file unreadable: %s",
    "Ce résultat ne garde pas de dossier de calcul : il n'y a rien à rouvrir tel quel.":
        "This result keeps no calculation folder: there is nothing to reopen as it stands.",
    "Il garde en revanche son code de reproductibilité. Le reprendre REMET LES RÉGLAGES de ce "
    "calcul et en lance un nouveau — ce qui peut durer longtemps et remplacer la molécule en "
    "cours.\n\nCode : %s":
        "It does keep its reproducibility code. Reusing it RESTORES THE SETTINGS of that run and "
        "starts a new one — which can take a long time and replace the molecule you are working "
        "on.\n\nCode: %s",
    "Reprendre le code et relancer": "Reuse the code and run again",
    # Les TITRES des figures QTAIM/MM. Ils arrivaient par un paramètre par défaut et étaient
    # peints : ni le parcours des widgets ni le dictionnaire ne les voyaient, et une figure
    # téléchargée depuis la version anglaise sortait avec un titre français.
    "Densité électronique": "Electron density",
    "Graphe moléculaire QTAIM": "QTAIM molecular graph",
    "Comparaison des molécules": "Comparison of the molecules",
    "Diagramme NCI — interactions non covalentes": "NCI diagram — non-covalent interactions",
    "Énergie des contacts ligand–site": "Energy of the ligand–site contacts",
    "Densité au point critique et énergie du contact":
        "Density at the critical point and energy of the contact",
    # Les morceaux de la légende des barres, désormais assemblés un à un.
    "estimation d'Espinosa, E ≈ ½·V au point critique du contact":
        "Espinosa estimate, E ≈ ½·V at the critical point of the contact",
    "vert : allure de liaison hydrogène": "green: hydrogen-bond-like",
    "triés par atome du ligand": "sorted by ligand atom",
    # --- Journaux de moteurs : les dix derniers messages qui restaient soudés à leurs valeurs.
    "Couleurs d'origine rétablies": "Original colours restored",
    " (%d atome(s) remis)": " (%d atom(s) put back)",
    "ERREUR : téléchargement de micromamba impossible (%s). Vérifie ta connexion Internet.":
        "ERROR: micromamba could not be downloaded (%s). Check your Internet connection.",
    "Installation des paquets PyPI :": "Installing the PyPI packages:",
    "la première colonne doit s'appeler « ID » et la deuxième « SMILES » ; ici : « %s » et « %s »":
        "the first column must be called \u201cID\u201d and the second \u201cSMILES\u201d; "
        "here: \u201c%s\u201d and \u201c%s\u201d",
    "nuanceur de sommets :": "vertex shader:",
    "nuanceur de fragments :": "fragment shader:",
    "édition de liens des nuanceurs :": "shader linking:",
    "Référence TMS : reprise du cache (%s, calculée le %s)":
        "TMS reference: taken from the cache (%s, computed on %s)",
    "%d/%d conformère(s) retenu(s) (poids de Boltzmann ≥ %g %% à %g K) :":
        "%d/%d conformer(s) kept (Boltzmann weight ≥ %g %% at %g K):",
    "SMILES indisponible :": "SMILES not available:",
    # --- La voie « complexe déjà formé » : analyser une pose qu'on a déjà, sans redocker.
    "Un complexe déjà formé (PDB contenant protéine + ligand)":
        "A complex that already exists (a PDB holding protein + ligand)",
    "La pose est LUE dans le fichier : aucun docking n'est lancé. Tout le reste — région QM, "
    "densité, topologie, figures, tableau — est le calcul habituel.":
        "The pose is READ from the file: no docking is run. Everything else — QM region, density, "
        "topology, figures, table — is the usual calculation.",
    "Choisir le PDB…": "Choose the PDB…",
    "Code du ligand": "Ligand code",
    "détecté tout seul": "detected on its own",
    "Le code à trois lettres du ligand dans le PDB. Laissé vide, Lilian prend le plus gros résidu "
    "HETATM qui ne soit ni un solvant ni un ion.":
        "The three-letter code of the ligand in the PDB. Left empty, Lilian takes the largest "
        "HETATM residue that is neither a solvent nor an ion.",
    "SMILES du ligand": "Ligand SMILES",
    "nécessaire seulement si le ligand n'a pas ses H":
        "needed only if the ligand has no hydrogens",
    "Le SMILES sert UNIQUEMENT à replacer les hydrogènes du ligand s'il n'en porte pas. Les atomes "
    "lourds ne bougent pas : c'est bien la pose du fichier qui est analysée.":
        "The SMILES is used ONLY to put back the ligand's hydrogens if it carries none. The heavy "
        "atoms do not move: it really is the pose from the file that is analysed.",
    "pH de protonation": "Protonation pH",
    "pH auquel les hydrogènes manquants du récepteur sont ajoutés, si le fichier n'en porte pas.":
        "pH at which the receptor's missing hydrogens are added, if the file carries none.",
    "Une structure cristallographique ne porte presque jamais d'hydrogènes : les rayons X ne les "
    "voient pas. Or ce sont eux qui portent les liaisons hydrogène, c'est-à-dire l'essentiel de ce "
    "qu'une analyse QTAIM mesure. Lilian les ajoute, et dit toujours ce qu'il a ajouté.":
        "A crystal structure almost never carries hydrogens: X-rays do not see them. Yet they are "
        "what carries the hydrogen bonds, that is, most of what a QTAIM analysis measures. Lilian "
        "adds them, and always says what it added.",
    "Complexe protéine + ligand": "Protein + ligand complex",
    "Analyse QTAIM de la pose fournie": "QTAIM analysis of the pose you supplied",
    "Complexe": "Complex",
    # Les messages de la préparation.
    "fichier introuvable : %s": "file not found: %s",
    "lecture du PDB impossible : %s": "the PDB could not be read: %s",
    "ce fichier ne contient aucun atome (ni ATOM ni HETATM).":
        "this file holds no atom at all (neither ATOM nor HETATM).",
    "aucun ligand trouvé dans ce fichier.\n\nLilian cherche le plus gros résidu HETATM qui ne soit "
    "ni un solvant, ni un ion, et qui porte au moins six atomes lourds. Si le ligand est là sous "
    "un autre nom, indique son code de résidu.":
        "no ligand found in this file.\n\nLilian looks for the largest HETATM residue that is "
        "neither a solvent nor an ion, and that carries at least six heavy atoms. If the ligand is "
        "there under another name, give its residue code.",
    "ce fichier ne contient que le ligand : il n'y a pas de site à analyser.":
        "this file holds only the ligand: there is no site to analyse.",
    "les hydrogènes du récepteur n'ont PAS pu être ajoutés (%s). Les liaisons hydrogène du site "
    "seront absentes de l'analyse : c'est la plus grande part de ce qu'une analyse QTAIM mesure, "
    "et les énergies de contact en seront fortement sous-estimées.":
        "the receptor's hydrogens could NOT be added (%s). The hydrogen bonds of the site will be "
        "missing from the analysis: that is the largest part of what a QTAIM analysis measures, "
        "and the contact energies will be heavily underestimated.",
    "les hydrogènes du récepteur ont été ajoutés par PDBFixer à pH %.1f : ils ne viennent pas du "
    "fichier d'origine.":
        "the receptor's hydrogens were added by PDBFixer at pH %.1f: they do not come from the "
        "original file.",
    "LE LIGAND NE PORTE PAS D'HYDROGÈNES et ils n'ont pas pu être ajoutés (%s). L'analyse portera "
    "sur le squelette lourd seul : ses liaisons hydrogène seront absentes et les énergies de "
    "contact fortement sous-estimées. Donne le SMILES du ligand pour que ses hydrogènes soient "
    "placés sans rien deviner.":
        "THE LIGAND CARRIES NO HYDROGENS and they could not be added (%s). The analysis will cover "
        "the heavy skeleton alone: its hydrogen bonds will be missing and the contact energies "
        "heavily underestimated. Give the ligand's SMILES so that its hydrogens can be placed "
        "without guesswork.",
    "les hydrogènes du ligand ont été ajoutés d'après la géométrie : les atomes lourds, eux, n'ont "
    "pas bougé.":
        "the ligand's hydrogens were added from the geometry: the heavy atoms themselves did not "
        "move.",
    "le SMILES du ligand est nécessaire pour placer ses hydrogènes sans deviner ses liaisons":
        "the ligand's SMILES is needed to place its hydrogens without guessing its bonds",
    "coordonnées du ligand illisibles": "the ligand coordinates could not be read",
    "aucune liaison perçue dans le ligand": "no bond perceived in the ligand",
    "SMILES du ligand illisible : %s": "the ligand SMILES could not be read: %s",
    "le SMILES décrit %d atomes lourds, le fichier en contient %d : ce n'est pas la même molécule":
        "the SMILES describes %d heavy atoms, the file holds %d: this is not the same molecule",
    "le ligand du fichier ne correspond pas au SMILES fourni":
        "the ligand in the file does not match the SMILES you gave",
    "aucun hydrogène n'a pu être placé": "no hydrogen could be placed",
    "l'ajout des hydrogènes a déplacé les atomes lourds de %.3f Å : abandonné":
        "adding the hydrogens moved the heavy atoms by %.3f Å: given up",
    "PDBFixer n'a rien répondu": "PDBFixer gave no answer",
    "échec de PDBFixer": "PDBFixer failed",
    "le fichier protoné est vide": "the protonated file is empty",
    # --- Préparation d'un complexe déjà formé.
    "hydrogènes ajoutés au récepteur à pH %.1f : %d atomes → %d":
        "hydrogens added to the receptor at pH %.1f: %d atoms → %d",
    "hydrogènes ajoutés au ligand : %d atomes → %d":
        "hydrogens added to the ligand: %d atoms → %d",
    "le récepteur ne porte pas d'hydrogènes : ajout à pH %.1f":
        "the receptor carries no hydrogens: adding them at pH %.1f",
    "contacts sous %.1f kcal/mol écartés": "contacts below %.1f kcal/mol left out",
    "%d contact(s) de plus non tracé(s)": "%d further contact(s) not drawn",
    "Ce résultat ne garde ni dossier de calcul ni code de reproductibilité : il n'y a rien à "
    "rouvrir.":
        "This result keeps neither a calculation folder nor a reproducibility code: there is "
        "nothing to reopen.",
    "Le dossier contient %d fichier(s) : %s\n\nAucun n'a permis de reconstituer le résultat. Le "
    "calcul s'est peut-être arrêté en route, ou il a été produit par une version trop ancienne.":
        "The folder holds %d file(s): %s\n\nNone of them allowed the result to be rebuilt. The run "
        "may have stopped on the way, or it was produced by too old a version.",
    "Python des moteurs absent (compilation sans moteurs)":
        "engine Python missing (built without engines)",
    "import impossible (le Python des moteurs n'a rien répondu)":
        "import not possible (the engine Python gave no answer)",
    "diagnostic impossible : %s": "diagnostic not possible: %s",
    "vérification par import impossible : %s": "import check not possible: %s",
    "not found in the engines": "not found in the engines",
    "introuvable dans les moteurs": "not found in the engines",
    "outil de compilation (absent à l'exécution)": "build tool (not present at run time)",
    "compilée dans smina, sans version propre": "compiled into smina, no version of its own",
    # Journaux dont le texte fixe était soudé aux valeurs par une f-string : la phrase entière se
    # traduit d'un bloc, puis les valeurs y sont posées.
    "reprise : %d bloc(s) déjà faits, %d molécule(s) encore en course":
        "resuming: %d block(s) already done, %d molecule(s) still running",
    "conformère %d : échec (%s)": "conformer %d: failed (%s)",
    "conformère %d : optimisation non convergée": "conformer %d: optimisation did not converge",
    "… %d lignes précédentes non reproduites\n": "… %d earlier lines not reproduced\n",
    'Code de la chaîne affichée :': 'Code of the chain shown:',
    'Ce code contient la chaîne complète : les briques, leurs réglages et leurs bornes. Le relire reconstruit exactement le même criblage.': 'This code holds the whole chain: the blocks, their settings and their bounds. Reading it back rebuilds exactly the same screening run.',
    "Ouvrir une chaîne à partir d'un code :": 'Open a chain from a code:',
    'colle ici un code LIL1,SCREEN,…': 'paste a LIL1,SCREEN,… code here',
    'Ouvrir cette chaîne': 'Open this chain',
    'Copier': 'Copy',
    'Code copié.': 'Code copied.',
    'Aucun code saisi.': 'No code entered.',
    'Code refusé : %s': 'Code rejected: %s',
    'Ce code décrit un calcul %s, pas un criblage.': 'This code describes a %s calculation, not a screening run.',
    'Ce code ne contient aucune brique.': 'This code contains no block.',
    'Chaîne reconstruite : %d brique(s).': 'Chain rebuilt: %d block(s).',
    'Chaîne posée et liée. Double-clique sur le bloc CSV pour indiquer le fichier.': 'Chain laid out and linked. Double-click the CSV block to point at the file.',
    "chaînes prêtes à l'emploi…": 'ready-made chains…',
    'criblage : CSV → standardiser → physico-chimie → Lipinski → PAINS → docking → classement': 'screening: CSV → standardise → physico-chemistry → Lipinski → PAINS → docking → ranking',
    'Choisis une pose dans le tableau du docking pour voir ses interactions.': 'Pick a pose in the docking table to see its interactions.',
    'H sur carbone': 'H on carbon',
    'Enregistrer le diagramme (PNG 600 dpi)': 'Save the diagram (PNG 600 dpi)',
    'Copier le tableau': 'Copy the table',
    'Résidu': 'Residue',
    'Atome du récepteur': 'Receptor atom',
    'Atome du ligand': 'Ligand atom',
    'Angle (°) / remarque': 'Angle (°) / note',
    'Nom           : %s': 'Name          : %s',
    'Type          : %s': 'Type          : %s',
    'Date          : %s': 'Date          : %s',
    '%-*s : %s': '%-*s: %s',
    '%s : %s': '%s: %s',
    '• %s : %s': '• %s: %s',
    'Carte : %s': 'Map: %s',
    'Code indisponible : %s': 'Code unavailable: %s',
    ' — meilleur score %s kcal/mol': ' — best score %s kcal/mol',
    "essais d'import impossibles : %s": 'import attempts failed: %s',
    'cartes refaites : %s': 'maps rebuilt: %s',
    '%d exemplaire(s) : %s': '%d copy/copies: %s',
    'ERREUR :': 'ERROR:',
    'ERREUR : %s': 'ERROR: %s',
    'Commande : xtb mol.xyz %s': 'Command: xtb mol.xyz %s',
    "<span style='color:#0E6FB8'><b>Bleu : %s–%s</b> (%.3f Å)</span>": "<span style='color:#0E6FB8'><b>Blue: %s–%s</b> (%.3f Å)</span>",
    "<span style='color:#C0392B'><b>Rouge : %s–%s</b> (%.3f Å)</span>": "<span style='color:#C0392B'><b>Red: %s–%s</b> (%.3f Å)</span>",
    '(illisible : %s)': '(unreadable: %s)',
    'doublon de %s': 'duplicate of %s',
    'catalogue inconnu : %s': 'unknown catalogue: %s',
    'motif obligatoire absent (%s)': 'required pattern missing (%s)',
    'erreur — %s': 'error — %s',
    'Code illisible : %s': 'Unreadable code: %s',
    'Projet de travail impossible : %s': 'Working project failed: %s',
    'Enregistrement impossible : %s': 'Saving failed: %s',
    'Tirage %d : force maximale (kJ/mol/nm)': 'Pull %d: maximum force (kJ/mol/nm)',
    'Tirage %d : travail total (kJ/mol)': 'Pull %d: total work (kJ/mol)',
    # ---- Lot 101 : textes que le détecteur laissait passer (repli d'accents) ----
    "{auteur} — code sous licence <b>MIT</b>. Les logiciels embarqués restent sous leurs licences respectives (deux d'entre eux, smina et Open Babel, sont sous GPL-2.0) : voir le tableau ci-dessous et l'onglet <b>Crédits</b>.":
        '{auteur} — code under the <b>MIT</b> licence. The bundled programs stay under their own licences (two of them, smina and Open Babel, are under GPL-2.0): see the table below and the <b>Credits</b> tab.',
    "la plateforme graphique demandée n'est pas disponible sur cette machine : choisis la plateforme CPU. Le journal dit si le greffon CUDA est fourni avec Lilian — auquel cas c'est le matériel ou le pilote qui manque, et la même version marchera telle quelle sur une machine équipée.":
        'the requested graphics platform is not available on this machine: pick the CPU platform. The log says whether the CUDA plugin ships with Lilian — in which case it is the hardware or the driver that is missing, and this very build will run as it is on a machine that has one.',
    "la simulation a divergé pendant « %s », au pas %d : une coordonnée est devenue NaN.%s\n  Quand une force atteint quelques millions de kJ/mol/nm, c'est presque toujours l'une de ces trois causes, dans cet ordre : deux atomes superposés (regarde la distance au voisin ci-dessus — en dessous de 0,8 Å, c'est elle) ; un ligand mal paramétré, dont les ordres de liaison ou la charge nette sont faux (donne son SMILES dans les réglages pour lever le doute) ; un pas de temps trop grand pour les contraintes choisies (2 fs demande que les liaisons avec l'hydrogène soient contraintes, ou bien la répartition de masse des hydrogènes).":
        'the simulation blew up during “%s”, at step %d: a coordinate became NaN.%s\n  When a force reaches a few million kJ/mol/nm, it is almost always one of these three causes, in this order: two overlapping atoms (look at the nearest-neighbour distance above — below 0.8 Å, that is the one); a badly parameterised ligand, whose bond orders or net charge are wrong (give its SMILES in the settings to settle the doubt); a time step too large for the chosen constraints (2 fs requires that bonds to hydrogen be constrained, or else hydrogen mass repartitioning).',
    "le pas de temps est de %.1f fs alors que les hydrogènes pèsent %.3f u, c'est-à-dire que la répartition de masse n'est PAS appliquée. Au-delà de 2 fs, un pas ne tient que si les hydrogènes ont été alourdis ; sinon le pas dépasse la période des vibrations qui subsistent et la trajectoire diverge — tôt, et toujours. Deux remèdes, au choix : ramener le pas à 2 fs, ou cocher « HMR » dans les réglages et REFAIRE LA PRÉPARATION, l'alourdissement se décidant à la construction du système.":
        'the time step is %.1f fs while the hydrogens weigh %.3f u, that is, mass repartitioning is NOT applied. Beyond 2 fs, a step only holds if the hydrogens have been made heavier; otherwise the step exceeds the period of the vibrations that remain and the trajectory blows up — early, and always. Two remedies, as you prefer: bring the step back to 2 fs, or tick “HMR” in the settings and REDO THE PREPARATION, since the extra mass is decided when the system is built.',
    "Hydrogènes échangeables (O–H, N–H, S–H) : leur déplacement expérimental provient en grande partie de liaisons hydrogène INTERMOLÉCULAIRES, qu'un calcul sur molécule isolée — même avec un solvant implicite — ne contient pas. Mesuré sur l'éthanol à PBE0/def2-SVP : le OH ressort à +0,14 ppm avec C-PCM/CDCl₃ et à −0,52 ppm sans solvant, contre environ 2,6 ppm observé, tandis que CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) sont justes. Ces lignes sont marquées d'un ⚠ dans le tableau. Le bouton « Calibrer les H échangeables… » permet de recaler à partir d'un déplacement mesuré dans vos conditions, qui dépendent du solvant, de la concentration et de la température.":
        'Exchangeable hydrogens (O–H, N–H, S–H): their experimental shift comes largely from INTERMOLECULAR hydrogen bonds, which a calculation on an isolated molecule — even with an implicit solvent — does not contain. Measured on ethanol at PBE0/def2-SVP: the OH comes out at +0.14 ppm with C-PCM/CDCl₃ and at −0.52 ppm without solvent, against about 2.6 ppm observed, while CH₂ (3.50 against 3.72) and CH₃ (0.99 against 1.25) are right. These rows are marked with a ⚠ in the table. The “Calibrate exchangeable H…” button lets you rescale from a shift measured under your own conditions, which depend on the solvent, the concentration and the temperature.',
    'pKa : aucun groupe reconnu pour cet atome':
        'pKa: no group recognised for this atom',
    'aucune pose écartée':
        'no pose discarded',
    'code inconnu dans cette banque':
        'code unknown in this bank',
    'préparation du ligand impossible (':
        'ligand preparation failed (',
    'aucun ligand : docking aveugle sur toute la protéine':
        'no ligand: blind docking over the whole protein',
    "aucune n'a passé l'essai : OpenMM choisira":
        'none passed the test: OpenMM will choose',
    'aucune protéine trouvée dans la trajectoire.':
        'no protein found in the trajectory.',
    "aucun carbone : la RMN 13C/1H n'a pas d'objet ici":
        'no carbon: 13C/1H NMR has no object here',
    "aucun conformère n'a abouti (voir le journal)":
        'no conformer completed (see the log)',
    'Carte ESP (potentiel électrostatique)':
        'ESP map (electrostatic potential)',
    'Carte ESP après optimisation':
        'ESP map after optimisation',
    'Mémoire insuffisante. Réduis le nombre de fils de calcul dans « Extras », ou prends une base plus petite.':
        'Not enough memory. Reduce the number of compute threads in “Extras”, or pick a smaller basis set.',
    'aucun électron : singulet par défaut':
        'no electron: singlet by default',
    ' — aucun électron célibataire':
        ' — no unpaired electron',
    'aucun atome transmis à xtb.':
        'no atom passed to xtb.',
    "Carte ESP : xtb n'a pas écrit de fonction d'onde. ":
        'ESP map: xtb wrote no wavefunction. ',
    'le fichier ne porte aucun élément':
        'the file carries no element',
    "Ce n'est PAS un état de transition : aucune fréquence imaginaire. La recherche est retombée sur un minimum.":
        'This is NOT a transition state: no imaginary frequency. The search fell back onto a minimum.',
    'aucune cible de docking indiquée':
        'no docking target given',
    'docking : aucune pose notée':
        'docking: no pose scored',
    'Couleur des points critiques':
        'Critical point colour',
    "Nulle aux points critiques et aux noyaux. Utile pour situer les points critiques à l'œil : ils sont les creux de cette carte.":
        'Zero at the critical points and at the nuclei. Useful for spotting critical points by eye: they are the troughs of this map.',
    "aucun carbone α : ce fichier n'est pas une protéine":
        'no α carbon: this file is not a protein',
    'aucun moteur trouvé':
        'no engine found',
    'État : rendu par la CARTE':
        'State: rendered by the GRAPHICS CARD',
    "pas d'application Qt en cours":
        'no Qt application running',
    'Impossible de rouvrir cette campagne :\n\n%s':
        'This campaign cannot be reopened:\n\n%s',
    "Cette campagne n'a pas pu être rouverte : %s\n\nSes fichiers sont intacts dans %s — rien n'est perdu.":
        'This campaign could not be reopened: %s\n\nIts files are intact in %s — nothing is lost.',
    'Résultat non enregistré sur le disque (%s) : la réouverture ne marchera pas pour ce calcul.':
        'Result not saved to disk (%s): reopening will not work for this run.',
    'Supprimer cette session, ses molécules et ses résultats ?':
        'Delete this session, its molecules and its results?',
    'le dossier de cette campagne est introuvable :\n%s':
        'the folder of this campaign cannot be found:\n%s',
    'Campagne rouverte depuis %s — %d molécule(s) retenue(s), %d bloc(s) au bilan. Les fichiers sont dans ce dossier.':
        'Campaign reopened from %s — %d molecule(s) kept, %d block(s) in the summary. The files are in that folder.',
    'Les molécules encore en course à la fin, avec toutes les propriétés calculées.':
        'The molecules still in the running at the end, with every computed property.',
    'Chaîne non reconstruite (%s) : les fichiers restent accessibles.':
        'Chain not rebuilt (%s): the files remain accessible.',
    '              les réglages ci-dessus disent le niveau, la base, le solvant et la charge.':
        '              the settings above give the level, the basis set, the solvent and the charge.',
    "Enthalpie de liaison en solvant implicite GBn2, sans aucun terme d'entropie : à utiliser pour CLASSER des ligands sur une même protéine, jamais comme une énergie libre absolue.":
        'Binding enthalpy in the GBn2 implicit solvent, with no entropy term at all: use it to RANK ligands on one and the same protein, never as an absolute free energy.',
    "    ATTENTION : le plus petit côté de la boîte est INFÉRIEUR à deux fois la coupure. Chaque atome voit alors plusieurs images du même voisin, et les forces n'ont plus de sens.":
        '    WARNING: the smallest side of the box is SMALLER than twice the cutoff. Each atom then sees several images of the same neighbour, and the forces no longer mean anything.',
    "<br><span style='color:#C0392B'>Au-delà d'une centaine d'images, prévoyez un niveau semi-empirique ou une petite base : chaque image est une optimisation complète.</span>":
        "<br><span style='color:#C0392B'>Beyond a hundred or so frames, plan for a semi-empirical level or a small basis set: every frame is a full optimisation.</span>",
    '</code>) : <b>rien à télécharger, rien à installer, aucun bouton à cliquer</b>. Tout fonctionne hors ligne.':
        '</code>): <b>nothing to download, nothing to install, no button to click</b>. Everything works offline.',
}

# ===================================================================================================
#  Les groupes, dans l'ordre où ils sont fusionnés
# ===================================================================================================
#: Un groupe plus bas l'emporte sur un plus haut en cas de doublon : les textes les plus précis
#: vont à la fin. Cette liste doit rester APRÈS la définition de tous les groupes — placée avant,
#: elle ne voit pas ceux qui la suivent, et la moitié du dictionnaire manquerait sans rien signaler.
# Le lot 59 vit dans son propre fichier : ce sont 172 modèles relevés d'un coup par un balayage
# de la SOURCE, et les garder ensemble permet de retrouver d'où ils viennent.
from lilian.traduction_lot59 import LOT59  # noqa: E402
from lilian.traduction_repro import REPRO  # noqa: E402
from lilian.traduction_moteurs import MOTEURS  # noqa: E402
from lilian.traduction_md import MD  # noqa: E402
from lilian.traduction_qtaim import QTAIM  # noqa: E402
# Les textes rangés dans des structures de données, qu'aucune inspection d'appel ne peut voir.
from lilian.traduction_litteraux import LITTERAUX  # noqa: E402
# Noms chimiques, explications savantes et messages de moteur : hors de `lilian/ui`, mais affichés.
from lilian.traduction_noms import NOMS  # noqa: E402

# DEUX TABLES ÉTAIENT DANS LE MAUVAIS DICTIONNAIRE.
#
# `MORCEAUX_PANNEAUX` et `MORCEAUX_JOURNAUX` étaient bien chargées — mais dans `MORCEAUX`, le
# dictionnaire des FRAGMENTS, celui qu'interroge `tr_riche` pour remplacer des morceaux de
# phrase. Or les points d'affichage concernés appellent `tr_texte`, qui fait une correspondance
# EXACTE sur les tables de `TOUS`. La traduction existait donc, à la bonne place pour un
# traducteur et à la mauvaise pour celui qu'on employait.
#
# C'est ce qui a fait resurgir « CAT ajouté au dessin. » trois fois de suite : l'entrée était
# là, parfaitement juste, et introuvable par le traducteur qui la demandait. On cherche la
# chaîne, on la trouve au dictionnaire, on conclut que le bogue est ailleurs, et on recommence
# la fois suivante. Ces tables sont maintenant dans les DEUX : exacte et fragmentaire.
#
# Un test (`tests/test_lot94.py`) vérifie désormais que chaque table de chaque fichier
# `traduction*.py` est joignable par AU MOINS un des deux traducteurs.
TOUS = [DESSIN_2D, QUANTIQUE, DOCKING, DYNAMIQUE, CRIBLAGE, DIVERS, FICHIERS,
        REGLAGES_FIGURES, QTAIMMM, DERNIERS, PEINTS, JOURNAUX, LOT57,
        CRIBLAGE_DONNEES, CRIBLAGE_AIDES, MORCEAUX_PANNEAUX, MORCEAUX_JOURNAUX,
        RAPPORT, LOT59, REPRO, MOTEURS, MD, QTAIM, LITTERAUX, NOMS]