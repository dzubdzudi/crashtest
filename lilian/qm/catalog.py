"""Catalogue des niveaux de théorie : fonctionnelles et bases CHOISIES SÉPARÉMENT.

Jusqu'ici Lilian proposait des couples tout faits (« B3LYP-D3BJ / def2-TZVP »). C'était commode pour
démarrer, mais cela interdisait tout ce qui n'était pas prévu : impossible de garder B3LYP en passant à
cc-pVTZ, impossible d'essayer une base de Pople. Les deux listes sont donc indépendantes, comme dans les
logiciels de chimie quantique habituels, et c'est le couple formé qui définit le calcul.

Une méthode semi-empirique (GFN-FF, GFN1, GFN2) porte SA PROPRE base, minimale et non modifiable : la
liste des bases n'a alors aucun sens et doit être grisée, pas seulement ignorée. L'attribut `basis_free`
le dit explicitement plutôt que de laisser l'interface le deviner.

Les notes disent ce que chaque entrée vaut et ce qu'elle coûte. Elles sont écrites pour quelqu'un qui
choisit un niveau de théorie, pas pour un manuel : à quoi ça sert, et le piège le plus courant.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

def _tr(s):
    """Traduit une PARTIE d'une raison construite mot à mot."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s



@dataclass(frozen=True)
class Functional:
    key: str                     # identifiant passé au moteur
    name: str                    # ce qui s'affiche
    family: str                  # entête de groupe dans la liste
    engine: str                  # "xtb" ou "pyscf"
    cost: int                    # 1 (instantané) à 5 (très coûteux)
    d3: bool = False             # correction de dispersion D3(BJ) à ajouter
    basis_free: bool = False     # la méthode porte sa propre base : la liste des bases est sans objet
    note: str = ""


@dataclass(frozen=True)
class Basis:
    key: str
    name: str
    family: str
    cost: int                    # 1 (minimale) à 5 (très grande)
    note: str = ""


