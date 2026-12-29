"""Noms chimiques, explications savantes et messages de moteur restés en français.

POURQUOI CETTE TABLE EXISTE. Le détecteur ne regardait que `lilian/ui`. C'était un découpage
arbitraire : un nom de fragment vit dans `chem/library.py`, une description de pKa dans
`chem/pka.py`, une explication d'erreur dans `qm/tasks.py`, un message de moteur dans une CHAÎNE de
`md/worker_src.py` — et tous s'affichent. Cent quatorze acides aminés, lipides et médicaments sont
ainsi restés en français dans un menu anglais pendant que l'outil annonçait zéro, simplement parce
qu'ils n'étaient pas rangés dans le bon dossier.

Ce qui décide qu'un texte doit être traduit, c'est qu'il s'affiche — pas l'endroit où il est écrit.
"""
from __future__ import annotations

from typing import Dict

NOMS: Dict[str, str] = {
    # ---------------------------------------------------------------- gaz de l'air
    "Dioxygène": "Dioxygen",
    "Néon": "Neon",
    "Hélium": "Helium",
    "Méthane": "Methane",
    "Dihydrogène": "Dihydrogen",
    "Xénon": "Xenon",

    # ---------------------------------------------------------------- état du projet
    "ce n'est pas un état Lilian": "this is not a Lilian state",

    # ---------------------------------------------------------------- acides aminés
    "Cystéine": "Cysteine",
    "Méthionine": "Methionine",
    "Phénylalanine": "Phenylalanine",
    "Sérine": "Serine",
    "Thréonine": "Threonine",
    "Sélénocystéine": "Selenocysteine",
    "21e acide aminé, codon UGA recodé": "21st amino acid, recoded UGA codon",
    "22e acide aminé, archées méthanogènes": "22nd amino acid, methanogenic archaea",
    "paroi bactérienne (peptidoglycane)": "bacterial cell wall (peptidoglycan)",
    "Acide diaminopimélique": "Diaminopimelic acid",
    "pontage du peptidoglycane des bactéries à Gram négatif":
        "cross-link of Gram-negative peptidoglycan",
    "cycle de l'urée": "urea cycle",
    "cycle de l'urée, citrullination": "urea cycle, citrullination",
    "Homosérine": "Homoserine",
    "voie de la méthionine": "methionine pathway",
    "Homocystéine": "Homocysteine",
    "collagène": "collagen",
    "peptaïbols fongiques": "fungal peptaibols",
    "N-méthylglycine": "N-methylglycine",
    "Acide azétidine-2-carboxylique": "Azetidine-2-carboxylic acid",
    "Acide pipécolique": "Pipecolic acid",
    "voie de la lysine (champignons)": "lysine pathway (fungi)",
    "Acide 2,3-diaminopropanoïque": "2,3-diaminopropanoic acid",
    "hormone thyroïdienne": "thyroid hormone",
    "3,4-dihydroxyphénylalanine": "3,4-dihydroxyphenylalanine",
    "précurseur de la dopamine": "dopamine precursor",
    "Phosphosérine": "Phosphoserine",
    "Phosphothréonine": "Phosphothreonine",
    "Acide kaïnique": "Kainic acid",
    "algue, agoniste du glutamate": "seaweed, glutamate agonist",

    # ---------------------------------------------------------------- lipides
    "Acide stéarique (C18:0)": "Stearic acid (C18:0)",
    "Acide palmitoléique (C16:1 ω-7)": "Palmitoleic acid (C16:1 ω-7)",
    "Acide oléique (C18:1 ω-9)": "Oleic acid (C18:1 ω-9)",
    "Acide élaïdique (C18:1 trans)": "Elaidic acid (C18:1 trans)",
    "Acide vaccénique (C18:1 ω-7 trans)": "Vaccenic acid (C18:1 ω-7 trans)",
    "Acide linoléique (C18:2 ω-6)": "Linoleic acid (C18:2 ω-6)",
    "Acide α-linolénique (C18:3 ω-3)": "α-linolenic acid (C18:3 ω-3)",
    "Acide γ-linolénique (C18:3 ω-6)": "γ-linolenic acid (C18:3 ω-6)",
    "Acide érucique (C22:1 ω-9)": "Erucic acid (C22:1 ω-9)",
    "Acide ricinoléique": "Ricinoleic acid",
    "Glycérol": "Glycerol",
    "Céramide (C16)": "Ceramide (C16)",
    "PC-tête": "PC head",
    "Phosphatidyléthanolamine (dipalmitoyle)": "Phosphatidylethanolamine (dipalmitoyl)",
    "Phosphatidylsérine": "Phosphatidylserine",
    "Sphingomyéline (C16)": "Sphingomyelin (C16)",
    "Cholestérol": "Cholesterol",
    "Cardiolipine (tête)": "Cardiolipin (head)",
    "CL-tête": "CL head",
    "Acide lipoïque": "Lipoic acid",
    "Plasmalogène (éther vinylique)": "Plasmalogen (vinyl ether)",

    # ---------------------------------------------------------------- acides nucléiques
    "Adénine": "Adenine",
    "Adénosine": "Adenosine",
    "Désoxyadénosine": "Deoxyadenosine",
    "Désoxyguanosine": "Deoxyguanosine",
    "Désoxycytidine": "Deoxycytidine",
    "5-méthylcytosine": "5-methylcytosine",
    "marque épigénétique": "epigenetic mark",
    "ARN modifié": "modified RNA",
    "édition de l'ARN": "RNA editing",

    # ---------------------------------------------------------------- sucres
    "Désoxyribose": "Deoxyribose",
    "6-désoxy-L-mannose": "6-deoxy-L-mannose",
    "Tréhalose": "Trehalose",
    "N-acétyl-D-glucosamine": "N-acetyl-D-glucosamine",
    "N-acétyl-D-galactosamine": "N-acetyl-D-galactosamine",
    "N-acétylmuramique": "N-acetylmuramic",
    "paroi bactérienne": "bacterial cell wall",
    "Acide N-acétylneuraminique": "N-acetylneuraminic acid",
    "héparine — épimère en C5 de l'acide glucuronique":
        "heparin — C5 epimer of glucuronic acid",
    "2-désoxy-D-glucose": "2-deoxy-D-glucose",
    "Kdo (acide désoxyoctulosonique)": "Kdo (deoxyoctulosonic acid)",

    # ---------------------------------------------------------------- stéroïdes et hormones
    "Testostérone": "Testosterone",
    "cétone Δ4 conjuguée — c'est ce qui la distingue de la DHT":
        "conjugated Δ4 ketone — this is what sets it apart from DHT",
    "Dihydrotestostérone": "Dihydrotestosterone",
    "Œstradiol": "Estradiol",
    "Œstrone": "Estrone",
    "Progestérone": "Progesterone",
    "Aldostérone": "Aldosterone",
    "Adrénaline": "Adrenaline",
    "Noradrénaline": "Noradrenaline",
    "Sérotonine": "Serotonin",
    "Mélatonine": "Melatonin",
    "Cholécalciférol (vit. D₃)": "Cholecalciferol (vit. D₃)",
    "Acétylcholine": "Acetylcholine",
    "Thyréostimuline (fragment pyroGlu-His)": "Thyrotropin (pyroGlu-His fragment)",

    # ---------------------------------------------------------------- vitamines
    "Rétinol (vit. A)": "Retinol (vit. A)",
    "Acide pantothénique (vit. B₅)": "Pantothenic acid (vit. B₅)",
    "Acide rétinoïque": "Retinoic acid",
    "α-tocophérol (vit. E)": "α-tocopherol (vit. E)",
    "Ménadione (vit. K₃)": "Menadione (vit. K₃)",

    # ---------------------------------------------------------------- médicaments
    "Paracétamol": "Paracetamol",
    "Ibuprofène": "Ibuprofen",
    "Naproxène": "Naproxen",
    "Diclofénac": "Diclofenac",
    "Caféine": "Caffeine",
    "Théophylline": "Theophylline",
    "Codéine": "Codeine",
    "Pénicilline G": "Penicillin G",
    "Métronidazole": "Metronidazole",
    "Tamoxifène": "Tamoxifen",
    "Métformine": "Metformin",
    "Oméprazole": "Omeprazole",
    "Diazépam": "Diazepam",
    "Fluoxétine": "Fluoxetine",
    "Méthotrexate": "Methotrexate",
    "Paclitaxel (noyau oxétane simplifié)": "Paclitaxel (simplified oxetane core)",
    "Acide valproïque": "Valproic acid",
    "Lidocaïne": "Lidocaine",
    " (N-acétylé)": " (N-acetylated)",
    " ester méthylique": " methyl ester",

    # ---------------------------------------------------------------- pKa par groupe
    "acide phosphonique/phosphorique (1re acidité, O–H)":
        "phosphonic/phosphoric acid (first acidity, O–H)",
    "aliphatique ≈ 4,8 ; aromatique ≈ 4,2 ; α-halogéné plus acide":
        "aliphatic ≈ 4.8; aromatic ≈ 4.2; α-halogenated more acidic",
    "thiophénol (S–H)": "thiophenol (S–H)",
    "phénol (O–H)": "phenol (O–H)",
    "nitrophénols ≈ 7 ; groupes donneurs ≈ 10,3":
        "nitrophenols ≈ 7; donating groups ≈ 10.3",
    "1,3-dicétone (C–H)": "1,3-diketone (C–H)",
    "acétylacétone ≈ 9": "acetylacetone ≈ 9",
    "β-cétoester (C–H)": "β-ketoester (C–H)",
    "nitrométhane ≈ 10,2": "nitromethane ≈ 10.2",
    "méthanol ≈ 15,5 ; tert-butanol ≈ 17–19":
        "methanol ≈ 15.5; tert-butanol ≈ 17–19",
    "échelle étendue ; ≈ 25 dans le DMSO": "extended scale; ≈ 25 in DMSO",
    "aldéhyde (C–H en α)": "aldehyde (α C–H)",
    "acétaldéhyde ≈ 17": "acetaldehyde ≈ 17",
    "aldéhyde/cétone (C–H en α)": "aldehyde/ketone (α C–H)",
    "acétone ≈ 19–20": "acetone ≈ 19–20",
    "acétate d'éthyle ≈ 25": "ethyl acetate ≈ 25",
    "acétonitrile ≈ 25": "acetonitrile ≈ 25",
    "acétylène ≈ 25": "acetylene ≈ 25",
    "échelle étendue": "extended scale",
    "toluène / benzylique (C–H)": "toluene / benzylic (C–H)",
    "propène ≈ 43": "propene ≈ 43",
    "benzène / aromatique (C–H)": "benzene / aromatic (C–H)",
    "éthylène ≈ 44": "ethylene ≈ 44",
    "dépend fortement des substituants": "depends strongly on the substituents",
    "amide (O protoné)": "amide (protonated O)",
    "alcool (O protoné)": "alcohol (protonated O)",
    "éther (O protoné)": "ether (protonated O)",
    "ester (O carbonyle protoné)": "ester (protonated carbonyl O)",
    "aldéhyde/cétone (O protoné)": "aldehyde/ketone (protonated O)",
    "pKaH (acide conjugué)": "pKaH (conjugate acid)",
    "phénol": "phenol",
    "chargé": "charged",
    "tétrazole": "tetrazole",

    # ---------------------------------------------------------------- fichiers et projets
    "Aucune coordonnée": "No coordinates",
    "Ce dossier contient déjà un projet Lilian":
        "This folder already contains a Lilian project",
    "Pas de projet Lilian dans ce dossier": "No Lilian project in this folder",

    # ---------------------------------------------------------------- docking et interactions
    "RCSB (États-Unis)": "RCSB (United States)",
    "–S–CH₃ (thioéther)": "–S–CH₃ (thioether)",
    "–OH (phénol)": "–OH (phenol)",
    "donneur : récepteur": "donor: receptor",
    " — angle non vérifié (pas d'hydrogène explicite)":
        " — angle not checked (no explicit hydrogen)",
    "deux charges de même signe": "two charges of the same sign",
    "agrégat QtaiM/MM": "QTAIM/MM cluster",
    "nom de serveur introuvable — la machine n'a pas d'accès à Internet, ou un pare-feu bloque "
    "la requête":
        "server name not found — the machine has no Internet access, or a firewall is blocking "
        "the request",
    "pas de réponse dans le délai imparti": "no answer within the allotted time",
    "certificat refusé (proxy ou antivirus qui inspecte le trafic ?)":
        "certificate refused (a proxy or antivirus inspecting the traffic?)",
    "accès refusé par le serveur": "access refused by the server",
    "RDKit n'a pas pu relire le SDF du ligand": "RDKit could not read back the ligand SDF",
    "conversion des poses impossible (": "poses could not be converted (",
    "score personnalisé": "custom score",
    "affinité prédite par Vina (kcal/mol)": "affinity predicted by Vina (kcal/mol)",
    "terminé": "finished",
    "Docking des métalloprotéines, avec un terme de coordination explicite. Sans lui, AutoDock "
    "Vina (licence Apache, conservé) fait tout le reste du docking.":
        "Docking of metalloproteins, with an explicit coordination term. Without it, AutoDock "
        "Vina (Apache licence, kept) does all the rest of the docking.",
    "Lecture et écriture des formats chimiques. smina s'en sert pour lire PDB et SDF ; Lilian "
    "seulement en dernier recours, si Meeko refuse une structure ou si PDBFixer est absent. Sans "
    "lui, ces cas-là échouent au lieu d'être rattrapés.":
        "Reading and writing chemical formats. smina uses it to read PDB and SDF; Lilian only as "
        "a last resort, if Meeko refuses a structure or PDBFixer is missing. Without it, those "
        "cases fail instead of being caught.",

    # ---------------------------------------------------------------- interface restée hors tables
    "Ouvrir un projet…": "Open a project…",
    "Deux doigts vers le haut = agrandir": "Two fingers up = zoom in",
    "Signaler les valences inhabituelles": "Flag unusual valences",
    "Indique si les surfaces (orbitales, Fukui, ESP, densités) sont dessinées par la carte "
    "graphique ou par le processeur, et mesure le temps d'une image.":
        "Says whether the surfaces (orbitals, Fukui, ESP, densities) are drawn by the graphics "
        "card or by the processor, and measures the time of one frame.",
    "La vue 3D n'est pas ouverte.": "The 3D view is not open.",

    # ---------------------------------------------------------------- dynamique moléculaire
    "paramétrage par OpenFF Interchange : openmmforcefields n'est pas embarqué car il exige "
    "AmberTools, indisponible pour Windows":
        "parameterised by OpenFF Interchange: openmmforcefields is not bundled because it "
        "requires AmberTools, which is unavailable on Windows",
    "été faites": "were made",
    "été faite": "was made",
    "énergie non finie": "non-finite energy",
    "énergie non finie après une courte minimisation":
        "non-finite energy after a short minimisation",
    "demandée explicitement": "explicitly requested",
    "retenue après essai": "kept after trial",
    "protéine": "protein",
    "\n  Énergie de chaque terme du champ de forces, au dernier pas sain :\n":
        "\n  Energy of each force-field term, at the last sound step:\n",
    "répartition de masse appliquée": "mass repartitioning applied",
    "répartition de masse NON appliquée": "mass repartitioning NOT applied",
    "\n  État du système :\n": "\n  State of the system:\n",
    "\n  Atomes les plus sollicités au dernier pas sain :\n":
        "\n  Most strained atoms at the last sound step:\n",
    "\n  Ce diagnostic est aussi écrit dans « diagnostic_divergence.txt », au même endroit que "
    "le reste du calcul.":
        "\n  This diagnosis is also written to \"diagnostic_divergence.txt\", in the same place "
        "as the rest of the calculation.",
    "fraction d'échantillons dans la zone commune à deux fenêtres voisines (≥ 0,05 attendu)":
        "fraction of samples in the region shared by two neighbouring windows (≥ 0.05 expected)",

    # ---------------------------------------------------------------- RMN
    "Référence TMS": "TMS reference",
    "échec du calcul du TMS": "TMS calculation failed",
    "calculé": "computed",
    "molécule vide": "empty molecule",
    "écrans magnétiques (GIAO)": "magnetic shieldings (GIAO)",
    "champ auto-cohérent": "self-consistent field",
    "grille d'intégration plus lâche": "looser integration grid",
    "mémoire annoncée réduite de moitié": "announced memory halved",

    # ---------------------------------------------------------------- moteurs quantiques
    "geomeTRIC est absent de cette installation (menu Calcul → Moteurs de calcul… pour le "
    "détail). OptTS, l'IRC et la bande élastique en ont besoin.":
        "geomeTRIC is missing from this installation (menu Calculation → Calculation engines… "
        "for the detail). OptTS, the IRC and the elastic band need it.",
    "xtb est absent de cette installation (menu Calcul → Moteurs de calcul…).":
        "xtb is missing from this installation (menu Calculation → Calculation engines…).",
    "xtb est absent : installe les moteurs (menu Calcul → Moteurs de calcul…).":
        "xtb is missing: install the engines (menu Calculation → Calculation engines…).",
    "PySCF est absent de cette installation de Lilian (menu Calcul → Moteurs de calcul… pour le "
    "détail).":
        "PySCF is missing from this installation of Lilian (menu Calculation → Calculation "
        "engines… for the detail).",
    "Point simple (énergie)": "Single point (energy)",
    "Fréquences (IR)": "Frequencies (IR)",
    "Optimisation + fréquences": "Optimisation + frequencies",
    "Propriétés : charges, dipôle, orbitales (molden)":
        "Properties: charges, dipole, orbitals (molden)",
    "Fukui (3 états, lobes f⁺ f⁻ f⁰)": "Fukui (3 states, f⁺ f⁻ f⁰ lobes)",
    "Fukui après optimisation": "Fukui after optimisation",
    "optimisation de la géométrie": "geometry optimisation",
    "calcul électronique": "electronic calculation",
    "fréquences harmoniques": "harmonic frequencies",
    "un état de transition": "a transition state",
    "potentiel électrostatique": "electrostatic potential",
    "La SCF n'a pas convergé. Essaie une géométrie de départ plus raisonnable, une base plus "
    "petite pour dégrossir, ou augmente le nombre d'itérations dans « Extras ».":
        "The SCF did not converge. Try a more reasonable starting geometry, a smaller basis to "
        "rough things out, or raise the number of iterations in \"Extras\".",
    "Cette base n'existe pas pour l'un des éléments de la molécule. Les bases de Pople (6-31G…) "
    "ne couvrent pas les éléments lourds : prends une base def2, qui va jusqu'au radon.":
        "This basis set does not exist for one of the elements in the molecule. Pople basis sets "
        "(6-31G…) do not cover heavy elements: use a def2 basis, which goes up to radon.",
    "très rapide ; pas d'orbitales": "very fast; no orbitals",
    "rapide ; recommandé pour la plupart des cas": "fast; recommended for most cases",
    "C'est un état de transition : une seule fréquence imaginaire.":
        "This is a transition state: a single imaginary frequency.",

    # ---------------------------------------------------------------- QTAIM
    "Densité de valence (sans électrons de cœur, comme celle de xtb) : la somme de Poincaré–Hopf "
    "ne s'applique pas, faute de points de noyau, et ils ne sont pas rendus. Les points de "
    "liaison et les grandeurs qu'on en tire restent valides. ":
        "Valence density (without core electrons, like xtb's): the Poincaré–Hopf sum does not "
        "apply for lack of nuclear points, and they are not returned. Bond points and the "
        "quantities drawn from them remain valid. ",
    "couches fermées : ionique, liaison hydrogène ou van der Waals":
        "closed shells: ionic, hydrogen bond or van der Waals",
    "partage d'électrons": "electron sharing",
    "intermédiaire (1 < |V|/G < 2)": "intermediate (1 < |V|/G < 2)",
    "indéterminée": "undetermined",
    "intermédiaire": "intermediate",

    # ---------------------------------------------------------------- multiplicité
    "O₂ : l'état fondamental est un triplet (deux électrons célibataires dans les orbitales π*)":
        "O₂: the ground state is a triplet (two unpaired electrons in the π* orbitals)",
    "S₂ : état fondamental triplet, comme O₂": "S₂: triplet ground state, like O₂",
    "atome de carbone : état fondamental triplet (³P)":
        "carbon atom: triplet ground state (³P)",
    "atome d'oxygène : état fondamental triplet (³P)":
        "oxygen atom: triplet ground state (³P)",
    "atome de soufre : état fondamental triplet (³P)":
        "sulfur atom: triplet ground state (³P)",
    "atome d'azote : état fondamental quadruplet (⁴S)":
        "nitrogen atom: quartet ground state (⁴S)",
    "multiplicité imposée dans Extras": "multiplicity imposed in Extras",

    # ---------------------------------------------------------------- explications d'erreur xtb
    "le champ auto-cohérent n'a pas convergé. C'est fréquent pour un ion isolé en phase gaz : la "
    "densité est diffuse. Essaie un solvant implicite (ALPB) dans les réglages, ou relâche la "
    "convergence.":
        "the self-consistent field did not converge. This is common for an isolated ion in the "
        "gas phase: the density is diffuse. Try an implicit solvent (ALPB) in the settings, or "
        "loosen the convergence.",
    "la méthode électronique s'est arrêtée : géométrie trop contrainte, atomes superposés, ou "
    "charge et multiplicité incompatibles.":
        "the electronic method stopped: geometry too constrained, overlapping atoms, or "
        "incompatible charge and multiplicity.",
    "fichier d'entrée illisible par xtb.": "input file unreadable by xtb.",
    "le nombre d'électrons ne s'accorde pas avec la multiplicité demandée : vérifie la charge et "
    "la multiplicité dans Extras.":
        "the number of electrons does not match the requested multiplicity: check the charge and "
        "the multiplicity in Extras.",
    "fichier de reprise d'un calcul précédent incompatible : relance le calcul.":
        "restart file from a previous calculation is incompatible: run the calculation again.",
    "Recherche d'état de transition : ": "Transition-state search: ",
    "Fréquences de l'image ": "Frequencies of image ",
    "échec de PySCF": "PySCF failed",
    "Scan interrompu avant la première image.": "Scan stopped before the first image.",

    # ---------------------------------------------------------------- potentiel électrostatique
    "des électrons de valence": "of the valence electrons",
    "des numéros atomiques": "of the atomic numbers",
    "élément hors de la table ": "element outside the table ",
    "la table ": "the table ",
    "de VALENCE (xtb : pas d'électrons de cœur)": "VALENCE (xtb: no core electrons)",
    "tous électrons": "all electrons",
    "les charges de cœur effectives": "the effective core charges",
    "les numéros atomiques": "the atomic numbers",
    "tous-electrons": "all-electron",

    # ---------------------------------------------------------------- criblage
    "colonnes": "columns",
    "arrêté": "stopped",
    " » : ": "\": ",
    "la chaîne doit commencer par le bloc « Entrée : fichier CSV »":
        "the chain must start with the \"Input: CSV file\" block",
}
