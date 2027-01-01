"""Moteurs de calcul externes : xtb, PySCF, AutoDock Vina, smina, Meeko, PDBFixer, OpenMM, OpenFF, MDTraj.

Tout est EMBARQUÉ dans l'installeur : le dossier « engines » est posé à côté de Lilian.exe et contient un environnement
Python complet (conda-forge + roues PyPI) plus les exécutables de docking. **Il n'y a aucun bouton « installer » dans
l'application** : rien à télécharger, rien à configurer, tout fonctionne hors ligne.

`install()` ne subsiste que pour celui qui lance Lilian depuis les sources sans dossier « engines » ; c'est alors
`tools/build_engines.py` qui fait le travail, exactement comme en compilation.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Callable, Dict, List, Optional

def _tr(s):
    """Traduit un libellé du diagnostic.

    Le diagnostic va dans le rapport d'incident, c'est-à-dire dans le texte qu'on envoie à
    quelqu'un pour qu'il aide. Les chemins et les noms de fichiers, eux, ne se traduisent pas :
    ce sont des identifiants.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


IS_WIN = os.name == "nt"
NO_WINDOW = 0x08000000 if IS_WIN else 0
MAMBA_URL = ("https://github.com/mamba-org/micromamba-releases/releases/latest/download/"
             + ("micromamba-win-64" if IS_WIN else "micromamba-linux-64"))
# Secours pour un lancement depuis les sources. La vraie construction est tools/build_engines.py, qui résout
# tout d'un coup : installer les paquets un par un dans un environnement déjà peuplé par pip casse le solveur.
PACKAGES = ["numpy", "scipy", "xtb", "smina", "openmm", "pdbfixer", "openff-toolkit", "meeko", "mdtraj"]

#: Composants FACULTATIFS, et pourquoi ils le sont.
#:
#: CE SONT LES DEUX SEULS COMPOSANTS SOUS GPL, et ils vont ensemble : smina lit les formats
#: chimiques EN ÉDITANT UN LIEN avec Open Babel. Retirer Open Babel sans retirer smina ne sert donc
#: à rien — la distribution conda de smina le réinstallerait aussitôt comme dépendance. L'un ne part
#: pas sans l'autre.
#:
#: Lilian, elle, n'édite de lien avec aucun des deux : elle LANCE `smina` et `obabel` dans des
#: processus séparés et communique par fichiers. C'est l'usage que la FAQ d'Open Babel désigne
#: explicitement comme permis sans contaminer le logiciel appelant, et il reste permis quelle que
#: soit la licence de Lilian. Les livrer n'oblige qu'à une chose : joindre leur licence et proposer
#: leur source, ce que fait l'onglet Info.
#:
#: Le choix existe néanmoins, pour qui veut une installation sans aucun composant GPL. Ce qu'on perd
#: est écrit ici, et non découvert au moment où un calcul échoue.
GPL_FACULTATIFS = {
    "smina": ("smina", "GPL-2.0",
              "Docking des métalloprotéines, avec un terme de coordination explicite. Sans lui, "
              "AutoDock Vina (licence Apache, conservé) fait tout le reste du docking."),
    "openbabel": ("Open Babel", "GPL-2.0",
                  "Lecture et écriture des formats chimiques. smina s'en sert pour lire PDB et SDF ; "
                  "Lilian seulement en dernier recours, si Meeko refuse une structure ou si PDBFixer "
                  "est absent. Sans lui, ces cas-là échouent au lieu d'être rattrapés."),
}


def paquets_a_installer(sans_gpl: bool = False) -> list:
    """Les paquets à installer. `sans_gpl` écarte smina ET Open Babel, qui ne se séparent pas."""
    if not sans_gpl:
        return list(PACKAGES) + ["openbabel"]
    return [p for p in PACKAGES if p not in GPL_FACULTATIFS]
# lxml : exigé par openmmforcefields pour écrire le modèle de résidu du ligand (`convert_system_to_ffxml`
# l'importe), mais absent de ses dépendances puisqu'on l'installe avec --no-deps. Sans lui, la préparation
# d'une dynamique avec ligand s'arrête sur « ModuleNotFoundError: No module named 'lxml' », après la
# solvatation, c'est-à-dire après plusieurs minutes. Licence BSD à trois clauses : libre, redistribuable.
PIP_PACKAGES = ["pyscf", "dftd3", "geometric", "pyscf-properties", "tinydb", "validators",
                "importlib_resources", "lxml"]