# --------------------------------------------------------------------------------------- fonctionnelles
FUNCTIONALS: List[Functional] = [
    # ---- semi-empirique : pas de base à choisir
    Functional("gfnff", "GFN-FF", "Semi-empirique (xtb)", "xtb", 1, basis_free=True,
               note="Champ de forces générique. Pré-optimisation de très grosses structures ; aucune "
                    "grandeur électronique."),
    Functional("gfn1", "GFN1-xTB", "Semi-empirique (xtb)", "xtb", 1, basis_free=True,
               note="Hamiltonien serré semi-empirique. Géométries correctes en une fraction de seconde."),
    Functional("gfn2", "GFN2-xTB", "Semi-empirique (xtb)", "xtb", 1, basis_free=True,
               note="La référence xtb actuelle : géométries, charges et fréquences approchées très vite. "
                    "Ne donne ni orbitales canoniques exploitables ni carte ESP."),

    # ---- Hartree-Fock et post-HF
    Functional("hf", "HF (Hartree–Fock)", "Fonction d'onde", "pyscf", 2,
               note="Aucune corrélation électronique, aucune dispersion. Utile comme point de départ ou "
                    "comme référence, rarement comme résultat."),
    Functional("mp2", "MP2", "Fonction d'onde", "pyscf", 4,
               note="Corrélation au second ordre, dispersion incluse par la méthode. Coût élevé et "
                    "très sensible à la taille de la base."),
    Functional("ccsd", "CCSD", "Fonction d'onde", "pyscf", 5,
               note="Coûteux. Réservé aux petites molécules servant de référence."),
    Functional("ccsd(t)", "CCSD(T)", "Fonction d'onde", "pyscf", 5,
               note="« Étalon-or » pour les énergies, sur de très petits systèmes seulement."),

    # ---- GGA
    Functional("pbe", "PBE", "GGA", "pyscf", 2, d3=True,
               note="GGA de référence, rapide. Géométries convenables, énergies moyennes."),
    Functional("revpbe", "revPBE", "GGA", "pyscf", 2, d3=True,
               note="Variante de PBE souvent préférée pour l'adsorption et les liaisons hydrogène."),
    Functional("blyp", "BLYP", "GGA", "pyscf", 2, d3=True,
               note="GGA classique. Sans D3 elle sous-estime fortement les interactions faibles."),
    Functional("bp86", "BP86", "GGA", "pyscf", 2, d3=True,
               note="Historiquement employée pour les fréquences de vibration et les métaux."),

    # ---- méta-GGA
    Functional("tpss", "TPSS", "Méta-GGA", "pyscf", 3, d3=True,
               note="Méta-GGA sans paramètre empirique ajusté."),
    Functional("scan", "SCAN", "Méta-GGA", "pyscf", 3, d3=True,
               note="Méta-GGA moderne, précise mais numériquement exigeante : demande une grille fine."),
    Functional("r2scan", "r²SCAN", "Méta-GGA", "pyscf", 3, d3=True,
               note="Version régularisée de SCAN, bien plus stable numériquement. Attention : ce n'est "
                    "PAS r²SCAN-3c, dont la correction gCP n'est pas disponible ici."),

    # ---- hybrides
    Functional("b3lyp", "B3LYP", "Hybride", "pyscf", 3, d3=True,
               note="L'hybride la plus utilisée en chimie organique. Avec D3(BJ), un excellent point de "
                    "départ pour presque tout."),
    Functional("pbe0", "PBE0", "Hybride", "pyscf", 3, d3=True,
               note="Hybride sans paramètre ajusté. Très bonne pour les écrans RMN et les énergies."),
    Functional("tpssh", "TPSSh", "Hybride", "pyscf", 4, d3=True,
               note="Méta-hybride à faible taux d'échange exact : utile pour les complexes de métaux "
                    "de transition."),
    Functional("m06-2x", "M06-2X", "Hybride", "pyscf", 4,
               note="Méta-hybride pour la cinétique et le non-covalent. NE PAS ajouter de D3 : la "
                    "fonctionnelle en contient déjà une part."),
    Functional("bhandhlyp", "BHandHLYP", "Hybride", "pyscf", 3, d3=True,
               note="Fort taux d'échange exact. Parfois employée pour les états excités et les radicaux."),

    # ---- séparation de portée
    Functional("wb97x", "ωB97X", "Séparation de portée", "pyscf", 4, d3=True,
               note="Très bonne sur les interactions faibles et les transferts de charge. Le « D » de "
                    "ωB97X-D désigne une dispersion D2 qui n'existe pas dans PySCF : on ajoute D3(BJ)."),
    Functional("cam-b3lyp", "CAM-B3LYP", "Séparation de portée", "pyscf", 4, d3=True,
               note="Le choix habituel pour la TDDFT : corrige l'effondrement de B3LYP sur les états à "
                    "transfert de charge."),
    Functional("lc-blyp", "LC-BLYP", "Séparation de portée", "pyscf", 4, d3=True,
               note="Séparation de portée stricte. Comportement correct à longue distance."),
]

FUNCTIONAL_BY_KEY: Dict[str, Functional] = {f.key: f for f in FUNCTIONALS}

