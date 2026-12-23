"""Détails — unités, chemin des données, et comment vérifier chaque résultat ailleurs.

Pourquoi un fichier à part : ces sections répondent à une question différente des autres. Le reste
de la page Détails explique CE QUE Lilian calcule ; celles-ci expliquent COMMENT le nombre voyage —
ce qui est écrit sur le disque, dans quel format, avec quelles unités, quelle commande est lancée,
ce qui revient, comment c'est converti, et par quel moyen on peut refaire le même calcul ailleurs
pour contrôler.

C'est la partie qui rend un résultat vérifiable. Un chiffre qu'on ne peut pas refaire dans un autre
logiciel n'est pas un résultat scientifique, c'est une impression.
"""
from __future__ import annotations


#: Facteurs de conversion employés par Lilian, avec leur valeur exacte telle qu'elle est écrite
#: dans le code. Ce tableau n'est pas décoratif : une conversion fausse est l'erreur la plus
#: difficile à repérer, parce que le résultat reste plausible.
CONVERSIONS = [
    ("1 hartree (E<sub>h</sub>)", "627,509474 kcal/mol", "énergies xtb et PySCF vers kcal/mol"),
    ("1 hartree (E<sub>h</sub>)", "2625,499639 kJ/mol", "énergies vers kJ/mol"),
    ("1 hartree (E<sub>h</sub>)", "27,211386 eV", "orbitales, gaps HOMO–LUMO"),
    ("1 bohr (a<sub>0</sub>)", "0,52917721092 Å", "grilles de densité, gradients, laplacien"),
    ("1 kcal/mol", "4,184 kJ/mol", "énergies de docking vers le système international"),
    ("1 kJ/mol", "0,239006 kcal/mol", "sorties OpenMM vers les unités de la chimie"),
    ("k<sub>B</sub>T à 298,15 K", "0,592 kcal/mol", "pondération de Boltzmann des conformères"),
]

