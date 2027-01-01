"""Dynamique moléculaire (OpenMM) : MD classique, SMD (tirage), umbrella sampling et PMF.

Comme pour le QM et le docking, rien ne tourne dans l'interface : les options deviennent un `job.json`, un script Python
(le WORKER, dans `worker_src.py`) est lancé avec le python des moteurs, et Lilian lit `result.json` en suivant les lignes
« PROGRESS k n texte » pour la barre d'avancement.

Un système peut être :
* une **protéine seule** ou tout autre `.pdb` (acides nucléiques, lipides, polysaccharides) — champ de force Amber14 +
  TIP3P, et les résidus non reconnus sont signalés plutôt que silencieusement ignorés ;
* une **protéine + ligand** — le ligand est paramétré par OpenFF via `openmmforcefields` ;
* le **ligand seul** en solution.
"""
import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from lilian.engines import manager
from lilian.md.worker_src import WORKER

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


# (clé, étiquette, explication affichée sous le choix)
TASKS = [
    ("md", "Dynamique classique (équilibrage + production)",
     "minimisation, chauffage, équilibrage NVT puis NPT, production : trajectoire, énergie, RMSD, RMSF"),
    ("smd", "SMD — tirage à vitesse constante",
     "on tire sur le ligand (ou entre deux groupes) à vitesse imposée : force maximale, travail, courbe force/distance"),
    ("us", "Umbrella sampling (fenêtres le long d'une coordonnée)",
     "une fenêtre par valeur de la coordonnée, avec un ressort : histogrammes et recouvrement"),
    ("pmf", "PMF par WHAM (à partir d'un umbrella sampling)",
     "énergie libre le long de la coordonnée, reconstruite par WHAM à partir des fenêtres"),
    ("minimize", "Minimisation seule (vérifier un système)",
     "minimisation d'énergie et rapport sur le système construit : utile avant une longue simulation"),
]

#: Conduite pas à pas. Chaque étape reprend l'état laissé par la précédente (state.xml), ce qui est la
#: seule façon de conduire une simulation comme on le fait à la main : on vérifie le système avant de
#: chauffer, on vérifie la température avant de produire.
STAGES = []        # rempli plus bas, une fois DESCRIPTIONS connu

#: Étapes PROPRES À CHAQUE TÂCHE.
#:
#: La conduite pas à pas montrait les étapes de la dynamique classique quelle que soit la tâche
#: choisie. Demander un SMD puis ouvrir la conduite pas à pas donnait donc exactement la même
#: fenêtre que pour une MD : ni tirage, ni groupes, ni vitesse — c'est-à-dire tout ce qui FAIT un
#: SMD. Les quatre premières étapes sont bien communes (on prépare, on minimise, on chauffe, on
#: équilibre de la même façon) ; ce qui suit ne l'est pas, et le présenter comme tel laissait croire
#: que le tirage était quelque part, alors qu'il n'était nulle part.
_COMMUNES = ["prep", "minimize", "nvt", "npt"]