# Installés dans un SECOND appel, avec --no-deps : openmmforcefields n'est pas sur PyPI, et son paquet
# conda déclare « ambertools » en dépendance dure alors qu'AmberTools n'a aucun binaire Windows. Le code
# dont Lilian se sert — le générateur SMIRNOFF — ne l'appelle jamais. Sans ce contournement, la dynamique
# avec ligand reste impossible sous Windows. Licence MIT. Voir tools/build_engines.py.
PIP_NODEPS = ["https://github.com/openmm/openmmforcefields/archive/refs/tags/0.16.0.tar.gz"]


def bundled_root() -> Path:
    """Dossier `engines` placé À CÔTÉ de Lilian par l'installeur (moteurs embarqués : aucune installation ni Internet)."""
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parents[2]
    return base / "engines"


def is_bundled() -> bool:
    return (bundled_root() / "env").exists() and not os.environ.get("LILIAN_ENGINES")


def root() -> Path:
    base = os.environ.get("LILIAN_ENGINES")
    if base:
        return Path(base)
    if (bundled_root() / "env").exists():
        return bundled_root()
    if IS_WIN:
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Lilian" / "engines"
    return Path.home() / ".local" / "share" / "Lilian" / "engines"


def env_dir() -> Path:
    return root() / "env"


def mamba_exe() -> Path:
    return root() / ("micromamba.exe" if IS_WIN else "micromamba")


def _first(paths: List[Path]) -> Optional[Path]:
    for p in paths:
        if p.exists():
            return p
    return None


def xtb_exe() -> Optional[Path]:
    e = env_dir()
    found = _first([e / "Library" / "bin" / "xtb.exe", e / "Scripts" / "xtb.exe", e / "bin" / "xtb"])
    if found:
        return found
    w = shutil.which("xtb")
    return Path(w) if w else None


def vina_exe() -> Optional[Path]:
    r = root() / "vina" / ("vina.exe" if IS_WIN else "vina")
    if r.exists():
        return r
    w = shutil.which("vina")
    return Path(w) if w else None


def smina_exe() -> Optional[Path]:
    """smina : fork libre d'AutoDock Vina (GPL-2.0), installé par conda-forge dans l'environnement."""
    e = env_dir()
    found = _first([e / "Library" / "bin" / ("smina.exe" if IS_WIN else "smina"),
                    e / "Scripts" / "smina.exe", e / "bin" / "smina"])
    if found:
        return found
    w = shutil.which("smina")
    return Path(w) if w else None


def python_exe() -> Optional[Path]:
    e = env_dir()
    return _first([e / "python.exe", e / "bin" / "python"])


def pyscf_ok() -> bool:
    return _has_module("pyscf") and python_exe() is not None


def _has_module(name: str) -> bool:
    """Le paquet est-il installé dans l'environnement des moteurs ?

    On cherchait UN SEUL dossier, sous UN SEUL nom : `site-packages/<nom>`. Cela suffit pour un
    paquet ordinaire, mais pas pour tous, et un paquet déclaré absent n'est pas une broutille —
    l'interface grise alors la fonction, et l'utilisateur ne peut plus s'en servir du tout.

    Trois cas étaient manqués :

    * le paquet d'UN SEUL FICHIER, posé en `<nom>.py` et non en dossier ;
    * le paquet dont le dossier d'import ne porte pas le nom de distribution (tirets contre
      soulignés, casse différente) ;
    * et surtout le paquet dont les métadonnées sont là — `<nom>-<version>.dist-info` — ce qui est
      la preuve même qu'il a été installé, quel que soit l'endroit où il range son code.

    Le dossier de métadonnées est donc interrogé lui aussi. Cela reste une poignée de `glob`, sans
    lancement de Python : `status()` est appelé souvent et doit rester instantané.
    """
    e = env_dir()
    chemin = name.replace(".", "/")
    premier = chemin.split("/")[0]
    racines = [e / "Lib" / "site-packages"]
    racines += [Path(p) for p in glob.glob(str(e / "lib" / "python3*" / "site-packages"))]
    for sp in racines:
        motifs = [sp / chemin, sp / (chemin + ".py")]
        # Les métadonnées, sous les deux orthographes usuelles du nom de distribution.
        for variante in {premier, premier.replace("_", "-"), premier.replace("-", "_")}:
            motifs += [sp / (variante + "-*.dist-info"), sp / (variante + "-*.egg-info")]
        if any(glob.glob(str(m)) for m in motifs):
            return True
    return False