#: Ce que chaque méthode écrit, envoie, reçoit et comment le refaire ailleurs.
#: (méthode, ce qui est écrit, commande lancée, ce qui revient, unités, comment vérifier)
CHEMINS = [
    (
        "xtb — optimisation, fréquences, scan",
        "<code>depart.xyz</code> : première ligne le nombre d'atomes, deuxième un commentaire "
        "portant le code de reproductibilité, puis une ligne par atome « El x y z » en "
        "<b>ångströms</b>, avec six décimales. Les contraintes éventuelles vont dans "
        "<code>xtb.inp</code> (blocs <code>$constrain</code> et <code>$scan</code>).",
        "<code>xtb depart.xyz --opt tight --gfn 2 --chrg 0 --uhf 0 --parallel N</code>, "
        "lancé dans le dossier du résultat, avec <code>--alpb water</code> si un solvant est "
        "demandé. La ligne exacte est recopiée dans <code>resume_lilian.txt</code>.",
        "<code>xtbopt.xyz</code> (géométrie finale), <code>xtbout.json</code>, "
        "<code>g98.out</code> pour les fréquences, <code>xtbscan.log</code> pour un scan, et la "
        "sortie standard complète dans <code>xtb.log</code>.",
        "Énergie totale en <b>hartree</b> dans le fichier, convertie en kcal/mol pour l'affichage. "
        "Fréquences en <b>cm⁻¹</b>, intensités IR en km/mol. Longueurs en ångströms.",
        "Reprendre <code>depart.xyz</code> et la ligne de commande du résumé, les passer à un xtb "
        "installé séparément : la même version donne les mêmes chiffres au centième de kcal/mol "
        "près. L'énergie brute en hartree est dans <code>xtbout.json</code>, donc indépendante de "
        "toute conversion faite par Lilian.",
    ),
    (
        "PySCF — HF, DFT, MP2, CCSD(T), fréquences",
        "<code>depart.xyz</code> comme ci-dessus, et <code>entree_pyscf.py</code> : le script "
        "Python réellement exécuté, avec la base, la fonctionnelle, la charge, la multiplicité, "
        "la grille, le seuil de convergence et la correction de dispersion.",
        "Le python de l'environnement des moteurs exécute <code>entree_pyscf.py</code> dans un "
        "<b>processus séparé</b>. Ce n'est pas un détail d'architecture : un calcul qui diverge ou "
        "épuise la mémoire ne peut pas emporter Lilian avec lui.",
        "<code>result.json</code> (énergies, moments, charges, fréquences), "
        "<code>molden.input</code> (fonction d'onde), <code>final.xyz</code>, et "
        "<code>pyscf.log</code>.",
        "Énergies en <b>hartree</b> dans <code>result.json</code> ; l'écart affiché est converti en "
        "kcal/mol. Moment dipolaire en <b>debye</b>. Charges sans unité. Écrans RMN en <b>ppm</b>.",
        "<code>entree_pyscf.py</code> se relance tel quel avec n'importe quelle installation de "
        "PySCF : c'est un script ordinaire, sans rien de propre à Lilian. "
        "<code>molden.input</code> s'ouvre dans Multiwfn, Avogadro ou GaussView, ce qui permet de "
        "refaire les orbitales, l'ESP ou une analyse QTAIM de son côté.",
    ),
    (
        "Docking — AutoDock Vina et smina",
        "<code>recepteur.pdbqt</code> et <code>ligand.pdbqt</code>, préparés par Meeko ; la boîte "
        "(centre et dimensions en ångströms) et la graine vont dans <code>config.txt</code>. Le "
        "récepteur préparé est aussi gardé en <code>recepteur_prepare.pdb</code>, pour qu'on voie "
        "ce qui a été protoné et complété.",
        "<code>vina --receptor … --ligand … --config config.txt --seed S "
        "--exhaustiveness E --num_modes N</code>, ou la ligne smina équivalente avec son fichier "
        "de score personnalisé quand le mode métalloprotéine est choisi.",
        "<code>poses.pdbqt</code> (toutes les poses, dans l'ordre du score), "
        "<code>poses.sdf</code>, et le journal du moteur.",
        "Affinité en <b>kcal/mol</b>, telle que Vina la rend — <b>aucune conversion</b> n'est "
        "appliquée. RMSD en ångströms.",
        "La graine est écrite : relancer la même ligne avec la même graine donne exactement les "
        "mêmes poses. Sans la graine, Vina est stochastique et les scores bougent de quelques "
        "dixièmes de kcal/mol. <code>poses.sdf</code> s'ouvre dans PyMOL ou Discovery Studio.",
    ),
    (
        "Dynamique moléculaire — OpenMM",
        "<code>system.xml</code> (le système sérialisé : champ de force, contraintes, barostat), "
        "<code>depart.pdb</code> (boîte solvatée telle qu'elle part), <code>integrator.xml</code>, "
        "et <code>etat_*.xml</code> à la fin de chaque étape.",
        "Le script de l'étape est exécuté par le python des moteurs, dans un processus séparé. La "
        "plateforme retenue (CUDA, HIP, OpenCL ou CPU), la précision et la raison du choix sont "
        "écrites en tête du journal.",
        "<code>trajectoire.dcd</code>, <code>journal.csv</code> (pas, temps, énergies, "
        "température, volume, densité), et <code>final.pdb</code>.",
        "Énergies en <b>kJ/mol</b> — c'est l'unité d'OpenMM, et le fichier la garde telle quelle. "
        "Températures en kelvins, pression en bars, temps en picosecondes, longueurs en "
        "<b>nanomètres</b> dans les fichiers OpenMM (attention : le reste de Lilian est en Å).",
        "<code>system.xml</code> plus <code>depart.pdb</code> suffisent à refaire la trajectoire "
        "avec un OpenMM quelconque : ce sont les fichiers d'échange officiels du projet. "
        "<code>trajectoire.dcd</code> se lit avec MDTraj, VMD ou PyMOL.",
    ),
    (
        "Scan relaxé",
        "Pour xtb, <code>xtb.inp</code> porte <code>$constrain distance: i, j, auto</code> et "
        "<code>$scan 1: d₀, d₁, N</code> — les deux bornes et le nombre d'images, exactement comme "
        "elles ont été saisies. Pour PySCF, un fichier de géométrie par image.",
        "Une seule commande xtb pour tout le scan ; pour PySCF, une optimisation contrainte par "
        "image, lancée en série.",
        "<code>xtbscan.log</code> contient les géométries et l'énergie de chaque image. Le CSV "
        "exportable donne distance, énergie relative et nombre de fréquences imaginaires.",
        "Distances en <b>ångströms</b>, énergies relatives en <b>kcal/mol</b> rapportées au minimum "
        "de la série — pas à la première image. La « barrière » affichée est l'écart entre le "
        "maximum et ce minimum.",
        "Le CSV s'ouvre dans n'importe quel tableur ; les énergies absolues restent dans "
        "<code>xtbscan.log</code> en hartree, de quoi refaire la conversion à la main. Les bornes "
        "demandées figurent dans le code de reproductibilité : c'est le moyen de vérifier que le "
        "scan exécuté est bien celui qu'on a demandé.",
    ),
    (
        "QTAIM et dock QTAIM/MM",
        "<code>molden.input</code> de la région QM, la liste des atomes figés, et les paramètres du "
        "plan (origine, deux vecteurs, demi-largeurs) pour chaque carte.",
        "La topologie est cherchée par Lilian elle-même sur la densité relue du fichier Molden : "
        "points critiques par la méthode de Newton sur ∇ρ, classés par les signes des valeurs "
        "propres de la hessienne.",
        "<code>cps.csv</code> (un point critique par ligne), les grilles en <code>.npy</code>, et "
        "les figures en PNG à 600 dpi.",
        "ρ en <b>électrons par bohr³</b>, ∇²ρ en <b>électrons par bohr⁵</b>, énergies V, G et H en "
        "<b>hartree par bohr³</b>. Les coordonnées des points critiques sont en ångströms, les "
        "dérivées en unités atomiques : c'est la convention de la littérature QTAIM, et la "
        "conversion est faite explicitement par le facteur bohr → Å du tableau ci-dessus.",
        "<code>molden.input</code> se charge dans <b>Multiwfn</b>, qui est la référence du domaine "
        "pour l'analyse QTAIM : les ρ et ∇²ρ aux points critiques doivent coïncider. C'est la "
        "vérification la plus utile de tout Lilian, parce que la topologie est la seule partie que "
        "Lilian calcule elle-même au lieu de la déléguer.",
    ),
]

