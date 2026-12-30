"""Blocs du criblage virtuel et du calcul de propriétés.

Un criblage est une **chaîne de blocs** : le premier lit un CSV (colonne 1 « ID », colonne 2 « SMILES »), les suivants
calculent des grandeurs et/ou écartent des molécules. Chaque bloc déclare :

* `kind` : son identifiant (celui écrit dans le code de reproductibilité) ;
* `label`, `help` : ce qu'il fait, en français ;
* `difficulty` : 1 (instantané) à 5 (très lourd), affiché AU-DESSUS du bloc dans l'interface pour qu'on ne lance pas un
  docking exhaustif avant un filtre de masse molaire ;
* `cost` : une phrase sur le coût réel par molécule ;
* `params` : les réglages, décrits de façon générique pour que l'interface les dessine toute seule ;
* `metrics` : les grandeurs calculées, chacune pouvant servir de filtre (min/max).

Les blocs ne connaissent pas l'interface : ils reçoivent un dictionnaire de molécule et renvoient les grandeurs
calculées. C'est ce qui permet de les tester sans Qt.
"""
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple


def _tr(s):
    """Traduit un libellé de brique.

    Ces textes sont ÉCRITS SUR la pièce du canevas : ce sont eux qu'on lit sans rien cliquer, et
    qu'on retrouve sur une capture d'écran glissée dans un article. Les laisser dans une seule
    langue rendait le schéma illisible pour la moitié des lecteurs.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


DIFFICULTY_LABEL = {
    1: "instantané — quelques microsecondes par molécule",
    2: "rapide — quelques millisecondes par molécule",
    3: "moyen — dixièmes de seconde à secondes par molécule",
    4: "lourd — secondes à minutes par molécule",
    5: "très lourd — plusieurs minutes par molécule",
}
DIFFICULTY_COLOR = {1: (120, 190, 120), 2: (160, 200, 110), 3: (235, 195, 90), 4: (235, 150, 80),
                    5: (225, 95, 85)}


@dataclass
class Metric:
    key: str
    label: str
    unit: str = ""
    default_min: Optional[float] = None
    default_max: Optional[float] = None
    integer: bool = False
    #: COMMENT CETTE GRANDEUR EST CALCULÉE, en une ou deux phrases, avec la source quand il y en a.
    #
    # Un nom de colonne ne dit pas d'où sort le nombre. « Franchit probablement la barrière
    # hémato-encéphalique » est une case à cocher : derrière, c'est un seuil sur quatre
    # descripteurs, et qui l'ignore croit lire une prédiction. La règle est écrite ici, et un
    # petit « ? » la montre à côté de la grandeur.
    help: str = ""


@dataclass
class Param:
    key: str
    label: str
    kind: str                      # "bool", "int", "float", "text", "choice", "column"
    default: Any = None
    choices: Tuple[str, ...] = ()
    minimum: float = 0.0
    maximum: float = 1e9
    help: str = ""


@dataclass
class BlockDef:
    kind: str
    label: str
    help: str
    difficulty: int
    cost: str
    metrics: List[Metric] = field(default_factory=list)
    params: List[Param] = field(default_factory=list)
    label_en: str = ""
    #: Nom d'un schéma à dessiner au-dessus de l'explication ; vide s'il n'y en a pas.
    #
    # Certaines briques se comprennent en une image et mal en un paragraphe : un découpage de
    # l'espace en petits cubes se décrit péniblement et se voit d'un coup d'œil.
    illustration: str = ""             # nom anglais, employé par le « Materials and Methods »
    short: str = ""                # nom court écrit sur la brique
    purpose: str = ""              # à quoi ça sert, en deux ou trois mots, écrit sous le nom
    needs: Tuple[str, ...] = ()    # composants nécessaires (clés de manager.status())
    filters: bool = True           # le bloc peut-il imposer des restrictions ?
    unique: bool = False           # un seul exemplaire dans la chaîne


# ----------------------------------------------------------------------------- descripteurs RDKit
def _rdkit_descriptors(smiles: str) -> Dict[str, float]:
    """Toutes les grandeurs physico-chimiques d'un coup (un seul passage RDKit par molécule)."""
    from rdkit import Chem
    from rdkit.Chem import Crippen, Descriptors, QED, rdMolDescriptors
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError("SMILES illisible")
    out = {
        "mw": float(Descriptors.MolWt(m)),
        "heavy_atoms": float(m.GetNumHeavyAtoms()),
        "logp": float(Crippen.MolLogP(m)),
        "mr": float(Crippen.MolMR(m)),
        "tpsa": float(rdMolDescriptors.CalcTPSA(m)),
        "hbd": float(rdMolDescriptors.CalcNumHBD(m)),
        "hba": float(rdMolDescriptors.CalcNumHBA(m)),
        "rotatable": float(rdMolDescriptors.CalcNumRotatableBonds(m)),
        "rings": float(rdMolDescriptors.CalcNumRings(m)),
        "aromatic_rings": float(rdMolDescriptors.CalcNumAromaticRings(m)),
        "heteroatoms": float(rdMolDescriptors.CalcNumHeteroatoms(m)),
        "fsp3": float(rdMolDescriptors.CalcFractionCSP3(m)),
        "formal_charge": float(Chem.GetFormalCharge(m)),
        "stereocentres": float(len(Chem.FindMolChiralCenters(m, includeUnassigned=True, useLegacyImplementation=False))),
        "qed": float(QED.qed(m)),
    }
    return out