#: Pour chaque clé de `status()`, le module qu'il faut pouvoir importer. Sert à faire primer un
#: import RÉUSSI sur un dossier introuvable : voir `_importe_vraiment`.
MODULE_DE_CLE = {
    "d3": "dftd3", "geometric": "geometric", "meeko": "meeko", "pdbfixer": "pdbfixer",
    "openmm": "openmm", "openff": "openff.toolkit", "interchange": "openff.interchange",
    "mdtraj": "mdtraj", "openmmforcefields": "openmmforcefields", "lxml": "lxml",
    "nagl": "openff.nagl", "openbabel": "openbabel",
}


def _importe_vraiment(cle: str) -> bool:
    """Un import de ce composant a-t-il DÉJÀ réussi pendant cette session ?

    `status()` juge sur l'existence d'un dossier, ce qui est rapide mais faillible : un paquet peut
    être installé et ranger son code ailleurs que là où on le cherche. Quand le diagnostic a, lui,
    réussi à l'importer pour de bon, c'est la preuve la plus forte qui soit — un paquet qui
    s'importe EST là — et elle doit l'emporter sur l'absence d'un dossier.

    On ne consulte que le cache : aucun lancement de Python, donc `status()` reste instantané.
    """
    mod = MODULE_DE_CLE.get(cle)
    return bool(mod) and _PROBE_CACHE.get(mod, None) == ""


def status() -> Dict[str, bool]:
    """Composants présents. Clés utilisées par l'interface pour griser ce qui manque."""
    brut = _status_brut()
    return {k: (v or _importe_vraiment(k)) for k, v in brut.items()}


def _status_brut() -> Dict[str, bool]:
    """Ce que disent les fichiers sur le disque, sans tenir compte des imports déjà réussis."""
    return {"xtb": xtb_exe() is not None, "pyscf": pyscf_ok(),
            "d3": _has_module("dftd3"), "geometric": _has_module("geometric"), "nmr": _has_module("pyscf/prop"),
            "vina": vina_exe() is not None or _has_module("vina"),
            "smina": smina_exe() is not None,
            "meeko": _has_module("meeko"), "pdbfixer": _has_module("pdbfixer"), "openmm": _has_module("openmm"),
            "openff": _has_module("openff/toolkit"), "interchange": _has_module("openff/interchange"),
            "mdtraj": _has_module("mdtraj"),
            # Les deux maillons de la dynamique AVEC LIGAND, qui manquaient à cette liste : le test
            # d'environnement les affichait donc toujours « ABSENT », et l'absence réelle de lxml ne se
            # découvrait qu'après la solvatation, plusieurs minutes plus tard.
            "openmmforcefields": _has_module("openmmforcefields"),
            "lxml": _has_module("lxml"),
            "nagl": _has_module("openff/nagl"),
            "openbabel": _has_module("openbabel") or bool(_first([env_dir() / "Library" / "bin" / "obabel.exe",
                                                                  env_dir() / "bin" / "obabel"]))}


_PROBE_CACHE: Dict[str, Dict[str, str]] = {}


#: CE CACHE GARDE LE TEXTE D'ORIGINE, jamais sa traduction.
#:
#: Un message traduit AU MOMENT OÙ ON LE RANGE garde pour toujours la langue d'alors : le
#: diagnostic rempli pendant que l'interface était en français restait français après le passage
#: à l'anglais, et rien ne permettait de comprendre pourquoi ce coin-là résistait. La traduction
#: se fait donc à l'affichage, où la langue courante est connue.
def probe_modules(names: List[str], force: bool = False) -> Dict[str, str]:
    """Essaie VRAIMENT d'importer chaque module dans le Python des moteurs. Renvoie {nom: "" si OK, sinon erreur}.

    `status()` se contente de regarder si le dossier du paquet existe. C'est rapide, mais un paquet présent
    n'est pas un paquet importable : OpenMM, par exemple, se charge par des DLL qui ne sont trouvées que si le
    dossier de l'environnement est dans le chemin de recherche. Un utilisateur recevait « openMM introuvable »
    alors que le dossier était bien là — le message désignait la mauvaise cause et ne donnait aucune piste.
    Ici, on importe pour de bon, dans le même environnement que les calculs, et on remonte l'erreur exacte.
    Le résultat est mis en cache : l'appel coûte un lancement de Python.
    """
    todo = [n for n in names if force or n not in _PROBE_CACHE]
    if todo:
        py = python_exe()
        if py is None:
            for n in todo:
                _PROBE_CACHE[n] = "Python des moteurs absent (compilation sans moteurs)"
        else:
            code = ("import json,importlib\nout={}\n"
                    "for n in %r:\n"
                    "    try:\n        importlib.import_module(n)\n        out[n]=''\n"
                    "    except Exception as e:\n        out[n]='%%s: %%s'%%(type(e).__name__,str(e).splitlines()[0][:200])\n"
                    "print('LILIANPROBE'+json.dumps(out))" % (todo,))
            from lilian.engines.preamble import PREAMBLE
            try:
                r = subprocess.run([str(py), "-c", PREAMBLE + "\n" + code], capture_output=True, text=True,
                                   timeout=180, env=child_env(), cwd=str(root()))
                line = [l for l in (r.stdout or "").splitlines() if l.startswith("LILIANPROBE")]
                got = json.loads(line[-1][11:]) if line else {}
            except Exception as e:
                got = {}
                for n in todo:
                    _PROBE_CACHE[n] = "%s: %s" % (type(e).__name__, str(e)[:160])
            for n in todo:
                if n in got:
                    _PROBE_CACHE[n] = got[n]
                elif n not in _PROBE_CACHE:
                    _PROBE_CACHE[n] = "import impossible (le Python des moteurs n'a rien répondu)"
    return {n: _PROBE_CACHE.get(n, "") for n in names}