#: Ce qui fait qu'un résultat n'est PAS reproductible, et ce que Lilian fait pour chacun.
ALEAS = [
    ("Graine du générateur aléatoire",
     "Docking, plongement de conformères, dynamique : tous tirent au sort. La graine est écrite "
     "dans le code de reproductibilité et dans <code>resume_lilian.txt</code>. Laissée vide, elle "
     "est tirée au hasard — mais alors la valeur tirée est enregistrée, pas la case vide."),
    ("Version des moteurs",
     "Deux versions de xtb ne donnent pas exactement la même énergie. La version réellement "
     "installée est lue sur le disque et affichée dans Info → Crédits, en gras. C'est celle-là "
     "qu'il faut écrire dans un article, pas celle que Lilian déclare embarquer."),
    ("Nombre de cœurs",
     "Il ne change pas le résultat d'un calcul convergé, mais il change l'ordre des sommations en "
     "virgule flottante, donc les derniers chiffres. Il est enregistré."),
    ("Carte graphique",
     "En dynamique, CUDA en précision mixte et le processeur en double précision ne donnent pas "
     "la même trajectoire — c'est attendu, une trajectoire est chaotique. Les grandeurs moyennes, "
     "elles, doivent coïncider. La plateforme employée est écrite en tête du journal."),
    ("Ordre des atomes",
     "Il décide de la numérotation de tout le reste. Les fichiers <code>depart.xyz</code> et "
     "<code>final.xyz</code> le fixent ; les indices des points critiques et des contacts y "
     "renvoient."),
]


