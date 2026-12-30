"""Pilotage de PySCF (remplace psi4) : niveaux de théorie, tâches, solvatation, RMN GIAO.

Rien n'est calculé dans l'interface : un script Python indépendant (WORKER) tourne avec le python de
l'environnement des moteurs et écrit `result.json` ; Lilian lit ce fichier.

Choix techniques :
* dispersion D3(BJ) par le paquet `dftd3` (énergie + gradient ajoutés à ceux de PySCF) ;
* optimisation de géométrie par geomeTRIC (coordonnées internes), contraintes de distance gelées acceptées ;
* fréquences harmoniques et thermochimie par `pyscf.hessian.thermo` ;
* solvatation implicite par le module `pyscf.solvent` (C-PCM, IEF-PCM, COSMO, ddCOSMO) ;
* RMN par déplacements GIAO (`pyscf.prop.nmr`), avec la réponse couplée (CPKS) pour les fonctionnelles hybrides.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from lilian.engines import manager

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


# (nom affiché, méthode libxc/post-HF, base ou None, précision ★ sur 5, dispersion D3(BJ) ajoutée, remarque)
#
# Chaque niveau de cette liste a été vérifié en le FAISANT TOURNER : une fonctionnelle que PySCF n'évalue pas n'y
# figure pas. En particulier, ωB97X-D (Chai & Head-Gordon 2008, dispersion de la famille D2) n'est PAS implémentée
# dans PySCF (« wb97x_d is not supported yet ») : on emploie donc ωB97X avec la dispersion D3(BJ) ajoutée
# explicitement, ce qui est la combinaison ωB97X-D3(BJ).
#
# PySCF ne fournit aucune méthode composite « 3c » (HF-3c, B97-3c, PBEh-3c, r²SCAN-3c) : un « 3c » demande sa base
# dédiée, la dispersion D4 et la correction gCP, et gCP n'est packagé pour aucune plateforme Windows. Le plus proche
# disponible ici est r²SCAN-D3(BJ)/def2-TZVP — ce n'est pas r²SCAN-3c et Lilian ne le présente pas comme tel.
PYSCF_LEVELS: List[Tuple[str, str, Optional[str], int, bool, str]] = [
    ("HF / def2-SVP", "hf", "def2-svp", 2, False,
     "Hartree–Fock, petite base ; très rapide, aucune corrélation, aucune dispersion"),
    ("PBE-D3BJ / def2-SVP", "pbe", "def2-svp", 2, True,
     "GGA + dispersion D3(BJ) ; rapide, géométries correctes"),
    ("B3LYP-D3BJ / def2-SVP", "b3lyp", "def2-svp", 3, True,
     "hybride classique + D3(BJ), petite base ; bon compromis pour commencer"),
    ("B3LYP-D3BJ / def2-TZVP", "b3lyp", "def2-tzvp", 4, True,
     "hybride classique + D3(BJ), base triple-zêta ; la référence courante en chimie organique"),
    ("PBE0-D3BJ / def2-TZVP", "pbe0", "def2-tzvp", 4, True,
     "hybride + D3(BJ) ; bon pour les énergies et pour les écrans RMN"),
    ("M06-2X / def2-TZVP", "m06-2x", "def2-tzvp", 4, False,
     "méta-hybride ; cinétique et non-covalent. Pas de dispersion ajoutée : M06-2X en contient déjà une partie"),
    ("ωB97X-D3BJ / def2-SVP", "wb97x", "def2-svp", 3, True,
     "séparation de portée + D3(BJ) ajoutée (ωB97X-D d'origine, à dispersion D2, n'existe pas dans PySCF)"),
    ("ωB97X-D3BJ / def2-TZVP", "wb97x", "def2-tzvp", 4, True,
     "idem en triple-zêta ; très bon pour les interactions faibles"),
    ("r2SCAN-D3BJ / def2-TZVP", "r2scan", "def2-tzvp", 4, True,
     "méta-GGA moderne + D3(BJ). Ce n'est PAS r²SCAN-3c : la correction gCP de la famille « 3c » est indisponible"),
    ("revPBE-D3BJ / def2-TZVP", "revpbe", "def2-tzvp", 3, True,
     "GGA + D3(BJ) ; souvent employée pour l'adsorption et les liaisons hydrogène"),
    ("TPSSh-D3BJ / def2-TZVP", "tpssh", "def2-tzvp", 4, True,
     "méta-hybride + D3(BJ) ; utile pour les complexes de métaux de transition"),
    ("MP2 / def2-TZVP", "mp2", "def2-tzvp", 4, False,
     "corrélation post-HF ; coût bien plus élevé, dispersion incluse par la méthode"),
    ("CCSD(T) / cc-pVDZ", "ccsd(t)", "cc-pvdz", 5, False,
     "référence « étalon or » ; très petites molécules seulement"),
]

# mots-clés (étiquette, tâche)
PYSCF_KEYWORDS = [
    ("Point simple (énergie)", "sp"),
    ("Optimisation de géométrie", "opt"),
    ("Fréquences (IR)", "freq"),
    ("Optimisation + fréquences", "optfreq"),
    ("Propriétés : charges, dipôle, orbitales (molden)", "props"),
    ("RMN (GIAO, 13C et 1H)", "nmr"),
    ("Carte ESP (potentiel électrostatique)", "esp"),
    ("Carte ESP après optimisation", "esp_opt"),
    ("Fukui (3 états, lobes f⁺ f⁻ f⁰)", "fukui"),
    ("Fukui après optimisation", "fukui_opt"),
]

#: tâches qui produisent des fichiers de grille à côté du résultat
GRID_TASKS = ("esp", "esp_opt", "fukui", "fukui_opt")

# Solvatation implicite. « air » est le DÉFAUT de Lilian : aucun calcul n'est lancé dans le vide sans le dire.
# L'air est un milieu de permittivité ε = 1,00059 : numériquement très proche de la phase gaz, mais l'état du système
# est alors explicite dans le compte rendu et dans le Mat & Meth.
# Noms de méthode attendus par simple-dftd3 pour ses paramètres D3(BJ), vérifiés un par un.
# Le WORKER en garde une copie : il s'exécute dans l'interpréteur des moteurs, pas dans celui de l'interface.
D3_ALIAS = {"wb97x": "wb97x", "r2scan": "r2scan", "pbe0": "pbe0", "b3lyp": "b3lyp", "pbe": "pbe",
            "revpbe": "revpbe", "tpssh": "tpssh", "m06-2x": "m062x"}

PCM_MODELS = ["C-PCM", "IEF-PCM", "COSMO", "ddCOSMO"]
#            nom affiché        : (ε à 25 °C, nom anglais pour le Mat & Meth)
SOLVENTS: Dict[str, Tuple[float, str]] = {
    "Air": (1.00059, "air"),
    "Eau": (78.3553, "water"),
    "Méthanol": (32.613, "methanol"),
    "Éthanol": (24.852, "ethanol"),
    "Acétonitrile": (35.688, "acetonitrile"),
    "DMSO": (46.826, "dimethyl sulfoxide"),
    "DMF": (37.219, "N,N-dimethylformamide"),
    "Acétone": (20.493, "acetone"),
    "THF": (7.4257, "tetrahydrofuran"),
    "Dichlorométhane": (8.93, "dichloromethane"),
    "Chloroforme": (4.7113, "chloroform"),
    "Toluène": (2.3741, "toluene"),
    "Benzène": (2.2706, "benzene"),
    "Hexane": (1.8819, "n-hexane"),
    "Éther diéthylique": (4.24, "diethyl ether"),
    "Cyclohexane": (2.0165, "cyclohexane"),
    "Pyridine": (12.978, "pyridine"),
    "Acide acétique": (6.2528, "acetic acid"),
    "CDCl3 (chloroforme deutéré)": (4.7113, "deuterated chloroform"),
    "D2O (eau deutérée)": (78.06, "deuterium oxide"),
}
DEFAULT_SOLVENT = "Air"


@dataclass
class PyscfSettings:
    level_index: int = 3                  # B3LYP-D3BJ / def2-TZVP
    task: str = "opt"
    pcm_model: str = "C-PCM"              # jamais vide : le vide n'est pas un défaut
    solvent: str = DEFAULT_SOLVENT        # clé de SOLVENTS
    charge: int = 0
    multiplicity: int = 1                 # 1 = singulet (valeur par défaut explicite)
    threads: int = 2
    memory_gb: int = 4
    maxiter: int = 500
    grid: int = 3                         # finesse de la grille DFT de PySCF (0–9)
    constraints: List[Tuple[int, int]] = field(default_factory=list)   # distances gelées (0-based)
    # Finesse des grilles volumiques. Le nombre donné est celui de points sur la plus grande dimension ;
    # le pas en découle et reste le même dans les trois directions. 64 donne un pas de l'ordre de 0,14 Å
    # sur une petite molécule, ce qui suffit pour une surface lisse sans faire exploser le temps du
    # potentiel électrostatique, qui est la partie coûteuse.
    esp_grid: int = 64
    fukui_grid: int = 56
    # Couple libre, prioritaire sur `level_index` quand `method` est renseignée (voir `build_job`).
    method: str = ""
    basis: str = ""
    d3: bool = False
    level_name: str = ""
    # Modificateurs cochés sous forme de mots-clés dans l'interface.
    tightscf: bool = False
    tightopt: bool = False
    finegrid: bool = False
    nstates: int = 8                      # nombre d'états excités demandés en TDDFT
    #: mots-clés cochés. Non vide, cet ensemble décide des propriétés calculées, et `task` ne sert plus
    #: qu'à la géométrie. Vide (scan, criblage), le comportement d'origine est conservé.
    want: List[str] = field(default_factory=list)


def level(index: int):
    return PYSCF_LEVELS[max(0, min(index, len(PYSCF_LEVELS) - 1))]


def level_slug(index: int) -> str:
    name, method, basis, _s, d3, _n = level(index)
    return method + ("-d3bj" if d3 else "") + (f"/{basis}" if basis else "")


def eps_of(solvent: str) -> float:
    return SOLVENTS.get(solvent, SOLVENTS[DEFAULT_SOLVENT])[0]


from lilian.engines.preamble import PREAMBLE

WORKER = PREAMBLE + r'''
import json, math, sys, time, traceback, warnings
warnings.filterwarnings("ignore")
import numpy as np

job = json.load(open("job.json"))
res = {"ok": False}
BOHR = 0.52917721092
HARTREE_KCAL = 627.5094740631


_T0 = [None, None]


def etape(nom):
    """Chronomètre l'étape précédente et annonce la suivante.

    Sans cela, un calcul de six minutes ne dit pas si le temps est passé dans l'optimisation, dans le
    hessien, dans l'ESP ou dans les ions de Fukui — et c'est pourtant la seule information qui permette
    de décider quoi retirer.
    """
    import time as _t
    maintenant = _t.time()
    if _T0[0] is not None and _T0[1]:
        say("  … %s : %.1f s" % (_T0[1], maintenant - _T0[0]))
    _T0[0], _T0[1] = maintenant, nom


def say(msg):
    print(msg, flush=True)


def progress(k, n, text=""):
    print("PROGRESS %d %d %s" % (k, n, text), flush=True)


# ------------------------------------------------------------------ compatibilité pyscf-properties / pyscf récent
def patch_numint():
    """pyscf-properties passe parfois un blksize qui n'est pas un multiple de BLKSIZE (assertion dans block_loop)."""
    from pyscf.dft import numint
    orig = numint.NumInt.block_loop

    def block_loop(self, mol, grids, nao=None, deriv=0, max_memory=2000, non0tab=None, blksize=None, buf=None):
        if blksize:
            blksize = max(numint.BLKSIZE, (int(blksize) // numint.BLKSIZE) * numint.BLKSIZE)
        return orig(self, mol, grids, nao, deriv, max_memory, non0tab, blksize, buf)
    numint.NumInt.block_loop = block_loop


def gen_vind(mf):
    """Réponse couplée (CPKS) pour la RMN : même formule que pyscf-properties, mais sans supposer 3 composantes
    à la fois (les versions récentes du solveur de Krylov en envoient une seule)."""
    from functools import reduce
    from pyscf import lib
    mo_coeff, mo_occ = mf.mo_coeff, mf.mo_occ
    vresp = mf.gen_response(singlet=True, hermi=2)
    orbo = mo_coeff[:, mo_occ > 0]
    nocc = orbo.shape[1]
    nmo = mo_coeff.shape[1]

    # Taille maximale d'un paquet de matrices densité envoyé au constructeur J/K. Le solveur de Krylov en
    # accumule de plus en plus au fil des itérations ; PySCF alloue alors un tampon unique proportionnel à
    # (nombre de matrices) × nao², par fil d'exécution. C'est cette allocation qui échouait :
    # « malloc(1600014016) failed in CVHFallocate_JKArray », soit 1,6 Go d'un seul tenant — refusé par Windows
    # bien avant que la mémoire libre soit épuisée. En traitant les matrices par paquets, le résultat est
    # rigoureusement identique (l'opérateur est linéaire) mais le tampon reste borné.
    CHUNK = 6

    def vind(mo1):
        mo1 = np.asarray(mo1).reshape(-1, nmo, nocc)
        out = []
        for s0 in range(0, len(mo1), CHUNK):
            part = mo1[s0:s0 + CHUNK]
            dm1 = np.asarray([reduce(np.dot, (mo_coeff, x * 2, orbo.T.conj())) for x in part])
            dm1 = np.asarray([d - d.conj().T for d in dm1])
            out.append(lib.einsum("xpq,pi,qj->xij", vresp(dm1), mo_coeff.conj(), orbo))
            del dm1
        return np.concatenate(out, axis=0).ravel()
    return vind


def nmr_object(mf):
    from pyscf.prop.nmr import rhf as rhf_nmr
    try:
        from pyscf.prop.nmr import rks as rks_nmr
    except Exception:
        rks_nmr = None
    is_dft = hasattr(mf, "xc")

    class NmrRKS(rks_nmr.NMR if rks_nmr else rhf_nmr.NMR):
        def solve_mo1(self, mo_energy=None, mo_coeff=None, mo_occ=None, h1=None, s1=None, with_cphf=None):
            hyb = self._scf._numint.libxc.is_hybrid_xc(self._scf.xc)
            return rhf_nmr.solve_mo1(self, mo_energy, mo_coeff, mo_occ, h1, s1,
                                     gen_vind(self._scf) if hyb else False)

    class NmrRHF(rhf_nmr.NMR):
        def solve_mo1(self, mo_energy=None, mo_coeff=None, mo_occ=None, h1=None, s1=None, with_cphf=None):
            return rhf_nmr.solve_mo1(self, mo_energy, mo_coeff, mo_occ, h1, s1, gen_vind(self._scf))
    return (NmrRKS if (is_dft and rks_nmr) else NmrRHF)(mf)


# ------------------------------------------------------------------ dispersion D3(BJ)
# Noms de méthode attendus par simple-dftd3 pour ses paramètres D3(BJ) (vérifiés un par un).
D3_ALIAS = {"wb97x": "wb97x", "r2scan": "r2scan", "pbe0": "pbe0", "b3lyp": "b3lyp", "pbe": "pbe",
            "revpbe": "revpbe", "tpssh": "tpssh", "m06-2x": "m062x"}


def d3_terms(mol, method):
    """(énergie, gradient) de la correction D3(BJ) ; (0, 0) si le paquet dftd3 est absent."""
    try:
        from dftd3.interface import DispersionModel, RationalDampingParam
    except Exception as e:
        say("D3 indisponible (%s) : calcul SANS dispersion" % e)
        return 0.0, None
    m = DispersionModel(np.asarray(mol.atom_charges()), np.asarray(mol.atom_coords()))
    r = m.get_dispersion(RationalDampingParam(method=D3_ALIAS.get(method, method)), grad=True)
    return float(r["energy"]), np.asarray(r["gradient"])


# ------------------------------------------------------------------ construction de la méthode
def cube_grid(mol, n_target, margin=3.0):
    """Grille à PAS ISOTROPE englobant la molécule. Renvoie (points bohr, origine Å, pas Å, dimensions).

    Deux exigences dictent cette construction. D'abord le pas doit être le même dans les trois directions :
    l'extracteur de surface de Lilian prend un pas unique, et une grille anisotrope y produirait une
    surface déformée. Ensuite les états de charge (neutre, cation, anion) doivent partager EXACTEMENT la
    même grille, sinon leur différence ne veut rien dire — elle ne dépend donc que de la géométrie, de la
    marge et du pas, et d'aucun paramètre propre à un état.

    `n_target` fixe le nombre de points sur la plus grande dimension ; les autres s'en déduisent.
    """
    r = np.asarray(mol.atom_coords()) * BOHR
    lo = r.min(axis=0) - margin
    hi = r.max(axis=0) + margin
    h = float(max(hi - lo)) / max(2, int(n_target) - 1)
    dims = [int(np.floor((hi[k] - lo[k]) / h)) + 1 for k in range(3)]
    axes = [(lo[k] + np.arange(dims[k]) * h) / BOHR for k in range(3)]
    X, Y, Z = np.meshgrid(axes[0], axes[1], axes[2], indexing="ij")
    pts = np.stack([X.ravel(), Y.ravel(), Z.ravel()], axis=1)
    return pts, [float(x) for x in lo], h, dims


def bloc_points(nao, octets_par_point, budget_mo=256.0, mini=32, maxi=200000):
    """Combien de points traiter d'un coup pour que le bloc tienne dans `budget_mo`.

    POURQUOI PAS UN NOMBRE FIXE. On découpait par 2 000 points, ce qui va très bien tant que la base
    reste petite : le tableau intermédiaire vaut npoints × nao² × 8 octets, soit 20 Mo en STO-3G. Avec
    une base de qualité triple-zêta sur la même molécule, nao passe de 35 à plus de 300, le même bloc
    réclame 1,6 Go d'un seul tenant, et l'allocation est refusée :

        malloc(1600136696) failed in CVHFallocate_JKArray

    Le nombre de points n'est pas la bonne unité ; la mémoire l'est. On taille donc le bloc sur elle,
    et le calcul passe quelle que soit la base — plus lentement, avec plus de blocs, mais il passe.
    """
    par_point = max(1.0, float(octets_par_point))
    n = int(budget_mo * 1e6 / par_point)
    return max(int(mini), min(int(maxi), n))


def density_on(mol, dm, coords, chunk=None):
    """Densité électronique aux points donnés (bohr), par morceaux pour borner la mémoire."""
    from pyscf import dft
    out = np.empty(len(coords))
    if chunk is None:
        # nao valeurs par point, plus la densité elle-même : bien moins lourd que l'ESP, mais une base
        # de qualité triple-zêta sur une grille de deux millions de points en fait quand même beaucoup.
        chunk = bloc_points(mol.nao, mol.nao * 8.0 * 2.0, maxi=200000)
    for k in range(0, len(coords), chunk):
        sl = coords[k:k + chunk]
        ao = dft.numint.eval_ao(mol, sl)
        out[k:k + chunk] = dft.numint.eval_rho(mol, ao, dm)
    return out


def esp_on(mol, dm, coords, chunk=None):
    """Potentiel électrostatique moléculaire aux points donnés (bohr), en unités atomiques.

    V(r) = Σ_A Z_A/|r−R_A| − ∫ ρ(r')/|r−r'| d³r'. La partie électronique passe par les intégrales à trois
    centres avec des charges ponctuelles fictives aux points de grille ; elle est découpée, car sa taille
    vaut npoints × nao², ce qui atteint plusieurs gigaoctets sur une grille complète.
    """
    from pyscf import df, gto
    out = np.zeros(len(coords))
    charges = mol.atom_charges()
    rA = mol.atom_coords()
    if chunk is None:
        # nao² valeurs par point de grille, en double précision.
        chunk = bloc_points(mol.nao, mol.nao * mol.nao * 8.0, maxi=4096)
    for k in range(0, len(coords), chunk):
        sl = coords[k:k + chunk]
        d = np.linalg.norm(sl[:, None, :] - rA[None, :, :], axis=2)
        d = np.maximum(d, 1e-8)
        vn = (charges[None, :] / d).sum(axis=1)
        fake = gto.fakemol_for_charges(sl)
        ints = df.incore.aux_e2(mol, fake)
        ve = np.einsum("ijp,ij->p", ints, dm)
        out[k:k + chunk] = vn - ve
    return out


def build_mol(coords, job):
    from pyscf import gto
    atoms = [[el, tuple(float(c) for c in xyz)] for el, xyz in zip(job["elements"], coords)]
    mol = gto.Mole()
    mol.atom = atoms
    mol.basis = job["basis"] or "def2-svp"
    mol.charge = int(job["charge"])
    mol.spin = int(job["mult"]) - 1              # PySCF : 2S, donc multiplicité − 1
    mol.unit = "Angstrom"
    mol.verbose = 0
    # ---- MÉMOIRE ANNONCÉE À PySCF : jamais plus que ce que la machine peut réellement donner.
    #
    # Ce nombre n'est pas une limite, c'est une PROMESSE : PySCF s'en sert pour choisir ses algorithmes,
    # et dès qu'une étape semble tenir dedans il la fait en mémoire. En annonçant 4 Go par défaut sur une
    # machine qui n'en a pas autant de libre, on l'autorisait à tenter une allocation d'un gigaoctet et
    # demi qui échoue — « malloc(1600136696) failed in CVHFallocate_JKArray », puis arrêt sans résultat
    # après des minutes de calcul. On ne promet donc que ce qui est disponible à l'instant.
    mol.max_memory = _usable_memory_mb(float(job["memory_gb"]) * 1000)
    mol.build()
    return mol


def _usable_memory_mb(asked_mb: float) -> float:
    """Mémoire que l'on peut honnêtement promettre : le minimum entre ce qui est demandé et ce qui reste.

    On garde une réserve : l'interface, les tableaux de géométries et le système ont aussi besoin de
    place, et une allocation refusée au milieu d'une SCF perd tout le calcul.
    """
    free = _memoire_libre_mb()
    if free <= 0:
        # SANS MESURE, ON NE PROMET PAS CE QU'ON NE SAIT PAS TENIR.
        #
        # On rendait alors la totalité demandée. Sous Windows c'était le cas GÉNÉRAL — psutil n'est
        # pas toujours là et `os.sysconf` n'existe pas — si bien que ce garde-fou ne servait à rien
        # sur la plateforme même où il devait servir : PySCF se croyait autorisé à quatre gigaoctets
        # et tentait l'allocation d'un seul bloc qui échoue, « malloc(1600136696) failed », après
        # des minutes de calcul perdues. Faute de mesure, on s'en tient à une promesse modeste et
        # sûre : un calcul un peu plus lent vaut mieux qu'un calcul qui meurt à la fin.
        return max(400.0, min(asked_mb, 1500.0))
    return max(400.0, min(asked_mb, free * 0.6))


def _memoire_libre_mb() -> float:
    """Mémoire réellement disponible, en mégaoctets ; 0 si la machine ne veut pas le dire.

    Trois sources, de la plus précise à la plus répandue. La dernière est l'appel natif de Windows :
    sans elle, aucune des deux premières ne répond sur cette plateforme.
    """
    try:
        import psutil
        return float(psutil.virtual_memory().available) / 1e6
    except Exception:
        pass
    try:
        import os
        return os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 1e6
    except (ValueError, AttributeError, OSError):
        pass
    return _memoire_windows_mb()


def _memoire_windows_mb() -> float:
    """Mémoire libre vue par Windows, en mégaoctets ; 0 ailleurs ou en cas d'échec.

    Séparée pour être vérifiable : c'est la SEULE voie disponible sur la plateforme visée quand
    psutil n'est pas du voyage, et c'est donc elle qu'il faut pouvoir éprouver.
    """
    try:
        import ctypes

        class _ETAT(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

        etat = _ETAT()
        etat.dwLength = ctypes.sizeof(_ETAT)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(etat)):
            return float(etat.ullAvailPhys) / 1e6
    except Exception:
        pass
    return 0.0


def make_mf(mol, job):
    """Objet SCF (ou post-HF) prêt à tourner, avec solvatation implicite."""
    from pyscf import dft, scf
    method = job["method"]
    unrestricted = mol.spin != 0
    if method in ("hf", "mp2", "ccsd", "ccsd(t)"):
        mf = scf.UHF(mol) if unrestricted else scf.RHF(mol)
    else:
        mf = dft.UKS(mol, xc=method) if unrestricted else dft.RKS(mol, xc=method)
        # Grille fine demandée : les méta-GGA (SCAN, r2SCAN, M06-2X) ont des énergies qui oscillent de
        # quelques dixièmes de kcal/mol d'une grille à l'autre, ce qui suffit à fausser un profil
        # réactionnel ou des fréquences.
        mf.grids.level = 7 if job.get("finegrid") else int(job.get("grid", 3))
    # ---- APPROXIMATION DE LA RÉSOLUTION DE L'IDENTITÉ pour les grosses bases.
    #
    # Le nombre d'intégrales biélectroniques croît comme la quatrième puissance du nombre de fonctions de
    # base : à 200 fonctions, le tableau complet pèse déjà plus d'un gigaoctet et demi. L'approximation de
    # densité le remplace par un tableau en N²M, soit deux ordres de grandeur de moins, pour une erreur
    # sur les énergies RELATIVES de l'ordre de 0,1 kcal/mol — très en dessous de l'erreur de la méthode
    # elle-même, et sans effet visible sur un profil réactionnel. On ne l'impose qu'au-delà du seuil,
    # pour ne rien changer aux petits systèmes où le calcul exact ne coûte rien.
    nao = int(mol.nao_nr())
    if nao >= int(job.get("df_threshold", 160)) and method not in ("mp2", "ccsd", "ccsd(t)"):
        try:
            mf = mf.density_fit()
        except Exception:
            pass
    mf.max_cycle = int(job["maxiter"])
    # Convergence SCF resserrée : tout ce qui DÉRIVE l'énergie (fréquences, RMN, gradients) amplifie le
    # bruit de la SCF. Une tolérance relâchée donne des fréquences imaginaires fantômes de quelques cm⁻¹.
    mf.conv_tol = 1e-11 if job.get("tightscf") else 1e-9
    model = (job.get("pcm_model") or "").upper()
    eps = float(job.get("eps", 1.00059))
    if model in ("DDCOSMO",):
        mf = mf.ddCOSMO()
        mf.with_solvent.eps = eps
    elif model:
        mf = mf.PCM()
        mf.with_solvent.method = {"C-PCM": "C-PCM", "IEF-PCM": "IEF-PCM", "COSMO": "COSMO"}.get(job["pcm_model"], "C-PCM")
        mf.with_solvent.eps = eps
    return mf


def energy_of(mf, mol, job):
    """Énergie totale (SCF + post-HF éventuel + D3)."""
    e = mf.kernel()
    method = job["method"]
    extra = 0.0
    if method == "mp2":
        from pyscf import mp
        extra = mp.MP2(mf).kernel()[0]
    elif method == "ccsd(t)":
        from pyscf import cc
        ccsd = cc.CCSD(mf)
        ccsd.kernel()
        extra = ccsd.e_corr + ccsd.ccsd_t()
    ed = 0.0
    if job.get("d3"):
        ed = d3_terms(mol, method)[0]
    return float(e) + float(extra) + float(ed), float(ed)


class Scanner:
    """Énergie + gradient (SCF/DFT + D3) sous la forme attendue par geomeTRIC via PySCF."""

    def __init__(self, job):
        from pyscf import lib
        self.job = job
        self.base = None
        self.mol = None
        self.verbose = 0
        self.stdout = sys.stdout
        self.atmlst = None
        self.converged = True
        self.e_tot = None
        self.lib = lib

    def __call__(self, mol_or_geom, **kw):
        from pyscf import gto
        mol = mol_or_geom if isinstance(mol_or_geom, gto.Mole) else self.mol.set_geom_(mol_or_geom, inplace=False)
        mf = make_mf(mol, self.job)
        e = mf.kernel()
        g = mf.nuc_grad_method().kernel()
        if self.job.get("d3"):
            ed, gd = d3_terms(mol, self.job["method"])
            e += ed
            if gd is not None:
                g = g + gd
        self.mol = mol
        self.converged = bool(getattr(mf, "converged", True))
        self.e_tot = float(e)
        return float(e), np.asarray(g)


def constraints_file(job, path="constraints.txt"):
    cons = job.get("frozen") or []
    if not cons:
        return None
    lines = ["$freeze"] + ["distance %d %d" % (i + 1, j + 1) for i, j in cons]
    open(path, "w").write("\n".join(lines) + "\n")
    return path


def optimize(coords, job):
    """Optimisation geomeTRIC. Renvoie (coords optimisées en Å, énergie, convergence)."""
    from pyscf.geomopt import geometric_solver
    from pyscf import lib
    sc = Scanner(job)
    sc.mol = build_mol(coords, job)

    class Wrapped(lib.GradScanner):                      # geomeTRIC (via PySCF) accepte un GradScanner
        def __init__(self, inner):
            self.inner = inner
            self.mol = inner.mol
            self.base = inner
            self.verbose = 0
            self.stdout = sys.stdout
            self.atmlst = None

        def __call__(self, mol_or_geom, **kw):
            e, g = self.inner(mol_or_geom, **kw)
            self.mol = self.inner.mol
            self.e_tot = e
            return e, g

        @property
        def converged(self):
            return self.inner.converged
    w = Wrapped(sc)
    kw = {}
    cf = constraints_file(job)
    if cf:
        kw["constraints"] = cf
    if job.get("transition"):
        # ÉTAT DE TRANSITION : geomeTRIC monte vers le point selle au lieu de descendre vers le minimum.
        # La convergence n'a de sens qu'à partir d'une géométrie déjà proche du col ; partir d'un réactif
        # donne au mieux une géométrie absurde, au pire une divergence. Le contrôle des fréquences, lui,
        # est la seule preuve qu'on a bien trouvé un col : une et une seule fréquence imaginaire.
        kw["transition"] = True
    if job.get("tightopt"):
        # Seuils resserrés : avant des fréquences, un gradient résiduel laisse des modes mous bruités,
        # qui ressortent en fréquences imaginaires de quelques cm⁻¹ qui n'existent pas.
        kw["convergence_energy"] = 1e-7
        kw["convergence_grms"] = 1e-5
        kw["convergence_gmax"] = 2e-5
        kw["convergence_drms"] = 4e-5
        kw["convergence_dmax"] = 8e-5
    conv, mol_opt = geometric_solver.kernel(w, maxsteps=int(job["maxiter"]), assert_convergence=False, **kw)
    return np.asarray(mol_opt.atom_coords()) * BOHR, sc.e_tot, bool(conv)


def excited_states(mf, job):
    """États excités par TD-DFT (ou TD-HF) : énergies, forces d'oscillateur, longueurs d'onde.

    Renvoie une liste de dictionnaires prête à tracer. On garde la force d'oscillateur ET la longueur
    d'onde : un spectre UV se lit en nanomètres, mais c'est la force d'oscillateur qui dit si la bande
    sera visible ou si la transition est interdite.
    """
    from pyscf import tdscf
    n = max(1, int(job.get("nstates", 8)))
    td = tdscf.TDDFT(mf) if hasattr(mf, "xc") else tdscf.TDHF(mf)
    td.nstates = n
    td.kernel()
    out = []
    try:
        osc = td.oscillator_strength()
    except Exception:
        osc = [float("nan")] * n
    for k, e in enumerate(np.atleast_1d(td.e)):
        ev = float(e) * 27.211386245988
        if ev <= 1e-6:
            continue
        out.append({"state": k + 1, "ev": ev, "nm": 1239.841984 / ev,
                    "f": float(osc[k]) if k < len(osc) else float("nan")})
    return out


def atom_sum(mol, pop):
    """Somme une population par orbitale atomique sur chaque atome -> charge partielle."""
    q = []
    for ia in range(mol.natm):
        lo_, hi = mol.aoslice_by_atom()[ia][2:4]
        q.append(float(mol.atom_charge(ia) - pop[lo_:hi].sum()))
    return q


def charges_and_orbitals(mf, mol):
    out = {}
    dm = np.asarray(mf.make_rdm1())
    if dm.ndim == 3:
        dm = dm[0] + dm[1]
    s = mf.get_ovlp()
    try:                                               # Mulliken : diagonale de (D·S)
        out["mulliken"] = atom_sum(mol, np.einsum("ij,ji->i", dm, s).real)
    except Exception as e:
        out["props_error"] = str(e)
    try:                                               # Löwdin : diagonale de (S^½·D·S^½)
        import scipy.linalg
        s_half = scipy.linalg.sqrtm(np.asarray(s)).real
        out["lowdin"] = atom_sum(mol, np.einsum("ij,jk,ki->i", s_half, dm, s_half).real)
    except Exception as e:
        out["lowdin_error"] = str(e)
    try:
        dip = mf.dip_moment(unit="Debye", verbose=0)
        out["dipole"] = [float(x) for x in np.asarray(dip).ravel()]
    except Exception:
        pass
    try:
        from pyscf.tools import molden
        molden.from_mo(mol, "orbitals.molden", mf.mo_coeff, ene=mf.mo_energy, occ=mf.mo_occ)
        out["molden"] = "orbitals.molden"
    except Exception as e:
        out["molden_error"] = str(e)
    return out


def frequencies(mf, mol, job):
    """Fréquences harmoniques, intensités IR et thermochimie."""
    from pyscf.hessian import thermo
    h = mf.Hessian().kernel()
    info = thermo.harmonic_analysis(mol, h)
    freqs = [float(np.real(x)) if abs(np.imag(x)) < 1e-9 else -float(abs(np.imag(x)))
             for x in np.asarray(info["freq_wavenumber"]).ravel()]
    modes = np.asarray(info["norm_mode"])            # (nmode, natm, 3)
    # Les fréquences imaginaires sont stockées NÉGATIVES (convention de la plupart des logiciels) ; on en
    # publie le compte, parce que c'est lui qui dit si le point trouvé est un minimum ou un col.
    out = {"freqs": freqs, "freq_modes": [m.ravel().tolist() for m in modes],
           "n_imaginary": int(sum(1 for f in freqs if f < -1.0))}
    try:
        th = thermo.thermo(mf, info["freq_au"], float(job.get("temperature", 298.15)),
                           float(job.get("pressure", 101325.0)))
        out["enthalpy"] = float(np.asarray(th["H_tot"]).ravel()[0])
        out["gibbs_free_energy"] = float(np.asarray(th["G_tot"]).ravel()[0])
        out["zpe"] = float(np.asarray(th["ZPE"]).ravel()[0])
    except Exception as e:
        out["thermo_error"] = str(e)
    try:                                              # intensités IR : dérivées du dipôle (champ moyen)
        out["ir_intensities"] = ir_intensities(mf, mol, modes)
    except Exception as e:
        out["ir_error"] = str(e)
    return out


def ir_intensities(mf, mol, modes):
    """Intensités IR (km/mol) par différences finies du moment dipolaire le long de chaque mode normal."""
    step = 0.01                                        # Å
    base_coords = np.asarray(mol.atom_coords()) * BOHR
    out = []
    for m in modes:
        d = np.asarray(m).reshape(-1, 3)
        dips = []
        for sign in (+1, -1):
            c = base_coords + sign * step * d
            m2 = build_mol(c.tolist(), job)
            mf2 = make_mf(m2, job)
            mf2.kernel()
            dips.append(np.asarray(mf2.dip_moment(unit="au", verbose=0)).ravel())
        dmu = (dips[0] - dips[1]) / (2 * step / BOHR)  # ua / bohr
        out.append(float(np.dot(dmu, dmu) * 974.8801))  # -> km/mol
    return out


def nmr_shieldings(mf, mol, job):
    """Écrans isotropes σ (ppm) par GIAO.

    `pyscf.prop.nmr` refuse un objet SCF habillé par un modèle de solvatation : la réponse du continuum au champ
    magnétique n'est pas implémentée. On garde donc les orbitales SOLVATÉES (c'est l'effet dominant du solvant sur σ)
    et on applique les opérateurs magnétiques en phase gaz. L'approximation est écrite dans le compte rendu et dans
    « Détails » : le solvant agit sur la densité et sur la géométrie, pas sur la réponse magnétique elle-même.
    """
    patch_numint()
    bare = job.get("pcm_model") and getattr(mf, "with_solvent", None) is not None
    target = mf
    if bare:
        plain = dict(job)
        plain["pcm_model"] = ""
        target = make_mf(mol, plain)
        target.mo_coeff, target.mo_occ, target.mo_energy = mf.mo_coeff, mf.mo_occ, mf.mo_energy
        target.converged = True
        target.e_tot = mf.e_tot
        # La GRILLE de ce nouvel objet n'a jamais été construite : il n'a pas tourné, on lui a seulement
        # recopié des orbitales. Certaines versions de PySCF la construisent toutes seules au premier besoin,
        # d'autres non, et le calcul s'arrête alors sur
        #     ngrids = len(grids.weights)  ->  TypeError: object of type 'NoneType' has no len()
        # au tout début des écrans GIAO, dans get_vxc_giao. On la construit donc explicitement ici. Vérifié :
        # avec ou sans cette ligne, là où les deux chemins aboutissent, les écrans sont identiques.
        g = getattr(target, "grids", None)
        if g is not None and getattr(g, "weights", None) is None:
            try:
                g.build()
            except Exception as e:
                say("grille d'intégration : construction impossible (%s)" % e)
    s = nmr_object(target).kernel()
    return [float(np.trace(np.asarray(x)) / 3.0) for x in s], bool(bare)


# ------------------------------------------------------------------ programme principal
try:
    patch_numint()
    from pyscf import lib as pyscf_lib
    pyscf_lib.num_threads(int(job["threads"]))
    coords = [list(map(float, c)) for c in job["coords"]]
    task = job["task"]
    res["pyscf_version"] = __import__("pyscf").__version__

    want0 = set(job.get("want") or ())
    if (task in ("opt", "optfreq", "nmr_opt", "esp_opt", "esp_optfreq", "fukui_opt", "optts", "optts_freq")
            or (want0 & {"opt", "optts"})):
        job["transition"] = (task in ("optts", "optts_freq")) or ("optts" in want0)
        etape("optimisation de la géométrie")
        progress(0, 2, "optimisation de la géométrie…")
        coords, e_opt, conv = optimize(coords, job)
        res["geometry"] = np.asarray(coords).tolist()
        res["converged"] = conv
        if not conv:
            say("ATTENTION : l'optimisation n'a pas convergé en %d cycles" % job["maxiter"])

    mol = build_mol(coords, job)
    mf = make_mf(mol, job)
    etape("calcul électronique")
    progress(1, 2, "calcul électronique…")
    e_tot, e_disp = energy_of(mf, mol, job)
    res["energy"] = e_tot
    res["e_dispersion"] = e_disp
    res["geometry"] = (np.asarray(mol.atom_coords()) * BOHR).tolist()

    if task != "scan":
        # TOUTES les tâches écrivent le molden : les lobes doivent être affichables après n'importe quel calcul,
        # sans avoir à relancer un calcul dédié. Le coût est celui d'une écriture de fichier.
        res.update(charges_and_orbitals(mf, mol))
    # Les propriétés demandées forment un ENSEMBLE, pas un choix unique. Avec une seule tâche, cocher
    # « Opt + Freq + TDDFT » n'en gardait qu'une et laissait croire que les autres avaient échoué ; elles
    # n'avaient jamais été lancées. `want` est rempli par l'interface ; vide, on retombe sur la tâche
    # seule, ce qui garde intacts le scan et le criblage, qui n'en envoient pas.
    want = set(job.get("want") or ())
    def asked(name, tasks):
        return (name in want) or (task in tasks)

    if asked("freq", ("freq", "optfreq", "optts_freq", "esp_optfreq")):
        # On dit POURQUOI on les calcule : voir un spectre infrarouge apparaître sans l'avoir demandé
        # fait légitimement douter de ce que le logiciel est en train de faire.
        if want & {"esp", "fukui"} and task in ("optfreq", "optts_freq"):
            say("les fréquences sont calculées parce que la tâche choisie est « %s » ; ni l'ESP ni les "
                "fonctions de Fukui n'en ont besoin — une tâche « Optimisation » seule suffirait et "
                "ferait l'économie du hessien, de loin la partie la plus chère de ce calcul." % task)
        etape("fréquences harmoniques")
        progress(1, 2, "fréquences harmoniques…")
        res.update(frequencies(mf, mol, job))
        # Vérification de la NATURE du point trouvé. C'est la seule chose qui distingue un état de
        # transition d'une géométrie quelconque, et elle est systématiquement oubliée : un minimum n'a
        # aucune fréquence imaginaire, un état de transition en a exactement une.
        ni = int(res.get("n_imaginary", 0))
        is_ts = (task in ("optts", "optts_freq")) or ("optts" in want)
        n_want = 1 if is_ts else 0
        res["imaginary_ok"] = (ni == n_want)
        if ni != n_want:
            say("ATTENTION : %d fréquence(s) imaginaire(s) trouvée(s), %d attendue(s) pour %s."
                % (ni, n_want, "un état de transition" if is_ts else "un minimum"))
    if asked("tddft", ("tddft",)):
        progress(1, 2, "états excités (TD-DFT)…")
        res["excited"] = excited_states(mf, job)
    if asked("nmr", ("nmr", "nmr_opt")):
        progress(1, 2, "écrans RMN (GIAO)…")
        res["shieldings"], res["nmr_gas_operators"] = nmr_shieldings(mf, mol, job)
    if asked("esp", ("esp", "esp_opt")):
        etape("potentiel électrostatique")
        # CARTE ESP. On calcule la densité ET le potentiel électrostatique sur la MÊME grille, puis on les
        # écrit en binaire à côté du résultat : l'interface en tire la surface d'isodensité et y interpole
        # le potentiel. Passer ces tableaux par le fichier JSON serait absurde — plusieurs mégaoctets de
        # chiffres en texte.
        # DEUX GRILLES, ET C'EST VOULU. La forme de la surface vient de la DENSITÉ : elle doit être fine,
        # sinon on voit les facettes des triangles. Le POTENTIEL, lui, varie lentement dans l'espace et
        # coûte cher — ce sont ses intégrales qui prennent les minutes. On calcule donc la densité sur une
        # grille deux fois plus fine dans chaque direction, et le potentiel sur la grille demandée ; le
        # potentiel est ensuite interpolé sur la surface, ce qui est sans conséquence pour une grandeur
        # aussi régulière. Résultat : une surface lisse pour le prix d'une grille grossière.
        n = int(job.get("esp_grid", 64))
        dm = mf.make_rdm1()
        if getattr(dm, "ndim", 2) == 3:            # calcul à couches ouvertes : α + β
            dm = dm[0] + dm[1]
        fine = min(2 * n, 220)
        pts_f, orig_f, h_f, dims_f = cube_grid(mol, fine)
        progress(1, 2, "densité sur %dx%dx%d = %d points…"
                 % (dims_f[0], dims_f[1], dims_f[2], len(pts_f)))
        rho = density_on(mol, dm, pts_f).reshape(dims_f)
        pts_c, orig_c, h_c, dims_c = cube_grid(mol, n)
        progress(1, 2, "potentiel électrostatique sur %d points (la partie coûteuse)…" % len(pts_c))
        esp = esp_on(mol, dm, pts_c).reshape(dims_c)
        np.save("esp_rho.npy", rho.astype(np.float32))
        np.save("esp_pot.npy", esp.astype(np.float32))
        res["esp"] = {"dims": dims_f, "origin": orig_f, "step": h_f, "rho_file": "esp_rho.npy",
                      "pot_dims": dims_c, "pot_origin": orig_c, "pot_step": h_c,
                      "pot_file": "esp_pot.npy", "n_points": int(len(pts_c)),
                      "pot_min": float(esp.min()), "pot_max": float(esp.max())}

    if asked("fukui", ("fukui", "fukui_opt")):
        etape("fonctions de Fukui")
        # FONCTIONS DE FUKUI, à partir de trois calculs sur la MÊME géométrie et la MÊME grille :
        #   f⁻ = ρ(N) − ρ(N−1)  : où la molécule donne un électron — sites d'attaque électrophile
        #   f⁺ = ρ(N+1) − ρ(N)  : où elle en accepte un — sites d'attaque nucléophile
        #   f⁰ = (f⁺ + f⁻)/2    : attaque radicalaire
        # La grille est construite sur la géométrie seule, donc identique pour les trois états : c'est la
        # condition pour que la différence ait un sens.
        n = int(job.get("fukui_grid", 56))
        pts, orig, h, dims = cube_grid(mol, n)

        def _dm_for(dcharge, dmult, depart=None):
            sub = dict(job)
            sub["charge"] = int(job["charge"]) + dcharge
            sub["mult"] = max(1, int(job["mult"]) + dmult)
            m2 = build_mol(coords, sub)
            mf2 = make_mf(m2, sub)
            # ON PART DE LA DENSITÉ DU NEUTRE. Un ion ne diffère du neutre que d'un électron sur des
            # dizaines : repartir de la superposition d'atomes refait un chemin déjà parcouru. Le point
            # fixe est le même, donc le résultat aussi. Mesuré sur cyclopentane/STO-3G : aucun gain
            # visible, le temps passant ailleurs. Gardé parce que l'écart se creuse avec la taille du
            # système, où la SCF finit par dominer — mais ce n'est pas ce qui explique les minutes d'un
            # petit calcul, et il serait malhonnête de le laisser croire.
            g0 = None
            if depart is not None:
                try:
                    d = np.asarray(depart, float)
                    # Une fonction à couches ouvertes attend une densité par spin.
                    g0 = np.array([d / 2.0, d / 2.0]) if getattr(mf2, "unrestricted", None) or \
                        sub["mult"] > 1 else d
                except Exception:
                    g0 = None
            try:
                mf2.kernel(dm0=g0) if g0 is not None else mf2.kernel()
            except Exception:
                mf2.kernel()
            d = mf2.make_rdm1()
            if getattr(d, "ndim", 2) == 3:
                d = d[0] + d[1]
            return m2, d, float(mf2.e_tot)

        progress(1, 3, "état neutre…")
        dm0 = mf.make_rdm1()
        if getattr(dm0, "ndim", 2) == 3:
            dm0 = dm0[0] + dm0[1]
        r0 = density_on(mol, dm0, pts)
        progress(2, 3, "cation (N−1 électrons)…")
        mc, dmc, e_cat = _dm_for(+1, +1, depart=dm0)
        rc = density_on(mc, dmc, pts)
        progress(3, 3, "anion (N+1 électrons)…")
        ma, dma, e_an = _dm_for(-1, +1, depart=dm0)
        ra = density_on(ma, dma, pts)
        np.save("fukui_plus.npy", (ra - r0).reshape(dims).astype(np.float32))
        np.save("fukui_minus.npy", (r0 - rc).reshape(dims).astype(np.float32))
        np.save("fukui_zero.npy", ((ra - rc) / 2.0).reshape(dims).astype(np.float32))
        res["fukui"] = {"dims": dims, "origin": orig, "step": h,
                        "plus_file": "fukui_plus.npy", "minus_file": "fukui_minus.npy",
                        "zero_file": "fukui_zero.npy",
                        "e_neutral": float(e_tot), "e_cation": e_cat, "e_anion": e_an,
                        "ip": e_cat - float(e_tot), "ea": float(e_tot) - e_an}

    if task in ("scan2d", "scan_seq"):
        # ---- SCAN À DEUX COORDONNÉES.
        #
        # « scan2d » explore la GRILLE complète des deux coordonnées : chaque image est optimisée avec les
        # DEUX distances gelées, ce qui donne une surface d'énergie potentielle. « scan_seq » enchaîne au
        # contraire deux scans à une coordonnée, le second partant de la géométrie d'arrivée du premier :
        # c'est le déroulé d'un mécanisme en deux temps (approche, puis rupture), et non une surface.
        #
        # Le balayage de la grille se fait EN SERPENTIN (une ligne dans un sens, la suivante dans l'autre).
        # En repartant chaque fois du bord opposé, on redemanderait à la géométrie un saut brutal, ce qui
        # fait diverger l'optimisation ou, pire, la fait tomber dans une autre vallée — on obtient alors
        # une surface avec une marche artificielle au milieu.
        pairs = job["scan_pairs"]
        frags = job["scan_fragments"]
        grids = job["scan_grids"]
        t_start = time.time()

        def _pct(k, n, t0):
            """« 37/120 — 31 % — reste ≈ 4 min ». Sans pourcentage ni estimation, un scan de deux heures
            est impossible à distinguer d'un calcul bloqué."""
            frac = k / max(1, n)
            el = time.time() - t0
            rest = ""
            if k:
                left = el / k * (n - k)
                rest = " — reste ≈ %s" % ("%.0f s" % left if left < 90 else "%.0f min" % (left / 60.0))
            return "%d/%d — %.0f %%%s" % (k, n, 100.0 * frac, rest)

        def place(c, pair, frag, target):
            """Impose la distance `target` au couple `pair` en déplaçant le fragment `frag`."""
            a, b = pair
            v = c[b] - c[a]
            L = float(np.linalg.norm(v))
            if L < 1e-9:
                return c
            c = np.array(c, float)
            c[frag] = c[frag] + v / L * (target - L)
            return c

        def one_point(c, frozen, maxit):
            sub = dict(job)
            sub["frozen"] = [list(f) for f in frozen]
            sub["maxiter"] = min(int(job["maxiter"]), maxit)
            c2, e2, cv = optimize(np.asarray(c).tolist(), sub)
            return np.asarray(c2), float(e2), bool(cv)

        if task == "scan2d":
            n1, n2 = len(grids[0]), len(grids[1])
            total = n1 * n2
            cur = np.array(coords, float)
            rows = []
            done = 0
            for a, d1 in enumerate(grids[0]):
                line = []
                order = list(enumerate(grids[1]))
                if a % 2:
                    order = order[::-1]            # serpentin : on repart d'où l'on vient
                for b, d2 in order:
                    cur = place(cur, pairs[0], frags[0], d1)
                    cur = place(cur, pairs[1], frags[1], d2)
                    cur, e, cv = one_point(cur, [pairs[0], pairs[1]], 150)
                    line.append({"i": a, "j": b,
                                 "d1": float(np.linalg.norm(cur[pairs[0][1]] - cur[pairs[0][0]])),
                                 "d2": float(np.linalg.norm(cur[pairs[1][1]] - cur[pairs[1][0]])),
                                 "E": e, "geom": cur.tolist(), "converged": cv})
                    done += 1
                    progress(done, total, _pct(done, total, t_start))
                line.sort(key=lambda z: z["j"])
                rows.append(line)
            res["scan2d"] = {"axis1": [float(x) for x in grids[0]],
                             "axis2": [float(x) for x in grids[1]],
                             "pairs": [list(pairs[0]), list(pairs[1])],
                             "energies": [[pt["E"] for pt in line] for line in rows],
                             "converged": [[bool(pt["converged"]) for pt in line] for line in rows],
                             "geoms": [[pt["geom"] for pt in line] for line in rows]}
            res["energy"] = min(pt["E"] for line in rows for pt in line)
        else:
            # Deux scans à la suite, le second reprenant la géométrie d'arrivée du premier. Les deux
            # séries sont renvoyées dans UNE liste continue, avec le numéro de l'étape : c'est ce qui
            # permet de n'avoir qu'un seul graphe et une seule animation pour les deux.
            cur = np.array(coords, float)
            legs = []
            total = sum(len(g) for g in grids)
            done = 0
            for leg in range(2):
                pts = []
                for d in grids[leg]:
                    cur = place(cur, pairs[leg], frags[leg], d)
                    cur, e, cv = one_point(cur, [pairs[leg]], 200)
                    pts.append({"d": float(np.linalg.norm(cur[pairs[leg][1]] - cur[pairs[leg][0]])),
                                "E": e, "geom": cur.tolist(), "converged": cv, "leg": leg})
                    done += 1
                    progress(done, total, "étape %d — %s"
                             % (leg + 1, _pct(done, total, t_start)))
                legs.append(pts)
            res["scan_seq"] = {"legs": legs, "pairs": [list(pairs[0]), list(pairs[1])]}
            res["scan"] = legs[0] + legs[1]          # série continue, pour le graphe et l'animation
            res["energy"] = legs[-1][-1]["E"] if legs[-1] else None
        try:
            m_end = build_mol(np.asarray(cur).tolist(), job)
            mf_end = make_mf(m_end, job)
            mf_end.kernel()
            res.update(charges_and_orbitals(mf_end, m_end))
        except Exception as e:
            res["molden_error"] = str(e)

    if task == "scan":
        i, j = job["scan_pair"]
        frag = job["scan_fragment"]
        pts = []
        cur = np.array(coords, float)
        targets = job["scan_targets"]
        for k, d in enumerate(targets):
            v = cur[j] - cur[i]
            L = float(np.linalg.norm(v))
            cur[frag] = cur[frag] + v / L * (d - L)
            sub = dict(job)
            sub["frozen"] = [[i, j]]
            sub["maxiter"] = min(int(job["maxiter"]), 200)
            c2, e2, cv = optimize(cur.tolist(), sub)
            cur = np.asarray(c2)
            pt = {"d": float(np.linalg.norm(cur[j] - cur[i])), "E": float(e2), "geom": cur.tolist(), "converged": cv}
            if job.get("scan_freq"):
                m2 = build_mol(cur.tolist(), job)
                mf2 = make_mf(m2, job)
                mf2.kernel()
                try:
                    pt["n_imag"] = int(sum(1 for x in frequencies(mf2, m2, job)["freqs"] if x < -50.0))
                except Exception:
                    pt["n_imag"] = None
            pts.append(pt)
            progress(k + 1, len(targets), "image %d/%d" % (k + 1, len(targets)))
        res["scan"] = pts
        try:                                        # orbitales de la DERNIÈRE image : un scan aussi doit en donner
            m_end = build_mol(cur.tolist(), job)
            mf_end = make_mf(m_end, job)
            mf_end.kernel()
            res.update(charges_and_orbitals(mf_end, m_end))
        except Exception as e:
            res["molden_error"] = str(e)
        res["energy"] = pts[-1]["E"] if pts else None
    etape(None)
    res["ok"] = True
except Exception:
    res["error"] = traceback.format_exc()
json.dump(res, open("result.json", "w"))
'''


def build_job(s: PyscfSettings, elements: List[str], coords, extra: Optional[dict] = None) -> dict:
    name, method, basis, _stars, d3, _note = level(s.level_index)
    # Couple libre : quand l'interface a choisi une fonctionnelle et une base indépendamment, ce choix
    # l'emporte sur le couple tout fait désigné par `level_index`. Les couples tout faits restent utilisés
    # par le reste du programme (scan, criblage), d'où la cohabitation.
    if s.method:
        method = s.method
        basis = s.basis or basis
        d3 = bool(s.d3)
        name = s.level_name or ("%s%s/%s" % (method, "-D3BJ" if d3 else "", basis))
    job = {"elements": list(elements), "coords": [list(map(float, c)) for c in coords],
           "charge": int(s.charge), "mult": max(1, int(s.multiplicity)), "method": method, "basis": basis,
           "task": s.task, "pcm_model": s.pcm_model, "solvent": s.solvent, "eps": eps_of(s.solvent),
           "d3": bool(d3), "threads": max(1, s.threads), "memory_gb": max(1, s.memory_gb),
           "maxiter": int(s.maxiter), "grid": int(s.grid), "frozen": [list(c) for c in s.constraints],
           "esp_grid": int(s.esp_grid), "fukui_grid": int(s.fukui_grid), "level_name": name,
           "tightscf": bool(s.tightscf), "tightopt": bool(s.tightopt), "finegrid": bool(s.finegrid),
           "nstates": int(s.nstates), "want": sorted(s.want)}
    if extra:
        job.update(extra)
    return job


def _manque_de_memoire(lignes) -> bool:
    """Le moteur s'est-il arrêté faute de place ? C'est la seule panne qu'on sache reprendre seul."""
    bas = "\n".join(str(l) for l in lignes).lower()
    return (("malloc" in bas and "failed" in bas)
            or "cvhfallocate" in bas or "bad_alloc" in bas
            or "not enough memory" in bas or "memoryerror" in bas)


def explain_failure(lines, code: int, job: dict) -> str:
    """Transforme la fin du journal en une phrase qui dit QUOI FAIRE.

    « PySCF n'a rien produit (code 1) » n'apprend rien à personne. Les causes d'arrêt d'un moteur de
    chimie quantique sont peu nombreuses et chacune a une parade concrète ; il suffit de les reconnaître.
    """
    txt = "\n".join(lines)
    low = txt.lower()
    nao_hint = ""
    for ln in lines:
        if "malloc(" in ln and "failed" in ln:
            try:
                size = int(ln.split("malloc(")[1].split(")")[0])
                nao_hint = " (%.1f Go demandés d'un coup)" % (size / 1e9)
            except (ValueError, IndexError):
                pass
            break
    if "cvhfallocate" in low or ("malloc" in low and "failed" in low and "jkarray" in low):
        # Celle-là a une cause PRÉCISE, et il serait malhonnête de la ranger avec les manques de
        # mémoire ordinaires : le bloc d'intégrales était taillé en NOMBRE DE POINTS et non en
        # mémoire, si bien qu'une grande base le faisait enfler sans limite. Corrigé depuis ; le
        # message reste pour les calculs relancés depuis un dossier plus ancien.
        # LE MESSAGE DIT CE QUI S'EST PASSÉ, et rien de plus.
        #
        # Il annonçait « intégrales sur grille » — ce n'en sont pas, c'est la construction des
        # termes de Coulomb et d'échange — puis affirmait que la version en cours supprimait la
        # cause. C'était faux là où le problème se pose : la mesure de mémoire disponible reposait
        # sur un appel absent de Windows, et le garde-fou n'y limitait rien. Promettre une
        # correction qu'on n'a pas faite envoie chercher ailleurs.
        return ("Mémoire insuffisante pendant la construction des termes de Coulomb et d'échange%s. "
                "Le calcul a déjà été repris une fois avec une promesse de mémoire réduite, sans "
                "succès. Trois parades, de la plus simple à la plus radicale : réduire le nombre de "
                "fils de calcul dans « Extras » — chaque fil réserve sa propre place —, prendre une "
                "base plus petite, dont la taille des tableaux suit la quatrième puissance, ou "
                "fermer les autres applications. Pour un scan, un niveau semi-empirique (GFN2-xTB) "
                "fait le même travail sans ce coût." % nao_hint)
    if "malloc" in low and "failed" in low:
        return ("Mémoire insuffisante%s. Le système a refusé une allocation et le calcul s'est arrêté. "
                "Trois parades, de la plus simple à la plus radicale : réduire le nombre de fils de "
                "calcul dans « Extras » (chaque fil réserve sa propre place), prendre une base plus "
                "petite — c'est elle qui fixe la taille des tableaux, qui croissent comme sa quatrième "
                "puissance —, ou fermer les autres applications. Pour un scan, un niveau semi-empirique "
                "(GFN2-xTB) fait le même travail sans ce coût." % nao_hint)
    if "not enough memory" in low or "memoryerror" in low or "bad_alloc" in low:
        return ("Mémoire insuffisante. Réduis le nombre de fils de calcul dans « Extras », ou prends une "
                "base plus petite.")
    if "not converge" in low and "scf" in low:
        return ("La SCF n'a pas convergé. Essaie une géométrie de départ plus raisonnable, une base plus "
                "petite pour dégrossir, ou augmente le nombre d'itérations dans « Extras ».")
    if "basis" in low and ("not found" in low or "does not exist" in low):
        return ("Cette base n'existe pas pour l'un des éléments de la molécule. Les bases de Pople "
                "(6-31G…) ne couvrent pas les éléments lourds : prends une base def2, qui va jusqu'au "
                "radon.")
    if "keyboardinterrupt" in low or code in (-2, 130):
        return "Calcul interrompu."
    last = [l for l in lines if l.strip()][-6:]
    if last:
        return ("Le moteur s'est arrêté sans produire de résultat (code %d). Fin du journal :\n  %s"
                % (code, "\n  ".join(last)))
    return "Le moteur s'est arrêté sans produire de résultat (code %d)." % code


def run(workdir: Path, job: dict, log: Callable[[str], None], cancel: Optional[Callable[[], bool]] = None,
        holder: Optional[list] = None) -> dict:
    py = manager.python_exe()
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    if py is None or not manager.pyscf_ok():
        return {"ok": False, "error": "PySCF est absent de cette installation de Lilian (menu Calcul → Moteurs de calcul… "
                                      "pour le détail)."}
    (workdir / "job.json").write_text(json.dumps(job), encoding="utf-8")
    (workdir / "worker.py").write_text(WORKER, encoding="utf-8")
    rf = workdir / "result.json"
    if rf.exists():
        rf.unlink()
    env = manager.child_env({"OMP_NUM_THREADS": str(job["threads"]), "PYSCF_MAX_MEMORY": str(int(job["memory_gb"]) * 1000),
                             "PYSCF_TMPDIR": str(workdir)})
    # LE JOURNAL EST GARDÉ, toujours, et pas seulement montré. « Voir le journal » suppose que la
    # fenêtre est encore ouverte et qu'on a pensé à faire défiler : à la première erreur un peu longue,
    # tout est perdu. On écrit donc chaque ligne dans un fichier au fur et à mesure, et on en donne le
    # chemin en cas d'échec — c'est ce fichier qu'on peut joindre à un message pour demander de l'aide.
    jl = workdir / "journal_pyscf.txt"
    lignes = []

    def garder(ligne):
        lignes.append(str(ligne))
        try:
            with open(jl, "a", encoding="utf-8") as f:
                f.write(str(ligne) + "\n")
        except Exception:
            pass
        log(ligne)

    try:
        jl.write_text("", encoding="utf-8")
        jl_txt = "\n".join("%s = %r" % (k, v) for k, v in sorted(job.items()) if k != "coords")
        with open(jl, "a", encoding="utf-8") as f:
            f.write("--- réglages du calcul ---\n%s\n--- journal du moteur ---\n" % jl_txt)
    except Exception:
        pass
    code = manager.run_stream([str(py), "worker.py"], garder, cwd=str(workdir), env=env, cancel=cancel,
                              holder=holder)
    # ---- UNE ALLOCATION REFUSÉE NE DOIT PAS COÛTER TOUT LE CALCUL.
    #
    # Le moteur s'arrêtait net, après parfois plusieurs minutes, et il fallait tout relancer à la
    # main avec d'autres réglages — en devinant lesquels. Or la parade est connue et mécanique :
    # promettre moins. PySCF choisit alors des algorithmes qui travaillent par blocs, un peu plus
    # lents mais qui tiennent dans la place disponible. On reprend donc une fois, de nous-mêmes,
    # avec la moitié de la mémoire et en le disant. Le chercheur décide de ce qu'il calcule ; il
    # n'a pas à deviner les réglages internes d'une bibliothèque.
    if not rf.exists() and not (cancel and cancel()) and _manque_de_memoire(lignes):
        reduit = max(1, int(job.get("memory_gb", 4)) // 2)
        if reduit < int(job.get("memory_gb", 4)):
            garder("Mémoire refusée par le système : on reprend le calcul en promettant %d Go "
                   "au lieu de %d." % (reduit, int(job["memory_gb"])))
            job = dict(job, memory_gb=reduit)
            (workdir / "job.json").write_text(json.dumps(job), encoding="utf-8")
            env = manager.child_env({"OMP_NUM_THREADS": str(job["threads"]),
                                     "PYSCF_MAX_MEMORY": str(int(job["memory_gb"]) * 1000),
                                     "PYSCF_TMPDIR": str(workdir)})
            code = manager.run_stream([str(py), "worker.py"], garder, cwd=str(workdir), env=env,
                                      cancel=cancel, holder=holder)
    if not rf.exists():
        raison = explain_failure(lignes, code, job)
        return {"ok": False,
                "error": "PySCF n'a rien produit (code %s).\n%s\n\nJournal complet, réglages compris, "
                         "dans :\n%s" % (code, raison, jl)}
    try:
        return json.loads(rf.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": _tr("résultat PySCF illisible : %s") % e}


def fragment_of(n: int, bonds: List[Tuple[int, int]], i: int, j: int) -> List[int]:
    """Atomes déplacés avec j quand on écarte i et j (composante de j, liaison i–j coupée)."""
    adj: Dict[int, List[int]] = {k: [] for k in range(n)}
    for a, b in bonds:
        if {a, b} == {i, j}:
            continue
        adj[a].append(b)
        adj[b].append(a)
    seen, todo = {j}, [j]
    while todo:
        k = todo.pop()
        for q in adj[k]:
            if q not in seen:
                seen.add(q)
                todo.append(q)
    return [j] if i in seen else sorted(seen)
