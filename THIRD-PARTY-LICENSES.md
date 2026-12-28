# Third-party licenses — Lilian

**English summary.** The source code of Lilian is under the MIT License (see `LICENSE`).
A Lilian installation also bundles the third-party programs listed below, each of which
remains under its own license. Lilian does not link any GPL-licensed component: it runs
`smina` and `obabel` as separate processes and exchanges data through files. Anyone
redistributing a built Lilian installer must ship the licenses below and, for the GPL-2.0
components, must also provide their corresponding source code.

---

Ce fichier est **produit** par `tools/gen_licences.py` depuis la table `SOFTWARE` de
`lilian/changelog.py`, celle-là même qu'affiche l'onglet Info. Ne pas le modifier à la main :
corriger la table, puis relancer le script. `tests/test_licences.py` échoue si les deux
divergent.

## Ce qui est sous quelle licence

Le **code de Lilian** — les fichiers de ce dépôt — est sous licence MIT, au nom de Lilian
Rouillé. Voir `LICENSE`.

Une **installation de Lilian** est autre chose : c'est le code ci-dessus plus une trentaine
de programmes tiers que l'installateur dépose à côté. L'ensemble n'est donc pas « sous MIT ».
C'est une collection sous licences mixtes, et chaque pièce garde la sienne.

La formulation exacte, celle à reprendre telle quelle :

> Le code source de Lilian est distribué sous licence MIT. Lilian embarque des logiciels
> tiers qui restent soumis à leurs licences respectives, listées dans
> THIRD-PARTY-LICENSES.md. Lilian ne lie aucun de ces logiciels : elle les exécute dans des
> processus séparés et communique avec eux par fichiers.

## Pourquoi MIT reste possible malgré deux composants sous GPL

Parce que Lilian **n'édite de lien avec aucun des deux**. Elle lance `smina` et `obabel`
comme des exécutables, dans des processus séparés, et leur passe des fichiers. C'est de
l'agrégation, pas un travail dérivé, et la FAQ d'Open Babel désigne explicitement cet usage
comme permis sans contaminer le logiciel appelant.

Si Lilian faisait `import openbabel` ou `import pybel`, la conclusion s'inverserait :
l'ensemble deviendrait un travail dérivé et devrait passer sous GPL. `tests/test_licences.py`
vérifie à chaque exécution qu'aucun de ces imports n'est présent dans l'arbre. Ce test n'est
pas décoratif : c'est lui qui maintient vraie la phrase ci-dessus.

Même raisonnement pour **PyMuPDF**, qui rendrait très bien les fiches d'apprentissage mais
est sous **AGPL-3.0** : l'importer ferait basculer Lilian entière sous AGPL-3.0. Le rendu
passe donc par Qt PDF, déjà livré avec PySide6 et sous LGPL-3.0. Le test vérifie aussi
l'absence de cet import.

## Ce qu'il faut faire en redistribuant un installateur

Ces obligations pèsent sur **celui qui distribue les binaires**, c'est-à-dire sur quiconque
publie une release de Lilian — à commencer par son auteur.

| Famille | Composants concernés | Ce qu'il faut joindre |
|---|---|---|
| GPL | Open Babel, smina | **le texte complet de la GPL-2.0** et **la source correspondante** de la version exacte embarquée — ou une offre écrite de la fournir, valable trois ans. Joindre l'archive source à la release est plus simple et clôt la question. |
| LGPL | MDTraj, Meeko, OpenMM, Qt for Python (PySide6), simple-dftd3, xtb | le texte de la licence, et la possibilité pour l'utilisateur de **remplacer la bibliothèque** par une autre version. Satisfait tel quel : ces composants sont livrés comme bibliothèques séparées, remplaçables sur place. |
| GPL avec exception | PyInstaller | le texte de la licence et de son exception. L'exception autorise expressément la distribution des exécutables produits, y compris non libres ; aucune obligation de source pour Lilian. |
| permissive | AutoDock Vina, Inno Setup, NumPy, OpenFF Interchange, OpenFF NAGL, OpenFF Toolkit, PDBFixer, PySCF, RDKit, SciPy, TinyDB, Vinardo (fonction de score), geomeTRIC, importlib_resources, lxml, micromamba / conda-forge, openmmforcefields, psutil, pyscf-properties, validators | le texte de la licence et les mentions de copyright. Pour Apache-2.0, également le fichier NOTICE s'il existe, et la mention des modifications le cas échéant. |

Et dans tous les cas : **ne jamais retirer les mentions de copyright** des composants.

### Les deux composants sous GPL vont ensemble

`smina` et Open Babel ne se séparent pas. smina lit les formats chimiques (PDB, SDF, MOL2)
**en éditant un lien avec Open Babel**, de sorte que retirer Open Babel seul ne sert à rien :
il revient aussitôt comme dépendance de smina. L'un ne part pas sans l'autre.