DESCRIPTIONS = {
    "prep": ("Préparation", "Construction du système : hydrogènes ajoutés au pH choisi, boîte, "
                            "solvant, ions. Aucune dynamique. À regarder avant tout le reste."),
    "minimize": ("Minimisation", "Descente d'énergie : enlève les mauvais contacts de la structure "
                                 "de départ. L'énergie doit chuter franchement."),
    "nvt": ("Chauffage NVT", "Montée en température à volume constant. La température doit se "
                             "stabiliser autour de la consigne."),
    "npt": ("Équilibrage NPT", "Pression imposée par barostat : la densité doit se stabiliser "
                               "autour de 1 g/cm³ pour de l'eau."),
    "production": ("Production", "La simulation dont on exploite les résultats : trajectoire, "
                                 "RMSD, RMSF, rayon de giration."),
    "smd": ("Tirage SMD", "On éloigne le groupe 1 du groupe 2 à vitesse imposée, par un ressort "
                          "dont on mesure la tension : force maximale, travail, courbe "
                          "force/distance. C'est l'étape qui fait le SMD ; les précédentes ne font "
                          "que rendre le système tenable."),
    "us": ("Fenêtres d'umbrella", "Une simulation par valeur de la coordonnée, chacune retenue par "
                                  "un ressort. Ce sont les histogrammes de ces fenêtres, et leur "
                                  "recouvrement, qui décideront de la qualité du PMF."),
    "wham": ("PMF par WHAM", "Reconstruction de l'énergie libre le long de la coordonnée à partir "
                             "des fenêtres. Aucune dynamique : se relance autant qu'on veut pour "
                             "changer le nombre de classes ou la tolérance."),
    "analysis": ("Analyse", "RMSD de la protéine ET du ligand, RMSF par résidu, contacts et "
                            "liaisons hydrogène, graphiques et rapport. Se relance seule sur la "
                            "trajectoire déjà produite : aucune dynamique n'est refaite."),
    "mmgbsa": ("MM-GBSA", "Enthalpie de liaison en solvant implicite sur la trajectoire de "
                          "production. Sans terme d'entropie : sert à classer des ligands, pas à "
                          "donner une énergie libre absolue."),
}

ETAPES_PAR_TACHE = {
    "md": _COMMUNES + ["production", "analysis", "mmgbsa"],
    "smd": _COMMUNES + ["smd", "analysis"],
    "us": _COMMUNES + ["us"],
    "pmf": _COMMUNES + ["us", "wham"],
    "minimize": ["prep", "minimize"],
}


#: Tâches qui ne se mènent QUE pas à pas.
#:
#: Un SMD, un umbrella sampling ou un PMF enchaînent une préparation, une minimisation, un
#: chauffage, un équilibrage, puis leur propre étape — et chacune peut durer des heures. Les lancer
#: d'un bloc, c'est découvrir à la fin que la première était fautive. Les offrir des deux façons
#: obligeait en plus à régler le tirage à deux endroits différents, sans dire lequel faisait foi.
PAS_A_PAS_SEULEMENT = ("smd", "us", "pmf")


def stages_de(task: str):
    """Les étapes de cette tâche : [(clé, libellé, explication)]."""
    cles = ETAPES_PAR_TACHE.get(str(task or "md"), ETAPES_PAR_TACHE["md"])
    return [(k, DESCRIPTIONS[k][0], DESCRIPTIONS[k][1]) for k in cles]


#: Étapes COMMUNES aux quatre tâches. Ce n'est pas une ressemblance de surface : le moteur les
#: exécute littéralement de la même façon, dans le même dossier, et écrit le même rapport.
#: Production, tirage et fenêtres ne se séparent qu'à la cinquième.
#:
#: ELLES SE DÉDUISENT DE `ETAPES_PAR_TACHE`, ET NE SONT PAS RECOPIÉES. Les avoir écrites à la main
#: avait déjà coûté deux étapes : la branche « production » y avait perdu l'analyse et la MM/GBSA,
#: parce que la liste avait été reprise de l'ordre du worker, qui s'arrête plus tôt. Deux listes
#: qui doivent rester d'accord finissent toujours par ne plus l'être.
ETAPES_COMMUNES = [k for k in ETAPES_PAR_TACHE["md"]
                   if all(k in v for v in ETAPES_PAR_TACHE.values() if len(v) > 2)]

#: Clé de l'embranchement. Ce n'est pas une étape du moteur : rien ne s'y calcule. C'est l'endroit
#: où l'on choisit laquelle des trois suites on veut, et la frise a besoin d'un rond pour le dire.
CLE_BIFURCATION = "suite"