def _sa_score(smiles: str) -> Dict[str, float]:
    """Score d'accessibilité synthétique (module de contribution de RDKit)."""
    from rdkit import Chem
    try:
        from rdkit.Chem import RDConfig
        import os
        import sys
        path = os.path.join(RDConfig.RDContribDir, "SA_Score")
        if path not in sys.path:
            sys.path.append(path)
        import sascorer
    except Exception as e:
        raise RuntimeError(_tr("score d'accessibilité synthétique indisponible : %s") % e)
    m = Chem.MolFromSmiles(smiles)
    if m is None:
        raise ValueError("SMILES illisible")
    return {"sa_score": float(sascorer.calculateScore(m))}


PHYSCHEM_METRICS = [
    Metric("mw", "Masse molaire", "g/mol", None, 500.0),
    Metric("logp", "logP (Crippen)", "", None, 5.0),
    Metric("tpsa", "Surface polaire (TPSA)", "Å²", None, 140.0),
    Metric("hbd", "Donneurs de liaison H", "", None, 5.0, integer=True),
    Metric("hba", "Accepteurs de liaison H", "", None, 10.0, integer=True),
    Metric("rotatable", "Liaisons rotables", "", None, 10.0, integer=True),
    Metric("rings", "Cycles", "", None, None, integer=True),
    Metric("aromatic_rings", "Cycles aromatiques", "", None, None, integer=True),
    Metric("heavy_atoms", "Atomes lourds", "", None, None, integer=True),
    Metric("heteroatoms", "Hétéroatomes", "", None, None, integer=True),
    Metric("fsp3", "Fraction de carbones sp³", "", None, None),
    Metric("mr", "Réfractivité molaire", "", None, None),
    Metric("formal_charge", "Charge formelle", "", None, None, integer=True),
    Metric("stereocentres", "Centres stéréogènes", "", None, None, integer=True),
    Metric("qed", "QED (« qualité médicamenteuse »)", "", None, None),
]

LIPINSKI_METRICS = [
    Metric("mw", "Masse molaire", "g/mol", None, 500.0),
    Metric("logp", "logP", "", None, 5.0),
    Metric("hbd", "Donneurs de liaison H", "", None, 5.0, integer=True),
    Metric("hba", "Accepteurs de liaison H", "", None, 10.0, integer=True),
]

VEBER_METRICS = [
    Metric("rotatable", "Liaisons rotables", "", None, 10.0, integer=True),
    Metric("tpsa", "Surface polaire (TPSA)", "Å²", None, 140.0),
]


