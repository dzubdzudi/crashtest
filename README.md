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

## État : étape 57 — l'anglais DÈS LE PREMIER AFFICHAGE

L'interface s'affichait en français, puis basculait en anglais. Ce n'était pas un raté d'ici ou là :
c'était le mécanisme. Les fenêtres étaient traduites à leur affichage, et une repasse toutes les
neuf cents millisecondes rattrapait ce qui avait été écrit depuis — une étiquette d'état, un titre
recalculé, une cellule remplie après coup. Tout texte posé après l'ouverture apparaissait donc en
français, restait ainsi jusqu'à une seconde, puis changeait. Sur un panneau qui s'actualise en
marchant, le texte vacillait en permanence.

Repasser plus souvent aurait été le même défaut, en plus rapide. **La traduction se fait maintenant
à la source** : les méthodes de Qt qui posent du texte — les constructeurs compris, qui écrivent
sans passer par `setText` — sont enrobées une fois pour toutes, de sorte qu'un texte français ne
peut plus être posé. Il n'y a donc rien à rattraper, et la repasse a disparu. Les tests du lot
n'appellent aucune fonction de traduction : c'est précisément ce qu'ils vérifient.

**Un morceau de traduction coupait des phrases sans rapport.** « contient » venait du tableau des
moteurs et transformait « le dossier existe mais ne contient pas de fichier de résultat » en « ne
*artifact holds* pas de fichier de résultat ». Un morceau ne sait pas d'où vient le texte qu'il
coupe : le texte d'interface ne se traduit plus que sur correspondance **exacte**, si bien qu'un
chemin, un nom de molécule ou une valeur traverse intact. Les morceaux restent pour les lignes de
journal, qui en ont besoin.

**Aucun calcul xtb ne pouvait être rouvert.** Seul PySCF écrivait `result.json`, parce que son
script de travail le produit lui-même ; tout calcul xtb n'en laissait aucun, et la réouverture
répondait que le calcul n'était probablement pas allé à son terme — ce qui était faux. Tous les
moteurs écrivent maintenant leur résultat.

**La fiche d'une figure montrait celle d'une autre** : la clé était déduite du rang de la ligne, et
la liste commence par deux entrées interactives quand le travail de figures existe. Le texte des
neuf figures tient désormais en un seul bloc.

**Autres corrections** : un clic dans le vide abandonne la sélection en 3D, et changer d'outil
aussi ; un bouton « Renommer… » et un bouton « Rouvrir » sous la liste des résultats ; un seul
journal à l'écran pendant un scan, et aucun à la fin ; le quadrillage du diagramme NCI retiré ; les
onglets repérés par leur widget et non par leur libellé ; et tout ce qui restait en français —
catalogues AIR et BIO, « Structure verrouillée », les couples du scan, les flèches, les solvants,
les niveaux de calcul, les blocs de criblage, le tableau des moteurs, les messages des moteurs.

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