#: Les mêmes conversions, en anglais. Les VALEURS sont les mêmes chaînes : un test compare les deux
#: listes nombre par nombre, parce qu'une conversion qui diverge entre deux langues est une erreur
#: qu'on ne verrait jamais.
CONVERSIONS_EN = [
    ("1 hartree (E<sub>h</sub>)", "627.509474 kcal/mol", "xtb and PySCF energies into kcal/mol"),
    ("1 hartree (E<sub>h</sub>)", "2625.499639 kJ/mol", "energies into kJ/mol"),
    ("1 hartree (E<sub>h</sub>)", "27.211386 eV", "orbitals, HOMO–LUMO gaps"),
    ("1 bohr (a<sub>0</sub>)", "0.52917721092 Å", "density grids, gradients, Laplacian"),
    ("1 kcal/mol", "4.184 kJ/mol", "docking energies into SI units"),
    ("1 kJ/mol", "0.239006 kcal/mol", "OpenMM output into the units of chemistry"),
    ("k<sub>B</sub>T at 298.15 K", "0.592 kcal/mol", "Boltzmann weighting of conformers"),
]

CHEMINS_EN = [
    (
        "xtb — optimisation, frequencies, scan",
        "<code>depart.xyz</code>: the atom count on the first line, a comment carrying the "
        "reproducibility code on the second, then one line per atom, “El x y z”, in "
        "<b>ångströms</b> with six decimals. Any constraints go into <code>xtb.inp</code> "
        "(<code>$constrain</code> and <code>$scan</code> blocks).",
        "<code>xtb depart.xyz --opt tight --gfn 2 --chrg 0 --uhf 0 --parallel N</code>, run inside "
        "the result folder, with <code>--alpb water</code> when a solvent is requested. The exact "
        "line is copied into <code>resume_lilian.txt</code>.",
        "<code>xtbopt.xyz</code> (the final geometry), <code>xtbout.json</code>, "
        "<code>g98.out</code> for frequencies, <code>xtbscan.log</code> for a scan, and the whole "
        "standard output in <code>xtb.log</code>.",
        "Total energy in <b>hartree</b> in the file, converted to kcal/mol for display. Frequencies "
        "in <b>cm⁻¹</b>, IR intensities in km/mol. Lengths in ångströms.",
        "Take <code>depart.xyz</code> and the command line from the summary and hand them to a "
        "separately installed xtb: the same version gives the same numbers to within a hundredth of "
        "a kcal/mol. The raw energy in hartree sits in <code>xtbout.json</code>, so it does not "
        "depend on any conversion Lilian made.",
    ),
    (
        "PySCF — HF, DFT, MP2, CCSD(T), frequencies",
        "<code>depart.xyz</code> as above, and <code>entree_pyscf.py</code>: the Python script "
        "actually executed, carrying the basis, the functional, the charge, the multiplicity, the "
        "grid, the convergence threshold and the dispersion correction.",
        "The engine environment's Python executes <code>entree_pyscf.py</code> in a <b>separate "
        "process</b>. That is not an architectural detail: a calculation that diverges or exhausts "
        "memory cannot take Lilian down with it.",
        "<code>result.json</code> (energies, moments, charges, frequencies), "
        "<code>molden.input</code> (the wavefunction), <code>final.xyz</code>, and "
        "<code>pyscf.log</code>.",
        "Energies in <b>hartree</b> in <code>result.json</code>; the displayed difference is "
        "converted to kcal/mol. Dipole moment in <b>debye</b>. Charges dimensionless. NMR "
        "shieldings in <b>ppm</b>.",
        "<code>entree_pyscf.py</code> runs as it stands against any PySCF installation: it is an "
        "ordinary script with nothing specific to Lilian in it. <code>molden.input</code> opens in "
        "Multiwfn, Avogadro or GaussView, which lets you redo the orbitals, the ESP or a QTAIM "
        "analysis yourself.",
    ),
    (
        "Docking — AutoDock Vina and smina",
        "<code>recepteur.pdbqt</code> and <code>ligand.pdbqt</code>, prepared by Meeko; the box "
        "(centre and dimensions in ångströms) and the seed go into <code>config.txt</code>. The "
        "prepared receptor is also kept as <code>recepteur_prepare.pdb</code>, so you can see what "
        "was protonated and completed.",
        "<code>vina --receptor … --ligand … --config config.txt --seed S --exhaustiveness E "
        "--num_modes N</code>, or the equivalent smina line with its custom scoring file when "
        "metalloprotein mode is chosen.",
        "<code>poses.pdbqt</code> (every pose, in score order), <code>poses.sdf</code>, and the "
        "engine's log.",
        "Affinity in <b>kcal/mol</b>, exactly as Vina reports it — <b>no conversion</b> is applied. "
        "RMSD in ångströms.",
        "The seed is recorded: re-running the same line with the same seed gives exactly the same "
        "poses. Without a seed Vina is stochastic and the scores move by a few tenths of a "
        "kcal/mol. <code>poses.sdf</code> opens in PyMOL or Discovery Studio.",
    ),
    (
        "Molecular dynamics — OpenMM",
        "<code>system.xml</code> (the serialised system: force field, constraints, barostat), "
        "<code>depart.pdb</code> (the solvated box as it starts), <code>integrator.xml</code>, and "
        "<code>etat_*.xml</code> at the end of each stage.",
        "The stage's script is executed by the engine environment's Python, in a separate process. "
        "The platform chosen (CUDA, HIP, OpenCL or CPU), the precision and the reason for the "
        "choice are written at the head of the log.",
        "<code>trajectoire.dcd</code>, <code>journal.csv</code> (step, time, energies, temperature, "
        "volume, density), and <code>final.pdb</code>.",
        "Energies in <b>kJ/mol</b> — that is OpenMM's unit and the file keeps it as such. "
        "Temperatures in kelvin, pressure in bar, time in picoseconds, and lengths in "
        "<b>nanometres</b> inside OpenMM files. Mind that one: the rest of Lilian is in ångströms.",
        "<code>system.xml</code> plus <code>depart.pdb</code> are enough to redo the trajectory with "
        "any OpenMM: they are the project's own exchange files. <code>trajectoire.dcd</code> reads "
        "in MDTraj, VMD or PyMOL.",
    ),
    (
        "Relaxed scan",
        "For xtb, <code>xtb.inp</code> carries <code>$constrain distance: i, j, auto</code> and "
        "<code>$scan 1: d₀, d₁, N</code> — both bounds and the frame count, exactly as they were "
        "typed. For PySCF, one geometry file per frame.",
        "A single xtb command for the whole scan; for PySCF, one constrained optimisation per "
        "frame, run in series.",
        "<code>xtbscan.log</code> holds the geometries and the energy of each frame. The exportable "
        "CSV gives distance, relative energy and the number of imaginary frequencies.",
        "Distances in <b>ångströms</b>, relative energies in <b>kcal/mol</b> against the minimum of "
        "the series — not against the first frame. The “barrier” shown is the gap between the "
        "maximum and that minimum.",
        "The CSV opens in any spreadsheet; the absolute energies stay in <code>xtbscan.log</code> in "
        "hartree, so the conversion can be redone by hand. The requested bounds appear in the "
        "reproducibility code, which is how you check that the scan that ran is the scan you asked "
        "for.",
    ),
    (
        "QTAIM and the QTAIM/MM dock",
        "The QM region's <code>molden.input</code>, the list of frozen atoms, and the plane "
        "parameters (origin, two vectors, half-widths) for each map.",
        "The topology is found by Lilian itself on the density read back from the Molden file: "
        "critical points by Newton's method on ∇ρ, classified by the signs of the eigenvalues of "
        "the Hessian.",
        "<code>cps.csv</code> (one critical point per line), the grids as <code>.npy</code>, and the "
        "figures as 600 dpi PNGs.",
        "ρ in <b>electrons per bohr³</b>, ∇²ρ in <b>electrons per bohr⁵</b>, the energies V, G and H "
        "in <b>hartree per bohr³</b>. Critical-point coordinates are in ångströms and the "
        "derivatives in atomic units: that is the convention of the QTAIM literature, and the "
        "conversion goes explicitly through the bohr → Å factor in the table above.",
        "<code>molden.input</code> loads into <b>Multiwfn</b>, the reference tool of the field for "
        "QTAIM analysis: the ρ and ∇²ρ values at the critical points should agree. This is the most "
        "useful check in the whole of Lilian, because the topology is the one part Lilian computes "
        "itself instead of delegating it.",
    ),
]