#: Ce que chaque branche ajoute après l'embranchement. Les ÉTAPES viennent de `ETAPES_PAR_TACHE`
#: — une seule source — ; seuls le titre et l'explication sont propres à l'embranchement.
_TEXTES_DE_BRANCHE = {
    "md": ("Production",
           "Dynamique libre, à température et pression imposées. C'est la trajectoire dont on "
           "tire les RMSD, les liaisons hydrogène, la MM/GBSA."),
    "smd": ("Tirage (SMD)",
            "On tire le ligand à vitesse constante et l'on enregistre la force. Donne un chemin "
            "de sortie et un travail, à partir desquels se préparent les fenêtres."),
    "us": ("Fenêtres (umbrella)",
           "Une série de dynamiques contraintes le long de la coordonnée, chacune autour d'une "
           "valeur imposée. C'est l'échantillonnage dont le PMF a besoin."),
    "pmf": ("Fenêtres + PMF",
            "Les fenêtres, puis la reconstruction du profil d'énergie libre par WHAM."),
}

BRANCHES = {nom: {"etapes": [k for k in ETAPES_PAR_TACHE[nom] if k not in ETAPES_COMMUNES],
                  "titre": titre, "quoi": quoi}
            for nom, (titre, quoi) in _TEXTES_DE_BRANCHE.items()}

#: Toutes les étapes qu'une frise unifiée doit porter, dans l'ordre où elles se suivent.
#: « us » n'y figure qu'une fois, bien que deux branches l'emploient.
def etapes_unifiees():
    """[(clé, libellé, explication)] pour les étapes communes, l'embranchement et toutes les suites."""
    vues, cles = set(), list(ETAPES_COMMUNES)
    for k in cles:
        vues.add(k)
    sortie = [(k, DESCRIPTIONS[k][0], DESCRIPTIONS[k][1]) for k in cles]
    sortie.append((CLE_BIFURCATION, "Suite",
                   "Les quatre étapes précédentes sont les mêmes pour tout le monde. C'est ici "
                   "que le chemin se sépare : production libre, tirage, ou fenêtres."))
    # L'ORDRE DE LA FRISE DOIT RESPECTER CELUI DE CHAQUE BRANCHE.
    #
    # Les ronds sont posés une fois puis montrés ou cachés : leur ordre est donc FIXE, et le même
    # pour les quatre suites. Prendre simplement l'union branche par branche plaçait « analyse »
    # avant « tirage », parce que la branche « production » la mentionne la première : le SMD
    # affichait alors ses étapes dans le désordre. Cet ordre-ci satisfait les quatre à la fois, et
    # `ordre_respecte()` le vérifie plutôt que de le supposer.
    for k in ORDRE_DES_SUITES:
        if k in vues:
            continue
        vues.add(k)
        sortie.append((k, DESCRIPTIONS[k][0], DESCRIPTIONS[k][1]))
    return sortie


#: Ordre commun des étapes d'après l'embranchement. Voir `etapes_unifiees`.
ORDRE_DES_SUITES = ["production", "smd", "us", "wham", "analysis", "mmgbsa"]


def ordre_respecte() -> bool:
    """Chaque branche retrouve-t-elle SES étapes dans SON ordre, une fois la frise filtrée ?"""
    rang = {k: i for i, k in enumerate(ORDRE_DES_SUITES)}
    for nom, b in BRANCHES.items():
        propres = b["etapes"]
        if any(k not in rang for k in propres):
            return False
        if [rang[k] for k in propres] != sorted(rang[k] for k in propres):
            return False
    return True


def branche_de(task: str) -> str:
    """La branche correspondant à une tâche, « md » par défaut."""
    t = str(task or "md")
    return t if t in BRANCHES else "md"


