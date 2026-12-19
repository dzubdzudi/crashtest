"""Pilotage de xtb (GFN-FF / GFN1 / GFN2, ALPB) : commandes, exécution et lecture des sorties.

Port Python de la logique de l'appli mobile Lilian : mêmes options (`--gfn 2`, `--alpb`, `--chrg`, `--uhf`), mêmes fichiers
lus (charges, g98.out / vibspectrum, xtbscan.log, molden.input).
"""
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from lilian.engines import manager

FLOAT = re.compile(r"-?\d+\.\d+")
HARTREE_TO_KCAL = 627.5094740631

# nom affiché, option xtb, rang de précision (1 = rapide / grossier … 3 = meilleur des trois)
XTB_LEVELS = [
    ("GFN-FF (champ de force)", "--gfnff", 1, "très rapide ; pas d'orbitales"),
    ("GFN1-xTB", "--gfn 1", 2, "rapide ; semi-empirique"),
    ("GFN2-xTB", "--gfn 2", 3, "rapide ; recommandé pour la plupart des cas"),
]
# solvants ALPB reconnus par xtb 6.7
ALPB_SOLVENTS = ["water", "methanol", "acetonitrile", "dmso", "dmf", "acetone", "thf", "ch2cl2", "chcl3", "toluene",
                 "benzene", "hexane", "ether", "ethylacetate", "dioxane", "octanol", "woctanol", "aniline", "phenol",
                 "nitromethane", "cs2", "furane", "hexadecane", "benzaldehyde"]
ATOMIC_NUMBER = {s: i for i, s in enumerate(
    "X H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr Rb Sr Y Zr "
    "Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe".split())}


@dataclass
class XtbSettings:
    level: str = "--gfn 2"          # une des options de XTB_LEVELS
    solvent: str = ""               # nom ALPB ou ""
    charge: int = 0
    multiplicity: int = 0           # 0 = automatique (selon la parité des électrons)
    cores: int = 1
    tight: bool = False
    maxiter: int = 500
    constraints: List[Tuple[int, int, float]] = field(default_factory=list)   # (i, j, d en Å) indices 0-based


def n_electrons(elements: List[str], charge: int) -> int:
    return sum(ATOMIC_NUMBER.get(e, 0) for e in elements) - charge


def base_args(s: XtbSettings, elements: List[str], dcharge: int = 0) -> List[str]:
    """Options communes : niveau, solvant, charge, spin (comme `xargs()` de l'appli mobile)."""
    chrg = s.charge + dcharge
    args = s.level.split()
    if s.solvent:
        args += ["--alpb", s.solvent]
    if chrg:
        args += ["--chrg", str(chrg)]
    ne = n_electrons(elements, chrg)
    known = all(ATOMIC_NUMBER.get(e, 0) > 0 for e in elements)
    if s.multiplicity and s.multiplicity > 1:
        args += ["--uhf", str(s.multiplicity - 1)]
    elif not s.multiplicity and known and ne % 2 != 0:
        args += ["--uhf", "1"]
    return args


def opt_input(s: XtbSettings, extra: str = "") -> str:
    """Fichier d'entrée xtb : maxcycle (500 par défaut) + contraintes de distance éventuelles."""
    t = f"$opt\n   maxcycle={s.maxiter}\n"
    t += "$constrain\n   force constant=1.0\n"
    for i, j, d in s.constraints:
        t += f"   distance: {i + 1}, {j + 1}, {d:.3f}\n"
    return t + extra + "$end\n"


def to_xyz(elements: List[str], coords, comment: str = "") -> str:
    lines = [str(len(elements)), comment]
    for e, (x, y, z) in zip(elements, coords):
        lines.append(f"{e:<2s} {x:16.8f} {y:16.8f} {z:16.8f}")
    return "\n".join(lines) + "\n"


def parse_xyz_coords(text: str) -> List[Tuple[str, float, float, float]]:
    L = text.strip().splitlines()
    n = int(L[0].strip())
    out = []
    for l in L[2:2 + n]:
        p = l.split()
        out.append((p[0], float(p[1]), float(p[2]), float(p[3])))
    return out


@dataclass
class RunResult:
    code: int
    out: str
    dir: Path