ALEAS_EN = [
    ("The random seed",
     "Docking, conformer embedding and dynamics all draw at random. The seed is written into the "
     "reproducibility code and into <code>resume_lilian.txt</code>. Left empty it is drawn at "
     "random — but then the drawn value is what gets recorded, not the empty field."),
    ("The engine versions",
     "Two versions of xtb do not give exactly the same energy. The version actually installed is "
     "read off the disk and shown in Info → Credits, in bold. That is the one to put in a paper, "
     "not the one Lilian declares it bundles."),
    ("The core count",
     "It does not change the result of a converged calculation, but it changes the order of the "
     "floating-point summations, hence the last digits. It is recorded."),
    ("The graphics card",
     "In dynamics, CUDA in mixed precision and the CPU in double precision do not give the same "
     "trajectory — that is expected, a trajectory is chaotic. The averaged quantities, on the other "
     "hand, must agree. The platform used is written at the head of the log."),
    ("The atom order",
     "It fixes the numbering of everything else. <code>depart.xyz</code> and <code>final.xyz</code> "
     "pin it down; the indices of critical points and contacts refer to it."),
]


def _lignes_conversions(en: bool = False) -> str:
    tetes = (("Quantity", "Equals", "Used for") if en
             else ("Grandeur", "Vaut", "Employée pour"))
    out = ["<table cellspacing='0' cellpadding='4'>",
           "<tr style='background:#eef1f5'><th align='left'>%s</th>"
           "<th align='left'>%s</th><th align='left'>%s</th></tr>" % tetes]
    for i, (a, b, c) in enumerate(CONVERSIONS_EN if en else CONVERSIONS):
        fond = "#f7f8fa" if i % 2 else "#ffffff"
        out.append(f"<tr style='background:{fond}'><td>{a}</td><td><b>{b}</b></td>"
                   f"<td>{c}</td></tr>")
    out.append("</table>")
    return "".join(out)