def child_env(extra: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Variables d'environnement pour lancer les moteurs (DLL de l'environnement dans le PATH)."""
    env = dict(os.environ)
    e = env_dir()
    # Dossiers où chercher les DLL. Les quatre premiers sont la disposition conda habituelle ; les suivants
    # ont été ajoutés parce qu'« ImportError: DLL load failed while importing openmm » persistait malgré eux.
    # OpenMM pose ses bibliothèques à DEUX endroits : le cœur dans Library/bin ou Library/lib, et les
    # extensions compilées dans le dossier du paquet lui-même, sous site-packages/openmm. Si ce dernier n'est
    # pas dans le chemin de recherche, le module s'importe à moitié et échoue sans nommer le fichier manquant.
    dirs = [e, e / "Library" / "bin", e / "Library" / "mingw-w64" / "bin", e / "Library" / "usr" / "bin",
            e / "Library" / "lib", e / "Scripts", e / "bin"]
    for sp in (e / "Lib" / "site-packages", e / "lib" / "site-packages"):
        if sp.exists():
            dirs.append(sp)
            for pkg in ("openmm", "openmm/lib", "pdbfixer"):
                d = sp / pkg
                if d.exists():
                    dirs.append(d)
            try:
                dirs.extend(sorted(d for d in sp.glob("*.libs") if d.is_dir()))
            except Exception:
                pass
    # Et surtout : on CHERCHE où se trouve réellement la bibliothèque d'OpenMM au lieu de parier sur une
    # disposition. Les paquets ne la posent pas tous au même endroit selon qu'ils viennent de conda-forge,
    # d'un wheel ou d'une compilation locale ; une liste fixe finit toujours par manquer un cas, et l'erreur
    # qui en résulte ne nomme aucun fichier. La recherche est faite une fois, puis mise en cache.
    dirs.extend(found_lib_dirs())
    env["PATH"] = os.pathsep.join(str(d) for d in dirs if d.exists()) + os.pathsep + env.get("PATH", "")
    env.setdefault("OMP_STACKSIZE", "256M")
    # DEUX EXÉCUTIONS OpenMP DANS UN MÊME PROCESSUS. Le dossier des moteurs réunit des paquets compilés
    # par des chaînes différentes : OpenMM, PySCF et numpy/MKL apportent chacun la sienne. Quand deux
    # d'entre elles se chargent ensemble, Intel coupe le processus — sans message Python, sans trace :
    # sous Windows, le code 3221225477, « violation d'accès ». C'est la signature qu'on a vue à la fois
    # sur la dynamique moléculaire et sur les figures QTAIM, deux travaux qui n'ont rien en commun sauf
    # ce dossier. Cette variable est la sortie officielle prévue par Intel pour ce cas précis.
    env.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
    # Une seule exécution choisit le nombre de fils ; sans cela chaque bibliothèque en lance autant que
    # de cœurs, et elles se marchent dessus.
    env.setdefault("KMP_INIT_AT_FORK", "FALSE")
    # OÙ OPENMM DOIT CHERCHER SES GREFFONS. Les plateformes de calcul (CPU, OpenCL, CUDA) ne sont pas
    # dans la bibliothèque principale : ce sont des greffons chargés au démarrage, depuis un dossier
    # dont le chemin est FIGÉ À LA COMPILATION du paquet. Ce chemin est celui de la machine qui a
    # fabriqué le paquet ; sur un environnement téléchargé puis posé ailleurs, il ne désigne rien.
    # OpenMM ne charge alors aucun greffon et il ne reste que « Reference », d'où le message « There is
    # no registered Platform called "CPU" » — qui ne parle pas du processeur, mais d'un dossier
    # introuvable. On lui donne donc le bon chemin.
    pg = openmm_plugin_dir()
    if pg is not None:
        env["OPENMM_PLUGIN_DIR"] = str(pg)
    env["CONDA_PREFIX"] = str(e)
    env["CONDA_DLL_SEARCH_MODIFICATION_ENABLE"] = "1"          # Python conda/Windows : recherche des DLL via PATH
    env["LILIAN_DLLS"] = os.pathsep.join(str(d) for d in dirs if d.exists())
    if extra:
        env.update(extra)
    return env


def openmm_plugin_dir() -> Optional[Path]:
    """Dossier des greffons d'OpenMM dans l'environnement embarqué, ou None.

    Les dispositions diffèrent selon l'origine du paquet : conda-forge pose les greffons sous
    `Library/lib/plugins` sur Windows et `lib/plugins` ailleurs, un wheel les met dans le dossier du
    paquet lui-même. On regarde les emplacements connus, puis on cherche.
    """
    e = env_dir()
    cands = [e / "Library" / "lib" / "plugins", e / "lib" / "plugins",
             e / "Library" / "plugins", e / "plugins"]
    for d in cands:
        try:
            if d.is_dir() and any(d.iterdir()):
                return d
        except Exception:
            pass
    for base in (e / "Lib" / "site-packages" / "openmm", e / "lib" / "site-packages" / "openmm"):
        d = base / "plugins"
        try:
            if d.is_dir() and any(d.iterdir()):
                return d
        except Exception:
            pass
    return None


_LIB_DIRS: Optional[List[Path]] = None


def found_lib_dirs() -> List[Path]:
    """Dossiers de l'environnement qui contiennent une bibliothèque partagée des moteurs. Cherché une fois."""
    global _LIB_DIRS
    if _LIB_DIRS is None:
        e = env_dir()
        out: List[Path] = []
        if e.exists():
            for pat in ("**/OpenMM.dll", "**/libOpenMM*.so*", "**/libOpenMM*.dylib",
                        "**/OpenMMPME*.dll", "**/libOpenMMPME*.so*"):
                try:
                    for f in e.glob(pat):
                        if f.parent not in out:
                            out.append(f.parent)
                except Exception:
                    pass
        _LIB_DIRS = out[:12]
    return list(_LIB_DIRS)