BLOCKS: List[BlockDef] = [
    BlockDef(
        kind="csv",
        short="Entrée CSV", purpose="les molécules à cribler", label="Entrée : fichier CSV", label_en="CSV input", unique=True, filters=False, difficulty=1,
        cost="lecture du fichier seulement",
        help="Le fichier doit avoir « ID » en première colonne et « SMILES » en deuxième. Le séparateur est détecté "
             "(virgule, point-virgule ou tabulation). Les lignes dont le SMILES est illisible sont mises de côté et "
             "comptées, jamais supprimées en silence.",
        params=[Param("path", "Chemin du fichier CSV", "text", "", help="chemin complet, ex. C:\\\\travail\\\\ligands.csv"),
                Param("limit", "Ne traiter que les N premières molécules (0 = toutes)", "int", 0, maximum=10_000_000),
                Param("skip_invalid", "Mettre de côté les SMILES illisibles", "bool", True),
                Param("deduplicate", "Retirer les doublons (même structure canonique)", "bool", True)]),
    BlockDef(
        kind="standardise",
        short="Nettoyage", purpose="sels, doublons, formes", label="Nettoyage des structures", label_en="structure clean-up (desalting, neutralisation)", difficulty=2, filters=False,
        cost="quelques millisecondes par molécule",
        help="Retire les contre-ions et les fragments de sel, neutralise les charges isolées quand on le demande, "
             "et garde le plus gros fragment. Le SMILES d'origine est conservé à côté du SMILES nettoyé.",
        params=[Param("largest_fragment", "Garder le plus gros fragment (dessaler)", "bool", True),
                Param("neutralise", "Neutraliser les charges isolées", "bool", False),
                Param("remove_isotopes", "Retirer les isotopes", "bool", False)],
        metrics=[Metric("n_fragments", "Fragments dans l'entrée", "", None, None, integer=True)]),
    BlockDef(
        kind="physchem",
        short="Physico-chimie", purpose="masse, logP, TPSA…", label="Propriétés physico-chimiques", label_en="physicochemical descriptors", difficulty=1,
        cost="instantané : tout est calculé en un passage RDKit",
        help="Coche les grandeurs à calculer. Pour imposer une restriction, coche « filtrer » : les bornes minimale et "
             "maximale apparaissent alors à côté de la grandeur. Une molécule hors bornes est écartée et la raison est "
             "écrite dans la colonne « écartée par ».",
        metrics=PHYSCHEM_METRICS),
    BlockDef(
        kind="lipinski",
        short="Lipinski", purpose="tri : règle de cinq", label="Règle de cinq (Lipinski)", label_en="Lipinski rule of five", difficulty=1,
        cost="instantané",
        help="Masse molaire ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. Tu peux changer chaque borne, et choisir "
             "combien de violations sont tolérées (l'usage courant en accepte une).",
        metrics=LIPINSKI_METRICS,
        params=[Param("max_violations", "Violations tolérées", "int", 1, maximum=4)]),
    BlockDef(
        kind="veber",
        short="Veber", purpose="tri : biodisponibilité orale", label="Règles de Veber (biodisponibilité orale)", label_en="Veber rules", difficulty=1,
        cost="instantané",
        help="Liaisons rotables ≤ 10 et TPSA ≤ 140 Å².",
        metrics=VEBER_METRICS,
        params=[Param("max_violations", "Violations tolérées", "int", 0, maximum=2)]),
    BlockDef(
        kind="sa",
        short="Synthèse", purpose="difficulté à fabriquer", label="Accessibilité synthétique", label_en="synthetic accessibility score", difficulty=2, cost="quelques millisecondes par molécule",
        help="Score d'accessibilité synthétique (1 = facile à synthétiser, 10 = difficile), calculé par le module de "
             "contribution de RDKit.",
        metrics=[Metric("sa_score", "Score d'accessibilité synthétique", "", None, 6.0)]),
    BlockDef(
        kind="pains",
        short="PAINS", purpose="retire les faux positifs", label="Retirer les PAINS", label_en="PAINS removal", difficulty=2, cost="quelques millisecondes par molécule",
        help="Cherche les motifs d'interférence des tests biologiques (filtres PAINS de RDKit). Par défaut la molécule "
             "est écartée ; tu peux au contraire seulement compter les motifs et tout garder.",
        metrics=[Metric("pains_hits", "Motifs PAINS trouvés", "", None, 0.0, integer=True)],
        params=[Param("drop", "Écarter les molécules touchées", "bool", True),
                Param("catalogue", "Catalogue", "choice", "PAINS",
                      choices=("PAINS", "PAINS_A", "PAINS_B", "PAINS_C", "BRENK", "NIH", "ZINC"))]),
    BlockDef(
        kind="substructure",
        short="Motif SMARTS", purpose="exige ou interdit un motif", label="Motif obligatoire ou interdit (SMARTS)", label_en="substructure (SMARTS) requirement", difficulty=2,
        cost="quelques millisecondes par molécule",
        help="Donne un SMARTS : soit la molécule doit le contenir, soit elle est écartée si elle le contient. "
             "Un SMARTS est une écriture de motif, cousine du SMILES : <code>c1ccccc1</code> veut dire « un cycle "
             "benzénique », <code>[OX2H]</code> « un oxygène d'alcool », <code>[#7]</code> « n'importe quel azote ». "
             "Les exemples ci-dessous sont utilisables tels quels.",
        metrics=[Metric("smarts_hits", "Occurrences du motif", "", None, None, integer=True)],
        params=[Param("smarts", "Motif SMARTS", "text", "", help="exemples : voir la liste juste en dessous"),
                Param("mode", "Règle", "choice", "obligatoire", choices=("obligatoire", "interdit", "compter seulement"))]),
    BlockDef(
        kind="conformers",
        short="Conformères", purpose="géométries 3D", label="Conformères (MMFF94)", label_en="MMFF94 conformer generation", difficulty=3,
        cost="dixièmes de seconde à quelques secondes par molécule",
        help="Génère des conformères (ETKDGv3) et les optimise en MMFF94. Donne l'énergie du plus bas et le nombre de "
             "conformères distincts : utile avant un calcul quantique ou un docking.",
        metrics=[Metric("mmff_energy", "Énergie MMFF94 du plus bas", "kcal/mol", None, None),
                 Metric("n_conformers", "Conformères distincts", "", None, None, integer=True)],
        params=[Param("n_conf", "Conformères demandés", "int", 10, minimum=1, maximum=500),
                Param("rmsd_prune", "Élagage RMSD", "float", 0.5, minimum=0.0, maximum=5.0),
                Param("seed", "Graine", "int", 7, maximum=2_000_000_000)]),
    BlockDef(
        kind="xtb_opt",
        short="Optimisation xtb", purpose="géométrie semi-empirique", label="Optimisation xtb (GFN2)", label_en="GFN2-xTB geometry optimisation", difficulty=4, needs=("xtb",),
        cost="secondes à minutes par molécule",
        help="Optimise la géométrie en GFN2-xTB et donne l'énergie totale. Le milieu est choisi explicitement "
             "(ALPB ou phase gaz).",
        metrics=[Metric("xtb_energy", "Énergie GFN2 (Eh)", "Eh", None, None)],
        params=[Param("solvent", "Solvant ALPB (vide = phase gaz)", "text", "water"),
                Param("charge", "Charge", "int", 0, minimum=-6, maximum=6),
                Param("cores", "Cœurs par molécule", "int", 2, minimum=1, maximum=64)]),
    BlockDef(
        kind="xtb_freq",
        short="xtb + fréquences", purpose="vrai minimum d'énergie", label="Optimisation + fréquences (xtb), reprise jusqu'à un vrai minimum", label_en="GFN2-xTB optimisation and harmonic frequencies", difficulty=4,
        needs=("xtb",),
        cost="minutes par molécule (une passe par essai)",
        help="Optimise, calcule les fréquences, et si une fréquence imaginaire apparaît, déforme la géométrie le long "
             "du mode imaginaire puis recommence — jusqu'au nombre d'essais demandé, ou jusqu'à ce qu'il n'y en ait "
             "plus. Tu peux écarter les composés qui gardent une fréquence imaginaire.",
        metrics=[Metric("n_imag", "Fréquences imaginaires restantes", "", None, 0.0, integer=True),
                 Metric("attempts", "Essais effectués", "", None, None, integer=True),
                 Metric("xtb_energy", "Énergie GFN2 (Eh)", "Eh", None, None),
                 Metric("zpe", "Correction de point zéro (Eh)", "Eh", None, None)],
        params=[Param("max_attempts", "Essais maximum", "int", 10, minimum=1, maximum=50),
                Param("until_clean", "S'arrêter dès qu'il n'y a plus de fréquence imaginaire", "bool", True),
                Param("drop_imaginary", "Écarter les composés qui gardent une fréquence imaginaire", "bool", False),
                Param("tight", "Convergence « tight »", "bool", True),
                Param("solvent", "Solvant ALPB (vide = phase gaz)", "text", "water"),
                Param("cores", "Cœurs par molécule", "int", 2, minimum=1, maximum=64)]),
    BlockDef(
        kind="dft",
        short="DFT", purpose="géométrie et fréquences précises", label="Optimisation + fréquences DFT (PySCF)", label_en="DFT optimisation and harmonic frequencies", difficulty=5, needs=("pyscf",),
        # Le récepteur n'est préparé QU'UNE FOIS et réutilisé pour toute la série : ce qui reste est le
        # docking lui-même, de l'ordre de la minute par molécule aux réglages par défaut. Annoncer des
        # heures faisait renoncer à un criblage parfaitement faisable dans l'après-midi.
        cost="de l'ordre de la minute par molécule (la cible n'est préparée qu'une fois)",
        help="Même chose au niveau DFT. À mettre en toute fin de chaîne, sur le petit nombre de molécules qui ont "
             "survécu aux filtres rapides.",
        metrics=[Metric("dft_energy", "Énergie (Eh)", "Eh", None, None),
                 Metric("dft_gibbs", "Énergie libre G (Eh)", "Eh", None, None),
                 Metric("n_imag", "Fréquences imaginaires", "", None, 0.0, integer=True)],
        params=[Param("level", "Niveau", "int", 2, maximum=20,
                      help="indice dans la liste des niveaux PySCF (2 = B3LYP-D3BJ/def2-SVP)"),
                Param("solvent", "Milieu", "text", "Air"),
                Param("pcm", "Modèle de solvatation", "choice", "C-PCM",
                      choices=("C-PCM", "IEF-PCM", "COSMO", "ddCOSMO")),
                Param("freq", "Calculer les fréquences", "bool", True),
                Param("cores", "Cœurs par molécule", "int", 2, minimum=1, maximum=128)]),
    BlockDef(
        kind="dock",
        short="Docking", purpose="affinité pour le récepteur", label="Docking (AutoDock Vina)", label_en="molecular docking with AutoDock Vina", difficulty=5, needs=("vina", "meeko", "pdbfixer"),
        cost="dizaines de secondes à minutes par molécule et par cible",
        help="Docke chaque molécule survivante sur une ou plusieurs cibles. La graine est enregistrée dans le code de "
             "calcul : le criblage est reproductible à l'identique.",
        metrics=[Metric("dock_score", "Meilleur score (kcal/mol)", "kcal/mol", None, -7.0),
                 Metric("dock_poses", "Poses gardées", "", None, None, integer=True)],
        params=[Param("targets", "Cibles (codes PDB ou fichiers, séparés par « ; »)", "text", ""),
                Param("exhaustiveness", "Exhaustiveness", "int", 8, minimum=1, maximum=100),
                Param("n_poses", "Poses", "int", 9, minimum=1, maximum=30),
                Param("box", "Taille de boîte (Å)", "float", 20.0, minimum=8.0, maximum=60.0),
                Param("ph", "pH de protonation", "float", 7.4, minimum=0.0, maximum=14.0),
                Param("seed", "Graine (0 = tirée et notée)", "int", 0, maximum=2_000_000_000),
                Param("keep_water", "Garder l'eau", "bool", False),
                Param("metals", "Métaux gardés (ex. ZN;MG)", "text", ""),
                Param("cpu", "Cœurs", "int", 4, minimum=1, maximum=64)]),
    BlockDef(
        kind="protonation",
        short="Protonation", purpose="forme majoritaire au pH", label="États de protonation et tautomère au pH",
        label_en="protonation and tautomer states at a given pH", difficulty=2,
        cost="quelques millisecondes par molécule", filters=False,
        help="Met chaque molécule sous la forme qu'elle a VRAIMENT au pH choisi : acides déprotonés, bases "
             "protonées, et tautomère canonique. C'est la forme qui est ensuite dockée et décrite. Les pKa sont "
             "tabulés par famille chimique — un acide carboxylique, une amine aliphatique, un imidazole — et non "
             "calculés : la question posée est binaire (à ce pH, ce groupe est-il chargé ?) et la réponse ne change "
             "pas dans l'incertitude, sauf tout près du pKa, où la molécule est signalée plutôt que tranchée.",
        metrics=[Metric("charge_ph", "Charge nette au pH", "", None, None, integer=True,
                        help="Somme des charges formelles après application des règles de pKa par famille. Un acide carboxylique donne −1 au-dessus de pH 4,2 ; une amine aliphatique +1 au-dessous de pH 10."),
                 Metric("n_tautomeres", "Tautomères dénombrés", "", None, None, integer=True,
                        help="Nombre de formes tautomères dénombrées par RDKit. La forme retenue est le tautomère canonique ; ce compte dit seulement combien d'autres existent — plus il est élevé, plus le choix de la forme compte pour le docking.")],
        params=[Param("ph", "pH", "float", 7.4, minimum=0.0, maximum=14.0),
                Param("tautomere", "Prendre aussi le tautomère canonique", "bool", True),
                Param("remplacer", "Utiliser cette forme pour la suite de la chaîne", "bool", True,
                      help="décoché, la forme au pH est seulement notée dans une colonne")]),
    BlockDef(
        kind="admet",
        short="ADMET", purpose="devenir : règles publiées", label="Descripteurs et règles ADMET",
        label_en="ADMET descriptors and published rules", difficulty=2,
        cost="quelques millisecondes par molécule",
        help="Descripteurs et <b>règles publiées</b>, chacune citable : Lipinski, Veber, Ghose, Egan, Muegge, "
             "règle de trois, « lead-likeness », QED, solubilité estimée par l'équation ESOL de Delaney, logD au pH, "
             "et les catalogues d'alertes structurales BRENK, NIH et PAINS. "
             "<b>Ce ne sont pas des prédictions au sens des modèles appris.</b> Une règle dit pourquoi elle écarte ; "
             "un modèle entraîné sur une autre chimie que la vôtre se trompe sans le dire. Coche « filtrer » sur une "
             "grandeur pour en faire une condition.",
        metrics=[Metric("qed", "QED (attrait pharmaceutique, 0–1)", "", 0.3, None,
                        help="Score QED de Bickerton (2012) : combine huit descripteurs — masse, logP, polarité, donneurs, accepteurs, cycles aromatiques, rotables, alertes — en une note de 0 à 1 par une moyenne géométrique de fonctions de désirabilité ajustées sur des médicaments commercialisés. Une note élevée dit « ressemble à un médicament oral », pas « sera actif »."),
                 Metric("logs_esol", "log S estimé (ESOL)", "log mol/L", -6.0, None,
                        help="Équation ESOL de Delaney (2004), une régression publiée sur 2 874 composés : logS = 0,16 − 0,63·clogP − 0,0062·MW + 0,066·rotables − 0,74·(fraction d'atomes aromatiques). Quatre descripteurs, pas de modèle appris : estimation grossière, reproductible et vérifiable ""ligne à ligne."),
                 Metric("logd_ph", "logD au pH", "", None, None,
                        help="logP corrigé de la charge nette au pH : une unité de log retirée par charge. C'est la correction la plus simple qui soit, et elle ne prétend à rien de plus — elle évite seulement de présenter le logP d'une forme neutre pour une molécule qui est ionisée au pH du test. Exige la brique « Protonation » en amont pour connaître la charge."),
                 Metric("fsp3", "Fraction de carbones sp³", "", None, None,
                        help="Proportion de carbones hybridés sp³ parmi tous les carbones "
                             "(RDKit). Mesure le caractère « tridimensionnel » d'une molécule : "
                             "une valeur basse signale un composé plat, souvent moins soluble "
                             "et plus promiscue."),
                 Metric("molar_refractivity", "Réfractivité molaire", "", None, None,
                        help="Réfractivité molaire de Crippen et Wildman (1999), somme de contributions atomiques. Approche le volume polarisable ; elle figure dans le filtre de Ghose, borné à 40–130."),
                 Metric("stereocentres", "Centres stéréogènes", "", None, None, integer=True,
                        help="Centres chiraux comptés par RDKit, attribués ou non. Un composé "
                             "à plusieurs centres non attribués demandera une séparation ou une "
                             "synthèse stéréosélective : c'est un coût réel, pas une propriété."),
                 Metric("lipinski_violations", "Violations de Lipinski", "", None, 1.0, integer=True,
                        help="Règle de cinq (Lipinski, 1997) : MW ≤ 500, logP ≤ 5, donneurs ≤ 5, accepteurs ≤ 10. On compte les conditions enfreintes plutôt que de trancher, parce qu'une violation est tolérée en pratique et que la règle décrit l'absorption orale, pas l'activité."),
                 Metric("veber_violations", "Violations de Veber", "", None, 1.0, integer=True,
                        help="Veber (2002) : rotables ≤ 10 et TPSA ≤ 140 Å². Deux descripteurs liés à la biodisponibilité orale chez le rat, mesurée sur 1 100 composés."),
                 Metric("ghose_violations", "Violations de Ghose", "", None, None, integer=True,
                        help="Ghose (1999) : 160 ≤ MW ≤ 480, −0,4 ≤ logP ≤ 5,6, 20 ≤ atomes lourds ≤ 70, 40 ≤ réfractivité ≤ 130. Un intervalle, et non un plafond : trop petit compte aussi."),
                 Metric("egan_violations", "Violations d'Egan", "", None, None, integer=True,
                        help="Egan (2000) : TPSA ≤ 131,6 Å² et −1 ≤ logP ≤ 5,88, deux bornes tirées d'un modèle de l'absorption intestinale passive."),
                 Metric("muegge_violations", "Violations de Muegge", "", None, None, integer=True,
                        help="Muegge (2001), sept conditions : 200 ≤ MW ≤ 600, −2 ≤ logP ≤ 5, TPSA ≤ 150 Å², cycles ≤ 7, donneurs ≤ 5, accepteurs ≤ 10, rotables ≤ 15."),
                 Metric("ro3_violations", "Violations de la règle de trois", "", None, None, integer=True,
                        help="Règle de trois (Congreve, 2003), pour les FRAGMENTS : MW ≤ 300, logP ≤ 3, donneurs ≤ 3, accepteurs ≤ 3, rotables ≤ 3. Sans objet si tu cribles des composés entiers."),
                 Metric("leadlike_violations", "Violations de « lead-likeness »", "", None, None, integer=True,
                        help="Tête de série : 250 ≤ MW ≤ 350, logP ≤ 3,5, rotables ≤ 7. Plus serré que Lipinski, à dessein : un composé optimisé grossit, donc on part plus petit."),
                 Metric("bbb_likely", "Franchit probablement la barrière hémato-encéphalique", "", None, None, integer=True,
                        help="CE N'EST PAS UNE PRÉDICTION, c'est un seuil sur quatre descripteurs : TPSA ≤ 90 Å², MW ≤ 450, donneurs ≤ 3 et 1 ≤ logP ≤ 4. Ces bornes viennent des intervalles observés chez les médicaments du système nerveux central (Egan, Lanevskij et les travaux sur le CNS MPO). Elles décrivent une tendance de population : une molécule qui les respecte n'entrera pas forcément dans le cerveau, et le transport actif — notamment l'efflux par la P-glycoprotéine, que AUCUN de ces quatre nombres ne voit — suffit à exclure un composé par ailleurs conforme."),
                 Metric("alertes_total", "Alertes structurales", "", None, None, integer=True,
                        help="Nombre de motifs reconnus par les catalogues choisis : BRENK (fonctions indésirables en tête de série), NIH (motifs réactifs ou perturbateurs de dosage), PAINS (Baell et Holloway, 2010 — composés qui ressortent actifs dans des essais sans rapport). Une alerte est un signalement à vérifier, pas une condamnation.")],
        params=[Param("ph", "pH pour le logD", "float", 7.4, minimum=0.0, maximum=14.0),
                Param("alertes", "Catalogues d'alertes", "choice", "BRENK+NIH+PAINS",
                      choices=("BRENK+NIH+PAINS", "BRENK", "NIH", "PAINS", "aucun"))]),
    BlockDef(
        kind="tanimoto",
        short="Similarité", purpose="proche d'une référence", label="Similarité de Tanimoto à une référence",
        label_en="Tanimoto similarity to reference compounds", difficulty=2,
        cost="quelques millisecondes par molécule",
        help="Compare chaque molécule à une ou plusieurs références, par empreinte circulaire de Morgan. "
             "La valeur gardée est la <b>plus forte</b> similarité, et la référence qui la porte est notée. "
             "Sert dans les deux sens : garder ce qui ressemble à un composé actif connu (borne minimale), ou au "
             "contraire écarter les analogues trop proches de ce qu'on a déjà (borne maximale).",
        metrics=[Metric("tanimoto_max", "Similarité maximale", "", None, None,
                        help="Plus forte similarité de Tanimoto aux références, sur empreinte circulaire de Morgan (rayon et taille réglables). 1 signifie empreintes identiques — pas forcément molécules identiques, deux structures pouvant partager tous leurs environnements.")],
        params=[Param("references", "Références (SMILES séparés par « ; »)", "text", "",
                      help="chaque référence peut être écrite « nom=SMILES » pour être nommée dans le résultat"),
                Param("fichier", "…ou fichier CSV de références (ID, SMILES)", "text", ""),
                Param("rayon", "Rayon de Morgan", "int", 2, minimum=1, maximum=4),
                Param("bits", "Taille de l'empreinte", "int", 2048, minimum=256, maximum=8192)]),
    BlockDef(
        kind="diversity",
        short="Diversité", purpose="répartit dans l'espace chimique", label="Tri par diversité physico-chimique",
        label_en="physicochemical diversity binning", difficulty=1, filters=False, unique=True,
        cost="instantané — le tri porte sur le lot entier, pas molécule par molécule",
        help="Chaque molécule a trois nombres : sa masse molaire, son logP et sa TPSA. Ces trois nombres la "
             "placent en un point d'un espace à trois dimensions — c'est le cube du schéma. On découpe ce cube "
             "en petits cubes réguliers, et <b>on ne garde qu'un petit nombre de molécules par petit cube</b> : "
             "les autres sont écartées, si serrées soient-elles autour d'un bon score.<br><br>"
             "<b>Pourquoi.</b> Garder « les mille meilleures » d'un criblage donne mille analogues du même "
             "squelette : le score récompense une famille, et la liste finale n'explore rien. Sur le schéma, "
             "cela revient à prendre tous les points d'un seul petit cube en laissant les autres vides. Le tri "
             "force la variété là où elle compte — ce qu'on peut formuler, doser et faire entrer dans une "
             "cellule.<br><br>"
             "<b>Tu règles la largeur d'un petit cube</b>, pas ses bornes : « 50 g/mol », « 0,5 unité de logP », "
             "« 10 Å² ». Une largeur se dit en une fois, se comprend sans tableau, et découpe n'importe quelle "
             "chimiothèque de la même façon — là où une liste de bornes posée sur des fragments n'a plus de sens "
             "sur des composés entiers. Le bouton « Combien en reste-t-il ? » montre en même temps les repères de "
             "ton lot (minimum, quartiles, maximum) pour choisir ces largeurs en connaissance de cause.",
        illustration="cube_diversite",
        metrics=[Metric("case_mw", "Case de masse molaire", "", None, None, integer=True),
                 Metric("case_logp", "Case de logP", "", None, None, integer=True),
                 Metric("case_tpsa", "Case de TPSA", "", None, None, integer=True)],
        params=[Param("largeur_mw", "Largeur d'une case en masse molaire (g/mol)", "float", 50.0,
                      minimum=1.0, maximum=1000.0),
                Param("largeur_logp", "Largeur d'une case en logP", "float", 0.5,
                      minimum=0.05, maximum=10.0),
                Param("largeur_tpsa", "Largeur d'une case en TPSA (Å²)", "float", 10.0,
                      minimum=1.0, maximum=300.0),
                Param("par_case", "Molécules gardées par case", "int", 5, minimum=1, maximum=10_000),
                Param("column", "Choisir les meilleures d'après", "column", "",
                      help="laissé vide, le choix dans une case est tiré au sort avec une graine fixe, "
                           "donc reproductible"),
                Param("meilleur_grand", "Une valeur plus GRANDE est meilleure", "bool", False),
                Param("seed", "Graine du tirage", "int", 2026, maximum=2_000_000_000)]),
    BlockDef(
        kind="pharmacophore",
        short="Pharmacophore", purpose="exige une géométrie", label="Filtre pharmacophorique (distances 3D)",
        label_en="3D pharmacophore distance filter", difficulty=3,
        cost="dixièmes de seconde par molécule : il faut engendrer des conformères",
        help="Exige des caractéristiques — cycle aromatique, donneur, accepteur, hydrophobe, chargé positivement "
             "ou négativement — <b>et des distances entre elles</b>. Exemple : « Aromatic–Acceptor entre 4 et 7 Å ». "
             "Les contraintes sont vérifiées sur un <b>même</b> conformère : exiger deux distances mesurées sur "
             "deux formes différentes n'aurait aucun sens, puisque la molécule ne peut pas adopter les deux à la "
             "fois. Une molécule passe dès qu'un conformère satisfait tout.",
        metrics=[Metric("pharmacophore_ok", "Satisfait le pharmacophore", "", 1.0, None, integer=True,
                        help="1 si AU MOINS UN conformère satisfait TOUTES les contraintes de distance à la fois. Les conformères sont engendrés par ETKDGv3 avec la graine indiquée, donc le résultat est reproductible ; en demander davantage rend le filtre plus permissif, pas plus juste.")],
        params=[Param("contraintes", "Contraintes (A-B:dmin-dmax, séparées par « ; »)", "text",
                      "Aromatic-Acceptor:4.0-7.0",
                      help="familles : Aromatic, Donor, Acceptor, Hydrophobe, PosIonizable, NegIonizable"),
                Param("n_conformeres", "Conformères essayés", "int", 10, minimum=1, maximum=200),
                Param("seed", "Graine", "int", 2026, maximum=2_000_000_000),
                Param("drop", "Écarter celles qui ne satisfont pas", "bool", True)]),
    BlockDef(
        kind="rank",
        short="Classement", purpose="garde les N meilleures", label="Classer et garder les N meilleures", label_en="ranking and truncation", difficulty=1, filters=False,
        cost="instantané",
        help="Trie les molécules restantes sur une colonne et n'en garde que les N premières. À placer juste avant un "
             "bloc coûteux.",
        params=[Param("column", "Colonne de tri", "column", "dock_score",
                      help="La liste ne propose que les colonnes réellement produites par les blocs "
                           "placés avant celui-ci."),
                Param("ascending", "Ordre croissant (coche pour un score plus bas = meilleur)", "bool", True),
                Param("keep", "Nombre gardé (0 = toutes)", "int", 100, maximum=1_000_000)]),
]