#: Les cinq intitulés de ligne, dans les deux langues.
INTITULES = {
    False: ("Ce qui est écrit", "Ce qui est lancé", "Ce qui revient", "Unités",
            "Comment vérifier ailleurs"),
    True: ("What is written", "What is run", "What comes back", "Units",
           "How to check elsewhere"),
}


def _bloc_chemin(nom, ecrit, commande, recu, unites, verif, en: bool = False) -> str:
    a, b, c, d, e = INTITULES[bool(en)]
    return (f"<h4>{nom}</h4>"
            "<table cellspacing='0' cellpadding='5'>"
            f"<tr><td width='150' valign='top' style='background:#eef1f5'><b>{a}</b>"
            f"</td><td valign='top'>{ecrit}</td></tr>"
            f"<tr><td valign='top' style='background:#eef1f5'><b>{b}</b></td>"
            f"<td valign='top'>{commande}</td></tr>"
            f"<tr><td valign='top' style='background:#eef1f5'><b>{c}</b></td>"
            f"<td valign='top'>{recu}</td></tr>"
            f"<tr><td valign='top' style='background:#eef1f5'><b>{d}</b></td>"
            f"<td valign='top'>{unites}</td></tr>"
            f"<tr><td valign='top' style='background:#eef1f5'><b>{e}</b></td>"
            f"<td valign='top'>{verif}</td></tr>"
            "</table>")