# --------------------------------------------------------------------------------------------- bases
BASES: List[Basis] = [
    Basis("sto-3g", "STO-3G", "Minimale", 1,
          "Minimale. Pour un essai instantané ou un dessin de départ, jamais pour un résultat."),
    Basis("3-21g", "3-21G", "Pople", 1, "Très petite. Dépannage uniquement."),
    Basis("6-31g", "6-31G", "Pople", 2, "Double-zêta sans polarisation."),
    Basis("6-31g*", "6-31G(d)", "Pople", 2,
          "Double-zêta polarisée : le minimum raisonnable pour une géométrie organique."),
    Basis("6-31g**", "6-31G(d,p)", "Pople", 2, "Polarisation aussi sur les hydrogènes."),
    Basis("6-31+g*", "6-31+G(d)", "Pople", 3,
          "Fonctions diffuses : indispensables pour les anions et les paires libres."),
    Basis("6-311g**", "6-311G(d,p)", "Pople", 3, "Triple-zêta polarisée."),
    Basis("6-311+g**", "6-311+G(d,p)", "Pople", 4, "Triple-zêta polarisée et diffuse."),

    Basis("def2-svp", "def2-SVP", "Ahlrichs (def2)", 2,
          "Double-zêta polarisée. Le compromis courant pour optimiser."),
    Basis("def2-svpd", "def2-SVPD", "Ahlrichs (def2)", 3, "def2-SVP avec fonctions diffuses."),
    Basis("def2-tzvp", "def2-TZVP", "Ahlrichs (def2)", 4,
          "Triple-zêta polarisée. La base de référence pour une énergie en chimie organique."),
    Basis("def2-tzvpp", "def2-TZVPP", "Ahlrichs (def2)", 4, "Polarisation renforcée."),
    Basis("def2-tzvpd", "def2-TZVPD", "Ahlrichs (def2)", 5,
          "Triple-zêta diffuse : anions, polarisabilités, états excités."),
    Basis("def2-qzvp", "def2-QZVP", "Ahlrichs (def2)", 5, "Quadruple-zêta. Très coûteuse."),

    Basis("cc-pvdz", "cc-pVDZ", "Dunning (cc)", 2, "Double-zêta corrélation-consistante."),
    Basis("cc-pvtz", "cc-pVTZ", "Dunning (cc)", 4,
          "Triple-zêta. Le choix habituel avec les méthodes post-HF."),
    Basis("cc-pvqz", "cc-pVQZ", "Dunning (cc)", 5, "Quadruple-zêta : extrapolation à la limite de base."),
    Basis("aug-cc-pvdz", "aug-cc-pVDZ", "Dunning (cc)", 3, "Augmentée de fonctions diffuses."),
    Basis("aug-cc-pvtz", "aug-cc-pVTZ", "Dunning (cc)", 5,
          "Augmentée triple-zêta : la base des propriétés électriques et des états excités."),

    Basis("pcseg-1", "pcseg-1", "Spécialisées", 2, "Famille optimisée pour les propriétés RMN."),
    Basis("pcseg-2", "pcseg-2", "Spécialisées", 4, "pcseg triple-zêta : écrans RMN de bonne qualité."),
    Basis("ma-def2-svp", "ma-def2-SVP", "Spécialisées", 3,
          "def2-SVP « minimalement augmentée » : l'effet des diffuses pour une fraction du coût."),
]

BASIS_BY_KEY: Dict[str, Basis] = {b.key: b for b in BASES}

DEFAULT_FUNCTIONAL = "b3lyp"
DEFAULT_BASIS = "def2-svp"


# ------------------------------------------------------------------------------------------ mots-clés
@dataclass(frozen=True)
class Keyword:
    key: str
    label: str                       # texte court porté par l'icône
    title: str                       # nom complet
    note: str
    task: str = ""                   # tâche du moteur, quand ce mot-clé en désigne une
    unlocks: Tuple[str, ...] = ()    # ce que le résultat permettra de voir
    excludes: Tuple[str, ...] = ()   # mots-clés incompatibles
    needs_pyscf: bool = False


#: Ce qu'on pourra regarder après coup, et le mot-clé qui l'apporte.
VIEWABLE = {
    "orbitals": "Orbitales moléculaires",
    "esp": "Carte ESP",
    "fukui": "Fukui (lobes f⁺ f⁻)",
    "ir": "Spectre IR",
    "qtaim": "QTAIM (points critiques)",
    "nmr": "Spectre RMN",
    "charges": "Charges atomiques",
    "uv": "Spectre UV-visible",
    "geom": "Géométrie optimisée",
}

