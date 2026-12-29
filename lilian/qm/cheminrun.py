# -*- coding: utf-8 -*-
"""Chemins de réaction exécutés DANS L'ENVIRONNEMENT DES MOTEURS, là où geomeTRIC se trouve.

POURQUOI UN SOUS-PROCESSUS.

OptTS, l'IRC et la bande élastique s'appuient tous sur geomeTRIC. Or geomeTRIC est installé dans
« engines/env », l'environnement des moteurs, et NON dans l'exécutable de Lilian, qui n'embarque que
PySide6, numpy et RDKit. Importer geomeTRIC depuis le processus principal marchait donc sur une
machine de développement — où tout est dans le même interpréteur — et échouait sur une installation
réelle avec « No module named 'geometric' », c'est-à-dire sur toutes les machines des utilisateurs.

Plutôt que de grossir l'exécutable de scipy et de geomeTRIC, on fait comme PySCF : le calcul part
dans un sous-processus lancé avec le Python des moteurs, qui a déjà tout ce qu'il faut.

CE QUE LE PROGRAMME EMBARQUÉ NE REFAIT PAS. La correspondance entre les réglages et les options de
xtb reste calculée par le processus principal et voyage dans le travail : c'est elle qui doit être
identique à celle des calculs ordinaires, et la dédoubler serait la laisser diverger en silence. Le
programme embarqué ne fait que lancer l'exécutable avec les options reçues.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

from lilian.engines import manager
from lilian.qm import xtb as X

#: Rayon de Bohr en ångströms. Dupliqué dans le programme embarqué, qui n'importe rien de Lilian.
BOHR = 0.52917721092


WORKER = r'''# -*- coding: utf-8 -*-
"""Chemins de réaction : OptTS, IRC et bande élastique, pilotés par geomeTRIC, calculés par xtb.

Ce programme tourne dans l'environnement des moteurs et n'importe RIEN de Lilian : il reçoit tout ce
qu'il lui faut dans job.json, y compris les options de xtb déjà construites.
"""
import json
import os
import shutil

# Redéclaré ici parce que ce programme tourne isolé et n'importe rien de Lilian. La définition de
# référence est `lilian/progression.py` ; un test vérifie que les deux chaînes sont identiques,
# car deux définitions qui se séparent en silence valent moins qu'une seule qui manque bruyamment.
MARQUE_AVANCEMENT = "\x01AV\x01"
import subprocess
import sys
import traceback
from pathlib import Path

import numpy as np

BOHR = 0.52917721092
HARTREE_KCAL = 627.509474

# Windows ouvre une fenêtre de console pour chaque processus lancé sans ce drapeau.
SANS_FENETRE = 0x08000000 if sys.platform.startswith("win") else 0

# En deçà de cette distance (ångströms), aucune méthode électronique ne tient : la matrice de
# recouvrement devient singulière et la diagonalisation échoue au lieu de rendre une énergie haute.
SEUIL_CONTACT = 0.55


def _trop_proches(xyz_ang):
    """Rend la paire la plus rapprochée si elle est sous le seuil, sinon None."""
    n = len(xyz_ang)
    pire, d_pire = None, 1.0e9
    for i in range(n):
        for j in range(i + 1, n):
            d = float(np.linalg.norm(xyz_ang[i] - xyz_ang[j]))
            if d < d_pire:
                pire, d_pire = (i, j, d), d
    return pire if (pire is not None and d_pire < SEUIL_CONTACT) else None


JOB = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
DOSSIER = Path(JOB["workdir"])
JOURNAL = DOSSIER / "journal_chemin.txt"


def log(msg):
    """Une ligne de journal : sur la sortie standard pour l'affichage, et dans un fichier pour après."""
    texte = str(msg)
    print(texte, flush=True)
    try:
        with open(JOURNAL, "a", encoding="utf-8") as f:
            f.write(texte + "\n")
    except OSError:
        pass


def interrompu():
    """Le processus principal demande l'arrêt en posant ce fichier."""
    return (DOSSIER / "STOP").exists()


