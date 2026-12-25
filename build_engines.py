"""Construit l'environnement des moteurs À EMBARQUER dans l'installeur de Lilian (exécuté par GitHub Actions).

Usage : python tools/build_engines.py engines

**Tout est dans l'installeur, il n'y a aucun bouton « installer » dans l'application.** On crée ici un environnement
Python complet (conda-forge + roues PyPI) que l'installeur pose à côté de Lilian.exe, et on le vérifie par de vrais
calculs. Si un composant OBLIGATOIRE manque, le script échoue : mieux vaut pas d'installeur qu'un installeur dont la
moitié des boutons sont gris.

Composants obligatoires :
  xtb, PySCF (+ dftd3, geomeTRIC, pyscf-properties, scipy, numpy),
  AutoDock Vina (exécutable), smina + Open Babel, Meeko, PDBFixer, OpenMM, OpenFF Toolkit + Interchange, MDTraj.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------------------- console Windows
# Les moteurs (xtb en tête) écrivent des caractères semi-graphiques et des symboles qui n'existent pas dans la page
# de code cp1252 que Windows donne par défaut à la sortie standard. Sans cette ligne, un simple `print` de la sortie
# de xtb lève UnicodeEncodeError et fait échouer une compilation de plus d'une heure dont TOUS les moteurs étaient
# pourtant corrects. On force donc l'UTF-8, et on remplace ce qui ne passerait pas au lieu d'abandonner.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:                                      # flux redirigé par un outil tiers : on continue
        pass


def say(*parts) -> None:
    """`print` qui ne peut pas tuer la compilation : en dernier recours on remplace les caractères fautifs."""
    try:
        print(*parts, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(*[str(p).encode(enc, "replace").decode(enc, "replace") for p in parts], flush=True)


OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "engines").resolve()
ENV = OUT / "env"
IS_WIN = os.name == "nt"
MAMBA = OUT / ("micromamba.exe" if IS_WIN else "micromamba")
URL = ("https://github.com/mamba-org/micromamba-releases/releases/latest/download/"
       + ("micromamba-win-64" if IS_WIN else "micromamba-linux-64"))

# ---------------------------------------------------------------------------- jeu de paquets conda
# TOUT est demandé en UNE SEULE résolution : installer les paquets un par un dans un environnement où pip a déjà
# posé numpy et scipy est le moyen le plus sûr de casser le solveur (il ne voit pas les paquets pip et réinstalle
# par-dessus). L'ordre est donc : conda d'abord, pip ensuite.
#
# Ce jeu a été validé pour win-64 par « micromamba create --dry-run --platform win-64 » : 207 paquets, 658 Mo.
#
# `openmmforcefields` n'est pas demandé À CONDA : son paquet conda-forge déclare « ambertools » en dépendance dure,
# et AmberTools n'a aucun binaire Windows. Il est installé plus bas par pip, depuis son archive GitHub et avec
# --no-deps : le paquet lui-même est `noarch: python`, et le générateur SMIRNOFF dont Lilian se sert n'appelle
# jamais AmberTools. Le champ de force GAFF, lui, reste indisponible sous Windows — c'est le seul qui en a besoin.
CONDA_PACKAGES = ["python=3.12", "numpy", "scipy",
                  "xtb",                       # semi-empirique
                  "smina", "openbabel",        # docking des métalloprotéines (smina lit PDB/SDF via Open Babel)
                  "openmm", "pdbfixer",        # dynamique moléculaire et préparation des structures
                  "openff-toolkit",            # champ de force des ligands (amène openff-interchange)
                  "meeko",                     # préparation PDBQT pour AutoDock Vina
                  "mdtraj"]                    # analyse des trajectoires
OPTIONAL_CONDA = ["gemmi", "pandas", "matplotlib"]

# Roues PyPI, installées APRÈS conda : (spécification pip, module à importer, obligatoire ?)
PIP = [("pyscf>=2.15", "pyscf", True),
       ("dftd3", "dftd3", True),
       ("geometric", "geometric", True),
       ("pyscf-properties", "pyscf.prop.nmr", True),
       # Petites dépendances pures Python d'openmmforcefields, absentes de l'environnement conda.
       ("tinydb", "tinydb", True),
       ("validators", "validators", True),
       ("importlib_resources", "importlib_resources", True)]

# ---- openmmforcefields : le seul chemin qui paramètre réellement un ligand pour OpenMM.
#
# Il n'existe PAS sur PyPI, et son paquet conda-forge déclare « ambertools >=22,<27 » en dépendance dure
# — or AmberTools n'a aucun binaire Windows. `conda install openmmforcefields` échoue donc sous Windows,
# et la dynamique avec ligand s'arrêtait sur « openmmforcefields est absent de cette installation ».
#
# Le paquet est pourtant `noarch: python` : conda le construit lui-même par
# `pip install . --no-deps`. On fait exactement la même chose depuis l'archive GitHub. AmberTools ne
# sert qu'au générateur GAFF, que Lilian n'emploie pas : le chemin SMIRNOFF n'a besoin que
# d'openff-toolkit, openff-interchange, openmm, lxml, numpy, pyyaml, tinydb et validators, tous déjà là.
#
# Licence MIT (Chodera lab, MSKCC ; Pande group, Stanford) : libre d'emploi et de redistribution.
OMMFF_VERSION = "0.16.0"
OMMFF_URL = "https://github.com/openmm/openmmforcefields/archive/refs/tags/%s.tar.gz" % OMMFF_VERSION

# (module à importer, étiquette, obligatoire ?) — contrôle final, fait avec l'environnement du moteur
IMPORT_CHECKS = [("numpy", "numpy", True), ("scipy", "scipy", True), ("pyscf", "PySCF", True),
                 ("dftd3", "dftd3", True), ("geometric", "geomeTRIC", True),
                 ("pyscf.prop.nmr", "pyscf-properties", True),
                 ("openmm", "OpenMM", True), ("pdbfixer", "PDBFixer", True),
                 ("meeko", "Meeko", True), ("mdtraj", "MDTraj", True),
                 ("openff.toolkit", "OpenFF Toolkit", True),
                 ("openff.interchange", "OpenFF Interchange", True),
                 ("openmmforcefields.generators", "openmmforcefields", True),
                 ("openbabel", "Open Babel (module python)", False)]

# AutoDock Vina : le module Python n'a pas de roue Windows (il faut Boost), mais l'exécutable officiel suffit.
VINA_URL = "https://github.com/ccsb-scripps/AutoDock-Vina/releases/download/v1.2.5/vina_1.2.5_win.exe"
VINA_URL_LINUX = "https://github.com/ccsb-scripps/AutoDock-Vina/releases/download/v1.2.5/vina_1.2.5_linux_x86_64"

REPORT = []
FAILED = []


def run(cmd, **kw):
    say("$", " ".join(map(str, cmd)))
    return subprocess.run(cmd, **kw)


def size_gb(p: Path) -> float:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1e9


def py_exe() -> Path:
    return ENV / ("python.exe" if IS_WIN else "bin/python")


def engine_env():
    """Variables d'environnement du moteur : sans elles, un import de paquet compilé échoue sous Windows
    (les DLL de l'environnement conda ne sont pas dans le PATH). C'était un faux négatif systématique."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ["LILIAN_ENGINES"] = str(OUT)
    from lilian.engines import manager
    return manager.child_env()


def can_import(module: str) -> bool:
    try:
        env = engine_env()
    except Exception:
        env = None
    return subprocess.run([str(py_exe()), "-c", f"import {module}"], capture_output=True, env=env).returncode == 0


def note(label: str, ok: bool, how: str = "", required: bool = False):
    REPORT.append(f"{label:24s} {'OK    ' if ok else ('MANQUE' if required else 'absent')} {how}")
    say(REPORT[-1])
    if required and not ok:
        FAILED.append(label)


def mamba(*args) -> int:
    return run([str(MAMBA), *args, "-y", "-r", str(OUT / "_mamba"), "-c", "conda-forge",
                "--override-channels"]).returncode


def create():
    """Crée l'environnement en UNE résolution. Si elle échoue, on réessaie sans les paquets facultatifs."""
    OUT.mkdir(parents=True, exist_ok=True)
    if not MAMBA.exists():
        say("téléchargement de micromamba…")
        urllib.request.urlretrieve(URL, MAMBA)
        if not IS_WIN:
            MAMBA.chmod(0o755)
    attempts = [CONDA_PACKAGES + OPTIONAL_CONDA, CONDA_PACKAGES]
    for specs in attempts:
        if ENV.exists():
            shutil.rmtree(ENV, ignore_errors=True)
        if mamba("create", "-p", str(ENV), *specs) == 0 and py_exe().exists():
            note("environnement conda", True, f"({len(specs)} spécifications résolues d'un coup)", True)
            return specs
        say("la résolution a échoué avec :", specs)
    note("environnement conda", False, "(aucune résolution possible — voir le solveur ci-dessus)", True)
    raise SystemExit("impossible de créer l'environnement conda")


def pip_install(*args) -> int:
    return run([str(py_exe()), "-m", "pip", "install", "--no-input"] + list(args)).returncode


def pip_core():
    """PySCF et ses compléments, APRÈS conda, et sans toucher à numpy/scipy que conda vient d'installer."""
    pip_install("--upgrade", "pip", "setuptools", "wheel")
    for spec, module, required in PIP:
        ok, how = can_import(module), "déjà présent"
        if not ok:
            pip_install(spec, "--no-deps" if spec.startswith("pyscf-properties") else "--upgrade-strategy")
            if not can_import(module):
                pip_install(spec)
            ok, how = can_import(module), "PyPI"
        note(spec.split(">")[0], ok, f"({how})", required)
    openmmforcefields()


def openmmforcefields():
    """Installe openmmforcefields depuis son archive GitHub, SANS ses dépendances conda.

    `--no-deps` est le point essentiel : la dépendance déclarée « ambertools » n'a pas de binaire
    Windows, alors que le code dont Lilian se sert — le générateur SMIRNOFF — ne l'appelle jamais. Sans
    ce contournement, la dynamique avec ligand reste impossible sous Windows.
    """
    if can_import("openmmforcefields.generators"):
        note("openmmforcefields", True, "(déjà présent)", True)
        return
    code = pip_install("--no-deps", OMMFF_URL)
    # LES DÉPENDANCES SONT INSTALLÉES SANS CONDITION, et non pas seulement si l'import échoue. Le piège
    # est que `openmmforcefields.generators` s'importe très bien sans lxml : celui-ci n'est demandé
    # qu'au fond de `convert_system_to_ffxml`, c'est-à-dire au moment d'écrire le modèle de résidu du
    # ligand. Le contrôle passait donc au vert et la dynamique s'arrêtait plus tard, après la
    # solvatation, sur « ModuleNotFoundError: No module named 'lxml' ».
    for extra in ("lxml", "pyyaml", "tinydb", "validators", "importlib_resources"):
        pip_install(extra)
    ok = can_import("openmmforcefields.generators") and can_import("lxml.etree")
    note("openmmforcefields %s" % OMMFF_VERSION, ok, "(archive GitHub, sans ses dépendances)", True)


def check_imports():
    """Contrôle final : chaque module doit s'importer AVEC l'environnement du moteur."""
    for module, label, required in IMPORT_CHECKS:
        note(f"import {label}", can_import(module), "", required)


def binaries():
    """smina (conda) et l'exécutable AutoDock Vina (release officielle)."""
    smina = ENV / ("Library/bin/smina.exe" if IS_WIN else "bin/smina")
    alt = ENV / ("Scripts/smina.exe" if IS_WIN else "bin/smina")
    found = next((p for p in (smina, alt) if p.exists()), None)
    ok = found is not None
    if ok:
        r = subprocess.run([str(found), "--version"], capture_output=True, text=True)
        note("smina", True, f"({r.stdout.strip()[:60]})", True)
    else:
        note("smina", False, "(exécutable introuvable dans l'environnement)", True)
    dest = OUT / "vina"
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / ("vina.exe" if IS_WIN else "vina")
    try:
        urllib.request.urlretrieve(VINA_URL if IS_WIN else VINA_URL_LINUX, target)
        if not IS_WIN:
            target.chmod(0o755)
        note("vina (exécutable)", True, f"({target.stat().st_size} octets)", True)
    except Exception as e:
        note("vina (exécutable)", False, f"({e})", True)


def verify():
    """Vérifie par de VRAIS calculs : xtb, PySCF (énergie), RMN GIAO, puis les imports de docking et de MD."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    os.environ["LILIAN_ENGINES"] = str(OUT)
    import numpy as np
    from lilian.engines import manager
    from lilian.qm import pyscfrun, tasks, xtb
    from pathlib import Path as P
    import tempfile
    st = manager.status()
    say("état :", st)
    els = ["O", "H", "H"]
    co = np.array([[0.0, 0.0, 0.117], [0.0, 0.757, -0.469], [0.0, -0.757, -0.469]])

    def ctx(sub):
        return tasks.Ctx(els, co, [(0, 1), (0, 2)], P(tempfile.mkdtemp()) / sub,
                         log=lambda s: say("   ", s))
    r = tasks.xtb_opt(ctx("xtb"), xtb.XtbSettings(cores=2))
    note("essai réel xtb", not r.get("error") and r.get("E") is not None, f"(E = {r.get('E')})", True)
    r = tasks.pyscf_task(ctx("pyscf"), pyscfrun.PyscfSettings(level_index=0, task="props", threads=2))
    note("essai réel PySCF", not r.get("error"), f"(E = {r.get('E')})", True)
    note("orbitales (molden)", bool(r.get("molden")), "", True)
    r2 = tasks.pyscf_task(ctx("nmr"), pyscfrun.PyscfSettings(level_index=0, task="nmr", threads=2))
    note("essai réel RMN GIAO", not r2.get("error") and bool(r2.get("shieldings")),
         f"(σ(O) = {r2['shieldings'][0]:.1f} ppm)" if r2.get("shieldings") else str(r2.get("error"))[-100:], True)



def prune():
    before = size_gb(ENV)
    for pat in ("include", "Library/include", "Library/share/doc", "Library/man", "man", "Doc", "Library/lib/cmake",
                "Library/lib/pkgconfig", "Library/share/man"):
        shutil.rmtree(ENV / pat, ignore_errors=True)
    for d in list(ENV.rglob("__pycache__")):
        shutil.rmtree(d, ignore_errors=True)
    site = ENV / ("Lib/site-packages" if IS_WIN else "lib")
    if site.exists():
        for d in list(site.rglob("tests")):
            if d.is_dir() and "pyscf" not in str(d):      # les tests de PySCF contiennent des données utiles
                shutil.rmtree(d, ignore_errors=True)
    libdir = ENV / "Library" / "lib"
    if libdir.exists():
        for f in list(libdir.glob("*.lib")) + list(libdir.glob("*.a")):
            try:
                f.unlink()
            except OSError:
                pass
    say(f"taille : {before:.2f} Go -> {size_gb(ENV):.2f} Go")


def recolter_licences():
    """Copie les TEXTES de licence hors de l'environnement, AVANT que `prune()` ne les efface.

    L'ordre compte, et c'est tout le sujet de cette fonction. `prune()` supprime `share/doc`,
    `Library/share/doc` et `Doc` pour gagner de la place — or c'est précisément là que conda
    dépose les textes de licence. Recenser les licences après l'allègement, comme on le faisait,
    produisait donc une liste de NOMS de licences sans aucun des textes qu'elles obligent à
    joindre. Pour smina et Open Babel, sous GPL-2.0, cette obligation n'est pas facultative.

    Les textes sont déposés dans `engines/licenses/<paquet>/`, à côté des moteurs, donc hors de
    `ENV` : `prune()` ne peut plus les atteindre.
    """
    dest = OUT / "licenses"
    dest.mkdir(parents=True, exist_ok=True)
    site = ENV / ("Lib/site-packages" if IS_WIN else "lib")
    racines = [ENV / "share" / "doc", ENV / "Library" / "share" / "doc", ENV / "Doc", site]
    motifs = ("LICENSE*", "LICENCE*", "COPYING*", "COPYRIGHT*", "NOTICE*", "AUTHORS*")
    n = 0
    vus = set()

    # LE CACHE CONDA D'ABORD, C'EST LUI QUI A LES VRAIS TEXTES. conda range le texte de licence de
    # chaque paquet dans `pkgs/<paquet>/info/licenses/`, et ne le recopie PAS dans l'environnement.
    # Ce cache est le dossier racine de micromamba (`-r OUT/_mamba`), effacé en fin de compilation :
    # d'où l'ordre, récolte puis suppression. Sans ce bloc, les paquets conda — smina et Open Babel
    # compris, les deux qui sont sous GPL-2.0 — n'apportaient aucun texte de licence.
    cache = OUT / "_mamba" / "pkgs"
    if cache.exists():
        for paq in sorted(d for d in cache.iterdir() if d.is_dir()):
            dossier = paq / "info" / "licenses"
            if not dossier.exists():
                continue
            for f in dossier.rglob("*"):
                if not f.is_file() or f.stat().st_size > 2_000_000:
                    continue
                cible = dest / paq.name / f.relative_to(dossier)
                cible.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copy2(f, cible)
                    vus.add(cible)
                    n += 1
                except OSError:
                    pass
        say(f"{n} textes de licence tirés du cache conda")
    for racine in racines:
        if not racine.exists():
            continue
        for motif in motifs:
            for f in racine.rglob(motif):
                if not f.is_file() or f.stat().st_size > 2_000_000:
                    continue
                # Le nom du paquet : le premier dossier sous la racine, « .dist-info » retiré.
                try:
                    rel = f.relative_to(racine)
                except ValueError:
                    continue
                paquet = (rel.parts[0] if len(rel.parts) > 1 else f.stem)
                paquet = paquet.replace(".dist-info", "").replace(".egg-info", "")
                cible = dest / paquet / f.name
                if cible in vus:
                    continue
                cible.parent.mkdir(parents=True, exist_ok=True)
                try:
                    shutil.copy2(f, cible)
                    vus.add(cible)
                    n += 1
                except OSError:
                    pass
    say(f"{n} textes de licence recueillis dans engines/licenses/")
    note("textes de licence", n > 0, f"{n} fichiers", required=False)
    return n


def licences():
    rows = []
    for j in sorted((ENV / "conda-meta").glob("*.json")):
        try:
            d = json.loads(j.read_text(encoding="utf-8"))
            rows.append(f"{d.get('name')}\t{d.get('version')}\t{d.get('license', '?')}\t{d.get('url', '')}")
        except Exception:
            pass
    r = subprocess.run([str(py_exe()), "-m", "pip", "list", "--format=freeze"], capture_output=True, text=True)
    pips = sorted(l for l in r.stdout.splitlines() if l.strip())
    (OUT / "THIRD_PARTY.tsv").write_text("nom\tversion\tlicence\tsource\n" + "\n".join(rows) + "\n" +
                                         "\n".join(f"{l.split('==')[0]}\t{l.split('==')[-1]}\tPyPI\t" for l in pips),
                                         encoding="utf-8")
    # L'EN-TÊTE EST PRODUIT, PAS ÉCRIT À LA MAIN. Il donnait à smina la licence de sa base Vina,
    # ce qui est faux — smina est sous GPL-2.0 — et cette erreur voyageait dans l'installateur,
    # c'est-à-dire à l'endroit exact où elle compte. En le tirant de la table SOFTWARE, la même
    # qu'affiche l'onglet Info et que reprend THIRD-PARTY-LICENSES.md, il ne peut plus diverger.
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from lilian.changelog import SOFTWARE
        tete = "\n".join(f"{s.name} : {s.licence}" + (f" — source : {s.source}" if s.source else "")
                          for s in sorted(SOFTWARE, key=lambda x: x.name.lower()) if s.bundled)
        forts = ", ".join(s.name for s in SOFTWARE
                          if "GPL" in s.licence.upper() and "LGPL" not in s.licence.upper()
                          and "exception" not in s.licence.lower())
    except Exception as e:                                 # la compilation ne doit pas s'arrêter là
        tete = f"(table des licences illisible : {e})"
        forts = "smina, Open Babel"
    (OUT / "THIRD_PARTY_LICENSES.txt").write_text(
        "Logiciels tiers inclus dans Lilian (conda-forge + roues PyPI + exécutable AutoDock Vina).\n"
        "Le code de Lilian est sous licence MIT. Chaque logiciel ci-dessous reste soumis à SA licence.\n"
        "Les textes de licence sont dans le dossier « licenses » à côté de ce fichier.\n\n"
        f"Composants sous copyleft fort (GPL-2.0) : {forts}.\n"
        "Pour ceux-là, la licence exige que celui qui redistribue un binaire fournisse aussi le code\n"
        "source correspondant, ou une offre écrite de le fournir. Les adresses sont indiquées ci-dessous.\n"
        "Lilian ne lie aucun de ces composants : elle les exécute dans des processus séparés.\n\n"
        "=== LICENCES DÉCLARÉES ===\n" + tete + "\n\n"
        "=== PAQUETS CONDA INSTALLÉS ===\n"
        + "\n".join(rows) + "\n\nPaquets PyPI :\n" + "\n".join(pips), encoding="utf-8")
    say(len(rows), "paquets conda,", len(pips), "paquets PyPI recensés")


def write_report():
    head = ("Rapport des outils embarqués dans Lilian\n"
            "=======================================\n"
            "OK = présent dans l'installeur. MANQUE = composant obligatoire absent (la compilation échoue).\n"
            "absent = composant facultatif non embarqué (la fonction correspondante est grisée).\n\n")
    (OUT / "BUILD_REPORT.txt").write_text(head + "\n".join(REPORT) +
                                          f"\n\nTaille de l'environnement : {size_gb(OUT):.2f} Go\n",
                                          encoding="utf-8")
    say("=== RAPPORT DES OUTILS EMBARQUÉS ===\n" + "\n".join(REPORT))


if __name__ == "__main__":
    # Le rapport est écrit DANS TOUS LES CAS : même si une étape explose, on doit pouvoir lire ce qui s'est passé.
    try:
        create()
        pip_core()
        binaries()
        check_imports()
        verify()
        # ORDRE IMPOSÉ : la récolte lit le cache conda (_mamba/pkgs) et share/doc. Le premier est
        # effacé juste après, le second par prune(). Déplacer cette ligne vide le dossier licenses.
        recolter_licences()
        shutil.rmtree(OUT / "_mamba", ignore_errors=True)
        prune()
        check_imports()                                   # on vérifie À NOUVEAU après allègement
        verify()
        licences()
    except SystemExit:
        raise
    except Exception:
        import traceback
        REPORT.append("")
        REPORT.append("INTERRUPTION : " + traceback.format_exc().replace("\n", " | ")[:1500])
        FAILED.append("exception pendant la construction")
        traceback.print_exc()
    finally:
        try:
            write_report()
        except Exception as e:
            say("impossible d'écrire le rapport :", e)
        MAMBA.unlink(missing_ok=True)
    if FAILED:
        raise SystemExit("composants obligatoires manquants : " + ", ".join(sorted(set(FAILED))))
    say("moteurs prêts :", round(size_gb(OUT), 2), "Go")