WATER_MODELS = ["tip3p", "tip3pfb", "spce", "tip4pew"]
PROTEIN_FF = ["amber14-all.xml", "amber99sbildn.xml", "charmm36.xml"]
# GAFF n'est PAS proposé : il demande AmberTools, qui n'a aucun binaire Windows sur conda-forge et n'existe pas
# sur PyPI. Le paramétrage des ligands passe donc par OpenFF (SMIRNOFF), via OpenFF Interchange.
LIGAND_FF = ["openff-2.2.0", "openff-2.1.0", "openff-2.0.0"]
INTEGRATORS = ["LangevinMiddle", "Langevin", "NoseHoover", "Verlet"]
PLATFORMS = ["auto", "CUDA", "OpenCL", "CPU"]


@dataclass
class MdSettings:
    task: str = "md"
    # système
    pdb: str = ""                           # récepteur / structure principale (.pdb) — peut être seul
    ligand_sdf: str = ""                    # ligand éventuel (vide = pas de ligand)
    #: Résidus que le chercheur a décidé de retirer du système, faute de modèle dans le champ de
    #: force. Déclaré ici plutôt que posé au vol pour que le champ existe toujours : un réglage qui
    #: n'apparaît que parfois finit par manquer à l'endroit qui ne l'attendait pas.
    residus_retires: list = field(default_factory=list)
    ligand_from_editor: bool = True         # prendre le ligand dessiné dans Lilian
    keep_water: bool = False                # eau cristallographique
    keep_cofactors: bool = False
    ph: float = 7.4
    protein_ff: str = "amber14-all.xml"
    water_model: str = "tip3p"
    ligand_ff: str = "openff-2.2.0"
    box_padding: float = 1.0                # nm autour du soluté
    # Forme de la boîte périodique. Le dodécaèdre rhombique contient la même sphère de solvatation qu'un cube
    # avec environ 29 % de volume en moins, donc autant de molécules d'eau en moins à intégrer à chaque pas :
    # c'est le choix par défaut dans les protocoles de production. Le cube reste disponible quand on veut une
    # boîte orthorhombique (analyses ou outils qui n'acceptent que celle-là).
    box_shape: str = "dodecahedron"         # dodecahedron | octahedron | cube
    ion_concentration: float = 0.15         # mol/L de NaCl
    # intégration
    integrator: str = "LangevinMiddle"
    timestep_fs: float = 2.0
    temperature: float = 300.0
    friction: float = 1.0                   # ps⁻¹
    pressure_bar: float = 1.0
    constraints: str = "HBonds"
    nonbonded_cutoff: float = 1.0           # nm
    hydrogen_mass_repartition: bool = False
    #: Monter en température par paliers, le soluté retenu puis relâché, au lieu de lâcher tout le
    #: système à pleine énergie cinétique au premier pas. C'est le protocole ordinaire ; à faux, on
    #: retrouve le départ direct.
    soft_start: bool = True
    #: Regarder l'énergie entre deux morceaux de pas. Coûte une lecture d'état, et c'est le seul
    #: moment où l'on peut encore nommer l'atome qui a lâché.
    watch_blowup: bool = True
    # durées
    minimize_steps: int = 5000
    nvt_ps: float = 100.0
    npt_ps: float = 200.0
    production_ns: float = 1.0
    # ---- étape d'analyse (aucune dynamique : relecture de la trajectoire de production)
    contact_nm: float = 0.4                 # distance en deçà de laquelle on compte un contact
    hbond_occupancy: float = 0.1            # occupation minimale pour retenir une liaison hydrogène
    skip_ns: float = 0.0                    # début de trajectoire ignoré (équilibrage résiduel)
    view_frames: int = 100                  # images du PDB de visualisation
    report_ps: float = 10.0
    seed: int = 0
    platform: str = "auto"
    threads: int = 0
    # SMD
    smd_group1: str = "ligand"              # « ligand », « protein », ou une sélection de résidus (« 45,78A »)
    smd_group2: str = "protein"
    smd_velocity: float = 0.01              # nm/ps
    smd_spring: float = 1000.0              # kJ/mol/nm²
    smd_distance: float = 3.0               # nm de déplacement total
    smd_repeats: int = 1                    # plusieurs tirages : travail moyen (Jarzynski)
    # Étape à exécuter seule, pour la conduite pas à pas : "", "prep", "minimize", "nvt", "npt",
    # "production" ou "mmgbsa". Vide = déroulement complet d'un seul coup, comme avant.
    stage: str = ""
    # umbrella sampling / PMF
    us_min: float = 0.3                     # nm
    us_max: float = 3.0
    us_windows: int = 28
    us_spring: float = 1000.0
    us_equil_ps: float = 100.0
    us_prod_ps: float = 500.0
    us_from_smd: bool = True                # points de départ pris sur la trajectoire SMD
    wham_bins: int = 100
    wham_tolerance: float = 1e-5
    extra_restraints: List[Tuple[int, int, float, float]] = field(default_factory=list)