def verification_html() -> str:
    """Les sections 12 à 15 de la page Détails."""
    chemins = "".join(_bloc_chemin(*c) for c in CHEMINS)
    aleas = "".join(f"<li><b>{a}.</b> {b}</li>" for a, b in ALEAS)
    return f"""
<h3>12. Unités et facteurs de conversion</h3>
<p>Lilian emploie les unités de la littérature de chaque domaine, et non une unité unique : les
énergies quantiques en hartree et kcal/mol, les énergies de dynamique en kJ/mol parce que c'est
l'unité d'OpenMM, les densités en unités atomiques parce que c'est la convention QTAIM. Mélanger
ces conventions est l'erreur la plus difficile à voir, puisque le résultat reste plausible. Les
facteurs employés sont donc écrits ici, avec la valeur exacte qui figure dans le code.</p>
{_lignes_conversions()}
<p><b>Un piège à connaître.</b> Les fichiers d'OpenMM expriment les longueurs en
<b>nanomètres</b>, alors que tout le reste de Lilian est en <b>ångströms</b>. La conversion se fait
à la frontière, au moment d'écrire et de relire les fichiers de dynamique. En lisant soi-même un
<code>depart.pdb</code> ou un <code>system.xml</code>, il faut s'en souvenir : un facteur 10 sur
une distance ne provoque aucune erreur, seulement un résultat faux.</p>
<p><b>Énergie relative.</b> Partout où Lilian affiche un ΔE, il est rapporté au <b>minimum de la
série considérée</b>, pas à la première valeur ni à une référence extérieure. Pour un scan, c'est
le minimum des images ; pour un jeu de conformères, celui du jeu. L'énergie absolue reste dans le
fichier de résultat, en hartree, de sorte qu'on puisse toujours refaire le calcul autrement.</p>

<h3>13. Ce qui est écrit, envoyé, calculé et relu — méthode par méthode</h3>
<p>Chaque calcul laisse sur le disque de quoi le refaire sans Lilian. L'onglet <b>Files</b> du
panneau de résultat liste ces fichiers avec, pour chacun, ce qu'il est et à quoi il sert ; le
<code>resume_lilian.txt</code> qu'on y trouve rassemble le code de reproductibilité, tous les
réglages employés et la ligne de commande exacte. Ce qui suit dit, méthode par méthode, ce que
contiennent ces fichiers et comment s'en servir ailleurs.</p>
{chemins}

<h3>14. Pourquoi deux exécutions peuvent différer</h3>
<p>Un calcul n'est pas reproductible par magie : il l'est parce que tout ce qui l'influence est
enregistré. Voici ce qui l'influence, et ce que Lilian en fait.</p>
<ul>{aleas}</ul>
<p>Le <b>code de reproductibilité</b> (onglet Reproducibility) rassemble tout cela en une ligne. Le
coller dans Lilian relance le même calcul à l'identique ; le coller dans un article permet à un
lecteur de savoir exactement ce qui a été fait, y compris les réglages qu'on aurait oublié de
mentionner.</p>

<h3>15. Comment contrôler un résultat, concrètement</h3>
<p>Dans l'ordre de ce que cela coûte, du plus rapide au plus sérieux.</p>
<ol>
<li><b>Relire le résumé.</b> <code>resume_lilian.txt</code> dit ce qui a réellement été lancé.
C'est le premier contrôle, et il attrape l'erreur la plus fréquente : un réglage qu'on croyait
avoir changé et qui ne l'était pas.</li>
<li><b>Comparer l'entrée à ce qu'on voulait.</b> <code>depart.xyz</code> contient la géométrie
réellement envoyée. Une molécule mal construite donne un calcul juste sur une mauvaise
structure.</li>
<li><b>Vérifier la convergence.</b> Le journal du moteur dit si l'optimisation a convergé ou si
elle s'est arrêtée sur un nombre maximal de cycles. Une géométrie non convergée n'est pas un
minimum, et ses fréquences ne veulent rien dire.</li>
<li><b>Regarder les fréquences.</b> Un minimum n'a aucune fréquence imaginaire. Une structure de
transition en a exactement une, et son mode doit correspondre à la réaction attendue — il
s'anime d'un clic sur la ligne du tableau. Les images d'un scan sont des géométries
<i>contraintes</i> : une fréquence imaginaire le long de la coordonnée y est normale.</li>
<li><b>Refaire le calcul ailleurs.</b> C'est le seul contrôle qui compte vraiment. Les fichiers
d'échange sont là pour ça : <code>entree_pyscf.py</code> pour PySCF, <code>depart.xyz</code> plus
la ligne de commande pour xtb, <code>system.xml</code> pour OpenMM, <code>molden.input</code> pour
Multiwfn.</li>
<li><b>Changer de méthode.</b> Un résultat qui dépend de la fonctionnelle ou de la base n'est pas
un résultat : c'est une propriété de la méthode. Deux niveaux différents qui s'accordent valent
mieux qu'un niveau très coûteux tout seul.</li>
</ol>
<p><b>Ce que Lilian ne vérifie pas à votre place.</b> Elle avertit quand quelque chose est
manifestement douteux — fréquence imaginaire sur un minimum, convergence manquée, pose de docking
hors de la boîte — mais elle n'interdit rien et ne corrige rien en silence. Le choix de la méthode,
de la base, de l'état de protonation et du modèle de solvant reste entier : c'est le chercheur qui
décide, le logiciel suit.</p>
"""