KEYWORDS: List[Keyword] = [
    Keyword("sp", "SP", "Point simple",
            "Énergie à la géométrie actuelle, sans rien déplacer. Le calcul le plus court.",
            task="sp", unlocks=("charges", "orbitals", "qtaim"),
            excludes=("opt", "optts")),
    Keyword("opt", "Opt", "Optimisation de géométrie",
            "Descend jusqu'au minimum le plus proche. À faire avant toute propriété qui se veut "
            "comparable à l'expérience.",
            task="opt", unlocks=("geom", "charges", "orbitals", "qtaim"),
            excludes=("sp", "optts")),
    Keyword("optts", "OptTS", "Optimisation d'état de transition",
            "Monte vers le point selle au lieu de descendre. Demande une géométrie de départ déjà "
            "proche du col, et doit TOUJOURS être suivie de Freq : un vrai état de transition a "
            "exactement une fréquence imaginaire — Lilian le vérifie et le dit. Disponible aussi en "
            "GFN2 : la hessienne coûte 6N gradients, ce qui prend des secondes au lieu d'heures, et "
            "l'on peut donc chercher un col, le vérifier et descendre son chemin de réaction avant "
            "d'engager un calcul DFT. Un col GFN2 donne la topologie du chemin, pas une barrière de "
            "référence.",
            task="optts", unlocks=("geom", "charges", "orbitals"),
            excludes=("sp", "opt")),
    Keyword("neb", "NEB", "Chemin de moindre énergie entre deux minima",
            "Part du réactif ET du produit, et cherche le chemin de moindre énergie qui les relie "
            "— donc le col entre eux. C'est l'outil à employer quand on connaît les deux bouts et "
            "qu'on cherche ce qu'il y a au milieu : il donne un col APPROCHÉ, à resserrer ensuite "
            "par OptTS. Le produit se choisit dans un fichier au moment du lancement. Chaque cycle "
            "coûte un gradient par image, ce que GFN2 rend abordable.",
            task="neb", unlocks=("geom",), excludes=("sp", "opt", "optts")),
    Keyword("irc", "IRC", "Chemin de réaction intrinsèque",
            "Part d'un col déjà trouvé et descend des DEUX côtés, pour voir à quels minima il mène. "
            "C'est la vérification qui compte : une fréquence imaginaire dit qu'on est sur un col, "
            "l'IRC dit sur le col de quelle réaction. La géométrie affichée doit donc être celle "
            "d'un état de transition. La hessienne de départ coûte 6N gradients.",
            task="irc", unlocks=("geom",), excludes=("sp", "opt", "optts")),
    Keyword("freq", "Freq", "Fréquences de vibration",
            "Dérivées secondes : spectre infrarouge, énergie de point zéro, et vérification de la "
            "nature du point trouvé (aucune fréquence imaginaire pour un minimum, une seule pour un "
            "état de transition).",
            unlocks=("ir",)),
    Keyword("nmr", "NMR", "Déplacements chimiques (GIAO)",
            "Écrans RMN ¹H et ¹³C par la méthode GIAO. Demande une géométrie optimisée pour avoir un "
            "sens, et une base correcte : avec une base minimale les valeurs sont fantaisistes.",
            unlocks=("nmr",), needs_pyscf=True),
    Keyword("esp", "ESP", "Potentiel électrostatique",
            "Carte du potentiel sur la surface d'isodensité : où la molécule est riche et où elle est "
            "pauvre en électrons. Disponible aussi en GFN2, et c'est là qu'elle est la plus utile : "
            "la fonction d'onde arrive en une fraction de seconde et le potentiel se calcule par "
            "convolution de Fourier, si bien que la carte est là presque aussitôt. Moins exacte "
            "qu'une carte DFT, mais elle situe correctement les régions riches et pauvres.",
            unlocks=("esp",)),
    Keyword("fukui", "Fukui", "Fonctions de Fukui",
            "Trois calculs (N, N+1, N−1) pour situer les sites nucléophiles et électrophiles. En "
            "semi-empirique on obtient les indices condensés par atome, en DFT les lobes volumiques.",
            unlocks=("fukui", "charges")),
    Keyword("tddft", "TDDFT", "États excités (TD-DFT)",
            "Énergies et forces d'oscillateur des premières transitions : spectre UV-visible. "
            "Préférez une fonctionnelle à séparation de portée (CAM-B3LYP) : B3LYP s'effondre sur les "
            "états à transfert de charge.",
            unlocks=("uv",), needs_pyscf=True),
    Keyword("tightscf", "TightSCF", "Convergence SCF resserrée",
            "Critère de convergence plus sévère. À activer pour les fréquences, la RMN et tout ce qui "
            "dérive l'énergie : une SCF relâchée produit des dérivées bruitées.",
            ),
    Keyword("tightopt", "TightOpt", "Convergence géométrique resserrée",
            "Seuils de gradient et de déplacement plus sévères. Indispensable avant des fréquences "
            "propres sur une molécule souple.",
            ),
    Keyword("finegrid", "FineGrid", "Grille d'intégration fine",
            "Grille DFT plus dense. Nécessaire pour les méta-GGA (SCAN, r²SCAN, M06-2X), dont les "
            "énergies oscillent sur une grille standard.",
            ),
]