#: De quoi dépend CHAQUE étape, et d'elle seule. Les dépendances s'additionnent : une étape hérite
#: de tout ce dont dépendaient celles qui la précèdent, puisqu'elle part de leur résultat.
#:
#: POURQUOI CETTE LISTE EXISTE. Une étape déjà franchie était comparée à la TOTALITÉ des réglages.
#: Changer la durée de production — un nombre qui ne concerne qu'une étape pas encore lancée —
#: faisait donc passer la préparation, la minimisation, le chauffage et l'équilibration en « réglages
#: changés, relance-les ». Après des heures d'équilibration, c'est une invitation à tout refaire
#: pour rien. Une étape ne dépend que de ce qui entre dans son calcul.
DEPEND = {
    "prep": ("pdb", "ligand_sdf", "ligand_from_editor", "keep_water", "keep_cofactors", "ph",
             "protein_ff", "water_model", "ligand_ff", "box_padding", "box_shape",
             "ion_concentration", "constraints", "nonbonded_cutoff",
             "hydrogen_mass_repartition"),
    "minimize": ("minimize_steps",),
    "nvt": ("integrator", "timestep_fs", "temperature", "friction", "seed", "soft_start",
            "nvt_ps", "extra_restraints"),
    "npt": ("pressure_bar", "npt_ps"),
    "production": ("production_ns",),
    # Sans ces entrées, changer la vitesse de tirage ou le nombre de fenêtres ne faisait pas
    # repasser l'étape en « à refaire » : on croyait tenir un tirage à 0,01 nm/ps et on regardait
    # le résultat d'un tirage à 0,05.
    "smd": ("smd_group1", "smd_group2", "smd_velocity", "smd_spring", "smd_distance",
            "smd_repeats"),
    "us": ("smd_group1", "smd_group2", "us_min", "us_max", "us_windows", "us_spring",
           "us_equil_ps", "us_prod_ps", "us_from_smd"),
    "wham": ("wham_bins", "wham_tolerance"),
    "mmgbsa": ("contact_nm", "hbond_occupancy", "skip_ns"),
}

#: Réglages qui ne changent AUCUN résultat : ils disent comment observer, pas quoi calculer.
#: Les ranger ici évite qu'un changement de fréquence de rapport ou de plateforme ne fasse passer
#: toute la conduite en rouge.
SANS_EFFET = ("report_ps", "view_frames", "platform", "threads", "watch_blowup", "stage")


def reglages_de_l_etape(s, stage: str) -> tuple:
    """Les réglages dont cette étape dépend vraiment, sous une forme comparable."""
    try:
        from dataclasses import asdict
        d = asdict(s)
    except Exception:
        d = {k: v for k, v in vars(s).items() if not k.startswith("_")}
    ordre = [k for k, _l, _d in STAGES]
    cles = []
    for k in ordre:
        cles += list(DEPEND.get(k, ()))
        if k == stage:
            break
    return tuple(sorted((c, repr(d.get(c))) for c in cles if c not in SANS_EFFET))