def verification_html_en() -> str:
    """Sections 12 to 15 in English."""
    chemins = "".join(_bloc_chemin(*c, en=True) for c in CHEMINS_EN)
    aleas = "".join(f"<li><b>{a}.</b> {b}</li>" for a, b in ALEAS_EN)
    return f"""
<h3>12. Units and conversion factors</h3>
<p>Lilian uses the units of each field's literature rather than one unit throughout: quantum
energies in hartree and kcal/mol, dynamics energies in kJ/mol because that is OpenMM's unit, and
densities in atomic units because that is the QTAIM convention. Mixing those conventions is the
hardest mistake to spot, since the result stays plausible. The factors in use are therefore written
out here, with the exact value that appears in the code.</p>
{_lignes_conversions(en=True)}
<p><b>One trap worth knowing.</b> OpenMM's files express lengths in <b>nanometres</b>, while the
rest of Lilian is in <b>ångströms</b>. The conversion happens at the boundary, when the dynamics
files are written and read back. If you read a <code>depart.pdb</code> or a
<code>system.xml</code> yourself, remember it: a factor of ten on a distance raises no error at all,
it only produces a wrong result.</p>
<p><b>Relative energy.</b> Wherever Lilian shows a ΔE, it is measured against the <b>minimum of the
series in question</b> — not against the first value, and not against any outside reference. For a
scan that is the minimum over the frames; for a set of conformers, the minimum of the set. The
absolute energy stays in the result file, in hartree, so that the calculation can always be redone
another way.</p>

<h3>13. What is written, sent, computed and read back — method by method</h3>
<p>Every calculation leaves on disk what is needed to redo it without Lilian. The <b>Files</b> tab
of the result panel lists those files with, for each one, what it is and what it is for; the
<code>resume_lilian.txt</code> found there gathers the reproducibility code, every setting used and
the exact command line. What follows states, method by method, what those files contain and how to
use them elsewhere.</p>
{chemins}

<h3>14. Why two runs can differ</h3>
<p>A calculation is not reproducible by magic: it is reproducible because everything that influences
it is recorded. Here is what influences it, and what Lilian does about each.</p>
<ul>{aleas}</ul>
<p>The <b>reproducibility code</b> (the Reproducibility tab) gathers all of that into one line.
Pasting it back into Lilian re-runs the identical calculation; pasting it into a paper lets a reader
know exactly what was done, including the settings one would have forgotten to mention.</p>

<h3>15. How to check a result, concretely</h3>
<p>In order of what it costs, from quickest to most serious.</p>
<ol>
<li><b>Read the summary.</b> <code>resume_lilian.txt</code> says what was actually run. It is the
first check, and it catches the commonest error: a setting you thought you had changed and had
not.</li>
<li><b>Compare the input with what you meant.</b> <code>depart.xyz</code> holds the geometry that was
actually sent. A badly built molecule gives a correct calculation on a wrong structure.</li>
<li><b>Check convergence.</b> The engine's log says whether the optimisation converged or stopped on
a maximum cycle count. An unconverged geometry is not a minimum, and its frequencies mean
nothing.</li>
<li><b>Look at the frequencies.</b> A minimum has no imaginary frequency. A transition structure has
exactly one, and its mode must match the reaction you expect — one click on the table row animates
it. The frames of a scan are <i>constrained</i> geometries, so an imaginary frequency along the
coordinate is normal there.</li>
<li><b>Redo the calculation elsewhere.</b> This is the only check that really counts. The exchange
files exist for it: <code>entree_pyscf.py</code> for PySCF, <code>depart.xyz</code> plus the command
line for xtb, <code>system.xml</code> for OpenMM, <code>molden.input</code> for Multiwfn.</li>
<li><b>Change the method.</b> A result that depends on the functional or on the basis is not a
result: it is a property of the method. Two different levels that agree are worth more than one very
expensive level on its own.</li>
</ol>
<p><b>What Lilian does not check for you.</b> It warns when something is plainly doubtful — an
imaginary frequency on a minimum, a missed convergence, a docking pose outside the box — but it
forbids nothing and silently corrects nothing. The choice of method, basis, protonation state and
solvent model stays entirely yours: the researcher decides, the software follows.</p>
"""