BY_KIND: Dict[str, BlockDef] = {b.kind: b for b in BLOCKS}


def columns_before(pipeline: Sequence[Dict], index: int) -> List[str]:
    """Colonnes disponibles à l'étape `index` : celles que produisent les blocs qui la PRÉCÈDENT.

    Le critère de tri était un champ libre. Taper « logP » quand la colonne s'appelle « logp » ne lève
    aucune erreur : le tri ne trouve simplement aucune valeur, garde tout, et le criblage continue comme
    si de rien n'était. On ne s'en aperçoit qu'à la fin, devant un classement qui n'a pas eu lieu.
    Proposer la liste supprime la question : on ne peut plus désigner une colonne qui n'existe pas.
    """
    out: List[str] = ["ID", "SMILES"]
    for k, blk in enumerate(pipeline):
        if k >= index:
            break
        d = BY_KIND.get(blk.get("kind", ""))
        if d is None:
            continue
        chosen = set(blk.get("metrics") or [])
        for mdef in d.metrics:
            if (not chosen or mdef.key in chosen) and mdef.key not in out:
                out.append(mdef.key)
    return out


def default_block(kind: str) -> Dict:
    """Bloc prêt à l'emploi : paramètres par défaut, aucune grandeur cochée (sauf l'essentiel), aucun filtre actif."""
    d = BY_KIND[kind]
    chosen = [m.key for m in d.metrics]
    if kind == "physchem":
        chosen = ["mw", "logp", "tpsa", "hbd", "hba", "rotatable"]
    return {"kind": kind,
            "params": {p.key: p.default for p in d.params},
            "metrics": chosen,
            "filters": {}}            # {clé : {"on": bool, "min": float|None, "max": float|None}}