def dll_report() -> str:
    """Où se trouvent les bibliothèques d'OpenMM dans cette installation, et quels dossiers sont cherchés.

    Quand l'import échoue, Windows ne dit PAS quel fichier manque. Ce rapport répond à la seule question
    utile : la bibliothèque est-elle là, et le dossier qui la contient est-il dans le chemin de recherche ?
    """
    e = env_dir()
    lines = []
    found = []
    try:
        for pat in ("**/OpenMM.dll", "**/libOpenMM*.so*", "**/libOpenMM*.dylib"):
            found.extend(str(f.parent) for f in e.glob(pat))
    except Exception as exc:
        lines.append("recherche impossible : %s" % exc)
    searched = child_env().get("LILIAN_DLLS", "").split(os.pathsep)
    if found:
        lines.append(_tr("bibliothèque OpenMM trouvée dans : ") + ", ".join(sorted(set(found))[:4]))
        missing = [d for d in sorted(set(found)) if d not in searched]
        if missing:
            lines.append(_tr("ATTENTION : ce(s) dossier(s) ne sont PAS dans le chemin de recherche : ")
                         + ", ".join(missing))
    else:
        lines.append(_tr("aucune bibliothèque OpenMM trouvée dans %s : le paquet est absent ou incomplet.") % e)
    lines.append(_tr("dossiers cherchés : ") + ", ".join(d for d in searched if d))
    return "\n".join(lines)


def run_stream(cmd: List[str], log: Callable[[str], None], cwd=None, env=None,
               cancel: Optional[Callable[[], bool]] = None, holder: Optional[list] = None) -> int:
    """Lance une commande, envoie chaque ligne à `log`, renvoie le code de retour (−15 si annulé)."""
    p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         creationflags=NO_WINDOW)
    if holder is not None:
        holder[:] = [p]
    for line in p.stdout:
        log(line.rstrip("\n"))
        if cancel and cancel():
            p.terminate()
            p.wait()
            return -15
    return p.wait()