def _est_nombre(s):
    try:
        float(s)
        return True
    except ValueError:
        return False


def lire_gradient(texte):
    """Fichier `gradient` au format Turbomole, celui que `xtb --grad` écrit.

    LES DEUX BLOCS SE DISTINGUENT PAR LE SYMBOLE CHIMIQUE, PAS PAR LEUR RANG. Les lignes d'atomes
    se terminent par un symbole (« x y z O »), les dérivées n'ont que trois nombres. Une première
    version prenait « la seconde moitié des lignes à trois nombres » : les lignes d'atomes ayant
    quatre champs, elles n'étaient pas comptées, et la moitié tombait au milieu du gradient — qui
    revenait tronqué de moitié, avec un message parlant de coordonnées manquantes.
    """
    energie = None
    coords, grads = [], []
    for ligne in texte.splitlines():
        s = ligne.strip()
        if not s or s.startswith("$"):
            continue
        if "SCF energy" in s:
            import re as _re
            m = _re.search(r"SCF energy\s*=\s*(-?\d+\.\d+)", s)
            if m:
                energie = float(m.group(1))
            continue
        morceaux = s.replace("D", "E").split()
        if len(morceaux) == 4 and not _est_nombre(morceaux[3]):
            try:
                coords.append([float(x) for x in morceaux[:3]])
            except ValueError:
                pass
            continue
        if len(morceaux) == 3 and all(_est_nombre(x) for x in morceaux):
            grads.append([float(x) for x in morceaux])
    if energie is None:
        raise RuntimeError("le fichier gradient ne porte pas d'énergie")
    if not grads:
        raise RuntimeError("le fichier gradient ne porte aucune dérivée")
    if coords and len(coords) != len(grads):
        raise RuntimeError("le fichier gradient a %d atomes et %d dérivées"
                           % (len(coords), len(grads)))
    return energie, np.asarray(grads, float).ravel()


def bloc_xyz(els, xyz_ang, titre=""):
    out = ["%d" % len(els), titre]
    for el, p in zip(els, xyz_ang):
        out.append("%-2s %18.10f %18.10f %18.10f" % (el, float(p[0]), float(p[1]), float(p[2])))
    return "\n".join(out) + "\n"


def molecule_geometric(els, xyz_ang, dossier, nom="mol"):
    """Objet Molecule de geomeTRIC, écrit puis relu : il en déduit liaisons et fragments."""
    from geometric.molecule import Molecule
    dossier.mkdir(parents=True, exist_ok=True)
    f = dossier / ("%s.xyz" % nom)
    f.write_text(bloc_xyz(els, xyz_ang, nom), encoding="utf-8")
    return Molecule(str(f))


def molecule_multi(els, images, dossier, nom="bande"):
    """Molecule portant PLUSIEURS images, pour une bande élastique."""
    from geometric.molecule import Molecule
    dossier.mkdir(parents=True, exist_ok=True)
    f = dossier / ("%s.xyz" % nom)
    f.write_text("".join(bloc_xyz(els, im, "%s %d" % (nom, k + 1))
                         for k, im in enumerate(images)), encoding="utf-8")
    return Molecule(str(f))