def run(workdir: Path, args: List[str], xyz_text: str, files: Optional[Dict[str, str]] = None, cores: int = 1,
        log: Callable[[str], None] = lambda s: None, cancel: Optional[Callable[[], bool]] = None,
        holder: Optional[list] = None, tick: Optional[Callable[[Path], None]] = None) -> RunResult:
    """Exécute xtb dans `workdir` (mol.xyz + fichiers annexes), renvoie le code et la sortie complète."""
    exe = manager.xtb_exe()
    workdir.mkdir(parents=True, exist_ok=True)
    (workdir / "mol.xyz").write_text(xyz_text, encoding="utf-8")
    for k, v in (files or {}).items():
        (workdir / k).write_text(v, encoding="utf-8")
    if exe is None:
        return RunResult(-1, "xtb est absent : installe les moteurs (menu Calcul → Moteurs de calcul…).", workdir)
    env = manager.child_env({"OMP_NUM_THREADS": str(max(1, cores)), "OPENBLAS_NUM_THREADS": str(max(1, cores)),
                             "MKL_NUM_THREADS": str(max(1, cores))})
    lines: List[str] = []

    def cb(l):
        lines.append(l)
        log(l)
        if tick:
            tick(workdir)
    code = manager.run_stream([str(exe), "mol.xyz"] + args, cb, cwd=str(workdir), env=env, cancel=cancel, holder=holder)
    out = "\n".join(lines)
    # Reprise automatique quand le champ auto-cohérent ne converge pas. C'est le cas typique d'un anion isolé
    # dans le vide (un HO⁻ qui s'approche d'un halogénure, par exemple) : la densité est diffuse et la
    # convergence patine. Le remède usuel est d'élever la température électronique, qui lisse les occupations
    # au voisinage du niveau de Fermi. MESURÉ sur le cas qui échouait : sans rien, xtb s'arrête (code 1,
    # « SCF not converged ») ; avec --etemp 1000, l'optimisation converge. La géométrie obtenue est une vraie
    # géométrie xtb, pas une approximation : seule la convergence est facilitée.
    if code != 0 and "SCF not converged" in out and "--etemp" not in " ".join(args) and not (cancel and cancel()):
        log("le champ auto-cohérent n'a pas convergé : reprise avec une température électronique plus élevée "
            "(--etemp 1000), remède usuel pour les espèces chargées en phase gaz")
        lines2: List[str] = []

        def cb2(l):
            lines2.append(l)
            log(l)
            if tick:
                tick(workdir)
        code = manager.run_stream([str(exe), "mol.xyz"] + args + ["--etemp", "1000"], cb2,
                                  cwd=str(workdir), env=env, cancel=cancel, holder=holder)
        out = "\n".join(lines2)
        if code == 0:
            log("convergence obtenue avec --etemp 1000")
    (workdir / "xtb.out").write_text(out, encoding="utf-8")
    return RunResult(code, out, workdir)


# ------------------------------------------------------------------ lecture des sorties
def grab(out: str, key: str) -> Optional[float]:
    m = list(re.finditer(r"(?i)" + key + r"\s+(-?[0-9.]+)", out))
    try:
        return float(m[-1].group(1)) if m else None
    except ValueError:
        return None


def parse_charges(out: str, workdir: Path, n: int) -> Tuple[List[float], List[float]]:
    """(Mulliken, CM5) : fichier `charges` + tableau « Mulliken/CM5 charges » de la sortie."""
    mull: List[float] = []
    f = workdir / "charges"
    if f.exists():
        for l in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                mull.append(float(l.strip()))
            except ValueError:
                pass
    cm5: List[float] = []
    lines = out.splitlines()
    idx = [i for i, l in enumerate(lines) if "Mulliken/CM5 charges" in l]
    if idx:
        h = idx[-1]
        rows = [[float(x) for x in FLOAT.findall(lines[h + k])] for k in range(1, n + 1) if h + k < len(lines)]
        if len(rows) == n and all(len(r) >= 2 for r in rows):
            if len(mull) != n:
                mull = [r[0] for r in rows]
            cm5 = [r[1] for r in rows]
    return mull, cm5