def download_mamba(log: Callable[[str], None]) -> Path:
    dest = mamba_exe()
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(_tr("Téléchargement de micromamba : %s") % MAMBA_URL)
    tmp = dest.with_suffix(".part")
    urllib.request.urlretrieve(MAMBA_URL, tmp)
    tmp.replace(dest)
    if not IS_WIN:
        dest.chmod(0o755)
    return dest


def install(log: Callable[[str], None], packages: Optional[List[str]] = None,
            cancel: Optional[Callable[[], bool]] = None) -> int:
    """Crée (ou complète) l'environnement des moteurs. Renvoie 0 si tout va bien."""
    packages = packages or PACKAGES
    if is_bundled():
        log("Les moteurs sont déjà inclus dans Lilian : rien à installer.")
        return 0
    try:
        mamba = download_mamba(log)
    except Exception as e:
        log(_tr("ERREUR : téléchargement de micromamba impossible (%s). Vérifie ta connexion "
                "Internet.") % e)
        return 1
    root().mkdir(parents=True, exist_ok=True)
    env = env_dir()
    verb = "install" if env.exists() else "create"
    cmd = [str(mamba), verb, "-y", "-r", str(root() / "mamba"), "-p", str(env), "-c", "conda-forge",
           "--override-channels"] + (["python=3.12"] if verb == "create" else []) + packages
    log("Commande : " + " ".join(cmd))
    rc = run_stream(cmd, log, cancel=cancel)
    if rc != 0:
        return rc
    py = python_exe()
    if py:                                              # PySCF et ses compléments viennent de PyPI (roues Windows)
        log(_tr("Installation des paquets PyPI :") + " " + ", ".join(PIP_PACKAGES))
        rc = run_stream([str(py), "-m", "pip", "install", "--no-input"] + PIP_PACKAGES, log, cancel=cancel)
        if rc == 0 and PIP_NODEPS:
            log("Installation d'openmmforcefields (archive GitHub, sans ses dépendances)")
            run_stream([str(py), "-m", "pip", "install", "--no-input", "--no-deps"] + PIP_NODEPS,
                       log, cancel=cancel)
    return rc


def diagnostic() -> str:
    """Relevé BRUT de ce que contient réellement le dossier des moteurs.

    C'est le texte à copier-coller quand quelque chose manque : il dit où Lilian cherche, ce qu'il trouve, et ce qui
    est dans site-packages. Sans ça, un « ✘ » n'apprend rien.
    """
    lines = [_tr("Lilian cherche ses moteurs dans :") + f" {root()}",
             "  %-22s : %s" % (_tr("dossier présent"),
                              _tr("oui") if root().exists() else _tr("NON")),
             "  %-22s : %s  -> %s" % (_tr("environnement (env)"),
                                      _tr("oui") if env_dir().exists() else _tr("NON"),
                                      env_dir()),
             "  %-22s : %s" % (_tr("python du moteur"), python_exe() or _tr("ABSENT")),
             "  %-22s : %s" % (_tr("moteurs embarqués"), _tr("oui") if is_bundled()
                              else _tr("non (lancement depuis les sources ?)")),
             "  %-22s : %s" % ("LILIAN_ENGINES",
                              os.environ.get("LILIAN_ENGINES", _tr("(non défini)"))),
             "",
             _tr("Exécutables attendus :"),
             f"  xtb   : {xtb_exe() or _tr('ABSENT')}",
             f"  vina  : {vina_exe() or _tr('ABSENT')}   "
             + _tr("(cherché dans %s)") % (root() / "vina"),
             f"  smina : {smina_exe() or _tr('ABSENT')}",
             ""]
    # Le libellé est traduit À L'ENTRÉE de la boucle : il est ensuite collé à d'autres morceaux
    # (« : dossier absent », « (12 entrées) : »), et une fois collé il ne correspond plus à rien.
    for label, d in ((_tr("Contenu de engines/"), root()),
                     (_tr("Contenu de engines/env/"), env_dir()),
                     (_tr("Contenu de engines/vina/"), root() / "vina"),
                     (_tr("Exécutables de env/Library/bin/"), env_dir() / "Library" / "bin")):
        if not d.exists():
            lines.append(f"{label} : " + _tr("dossier absent"))
            continue
        try:
            names = sorted(p.name for p in d.iterdir())
        except OSError as e:
            lines.append(f"{label} : " + _tr("illisible (%s)") % e)
            continue
        if label.startswith("Exécutables"):
            names = [n for n in names if n.lower().endswith(".exe")] or names
        lines.append(f"{label} " + _tr("(%d entrées) :") % len(names) + " " + ", ".join(names[:60]) +
                     (" …" if len(names) > 60 else ""))
    site = None
    for cand in (env_dir() / "Lib" / "site-packages",):
        if cand.exists():
            site = cand
    if site is None:
        for cand in glob.glob(str(env_dir() / "lib" / "python3*" / "site-packages")):
            site = Path(cand)
    lines.append("")
    if site is None:
        lines.append("site-packages : "
                     + _tr("INTROUVABLE (l'environnement n'a pas été construit)"))
    else:
        try:
            pkgs = sorted(p.name for p in site.iterdir() if not p.name.endswith((".dist-info", ".pth")))
        except OSError as e:
            pkgs = [_tr("(illisible : %s)") % e]
        lines.append(f"site-packages : {site}")
        lines.append("  " + _tr("%d entrées :") % len(pkgs) + " " + ", ".join(pkgs[:80])
                     + (" …" if len(pkgs) > 80 else ""))
    rep = root() / "BUILD_REPORT.txt"
    lines.append("")
    if rep.exists():
        lines.append(_tr("--- BUILD_REPORT.txt (écrit à la compilation) ---"))
        lines.append(rep.read_text(encoding="utf-8", errors="replace")[:6000])
    else:
        lines.append(_tr("BUILD_REPORT.txt ABSENT du dossier des moteurs : la construction des moteurs n'est pas allée "
                     "jusqu'au bout, ou le fichier n'a pas été copié dans l'installeur. "
                     "Regarde l'artefact « Lilian-build-logs » de la compilation GitHub."))
    return "\n".join(lines)