def moteur(molecule, dossier):
    """Moteur geomeTRIC qui fait calculer xtb, avec les options reçues du processus principal."""
    from geometric.engine import Engine

    class _Moteur(Engine):
        def __init__(self, mol):
            super().__init__(mol)
            self.appels = 0
            self.secours = 0
            self.dossier = Path(dossier)
            self.els = list(mol.elem)

        def _repulsion(self, xyz_ang, paire):
            """Énergie haute et gradient qui écarte les atomes trop proches.

            Ce n'est pas de la chimie : c'est un mur. L'optimiseur reçoit une valeur franchement
            mauvaise et une pente qui l'en éloigne, donc il rebrousse chemin — exactement ce
            qu'on attend d'un pas qui mène dans une géométrie impossible.
            """
            n = len(xyz_ang)
            g = np.zeros((n, 3))
            e = 0.0
            for i in range(n):
                for j in range(i + 1, n):
                    v = xyz_ang[i] - xyz_ang[j]
                    d = float(np.linalg.norm(v))
                    if d < SEUIL_CONTACT and d > 1e-9:
                        manque = SEUIL_CONTACT - d
                        e += 10.0 * manque ** 2
                        f = -20.0 * manque * v / d          # hartree par ångström
                        g[i] += f
                        g[j] -= f
            self.energy = float(e) + 1.0
            # geomeTRIC attend un gradient en hartree/bohr : on reconvertit.
            return {"energy": self.energy, "gradient": (g * BOHR).ravel()}

        def calc_new(self, coords, dirname):
            if interrompu():
                raise RuntimeError("calcul interrompu")
            self.appels += 1
            travail = self.dossier / ("grad_%05d" % self.appels)
            travail.mkdir(parents=True, exist_ok=True)
            xyz_ang = np.asarray(coords, float).reshape(-1, 3) * BOHR
            # UNE GÉOMÉTRIE IMPOSSIBLE EST ÉCARTÉE AVANT D'ATTEINDRE xtb.
            #
            # Une recherche d'état de transition explore ; il lui arrive de proposer un pas qui
            # superpose deux atomes. xtb n'y échoue pas proprement : la diagonalisation de
            # l'hamiltonien casse — « mctc_lapack_dsygvd_fact_subspace: Failed to compute
            # eigenvalues » — et aucune relance d'itérations n'y change rien, puisque le problème
            # n'est pas le nombre d'itérations mais la géométrie elle-même.
            trop = _trop_proches(xyz_ang)
            if trop is not None:
                return self._repulsion(xyz_ang, trop)
            (travail / "mol.xyz").write_text(bloc_xyz(self.els, xyz_ang, "gradient"),
                                             encoding="utf-8")
            env = dict(os.environ)
            env.update(JOB.get("env") or {})
            # Ce lancement est répété UNE FOIS PAR GRADIENT, soit des centaines de fois : sans
            # `creationflags`, Windows ouvrirait autant de fenêtres de console clignotantes. Et
            # sans `encoding`, la sortie de xtb serait décodée avec l'encodage de la console,
            # qui casse au premier octet venu d'ailleurs.
            def lancer(extra):
                return subprocess.run([JOB["xtb"]] + list(JOB["args"]) + list(extra) + ["mol.xyz"],
                                      cwd=str(travail), env=env, capture_output=True, text=True,
                                      encoding="utf-8", errors="replace",
                                      stdin=subprocess.DEVNULL, creationflags=SANS_FENETRE)

            p = lancer([])
            f = travail / "gradient"
            # UNE SCF QUI NE CONVERGE PAS N'ARRÊTE PLUS TOUT.
            #
            # Une recherche d'état de transition promène la molécule dans des géométries tendues :
            # liaisons à moitié rompues, charges mal réparties. Sur l'une d'elles, le cycle
            # auto-cohérent de xtb peut ne pas converger en 250 itérations — et comme CHAQUE
            # gradient est indispensable, cet unique échec tuait la recherche entière après des
            # minutes de calcul, avec pour seul message « did not converge ».
            #
            # On réessaie donc la même géométrie en laissant plus d'itérations, puis en relâchant
            # la précision, puis en amorçant la densité autrement. Ces trois reprises coûtent
            # quelques secondes là où l'échec coûtait toute la recherche.
            if (p.returncode != 0 or not f.exists()) and "converge" in (p.stdout or ""):
                for reprise in (["--iterations", "500"],
                                ["--iterations", "1000", "--acc", "1.0"],
                                ["--iterations", "1000", "--acc", "2.0", "--etemp", "1500"]):
                    log("SCF non convergée : reprise avec %s" % " ".join(reprise))
                    p = lancer(reprise)
                    if p.returncode == 0 and f.exists():
                        break
            if p.returncode != 0 or not f.exists():
                indice = ""
                if "converge" in (p.stdout or ""):
                    indice = ("\nLa SCF n'a pas convergé, même en relâchant les réglages. Cela "
                              "vient presque toujours de la géométrie de départ (atomes trop "
                              "proches, liaison à moitié dessinée) ou d'une charge ou d'une "
                              "multiplicité qui ne correspondent pas à la molécule.")
                # DERNIER RECOURS AVANT D'ABANDONNER : on rend à l'optimiseur une énergie très
                # haute et une force qui écarte les atomes. Il voit une région infranchissable et
                # recule de lui-même, au lieu que toute la recherche s'arrête sur un pas unique.
                # Au-delà de quelques substitutions, c'est que la géométrie de départ ne tient pas
                # debout, et il faut le dire plutôt que de tourner en rond.
                self.secours += 1
                if self.secours <= 12:
                    log("Géométrie non calculable (%d/12) : l'optimiseur est repoussé vers une "
                        "zone calculable." % self.secours)
                    return self._repulsion(xyz_ang, None)
                raise RuntimeError("xtb n'a pas produit de gradient (code %s).%s Dernières lignes :\n%s"
                                   % (p.returncode, indice,
                                      "\n".join((p.stdout or "").splitlines()[-8:])))
            e, g = lire_gradient(f.read_text(encoding="utf-8", errors="replace"))
            if len(g) != len(coords):
                raise RuntimeError("gradient de %d valeurs pour %d coordonnées"
                                   % (len(g), len(coords)))
            # Le dossier précédent est effacé : une recherche demande des centaines d'appels, et
            # garder le dernier suffit pour comprendre un échec.
            if self.appels > 1:
                shutil.rmtree(self.dossier / ("grad_%05d" % (self.appels - 1)), ignore_errors=True)
            if self.appels % 10 == 0:
                # LE MARQUEUR DIT « CECI EST UN AVANCEMENT », et c'est l'interface qui décide quoi
                # en faire. Reconnaître ces lignes à leurs mots obligerait à les reconnaître dans
                # chaque langue — donc à casser la détection le jour où on traduit le message,
                # c'est-à-dire aujourd'hui. Un marqueur n'est pas de la langue : il survit à la
                # traduction, et il reste vrai si la phrase change.
                log(MARQUE_AVANCEMENT + self._avancement())
            return {"energy": float(e), "gradient": np.asarray(g, float)}

        def _avancement(self):
            """« 890 gradients — 32 % — au plus 2 min 10 s ». Sans cela, on ne sait rien.

            UN CALCUL QUI DURE DOIT DIRE OÙ IL EN EST. La bande n'affichait qu'un compte de
            gradients : ce nombre ne dit ni la part du travail faite, ni le temps qui reste, et
            l'on ne peut donc pas décider d'attendre ou d'arrêter — ce qui est précisément la
            seule décision qu'on ait à prendre pendant un calcul.

            LE RESTE EST UN MAJORANT, ET C'EST DIT. Une bande s'arrête dès qu'elle a convergé,
            souvent bien avant le nombre de cycles autorisé : le temps annoncé est celui du pire
            cas. Annoncer une durée ferme serait mentir dans l'autre sens, et bien plus souvent.
            """
            import time
            base = "  %d gradients calculés" % self.appels
            budget = int(getattr(self, "budget", 0) or 0)
            debut = float(getattr(self, "depart", 0.0) or 0.0)
            if budget <= 0 or self.appels <= 0:
                return base
            part = min(1.0, self.appels / float(budget))
            morceaux = [base, "%d %%" % int(round(100.0 * part))]
            if debut > 0:
                passe = time.time() - debut
                reste = passe * (budget - self.appels) / float(self.appels)
                if reste >= 1.0:
                    morceaux.append("au plus %s" % _duree(reste))
            return " — ".join(morceaux)

        def copy_scratch(self, src, dest):
            return
    return _Moteur(molecule)