@dataclass
class Vib:
    freq: float
    ir: float
    disp: List[List[float]]          # (n, 3) normalisé : déplacement maximal = 1


def parse_g98(text: str, n: int) -> List[Vib]:
    lines = text.splitlines()
    res: List[Vib] = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if "Frequencies --" in l:
            fr = [float(x) for x in FLOAT.findall(l.split("--", 1)[1])]
            ir: List[float] = []
            j = i + 1
            while j < len(lines) and "Atom" not in lines[j]:
                if "IR Inten" in lines[j]:
                    ir = [float(x) for x in FLOAT.findall(lines[j].split("--", 1)[1])]
                j += 1
            d = [[[0.0, 0.0, 0.0] for _ in range(n)] for _ in fr]
            for a in range(n):
                if j + 1 + a >= len(lines):
                    break
                v = [float(x) for x in FLOAT.findall(lines[j + 1 + a])]
                for k in range(len(fr)):
                    for c in range(3):
                        idx = 3 * k + c
                        d[k][a][c] = (v[idx] if idx < len(v) else 0.0)
            for k in range(len(fr)):
                mx = max([1e-6] + [sum(c * c for c in row) ** 0.5 for row in d[k]])
                d[k] = [[c / mx for c in row] for row in d[k]]
                if fr[k] != 0.0:
                    res.append(Vib(fr[k], ir[k] if k < len(ir) else 0.0, d[k]))
            i = j + 1 + n
        else:
            i += 1
    return res


def parse_vibspectrum(text: str) -> List[Vib]:
    res = []
    for l in text.splitlines():
        s = l.strip()
        if s.startswith("#") or s.startswith("$"):
            continue
        v = [float(x) for x in FLOAT.findall(l)]
        if len(v) >= 2 and v[0] != 0.0:
            res.append(Vib(v[0], v[1], []))
    return res


def parse_scan(text: str, n: int):
    """xtbscan.log : suite d'images « n / ligne avec energy: … / n lignes xyz »."""
    L = text.splitlines()
    frames, energies = [], []
    er = re.compile(r"energy:\s+(-?\d+\.\d+)")
    i = 0
    while i + n + 1 < len(L):
        try:
            c = int(L[i].strip())
        except ValueError:
            break
        if c != n:
            break
        m = er.search(L[i + 1])
        if not m:
            break
        rows = []
        ok = True
        for k in range(n):
            p = L[i + 2 + k].split()
            if len(p) < 4:
                ok = False
                break
            rows.append((p[0], float(p[1]), float(p[2]), float(p[3])))
        if not ok:
            break
        frames.append(rows)
        energies.append(float(m.group(1)))
        i += n + 2
    return frames, energies


# Deux seuils, parce que « fréquence négative » et « point selle » ne sont pas la même chose :
#   * au-dessus de SOFT_LIMIT en valeur absolue, une fréquence négative est un vrai mode imaginaire : la structure
#     n'est pas un minimum (état de transition, conformère mal placé) ;
#   * entre -5 et -50 cm⁻¹, c'est presque toujours du bruit numérique sur une coordonnée très plate :
#     pseudo-rotation d'un cycle (le cyclopentane en est l'exemple d'école), rotation d'un méthyle, mouvement
#     relatif de deux molécules posées côte à côte. Se déplacer le long d'un tel mode ne mène nulle part, ce qui
#     explique que « suivre le mode imaginaire » n'y change rien.
IMAG_LIMIT = -5.0            # en dessous : fréquence comptée comme négative
SOFT_LIMIT = -50.0           # en dessous : vrai mode imaginaire


def classify_imag(vibs: List[Vib]) -> Tuple[int, int]:
    """(vrais modes imaginaires, modes mous) — voir IMAG_LIMIT / SOFT_LIMIT."""
    true_imag = sum(1 for v in vibs if v.freq < SOFT_LIMIT)
    soft = sum(1 for v in vibs if SOFT_LIMIT <= v.freq < IMAG_LIMIT)
    return true_imag, soft


def count_imag(vibs: List[Vib], tol: float = SOFT_LIMIT) -> int:
    """Nombre de VRAIS modes imaginaires (le seuil par défaut écarte les modes mous)."""
    return sum(1 for v in vibs if v.freq < tol)