def brick_lines(block: Dict) -> List[str]:
    """Tout ce qui doit être ÉCRIT SUR la brique : réglages, grandeurs calculées, restrictions.

    L'idée est qu'une capture d'écran du canevas suffise à décrire la stratégie de criblage dans une figure : la
    valeur de chaque paramètre, la graine, les bornes min/max de chaque filtre. Rien d'important ne reste caché
    dans un panneau latéral.
    """
    d = BY_KIND[block["kind"]]
    lines: List[str] = []
    for prm in d.params:
        v = (block.get("params") or {}).get(prm.key, prm.default)
        if v in ("", None):
            continue
        if prm.kind == "bool":
            lines.append(("☑ " if v else "☐ ") + _tr(prm.label))
            continue
        txt = str(v)
        if prm.key == "path":
            txt = txt.replace("\\", "/").split("/")[-1] or txt
        if isinstance(v, float):
            txt = f"{v:g}"
        lines.append("%s : %s" % (_tr(prm.label), txt))
    chosen = list(block.get("metrics") or [])
    if chosen:
        names = {m.key: _tr(m.label) for m in d.metrics}
        lines.append(_tr("calcule :") + " " + ", ".join(names.get(k, k) for k in chosen))
    for k, f in (block.get("filters") or {}).items():
        if not f.get("on"):
            continue
        names = {m.key: _tr(m.label) for m in d.metrics}
        lo = "" if f.get("min") is None else "%g ≤ " % float(f["min"])
        hi = "" if f.get("max") is None else " ≤ %g" % float(f["max"])
        lines.append(_tr("filtre :") + " " + "%s%s%s" % (lo, names.get(k, k), hi))
    return lines