def _duree(secondes: float) -> str:
    """Une durée lisible : secondes en dessous d'une minute, puis minutes et secondes."""
    s = int(round(float(secondes)))
    if s < 60:
        return "%d s" % s
    if s < 3600:
        return "%d min %02d s" % (s // 60, s % 60)
    return "%d h %02d min" % (s // 3600, (s % 3600) // 60)


def optimiser(mol, mot, dossier, params_dict):
    """Appelle l'optimiseur de geomeTRIC et rend (molécule optimisée, énergies, nombre de cycles)."""
    from geometric.optimize import Optimize
    from geometric.params import OptParams
    from geometric.internal import DelocalizedInternalCoordinates
    # `xyzout` DOIT ÊTRE DONNÉ : l'analyse des fréquences, que la hessienne déclenche, en dérive le
    # préfixe de ses propres fichiers. Laissé à None, geomeTRIC tombe sur « 'NoneType' object has no
    # attribute 'replace' » — une erreur qui ne dit rien du réglage qui manque.
    params_dict = dict(params_dict)
    params_dict.setdefault("xyzout", str(Path(dossier) / "optim.xyz"))
    params = OptParams(**params_dict)
    ic = DelocalizedInternalCoordinates(mol, build=True, connect=False, addcart=False)
    # `Optimize` RÉPOND PAR SA TRAJECTOIRE, dans `opt.xyzs` (ångströms), et non par un attribut
    # « X ». Les énergies suivent dans `opt.qm_energies`, une par image.
    xyz0 = np.asarray(mol.xyzs[0], float).ravel() / BOHR
    return Optimize(xyz0, mol, ic, mot, str(dossier), params, print_info=False)


def tache_optts():
    els = JOB["elements"]
    d = DOSSIER / "optts"
    mol = molecule_geometric(els, np.asarray(JOB["coords"], float), d)
    mot = moteur(mol, d)
    log("Recherche d'état de transition : hessienne initiale (%d gradients)…" % (6 * len(els)))
    opt = optimiser(mol, mot, d, {"transition": True, "hessian": JOB.get("hessian", "first"),
                                  "maxiter": int(JOB.get("maxiter", 300)),
                                  "check": 0, "verbose": 0})
    xyz = np.asarray(opt.xyzs[-1], float).reshape(-1, 3)
    return {"ok": True, "coords": xyz.tolist(),
            "energies": list(map(float, getattr(opt, "qm_energies", []) or [])),
            "appels": int(mot.appels), "iterations": len(opt.xyzs),
            "message": "point selle atteint en %d pas et %d gradients"
                       % (len(opt.xyzs), mot.appels)}


def tache_irc():
    els = JOB["elements"]
    d = DOSSIER / "irc"
    mol = molecule_geometric(els, np.asarray(JOB["coords"], float), d)
    mot = moteur(mol, d)
    log("Chemin de réaction intrinsèque : hessienne initiale (%d gradients)…" % (6 * len(els)))
    opt = optimiser(mol, mot, d, {"irc": True, "hessian": "first",
                                  "maxiter": int(JOB.get("maxiter", 100)),
                                  "check": 0, "verbose": 0})
    chemin = [np.asarray(x, float).reshape(-1, 3).tolist() for x in (opt.xyzs or [])]
    return {"ok": True, "chemin": chemin,
            "energies": list(map(float, getattr(opt, "qm_energies", []) or [])),
            "appels": int(mot.appels), "message": "chemin de %d images" % len(chemin)}


def tache_neb():
    from geometric.neb import ElasticBand, OptimizeChain
    from geometric.params import NEBParams
    els = JOB["elements"]
    d = DOSSIER / "neb"
    images = [np.asarray(x, float) for x in JOB["images"]]
    mol = molecule_multi(els, images, d)
    mot = moteur(molecule_geometric(els, images[0], d, "depart"), d)
    # IMAGE GRIMPANTE (NEB-CI), au choix.
    #
    # `climb` est un SEUIL en kcal/mol, non un interrupteur : au-dessus, l'image la plus haute
    # cesse de subir le ressort et remonte le long de la bande jusqu'au col. C'est ce qui donne un
    # sommet utilisable comme départ d'OptTS, là où une bande ordinaire laisse le col entre deux
    # images. Pour une bande SANS image grimpante, on met le seuil hors d'atteinte.
    grimpante = bool(JOB.get("grimpante", True))
    params = NEBParams(images=len(images), maxcyc=int(JOB.get("maxcyc", 100)),
                       nebk=float(JOB.get("ressort", 1.0)), prefix=str(d / "neb"), verbose=0,
                       climb=(0.5 if grimpante else 1.0e9), ncimg=1)
    log("Bande élastique%s : %d images, %d cycles au plus — chaque cycle coûte %d gradients"
        % (" avec image grimpante" if grimpante else "", len(images),
           int(JOB.get("maxcyc", 100)), len(images)))
    # LE MOTEUR APPREND CE QU'IL LUI RESTE À FAIRE.
    #
    # Il compte ses appels mais ignore combien on lui en demandera : il ne peut donc annoncer ni
    # part faite ni temps restant. Le budget est connu ici, et lui seul : un cycle coûte un
    # gradient par image, et l'on en autorise « maxcyc ».
    import time as _time
    mot.budget = int(JOB.get("maxcyc", 100)) * len(images)
    mot.depart = _time.time()
    depart = ElasticBand(mol, mot, str(d), params, plain=int(getattr(params, "plain", 0)))
    # LA BANDE OPTIMISÉE EST CELLE QUE `OptimizeChain` REND, pas celle qu'on lui passe : elle
    # travaille sur des copies, et lire l'objet de départ revenait à lire l'interpolation linéaire.
    chaine, cycles = OptimizeChain(depart, mot, params)
    log("Bande élastique : %d cycle(s) d'optimisation" % int(cycles))
    chemin, energies = [], []
    for image in getattr(chaine, "Structures", []) or []:
        chemin.append(np.asarray(image.M.xyzs[0], float).reshape(-1, 3).tolist())
        energies.append(float(getattr(image, "energy", 0.0)))
    if not chemin:
        return {"ok": False, "message": "la bande n'a produit aucune image"}
    return {"ok": True, "chemin": chemin, "energies": energies, "appels": int(mot.appels),
            "cycles": int(cycles), "message": "chemin de %d images" % len(chemin)}


TACHES = {"optts": tache_optts, "irc": tache_irc, "neb": tache_neb}

try:
    fn = TACHES.get(JOB.get("tache"))
    if fn is None:
        res = {"ok": False, "message": "tâche inconnue : %s" % JOB.get("tache")}
    else:
        res = fn()
except Exception as exc:
    res = {"ok": False, "message": "%s : %s" % (type(exc).__name__, exc),
           "trace": traceback.format_exc()}
(DOSSIER / "result.json").write_text(json.dumps(res), encoding="utf-8")
log("__FINI__")
'''


def interpreteur() -> Optional[Path]:
    """Le Python qui a geomeTRIC : celui des moteurs, ou celui de Lilian s'il l'a déjà.

    Sur une installation réelle, geomeTRIC est dans « engines/env » et pas dans l'exécutable : c'est
    donc le Python des moteurs. Sur une machine de développement, tout est dans le même
    interpréteur. On prend le premier qui sait importer geomeTRIC, ce qui fait que le MÊME programme
    embarqué est exécuté dans les deux cas — et donc éprouvé par les tests.
    """
    py = manager.python_exe()
    if py is not None and _a_geometric(py):
        return Path(py)
    if _a_geometric(Path(sys.executable)):
        return Path(sys.executable)
    return None


def _a_geometric(py) -> bool:
    try:
        r = subprocess.run([str(py), "-c", "import geometric"], capture_output=True, timeout=120,
                           stdin=subprocess.DEVNULL, creationflags=manager.NO_WINDOW)
        return r.returncode == 0
    except Exception:
        return False


def run(tache: str, els: Sequence[str], coords, reglages: X.XtbSettings, dossier,
        log: Callable[[str], None] = lambda s: None,
        annule: Optional[Callable[[], bool]] = None, **options) -> Dict:
    """Lance une tâche de chemin de réaction dans l'environnement des moteurs.

    `tache` : « optts », « irc » ou « neb ». Les options supplémentaires voyagent telles quelles
    jusqu'au programme embarqué (images, maxiter, maxcyc, ressort, hessian).
    """
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    py = interpreteur()
    if py is None:
        return {"ok": False, "message":
                "geomeTRIC est absent de cette installation (menu Calcul → Moteurs de calcul… pour "
                "le détail). OptTS, l'IRC et la bande élastique en ont besoin."}
    exe = manager.xtb_exe()
    if exe is None:
        return {"ok": False, "message":
                "xtb est absent de cette installation (menu Calcul → Moteurs de calcul…)."}
    job = {"tache": tache, "elements": list(els), "workdir": str(d), "xtb": str(exe),
           # LES OPTIONS DE XTB SONT CALCULÉES ICI, par le même code que les calculs ordinaires.
           "args": X.base_args(reglages, list(els)) + ["--grad"],
           "env": {"OMP_NUM_THREADS": str(max(1, int(getattr(reglages, "cores", 1) or 1)))}}
    if coords is not None:
        job["coords"] = np.asarray(coords, float).reshape(-1, 3).tolist()
    for k, v in options.items():
        if k == "images" and v is not None:
            job["images"] = [np.asarray(x, float).reshape(-1, 3).tolist() for x in v]
        elif v is not None:
            job[k] = v
    (d / "job.json").write_text(json.dumps(job), encoding="utf-8")
    (d / "worker.py").write_text(WORKER, encoding="utf-8")
    stop = d / "STOP"
    if stop.exists():
        stop.unlink()
    rf = d / "result.json"
    if rf.exists():
        rf.unlink()
    env = manager.child_env({})
    # TROIS RÉGLAGES QUE WINDOWS NE PARDONNE PAS.
    #
    # `creationflags` : sans lui, Windows ouvre une FENÊTRE DE CONSOLE à chaque lancement — une
    # fenêtre noire hors du logiciel, pour un calcul censé se dérouler dans le journal.
    #
    # `encoding="utf-8", errors="replace"` : sans eux, Python décode la sortie avec l'encodage de
    # la console (cp1252 en France). Le premier octet venu d'ailleurs — un « é » de nos messages,
    # un caractère de xtb — faisait « 'charmap' codec can't decode byte 0x81 ». L'exception
    # remontait dans le fil de lecture, le journal restait VIDE, et le processus mourait sur un
    # code 3221225786 qui ne disait rien de la vraie cause.
    #
    # `stdin=DEVNULL` : un processus sans entrée héritée ne peut pas se bloquer en attendant une
    # saisie que personne ne fera.
    p = subprocess.Popen([str(py), str(d / "worker.py"), str(d / "job.json")], cwd=str(d),
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", bufsize=1, env=env,
                         creationflags=manager.NO_WINDOW)
    try:
        for ligne in iter(p.stdout.readline, ""):
            ligne = ligne.rstrip("\n")
            if ligne == "__FINI__":
                continue
            if ligne:
                log(ligne)
            if annule is not None and annule():
                # On DEMANDE l'arrêt par un fichier plutôt que de tuer le processus : xtb écrit
                # peut-être au même instant, et le tuer laisserait un dossier à moitié rempli.
                stop.touch()
    finally:
        p.wait()
        try:
            p.stdout.close()
        except Exception:
            pass
    if not rf.exists():
        fin = ""
        jl = d / "journal_chemin.txt"
        if jl.exists():
            fin = "\n  ".join(jl.read_text(encoding="utf-8", errors="replace").splitlines()[-8:])
        return {"ok": False, "message":
                "le calcul s'est arrêté sans produire de résultat (code %s).%s"
                % (p.returncode, ("\n  " + fin) if fin else "")}
    try:
        return json.loads(rf.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "message": "résultat illisible : %s" % e}
