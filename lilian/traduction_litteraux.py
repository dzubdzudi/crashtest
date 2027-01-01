"""Textes français rangés dans des structures de données, et non passés à un appel.

POURQUOI CE FICHIER EXISTE À PART. Les quatre voies de fuite déjà connues concernaient toutes un
texte donné à un appel : un setter, un constructeur de widget, un gabarit formaté avant d'être
traduit. Celle-ci n'en est pas une. Le texte est écrit dans un tuple, une liste ou un
dictionnaire —

    for txt, col, val in (("tout", 0, True), ("rien", 0, False)):
        b = QPushButton(txt)

— et c'est une VARIABLE qui arrive au constructeur. Aucune inspection d'appel ne peut voir
« tout » : au moment où l'on regarde l'argument, il n'y a plus qu'un nom. Deux boutons sont ainsi
restés en français sous les yeux de tous, à côté de textes consciencieusement traduits, pendant
que le détecteur annonçait zéro.

Les entrées ci-dessous sont celles que `tools/francais_non_traduits.py` a relevées une fois sa
règle changée : dans un module d'interface, toute chaîne française doit avoir sa traduction, où
qu'elle soit écrite.
"""
from __future__ import annotations

from typing import Dict

#: Les textes relevés module par module, dans l'ordre des fichiers.
LITTERAUX: Dict[str, str] = {
    # ---- Panneau de calcul quantique
    "Optimisation + fréquences (IR)": "Optimisation + frequencies (IR)",
    "Calcul arrêté.": "Calculation stopped.",
    "(valeur attendue : la liste est complète)":
        "(expected value: the list is complete)",
    "<br><i>∇²ρ &lt; 0 et H &lt; 0 : liaison covalente. |V|/G &lt; 1 : couches fermées (ionique, "
    "liaison hydrogène). ε mesure l'écart à la symétrie cylindrique : nul pour une liaison "
    "simple, non nul pour une double ou une aromatique.</i>":
        "<br><i>∇²ρ &lt; 0 and H &lt; 0: covalent bond. |V|/G &lt; 1: closed shells (ionic, "
        "hydrogen bond). ε measures the departure from cylindrical symmetry: zero for a single "
        "bond, non-zero for a double or aromatic one.</i>",
    "Deux étapes": "Two stages",
    "Résultat rouvert.": "Result reopened.",
    "GIF animé (*.gif)": "Animated GIF (*.gif)",
    ";;Vidéo MP4 (*.mp4)": ";;MP4 video (*.mp4)",

    # ---- Cartes de densité
    "Densité ρ": "Density ρ",
    "Là où il y a des électrons. Échelle logarithmique : ρ varie d'un facteur mille entre un "
    "noyau et une interface, et en linéaire tout ce qui n'est pas un noyau serait noir.":
        "Where the electrons are. Logarithmic scale: ρ varies by a factor of a thousand between a "
        "nucleus and an interface, and on a linear scale everything that is not a nucleus would "
        "be black.",
    "La courbure de la densité. Rouge : charge concentrée (doublets libres, liaisons covalentes). "
    "Bleu : charge dépeuplée (couches fermées, liaisons hydrogène). Le trait noir est ∇²ρ = 0.":
        "The curvature of the density. Red: charge concentrated (lone pairs, covalent bonds). "
        "Blue: charge depleted (closed shells, hydrogen bonds). The black line is ∇²ρ = 0.",
    "La nature de l'interaction, et non sa seule présence. Bleu : attractif et dirigé. Vert : van "
    "der Waals. Rouge : gêne stérique. C'est le signe de λ₂ qui fait la distinction.":
        "The nature of the interaction, not merely its presence. Blue: attractive and directional. "
        "Green: van der Waals. Red: steric clash. The sign of λ₂ is what tells them apart.",
    "Gradient réduit s": "Reduced gradient s",
    "Il s'effondre vers zéro là où la densité devient plate entre deux fragments, c'est-à-dire "
    "exactement là où ils interagissent sans être liés.":
        "It collapses towards zero where the density goes flat between two fragments — that is, "
        "exactly where they interact without being bonded.",
    "serrés": "tight",
    "Cadrer le ligand": "Frame the ligand",
    "Remettre à plat": "Reset the view",
    "Atomes de la coupe": "Atoms in the slice",
    "Squelette projeté": "Projected skeleton",
    "très fine (~20 s)": "very fine (~20 s)",
    "plan choisi à la main": "plane chosen by hand",

    # ---- Couleurs
    "Couleur des atomes": "Atom colour",

    # ---- Docking
    "Docking arrêté.": "Docking stopped.",
    "Structure cible du docking": "Target structure of the docking run",
    "Numéro de la pose, par score croissant": "Pose number, by increasing score",
    "Score du moteur. Plus il est négatif, meilleur est l'ajustement.":
        "Engine score. The more negative it is, the better the fit.",
    "Score sans le terme métal ajouté (référence de comparaison)":
        "Score without the added metal term (comparison reference)",
    "Écarts quadratiques bornes basse et haute entre poses, renvoyés par le moteur. Ce N'EST PAS "
    "l'écart au ligand cristallographique.":
        "Lower- and upper-bound RMSDs between poses, as returned by the engine. This is NOT the "
        "deviation from the crystallographic ligand.",
    "Écart quadratique à la pose cristallographique, atomes lourds. C'est LE résultat d'un "
    "redocking : sous 2 Å, le moteur retrouve la pose expérimentale.":
        "RMSD to the crystallographic pose, heavy atoms. This is THE result of a redocking run: "
        "below 2 Å, the engine recovers the experimental pose.",
    "Le même écart, hydrogènes compris.": "The same deviation, hydrogens included.",
    "Nombre de contacts avec un métal du site": "Number of contacts with a metal of the site",
    "Interactions détectées pour cette pose": "Interactions detected for this pose",
    "le moteur hésite entre plusieurs modes.":
        "the engine is hesitating between several modes.",
    "toutes les poses décrivent le même mode de liaison.":
        "every pose describes the same binding mode.",
    "(empreinte ajoutée au lancement)": "(fingerprint added at launch)",
    "Le moteur retrouve la pose expérimentale (critère usuel : moins de 2 Å).":
        "The engine recovers the experimental pose (usual criterion: under 2 Å).",
    "Au-delà de 2 Å : le moteur ne retrouve PAS la pose expérimentale. Augmenter l'exhaustivité "
    "ou resserrer la boîte aide souvent.":
        "Beyond 2 Å: the engine does NOT recover the experimental pose. Raising exhaustiveness or "
        "tightening the box often helps.",
    "échec": "failed",

    # ---- Moteurs
    "Tous les moteurs sont <b>inclus dans Lilian</b> (dossier <code>":
        "Every engine is <b>bundled with Lilian</b> (folder <code>",

    # ---- Fichiers d'un calcul
    "CODE DE REPRODUCTIBILITÉ": "REPRODUCIBILITY CODE",
    "— (ce calcul n'en a pas gardé)": "— (this calculation kept none)",
    "RÉGLAGES EMPLOYÉS": "SETTINGS USED",
    "RÉSULTATS PRINCIPAUX": "MAIN RESULTS",
    "FICHIERS DU CALCUL": "FILES OF THE CALCULATION",
    "Dans Lilian : onglet Reproducibility, colle le code ci-dessus, puis « Appliquer ».":
        "In Lilian: Reproducibility tab, paste the code above, then \"Apply\".",
    "Ailleurs    : la géométrie de départ et le fichier d'entrée du moteur sont dans ce dossier ;":
        "Elsewhere   : the starting geometry and the engine input file are in this folder;",

    # ---- Affichage 3D
    "la carte graphique n'a rien renvoyé": "the graphics card returned nothing",

    # ---- Carte des interactions
    "Ligand dessiné en 2D au centre, résidus en cercles autour, traits pointillés colorés.":
        "Ligand drawn in 2D at the centre, residues as circles around it, coloured dotted lines.",
    "Type\tRésidu\tAtome récepteur\tAtome ligand\tDistance (Å)\tAngle (°)\tRemarque":
        "Type\tResidue\tReceptor atom\tLigand atom\tDistance (Å)\tAngle (°)\tNote",

    # ---- Fenêtre principale
    "Tous les fichiers compris (*.lilian *.mol *.sdf *.xyz *.pdb *.mol2 *.cif);;Projet Lilian "
    "(*.lilian);;MDL molfile (*.mol);;SDF (*.sdf);;XYZ (*.xyz);;PDB (*.pdb);;Mol2 (*.mol2);;CIF "
    "(*.cif);;Tous (*)":
        "All supported files (*.lilian *.mol *.sdf *.xyz *.pdb *.mol2 *.cif);;Lilian project "
        "(*.lilian);;MDL molfile (*.mol);;SDF (*.sdf);;XYZ (*.xyz);;PDB (*.pdb);;Mol2 "
        "(*.mol2);;CIF (*.cif);;All files (*)",
    " ».": "\".",

    # ---- RMN
    "valeur calculée (GIAO)": "computed value (GIAO)",
    "Écart-type": "Standard deviation",
    "1 conformère": "1 conformer",
    ", TMS calculé": ", TMS computed",
    "Écrans magnétiques GIAO calculés par PySCF.":
        "GIAO magnetic shieldings computed by PySCF.",

    # ---- Reproductibilité
    "Code appliqué.": "Code applied.",

    # ---- Balayage de géométrie
    "Vous désignerez QUATRE atomes : d'abord le couple bleu, puis le couple rouge.":
        "You will pick FOUR atoms: the blue pair first, then the red pair.",
    "Vous désignerez QUATRE atomes : le couple bleu (premier scan), puis le couple rouge (second "
    "scan, lancé depuis la géométrie d'arrivée du premier).":
        "You will pick FOUR atoms: the blue pair (first scan), then the red pair (second scan, "
        "started from the final geometry of the first).",

    # ---- Criblage virtuel
    " (tronqué)": " (truncated)",
    "tout": "all",
    "rien": "none",
    "filtrer": "filter",
    "La chaîne contient %d brique(s) lourde(s) — %s. Les compter revient à les faire tourner sur "
    "l'échantillon : cela peut prendre longtemps.":
        "The chain contains %d heavy block(s) — %s. Counting them amounts to running them on the "
        "sample: this can take a long time.",
    "Sur les %d molécules du fichier, cela ferait de l'ordre de <b>%d</b> — proportion mesurée sur "
    "l'échantillon, pas un décompte exact.":
        "Out of the %d molecules in the file, that would be on the order of <b>%d</b> — a "
        "proportion measured on the sample, not an exact count.",
    "CSV final — molécules retenues": "Final CSV — molecules kept",
    "Toutes les molécules, retirées comprises. Les colonnes de propriétés sont vides là où le "
    "calcul n'a pas eu lieu : une molécule écartée au deuxième bloc n'a pas été docké.":
        "Every molecule, discarded ones included. Property columns are empty where the "
        "calculation never happened: a molecule dropped at the second block was never docked.",
    "Molécules retirées — ": "Discarded molecules — ",

    # ---- Dessin 2D
    "Rien n'a pu être ajouté.": "Nothing could be added.",
    "Ajouté : ": "Added: ",
    " — échec : ": " — failed: ",

    # ---- Dynamique moléculaire : rouvrir le rapport
    "Rapport final": "Final report",
    "Rapport de dynamique": "Dynamics report",
    "Rouvre la page du rapport : courbes survolables, résumé chiffré, réglages employés et "
    "méthode.":
        "Reopens the report page: hoverable curves, numerical summary, settings used and method.",
    "Aucune page de rapport dans ce dossier pour l'instant : elle est écrite par l'étape "
    "d'analyse, à la fin de la production.":
        "No report page in this folder yet: it is written by the analysis stage, at the end of "
        "the production run.",
    "La page du rapport n'a pas été retrouvée dans le dossier de ce calcul. Les fichiers de la "
    "trajectoire, eux, y sont toujours : relancer l'étape d'analyse la réécrit.":
        "The report page was not found in this calculation's folder. The trajectory files are "
        "still there: running the analysis stage again rewrites it.",

    # ---- Chemin de réaction : l'abscisse n'est pas une distance entre deux atomes
    "%d images, coordonnée de réaction 0 → %.2f Å (chemin parcouru, écart quadratique cumulé) ; "
    "barrière ≈ <b>%.1f kJ/mol</b> (%.1f kcal/mol) ; optimisations convergées : %s, non "
    "convergées : %s%s":
        "%d images, reaction coordinate 0 → %.2f Å (path length, cumulative RMSD); barrier ≈ "
        "<b>%.1f kJ/mol</b> (%.1f kcal/mol); optimisations converged: %s, not converged: %s%s",

    # ---- Scan : contrôle du ressort
    "Contrôle : sur une image dont la contrainte est tenue, l'énergie de l'optimisation et le "
    "point simple diffèrent de %.2e Eh. Le point simple est donc refait à chaque image pour le "
    "reste du scan.":
        "Check: on an image whose constraint is satisfied, the optimisation energy and the single "
        "point differ by %.2e Eh. The single point is therefore repeated on every image for the "
        "rest of the scan.",

    # ---- Bande élastique : ce que vaut une barrière semi-empirique
    "Barrière de %.0f kJ/mol obtenue en semi-empirique. GFN2 est paramétré sur des géométries et "
    "des énergies d'interaction, pas sur des états de transition : au-delà de %.0f kJ/mol, lis ce "
    "nombre comme un ordre de grandeur et non comme une barrière. Pour une valeur citable, "
    "reprends le sommet en OptTS puis fais-en un point simple au niveau DFT voulu.":
        "Barrier of %.0f kJ/mol from a semi-empirical method. GFN2 is parameterised on geometries "
        "and interaction energies, not on transition states: above %.0f kJ/mol, read this number "
        "as an order of magnitude and not as a barrier. For a citable value, take the top through "
        "OptTS and then run a single point at the DFT level you want.",
    "Une barrière très haute peut aussi dire que les deux bouts ne sont PAS reliés par une étape "
    "élémentaire : une bande élastique relie toujours ce qu'on lui donne, même s'il faut rompre "
    "et former plusieurs liaisons à la fois. Le chemin obtenu est alors le moins coûteux de ceux "
    "que la bande pouvait emprunter, pas un mécanisme.":
        "A very high barrier can also mean the two ends are NOT connected by an elementary step: "
        "an elastic band always connects whatever it is given, even when several bonds must break "
        "and form at once. The path obtained is then the cheapest of those the band could take, "
        "not a mechanism.",
    "Chemin de réaction": "Reaction path",

    # ---- Musique d'ambiance
    "Sonate pour piano nº 14 en do dièse mineur, op. 27 nº 2 (« au clair de lune »), premier "
    "mouvement — Ludwig van Beethoven, 1801. L'œuvre est dans le domaine public. Ce que vous "
    "entendez n'est pas un enregistrement : Lilian synthétise la figure d'ouverture et son "
    "squelette harmonique à partir des notes, de sorte que rien de ce que quelqu'un a joué n'est "
    "redistribué.":
        "Piano Sonata No. 14 in C♯ minor, Op. 27 No. 2 (\"Moonlight\"), first movement — Ludwig "
        "van Beethoven, 1801. The work is in the public domain. What you hear is not a recording: "
        "Lilian synthesises the opening figure and its harmonic skeleton from the notes, so that "
        "nothing anyone performed is redistributed.",
    "Musique d'ambiance…": "Ambient music…",
    "Musique d'ambiance": "Ambient music",
    "Un fond sonore, à l'arrêt par défaut : l'ouverture de la sonate au clair de lune, que Lilian "
    "synthétise lui-même à partir des notes.":
        "A background sound, off by default: the opening of the Moonlight Sonata, which Lilian "
        "synthesises itself from the notes.",
    "Jouer une musique d'ambiance": "Play ambient music",
    "Ou bien ton propre fichier WAV, si tu préfères une vraie interprétation :":
        "Or your own WAV file, if you would rather have a real performance:",
    "(aucun : Lilian joue sa propre synthèse)": "(none: Lilian plays its own synthesis)",
    "Un fichier que tu désignes n'est ni copié ni redistribué : Lilian le lit depuis l'endroit où "
    "il est.":
        "A file you point to is neither copied nor redistributed: Lilian reads it where it sits.",
    "La musique n'a pas pu démarrer : %s": "The music could not start: %s",
    "Son WAV (*.wav)": "WAV sound (*.wav)",
    "Fichier de musique": "Music file",
    "Parcourir…": "Browse…",
    "Retirer": "Remove",
    "Volume": "Volume",

    # ---- Diagnostic des plateformes de calcul
    "greffons fournis dans le paquet : %s": "plugins shipped in the package: %s",
    "  %s est fourni mais n'a pas démarré : matériel ou pilote absent sur cette machine, pas un "
    "défaut du paquet.":
        "  %s is shipped but did not start: hardware or driver missing on this machine, not a "
        "fault of the package.",
    "  Le dossier des greffons est introuvable : impossible de dire si %s est fourni. Réinstaller "
    "les moteurs (Info → Moteurs) remet un jeu cohérent.":
        "  The plugins folder cannot be found: there is no way to tell whether %s is shipped. "
        "Reinstalling the engines (Info → Engines) restores a consistent set.",
    "  Le greffon %s EST fourni avec Lilian : ce n'est donc pas un défaut du logiciel, c'est cette "
    "machine qui ne peut pas l'utiliser — carte graphique absente ou pilote trop ancien. Sur une "
    "machine équipée et à jour, la même version de Lilian utilisera %s sans rien avoir à "
    "installer.":
        "  The %s plugin IS shipped with Lilian: this is not a fault of the software, it is this "
        "machine that cannot use it — no graphics card, or too old a driver. On an equipped and "
        "up-to-date machine, this very version of Lilian will use %s with nothing to install.",
    "  Le greffon %s n'est PAS fourni avec cette installation de Lilian : aucune carte graphique "
    "n'y changera rien. C'est l'installation des moteurs qu'il faut reprendre (Info → Moteurs).":
        "  The %s plugin is NOT shipped with this installation of Lilian: no graphics card will "
        "change that. It is the engine installation that must be redone (Info → Engines).",

    # ---- Suppression d'une session
    "Supprimer la session…": "Delete session…",
    "Supprimer la session « %s » ?": "Delete session \"%s\"?",
    "Tous les résultats qu'elle contient seront perdus. Cette action ne peut pas être annulée.":
        "Every result it contains will be lost. This cannot be undone.",
    "Renommer la session": "Rename the session",
    "Ajouté : %s": "Added: %s",
    " — échec : %s": " — failed: %s",
    "glisser : tourner · molette : zoom": "drag: rotate · wheel: zoom",
    "%d chaîne(s), %d résidus — environ %d%% d'hélice et %d%% de brin (estimation géométrique)":
        "%d chain(s), %d residues — about %d%% helix and %d%% strand (geometric estimate)",
    "La carte ESP n'a pas pu être construite ; les fréquences, elles, sont valides : %s":
        "The ESP map could not be built; the frequencies, however, are valid: %s",
    # ---- Redocking : l'écart avec les hydrogènes
    "hydrogènes de la référence ajoutés par le calcul (absents du cristal) : cet écart contient "
    "leur placement":
        "reference hydrogens added by the software (absent from the crystal): this deviation "
        "includes their placement",
    "nombres d'hydrogènes différents (%d contre %d) : protonation non comparable":
        "different hydrogen counts (%d against %d): protonation not comparable",
    "écart avec hydrogènes incalculable (%s)": "deviation with hydrogens not computable (%s)",
    # ---- 8ᵉ famille : textes qui étaient des f-strings
    "%s  ·  %d atomes": "%s  ·  %d atoms",
    "%s — pose %s (score %s)": "%s — pose %s (score %s)",
    "%s ouvert dans la session « %s ».": "%s opened in session \u201c%s\u201d.",
    "Niveau « %s » inconnu pour %s": "Unknown level \u201c%s\u201d for %s",
    "Format non géré pour l'édition : %s": "Unsupported format for editing: %s",
    "Téléchargement de micromamba : %s": "Downloading micromamba: %s",
    "résultat illisible : %s": "unreadable result: %s",
    "Format non géré : %s": "Unsupported format: %s",
    "résultat PySCF illisible : %s": "PySCF result could not be read: %s",
    "Fréquences de l'image %d/%d…": "Frequencies for frame %d/%d…",
    "score d'accessibilité synthétique indisponible : %s":
        "synthetic accessibility score unavailable: %s",
    "Afficher : %s": "Show: %s",
    "il faut au moins deux colonnes (ID puis SMILES) ; en-tête lu : %s":
        "at least two columns are needed (ID then SMILES); header read: %s",
    "classement sur « %s » : %d molécule(s) notées, %d écartée(s)":
        "ranked on \u201c%s\u201d: %d molecule(s) scored, %d dropped",
    "SMILES illisible pour %s : %s": "SMILES could not be read for %s: %s",
    "bloc non exécutable : %s": "block cannot be run: %s",
    "%s : %d fréquence(s) imaginaire(s) à l'essai %d, on suit le mode %.0f cm⁻¹":
        "%s: %d imaginary frequency(ies) at attempt %d, following the %.0f cm⁻¹ mode",
    "Ligne XYZ invalide : %r": "Invalid XYZ line: %r",
    "fichier introuvable : %s": "file not found: %s",
    "ligand illisible": "ligand could not be read",
    "Projet introuvable : %s": "Project not found: %s",
    "SMARTS illisible : %s": "SMARTS could not be read: %s",
    # ---- 9ᵉ famille : gabarits enfin enrobés, qui révèlent des traductions manquantes
    "; modes mous (entre %d et %d cm⁻¹) : %d": "; soft modes (between %d and %d cm⁻¹): %d",
    "RMSD impossible : ": "RMSD not possible: ",
    "Affichage impossible : ": "Cannot display: ",
    "Diagnostic impossible : %s: %s": "Diagnosis not possible: %s: %s",
    "Campagne rouverte : %d pose(s) relues sur le disque.":
        "Campaign reopened: %d pose(s) read back from disk.",
    "impossible : ": "not possible: ",
    "%s en cours…": "%s running…",
    "Reconstruction impossible : %s": "Rebuild not possible: %s",
    "Fonction d'onde illisible : %s": "Wavefunction could not be read: %s",
    "%d ligne(s) affichée(s)%s": "%d row(s) shown%s",
    "illisible : %s": "could not be read: %s",
    "%s  (non produite en amont)": "%s  (not produced upstream)",
    # ---- Diagramme d'interactions : libellés rangés dans lilian/dock/interactions.py
    "Liaison hydrogène": "Hydrogen bond",
    "Contact π–alkyle": "π–alkyl contact",
    "Contact hydrophobe": "Hydrophobic contact",
    "Empilement π–π (parallèle)": "π–π stacking (parallel)",
    "Empilement π–π (en T)": "π–π stacking (T-shaped)",
    "Interaction π–cation": "π–cation interaction",
    "Pont salin": "Salt bridge",
    "Liaison halogène": "Halogen bond",
    "Coordination métallique": "Metal coordination",
    "Contact défavorable": "Unfavourable contact",
    "van der Waals (bordure de poche)": "van der Waals (pocket rim)",
    "• %s — %s%s, %.2f Å": "• %s — %s%s, %.2f Å",
    "(empreinte ajoutée au lancement)": "(fingerprint added at launch)",
    "protéine introuvable : %s": "protein not found: %s",
    "vue en ruban : %s": "ribbon view: %s",
    # ---- RMN
    "Déplacements chimiques": "Chemical shifts",
    "Informations générales": "General information",
    "Multiplicité estimée": "Estimated multiplicity",
    "Nombre de H au-dessus de chaque pic": "Number of H above each peak",
    "Référence": "Reference",
    "Calcul": "Calculation",
    "Conformères": "Conformers",
    "Écran du TMS, carbone": "TMS shielding, carbon",
    "Écran du TMS, hydrogène": "TMS shielding, hydrogen",
    "Façon d'obtenir la référence": "How the reference was obtained",
    "Relation employée": "Relation used",
    "aucune — les valeurs sont des écrans σ, pas des δ":
        "none — the values are σ shieldings, not δ shifts",
    "Niveau": "Level",
    "Milieu": "Medium",
    "Température": "Temperature",
    "Signaux": "Signals",
    "Conformère": "Conformer",
    "E relative (kJ/mol)": "Relative E (kJ/mol)",
    "Poids": "Weight",
    "Écart au plus stable (Å)": "Deviation from the most stable (Å)",
    "État": "State",
    "retenu": "kept",
    "écarté (poids sous le seuil)": "dropped (weight below the threshold)",
    "le plus stable": "the most stable",
    "<b>%s</b>  (%d signaux)": "<b>%s</b>  (%d signals)",
    "L'écart est mesuré sur les atomes lourds, après le meilleur recalage possible sur le "
    "conformère le plus stable : il décrit une différence de FORME, pas un déplacement dans "
    "l'espace.":
        "The deviation is measured on the heavy atoms, after the best possible fit onto the most "
        "stable conformer: it describes a difference in SHAPE, not a displacement in space.",
    "Seuil de rejet : poids sous %g %%. Les écrans affichés sont la moyenne pondérée des "
    "conformères retenus.":
        "Rejection threshold: weight below %g %%. The shieldings shown are the weighted average "
        "of the conformers kept.",
    "Les structures sont écrites dans « geometries/ » du dossier du calcul, un fichier .xyz par "
    "conformère — onglet Files.":
        "The structures are written in \u201cgeometries/\u201d inside the calculation folder, one "
        ".xyz file per conformer — Files tab.",
    "Ce résultat date d'une version qui ne gardait pas le détail des conformères. Relance le "
    "calcul pour l'obtenir.":
        "This result comes from a version that did not keep the conformer detail. Run the "
        "calculation again to get it.",
    "Multiplicité au premier ordre (règle du n+1). L'écartement des raies n'est PAS à l'échelle "
    "de l'axe : un couplage de 7 Hz à 400 MHz vaut 0,0175 ppm. Aucune constante de couplage "
    "n'est calculée.":
        "First-order multiplicity (the n+1 rule). The line spacing is NOT to the scale of the "
        "axis: a 7 Hz coupling at 400 MHz is 0.0175 ppm. No coupling constant is calculated.",
    "géométries non écrites : %s": "geometries not written: %s",
    "δ = σ(TMS) − σ(atome)": "δ = σ(TMS) − σ(atom)",
    "calculé": "computed",
    "désactivée": "disabled",
    "RDKit absent": "RDKit not available",
    "TMS : aucun C ou H trouvé": "TMS: no C or H found",
    "TMS : construction impossible (%s)": "TMS: cannot be built (%s)",
    "Règle du n+1 : un proton voisin de n protons équivalents donne n+1 raies, dans les "
    "proportions du triangle de Pascal. Le CH₃ d'un éthyle, voisin des deux protons du CH₂, sort "
    "en triplet 1:2:1.\n\nL'ÉCARTEMENT N'EST PAS À L'ÉCHELLE : un couplage de 7 Hz à 400 MHz vaut "
    "0,0175 ppm, soit moins d'un pixel sur cet axe. La forme du massif est juste, son étalement "
    "est indicatif. Aucune constante de couplage n'est calculée — un calcul GIAO n'en donne pas.":
        "The n+1 rule: a proton next to n equivalent protons gives n+1 lines, in the proportions "
        "of Pascal's triangle. The CH₃ of an ethyl group, next to the two protons of the CH₂, "
        "comes out as a 1:2:1 triplet.\n\nTHE SPACING IS NOT TO SCALE: a 7 Hz coupling at 400 MHz "
        "is 0.0175 ppm, less than one pixel on this axis. The shape of the multiplet is right, "
        "its spread is indicative. No coupling constant is calculated — a GIAO calculation does "
        "not give one.",
    "Écrit « 3H », « 2H »… au-dessus de chaque massif, sous une accolade qui embrasse toutes ses "
    "raies. Les protons magnétiquement équivalents sont comptés ensemble.":
        "Writes \u201c3H\u201d, \u201c2H\u201d… above each multiplet, under a brace that spans all "
        "its lines. Magnetically equivalent protons are counted together.",
    "un nombre de voisins ne peut pas être négatif : %r":
        "a number of neighbours cannot be negative: %r",
    "Occultation des atomes : %s": "Atom occlusion: %s",
    "sphères en triangles (%d atomes, %d triangles)":
        "spheres as triangles (%d atoms, %d triangles)",
    "panneaux, profondeur de la SURFACE": "billboards, depth of the SURFACE",
    "panneaux, profondeur du CENTRE (gl_FragDepth refusé) — une orbitale peut traverser la moitié "
    "avant d'un atome":
        "billboards, depth of the CENTRE (gl_FragDepth refused) — an orbital can cut through the "
        "front half of an atom",
    "sphères refusées (%s) ; repli sur le panneau": "spheres refused (%s); falling back to billboards",
    "aucun": "none",
    # ---- RMN : boutons par noyau, export, et vocabulaire « hydrogène » plutôt que « proton »
    "Valeurs ¹H sur la molécule": "¹H values on the molecule",
    "Valeurs ¹³C sur la molécule": "¹³C values on the molecule",
    "Masquer les valeurs ¹H": "Hide the ¹H values",
    "Masquer les valeurs ¹³C": "Hide the ¹³C values",
    "Enregistrer en PNG (600 dpi)": "Save as PNG (600 dpi)",
    "Enregistrer le spectre": "Save the spectrum",
    "Image PNG (*.png)": "PNG image (*.png)",
    "Il n'y a pas encore de spectre à enregistrer.": "There is no spectrum to save yet.",
    "%d image(s) écrite(s), %d dpi :\n%s": "%d image(s) written, %d dpi:\n%s",
    "Qt a refusé d'écrire %s": "Qt refused to write %s",
    "Hydrogène n°": "Hydrogen no.",
    "Calibrer les hydrogènes échangeables": "Calibrate the exchangeable hydrogens",
    "Aucun hydrogène échangeable (O–H, N–H, S–H) dans ce résultat.":
        "No exchangeable hydrogen (O–H, N–H, S–H) in this result.",
    "Règle du n+1 : un hydrogène voisin de n hydrogènes équivalents donne n+1 raies, dans les "
    "proportions du triangle de Pascal. Le CH₃ d'un éthyle, voisin des deux H du CH₂, sort en "
    "triplet 1:2:1.\n\nL'ÉCARTEMENT N'EST PAS À L'ÉCHELLE : un couplage de 7 Hz à 400 MHz vaut "
    "0,0175 ppm, soit moins d'un pixel sur cet axe. La forme du massif est juste, son étalement "
    "est indicatif. Aucune constante de couplage n'est calculée — un calcul GIAO n'en donne pas.":
        "The n+1 rule: a hydrogen next to n equivalent hydrogens gives n+1 lines, in the "
        "proportions of Pascal's triangle. The CH₃ of an ethyl group, next to the two H of the "
        "CH₂, comes out as a 1:2:1 triplet.\n\nTHE SPACING IS NOT TO SCALE: a 7 Hz coupling at "
        "400 MHz is 0.0175 ppm, less than one pixel on this axis. The shape of the multiplet is "
        "right, its spread is indicative. No coupling constant is calculated — a GIAO calculation "
        "does not give one.",
    "Écrit « 3H », « 2H »… au-dessus de chaque massif, sous une accolade qui embrasse toutes ses "
    "raies. Les H magnétiquement équivalents sont comptés ensemble.":
        "Writes \u201c3H\u201d, \u201c2H\u201d… above each multiplet, under a brace that spans all "
        "its lines. Magnetically equivalent H are counted together.",
    "Écrit le ou les spectres dans une image à 600 points par pouce — la résolution demandée par "
    "la plupart des revues pour une figure au trait.\n\nLe tracé est REDESSINÉ à cette taille, il "
    "n'est pas agrandi : les traits et les caractères restent nets au lieu de se pixeliser.":
        "Writes the spectrum, or spectra, to an image at 600 dots per inch — the resolution most "
        "journals ask for a line figure.\n\nThe plot is REDRAWN at that size, not enlarged: lines "
        "and characters stay sharp instead of turning into pixels.",
    "Écrit chaque déplacement ¹H à côté de son hydrogène dans la vue 3D. Les valeurs "
    "disparaissent aussi quand on referme ce panneau.":
        "Writes each ¹H shift next to its hydrogen in the 3D view. The values also disappear when "
        "this panel is closed.",
    "Écrit chaque déplacement ¹³C à côté de son carbone dans la vue 3D. Les valeurs "
    "disparaissent aussi quand on referme ce panneau.":
        "Writes each ¹³C shift next to its carbon in the 3D view. The values also disappear when "
        "this panel is closed.",
    # ---- occultation des atomes
    "nuanceur de sphères : %s": "sphere shader: %s",
    "attribut « pos » introuvable": "attribute \u201cpos\u201d not found",
    "panneaux, profondeur du CENTRE (gl_FragDepth refusé) — une orbitale peut traverser la "
    "moitié avant d'un atome":
        "billboards, depth of the CENTRE (gl_FragDepth refused) — an orbital can cut through the "
        "front half of an atom",
    "Hydrogène échangeable (%s) : son déplacement réel vient surtout des liaisons hydrogène entre "
    "molécules, absentes d'un calcul sur molécule isolée. Compte plusieurs ppm d'écart, et utilise "
    "« Calibrer les H échangeables… » pour recaler sur une valeur mesurée dans TES conditions.":
        "Exchangeable hydrogen (%s): its real shift comes mostly from hydrogen bonds between "
        "molecules, which a calculation on an isolated molecule does not have. Expect several ppm "
        "of discrepancy, and use \u201cCalibrate the exchangeable H…\u201d to match a value measured "
        "under YOUR conditions.",
    "Le déplacement d'un hydrogène échangeable dépend du solvant, de la concentration et de la "
    "température : il n'existe pas de correction universelle. Donne la valeur <b>mesurée</b> pour "
    "un de ces H, dans tes conditions, et Lilian en déduit le décalage à appliquer aux H du même "
    "type.":
        "The shift of an exchangeable hydrogen depends on the solvent, the concentration and the "
        "temperature: there is no universal correction. Give the <b>measured</b> value for one of "
        "these H, under your conditions, and Lilian works out the offset to apply to the H of the "
        "same kind.",
    "Calibrer les H échangeables…": "Calibrate the exchangeable H…",
    # ---- dynamique : une seule frise, qui bifurque
    "Suite": "Next",
    "Production": "Production",
    "Tirage (SMD)": "Pulling (SMD)",
    "Fenêtres (umbrella)": "Windows (umbrella)",
    "Fenêtres + PMF": "Windows + PMF",
    "Dynamique libre, à température et pression imposées. C'est la trajectoire dont on tire les "
    "RMSD, les liaisons hydrogène, la MM/GBSA.":
        "Free dynamics at imposed temperature and pressure. This is the trajectory the RMSD, the "
        "hydrogen bonds and the MM/GBSA are taken from.",
    "On tire le ligand à vitesse constante et l'on enregistre la force. Donne un chemin de sortie "
    "et un travail, à partir desquels se préparent les fenêtres.":
        "The ligand is pulled at constant velocity and the force is recorded. Gives an exit path "
        "and a work, from which the windows are set up.",
    "Une série de dynamiques contraintes le long de la coordonnée, chacune autour d'une valeur "
    "imposée. C'est l'échantillonnage dont le PMF a besoin.":
        "A series of restrained dynamics along the coordinate, each around an imposed value. This "
        "is the sampling the PMF needs.",
    "Les fenêtres, puis la reconstruction du profil d'énergie libre par WHAM.":
        "The windows, then the reconstruction of the free-energy profile by WHAM.",
    "Les quatre étapes précédentes sont les mêmes pour tout le monde. C'est ici que le chemin se "
    "sépare : production libre, tirage, ou fenêtres.":
        "The four previous steps are the same for everyone. This is where the path splits: free "
        "production, pulling, or windows.",
    "Les quatre étapes précédentes ne dépendent pas de ce choix : le moteur les exécute de la "
    "même façon pour les quatre suites, dans le même dossier. Changer de suite ne les refait donc "
    "pas — on peut équilibrer une fois, produire, puis revenir tirer le ligand sans repasser par "
    "la préparation.":
        "The four previous steps do not depend on this choice: the engine runs them the same way "
        "for all four continuations, in the same folder. Changing the continuation therefore does "
        "not redo them — you can equilibrate once, produce, then come back and pull the ligand "
        "without going through the preparation again.",
    "Suite choisie : %s. Les étapes communes déjà faites sont conservées.":
        "Continuation chosen: %s. The common steps already done are kept.",
    # ---- musique d'ambiance : titres et réductions
    "Sonate au clair de lune — Beethoven": "Moonlight Sonata — Beethoven",
    "Lacrimosa, Requiem — Mozart": "Lacrimosa, Requiem — Mozart",
    "Prélude en mi mineur, op. 28 nº 4 — Chopin": "Prelude in E minor, Op. 28 No. 4 — Chopin",
    "Gymnopédie nº 1 — Satie": "Gymnopédie No. 1 — Satie",
    "Prélude en ut majeur, BWV 846 — Bach": "Prelude in C major, BWV 846 — Bach",
    "Sonate K. 545, allegro — Mozart": "Sonata K. 545, allegro — Mozart",
    "Ouverture du premier mouvement : les triolets continus, les octaves tenues et la mélodie "
    "pointée qui entre à la cinquième mesure.":
        "Opening of the first movement: the continuous triplets, the held octaves and the dotted "
        "melody that enters in the fifth bar.",
    "L'introduction d'orchestre : le balancement à 12/8 et la figure qui monte par soupirs, avant "
    "l'entrée du chœur. Ce n'est pas la ligne de chant.":
        "The orchestral introduction: the 12/8 lilt and the figure rising in sighs, before the "
        "choir enters. This is not the vocal line.",
    "La main gauche qui descend par demi-tons sous une mélodie presque immobile.":
        "The left hand descending by semitones under an almost motionless melody.",
    "Les premières mesures : la basse qui alterne deux accords, la mélodie au-dessus.":
        "The first bars: the bass alternating two chords, the melody above.",
    "Les seize premières mesures, transcrites note à note : la figure ne change pas, seule "
    "l'harmonie se déplace.":
        "The first sixteen bars, note for note: the figure never changes, only the harmony moves.",
    "Le thème d'ouverture sur sa basse d'Alberti.": "The opening theme over its Alberti bass.",
    "%s — %s, %d. L'œuvre est dans le domaine public. Ce que vous entendez n'est pas un "
    "enregistrement : Lilian le synthétise à partir des notes, de sorte que rien de ce que "
    "quelqu'un a joué n'est redistribué. %s":
        "%s — %s, %d. The work is in the public domain. What you hear is not a recording: Lilian "
        "synthesises it from the notes, so that nothing anyone performed is redistributed. %s",
    "Tout jouer dans un ordre aléatoire, en boucle": "Play everything in random order, looping",
    "Les morceaux sont battus comme un jeu de cartes : chacun passe une fois avant que le tour ne "
    "recommence, et jamais deux fois de suite. Tirer au hasard à chaque fois donnerait des "
    "répétitions immédiates, qui s'entendent comme un défaut.":
        "The pieces are shuffled like a deck of cards: each one plays once before the round starts "
        "again, and never twice in a row. Drawing at random each time would give immediate "
        "repeats, which sound like a fault.",
    "Morceau": "Piece",
}