KEYWORD_BY_KEY: Dict[str, Keyword] = {k.key: k for k in KEYWORDS}

#: mots-clés qui, à eux seuls, désignent une tâche du moteur
# ---------------------------------------------------------------- mots-clés retirés de l'interface
#
# OptTS et IRC SONT REPORTÉS, PAS SUPPRIMÉS.
#
# Leur moteur fonctionne sur banc d'essai, mais aucune recherche d'état de transition n'a encore
# abouti sur une installation réelle : chaque cause corrigée en découvrait une autre — fenêtre
# console, encodage, geomeTRIC absent, SCF non convergée, diagonalisation en échec, mémoire. Tant
# que cette suite n'est pas close, proposer le bouton revient à promettre un calcul qui échoue.
#
# Le code reste en place et testé, car NEB emprunte exactement le même chemin d'exécution : seule
# l'entrée dans l'interface disparaît. Vider cet ensemble les fait revenir, sans autre changement.
CACHES_INTERFACE = ("optts", "irc")

TASK_KEYWORDS = ("sp", "opt", "optts")


def resolve_task(selected) -> str:
    """Tâche du moteur correspondant à l'ensemble de mots-clés choisi.

    Les tâches du moteur sont un ensemble fermé (« opt », « optfreq », « esp_opt »…) alors que
    l'utilisateur coche des mots-clés indépendants. Cette fonction fait la traduction, une seule fois et
    au même endroit, pour que l'interface n'ait pas à la deviner à plusieurs endroits différents.
    """
    s = set(selected)
    # LES CHEMINS DE RÉACTION PASSENT EN PREMIER.
    #
    # Ce ne sont pas des variantes d'optimisation mais des calculs à part entière : chacun produit
    # une suite d'images et non un point. Les laisser plus bas les ferait retomber sur « props »,
    # et le code de reproductibilité d'un chemin rouvrirait un calcul de propriétés.
    if "neb" in s:
        return "neb"
    if "irc" in s:
        return "irc"
    geom = "opt" if "opt" in s else ("optts" if "optts" in s else ("sp" if "sp" in s else ""))
    if "fukui" in s:
        return "fukui_opt" if geom in ("opt", "optts") else "fukui"
    if "esp" in s:
        # LES FRÉQUENCES NE SONT PAS ABANDONNÉES PARCE QU'ON A AUSSI DEMANDÉ UNE CARTE.
        #
        # Cette règle examinait « esp » avant « freq » : cocher optimisation, fréquences et ESP
        # donnait `esp_opt`, et le hessien n'était jamais calculé — sans message, sans spectre, et
        # sans que rien ne distingue ce calcul d'un calcul de fréquences réussi. L'ordre des tests
        # décidait donc silencieusement de ce qui serait calculé.
        if "freq" in s and geom == "opt":
            return "esp_optfreq"
        return "esp_opt" if geom in ("opt", "optts") else "esp"
    if "nmr" in s:
        return "nmr"
    if "tddft" in s:
        return "tddft"
    if "freq" in s:
        if geom == "optts":
            return "optts_freq"
        return "optfreq" if geom == "opt" else "freq"
    if geom == "optts":
        return "optts"
    if geom == "opt":
        return "opt"
    return "sp" if geom == "sp" else "props"


