# Lilian (PC)

Logiciel libre de chimie quantique et de modélisation moléculaire (dessin 2D/3D, QM, docking, dynamique, criblage),
version Windows. Auteur : Lilian Rouillé.

**Licence.** Le code source de Lilian est distribué sous licence **MIT** (voir `LICENSE`). Lilian embarque des
logiciels tiers qui restent soumis à leurs licences respectives, listées dans
[`THIRD-PARTY-LICENSES.md`](THIRD-PARTY-LICENSES.md) avec leurs auteurs, leur version et l'adresse de leur code
source. Lilian ne lie aucun de ces logiciels : elle les exécute dans des **processus séparés** et communique avec
eux par fichiers. Deux d'entre eux — smina et Open Babel — sont sous GPL-2.0 ; qui redistribue un installateur doit
donc joindre leur licence et proposer leur source. Une installation **sans aucun composant sous GPL** est possible
(`paquets_a_installer(sans_gpl=True)`), au prix du docking des métalloprotéines.

## État : étape 55 — finition : l'onglet Files partout, les fiches de figures en anglais, un rapport d'incident

Trois manques relevés en faisant le tour du logiciel, et aucun n'était une fonctionnalité absente : c'étaient
trois choses faites à moitié.

**L'onglet « Files » ne couvrait que la moitié du logiciel.** Il était dans le calcul quantique et la
dynamique ; il manquait à la RMN, au criblage et au docking QTAIM/MM. Une fonctionnalité à moitié déployée
est pire qu'une absente, parce qu'on apprend à compter dessus. Il est partout, et c'est la même fenêtre,
bâtie par une seule fonction. **Dix-huit fichiers de plus sont nommés pour ce qu'ils sont** : l'état de
transition, le chemin IRC, les deux grilles de la carte ESP, les points critiques, les molécules écartées du
criblage, le code de reproductibilité. Un dossier de calcul contient des dizaines de fichiers dont la moitié
ne servent qu'au moteur ; savoir lesquels regarder fait la différence entre un résultat vérifiable et une
boîte noire.

**Les fiches « À quoi sert cette figure » étaient restées en français.** Les pages Info sont bilingues depuis
l'étape 52, mais pas les neuf fiches qui expliquent comment lire une carte de laplacien ou un diagramme NCI —
justement les textes dont un lecteur non francophone a le plus besoin. Un test vérifie que les seuils et les
symboles sont identiques d'une langue à l'autre, pour que la fiche anglaise n'enseigne pas autre chose.

**Aucun rapport d'incident.** Les renseignements qu'on réclame toujours à qui signale une panne — version,
système, bibliothèques, état des moteurs, dernier calcul avec son code de reproductibilité, fin des journaux,
trace Python — vivaient dans quatre endroits qu'il fallait aller chercher un par un. Un bouton les rassemble,
dans la boîte d'erreur **et** dans l'onglet Info, parce qu'une panne ne se manifeste pas toujours par une
exception. Le rapport ne contient **aucun chemin de fichier personnel** : il est fait pour être collé dans un
message public.

**Corrections** : le dernier calcul n'était noté qu'à la fin, donc un plantage pendant un calcul produisait
un rapport qui n'en mentionnait aucun — il est noté au lancement ; un motif général l'emportait sur un motif
précis (`*.npy` avant `esp_pot.npy`), c'est désormais le plus précis qui gagne quel que soit son rang ; les
nouveaux fichiers se classaient après les journaux, la table est réorganisée par familles.