def default_report_interval(s: MdSettings) -> int:
    return max(1, int(s.report_ps * 1000 / s.timestep_fs))


def build_job(s: MdSettings) -> Dict:
    d = dict(s.__dict__)
    if not d.get("seed"):
        d["seed"] = random.randint(1, 2_000_000_000)
    d["report_interval"] = default_report_interval(s)
    # LA VERSION DU LOGICIEL PART AVEC LE TRAVAIL.
    #
    # Le programme de calcul tourne dans un autre Python et ne peut pas importer « lilian ». Sans
    # cette ligne, il ne peut pas estampiller ce qu'il produit, et un résultat gardé d'un passage
    # antérieur devient indiscernable d'un résultat du jour — ce qui a rendu invisibles plusieurs
    # corrections successives de l'analyse de trajectoire.
    from lilian import __version__ as _v
    return {"settings": d, "version": 1, "lilian_version": str(_v)}


def run(workdir: Path, job: Dict, log: Callable[[str], None], cancel: Optional[Callable[[], bool]] = None,
        holder: Optional[list] = None) -> Dict:
    py = manager.python_exe()
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if py is None:
        return {"ok": False, "error": "Python des moteurs absent."}
    if not manager.status().get("openmm"):
        return {"ok": False, "error": "OpenMM est absent de cette installation (Info → Moteurs pour le détail)."}
    (workdir / "job.json").write_text(json.dumps(job), encoding="utf-8")
    (workdir / "worker.py").write_text(WORKER, encoding="utf-8")
    rf = workdir / "result.json"
    if rf.exists():
        rf.unlink()
    threads = job["settings"].get("threads") or 0
    env = manager.child_env({"OPENMM_CPU_THREADS": str(threads)} if threads else {})
    code = manager.run_stream([str(py), "worker.py"], log, cwd=str(workdir), env=env, cancel=cancel, holder=holder)
    if not rf.exists():
        return {"ok": False,
                "error": "La simulation n'a rien produit (code %s).%s"
                         % (code, exit_reason(code) or " Voir le journal.")}
    try:
        return json.loads(rf.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": _tr("résultat illisible : %s") % e}


# Codes de sortie de Windows qui ne correspondent à AUCUNE erreur Python : le processus a été tué par
# le système avant d'avoir pu écrire quoi que ce soit. Le journal est alors VIDE de toute explication,
# et « code 3221225477 » ne dit rien à personne — c'est pourtant le cas le plus facile à reconnaître.
CRASH_CODES = {
    0xC0000005: ("une violation d'accès mémoire dans une bibliothèque native (OpenMM, NumPy ou l'une de "
                 "leurs DLL). Le processus a été arrêté par Windows avant d'avoir pu écrire la moindre "
                 "ligne : c'est pourquoi le journal est muet. Dans l'ordre : relancer « Vérifier "
                 "l'environnement » ; réinstaller les moteurs (Info → Moteurs), ce qui remet des "
                 "DLL cohérentes entre elles ; choisir la plateforme CPU plutôt que CUDA/OpenCL."),
    0xC0000135: ("une DLL nécessaire est introuvable : l'installation des moteurs est incomplète. "
                 "Info → Moteurs → Réinstaller."),
    0xC0000142: ("une DLL n'a pas pu s'initialiser, le plus souvent deux versions de la même "
                 "bibliothèque chargées ensemble. Réinstaller les moteurs."),
    0xC00000FD: "débordement de pile : structure trop grande pour la préparation en l'état.",
    0xC000013A: "interrompu par l'utilisateur (Ctrl+C).",
}


def exit_reason(code) -> str:
    """Ce que signifie un code de sortie anormal, ou "" si on n'en sait rien.

    Les codes de Windows arrivent tantôt en entier non signé (3221225477), tantôt en signé
    (-1073741819) selon le chemin par lequel on les lit : ce sont les deux écritures du même nombre.
    """
    try:
        n = int(code)
    except (TypeError, ValueError):
        return ""
    if n < 0:
        n += 1 << 32
    why = CRASH_CODES.get(n)
    return (" Cause : " + why) if why else ""


# Causes d'échec connues de la dynamique moléculaire, et ce qu'elles signifient. Sans cette table, l'interface
# affichait la trace Python brute du worker (« ModuleNotFoundError: No module named 'openff' » noyée dans dix
# lignes de chemins de fichiers), qui ne dit pas à l'utilisateur ce qu'il doit faire.
_NAN = ("la dynamique a divergé — les forces sont devenues infinies. Dans l'ordre de fréquence : "
        "DEUX ATOMES SUPERPOSÉS dans la structure de départ, le plus souvent parce qu'un ligand "
        "arrivait avec plusieurs atomes portant le même nom (le journal de préparation le signale et "
        "les renomme désormais) ; un ligand mal paramétré, dont la charge nette ou les ordres de "
        "liaison ne correspondent pas à sa géométrie ; une minimisation trop courte ; un pas "
        "d'intégration trop grand pour le système. À regarder en premier : la fin du journal de "
        "préparation, puis le complexe de départ dans la vue 3D.")

MD_REASONS = [
    ("No module named 'openff'",
     "le paquet OpenFF, qui paramètre le ligand, n'est pas chargeable. Une dynamique SANS ligand "
     "(case « protéine seule ») fonctionne malgré tout."),
    ("No module named 'openmm'",
     "OpenMM n'est pas chargeable dans l'environnement des moteurs (Info → Moteurs → Vérifier)."),
    ("No module named 'pdbfixer'", "PDBFixer n'est pas chargeable : impossible de préparer la structure."),
    ("No module named 'mdtraj'", "MDTraj n'est pas chargeable : les analyses de trajectoire sont indisponibles."),
    ("No template found",
     "un résidu de la structure n'a pas de modèle dans le champ de forces : résidu non standard, cofacteur ou "
     "modification chimique. Retire-le, ou coche « garder les cofacteurs » et fournis-en les paramètres."),
    # OpenMM écrit « position » depuis le rapporteur DCD et « coordinate » depuis l'intégrateur : les
    # deux doivent figurer, sans quoi la trace Python brute remonte jusqu'à l'interface. C'est ce qui
    # s'est passé : seule la seconde était listée.
    ("Particle position is NaN", _NAN),
    ("Particle coordinate is NaN", _NAN),
    ("Energy is NaN", "l'énergie est devenue indéfinie : même cause qu'une divergence, voir ci-dessus."),
    ("is not periodic", "la boîte périodique n'a pas été construite : vérifie la solvatation."),
    ("unknown boxShape", "cette version d'OpenMM ne connaît pas la forme de boîte demandée : choisis « Cube »."),
    ("CUDA", "la plateforme graphique demandée n'est pas disponible sur cette machine : choisis "
             "la plateforme CPU. Le journal dit si le greffon CUDA est fourni avec Lilian — "
             "auquel cas c'est le matériel ou le pilote qui manque, et la même version marchera "
             "telle quelle sur une machine équipée."),
]


def explain(error: str) -> str:
    """Traduit l'échec du worker en une phrase utile. Renvoie le message d'origine si la cause est inconnue."""
    txt = str(error or "")
    for key, why in MD_REASONS:
        if key in txt:
            return "La dynamique moléculaire n'a pas pu aboutir : " + why
    lines = [l.strip() for l in txt.splitlines() if l.strip()
             and not l.strip().startswith(("File \"", "^", "~"))]
    return lines[-1][:300] if lines else "échec sans message exploitable"


# Une seule source pour les étapes de la dynamique classique : tenir deux listes d'accord à la main,
# c'est en laisser une en arrière le jour où l'on ajoute une étape.
STAGES[:] = stages_de("md")