#: Mots-clés à cocher pour obtenir chaque tâche : l'inverse exact de `resolve_task`.
#:
#: Rejouer un code de calcul suppose de remettre l'interface dans l'état qui PRODUIT la tâche
#: demandée. Poser la tâche sur le panneau ne suffit pas : elle est dérivée des mots-clés cochés, et
#: la première resynchronisation la recalcule à partir d'eux — un code « OPTFREQ » repartait ainsi en
#: simple « opt », sans la moindre erreur affichée. Un calcul qui ne refait pas ce que son code
#: annonce est pire qu'un calcul qui refuse de partir : on ne s'en aperçoit pas.
#:
#: La correspondance est vérifiée par un test qui redemande `resolve_task` sur chaque entrée.
MOTS_CLES_PAR_TACHE = {
    "sp": {"sp"},
    "opt": {"opt"},
    "optts": {"optts"},
    "freq": {"freq"},
    "optfreq": {"opt", "freq"},
    "optts_freq": {"optts", "freq"},
    "nmr": {"nmr"},
    "tddft": {"tddft"},
    "esp": {"esp"},
    "esp_opt": {"esp", "opt"},
    "esp_optfreq": {"esp", "opt", "freq"},
    "fukui": {"fukui"},
    "fukui_opt": {"fukui", "opt"},
    "neb": {"neb"},
    "irc": {"irc"},
    "props": set(),
}


def keywords_for_task(task: str):
    """Les mots-clés qui donnent cette tâche, ou None si la tâche est inconnue."""
    v = MOTS_CLES_PAR_TACHE.get(str(task or "").strip().lower())
    return set(v) if v is not None else None


def available_after(selected, engine: str = "pyscf") -> List[Tuple[str, bool, str]]:
    """Ce que le calcul permettra de regarder : [(libellé, possible, pourquoi pas)].

    C'est l'information que l'utilisateur cherche AU MOMENT de cocher, pas après avoir attendu vingt
    minutes : « si je lance ça, est-ce que j'aurai le spectre IR ? ». La liste est donc affichée sous les
    mots-clés et se met à jour à chaque clic.
    """
    s = set(selected)
    got = set()
    for k in s:
        kw = KEYWORD_BY_KEY.get(k)
        if kw:
            got.update(kw.unlocks)
    out = []
    for key, label in VIEWABLE.items():
        ok = key in got
        why = ""
        if not ok:
            holders = [kw.label for kw in KEYWORDS if key in kw.unlocks]
            # Construite mot à mot, cette raison ne peut pas figurer entière dans un
            # dictionnaire : les noms des mots-clés qui manquent changent à chaque fois.
            why = (_tr("demande") + " " + (" %s " % _tr("ou")).join(holders)) if holders else ""
        # L'ESP EST DISPONIBLE EN SEMI-EMPIRIQUE, ET NE DOIT PLUS ÊTRE ANNONCÉE COMME ABSENTE.
        #
        # Cette liste datait d'avant la carte ESP calculée par xtb. Elle restait vraie pour la RMN,
        # l'UV et le QTAIM, mais pour l'ESP elle affichait « indisponible » alors que le calcul
        # tournait et produisait sa carte : l'utilisateur lançait, voyait le message, et concluait
        # que rien n'avait marché.
        if ok and engine == "xtb" and key in ("nmr", "uv", "qtaim"):
            ok, why = False, _tr("indisponible en semi-empirique")
        out.append((label, ok, why))
    return out


def engine_of(functional_key: str) -> str:
    f = FUNCTIONAL_BY_KEY.get(functional_key)
    return f.engine if f else "pyscf"


def slug(functional_key: str, basis_key: str, d3: bool) -> str:
    """Nom court du niveau, pour le compte rendu et le code de reproductibilité."""
    f = FUNCTIONAL_BY_KEY.get(functional_key)
    if f is None:
        return functional_key
    if f.basis_free:
        return f.name
    b = BASIS_BY_KEY.get(basis_key)
    return "%s%s/%s" % (f.name, "-D3BJ" if d3 else "", b.name if b else basis_key)