# Les paquets qui tournent dans le python de LILIAN LUI-MÊME, et non dans celui des moteurs.
# Les lire par sous-processus était la cause des « ? » : `versions()` n'interrogeait que
# l'environnement des moteurs, et il n'y a ni NumPy ni PySide6 là-dedans — ce sont les paquets de
# l'application. En prime, ce relevé-ci est instantané et marche même quand les moteurs ne sont pas
# construits, c'est-à-dire précisément quand on ouvre Info pour comprendre pourquoi.
MODULES_LOCAUX = {
    "numpy": "numpy",
    "scipy": "scipy",
    "PySide6": "PySide6",
    "rdkit": "rdkit",
    "geometric": "geometric",
    "matplotlib": "matplotlib",
}


#: Les paquets dont on lit la version DANS le Python des moteurs. C'est là que vivent les paquets
#: embarqués, et c'est donc le seul endroit où leur numéro est celui qui fait vraiment les calculs.
#: Tout paquet qui figure au tableau de l'onglet Info doit être ici, sinon il s'y affiche « ? »
#: sans que personne ne l'ait lu — ce qui ressemble à une panne alors que rien n'est cassé.
SONDE_VERSIONS = (
    "pyscf", "rdkit", "openmm", "meeko", "mdtraj", "dftd3", "geometric", "pdbfixer", "openbabel",
    "numpy", "scipy",
    # Noms pointés et paquets sans `__version__`, qui restaient tous à « ? ».
    "openff.toolkit", "openff.interchange", "openff.nagl", "openmmforcefields",
    "lxml", "tinydb", "validators", "importlib_resources", "pyscf_properties",
    # psutil : c'est le Python des moteurs qui s'en sert pour mesurer la mémoire disponible, donc
    # c'est sa version à lui qui compte, pas celle de l'interface.
    "psutil",
)


#: Le script EXACT que la sonde exécute dans le Python des moteurs.
#:
#: Sorti ici pour qu'un test puisse le FAIRE TOURNER, et pas seulement en reproduire
#: l'idée : un script dans le logiciel et une copie dans le test, ce sont deux choses qui
#: divergent un jour sans que rien ne le signale.
CODE_SONDE_VERSIONS = ("import json,importlib\nimport importlib.metadata as md\nd={}\n"
    "for n in %r:\n"
    # `importlib.metadata` D'ABORD : elle lit le numéro sans charger le paquet, et
    # surtout elle répond pour ceux qui n'ont PAS d'attribut `__version__` — pdbfixer,
    # validators, tinydb, importlib_resources en font partie, et c'est pour cela qu'ils
    # restaient à « ? » alors qu'ils étaient installés et fonctionnels.
    "    v=''\n"
    "    for cand in (n, n.replace('_','-'), n.replace('.','-')):\n"
    "        try:\n            v=md.version(cand); break\n"
    "        except Exception:\n            pass\n"
    "    if not v:\n"
    # `importlib.import_module`, et non `__import__` : pour un nom pointé comme
    # « openff.toolkit », `__import__` rend le paquet RACINE (`openff`), qui n'a pas de
    # `__version__`. Le tableau affichait donc « ? » pour un paquet parfaitement présent.
    "        try:\n"
    "            m=importlib.import_module(n)\n"
    "            v=getattr(m,'__version__','') or getattr(m,'version','')\n"
    "        except Exception:\n            v=''\n"
    "    d[n]=str(v) if v else 'ABSENT'\n"
    "print('LILIANVERS'+json.dumps(d))" % (SONDE_VERSIONS,))