- **3D** : outils en icônes (navigation, crayon, gomme, sélection de zone, déplacement, mesure — inspirés d'Avogadro 2),
  sphère armillaire à 3 anneaux + bouton Auto, liaisons en cylindres, focus automatique, Relax global (conformères
  ETKDGv3 + MMFF94), shaping MMFF94 en direct, ajout/retrait des H, H selon le pH.
- **2D** : palette d'éléments, cycles, couleurs, flèches de réaction, signes, pinceau, SMILES, logP, radicaux, doublets,
  clic droit (style), double-clic = molécule entière, boutons **CAT** et **AIR** (molécules toutes faites ;
  « Ajouter tout » pose les 17 espèces de l'air en grille, sans recouvrement).
- **Projets et sessions** : un projet `.lilian` contient des **sessions indépendantes**, exactement comme les onglets d'un
  navigateur : chaque session a sa molécule à l'écran et ses résultats, et on retrouve tout en y revenant. En bas du
  panneau, la liste **Results** (date et heure, « Select all », suppression, réouverture du code de calcul, Mat & Meth
  prêt à copier).
- **Fichiers** : `Fichier → Ouvrir` lit `.mol`, `.sdf`, `.xyz`, `.pdb`, `.mol2`, `.cif` et `.lilian` (projet complet) ;
  le glisser-déposer marche aussi.
- **Calcul quantique** : **PySCF** (il remplace psi4) — HF, DFT (PBE, B3LYP, PBE0, M06-2X, ωB97X-D, r²SCAN), MP2,
  CCSD(T), dispersion D3(BJ), optimisation par geomeTRIC, fréquences et thermochimie, **intensités IR** calculées par
  différences finies du dipôle, charges, orbitales, Fukui, scan relaxé. xtb (GFN-FF/GFN1/GFN2) reste disponible.
  **Multiplicité par défaut 1**, avec un bouton *Détecter* qui l'identifie (radicaux dessinés, O₂ triplet, métaux de
  transition…) et explique son choix. **Aucun calcul dans le vide sans le dire** : le milieu par défaut est l'air
  (ε = 1,00059), et tous les modèles de continuum (C-PCM, IEF-PCM, COSMO, ddCOSMO) sont proposés. Après n'importe quel
  calcul — y compris une optimisation, des fréquences ou un scan — l'onglet **Orbitales** liste les orbitales et
  dessine leurs **lobes** en 3D : surface continue avec normales issues du gradient de la fonction d'onde, trois
  finesses au choix, construction en quelques centièmes de seconde.
  Chaque niveau annoncé a été vérifié en le faisant tourner : ωB97X-D n'est pas proposée (PySCF ne l'évalue pas) mais
  **ωB97X-D3(BJ)** l'est, et aucune méthode composite « 3c » n'est annoncée (la correction gCP de r²SCAN-3c n'existe
  pour aucune plateforme Windows).
- **RMN quantique (GIAO)** — la prédiction empirique par table (NMRShiftDB2) a été retirée à l'étape 16 ; il ne reste
  que le calcul.
  - mot-clé RMN d'un niveau PySCF : recherche des **conformères**, **moyenne de Boltzmann** (les
    conformères sous 1 % sont ignorés), solvatation explicite, **référence TMS calculée au même niveau** (donc des δ
    directement exploitables, avec graphe et tableau), moyenne des atomes équivalents, et **correction empirique des H
    polaires** affichée et modifiable.