Une installation **sans aucun composant sous GPL** est néanmoins possible :
`lilian.engines.manager.paquets_a_installer(sans_gpl=True)` retire les deux. Ce qu'on y perd :
le docking des métalloprotéines (c'est smina qui porte le terme de coordination métallique)
et les rattrapages de préparation quand Meeko refuse une structure. Tout le reste —
AutoDock Vina, xtb, PySCF, OpenMM, Meeko, PDBFixer, RDKit — fonctionne à l'identique.

Un détail qui a longtemps été faux dans ce dépôt : **smina est sous GPL-2.0, pas Apache-2.0**.
C'est un fork d'AutoDock Vina, dont la base reste bien sous Apache-2.0, et certains canaux de
paquets reprennent cette étiquette-là ; mais le projet smina se déclare sous GPL-2.0, et
c'est cette licence qui gouverne l'ensemble une fois distribué.

## Les composants, un par un

« Version » vaut `voir Info` quand elle est fixée à la compilation : l'onglet Info de Lilian
affiche alors la version réellement installée, qui est celle qui compte pour reproduire un
calcul.

| Composant | Version | Licence | Auteurs | Rôle dans Lilian | Source |
|---|---|---|---|---|---|
| AutoDock Vina | 1.2.5 | Apache-2.0 | Oleg Trott, Arthur J. Olson, puis Jerome Eberhardt, Diogo Santos-Martins, Andreas F. Tillack, Stefano Forli | docking (exécutable officiel embarqué) | [source](https://github.com/ccsb-scripps/AutoDock-Vina) |
| geomeTRIC | 1.1 | BSD-3-Clause | Lee-Ping Wang et Chenchen Song | optimisation de géométrie en coordonnées internes, contraintes de distance | [source](https://github.com/leeping/geomeTRIC) |
| importlib_resources | voir Info | Apache-2.0 | Jason R. Coombs et la Python Packaging Authority | dépendance de Meeko | [source](https://github.com/python/importlib_resources) |
| Inno Setup | 6 | licence Inno Setup (libre d'usage) | Jordan Russell | fabrication de l'installeur | [source](https://github.com/jrsoftware/issrc) |
| lxml | 6.1.3 | BSD-3-Clause | Stefan Behnel et collaborateurs | écriture du modèle de résidu, exigée par openmmforcefields | [source](https://github.com/lxml/lxml) |
| MDTraj | 1.9 | LGPL-2.1 | Robert T. McGibbon et collaborateurs | lecture et analyse des trajectoires | [source](https://github.com/mdtraj/mdtraj) |
| Meeko | 0.8 | LGPL-2.1 | Forli Lab (Scripps Research) | préparation du récepteur et du ligand en PDBQT pour Vina | [source](https://github.com/forlilab/Meeko) |
| micromamba / conda-forge | — | BSD-3-Clause | QuantStack, Mamba et la communauté conda-forge | construction de l'environnement embarqué à la compilation | [source](https://github.com/mamba-org/mamba) |
| NumPy | voir Info | BSD-3-Clause | Charles R. Harris et collaborateurs | calcul numérique (géométrie, grilles, maillages) | [source](https://github.com/numpy/numpy) |
| Open Babel | 3.2 | GPL-2.0 | Noel M. O'Boyle, Michael Banck et collaborateurs | lecture des formats chimiques par smina (PDB, SDF, MOL2) | [source](https://github.com/openbabel/openbabel) |
| OpenFF Interchange | 0.5 | MIT | Open Force Field Initiative | construction du système MD d'un ligand paramétré par SMIRNOFF (remplace openmmforcefields, qui exige AmberTools, indisponible pour Windows) | [source](https://github.com/openforcefield/openff-interchange) |
| OpenFF NAGL | voir Info | MIT | Open Force Field Initiative | charges partielles du ligand par réseau de neurones, quand AM1-BCC est indisponible | [source](https://github.com/openforcefield/openff-nagl) |
| OpenFF Toolkit | 0.19 | MIT | Open Force Field Initiative | champ de force des ligands | [source](https://github.com/openforcefield/openff-toolkit) |
| OpenMM | 8.6.1 | MIT (API, plateformes Reference et CPU) ; LGPL-3.0-or-later (plateformes CUDA, OpenCL, HIP — ce sont celles que Lilian emploie pour la dynamique sur carte graphique) | Peter Eastman, Vijay S. Pande et collaborateurs | dynamique moléculaire, SMD, umbrella sampling | [source](https://github.com/openmm/openmm) |
| openmmforcefields | 0.16.0 | MIT | John D. Chodera, Peter Eastman et collaborateurs | générateur de modèle de résidu SMIRNOFF pour le ligand dans OpenMM | [source](https://github.com/openmm/openmmforcefields) |
| PDBFixer | 1.12.0 | MIT | Peter Eastman et le projet OpenMM | complétion des structures, résidus non standard, protonation au pH demandé | [source](https://github.com/openmm/pdbfixer) |
| psutil | voir Info | BSD-3-Clause | Giampaolo Rodola | mémoire disponible et cœurs physiques : ce que le moteur peut promettre sans échouer | [source](https://github.com/giampaolo/psutil) |
| PyInstaller | — | GPL-2.0 avec exception | le projet PyInstaller | fabrication de l'exécutable Windows | [source](https://github.com/pyinstaller/pyinstaller) |
| PySCF | 2.15.1 | Apache-2.0 | Qiming Sun et collaborateurs | HF, DFT, MP2, CCSD(T), fréquences, thermochimie, écrans RMN GIAO, solvatation PCM/COSMO | [source](https://github.com/pyscf/pyscf) |
| pyscf-properties | 0.1.0 | Apache-2.0 | projet PySCF | écrans RMN GIAO (module nmr) | [source](https://github.com/pyscf/properties) |
| Qt for Python (PySide6) | voir Info | LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only — Lilian retient LGPL-3.0 | The Qt Company et le projet Qt | toute l'interface graphique | [source](https://code.qt.io/cgit/pyside/pyside-setup.git/) |
| RDKit | voir Info | BSD-3-Clause | Greg Landrum et collaborateurs | dessin 2D, perception chimique, MMFF94/UFF, conformères ETKDGv3, SMILES, descripteurs, PAINS | [source](https://github.com/rdkit/rdkit) |
| SciPy | voir Info | BSD-3-Clause | Pauli Virtanen et collaborateurs | racine carrée de matrice (charges de Löwdin) | [source](https://github.com/scipy/scipy) |
| simple-dftd3 | 1.7 | LGPL-3.0 | Sebastian Ehlert | correction de dispersion D3(BJ), énergie et gradient ajoutés à PySCF | [source](https://github.com/dftd3/simple-dftd3) |
| smina | 2020.12.10 | GPL-2.0 | David Ryan Koes, Matthew P. Baumgartner, Carlos J. Camacho | docking des métalloprotéines : fork de Vina acceptant une fonction de score personnalisée (c'est lui qui permet le terme de coordination métallique de Lilian) | [source](https://sourceforge.net/projects/smina/) |
| TinyDB | voir Info | MIT | Markus Siemens | dépendance de Meeko | [source](https://github.com/msiemens/tinydb) |
| validators | voir Info | MIT | Konsta Vesterinen et collaborateurs | dépendance de Meeko | [source](https://github.com/python-validators/validators) |
| Vinardo (fonction de score) | — | incluse dans smina | Rodrigo Quiroga et Marcos A. Villarreal | fonction de score alternative proposée en mode métalloprotéine | [source](https://sourceforge.net/projects/smina/) |
| xtb | 6.8.0 | LGPL-3.0 | Stefan Grimme, Christoph Bannwarth, Sebastian Ehlert et collaborateurs | méthodes semi-empiriques GFN-FF, GFN1-xTB, GFN2-xTB ; solvatation ALPB | [source](https://github.com/grimme-lab/xtb) |

## Références à citer

Un logiciel scientifique se cite. Les articles correspondants, repris de la même table :

- **AutoDock Vina** — O. Trott, A. J. Olson, J. Comput. Chem. 2010, 31, 455–461 ; J. Eberhardt et al., J. Chem. Inf. Model. 2021, 61, 3891–3898
- **geomeTRIC** — L.-P. Wang, C. Song, J. Chem. Phys. 2016, 144, 214108
- **MDTraj** — R. T. McGibbon et al., Biophys. J. 2015, 109, 1528–1532
- **NumPy** — C. R. Harris et al., Nature 2020, 585, 357–362
- **Open Babel** — N. M. O'Boyle et al., J. Cheminform. 2011, 3, 33
- **OpenFF Toolkit** — S. Boothroyd et al., J. Chem. Theory Comput. 2023, 19, 3251–3275
- **OpenMM** — P. Eastman et al., PLoS Comput. Biol. 2017, 13, e1005659
- **psutil** — G. Rodola, psutil, https://github.com/giampaolo/psutil
- **PySCF** — Q. Sun et al., J. Chem. Phys. 2020, 153, 024109
- **RDKit** — G. Landrum et al., RDKit: Open-source cheminformatics, https://www.rdkit.org
- **SciPy** — P. Virtanen et al., Nat. Methods 2020, 17, 261–272
- **simple-dftd3** — S. Grimme et al., J. Comput. Chem. 2011, 32, 1456–1465 (D3(BJ)) ; implémentation : https://github.com/dftd3/simple-dftd3
- **smina** — D. R. Koes et al., J. Chem. Inf. Model. 2013, 53, 1893–1904
- **Vinardo (fonction de score)** — R. Quiroga, M. A. Villarreal, PLoS ONE 2016, 11, e0155183
- **xtb** — C. Bannwarth et al., WIREs Comput. Mol. Sci. 2021, 11, e1493 ; GFN2-xTB : J. Chem. Theory Comput. 2019, 15, 1652–1671

