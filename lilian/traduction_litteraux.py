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
}