- **Docking** : AutoDock Vina **et smina**, avec pour chacun quatre sous-options — dock simple, dock poussé (on
  choisit ce qu'on garde : eau, métaux, cofacteurs, hydrogènes du fichier, altloc, chaînes, résidus retirés, boucles
  reconstruites ou non), une molécule sur plusieurs cibles, et redocking (avec reprise d'un code de calcul).
  Pour les **métalloprotéines**, smina centre la boîte sur le métal et ajoute un **terme de coordination
  métal–donneur** à la fonction de score ; chaque pose est aussi re-notée avec la fonction de base seule, pour qu'on
  voie ce que le terme a changé. Après le docking, l'onglet **Interactions** montre un diagramme 2D et le tableau des
  liaisons hydrogène, contacts hydrophobes, empilements π, π–cation, ponts salins, liaisons halogène, coordinations
  métalliques et contacts défavorables.
- **MD (OpenMM)** : dynamique classique, **SMD** (tirage, travail, Jarzynski), **umbrella sampling** (avec contrôle du
  recouvrement des fenêtres), **PMF par WHAM**, minimisation. Le système peut être une protéine, un complexe
  protéine + ligand, **n'importe quel `.pdb`** (acides nucléiques, lipides, polysaccharides) ou le ligand seul.
- **Screening** : une fenêtre à part, par-dessus le reste, pour le **criblage virtuel** et le **calcul de propriétés**.
  On assemble des **briques emboîtées** dans un canevas façon *Blueprints* d'Unreal Engine : molette pour zoomer,
  glisser le fond pour se déplacer, et **glisser une brique déplace aussi toutes celles à sa droite**. La
  **difficulté (1/5 à 5/5) est écrite au-dessus de chaque pièce** : CSV
  (`ID`, `SMILES`), nettoyage, physico-chimie, Lipinski, Veber, accessibilité synthétique, PAINS, motif SMARTS,
  conformères, xtb, opt+freq avec reprise le long du mode imaginaire, DFT, docking, classement. Chaque grandeur peut
  être simplement calculée ou servir de **filtre** (bornes min/max). Toute molécule écartée garde la **raison** de sa
  sortie, et le criblage **reprend où il s'était arrêté** après un arrêt.
- **Reproducibility** : chaque calcul (QM, RMN, docking, MD, criblage) produit un **code d'une ligne** qui contient tout
  ce qui influence le résultat, graine comprise. Le coller relance le même calcul à l'identique.
- Info → **Détails** : toutes les méthodes, leurs réglages et leurs **limites**. Info → **Journal et crédits** :
  l'historique de chaque étape (ajouté, changé, corrigé, **retiré et pourquoi**, limites connues) et le relevé complet
  des logiciels employés avec leurs **auteurs**, leur version, leur licence et leur rôle.

## Télécharger Lilian (tout inclus, rien à installer)

GitHub → **Releases** → *Draft a new release* → crée un tag (ex. `v0.7`) → *Publish release*. Le workflow compile la
version complète et attache `Lilian-Setup.exe` à la release : c'est le bouton « télécharger » pour tout le monde.

**Tout est dans l'installeur et il n'y a aucun bouton « installer » dans l'application** : xtb, PySCF (+ simple-dftd3,
geomeTRIC, pyscf-properties), AutoDock Vina, smina, Open Babel, Meeko, PDBFixer, OpenMM, OpenFF Toolkit + Interchange
et MDTraj. Tout est demandé en **une seule résolution conda** (jeu validé pour Windows : 207 paquets, 658 Mo), puis pip
par-dessus — installer les paquets un par un dans un environnement déjà peuplé par pip casse le solveur, et c'est ce
qui rendait Vina, smina, Meeko, PDBFixer, OpenMM et MDTraj absents. Le dossier `engines` est posé à côté de
`Lilian.exe` ; tout fonctionne hors ligne. La compilation **échoue** si l'un de ces composants manque.

`openmmforcefields` n'est pas embarqué : il exige **AmberTools**, qui n'a aucun binaire Windows sur conda-forge et
n'existe pas sur PyPI. Les ligands de la MD sont donc paramétrés par **OpenFF Interchange**, et le champ de force
**GAFF** n'est pas proposé.

## Récupérer l'installeur d'une compilation

Onglet **Actions** → dernier run « windows » → *Artifacts* → `Lilian-Windows-installeur`.

L'artefact **Lilian-build-logs** contient `engines/BUILD_REPORT.txt` (ce qui est embarqué, ce qui manque, pourquoi) et
`logs/engines.txt` (tout ce que le solveur a dit). Le rapport est écrit **même si la construction s'interrompt**.

Dans l'application, **DFT → Moteurs de calcul…** affiche l'état de chaque composant, et le bouton **« Diagnostic
complet »** donne le relevé brut : où Lilian cherche ses moteurs, ce qu'il trouve réellement, le contenu de
`site-packages`, et le rapport de compilation. Il s'affiche tout seul dès qu'un composant manque. C'est ce texte qu'il
faut envoyer quand quelque chose ne va pas.

## Tests

```
python -m unittest discover -s tests -p "test_core.py"   # noyau : chimie, QM, docking, MD, criblage
python tests/test_gui_smoke.py                           # interface, hors écran
python tests/engine_smoke.py                             # essais réels des moteurs (long)
```

Les tests ne se contentent pas de vérifier que le code tourne : le WHAM est comparé à un potentiel analytique, la
détection d'interactions à des géométries construites à la main, et les codes de reproductibilité doivent se relire à
l'identique.