def describe(block: Dict) -> str:
    """Résumé d'un bloc, affiché sur la pièce du puzzle."""
    d = BY_KIND[block["kind"]]
    bits = []
    for k, v in (block.get("params") or {}).items():
        if v in ("", None, False):
            continue
        bits.append(f"{k}={v}")
    for k, f in (block.get("filters") or {}).items():
        if not f.get("on"):
            continue
        lo = "" if f.get("min") is None else f"{f['min']:g} ≤ "
        hi = "" if f.get("max") is None else f" ≤ {f['max']:g}"
        bits.append(f"{lo}{k}{hi}")
    return d.label + ((" — " + ", ".join(bits)) if bits else "")


# --------------------------------------------------------------------------- exemples de motifs SMARTS
# Motifs courants, vérifiés par un test : chacun doit se compiler et reconnaître la molécule d'exemple donnée.
SMARTS_EXAMPLES = [
    ("Cycle benzénique", "c1ccccc1", "benzène, toluène…", "Cc1ccccc1"),
    ("N'importe quel cycle aromatique", "a1aaaaa1", "pyridine, benzène, thiophène fusionné…", "c1ccncc1"),
    ("Alcool (OH sur carbone sp3)", "[CX4][OX2H]", "éthanol", "CCO"),
    ("Phénol", "c[OX2H]", "paracétamol", "CC(=O)Nc1ccc(O)cc1"),
    ("Amine primaire aliphatique", "[NX3;H2;!$(NC=O)]", "éthylamine", "CCN"),
    ("Amide", "[NX3][CX3](=[OX1])", "paracétamol", "CC(=O)Nc1ccc(O)cc1"),
    ("Acide carboxylique", "[CX3](=O)[OX2H1]", "acide acétique", "CC(=O)O"),
    ("Ester", "[CX3](=O)[OX2H0][#6]", "acétate d'éthyle", "CCOC(C)=O"),
    ("Halogène", "[F,Cl,Br,I]", "chlorobenzène", "Clc1ccccc1"),
    ("Nitro", "[$([NX3](=O)=O),$([NX3+](=O)[O-])]", "nitrobenzène", "O=[N+]([O-])c1ccccc1"),
    ("Sulfonamide", "[SX4](=[OX1])(=[OX1])([NX3])", "sulfanilamide", "Nc1ccc(S(N)(=O)=O)cc1"),
    ("Pipérazine", "C1CNCCN1", "beaucoup de médicaments", "C1CNCCN1"),
    ("Cycle à 3 atomes (tension)", "[r3]", "cyclopropane", "C1CC1"),
    ("Liaison triple", "[#6]#[#6]", "propyne", "CC#C"),
    ("Michael (accepteur α,β-insaturé)", "[CX3]=[CX3][CX3]=[OX1]", "méthylvinylcétone", "C=CC(C)=O"),
]
