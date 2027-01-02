"""Journal des versions de Lilian et relevé des logiciels tiers.

Deux raisons d'avoir ce fichier plutôt qu'un texte noyé dans l'interface :

1. **retrouver précisément ce qui a été fait** à chaque étape — y compris ce qui a été retiré et pourquoi ;
2. **citer correctement les auteurs** de chaque logiciel employé, avec sa licence et sa référence.

L'onglet Info affiche les deux tels quels. À chaque modification du logiciel on ajoute une entrée en tête de
`CHANGELOG`, et tout logiciel ajouté ou retiré est répercuté dans `SOFTWARE`.
"""
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class Release:
    version: str
    date: str
    title: str
    added: List[str] = field(default_factory=list)
    changed: List[str] = field(default_factory=list)
    fixed: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    limits: List[str] = field(default_factory=list)      # ce qui N'EST PAS fait, et pourquoi


@dataclass
class Software:
    name: str
    version: str                 # « embarqué » quand la version est celle de la compilation
    licence: str
    authors: str
    reference: str
    role: str
    bundled: bool = True
    #: Où trouver le code source du composant. Ce n'est pas une politesse : la GPL-2.0 exige que
    #: celui qui redistribue un binaire indique où en obtenir la source correspondante. Vide est
    #: toléré pour un composant non embarqué, jamais pour un composant embarqué.
    source: str = ""


# ----------------------------------------------------------------------------- logiciels tiers
#: Le rôle de chaque composant EN ANGLAIS, par son nom dans `SOFTWARE`.
#:
#: La colonne « Role in Lilian » de l'onglet Info portait son titre en anglais et son contenu en
#: français : vingt-huit lignes de français dans la version anglaise, au seul endroit du logiciel
#: où l'on va chercher quoi citer dans un article.
#:
#: Pourquoi un dictionnaire à part plutôt qu'un champ de plus : ces textes sont des PHRASES, et la
#: traduction par correspondance exacte se casse au moindre espace ou à la moindre virgule changée
#: d'un côté sans l'autre, sans rien signaler. Ici, le lien se fait par le NOM du composant, qui
#: est stable, et le test `test_chaque_logiciel_a_un_role_anglais` échoue si un composant est
#: ajouté sans sa version anglaise.
#:
#: L'anglais est écrit en premier, par convention.
ROLES_EN: dict = {
    "RDKit": "2D drawing, chemical perception, MMFF94/UFF, ETKDGv3 conformers, SMILES, "
             "descriptors, PAINS",
    "Qt for Python (PySide6)": "the whole graphical interface",
    "NumPy": "numerical computing (geometry, grids, meshes)",
    "SciPy": "matrix square root (Löwdin charges)",
    "xtb": "GFN-FF, GFN1-xTB and GFN2-xTB semi-empirical methods; ALPB solvation",
    "PySCF": "HF, DFT, MP2, CCSD(T), frequencies, thermochemistry, GIAO NMR shieldings, "
             "PCM/COSMO solvation",
    "pyscf-properties": "GIAO NMR shieldings (nmr module)",
    "simple-dftd3": "D3(BJ) dispersion correction, energy and gradient added to PySCF",
    "geomeTRIC": "geometry optimisation in internal coordinates, distance constraints",
    "AutoDock Vina": "docking (official executable, bundled)",
    "smina": "docking of metalloproteins: a fork of Vina that accepts a custom scoring function "
             "(it is what makes Lilian's metal coordination term possible)",
    "Vinardo (fonction de score)": "alternative scoring function offered in metalloprotein mode",
    "Open Babel": "reading of chemical formats by smina (PDB, SDF, MOL2)",
    "Meeko": "preparation of the receptor and the ligand as PDBQT for Vina",
    "PDBFixer": "completion of structures, non-standard residues, protonation at the requested pH",
    "OpenMM": "molecular dynamics, SMD, umbrella sampling",
    "OpenFF Interchange": "building the MD system of a ligand parameterised by SMIRNOFF (replaces "
                          "openmmforcefields, which requires AmberTools, unavailable on Windows)",
    "OpenFF Toolkit": "force field for ligands",
    "MDTraj": "reading and analysis of trajectories",
    "micromamba / conda-forge": "building the bundled environment at compile time",
    "PyInstaller": "building the Windows executable",
    "Inno Setup": "building the installer",
    "openmmforcefields": "SMIRNOFF residue template generator for the ligand in OpenMM",
    "OpenFF NAGL": "partial charges of the ligand by a neural network, when AM1-BCC is unavailable",
    "lxml": "writing the residue template, required by openmmforcefields",
    "TinyDB": "dependency of Meeko",
    "validators": "dependency of Meeko",
    "importlib_resources": "dependency of Meeko",
    "psutil": "available memory and physical cores: what the engine can promise without failing",
}


#: Les listes d'auteurs EN ANGLAIS. Les NOMS ne se traduisent pas ; ce sont les mots qui les
#: relient — « et collaborateurs », « puis », « et le projet… » — qui étaient français.
#:
#: Entrée par entrée, et non par remplacement des connecteurs : un «  et  » remplacé partout finit
#: par frapper un nom propre, et un nom d'auteur abîmé dans une page de crédits est une faute qu'on
#: ne rattrape pas — c'est précisément ce qu'on doit à ceux dont on emploie le travail.
AUTEURS_EN: dict = {
    "RDKit": "Greg Landrum and contributors",
    "Qt for Python (PySide6)": "The Qt Company and the Qt Project",
    "NumPy": "Charles R. Harris and contributors",
    "SciPy": "Pauli Virtanen and contributors",
    "xtb": "Stefan Grimme, Christoph Bannwarth, Sebastian Ehlert and contributors",
    "PySCF": "Qiming Sun and contributors",
    "geomeTRIC": "Lee-Ping Wang and Chenchen Song",
    "AutoDock Vina": "Oleg Trott, Arthur J. Olson, then Jerome Eberhardt, Diogo Santos-Martins, "
                     "Andreas F. Tillack, Stefano Forli",
    "Vinardo (fonction de score)": "Rodrigo Quiroga and Marcos A. Villarreal",
    "Open Babel": "Noel M. O'Boyle, Michael Banck and contributors",
    "PDBFixer": "Peter Eastman and the OpenMM project",
    "OpenMM": "Peter Eastman, Vijay S. Pande and contributors",
    "MDTraj": "Robert T. McGibbon and contributors",
    "micromamba / conda-forge": "QuantStack, Mamba and the conda-forge community",
    "PyInstaller": "the PyInstaller project",
    "openmmforcefields": "John D. Chodera, Peter Eastman and contributors",
    "lxml": "Stefan Behnel and contributors",
    "validators": "Konsta Vesterinen and contributors",
    "importlib_resources": "Jason R. Coombs and the Python Packaging Authority",
}

#: Les licences dont le LIBELLÉ comporte une explication en français. Le nom de la licence
#: (« MIT », « GPL-2.0 ») ne se traduit évidemment pas ; ce qui l'entoure, si.
LICENCES_EN: dict = {
    "Vinardo (fonction de score)": "included in smina",
    "PyInstaller": "GPL-2.0 with exception",
    "OpenMM": "MIT (API, Reference and CPU platforms); LGPL-3.0-or-later (CUDA, OpenCL and HIP "
              "platforms — these are the ones Lilian uses for dynamics on a graphics card)",
}


#: Les NOMS de composants qui comportent une précision en français. Le nom propre lui-même ne
#: change pas — seule la parenthèse qui l'explique.
NOMS_EN: dict = {
    "Vinardo (fonction de score)": "Vinardo (scoring function)",
}


#: Les RÉFÉRENCES dont une partie est une indication en français. La citation elle-même — auteurs,
#: revue, année, pages — se recopie à l'identique dans les deux langues : la traduire la rendrait
#: fausse. Seul ce qui l'accompagne change.
REFERENCES_EN: dict = {
    "simple-dftd3": "S. Grimme et al., J. Comput. Chem. 2011, 32, 1456–1465 (D3(BJ)); "
                    "implementation: https://github.com/dftd3/simple-dftd3",
}


def nom_de(s: "Software", anglais: bool) -> str:
    """Le nom du composant dans la langue demandée."""
    return (NOMS_EN.get(s.name) or s.name) if anglais else s.name


def reference_de(s: "Software", anglais: bool) -> str:
    """La référence à citer, dans la langue demandée."""
    return (REFERENCES_EN.get(s.name) or s.reference) if anglais else s.reference


def auteurs_de(s: "Software", anglais: bool) -> str:
    """Les auteurs dans la langue demandée, le texte d'origine à défaut de traduction."""
    return (AUTEURS_EN.get(s.name) or s.authors) if anglais else s.authors


def licence_de(s: "Software", anglais: bool) -> str:
    """La licence dans la langue demandée, le texte d'origine à défaut de traduction."""
    return (LICENCES_EN.get(s.name) or s.licence) if anglais else s.licence


def role_de(s: "Software", anglais: bool) -> str:
    """Le rôle du composant dans la langue demandée.

    En anglais, faute de traduction, on rend le texte français plutôt que rien : une case vide
    dans un tableau de crédits se lit comme une information manquante sur le logiciel, alors que
    c'est nous qui n'avons pas fini.
    """
    return (ROLES_EN.get(s.name) or s.role) if anglais else s.role


SOFTWARE: List[Software] = [
    Software("RDKit", "voir Info", "BSD-3-Clause", "Greg Landrum et collaborateurs",
             "G. Landrum et al., RDKit: Open-source cheminformatics, https://www.rdkit.org",
             "dessin 2D, perception chimique, MMFF94/UFF, conformères ETKDGv3, SMILES, descripteurs, PAINS"),
    Software("Qt for Python (PySide6)", "voir Info",
             "LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only — Lilian retient LGPL-3.0",
             "The Qt Company et le projet Qt",
             "https://doc.qt.io/qtforpython/", "toute l'interface graphique"),
    Software("NumPy", "voir Info", "BSD-3-Clause", "Charles R. Harris et collaborateurs",
             "C. R. Harris et al., Nature 2020, 585, 357–362", "calcul numérique (géométrie, grilles, maillages)"),
    Software("SciPy", "voir Info", "BSD-3-Clause", "Pauli Virtanen et collaborateurs",
             "P. Virtanen et al., Nat. Methods 2020, 17, 261–272", "racine carrée de matrice (charges de Löwdin)"),
    Software("xtb", "6.8.0", "LGPL-3.0", "Stefan Grimme, Christoph Bannwarth, Sebastian Ehlert et collaborateurs",
             "C. Bannwarth et al., WIREs Comput. Mol. Sci. 2021, 11, e1493 ; GFN2-xTB : J. Chem. Theory Comput. "
             "2019, 15, 1652–1671", "méthodes semi-empiriques GFN-FF, GFN1-xTB, GFN2-xTB ; solvatation ALPB"),
    Software("psutil", "voir Info", "BSD-3-Clause", "Giampaolo Rodola",
             "G. Rodola, psutil, https://github.com/giampaolo/psutil",
             "mémoire disponible et cœurs physiques : ce que le moteur peut promettre sans échouer"),
    Software("PySCF", "2.15.1", "Apache-2.0", "Qiming Sun et collaborateurs",
             "Q. Sun et al., J. Chem. Phys. 2020, 153, 024109",
             "HF, DFT, MP2, CCSD(T), fréquences, thermochimie, écrans RMN GIAO, solvatation PCM/COSMO"),
    Software("pyscf-properties", "0.1.0", "Apache-2.0", "projet PySCF",
             "https://github.com/pyscf/properties", "écrans RMN GIAO (module nmr)"),
    Software("simple-dftd3", "1.7", "LGPL-3.0", "Sebastian Ehlert",
             "S. Grimme et al., J. Comput. Chem. 2011, 32, 1456–1465 (D3(BJ)) ; "
             "implémentation : https://github.com/dftd3/simple-dftd3",
             "correction de dispersion D3(BJ), énergie et gradient ajoutés à PySCF"),
    Software("geomeTRIC", "1.1", "BSD-3-Clause", "Lee-Ping Wang et Chenchen Song",
             "L.-P. Wang, C. Song, J. Chem. Phys. 2016, 144, 214108",
             "optimisation de géométrie en coordonnées internes, contraintes de distance"),
    Software("AutoDock Vina", "1.2.5", "Apache-2.0", "Oleg Trott, Arthur J. Olson, puis Jerome Eberhardt, "
             "Diogo Santos-Martins, Andreas F. Tillack, Stefano Forli",
             "O. Trott, A. J. Olson, J. Comput. Chem. 2010, 31, 455–461 ; J. Eberhardt et al., J. Chem. Inf. Model. "
             "2021, 61, 3891–3898", "docking (exécutable officiel embarqué)"),
    Software("smina", "2020.12.10", "GPL-2.0", "David Ryan Koes, Matthew P. Baumgartner, Carlos J. Camacho",
             "D. R. Koes et al., J. Chem. Inf. Model. 2013, 53, 1893–1904",
             "docking des métalloprotéines : fork de Vina acceptant une fonction de score personnalisée "
             "(c'est lui qui permet le terme de coordination métallique de Lilian)"),
    Software("Vinardo (fonction de score)", "—", "incluse dans smina", "Rodrigo Quiroga et Marcos A. Villarreal",
             "R. Quiroga, M. A. Villarreal, PLoS ONE 2016, 11, e0155183",
             "fonction de score alternative proposée en mode métalloprotéine"),
    Software("Open Babel", "3.2", "GPL-2.0", "Noel M. O'Boyle, Michael Banck et collaborateurs",
             "N. M. O'Boyle et al., J. Cheminform. 2011, 3, 33",
             "lecture des formats chimiques par smina (PDB, SDF, MOL2)"),
    Software("Meeko", "0.8", "LGPL-2.1", "Forli Lab (Scripps Research)",
             "https://github.com/forlilab/Meeko", "préparation du récepteur et du ligand en PDBQT pour Vina"),
    Software("PDBFixer", "1.12.0", "MIT", "Peter Eastman et le projet OpenMM",
             "https://github.com/openmm/pdbfixer",
             "complétion des structures, résidus non standard, protonation au pH demandé"),
    Software("OpenMM", "8.6.1",
             "MIT (API, plateformes Reference et CPU) ; LGPL-3.0-or-later (plateformes CUDA, "
             "OpenCL, HIP — ce sont celles que Lilian emploie pour la dynamique sur carte graphique)",
             "Peter Eastman, Vijay S. Pande et collaborateurs",
             "P. Eastman et al., PLoS Comput. Biol. 2017, 13, e1005659",
             "dynamique moléculaire, SMD, umbrella sampling"),
    Software("OpenFF Interchange", "0.5", "MIT", "Open Force Field Initiative",
             "https://github.com/openforcefield/openff-interchange",
             "construction du système MD d'un ligand paramétré par SMIRNOFF (remplace openmmforcefields, qui exige "
             "AmberTools, indisponible pour Windows)"),
    Software("OpenFF Toolkit", "0.19", "MIT", "Open Force Field Initiative",
             "S. Boothroyd et al., J. Chem. Theory Comput. 2023, 19, 3251–3275", "champ de force des ligands"),
    Software("MDTraj", "1.9", "LGPL-2.1", "Robert T. McGibbon et collaborateurs",
             "R. T. McGibbon et al., Biophys. J. 2015, 109, 1528–1532", "lecture et analyse des trajectoires"),
Software("micromamba / conda-forge", "—", "BSD-3-Clause", "QuantStack, Mamba et la communauté conda-forge",
             "https://github.com/mamba-org/mamba ; https://conda-forge.org",
             "construction de l'environnement embarqué à la compilation"),
    Software("PyInstaller", "—", "GPL-2.0 avec exception", "le projet PyInstaller",
             "https://pyinstaller.org", "fabrication de l'exécutable Windows"),
    Software("Inno Setup", "6", "licence Inno Setup (libre d'usage)", "Jordan Russell",
             "https://jrsoftware.org/isinfo.php", "fabrication de l'installeur"),
    # --- paquets installés par l'installateur mais absents de cette table jusqu'ici -------------
    Software("openmmforcefields", "0.16.0", "MIT", "John D. Chodera, Peter Eastman et collaborateurs",
             "https://github.com/openmm/openmmforcefields",
             "générateur de modèle de résidu SMIRNOFF pour le ligand dans OpenMM"),
    Software("OpenFF NAGL", "voir Info", "MIT", "Open Force Field Initiative",
             "https://github.com/openforcefield/openff-nagl",
             "charges partielles du ligand par réseau de neurones, quand AM1-BCC est indisponible"),
    Software("lxml", "6.1.3", "BSD-3-Clause", "Stefan Behnel et collaborateurs",
             "https://lxml.de", "écriture du modèle de résidu, exigée par openmmforcefields"),
    Software("TinyDB", "voir Info", "MIT", "Markus Siemens",
             "https://github.com/msiemens/tinydb", "dépendance de Meeko"),
    Software("validators", "voir Info", "MIT", "Konsta Vesterinen et collaborateurs",
             "https://github.com/python-validators/validators", "dépendance de Meeko"),
    Software("importlib_resources", "voir Info", "Apache-2.0", "Jason R. Coombs et la Python Packaging Authority",
             "https://github.com/python/importlib_resources", "dépendance de Meeko"),
]

# ----------------------------------------------------------------------------- où trouver la source
#: Adresse du code source de chaque composant embarqué.
#:
#: La GPL-2.0 n'autorise la redistribution d'un binaire qu'accompagnée de la source correspondante,
#: ou d'une offre écrite de la fournir. Lilian embarque deux composants sous GPL-2.0 — smina et
#: Open Babel — et c'est à ces deux lignes-là que l'obligation s'applique. Les autres y figurent
#: parce qu'un utilisateur qui veut vérifier un résultat a besoin de savoir d'où vient chaque
#: morceau, ce qui est le fond du sujet dans un logiciel scientifique.
SOURCES = {
    "RDKit": "https://github.com/rdkit/rdkit",
    "Qt for Python (PySide6)": "https://code.qt.io/cgit/pyside/pyside-setup.git/",
    "NumPy": "https://github.com/numpy/numpy",
    "SciPy": "https://github.com/scipy/scipy",
    "xtb": "https://github.com/grimme-lab/xtb",
    "PySCF": "https://github.com/pyscf/pyscf",
    "psutil": "https://github.com/giampaolo/psutil",
    "pyscf-properties": "https://github.com/pyscf/properties",
    "simple-dftd3": "https://github.com/dftd3/simple-dftd3",
    "geomeTRIC": "https://github.com/leeping/geomeTRIC",
    "AutoDock Vina": "https://github.com/ccsb-scripps/AutoDock-Vina",
    "smina": "https://sourceforge.net/projects/smina/",
    "Vinardo (fonction de score)": "https://sourceforge.net/projects/smina/",
    "Open Babel": "https://github.com/openbabel/openbabel",
    "Meeko": "https://github.com/forlilab/Meeko",
    "PDBFixer": "https://github.com/openmm/pdbfixer",
    "OpenMM": "https://github.com/openmm/openmm",
    "OpenFF Interchange": "https://github.com/openforcefield/openff-interchange",
    "OpenFF Toolkit": "https://github.com/openforcefield/openff-toolkit",
    "MDTraj": "https://github.com/mdtraj/mdtraj",
    "micromamba / conda-forge": "https://github.com/mamba-org/mamba",
    "PyInstaller": "https://github.com/pyinstaller/pyinstaller",
    "Inno Setup": "https://github.com/jrsoftware/issrc",
    "openmmforcefields": "https://github.com/openmm/openmmforcefields",
    "OpenFF NAGL": "https://github.com/openforcefield/openff-nagl",
    "lxml": "https://github.com/lxml/lxml",
    "TinyDB": "https://github.com/msiemens/tinydb",
    "validators": "https://github.com/python-validators/validators",
    "importlib_resources": "https://github.com/python/importlib_resources",
}

for _s in SOFTWARE:
    _s.source = SOURCES.get(_s.name, "")
del _s

# Logiciels dont Lilian IMITE la présentation sans en utiliser le code : à dire clairement.
INSPIRED: List[Tuple[str, str]] = [
    ("Avogadro 2", "M. D. Hanwell et al., J. Cheminform. 2012, 4, 17 — les outils et icônes de la vue 3D "
                   "(navigation, crayon, gomme, sélection, déplacement, mesure) s'en inspirent. Aucun code repris."),
    ("BIOVIA Discovery Studio Visualizer",
     "le diagramme 2D des interactions s'inspire de sa présentation (cercles de résidus, traits pointillés colorés). "
     "La détection et le dessin sont écrits dans Lilian ; aucun code ni aucune donnée de ce logiciel n'est utilisé, "
     "et Lilian reste libre."),
    ("Unreal Engine 5 (Blueprints)", "l'idée d'une chaîne de briques déplaçables à la souris, dans un canevas qu'on "
                                     "zoome et qu'on déplace, vient de son éditeur de Blueprints."),
]

# ----------------------------------------------------------------------------- journal des versions
CHANGELOG: List[Release] = [
    Release(
        "0.92.0", "2027-01-02",
        "Un résultat RMN et une campagne de criblage qui se rouvrent vraiment, la place rendue "
        "à la figure du scan, et trente-neuf textes français retrouvés",
        fixed=[
            "<b>Un calcul RMN n'écrivait aucun fichier de résultat.</b> Le panneau inscrivait "
            "bien son calcul dans la liste des résultats, avec son dossier et son code — mais "
            "personne n'écrivait jamais rien dans ce dossier. La réouverture, qui lit "
            "<code>result.json</code>, ne pouvait que répondre que le dossier ne contenait aucun "
            "résultat exploitable. Trois panneaux sur quatre écrivaient le leur ; celui-ci était "
            "le seul à ne pas le faire, parce qu'il est le seul dont le moteur rend son résultat "
            "en mémoire sans passer par un script de travail séparé.",
            "<b>Une campagne de criblage partait vers le panneau de docking.</b> Ce panneau lit "
            "<code>result.json</code> ; une campagne n'en écrit pas, elle garde son état dans "
            "<code>state.json</code>. Le criblage a maintenant sa propre réouverture : la "
            "chaîne de briques, le bilan par bloc et les CSV reviennent tels quels.",
            "<b>Une bande vide au-dessus des onglets, sur la page du scan.</b> Le partage des "
            "volets imposait au bandeau du haut une fraction fixe de la fenêtre. Une fraction ne "
            "peut pas savoir que la configuration vient d'être repliée et que le bouton de "
            "lancement est masqué : elle réservait plusieurs centaines de pixels à un seul "
            "bouton, pris sur la figure qu'on venait regarder. La hauteur se mesure désormais.",
            "<b>La figure du scan ne profitait pas de la place rendue.</b> Son plafond de "
            "hauteur était écrit en dur. Sans plafond elle repoussait les boutons d'animation "
            "hors de la fenêtre ; avec un plafond fixe, les pixels rendus repartaient en blancs "
            "entre les lignes. Le plafond suit maintenant la place réellement offerte, sans "
            "jamais descendre sous ce qu'il faut pour lire une courbe.",
            "<b>Replier les réglages ne rendait pas leur place, et les déplier ne la reprenait "
            "pas.</b> Un aller-retour laissait la courbe plus à l'étroit qu'avant.",
            "<b>Trente-neuf textes français s'affichaient encore en anglais.</b> Le détecteur de "
            "traductions manquantes les tenait pour traduits : il considérait comme traduite "
            "toute chaîne que le traducteur rendait différente d'elle-même, or celui-ci replie "
            "aussi les accents. Pour un nom de molécule ce repli EST la traduction — "
            "« Acétone » donne « Acetone » — mais pour une phrase il ne traduit rien : un seul "
            "accent en moins rendait invisible une phrase restée entièrement française. Le "
            "critère est maintenant « le rendu n'est plus du français », et une entrée de table "
            "tranche avant toute heuristique.",
        ]),
    Release(
        "0.91.0", "2027-01-02",
        "Des spectres exportés lisibles, un résultat RMN qui se rouvre en entier, et la place "
        "rendue à l'onglet Scan",
        added=[
            "<b>Un bouton « Appliquer les changements » pour les réglages du chat.</b> "
            "Appliquer ce réglage détruit et recrée les chats : c'est une opération, pas un "
            "aperçu qu'on ajuste en continu. En tapant « 80 » au clavier, l'étape "
            "intermédiaire « 8 » s'appliquait aussi. Un repère signale qu'un changement "
            "attend.",
            "<b>Les figures de spectre portent un cadre</b> et des graduations tournées vers "
            "l'intérieur, comme un spectre publié.",
        ],
        fixed=[
            "<b>Un chat portait « 888 » sur le flanc.</b> Les rosettes du bengal étaient deux "
            "ovales fermés posés aux mêmes fractions de chaque barre : sur un corps horizontal "
            "aux barres régulières, cela fait une grille de trois colonnes par deux rangées, et "
            "l'œil y lit des chiffres. Une vraie rosette est un anneau INCOMPLET, et deux "
            "rosettes voisines ne sont jamais de même taille ni alignées : la correction est "
            "aussi la plus juste.",
            "<b>Les spectres exportés étaient illisibles.</b> L'export à 600 points par pouce "
            "redimensionne le tracé à quatre mille pixels et le fait redessiner — le principe "
            "est bon, il supposait que le dessin s'adapte à la taille qu'on lui donne. Il ne "
            "s'adaptait pas : polices, graduations, épaisseurs et marges étaient écrites en "
            "pixels fixes, réglées pour une fenêtre de sept cents. Les chiffres de l'axe "
            "occupaient trois millièmes de la largeur. Tout passe désormais par un facteur "
            "d'échelle, y compris le calcul des positions — sans quoi les raies se "
            "retrouvaient décalées par rapport à leurs propres graduations.",
            "<b>Un résultat RMN ne se rouvrait qu'à moitié.</b> Le remplissage des "
            "informations tenait la référence pour un dictionnaire des écrans du TMS par "
            "noyau ; le moteur rend parfois un simple nombre. L'exception tombait EN PLEIN "
            "MILIEU : le spectre et le tableau étaient posés, les informations non, et la "
            "réouverture s'annonçait en échec. Les deux formes sont acceptées.",
            "<b>Deux cents pixels réservés pour rien dans l'onglet Scan.</b> Replier les "
            "réglages les masque, mais la rangée gardait exactement 207 pixels : la page étant "
            "dans une zone défilante, Qt ne repropage pas l'invalidation jusqu'au calque "
            "intérieur, et il faut la demander. C'est la bande vide au-dessus du graphe, prise "
            "sur le résultat qu'on vient regarder.",
            "<b>L'avancement du scan sortait encore de la fenêtre.</b> Il était noyé dans un "
            "bloc contenant aussi un journal de quatre-vingt-seize pixels : l'épingler "
            "épinglait le journal, et la barre — en haut du bloc — sortait malgré tout. Ce sont "
            "deux choses de nature différente, l'une qu'on surveille et l'autre qu'on "
            "consulte ; les réunir obligeait à les traiter pareil. L'avancement est désormais "
            "un bandeau de seize pixels, épinglé ; le journal reste dans la page.",
        ],
    ),
    Release(
        "0.90.0", "2027-01-02",
        "Les réglages acceptés sont enfin appliqués, un calcul RMN se rouvre, l'axe du "
        "spectre se lit",
        added=[
            "<b>Davantage de graduations sur l'axe RMN, quelle que soit l'étendue.</b> Le pas "
            "suit la fenêtre affichée et s'arrête sur un nombre rond : entre sept et treize "
            "repères chiffrés partout, de 0–220 ppm jusqu'à 7,20–7,40, avec des traits "
            "secondaires entre eux.",
        ],
        fixed=[
            "<b>La taille du chat bloquait à 200 px et le nombre à 8.</b> Les contrôles "
            "avaient été élargis à 1 000 et 20 ; les fonctions qui RELISENT la valeur bornaient "
            "encore aux anciennes limites. La valeur saisie était donc enregistrée, puis "
            "rabotée à chaque lecture — le logiciel disait oui et faisait non. Les bornes ne "
            "sont plus écrites qu'à un seul endroit, et un test vérifie que les contrôles s'y "
            "accordent.",
            "<b>Un calcul RMN ne laissait rien pour le rouvrir.</b> Le message « ce résultat ne "
            "garde ni dossier de calcul ni code de reproductibilité » disait exactement la "
            "vérité : le panneau RMN inscrivait son résultat avec les deux champs VIDES. Les "
            "correctifs précédents portaient sur la lecture de ces données — justes, et sans "
            "objet, puisque rien n'était écrit. Deux chemins mènent à un calcul RMN ; le "
            "panneau de calcul fabriquait son code depuis toujours, celui-ci jamais. Une "
            "obligation tenue à un endroit sur deux ne tient pas.",
            "<b>Un « except » muet transformait une faute de frappe en défaut de "
            "comportement.</b> Le code de reproductibilité lisait <code>a.element</code>, "
            "attribut qui n'existe pas — il s'appelle <code>el</code>. L'exception était "
            "avalée, le code ressortait vide, et le symptôme se manifestait à l'autre bout du "
            "logiciel. L'échec s'inscrit désormais dans le journal.",
            "<b>« sept » se lisait comme un nombre.</b> C'est l'abréviation conventionnelle de "
            "septuplet, identique en anglais — et au-dessus d'un massif elle se lit d'abord "
            "comme le chiffre. Remplacée par « hept ». Les noms longs des massifs n'étaient par "
            "ailleurs traduits nulle part : ils restaient en français dans l'interface "
            "anglaise.",
            "<b>Le zoom à la molette et le déplacement au glissé sont retirés</b>, avec leur "
            "ligne d'aide. La molette sert d'abord à faire défiler le panneau : un tracé qui "
            "la capture piège le geste le plus banal. Le cadrage se règle au chiffre, dans les "
            "champs d'intervalle.",
            "<b>L'avancement du scan n'avait pas disparu : il était sous le bord.</b> "
            "Pourcentage, nombre d'images et temps restant se trouvaient dans la zone "
            "défilante, après le graphe et la surface d'énergie qui s'étirent tous les deux. "
            "Ils sont épinglés avec les commandes d'animation. Le plafond du graphe passe de "
            "480 à 240 pixels — celui de l'étape précédente valait encore le double de ce "
            "qu'il faut.",
        ],
    ),
    Release(
        "0.89.0", "2027-01-01",
        "Le clair de lune et le Lacrimosa sont maintenant JOUÉS, l'escalade du chat est "
        "retirée, les oreilles raccourcies d'un quart",
        added=[
            "<b>Deux enregistrements livrés, joués tels quels.</b> La Sonate au clair de lune "
            "(premier mouvement, 5 min 36) et le Lacrimosa du Requiem (Wiener Philharmoniker "
            "et Wiener Staatsopernchor, direction Bruno Walter, 1956 — 3 min 25). Les deux "
            "sont dans <code>assets/musique</code>, avec un fichier de crédits qui nomme les "
            "interprètes et détaille l'état des droits selon le pays. La synthèse de ces deux "
            "morceaux reste en place et sert de secours : elle ne dépend d'aucun décodeur, "
            "donc elle joue là où l'Ogg ne passerait pas. L'enregistrement est converti une "
            "fois au premier usage, hors du fil de l'interface.",
            "<b>Les interprètes sont cités séparément du compositeur</b> dans Info → Crédits. "
            "Mozart a écrit le Lacrimosa en 1791 ; d'autres l'ont joué en 1956. Ce sont deux "
            "travaux distincts, et n'en nommer qu'un ferait disparaître des musiciens derrière "
            "un fichier.",
        ],
        fixed=[
            "<b>L'escalade du chat est retirée.</b> Elle demandait un chat qui monte le long "
            "d'un bord, traverse le plafond la tête en bas, puis se laisse tomber. Deux "
            "versions y sont passées — à la première les pattes avant étaient recouvertes par "
            "le corps, à la seconde la montée se lisait enfin — et l'ensemble restait une "
            "acrobatie qui n'allait avec rien d'autre. Une animation qu'il faut expliquer ne "
            "marche pas. La chute et la réception restent : elles servent quand on relâche le "
            "chat en l'air.",
            "<b>Les oreilles faisaient lapin.</b> Raccourcies d'un quart. C'est la LONGUEUR "
            "qui est réduite, et non la hauteur du sommet : l'oreille part de sa base, et "
            "diviser la hauteur l'aurait enfoncée dans le crâne au lieu de la raccourcir.",
            "<b>La page des crédits affirmait une chose devenue fausse.</b> Elle disait « ce "
            "que vous entendez n'est pas un enregistrement » et « aucun fichier sonore n'est "
            "livré dans ce paquet ». C'était exact jusqu'à cette version. Un crédit qui se "
            "trompe est pire qu'un crédit absent, puisqu'on s'y fie pour savoir ce qu'on "
            "redistribue : chaque morceau dit désormais sa propre situation. Ce sont les "
            "tests de cohérence entre le texte et le catalogue qui ont relevé la "
            "contradiction.",
        ],
    ),
    Release(
        "0.88.0", "2027-01-01",
        "L'ordre des liaisons lu sur la chimie et non sur un seul rapport, la RMN qui se "
        "laisse rétrécir, et la musique qui accepte tes propres fichiers",
        added=[
            "<b>Intervalle de l'axe RMN, réglé au chiffre.</b> Deux champs par noyau, en haut "
            "de l'onglet Spectre : ¹H de 0 à 12 ppm par défaut, ¹³C de 0 à 220. Sur le "
            "propane, resserrer le ¹H à 0–2 ppm étale SIX FOIS plus l'écart entre les signaux "
            "à 0,86 et 0,98 ppm, qui tombait jusque-là sous le pixel. Les deux noyaux sont "
            "indépendants : régler l'un ne fait pas sauter la vue de l'autre.",
            "<b>La musique accepte tes fichiers, mp4 compris.</b> Le sélecteur prend mp3, m4a, "
            "aac, ogg, opus, flac, wma, et les vidéos dont il ne garde que la bande-son. La "
            "lecture, elle, reste sur un format sans codec : le fichier est décodé UNE FOIS à "
            "l'import, puis joué par le chemin robuste. Redésigner le même fichier retrouve la "
            "conversion déjà faite ; le modifier en refait une.",
            "<b>Chaque chat a son tempérament.</b> Un facteur de vivacité tiré à la naissance, "
            "une allure tirée à chaque trajet, et des hauteurs de bond prises dans un "
            "intervalle continu au lieu de trois valeurs. Deux chats côte à côte ne traversent "
            "plus l'écran à la même allure au pixel près.",
            "<b>Vingt chats au plus, et jusqu'à 1 000 pixels.</b>",
        ],
        fixed=[
            "<b>Un C=O compté comme triple, et un benzène à six doubles.</b> La règle reposait "
            "sur un rapport unique entre la longueur et la somme des rayons covalents, calibré "
            "sur le couple C–C. Deux choses lui échappaient par construction. Le seuil "
            "« triple » plaçait la frontière du couple C–O à 1,167 Å : le dioxyde de carbone, "
            "dont les C=O mesurent 1,16 Å, sortait donc en O≡C≡O, soit un carbone de valence "
            "six. Et le benzène, dont les six liaisons valent 1,39 Å, devenait six doubles et "
            "cinq liaisons par carbone — aucun seuil ne peut trancher, puisque la "
            "délocalisation est justement le fait que l'ordre n'est pas entier. L'ordre se lit "
            "maintenant en trois temps : des longueurs de référence PAR COUPLE, mesurées "
            "expérimentalement là où la mesure existe et tirées des rayons de Pyykkö ailleurs ; "
            "une détection des cycles aromatiques par homogénéité, planéité et longueur "
            "intermédiaire ; un contrôle de VALENCE qui rétrograde les liaisons les moins "
            "sûres. Vérifié sur dix-huit molécules connues, du monoxyde de carbone — qui est "
            "bien triple — au butadiène et au diméthylsulfoxyde.",
            "<b>L'onglet RMN bloqué aux trois quarts de l'écran.</b> Une rangée horizontale a "
            "pour largeur minimale la SOMME de ce qu'elle contient : sept boutons aux "
            "intitulés explicites faisaient 1 077 pixels, et le panneau entier 1 127. Ce "
            "n'était pas un blocage mais une contrainte correctement appliquée à partir d'un "
            "besoin que personne n'avait voulu. Les rangées passent à la ligne quand la place "
            "manque : le panneau descend à 305 pixels.",
            "<b>Double-clic qui ne rouvrait pas un résultat RMN.</b> Une famille d'accès "
            "directs à des clés de dictionnaire sur des résultats relus du disque. Un fichier "
            "écrit par une version antérieure n'a pas forcément la clé attendue, et "
            "l'exception emportait TOUTE la réouverture alors que les déplacements étaient là, "
            "lisibles. Écrire les valeurs sur la molécule est par ailleurs un confort : cette "
            "étape est désormais isolée et ne peut plus faire tomber le reste.",
            "<b>Deux boutons « Lancer » dans la fenêtre du scan relaxé.</b> Celui du calcul "
            "quantique ordinaire, en haut, et celui du scan, en bas. Un seul fait ce qu'on est "
            "venu faire ; l'autre part pour un calcul long et sans rapport. Le premier "
            "disparaît sur l'onglet Scan — masqué et non grisé, car un bouton grisé laisse "
            "croire qu'il existe une condition à remplir.",
            "<b>Le bouton « animer » invisible sous le graphe du scan.</b> Le curseur d'images "
            "et les boutons d'animation étaient dans la zone défilante, après un graphe et une "
            "surface d'énergie qui s'étirent tous les deux. Ce sont des commandes de "
            "transport, dont on se sert EN REGARDANT le résultat : elles sortent du défilement "
            "et restent collées en bas. Le graphe reçoit en outre un plafond de hauteur.",
            "<b>Le manul n'avait pas d'oreilles.</b> Elles étaient dessinées AVANT le crâne, et "
            "le crâne du manul — le plus large de tous — les recouvrait intégralement. Sa tête "
            "était par ailleurs trop aplatie : le rapport largeur sur hauteur tombe de 1,54 à "
            "1,30.",
            "<b>Les anneaux de queue en travers du corps.</b> Ils étaient placés sur la queue "
            "AU REPOS pendant que le bout noir suivait la queue balancée : dès que le chat "
            "bougeait, les traits se détachaient et s'alignaient en peigne — très visible "
            "quand on le tient par la nuque.",
            "<b>La pose « grimpe » illisible.</b> Les pattes avant étaient tracées avant le "
            "corps et la tête, qui les recouvraient : il ne restait qu'un chat debout de face, "
            "les bras le long du corps. Elles passent maintenant par-dessus tout le reste, "
            "griffes sorties, et la queue pend vers le bas pour donner le sens de la montée.",
            "<b>Le compteur de chats qui sautait de 1 à 8.</b> Ce n'est pas le compteur qui "
            "s'emballait : chaque cran créait aussitôt une fenêtre sans cadre et translucide, "
            "et pendant ce temps l'auto-répétition de Qt empilait des clics, tous traités au "
            "retour. On attend désormais que la valeur cesse de bouger avant d'appliquer.",
            "<b>Relâcher un chat ne marchait pas toujours.</b> Sa fenêtre se replace sous le "
            "curseur à chaque image, et le clic de relâchement partait parfois à la fenêtre "
            "d'en dessous. La souris est maintenant capturée pendant le port, et un filet de "
            "sécurité relâche le chat si aucun bouton n'est plus enfoncé.",
            "<b>Vingt-sept images de chat débordaient de leur case.</b> Toutes à queue "
            "touffue : le trait y est plus large, et la marge du sprite avait été mesurée sur "
            "une queue ordinaire. La marge connaît désormais cette épaisseur, ce qui vaut aussi "
            "pour les poses à venir. Balayage complet : vingt-deux mille images, zéro "
            "débordement.",
            "<b>Les oreilles étaient trop pointues</b> — trois segments droits font une oreille "
            "de renard. Le sommet est émoussé sans être raccourci. Les ondes sonores du "
            "ronronnement sont retirées, le chat ne miaule plus parce qu'on le tient, et les "
            "chatons font la moitié de la taille d'un adulte au lieu d'en partager la stature.",
        ],
    ),
    Release(
        "0.87.0", "2027-01-01",
        "Le chat a tous ses gestes, le bond se déroule vraiment, et la musique ne se coupe "
        "plus en plein milieu",
        added=[
            "<b>Neuf gestes de plus, et la liste est complète.</b> Arrêt progressif après une "
            "course, bâillement, coup de patte, réaction quand il rate sa cible, réaction "
            "quand il l'attrape, réaction joyeuse, sursaut de surprise, agacement, réveil. "
            "Avec les dix-neuf poses précédentes, les vingt-huit couvrent la liste demandée "
            "geste par geste. Chacune a sa queue et ses rayures propres : un jeu de rayures "
            "recopié d'une autre pose se retrouve en travers du corps, et un chat tigré dont "
            "les rayures flottent à côté de lui se voit tout de suite.",
            "<b>La chasse a une ISSUE.</b> Un bond retombe maintenant sur une prise ou sur un "
            "raté, selon qu'il a touché le curseur. Le guidage en vol a été ramené de 1,25 à "
            "0,6 fois la vitesse de course, réglé par mesure : contre un curseur qui bouge "
            "comme une main, 1,25 donnait 80 % de réussite — un chat qui ne rate jamais ne "
            "joue pas. La valeur retenue place la réussite autour de 58 %. S'ajoute le coup "
            "de patte, que le chat préfère au bond quand le curseur est tout près.",
            "<b>La caresse se voit enfin.</b> Yeux mi-clos — et non fermés, qui est l'œil du "
            "sommeil —, tête qui pousse contre la main en va-et-vient lent, et le ronronnement "
            "dessiné en ondes qui s'éloignent de la gorge. Au-delà de douze secondes sans "
            "interruption, il s'agace : un chat qu'on caresse sans fin se retourne.",
            "<b>Le réveil prend son temps.</b> Relevé de tête, étirement, bâillement, puis "
            "assis : quatre poses au lieu d'un basculement d'une image à l'autre. Un réveil "
            "sur trois commence par un sursaut, dos rond et poil hérissé.",
            "<b>Il vise les boutons qui comptent.</b> Chaque bouton reçoit une note — bouton "
            "par défaut d'une fenêtre, surface, appartenance à une barre d'outils, état actif "
            "— et le tirage la met au carré. La tentation était d'écrire les noms des boutons "
            "importants ; c'eût été faux de trois façons : la liste vieillit à chaque bouton "
            "ajouté, elle ne marche que dans une langue, et elle ignore les fenêtres qu'on "
            "ouvre. On note donc ce qui se mesure sur le widget lui-même.",
        ],
        fixed=[
            "<b>Le saut ne glissait pas : il ne bougeait pas.</b> La pose « saut » était une "
            "image FIXE tenue du décollage à la réception, d'où la silhouette allongée qui "
            "traverse l'air. Le bond se déroule maintenant sur sa phase : pattes arrière "
            "tendues à la poussée, corps allongé au sommet, pattes avant qui descendent "
            "chercher le sol à l'approche.",
            "<b>Le chat sortait de l'écran en sautant.</b> Le bond hors chasse rendait la main "
            "avant le bornage. Trente images hors cadre par quart d'heure, relevées par les "
            "tests. Tout chemin qui déplace le chat repasse désormais par la borne.",
            "<b>Les robes claires ne se voyaient pas sur un fond clair.</b> Un chat presque "
            "blanc sur un fond presque blanc n'était qu'un trait flottant. Les cinq robes "
            "concernées ont été assombries de quelques pour cent, leurs contours renforcés, et "
            "toutes les poses au sol reçoivent une ombre douce sous les pattes — ce qui POSE "
            "le sprite au lieu de le laisser planer. Les poses en l'air n'en ont pas.",
            "<b>L'arrêt progressif ne se déclenchait jamais.</b> Le test était placé dans le "
            "choix d'activité, qui n'est pas atteint depuis la course — celle-ci se termine en "
            "ARRIVANT. Zéro freinage sur cinquante-cinq minutes de simulation. Un test qui ne "
            "peut pas être vrai se relit sans qu'on le voie ; il se mesure en une seconde.",
            "<b>La grimpe était presque invisible.</b> Deux verrous se multipliaient : "
            "quarante-cinq secondes d'attente, puis un tirage à moins d'une chance sur cinq, et "
            "seulement aux changements d'activité. Ramenés à vingt-six secondes et trois "
            "chances sur dix.",
            "<b>« Debout » arrivait sans raison.</b> Ce n'est pas une activité mais une "
            "transition : son poids passe de 1,5 à 0,4.",
            "<b>Un morceau coupé en plein milieu à chaque démarrage.</b> La synthèse écrivait "
            "directement à sa place définitive : interrompue — logiciel fermé, machine éteinte "
            "—, elle laissait un fichier à demi rempli que le lancement suivant trouvait, "
            "jugeait valide et jouait. L'écriture passe par un fichier temporaire renommé à la "
            "fin, le cache est vérifié avant lecture, et la fermeture attend la fin d'une "
            "synthèse en cours, au plus quatre secondes.",
            "<b>Deux synthèses du même morceau se détruisaient l'une l'autre.</b> Le fichier "
            "de travail de l'écriture atomique portait un nom fixe : deux calculs lancés en "
            "même temps écrivaient dedans tous les deux, et la fin du premier effaçait le "
            "brouillon du second. Le cas n'est pas théorique, puisque la synthèse part dans un "
            "fil et rend la main aussitôt. Le défaut se manifestait en échec INTERMITTENT, "
            "selon que le cache était chaud ou froid — la pire forme qu'un défaut puisse "
            "prendre. Le nom de travail porte maintenant le numéro du processus et un jeton "
            "tiré au sort.",
            "<b>Un fil de synthèse détruit en marche.</b> La seule référence au fil était "
            "portée par l'objet qui l'avait lancé : fermer la fenêtre de réglage détruisait un "
            "fil qui écrivait encore un fichier de dix-neuf mégaoctets — comportement indéfini, "
            "et arrêt brutal possible.",
            "<b>Un test qui ne tenait qu'au hasard de l'ordre des fichiers.</b> Le repli sur la "
            "synthèse était vérifié par un test écrit du temps où le calcul se faisait sur "
            "place. Depuis qu'il part dans un fil, il ne passait plus que si un essai "
            "précédent avait rempli le cache : seul il réussissait, en lot il échouait.",
            "<b>La pose de traque n'était jamais dessinée.</b> Elle existait dans le jeu de "
            "sprites depuis le début sans qu'aucun état ne la demande. Elle sert maintenant à "
            "l'approche, quand le curseur est encore loin — la différence entre traquer et "
            "foncer.",
        ],
    ),
    Release(
        "0.86.0", "2027-01-01",
        "Le timbre des deux morceaux réglé sur la mesure, l'ordre de liaison enfin corrigé, "
        "et le chat qui ne marche plus à reculons",
        fixed=[
            "<b>Le Lacrimosa est CHANTÉ.</b> Il était rendu par un son de corde pincée, d'où le "
            "« rien à voir ». La mesure le disait sans ambiguïté : centroïde spectral de 1283 Hz "
            "à l'enregistrement contre 470 Hz pour la corde, 9 % d'énergie sous 300 Hz contre "
            "54 %, vibrato présent contre absent. Il y a maintenant une voix chantée — formants "
            "de voyelle, vibrato qui s'installe après l'attaque, trois voix légèrement "
            "désaccordées — et des cordes frottées pour l'orchestre sous le chœur. Les forces "
            "ont été réglées par RECHERCHE contre le profil mesuré, pas à l'oreille : "
            "1295 Hz contre 1283 mesurés, soit 1 % d'écart.",
            "<b>Le piano du clair de lune manquait de grave.</b> J'avais écrit « l'octave "
            "soutient, elle ne domine pas » ; la mesure dit l'inverse — l'enregistrement a 54 % "
            "de son énergie sous 300 Hz, ma version 31 %. Dans ce mouvement les octaves graves "
            "SONT le morceau. Après recherche : 0,54 / 0,38 / 0,07 de répartition par bande "
            "contre 0,54 / 0,38 / 0,06 à l'enregistrement.",
            "<b>L'ordre de liaison, pour de bon.</b> J'avais réécrit la règle et laissé au-dessus "
            "un « sans image de référence, on garde l'ordre déclaré ». Or quand on joue "
            "simplement un scan, il n'y a pas d'image de référence : la fonction rendait l'ordre "
            "du fichier sans regarder la distance. Mon test passait parce qu'il fournissait une "
            "référence. La garde est retirée.",
            "<b>La fenêtre de résultats RMN ne s'ouvrait pas</b> pour une prédiction empirique : "
            "la table des infobulles de confiance n'avait qu'une clé sur quatre, et l'absente "
            "levait une exception qui faisait tomber la fenêtre entière.",
            "<b>Le zoom du spectre RMN était invisible</b> parce qu'il n'avait été posé que sur "
            "l'un des DEUX tracés — pas celui qu'on ouvre. Les commandes sont maintenant aux "
            "deux endroits.",
            "<b>Le chat marchait à reculons.</b> Le sprite est dessiné tourné vers la gauche, "
            "donc le miroir doit être levé pour aller à droite ; huit endroits posaient "
            "l'inverse, et le test gardait l'erreur. Une seule méthode décide désormais de "
            "l'orientation.",
            "<b>Ses pattes ne bougeaient pas</b> : il traversait l'écran en glissant. Marche en "
            "diagonale et galop sont maintenant animés.",
            "<b>La caresse ne pouvait pas marcher</b> : Qt n'envoie les mouvements de souris que "
            "pendant un clic, sauf si le suivi est demandé. Il ne l'était pas.",
            "<b>La touche X ne faisait rien</b> : le raccourci était posé sur la fenêtre du chat, "
            "qui ne prend jamais le focus clavier — c'est voulu, sinon elle volerait le curseur "
            "de saisie. Il est sur la fenêtre principale.",
            "<b>Le chat changeait de robe</b> à l'ouverture du réglage et à chaque changement de "
            "taille. Seul « un autre chat » le change désormais.",
            "<b>Le miaulement était muet.</b> Il y a maintenant un vrai miaou de synthèse, avec "
            "le glissement de voyelle qui le fait reconnaître, et il revient à la pose portée au "
            "lieu de rester gueule ouverte.",
            "<b>Le mode « partout sur l'écran » n'était pas relu</b> après changement.",
        ],
        added=[
            "<b>Plusieurs chats, indépendants</b> — de zéro (par défaut) à huit. Chacun a sa "
            "robe, son âge, son cerveau et ses phases d'animation.",
            "<b>Des chatons</b> : grosse tête, corps tassé. Un chaton n'est pas un chat réduit, "
            "c'est un chat aux proportions différentes.",
        ],
    ),
    Release(
        "0.85.0", "2027-01-01",
        "La caresse, le sommeil sur les boutons, la chasse avec feintes et sauts — et tout cela "
        "dans les deux modes ; plus l'aplatissement des liaisons orientées en 2D",
        added=[
            "<b>On peut caresser le chat</b> en agitant le curseur sur son corps. Il faut un "
            "vrai geste : l'agitation est cumulée et s'oublie avec le temps, si bien qu'un "
            "curseur qui traverse le chat en ligne droite pour aller ailleurs ne déclenche rien.",
            "<b>Il va dormir sur les boutons</b>, ce qui en bloque l'accès. Les rectangles sont "
            "ceux des vrais boutons visibles de la fenêtre, relevés toutes les deux secondes : "
            "un chat endormi À CÔTÉ d'un bouton ne bloque rien et ne fait rire personne. En "
            "mode « bas », il ne vise que les boutons qu'il peut atteindre en marchant.",
            "<b>La chasse est faite de pauses.</b> Il guette accroupi, fait un faux départ dans "
            "la mauvaise direction, détale, puis bondit — avec quatre sortes de sauts, du petit "
            "bond sur place au grand saut de 95 px. Un chat qui irait droit sur le curseur à "
            "vitesse constante ne serait qu'un curseur qui en suit un autre.",
            "<b>Tout vaut aussi en mode libre</b>, y compris la grimpe et l'accrochage au "
            "plafond — c'est même là qu'ils ont le plus de sens. En mode libre il se déplace "
            "dans les deux axes, et la pose devient « grimpe » dès que le mouvement est surtout "
            "vertical : sans cela il aurait l'air de léviter.",
            "<b>2D, clic droit : « Remplacer toutes les liaisons orientées par des liaisons dans "
            "le plan ».</b> Les coins et les hachures redeviennent des traits ordinaires. "
            "L'infobulle précise ce que la commande ne fait PAS : elle ne touche pas la "
            "géométrie 3D, donc les configurations R/S et E/Z, qui se lisent sur elle, restent "
            "affichées.",
        ],
        fixed=[
            "<b>Deux pilotes se disputaient l'état du chat pendant la chasse.</b> La chasse "
            "choisissait son étape, puis le choix d'activité ordinaire la remplaçait par "
            "« assis » : le chat restait assis pendant que son automate courait.",
            "<b>Un test de performance tombait sous charge.</b> Il exigeait une repeinture sous "
            "33 ms en ABSOLU, ce qui mesure autant la machine que le code. Il compare désormais "
            "le coût à 600 atomes à un étalon mesuré dans le même processus — une machine deux "
            "fois plus lente rend les deux mesures deux fois plus lentes et le rapport ne bouge "
            "pas. Un test qui signale une panne là où il n'y en a pas apprend à ne plus le "
            "croire.",
        ],
    ),
    Release(
        "0.84.0", "2027-01-01",
        "Le chat devient une vraie présence : dix-neuf poses, un comportement, et des réactions "
        "à ce qui se passe dans le logiciel",
        added=[
            "<b>Dix-neuf poses</b> au lieu de sept : assis, debout, marche, course, saut, "
            "chasse, affût, dort, en boule, étirement, toilette, regarde, miaule, grimpe, "
            "accroché la tête en bas, chute, atterrissage, caresse, porté. Chacune dans les "
            "trois styles et les vingt-deux robes, soit 1 254 dessins, tous vérifiés.",
            "<b>Le chat RÉAGIT au logiciel.</b> Quand une molécule change dans le dessin 2D, il "
            "lève la tête dans sa direction — la tête se déplace, les oreilles suivent, la "
            "pupille se décale dans l'œil. Il ne se déplace pas pour autant : la fonction est "
            "branchée sur chaque modification de la molécule, et un animal qui accourt à chaque "
            "trait de crayon deviendrait insupportable.",
            "<b>La grimpe.</b> De temps en temps, il rejoint un bord de l'écran, monte à la "
            "verticale, traverse le haut de l'écran LA TÊTE EN BAS jusqu'à l'autre bord, lâche "
            "prise, tombe en accélérant et se réceptionne. C'est une séquence, pas un tirage au "
            "sort : on ne tombe pas avant d'avoir grimpé.",
            "<b>Deux modes</b> : « en bas de l'écran », où il vit le long du bord inférieur et "
            "grimpe parfois, et « partout sur l'écran ». <b>Touche X</b> : il poursuit le "
            "curseur. Tenu dix secondes par la nuque sans être lâché, il miaule.",
            "<b>Le comportement est un module sans Qt</b> (<code>lilian.ui.chat_vie</code>), "
            "donc éprouvable : la suite le fait vivre quinze minutes en quelques millisecondes "
            "et vérifie qu'il ne sort jamais de l'écran — y compris sur un second moniteur aux "
            "coordonnées décalées —, que la séquence de grimpe va toujours jusqu'au bout dans "
            "l'ordre, et qu'il ne refait jamais deux fois de suite la même activité.",
        ],
        changed=[
            "<b>Le chat regarde où il va et se retourne.</b> Le miroir gauche/droite est une "
            "symétrie appliquée au dessin, et non un second jeu de poses : une correction faite "
            "d'un côté vaut pour l'autre.",
            "<b>Il dort moins qu'un vrai chat, et c'est voulu.</b> Une simulation fidèle donnait "
            "57 % de sommeil sur un quart d'heure — juste, et ennuyeux. Les durées ont été "
            "raccourcies pour arriver autour de 30 % de sommeil et 40 % de mouvement.",
        ],
    ),
    Release(
        "0.83.0", "2027-01-01",
        "Les deux morceaux relevés sur enregistrement, l'ordre de liaison qui suit la longueur, "
        "et le chat toujours devant",
        added=[
            "<b>Le clair de lune et le Lacrimosa sont RELEVÉS sur les enregistrements fournis</b>, "
            "et non plus écrits de mémoire. Transformée à Q constant, une raie d'analyse par "
            "demi-ton, nettoyage de la fuite spectrale, tempo par autocorrélation du flux. Les "
            "profils de hauteur de ce qui est joué correspondent maintenant à ceux des "
            "enregistrements à 0,83 et 0,87 de corrélation.",
            "<b>Le spectre RMN se zoome</b> : molette pour grossir autour du curseur, glissé pour "
            "déplacer, double-clic pour revenir. Deux boutons, « Ajuster aux pics » et « Échelle "
            "entière ». Le propane donne deux signaux ¹H à 0,86 et 0,98 ppm : sur l'échelle "
            "conventionnelle de 0 à 12 ppm ils tombaient dans le même millimètre.",
            "<b>Les résidus du diagramme d'interactions se déplacent à la souris</b>, et leurs "
            "traits les suivent vers les atomes avec lesquels ils interagissent — utile quand la "
            "vue est trop compacte. Double-clic sur un résidu pour le remettre seul, sur le fond "
            "pour tous.",
            "<b>Le chat.</b> Vingt-deux robes, trois styles, sept poses, et des ANIMATIONS même à "
            "l'arrêt : la queue balaie lentement, une oreille frémit, il cligne des yeux, il "
            "respire. Les phases sont décalées par une graine, sinon deux chats battraient de la "
            "queue à l'unisson. La pose « porté » est refaite d'après photo — le corps pend, la "
            "nuque reste sous le curseur et le tout balance. Il vit dans une fenêtre TOUJOURS "
            "DEVANT : rien ne le cache, pas même une fenêtre d'un autre programme. Éteint par "
            "défaut, comme la musique ; réglable dans Réglages → Le chat.",
            "<b>Les déplacements RMN peuvent s'afficher sur tous les atomes</b>, ou se restreindre "
            "à la sélection.",
        ],
        fixed=[
            "<b>L'ordre de liaison suit enfin la longueur.</b> Les seuils sont ceux demandés — "
            "1,25 Å et 1,43 Å pour C–C : en deçà un alcyne, entre les deux un alcène, au-delà un "
            "alcane. Le coupable n'était pas les seuils mais un verrou : une liaison qui n'avait "
            "pas bougé d'au moins 0,08 Å gardait l'ordre qu'elle avait au départ. Une liaison "
            "mesurée à 1,45 Å restait donc dessinée DOUBLE, et une autre à 1,34 Å restait SIMPLE. "
            "Le verrou protégeait d'un faux positif en produisant un faux négatif affiché.",
            "<b>La stéréochimie des doubles liaisons survit au passage en 3D.</b> Le plongement "
            "ne lisait que la chiralité tétraédrique des coins et hachures, jamais le cis/trans "
            "du dessin : ETKDG était libre de choisir, et retournait la dernière insaturation de "
            "la queue du CAT. L'étiquette annonçait « Z » à côté d'un dessin tracé trans.",
            "<b>Un signal ¹³C s'écrit sur TOUS les carbones de sa classe d'équivalence</b>, et "
            "non sur le seul porte-parole du groupe. Sur le propane, un carbone sur trois restait "
            "sans chiffre.",
            "<b>« CAT ajouté au dessin », le catalogue BIO, « contact hydrophobe ».</b> La cause "
            "était la même pour les trois, et elle est instructive : la traduction existait, mais "
            "dans le dictionnaire des FRAGMENTS — celui qu'interroge la traduction approchée — "
            "alors que le point d'affichage appelle la traduction EXACTE. Le bon texte à la "
            "mauvaise porte. Un test vérifie désormais que chaque table est joignable par au "
            "moins un des deux traducteurs. L'arbre du catalogue BIO, lui, ne traversait aucun "
            "traducteur du tout : ni les catégories, ni les noms, ni les notes.",
            "<b>La synthèse de la musique ne gèle plus l'interface.</b> Elle se faisait sur le "
            "fil qui repeint l'écran ; avec un morceau de sept minutes, cela faisait près de "
            "quatre secondes de fenêtre figée juste après le clic sur « jouer ».",
        ],
    ),
    Release(
        "0.82.0", "2027-01-01",
        "Le Lacrimosa chanté, et le chat : vingt-deux robes, trois styles, et des manuls",
        added=[
            "<b>Le Lacrimosa est maintenant la LIGNE DE CHANT du chœur</b>, et non plus la seule "
            "introduction d'orchestre. Le chœur entre à la troisième mesure, après les deux "
            "mesures de cordes, comme dans la partition ; « judicandus homo reus » monte par "
            "demi-tons — mi♭, mi, fa, fa♯, sol, sol♯ — jusqu'à l'unique la aigu, en croissant "
            "jusqu'au forte ; l'unique do♯ grave tombe sur le dernier « requiem » ; l'Amen ferme "
            "sur une tierce picarde, de sol mineur à ré majeur. Le tempo est celui qui est écrit, "
            "Larghetto à 46 à la noire pointée : l'ancien réglage allait à 87, soit le double.",
            "<b>Le chat : vingt-deux robes et trois styles de dessin</b>, à 80 px. Les styles sont "
            "ceux retenus : <b>A</b> rond et uni, <b>B</b> contour net, <b>C</b> rond et tigré. "
            "Le style et la robe sont INDÉPENDANTS et tous deux tirés au sort à l'affichage : un "
            "bengal en style B est un bengal cerné, et l'on ne revoit pas deux fois le même chat.",
            "<b>Trois manuls</b> (chats de Pallas), et ils ne sont pas des chats gris : oreilles "
            "petites, rondes et posées BAS SUR LES CÔTÉS du crâne, face large et aplatie, "
            "pupilles RONDES là où le chat domestique a une fente, anneau clair autour de l'œil, "
            "corps trapu, queue touffue annelée à bout noir. Ces traits sont de la charpente, pas "
            "de la couleur : un test mesure que le manul est bien plus large et plus bas qu'un "
            "chat domestique, sur les pixels et non sur l'intention.",
            "<b>Les sept poses</b> — assis, marche, saut, chasse, dort, caresse, porté par la "
            "nuque — valent pour les vingt-deux robes et les trois styles, soit 462 combinaisons, "
            "toutes vérifiées.",
        ],
        fixed=[
            "<b>La queue était de la couleur des RAYURES</b>, et non du corps. Sur l'esquisse "
            "d'origine, qui n'avait qu'une robe rousse, la nuance passait pour une ombre ; avec "
            "un brun tigré, le chat se retrouvait affublé d'une queue presque noire, d'une autre "
            "bête. Les anneaux, eux, suivent maintenant la courbe de la queue au lieu d'être "
            "placés à côté.",
            "<b>Le sprite se faisait trancher par son propre bord.</b> Deux causes, toutes deux "
            "invisibles sans mesurer les pixels : la dilatation des races massives partait de "
            "l'origine au lieu du centre — réduire la marge ne changeait donc RIEN au "
            "débordement —, et les pieds étaient posés sur le bord bas de la case, si bien que "
            "le chat touchait toujours le bas. La main qui le soulève par la nuque sortait, elle "
            "aussi, par le haut.",
            "<b>Les chats blancs se perdaient sur fond clair.</b> Un test mesure désormais le "
            "contraste de chaque robe dans chaque style contre un fond d'interface.",
        ],
    ),
    Release(
        "0.81.0", "2027-01-01",
        "Grand ménage de langue — et la réponse à « comment cette erreur a-t-elle été oubliée » — "
        "plus les cinq défauts signalés sur le criblage",
        added=[
            "<b>La fenêtre du code de reproductibilité va maintenant dans les deux sens.</b> Le "
            "code s'affiche dans un champ dont on peut le prendre, avec un bouton <b>Copier</b> ; "
            "et l'on peut <b>coller un code pour rouvrir la chaîne qu'il décrit</b>, directement "
            "dans la fenêtre de criblage. Un code de reproductibilité qui ne se relit pas n'en est "
            "pas un : c'est le sens même du mot. Un code refusé laisse la chaîne en place.",
            "<b>Une rangée de boutons ou de cases passe à la ligne quand la largeur manque</b> "
            "(<code>lilian.ui.enrouler</code>). C'est ce qui empêchait de rétrécir la fenêtre du "
            "diagramme d'interactions : une rangée ordinaire impose la SOMME des largeurs de ce "
            "qu'elle contient. La vue descend maintenant sous 300 px de large au lieu de 1 100.",
        ],
        changed=[
            "<b>Déplacer une brique ne déplace plus qu'elle.</b> Le plan emportait jusqu'ici tout "
            "l'aval par les fils, ET toute brique posée à droite sur la même ligne — y compris "
            "des briques qu'aucun fil ne reliait, puisque ce second critère ne demandait qu'un "
            "voisinage géométrique. L'intention était d'épargner le rangement d'une chaîne ; "
            "vécue, elle donnait un plan qui part tout seul.",
            "<b>La chaîne de criblage prête à l'emploi trie APRÈS le docking.</b> Le classement "
            "« garder les N meilleurs » était placé avant l'étape de docking, donc il triait sur "
            "un score qui n'existait pas encore.",
            "<b>F11 bascule le mode « canevas seul » depuis le canevas lui-même</b>, et non plus "
            "seulement par un raccourci de fenêtre, dont l'effet dépend de ce qui a le focus et "
            "de ce que le gestionnaire de fenêtres a déjà pris.",
            "<b>Grand ménage de langue.</b> Deux cent quatre-vingt-neuf textes français restaient "
            "visibles sous une interface anglaise : les proportions de l'air (« 78,08 % (air "
            "sec) »), les noms de la bibliothèque BIO (« Acide muramique », « sels biliaires », "
            "« huile de ricin »…), les lignes des briques de criblage (« calcule : », "
            "« filtre : », « sels, doublons, formes »), les familles de pKa, les étiquettes des "
            "points critiques QTAIM, le diagramme d'interactions en entier.",
        ],
        fixed=[
            "<b>Pourquoi ces textes avaient échappé au contrôle.</b> Le détecteur ne reconnaissait "
            "le français qu'à ses ACCENTS et à une trentaine de mots. Or « Copier le tableau », "
            "« H sur carbone » et « Ouvrir cette chaîne » n'en portent aucun : ils passaient pour "
            "de l'anglais. Deux marques les rattrapent désormais — un vocabulaire de trois cents "
            "mots sans accent, et la <b>typographie française</b> : virgule décimale (« 78,08 » "
            "contre « 78.08 »), espace avant « : ; ! ? », guillemets « ». Les feuilles de style "
            "sont exemptées, sans quoi tout CSS passerait pour une phrase française.",
            "<b>Défaut créé par la traduction elle-même.</b> La couleur des lignes de brique "
            "venait d'un test sur le préfixe « calcule » ou « filtre », écrit en dur. Une fois "
            "les intitulés traduits, la ligne anglaise commence par « computes: » : les deux "
            "couleurs disparaissaient. Le préfixe est maintenant comparé dans la langue affichée.",
            "<b>Incohérences d'anglais</b> : « bricks » et « blocks » désignaient la même chose "
            "selon l'endroit ; c'est « blocks » partout.",
        ],
    ),
    Release(
        "0.80.0", "2027-01-01",
        "Six musiques au lieu d'une, une seule frise pour MD/SMD/US, et trois corrections qui "
        "portaient jusqu'ici sur le chemin qui ne sert pas",
        added=[
            "<b>Six pièces du domaine public, toutes synthétisées ici</b> : Beethoven (clair de "
            "lune), Mozart (Lacrimosa du Requiem, sonate K. 545), Chopin (prélude op. 28 nº 4), "
            "Satie (Gymnopédie nº 1), Bach (prélude BWV 846). Avec un <b>ordre aléatoire en "
            "boucle</b> : les morceaux sont battus comme un jeu de cartes — chacun passe une "
            "fois avant que le tour ne recommence, et jamais deux fois de suite. Tirer au hasard "
            "à chaque fois donnerait des répétitions immédiates, qui s'entendent comme un défaut "
            "et non comme du hasard.",
            "<b>Une seule frise pour la dynamique.</b> Les quatre premières étapes — "
            "préparation, minimisation, chauffage, équilibrage — sont les mêmes pour MD, SMD, US "
            "et PMF : le moteur les exécute de la même façon, dans le même dossier, et écrit le "
            "même rapport. La frise bifurque donc après l'équilibrage, et l'on choisit la suite "
            "à cet endroit. Essayer un tirage après une production ne demande plus de refaire "
            "l'équilibrage.",
            "<b>Le spectre RMN s'enregistre en PNG à 600 dpi</b>, un fichier par noyau. Le tracé "
            "est REDESSINÉ à cette taille, pas agrandi : les traits et les caractères restent "
            "nets au lieu de se pixeliser, et la résolution est inscrite dans le fichier pour "
            "qu'un traitement de texte le place à la bonne taille physique.",
            "<b>Les valeurs RMN ont un bouton par noyau</b>, ¹H et ¹³C séparés : tout écrire "
            "ensemble sur une molécule un peu grande donne un nuage de nombres où l'on ne trouve "
            "plus rien.",
        ],
        fixed=[
            "<b>Les atomes ne cachaient toujours pas les orbitales.</b> Le rendu par le "
            "PROCESSEUR était corrigé et vérifié ; celui de la CARTE GRAPHIQUE, non — et c'est "
            "lui qui tourne. Il reconstruisait la profondeur de la sphère avec "
            "<code>gl_FragDepth</code> ; quand la carte refuse cette fonction, ce qui est "
            "courant sur une carte intégrée, le repli ne pouvait écrire que la profondeur du "
            "CENTRE, et tout lobe passant dans la moitié avant de la boule se dessinait "
            "par-dessus. L'occultation emploie désormais de vraies sphères en triangles, qui ne "
            "demandent aucune extension. Le diagnostic de la vue dit lequel des chemins a servi.",
            "<b>« Appliquer cette image » gardait les liaisons du départ.</b> Un alcène devenu "
            "alcane restait inscrit comme double tout en ayant 1,54 Å, et la liaison "
            "nouvellement formée s'ajoutait par-dessus : un carbone à cinq liaisons. La molécule "
            "adopte maintenant les liaisons que l'animation montrait. Le seuil de relecture "
            "passe de 0,12 à 0,08 Å, pour que le changement tombe au passage du col et non au "
            "dernier tiers ; les cycles aromatiques en sont exemptés, sans quoi un benzène "
            "alternerait au moindre frémissement.",
            "<b>La double liaison dessinée E alors qu'elle est Z.</b> J'avais corrigé "
            "<code>layout_2d</code> ; l'interface appelle <code>layout_2d_from_3d</code> EN "
            "PREMIER et n'emploie l'autre qu'en repli — mon correctif portait sur le chemin qui "
            "ne sert pas. Et la cause, dans le bon chemin, était voisine : "
            "<code>AssignChiralTypesFrom3D</code> n'assigne que les centres tétraédriques, "
            "jamais la configuration d'une double liaison.",
            "<b>Le bouton « afficher les valeurs » ne les remettait pas.</b> La clé était "
            "fausse : on relisait <code>result[\"predictions\"]</code>, que rien n'écrit jamais "
            "— le résultat range ses signaux sous <code>preds</code>. La condition était donc "
            "toujours fausse et l'on tombait dans la branche qui EFFACE.",
            "<b>L'onglet Files d'un calcul RMN était vide.</b> Il se remplit depuis le dossier du "
            "résultat, que le calcul ne posait pas : le dossier existait, les fichiers aussi, et "
            "le panneau cherchait dans une chaîne vide.",
            "<b>Le mot « proton » a disparu de l'interface RMN</b>, remplacé par « hydrogène ».",
            "<b>Le tempo de la Sonate au clair de lune était 40 % trop rapide.</b> Un Adagio "
            "sostenuto joué à 85 à la noire n'est plus un adagio, et c'est sans doute ce qui le "
            "rendait méconnaissable.",
        ],
        limits=[
            "JE NE PEUX PAS ÉCOUTER CE QUE CE LOGICIEL PRODUIT. Ce qui est vérifié, parce que "
            "cela se mesure : les hauteurs, les durées, le tempo, l'absence de saturation, le "
            "raccord de la boucle aux deux bouts, l'équilibre entre les voix. Ce qui ne l'est "
            "pas : si cela sonne bien. Ce sont des réductions courtes — la figure d'ouverture et "
            "son squelette harmonique —, pas des transcriptions intégrales.",
            "Le Lacrimosa rendu est l'INTRODUCTION D'ORCHESTRE, pas la ligne de chant. Écrire de "
            "mémoire une ligne vocale que je ne peux pas vérifier, sous le nom d'une œuvre que "
            "beaucoup connaissent par cœur, serait la plus sûre façon de produire du faux et de "
            "le signer Mozart.",
            "L'occultation par sphères couvre jusqu'à 400 atomes ; au-delà, la géométrie des "
            "sphères pèserait plus que la surface qu'elle masque, et l'on repasse aux panneaux. "
            "Une orbitale se regarde sur une molécule, pas sur une protéine entière.",
        ],
    ),
    Release(
        "0.79.0", "2026-12-30",
        "La RMN cesse d'être opaque, un docking rouvert retrouve sa protéine, une double liaison "
        "cis se dessine cis, et cent cinq phrases traduites nulle part",
        added=[
            "<b>Multiplicité des signaux ¹H.</b> Règle du n+1 : un proton voisin de n protons "
            "équivalents donne n+1 raies, dans les proportions du triangle de Pascal. Le CH₃ "
            "d'un éthyle sort en triplet 1:2:1, le CH₂ en quadruplet 1:3:3:1, le CH d'un "
            "isopropyle en septuplet 1:6:15:20:15:6:1. L'hydroxyle reste un singulet : il "
            "échange trop vite pour coupler — et comme l'échange coupe dans LES DEUX SENS, c'est "
            "aussi ce qui fait du CH₂ de l'éthanol un quadruplet et non un quintuplet.",
            "<b>Nombre de protons au-dessus de chaque massif</b>, sous une accolade qui embrasse "
            "toutes ses raies — et non le chiffre seul, qui laisse croire qu'il compte la raie "
            "qu'il surmonte. Les protons magnétiquement équivalents sont comptés ensemble.",
            "<b>Onglet « Informations générales » de la RMN.</b> Les écrans du TMS et la façon "
            "dont la référence a été obtenue, le niveau et le milieu, puis le détail des "
            "conformères : énergie relative, poids de Boltzmann, écart de forme au plus stable "
            "mesuré sur les atomes lourds après recalage. Les conformères ÉCARTÉS y figurent "
            "aussi, poids nul : sans cette ligne, on ne distingue pas « il n'y en avait qu'un » "
            "de « il y en avait cinq et quatre ont été écartés ».",
            "<b>Les géométries de la RMN sont écrites sur le disque</b>, un .xyz par conformère "
            "dans « geometries/ », retenu ou écarté. Elles existaient en mémoire et "
            "disparaissaient avec le processus : l'onglet Files d'un calcul RMN était vide, "
            "alors que la première chose qu'on veut revoir pour juger un écran est la structure "
            "sur laquelle il a été calculé.",
            "<b>Le redocking dit pourquoi l'écart avec hydrogènes manque</b> quand il manque.",
        ],
        fixed=[
            "<b>Un docking rouvert depuis un .lilian perdait sa protéine et toutes ses "
            "interactions.</b> Le fichier de résultat garde des chemins ABSOLUS, justes sur la "
            "machine qui a calculé et faux partout ailleurs — un projet envoyé à quelqu'un, des "
            "fichiers ré-extraits, un dossier déplacé. Les scores et les poses s'affichaient "
            "quand même, puisqu'ils sont dans le fichier ; tout ce qui demandait un FICHIER "
            "échouait en silence. Les chemins sont maintenant ramenés sur le dossier d'où l'on "
            "relit, et une protéine réellement introuvable est nommée dans le journal au lieu de "
            "laisser une vue vide.",
            "<b>Une double liaison cis se dessinait trans en 2D.</b> La mise à plat efface le "
            "conformère et redessine la molécule ; la configuration n'était inscrite nulle part "
            "sur les liaisons — elle n'existait que dans les coordonnées qu'on venait d'effacer "
            "— alors le dessinateur plaçait les substituants comme il place tout le reste, en "
            "zigzag. Le dessin contredisait l'étiquette « (Z) » posée juste à côté.",
            "<b>Cent cinq phrases étaient traduites dans les tables sans que personne n'appelle "
            "jamais le traducteur (9ᵉ famille).</b> Un gabarit rempli par <code>%</code> avant "
            "d'être traduit ne correspond plus à aucune entrée : le texte affiché est différent "
            "à chaque appel. Le piège est que la traduction EXISTAIT — le gabarit, lui, était "
            "bien dans une table — si bien que le contrôle se déclarait satisfait pendant que la "
            "phrase s'affichait en français.",
            "<b>Le texte des exceptions traversait l'interface intact.</b> « aucun ligand "
            "co-cristallisé trouvé pour le redocking » s'affichait tel quel dans un cadre "
            "anglais : le gabarit qui l'accueille était traduit, son contenu non, et la phrase "
            "finissait à moitié dans chaque langue. Les soixante-dix-sept messages levés par le "
            "paquet ont tous une traduction, et un contrôle le vérifie.",
            "<b>Les libellés du diagramme d'interactions restaient en français.</b> Ils "
            "viennent d'un dictionnaire d'un AUTRE module : au point où ils sont dessinés, ce "
            "n'est pas un texte littéral mais <code>LABELS.get(kind)</code>, et aucune règle ne "
            "pouvait les voir.",
            "<b>Dix-sept chaînes avaient deux anglais différents selon la table consultée</b>, "
            "dont deux qui perdaient le symbole Å et une qui laissait des guillemets français "
            "dans une phrase anglaise. Un contrôle lit désormais les tables ENSEMBLE.",
            "<b>L'onglet RMN s'intitulait « Displacements »</b>, qui ne veut rien dire pour un "
            "chimiste : « Déplacements » sert aussi à l'outil de déplacement de la vue 3D, et "
            "une table de traduction ne distingue pas deux sens du même mot. L'onglet s'appelle "
            "maintenant « Déplacements chimiques », donc « Chemical shifts ».",
        ],
        limits=[
            "AUCUNE CONSTANTE DE COUPLAGE N'EST CALCULÉE : un calcul GIAO donne des écrans "
            "magnétiques, pas des J — les obtenir demande les termes de contact de Fermi et un "
            "tout autre calcul. L'écartement des raies emploie donc une valeur nominale de 7 Hz "
            "et n'est pas à l'échelle de l'axe (7 Hz à 400 MHz valent 0,0175 ppm, soit moins "
            "d'un pixel). La FORME du massif est juste, son étalement est indicatif.",
            "La multiplicité est du PREMIER ORDRE. Quand deux protons couplés ont des "
            "déplacements voisins (Δν ≲ 6 J), le massif réel n'est plus un multiplet de Pascal : "
            "les intensités penchent l'une vers l'autre et des raies apparaissent. Ce cas est "
            "signalé d'un « ? » plutôt que dessiné faussement.",
            "Avec plusieurs partenaires inéquivalents, le massif est appelé « multiplet » et "
            "rien de plus : « doublet de quadruplets » suppose deux J différents, donc huit "
            "raies, et « quintuplet » suppose qu'ils sont égaux, donc cinq. Sans les valeurs, "
            "trancher reviendrait à tirer au sort entre deux spectres qui ne se ressemblent pas.",
        ],
    ),
    Release(
        "0.78.0", "2026-12-29",
        "Un plantage au démarrage de la musique, des atomes qui laissaient passer les orbitales, "
        "des fréquences abandonnées en silence, et deux familles de français de plus",
        added=[
            "<b>L'ordre des liaisons suit la réaction.</b> Une C=C qui s'allonge vers 1,54 Å se "
            "redessine simple, une C–N qui se raccourcit vers 1,28 Å se redessine double : c'est "
            "le cœur chimique d'un chemin réactionnel, et on voyait jusqu'ici les liaisons du "
            "point de départ du début à la fin. Seules les liaisons qui ont RÉELLEMENT changé de "
            "longueur sont retouchées — sans quoi un benzène serait redessiné en simples et "
            "doubles alternées dès la première image, un changement que la chimie ne demande pas.",
            "<b>Le redocking dit pourquoi l'écart avec hydrogènes manque.</b> Un tiret muet ne "
            "distingue pas deux situations opposées : le ligand du cristal n'a pas d'hydrogènes — "
            "la diffraction ne les voit pas, c'est le cas courant — ou les deux molécules ne sont "
            "pas protonées pareil. Dans le premier cas la valeur est maintenant donnée, avec "
            "l'avertissement qu'elle contient le placement des hydrogènes POSÉS par le calcul et "
            "non observés ; dans le second, la raison s'affiche à la place du tiret.",
        ],
        fixed=[
            "<b>La musique plantait à la première mise en marche.</b> Le nombre de tours de "
            "boucle attendait un entier et recevait un membre d'énumération. Mes essais "
            "éprouvaient le réglage, le choix du fichier et la synthèse — tout ce qui entoure "
            "cette ligne — sans jamais l'exécuter ; le contrôle porte désormais sur la "
            "préparation du son elle-même.",
            "<b>Les atomes ne cachaient pas les orbitales en rendu logiciel.</b> Le chemin de la "
            "carte graphique recevait bien les atomes comme occulteurs ; celui du processeur ne "
            "les a jamais reçus — et c'est celui qu'emploie une machine sans carte dédiée. Un "
            "commentaire affirmait pourtant le contraire, ce qui a sans doute découragé d'aller "
            "y voir.",
            "<b>Optimisation + fréquences + ESP ne lançait pas les fréquences.</b> La règle qui "
            "ramène les cases cochées à une tâche examinait « ESP » avant « fréquences » : on "
            "attendait un spectre qui n'était jamais calculé, sans le moindre message. L'ordre "
            "des tests décidait silencieusement de ce qu'on obtenait.",
            "<b>Le pincement était inversé.</b> Il passait par le réglage d'inversion du "
            "défilement, dont le sens est affaire de goût. Écarter les doigts agrandit, partout : "
            "ce geste ne suit plus aucun réglage.",
            "<b>La règle ne mesurait rien après un scan à deux couples.</b> Deux défauts "
            "s'additionnaient : la série active restait la rouge, et l'affichage ne lisait que la "
            "bleue. Chacun pris seul laissait croire l'autre impossible.",
            "<b>Deux tables de traduction donnaient deux anglais différents pour dix-sept "
            "chaînes.</b> Laquelle l'emporte dépendait de l'ordre de consultation, c'est-à-dire "
            "de rien ; deux d'entre elles perdaient au passage le symbole Å, une autre laissait "
            "des guillemets français dans une phrase anglaise. Chaque table, prise seule, était "
            "juste — elles ne sont plus lues séparément.",
            "<b>Une f-string n'est pas une chaîne (8ᵉ famille).</b> "
            "<code>f\"{m.formula()} · {len(m.atoms)} atomes\"</code> ne contient, pour "
            "l'analyseur, que des morceaux : « · » et « atomes ». Aucun n'est un texte entier, "
            "donc aucun traducteur ne le cherche et aucune règle ne le relevait : la vue 3D "
            "affichait « 6 atomes » sous une fenêtre anglaise. C'est un APERÇU d'interface qui "
            "l'a montré, pas le contrôle — lequel se déclarait satisfait. Quinze textes de cette "
            "forme ont été repris (vue 3D, docking, sessions, criblage, lecture XYZ, journaux de "
            "PySCF et de la dynamique), et la règle recolle désormais les morceaux avant de "
            "juger. Elle a fallu l'armer d'une liste de mots français SANS accent — un accent "
            "trahit le français tout seul, « atomes » non — choisis pour ne pas exister en "
            "anglais : « image », « pose » et « session » en sont absents, malgré l'envie.",
            "<b>Un bouton raccourci se rendait introuvable (7ᵉ famille).</b> Il n'affiche pas son "
            "libellé mais sa version élidée, « Affiner autour du m… », qui ne figure dans aucune "
            "table : la recherche échouait et il restait en français alors que sa traduction "
            "existait à quelques lignes de là. Il traduit désormais avant de raccourcir.",
            "<b>Un libellé qui sert aussi de nom d'état était muet au contrôle.</b> « tout » est "
            "comparé ailleurs comme mode de carte, ce qui le faisait exclure partout — y compris "
            "là où c'est le libellé d'un bouton du criblage, précisément celui qui a été signalé. "
            "Un nom d'état se compare ; il ne se range pas dans une table d'affichage.",
            "<b>La corbeille de session était sous le pouce.</b> À trois pixels du crayon, sur une "
            "ligne qu'on clique pour changer de session : un doigt qui ripe effaçait une session "
            "entière. Elle passe au clic droit, avec confirmation nommant ce qui sera perdu.",
            "<b>« Un seul graphe » restait proposé sur un graphe à une seule série.</b> La case "
            "était masquée à la configuration, jamais sur l'écran de résultat.",
            "<b>Les liaisons se figeaient dès qu'on poussait le curseur à la main</b>, et "
            "s'arrêter sur une image pour la regarder de près remettait celles du départ.",
        ],
        limits=[
            "La suite comporte désormais un garde-fou de langue (tests/conftest.py) : charger "
            "l'outil de détection dans le processus passe l'interface en anglais pour comparer "
            "chaque texte à sa traduction, et un outil n'a aucune raison de la remettre. Un "
            "contrôle du criblage attendait « Masse molaire » et lisait « Molecular weight » — "
            "il passait seul et échouait en suite, ce qui fait douter du code plutôt que du "
            "voisinage.",
            "La règle qui exige l'enrobage des textes DESSINÉS (6ᵉ famille) ne sait pas lire un "
            "texte construit dans une variable puis peint : elle vérifie l'appel, pas la "
            "provenance de la chaîne. Les 28 sites existants ont été repris à la main.",
        ],
    ),
    Release(
        "0.77.0", "2026-12-29",
        "Musique d'ambiance synthétisée par Lilian, et le logiciel dit pourquoi une carte "
        "graphique n'est pas utilisée",
        added=[
            "<b>Une musique d'ambiance facultative, à l'arrêt par défaut.</b> Menu Réglages → "
            "Musique d'ambiance : une case, un volume, et c'est tout. Un logiciel qui se met à "
            "jouer tout seul au premier lancement, dans un bureau ou une bibliothèque, ne fait "
            "pas une bonne surprise ; rien n'est même calculé tant que personne ne l'a demandé.",
            "<b>Aucun enregistrement n'est redistribué.</b> La sonate op. 27 nº 2 date de 1801 et "
            "l'œuvre est libre, mais une INTERPRÉTATION porte des droits propres — ceux de "
            "l'interprète et du producteur — qui durent des décennies. Lilian ne joint donc aucun "
            "fichier son : elle synthétise la figure d'ouverture à partir des notes, à la "
            "première écoute, dans le dossier de l'utilisateur. Le paquet ne grossit pas d'un "
            "octet et reste libre de redistribution. Qui veut une vraie interprétation désigne "
            "son propre fichier : Lilian le lit là où il est, sans le copier.",
        ],
        fixed=[
            "<b>« Plateforme graphique non disponible » ne disait pas laquelle des deux causes "
            "s'applique.</b> Ou bien le greffon CUDA n'est pas livré — et alors aucune carte "
            "graphique n'y changera jamais rien — ou bien il est là et c'est la machine qui n'a "
            "pas le matériel, auquel cas la même version marchera telle quelle ailleurs. Les deux "
            "explications sont opposées et le lecteur n'avait aucun moyen de les départager, "
            "alors que la différence décide d'un achat. Le greffon étant un FICHIER, le logiciel "
            "peut regarder s'il est là : il le fait, et le dit.",
        ],
    ),
    Release(
        "0.76.2", "2026-12-29",
        "Le détecteur de français ne s'arrête plus au dossier de l'interface : 261 textes de plus",
        fixed=[
            "<b>Deux cent soixante et un textes français s'affichaient encore dans "
            "l'interface anglaise.</b> Le détecteur ne regardait que <code>lilian/ui</code> — un "
            "découpage arbitraire, car un nom de fragment vit dans <code>chem/library.py</code>, "
            "une explication d'erreur dans <code>qm/tasks.py</code>, une description de pKa dans "
            "<code>chem/pka.py</code>. Cent quatorze acides aminés, lipides, sucres et "
            "médicaments restaient ainsi en français dans un menu anglais pendant que l'outil "
            "annonçait zéro. Ce qui décide qu'un texte doit être traduit, c'est qu'il s'affiche, "
            "pas l'endroit où il est écrit.",
            "<b>Les messages des moteurs échappaient entièrement au contrôle.</b> Un moteur "
            "tourne dans un interpréteur à part : son code est écrit dans une CHAÎNE du module, "
            "qu'une analyse de code voit comme un bloc opaque. Les lignes qu'il adresse à "
            "l'utilisateur — « xtb n'a pas produit de gradient », « le fichier gradient ne porte "
            "pas d'énergie », le diagnostic complet d'une dynamique qui diverge — arrivaient dans "
            "le journal en français. Ces chaînes sont maintenant ouvertes et inspectées comme le "
            "reste.",
            "<b>Un accent ne fait plus de l'anglais du français.</b> Un paragraphe de méthode "
            "parfaitement anglais était signalé parce qu'il contenait « ångström » ; « Löwdin » "
            "et « Poincaré–Hopf » l'étaient parce qu'ils portent un accent. Des mots anglais sans "
            "aucun mot français tranchent désormais la question, et les noms propres savants sont "
            "reconnus comme tels.",
        ],
    ),
    Release(
        "0.76.1", "2026-12-29",
        "Le bouton du rapport ouvre la page qui porte les courbes, et un chemin de réaction "
        "apporte sa molécule",
        fixed=[
            "<b>Deux pages de rapport étaient écrites pour la même simulation, et le bouton "
            "retenait la mauvaise.</b> L'étape d'analyse déposait <code>md_report.html</code> "
            "avec le rapport cumulé de toutes les étapes — donc les courbes — puis la fin du "
            "calcul écrivait <code>rapport.html</code> avec le seul résultat de la dernière "
            "étape, donc sans elles. Le constructeur est pourtant le même : les deux pages ne "
            "différaient que par ce qu'on leur donnait à montrer. On ouvrait la page vide en "
            "croyant ouvrir le rapport. Il n'y a plus qu'un fichier, et une page déjà écrite par "
            "l'analyse n'est jamais réécrite avec des données plus pauvres.",
            "<b>Un chemin de réaction s'affichait sans molécule et sans animation.</b> Une image "
            "dont le nombre d'atomes ne correspond pas à la molécule en place est écartée sans un "
            "mot — et une bande élastique part de structures dessinées dans SON éditeur, si bien "
            "que l'écran principal pouvait être vide ou montrer tout autre chose. Le chemin "
            "transporte désormais ses éléments, et la vue adopte sa molécule quand ce n'est pas "
            "déjà la sienne. Une molécule qui correspond déjà n'est pas touchée : elle porte des "
            "liaisons et des charges qu'un rebâtissage depuis de simples coordonnées perdrait.",
        ],
    ),
    Release(
        "0.76.0", "2026-12-28",
        "Le ligand ne saute plus de boîte, le français ne passe plus par les tuples, "
        "la bande élastique rend son résultat",
        fixed=[
            "<b>L'écart du ligand lisait un changement d'image périodique comme un "
            "déplacement.</b> Le rapporteur de trajectoire replie chaque molécule dans la boîte "
            "pour elle-même ; un ligand, molécule séparée, saute donc d'un vecteur de boîte dès "
            "qu'il franchit une face — plusieurs nanomètres — sans avoir bougé d'un dixième "
            "d'ångström par rapport au site. Le rapport se contredisait alors lui-même : un écart "
            "énorme et des contacts parfaitement stables. Le ligand est maintenant ramené dans "
            "l'image de la protéine avant toute mesure, et le rapport dit sur combien d'images il "
            "a fallu le faire.",
            "<b>Le recollage périodique traitait la boîte comme un pavé droit.</b> La boîte par "
            "défaut est un dodécaèdre rhombique : ses vecteurs ne sont pas alignés sur les axes, "
            "et arrondir composante par composante sur les seules longueurs retranchait une "
            "quantité qui ne correspond à aucune image périodique — une erreur silencieuse à la "
            "place d'une erreur franche. Le calcul passe désormais par les coordonnées "
            "fractionnaires, valables pour n'importe quelle maille.",
            "<b>Les distances périodiques étaient mesurées sur des coordonnées tournées.</b> "
            "Superposer fait tourner les coordonnées ; les vecteurs de boîte, eux, ne tournent "
            "pas. Contacts et liaisons hydrogène appliquaient donc la convention d'image minimale "
            "dans un repère qui n'était plus celui de la boîte.",
            "<b>Deux boutons du criblage restaient en français.</b> « tout » et « rien » vivaient "
            "dans un tuple, et c'est une variable qui arrivait au constructeur : aucune "
            "inspection d'appel ne pouvait les voir. C'était la cinquième et dernière voie de "
            "fuite. Le détecteur regarde maintenant ce qu'une chaîne EST et non comment elle "
            "voyage ; il a relevé 81 autres textes, tous traduits.",
            "<b>Tout un journal restait en français.</b> Le traducteur parcourt les widgets quand "
            "ils s'affichent : une ligne de journal n'en est pas un, et aucun balayage ne "
            "repassait dessus — alors que sa traduction existait, mot pour mot, dans les tables. "
            "Les journaux passent maintenant tous par un même point de traduction.",
            "<b>La fin d'une bande élastique laissait l'écran en 3D plein cadre et vide.</b> La "
            "disposition de lecture renonçait quand le volet de résultat était masqué — "
            "exactement le cas quand l'éditeur de la bande vient d'occuper tout l'écran. Il "
            "fallait aller rouvrir le résultat à la main pour voir le graphe qui venait d'être "
            "calculé.",
            "<b>Rouvrir une dynamique montrait une page de courbes vide.</b> Les séries ne sont "
            "reconstruites que par le chemin de fin de calcul, et une relecture n'y passe pas : "
            "on tombait sur un graphique blanc et l'on concluait que le calcul était perdu, alors "
            "que la page HTML du rapport était intacte sur le disque. Un double-clic rouvre "
            "maintenant le rapport final et la conduite pas à pas.",
        ],
        changed=[
            "<b>Le rapport de dynamique se rouvre.</b> Le chemin de la page ne vivait qu'en "
            "mémoire : fermée, elle devenait introuvable. Un bouton « Rapport final » la retrouve "
            "dans le dossier de travail.",
            "<b>L'avancement d'une bande élastique s'affiche au-dessus de la console.</b> Une "
            "bande de cinquante images écrit plusieurs centaines de lignes d'avancement : versées "
            "dans la console, elles poussaient hors de vue la seule ligne qui dit pourquoi un "
            "calcul s'est arrêté.",
            "<b>Un scan à deux couples lance xtb une fois par image au lieu de deux, quand c'est "
            "démontrable.</b> L'énergie d'une optimisation sous contrainte contient le ressort ; "
            "on la reprenait donc par un point simple à chaque image, ce qui double le nombre de "
            "lancements — et c'est ce nombre, non la chimie, qui fait la durée d'un scan sur une "
            "petite molécule. Les premières images, puis une sur dix, sont maintenant calculées "
            "des DEUX façons et comparées : tant que les valeurs coïncident et que la contrainte "
            "est exactement tenue, le point simple est évité. Au premier désaccord, il revient "
            "pour tout le reste du scan, et le journal le dit.",
            "<b>L'abscisse d'un chemin de réaction n'est plus annoncée comme une distance.</b> "
            "Dans un scan, « 1,20 → 2,60 Å » est la liaison qu'on étire ; dans une bande "
            "élastique, toute la géométrie change et l'abscisse est le chemin PARCOURU depuis le "
            "réactif. Le même mot pour deux choses faisait chercher quelle liaison mesure 6,7 Å.",
            "<b>Une barrière semi-empirique haute est située.</b> Un nombre affiché en gras, en "
            "kJ/mol, avec une décimale, a toutes les apparences d'une mesure. Au-delà de "
            "150 kJ/mol, Lilian rappelle que GFN2 n'est pas paramétré pour les états de "
            "transition, et qu'une barrière très haute peut aussi dire que les deux bouts ne sont "
            "pas reliés par une étape élémentaire.",
            "<b>Le nom du ligand n'occupe plus une vignette du rapport.</b> Il est connu de qui a "
            "préparé le système et occupait la première place devant les chiffres. Dire qu'aucun "
            "ligand n'a été trouvé, en revanche, explique trois sections absentes : cela reste.",
        ],
    ),
    Release(
        "0.75.2", "2026-12-28",
        "Les trois axes du schéma de diversité sont portés par les arêtes du cube",
        changed=[
            "<b>Le repère n'est plus posé à côté du cube : il EST le cube.</b> Chaque flèche "
            "surligne une arête, et les trois partent du coin le plus proche du lecteur, en bas à "
            "droite. Un repère séparé donnait bien les trois directions, mais laissait au lecteur "
            "le soin de les reporter sur le dessin — il devait vérifier lui-même que la flèche "
            "« MW » était parallèle à l'arête qu'il regardait. Porté par les arêtes, il ne peut "
            "plus désigner autre chose que ce qui est dessiné, et l'on voit du même coup que le "
            "découpage se fait le long de ces trois directions-là et pas d'autres.",
            "<b>Chaque flèche ne mesure qu'une case.</b> Repassée sur toute la longueur de son "
            "arête, elle devenait le trait le plus lourd du dessin : on voyait trois barres avant "
            "de voir le cube, et les points se lisaient par-dessus un cadre criard. Une flèche "
            "d'une case donne la direction et le sens aussi bien — et elle dit en plus ce qu'est "
            "une case, puisqu'elle en mesure exactement une.",
            "<b>Le cube est retourné : MW croît vers la gauche.</b> Ce n'est pas un détail de "
            "présentation mais la condition du reste : pour que le coin (0, 0, 0) — le zéro des "
            "trois grandeurs — tombe en bas à droite, la masse molaire doit croître vers la "
            "gauche. Le laisser croître vers la droite aurait placé l'origine des flèches sur un "
            "coin où deux grandeurs sur trois DÉCROISSENT, c'est-à-dire un repère faux.",
            "<b>La face latérale vue et le sommet caché ont changé de côté avec le "
            "retournement.</b> Sans cela, la face qu'on a sous les yeux aurait été tracée en "
            "pointillé — comme si on la regardait à travers le cube — et les tirets auraient "
            "désigné un sommet situé devant.",
        ],
    ),
    Release(
        "0.75.1", "2026-12-28",
        "Le schéma du tri par diversité montre l'intérieur du cube, et porte un vrai repère",
        fixed=[
            "<b>Le cube du tri par diversité ne montrait que ses faces visibles.</b> On y lisait "
            "seize carrés et l'on pouvait croire à un découpage en deux dimensions, alors que les "
            "cases sont des volumes et qu'une molécule peut tomber au milieu du cube, loin de "
            "toute face. Les plans intérieurs et les arêtes cachées sont maintenant tracés en "
            "pointillé, selon la convention du dessin technique.",
            "<b>Les grandeurs étaient simplement posées le long des arêtes.</b> Un nom le long "
            "d'une arête dit quelle grandeur y varie, mais pas dans quel sens, ni que les trois "
            "sont indépendantes. Un repère à trois flèches, au coin avant bas-droit, le dit d'un "
            "coup — et ses directions sont celles du cube, projetées et non devinées.",
            "<b>L'explication d'une brique ne pouvait pas défiler.</b> Le texte et son schéma "
            "étaient posés hors de la zone défilante de la fenêtre de réglages : ils gardaient "
            "leur hauteur quoi qu'il arrive, si bien que sur un écran modeste la fin de "
            "l'explication était coupée sans aucun moyen de l'atteindre, et que les réglages se "
            "retrouvaient écrasés dans ce qui restait.",
            "<b>Le cube sortait du cadre par le haut.</b> Sa taille était calculée comme s'il "
            "occupait un carré, alors que la fuyante ajoute de la hauteur et de la largeur : "
            "l'arête supérieure arrière se retrouvait au-dessus du dessin, coupée net. La place du "
            "repère et de la légende est désormais prise d'abord, et le cube occupe le reste.",
        ],
    ),
    Release(
        "0.75.0", "2026-12-28",
        "La cause des traductions qui revenaient, le rapport MD qui ressortait l'analyse d'une "
        "version antérieure, et la bande élastique qui finissait sans rien montrer",
        fixed=[
            "<b>Pourquoi le français revenait à chaque version.</b> Le détecteur qui mesure les "
            "textes non traduits ne regardait que les <i>setters</i> — setText, setToolTip. Or la "
            "moitié des textes d'une interface Qt n'est jamais passée à un setter : elle est "
            "donnée au CONSTRUCTEUR du widget. Ces chaînes-là n'ont donc jamais été signalées, et "
            "l'on corrigeait consciencieusement ce que la mesure montrait pendant qu'une page "
            "entière restait invisible. Le détecteur voit maintenant les constructeurs, et "
            "reconnaît aussi un texte français à ses guillemets ou à un seul accent, sans liste de "
            "mots. Vingt-sept textes ont été trouvés et traduits.",
            "<b>Un libellé traduit glissé dans une phrase traduite restait français.</b> Le titre "
            "de la fenêtre de réglages d'une brique était assemblé AVANT traduction, et les "
            "libellés des grandeurs étaient collés à leur unité avant d'être cherchés dans la "
            "table. « Tri par diversité physico-chimique », « log S estimé (ESOL) » : la table les "
            "contenait, la chaîne assemblée n'y était pas.",
            "<b>Le rapport de dynamique ressortait l'analyse d'un passage antérieur.</b> L'analyse "
            "de trajectoire ne tourne que dans l'étape « production » ou « analyse ». Relancer le "
            "seul MM-GBSA ressert donc celle du premier passage, telle quelle et sans rien dire : "
            "produite par une version antérieure, elle affiche des résultats corrigés depuis, et "
            "l'on croit de bonne foi que la correction n'a rien changé. L'analyse porte maintenant "
            "la version qui l'a produite, et elle est refaite quand cette version n'est pas celle "
            "du jour.",
            "<b>Un échec d'analyse partait en silence.</b> Une seule ligne fautive suffisait à "
            "faire disparaître l'écart du ligand, les contacts ET les liaisons hydrogène d'un "
            "coup, en ne laissant qu'une chaîne dans un champ que personne ne regarde. L'échec "
            "s'écrit désormais dans le journal, avec sa trace.",
            "<b>La bande élastique finissait sans rien montrer.</b> Son éditeur occupe tout "
            "l'écran : le graphe s'ouvrait DERRIÈRE lui. La fenêtre se referme maintenant quand le "
            "chemin est obtenu, après l'avoir dit dans son propre journal.",
            "<b>Les accents du journal étaient perdus dans la console.</b> La sortie d'un "
            "programme Windows sans console prend l'encodage de la machine, pas UTF-8 : "
            "« gradients calculés » y devenait « gradients calcul?s ». Ce n'est pas qu'une "
            "question d'allure — la traduction anglaise retrouve un message à son gabarit "
            "français, et un gabarit dont une lettre a été remplacée ne correspond plus à rien.",
            "<b>Les journaux reprenaient la main sur le lecteur.</b> La vue était ramenée en bas à "
            "chaque ligne : remonter pour relire pendant qu'un calcul tourne était impossible, le "
            "geste étant annulé par la ligne suivante. On ne descend plus que si le lecteur était "
            "déjà en bas.",
        ],
        added=[
            "<b>La bande élastique dit où elle en est</b> : part du travail faite et temps restant "
            "au plus — une bande s'arrête dès qu'elle a convergé, le temps annoncé est donc celui "
            "du pire cas, et c'est dit. À la fin, la première image s'affiche et un bouton mène "
            "directement au sommet du chemin, la géométrie du col.",
            "<b>Le tri par diversité se règle en largeur de case</b> — 50 g/mol, 0,5 unité de "
            "logP, 10 Å² — et non plus en liste de bornes. Une largeur se dit en une fois et "
            "découpe n'importe quelle chimiothèque de la même façon, là où des bornes posées sur "
            "des fragments n'ont plus de sens sur des composés entiers. Un schéma montre le cube "
            "découpé en seize petits cubes, les molécules gardées et celles qu'une case pleine "
            "écarte.",
            "<b>Chaque grandeur ADMET explique comment elle est obtenue</b>, par un « ? » à côté "
            "d'elle. « Franchit probablement la barrière hémato-encéphalique » n'est pas une "
            "prédiction : c'est un seuil sur quatre descripteurs, et l'explication dit lesquels, "
            "d'où ils viennent, et ce qu'ils ne voient pas — l'efflux par la P-glycoprotéine, "
            "notamment.",
            "<b>Le scan propose GFN2-xTB</b>, et les cinq briques de criblage sont éprouvées sur "
            "un lot volontairement difficile : sel, zwitterion, macrocycle, atome isolé, SMILES "
            "illisible, ligne vide.",
        ],
    ),
    Release(
        "0.74.0", "2026-12-28",
        "Cinq briques de criblage, un bouton qui dit combien il reste, et le refus muet qui faisait "
        "passer les boutons pour cassés",
        fixed=[
            "<b>Un bouton « Lancer » ne faisait rien, en silence, dès qu'un calcul tournait.</b> "
            "Tous les lancements du logiciel passent par le même garde : « si un fil tourne, ne "
            "rien faire ». Il ne disait rien, n'écrivait rien, et rien ne le distinguait d'un "
            "bouton cassé — y compris quand le fil en question était resté debout après l'échec "
            "du calcul précédent. C'est ce qui a été signalé pour la bande élastique : un "
            "rectangle vert sur lequel on clique sans effet. Le refus nomme désormais le calcul "
            "qui occupe la place, et propose de l'arrêter.",
            "<b>Le ligand de l'analyse MD était re-cherché par son nom de résidu</b> après avoir "
            "été identifié. On repartait donc de l'indice le moins sûr : plusieurs molécules "
            "portant ce nom revenaient toutes, et un nom contenant un chiffre ou un signe faisait "
            "tomber la requête à côté. Les atomes trouvés sont maintenant filtrés directement.",
            "<b>Le scan proposait B3LYP-D3 par défaut.</b> C'est le bon choix pour un point, et le "
            "mauvais pour un scan : une grille de 30 × 12 fait 360 optimisations complètes. "
            "L'ouverture des réglages propose GFN2-xTB — une fois par session, et jamais "
            "par-dessus un choix fait à la main.",
            "<b>Le « Materials and Methods » ne distinguait pas les calculs.</b> Trois calculs "
            "quantiques donnaient trois paragraphes ouvrant tous sur le même titre. Ils sont "
            "numérotés quand il y en a plusieurs du même type, et seulement alors.",
            "<b>La fenêtre de la bande élastique était bridée à 1400 × 900</b> et n'avait aucun "
            "journal : un calcul lancé depuis elle ne donnait plus signe de vie, puisqu'elle "
            "masque la fenêtre principale. Elle prend maintenant tout l'écran utile et porte sa "
            "propre zone de messages.",
        ],
        added=[
            "<b>Protonation et tautomère au pH.</b> Met chaque molécule sous la forme qu'elle a "
            "vraiment au pH choisi — acides déprotonés, bases protonées, tautomère canonique — et "
            "c'est cette forme qui est ensuite dockée. Docker la forme neutre d'un acide "
            "carboxylique qui est un carboxylate à pH 7,4, c'est se tromper de molécule. Les pKa "
            "sont tabulés par famille, et une molécule trop près de son pKa est signalée plutôt "
            "que tranchée.",
            "<b>ADMET par descripteurs et règles publiées</b> : Lipinski, Veber, Ghose, Egan, "
            "Muegge, règle de trois, « lead-likeness », QED, solubilité ESOL de Delaney, logD au "
            "pH, et les alertes BRENK, NIH et PAINS. Ce ne sont pas des prédictions de modèle "
            "appris, et c'est délibéré : une règle dit pourquoi elle écarte, et elle est citable.",
            "<b>Similarité de Tanimoto</b> à une ou plusieurs références, par empreinte de Morgan. "
            "Sert dans les deux sens : garder ce qui ressemble à un actif connu, ou écarter les "
            "analogues trop proches de ce qu'on a déjà.",
            "<b>Tri par diversité physico-chimique.</b> L'espace (masse molaire, logP, TPSA) est "
            "découpé en cases et l'on ne garde qu'un petit nombre de molécules par case. Garder "
            "« les mille meilleures » d'un criblage donne mille analogues du même squelette ; le "
            "score récompense une famille, et la liste n'explore rien. Bornes fixes et réglables, "
            "choix dans la case par note ou par tirage à graine fixe.",
            "<b>Filtre pharmacophorique en trois dimensions.</b> On exige des caractéristiques — "
            "aromatique, donneur, accepteur, hydrophobe, chargé — et des distances entre elles. "
            "Les contraintes sont vérifiées sur un MÊME conformère : une molécule ne peut pas "
            "adopter deux formes à la fois.",
            "<b>« Combien en reste-t-il ? »</b> Un criblage se règle à l'aveugle : on empile des "
            "conditions sans savoir si la première en a déjà écarté quatre-vingt-dix-neuf pour "
            "cent, et l'on s'en aperçoit après le docking, devant une liste vide. Le bouton fait "
            "tourner la chaîne jusqu'à la brique courante sur un échantillon, donne le compte "
            "étape par étape, et affiche les repères de la chimiothèque — minimum, quartiles, "
            "maximum — pour savoir où poser les bornes.",
        ],
    ),
    Release(
        "0.73.0", "2026-12-28",
        "Le ligand du rapport MD, la mémoire promise à PySCF, les cœurs, et un panneau de scan qui "
        "tient dans son volet",
        fixed=[
            "<b>Le rapport de dynamique prenait la protéine pour le ligand.</b> Le ligand était "
            "choisi comme « le plus gros résidu non protéique » — une règle qui suppose que la "
            "protéine a été reconnue et mise de côté. Quand elle ne l'est pas (résidus non "
            "standard, complexe assemblé à la main, fichier sans gabarit connu), le plus gros "
            "candidat EST la protéine : le rapport mesurait son écart par rapport à elle-même et "
            "annonçait une distance de contact de 1,6 Å, la longueur d'une liaison covalente, "
            "parce que les deux groupes comparés étaient le même objet. Le ligand est maintenant "
            "reconnu à ce qui le définit : une molécule qui ne partage aucune liaison avec le "
            "récepteur.",
            "<b>Trois sections du rapport MD disparaissaient en silence.</b> L'écart du ligand, "
            "les contacts et les liaisons hydrogène dépendaient tous d'une sélection « protéine et "
            "squelette » : vide, ils tombaient ensemble. Or les contacts et les liaisons hydrogène "
            "sont des distances mesurées image par image et n'ont aucun besoin de superposition. "
            "Ils sont calculés dans tous les cas ; la superposition se rabat sur les atomes lourds "
            "puis sur tout ce qui n'est ni le ligand ni le solvant, et le rapport dit sur quoi "
            "elle a porté. Faute de ligand, il le dit aussi, au lieu d'omettre.",
            "<b>Les liaisons hydrogène ne retenaient qu'un résidu nommé « LIG ».</b> Tout le "
            "travail de reconnaissance du ligand ne servait à rien à cet endroit : pour un ligand "
            "nommé autrement — le cas général — la liste sortait vide, sans erreur.",
            "<b>Le garde-fou mémoire de PySCF ne limitait rien sous Windows.</b> Il mesurait la "
            "mémoire libre par psutil, absent de la build, puis par un appel système qui n'existe "
            "pas sous Windows : faute de mesure, il rendait la totalité demandée. PySCF se croyait "
            "donc autorisé à quatre gigaoctets et tentait l'allocation d'un seul bloc qui échoue, "
            "après des minutes de calcul perdues. La mémoire est désormais mesurée par l'appel "
            "natif de Windows, psutil part avec l'exécutable, et sans mesure la promesse reste "
            "modeste.",
            "<b>Une allocation refusée ne coûte plus tout le calcul</b> : le moteur reprend une "
            "fois de lui-même avec la moitié de la mémoire promise, et le dit. Le message d'échec "
            "ne parle plus d'« intégrales sur grille » — ce n'en sont pas — et n'annonce plus une "
            "correction qui n'opérait pas sur la plateforme visée.",
            "<b>Les scans n'utilisaient que la moitié du processeur.</b> Le nombre de fils proposé "
            "au premier lancement valait la moitié des cœurs LOGIQUES. Cette règle vise en réalité "
            "les cœurs physiques, et les deux coïncident sur une machine à hyperthreading — mais "
            "sur une machine qui n'en a pas, elle laissait la moitié du processeur inutilisée.",
            "<b>Pourquoi un scan xtb de vingt images paraît lent.</b> Chaque image fait deux "
            "appels au moteur : l'optimisation sous contrainte, puis un point simple sans "
            "contrainte qui donne l'énergie de la molécule et non celle du dispositif qui la "
            "maintient. Sur une molécule de cinq atomes, c'est le lancement du processus qui pèse, "
            "pas le calcul — d'où une dizaine de secondes pour un travail en soi minuscule. Le "
            "second appel reste : l'éviter supposerait que le ressort soit le seul terme ajouté "
            "par le moteur, et la fausseté de cette hypothèse redonnerait un profil faux en "
            "silence. Le vrai levier était ailleurs : les cœurs, ci-dessus.",
            "<b>Le bouton de la bande élastique paraissait cassé.</b> Grisé quand quelque chose "
            "manquait, il ne répondait pas au clic, et le motif s'écrivait en onze pixels ailleurs "
            "dans la page : on ne pouvait pas distinguer un refus d'une panne. Il reste cliquable "
            "et répond sur place.",
            "<b>Le panneau de scan était plus large que son volet.</b> Un bouton refuse de "
            "descendre sous la largeur de son libellé : trois côte à côte imposaient leur taille à "
            "tout le panneau, et le troisième mode sortait de l'écran. Les libellés se raccourcissent "
            "maintenant quand la place manque — l'infobulle garde le texte entier — et reviennent "
            "dès qu'elle revient.",
            "<b>Les noms des deux couples et l'axe des énergies restaient en français</b> dans le "
            "résultat d'un scan 2D : des textes peints, rangés dans une donnée avant d'être tracés, "
            "que le parcours des widgets ne voyait pas.",
        ],
        added=[
            "<b>Fin de scan : la 3D seule, et moitié-moitié avec le résultat.</b> Un scan se lit en "
            "regardant le profil et la géométrie ensemble ; l'éditeur 2D n'a plus rien à montrer. "
            "Rien n'est verrouillé : les boutons de mode et la poignée du volet restent libres.",
            "<b>Le pincement du pavé tactile grossit le graphe</b>, et le zoom suit l'amplitude du "
            "geste au lieu d'un facteur fixe : un cran de molette grossit d'environ 9 % au lieu de "
            "25 %, de sorte qu'on peut s'arrêter où l'on veut.",
        ],
    ),
    Release(
        "0.72.1", "2026-12-28",
        "Le graphe fusionné dit enfin ce qu'il montre : couleur par série, numéros d'images, et "
        "mention du grossissement",
        fixed=[
            "<b>La courbe fusionnée était tracée d'une seule couleur.</b> Celle-ci venait du rang "
            "du panneau, et il n'y en a qu'un une fois les deux séries mises bout à bout : toute "
            "la courbe prenait la couleur de la première, bleue de bout en bout, pendant que les "
            "points changeaient à la jonction. On lisait une courbe bleue semée de points rouges "
            "sous une bande rouge — trois signaux qui se contredisent, alors que c'est justement "
            "à la couleur de la courbe qu'on demande de marquer le changement de liaison depuis "
            "qu'il n'y a plus de trait vertical. Elle suit désormais la série.",
            "<b>L'axe des rangs n'avait aucune graduation.</b> La bande disait quelle liaison "
            "varie, jamais où l'on se trouve dans la série : une vue grossie ne se rattachait à "
            "rien. Les numéros d'images sont maintenant portés sous l'axe, et suivent le "
            "grossissement.",
            "<b>Un projet pouvait gonfler sans limite.</b> Les fichiers d'un calcul sont rangés "
            "dans le .lilian pour qu'il puisse partir seul, et leur taille était plafonnée — mais "
            "fichier par fichier seulement. Un dossier de résultats contenant des milliers de "
            "petits fichiers passait donc en entier, et comme l'archivage suit chaque calcul, le "
            "projet se recopiait de plus en plus lourd à chaque fois. Un plafond porte désormais "
            "sur l'archive entière et sur le nombre de fichiers. Rien n'est refusé : ce qui "
            "dépasse est inscrit avec son nom et sa taille, l'ouverture le signale, et les "
            "fichiers restent dans le dossier de travail de la machine qui a fait le calcul.",
            "<b>Une vue grossie ne se présentait pas comme telle</b> : échelle d'énergie changée, "
            "une seule série visible, rien pour dire que c'était un détail de la figure "
            "précédente — on la prenait pour un autre calcul. Elle annonce désormais les images "
            "qu'elle couvre, le grossissement, et comment tout revoir.",
        ],
    ),
    Release(
        "0.72.0", "2026-12-28",
        "Le graphe de scan fusionné garde des proportions lisibles, se grossit à la molette, et "
        "marque la jonction par la seule couleur",
        added=[
            "<b>Grossissement du graphe fusionné à la molette</b>, centré sous le curseur, avec "
            "retour à la vue entière d'un double-clic. L'échelle d'énergie suit la fenêtre "
            "affichée : garder l'échelle entière aurait laissé une région plate de quelques "
            "kJ/mol écrasée dans un dixième de la hauteur, et l'on aurait rapproché l'axe des "
            "rangs pour ne rien voir de plus.",
        ],
        changed=[
            "<b>La largeur du graphe fusionné est bornée par sa hauteur.</b> Prenant toute la "
            "place disponible, il s'étalait sur plus de deux mille pixels pour trois cents de "
            "haut : les pentes s'aplatissaient, un sommet devenait un plateau, et le profil "
            "cessait de se lire d'un coup d'œil — ce qui était pourtant la raison de fusionner "
            "les deux séries. Il garde désormais des proportions voisines d'une figure d'article "
            "et se centre dans l'espace restant, graduations d'énergie contre son axe.",
            "<b>Plus de trait vertical à la jonction des deux séries.</b> Le changement de "
            "liaison est déjà porté deux fois, par la couleur de la courbe et par celle de la "
            "bande sous l'axe ; une troisième marque coupait en travers un profil dont la "
            "continuité est justement ce qu'on vient regarder.",
        ],
        fixed=[
            "<b>Grossie, la courbe se dessinait hors de son cadre</b>, par-dessus l'axe des "
            "ordonnées et jusqu'au bord de la fenêtre : on lisait des points qui n'étaient plus "
            "dans la vue.",
        ],
    ),
    Release(
        "0.71.0", "2026-12-28",
        "Le ligand se trouve quel que soit son nom, l'énergie d'un scan cesse de contenir le "
        "ressort qui la mesure, et la bande élastique peut enfin partir",
        fixed=[
            "<b>L'énergie d'un scan contenait la pénalité du ressort qui impose la distance.</b> "
            "Le rappel harmonique est ajouté au hamiltonien, donc l'énergie que rapporte le "
            "moteur est celle du système PLUS celle du dispositif qui le maintient. Cette "
            "pénalité dépend de l'écart entre la distance visée et celle que la molécule accepte, "
            "écart qui change d'une image à l'autre : les points d'un profil n'étaient plus "
            "comparables et les valeurs enflaient jusqu'à des dizaines de milliers de kJ/mol pour "
            "un simple étirement de liaison. Au changement de branche, la cible du premier couple "
            "devenant sa valeur courante, sa pénalité tombait à zéro d'un coup et la courbe "
            "chutait verticalement sans qu'aucune géométrie n'ait bougé. L'énergie est désormais "
            "reprise par un point simple sans contrainte sur la géométrie obtenue.",
            "<b>Le rapport de dynamique n'avait ni RMSD de ligand, ni contacts, ni liaisons "
            "hydrogène</b> dès que le ligand ne portait pas l'un des noms attendus — ce qui est le "
            "cas de toute structure venue d'ailleurs, une pose de docking gardant son code à trois "
            "lettres. La recherche se faisait en silence, et le rapport paraissait simplement "
            "incomplet. Le ligand est maintenant trouvé par exclusion : ce qui n'est ni la "
            "protéine, ni l'eau, ni un ion, ni un tampon, et qui a la taille d'une molécule. "
            "MM-GBSA emploie la même recherche, pour que les deux parties du rapport parlent du "
            "même ligand, et refuse un groupe lié par covalence à la protéine.",
            "<b>Une bande élastique ne partait pas du tout</b> : son descripteur passait par le "
            "champ réservé au scan, où l'encodeur du code de reproductibilité cherchait aussitôt "
            "une paire d'atomes qu'une bande n'a pas. Elle a désormais son propre bloc, avec "
            "l'empreinte de la structure d'arrivée — sans laquelle un chemin qui relie deux "
            "structures ne serait pas reproductible.",
            "<b>« Quatre fois plus vite » n'accélérait pas.</b> Sous une trentaine de "
            "millisecondes, raccourcir l'attente ne change plus rien : le temps est pris par le "
            "redessin, pas par la pause. L'accélération se fait maintenant en sautant des images, "
            "et la durée totale suit exactement le facteur choisi.",
            "<b>Les trois boutons de mode fixaient la largeur du panneau de scan</b> : étirés pour "
            "se partager la ligne, « 2D (surface) » imposait sa longueur aux autres et le "
            "troisième mode sortait de l'écran.",
            "<b>La case « un seul graphe » s'affichait pour tous les modes</b>, alors que seul "
            "l'enchaînement produit deux séries à mettre bout à bout.",
        ],
    ),
    Release(
        "0.70.0", "2026-12-28",
        "Départ libre pour la seconde série en grille, graphe de scan fusionné à bandes, "
        "copier-coller en 3D et appariement automatique des atomes du NEB",
        added=[
            "<b>La seconde série d'un scan en grille a son propre départ.</b> En séquentiel, elle "
            "commence là où la première s'arrête — lui imposer une valeur saisie arracherait la "
            "molécule. Mais en grille les deux séries ne se suivent pas, elles se croisent : "
            "chaque point combine une valeur de chaque axe, et l'axe rouge doit être défini de "
            "bout en bout comme le bleu. Le champ apparaît donc en grille et cède la place à la "
            "mention de continuité en séquentiel.",
            "<b>Un seul graphe pour les deux séries</b>, au choix, avec une bande de couleur sous "
            "l'axe indiquant la liaison balayée et l'intervalle parcouru, et un trait vertical là "
            "où l'on change de liaison. La courbe devient continue et le profil se lit d'un trait ; "
            "l'abscisse devient le rang de l'image, car deux liaisons différentes n'ont pas "
            "d'axe de distances commun et prétendre le contraire placerait côte à côte des points "
            "sans rapport. Les deux panneaux séparés restent disponibles.",
            "<b>Copier-coller dans l'éditeur 3D</b> (Ctrl+C, Ctrl+V), sur la sélection ou sur "
            "toute la molécule. Le presse-papiers est commun à toutes les vues : on copie dans le "
            "dessin principal et on colle dans un volet du NEB, qui demande justement de partir "
            "d'une structure pour en faire une autre. Les liaisons internes au morceau suivent, "
            "et le morceau collé est écarté de l'original — collé par-dessus, il paraîtrait "
            "n'avoir rien fait tout en créant des distances nulles.",
        ],
        fixed=[
            "<b>Le NEB refusait deux structures dessinées séparément.</b> La bande interpole atome "
            "par atome, donc les numérotations doivent correspondre — mais rien ne permet de "
            "choisir cet ordre en dessinant, et le message demandait un geste que l'éditeur ne "
            "propose pas. Quand les deux structures ont la même composition, l'appariement est "
            "désormais trouvé tout seul, élément par élément et par proximité géométrique, puis "
            "signalé. Deux molécules réellement différentes restent refusées.",
            "<b>Désigner les atomes d'un scan repliait la configuration</b> que l'on venait "
            "d'ouvrir pour la remplir : rendre la zone des résultats visible lui donnait aussitôt "
            "toute la place. C'est la configuration qu'il faut voir quand on prépare un calcul, et "
            "les figures quand on vient en relire un.",
        ],
    ),
    Release(
        "0.69.0", "2026-12-27",
        "Deux RMSD de ligand au lieu d'un, une carte ESP qui contrôle sa propre justesse, et "
        "l'arriéré de français enfin chiffré",
        added=[
            "<b>RMSD du ligand superposé sur LUI-MÊME</b>, à côté de celui superposé sur la "
            "protéine : ce sont deux questions différentes. Le premier dit si sa forme a changé, "
            "le second s'il a bougé dans la poche. Un ligand rigide qui glisse de 2 Å donne une "
            "grande valeur au second et presque rien au premier ; un ligand qui se tord sans "
            "quitter sa place donne l'inverse. Carte et figure pour chacun.",
            "<b>Contrôle de neutralité sur la carte ESP.</b> Une molécule neutre ne crée pas de "
            "champ à distance : si le bord de la grille n'est pas voisin de zéro, la carte est "
            "décalée et le dit. C'est le seul contrôle qui attrape d'un coup toutes les façons de "
            "se tromper — charge de cœur erronée, densité perdue par la grille, unité confondue — "
            "parce qu'il ne vérifie pas une étape mais le résultat.",
            "<b>Raccourcis par lettre pour les éléments</b> : « N » pour l'azote, « O » pour "
            "l'oxygène, en 2D comme en 3D. P est écarté à dessein, la touche servant déjà "
            "ailleurs. Les numéros des outils descendent au ras du bord des boutons.",
            "<b>Trois détecteurs de français résiduel</b> dans « tools/ », et un plafond vérifié "
            "par les tests : l'arriéré peut décroître, jamais croître.",
        ],
        fixed=[
            "<b>Les bornes de la carte ESP étaient prises sur toute la boîte</b>, donc au ras des "
            "noyaux où le terme nucléaire diverge : on y lisait des centaines de kcal/mol qui ne "
            "décrivent aucune propriété chimique et qu'aucun réactif ne rencontre. Elles se "
            "lisent désormais sur la surface d'isodensité, la convention du domaine et la seule "
            "région qu'une autre molécule approche. La densité de la grille est aussi ramenée au "
            "nombre d'électrons du fichier : ce qui lui manquait manquait à l'écran électronique "
            "et décalait toute la carte vers le positif.",
            "<b>L'axe du temps du rapport de dynamique pouvait rester faux après correction.</b> "
            "Le rapport s'accumule d'une étape à l'autre dans un fichier du dossier de travail et "
            "survit aux versions : un axe calculé par une version antérieure restait en place. "
            "L'affichage le reconstruit maintenant depuis la durée produite plutôt que de laisser "
            "un héritage contredire ce qu'on sait du calcul.",
            "<b>Rouvrir un résultat ne lui donnait pas de place.</b> Le partage de la fenêtre ne "
            "se faisait qu'une fois par session : en rouvrant un scan ensuite, les figures se "
            "retrouvaient écrasées tout en bas et il fallait aller tirer la séparation à la main "
            "— ce que personne ne devine. Il se refait à chaque résultat, et en lecture la "
            "configuration se réduit au minimum.",
            "<b>Vingt-sept messages restaient en français dans l'interface anglaise.</b> Deux "
            "causes nouvelles, distinctes de celle déjà corrigée : les messages de progression, "
            "qui ne traversent aucun point de traduction, et les textes assemblés dans une "
            "variable avant d'être posés — une concaténation ne ressemble à aucune entrée de "
            "table. Les deux premières familles sont closes ; la troisième laisse un arriéré, "
            "désormais mesuré et plafonné.",
            "<b>Le bouton « Animer » s'affichait sur un scan en surface</b>, où il n'a pas de "
            "sens : une grille n'a pas de chemin, et dérouler ses images dans l'ordre du calcul "
            "ne montre rien de physique.",
        ],
    ),
    Release(
        "0.68.0", "2026-12-27",
        "La vue cesse de montrer autre chose que ce qu'on manipule, le NEB enregistre ce qu'on y "
        "dessine, et OptTS et IRC attendent la V2",
        fixed=[
            "<b>Après un scan, la vue 3D montrait les images du chemin pendant que la molécule "
            "gardait l'ancienne géométrie.</b> Tout ce qui s'appuyait sur elle travaillait donc "
            "sur une structure différente de celle qu'on avait sous les yeux : une optimisation "
            "MMFF94 annonçait « déjà au minimum, rien n'a bougé » sur un hydrogène manifestement "
            "tiré, et la règle ne mesurait rien là où on cliquait, puisque les atomes étaient "
            "dessinés ailleurs. Deux symptômes sans rapport apparent, une seule faute. L'image "
            "affichée devient maintenant la molécule dès qu'on prend un outil qui la touche — si "
            "l'on édite en regardant l'image 17, c'est l'image 17 qu'on édite — tandis que la "
            "navigation, elle, ne modifie rien.",
            "<b>Le volet NEB n'enregistrait pas ce qu'on y dessinait.</b> Seuls « Reprendre le "
            "dessin » et « Fichier… » renseignaient une extrémité : une structure dessinée à la "
            "main dans le volet n'existait pour personne, le panneau se croyait vide et réclamait "
            "en rouge de remplir les deux bouts, alors que les deux molécules étaient à l'écran. "
            "En ajoutant les outils d'édition à ces vues, leur retour avait été oublié.",
            "<b>Ouvrir le NEB ouvrait aussi une configuration quantique</b> — fonctionnelle "
            "B3LYP, base def2-SVP — dont la fenêtre NEB ne se sert pas, puisqu'elle a son propre "
            "choix de niveau.",
            "<b>L'onglet Scan redemandait la fonctionnelle et la base</b>, déjà choisies en haut "
            "du panneau et tenues synchronisées : la rangée n'ajoutait rien et donnait à croire "
            "qu'un scan se règle à part.",
            "<b>Une carte ESP calculée avec optimisation ne verrouillait pas la géométrie.</b> La "
            "règle énumérait des types de calcul et oubliait les combinaisons non prévues ; elle "
            "tient maintenant à ce que le calcul a produit, et non à son nom.",
            "<b>La complétion automatique des hydrogènes ignorait un hydrogène seul</b>, ce qui "
            "rendait le dihydrogène impossible à obtenir. Un H lié reste écarté, sa valence étant "
            "déjà satisfaite ; un H isolé est désormais complété.",
            "<b>Un résidu de calcul partait dans la livraison</b> : le fichier caché "
            "« .tsClimb.xyz », écrit à la racine par un essai de bande élastique, ainsi qu'une "
            "note de travail qui n'avait plus lieu d'être.",
        ],
        added=[
            "<b>Raccourcis chiffrés pour les outils</b>, en 2D comme en 3D, avec le numéro peint "
            "dans le coin de chaque bouton. La rangée des chiffres d'un clavier français est "
            "acceptée telle quelle — « &amp; é \" ' » autant que « 1 2 3 4 » — sans avoir à tenir "
            "la touche majuscule.",
            "<b>Réglage de la vitesse d'animation d'un scan</b>, de quatre fois plus lent à quatre "
            "fois plus rapide, modifiable pendant la lecture : franchir un sommet durait un "
            "dixième de seconde.",
            "<b>Avertissement sur une distance de scan hors de portée</b> des deux atomes "
            "choisis : en deçà de 70 % de leur liaison normale, l'énergie monte à des milliers de "
            "kcal/mol ou la contrainte cède. Rien n'est interdit, mais on sait ce qu'on demande.",
        ],
        changed=[
            "<b>OptTS et IRC sont retirés de l'interface et reportés.</b> Leur moteur fonctionne "
            "sur banc d'essai mais aucune recherche d'état de transition n'a encore abouti sur "
            "une installation réelle. Le code reste en place et testé — la bande élastique "
            "emprunte exactement le même chemin —, seule l'entrée dans l'interface disparaît.",
        ],
    ),
    Release(
        "0.67.0", "2026-12-27",
        "Le ligand est ramené dans sa boîte avant MM-GBSA, les textes déjà formatés sont enfin "
        "traduits, et une contrainte qui cède le dit",
        fixed=[
            "<b>MM-GBSA rendait une énergie d'interaction nulle parce que le ligand avait "
            "traversé la boîte périodique.</b> Une dynamique périodique laisse les molécules "
            "sortir d'un côté et rentrer de l'autre : les coordonnées enregistrées plaçaient le "
            "ligand à plusieurs nanomètres de son site, alors qu'il n'avait pas quitté la poche. "
            "Le RMSD n'en montrait rien, étant mesuré après superposition. MM-GBSA travaillant en "
            "solvant implicite, sans périodicité, il lisait ces coordonnées telles quelles : le "
            "complexe valait exactement la somme de ses parties, d'où un ΔE de 0,009 kcal/mol. Le "
            "ligand est désormais ramené dans l'image la plus proche de la protéine avant tout "
            "découpage, d'un bloc, sans que sa géométrie interne bouge.",
            "<b>Du français subsistait dans l'interface anglaise, et le filet ne l'attrapait "
            "pas.</b> La cause est unique : un gabarit formaté avant d'être traduit — « %d "
            "images » une fois rempli — ne correspond plus à aucune entrée de table, et beaucoup "
            "de ces textes ne passent jamais par un widget, donc le balayage ne les voyait pas "
            "non plus. Le code en contenait 267. Plutôt que de corriger chaque site, la couche de "
            "traduction reconnaît maintenant un texte déjà rempli en remontant à son gabarit, et "
            "y replace les valeurs mesurées : 239 messages ont été réparés d'un coup, sans "
            "toucher à leur site d'appel, et les messages écrits à l'avenir le seront aussi.",
            "<b>L'axe du temps dépendait encore d'un fichier et d'un nom.</b> Le pas se mesurait "
            "en rouvrant la trajectoire par son nom et sa topologie : trois façons de retomber en "
            "silence sur la valeur fausse. Il se déduit maintenant de la trajectoire déjà "
            "ouverte — durée produite divisée par nombre d'images — sans rien supposer d'autre.",
            "<b>Une distance de scan pouvait ne pas être celle demandée.</b> La contrainte est un "
            "rappel élastique, pas une tenaille : contre la répulsion de deux atomes forcés bien "
            "en deçà de leur liaison, elle cède — on demande 1,0 Å et la série s'arrête à 2,2 Å, "
            "le point étant porté au graphe sous une abscisse fausse. L'écart est désormais "
            "signalé image par image, avec les deux valeurs.",
            "<b>La distance protéine–ligand ignorait la périodicité</b>, ce qui faisait annoncer "
            "« ligand parti » pour un ligand resté en place.",
        ],
    ),
    Release(
        "0.66.0", "2026-12-27",
        "L'axe du temps suit la trajectoire, une énergie de liaison nulle dit pourquoi elle est "
        "nulle, et une recherche d'état de transition ne meurt plus sur un seul mauvais pas",
        fixed=[
            "<b>L'axe du temps des rapports de dynamique était faux d'un facteur dix.</b> Il se "
            "déduisait des réglages — intervalle de rapport multiplié par le pas d'intégration — "
            "alors que les images écrites ne suivaient pas toujours ce produit. Une nanoseconde "
            "s'affichait comme un dixième de nanoseconde. Le pas se déduit désormais de la durée "
            "produite divisée par le nombre d'images écrites, deux faits et non deux intentions ; "
            "en cas de désaccord, le journal le signale.",
            "<b>Une énergie d'interaction MM-GBSA nulle ne disait pas si elle était juste.</b> "
            "Zéro est la bonne réponse quand le ligand a quitté la poche, et une faute quand il "
            "est au contact — sans la distance, les deux cas se ressemblent. La plus courte "
            "distance protéine–ligand est maintenant mesurée et affichée avec le résultat, qui "
            "porte son verdict : résultat correct, ou résultat à ne pas utiliser.",
            "<b>Une recherche d'état de transition s'arrêtait sur une géométrie impossible.</b> "
            "En explorant, l'optimiseur propose parfois un pas qui superpose deux atomes ; xtb "
            "n'échoue pas proprement dessus — la diagonalisation de l'hamiltonien casse. Ces "
            "géométries sont écartées avant d'atteindre xtb, et un échec résiduel renvoie une "
            "énergie haute avec une force qui écarte les atomes : l'optimiseur recule au lieu que "
            "toute la recherche s'arrête.",
            "<b>Le scan relaxé semblait n'ouvrir que l'onglet de calcul.</b> En mode « 2D » seul, "
            "la consigne invitait à désigner deux atomes dans une vue 3D qui n'était pas "
            "affichée : on cliquait, rien ne se passait. La vue 3D revient désormais à l'écran "
            "quand le scan la réclame.",
            "<b>L'onglet ESP affirmait encore que GFN-xtb ne calcule pas de potentiel "
            "électrostatique</b>, sous une carte que GFN2 venait de produire. Message retiré.",
        ],
    ),
    Release(
        "0.65.0", "2026-12-26",
        "Un seul rapport de dynamique, et il porte enfin tout : MM-GBSA, RMSD de la protéine, "
        "entropie, et un début de trajectoire qu'on écarte sans rien relancer",
        added=[
            "<b>Le début écarté se règle DANS le rapport.</b> Juger que les premières "
            "nanosecondes sont à jeter demande justement d'avoir vu la courbe — et corriger "
            "coûtait de tout relancer. Le réglage est maintenant dans la fenêtre : les courbes se "
            "recoupent et les moyennes se refont à l'instant, puisque les images sont déjà là.",
            "<b>Entropie d'interaction.</b> Elle se tire de la FLUCTUATION de l'énergie "
            "d'interaction déjà calculée, sans mode normal ni calcul supplémentaire, et donne une "
            "enthalpie libre de liaison ΔG à côté du ΔE. Elle refuse de répondre plutôt que "
            "d'inventer quand la série est trop courte ou trop dispersée.",
            "<b>Les figures reviennent sur deux colonnes</b>, comme avant.",
        ],
        fixed=[
            "<b>IL Y AVAIT DEUX RAPPORTS.</b> Deux modules bâtissaient les figures en parallèle, "
            "et la fenêtre du logiciel lisait l'autre : le MM-GBSA, le RMSD de la protéine seul "
            "et les explications par figure ajoutés la version précédente n'ont jamais pu "
            "apparaître. Il n'y en a plus qu'un ; ce qui s'affiche et ce qui part dans le fichier "
            "viennent du même endroit.",
            "<b>L'incertitude du MM-GBSA valait toujours 0,0.</b> La carte lisait une clé que le "
            "calcul n'écrit pas. Et quand le ΔE tombe près de zéro — ce qui veut presque toujours "
            "dire qu'un des trois systèmes n'a pas été construit comme on croit — la carte montre "
            "désormais les trois énergies, au lieu d'un zéro qui n'apprend rien.",
            "<b>Une SCF non convergée tuait toute une recherche d'état de transition.</b> Une "
            "géométrie tendue sur cinquante suffisait : « Self consistent charge iterator did not "
            "converge », et des minutes de calcul perdues. La même géométrie est reprise avec "
            "plus d'itérations, puis une précision relâchée, puis une température électronique "
            "plus haute — et si rien n'y fait, le message dit où chercher.",
            "<b>Les vues du NEB sont éditables.</b> Je leur avais retiré leur barre d'outils en "
            "pensant qu'elles ne servaient qu'à regarder : on ne pouvait plus rien corriger de ce "
            "qu'on voyait. La sphère armillaire, elle, est partie : deux globes pour deux fois la "
            "même information.",
            "<b>Le repère de valence est coupé par défaut.</b> Il signale un écart le plus souvent "
            "voulu ; qui le veut l'allume dans Réglages.",
            "<b>Anglais.</b> Le journal des chemins de réaction — gradients, hessienne, point "
            "selle, reprises — et les rappels sur la portée d'un résultat GFN2.",
            "<b>Le titre du rapport a sa ligne</b> : sur celle des commandes, il poussait hors du "
            "cadre les boutons qui permettent d'en sortir. Et les chiffres clés passent à la "
            "ligne au lieu de se tronquer.",
        ],
    ),
    Release(
        "0.64.0", "2026-12-26",
        "Le rapport d'une dynamique dit enfin ce qui s'est passé : la bonne durée, le ligand, le "
        "MM-GBSA, et une figure à la fois",
        added=[
            "<b>Chaque figure a son aide et son enregistrement.</b> Un « ? » qui explique CETTE "
            "figure — comment la lire, ce qu'un plateau ou une dispersion veut dire — et un bouton "
            "qui l'enregistre seule en 600 dpi, puisque ce qu'on met dans un article est une "
            "figure et non la planche entière.",
            "<b>Un trait de lecture suit la souris</b> dans le rapport du logiciel, comme il le "
            "faisait déjà dans la page HTML : la valeur exacte de chaque courbe à l'abscisse "
            "survolée, au lieu de viser une graduation à l'œil. Il ne part pas dans le PNG.",
            "<b>Le rapport se met en plein écran d'un bouton</b>, et en revient.",
            "<b>Deux figures de plus.</b> Le RMSD de la protéine a désormais la sienne, à son "
            "échelle : tracée avec celle du ligand, elle s'écrasait contre l'axe. Et le MM-GBSA a "
            "la sienne, image par image — c'est la DISPERSION qui dit si la moyenne vaut quelque "
            "chose.",
        ],
        fixed=[
            "<b>Une nanoseconde s'affichait de 0 à 0,1 ns.</b> L'axe du temps était repris brut du "
            "fichier de trajectoire, que mdtraj remplit de 0, 1, 2… quand le DCD ne porte pas son "
            "pas — soit une picoseconde par image quelle que soit la simulation. Il est "
            "reconstruit à partir des réglages, et décalé du début écarté.",
            "<b>Un ligand nommé UNK n'existait pas pour l'analyse.</b> Elle ne cherchait que "
            "« LIG », là où le MM-GBSA connaissait déjà UNK et UNL. Le rapport sortait donc sans "
            "écart quadratique du ligand, sans contacts et sans liaisons hydrogène — sans rien "
            "dire, comme s'il n'y avait pas de ligand.",
            "<b>Le MM-GBSA ne figurait nulle part dans le rapport.</b> Le calcul tournait et "
            "rendait sa moyenne, mais ni carte ni figure n'en portaient trace.",
            "<b>« ns skipped for RMSD » était sans effet.</b> Le réglage — comme le seuil de "
            "contact et l'occupation des liaisons hydrogène — n'était lu que par un appel sur "
            "quatre : après une production ordinaire ou une étape dérivée, les valeurs par défaut "
            "reprenaient la main en silence. La case portait d'ailleurs un nom français.",
            "<b>Le code de calcul de la MD était coupé.</b> Il s'affichait dans une boîte de "
            "message, qui ne replie qu'aux espaces : un code n'en contient aucun. Il a maintenant "
            "sa fenêtre, repliable, sélectionnable, avec un bouton pour le copier.",
            "<b>L'indication GPU / CPU a quitté la barre du 3D</b>, comme demandé ; le diagnostic "
            "complet reste dans Réglages.",
            "<b>Anglais.</b> Le rapport de dynamique en entier — titres de figures, axes, "
            "réglages, méthode —, la fenêtre de rapport, le configurateur de structures "
            "biologiques et la fenêtre QTAIM/MM.",
        ],
    ),
    Release(
        "0.63.0", "2026-12-26",
        "Les chemins de réaction tournent sous Windows, la carte ESP est à la bonne taille, et le "
        "logiciel n'empêche plus de dessiner ce qu'on veut",
        added=[
            "<b>« Build Mat & Meth from a code ».</b> Dans l'onglet Reproducibility, un code de "
            "calcul suffit désormais à rédiger le paragraphe « Materials and Methods » "
            "correspondant, références comprises, prêt à coller dans un manuscrit. Ce qu'un code "
            "ne porte pas — le nom du système, la durée simulée, la version exacte d'un "
            "programme — est listé à part plutôt qu'inventé.",
            "<b>La bande élastique a sa fenêtre.</b> Elle s'ouvre depuis le menu DFT, au centre de "
            "l'écran, avec les deux structures en grand côte à côte. Dans un onglet du panneau de "
            "calcul, les deux vues tombaient sous deux cents pixels : on n'y distinguait rien.",
            "<b>Le repère de valence se coupe</b> depuis Réglages, et son cercle est devenu un "
            "halo discret au lieu d'un trait orange en pointillé qui se lisait comme une faute.",
        ],
        fixed=[
            "<b>OptTS, IRC et NEB échouaient sous Windows.</b> Le sous-processus était lancé sans "
            "les trois précautions qu'exige Windows : une fenêtre de console noire s'ouvrait hors "
            "du logiciel, la sortie était décodée avec l'encodage de la console — « 'charmap' "
            "codec can't decode byte 0x81 » — et le fil de lecture mourait en laissant le journal "
            "vide et un code de retour qui ne disait rien. L'appel à xtb, répété une fois par "
            "gradient, ouvrait autant de fenêtres.",
            "<b>Dessiner un azote à cinq liaisons plantait le relâchement de la souris.</b> "
            "L'indice de l'atome de départ, retenu à l'appui, pouvait désigner un autre atome — "
            "ou plus rien — au relâchement, parce que poser une liaison réajuste les hydrogènes. "
            "D'où « Atom(el='H', …) is not in list », le dessin perdu, et le geste qui semblait "
            "refusé. La valence inhabituelle est signalée, jamais empêchée.",
            "<b>La carte ESP sortait 1,89 fois trop grande et décalée.</b> Son origine et son pas "
            "partaient à l'affichage en bohr, alors que la vue 3D place les atomes en ångströms. "
            "La molécule se retrouvait minuscule dans un coin d'une bulle énorme — et, sortant de "
            "la boîte ainsi dilatée, la surface n'y était pas fermée : c'était le trou.",
            "<b>La carte ESP ne s'affichait qu'après avoir rouvert le résultat.</b> Les grilles "
            "vivent en fichiers à côté du résultat ; seule la relecture d'un résultat enregistré "
            "les rechargeait. Le logiciel répondait « lance d'abord un calcul Carte ESP » alors "
            "que le calcul venait d'aboutir. Au passage, l'ESP n'est plus annoncée indisponible "
            "en GFN2 — elle y est calculable depuis deux versions.",
            "<b>Un Materials and Methods pouvait être FAUX.</b> Le solvant écrit en une seule "
            "chaîne n'était jamais découpé : un calcul dans l'eau était déclaré « in the gas "
            "phase ». Et le nom du moteur était comparé en tenant compte de la casse, de sorte "
            "qu'un calcul semi-empirique était annoncé « performed with PySCF ».",
            "<b>La fenêtre du scan avait disparu.</b> Après un scan, les réglages se replient pour "
            "laisser la place à la courbe, et seul « Modifier la configuration » les ramenait : "
            "demander les deux atomes depuis le menu DFT menait à une page vide. Déplier les "
            "réglages remonte désormais en haut de la page.",
            "<b>Le choix du genre de calcul ajouté en 0.62 a été retiré</b>, et la bande "
            "élastique a rejoint la liste du menu DFT, auprès du scan et de la RMN.",
            "<b>Anglais.</b> L'infobulle de valence inhabituelle, les descripteurs du bouton logP, "
            "les extrémités du peptide dans BIO, les infobulles des outils 2D (gomme, pinceau, "
            "nettoyer), la barre du 3D, et une trentaine d'autres textes relevés par un détecteur "
            "qui apprend le vocabulaire français des tables de traduction elles-mêmes.",
            "<b>Le bouton « … » du 3D a disparu</b> : il ouvrait un diagnostic qui est dans "
            "Réglages. L'indication GPU ou CPU reste, comme simple témoin.",
        ],
    ),
    Release(
        "0.62.0", "2026-12-26",
        "Les chemins de réaction tournent vraiment, le MM-GBSA aboutit, et la bande élastique a "
        "sa page",
        added=[
            "<b>Une page NEB à part entière.</b> La bande élastique demande DEUX géométries : "
            "elle ne pouvait pas vivre parmi des cases à cocher qui n'en décrivent qu'une, et "
            "finissait par réclamer un fichier au lancement sans dire lequel. Elle a maintenant sa "
            "page : la structure initiale à gauche, la finale à droite, une flèche entre les deux, "
            "le choix entre NEB et NEB-CI (image grimpante), le nombre d'images, les cycles et la "
            "raideur du ressort — et, à la fin, le profil d'énergie avec les deux extrémités "
            "dessinées. Une rangée « Genre de calcul » réunit calcul, RMN, scan et NEB, et chacune "
            "ouvre sa page.",
            "<b>Le sens du zoom se règle.</b> Deux doigts vers le haut agrandissent, dans toutes "
            "les vues. Les sept vues zoomables avaient chacune leur convention — six dans un sens, "
            "une dans l'autre — et il n'existait donc pas « un » sens à inverser ; il y en a un "
            "seul désormais, réglable dans Réglages.",
        ],
        fixed=[
            "<b>OptTS, IRC et NEB ne trouvaient pas geomeTRIC.</b> Ils l'importaient dans le "
            "processus de Lilian, qui n'embarque que PySide6, numpy et RDKit : « No module named "
            "'geometric' » sur toute installation réelle. Les trois partent maintenant dans "
            "l'environnement des moteurs, où il se trouve.",
            "<b>MM-GBSA : le ligand perdait ses liaisons.</b> Un fichier PDB ne porte pas les "
            "liaisons d'un résidu HETATM. Le ligand relu arrivait en nuage d'atomes sans aucune "
            "liaison, et le générateur SMIRNOFF, qui reconnaît un résidu à son GRAPHE, ne voyait "
            "rien — « Did not recognize residue UNK ». Les liaisons sont reposées avant la "
            "construction du système. Le calcul des charges a par ailleurs un dernier recours qui "
            "n'emprunte aucune boîte à outils extérieure, et l'échec des paramètres du ligand "
            "n'est plus avalé : il dit désormais ce qui a vraiment manqué.",
            "<b>Scan 1D+1D : la seconde branche arrachait la molécule.</b> Elle partait d'une "
            "distance saisie dans l'interface, sans rapport avec l'endroit où la première branche "
            "s'était arrêtée : les atomes sautaient de plusieurs ångströms d'un coup et les "
            "énergies montaient à des dizaines de milliers de kJ/mol. Seule la distance d'arrivée "
            "est demandée ; le départ est celui de la géométrie.",
            "<b>Un scan rouvert s'affichait vide.</b> Les géométries relues d'un fichier JSON sont "
            "des listes, là où le panneau les traite comme des tableaux : l'affichage s'arrêtait "
            "net au moment de préparer l'animation, et l'onglet apparaissait vide alors que le "
            "calcul était entier sur le disque. La page du scan s'ouvre maintenant d'elle-même, "
            "avec son résumé et son animation.",
            "<b>Renommer un résultat change tout le nom.</b> Le mot de tête — « DFT » — venait du "
            "genre de calcul et restait hors d'atteinte.",
            "<b>L'animation d'un scan reprend où elle s'est arrêtée</b> au lieu de revenir au "
            "début du chemin.",
            "<b>US, SMD et PMF rendent le même résultat qu'une dynamique.</b> Ils écrivaient déjà "
            "trajectoire, tableau de marche et point de reprise, mais ne les déclaraient pas : "
            "leur réouverture ne trouvait aucune trajectoire à montrer.",
            "<b>Anglais.</b> Le libellé d'avancement des scans (« reste ≈ 40 s »), le résumé du "
            "complexe et le bouton d'essai de l'environnement du panneau de dynamique, et les "
            "messages des chemins de réaction.",
            "<b>La police des figures de scan</b> suit la taille du dessin au lieu d'être fixe.",
        ],
    ),
    Release(
        "0.61.0", "2026-12-26",
        "Le projet rend ce qu'on y a mis, MM-GBSA trouve son ligand, et le chemin de réaction "
        "arrive : bande élastique et IRC en GFN2",
        added=[
            "<b>Bande élastique (NEB) et chemin de réaction intrinsèque (IRC), en GFN2.</b> La "
            "bande part du réactif ET du produit et cherche le chemin de moindre énergie qui les "
            "relie — donc le col entre eux ; l'IRC part d'un col déjà trouvé et descend des deux "
            "côtés, pour voir à quels minima il mène. On les enchaîne : NEB pour un col approché, "
            "OptTS pour le resserrer, IRC pour vérifier ce qu'il relie. Les deux rendent leur "
            "résultat SOUS LA FORME D'UN SCAN : la courbe, l'animation image par image et les trois "
            "exports sont ceux du scan relaxé, déjà en place. Éprouvés sur la rotation de l'éthane, "
            "dont ils retrouvent tous deux la même barrière.",
            "<b>Trajectoire du scan en .xyz.</b> Le graphe dit la hauteur de la barrière, pas ce que "
            "fait la molécule pour y arriver. Les géométries de toutes les images partent maintenant "
            "en XYZ multi-images, que n'importe quel visualiseur rejoue.",
        ],
        fixed=[
            "<b>Un projet rouvert revenait sans sa molécule, son dessin ni ses images.</b> Le "
            "brouillon d'une session était écrit au format natif — celui qui garde les flèches, les "
            "traits au pinceau et les images — mais relu en le confiant à RDKit, qui ne connaît pas "
            "ce format. L'exception était avalée : la page revenait VIDE, alors que tout était bien "
            "dans le fichier. Les images reviennent aussi en changeant d'onglet, ce que le cache "
            "des sessions ne gardait pas.",
            "<b>MM-GBSA échouait sur « No template found for residue 0 (UNK) ».</b> Le ligand "
            "n'était cherché que dans le SDF des réglages : celui qui n'a jamais existé qu'à "
            "l'intérieur du PDB de départ — le cas courant — n'était jamais trouvé. Il est "
            "maintenant cherché à trois endroits : le SDF fourni, une copie que la préparation "
            "laisse dans le dossier de travail, et à défaut la structure elle-même, dont les "
            "liaisons sont perçues et la charge totale essayée. Ce dernier cas est écrit dans le "
            "journal, car la chimie y est supposée.",
            "<b>L'onglet Scan s'ouvrait sur une page muette.</b> Aucun atome désigné, aucune "
            "distance, le bouton grisé et rien pour dire quoi faire : il fallait repasser par le "
            "menu. Venir sur l'onglet amorce désormais la désignation des atomes.",
            "<b>Un seul panneau de calcul à la fois.</b> La liste des onglets de résultat était "
            "posée au niveau de la classe, donc UNIQUE et partagée par tous les panneaux : après la "
            "fermeture du premier, elle contenait encore ses widgets détruits, et le suivant "
            "s'arrêtait en pleine construction sur « Internal C++ object already deleted ».",
        ],
        changed=[
            "<b>La console se replie après un scan.</b> Pendant le calcul, le journal est ce qu'on "
            "regarde ; une fois fini, c'est la courbe — et le journal lui prenait le tiers de la "
            "hauteur pour afficher des lignes déjà lues. La poignée le ramène d'un geste.",
        ],
    ),
    Release(
        "0.60.0", "2026-12-25",
        "Rouvrir un calcul après enregistrement, un nom de résultat qui tient, et l'anglais "
        "jusque dans les messages construits pendant le calcul",
        fixed=[
            "<b>Rouvrir un calcul après enregistrement ne marchait plus du tout.</b> Le dossier "
            "d'un résultat est noté en relatif — « runs/… » — et seul le projet sait à quoi : au "
            "dossier « &lt;projet&gt;.lilian.files/ ». La relecture le résolvait avec un simple "
            "chemin, c'est-à-dire relativement au répertoire courant du programme : il n'existait "
            "donc jamais, et la réponse était invariablement « le dossier de ce calcul est "
            "introuvable », alors qu'il était là, à côté du projet. La question passe désormais par "
            "le projet — ce qui rend aussi utiles, enfin, les fichiers rangés dans le .lilian : "
            "c'est lui qui reconstitue le dossier quand il manque.",
            "<b>Un résultat renommé reprenait le nom du moteur.</b> Chaque étape qui se termine "
            "réinscrit son résultat sur le même dossier, et le titre suivait la dernière étape : "
            "« ESP du cation » redevenait « xtb2 OPTFREQ » à l'étape suivante, sans un mot. Le "
            "reste — paramètres, résumé, code, dossier — continue d'être mis à jour : c'est le "
            "propre d'une étape suivante. Seul le nom appartient à celui qui l'a écrit.",
            "<b>L'anglais, jusque dans les messages construits pendant le calcul.</b> L'enrobage à "
            "la source empêche de POSER un texte français — mais seulement s'il figure dans une "
            "table, au caractère près. Un gabarit formaté avant d'être traduit n'y figure jamais : "
            "« environ 50 s restantes » est unique à chaque seconde. C'est ce qui laissait du "
            "français dans le dock QTAIM/MM, le journal des moteurs et le diagnostic des surfaces. "
            "Cent seize gabarits ont été traduits ou réécrits, les vingt-sept libellés français de "
            "la barre de menus corrigés, et le rapport HTML de dynamique passé en anglais.",
            "<b>MM-GBSA échouait après des heures, sans dire quoi fournir.</b> Le message — en "
            "français — disait qu'« un ligand non protéique demande ses propres paramètres », sans "
            "nommer le résidu ni la marche à suivre. Il est maintenant en anglais, nomme ce qui "
            "manque et indique de fournir le ligand en SDF ; et l'avertissement tombe dès la "
            "préparation, pendant qu'il est encore temps.",
        ],
        changed=[
            "<b>Le diagnostic du rendu des surfaces est passé dans les réglages.</b> Il était rangé "
            "dans les outils de la vue 3D, où l'on vient pour dessiner et mesurer. On l'ouvre "
            "pourtant quand on se demande pourquoi l'affichage rame : c'est une question de "
            "configuration de la machine.",
        ],
    ),
    Release(
        "0.59.1", "2026-12-25",
        "Trois défauts que seule une compilation Windows pouvait révéler, et une trajectoire qui "
        "ne disparaît plus en silence",
        fixed=[
            "<b>Le même dossier portait deux noms.</b> Un dossier de résultat était rendu tel "
            "qu'il avait été écrit, sans normalisation. Sous Windows, un même dossier porte "
            "deux noms — la forme courte 8.3 et la forme longue — selon qui le nomme : le même "
            "endroit, deux écritures, et une comparaison qui échoue. Deux "
            "moitiés du programme calculant ce dossier différemment ne se reconnaissaient pas. Il "
            "est désormais rendu sous sa forme canonique.",
            "<b>Un projet non refermé bloquait l'effacement de son dossier.</b> SQLite garde son "
            "fichier ouvert tant qu'on ne le ferme pas. Sous Linux on efface un fichier ouvert "
            "sans broncher ; sous Windows, « The process cannot access the file because it is "
            "being used by another process » — et cet échec masquait l'erreur qui l'avait "
            "précédé. Un projet se ferme maintenant par bloc <code>with</code>, et le fermer deux "
            "fois ne lève plus rien.",
            "<b>Un contrôle qui ne vérifiait plus rien passait pour réussi.</b> "
            "<code>stereo_labels</code> a gagné une troisième valeur de retour ; le contrôle "
            "« PAINS + R/S + E/Z » a commencé à lever une erreur au dépaquetage, et le mécanisme "
            "d'indulgence l'a transformée en avertissement noyé dans le journal de compilation. "
            "Ce contrôle n'a donc rien vérifié pendant plusieurs versions. Les erreurs de "
            "programmation font désormais échouer le test ; seules les différences "
            "d'environnement restent des avertissements.",
            "<b>Une trajectoire trop lourde disparaissait sans un mot.</b> Les fichiers d'un "
            "calcul sont rangés dans le projet depuis la version précédente — mais SQLite refuse "
            "les valeurs de plus d'un gigaoctet, et une trajectoire de dynamique dépasse "
            "couramment cette taille. L'erreur était avalée : le projet se présentait comme "
            "complet en ayant perdu le calcul. Au-delà de 256 Mo, un fichier reste dans le "
            "dossier de travail et le projet garde sa trace — nom et taille — qu'il écrit en "
            "clair dans le dossier reconstitué.",
        ],
    ),
    Release(
        "0.59.0", "2026-12-25",
        "Un fichier .lilian se suffit désormais à lui-même : envoyé seul, il rouvre à l'identique, "
        "images et tracés compris",
        fixed=[
            "<b>Un .lilian envoyé seul arrivait vide.</b> Les fichiers d'un calcul — géométries, "
            "trajectoires, journaux, figures — étaient écrits dans le dossier voisin "
            "« &lt;projet&gt;.lilian.files/ », dont le projet ne gardait que le chemin relatif. "
            "Envoyer « ethanol.lilian » par courriel envoyait donc un fichier qui annonçait des "
            "résultats dont il n'avait pas le contenu : le destinataire voyait la liste des calculs "
            "et rien dedans. Les octets sont maintenant rangés dans le projet lui-même, compressés, "
            "et le dossier de travail est reconstitué au premier accès s'il manque.",
            "<b>Le SDF perdait tout ce qui n'était pas de la chimie.</b> Les molécules étaient "
            "enregistrées en SDF, ou en XYZ sans RDKit. Ces formats décrivent une structure et rien "
            "d'autre : les flèches, les textes, les traits au pinceau, les images importées, les "
            "couleurs et les notes posées sur les atomes disparaissaient à l'enregistrement — sans "
            "message, puisque du point de vue du SDF rien n'était perdu. Un mécanisme réactionnel "
            "revenait sans ses flèches. Un format natif garde tout, images comprises, écrites DANS "
            "le projet plutôt que référencées par un chemin qui n'existe pas chez le destinataire.",
            "<b>Un résidu sans modèle arrêtait la dynamique sans dire lequel.</b> « No template "
            "found » laissait le chercheur devant un calcul mort. Le moteur donne maintenant le "
            "nom, la chaîne, le numéro et la taille de chaque résidu en cause, et une fenêtre "
            "permet de décider lesquels retirer du système — un cofacteur du site actif se garde, "
            "un cryoprotecteur de surface se retire. Les résidus retirés entrent dans le code de "
            "reproductibilité, puisqu'ils changent le système simulé.",
            "<b>La fenêtre de dynamique débordait sous la barre des tâches.</b> Elle s'ouvrait en "
            "1500 × 950 : sur un écran courant, le bas — c'est-à-dire les dernières lignes du "
            "journal, les seules qu'on regarde pendant un calcul — passait derrière la barre. Elle "
            "tient maintenant dans la zone que le système déclare utilisable, et la part laissée au "
            "journal ne dérive plus quand la fenêtre change de taille.",
        ],
        added=[
            "<b>Basculer une configuration d'un double-clic.</b> Quand le dessin donnait "
            "l'énantiomère qu'on ne voulait pas, il fallait effacer la liaison en coin et la "
            "redessiner dans l'autre sens. Un double-clic sur le « R », le « S », le « E » ou le "
            "« Z » affiché bascule la configuration, et la vue 3D suit puisque ce sont les "
            "coordonnées qui changent.",
            "<b>Un seul bouton d'image, « +PIC ».</b> « IMG » et « +IMG » voisinaient, aux noms "
            "presque identiques, et le premier ne servait à rien tant qu'aucune image n'était "
            "posée — c'est pourtant celui qu'on essayait d'abord. « +PIC » importe l'image et passe "
            "à l'outil qui permet de la bouger.",
        ],
    ),
    Release(
        "0.58.0", "2026-12-25",
        "MM-GBSA réparé, une dynamique ne laisse plus qu'un résultat, les figures suivent la langue, "
        "et un rapport final en anglais clôt le calcul",
        fixed=[
            "<b>MM-GBSA comptait le ligand deux fois.</b> MDTraj classe certains noms de résidus "
            "comme protéine — « UNK » en fait partie, et c'est le nom que portent beaucoup de "
            "ligands sortis d'un docking. La trajectoire découpée comptait alors 17 atomes de plus "
            "que sa propre topologie : « xyz must be shape (any, 3237, 3), you supplied "
            "(100, 3254, 3) ». Le plantage n'était que la partie visible : si le ligand compte pour "
            "de la protéine, le « récepteur seul » le contient et la différence d'énergies ne "
            "mesure plus rien — elle aurait rendu un ΔG proche de zéro sans que rien ne le signale.",
            "<b>MM-GBSA ne donnait pas ses paramètres au ligand.</b> Le champ de forces n'y était "
            "bâti qu'avec la protéine : un ligand paramétré par OpenFF pendant la production — "
            "c'est-à-dire tout ligand réel — n'avait plus de modèle, et l'étape s'arrêtait.",
            "<b>La production et l'analyse ne se marquaient pas comme faites.</b> Le marquage était "
            "répété dans chaque branche, et trois l'avaient oublié. Une dynamique menée jusqu'à "
            "l'analyse rouvrait donc en n'ayant retenu que l'équilibrage : la production et "
            "l'analyse semblaient n'avoir jamais eu lieu, alors que leurs fichiers étaient là.",
            "<b>Rouvrir un dossier affichait les réglages par défaut.</b> Une dynamique menée avec "
            "redistribution des masses d'hydrogène et un pas de 4 fs se rouvrait en 2 fs sans "
            "redistribution, et toutes les étapes franchies passaient en « à refaire » avec un "
            "point d'exclamation — le logiciel accusait l'utilisateur d'avoir changé d'avis alors "
            "que c'est lui qui avait oublié.",
            "<b>Les figures étaient toujours dessinées en français.</b> Elles le sont dans un "
            "sous-processus, qui démarrait dans la langue par défaut : les titres peints sur les "
            "images restaient français quelle que soit l'interface — et une figure se télécharge "
            "pour être publiée. La langue voyage désormais avec le travail.",
            "<b>L'onglet « 6 · Images » s'appelle « Figures »</b>, et les 134 textes encore français "
            "du docking QTAIM/MM — vue 3D, figures 2D, dialogues « Personnaliser cette figure » et "
            "leurs titres — sont traduits.",
        ],
        added=[
            "<b>Une dynamique ne laisse plus qu'un seul résultat</b>, et un docking QTAIM/MM aussi. "
            "Chaque étape inscrivait le sien : sept entrées pour un seul travail, un seul dossier, "
            "et plus moyen de savoir lequel rouvrir. L'entrée existante est maintenant mise à jour, "
            "son titre suit l'avancement et son résumé s'enrichit.",
            "<b>Un rapport final en HTML, entièrement en anglais</b>, écrit dès l'analyse et "
            "complété par le MM-GBSA. La page est autonome — ni Internet, ni bibliothèque, ni "
            "Lilian — et s'ouvre dans n'importe quel navigateur, hors ligne. Elle est en anglais "
            "même quand Lilian est en français : c'est un document qui circule.",
            "<b>Une fenêtre de résultats en grand à la fin du calcul</b>, avec un « ? » qui dit "
            "comment chaque chiffre est calculé et un bouton qui enregistre la figure en PNG "
            "600 dpi. C'est la même peinture à l'écran et dans le fichier : ce qu'on publie est ce "
            "qu'on a regardé.",
            "<b>Une seule pose par conformère par défaut</b> dans le docking QTAIM/MM. Neuf poses "
            "par conformère faisaient des dizaines de régions quantiques à calculer pour des "
            "placements qui ne diffèrent souvent que de quelques dixièmes d'ångström.",
        ],
    ),
    Release(
        "0.57.0", "2026-12-25",
        "Les résultats de dynamique portent leur étape, partagent une graine, et l'analyse écarte "
        "vraiment le début de trajectoire qu'on lui demande",
        fixed=[
            "<b>Un code de dynamique ne disait pas quelle étape il décrivait.</b> Une dynamique "
            "conduite pas à pas inscrit un résultat par étape, et les codes de deux étapes du même "
            "calcul ne différaient par rien — même tâche, mêmes réglages. D'un code trouvé dans un "
            "cahier ou un article, on ne pouvait pas dire s'il décrivait la production ou la "
            "minimisation, alors que c'est la première chose à savoir pour le refaire. Le champ "
            "STAGE a été ajouté, relu et expliqué dans le glossaire.",
            "<b>Une graine automatique était retirée au hasard à chaque étape.</b> Avec « graine = 0 », "
            "chaque étape en recevait une différente : les étapes d'un même calcul ne se suivaient "
            "plus, et aucun des codes inscrits ne décrivait l'ensemble — ce à quoi un code sert "
            "pourtant. Elle est désormais tirée une fois et gardée dans le dossier de travail, où "
            "la suite du calcul la retrouve même après avoir quitté le logiciel.",
            "<b>« Écarter les premières nanosecondes » ne faisait rien, en silence.</b> Le nombre "
            "d'images à écarter était déduit de l'axe du temps du fichier DCD — or un DCD relu "
            "annonce souvent une picoseconde par image, quelle que soit la simulation. Le calcul "
            "donnait donc un nombre d'images souvent plus grand que la trajectoire entière, et "
            "n'écartait rien. Une moyenne prise sur une période encore en équilibrage est fausse "
            "pour une raison étrangère au ligand, et rien à l'écran ne le laissait voir. L'écart "
            "réel entre images est maintenant calculé depuis les réglages, et un écart plus long "
            "que la trajectoire est dit au lieu d'être tu.",
        ],
        added=[
            "<b>L'arithmétique de MM-GBSA est séparée du calcul des énergies</b>, donc vérifiable : "
            "moyenne, écart-type corrigé, erreur-type et conversion en kcal se contrôlent "
            "désormais sur des nombres connus. Un facteur 4,184 à l'envers ou un écart-type non "
            "corrigé ne se verrait sur aucune trajectoire, et fausserait tous les classements de "
            "ligands.",
            "<b>Quarante-trois tests de dynamique</b>, dont l'analyse et MM-GBSA exécutés pour de "
            "bon : écart quadratique nul après superposition d'une translation d'ensemble, "
            "déplacement du ligand retrouvé au millième de nanomètre, seuil de contact respecté, "
            "et vérification qu'une dynamique comme un docking QTAIM/MM inscrivent un résultat "
            "rouvrable muni de son code.",
        ],
    ),
    Release(
        "0.56.0", "2026-12-24",
        "Un résultat rouvert montre ses résultats, un code de docking dessine sa molécule, et les "
        "dérivés de la dynamique se mènent pas à pas",
        fixed=[
            "<b>Rouvrir un calcul n'affichait que la page de réglages.</b> `restore` laissait "
            "échapper ses exceptions : le panneau était montré d'abord, puis l'affichage "
            "s'interrompait sur un champ d'une forme inattendue. On obtenait la page de réglages, "
            "sans résultat et sans message — l'apparence exacte d'un travail perdu, alors qu'il est "
            "intact sur le disque. Ce qui peut s'afficher s'affiche désormais, et ce qui a échoué "
            "est écrit noir sur blanc, avec le dossier où les fichiers se trouvent toujours.",
            "<b>Un code de docking ne dessinait pas sa molécule.</b> La branche du docking rendait "
            "la main avant la ligne qui dessine : on fournissait les coordonnées et il fallait "
            "ensuite les dessiner soi-même, alors que le docking part précisément de la molécule de "
            "l'éditeur. Le message annonce maintenant ce qui a été fait au lieu de réclamer ce "
            "qu'on vient de donner.",
            "<b>Demander « dynamique classique » rouvrait la fenêtre de l'umbrella.</b> Le menu "
            "ouvrait la conduite par étapes SANS remettre la tâche : la liste gardait celle "
            "d'avant. Le menu disait une chose, la fenêtre en montrait une autre, et rien "
            "n'indiquait laquelle faisait foi. La tâche est posée avant l'ouverture, et l'accord "
            "entre la fenêtre et la tâche tient en un seul endroit — c'est ce qui empêche un "
            "troisième chemin de l'oublier à son tour.",
            "<b>Des charges enregistrées en simple liste</b> — fichier ancien ou écrit à la main — "
            "interrompaient tout l'affichage.",
        ],
        added=[
            "<b>SMD, umbrella sampling et PMF ne se mènent plus que pas à pas.</b> Choisir l'une de "
            "ces tâches ouvre directement la fenêtre d'étapes. Les offrir des deux façons obligeait "
            "à régler le tirage à deux endroits sans dire lequel faisait foi ; et les lancer d'un "
            "bloc, c'est découvrir au bout de plusieurs heures que la préparation était fautive.",
        ],
    ),
    Release(
        "0.55.0", "2026-12-24",
        "La reproductibilité fonctionne pour de bon, un projet rouvre sur la session où l'on "
        "travaillait, et SMD, umbrella sampling et PMF se conduisent pas à pas",
        fixed=[
            "<b>Aucun code xtb ne s'appliquait.</b> L'onglet Reproducibility levait « not enough "
            "values to unpack (expected 6, got 5) » : six noms étaient dépaquetés depuis une entrée "
            "de niveau qui en compte cinq — c'est d'ailleurs ainsi qu'elle est lue dix lignes plus "
            "haut. Aucune des six variables n'était ensuite utilisée : la ligne ne calculait rien "
            "et ne faisait que planter, pour le moteur le plus employé.",
            "<b>Un code rejouait une autre tâche que celle qu'il annonçait.</b> Défaut plus grave "
            "que le précédent, parce qu'il était muet : la tâche est dérivée des mots-clés cochés, "
            "si bien qu'un « OPTFREQ » repartait en simple « opt » sans un mot. Le code coche "
            "désormais les mots-clés qui PRODUISENT sa tâche, et un test vérifie qu'appliquer un "
            "code puis le réémettre rend exactement le même.",
            "<b>Un projet rouvrait toujours sur sa première session.</b> La liste des résultats "
            "étant propre à une session, rouvrir un projet où l'on avait travaillé ailleurs "
            "présentait une liste vide : les calculs étaient dans le fichier, mais rien ne les "
            "montrait, et la seule conclusion possible était qu'ils n'avaient pas été enregistrés. "
            "La session affichée est maintenant notée dans le projet — sans le marquer modifié, "
            "car choisir une session n'est pas un travail.",
            "<b>Un compte d'atomes faux annonçait « ligne XYZ invalide ».</b> Le défaut n'était pas "
            "la ligne mais le nombre annoncé ; le message le dit à présent, ce qui évite de "
            "chercher une faute de frappe inexistante.",
        ],
        added=[
            "<b>SMD, umbrella sampling et PMF se conduisent pas à pas</b>, comme la dynamique "
            "classique. La conduite pas à pas montrait les étapes de la MD quelle que soit la tâche "
            "et imposait « task = md » en dur : demander un SMD puis l'ouvrir donnait la même "
            "fenêtre, et lançait une MD — le tirage n'était pas caché quelque part, il n'existait "
            "pas sur ce chemin. Chaque tâche a désormais ses étapes et ses réglages : groupes, "
            "vitesse, ressort et distance pour le tirage ; bornes, fenêtres et raideur pour "
            "l'umbrella ; classes et tolérance pour le PMF.",
            "<b>Le PMF se reconstruit sans refaire les fenêtres.</b> Elles sont enregistrées dans "
            "le dossier de travail : changer le nombre de classes — un réglage de lecture, pas de "
            "calcul — ne coûte plus des heures de dynamique.",
            "<b>Les coordonnées seules suffisent</b> dans la zone XYZ de l'onglet Reproducibility. "
            "Le nombre d'atomes se compte et le commentaire ne sert à rien : les redemander "
            "revenait à faire saisir ce qui se déduit. Un en-tête collé avec le reste reste "
            "accepté, et son compte toujours vérifié.",
            "<b>Un code collé peut porter sa ponctuation.</b> Recopié depuis une phrase, un article "
            "ou un courriel, il arrive suivi du point, de la parenthèse ou des guillemets qui la "
            "fermaient. Ces caractères ne peuvent appartenir à aucun champ : ils sont ôtés, et un "
            "code réellement abîmé est toujours refusé.",
        ],
    ),
    Release(
        "0.54.0", "2026-12-24",
        "Une dynamique conduite par étapes laisse enfin des traces : le bon dossier, un point de "
        "reprise, et un résultat inscrit dans le projet",
        fixed=[
            "<b>Le dossier de résultats désigné n'était pas celui qui travaillait.</b> Il n'était "
            "résolu qu'à l'ouverture de la fenêtre, puis sur « editingFinished » du champ — or "
            "« Parcourir… » remplit le champ par programme, ce qui n'émet pas ce signal. Une "
            "production entière se déroulait donc dans un dossier temporaire, et le dossier choisi "
            "restait vide. Le chemin est maintenant relu au moment du lancement, quelle que soit la "
            "façon dont il a été indiqué, et le journal l'écrit en clair à chaque étape.",
            "<b>L'étape « Analyse » relançait une production complète.</b> « analysis » manquait "
            "dans la liste des étapes de l'aiguillage : la branche qui lui correspond était du code "
            "mort, et l'étape filait vers « task = md ». Changer un seuil de contact coûtait donc "
            "des heures de dynamique — et écrasait au passage la trajectoire qu'on voulait "
            "analyser. Un test relie désormais la liste des étapes offertes à celles que le moteur "
            "sait traiter, pour qu'aucune autre ne puisse filer de la même façon.",
            "<b>Une étape terminée ne s'inscrivait nulle part.</b> Seul le mode « d'un coup » "
            "enregistrait un résultat ; la conduite par étapes — la seule façon raisonnable de "
            "mener une production de plusieurs heures — n'en laissait aucun. Les fichiers étaient "
            "sur le disque, mais plus rien dans Lilian ne s'y rapportait, et rouvrir le projet ne "
            "montrait rien. Chaque étape réussie est maintenant inscrite avec son code de "
            "reproductibilité et son dossier ; un échec ne l'est pas, et l'inscription ne peut pas "
            "faire échouer le calcul.",
        ],
        added=[
            "<b>Un point de reprise pendant les étapes longues.</b> Il n'y en avait aucun : une "
            "production coupée — machine éteinte, coupure, fenêtre fermée — ne laissait rien de "
            "reprenable, alors que c'est l'étape qui dure des heures. Un état binaire complet est "
            "désormais réécrit à intervalle régulier dans un fichier unique, donc à coût disque "
            "borné.",
            "<b>Le débit en nanosecondes par jour, pendant la course.</b> Il n'était annoncé qu'une "
            "fois l'étape finie, quand il ne sert plus à décider. C'est la mesure que l'on compare "
            "d'une machine à l'autre : la voir dès les premières minutes dit tout de suite si la "
            "plateforme choisie est la bonne.",
            "<b>Chaque étape dit ce qu'elle a écrit.</b> Le dossier de travail est relu en "
            "terminant, et son contenu listé avec la taille de chaque fichier — ou, s'il est vide, "
            "un avertissement franc. « Rien n'est sauvegardé » appelle une réponse vérifiable.",
        ],
    ),
    Release(
        "0.53.0", "2026-12-24",
        "Les journaux des moteurs cessent d'être français : les entrées à trous des dictionnaires "
        "servent enfin, et les programmes des sous-processus sont relevés",
        added=[
            "<b>La version de Vina est demandée au moteur.</b> La colonne « Version » de l'onglet "
            "Info portait « vina.exe (exécutable embarqué) » : un nom de fichier, qui ne dit pas "
            "quelle version a produit un résultat — c'est pourtant ce qu'on vient y chercher pour "
            "écrire une partie expérimentale. Vina est maintenant interrogé avec « --version », "
            "comme smina l'était déjà.",
            "<b>La colonne « Source » porte la référence à citer.</b> Elle portait un lien nommé "
            "« source ». Une adresse de dépôt ne se recopie pas dans une bibliographie : à la "
            "place figurent l'auteur, la revue et l'année, et l'adresse seulement pour les "
            "logiciels sans article, écrite en clair pour qu'on puisse la recopier.",
            "<b>La page de reproductibilité est traduite.</b> Les 212 libellés du glossaire des "
            "codes de calcul — c'est la page qu'on ouvre pour relire un code trouvé dans un "
            "article — étaient restés français, donc inutiles à leurs lecteurs.",
            "<b>La console de la dynamique occupe un tiers de la fenêtre</b> au lieu d'un "
            "cinquième. À cinq ou six lignes, on voyait la dernière, pas le déroulement d'une "
            "préparation, qui écrit une ligne par étape — c'est pourtant pendant cette attente "
            "qu'on la regarde.",
        ],
        fixed=[
            "<b>Les entrées à trous des dictionnaires ne servaient à rien.</b> Elles sont écrites "
            "« densité %s : terme nucléaire avec %s », alors que les moteurs journalisent la "
            "phrase une fois le « % » appliqué : la recherche par égalité ne pouvait jamais "
            "aboutir. Chaque gabarit est désormais relu comme un motif — le texte fixe doit "
            "correspondre, les trous capturent les valeurs, et celles-ci sont remises à leur place "
            "dans la phrase anglaise. 327 entrées, dans tous les moteurs, deviennent effectives.",
            "<b>Les programmes des sous-processus échappaient à tous les relevés.</b> "
            "« md/worker_src.py » et deux autres portent leur code dans un littéral de plusieurs "
            "centaines de lignes : les scanners y voyaient une seule chaîne et annonçaient zéro "
            "message français, alors que la dynamique l'était de bout en bout. Ces littéraux sont "
            "maintenant relus comme du code ; 76 messages ont été traduits, et un test interdit "
            "que ce compte remonte.",
            "<b>Le journal de la dynamique s'affichait sans traduction.</b> Le docking, le "
            "criblage et le quantique traduisaient déjà leurs lignes à l'arrivée ; la dynamique "
            "était la seule à les afficher telles quelles. Les journaux relus d'anciens calculs "
            "sont traduits du même coup.",
            "<b>Les rapports de fin d'étape et l'avertissement d'enchaînement</b> — « l'étape … "
            "n'est pas encore passée », « Système construit » — restaient français.",
            "<b>Un pourcentage écrit en français était pris pour une conversion.</b> « 29 % de "
            "volume » contient « % d » : l'analyseur de format y voyait un trou et découpait la "
            "phrase au mauvais endroit. Le drapeau espace, que le code n'emploie nulle part, a été "
            "retiré de la classe.",
            "<b>La source de smina désignait un fork.</b> Le dépôt GitHub trouvé se déclare "
            "lui-même « private fork of Smina code » et renvoie au projet d'origine ; c'est "
            "celui-ci qui est maintenant cité.",
        ],
    ),
    Release(
        "0.52.0", "2026-12-24",
        "Chaque méthode est éprouvée de bout en bout, et l'anglais est mesuré là où il se voit : "
        "à l'écran",
        added=[
            "<b>Un essai par méthode, du panneau jusqu'au fichier.</b> Quantique xtb, quantique "
            "PySCF, scan, RMN, docking Vina, docking smina, criblage avec docking dedans, dock "
            "QTAIM/MM : chacun est lancé par son panneau, avec le moteur remplacé à sa frontière "
            "la plus basse. Tout ce qui vient avant et après — préparation, lecture de la sortie, "
            "affichage, tableau, code de reproductibilité — s'exécute pour de vrai. Les "
            "substituts rendent la molécule qu'on leur donne, et non une molécule mémorisée : un "
            "substitut infidèle ferait passer des tests sans rien garantir.",
            "<b>Un cinquième relevé d'anglais, qui part de la source et ne présume rien.</b> Les "
            "quatre premiers suivaient chacun un chemin et annonçaient tous zéro ; celui-ci "
            "relève toute chaîne passée à un appel qui peut la montrer, reconstitue la phrase "
            "telle qu'elle sera lue, et la soumet au traducteur. Il a trouvé 186 textes, puis 117 "
            "de plus une fois qu'il a su regarder DANS les enrobages — car un texte enrobé sans "
            "entrée au dictionnaire reste français sans rien signaler.",
            "<b>Un cliquet sur le français visible.</b> Un relevé qui ouvre les fenêtres et lit "
            "jusqu'aux infobulles des widgets imbriqués compte ce qu'un utilisateur a réellement "
            "sous les yeux — et ce compte n'est pas zéro. Il est inscrit dans les tests, et il "
            "lui est interdit de remonter.",
        ],
        fixed=[
            "<b>Plus de 640 textes passés à l'anglais</b> : les modèles de message dont la valeur "
            "était insérée avant traduction, le catalogue des méthodes et des bases, les blocs de "
            "criblage, les étapes de dynamique, les champs de forces, les solvants, et les "
            "intitulés de la bibliographie. Les guillemets français des références deviennent "
            "anglais dans la page anglaise ; les citations elles-mêmes se recopient à "
            "l'identique, puisque les traduire les rendrait fausses.",
            "<b>Un message de diagnostic restait figé dans la langue où il avait été produit</b> "
            "— il était traduit AVANT d'être mis en cache. Le texte d'origine est désormais "
            "gardé, et la traduction se fait à l'affichage.",
            "<b>Vingt-quatre entrées de dictionnaire étaient tronquées</b>, avec la traduction "
            "complète en face : appliquées, elles auraient fait échouer un formatage. Un contrôle "
            "compare maintenant les marques de format des deux côtés de chaque entrée.",
            "<b>Quatre textes avaient été abîmés par ma propre réécriture</b> : un « _tr( » "
            "inséré à l'intérieur d'une f-string s'y écrit comme des caractères ordinaires, et le "
            "fichier reste pourtant valide — la corruption passe toutes les vérifications "
            "automatiques et ne se voit qu'en lisant le résultat.",
            "<b>Deux outils de relevé mentaient.</b> L'un gardait une copie vieillie de son "
            "détecteur et annonçait 85 textes français qui étaient déjà traduits ; l'autre "
            "n'examinait que les morceaux d'un message au lieu de la phrase assemblée, et "
            "annonçait zéro alors que neuf sur onze l'étaient encore.",
        ],
    ),
    Release(
        "0.51.0", "2026-12-24",
        "On peut désormais n'analyser QUE le QTAIM/MM, à partir d'un complexe déjà formé — sans "
        "refaire un docking dont on ne voulait pas",
        added=[
            "<b>Analyser une pose qu'on a déjà.</b> À partir d'un PDB contenant la protéine ET le "
            "ligand — un docking fait ailleurs, une structure cristallographique, une image tirée "
            "d'une trajectoire — Lilian lit la pose au lieu de la calculer, et n'exécute que "
            "l'analyse. Tout l'aval est le code habituel : les résultats se comparent donc sans "
            "réserve à ceux de la voie complète.",
            "<b>Les hydrogènes manquants sont ajoutés, et c'est dit.</b> Une structure "
            "cristallographique n'en porte presque jamais, et ce sont eux qui portent les liaisons "
            "hydrogène, c'est-à-dire l'essentiel de ce qu'une analyse QTAIM mesure. Le récepteur "
            "est protoné au pH choisi ; le ligand, à partir de son SMILES, sans qu'aucun atome "
            "lourd ne bouge. Quand cela ne peut pas se faire, Lilian le dit et explique ce que "
            "cela change sur les énergies, au lieu de rendre une analyse qui aurait l'air normale.",
            "<b>Rouvrir un calcul xtb antérieur à la version 0.49.</b> Ces calculs n'ont pas de "
            "fichier de résultat — Lilian n'en écrivait pas encore pour xtb. Le résultat est "
            "reconstitué depuis la sortie du moteur, et présenté comme tel.",
        ],
        changed=[
            "<b>Les figures QTAIM/MM ne portent plus d'explication de méthode.</b> Une figure se "
            "télécharge pour être publiée : cette phrase appartient à la légende de l'article. Ce "
            "qui reste sur l'image est ce qu'il faut pour la lire — titre, clé des couleurs, et ce "
            "qui a été écarté. L'explication est dans « Comment lire ces figures », et un réglage "
            "la remet sur la figure pour qui la veut. La hauteur suit maintenant le contenu, sans "
            "la bande blanche qui obligeait à recadrer.",
            "<b>Un double-clic ne relance plus rien.</b> Sur un résultat sans dossier, le code de "
            "reproductibilité était appliqué d'office, ce qui lançait un nouveau calcul : on "
            "demandait à voir, et on déclenchait des heures de travail. Lilian demande maintenant.",
        ],
        fixed=[
            "<b>Les versions manquantes du tableau Info.</b> Les noms pointés (OpenFF Toolkit) "
            "étaient lus par <code>__import__</code>, qui rend le paquet racine ; et les paquets "
            "sans attribut de version (PDBFixer, TinyDB, validators, importlib_resources) "
            "n'étaient lus par rien. Les uns et les autres affichaient « ? » alors qu'ils étaient "
            "installés. Les outils de compilation, eux, le disent franchement plutôt que « ? » : "
            "ils ne sont plus là quand le logiciel tourne.",
            "<b>OpenMM et PDBFixer déclarés absents alors que la dynamique moléculaire "
            "tournait.</b> Deux causes. La sonde de versions s'exécutait SANS le préambule qui "
            "déclare les dossiers de DLL : sous Windows, ces deux paquets-là échouent alors à "
            "l'import bien que les fichiers soient présents. Et la recherche d'un paquet ne "
            "regardait qu'un seul endroit, sous un seul nom ; elle interroge maintenant aussi les "
            "métadonnées d'installation, et un import réussi l'emporte désormais sur un dossier "
            "introuvable.",
            "<b>La colonne « Role in Lilian » était française</b> — vingt-huit lignes, au seul "
            "endroit du logiciel où l'on cherche quoi citer dans un article. Les rôles, les "
            "auteurs, les licences et les noms de composants ont leur version anglaise, et un test "
            "échoue si un logiciel est ajouté sans la sienne.",
            "<b>Le bouton de verrouillage restait français en 2D comme en 3D</b> : le « ✕ » collé "
            "devant « Verrouillée » en faisait une chaîne distincte, qui n'avait pas de traduction.",
            "<b>La réouverture d'un calcul.</b> Le message d'échec affirmait que le calcul n'était "
            "« probablement jamais allé à son terme » — ce qui accusait le calcul alors que c'est "
            "le logiciel qui n'avait rien écrit. Il dit maintenant ce que le dossier contient. Les "
            "messages de réouverture étaient en outre entièrement français, le chemin étant soudé "
            "à la phrase avant toute traduction.",
            "<b>Dix messages de journal des moteurs</b> restaient français, soudés à leurs valeurs. "
            "Et l'outil qui les relevait n'examinait que les morceaux au lieu de la phrase "
            "assemblée : il annonçait zéro alors que neuf sur onze l'étaient encore.",
        ],
    ),
    Release(
        "0.50.0", "2026-12-24",
        "Le rapport d'incident et le diagnostic des moteurs passent à l'anglais — c'est le premier "
        "texte qu'on envoie quand quelque chose ne marche pas, souvent à quelqu'un qui ne parle "
        "pas français",
        added=[
            "<b>Le rapport d'incident est traduit.</b> Il était resté entièrement français alors "
            "que c'est précisément le texte qu'on colle dans un message pour demander de l'aide : "
            "le laisser dans une seule langue revenait à demander à l'autre de deviner. "
            "L'alignement des colonnes est refait APRÈS traduction, car les libellés portaient "
            "leurs espaces dans le texte même et n'ont plus la même longueur une fois traduits.",
            "<b>Le diagnostic des moteurs est traduit lui aussi</b> — c'est la partie du rapport "
            "qui donne la réponse dans la moitié des cas : où Lilian cherche ses moteurs, "
            "lesquels il trouve, et ce que contient le dossier.",
            "<b>Des tests qui font marcher le logiciel</b>, et non qui relisent son code : un "
            "calcul mené jusqu'au bout puis rouvert par un double-clic, un renommage par son "
            "bouton, de vrais clics de souris dans la vue 3D, une figure choisie dans la liste, "
            "les pixels du diagramme NCI. Chacun a été vérifié en REMETTANT le défaut en place, "
            "pour s'assurer qu'il le voit encore — un test qui passe quoi qu'on fasse ne "
            "garantit rien.",
        ],
        fixed=[
            "<b>Deux messages de journal étaient soudés à leurs valeurs</b> par une f-string (la "
            "reprise d'un criblage, l'échec d'un conformère en RMN) : le texte fixe et les "
            "nombres ne faisaient qu'un, et rien ne pouvait être traduit sans être recollé de "
            "travers.",
            "<b>Un relevé de traduction faussé.</b> L'outil de vérification gardait une copie "
            "vieillie de son détecteur, dont la liste de mots contenait « docking », « ligand » "
            "et « transmittance » — des mots qui s'écrivent pareil en anglais. Il signalait donc "
            "85 textes déjà traduits comme du travail restant, ce qui est le sens le plus "
            "coûteux d'un relevé faux : celui qui fait chercher un défaut là où il n'y en a pas.",
        ],
    ),
    Release(
        "0.49.0", "2026-12-24",
        "L'interface est anglaise DÈS LE PREMIER AFFICHAGE — elle s'affichait en français puis "
        "basculait, et ce n'était pas un raté d'ici ou là mais le mécanisme même",
        added=[
            "<b>La traduction se fait à la SOURCE.</b> Les méthodes de Qt qui posent du texte — "
            "les constructeurs compris, qui écrivent sans passer par <code>setText</code> — sont "
            "enrobées une fois pour toutes, si bien qu'un texte français ne peut plus être posé. "
            "Il n'y a donc plus rien à rattraper, et la repasse périodique a disparu.",
            "<b>Un clic dans le vide abandonne la sélection en 3D</b>, quel que soit l'outil, et "
            "changer d'outil aussi. L'outil « sélection » le faisait déjà, les autres non : on "
            "cliquait à côté pour laisser tomber, et les atomes restaient surlignés — parfois "
            "jusqu'au geste suivant, qui s'appliquait à eux. Maj reste l'exception, puisque c'est "
            "le geste qui ajoute à une sélection.",
            "<b>Un bouton « Renommer… » et un bouton « Rouvrir » sous la liste des résultats.</b> "
            "F2 et le clic droit existaient, et c'est justement le problème : un raccourci qu'on "
            "ne connaît pas et un menu qu'on n'ouvre pas sont invisibles. Au bout de dix calculs "
            "nommés « xtb opt --gfn 2 », la liste n'aide plus à s'y retrouver — et c'est "
            "précisément là qu'on cherche comment les renommer.",
            "<b>Un seul texte pour lire TOUTES les figures du docking QTAIM/MM</b>, au lieu d'une "
            "fiche par figure. Comparer deux cartes qu'on regarde côte à côte demandait d'ouvrir, "
            "lire, fermer, changer de figure et rouvrir.",
        ],
        fixed=[
            "<b>L'interface s'affichait en français, puis basculait en anglais.</b> Les fenêtres "
            "étaient traduites à leur affichage, et une repasse toutes les neuf cents "
            "millisecondes rattrapait ce qui avait été écrit depuis : une étiquette d'état, un "
            "titre recalculé, une cellule remplie après coup. Tout texte posé après l'ouverture "
            "apparaissait donc en français, restait ainsi jusqu'à une seconde, puis changeait. Sur "
            "un panneau qui s'actualise en marchant, le texte vacillait en permanence. Repasser "
            "plus souvent aurait été le même défaut, en plus rapide.",
            "<b>Un morceau de traduction coupait des phrases sans rapport.</b> « contient » venait "
            "du tableau des moteurs, et il transformait « le dossier existe mais ne contient pas "
            "de fichier de résultat » en « ne <i>artifact holds</i> pas de fichier de résultat ». "
            "Un morceau ne sait pas d'où vient le texte qu'il coupe : le texte d'interface ne se "
            "traduit plus que sur correspondance EXACTE, de sorte qu'un texte inconnu — un chemin, "
            "un nom de molécule, une valeur — traverse intact. Les morceaux restent pour les "
            "lignes de journal, qui en ont besoin, et les plus généraux ont été retirés.",
            "<b>Aucun calcul xtb ne pouvait être rouvert.</b> Seul PySCF écrivait "
            "<code>result.json</code>, parce que son script de travail le produit lui-même. Tout "
            "calcul xtb — la plus grande partie de ce qu'on lance, puisque GFN2 est le moteur "
            "rapide — n'en laissait aucun, et la réouverture répondait que le calcul n'était "
            "probablement pas allé à son terme. C'était faux, et c'est ce qui rendait le message "
            "si déroutant. Le résultat est désormais écrit par tous les moteurs, sans ses grilles "
            "volumiques, qui vivent déjà à côté en <code>.npy</code>.",
            "<b>La fiche d'une figure montrait celle d'une autre.</b> La clé était déduite du RANG "
            "de la ligne choisie ; or la liste commence par deux entrées interactives quand le "
            "travail de figures existe, si bien que le rang était décalé de deux — et le décalage "
            "dépendait de cette présence, ce qui le rendait intermittent. Cliquer sur « Carte de "
            "densité » donnait la fiche de la troisième figure, et « personnaliser » ouvrait les "
            "réglages d'une autre. La clé est maintenant rangée dans l'élément lui-même.",
            "<b>Deux journaux à l'écran pendant un scan, et celui du bas restait à la fin.</b> Les "
            "deux vues existent parce qu'on ne regarde pas au même endroit selon ce qu'on fait, "
            "mais elles étaient affichées ensemble : le même texte deux fois, et deux cents pixels "
            "pris sur la courbe. Elles reçoivent toujours toutes deux les lignes — basculer de "
            "l'une à l'autre ne doit pas montrer un journal tronqué — mais une seule est visible à "
            "la fois.",
            "<b>Le quadrillage du diagramme NCI a été retiré.</b> On n'y relève pas de valeurs : "
            "on y regarde la forme des pointes et leur couleur. Les traits traversaient un nuage "
            "de plusieurs milliers de points dont beaucoup sont pâles, et s'y confondaient. Les "
            "graduations restent, sous forme de courtes marques sur le cadre.",
            "<b>Les onglets se cherchaient par leur libellé affiché.</b> "
            "<code>tabText(i) == \"Résultats\"</code> ne pouvait marcher qu'en français, et rien "
            "ne le disait : en anglais la recherche ne trouvait rien et la construction du panneau "
            "quantique s'arrêtait net. Ils se repèrent par leur widget, qui ne change pas de nom "
            "avec la langue.",
            "<b>Ce qui restait en français</b> : les catalogues AIR et BIO et leurs sous-"
            "catégories, « Structure verrouillée », les deux couples du scan, les flèches de "
            "réaction, les noms de solvants, les notes des niveaux de calcul, les aides des blocs "
            "de criblage, le tableau des moteurs, et les messages que les moteurs écrivent pendant "
            "un calcul.",
        ],
    ),
    Release(
        "0.48.0", "2026-12-23",
        "La version anglaise est en anglais — 884 textes y étaient restés en français, parce que "
        "le test ne regardait qu'une fenêtre sur dix",
        added=[
            "<b>Toute l'interface en anglais.</b> Le test de traduction ouvrait la fenêtre "
            "principale, parcourait les widgets VISIBLES, et s'arrêtait là : un onglet non "
            "sélectionné, un panneau jamais ouvert, une info-bulle n'étaient jamais examinés. "
            "C'est exactement là que tout le français était resté. En ouvrant chaque panneau et en "
            "lisant aussi ce qui est caché, il en restait <b>884</b> : le dock QTAIM/MM presque "
            "entier, le calcul quantique, la dynamique, le criblage, les deux catalogues du dessin "
            "2D, l'onglet Info et les moteurs.",
            "<b>Trois familles de textes échappaient au parcours des widgets</b>, et chacune a "
            "maintenant son filet. Le texte <b>peint</b> (<code>drawText</code>) n'est le texte "
            "d'aucun widget : il est tracé à chaque repeinture, et c'est là que vivaient les axes "
            "des spectres — « Transmittance », « Nombre d'onde ». Les <b>chaînes de format</b> "
            "(« %d poses retenues ») produisent un texte différent à chaque appel : seul le format "
            "peut figurer dans un dictionnaire, et il est donc traduit avant d'être rempli. Les "
            "<b>messages de journal</b>, enfin, sont écrits depuis une centaine d'endroits dans "
            "<code>screen/</code>, <code>dock/</code>, <code>qm/</code> et <code>nmr/</code> : ils "
            "convergent tous vers les puits de journal de l'interface, où ils sont traduits d'un "
            "seul endroit. Le prochain message ajouté suivra le même chemin.",
            "<b>Trois scanners, et non trois relectures.</b> Un relevé à la main aurait raté la "
            "moitié des textes et n'aurait rien dit du suivant. Les trois parcourent "
            "respectivement les widgets de tous les panneaux, les appels de peinture, et les "
            "messages de journal ; ils sont devenus les tests du lot, et un texte français ajouté "
            "demain les fera échouer.",
            "<b>Le docking QTAIM/MM apparaît dans « Results ».</b> Sa fenêtre était la seule à ne "
            "recevoir aucun collecteur de résultats : le calcul le plus long du logiciel était le "
            "seul dont il ne restait aucune trace dans le projet. Un double-clic le rouvre, et la "
            "galerie se remplit <b>depuis le disque</b> — les figures y sont déjà, il n'y a aucune "
            "raison de refaire une heure d'analyse pour les revoir.",
            "<b>Les graduations des axes du scan suivent l'étendue balayée.</b> Elles étaient "
            "figées à 0,5 Å et à 50 kJ/mol, ce qui est juste pour l'étendue qu'on avait en tête en "
            "l'écrivant et faux pour les autres : un scan de 2,5 à 1,5 Å ne pouvait donner que "
            "trois traits, et une barrière de 20 kJ/mol aucune graduation du tout. Le pas est "
            "choisi parmi des valeurs qu'un lecteur reconnaît au premier coup d'œil — 1, 2, 2,5 et "
            "5, et leurs multiples par une puissance de dix.",
        ],
        fixed=[
            "<b>RDKit, PySide6, NumPy et SciPy affichaient « ? » au lieu de leur version.</b> "
            "<code>versions()</code> n'interrogeait que le python des MOTEURS, et il n'y a ni "
            "NumPy ni PySide6 là-dedans : ce sont les paquets de l'application. Ils se lisent "
            "maintenant dans le processus même de Lilian, sans sous-processus — donc "
            "instantanément, et même quand les moteurs ne sont pas construits, c'est-à-dire "
            "précisément quand on ouvre Info pour comprendre pourquoi. PySide6 n'avait en outre "
            "aucune entrée dans la table des clés, et celle d'OpenFF Toolkit portait un tiret là "
            "où le paquet a un point.",
            "<b>La figure NCI manquait sans laisser de trace.</b> Elle était la seule gardée par "
            "un <code>if \"nci\" in want:</code> écrit à la main au lieu de passer par le "
            "garde-fou commun. Or cette liste vaut <code>None</code> quand on demande TOUTES les "
            "figures : <code>\"nci\" in None</code> lève alors une erreur, et comme elle "
            "survenait AVANT le try/except qui consigne les échecs, le processus de la figure "
            "mourait sans que rien ne soit inscrit. La figure la plus attendue d'une étude "
            "d'interface était donc absente, en silence, exactement dans le cas « produis tout ».",
            "<b>Le fond du diagramme NCI n'est plus teinté.</b> Les bandes bleue, verte et rouge "
            "inondaient tout le fond pour dire où sont les trois domaines — ce que la couleur des "
            "POINTS dit déjà, à partir du même signe de λ₂. Le fond répétait donc la figure en "
            "plus pâle tout en écrasant le nuage, qui est ce qu'on vient regarder. Fond blanc par "
            "défaut, comme les diagrammes publiés ; l'option reste, pour qui la veut.",
            "<b>Le double-clic sur un résultat ne le rouvrait pas.</b> Deux défauts dans trois "
            "lignes. Le premier : tout était sous <code>if r.get(\"code\")</code>, si bien qu'un "
            "résultat sans code de reproductibilité ne faisait STRICTEMENT RIEN — ni message, ni "
            "refus. Le second, plus trompeur : les DEUX signaux partaient, le résultat se rouvrait "
            "puis le code était appliqué par-dessus, ce qui remet les réglages et peut remplacer "
            "la molécule dessinée. La réouverture marchait donc, et était défaite dans la foulée.",
            "<b>Renommer un résultat ne faisait rien, le supprimer plantait.</b> Les deux "
            "lisaient la donnée attachée à la ligne comme un identifiant, alors que c'est le "
            "DICTIONNAIRE complet du résultat : le renommage cherchait une ligne dont "
            "l'identifiant serait un dictionnaire, n'en trouvait aucune et sortait en silence — on "
            "croyait le menu décoratif ; la suppression, elle, levait une TypeError.",
            "<b>L'optimisation de la vue 3D refaisait la molécule au lieu de la relaxer.</b> Elle "
            "replongeait seize conformères depuis le dessin 2D, gardait le plus bas et le "
            "superposait sur la position d'arrivée : la conformation posée à la main était perdue, "
            "la liste des atomes réordonnée — donc toute sélection ou contrainte repérée par "
            "numéro désignait ensuite autre chose — et, sans dessin 2D, le résultat n'avait plus "
            "de rapport avec ce qui était à l'écran. Elle minimise désormais la géométrie actuelle "
            "en MMFF94, sans rien réordonner : une chaîne de six carbones passe de 1,785 ± 0,733 Å "
            "à 1,525 ± 0,004 Å en 14 ms, dix fois plus vite qu'avant. <b>Et elle dit ce qu'elle a "
            "fait</b> : sans compte rendu, un échec de paramétrage retombait en silence sur les "
            "ressorts, qui ne corrigent presque rien, et le bouton paraissait ne rien faire.",
            "<b>Le journal du scan restait affiché après la fin du calcul.</b> Deux défauts d'un "
            "coup : il se lisait en double, puisque celui du bas est là aussi, et ses cent douze "
            "pixels étaient pris sur la courbe — c'est-à-dire sur la seule chose qu'on regarde une "
            "fois le scan terminé.",
            "<b>Quitter sans enregistrer demandait deux clics.</b> Une seconde boîte s'ouvrait "
            "pour dire que les dossiers de calcul restaient sur le disque : la réponse à une "
            "question qu'on n'avait pas posée, au moment où l'on en avait le moins envie. La "
            "première boîte le dit maintenant d'avance en une ligne, et les chemins sont écrits "
            "dans un fichier à côté des calculs.",
            "<b>Un texte indenté n'était jamais traduit.</b> Les explications des réglages de "
            "figure sont alignées sous leur case par huit espaces ; la correspondance étant "
            "exacte, la même phrase traduite ailleurs ne se retrouvait plus — et le texte du "
            "dictionnaire paraissait pourtant identique, à huit espaces invisibles près. "
            "L'indentation est retirée pour chercher, puis remise telle quelle.",
            "<b>« Info → Moteurscalcul… »</b> : un reste du renommage de l'onglet, que la coupure "
            "du littéral en deux morceaux masquait — chaque moitié paraissait juste.",
            "<b>Les fichiers nouvellement décrits se classaient après les journaux</b>, et la "
            "colonne « À quoi ça sert » s'appelle maintenant <b>Rôle</b>.",
        ],
    ),
    Release(
        "0.47.0", "2026-12-23",
        "Finition : trois choses qui existaient à moitié — et une fonctionnalité à moitié déployée "
        "est pire qu'une absente, parce qu'on apprend à compter dessus",
        added=[
            "<b>L'onglet « Files » dans tout le logiciel.</b> Il n'était que dans le calcul quantique "
            "et la dynamique ; il est maintenant aussi dans la RMN, le criblage virtuel et le docking "
            "QTAIM/MM. C'est la même fenêtre partout, bâtie par une seule fonction : trois variantes "
            "auraient fini par diverger, et l'une d'elles serait restée en arrière.",
            "<b>Dix-huit fichiers de plus sont nommés pour ce qu'ils sont.</b> L'état de transition, "
            "le chemin IRC, les deux grilles de la carte ESP, le gradient Turbomole, les points "
            "critiques, les poses, les molécules écartées du criblage, les conformères, le code de "
            "reproductibilité. Un dossier de calcul contient des dizaines de fichiers et la moitié "
            "ne servent qu'au moteur : savoir lesquels regarder fait la différence entre un résultat "
            "vérifiable et une boîte noire.",
            "<b>Les fiches « À quoi sert cette figure » en anglais.</b> Les neuf figures du docking "
            "QTAIM/MM en avaient une, en français seulement, alors que les pages Info sont bilingues "
            "depuis l'étape 52. Ce sont pourtant les textes qui expliquent COMMENT LIRE une carte de "
            "laplacien ou un diagramme NCI : les laisser dans une seule langue revenait à livrer les "
            "figures sans leur mode d'emploi. Les seuils et les symboles sont vérifiés identiques "
            "d'une langue à l'autre, pour que la fiche anglaise n'enseigne pas autre chose.",
            "<b>Rapport d'incident en un bouton.</b> Les renseignements qu'on réclame toujours à qui "
            "signale une panne — version de Lilian, système, architecture, versions des "
            "bibliothèques, état des moteurs embarqués, dernier calcul lancé avec son code de "
            "reproductibilité, fin des journaux, trace Python — vivaient dans quatre endroits "
            "différents qu'il fallait aller chercher un par un. Le bouton est dans la boîte d'erreur "
            "et dans l'onglet Info, parce qu'une panne ne se manifeste pas toujours par une "
            "exception : un calcul qui ne rend rien, un moteur introuvable, une figure vide. "
            "<b>Le rapport ne contient aucun chemin de fichier personnel</b> — seulement les noms de "
            "dossiers — car il est fait pour être collé dans un message public.",
        ],
        fixed=[
            "<b>Le calcul en cours n'était connu qu'une fois terminé.</b> Le dernier calcul était "
            "noté à l'enregistrement du résultat, donc un plantage PENDANT un calcul — le cas le "
            "plus fréquent — produisait un rapport qui n'en mentionnait aucun. Il est maintenant "
            "noté au lancement.",
            "<b>Un motif général l'emportait sur un motif précis dans la liste des fichiers.</b> "
            "La table était lue dans l'ordre et prenait la première correspondance : "
            "<code>esp_pot.npy</code> héritait de « grille volumique » parce que <code>*.npy</code> "
            "était écrit avant. Réordonner la table aurait marché une fois ; le prochain motif "
            "précis serait retombé dedans sans qu'on le voie, puisque le résultat reste plausible. "
            "C'est maintenant le motif le plus précis qui gagne, quel que soit son rang.",
            "<b>Les nouveaux fichiers se classaient après les journaux.</b> L'ordre de la table est "
            "l'ordre de pertinence — le résumé d'abord, les journaux en dernier, parce que c'est "
            "l'ordre dans lequel on les ouvre — et ajouter une entrée à la fin la plaçait donc après "
            "eux. La table est réorganisée par familles et un test vérifie le classement.",
        ],
    ),
    Release(
        "0.46.0", "2026-12-23",
        "Carte ESP et recherche d'état de transition au niveau GFN2-xTB — les deux demandaient "
        "PySCF, et aucun des deux n'avait à le demander",
        added=[
            "<b>Carte ESP en GFN2.</b> xtb écrit déjà sa fonction d'onde en Molden ; la densité en "
            "découle, et le potentiel se calcule par convolution de Fourier avec le noyau 1/r — "
            "O(N log N) au lieu de O(N²). Sur une grille de 64³ points, une somme directe "
            "demanderait sept cents milliards d'opérations, la convolution en demande dix millions. "
            "La carte sort du même rendu que la carte DFT, avec la même échelle de couleurs et le "
            "même export 600 dpi : l'affichage n'a rien à savoir de la différence. Elle est moins "
            "exacte — GFN2 est semi-empirique — mais elle arrive assez vite pour qu'on la regarde en "
            "dessinant, ce qui était tout l'intérêt.",
            "<b>Recherche d'état de transition en GFN2, l'équivalent de l'OptTS d'ORCA.</b> xtb ne "
            "sait pas chercher un point selle ; <b>geomeTRIC</b>, embarqué depuis le début, le sait. "
            "Il manquait seulement un moteur pour faire parler les deux : geomeTRIC a des moteurs "
            "pour Psi4, Gaussian et QChem, aucun pour xtb. Lilian en fournit un, qui lance xtb pour "
            "chaque énergie et chaque gradient ; les coordonnées internes, la hessienne par "
            "différences finies, le suivi de mode et les critères de convergence restent le travail "
            "de geomeTRIC.",
            "<b>Vérification automatique du col.</b> Un point selle d'ordre un a exactement UNE "
            "fréquence imaginaire. Les fréquences sont calculées après chaque recherche et le "
            "verdict est énoncé : zéro veut dire qu'on est retombé dans un minimum, deux ou plus "
            "qu'on est sur un col d'ordre supérieur, qui ne relie rien de chimiquement sensé. "
            "Présenter un minimum comme un état de transition est l'erreur qui se voit tout de suite "
            "quand quelqu'un refait le calcul.",
            "<b>Chemin de réaction (IRC)</b> des deux côtés du col, que geomeTRIC sait aussi faire. "
            "C'est la vérification qui compte vraiment : une fréquence imaginaire dit qu'on est sur "
            "un col, l'IRC dit sur le col de QUELLE réaction.",
        ],
        fixed=[
            "<b>Les mots-clés ESP et OptTS annonçaient « indisponible en semi-empirique ».</b> "
            "C'était vrai, et ce ne l'est plus. Le message d'erreur qui envoyait vers PySCF a été "
            "corrigé lui aussi : un message faux envoie l'utilisateur dans le mur.",
        ],
        limits=[
            "<b>Le piège de la densité de valence, et il est sérieux.</b> La fonction d'onde de GFN2 "
            "ne porte pas d'électrons de cœur. Employer le numéro atomique dans le terme nucléaire "
            "donnerait une molécule massivement positive — +8 sur l'oxygène au lieu de +6. Lilian "
            "emploie la charge de cœur effective et ne croit pas sa table sur parole : elle la "
            "compare au nombre d'électrons que porte le fichier et refuse la carte plutôt que d'en "
            "dessiner une fausse.",
            "Conséquence du même fait : une densité TOUS ÉLECTRONS a un pic aigu sur chaque noyau "
            "qu'une grille régulière rate. Mesuré sur l'eau, une grille de potentiel à 48 points n'en "
            "capture que 9,1 électrons sur 10 ; une densité de valence, lisse, en capture 7,989 sur "
            "8,000. C'est pourquoi PySCF intègre analytiquement et pourquoi la convolution de grille "
            "convient à xtb. L'intégrale est mesurée sur chaque carte et écrite dans le journal.",
            "<b>Un col GFN2 n'est pas un état de transition de référence.</b> Ses barrières sont "
            "couramment fausses de plusieurs kcal/mol et la géométrie du col peut être déplacée. Ce "
            "qu'il donne de fiable est la topologie du chemin — quel col relie quels minima — et un "
            "point de départ pour un calcul DFT. C'est écrit dans le compte rendu de chaque "
            "recherche.",
            "Les deux ont été vérifiés contre des réponses connues, faute de xtb dans "
            "l'environnement de développement : la convolution contre le potentiel analytique d'une "
            "charge gaussienne (0,1 à 0,2 % d'écart, décroissant quand la grille s'affine) et contre "
            "une sommation directe (3·10⁻⁹ u.a., soit la précision machine) ; la recherche de col "
            "contre une surface analytique dont le point selle est connu exactement, avec un faux "
            "xtb (retour au col à 2·10⁻⁵ bohr près, et une seule valeur propre négative).",
        ],
    ),
    Release(
        "0.45.0", "2026-12-23",
        "Le dock QTAIM/MM a enfin une graine et un code · le code de MD était incomplet de douze "
        "réglages · les réglages de chaque figure entrent dans le code",
        fixed=[
            "<b>Le dock QTAIM/MM ne passait AUCUNE graine à Vina.</b> C'est le défaut le plus grave "
            "trouvé depuis longtemps, parce qu'il ne se voit pas : Vina est stochastique, donc deux "
            "campagnes aux mêmes réglages ne donnaient ni les mêmes poses ni les mêmes scores — et "
            "toute l'analyse QTAIM qui suit, qui coûte des heures, portait sur une pose impossible à "
            "retrouver. Un champ « Graine du docking » apparaît à côté de l'exhaustivité ; laissé "
            "vide, il tire une valeur, l'écrit dans le champ et la conserve pour toute la campagne. "
            "La graine du plongement des conformères, qui valait 7 en dur, est réglable elle aussi.",
            "<b>Le code de reproductibilité de la dynamique était incomplet de douze réglages</b> : "
            "la forme de la boîte, la répartition de la masse des hydrogènes, le départ en douceur, "
            "l'eau et les cofacteurs conservés, le ligand pris dans l'éditeur, les contraintes "
            "supplémentaires, les fenêtres prises sur le tirage, la tolérance de WHAM et les trois "
            "réglages d'analyse. Un code incomplet est pire qu'une absence de code : il donne "
            "l'assurance d'une reproductibilité qu'il ne garantit pas.",
            "<b>Les booléens faux n'étaient pas écrits</b> dans le code de MD : « eau non "
            "conservée » et « réglage absent du code » devenaient indistinguables, et le code ne "
            "disait plus ce qui avait été fait.",
            "<b>Vingt-et-un tags n'avaient aucune explication</b> dans la page Reproducibility — "
            "l'intégrateur, le frottement, la pression, les six réglages d'umbrella sampling, les "
            "cinq du tirage. Un code qu'on ne sait pas lire ne sert à rien, et c'est tout l'objet de "
            "cette page.",
        ],
        added=[
            "<b>Un code de reproductibilité pour la campagne QTAIM/MM</b>, qui n'en avait aucun — "
            "c'était le calcul le plus coûteux de Lilian et le seul qu'on ne pouvait pas refaire. "
            "Il contient les deux graines, la source des molécules, le nombre de conformères et leur "
            "élagage, la pondération de Boltzmann, le moteur, la structure, les composants "
            "conservés, la boîte, l'exhaustivité, le pH, l'élagage des poses, le niveau QM, le champ "
            "de forces, le rayon et le mode de la région QM, la charge, la multiplicité, les "
            "colonnes du tableau, le plan de projection choisi à la main et les réglages de chaque "
            "figure.",
            "<b>Les réglages de figures entrent dans le code.</b> Ils changent ce que la figure "
            "MONTRE — les bornes d'une carte, le seuil d'un graphe en bâtons, les bornes d'un "
            "diagramme NCI — donc ce qu'on en conclut : deux figures produites avec des bornes "
            "différentes sous la même référence diraient deux choses. Régler une figure met le code "
            "à jour, et refaire une campagne depuis un code redessine les figures comme elles "
            "étaient.",
            "<b>Bouton « Code… »</b> à côté du lancement du docking, et le code est déposé dans "
            "<code>code_reproductibilite.txt</code> au départ de la campagne : une campagne de "
            "plusieurs heures dont on ne retrouverait pas les réglages n'aurait servi à rien. Coller "
            "un code repose les champs de la fenêtre.",
        ],
        changed=[
            "<b>Les tests dérivent maintenant la liste des réglages depuis les classes</b> "
            "elles-mêmes — les champs de <code>MdSettings</code> et de <code>Settings</code> moins "
            "ceux qui ne changent aucun résultat — au lieu de la répéter à la main. C'est ce qui a "
            "permis de trouver les douze réglages manquants, et c'est ce qui empêchera qu'un réglage "
            "ajouté plus tard soit oublié dans le code : la suite échouera.",
        ],
        limits=[
            "Le code de campagne fait environ cinq cents caractères, et davantage avec les réglages "
            "de figures. C'est long, et c'était attendu : la campagne a trente-deux réglages qui "
            "changent le résultat. Un code court ne les contiendrait pas.",
            "Coller un code dans la fenêtre repose les champs numériques, les cases et les réglages "
            "de figures, mais ni la structure PDB ni le fichier CSV : le code ne garde que leur nom, "
            "pas leur chemin, qui changerait d'une machine à l'autre. Il faut donc les rouvrir à la "
            "main.",
            "Les réglages de figures ne sont pas encore relus depuis le travail enregistré d'une "
            "pose quand on rouvre un résultat : ils le sont depuis la fenêtre et depuis le code.",
        ],
    ),
    Release(
        "0.44.0", "2026-12-23",
        "Les pages d'Info passent en anglais · une image s'importe dans l'éditeur 2D · "
        "chaque figure du dock QTAIM/MM a ses propres réglages",
        added=[
            "<b>Le corps des pages d'Info est traduit.</b> Onglets, libellés et boutons passaient en "
            "anglais depuis le lot 50, mais pas le texte des pages : c'est du HTML construit dans le "
            "code, que la traduction au moment de l'affichage n'atteint pas. Les trois pages — "
            "Infos, Crédits et surtout Détails, soit plus de onze mille mots — existent désormais en "
            "deux versions et la langue décide. Un test compare les numéros de section ET tous les "
            "nombres des deux versions : un seuil ou un facteur de conversion qui divergerait d'une "
            "langue à l'autre serait une erreur scientifique, pas une nuance de traduction, et c'est "
            "exactement le genre de chose qu'on ne verrait jamais à l'œil.",
            "<b>Importer une image dans l'éditeur 2D</b> (Fichier → Importer une image, ou le bouton "
            "+IMG). PNG et JPEG, posés DERRIÈRE le dessin : on décalque une figure d'article ou une "
            "photo de cahier, puis on retire l'image. Huit poignées — quatre coins et quatre milieux "
            "de bord — de sorte qu'on peut n'étirer qu'un seul côté ; Maj sur un coin garde les "
            "proportions ; Suppr efface ; les crochets changent l'ordre de superposition. L'image a "
            "son propre historique d'annulation, distinct de celui de la molécule.",
            "<b>Chaque figure du dock QTAIM/MM a ses propres réglages</b>, construits depuis une "
            "table déclarative : les bornes de l'échelle pour la carte de densité, la borne du "
            "laplacien et son contour zéro, l'isovaleur et le pas de grille de la surface, le seuil "
            "et le nombre de bâtons avec leur tri, la droite d'ajustement et le filtre « liaisons "
            "hydrogène seules » de la corrélation, les bornes et le nombre de points du diagramme "
            "NCI, la normalisation du radar. Rouvrir le panneau montre les réglages de la dernière "
            "fois, pas les valeurs d'origine — sinon on défait son propre travail sans s'en "
            "apercevoir.",
            "<b>Les noms des résidus sur la surface d'isodensité</b>, en grosses pastilles vertes. "
            "Une surface montre une forme ; sans les acides aminés qui la bordent, on ne sait pas de "
            "quelle poche il s'agit.",
        ],
        fixed=[
            "<b>Le bouton « Personnaliser cette figure » ne personnalisait qu'une figure sur neuf.</b> "
            "Il ouvrait les réglages du graphe QTAIM — familles de points critiques, contacts, "
            "résidus — quelle que soit la figure affichée. On réglait donc une figure en croyant en "
            "régler une autre, et les réglages qui comptent vraiment n'existaient pas du tout. Le "
            "panneau suit maintenant la figure sous les yeux.",
            "<b>La légende de la carte de densité annonçait une échelle qui n'était pas la "
            "sienne</b> : les bornes « 0,001 … 0,5 » étaient écrites en dur. Une légende fausse est "
            "pire qu'une absence de légende.",
            "<b>Un graphe en bâtons tronqué ne le disait pas.</b> Il gardait les seize contacts les "
            "plus forts sans l'écrire. Le nombre gardé et le seuil appliqué sont maintenant "
            "réglables, et ce qui a été écarté est écrit sous la figure.",
            "<b>Quatre annotations de références étaient restées en français</b> dans la page "
            "anglaise (pKa, smina, simple-dftd3, référence TMS). Le reste de la liste est "
            "bibliographique et ne se traduit pas.",
        ],
        changed=[
            "<b>Méthode, à partir de maintenant : l'anglais s'écrit en premier, le français "
            "ensuite.</b> Les sections 1 à 17 de la page Détails ont été traduites depuis le "
            "français existant, qui reste donc l'original pour celles-là ; tout ce qui s'ajoutera "
            "partira de l'anglais.",
        ],
        limits=[
            "Les deux versions de la page Détails vivent côte à côte dans deux fichiers. C'est ce "
            "qui permet de ne pas remuer un texte qui marche, mais cela veut dire qu'une correction "
            "doit être portée deux fois. Les tests comparent les sections et les nombres, pas la "
            "prose : une phrase corrigée d'un seul côté passerait inaperçue.",
            "Les réglages d'une figure ne sont pas encore dans le code de reproductibilité : refaire "
            "une figure avec d'autres bornes ne laisse pas de trace dans le code, seulement dans le "
            "travail enregistré de la pose.",
            "L'image importée n'est pas enregistrée dans le projet : elle vit le temps de la "
            "session. Elle sert à décalquer, pas à être conservée — mais il faudra le faire si "
            "quelqu'un s'en sert comme d'une annotation.",
        ],
    ),
    Release(
        "0.43.0", "2026-12-23",
        "La carte QTAIM ne colle plus aux doigts · l'onglet Info remanié · "
        "les détails expliquent les unités et comment vérifier",
        fixed=[
            "<b>La carte QTAIM pilotable ramait.</b> Le défaut n'était pas dans le calcul, comme on "
            "pouvait le croire, mais dans le DESSIN. Mesuré sur une poche de six cents atomes : "
            "56 ms par repeinture, soit dix-sept images par seconde — la carte collait aux doigts. "
            "Trois causes. Chaque atome déclenchait deux changements d'état du peintre et une "
            "conversion de coordonnées qui recalculait le cadre entier à chaque point. Les lignes "
            "de niveau partaient segment par segment, 482 appels de dessin pour une molécule d'eau "
            "et plusieurs milliers pour une région QM. Et les liaisons covalentes — une comparaison "
            "de toutes les paires d'atomes, cent quatre-vingt mille distances sur six cents "
            "atomes — étaient recalculées à chaque image, alors que ni les coordonnées ni les "
            "éléments ne bougent. Après correction : <b>6 ms, cent soixante images par seconde, "
            "neuf fois plus rapide</b>, et le rendu est inchangé au pixel près.",
            "<b>Le recalcul pendant un geste est étranglé.</b> Une main produit soixante évènements "
            "de souris par seconde et Lilian relançait une grille dès que la précédente était "
            "finie : vingt-neuf fils pour un geste d'une seconde. Elle mesure maintenant ce que la "
            "grille coûte vraiment et n'en relance une qu'après ce délai, donc jamais plus de la "
            "moitié du processeur, quel que soit le système. Le geste reste fluide sans elles : "
            "l'image déjà calculée est replacée d'après son étendue à chaque repeinture.",
            "<b>Cinq numéros de section en double</b> dans le sous-onglet Détails — « 9 decies », "
            "« 9.9 » et « 9.10 » apparaissaient chacun deux fois. Les sections vont maintenant de 1 "
            "à 17, sans trou ni répétition.",
        ],
        added=[
            "<b>Onglet Info remanié.</b> La partie « inspirations » est retirée. Les logiciels "
            "intégrés sont listés avec leur <b>version</b> — celle réellement installée, lue sur le "
            "disque et affichée en gras, pas celle que Lilian déclare embarquer : c'est celle-là "
            "qu'il faut écrire dans un article. La lecture se fait dans un fil, la fenêtre ne se "
            "fige pas à l'ouverture.",
            "<b>Un sous-onglet « Crédits » à lui seul</b> : tous les logiciels avec leurs auteurs, "
            "leur licence, leur rôle, l'adresse de leur code source et la référence à citer. Le "
            "journal des versions n'y est plus — il encombrait la seule page qu'on consulte en "
            "cherchant une référence à mettre dans un article — et il a désormais son propre "
            "onglet.",
            "<b>Boutons « aller voir ».</b> Depuis une explication, on ouvre directement le panneau "
            "dont elle parle : calcul quantique, docking, dynamique. Lire comment le docking "
            "fonctionne et devoir ensuite refermer, rouvrir un menu et retrouver le bon panneau, "
            "c'était perdre le fil entre l'explication et la chose expliquée.",
            "<b>Les moteurs de calcul ont quitté le menu DFT</b> pour devenir un sous-onglet "
            "d'Info. Ce panneau ne sert pas à calculer : il dit ce que Lilian a sous le capot, ce "
            "qui est exactement la question d'Info. Tous les messages qui renvoyaient vers l'ancien "
            "menu ont été corrigés — un message qui envoie dans un menu disparu est pire que pas de "
            "message.",
            "<b>Quatre sections neuves dans Détails</b>, qui répondent à « comment les xyz sont "
            "notés, envoyés, calculés, comment vérifier, quelle unité ». <i>Unités et facteurs de "
            "conversion</i> : les sept facteurs employés avec leur valeur exacte telle qu'elle "
            "figure dans le code, et le piège des nanomètres d'OpenMM face aux ångströms de tout le "
            "reste. <i>Ce qui est écrit, envoyé, calculé et relu</i> : pour xtb, PySCF, le docking, "
            "la dynamique, le scan relaxé et le QTAIM, ce que contient chaque fichier, la commande "
            "exacte lancée, ce qui revient, dans quelles unités, et comment refaire le même calcul "
            "ailleurs. <i>Pourquoi deux exécutions peuvent différer</i> : graine, version des "
            "moteurs, nombre de cœurs, carte graphique, ordre des atomes. <i>Comment contrôler un "
            "résultat</i> : six vérifications, de la plus rapide à la plus sérieuse.",
        ],
        limits=[
            "La repeinture a été mesurée sur des poches synthétiques de 3 à 600 atomes, avec une "
            "vraie fonction d'onde pour la densité. Il n'y a ni carte graphique ni Windows dans "
            "l'environnement de développement : les chiffres valent pour le dessin, qui se fait de "
            "toute façon sur le processeur.",
            "L'arrondi de l'opacité des atomes a été essayé pour réunir les groupes de dessin : "
            "mesuré, il ne rapportait rien (6,4 ms contre 7,4 ms, dans le bruit) et modifiait le "
            "rendu. Il a été retiré, et un test interdit d'y revenir sans mesure à l'appui.",
            "Le texte de l'onglet Info est du HTML construit à la volée : les libellés, onglets et "
            "boutons passent en anglais, le corps des pages reste en français. Les traduire "
            "demandera de les sortir du code, ce qui n'est pas fait.",
            "L'import d'image dans l'éditeur 2D reste à faire, et les figures du dock QTAIM/MM "
            "n'ont toujours qu'un seul panneau de personnalisation.",
        ],
    ),
    Release(
        "0.42.1", "2026-12-23",
        "Licences : le code passe sous MIT, deux licences fausses sont corrigées, "
        "un composant sous AGPL est retiré",
        added=[
            "<b>Fichier LICENSE.</b> Il n'y en avait aucun. Sans lui, le code n'était sous AUCUNE "
            "licence et personne n'avait le droit de le redistribuer — exactement l'inverse du but. "
            "Le code de Lilian est désormais sous licence MIT, au nom de Lilian Rouillé.",
            "<b>THIRD-PARTY-LICENSES.md</b> : les vingt-huit composants tiers, chacun avec sa "
            "version, sa licence, ses auteurs, son rôle et <b>l'adresse de son code source</b> — "
            "cette dernière n'est pas une politesse, la GPL-2.0 exige de qui redistribue un binaire "
            "qu'il dise où trouver la source correspondante. Le fichier est produit par "
            "<code>tools/gen_licences.py</code> depuis la même table que l'onglet Info, et un test "
            "échoue s'il diverge : il ne peut plus vieillir en silence.",
            "<b>Les textes de licence voyagent maintenant avec les binaires.</b> La compilation les "
            "recueille dans <code>engines/licenses/</code>, un dossier par paquet.",
        ],
        fixed=[
            "<b>smina était annoncé sous Apache-2.0. Il est sous GPL-2.0.</b> L'erreur venait de sa "
            "base AutoDock Vina, qui est bien sous Apache-2.0 et dont certains canaux de paquets "
            "reprennent l'étiquette ; mais le projet smina se déclare sous GPL-2.0 et c'est cette "
            "licence qui gouverne l'ensemble distribué. C'était faux à six endroits du code, dont "
            "le fichier livré à l'intérieur de l'installateur — l'endroit précis où ça compte.",
            "<b>Le README annonçait GPL-3.0</b> et l'onglet Info aussi, alors que le code part sous "
            "MIT. Les deux disent maintenant la même chose, et la distinction qui compte est "
            "écrite : le CODE est sous MIT, une INSTALLATION est une collection sous licences "
            "mixtes où chaque pièce garde la sienne.",
            "<b>Un composant sous AGPL-3.0 était importé.</b> "
            "<code>lilian/ui/learning.py</code> tentait <code>import fitz</code> (PyMuPDF) pour "
            "afficher les fiches. L'AGPL s'étend à tout programme qui édite un lien avec la "
            "bibliothèque : Lilian entière aurait dû passer sous AGPL-3.0. Le chemin est retiré. "
            "Qt PDF, déjà livré avec PySide6 et sous LGPL-3.0, rend les dix pages aussi bien — "
            "vérifié, les deux fiches s'affichent entièrement.",
            "<b>La compilation recensait les licences après les avoir effacées.</b> "
            "<code>prune()</code> supprime <code>share/doc</code> pour gagner de la place, et le "
            "cache conda — où conda range les textes de licence, dans "
            "<code>info/licenses</code> — était supprimé juste avant le recensement. On obtenait "
            "donc une liste de noms de licences sans aucun des textes qu'elles obligent à joindre. "
            "La récolte passe maintenant avant les deux suppressions, et un test vérifie cet ordre.",
            "<b>Licences imprécises corrigées.</b> OpenMM n'est pas « MIT / LGPL » en vrac : l'API "
            "et les plateformes Reference et CPU sont sous MIT, les plateformes CUDA, OpenCL et HIP "
            "sous LGPL-3.0 — et ce sont celles que Lilian emploie depuis que la dynamique sait se "
            "servir d'une carte graphique. PySide6 est au choix LGPL-3.0, GPL-2.0 ou GPL-3.0 ; "
            "Lilian retient LGPL-3.0, la seule compatible avec une distribution sous MIT.",
            "<b>Six paquets manquaient à la table</b> alors que l'installateur les pose : "
            "openmmforcefields, OpenFF NAGL, lxml, TinyDB, validators, importlib_resources.",
        ],
        limits=[
            "Lilian n'édite de lien avec aucun composant sous GPL : elle lance <code>smina</code> "
            "et <code>obabel</code> dans des processus séparés et communique par fichiers, usage que "
            "la FAQ d'Open Babel désigne comme permis. Un test vérifie à chaque exécution qu'aucun "
            "<code>import openbabel</code> n'est apparu : c'est lui qui maintient vraie cette phrase.",
            "smina et Open Babel ne se séparent pas : smina lie Open Babel pour lire PDB, SDF et "
            "MOL2. Une installation sans aucun composant GPL reste possible "
            "(<code>paquets_a_installer(sans_gpl=True)</code>), au prix du docking des "
            "métalloprotéines et des rattrapages de préparation.",
            "Ce travail porte sur les licences, pas sur les fonctions : l'onglet Info n'a toujours "
            "pas été remanié, l'import d'image en 2D reste à faire, et les figures du dock QTAIM/MM "
            "n'ont toujours qu'un seul panneau de personnalisation.",
        ],
    ),
    Release(
        "0.42.0", "2026-12-23",
        "Le fichier n'est plus écrit sans qu'on le demande · les résultats se rouvrent · "
        "l'interface est en anglais · la dynamique emploie la carte graphique",
        fixed=[
            "<b>Quitter sans enregistrer écrivait quand même.</b> Chaque opération validait "
            "directement dans le .lilian : ouvrir un projet, supprimer des sessions et quitter sans "
            "sauvegarder suffisait à les perdre, puisque la suppression était déjà écrite. Lilian "
            "travaille désormais sur une COPIE. Elle reçoit tout immédiatement — un calcul de "
            "quatre heures ne risque rien — et le fichier ne change qu'au moment où on enregistre. "
            "La copie survit aussi à un arrêt brutal, et Lilian propose de la récupérer au "
            "démarrage suivant.",
            "<b>Rouvrir un résultat ne marchait pas.</b> Deux causes : un seul panneau savait "
            "relire son dossier, et le chemin était enregistré en absolu alors que la moitié du "
            "programme le traitait comme relatif — un projet déplacé ne retrouvait donc plus aucun "
            "de ses calculs. Les quatre panneaux (quantique, docking, dynamique, RMN) rouvrent "
            "maintenant leurs résultats par le même affichage qu'à la fin du calcul.",
            "<b>La dynamique forçait le processeur.</b> Lilian écartait les cartes graphiques par "
            "précaution. Elle essaie désormais CUDA, HIP puis OpenCL, en montant un vrai contexte "
            "et en vérifiant que l'énergie et les forces sont finies ; une carte en mauvais état "
            "est écartée sur preuve, pas sur soupçon. Le barostat passe d'un essai tous les 25 pas "
            "à tous les 100 : mesuré, 22 % du temps de calcul contre 7 %, pour le même volume "
            "d'équilibre.",
            "<b>Changer la durée de production périmait tout le reste.</b> Chaque étape se "
            "comparait à la TOTALITÉ des réglages. Après deux heures d'équilibration, modifier un "
            "nombre qui ne concerne qu'une étape pas encore lancée faisait passer la préparation, "
            "la minimisation, le chauffage et l'équilibration en « relance-les ». Une étape ne "
            "dépend plus que de ce qui entre dans son calcul.",
            "<b>L'optimisation 3D superposait les molécules.</b> Avec plusieurs molécules dans le "
            "dessin, RDKit en plonge chacune indépendamment, toutes centrées sur l'origine : on en "
            "récupérait trois au même endroit. Chacune est maintenant relaxée pour elle-même puis "
            "replacée où elle était.",
            "<b>La reprise d'une dynamique ignorait le dossier choisi.</b> Rouvrir le .pdb le "
            "lendemain et désigner le même dossier de résultats ne retrouvait rien, alors que les "
            "étapes y étaient. Le dossier désigné l'emporte désormais.",
        ],
        added=[
            "<b>Toute l'interface en anglais.</b> Plus de huit cents textes traduits : boutons, "
            "menus, onglets, infobulles, tableaux, messages. La traduction se fait au moment de "
            "l'affichage et repasse sur ce qui est réécrit en marchant, si bien que les messages "
            "composés pendant un calcul le sont aussi. Un texte inconnu traverse intact : un nom de "
            "molécule, un symbole chimique ou un chemin de fichier ne risquent rien.",
            "<b>Onglet « Files » après chaque calcul.</b> Tous les fichiers produits, chacun avec "
            "ce qu'il est et à quoi il sert : fonction d'onde Molden, géométries de départ et "
            "d'arrivée, PDBQT, récepteur préparé, trajectoire, journaux, grilles. Enregistrement un "
            "par un ou en archive, et un résumé en texte fabriqué à la volée qui rassemble le code "
            "de reproductibilité, tous les réglages employés et la liste des fichiers.",
            "<b>Les résultats se renomment</b> (clic droit, ou F2) : « scan 1 » ou « ESP du "
            "cation » plutôt que « xtb opt ». Le code de reproductibilité et les paramètres ne "
            "bougent pas.",
            "<b>Le panneau Projet se replie</b> en une bande de la largeur d'une flèche, et "
            "la flèche inverse le rouvre tel qu'il était. Les boutons détacher et fermer restent "
            "accessibles.",
            "<b>Capture d'écran de qualité publication</b>, touche P. On trace un rectangle et la "
            "zone est REDESSINÉE à 600 dpi — textes et courbes recalculés à cette résolution, non "
            "agrandis — puis enregistrée en PNG et copiée dans le presse-papiers.",
            "<b>Le scan relaxé s'exporte</b> : les valeurs en CSV (distance, énergie relative, "
            "fréquences imaginaires) et le graphe en PNG 600 dpi, sans les repères qui disent où en "
            "est l'animation.",
            "<b>Menu Learning</b> : les fiches d'apprentissage en français et en anglais, affichées "
            "page après page dans Lilian, avec téléchargement du PDF.",
        ],
        limits=[
            "<b>Licence.</b> Les deux seuls composants sous GPL sont smina et Open Babel, et ils "
            "vont ensemble : smina lit les formats chimiques en éditant un lien avec Open Babel, de "
            "sorte que retirer l'un sans l'autre ne sert à rien. Lilian, elle, n'édite de lien avec "
            "aucun des deux — elle lance les exécutables dans des processus séparés et communique "
            "par fichiers, ce que la FAQ d'Open Babel désigne comme un usage permis. Une "
            "installation sans aucun composant GPL est possible : elle perd le docking des "
            "métalloprotéines et les rattrapages de préparation, et garde tout le reste.",
            "Les figures du dock QTAIM/MM n'ont toujours qu'un seul panneau de personnalisation, "
            "celui du graphe ; les nouvelles figures (NCI, corrélation, bâtons) ne sont pas encore "
            "réglables une à une.",
            "L'onglet Info n'a pas encore été remanié : la partie « inspiration » est toujours là, "
            "les versions des moteurs ne sont pas listées, et le sous-onglet « détails » n'a pas "
            "été étoffé.",
            "L'import d'image dans l'éditeur 2D reste à faire.",
            "La vitesse de la dynamique n'a pas pu être mesurée sur carte graphique ici : il n'y en "
            "a pas dans l'environnement de développement. Le journal écrit maintenant la plateforme "
            "retenue, la précision et le débit en ns/jour, de quoi vérifier en un coup d'œil.",
        ],
    ),
    Release(
        "0.41.0", "2026-12-21",
        "Les cartes QTAIM se promènent · le tableau et la vue 3D se répondent · la figure de surface revient",
        added=[
            "<b>Les cartes QTAIM sont pilotables.</b> Une carte ne se lit pas comme une photographie, "
            "elle se lit en la promenant : on cherche le plan qui contient le doublet et l'hydrogène, "
            "on glisse d'un demi-ångström pour voir si la concentration de charge suit, on bascule de "
            "quinze degrés pour vérifier qu'un col n'est pas un effet de l'orientation choisie. "
            "Nouvelle entrée « Cartes QTAIM pilotables » dans la galerie : le plan se choisit par un "
            "contact, par <b>trois atomes</b>, par le plan moyen du ligand ou de la région, ou par un "
            "axe ; il se déplace, tourne, bascule et se décale le long de sa normale, à la glissière "
            "ou à la souris. La valeur de ρ, de ∇²ρ et du gradient réduit sous le curseur est écrite "
            "en permanence, avec l'atome le plus proche et sa distance.",
            "<b>Cinq champs, pas deux.</b> Densité, laplacien, et désormais <b>NCI — sign(λ₂)·ρ</b>, "
            "gradient réduit et norme du gradient. La carte NCI applique les deux critères des "
            "publications (gradient réduit bas ET densité faible) et leurs bornes, si bien qu'elle se "
            "compare directement à celles d'un article. Tout cela sort des trois tranches déjà "
            "calculées : le hessien complet ne coûte aucune évaluation de densité supplémentaire.",
            "<b>Le tableau des points critiques et la vue 3D se répondent.</b> Une ligne choisie "
            "grossit sa bille et la colore d'un magenta qu'aucun type n'emploie ; un clic sur une "
            "bille sélectionne sa ligne et l'amène sous les yeux. Si le point cliqué est écarté par "
            "un filtre, Lilian le dit au lieu de ne rien faire.",
            "<b>Exportation en PNG 600 dpi</b> de la carte courante, au format de la galerie, et "
            "bouton pour remplacer la figure de la pose par le plan choisi.",
        ],
        fixed=[
            "<b>La vue 3D ramait parce qu'elle se repeignait sans fin.</b> Le calque des noms est un "
            "enfant translucide de la vue : le repeindre obligeait Qt à repeindre la vue dessous, ce "
            "qui redemandait un repeint du calque. Mesuré : 119 repeintures en deux secondes alors "
            "que personne ne touchait à rien. Masquer les hydrogènes n'y changeait rien, cela rendait "
            "seulement chaque tour moins cher. Le calque ne se refait plus que si la caméra a bougé : "
            "119 repeintures au repos sont devenues zéro.",
            "<b>La figure de surface ne sortait pas.</b> La surface était peinte à 900 × 700, puis "
            "relue comme si elle mesurait 1800 × 1400 : l'image réclamait quatre fois plus d'octets "
            "qu'il n'en existait, et Qt lisait au-delà du tampon. D'où le code 3221225477, une "
            "violation d'accès. Reproduit ici — la figure sortait bariolée, la surface répétée trois "
            "fois avec des bandes de bruit. On rastérise maintenant à la taille finale.",
            "<b>Fermer la page des cartes pendant un calcul faisait tomber Lilian.</b> Le fil de "
            "calcul avait la vue pour parent et mourait avec elle, en plein travail. Il ne lui "
            "appartient plus.",
            "<b>L'orientation de la vue 3D était perdue à chaque case cochée.</b> Le code conservait "
            "la caméra en lisant un champ qui n'existe pas : le zoom et le centrage revenaient, "
            "l'angle non.",
            "<b>Le tableau des points critiques était coupé</b>, à 330 pixels imposés pour sept "
            "colonnes, et le passage en grand écran laissait une disposition de travers. Un "
            "séparateur déplaçable remplace la largeur figée.",
            "<b>La molécule restait minuscule dans la vue 3D</b> : le cadrage se faisait avant que la "
            "vue ait sa taille, et la caméra étant ensuite conservée, l'erreur ne se corrigeait "
            "jamais.",
            "<b>Les étiquettes des points de liaison se superposaient</b> sur la figure de surface, "
            "juste là où elle doit être la plus précise.",
        ],
        limits=[
            "L'ELF reste hors de portée : il demande la densité d'énergie cinétique exacte, donc les "
            "gradients de chaque orbitale. L'approximation d'Abramov employée pour G suffit aux "
            "énergies de contact, pas à une carte d'ELF, et une carte fausse vaut moins que pas de "
            "carte.",
            "Le calcul d'ESP et la recherche d'état de transition par xtb ne sont pas faits : xtb ne "
            "les expose pas, et ORCA n'y parvient qu'en pilotant xtb comme simple fournisseur de "
            "gradients et en conduisant lui-même la recherche.",
            "Une grille « très fine » coûte une vingtaine de secondes sur une région QM de cette "
            "taille ; la durée est écrite dans le libellé plutôt que subie.",
        ],
    ),
    Release(
        "0.40.0", "2026-12-20",
        "Les calculs se retrouvent · la MD mesurée · le scan part où on le lui demande · trois figures",
        added=[
            "<b>Trois figures d'analyse QTAIM.</b> Le <b>diagramme NCI</b> porte le gradient de densité "
            "réduit contre sign(λ₂)·ρ : il décrit tout le volume au lieu des seuls points critiques, "
            "voit les interactions trop diffuses pour produire un point critique, et sépare en trois "
            "couleurs l'attractif dirigé, le van der Waals et la gêne stérique. Les <b>énergies des "
            "contacts en bâtons</b> donnent la hiérarchie que le tableau ne montre pas. La "
            "<b>corrélation ρ–E</b> trace la relation attendue pour les liaisons hydrogène, avec sa "
            "droite, son coefficient, et le contact qui en sort. Chacune a sa fiche « ? ».",
            "<b>Le débit de la dynamique est écrit en nanosecondes par jour</b> (« NVT : 2.0 ps en 3 s, "
            "soit 57.0 ns/jour »), avec la plateforme et le nombre de fils de calcul. Comparer la "
            "vitesse à celle d'un autre logiciel n'avait aucun sens tant qu'on ignorait combien de "
            "cœurs chacun employait.",
            "<b>L'avancement de la dynamique est repris à la réouverture.</b> Les étapes déjà passées "
            "sont recochées, et le dossier de travail d'un système déjà construit est retrouvé au lieu "
            "d'en créer un neuf.",
        ],
        fixed=[
            "<b>Le scan partait de la distance mesurée, et non de celle qu'on avait demandée.</b> Un "
            "balayage demandé de 4,8 à 1,4 Å se lançait de 2,5 à 1,4 sur une molécule dont les deux "
            "atomes étaient à 2,5 Å : la moitié du chemin manquait sans que rien ne le dise. La "
            "molécule est désormais amenée au départ demandé avant que le balayage commence.",
            "<b>Le champ « De » du scan était écrasé par la mesure de distance.</b> On tapait une "
            "valeur, on désignait les atomes, et la valeur tapée disparaissait. Un champ modifié à la "
            "main n'est plus touché.",
            "<b>Le chauffage progressif ajoutait douze picosecondes fixes</b> — six fois la durée "
            "demandée sur une étape de 2 ps. Il est plafonné au cinquième de l'étape.",
            "<b>« Enregistrer sous » laissait les calculs derrière.</b> Le fichier .lilian ne contient "
            "que des résumés et des chemins ; tout ce qui pèse vit dans le dossier voisin, qui n'était "
            "pas copié. Un projet brouillon enregistré ailleurs ne renvoyait donc plus à rien.",
            "<b>Les brouillons étaient rangés dans le dossier temporaire du système</b>, qui est "
            "nettoyé au redémarrage. Ils vivent maintenant dans les données de l'application.",
        ],
        limits=[
            "La vitesse de la dynamique a été mesurée sur banc d'essai : la surveillance par blocs "
            "coûte 1 %, la décomposition des forces 0,02 s, et la reprise d'état 0,00 s. Lilian est à "
            "1 % d'OpenMM employé nu — l'écart constaté avec un autre logiciel venait du chauffage "
            "progressif et du nombre de cœurs, non du moteur.",
            "L'ELF n'est pas calculé : il demande la densité d'énergie cinétique exacte, donc les "
            "gradients de chaque orbitale, que Lilian n'évalue pas aujourd'hui. L'approximation "
            "d'Abramov employée pour G suffit aux énergies de contact mais pas à une carte d'ELF, et "
            "une carte fausse vaut moins que pas de carte.",
            "La sélection croisée entre le tableau des points critiques et la vue 3D, l'orientation "
            "des cartes depuis l'interface et la figure de surface sous Windows restent à faire.",
        ],
    ),
    Release(
        "0.39.0", "2026-12-20", "« Préparation » lançait la production · le tableau des points critiques",
        added=[
            "<b>Le graphe QTAIM en trois dimensions est la vue par défaut de l'onglet Images.</b> Une "
            "projection superpose des atomes et fige un angle ; la vue qu'on tourne montre la même "
            "chose et laisse choisir. Les figures restent dans la liste, à un clic.",
            "<b>Le tableau des points critiques a une colonne pour les atomes concernés</b> (« 13H · "
            "53N ARG394 »), une case par point pour le masquer, et les contacts ligand–site passent "
            "en premier. Sans le sujet, le tableau ne donnait que des nombres ; avec deux cents "
            "lignes dont les treize utiles au milieu, il ne se lisait pas.",
            "<b>L'énergie d'Espinosa est donnée pour tous les points</b>, et non plus seulement pour "
            "les contacts : la formule s'applique à tout point de liaison, c'est son interprétation "
            "comme énergie d'interaction qui est réservée aux contacts à couche fermée.",
            "<b>Nouveaux interrupteurs</b> : points critiques d'interaction, internes au ligand, "
            "internes au site (décochés d'office — ce sont les plus nombreux), hydrogènes portés par "
            "les carbones du site, et numéros des atomes.",
            "<b>Les cartes de densité et de laplacien se refont sous l'angle de l'écran.</b> Une carte "
            "est une coupe : tout dépend du plan, qui était imposé par le premier contact de la liste.",
            "<b>La pastille d'un résidu prend la place de son carbone alpha</b> et hérite de ses "
            "liaisons. Une chaîne latérale s'écrit R–reste : c'est à la place du R que son nom doit se "
            "trouver, et non collée au soufre d'une méthionine avec la chaîne de part et d'autre.",
        ],
        fixed=[
            "<b>Dans la conduite pas à pas, cliquer « Préparation » lançait en réalité une "
            "production.</b> Les étapes « Préparation » et « Minimisation » ne figuraient pas dans la "
            "liste qui se termine par un arrêt : elles tombaient dans l'aiguillage par tâche, où « md » "
            "veut dire production. Une boîte fraîchement solvatée porte des contacts que personne n'a "
            "défaits, les forces y valent 10⁵ kJ/mol/nm, et la trajectoire partait en NaN au premier "
            "pas — en annonçant « divergé pendant production » alors qu'on avait demandé la "
            "préparation. C'est l'explication de tous les échecs rapportés cette semaine.",
            "<b>Le système n'est plus reconstruit à chaque étape.</b> Il l'était en repartant du PDB, "
            "et la solvatation ne place pas le même nombre de molécules d'eau d'une fois sur l'autre : "
            "l'état laissé par l'étape précédente ne correspondait plus, et OpenMM refusait de le "
            "charger. Il est maintenant enregistré une fois et repris tel quel — ce qui épargne aussi "
            "plusieurs minutes à chaque clic.",
            "<b>Une étape dont la précédente n'a pas été faite est refusée</b>, avec le nom de celle "
            "qui manque, au lieu de diverger une demi-heure plus tard.",
            "<b>Un hydrogène suit désormais son atome lourd dans la région quantique.</b> La sphère de "
            "sélection coupait des méthyles en deux : le carbone retenu, un de ses hydrogènes dehors. "
            "La liaison C–H coupée était alors rebouchée par un hydrogène posé très exactement là où "
            "se trouvait celui qu'on venait d'exclure — d'où deux hydrogènes au même endroit — et les "
            "hydrogènes dont le porteur était dehors flottaient seuls.",
        ],
    ),
    Release(
        "0.38.0", "2026-12-20", "La divergence de la MD avait une cause, et elle est nommée",
        added=[
            "<b>Lilian vérifie que le pas de temps est compatible avec la masse des hydrogènes</b>, "
            "au réglage comme au lancement. Deux femtosecondes demandent que les liaisons avec "
            "l'hydrogène soient contraintes ; au-delà, il faut leur avoir transféré de la masse. Ce "
            "n'est pas une précaution mais une condition de stabilité : le pas doit rester bien en "
            "dessous de la période du mouvement le plus rapide qui subsiste. Un avertissement rouge "
            "s'affiche sous le champ, et le journal le redit avant le premier pas.",
            "<b>Le journal du moteur s'ouvre en grand</b>, dans une fenêtre où il se lit et se "
            "sélectionne, et qui continue de suivre le calcul. La console tient sur quatre lignes au "
            "bas d'une fenêtre chargée, alors qu'un diagnostic de divergence en fait trente.",
            "<b>La préparation du système rapporte son avancement</b> — lecture, résidus manquants, "
            "hydrogènes au pH choisi, solvatation, champ de forces. Elle prend plusieurs minutes, et "
            "une barre à zéro ne distingue pas un calcul qui avance d'un calcul bloqué.",
            "<b>La masse des hydrogènes figure dans l'état du système</b> rapporté en cas de "
            "divergence, avec la mention explicite de la répartition de masse, appliquée ou non.",
        ],
        fixed=[
            "<b>La campagne QTAIM/MM plantait au premier docking réussi</b> : le récepteur protoné "
            "était rangé dans un attribut dont j'avais écrit le nom de mémoire. Corrigé, et la "
            "méthode est désormais exercée pour de bon dans les tests — c'est la lecture seule qui "
            "avait laissé passer la faute.",
            "<b>Quand la cause d'une divergence est connue, elle est nommée</b> au lieu d'être noyée "
            "dans une liste de trois pistes. Sur le dernier échec rapporté : 4 fs, 18 099 contraintes, "
            "hydrogènes à 1,008 u — la répartition de masse n'était pas appliquée, et aucune "
            "trajectoire ne tient dans ces conditions.",
        ],
    ),
    Release(
        "0.37.0", "2026-12-19", "Le site est protoné · vue 3D utilisable · allocations plafonnées",
        added=[
            "<b>Le récepteur est protoné au pH choisi, et la région quantique est découpée dans "
            "CE récepteur-là.</b> Elle l'était dans le fichier cristallographique brut, qui ne "
            "contient aucun hydrogène — les rayons X ne les voient pas. Une analyse QTAIM d'une "
            "interface sans les hydrogènes du site ne décrit pas les liaisons hydrogène, c'est-à-dire "
            "l'essentiel de ce qu'elle mesure. Le docking protonait déjà la cible avec PDBFixer : il "
            "suffisait de se servir de son résultat. Réglage « pH de protonation » dans les paramètres.",
            "<b>Tableau des points critiques dans la vue 3D</b> : numéro, type, ρ, ∇²ρ et énergie "
            "d'Espinosa, avec les numéros affichables sur la vue pour faire le lien. L'énergie reste "
            "vide là où elle n'a pas de sens plutôt que d'afficher un nombre qui n'en a pas.",
            "<b>Journal PySCF conservé dans un fichier</b>, réglages du calcul compris, dont le chemin "
            "est donné en cas d'échec. « Voir le journal » supposait que la fenêtre soit encore "
            "ouverte et qu'on ait pensé à faire défiler.",
            "<b>Le diagnostic d'une dynamique qui diverge est écrit dans un fichier</b> et rapporte "
            "désormais la boîte, la coupure, les contraintes, le pas de temps et la plateforme — avec "
            "un avertissement si la boîte est plus petite que deux fois la coupure, ce qui fausse "
            "toutes les forces.",
        ],
        fixed=[
            "<b>Les noms des résidus n'apparaissaient jamais dans la vue 3D.</b> La projection était "
            "appelée avec la largeur de la vue au lieu de son centre : tout tombait au double de la "
            "bonne distance, donc hors du cadre.",
            "<b>Les pastilles de résidu ne font plus un éventail de traits.</b> Reliées à chacun de "
            "leurs atomes et posées sur le barycentre, elles masquaient le résidu qu'elles nomment. "
            "Elles sont maintenant écartées et reliées par un seul trait.",
            "<b>Cocher une case ne recadre plus la vue 3D.</b> On perdait son angle à chaque clic, ce "
            "qui rendait le réglage inutilisable.",
            "<b>La molette zoome enfin sur les figures</b> de la galerie — elle était mangée par la "
            "zone défilante — et l'image est recadrée quand la fenêtre change de taille, au lieu de "
            "rester minuscule au milieu d'un grand rectangle sombre.",
            "<b>Trois allocations dont la taille suivait les données sont plafonnées</b> : le nombre "
            "de pixels d'une figure (60 millions, soit déjà plus de 900 points par pouce sur une page "
            "A4), le calcul du côté des triangles de la surface (140 Mo d'un seul tenant sur une "
            "région QM ordinaire), et le journal du moteur. C'est la même faute que celle qui faisait "
            "échouer PySCF, et c'est le genre d'allocation que Windows refuse en emportant le "
            "processus au milieu d'une campagne.",
            "<b>Un attribut supprimé par le compilateur de nuanceurs recevait quand même un tableau</b>, "
            "à la position -1. Certains pilotes écrivent alors dans l'attribut 0, c'est-à-dire la "
            "position : une géométrie parasite en forme de quadrilatère apparaissait sur la surface.",
        ],
    ),
    Release(
        "0.36.0", "2026-12-19", "Le graphe moléculaire était incomplet · PySCF tenait en mémoire",
        added=[
            "<b>Pastilles de résidu dans la vue 3D</b> : une grosse boule verte au centre de chaque "
            "acide aminé, reliée à ses atomes, avec son nom et son numéro écrits par-dessus. Les "
            "points critiques, eux, sont trois fois plus petits — un point critique n'est pas un atome.",
            "<b>Zoom à la molette sur les figures</b> de la galerie, avec défilement. Une figure rendue "
            "à 600 points par pouce devenait un timbre-poste une fois ramenée à la taille du panneau.",
            "<b>Cartes de densité et de laplacien recentrées sur le ligand entier</b>, plus larges, avec "
            "le squelette projeté en trait pâle, la distance au plan écrite sur les atomes qui n'y sont "
            "pas, et le contact qui définit le plan nommé dans le sous-titre.",
            "<b>Le temps de chaque étape d'un calcul PySCF est écrit dans le journal.</b> Mesuré sur "
            "cyclopentane : optimisation 20 s, hessien 19 s, ESP 15 s, fonctions de Fukui 0,4 s — ce "
            "n'est pas Fukui qui coûte les minutes, et il fallait pouvoir le constater. Lilian dit "
            "aussi pourquoi un spectre infrarouge apparaît quand on ne l'a pas demandé.",
            "<b>Le journal de la dynamique moléculaire se copie et s'enregistre</b> d'un bouton, et "
            "l'échec fait désormais défiler la console jusqu'à lui.",
            "<b>L'avancement bouge à l'intérieur d'une pose</b> du docking QTAIM/MM — région QM, point "
            "simple, points critiques, puis chaque groupe de figures. Avec une seule molécule et une "
            "seule pose, la barre restait à 0 % pendant plusieurs minutes, puis tout disparaissait.",
        ],
        fixed=[
            "<b>Le graphe moléculaire était incomplet, et c'est le défaut le plus grave de cette "
            "version.</b> Sur un cyclopentane, deux liaisons C–C sur cinq portaient un point critique "
            "et aucune liaison C–H n'en portait. La graine d'un point de liaison était prise au minimum "
            "de densité du segment, ce qui suppose que ρ croît en s'approchant des noyaux : vrai d'une "
            "densité tous électrons, faux d'une densité de valence comme celle de xtb, où ρ vaut 0,017 "
            "sur un carbone contre 0,345 à 0,3 Å de là. La graine atterrissait donc sur un atome et le "
            "point de liaison disparaissait comme doublon. On ne retient plus que les minima intérieurs "
            "au segment : sur l'agrégat de l'utilisateur, les liaisons sans point critique passent de "
            "40 à 2.",
            "<b>Les points de noyau et de cage ne sont plus inventés sur une densité de valence</b>, où "
            "ils n'ont pas de sens, et la somme de Poincaré–Hopf n'est plus annoncée en échec pour une "
            "densité à laquelle le théorème ne s'applique pas. Les points de liaison et leurs grandeurs "
            "restent calculés et valides.",
            "<b>malloc(1600136696) failed in CVHFallocate_JKArray.</b> Le bloc d'intégrales sur grille "
            "était taillé en nombre de points, alors que sa taille vaut points × nao². Avec une base de "
            "qualité triple-zêta, 2 000 points réclamaient 1 598 Mo d'un seul tenant — l'allocation "
            "refusée, au mégaoctet près. Les blocs sont désormais taillés sur la mémoire.",
            "<b>La grille de densité des figures ne se matérialise plus en entier</b> et son bloc "
            "d'évaluation suit la base : 55 Mo au lieu de 239 Mo sur la région QM de l'utilisateur. "
            "C'était la même erreur que ci-dessus, au même endroit.",
            "<b>L'ESP et les fonctions de Fukui ont enfin leur surface allégée pour les rotations</b>, "
            "comme les orbitales depuis longtemps : quatre fois moins de triangles pendant qu'on tourne, "
            "la surface fine revenant dès que la main s'arrête.",
            "<b>Le diagnostic d'une dynamique qui diverge nomme un voisin utile.</b> Il désignait, pour "
            "un oxygène de l'eau, sa propre liaison O–H à sa longueur normale : vrai et sans intérêt. "
            "Les atomes du même résidu et les atomes liés sont écartés, l'énergie de chaque terme du "
            "champ de forces est donnée, et Lilian dit si l'état de départ était DÉJÀ mauvais — une "
            "étape qui diverge au pas 0 n'a rien cassé, elle a hérité.",
        ],
    ),
    Release(
        "0.35.0", "2026-12-19", "Occlusion des orbitales, MD qui dit qui a lâché, graphe QTAIM en 3D",
        added=[
            "<b>Vue 3D du graphe QTAIM.</b> La région QM, ses noyaux, ses points critiques et ses "
            "contacts, qu'on tourne à la souris jusqu'à l'angle qui dit quelque chose — puis un bouton "
            "refait la figure 2D <b>sous cet angle</b>. Un graphe projeté superpose des atomes, et le "
            "plan calculé automatiquement est le moins mauvais en moyenne, pas celui qui montre le "
            "contact dont on veut parler. Rien n'a été ajouté au moteur 3D : les points critiques sont "
            "des atomes fictifs à couleur imposée, les contacts des liaisons ordinaires.",
            "<b>Le graphe QTAIM se personnalise.</b> Une case par famille — points de liaison, de "
            "cycle, de cage, de noyau, contacts, liaisons H, squelette, noms de résidus, lettres, "
            "légende. Un graphe d'interface porte vite deux cents points critiques dont la plupart ne "
            "disent rien du contact étudié ; les masquer est la seule façon de le rendre lisible.",
            "<b>Les atomes du site sont en vert, d'autant plus foncé que l'élément est "
            "électronégatif</b>, avec sa lettre écrite dessus. Ils étaient tous du même gris : on ne "
            "pouvait pas dire si un contact touchait un carbone ou un oxygène sans revenir au tableau.",
            "<b>La légende est sortie du cadre</b>, dans sa propre bande, et dit explicitement à quoi "
            "correspond chaque pastille — rouge, orange, bleue, grise — avec le nombre de points de "
            "chaque sorte. Posée sur le dessin, elle cachait toujours quelque chose.",
            "<b>Démarrage progressif de la dynamique moléculaire.</b> La température monte en six "
            "paliers pendant que les atomes lourds du soluté sont tenus par un ressort qu'on desserre "
            "à chaque palier. Réglage « Démarrage progressif » ; à faux, on retrouve le départ direct.",
        ],
        fixed=[
            "<b>Un atome placé devant une orbitale ne la laisse plus passer.</b> Deux causes se "
            "cumulaient. La plage de profondeur était tirée des seuls lobes : un atome plus proche que "
            "le lobe le plus proche tombait devant le plan avant et se faisait découper, n'écrivant "
            "donc aucune profondeur — mesuré, cinq atomes sur neuf dans un cas ordinaire. Et "
            "l'occulteur était un disque plat posé à la profondeur du CENTRE de l'atome : tout lobe "
            "passant dans la moitié avant de la boule franchissait le test et se dessinait par-dessus. "
            "L'occulteur est désormais une vraie sphère, et les atomes entrent dans la plage.",
            "<b>« Particle coordinate is NaN » nomme maintenant l'atome.</b> L'énergie est regardée "
            "entre deux morceaux de pas : elle cesse d'être finie avant que le moteur ne s'en "
            "aperçoive, et le dernier état sain est encore en main. Lilian y relit les forces et dit "
            "quels atomes sont les plus sollicités, de quels résidus, et à quelle distance est leur "
            "voisin le plus proche — avec les trois causes habituelles, dans l'ordre.",
            "<b>Les figures QTAIM sont produites en trois processus au lieu d'un.</b> Un arrêt du "
            "système juste après le graphe emportait les quatre autres figures, qui n'avaient pourtant "
            "pas commencé. Le graphe, la surface et les trois cartes ont chacun leur processus ; une "
            "chute ne coûte plus que son groupe. Vérifié en tuant volontairement un groupe : quatre "
            "figures sur cinq survivent.",
        ],
    ),
    Release(
        "0.34.0", "2026-12-19", "Orbitales : plus de tri, plus de triangles. Deux arrêts brutaux corrigés",
        added=[
            "<b>Pré-passe de profondeur pour les surfaces translucides.</b> L'ordre dans lequel les "
            "lobes se mélangent ne cherche plus à être approché : il n'existe plus comme problème. On "
            "dessine d'abord toutes les surfaces sans couleur, en écrivant la profondeur ; il ne reste "
            "dans le tampon que la surface la plus proche de chaque pixel. On redessine ensuite avec la "
            "couleur, en ne laissant repasser que cette surface-là, mélangée une seule fois. Plus de "
            "tri, plus de découpage en paquets, plus de double mélange : <b>deux appels de dessin par "
            "image</b> au lieu de plusieurs centaines, quel que soit le nombre de lobes.",
            "<b>La géométrie n'est envoyée qu'une fois par maillage.</b> Elle était renvoyée à chaque "
            "bascule entre la version allégée des rotations et la surface complète, c'est-à-dire deux "
            "fois par geste : 103,6 ms d'envoi pour 0,9 ms de dessin. Les deux maillages cohabitent "
            "maintenant sur la carte.",
            "<b>Contour suréchantillonné à l'arrêt.</b> Les « triangles » qu'on voyait encore sur le "
            "bord d'un lobe ne venaient pas de l'éclairage — les normales sont prises sur le gradient "
            "et mesurées continues — mais de la silhouette elle-même, qui est une ligne brisée. L'image "
            "fixe est dessinée une fois et demie plus grande puis réduite : contour mesuré cinq fois "
            "plus lisse. Pendant qu'on tourne, l'inverse, la fluidité primant.",
            "<b>La plateforme CPU d'OpenMM est retrouvée.</b> « There is no registered Platform called "
            "\"CPU\" » ne parle pas du processeur : les plateformes de calcul sont des greffons chargés "
            "depuis un dossier dont le chemin est figé à la compilation du paquet — celui de la machine "
            "qui l'a fabriqué. Sur un environnement téléchargé puis posé ailleurs, ce dossier n'existe "
            "pas et il ne reste que « Reference », cent fois plus lente et pas prévue pour un système "
            "solvaté. Lilian cherche le vrai dossier et le lui donne.",
            "<b>Le journal de la MD dit maintenant quelles plateformes sont chargées et pourquoi les "
            "autres ne le sont pas</b>, et refuse de lancer un système solvaté sur « Reference » plutôt "
            "que de laisser tourner des heures pour rien.",
        ],
        fixed=[
            "<b>Arrêts brutaux (code 3221225477) de la dynamique moléculaire et des figures QTAIM.</b> "
            "Deux travaux sans rien de commun sauf le dossier des moteurs, qui réunit des paquets "
            "compilés par des chaînes différentes : OpenMM, PySCF et numpy apportent chacun son "
            "exécution OpenMP, et deux d'entre elles chargées ensemble font tomber le processus sans "
            "message ni trace Python. La garde prévue pour ce cas est désormais posée sur tous les "
            "processus lancés par Lilian.",
            "<b>Textes en carrés vides sur les figures QTAIM.</b> Le processus des figures tournait "
            "sous la plateforme Qt « offscreen », qui sous Windows ne voit aucune police du système. "
            "Peindre dans une image n'ouvre aucune fenêtre : la plateforme native convient.",
            "<b>Les figures déjà produites ne sont plus perdues</b> si le processus tombe en route : le "
            "compte rendu est réécrit sur le disque après chaque figure, et le père garde ce qui a été "
            "fait au lieu de tout jeter.",
            "<b>Étiquette « de » posée au milieu du graphe QTAIM.</b> Les hydrogènes ajoutés pour "
            "refermer les liaisons coupées en bord de région QM portent l'étiquette « H de rebouchage » ; "
            "le deuxième mot en était pris pour un nom de résidu, et les quatorze se retrouvaient "
            "réunis sous une étiquette « de ».",
        ],
    ),
    Release(
        "0.33.0", "2026-12-19", "Mélange alpha corrigé, figures hors processus, lxml embarqué",
        added=[
            "<b>Les figures sont produites dans un processus à part.</b> C'est l'étape qui alloue le "
            "plus et qui touche le plus de code natif — grilles de plusieurs millions de points, images "
            "de 5 000 pixels de côté, densités atomiques calculées par PySCF, dont le noyau est en C et "
            "dont le support de Windows n'est pas officiel. Tant qu'elle se faisait dans le processus "
            "principal, un arrêt au niveau du système emportait le logiciel ET la campagne. Le pire des "
            "cas est désormais « cette pose n'a pas de figures », avec le code de sortie traduit dans le "
            "journal ; la campagne continue.",
            "<b>Le diagnostic de la vue 3D détaille les étapes</b> : envoi de la géométrie, dessin, "
            "relecture de l'image. Cette dernière oblige la carte à terminer son travail puis à "
            "redescendre l'image vers le processeur ; son coût suit le nombre de pixels, pas le nombre "
            "de triangles, et c'est elle qui domine une fois le reste assaini.",
            "<b>Le test d'environnement importe vraiment les modules</b> au lieu de les chercher sur le "
            "disque, et il connaît enfin openmmforcefields, lxml et NAGL.",
        ],
        fixed=[
            "<b>Un atome situé derrière une surface transparaissait deux fois trop.</b> Le mélange "
            "appliquait la même formule aux quatre canaux, si bien que le canal alpha recevait α·α au "
            "lieu de α — 0,846 au lieu de 0,92 après une paroi. L'image rendue est ensuite POSÉE sur la "
            "molécule déjà peinte, et Qt se fie à cet alpha : mesuré, 22 niveaux de rouge en trop sur un "
            "atome clair, et d'autant plus que le nombre de parois superposées variait — d'où les "
            "plaques claires qui suivaient la géométrie. Le canal alpha a maintenant sa propre formule, "
            "celle de l'opérateur « over » prémultiplié.",
            "<b>Un disque centré sur chaque atome perdait le canal dominant du lobe</b> — turquoise au "
            "milieu d'un lobe rouge, olive au milieu d'un bleu. C'est la signature d'un masque de "
            "couleur partiel. Le passage qui écrit la profondeur des atomes est désormais verrouillé "
            "deux fois : masque de couleur ET mélange ZERO × source + UN × destination, qui ne peut "
            "rien écrire quoi qu'il arrive.",
            "<b>La préparation d'une dynamique avec ligand s'arrêtait sur « No module named lxml »</b>, "
            "après la solvatation. openmmforcefields en a besoin pour écrire le modèle de résidu du "
            "ligand, mais il s'importe très bien sans : le contrôle de construction passait donc au "
            "vert. lxml est maintenant installé sans condition et vérifié pour lui-même. Licence BSD à "
            "trois clauses, libre et redistribuable.",
            "<b>Pendant une rotation, la vue 3D rend aux trois quarts de la résolution</b> — 44 % de "
            "pixels en moins à relire, pour une image qu'on ne regarde pas fixement. C'est déjà pour "
            "cela qu'un maillage allégé y est utilisé.",
        ],
    ),
    Release(
        "0.32.0", "2026-12-19", "La carte graphique fait enfin le travail, charges du ligand, grille plafonnée",
        added=[
            "<b>Les charges du ligand ont trois recours, du plus fidèle au plus grossier.</b> AM1-BCC "
            "d'abord ; puis NAGL, un réseau entraîné à reproduire AM1-BCC, qui donne le même résultat à "
            "0,01 e près en quelques millisecondes ; puis Gasteiger, et dans ce cas le journal le dit "
            "franchement — utilisable pour dégrossir, pas pour un résultat publiable. Ce qui a été "
            "retenu est toujours écrit, car cela se répercute sur toutes les énergies électrostatiques.",
            "<b>La grille de densité s'adapte à la taille de l'agrégat</b> et s'évalue par tranches.",
        ],
        fixed=[
            "<b>Les orbitales ramaient parce que la carte graphique ne faisait presque rien.</b> La "
            "géométrie lui arrivait DÉJÀ projetée à l'écran : à chaque image, le processeur "
            "retransformait les 59 000 triangles en numpy, tournait leurs normales et assemblait un "
            "tableau neuf — et comme ce tableau était neuf, les trois tampons de la carte étaient "
            "réalloués et renvoyés en entier. Il ne restait à la carte que la rastérisation, la seule "
            "partie qui ne coûtait rien. Les tableaux de la surface partent désormais tels quels, une "
            "fois, et toute la transformation tient dans une matrice — vérifiée au millième de pixel "
            "près contre la projection de la caméra, perspective comprise, et dont l'ordre en "
            "profondeur est exactement celui de la caméra.",
            "<b>Le découpage avant/arrière des surfaces est retiré.</b> Mesuré en rastérisant la même "
            "orbitale repliée : à nombre de paquets égal il est un peu MOINS fidèle qu'un simple "
            "dessin dans l'ordre (1,53 % d'écart contre 0,84 %), pour deux fois plus d'appels de "
            "dessin. Les paquets sont aussi quatre fois plus gros : 27 appels par image au lieu de 420.",
            "<b>Le cache des paquets ne servait jamais</b> : il était indexé par le dictionnaire qui "
            "transporte le tableau, reconstruit à chaque image. Il l'est maintenant par le tableau.",
            "<b>La préparation d'une dynamique échouait sur « No registered toolkits can provide the "
            "capability assign_partial_charges ».</b> AM1-BCC, le défaut d'OpenFF, demande AmberTools — "
            "aucun binaire Windows — ou OpenEye, sous licence commerciale.",
            "<b>Le logiciel se fermait d'un coup pendant les figures</b> avec une soixantaine d'atomes "
            "en région quantique. La grille de densité couvrait alors 25 Å de côté, soit 2,7 millions "
            "de points demandés en une seule fois : l'allocation dépassait plusieurs gigaoctets et le "
            "système tuait le processus sans un mot.",
            "<b>Le journal de la dynamique est réduit de moitié</b> au profit des réglages.",
        ],
    ),
    Release(
        "0.31.0", "2026-12-18", "Surfaces sans marbrure, figures lisibles à 600 dpi, dynamique qui échoue vite",
        added=[
            "<b>Les figures sortent à 600 dpi</b>, résolution inscrite dans le fichier. Sans elle, un "
            "PNG de 5 000 pixels est importé à 96 dpi par un traitement de texte, qui l'étale sur un "
            "mètre. La vue d'isodensité, rastérisée par le processeur, est plafonnée à trois fois la "
            "taille d'écran : elle sort plus petite en centimètres, jamais floue.",
            "<b>Un « ? » à côté de chaque figure</b> : ce qu'elle est, à quoi elle sert, comment la "
            "lire, et ce qu'elle ne dit pas — avec les ordres de grandeur qui permettent de juger "
            "(ρ ≈ 0,002 pour un contact de van der Waals, 0,01 à 0,03 pour une liaison hydrogène).",
            "<b>Le nombre de cœurs est réglable</b> pour le QTAIM ; 0 vaut automatique, c'est-à-dire "
            "tous sauf un. Le point simple tournait sur DEUX cœurs en dur, quelle que soit la machine.",
            "<b>Le mode comparatif montre sa liste de résidus</b> dès qu'on le choisit, en recalculant "
            "l'union sur toutes les molécules et leurs conformères, au lieu de laisser croire que rien "
            "n'a changé.",
            "<b>La livraison est scindée en parties de moins de 100 fichiers</b>, la limite d'un envoi "
            "par l'interface web de GitHub.",
        ],
        fixed=[
            "<b>Les surfaces étaient marbrées de plaques plus sombres et un lobe passait encore devant "
            "un autre.</b> Dessiner « toutes les parois arrière puis toutes les parois avant » n'est "
            "exact que pour une forme CONVEXE ; un lobe d'orbitale ne l'est pas, et un rayon qui le "
            "traverse coupe sa surface quatre fois ou davantage. Mesuré en rastérisant le même maillage "
            "selon les deux schémas : l'ancien s'écartait d'un tri exact par triangle sur <b>36,5 % des "
            "pixels</b>. Les triangles sont maintenant rangés en paquets compacts, ordonnés par "
            "profondeur à chaque image — <b>0,1 %</b> d'écart, et rien ne repart sur la carte.",
            "<b>L'affichage d'une surface était long.</b> Le découpage en composantes connexes demandait "
            "scipy et jusqu'à 250 ms à chaque arrivée de maillage ; le découpage en paquets en prend 4.",
            "<b>La dynamique divergeait encore en « Particle position is NaN ».</b> Le ligand repéré "
            "dans le PDB partait sans ordres de liaison ni hydrogènes — un fichier PDB n'en porte pas — "
            "et le champ de force lui donnait des paramètres qui ne correspondaient à rien. Il est "
            "maintenant écrit explicitement en .sdf, avec ses liaisons et ses hydrogènes : c'est la "
            "molécule montrée par « Voir le ligand détecté en 2D » qui est simulée, et son SMILES est "
            "noté dans le journal.",
            "<b>L'échec arrivait après de longues minutes.</b> Un système intenable se reconnaît dès la "
            "fin de la minimisation — énergie non finie, ou deux atomes à moins de 0,05 nm — et c'est "
            "maintenant vérifié là, en une seconde, avec le contact le plus serré indiqué dans le "
            "journal, au lieu d'être découvert à la production.",
            "<b>Le graphe QTAIM était illisible.</b> Les liaisons venaient des chemins de liaison, qui "
            "ne sont pas des liaisons chimiques : il manquait celles où la densité est plate et il en "
            "apparaissait entre atomes éloignés, d'où des carbones isolés et des C–H impossibles. Le "
            "squelette est désormais celui des rayons covalents, les points critiques se posent "
            "par-dessus. Le ligand est gros et cerclé de noir, le site pâle, et chaque résidu porte son "
            "nom et son numéro (SER102, LEU55) écrits une fois au milieu de ses atomes.",
            "<b>Le tableau était illisible dans un tableur</b> et <b>le journal de la dynamique prenait "
            "trop de place</b> : sa hauteur baisse d'un cinquième au profit des réglages.",
        ],
    ),
    Release(
        "0.30.0", "2026-12-18", "Lobes triés un par un, région QM comparative, images dans le logiciel",
        added=[
            "<b>Deux modes de région quantique.</b> <i>Adaptative</i> — celle d'avant — applique le "
            "rayon autour de chaque pose : au plus juste, au moins cher, mais deux ligands qui ne se "
            "posent pas au même endroit se retrouvent entourés d'acides aminés différents, et leurs "
            "énergies ne portent plus sur le même objet. <i>Comparative</i> relève les résidus proches "
            "de CHAQUE pose puis impose l'union à toutes : même environnement pour tous, donc "
            "comparaison franche, pour un coût nettement supérieur.",
            "<b>Un onglet « Images ».</b> Les figures s'ouvrent dans le logiciel, pose par pose ; le "
            "dossier reste accessible mais n'est plus obligatoire. Quand une figure manque, la galerie "
            "dit pourquoi au lieu de laisser un vide — et les échecs sont désormais comptés dans le "
            "compte rendu final, alors qu'ils défilaient dans un journal que personne ne relit.",
            "<b>Le complexe quantique est écrit en .pdb</b> à côté de chaque pose, avec ses acides "
            "aminés nommés et numérotés et les hydrogènes de rebouchage dans un résidu CAP à part. Le "
            ".xyz ne portait ni résidu ni chaîne : l'agrégat n'y était qu'un nuage d'atomes anonymes.",
            "<b>La jauge de chargement est un cadran</b> : un disque gris qui se remplit de bleu dans "
            "le sens horaire, avec le pourcentage au centre.",
            "<b>Chaque pose dit où passe son temps</b> dans le journal : nombre d'atomes quantiques "
            "(ligand, récepteur, rebouchage), durée du point simple, durée de la topologie. « Cinq "
            "minutes pour du CO2 » ne se discute pas tant qu'on ignore ce qui a été calculé — "
            "l'agrégat n'est pas le ligand, et la recherche des points critiques balaie une grille "
            "dont la taille ne dépend pas de celle du ligand.",
        ],
        fixed=[
            "<b>Un lobe rouge passait derrière un lobe bleu pourtant plus loin</b>, et le maillage se "
            "brouillait là où deux lobes se recouvrent. Le tri par profondeur portait sur les SURFACES, "
            "or une surface d'orbitale les contient tous : le maillage positif d'une orbitale d a son "
            "centre sur le noyau, exactement entre ses deux lobes, et trier là-dessus ne veut rien "
            "dire. Chaque lobe est maintenant isolé à l'arrivée du maillage (22 ms pour 77 000 "
            "triangles, une seule fois) et trié pour lui-même.",
            "<b>Les orbitales ne cachaient les atomes qu'en leur centre.</b> Les occulteurs étaient des "
            "points, et leur taille est plafonnée par le pilote — souvent 63 pixels. Ce sont maintenant "
            "des quadrilatères dilatés dans le nuanceur, sans limite de taille.",
            "<b>La dynamique divergeait sur « Particle position is NaN »</b> après des avertissements "
            "« duplicate atom » que rien ne reliait entre eux. Quand un ligand arrive avec plusieurs "
            "atomes portant le même nom, OpenMM n'y voit qu'un seul atome : la topologie construite est "
            "fausse, des atomes se superposent, et les forces explosent mille lignes plus loin. Les "
            "noms sont rendus uniques avant toute lecture du fichier, les coordonnées intactes. Le "
            "message d'OpenMM est en outre traduit — la table ne connaissait que « Particle coordinate "
            "is NaN », si bien que la trace Python brute remontait jusqu'à l'écran.",
            "<b>Le tableau final était illisible dans un tableur</b> : « ligandâ€“protÃ©ine », "
            "« molÃ©cule dessinÃ©e ». Un tableur ouvre un .csv dans l'encodage de la machine et non dans "
            "celui du fichier. Entêtes en anglais sans accent et abrégées (BCP, RCP, CCP), valeurs "
            "translittérées, signature UTF-8 en tête.",
            "<b>Un benzène ressortait avec deux doubles liaisons au lieu de trois</b> dans le ligand "
            "détecté par la dynamique. Il suffit qu'une arête du cycle soit un peu longue pour qu'elle "
            "soit lue comme simple. La longueur de chaque arête est incertaine, mais le fait que les "
            "six soient toutes entre 1,31 et 1,45 Å ne l'est pas : c'est la signature d'un cycle "
            "délocalisé, et un tel cycle alterne. Tenu sur vingt-cinq molécules, liaison par liaison, "
            "et jusqu'à ±0,06 Å de bruit sur la géométrie.",
            "<b>Le bouton « Test QM » était en double</b> dans l'onglet de la région quantique, l'un "
            "resté d'avant la liste des résidus.",
            "<b>Dans la fenêtre de dynamique, le journal restait coupé</b> à l'ouverture, puis prenait "
            "toute la place après un agrandissement. Les facteurs d'étirement d'un séparateur ne "
            "répartissent que la place EN PLUS : les deux hauteurs sont maintenant posées une fois, en "
            "proportion, et la poignée appartient ensuite à celui qui regarde.",
            "<b>La fin du docking menait à l'onglet 5</b> au lieu de l'onglet 4.",
        ],
    ),
    Release(
        "0.29.0", "2026-12-18", "Docking qui retient enfin ses poses, orbitales sans à-coups",
        added=[
            "<b>Les ordres de liaison d'un ligand de PDB sont déduits des LONGUEURS.</b> Un fichier PDB "
            "n'en porte aucun et ses ligands n'ont le plus souvent pas d'hydrogène : la perception "
            "habituelle, qui raisonne sur les valences, s'arrête net. La longueur, elle, est mesurée — "
            "une C–C de 1,39 Å est aromatique, une de 1,53 Å ne l'est pas. Le ligand détecté par la "
            "fenêtre de dynamique revient donc avec ses doubles liaisons, ses cycles et ses NH, comme "
            "dans l'éditeur 2D. Vérifié liaison par liaison sur vingt-cinq molécules (benzamidine, "
            "adénine, guanosine, caféine, aspirine, sulfanilamide, phosphate…).",
            "<b>L'exhaustivité est expliquée pour ce qu'elle est</b> : le nombre de recherches "
            "indépendantes que lance Vina, chacune depuis une orientation tirée au sort. Ce n'est ni une "
            "finesse de grille ni une précision d'énergie — la fonction de score ne change pas.",
            "<b>Une poignée sépare les réglages du journal</b> dans la fenêtre de dynamique. La console "
            "était coincée à 110 pixels : c'est pourtant là que le moteur écrit l'heure de chaque "
            "sauvegarde, donc le moment où l'on peut quitter.",
            "<b>Les codes de plantage de Windows sont traduits.</b> « code 3221225477 » avec un journal "
            "muet devient « violation d'accès mémoire dans une bibliothèque native », suivi de ce qu'il "
            "faut essayer. Le processus ayant été tué par le système avant d'écrire quoi que ce soit, "
            "aucune trace Python n'existe : le code de sortie est la seule information disponible.",
        ],
        fixed=[
            "<b>Le docking QtaiM/MM ne retenait AUCUNE pose</b>, avec un message qui ne pouvait pas "
            "être lu : « 31 atomes au lieu de 31 ». La pose était comparée au ligand de départ ORDRE "
            "COMPRIS, alors qu'Open Babel et Meeko réécrivent le fichier et replacent couramment les "
            "hydrogènes en fin de liste. C'est la composition qui est désormais comparée — et le refus "
            "donne la formule brute des deux côtés. L'ordre propre à la pose voyage avec elle jusqu'à "
            "l'agrégat quantique, qui était l'autre moitié du problème : associer des coordonnées aux "
            "éléments d'un autre ordre aurait donné des nombres faux sans rien signaler.",
            "<b>Les orbitales : 69 ms par image en rotation, 234 ms sur la surface complète.</b> Le tri "
            "par profondeur portait sur les 103 000 TRIANGLES, et chaque image recopiait puis renvoyait "
            "onze méga-octets de sommets réordonnés — un travail de processeur, exactement "
            "proportionnel au nombre de triangles, pendant que la carte dessinait le tout en moins "
            "d'une milliseconde. Un lobe étant une surface fermée, il suffit d'ordonner les SURFACES "
            "entre elles et de dessiner chacune en deux passes, paroi arrière puis paroi avant. Le tri "
            "porte sur une poignée de nombres (0,013 ms au lieu de 11 ms pour les seules positions) et "
            "la géométrie ne repart plus jamais sur la carte.",
            "<b>Les atomes n'étaient cachés par les orbitales qu'en leur centre.</b> Les occulteurs "
            "étaient des points, et `gl_PointSize` est plafonné par le pilote — souvent à 63 pixels. "
            "Dès qu'on zoomait, l'occulteur restait petit et la surface repassait par-dessus le "
            "pourtour de la boule. Ce sont maintenant des quadrilatères, sans limite de taille.",
            "<b>Décocher « montrer le ligand co-cristallisé » laissait ses atomes à l'écran</b>, privés "
            "de leurs liaisons : il était dessiné DEUX fois, en bâtons par un chemin et en semis de "
            "pastilles par l'autre, et la case ne coupait que le premier.",
            "<b>Le pourcentage d'avancement du docking ne bougeait pas.</b> Il ne progressait qu'entre "
            "deux molécules ; avec la molécule dessinée, c'est-à-dire une seule, la barre restait à "
            "zéro du début à la fin et rien ne distinguait un docking qui travaille d'un docking figé.",
            "<b>Le texte de l'écran de chargement se lisait par-dessus la protéine.</b> Une feuille de "
            "style ne peint pas le fond d'une classe dérivée de QWidget : le voile restait transparent. "
            "Il est maintenant peint directement.",
            "<b>La fin du docking menait à l'onglet 5</b> en sautant par-dessus l'onglet 4, qui est "
            "celui où l'on choisit les poses à analyser.",
        ],
    ),
    Release(
        "0.28.0", "2026-12-18", "Ligand du cristal affichable, ruban nettoyé, chemins accentués acceptés",
        added=[
            "<b>Un bouton montre ou masque le ligand co-cristallisé</b> dans l'onglet de docking "
            "QtaiM/MM, à côté de l'export en .glb. Il n'entre pas dans le calcul — notre molécule vient "
            "prendre sa place — mais le voir dit d'un coup d'œil si la boîte tombe au bon endroit. Le "
            "masquer ne change rien à la région quantique : c'est un repère, pas une entrée.",
            "<b>Le ligand du cristal est tracé en bâtons</b> et non plus en semis de pastilles. Les "
            "liaisons sont déduites des distances — un PDB ne les porte pas — et l'on reconnaît enfin la "
            "molécule au lieu d'un nuage de points sans forme.",
            "<b>La fenêtre de dynamique s'ouvre en grand d'emblée.</b> Une dynamique se suit longtemps : "
            "l'agrandir à la main chaque fois n'avait aucune raison d'être.",
        ],
        fixed=[
            "<b>L'éditeur 2D plantait au bouton Config, sur « NameError: name '_drawn' is not "
            "defined ».</b> Le dessin de la stéréochimie lisait un nom posé par une AUTRE méthode : il "
            "existait pendant le dessin de la molécule, plus au moment d'écrire les descripteurs. La "
            "liste des atomes dessinés est maintenant reconstruite sur place. Une vérification des "
            "portées parcourt désormais tout le fichier et refuserait la même faute ailleurs.",
            "<b>Les orbitales retombaient encore sur le processeur, à trois images par seconde.</b> Le "
            "dernier argument de `glDrawElements` est un pointeur que PySide6 refuse sous toutes ses "
            "formes : `None` lève une TypeError, et `0` une ValueError — c'est la seconde qui restait. Le "
            "tampon d'indices est abandonné : les sommets sont réordonnés et dessinés par `glDrawArrays`, "
            "qui ne prend aucun pointeur. On transfère un peu plus et cela fonctionne, ce qui vaut mieux "
            "qu'une économie qui coupe la carte graphique pour toute la session.",
            "<b>Des traînées claires barraient l'espace entre les chaînes</b> de la protéine. Un chemin "
            "est REMPLI si un pinceau est actif, et le pinceau restait celui de l'atome peint juste "
            "avant : le ruban se remplissait d'un aplat translucide. On croyait à une densité de surface, "
            "c'était une fuite d'état du dessinateur.",
            "<b>Le docking échouait sur « Bad output file ... molécule dessinée\\dock_01\\"
            "ligand_input.sdf ».</b> Open Babel et Meeko reçoivent les chemins en ligne de commande et "
            "n'acceptent ni accent ni espace. Le nom de DOSSIER est désormais translittéré ; celui "
            "qu'affiche l'interface reste le vôtre.",
            "<b>Le ligand détecté dans le PDB était méconnaissable</b> dans la fenêtre de dynamique : des "
            "symboles isolés alignés en colonne, alors que la formule brute était juste. Deux étapes "
            "manquaient — déduire les liaisons des distances, puis calculer une disposition à plat.",
            "<b>Les textes des réglages étaient rognés en plein écran</b> dans la fenêtre de dynamique, "
            "et revenaient en changeant d'étape puis en revenant. La disposition n'était pas recalculée "
            "après l'agrandissement.",
        ],
    ),
    Release(
        "0.27.0", "2026-12-18", "Fenêtre de dynamique refaite, orbitales débloquées, valences douteuses signalées",
        added=[
            "<b>La fenêtre de dynamique est refaite autour d'une FRISE D'ÉTAPES</b>, à la place des "
            "onglets. Un cercle par étape, de la préparation à MM-GBSA, colorié selon son état : gris à "
            "faire, jaune en cours, vert avec une coche une fois faite, orange quand elle est faite mais "
            "sous d'autres réglages que ceux affichés. Une dynamique est une suite, pas un ensemble "
            "d'onglets qu'on visite dans le désordre, et son état doit se lire d'un coup d'œil. Les "
            "réglages affichés sont ceux de la SEULE étape choisie — on ne cherche plus un champ parmi "
            "quatre-vingts — et la barre d'avancement est passée au-dessus de la console, là où on "
            "regarde.",
            "<b>Détection du ligand contenu dans le PDB</b>, avec un bouton « voir le ligand détecté en "
            "2D ». C'est ainsi qu'on enchaîne après un docking : la pose est déjà dans le complexe, et "
            "aller rechercher un fichier séparé n'ajoute qu'une occasion de se tromper de molécule.",
            "<b>Nouvelle étape « Analyse »</b>, séparée de la production : RMSD de la protéine et du "
            "ligand, RMSF, contacts et liaisons hydrogène. Elle relit la trajectoire déjà produite, donc "
            "changer un seuil de contact ou l'occupation minimale d'une liaison hydrogène ne demande plus "
            "de refaire des heures de dynamique.",
            "<b>Les centres asymétriques sans configuration précisée sont signalés</b> dans l'éditeur 2D. "
            "Une molécule dessinée à plat n'a pas de configuration : rien ne s'affichait, et l'on croyait "
            "la fonction en panne alors qu'elle disait la vérité. Un « (?) » distingue désormais « aucun "
            "centre » de « centre non précisé » — c'est le second qu'il faut corriger, en traçant une "
            "liaison en coin.",
            "<b>Conformères du docking QtaiM/MM : énergie et écart au premier.</b> « conformère 3 » ne "
            "dit rien ; « conformère 3 · +2,4 kcal/mol · RMSD 1,8 Å » dit à quel point il est peuplé et à "
            "quel point il diffère. L'écart se mesure APRÈS superposition : ici on compare des formes, "
            "pas des emplacements.",
            "<b>La protéine s'affiche en ruban coloré</b> dans l'onglet de docking QtaiM/MM, avec la "
            "boîte posée dessus et les composants cochés en évidence — la même vue qu'après un docking "
            "classique. Plusieurs milliers de points gris ramaient et ne montraient rien.",
            "<b>Les composants hétéro sont regroupés par espèce.</b> Une structure contient couramment "
            "quatre-vingts molécules d'eau : la liste faisait quatre-vingts lignes qu'on ne pouvait ni "
            "lire ni cocher une à une. Ce qu'on décide, c'est « garde-t-on les eaux ? ».",
            "<b>La formule semi-développée de chaque chaîne latérale</b> est écrite à côté des résidus de "
            "la région QM. « SER 10 » ne se juge pas ; « SER 10 — CH2–OH » si.",
        ],
        fixed=[
            "<b>Les orbitales retombaient sur le processeur, à 1 image par seconde.</b> Le dernier "
            "argument de `glDrawElements` est un décalage en octets, pas un pointeur : PySide6 refuse "
            "`None`. L'erreur était levée à la première image et coupait le chemin graphique pour toute "
            "la session, alors que la carte était parfaitement capable.",
            "<b>Le docking QtaiM/MM annonçait « aucune pose retenue après élagage » et se terminait en "
            "une seconde.</b> Le journal du moteur était jeté : quand le docking échouait — moteur "
            "absent, récepteur illisible, boîte vide — rien ne le disait, et le message accusait "
            "l'élagage qui n'avait jamais rien eu à élaguer. L'écran de chargement porte maintenant un "
            "journal, les deux cas sont distingués, et un échec est rapporté avec sa cause.",
            "<b>Désigner les atomes d'un scan ouvrait l'onglet des charges</b>, et la fin du calcul "
            "aussi : trois index d'onglet restaient écrits en dur à 3, qui est « Charges / Fukui ». Tous "
            "passent désormais par la recherche du bon onglet.",
            "<b>Scan 1D+1D : la distance de départ de la seconde étape ne veut rien dire.</b> Cette "
            "étape reprend la géométrie où la première s'arrête, où la distance aura changé. La valeur "
            "proposée est désormais annoncée comme indicative, et le graphe part de l'état réellement "
            "atteint.",
            "Le coût du docking dans le criblage annonçait « minutes à heures par molécule » : la cible "
            "n'étant préparée qu'une fois, on est de l'ordre de la minute. Annoncer des heures faisait "
            "renoncer à un criblage faisable dans l'après-midi.",
        ],
    ),
    Release(
        "0.26.0", "2026-12-18", "Orbitales fluides, profondeur correcte, dynamique conduite par étapes",
        added=[
            "<b>La dynamique classique s'ouvre directement en conduite par étapes.</b> C'est la seule "
            "façon raisonnable de mener une dynamique : on prépare, on minimise, on chauffe, on "
            "équilibre, on produit, et on regarde entre chaque étape. SMD, umbrella et PMF restent dans "
            "le panneau latéral — ils partent d'une dynamique déjà équilibrée.",
            "<b>Une étape peut devenir PÉRIMÉE.</b> Changer un réglage après avoir mené une étape, ou "
            "relancer une étape amont, marque les suivantes comme faites « sous d'autres réglages ». "
            "Sans cette distinction, on produisait sur une équilibration qui ne correspondait plus à ce "
            "qui était affiché : le résultat a l'air bon et ne l'est pas.",
            "<b>Téléchargement de la structure par son code</b> dans la conduite par étapes, avec le "
            "même cache que le reste de Lilian.",
            "<b>Les atomes cachent maintenant les orbitales qui passent derrière eux.</b> L'image "
            "calculée par la carte graphique était posée par-dessus la molécule déjà peinte, sans "
            "profondeur commune : un atome situé devant un lobe se retrouvait recouvert par lui. Les "
            "atomes sont désormais dessinés d'abord dans la seule profondeur.",
        ],
        fixed=[
            "<b>Les orbitales tournaient à 8 images par seconde.</b> Les deux nuanceurs étaient "
            "recompilés et réédités, et un tampon de rendu 4× MSAA recréé, À CHAQUE IMAGE — une "
            "compilation de nuanceur coûte des dizaines de millisecondes chez la plupart des pilotes. "
            "Cela expliquait le symptôme déroutant : réduire le maillage de 85 000 à 25 000 triangles "
            "pour la rotation ne changeait presque rien, puisque le coût n'était pas dans les triangles. "
            "Nuanceurs, tampon de rendu et géométrie sont maintenant envoyés une fois et gardés ; "
            "pendant une rotation, seule la matrice change.",
            "<b>Un lobe bleu placé devant un lobe rouge disparaissait derrière lui.</b> Chaque surface "
            "partait dans son propre appel de dessin : le mélange suivait l'ordre des appels et non la "
            "profondeur, et aucun tri interne à une surface ne pouvait corriger cela. La couleur est "
            "devenue un attribut de sommet, ce qui permet de dessiner toutes les surfaces translucides "
            "en un seul appel, triées ensemble du fond vers l'avant.",
            "<b>La conduite par étapes ne voyait pas la structure.</b> Les boutons n'étaient réexaminés "
            "qu'après un parcours de fichiers : taper un chemin, le coller, ou le recevoir du panneau "
            "laissait toutes les étapes grisées. Un chemin inexistant ne les débloque pas non plus — "
            "l'étape échouerait aussitôt et on en chercherait la cause dans les réglages.",
            "Le tri par profondeur passe par un tampon d'indices et des centres de triangles calculés "
            "une fois : 2,7 ms par image pour 85 000 triangles, contre 6,2 ms en réordonnant les "
            "sommets, et six fois moins de données transférées.",
        ],
    ),
    Release(
        "0.25.0", "2026-12-18", "Avertissement de valence, onglet Scan réparé, docking QtaiM/MM en deux temps",
        added=[
            "<b>Avertissement de valence dans l'éditeur 2D.</b> Un pictogramme apparaît en haut à droite "
            "et les atomes concernés sont cerclés quand l'un d'eux porte un nombre inhabituel de "
            "liaisons : azote neutre à quatre, oxygène à trois, carbone à cinq. Rien n'est interdit ni "
            "corrigé — le chercheur décide, le logiciel suit. L'infobulle rappelle seulement qu'exporté "
            "en SMILES, un tel atome peut être relu autrement ailleurs : un azote neutre à quatre "
            "liaisons se relit souvent comme un azote portant un hydrogène. L'hypervalence courante "
            "(sulfone, phosphate, iode) ne déclenche rien, sans quoi l'avertissement s'allumerait sur "
            "des molécules ordinaires et on cesserait de le lire.",
            "<b>Ajouter un hydrogène au-delà de la valence usuelle</b>, par le menu contextuel de "
            "l'éditeur 2D. Il survit au complément automatique, qui l'effaçait aussitôt.",
            "<b>La molette ne change plus un réglage au survol.</b> Partout dans Lilian : listes "
            "déroulantes, compteurs, curseurs. Descendre dans un panneau de configuration modifiait "
            "jusqu'ici plusieurs valeurs sans qu'on s'en aperçoive, et le calcul partait avec des "
            "réglages que personne n'avait choisis. La page continue de défiler normalement.",
            "<b>Le niveau de théorie est revenu dans l'onglet Scan</b>, lié à celui de la "
            "configuration : c'est le premier réglage d'un balayage, et il n'était plus atteignable une "
            "fois la configuration repliée.",
            "<b>Avancement et journal pendant le scan, dans l'onglet Scan.</b> Ils vivaient dans la zone "
            "du haut, réduite à presque rien dès qu'il y a des résultats : on ne savait plus si le "
            "calcul avançait sans tirer la poignée à la main.",
            "<b>Docking QtaiM/MM en DEUX TEMPS</b>, et cinq onglets. D'abord le docking de tous les "
            "conformères, qui rend un tableau de poses et de scores qu'on regarde ; ensuite seulement "
            "l'analyse topologique, depuis le cinquième onglet. Chaque temps a son propre bouton vert, "
            "au bas de son onglet : il n'y a plus de bouton global sur lequel appuyer avant même d'avoir "
            "choisi la structure.",
            "<b>Téléchargement du PDB par son code</b> dans le docking QtaiM/MM, comme dans l'onglet "
            "habituel et avec le même cache : une structure déjà récupérée ne repasse pas par le réseau.",
            "<b>Le test QM nomme les résidus</b> qu'il va inclure, avec leur numéro, et propose ceux qui "
            "passent juste à côté : si l'un d'eux porte l'interaction clé, on le coche et il entre pour "
            "tous les ligands. Un rayon en ångströms ne dit rien tant qu'on ne voit pas ce qu'il attrape.",
            "<b>Taille de boîte déduite de la plus grande molécule à tester</b>, et exhaustivité ramenée "
            "à 8, la valeur par défaut de Vina. Une boîte fixe étrangle un peptide et le docking rend "
            "des poses repliées sans dire pourquoi.",
            "<b>Dossier de sortie en deux champs</b> : l'emplacement, puis le nom du dossier.",
            "<b>Le critère de classement du criblage est une liste déroulante</b>, bâtie sur les "
            "colonnes réellement produites par les blocs placés avant. Taper « logP » quand la colonne "
            "s'appelle « logp » ne levait aucune erreur : le tri ne trouvait rien, gardait tout, et on "
            "le découvrait à la fin devant un classement qui n'avait pas eu lieu.",
            "<b>Les molécules dont le SMILES n'a pas été compris sortent en rouge</b> dans le tableau "
            "du criblage, ligne entière. Seule la cellule « raison » l'était, souvent hors de l'écran.",
            "<b>openmmforcefields est désormais embarqué</b>, ce qui débloque la dynamique avec ligand. "
            "Son paquet conda déclare « ambertools » en dépendance dure et AmberTools n'a aucun binaire "
            "Windows ; le paquet lui-même est pourtant du Python pur, et le générateur SMIRNOFF dont "
            "Lilian se sert n'appelle jamais AmberTools. Il est donc installé par pip depuis son archive "
            "GitHub, sans ses dépendances. Licence MIT. Seul GAFF reste indisponible sous Windows.",
        ],
        fixed=[
            "<b>Aucun point critique sur les liaisons O–H.</b> La recherche partait du MILIEU de la "
            "liaison. Dans une liaison O–H, le point critique est à 0,25 Å de l'hydrogène, soit près de "
            "0,3 Å du milieu et du mauvais côté : au milieu, le gradient descend vers l'oxygène, la "
            "recherche glissait jusqu'au noyau et rendait le point de l'oxygène, aussitôt écarté comme "
            "doublon. Les hydroxyles d'un sucre n'avaient donc aucun point de liaison, et le message "
            "accusait une géométrie non optimisée. Le départ est maintenant le minimum de densité le "
            "long de la liaison, à 0,005 Å du point critique pour toutes les liaisons usuelles.",
            "<b>L'onglet Scan ouvrait l'onglet des charges.</b> Son index était écrit en dur à 3, or "
            "l'index 3 est « Charges / Fukui » : tout ce qui menait au scan — l'ouverture, la "
            "désignation des atomes, le lancement, la fin du calcul — atterrissait à côté, et la "
            "protection censée garder l'utilisateur sur le scan protégeait l'onglet des charges.",
            "<b>Les panneaux s'étendaient en hauteur et masquaient le bas</b> (composition chimique, "
            "sphère 3D, réglages des résultats). Le contenu d'un onglet réclamait toute sa hauteur et Qt "
            "la prenait au bloc du dessus. L'onglet Scan défile désormais, et le bloc de configuration "
            "récupère près du double de la place qu'il avait.",
            "<b>« cannot pickle 'MainWindow' object »</b> en regardant un conformère dans le docking "
            "QtaiM/MM : copier une molécule emportait ses auditeurs, c'est-à-dire l'interface entière. "
            "Une copie est une molécule que personne ne regarde encore.",
            "<b>Le récepteur était préparé par Meeko pour CHAQUE ligand.</b> Sur un criblage de quelques "
            "centaines de molécules, cette préparation finissait par coûter autant que le docking, pour "
            "un fichier identique à chaque fois. Il est maintenant préparé une fois et réutilisé, "
            "reconnu par le contenu du PDB et non par son chemin — chaque ligand travaille dans son "
            "propre dossier.",
            "<b>Le ligand co-cristallisé entrait dans la région QM.</b> Le docking le retire du "
            "récepteur, c'est sa place que notre molécule vient prendre ; la région, elle, était "
            "découpée dans le fichier brut et contenait donc les deux ligands superposés. La vue 3D "
            "montre elle aussi le récepteur tel que le docking le voit.",
            "<b>Le RMSD des poses s'affichait sans ses décimales</b> : on ne distinguait plus 2,1 Å de "
            "2,9 Å, alors que c'est autour de 2 Å que se décide « même mode de liaison ou non ».",
            "<b>Dans les figures QTAIM, le cadre repeignait la carte</b> d'un aplat gris : il était "
            "tracé avec le pinceau laissé par le dernier atome dessiné.",
            "Les sous-sections de l'onglet Détails sont numérotées 9.1, 9.2, 9.3… au lieu de « bis », "
            "« ter », « nonies » — il y avait d'ailleurs deux « 9 nonies ».",
            "ChemSketch et ChemCanvas retirés des inspirations de l'éditeur 2D.",
        ],
    ),
    Release(
        "0.24.0", "2026-12-17", "Docking QtaiM/MM : la topologie de la densité au service du criblage",
        added=[
            "<b>Un troisième choix dans le menu Dock : « dock QtaiM/MM ».</b> Il ouvre une fenêtre plein "
            "écran à quatre onglets, dans l'ordre où l'on prend les décisions : ce qu'on teste, ce qui a "
            "été engendré, où ça se docke, ce qui sera traité quantiquement. Le menu, qui listait une "
            "douzaine de modes dont la plupart n'étaient que des réglages du même panneau, n'en propose "
            "plus que trois : Vina, smina, et celui-ci.",
            "<b>La chaîne complète, pour chaque molécule.</b> Conformères (jusqu'à dix, élagués au RMSD), "
            "docking par le moteur habituel de Lilian, élagage des poses devenues identiques, découpe "
            "d'une région QM autour du ligand, rebouchage des liaisons coupées par des hydrogènes, calcul "
            "quantique sur l'agrégat, recherche des points critiques, et un tableau à dix-huit colonnes "
            "au choix.",
            "<b>La région QM est figée.</b> Même rayon, même traitement des chaînes latérales, mêmes "
            "composants forcés pour tous les ligands. Une région ajustée molécule par molécule donnerait "
            "de meilleurs nombres pris un par un, et des colonnes incomparables entre elles — or comparer "
            "est tout l'objet d'un criblage. Le bouton « Test QM » compte les atomes avant de lancer : "
            "une région vide (centre mal placé) ou à quatre cents atomes se découvrait jusqu'ici après "
            "deux heures de calcul.",
            "<b>Seuls comptent les contacts qui franchissent la frontière.</b> Un point critique entre "
            "deux atomes du ligand décrit une liaison interne, qui existe aussi bien en solution : il "
            "n'apprend rien sur l'affinité. Le tableau ne retient que les points dont un bassin est dans "
            "le ligand et l'autre dans le site. Sans ce tri, les colonnes classeraient les ligands par "
            "nombre d'atomes.",
            "<b>Descripteurs par contact</b> : ρ, ∇²ρ, G, V, H, le rapport −G/V (au-dessus de 1 : non "
            "covalent), l'ellipticité, l'énergie d'Espinosa E ≈ ½·V, et le classement en liaison H selon "
            "les critères topologiques publiés. Un fichier par pose les donne contact par contact.",
            "<b>Six figures par pose</b> : graphe moléculaire avec les points critiques, carte de "
            "densité, carte du laplacien avec le jeu de niveaux classique, carte de densité de "
            "déformation, surface d'isodensité teintée par fragment — la couture entre les deux teintes "
            "marque le contact — et un graphe en radar par campagne. Les trois cartes partagent le même "
            "plan de coupe, celui qui contient le contact dominant et ses deux atomes, de sorte qu'elles "
            "se lisent superposées.",
            "<b>Sur le radar, « vers l'extérieur » veut dire « meilleur » sur tous les axes.</b> Les "
            "énergies d'interaction et le score de docking sont d'autant meilleurs qu'ils sont négatifs : "
            "laissés tels quels, leurs axes se lisaient à l'envers des autres et un ligand médiocre "
            "dessinait une étoile flatteuse.",
            "<b>Écran de chargement</b> avec l'avancement, l'étape en cours, un temps restant estimé sur "
            "le rythme réellement observé, et un bouton d'arrêt. Les poses déjà analysées sont conservées "
            "en cas d'arrêt.",
            "<b>Vue de la boîte de docking sur la protéine</b>, avec export en .glb : c'est le seul moyen "
            "de voir qu'un centre recopié depuis un article tombe bien sur le site, avant d'y passer des "
            "heures.",
        ],
        fixed=[
            "Les poses étaient relues sans leurs hydrogènes par la fonction de lecture du docking "
            "classique, qui ne sert qu'à repérer la poche. Pour du QTAIM c'est rédhibitoire : une liaison "
            "hydrogène est un contact entre un H et un accepteur. Pire, la liste des éléments ne "
            "correspondait plus aux coordonnées et l'agrégat aurait été chimiquement faux, sans que rien "
            "ne le signale. La campagne refuse désormais une pose dont les atomes ne correspondent pas.",
            "L'élagage des poses comparait les coordonnées sous une clé que le moteur de docking "
            "n'emploie pas : la campagne s'arrêtait juste après le docking, au pire moment.",
            "Le RMSD des poses se calcule SUR PLACE, sans superposition préalable : deux poses aux deux "
            "bouts de la poche se superposaient parfaitement et passaient pour la même.",
            "Dans les figures, le cadre était tracé avec le pinceau laissé par le dernier atome dessiné : "
            "il repeignait la carte entière d'un aplat gris. L'état du QPainter se transmet d'un appel au "
            "suivant.",
            "Le laplacien des cartes se calculait avec un pas hors-plan figé alors que le pas dans le "
            "plan suit la grille : les trois dérivées secondes n'étaient pas lissées pareil et le contour "
            "∇²ρ = 0, qui sépare concentration et déplétion de charge, se déplaçait.",
            "L'échelle de la carte de déformation était fixée par les pics nucléaires, qui valent dix "
            "fois la déformation de valence : la carte se réduisait à deux taches et du blanc.",
            "La surface d'isodensité sortait le ligand en teinte froide alors que la légende annonçait du "
            "chaud : la palette « coolwarm » de Lilian va du chaud au froid, l'inverse de la convention.",
        ],
    ),
    Release(
        "0.23.0", "2026-12-17", "Orbitales enfin lisses, scan configuré dans l'onglet",
        added=[
            "<b>Enregistrer l'animation du scan</b> en GIF animé, ou en MP4 si un codeur vidéo est "
            "présent. Les images sont prises dans la vue 3D telle qu'elle est réglée — style, couleurs, "
            "angle, orbitales affichées — pour que le film ressemble à ce qu'on a sous les yeux.",
            "<b>Survol d'un point du graphe de scan</b> : distance en Å, énergie relative en kJ/mol, et "
            "le nombre de fréquences imaginaires s'il y en a. C'est la question qu'on se pose devant une "
            "courbe, et la seule réponse possible était de compter les pixels entre deux graduations.",
            "<b>Configuration du scan entièrement dans l'onglet.</b> Le type (1D, 2D, 1D+1D) est une "
            "rangée de boutons, les distances sont deux blocs colorés remplis automatiquement avec les "
            "valeurs mesurées au moment où l'on désigne les atomes, et le nombre d'images total est "
            "affiché en permanence. Plus aucune fenêtre ne s'ouvre.",
            "<b>Les axes des surfaces portent les couleurs des couples</b> (bleu et rouge) au lieu de "
            "« R₁ » et « R₂ » : c'est sous cette forme qu'on les a désignés à l'écran.",
            "<b>Le fichier .glb emporte ses repères.</b> Les trois axes avec une encoche par graduation, "
            "et un plan au niveau zéro, c'est-à-dire l'énergie du point de départ. Une surface colorée "
            "seule est jolie et ne se lit pas : on ne sait ni le sens des distances, ni ce que vaut un "
            "relief, ni où est le point de départ. Comme un glTF ne porte pas de texte, l'échelle est "
            "donnée par l'espacement des encoches.",
            "<b>Un seul menu « Outils » dans la vue 3D.</b> Il y en avait deux — « Outils » et « Tool ▾ », "
            "le même mot dans deux langues — donc deux endroits où chercher la même chose.",
            "<b>Les halogènes sortent sur le côté.</b> Dépliés vers le bas, ils allongeaient la barre "
            "d'outils de quatre boutons et poussaient tout ce qui suit : la barre se recentrait et les "
            "boutons du dessous se déplaçaient sous le curseur au moment de cliquer.",
            "<b>Couleurs d'origine</b> dans le menu Outils : annule d'un coup toutes les couleurs "
            "imposées aux atomes et revient à la palette par défaut.",
        ],
        fixed=[
            "<b>« L'aspect triangle » des orbitales.</b> Ce n'était ni le maillage ni les normales, et "
            "aucun raffinement de grille ne pouvait le faire disparaître — c'est pour cela qu'il "
            "résistait. Une isosurface est FERMÉE : sous chaque point visible il y a la paroi du fond, et "
            "le lobe est translucide, donc cette paroi se voit au travers. Deux causes se cumulaient. "
            "Côté processeur, l'éclairage n'était pas à deux faces : les facettes du fond recevaient "
            "l'ambiante seule et ressortaient sombres. Côté carte graphique, le test de profondeur était "
            "actif AVEC écriture : le premier triangle peint à un endroit y fixait la profondeur, et "
            "selon qu'il appartenait à la paroi de devant ou à celle du fond, le second était accepté ou "
            "rejeté. Comme l'ordre des triangles suit le découpage tétraédrique, le résultat était un "
            "treillis régulier de losanges. L'éclairage est désormais à deux faces des deux côtés, et les "
            "surfaces translucides sont dessinées sans écriture de profondeur, triangles triés du fond "
            "vers l'avant.",
            "<b>« KeyError: 'optfreq' » en GFN2-xTB.</b> La table des tâches xtb n'en connaissait que six, "
            "alors que les mots-clés cochés en produisent bien davantage : toute combinaison nouvelle "
            "sortait en plantage, sans message. « Opt + Freq » est d'ailleurs une seule commande pour xtb "
            "(<code>--ohess</code>). Au passage, Fukui était marqué « PySCF seulement » alors que xtb "
            "donne très bien les indices condensés par atome.",
            "<b>Graphe du scan 1D+1D en deux droites plates.</b> Les deux étapes portent sur des couples "
            "d'atomes DIFFÉRENTS : leurs distances n'ont aucune raison de couvrir la même plage. Tracées "
            "sur un axe commun, chacune se tassait sur une poignée de pixels. Chaque étape a maintenant "
            "son panneau, son axe et la couleur de son couple ; l'échelle d'énergie reste commune, sinon "
            "deux barrières très différentes paraîtraient identiques.",
            "<b>« Rouge : 1/2 atomes » alors que les deux étaient désignés.</b> Une exception était levée "
            "au quatrième clic — le compte des images cherchait des réglages posés par une fenêtre qui "
            "n'existe plus — et l'affichage restait figé sur son dernier état valide.",
            "<b>« Lancer le scan » ouvrait une fenêtre</b> au lieu de lancer, et cette fenêtre ne "
            "reprenait pas ce qui venait d'être saisi dans l'onglet : on configurait deux fois et c'est "
            "la seconde qui comptait.",
            "<b>Le panneau basculait sur « Résultats »</b> au lancement de chaque calcul et à chaque "
            "résultat reçu — donc en plein réglage d'un scan, puis une seconde fois à la fin, au moment "
            "précis où l'on veut regarder la courbe. Un changement d'onglet décidé par le programme cède "
            "maintenant devant ce que vous êtes en train de faire.",
            "<b>La palette d'éléments mentait.</b> Les coches étaient posées une fois pour toutes à la "
            "construction et jamais revues : après deux changements, deux entrées paraissaient actives, "
            "et aucune ne correspondait forcément à la palette employée.",
            "<b>Hydrogènes des carbones masqués</b> dans le diagramme d'interactions — ceux portés par un "
            "azote ou un oxygène restent, ce sont les donneurs des liaisons hydrogène.",
            "<b>Configurations repliées une fois le calcul lancé.</b> Celle du scan laisse la place à la "
            "courbe et à l'animation, celle du calcul quantique disparaît pendant et après le calcul. Un "
            "bouton les ramène, en rappelant le niveau employé.",
            "<b>Le bouton « Animer » est vert</b> dans les deux thèmes.",
        ],
    ),
    Release(
        "0.22.0", "2026-12-15", "Scan 2D en xtb, configuration en deux temps, échecs expliqués",
        added=[
            "<b>Scan à deux coordonnées avec xtb (GFN-FF, GFN1, GFN2).</b> Chaque point de la grille est "
            "une optimisation ordinaire avec les DEUX distances imposées — exactement le même principe "
            "qu'en DFT, mais quelques centaines de fois plus rapide. C'est désormais le moteur à préférer "
            "pour une surface, où le nombre de points compte bien plus que la finesse de chacun.",
            "<b>Pourcentage d'avancement sur tous les scans.</b> « 37/120 — 31 % — reste ≈ 4 min », le "
            "même libellé partout. Un scan long et un calcul bloqué se ressemblent beaucoup quand rien ne "
            "bouge à l'écran ; le pourcentage dit que ça avance, l'estimation dit s'il faut attendre ou "
            "aller faire autre chose.",
            "<b>Les échecs du moteur sont expliqués.</b> « PySCF n'a rien produit (code 1) » n'apprenait "
            "rien. Lilian reconnaît maintenant les causes habituelles et dit quoi faire : mémoire "
            "insuffisante (avec la taille refusée et trois parades), SCF non convergée, base inexistante "
            "pour un élément. Quand la cause n'est pas reconnue, la fin du journal est affichée telle "
            "quelle plutôt qu'un numéro.",
        ],
        fixed=[
            "<b>« malloc(1600136696) failed in CVHFallocate_JKArray ».</b> La mémoire annoncée à PySCF "
            "n'est pas une limite mais une PROMESSE : il s'en sert pour choisir ses algorithmes, et dès "
            "qu'une étape semble tenir dedans il la fait en mémoire. Lilian annonçait 4 Go sans vérifier "
            "ce qui était libre, autorisant une allocation d'un gigaoctet et demi qui échoue — après "
            "plusieurs minutes de calcul perdues. La promesse est maintenant plafonnée à ce que la "
            "machine a réellement de disponible. Au-delà de 160 fonctions de base, Lilian passe aussi à "
            "l'approximation de densité : le tableau d'intégrales croît comme la quatrième puissance du "
            "nombre de fonctions, et cette approximation le ramène en N²M pour une erreur sur les "
            "énergies relatives de l'ordre de 0,1 kcal/mol — très en dessous de celle de la méthode.",
            "<b>La partie résultats est masquée tant qu'il n'y a rien dedans.</b> Elle occupait la moitié "
            "basse du panneau pour afficher des onglets vides, pendant que la configuration était "
            "comprimée au point qu'il fallait la faire défiler. Toute la place lui revient maintenant "
            "jusqu'au premier résultat. Le journal, lui, apparaît dès le lancement : c'est la trace de ce "
            "qui tourne, pas un résultat.",
            "<b>Configuration du scan en deux temps.</b> On choisit d'abord le type (1D, 2D, 1D+1D), on "
            "désigne les atomes, et seulement ensuite les distances — <b>déjà remplies avec les valeurs "
            "mesurées</b>. Il fallait auparavant taper soi-même la distance de départ avant même d'avoir "
            "désigné les atomes, donc avant que Lilian puisse la connaître : si elle ne correspondait pas "
            "à la géométrie réelle, la première image commençait par un saut et le profil démarrait sur "
            "une énergie qui ne voulait rien dire.",
            "<b>Le zéro des énergies relatives est le premier point optimisé</b>, c'est-à-dire la "
            "géométrie de départ — et non plus le minimum de la grille. C'est ce qu'on veut lire sur un "
            "profil : « combien ça coûte à partir d'ici », et non « de combien on est au-dessus du creux "
            "le plus profond », qui change de place dès qu'on étend la grille d'un cran. Une partie de la "
            "surface peut donc passer sous zéro : ces régions sont plus stables que le point de départ.",
            "<b>Surface entièrement négative illisible.</b> Conséquence du changement de référence, "
            "trouvée en le vérifiant : la hauteur du relief 3D était normalisée par le maximum seul, ce "
            "qui supposait des énergies toutes positives. Avec un départ situé sur un sommet, le maximum "
            "valait zéro, la division explosait et la figure se réduisait à un point. La hauteur se "
            "normalise désormais par l'étendue.",
        ],
    ),
    Release(
        "0.21.0", "2026-12-15", "Niveau de théorie libre, scans à deux coordonnées, TDDFT",
        added=[
            "<b>Fonctionnelle et base choisies séparément.</b> Deux listes groupées par famille — 22 "
            "fonctionnelles (semi-empiriques, GGA, méta-GGA, hybrides, séparation de portée, post-HF) et "
            "22 bases (minimales, Pople, Ahlrichs def2, Dunning cc, spécialisées RMN) — au lieu de couples "
            "tout faits. On peut enfin garder B3LYP en passant à cc-pVTZ. Choisir une méthode "
            "semi-empirique GRISE la liste des bases, avec la raison écrite à côté : GFN2 porte sa propre "
            "base minimale, et laisser le choix actif ferait croire qu'il compte.",
            "<b>Mots-clés en pastilles cliquables.</b> SP, Opt, OptTS, Freq, NMR, ESP, Fukui, TDDFT, "
            "TightSCF, TightOpt, FineGrid : on clique, ça se surligne en bleu franc. Les trois mots-clés "
            "de géométrie s'excluent automatiquement — on ne peut pas demander à la fois de ne pas bouger, "
            "de descendre et de monter.",
            "<b>« Vous pourrez ensuite voir » : la ligne qui manquait.</b> Sous les mots-clés, en vert et "
            "en rouge, ce que le calcul permettra de regarder — orbitales, carte ESP, Fukui, spectre IR, "
            "QTAIM, RMN, UV, charges, géométrie — avec, pour chaque manquant, le mot-clé à cocher. Elle se "
            "met à jour à chaque clic. Jusqu'ici on lançait vingt minutes de calcul pour découvrir à la "
            "fin que le spectre IR n'y était pas, faute d'avoir demandé les fréquences.",
            "<b>TDDFT.</b> États excités, forces d'oscillateur et longueurs d'onde : le spectre UV-visible. "
            "Vérifié sur l'eau en CAM-B3LYP. La note du catalogue prévient que B3LYP s'effondre sur les "
            "états à transfert de charge et qu'il faut une base diffuse.",
            "<b>Optimisation d'état de transition (OptTS).</b> geomeTRIC monte vers le point selle au lieu "
            "de descendre. Suivie de Freq, Lilian contrôle la nature du point trouvé et le dit : un "
            "minimum n'a aucune fréquence imaginaire, un état de transition en a exactement une.",
            "<b>Scan 2D — surface d'énergie potentielle.</b> Les deux distances balayent toute leur "
            "grille. Le résultat s'affiche en carte 2D (aplats, courbes de niveau, échelle) et en relief "
            "3D orientable à la souris, côte à côte. Les deux s'exportent en PNG 600 dpi, et le relief "
            "aussi en glTF binaire (.glb) pour être tourné ailleurs. La grille est parcourue en serpentin : "
            "en repartant du bord opposé à chaque ligne, la géométrie saute brutalement, l'optimisation "
            "tombe dans une autre vallée, et la surface prend une marche artificielle en plein milieu.",
            "<b>Scan 1D puis 1D.</b> Deux scans enchaînés en UN seul calcul : le premier sur le couple "
            "bleu, le second sur le couple rouge à partir de la géométrie d'arrivée du premier — approcher "
            "un oxygène d'un carbone, puis rompre la liaison C–Cl. Un seul graphe, une seule animation. "
            "Coût : la SOMME des deux séries, là où une grille coûte leur produit ; la fenêtre affiche les "
            "deux nombres avant de lancer.",
            "<b>Désignation des atomes par couples colorés.</b> Le premier couple se cercle de bleu, le "
            "second de rouge, et le passage de l'un à l'autre est automatique dès que le premier est "
            "complet.",
            "<b>Export CSV du scan.</b> Distance en Å contre énergie relative en kJ/mol — et les deux "
            "coordonnées pour une grille. Point-virgule et virgule décimale, lisibles directement par un "
            "tableur français.",
            "<b>Relevé de performance dans le diagnostic de rendu.</b> Nombre de triangles et temps par "
            "image, mesurés sur le coup, en rotation et à l'arrêt. « Ça rame » est invérifiable à "
            "distance ; ce relevé se copie en un clic.",
        ],
        fixed=[
            "<b>Le bouton « Lancer » disparaissait.</b> Il était dans la zone défilante avec le reste de "
            "la configuration : dès qu'un résultat arrivait et que le panneau se resserrait pour lui faire "
            "de la place, le bouton passait sous le bord. Toute la zone de lancement est désormais "
            "épinglée en bas, hors du défilement.",
            "<b>Rouges délavés sur les cartes ESP.</b> L'échelle était forcée symétrique à ±max(|min|, "
            "|max|), ce qui gardait bien le blanc sur le zéro mais empêchait le côté le moins étendu "
            "d'atteindre sa couleur pleine : sur l'eau, le potentiel va de −45 à +55 kcal/mol, donc le "
            "creux le plus négatif ne parcourait que 80 % du dégradé et ressortait rose pâle — précisément "
            "la zone qu'on regarde en premier. L'échelle a maintenant deux pentes : le zéro reste au "
            "milieu, et les DEUX extrêmes atteignent leur couleur pleine. Les graduations affichent les "
            "mêmes bornes, la lecture reste exacte.",
            "<b>Hydrogènes des carbones masqués</b> dans le diagramme d'interactions. Ceux portés par un "
            "azote ou un oxygène restent : ce sont les donneurs des liaisons hydrogène, et sans eux le "
            "trait part de nulle part. Un hydrogène impliqué dans une interaction reste visible quoi qu'il "
            "porte. Les atomes sont masqués et non retirés : supprimer un atome renumérote les suivants, "
            "et le nom porté par une interaction (« O12 ») ne désignerait plus le bon sommet.",
            "<b>QTAIM : des points de liaison inventés et d'autres manquants.</b> Sans la liste des "
            "éléments, chaque atome prenait le rayon covalent du CARBONE : deux hydrogènes d'un méthyle, "
            "distants de 1,77 Å, tombaient sous la limite et passaient pour liés — la recherche partait "
            "alors chercher des points critiques là où il n'y a rien. Par ailleurs un point « trouvé » à "
            "densité nulle était conservé quand il venait d'une graine, alors que la densité électronique "
            "ne s'annule nulle part : c'est un échec de convergence, pas un point critique. Enfin, quand "
            "une liaison de la géométrie ne donne aucun point, Lilian le DIT et nomme laquelle, au lieu "
            "d'afficher un compte muet. Vérifié sur l'acide acétique : sept liaisons, sept points, "
            "Poincaré–Hopf = 1.",
            "<b>Orbitales plus fluides.</b> Le coût d'une image est dominé par le rastériseur, pas par le "
            "calcul du champ (mesuré : 23,7 ms de rastérisation sur 28,7 ms au total). Pendant une "
            "rotation, Lilian affiche donc une surface extraite d'une grille plus lâche, préparée en même "
            "temps que la vraie — sur l'orbitale frontière de CO₂ en 1200 × 800, de 91 ms à 39 ms par "
            "image, soit de 13 à 25 images par seconde. Il ne s'agit surtout pas de garder un triangle sur "
            "quatre : le maillage d'une isosurface n'est pas un nuage de facettes interchangeables, et en "
            "retirer périodiquement donne une passoire d'éclats flottants. Le rastériseur, lui, "
            "n'interpole plus couleur et profondeur que sur les pixels réellement peints au lieu de toute "
            "la tuile (image fixe : 213 ms → 159 ms).",
            "<b>Image fixe floue sur une grande fenêtre.</b> Le budget de pixels pouvait faire rendre la "
            "surface SOUS la résolution de l'écran avant de l'agrandir : contours en escalier et aspect "
            "pâteux. L'image à l'arrêt n'est plus jamais rendue en dessous de 1:1 — elle n'est calculée "
            "qu'une fois et reste en mémoire.",
            "<b>Deux étiquettes d'ESP superposées.</b> Quand les deux extrema se projettent au même "
            "endroit — dès qu'on met la molécule de profil — les deux pastilles se recouvraient et aucune "
            "des deux valeurs n'était lisible. Elles s'écartent maintenant jusqu'à se dégager.",
            "<b>Plusieurs propriétés en un seul calcul.</b> Cocher « Opt + Freq + TDDFT » n'en gardait "
            "qu'une : le moteur ne recevait qu'une tâche unique et les autres n'étaient jamais lancées, ce "
            "qui donnait l'impression qu'elles avaient échoué.",
        ],
    ),
    Release(
        "0.20.0", "2026-12-15", "Rendu des figures, surfaces lisses, copier-coller 2D",
        added=[
            "<b>Valeurs écrites sur la carte ESP.</b> Le potentiel est inscrit aux deux endroits qui "
            "portent le minimum et le maximum, sur une pastille blanche reliée au point par un filet. "
            "Une barre de couleur seule oblige à comparer une teinte à un dégradé à l'œil, ce qui ne donne "
            "jamais mieux que « très rouge ». Le point choisi est le médoïde de la bande extrême et non son "
            "centre de gravité : une bande éparpillée en deux taches opposées a son centre de gravité ENTRE "
            "les deux, c'est-à-dire dans le vide, où l'étiquette ne désignerait rien. Un extremum situé "
            "derrière la surface est estompé et son filet passe en pointillé, au lieu de faire croire que "
            "la valeur appartient à la face qu'on regarde. Une case permet de tout enlever pour une image "
            "sans texte.",
            "<b>Barre de couleur refaite.</b> Panneau opaque — les graduations étaient écrites à même la "
            "scène et se perdaient dès qu'une protéine claire passait dessous —, unité en titre, et un "
            "nombre de décimales qui suit l'étendue : une carte allant de −1,8 à +1,8 kcal/mol affichait "
            "« −2, −1, 0, +1, +2 » et semblait plate alors qu'elle ne l'est pas.",
            "<b>Copier-coller dans l'éditeur 2D.</b> Sélectionnez des atomes, <code>Ctrl+C</code> (ou "
            "<code>Ctrl+X</code> pour couper), puis <code>Ctrl+V</code> : le fragment se colle au curseur et "
            "vous cliquez où le poser. <code>Échap</code> annule. Les liaisons, leurs ordres et les charges "
            "suivent la copie, et le fragment posé reste sélectionné pour que vous puissiez l'orienter dans la "
            "foulée. Si le presse-papier du système contient un SMILES plutôt qu'une sélection de Lilian, il "
            "est lu aussi : vous pouvez coller une structure venue d'un autre logiciel ou d'une page web.",
            "<b>Points critiques QTAIM réglables.</b> Dans l'onglet QTAIM : une case par famille (noyaux, "
            "liaisons, cycles, cages) pour choisir ce qui s'affiche, les numéros portés sur chaque point, un "
            "réglage de taille, une couleur par famille, et un bouton pour enregistrer le tableau en CSV "
            "(point-virgule et virgule décimale, lisible directement par un tableur français).",
            "<b>Diagramme d'interactions au rendu des figures publiées.</b> Les pastilles de résidu "
            "passent au lavis pâle cerclé de la couleur pleine, avec le nom en noir sur deux lignes "
            "(« ASN » puis « A:318 ») : le remplissage était auparavant la couleur saturée, sur laquelle le "
            "texte devenait illisible dès que la teinte était sombre, et l'œil voyait un aplat de couleur "
            "avant de voir le nom du résidu. Les teintes suivent la convention de ces figures — vert pour "
            "les liaisons hydrogène, rose pour les contacts alkyle, magenta pour l'empilement π, orange "
            "pour π–cation et pont salin, cyan pour les halogènes — pour qu'un schéma de Lilian se lise "
            "sans réapprendre un code. Chaque type a aussi son pointillé propre, afin qu'une figure "
            "imprimée en noir et blanc reste déchiffrable. Les résidus de bordure sont dessinés en van der "
            "Waals, vert très pâle en cercle pointillé, et la légende les mentionne.",
            "<b>Réouverture d'un ancien résultat.</b> Un double-clic sur un résultat du projet ne se contente "
            "plus d'ouvrir l'onglet : il relit le dossier de travail et repose tout — orbitales, carte ESP, "
            "échelle de couleur, points critiques, spectres, tableaux. Vous retrouvez un calcul d'il y a trois "
            "jours dans l'état où vous l'aviez laissé, sans le relancer.",
        ],
        fixed=[
            "<b>« les orbitales ont un aspect moche, on voit trop que c'est des triangles dedans ».</b> La "
            "grille était trop lâche : les facettes du maillage se voyaient à l'œil nu. Je l'ai mesurée avant "
            "de la changer, et le constat était gênant — à finesse doublée, le champ de CO₂ se calculait en "
            "0,17 s au lieu de 0,02 s. La lenteur ne venait pas de là du tout, je payais la laideur pour rien. "
            "Le pas passe de 0,25 à 0,10 Å en qualité « normal » (0,06 Å en « fin ») : les arêtes des triangles "
            "tombent sous 0,06 Å, bien en dessous de ce que l'œil distingue, et l'ombrage se fait par sommet et "
            "non par facette, ce qui enlève l'aspect « petits carrés » qui restait.",
            "<b>Carte ESP lente et laide.</b> Je calculais le potentiel électrostatique sur la même grille fine "
            "que la densité, alors que ce sont deux besoins différents : la <i>forme</i> de la surface demande "
            "de la finesse, la <i>couleur</i> posée dessus varie lentement dans l'espace. Deux grilles "
            "séparées, donc — densité fine, potentiel grossier interpolé sur la surface. CO₂ passe de plusieurs "
            "minutes à 5,9 s, avec une arête de 0,042 Å, et le nombre de bandes de couleur monte à 48 : la plus "
            "grosse marche de teinte fait 13 valeurs sur 255, invisible à l'écran.",
            "<b>Fukui volumique plantait</b> (<code>TypeError: list indices must be integers</code>). Deux "
            "choses différentes portaient le même nom : les indices condensés par atome (xtb) et les grilles "
            "volumiques (PySCF). Quand un calcul PySCF suivait un calcul xtb, le code cherchait une clé texte "
            "dans une liste de coordonnées. Les deux formes sont maintenant distinguées, et les deux passent "
            "les tests.",
            "<b>CO₂ coudé après « nettoyer la structure ».</b> Le calcul de disposition 2D pliait les centres "
            "sp à 150°. Les carbones à deux liaisons multiples sont désormais redressés à 180,0° exactement "
            "(vérifié sur CO₂, l'acétonitrile, le but-2-yne et l'allène), avec les deux insaturations placées "
            "de part et d'autre de l'axe. Un effet de bord : à 180°, un carbone n'est plus un coude visible, "
            "et O=C=O se lisait comme une seule longue liaison O–O. Les centres linéaires portent donc "
            "maintenant leur lettre « C ». Le benzène et l'éthanol ne changent pas.",
            "<b>Boutons Lancer/Arrêter trop petits</b> dans le panneau quantique : ils passent à 34 px de haut, "
            "et la liste de choix d'élément de la barre 3D, qui mangeait la place, est ramenée à 78 px avec "
            "« Tableau périodique… » en dernière entrée.",
            "<b>ESP proposé pour xtb, qui ne sait pas le faire.</b> L'entrée reste visible mais grisée, avec la "
            "raison écrite dessus, plutôt que de disparaître ou de lancer un calcul voué à l'échec.",
            "<b>Centre de la boîte de docking absent du rapport.</b> Il est désormais enregistré pour chaque "
            "cible et imprimé dans « Matériel et méthodes ». Sans lui un docking n'est pas reproductible ; "
            "quand il manque, le rapport le dit au lieu de l'omettre en silence.",
            "<b>Un H isolé était invisible</b> dans l'éditeur 2D : il est maintenant toujours dessiné.",
            "<b>Le cadre de légende se posait par-dessus un acide aminé</b> et le masquait entièrement. Il "
            "est désormais une zone interdite, calculée avant le placement — et calculée sur TOUS les types "
            "du résultat, pas seulement sur ceux qui restent affichés, sinon décocher « liaison hydrogène » "
            "raccourcissait la légende, libérait de la place et faisait bouger tout le monde. Masquer un "
            "type n'enlève que des traits.",
            "<b>L'azote était dessiné en rouge</b> comme l'oxygène dans le diagramme : un N rouge se lit "
            "comme un O. Chaque hétéroatome reprend sa couleur conventionnelle, assombrie juste ce qu'il "
            "faut pour rester lisible sur blanc — le jaune du soufre y disparaissait.",
            "<b>Deux interactions d'un même résidu se superposaient en un seul trait</b> quand elles "
            "visaient des atomes voisins : le dessin annonçait une interaction là où il y en a deux. Elles "
            "sont maintenant éventaillées de quelques pixels.",
            "<b>Pastilles qui se touchaient.</b> La zone d'évitement valait 64 × 40 px alors que les "
            "pastilles font 58 px de diamètre : deux résidus l'un au-dessus de l'autre à 45 px étaient "
            "déclarés « sans chevauchement » tout en se touchant visiblement. Le critère est désormais "
            "celui de deux disques. Et plus personne ne part se coller au bord de la fenêtre : "
            "l'éloignement des résidus de bordure est plafonné, leur direction étant la seule chose "
            "qu'ils apportent.",
        ],
    ),
    Release(
        "0.19.0", "2026-12-13", "Carte graphique réparée, résultats qui ne disparaissent plus, barre 3D rangée",
        fixed=[
            "<b>« GPU en vert mais ça lag », puis « wrong argument type » et retour au processeur.</b> Deux "
            "uniformes étaient passés comme des nombres isolés : <code>setUniformValue(nom, float)</code> "
            "n'existe pas avec un nom en texte selon la version de PySide6. L'appel échouait, mon repli "
            "l'attrapait, et la carte graphique était déclarée inutilisable alors qu'elle fonctionnait "
            "parfaitement — votre machine crée bien un contexte OpenGL, c'est mon code qui l'a perdu. "
            "L'éclairage voyage maintenant dans un vecteur, les noms d'uniformes sont essayés en texte "
            "puis en octets, et un échec NOMME l'uniforme fautif au lieu de livrer la liste des "
            "signatures.",
            "<b>Un calcul terminé disparaissait quand on déplaçait le panneau.</b> Qt émet "
            "<code>visibilityChanged(False)</code> à chaque déplacement d'un panneau ancré — détachement, "
            "rattachement, simple glissement — et j'y avais branché la remise à zéro. Six minutes de calcul "
            "ESP perdues par un glissement de fenêtre. La remise à zéro écoute désormais l'événement de "
            "FERMETURE, qui n'arrive que sur la croix ou en décochant le panneau.",
            "<b>Deux onglets « IR ».</b> Le code marquait l'onglet d'indice 0, ce qui était juste quand l'IR "
            "était le premier ; depuis l'ajout de « Résultats » devant, il renommait « Résultats » en "
            "« IR ». L'onglet est maintenant repéré par son identité, plus par sa position.",
            "<b>Panneau quantique devenu énorme et impossible à rétrécir.</b> Trois phrases d'explication "
            "non enroulées réclamaient toute leur longueur : largeur minimale de 917 pixels. Les textes "
            "s'enroulent, les libellés sont raccourcis, et le minimum tombe à 519 pixels.",
            "<b>La poignée du panneau quantique ne bougeait pas</b> alors que le curseur changeait : les "
            "trois blocs réclamaient chacun toute leur hauteur, donc aucun ne pouvait céder de place. La "
            "configuration passe dans une zone défilante et la poignée fait sept pixels, comme au docking.",
            "<b>Carte ESP trop pâle.</b> L'échelle était bornée aux centiles 1 et 99 : quelques triangles "
            "extrêmes l'étiraient et toute la surface utile se tassait autour du blanc. Centiles 5 et 95, "
            "blanc central resserré, et extrêmes volontairement clairs — l'éclairage multiplie la couleur "
            "par 0,38 à 1,00 selon l'angle, et un rouge déjà sombre devenait presque noir sur les bords.",
            "<b>Le diagnostic du rendu ne pouvait pas être copié.</b> C'était une boîte de message ; c'est "
            "maintenant une fenêtre à texte sélectionnable, avec un bouton « Copier tout le texte ».",
        ],
        changed=[
            "<b>Barre 3D rangée</b>, à votre demande : un seul bouton « Outils » regroupe les couleurs, les "
            "palettes, le style de rendu (boules-bâtons, bâtons, volumes), le tableau périodique et le "
            "diagnostic. Le bouton « Lobes » est retiré — une surface calculée s'affiche d'elle-même. Le "
            "bouton TAB disparaît : le tableau périodique est en bas de la liste des éléments.",
            "<b>Enregistrer les surfaces en 3D (.glb)</b> dans le menu Outils : orbitales, lobes de Fukui "
            "et carte ESP, avec la transparence (mode BLEND, sans lequel les visionneuses l'ignorent) et "
            "les couleurs en espace linéaire. Relu par un lecteur glTF indépendant.",
            "Repères pour la finesse de grille ESP, dans l'infobulle : 40 brouillon, 56 correct, 64 défaut, "
            "80 figure soignée. Le coût est CUBIQUE — de 64 à 128, huit fois plus de points et de temps.",
            "Les onglets ESP et Fukui 3D disent maintenant qu'ils demandent un niveau PySCF : les méthodes "
            "GFN-xtb ne calculent pas de potentiel électrostatique.",
            "Les téléversements d'artéfacts du workflow GitHub n'échouent plus la compilation : un quota de "
            "stockage saturé ne doit pas invalider un installeur correctement construit.",
        ],
        limits=[
            "Je n'ai toujours aucune carte graphique ici : la correction vient de l'analyse du message "
            "d'erreur que vous avez rapporté, et des signatures PySide6 vérifiées sur cette machine. Si "
            "l'étiquette repasse au rouge, le diagnostic est désormais copiable — envoyez-le-moi.",
            "MM-GBSA et la partie dynamique de la conduite par étapes restent non exécutés ici (OpenMM "
            "absent de mon environnement).",
        ],
    ),
    Release(
        "0.18.0", "2026-12-12", "QTAIM, carte ESP, Fukui en 3D, dynamique conduite par étapes",
        added=[
            "<b>Analyse topologique de la densité (QTAIM).</b> Recherche des points critiques de ρ par "
            "Newton–Raphson, classés par les signes des valeurs propres de la hessienne : noyaux (3,−3), "
            "liaisons (3,−1), cycles (3,+1), cages (3,+3). Pour chacun : ρ, ∇²ρ, la densité d'énergie "
            "cinétique G, la potentielle V par le théorème du viriel local, H = G+V, le rapport |V|/G et "
            "l'ellipticité — les mêmes grandeurs que Multiwfn. Une case affiche les points critiques en "
            "3D, et cliquer une ligne du tableau met le point correspondant en évidence. La relation de "
            "Poincaré–Hopf est vérifiée et affichée : si la somme alternée ne tombe pas sur 1, Lilian le "
            "dit au lieu de laisser croire que la liste est complète. Vérifié contre la littérature : "
            "ρ = 0,2598 u.a. au point critique de H₂ (valeurs publiées 0,26–0,27), 0,0203 au point de "
            "cycle du benzène (0,021), et topologie exacte du benzène (12 noyaux, 12 liaisons, 1 cycle).",
            "<b>Carte ESP.</b> Le potentiel électrostatique et la densité sont calculés sur une même "
            "grille, puis le potentiel est peint sur la surface d'isodensité. Six palettes (rouge–blanc–"
            "bleu standard, arc-en-ciel, rouge–jaune–vert–bleu, inversée, chaude, niveaux de gris), "
            "isovaleur, nombre de bandes, opacité et bornes réglables, et une <b>échelle graduée</b> en "
            "kcal/mol qui s'affiche dans la vue 3D. Sur l'eau, la carte sort à −47 kcal/mol (rouge) du "
            "côté des doublets de l'oxygène et +59 (bleu) du côté des hydrogènes.",
            "<b>Fukui en volume, depuis le calcul principal.</b> Trois calculs sur la même géométrie et la "
            "même grille donnent f⁻, f⁺ et f⁰ comme véritables fonctions de l'espace, affichées en lobes "
            "verts (région positive, le site réactif) et rouge foncé. Le potentiel d'ionisation et "
            "l'affinité électronique sont donnés au passage, par différence d'énergie entre états et non "
            "par le théorème de Koopmans.",
            "<b>Dynamique moléculaire conduite par étapes</b>, dans une fenêtre plein écran : la structure "
            "et le ligand facultatif en haut, un onglet par étape — paramètres généraux (pas "
            "d'intégration, répartition de la masse des hydrogènes, température, pression, salinité, champ "
            "de forces, modèle d'eau, forme de boîte, pH), préparation, minimisation, chauffage NVT, "
            "équilibrage NPT, production, MM-GBSA — chacun avec ses réglages et son bouton « Lancer cette "
            "étape », et en bas la console avec la barre de progression et le temps restant estimé. "
            "Chaque étape reprend l'état laissé par la précédente, ce qui est la seule façon de vérifier "
            "avant de continuer.",
            "<b>MM-GBSA</b> à trajectoire unique : l'énergie de chaque image est recalculée en solvant "
            "implicite GBn2 pour le complexe, la protéine seule et le ligand seul. Le résultat est annoncé "
            "pour ce qu'il est — une enthalpie de liaison <i>sans aucun terme d'entropie</i>, utile pour "
            "classer des ligands sur une même protéine, jamais comme une énergie libre absolue.",
        ],
        fixed=[
            "Le compte rendu d'une étape de dynamique (réussite comme échec) était effacé par le "
            "rafraîchissement des boutons : on ne voyait jamais la cause d'un échec.",
            "Le fichier d'orbitales retient maintenant les symboles chimiques : les points critiques "
            "s'appellent « C2—O3 » au lieu de « ?2—?3 ».",
            "L'analyse QTAIM tolère un fichier d'orbitales dont la géométrie ne correspond pas au dessin "
            "en cours (calcul sur un fragment, géométrie optimisée puis dessin modifié) : les liaisons "
            "sont alors déduites des distances au lieu de provoquer une erreur d'indice.",
        ],
        changed=[
            "La vue 3D accepte deux surcouches de plus — points marqués et échelle de couleur — qui ne "
            "dessinent rien quand personne ne s'en sert : image identique au pixel près, vérifié.",
            "Les grilles volumiques ne passent pas par le fichier de résultats : le worker les écrit en "
            "binaire à côté, et l'interface les relit. Plusieurs mégaoctets de chiffres en texte n'auraient "
            "eu aucun sens.",
        ],
        limits=[
            "<b>MM-GBSA n'a pas pu être exécuté ici</b> : OpenMM ne s'installe pas dans mon environnement. "
            "Le code est écrit et relu, mais c'est votre premier essai qui le validera. Les cinq autres "
            "étapes de la conduite pas à pas sont dans le même cas pour leur partie dynamique ; en "
            "revanche l'enchaînement, le passage des réglages, le refus de MM-GBSA sans trajectoire et la "
            "reprise d'état sont vérifiés.",
            "QTAIM, ESP et Fukui, eux, ont été exécutés pour de vrai de bout en bout avec PySCF, et "
            "contrôlés contre des valeurs publiées.",
            "Les dérivées de la densité pour QTAIM sont prises numériquement (pas de 0,004 Å). C'est "
            "stable et suffisant, mais plus lent qu'une dérivation analytique : comptez quelques secondes "
            "sur une molécule de la taille du benzène.",
        ],
    ),
    Release(
        "0.17.0", "2026-12-12", "Régressions corrigées, bibliothèque BIO unifiée, quatre configurateurs",
        fixed=[
            "<b>« Au lieu de −NH₂ on voit juste −H ».</b> Régression de ma part. En décidant d'écrire les "
            "hydrogènes des hétéroatomes comme des atomes à part, j'avais ignoré que les H ajoutés "
            "automatiquement reçoivent <i>exactement</i> les coordonnées 2D de leur atome porteur : le H se "
            "dessinait donc par-dessus l'azote et le masquait. La forme groupée (−NH₂, −OH) redevient celle "
            "par défaut, et si on active l'autre mode, un H sans position propre n'est jamais dessiné. Le "
            "défaut d'origine reste corrigé : un H isolé est visible et sélectionnable.",
            "<b>« Le sucre part vraiment en couille » dans le configurateur de séquence.</b> En SMILES, un "
            "numéro de cycle se referme au premier numéro identique rencontré. Le furanose, la base et le "
            "résidu suivant écrivaient tous « 1 » : les cycles se refermaient entre eux, d'où des cycles à "
            "4, 8 et 9 atomes au lieu de sucres et de bases. Trois numéros sont désormais réservés par "
            "résidu. En vérifiant, j'ai aussi trouvé que la <b>stéréochimie du sucre était fausse</b> : le "
            "mononucléotide construit tombe maintenant exactement sur l'AMP et le dAMP de référence.",
            "<b>Benzènes dessinés en liaisons simples</b> dans le diagramme d'interactions. Pour une "
            "liaison aromatique, RDKit renvoie un ordre de 1,5 ; le tronquer en entier donnait 1. Les "
            "molécules sont maintenant kékulisées : le benzène sort en trois simples et trois doubles.",
            "<b>Hydrogènes sur carbone cachés</b> dans le diagramme, comme demandé — je les avais ajoutés "
            "au tour précédent, ils chargeaient la figure pour rien.",
            "<b>Fenêtre de résultats qui ne fait pas la taille de l'écran.</b> Cette fois la cause est "
            "trouvée : une boîte de dialogue Qt n'a pas de bouton d'agrandissement sous Windows, et le "
            "gestionnaire de fenêtres y ignore purement et simplement la demande de maximisation. Les "
            "attributs d'une vraie fenêtre lui sont désormais donnés explicitement, avec un repli qui la "
            "place à la main dans l'écran si l'agrandissement est encore refusé.",
            "<b>Erreurs de chimie trouvées en vérifiant mon propre catalogue</b> : la testostérone était en "
            "réalité une seconde copie de la dihydrotestostérone (il manquait la double liaison Δ4), et les "
            "acides glucuronique et galacturonique avaient une stéréochimie fausse — les ramener au sucre "
            "correspondant ne redonnait ni glucose ni galactose. L'acide ascorbique, qui n'est pas un "
            "sucre, est passé dans les vitamines.",
        ],
        added=[
            "<b>Un seul bouton « BIO »</b> remplace AA, AG, AN et SU. Il ouvre un arbre : on cherche, on "
            "déplie la catégorie voulue, on double-clique une molécule pour l'ajouter — ou on en "
            "sélectionne plusieurs et on appuie sur Entrée. Les molécules posées ne se recouvrent pas.",
            "<b>Trois nouvelles catégories</b> : hormones et neurotransmetteurs (20), vitamines et "
            "cofacteurs (16), médicaments (27). Avec les familles existantes, 215 structures en sept "
            "catégories et vingt sous-groupes.",
            "<b>Configurateur de peptide</b> : séquence en code à une lettre ou à trois lettres, extrémités "
            "libre, acétylée, amide ou ester méthylique. Vérifié résidu par résidu — un peptide d'un seul "
            "résidu redonne exactement l'acide aminé libre du catalogue — et par la formule, qui doit valoir "
            "la somme des résidus moins une molécule d'eau par liaison. C'est ce dernier contrôle qui a "
            "révélé que l'azote de la liaison amide n'était pas écrit du tout.",
            "<b>Configurateur de sucre</b> : squelette (glucose α ou β, galactose, mannose), position 2 "
            "(OH, NH₂, N-acétyle, 2-désoxy) et position 6 (CH₂OH, 6-phosphate, 6-sulfate, acide uronique, "
            "6-désoxy). Il ne compose pas un SMILES à la main — les descripteurs de stéréochimie changent "
            "quand on change un substituant, sans que la molécule tourne — mais modifie un sucre vérifié "
            "atome par atome. Les dix sucres du catalogue qu'il doit savoir reproduire sortent à "
            "l'identique.",
            "<b>Les configurateurs sont dans leur catégorie</b>, dépliés sous l'arbre quand on regarde la "
            "famille concernée, et non plus dans des onglets à part.",
            "<b>Boutons visibles dans la barre 3D</b> : « Coul. » pour les couleurs des atomes, « Lobes » "
            "pour afficher ou masquer les surfaces sans jeter le calcul, et une étiquette <b>GPU</b> en "
            "vert ou <b>CPU</b> en rouge qui dit quel rendu est réellement employé — cliquer dessus donne "
            "le diagnostic complet. Tout cela n'existait que dans un menu contextuel que personne n'ouvre.",
        ],
        limits=[
            "<b>Si l'étiquette de la barre 3D affiche CPU en rouge, les orbitales rameront</b> : cliquez "
            "dessus et envoyez-moi ce qui s'affiche. Le défaut qui empêchait la carte graphique de "
            "fonctionner a été corrigé au tour précédent, mais je n'ai aucun moyen d'exécuter ce chemin "
            "ici : l'étiquette est là pour que la cause remonte en un clic au lieu de rester invisible.",
            "<b>L'analyse QTAIM, la carte ESP et le Fukui lancé depuis le calcul principal ne sont pas "
            "dans cette version</b>, ni l'interface de dynamique moléculaire par étapes. Ce tour-ci est "
            "passé dans les régressions et la bibliothèque.",
            "La dynamique moléculaire AVEC ligand reste non testée ici (OpenFF ne s'installe pas dans mon "
            "environnement).",
        ],
    ),
    Release(
        "0.16.0", "2026-12-12", "Rendu graphique enfin fonctionnel, H isolés visibles, bibliothèques de fragments",
        fixed=[
            "<b>Le rendu par carte graphique ne pouvait PAS fonctionner.</b> Mon code appelait "
            "<code>QMatrix3x3</code> avec neuf nombres, alors que PySide6 exige une seule séquence : "
            "l'appel levait une <code>TypeError</code>, mon repli l'attrapait, désactivait définitivement "
            "la carte graphique et repartait en calcul logiciel — sans un mot. Les orbitales ramaient donc "
            "exactement comme avant, sur n'importe quelle machine. Corrigé, avec en plus : profil de "
            "compatibilité demandé explicitement (les nuanceurs sont en GLSL 1.20, qu'un profil « core » "
            "refuse), objet de tableau de sommets créé, couleur passée en <code>QVector4D</code>, et un "
            "<b>autotest</b> qui dessine un triangle et compte les pixels avant de faire confiance au "
            "pilote. Une entrée « Diagnostic du rendu des surfaces… » dans le menu de la vue 3D dit "
            "désormais quelle carte est utilisée, quelle version d'OpenGL a été obtenue, ou la cause exacte "
            "du repli.",
            "<b>Un hydrogène isolé était invisible et insélectionnable.</b> Tout H était traité comme "
            "implicite, y compris un H lié à rien : on pouvait en poser sept sans en voir aucun, alors que "
            "la composition les comptait bien. Règle appliquée désormais : un H n'est implicite que s'il "
            "est porté par un carbone. Les H des hétéroatomes s'écrivent donc en toutes lettres (O—H), et "
            "un clic droit permet de revenir à la forme groupée (OH) si on la préfère. Au passage, "
            "l'étiquette ne recompte plus un hydrogène déjà dessiné : le phénol affichait « HO » <i>et</i> "
            "un atome H à côté, soit le même hydrogène deux fois.",
            "<b>Ligand délavé dans les modèles 3D exportés.</b> Les liaisons du ligand étaient toutes "
            "peintes d'un jaune unique : le ligand entier paraissait jaune. Chaque liaison est maintenant "
            "coupée en son milieu, chaque moitié prenant la couleur de son atome (carbone gris, H blanc, O "
            "rouge, N bleu), comme dans tous les visualiseurs. Second défaut trouvé au passage : la "
            "fonction qui avive les couleurs pour l'export plafonnait la luminosité et transformait "
            "l'hydrogène blanc en gris moyen ; elle laisse désormais les gris et les blancs tranquilles.",
            "<b>Trois boutons sans effet retirés du docking</b> : « Voir en 3D » (la pose est déjà visible "
            "juste en dessous), « Afficher dans l'éditeur 3D » et « Nettoyer l'éditeur ». L'écran de dessin "
            "n'est plus touché du tout par le docking, ce qui est plus net qu'une option.",
            "<b>Diagramme d'interactions tassé.</b> Il partageait la hauteur à égalité avec le tableau des "
            "interactions ; il reçoit maintenant le triple, et le tableau des poses de la fenêtre de "
            "résultats a été fortement réduit au profit du diagramme.",
            "<b>Hydrogènes portés par les carbones absents du diagramme.</b> Ce n'était pas un oubli "
            "d'affichage : le format PDBQT du docking suit le modèle « atomes unis » et ne conserve que les "
            "H polaires. Ils sont donc reconstruits pour le dessin — case « H sur carbone », décochable car "
            "ils chargent le diagramme.",
        ],
        added=[
            "<b>Couleurs des atomes</b> (menu de la vue 3D) : peindre les atomes sélectionnés, ou tous les "
            "atomes d'un élément (« tous les carbones en cyan »), avec remise à zéro possible. Une liaison "
            "entre deux atomes de couleurs différentes est automatiquement coupée en deux.",
            "<b>Sept palettes d'éléments</b> : classique (CPK/Jmol), très colorée, fond clair pour "
            "l'impression, carbone clair, pastel, monochrome, fort contraste. Le changement est pris en "
            "compte partout d'un coup — vue 3D, ruban, images et modèles exportés.",
            "<b>Bibliothèques de fragments en 2D</b>, quatre nouveaux boutons sous AIR : <b>AA</b> "
            "54 acides aminés avec leur code à trois lettres (les 22 du code génétique, dont la "
            "sélénocystéine et la pyrrolysine, plus les non protéinogènes : paroi bactérienne, collagène, "
            "cycle de l'urée, lantibiotiques…) ; <b>AG</b> 18 acides gras et 17 lipides (sphingosine, "
            "céramides, phospholipides, cardiolipine, plasmalogène, cholestérol) ; <b>AN</b> 26 bases, "
            "nucléosides, nucléotides et modifications (5-méthylcytosine, pseudouridine, inosine) ; "
            "<b>SU</b> 37 sucres (hexoses, pentoses, disaccharides, dérivés N-acétylés, sulfatés, "
            "phosphorylés, acides uroniques, polyols). Liste filtrable, plusieurs entrées à la fois.",
            "<b>Configurateur d'acide gras</b> : nombre de carbones, nombre d'insaturations, série ω, cis "
            "ou trans, espacement naturel ou conjugué — avec aperçu immédiat. Les douze acides gras du "
            "catalogue sont reproduits à l'identique par le constructeur, ce qui est la vérification que "
            "les positions des doubles liaisons sont justes.",
            "<b>Configurateur de séquence</b> : on choisit ADN ou ARN, on tape la séquence, elle est "
            "dessinée avec son squelette phosphodiester complet. Une lettre impossible est signalée en la "
            "nommant.",
            "<b>Bouton « A–A »</b> dans la barre 2D : vert, les liaisons prennent la longueur et les angles "
            "usuels ; rouge, la liaison va exactement où l'on relâche. La 3D n'est pas concernée.",
            "<b>Blocs à taille réglable</b> dans le panneau de docking et dans la vue des interactions : "
            "une poignée entre chaque bloc, et un double-clic dessus rend la disposition de départ. Le "
            "journal n'est plus bridé à 72 pixels de haut.",
        ],
        changed=[
            "Fermer un panneau efface maintenant TOUT ce qu'il avait posé sur la vue 3D : lobes "
            "d'orbitales, lobes de Fukui, cartes, et les charges écrites sur les atomes. On les retrouve en "
            "reprenant le calcul dans l'onglet « Résultats ».",
            "Le travail d'ombrage par sommet n'est plus calculé quand la carte graphique dessine : elle "
            "s'en charge elle-même.",
        ],
        limits=[
            "<b>Le chemin graphique reste non exécuté chez moi</b> : aucune carte, aucun affichage capable "
            "de créer un contexte OpenGL dans mon environnement. Cette fois, en revanche, la panne qui "
            "l'empêchait de marcher a été trouvée <i>sans</i> carte graphique, en appelant simplement les "
            "constructeurs Qt employés — ce que j'aurais dû faire la première fois. Le repli reste vérifié : "
            "image identique au pixel près.",
            "L'ESP, le Fukui lancé depuis le calcul principal et l'interface de dynamique moléculaire par "
            "étapes ne sont pas dans cette version.",
            "La dynamique moléculaire AVEC ligand reste non testée ici (OpenFF ne s'installe pas dans mon "
            "environnement).",
        ],
    ),
    Release(
        "0.15.0", "2026-12-12", "Bouton Lancer réparé en redocking, surfaces par la carte graphique, couleurs justes à l'export",
        fixed=[
            "<b>« Le bouton Lancer ne marche pas quand on veut faire redocking ».</b> C'était une panne que "
            "j'avais introduite moi-même à la version précédente, et elle était invisible : le bandeau de "
            "résultats du redocking portait le même nom interne que la boîte de réglages « reprendre un code ». "
            "La seconde création écrasait la première, Qt détruisait les widgets correspondants, et la lecture "
            "du moteur choisi levait alors une erreur interne que Qt avalait en silence. Résultat : un clic "
            "sans effet, sans message, sans trace. Le bandeau a été renommé, le moteur est désormais déduit du "
            "mode choisi, et un rapport d'erreur global a été posé pour que ce genre de panne silencieuse "
            "n'existe plus (message à l'écran et fichier <code>erreurs.log</code>).",
            "<b>Onglet « Scan » devenu inaccessible.</b> Autre erreur de ma part : en masquant les onglets de "
            "résultats au démarrage, j'avais masqué avec eux celui qui sert à PARAMÉTRER le scan relaxé, le "
            "rendant impossible à lancer. Il reste visible en permanence.",
            "<b>Couleurs délavées des modèles 3D exportés.</b> Le format glTF attend des couleurs en espace "
            "linéaire ; nous écrivions des valeurs sRGB. Un gris moyen partait à 0,50 au lieu de 0,21, d'où "
            "l'aspect pâle et laiteux dans PowerPoint. Conversion ajoutée, plus une légère saturation pour que "
            "les chaînes restent distinctes sous l'éclairage par défaut des visionneuses.",
            "<b>Fenêtre de résultats plus grande que l'écran, bouton de fermeture hors d'atteinte.</b> Fixer la "
            "géométrie fixe la zone intérieure ; le cadre de la fenêtre s'ajoute par-dessus et déborde. Les "
            "fenêtres de résultats et de diagramme s'ouvrent maintenant en plein écran géré par le système.",
            "<b>Tableau des poses.</b> Colonne de score réduite à « Score (kcal/mol) », et les deux RMSD contre "
            "le ligand co-cristallisé (avec et sans hydrogènes) sont affichés avec deux décimales — ils étaient "
            "calculés mais jamais écrits. Les colonnes de RMSD disparaissent hors redocking, où elles n'ont "
            "pas de sens.",
            "<b>Spectre infrarouge.</b> Après un calcul de fréquences, l'onglet IR s'affiche de lui-même avec "
            "le spectre tracé, au lieu d'attendre un clic.",
        ],
        added=[
            "<b>Rendu des surfaces par la carte graphique</b> (orbitales, Fukui, densités), en remplacement du "
            "calcul pixel par pixel en Python. Les sommets envoyés à la carte sont ceux déjà projetés par la "
            "même caméra que le rendu logiciel, et l'éclairage utilise les mêmes constantes : l'image est la "
            "même, seule la vitesse change. Une entrée du menu de la vue 3D permet de revenir au rendu "
            "logiciel, et indique l'état réel (carte utilisée, ou cause précise de l'indisponibilité).",
            "Bouton « Animer » du scan relaxé laissé en vert, comme demandé.",
        ],
        changed=[
            "Aucune nouvelle dépendance pour le rendu par carte graphique : OpenGL est une spécification, la "
            "bibliothèque <code>opengl32.dll</code> est fournie par Windows, et les classes employées "
            "appartiennent à PySide6, déjà embarqué sous LGPL v3. Rien de plus à redistribuer, aucune licence "
            "nouvelle à respecter.",
        ],
        limits=[
            "<b>Le chemin par carte graphique n'a jamais pu être exécuté lors de son développement.</b> Ma "
            "machine de travail n'a aucune carte graphique ni aucun affichage capable de créer un contexte "
            "OpenGL : j'ai essayé six configurations différentes, toutes refusées. Ce qui a été vérifié ici, "
            "c'est le comportement en cas d'échec — et il est muet : l'image produite est alors rigoureusement "
            "identique, pixel pour pixel, à celle du rendu logiciel. Un garde-fou a d'ailleurs été ajouté après "
            "qu'un essai a fait tomber le processus en erreur de segmentation. Si la carte graphique fonctionne "
            "chez vous, les orbitales doivent devenir fluides ; si elle échoue, vous ne verrez aucune "
            "différence avec la version précédente, ni message intrusif.",
            "La dynamique moléculaire AVEC ligand reste non testée ici : OpenFF ne s'installe pas dans mon "
            "environnement. Le chemin a été corrigé d'après la signature réelle attendue par OpenMM, mais "
            "c'est votre premier essai qui le validera.",
        ],
    ),
    Release(
        "0.14.0", "2026-12-12", "Redocking lisible, captures 600 dpi, modèle 3D exportable, codes expliqués",
        fixed=[
            "<b>Dynamique moléculaire : « generator() missing 1 required positional argument: 'residue' ».</b> "
            "OpenMM appelle un générateur de modèle avec DEUX arguments ; le nôtre en déclarait trois. Toute "
            "dynamique AVEC ligand s'arrêtait là. Pire, le code qui suivait reposait sur une méthode "
            "d'OpenFF Interchange qui n'existe dans aucune version publiée : même avec la bonne signature, il "
            "n'aurait jamais produit de modèle. Le chemin qui fonctionne réellement (SMIRNOFFTemplateGenerator, "
            "qui ne demande PAS AmberTools) est désormais essayé en premier, sa signature vérifiée, et à "
            "défaut le message dit ce qu'il manque au lieu de laisser remonter une erreur Python.",
            "<b>Les écarts quadratiques du redocking étaient invisibles.</b> Ils étaient calculés — vérifié, "
            "11,04 Å sur les atomes lourds pour un essai à faible exhaustivité — mais rangés dans deux "
            "colonnes tout à droite d'un tableau à neuf colonnes, dans une fenêtre qui dépassait de l'écran. "
            "Ils ont maintenant leur <b>bandeau en tête des résultats</b>, avec le verdict usuel : vert sous "
            "2 Å, rouge au-dessus. La fenêtre, elle, est bornée à l'écran et ses contenus peuvent rétrécir ; "
            "elle ne peut plus être plus grande que l'écran.",
            "<b>Les ppm de la RMN restaient collés à la molécule</b> et se retrouvaient par-dessus un docking. "
            "Un bouton les affiche ou les masque, et refermer le panneau les efface.",
            "<b>Le diagramme redevenait surchargé sur un gros ligand</b> : la poche compte alors une trentaine "
            "de résidus voisins. Leur nombre est plafonné — on garde les plus proches, et d'autant moins qu'il "
            "y a déjà d'interactions à montrer.",
            "<b>Le bouton « Animer » du spectre IR était vert, comme « Lancer »</b> : on cliquait dessus en "
            "croyant démarrer un calcul. Le vert est désormais réservé à « Lancer », le rouge à « Arrêter », "
            "et « Animer » est neutre.",
        ],
        added=[
            "<b>Transparence des orbitales</b>, réglable de 0 à 100 % : les lobes opaques cachaient la molécule.",
            "<b>Captures en 600 points par pouce</b>, dans les vues 2D et 3D : « Enregistrer l'image » et "
            "« Copier l'image » (un Ctrl+V suffit ensuite). La vue est redessinée à la résolution demandée, "
            "pas agrandie : fond, molécule, orbitales, charges, tout y est, en net. Les barres d'outils posées "
            "par-dessus sont masquées le temps de la capture.",
            "<b>Superposition « pose calculée / ligand co-cristallisé »</b>, avec le code couleur écrit À CÔTÉ "
            "de l'image, et l'enregistrement en 600 dpi. C'est ce qui manquait pour juger un redocking : un "
            "écart de 11 Å se voit d'un coup d'œil, là où le chiffre seul laisse perplexe.",
            "<b>Modèle 3D exportable en .glb</b> depuis la vue en ruban du docking : un seul fichier, "
            "géométrie et couleurs comprises, qui s'ouvre directement dans PowerPoint, Word ou l'explorateur "
            "Windows. Écrit à la main, sans ajouter de dépendance. Vérifié sur un complexe réel (16 832 "
            "triangles, 0,6 Mo) avec un lecteur glTF indépendant.",
            "<b>« Meilleure pose + protéine (.pdb) »</b> et <b>« Enregistrer »</b> sur la vue en ruban.",
            "<b>Le code de reproductibilité du docking porte enfin le centre de la boîte et l'empreinte du "
            "ligand de départ.</b> Le centre n'est presque jamais saisi à la main : il est déduit du ligand "
            "co-cristallisé, qui peut changer d'une version de la structure à l'autre. Sans lui, le code ne "
            "reproduisait pas le calcul. Le bouton « Code » ouvre une fenêtre où le code se copie.",
            "<b>Onglet Reproductibilité : chaque partie d'un code est expliquée</b>, sur quatre exemples "
            "annotés (quantique, docking, dynamique, criblage). On y lit enfin ce que sont « LIL1 » (une "
            "étiquette de format, ni un réglage ni un identifiant) et « XYZ:1d688e44 » (l'empreinte de la "
            "géométrie de départ, un témoin qui vérifie qu'on relance sur la même molécule).",
            "<b>Rapport HTML de dynamique moléculaire</b>, autonome : courbes survolables (écart quadratique "
            "protéine et ligand, contacts, RMSF par résidu, rayon de giration), résumé chiffré, réglages et "
            "méthode. Aucun réseau, aucune bibliothèque : un seul fichier qui s'ouvre dans n'importe quel "
            "navigateur. L'analyse de trajectoire calcule maintenant aussi l'écart du ligand ajusté sur le "
            "squelette, les contacts à 4 Å et les liaisons hydrogène ligand–protéine.",
            "<b>Temps restant estimé</b> pendant une dynamique.",
            "<b>Les protons échangeables sont signalés dans le tableau RMN.</b> Mesuré sur l'éthanol à "
            "PBE0/def2-SVP : le OH ressort à <b>+0,14 ppm</b> avec C-PCM/CDCl₃ et à −0,52 ppm sans solvant, "
            "contre environ 2,6 ppm observé — alors que CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) "
            "tombent justes. Le calcul n'est pas faux : il décrit une molécule isolée, et le déplacement réel "
            "d'un O–H vient des liaisons hydrogène entre molécules. Ces lignes portent donc un ⚠ et renvoient "
            "vers la calibration.",
        ],
        changed=[
            "<b>Le rendu des surfaces garde en mémoire sa dernière image.</b> La vue se repeint pour bien "
            "d'autres raisons que le déplacement de la caméra ; ces repaints-là passent de 165 ms à "
            "<b>1,4 ms</b>. Deux autres pistes ont été mesurées puis écartées : remplir les triangles avec "
            "Qt est quatre fois plus rapide mais laisse des coutures visibles entre facettes, et le découpage "
            "en tuiles est déjà à son optimum (l'élargir comme le resserrer dégrade le temps).",
            "<b>Le choix du moteur se replie après un docking</b>, et le panneau n'affiche plus « Mat & Meth » "
            "(il reste dans la fenêtre de résultats, où il a sa place).",
        ],
        limits=[
            "<b>Les orbitales ne tourneront pas aussi bien que dans Avogadro, et il faut le dire franchement : "
            "Avogadro dessine avec la carte graphique, Lilian calcule chaque pixel sur le processeur.</b> "
            "C'est un écart de nature, pas de réglage. Le chemin logiciel est désormais à son optimum mesuré "
            "et le niveau de détail pendant la rotation donne 19 à 26 images par seconde au lieu de 5. Aller "
            "plus loin demande de passer par OpenGL — je ne l'ai pas fait parce que mon environnement n'a "
            "aucune carte graphique : je n'aurais pas pu exécuter ce code une seule fois avant de te le "
            "livrer, et c'est précisément le moteur 3D que tu m'as demandé de ne pas casser.",
            "L'interface de MD par étapes, comme celle de ton ancien greffon, n'est pas encore faite : il y a "
            "pour l'instant le temps restant et le rapport HTML. La refonte en onglets par étape vient après.",
            "La dynamique AVEC ligand reste non testée de mon côté : OpenFF n'existe pas en paquet "
            "installable dans mon environnement.",
        ],
    ),
    Release(
        "0.13.0", "2026-12-12", "Orbitales fluides, diagramme lisible, bibliothèques des moteurs trouvées",
        fixed=[
            "<b>Les orbitales rendaient la rotation impossible — une image par seconde.</b> Profilé plutôt que "
            "deviné : sur une orbitale réelle en 1200 × 800, 193 ms par image, dont 60 % dans le pavage des "
            "triangles, 31 % dans le tri de profondeur, et <b>10 656 appels Python par image</b> pour un simple "
            "classement de tailles. Trois corrections : ce classement est vectorisé ; le tampon de profondeur "
            "utilise une clé entière unique au lieu d'un tri lexicographique sur deux tableaux ; et surtout, "
            "<b>pendant qu'on manipule la molécule</b>, la surface est rastérisée plus petit puis agrandie. "
            "Résultat mesuré : <b>5 images par seconde avant, 19 à 26 pendant la rotation</b>. L'image que vous "
            "REGARDEZ est inchangée — dès que la main s'arrête, elle est refaite à pleine résolution. Seules les "
            "images qui défilent sont allégées, et elles sont en mouvement.",
            "<b>Le diagramme d'interactions était illisible.</b> Ce n'était pas la disposition mais le TEXTE SUR "
            "LES TRAITS : chaque interaction y portait sa distance, le nom de l'atome du récepteur et son groupe "
            "chimique — soixante étiquettes qui se croisent pour vingt interactions. Le dessin ne garde plus que "
            "ce qui se regarde : une pastille ronde par acide aminé, nom et numéro sur deux lignes, colorée "
            "selon l'interaction, reliée au ligand par un trait de cette couleur, et une <b>légende encadrée</b> "
            "en bas. Tout le détail (distance, atome, groupe chimique) est dans l'infobulle de la pastille.",
            "<b>Les traits traversaient tout le dessin.</b> Cause trouvée : les résidus étaient placés d'après "
            "la géométrie 3D de la poche, alors que le ligand est dessiné par une mise en page 2D qui n'a rien "
            "à voir avec elle — un acide aminé en haut à gauche pouvait donc être relié à un atome en bas à "
            "droite. Chaque résidu qui interagit est désormais placé <b>en face de son atome partenaire</b>. "
            "Vérifié sur trois complexes réels : aucun chevauchement d'étiquette, traits courts.",
            "<b>« DLL failed to import openMM et pdbfixer ».</b> La liste des dossiers où chercher les "
            "bibliothèques était écrite en dur, et les paquets ne les posent pas tous au même endroit selon "
            "qu'ils viennent de conda, d'un wheel ou d'une compilation. Lilian <b>cherche</b> maintenant où se "
            "trouve réellement la bibliothèque d'OpenMM dans l'environnement et ajoute ce dossier au chemin, en "
            "plus des emplacements habituels (dont <code>Library/lib</code> et le dossier du paquet lui-même, "
            "qui manquaient). En cas d'échec persistant, le message joint un relevé : où la bibliothèque a été "
            "trouvée, et quels dossiers ont été cherchés. Testé sur un environnement réel : les deux dossiers "
            "qui contenaient la bibliothèque étaient bien absents du chemin avant la correction.",
            "<b>Criblage : le texte des briques était tronqué</b> (« même structure can… »). Les lignes trop "
            "longues passent maintenant à la ligne, en retrait, et la brique grandit d'autant — plus rien ne "
            "disparaît. Au passage, l'encoche de gauche ne mord plus sur la première lettre.",
            "<b>L'image enregistrée du criblage avait un fond blanc</b> et ne ressemblait pas au plan qu'on "
            "vient de composer. Elle reprend maintenant le <b>canevas tel qu'à l'écran</b> : fond sombre et "
            "quadrillage, à 600 dpi.",
            "<b>Docking multicible : rien n'indiquait comment passer d'une protéine à l'autre.</b> Les poses de "
            "toutes les cibles étaient dans le même tableau, mélangées. Un <b>sélecteur de cible</b> apparaît "
            "au-dessus des résultats dès qu'il y en a plusieurs, avec le meilleur score de chacune ; le tableau, "
            "la vue 3D et le diagramme suivent.",
        ],
        changed=[
            "Le détail des interactions (distance, atome du récepteur, groupe chimique visé) a quitté le dessin "
            "pour l'infobulle des pastilles et le tableau des poses. Rien n'est perdu, tout est à un survol.",
        ],
        limits=[
            "Le rendu des surfaces reste logiciel. Une carte graphique ferait cela en continu ; ici la rotation "
            "est fluide grâce au niveau de détail, pas grâce à la puissance brute.",
            "Le bruit entendu en cliquant sur « Code » ne vient pas d'un calcul : ce bouton fabrique une chaîne "
            "de 72 caractères à partir d'une empreinte des coordonnées. Mesuré, <b>0,03 ms</b> — un test le "
            "vérifie désormais à chaque livraison.",
        ],
    ),
    Release(
        "0.12.0", "2026-12-11", "Docking hors ligne, diagramme à l'échelle de la poche, scan qui part où on veut",
        fixed=[
            "<b>Le docking s'arrêtait sur une trace Python : « urllib.error.URLError … getaddrinfo failed ».</b> "
            "Lilian téléchargeait la structure depuis une seule banque, sans cache et sans message. Dès que le "
            "réseau manquait — pare-feu, coupure, poste isolé — plus aucun docking ne marchait, quels que soient "
            "le moteur et le ligand. Désormais : la structure déjà téléchargée est <b>reprise du cache</b>, trois "
            "banques sont essayées (RCSB, PDBe, PDBj), et si tout échoue le message dit en clair que la machine "
            "n'a pas accès à Internet et qu'un fichier .pdb local fonctionne tout aussi bien.",
            "<b>Le redocking exigeait Internet même avec un fichier local.</b> Il téléchargeait le modèle idéal "
            "du ligand co-cristallisé pour en connaître les ordres de liaison. Or l'écart quadratique de "
            "redocking se mesure sur les <b>atomes lourds</b>, dont les positions sont déjà dans le fichier PDB : "
            "le modèle n'était indispensable à rien. Sans réseau, les liaisons sont maintenant déduites des "
            "distances et le redocking aboutit. Vérifié hors ligne : −8,44 kcal/mol, 5 poses, 14 interactions.",
            "<b>Le docking écrivait par-dessus l'écran de dessin.</b> Récepteur et poses étaient envoyés d'office "
            "en surcouche dans la vue 3D de l'éditeur. Ils restent maintenant dans le panneau de docking ; une "
            "case à cocher, <b>décochée par défaut</b>, permet de les envoyer dans l'éditeur si on le veut.",
            "<b>RMN : « TypeError: object of type 'NoneType' has no len() » dans get_vxc_giao.</b> PySCF refuse "
            "de calculer des écrans sur un objet habillé par un modèle de solvatation ; Lilian en recrée donc un "
            "nu et lui recopie les orbitales. Mais cet objet n'ayant jamais tourné, sa <b>grille d'intégration "
            "n'existait pas</b> : certaines versions de PySCF la construisent d'elles-mêmes, d'autres non, et le "
            "calcul s'arrêtait au premier écran. Elle est maintenant construite explicitement. Écrans identiques "
            "là où les deux chemins aboutissaient.",
            "<b>Multiplicité fausse pour HO⁻ + CH₃CH₂I : 3 proposé au lieu de 1.</b> Deux erreurs cumulées. La "
            "charge dessinée sur la molécule n'était pas lue, et la charge n'était pas répartie entre les "
            "fragments : l'hydroxyde était donc compté comme le <b>radical</b> HO, avec un électron célibataire. "
            "Chaque fragment reçoit maintenant sa propre charge. Vérifié sur huit systèmes, ions compris.",
            "<b>Dessiner un halogénure ajoutait un hydrogène</b> : Cl⁻ devenait HCl, I⁻ devenait HI. Les "
            "halogènes gardaient la valence 1 quelle que soit leur charge. Même famille d'erreur que le HO⁻ "
            "signalé pour la 3D.",
            "<b>« xtb : code 1 » suivi d'une pile d'appels.</b> La cause réelle était écrite cinquante lignes "
            "plus haut. Lilian nomme maintenant les arrêts connus — ici <b>« le champ auto-cohérent n'a pas "
            "convergé »</b> — et, dans ce cas précis, <b>reprend tout seul</b> avec une température électronique "
            "plus élevée, remède usuel pour un ion isolé en phase gaz. Mesuré sur le système qui échouait : "
            "arrêt sans cela, convergence avec.",
            "<b>Le scan ne partait pas de la distance choisie.</b> Il commençait par une optimisation "
            "<b>libre</b>, qui déplaçait précisément les deux atomes qu'on voulait contrôler — d'où un scan "
            "lancé à 3,37 Å quand on avait demandé 1,8, et un « affiner autour du maximum » qui repartait "
            "toujours du même endroit. La distance est désormais mesurée <b>avant</b> toute optimisation, et "
            "l'optimisation initiale est <b>contrainte</b> à cette valeur. Vérifié : demandé 3,200 Å, scan "
            "démarré à 3,200 Å.",
            "<b>Le zéro d'énergie du scan était le point le plus bas</b>, si bien qu'un chemin partait à "
            "40 kJ/mol pour finir à 0. L'origine est maintenant le <b>premier point</b> : on lit la barrière "
            "depuis les réactifs, et les produits plus stables passent sous zéro — l'axe descend pour les "
            "accueillir.",
            "<b>L'animation du scan se rejouait à l'envers.</b> Un chemin de réaction a un sens ; le dérouler en "
            "marche arrière montre une réaction qui n'a pas lieu. La lecture marque un temps d'arrêt sur la "
            "dernière image puis <b>repart du début</b>.",
            "<b>La règle de mesure restait figée</b> pendant une animation ou un déplacement d'atome : elle "
            "lisait les coordonnées enregistrées, pas celles affichées. Elle suit maintenant l'image en cours.",
            "<b>La caféine donnait « aucune interaction »</b> après un docking pourtant correct à "
            "−5,3 kcal/mol, avec vingt résidus autour. Explication : tous ses carbones sont voisins d'un azote "
            "ou d'un oxygène et échappent donc au critère « hydrophobe », tandis que la poche, faite de leucines "
            "et de valines, n'offre aucun cycle à empiler. Il manquait la catégorie <b>π–alkyle</b> — un cycle "
            "aromatique posé contre une chaîne aliphatique. Avec elle : 10 interactions au lieu de 0, et les "
            "autres ligands gagnent aussi en lisibilité.",
            "<b>La fenêtre des résultats du docking dépassait encore.</b> Elle occupe maintenant exactement "
            "l'écran disponible, diagramme compris.",
            "<b>La dynamique moléculaire renvoyait la trace Python du programme interne</b> quand un module "
            "manquait. Les causes connues sont traduites : module absent, résidu sans modèle dans le champ de "
            "forces, simulation divergente, plateforme graphique indisponible.",
        ],
        added=[
            "<b>Le diagramme place les acides aminés là où ils sont.</b> Le cercle les répartissait à intervalle "
            "régulier dans leur ordre d'apparition : deux résidus voisins dans la poche pouvaient se retrouver "
            "aux antipodes. La poche est maintenant projetée sur le plan principal du ligand, comme dans les "
            "schémas d'interaction publiés, puis les étiquettes qui se chevauchent sont écartées. Mesuré sur un "
            "vrai complexe, corrélation entre distances réelles et distances à l'écran : <b>−0,12 avec le "
            "cercle, +0,76 avec la projection</b>, et aucun chevauchement à aucune taille de fenêtre.",
            "<b>« Meilleure pose + protéine (.pdb) »</b> : un seul fichier contenant la protéine préparée et la "
            "pose, le ligand en résidu LIG avec ses liaisons en CONECT. Vérifié : OpenMM le lit (258 résidus, "
            "ligand reconnu avec ses 15 liaisons) et PDBFixer l'ouvre — il sert donc tel quel de point de "
            "départ pour une dynamique.",
            "<b>Le choix du moteur se replie une fois le docking terminé</b> et laisse la hauteur à la "
            "protéine ; un bouton « Nouveau docking » le ramène.",
            "<b>Avertissement sur les scans en phase gaz.</b> Sans solvant implicite, rien ne stabilise les "
            "charges qui apparaissent le long d'un chemin de substitution : la barrière est surestimée et xtb "
            "peut préférer un chemin qui évite la séparation de charges, comme un transfert de proton. Le "
            "compte rendu le dit désormais et renvoie vers ALPB.",
        ],
        changed=[
            "<b>Campagne d'essais réelle avant livraison.</b> Docking : 3 cibles × 8 ligands (benzène, "
            "cyclopropane, cyclopentane, éthanol, paracétamol, caféine, aspirine, acétate, imidazole) × "
            "6 modes, Vina et smina, du docking simple au redocking métallique — exécutés pour de bon, pas "
            "simulés. Dynamique moléculaire : minimisation et MD courte avec les trois formes de boîte, deux "
            "champs de forces et deux modèles d'eau.",
        ],
        limits=[
            "La dynamique AVEC ligand n'a pas pu être essayée ici : OpenFF n'existe pas en paquet installable "
            "dans mon environnement de test. La MD protéine seule, elle, a tourné de bout en bout. Si elle "
            "échoue chez toi, le message nomme désormais le module en cause.",
            "1IEP et 3ERT restent non rejoués : les banques PDB sont injoignables depuis mon environnement. "
            "C'est précisément pour cela que le mode hors ligne existe maintenant — avec le fichier .pdb en "
            "local, le docking et le redocking fonctionnent sans réseau, ce qui a été vérifié.",
            "La correction π–alkyle repose sur un critère géométrique simple (centre de cycle à moins de 5 Å "
            "d'un carbone aliphatique). Elle décrit bien le contact, elle n'en mesure pas la force.",
        ],
    ),
    Release(
        "0.11.0", "2026-12-11", "Récepteur Vina réparé, lobes sans trous, RMN dix fois plus rapide, scan animé",
        fixed=[
            "<b>Docking Vina : « inappropriate tag found in rigid receptor » sur 1IEP et 3ERT.</b> Reproduit ici "
            "à l'identique. Quand Meeko refuse une structure, Lilian prépare le récepteur avec Open Babel — et "
            "Open Babel recopie le chemin du fichier d'entrée dans une ligne <code>COMPND</code>. Vina n'accepte "
            "dans un récepteur rigide que des lignes d'atomes et de commentaires <code>REMARK</code> : cette "
            "seule ligne de titre lui fait rejeter le fichier entier. Le récepteur est désormais filtré après "
            "préparation, quel qu'en soit l'auteur, et le journal dit combien de lignes ont été ôtées. Vérifié "
            "en lançant Vina sur un récepteur portant la ligne fautive : refus avant, docking complet après.",
            "<b>Les lobes avaient des trous.</b> Ce n'était ni la finesse ni le lissage : les marching tetrahedra "
            "émettent leurs sommets dans l'ordre où les arêtes du tétraèdre sont coupées, et <b>45 % des "
            "facettes se retrouvaient enroulées à l'envers</b> — mesuré sur une sphère analytique. Le rendu "
            "élimine les faces arrière d'après leur orientation à l'écran : il jetait donc au hasard presque une "
            "facette sur deux, et la surface était criblée. Chaque facette est maintenant retournée pour suivre "
            "la normale physique. Sur la même sphère : <b>8 622 pixels de trou avant, 0 après</b>, pour la même "
            "aire à 0,2 % près.",
            "<b>RMN : « malloc(1600014016) failed in CVHFallocate_JKArray », déjà signalé, toujours là.</b> "
            "La cause n'était pas celle que j'avais avancée. J'ai instrumenté le calcul étape par étape sur le "
            "propan-1-ol : ce n'est pas le solveur de la réponse couplée (le découper ne change rien, 3,30 Go "
            "dans les deux cas), c'est la <b>grille d'intégration DFT</b>. En passant de la grille 3 à la "
            "grille 2, le pic tombe de 3,30 à 2,67 Go et le champ auto-cohérent de 24,4 à 8,4 s, pour un écran "
            "isotrope <b>identique au millième de ppm</b>. Et le niveau par défaut était bien trop lourd : voir "
            "plus bas. Résultat de bout en bout sur le propan-1-ol, TMS compris : <b>24 s et 2,29 Go</b>, là où "
            "la version précédente demandait plusieurs minutes par conformère avant d'échouer.",
            "<b>La RMN était « ultra lente » parce que le niveau par défaut était le plus coûteux de la liste.</b> "
            "J'ai mesuré quatre niveaux sur le propan-1-ol, écrans référencés au TMS calculé au même niveau, "
            "contre les déplacements expérimentaux : B3LYP/def2-SVP, ¹³C à 3,3 ppm près, ¹H à 0,24 ppm, 48 s ; "
            "B3LYP/6-31G(d,p), 3,5 et 0,20, 35 s ; PBE0/pcSseg-1, 6,1 et 0,26, 46 s ; B3LYP/def2-TZVP, "
            "<b>6,4 et 0,17, 419 s</b>. La grosse base est neuf fois plus lente <b>et moins juste en ¹³C</b> — "
            "sans facteur d'échelle empirique, elle dépasse systématiquement les déplacements carbone. Le défaut "
            "passe donc à <b>B3LYP-D3BJ/def2-SVP</b>, et le nombre de conformères de 10 à 5. Les grands niveaux "
            "restent dans la liste pour qui veut comparer.",
            "<b>Criblage : déplacer une brique emportait encore celle du dessus.</b> Le critère « à sa droite » "
            "ne regardait que l'abscisse, donc une brique posée plus haut mais décalée de quelques pixels vers "
            "la droite partait avec. Deux règles maintenant : ce qui est relié <b>en aval par un fil</b> suit "
            "toujours ; sans fil, il faut être à droite <b>et sur la même ligne</b>. Une brique au-dessus ou en "
            "dessous ne suit plus jamais.",
            "<b>Diagramme d'interactions : des acides aminés apparaissaient de nulle part.</b> L'anneau était "
            "construit à partir des seules interactions affichées : décocher « liaison hydrogène » changeait le "
            "nombre de places et décalait tout le monde d'un cran. Les places sont désormais calculées une fois "
            "sur l'ensemble des résidus ; cocher ou décocher n'enlève que des traits.",
            "<b>La bande orange du spectre IR restait affichée hors animation</b> et se retrouvait dans le PNG "
            "enregistré. Elle marque maintenant le mode <b>en cours d'animation</b>, et jamais l'image exportée.",
            "<b>Impossible de dessiner HO⁻</b> : l'hydrogène effacé était aussitôt remis, puisqu'un oxygène "
            "neutre en réclame deux. Une case « Compléter les H automatiquement » permet de la désactiver et de "
            "garder exactement les atomes posés — HO⁻, radicaux, intermédiaires de réaction.",
            "<b>« OpenMM introuvable » alors que le paquet est installé.</b> La vérification regardait si le "
            "dossier existait, ce qui ne dit rien de sa capacité à se charger. Lilian <b>importe vraiment</b> "
            "les modules dans l'environnement des moteurs avant de lancer une MD, et affiche l'erreur exacte.",
            "<b>Tableau des poses illisible</b> : les en-têtes étaient rognés au milieu (« ase (sans terme »). "
            "Intitulés courts, libellé complet en infobulle, colonnes ajustées à leur contenu.",
            "<b>La fenêtre des résultats du docking dépassait de l'écran</b> : elle s'ouvre maintenant comme "
            "celle du criblage, à 92 % de l'écran disponible, sans jamais le déborder.",
        ],
        added=[
            "<b>Lecture du scan comme une vidéo.</b> La molécule, la barre et le point sur la courbe d'énergie "
            "avancent ensemble — avant, seule la 3D bougeait. Les images intermédiaires sont <b>réparties selon "
            "ce qui se passe</b> : trois entre deux images calculées sur un plateau, jusqu'à quinze dans la "
            "chute d'énergie, là où deux géométries voisines sont très éloignées.",
            "<b>« Affiner autour du maximum ».</b> Repart de l'image qui précède le sommet et refait 50 images "
            "jusqu'à celle qui le suit : le maximum passe de la résolution du scan (±0,05 Å avec 30 images) au "
            "millième d'ångström.",
            "<b>Liaisons recalculées pendant l'animation d'un scan</b> : une liaison qu'on étire disparaît quand "
            "elle n'en est plus une, et la nouvelle apparaît quand elle se forme. Hors animation de scan, le "
            "dessin des liaisons est inchangé.",
            "<b>Forme de la boîte de solvatation en MD</b> : dodécaèdre rhombique par défaut, octaèdre tronqué "
            "ou cube au choix. Le dodécaèdre entoure le soluté de la même épaisseur d'eau avec environ 29 % de "
            "volume en moins, donc autant de molécules en moins à intégrer à chaque pas.",
            "<b>Les panneaux se remettent à neuf quand on les referme.</b> Le résultat reste dans l'onglet "
            "« Résultats » de la session ; rouvrir Dock, RMN, MD ou Calcul donne une page blanche prête pour un "
            "nouveau calcul. Un panneau refermé pendant un calcul n'interrompt rien et n'est pas vidé.",
            "<b>Le diagramme nomme le groupe chimique visé.</b> Une liaison hydrogène vers MET318 affiche "
            "« SD · –S–CH₃ (thioéther) » : on voit avec quoi, pas seulement avec qui. Table des groupes pour "
            "les chaînes latérales usuelles et le squelette.",
            "<b>Hydrogènes du ligand dessinés dans le diagramme</b>, et poche élargie : les résidus seulement "
            "proches sont pris à 6 Å au lieu de 4,5 Å.",
        ],
        changed=[
            "<b>Vue cartoon du docking : trois fois et demie plus rapide et moins criarde.</b> Le ruban était "
            "recalculé — spline comprise — à chaque image, puis dessiné segment par segment avec un stylo neuf "
            "à chaque fois. Il est préparé une fois à l'ouverture, la densité de la spline s'adapte à la taille "
            "de la protéine, et chaque palier de couleur est tracé d'un trait. Mesuré sur une structure de 259 "
            "résidus : <b>23,1 ms par image avant, 6,0 ms après</b>. L'arc-en-ciel va du bleu (N-terminal) au "
            "rouge (C-terminal) comme les rendus de la PDB, mais en teintes posées ; le <b>ligand</b> passe "
            "au premier plan avec un halo, c'est lui qu'on vient regarder.",
            "<b>Reprise après échec d'allocation, en deux temps mesurés.</b> D'abord une grille d'intégration "
            "plus lâche (pic de 2,67 à 1,77 Go, écran inchangé au millième de ppm), puis seulement, si cela ne "
            "suffit pas, moins de mémoire annoncée (le pic descend encore mais les écrans passent de 27 à 90 s). "
            "L'ancienne reprise divisait aussi le nombre de fils : mesuré, cela ne change pas le pic — 3,30 Go "
            "avec un fil comme avec deux — et double le temps de calcul. C'est retiré.",
            "<b>Étiquette de distance dans la couleur du trait</b> sur le diagramme : une liaison hydrogène "
            "tracée en bleu et étiquetée dans un bleu plus sombre se lisait comme deux codes de couleur.",
        ],
        limits=[
            "1IEP et 3ERT n'ont pas pu être rejoués ici : la banque PDB est injoignable depuis mon "
            "environnement. La ligne fautive a été reproduite telle quelle et le filtrage vérifié sur Vina, "
            "mais c'est le prochain essai sur ces structures qui tranchera.",
            "Les écarts de la RMN (3,3 ppm en ¹³C) sont ceux d'un calcul sans facteur d'échelle ni "
            "solvatation explicite. Pour mieux, il faut un jeu de molécules de référence et une régression — "
            "c'est faisable, ce n'est pas fait.",
            "La forme de la boîte en MD demande OpenMM 7.7 ou plus récent ; en deçà, la boîte reste cubique et "
            "le journal le dit.",
        ],
    ),
    Release(
        "0.10.0", "2026-12-11", "Mode clair et mode sombre, ligand du docking réparé, panneau RMN, lobes lissés",
        fixed=[
            "<b>Docking : « Meeko n'a pas pu préparer le ligand » pour du cyclopentane, puis de l'éthanol.</b> La "
            "molécule n'était pas en cause : préparer un cycle saturé ne pose aucune difficulté chimique, et les "
            "deux passent sans broncher ici. Le problème était l'<b>invocation</b> — un seul appel en "
            "sous-processus, dont le nom de module a changé plusieurs fois selon les versions de Meeko, et un "
            "sous-processus qui ne démarre pas ressemble exactement à un échec de préparation. Lilian essaie "
            "maintenant, dans l'ordre : l'<b>interface Python de Meeko dans son propre processus</b> (plus rien à "
            "deviner sur les chemins), puis les lignes de commande connues, puis <b>Open Babel</b>. Chaque échec "
            "est écrit au journal avec son message exact. Vérifié en lançant un docking complet de cyclopentane "
            "sur une structure cristallographique réelle : 3 poses, −3,83 kcal/mol, 11 contacts hydrophobes.",
            "<b>Un ligand encore plat</b> (dessiné en 2D, jamais passé en 3D) partait tel quel au moteur : docker "
            "un cycle aplati n'a aucun sens. La géométrie 3D est construite avant le calcul, et c'est dit dans le "
            "journal.",
            "<b>Les boutons des palettes 2D et 3D étaient illisibles</b> en mode sombre : la feuille de style de "
            "l'application leur donnait un fond sombre tandis que la palette gardait un texte sombre. Les palettes "
            "posées sur le dessin restent désormais <b>claires dans les deux modes</b>, avec fond ET couleur de "
            "texte déclarés pour chaque contrôle — plus rien ne passe au travers.",
            "<b>La configuration du panneau quantique apparaissait comme des rectangles blancs vides</b> : fond "
            "clair écrit en dur, texte clair venant du thème. Les couleurs sont laissées au thème.",
            "<b>Cases à cocher et croix de fermeture invisibles en mode sombre</b> : les cases ont une bordure "
            "claire et un fond plus clair, les croix des panneaux une pastille claire sous l'icône.",
            "<b>Les lobes s'affichaient encore d'eux-mêmes après un calcul.</b> La cause restante : remplir la "
            "liste des orbitales sélectionne l'orbitale occupée la plus haute, et cette sélection déclenchait le "
            "tracé. Changer d'orbitale ne redessine maintenant que si des lobes sont <b>déjà</b> affichés.",
            "<b>Les trois finesses de surface donnaient la même chose</b> : un nombre de points visé l'emportait "
            "toujours sur le pas demandé. C'est le pas qui décide, le plafond de points ne servant qu'à borner le "
            "temps de calcul. « rapide » 2 300 triangles, « normale » 6 700, « fine » 13 700 sur la même molécule.",
            "<b>Criblage : déplacer une brique emmenait celle posée juste au-dessus.</b> Le critère « à sa droite » "
            "acceptait l'égalité d'abscisse, donc deux briques d'une même colonne partaient ensemble. Il faut "
            "maintenant une abscisse strictement plus grande, à un demi-quadrillage près.",
            "<b>RMN quantique : plusieurs minutes sans rien afficher, puis « malloc(1600014016) failed in "
            "CVHFallocate_JKArray ».</b> Deux causes distinctes, les deux corrigées. D'abord, l'option "
            "« optimiser chaque conformère » était <b>active par défaut</b> : chaque conformère subissait une "
            "optimisation de géométrie complète au niveau de la RMN avant le moindre écran — mesuré ici, plus de "
            "quatre minutes sur du cyclopentane en HF/def2-SVP sans sortir de la première étape, barre à 0 %. "
            "Elle est désactivée par défaut, et les étapes du moteur sont relayées dans la barre d'avancement "
            "(conformère, étape d'optimisation, champ auto-cohérent, écrans GIAO, TMS). Ensuite, PySCF dimensionne "
            "ses tampons d'intégrales sur la mémoire qu'on lui annonce : la valeur par défaut passe de 4 à 2 Go, "
            "et si l'allocation échoue malgré tout, le calcul <b>reprend automatiquement</b> avec moitié moins de "
            "mémoire et de fils plutôt que de tout perdre. Validé de bout en bout : cyclopentane, ¹³C à "
            "<b>26,7 ppm</b> (expérience 25,8) et ¹H à <b>1,92 ppm</b> (expérience 1,51), en 371 s TMS compris.",
        ],
        added=[
            "<b>Mode clair et mode sombre</b>, dans Réglages → Apparence, mémorisés d'une session à l'autre. Le "
            "mode clair rend exactement l'apparence d'avant l'étape 17 ; le mode sombre reprend les couleurs de la "
            "version Android. Le fond des vues suit le mode, sauf si une couleur a été choisie à la main.",
            "<b>Panneau RMN quantique à droite</b>, dans la même disposition que le panneau de calcul : "
            "configuration en haut, <b>barre d'avancement</b> qui nomme l'étape en cours, résultats au milieu, "
            "journal en bas. Les résultats donnent le <b>tableau des déplacements avec le numéro d'atome</b> "
            "(bouton « Copier le tableau », collable dans un tableur, et export CSV), le <b>spectre en bâtons</b> "
            "séparé ¹³C et ¹H aux échelles usuelles, et un onglet « Méthode et limites » qui reprend le niveau, le "
            "milieu, les poids de Boltzmann et les réserves du calcul.",
            "<b>Calibration des protons échangeables.</b> La correction empirique des O–H, N–H et S–H est "
            "<b>désactivée par défaut et part de zéro</b> : il n'existe pas de valeur universelle, puisque le "
            "déplacement d'un proton échangeable dépend du solvant, de la concentration et de la température — "
            "pour un alcool dans le chloroforme deutéré, l'expérience couvre couramment 1 à 5 ppm selon la "
            "dilution. Inventer une constante aurait été arbitraire. À la place, le panneau propose de la "
            "<b>déterminer</b> : on donne le δ mesuré d'un proton échangeable de sa molécule, dans ses conditions, "
            "et Lilian retient l'écart avec la valeur calculée.",
            "<b>Scan relaxé dans le menu DFT</b>, à côté du calcul et de la RMN quantique, au lieu d'être caché "
            "dans « Extras ».",
        ],
        changed=[
            "<b>Surfaces rastérisées au double de la résolution puis réduites.</b> L'ombrage était déjà continu, "
            "mais les bords des triangles et la silhouette tombaient sur des pixels entiers et se voyaient comme "
            "des marches. Avec le suréchantillonnage et un léger lissage du champ avant extraction — qui déplace "
            "la surface de moins de 0,01 Å, vérifié sur une sphère analytique — l'écart entre pixels voisins à "
            "l'intérieur d'un lobe est désormais <b>nul en médiane</b>. Le coût reste borné : environ 160 ms par "
            "image, quelle que soit la taille de la fenêtre.",
        ],
        limits=[
            "Le docking de cyclopentane est validé sous Linux de bout en bout, mais je n'ai pas pu rejouer 1IEP : "
            "RCSB est injoignable depuis mon environnement. Si le ligand coince encore, le journal nomme "
            "maintenant chaque tentative et son message.",
            "La RMN quantique reste lente par nature : les écrans GIAO d'un cycle en HF/def2-SVP demandent "
            "plusieurs minutes, la référence TMS autant la première fois (elle est ensuite mise en cache). "
            "L'avancement le dit, il n'y a rien à accélérer sans changer de niveau de calcul.",
            "Le rendu des surfaces est logiciel. Une carte graphique ferait cela en continu ; ici le temps est "
            "borné mais la rotation d'une grosse surface reste saccadée.",
        ],
    ),
    Release(
        "0.9.0", "2026-12-10", "Design de la version Android, orbitales lissées, scan refait, gestion de fichier",
        fixed=[
            "<b>« 1 ou 2 fréquences imaginaires systématiquement, et suivre le mode n'y change rien ».</b> Lilian "
            "comptait comme imaginaire toute fréquence inférieure à −5 cm⁻¹. Or une fréquence de quelques cm⁻¹ n'a "
            "pas de signe significatif : c'est du bruit numérique sur une coordonnée plate. En lançant xtb pour de "
            "vrai, le cyclopentane donne <b>−14,3 cm⁻¹</b> — sa pseudo-rotation, un mouvement presque libre — et "
            "l'eau n'en donne aucune. Deux seuils sont désormais distingués : en dessous de <b>−50 cm⁻¹</b> c'est "
            "une <b>vraie fréquence imaginaire</b> (point selle, structure fausse) ; entre −50 et −5 cm⁻¹ c'est un "
            "<b>mode mou</b>, affiché comme tel, sans alarme, avec l'explication — et le bouton « suivre le mode "
            "imaginaire » reste désactivé, puisque se déplacer le long d'un tel mode ramène à une structure "
            "équivalente. C'est pour cela qu'il ne changeait rien.",
            "<b>« ERREUR : xtb : code 1 » en optimisant les molécules de l'air.</b> Reproduit à l'identique : le "
            "mélange sans gaz nobles compte <b>199 électrons</b>, un nombre impair, et la multiplicité proposée "
            "était 1, qui suppose zéro électron célibataire. xtb s'arrêtait sur une erreur fatale dont la trace ne "
            "montrait que des adresses mémoire. La multiplicité est maintenant calculée <b>fragment par "
            "fragment</b> — O₂ est un triplet, NO₂ un radical, d'où une multiplicité 4 pour ce mélange — et un "
            "contrôle de parité s'interpose <b>avant</b> le lancement : il explique le problème et propose la "
            "bonne valeur au lieu de laisser le moteur planter.",
            "<b>Des orbitales restaient seules dans le vide</b> après avoir effacé la molécule qui les avait "
            "produites : les surfaces sont retirées dès que la molécule change ou que son nombre d'atomes varie.",
            "<b>Image du spectre IR illisible</b> (« police 50, on ne voit que le bas des lettres »). Les tailles "
            "étaient en points ; Qt les convertit avec la résolution de l'image, donc 9 pt devenaient 75 px dans "
            "une image à 600 dpi, puis cinq fois plus avec l'agrandissement. Tout est passé en pixels — vérifié "
            "par un test qui mesure la hauteur du texte dans le fichier produit. Même correction pour les courbes "
            "de MD et le diagramme d'interactions.",
            "<b>Docking : Meeko refusait certains récepteurs</b> (« Meeko n'a pas pu préparer le récepteur », vu "
            "sur 1IEP) et tout s'arrêtait là. Open Babel, déjà livré, prend le relais et écrit le récepteur rigide "
            "en PDBQT ; c'est signalé dans le résultat. Et quand PDBFixer échoue, le journal dit désormais "
            "<b>pourquoi</b> : chemin du Python utilisé, contenu de LILIAN_DLLS, dossiers présents ou absents, et "
            "le message exact de l'import d'OpenMM et de PDBFixer.",
            "<b>Affichage 3D du récepteur : « des traits de partout ».</b> Tout ce qui se trouvait dans une sphère "
            "de 14 Å était dessiné et relié par distance — 455 atomes sur une kinase réelle. Seuls les <b>résidus "
            "entiers à moins de 4,5 Å du ligand</b> sont désormais affichés : 92 atomes sur le même cas, et les "
            "résidus sont nommés.",
        ],
        changed=[
            "<b>Le logiciel reprend le design de la version Android de Lilian.</b> Les couleurs ne sont pas "
            "inventées : elles ont été relevées dans l'application mobile (fond #111418 et #1B2229, bleu d'action "
            "#3A6FD8, cyan de sélection #00B0FF, vert #2ECC71, orange #FF9800, rouge #FF8A80), rassemblées dans "
            "<code>lilian/ui/theme.py</code> et appliquées à toute l'interface. Les couleurs des lobes (#4A86F5 / "
            "#F05050) et des lobes de Fukui (#39B54A / #FF9800) sont exactement celles du mobile.",
            "<b>Orbitales : même méthode de rendu que sur mobile.</b> La version Android peint les surfaces avec "
            "une <b>couleur par sommet interpolée dans le triangle</b> ; QPainter ne sait remplir un triangle que "
            "d'une couleur unie, d'où l'aspect « polygones ». Les surfaces sont donc rastérisées par Lilian "
            "(<code>lilian/ui/raster.py</code>) avec un <b>tampon de profondeur par pixel</b> et le même éclairage "
            "que le mobile — lumière (−0,35 ; 0,45 ; 0,82), intensité 0,38 + 0,62·max(0, n·L). Sur un rendu réel "
            "d'orbitale : <b>plus de 7 000 nuances</b> et un écart médian de 1/255 entre pixels voisins, contre "
            "une trentaine de teintes plates auparavant. Le coût est borné quelle que soit la taille de la "
            "fenêtre : au-delà d'un budget de pixels, la surface est calculée plus petite puis agrandie.",
            "<b>Les lobes ne s'affichent plus d'eux-mêmes</b> après un calcul : ils sont disponibles, c'est tout. "
            "Ils masquaient la molécule sans qu'on l'ait demandé.",
            "<b>Scan relaxé refait.</b> L'option est dans « Extras » et enchaîne sur une <b>désignation explicite "
            "des deux atomes</b>, cerclés de bleu dans la vue 3D, avec la <b>distance actuelle</b> affichée en "
            "direct ; le bouton de lancement ne s'active qu'ensuite. Par défaut <b>30 images</b> et 500 itérations "
            "de géométrie. La courbe est en <b>kJ/mol</b>, avec une graduation tous les <b>50 kJ/mol</b> et tous "
            "les <b>0,5 Å</b>, et l'axe des distances va de la valeur <b>initiale à gauche</b> à la valeur "
            "<b>finale à droite</b> — dans le sens du scan, et non trié par valeur croissante. L'animation "
            "interpole des structures intermédiaires : sur un chemin à 12 images, le plus grand saut passe de "
            "0,150 à 0,037 Å. Le bouton devient « Arrêter l'animation » pendant la lecture.",
            "<b>Choix du moteur de docking en deux colonnes</b> — Vina à gauche, smina à droite — au lieu d'une "
            "liste déroulante de huit lignes : les deux moteurs, ce qui les distingue et les quatre façons de "
            "docker sont visibles d'un coup.",
            "<b>Poses et interactions sur un seul écran</b>, séparés par une poignée : cliquer une pose met à jour "
            "le diagramme et la vue 3D. Avant, il fallait ouvrir, regarder, fermer, rouvrir l'autre onglet. Le "
            "tableau ne coupe plus son texte.",
            "<b>Diagramme d'interactions : les résidus seulement voisins apparaissent en pâle</b> (8 de plus sur "
            "un cas réel) — un diagramme qui ne montre que trois résidus donne l'impression d'une poche vide.",
            "La légende de couleurs ne parle du <b>bleu du ligand co-cristallisé que pour un redocking</b>, seul "
            "cas où il existe.",
            "<b>Criblage</b> : le bloc d'entrée CSV n'a plus d'encoche à gauche, puisque rien ne le précède. "
            "Chaque brique porte un <b>nom court</b> et une <b>micro-description</b> de son utilité (« tri : règle "
            "de cinq », « affinité pour le récepteur »), qui ne changent jamais quand on règle la brique. "
            "L'éditeur de brique a des boutons <b>« tout / rien »</b> par colonne, et le bloc « motif SMARTS » "
            "propose <b>15 motifs prêts à l'emploi</b>, chacun vérifié par un test sur une molécule témoin.",
        ],
        added=[
            "<b>Gestion de fichier.</b> Le logiciel s'ouvre sur un <b>brouillon vide</b> et non sur le dessin de "
            "la dernière fois ; aucun fichier n'est créé avant qu'on enregistre. « Enregistrer le projet » "
            "(Ctrl+S) et « Enregistrer sous » (Ctrl+Shift+S) écrivent un <b>.lilian</b> qui contient tout : "
            "sessions, molécules, résultats, codes de reproductibilité, chemins des dossiers de calcul. Le titre "
            "de la fenêtre porte un point quand il reste du travail non enregistré, et <b>à la fermeture</b> une "
            "question propose : <b>Entrée</b> enregistrer et quitter, <b>Suppr</b> quitter sans enregistrer, "
            "<b>Échap</b> annuler.",
            "<b>Vue de la cible en ruban</b>, sous le journal du panneau Dock : squelette lissé coloré du début à "
            "la fin de chaîne, épaisseur selon la structure locale, ligand en bâtons, métaux en sphères. Elle se "
            "tourne à la souris. La structure secondaire est estimée par la géométrie du squelette (distances "
            "Cα→Cα+3 et Cα→Cα+4) : <b>80 % d'accord résidu par résidu</b> avec les enregistrements HELIX/SHEET "
            "d'une structure réelle (5DPV), 47 % d'hélice estimé contre 49 % réels. Ce n'est pas DSSP et c'est "
            "annoncé comme une estimation.",
            "<b>Tableau des poses en CSV</b> et <b>matrice des RMSD entre poses</b> (atomes lourds), qui dit si le "
            "moteur a trouvé un seul mode de liaison ou plusieurs. Les boutons « Dossier » et « Image PNG », sans "
            "usage, ont été retirés.",
        ],
        removed=[
            "Les boutons « Dossier » et « Image PNG » des résultats de docking : la vue 3D s'enregistre depuis "
            "l'éditeur et le dossier de calcul n'avait pas d'utilité à cet endroit.",
        ],
        limits=[
            "La correction du docking a été validée sous Linux sur des structures cristallographiques réelles "
            "(5DPV avec Vina et smina, poses et interactions). Le repli Open Babel pour le récepteur est vérifié "
            "sur la même structure, mais le cas précis de 1IEP qui échouait chez toi n'a pas pu être rejoué : "
            "RCSB est injoignable depuis mon environnement.",
            "La vue en ruban estime la structure secondaire par géométrie : elle sur-estime les brins d'environ "
            "sept points de pourcentage sur le cas mesuré.",
            "Le rendu des surfaces est logiciel : il reste plus lent qu'un rendu par carte graphique. Le coût est "
            "borné (environ un dixième de seconde par image, quelle que soit la taille de la fenêtre).",
        ],
    ),
    Release(
        "0.8.0", "2026-12-10", "Docking réparé et validé, orbitales lisses, interfaces resserrées, criblage refait",
        fixed=[
            "<b>Le docking ne fonctionnait pas du tout</b> : « DLL load failed while importing openmm — le module "
            "spécifié est introuvable ». Trois défauts se cumulaient, les trois sont corrigés et le docking a été "
            "<b>exécuté pour de vrai de bout en bout</b> sur une structure cristallographique réelle (kinase 5DPV, "
            "ligand SKE), avec AutoDock Vina puis smina, poses et interactions à l'arrivée."
            "<ul><li><b>DLL introuvables.</b> Depuis Python 3.8, Windows n'utilise plus le PATH pour résoudre les "
            "DLL des modules compilés : il faut déclarer chaque dossier avec <code>os.add_dll_directory</code>. Les "
            "scripts de MD et de PySCF le faisaient, <b>celui du docking ne le faisait pas</b> — d'où l'échec "
            "d'import d'OpenMM, que PDBFixer charge. Le préambule est désormais commun aux trois "
            "(<code>lilian/engines/preamble.py</code>), avec la sortie en UTF-8 par la même occasion.</li>"
            "<li><b>Chemins relatifs.</b> Meeko, Vina et smina sont lancés avec le dossier de la cible comme "
            "répertoire courant ; on leur passait des chemins relatifs au dossier du calcul, qui s'y résolvaient une "
            "deuxième fois : « Meeko n'a pas pu préparer le récepteur » alors que le fichier existait.</li>"
            "<li><b>Export des poses impossible.</b> <code>PDBQTMolecule.from_file(is_dock=True)</code> n'existe plus "
            "dans Meeko 0.8 : sans fichier SDF, aucune pose en 3D et aucune analyse d'interactions. Lilian essaie "
            "maintenant plusieurs interfaces de Meeko, puis Open Babel, et rétablit les ordres de liaison depuis le "
            "ligand d'origine.</li></ul>",
            "<b>Les métaux étaient silencieusement retirés du récepteur</b> en mode métalloprotéine quand aucune case "
            "n'était cochée : la boîte était bien centrée sur le métal… absent de la structure envoyée au moteur. "
            "Les métaux sont gardés par défaut, et le mode métalloprotéine force leur conservation.",
            "<b>Liaisons hydrogène comptées deux fois.</b> Tout atome d'oxygène était considéré comme donneur, y "
            "compris un C=O de squelette : chaque vraie liaison hydrogène apparaissait en double, dont une marquée "
            "« angle non vérifié ». Sur une structure protonée, un atome lourd sans hydrogène n'est plus un donneur.",
            "<b>PDBFixer n'arrête plus le docking</b> : s'il est indisponible, Open Babel protone la structure et le "
            "calcul continue, avec un avertissement affiché dans les résultats (atomes lourds manquants non "
            "reconstruits).",
            "Ajouter du <b>dihydrogène</b> au dessin levait une exception : H₂ n'a aucun atome lourd.",
        ],
        changed=[
            "<b>Orbitales : surface lisse et rapide.</b> La surface était construite cellule par cellule en Python "
            "(des secondes d'attente, rotation saccadée) et chaque facette recevait sa propre teinte, d'où l'aspect "
            "« petits carrés ». Tout est vectorisé (environ 80 passes numpy au lieu d'une boucle sur la grille : "
            "<b>0,02 s</b> au lieu de plusieurs secondes), les <b>normales viennent du gradient de la fonction "
            "d'onde</b> et non des facettes, l'éclairage a 32 niveaux avec reflet spéculaire, et les faces arrière "
            "sont peintes avant les faces avant. Trois finesses au choix (rapide / normale / fine pour une figure), "
            "avec plafond du nombre de points pour qu'une grosse molécule ne fasse pas ramer. Vérifié sur une sphère "
            "analytique : aire à 0,14 % de 4πr², sommets à 0,0008 Å du rayon, normales exactement radiales.",
            "<b>Les orbitales sont disponibles après n'importe quel calcul</b>, et non plus seulement après un calcul "
            "dédié : toute tâche PySCF écrit le fichier molden (y compris les fréquences et la dernière image d'un "
            "scan), et tout calcul xtb hors GFN-FF enchaîne un point simple <code>--molden</code> à la géométrie "
            "finale.",
            "<b>Panneau Dock resserré</b> : l'essentiel visible (cible, exhaustiveness, boîte, poses, graine), le "
            "reste dans « Options… », journal réduit en bas, et une bande <b>Résultats</b> avec des boutons — poses, "
            "interactions, vue 3D, image, dossier — qui s'activent quand le calcul est fini. Le tableau des poses et "
            "l'onglet des interactions ont leur propre fenêtre.",
            "<b>Panneau MD resserré</b> de la même façon (options et résultats dans leurs fenêtres).",
            "<b>Panneau Calcul réorganisé</b> : configuration en grand en haut, résultats au milieu, <b>journal en "
            "bas</b> ; les trois zones sont dans un séparateur réglable et la configuration se resserre d'elle-même "
            "à l'arrivée du premier résultat.",
            "<b>Criblage entièrement refait.</b> Le canevas occupe maintenant <b>plus de 75 % de la fenêtre</b> "
            "(mesuré par un test). Les réglages ne sont plus dans un panneau latéral : <b>chaque brique porte ses "
            "paramètres, ses grandeurs calculées et ses bornes min/max</b>, pour qu'une capture d'écran suffise à "
            "décrire la stratégie dans une figure ; le double-clic ouvre les réglages. Les briques ne sont <b>plus "
            "liées par défaut</b> : on tire les fils à la main depuis le tenon, ou un bouton relie les blocs "
            "proches, et l'ordre d'exécution suit les liaisons (à défaut, la position horizontale) ; les boucles "
            "sont refusées. À gauche, les <b>cinq catégories de difficulté</b> ouvrent leur catalogue en bas au "
            "centre, en bande flottante au-dessus du canevas. À droite, le lancement et les sorties. En haut : code "
            "de reproductibilité, <b>image PNG 600 dpi</b> du canevas, liaison automatique, <b>Ctrl+Z</b> (y compris "
            "pour une suppression de brique) et « canevas seul » (F11).",
            "<b>Sens du zoom inversé</b> dans le canevas de criblage : vers le haut on zoome, vers le bas on "
            "dézoome, avec une case pour revenir à l'autre sens si le matériel rapporte le signe opposé.",
            "Le dépôt d'une brique n'ouvre plus de fenêtre de réglages : elle interrompait l'enchaînement.",
        ],
        added=[
            "<b>Bouton « CAT »</b> dans la barre des cycles de l'éditeur 2D : pose la molécule demandée "
            "(C₃₆H₄₆O, 83 atomes avec les hydrogènes) à côté du dessin existant.",
            "<b>Bouton « AIR »</b> : les 17 espèces qu'on trouve dans l'air, avec leur proportion dans l'air sec et "
            "la mention « variable » pour celles qui en dépendent (eau, ozone, NO₂, SO₂, NH₃). Bouton <b>« Ajouter "
            "tout »</b> : toutes les molécules sont posées en un exemplaire, rangées en grille à côté du dessin, "
            "sans recouvrement (vérifié par un test de distance entre fragments).",
            "<b>CSV par étape</b> dans le criblage : à chaque bloc, un fichier des molécules écartées avec l'<b>ID</b>, "
            "le SMILES, la <b>raison du retrait</b> et les valeurs calculées à cette étape. Les sorties sont "
            "accessibles par quatre boutons : CSV final, CSV intermédiaires, CSV entier, bilan par bloc — plus la "
            "console.",
            "Bouton <b>Dossier</b> dans les résultats de docking : ouvre le répertoire de calcul (récepteur préparé, "
            "poses, journaux des moteurs).",
        ],
        removed=[
            "<b>Prédiction RMN empirique par table (NMRShiftDB2) et son bouton dans l'éditeur 2D</b>, à la demande "
            "de l'utilisateur. Sont supprimés : <code>lilian/nmr/predictor.py</code>, <code>hose.py</code>, "
            "<code>build_table.py</code>, la fenêtre de construction de table, l'entrée de menu, le téléchargement "
            "de 150 Mo à la compilation et les étapes correspondantes du workflow GitHub. La RMN de Lilian est "
            "désormais uniquement quantique (GIAO, PySCF). L'affichage des spectres est conservé.",
        ],
        limits=[
            "Le docking a été validé sur des structures réelles mais <b>sous Linux</b> (mon environnement d'essai) : "
            "les trois corrections visent précisément Windows, et c'est ta compilation qui le confirmera.",
            "Aucune structure métalloprotéine réelle n'était disponible hors ligne : le trajet « site métallique » a "
            "été exercé en insérant un Zn²⁺ dans la poche d'une structure réelle. Le terme de coordination lui-même "
            "avait été mesuré contre smina à l'étape 12.",
            "La MD du ligand par OpenFF Interchange reste non exercée sous Windows.",
        ],
    ),
    Release(
        "0.7.3", "2026-12-10", "La compilation ne meurt plus sur un caractère d'affichage",
        fixed=[
            "<b>Compilation interrompue par <code>UnicodeEncodeError</code> alors que tous les moteurs étaient "
            "corrects.</b> Sur un runner GitHub, Windows donne à la sortie standard la page de code <b>cp1252</b>. "
            "xtb, lui, écrit des caractères semi-graphiques et des symboles (encadrés, puces, Å, µ, Δ) qui n'y "
            "existent pas : le simple fait de <i>réafficher</i> sa sortie levait une exception, et une compilation "
            "d'environ une heure échouait à la toute dernière vérification — Vina, PySCF, OpenMM, Meeko, MDTraj, "
            "OpenFF et PDBFixer venaient pourtant tous d'être installés et importés avec succès. Les scripts de "
            "compilation forcent maintenant l'UTF-8 sur leur sortie, et leur fonction d'affichage remplace en "
            "dernier recours les caractères impossibles au lieu d'abandonner. Un test de non-régression écrit dans "
            "le pire des cas (cp1252 strict) accompagne le correctif.",
        ],
        limits=[
            "Le correctif se trouve dans <code>tools/build_engines.py</code>, qui sert aussi de clé au cache des "
            "moteurs : la première compilation après cette version reconstruit l'environnement entièrement "
            "(comptez 40 à 90 minutes), les suivantes repartent du cache.",
        ],
    ),
    Release(
        "0.7.2", "2026-12-10", "Construction des moteurs réparée, RMN réparée, diagnostic intégré",
        fixed=[
            "<b>La RMN quantique ne démarrait pas</b> : la fenêtre d'options plantait à sa construction "
            "(<code>QFormLayout.itemAt()</code> renvoyait <code>None</code>, parce qu'une ligne ajoutée avec "
            "<code>addRow(widget)</code> ne compte qu'un élément et non deux). L'exception remontait dans la boucle "
            "Qt : le bouton ne faisait rien et aucun message n'apparaissait.",
            "<b>Construction des moteurs</b> : les paquets conda étaient installés UN PAR UN dans un environnement "
            "où pip avait déjà posé numpy et scipy. Le solveur ne voit pas les paquets pip, réinstalle par-dessus, et "
            "les résolutions suivantes échouent — d'où Vina, smina, Meeko, PDBFixer, OpenMM, OpenFF et MDTraj tous "
            "absents. Désormais : <b>une seule résolution conda</b> pour tout, et pip seulement ensuite. Le jeu de "
            "paquets a été validé pour Windows (207 paquets, 658 Mo) avant d'être écrit dans le script.",
            "<b>Faux négatifs à la vérification</b> : les imports de contrôle étaient lancés sans les variables "
            "d'environnement du moteur, donc tout paquet compilé était déclaré absent sous Windows même quand il "
            "était installé.",
            "<b>Faux positif</b> : Open Babel était annoncé présent dès que le dossier <code>Library/bin</code> "
            "existait. On cherche maintenant réellement l'exécutable.",
            "Le rapport <code>BUILD_REPORT.txt</code> est écrit <b>dans tous les cas</b>, même si la construction "
            "s'interrompt sur une exception.",
        ],
        added=[
            "<b>Diagnostic complet</b> dans « Moteurs de calcul » : où Lilian cherche ses moteurs, ce qu'il trouve "
            "réellement dans le dossier, le contenu de <code>site-packages</code>, et le rapport de compilation. "
            "Il s'affiche tout seul dès qu'un composant manque, et un bouton copie le tout.",
            "<b>Construire la table RMN depuis l'application</b> : si la compilation n'a pas réussi à télécharger "
            "NMRShiftDB2, le bouton RMN du 2D ouvre une fenêtre qui explique et propose de construire la table une "
            "seule fois, chez soi. Elle est ensuite gardée dans le dossier utilisateur et sert en priorité.",
            "Fichier <code>A_FAIRE_workflow_github.md</code> à la racine : le dossier <code>.github</code> étant "
            "ignoré par l'envoi de fichiers de GitHub, ce document contient le workflow à copier-coller et la marche "
            "à suivre. Un test vérifie qu'il est identique au fichier du dépôt.",
        ],
        changed=[
            "Le workflow ne masque plus l'échec de la construction des moteurs (<code>continue-on-error</code> "
            "supprimé) et une étape nomme les composants obligatoires manquants. Seule la table RMN reste tolérante, "
            "puisqu'elle peut être construite depuis l'application.",
        ],
        removed=[
            "<b>openmmforcefields</b> : impossible sous Windows (il exige AmberTools, qui n'a aucun binaire Windows "
            "sur conda-forge et n'existe pas sur PyPI). Le paramétrage des ligands pour la MD passe donc par "
            "<b>OpenFF Interchange</b>, et le champ de force <b>GAFF</b> n'est plus proposé.",
        ],
        limits=[
            "Le paramétrage d'un ligand pour la MD par OpenFF Interchange n'a pas pu être essayé sous Windows depuis "
            "l'environnement de développement : la MD d'une structure seule (protéine, acides nucléiques, lipides, "
            "polysaccharides) ne dépend, elle, que d'OpenMM et de PDBFixer.",
        ]),
    Release(
        "0.7.1", "2026-12-10", "Tout embarqué, smina pour les métalloprotéines, criblage en canevas",
        added=[
            "Criblage : les briques s'assemblent dans un <b>canevas façon Blueprints d'Unreal Engine 5</b> — molette "
            "pour zoomer en gardant le point sous le curseur, glisser le fond pour déplacer la vue, et "
            "<b>glisser une brique déplace aussi toutes celles à sa droite</b> sans toucher à celles de gauche. Les "
            "briques se prennent dans la liste et se glissent à l'endroit voulu ; un fil courbe montre le sens du flux.",
            "Onglet <b>Journal et crédits</b> dans Info : l'historique de chaque étape (ajouté, changé, corrigé, retiré "
            "et pourquoi, limites connues) et le relevé complet des logiciels employés avec auteurs, version, licence "
            "et rôle. Le bouton « Licences des logiciels embarqués » affiche le relevé écrit à la compilation.",
            "Bouton <b>Afficher les lobes de l'orbitale choisie</b> dans l'onglet Orbitales, et ouverture automatique "
            "de cet onglet dès qu'un calcul fournit des orbitales.",
            "Niveaux <b>revPBE-D3BJ</b> et <b>TPSSh-D3BJ</b> (def2-TZVP), vérifiés en les faisant tourner.",
        ],
        changed=[
            "<b>Plus aucun bouton « installer »</b> : la fenêtre « Moteurs de calcul » est purement informative et "
            "affiche l'état et la licence de chaque composant. La compilation <b>échoue</b> si un composant "
            "obligatoire manque, au lieu de produire un installeur à moitié vide.",
            "Le menu Dock indique pour chaque niveau quelle dispersion est employée, et le menu des niveaux dit "
            "explicitement laquelle (D3(BJ), aucune, ou incluse dans la méthode).",
        ],
        fixed=[
            "Les lobes d'orbitales ne s'affichaient pas après un calcul (le maillage était demandé pendant que le fil "
            "du calcul était encore marqué « en cours »).",
        ],
        removed=[
            "<b>MetalloDock</b> : remplacé par <b>smina</b> (voir 0.7.0 pour le détail du terme de coordination).",
            "Le niveau <b>ωB97X-D</b> : PySCF ne sait pas évaluer cette fonctionnelle.",
        ],
        limits=[
            "Le docking n'a pas pu être essayé contre une structure réelle du PDB pendant le développement de cette "
            "version (l'accès à files.rcsb.org était bloqué dans l'environnement de travail) : smina et le terme de "
            "coordination ont été validés sur un site à zinc construit à la main.",
        ]),
    Release(
        "0.7.0", "2026-12-10", "PySCF, RMN quantique, docking métallo, MD, criblage",
        added=[
            "Moteur quantique <b>PySCF</b> : HF, PBE, B3LYP, PBE0, M06-2X, ωB97X, r²SCAN, revPBE, TPSSh, MP2, "
            "CCSD(T), avec dispersion D3(BJ) ajoutée (énergie ET gradient) par simple-dftd3.",
            "Optimisation de géométrie par <b>geomeTRIC</b> (coordonnées internes, distances gelées).",
            "Fréquences harmoniques et thermochimie par PySCF ; <b>intensités IR</b> calculées par Lilian "
            "(différences finies du moment dipolaire le long de chaque mode).",
            "<b>RMN quantique GIAO</b> : conformères, moyenne de Boltzmann (seuil 1 %), solvatation explicite, "
            "référence TMS calculée au même niveau et mise en cache, moyenne des atomes équivalents, correction "
            "empirique réglable des H polaires.",
            "<b>Multiplicité</b> : défaut 1, plus un bouton « Détecter » (radicaux dessinés, O₂/S₂ triplets, "
            "métaux de transition, parité des électrons) qui explique toujours son choix.",
            "<b>Docking des métalloprotéines</b> par <b>smina</b> : la boîte est centrée sur le métal, et un terme "
            "de coordination métal–donneur est ajouté à la fonction de score. Le score de la fonction de base seule "
            "est affiché à côté de chaque pose.",
            "Docking : quatre sous-options par moteur (simple, poussé, plusieurs cibles, redocking) et un « dock "
            "poussé » où l'on choisit ce qu'on garde de la structure (eau, métaux, cofacteurs, hydrogènes du "
            "fichier, altloc, chaînes, résidus retirés, boucles).",
            "<b>Interactions protéine–ligand</b> : diagramme 2D et tableau (liaisons H, hydrophobes, π–π, π–cation, "
            "ponts salins, halogènes, coordinations métalliques, contacts défavorables).",
            "<b>Dynamique moléculaire</b> (OpenMM) : MD, SMD avec travail et estimation de Jarzynski, umbrella "
            "sampling avec contrôle du recouvrement des fenêtres, PMF par WHAM, minimisation.",
            "<b>Criblage virtuel et calcul de propriétés</b> : chaîne de briques, difficulté affichée, filtres "
            "min/max, reprise après arrêt, raison de sortie conservée pour chaque molécule écartée.",
            "Sessions <b>indépendantes</b> dans un projet (comme les onglets d'un navigateur), Results daté avec "
            "« Select all », ouverture de .mol/.sdf/.xyz/.pdb/.mol2/.cif/.lilian.",
            "Codes de reproductibilité pour la RMN, la MD et le criblage, en plus du QM et du docking.",
        ],
        changed=[
            "Tous les moteurs sont <b>embarqués dans l'installeur</b> et vérifiés par de vrais calculs à la "
            "compilation ; il n'y a plus de « compilation légère » ni aucun bouton « installer » dans l'application.",
            "La solvatation par défaut n'est plus le vide mais l'<b>air</b> (ε = 1,00059), indiqué comme tel dans le "
            "panneau, le compte rendu et le Mat &amp; Meth.",
            "Les charges et les descripteurs de Fukui sont colorés comme l'ESP (bleu clair positif, rouge négatif), "
            "en teintes lisibles sur fond noir.",
        ],
        fixed=[
            "Les <b>lobes d'orbitales</b> ne s'affichaient pas après un calcul : le maillage était construit pendant "
            "que le fil du calcul était encore marqué « en cours », et la demande était abandonnée en silence.",
            "Le bouton « Suivre le mode imaginaire » était invisible en pratique : il est maintenant mis en évidence, "
            "activé seulement quand il y a des modes imaginaires, et accompagné d'une explication quand ces modes "
            "sont très petits (cas du cyclopentane).",
            "La <b>table RMN</b> échouait silencieusement à la compilation : plusieurs miroirs sont essayés, les "
            "codes HTTP sont journalisés, et en cas d'échec la raison est écrite et répétée dans l'application.",
            "Détection des donneurs de liaison hydrogène du ligand : avec des hydrogènes explicites, RDKit renvoie "
            "<code>GetTotalNumHs() = 0</code> et aucun donneur n'était reconnu.",
        ],
        removed=[
            "<b>psi4</b>, remplacé par PySCF (roue Windows officielle, écrans RMN disponibles, installation sans "
            "compilation).",
            "<b>MetalloDock</b>, écarté : ses dépendances (torch_scatter, torch_sparse, torch_cluster) ne sont "
            "distribuées qu'en archives source, donc à recompiler sous Windows à chaque fabrication. Le docking des "
            "métalloprotéines passe désormais par smina, libre et packagé.",
            "Le niveau <b>ωB97X-D</b> : PySCF ne sait pas évaluer cette fonctionnelle (« not supported yet »). "
            "Remplacé par ωB97X-D3(BJ), c'est-à-dire ωB97X avec la dispersion D3(BJ) ajoutée explicitement.",
        ],
        limits=[
            "Aucune méthode composite « 3c » (<b>r²SCAN-3c</b>, HF-3c, B97-3c, PBEh-3c) : il y faudrait la correction "
            "gCP, qui n'est packagée pour aucune plateforme Windows. Le plus proche est r²SCAN-D3(BJ)/def2-TZVP, et "
            "Lilian ne le présente pas comme r²SCAN-3c.",
            "RMN en solvant : <code>pyscf.prop.nmr</code> refuse un objet solvaté, car la réponse du continuum au "
            "champ magnétique n'est pas implémentée. Lilian garde les orbitales solvatées et applique les opérateurs "
            "magnétiques en phase gaz ; c'est écrit à chaque calcul.",
            "Le poids du terme de coordination métallique (−0,5 kcal/mol par contact idéal) est un choix de Lilian, "
            "pas un paramètre ajusté sur un jeu de complexes.",
            "Pas de couplages scalaires J en RMN, donc pas de multiplets.",
        ]),
    Release(
        "0.6.0", "2026-12-01", "Docking Vina, RMN empirique, projets .lilian",
        added=["Docking AutoDock Vina (simple, détaillé, plusieurs cibles, redocking) avec Meeko et PDBFixer.",
               "Prédiction RMN empirique depuis NMRShiftDB2 (environnements de type HOSE).",
               "Projets « .lilian » avec sessions et liste de résultats, Mat &amp; Meth automatique.",
               "Codes de calcul pour la reproductibilité (QM et docking)."],
        changed=["Moteurs xtb et psi4 embarqués dans l'installeur."]),
    Release(
        "0.5.0", "2026-11-20", "Calcul quantique xtb et psi4",
        added=["Panneau de calcul : niveaux, mots-clés, solvatation, extras.",
               "IR animé, orbitales, charges, Fukui, scan relaxé."]),
    Release(
        "0.4.0", "2026-11-10", "Éditeurs 2D et 3D",
        added=["Vue 3D (sphère armillaire, outils en icônes, Relax global, shaping MMFF94).",
               "Éditeur 2D (palette, cycles, flèches, SMILES, stéréochimie, pKa, logP)."]),
]


def software_rows() -> str:
    """Tableau HTML des logiciels tiers, avec auteurs, licence et référence."""
    out = []
    for s in SOFTWARE:
        out.append(f"<tr><td><b>{s.name}</b></td><td>{s.version}</td><td>{s.licence}</td>"
                   f"<td>{s.authors}</td><td>{s.reference}</td><td>{s.role}</td></tr>")
    return "".join(out)


def changelog_html() -> str:
    """Journal des versions : ce qui a été ajouté, changé, corrigé, retiré, et ce qui reste impossible."""
    parts = ["<h2>Journal des versions</h2>",
             "<p>Chaque étape est consignée ici : ce qui a été ajouté, ce qui a changé, ce qui a été corrigé, "
             "ce qui a été <b>retiré et pourquoi</b>, et ce qui <b>n'est pas faisable</b> en l'état. "
             "Les logiciels tiers employés sont listés plus bas avec leurs auteurs et leur licence.</p>"]
    for r in CHANGELOG:
        parts.append(f"<h3>Version {r.version} — {r.date} — {r.title}</h3>")
        for label, items, mark in (("Ajouté", r.added, "+"), ("Changé", r.changed, "~"),
                                   ("Corrigé", r.fixed, "✔"), ("Retiré", r.removed, "−"),
                                   ("Limites connues", r.limits, "!")):
            if not items:
                continue
            parts.append(f"<p><b>{label}</b></p><ul>" +
                         "".join(f"<li>{mark} {x}</li>" for x in items) + "</ul>")
    parts.append("<h2>Logiciels tiers employés</h2>"
                 "<p>Tous sont libres et redistribuables. Lilian les lance comme des programmes séparés ou les "
                 "importe ; chacun reste sous sa propre licence, et le relevé complet des paquets embarqués est "
                 "écrit à la compilation (<code>engines/THIRD_PARTY_LICENSES.txt</code>, lisible depuis "
                 "<i>Moteurs de calcul… → Licences</i>).</p>"
                 "<table border='1' cellspacing='0' cellpadding='4'>"
                 "<tr><th>Logiciel</th><th>Version</th><th>Licence</th><th>Auteurs</th><th>Référence</th>"
                 "<th>Rôle dans Lilian</th></tr>" + software_rows() + "</table>")
    parts.append("<h2>Inspirations (aucun code repris)</h2><ul>" +
                 "".join(f"<li><b>{n}</b> — {d}</li>" for n, d in INSPIRED) + "</ul>")
    return "\n".join(parts)