def _version_module(mod: str) -> str:
    """La version d'un paquet importable ici. `importlib.metadata` d'abord : elle répond sans
    importer le paquet, ce qui évite de charger RDKit en entier pour lire un numéro."""
    import importlib.metadata as md
    for nom in (mod, mod.replace("_", "-")):
        try:
            return md.version(nom)
        except Exception:
            pass
    try:
        m = __import__(mod)
        v = getattr(m, "__version__", None) or getattr(m, "version", None)
        if v is None and mod == "PySide6":
            from PySide6 import __version__ as v
        return str(v) if v else "absent"
    except Exception:
        return "absent"


def versions_locales() -> Dict[str, str]:
    """Les versions lisibles sans sortir du processus. Aucun sous-processus, aucun délai."""
    return {cle: _version_module(mod) for cle, mod in MODULES_LOCAUX.items()}


def versions(with_pyscf: bool = True) -> Dict[str, str]:
    # Les paquets de l'application d'abord : ils répondent toujours. Ceux des moteurs viennent
    # ensuite et l'emportent, car pour un paquet présent des deux côtés (RDKit, geomeTRIC) c'est
    # celui des moteurs qui fait réellement le calcul.
    out: Dict[str, str] = versions_locales()
    s = smina_exe()
    if s:
        try:
            r = subprocess.run([str(s), "--version"], capture_output=True, text=True, env=child_env(),
                               stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=60)
            out["smina"] = (r.stdout or r.stderr).strip().splitlines()[0][:70] if (r.stdout or r.stderr) else "?"
        except Exception:
            out["smina"] = "?"
    v = vina_exe()
    if v:
        # ON DEMANDE SA VERSION, comme à smina. Le tableau affichait « vina.exe (exécutable
        # embarqué) » : un nom de fichier, qui ne dit pas quelle version a fait le calcul — et
        # c'est précisément ce qu'on vient chercher dans cette colonne pour écrire un article.
        try:
            r = subprocess.run([str(v), "--version"], capture_output=True, text=True,
                               env=child_env(), stdin=subprocess.DEVNULL,
                               creationflags=NO_WINDOW, timeout=60)
            texte = (r.stdout or r.stderr or "").strip()
            ligne = next((x.strip() for x in texte.splitlines() if x.strip()), "")
            out["vina"] = ligne[:70] or "?"
        except Exception:
            out["vina"] = "?"
    x = xtb_exe()
    if x:
        try:
            r = subprocess.run([str(x), "--version"], capture_output=True, text=True, env=child_env(),
                               stdin=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=60)
            for line in (r.stdout + r.stderr).splitlines():
                if "version" in line.lower():
                    out["xtb"] = line.strip()
                    break
        except Exception:
            out["xtb"] = "?"
    py = python_exe()
    if with_pyscf and py and pyscf_ok():
        code = CODE_SONDE_VERSIONS
        try:
            # LE PRÉAMBULE EST INDISPENSABLE ICI. Il déclare les dossiers de DLL avec
            # `os.add_dll_directory` ; sans lui, sous Windows, `openmm` et `pdbfixer` échouent à
            # l'import alors que les fichiers sont bien là, et ils étaient donc rangés parmi les
            # absents — alors que la dynamique moléculaire, elle, marchait, puisque tout lancement
            # de moteur passe par ce préambule. Seule cette sonde-ci ne le faisait pas.
            from lilian.engines.preamble import PREAMBLE
            r = subprocess.run([str(py), "-c", PREAMBLE + "\n" + code], capture_output=True,
                               text=True, env=child_env(), stdin=subprocess.DEVNULL,
                               creationflags=NO_WINDOW, timeout=180, cwd=str(root()))
            import json as _json
            ligne = [l for l in (r.stdout or "").splitlines() if l.startswith("LILIANVERS")]
            if ligne:
                out.update(_json.loads(ligne[-1][10:]))
        except Exception:
            out["pyscf"] = "?"
    return out
