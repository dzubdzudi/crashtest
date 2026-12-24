"""Des moteurs de substitution, pour éprouver CHAQUE MÉTHODE de bout en bout.

POURQUOI DES SUBSTITUTS
-----------------------
xtb, PySCF, Vina, smina et OpenMM ne sont pas installés ici, et il ne serait de toute façon pas
raisonnable de faire tourner un vrai calcul dans une suite de tests. Mais tout ce qui vient AVANT
et APRÈS le moteur — la préparation des fichiers, la lecture de la sortie, la construction du
résultat, l'affichage, l'écriture du tableau, le code de reproductibilité — est du code de Lilian,
et c'est là que vivent les défauts.

On remplace donc le moteur À SA FRONTIÈRE, au plus bas niveau possible : pour xtb, l'exécution du
processus ; pour PySCF, le lancement du travailleur ; pour le docking, l'appel qui rend les poses.
Tout le reste s'exécute pour de vrai.

CE QUE LES SUBSTITUTS DOIVENT ÊTRE
----------------------------------
FIDÈLES. Une sortie inventée qui ne ressemble pas à celle du vrai moteur ferait passer des tests
sans rien garantir : les formats écrits ici sont ceux que xtb et PySCF produisent réellement, avec
les mêmes en-têtes et les mêmes unités, puisque c'est précisément leur lecture qu'on éprouve.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np

#: Un extrait de sortie xtb, repris de la mise en page réelle : c'est elle que `xtb.grab` lit.
SORTIE_XTB = """\
      -----------------------------------------------------------
     |                   =====================                   |
     |                           x T B                           |
      -----------------------------------------------------------

           -------------------------------------------------
          |                Property Printout                |
           -------------------------------------------------

          *** GEOMETRY OPTIMIZATION CONVERGED AFTER 14 ITERATIONS ***

             -------------------------------------------------
            | TOTAL ENERGY              %(E).12f Eh   |
            | GRADIENT NORM               0.000198765432 Eh/a0 |
            | HOMO-LUMO GAP               %(gap).12f eV    |
             -------------------------------------------------
"""

SORTIE_FREQ = """\
projected vibrational frequencies (cm-1)
eigval :       -0.00    -0.00     0.00     0.00     0.00     0.00
eigval :      %(f1)8.2f %(f2)8.2f %(f3)8.2f  1102.44  1455.90  2998.12
             -------------------------------------------------
            | TOTAL ENTHALPY            %(H).12f Eh   |
            | TOTAL FREE ENERGY         %(G).12f Eh   |
             -------------------------------------------------
"""


def xyz(els: Sequence[str], coords, titre: str = "") -> str:
    coords = np.asarray(coords, float)
    return ("%d\n%s\n" % (len(els), titre)
            + "\n".join("%-3s %14.8f %14.8f %14.8f" % (e, x, y, z)
                        for e, (x, y, z) in zip(els, coords)) + "\n")


def molden(els: Sequence[str], coords) -> str:
    """Un fichier Molden minimal mais VALIDE : c'est lui que lit le lecteur d'orbitales."""
    coords = np.asarray(coords, float) / 0.52917721092      # Molden travaille en bohrs
    Z = {"H": 1, "C": 6, "N": 7, "O": 8, "F": 9, "S": 16, "Cl": 17}
    lignes = ["[Molden Format]", "[Atoms] AU"]
    for i, (e, (x, y, z)) in enumerate(zip(els, coords), 1):
        lignes.append("%-3s %4d %4d %16.8f %16.8f %16.8f" % (e, i, Z.get(e, 6), x, y, z))
    lignes.append("[GTO]")
    for i in range(1, len(els) + 1):
        lignes += ["%4d 0" % i, "  s    1 1.00", "    %16.8f %16.8f" % (1.0, 1.0), ""]
    lignes.append("[MO]")
    n = len(els)
    for k in range(n):
        lignes += [" Sym= A", " Ene= %.6f" % (-0.5 - 0.1 * k), " Spin= Alpha",
                   " Occup= %.6f" % (2.0 if k < max(1, n // 2) else 0.0)]
        lignes += ["%4d %16.8f" % (j + 1, 1.0 if j == k else 0.05) for j in range(n)]
    return "\n".join(lignes) + "\n"


class FauxXtb:
    """Remplace l'exécution du processus xtb. Le reste de `lilian.qm.xtb` tourne pour de vrai."""

    def __init__(self, els: Sequence[str], coords, energie: float = -25.874590291234,
                 freqs=(-112.40, 305.77, 412.91), gap: float = 4.123456789012):
        self.els = list(els)
        self.coords = np.asarray(coords, float)
        self.energie = float(energie)
        self.freqs = list(freqs)
        self.gap = float(gap)
        self.appels: List[List[str]] = []

    # ---- ce qui est posé à la place des fonctions de `manager` ---------------------------------
    def xtb_exe(self):
        return Path("/faux/xtb")

    def _molecule_recue(self, d: Path):
        """Les atomes que l'appelant vient d'écrire dans `mol.xyz`.

        Un vrai moteur rend LA molécule qu'on lui donne. Rendre celle qu'on a mémorisée à la
        construction marchait tant que les deux coïncidaient, et produisait sinon un fichier dont
        le nombre d'atomes ne correspondait pas : la tâche le rejetait, et le test accusait le
        logiciel d'une panne dont le substitut était seul responsable.
        """
        f = d / "mol.xyz"
        if not f.exists():
            return self.els, self.coords
        lignes = f.read_text(encoding="utf-8", errors="replace").splitlines()
        try:
            n = int(lignes[0].split()[0])
        except (ValueError, IndexError):
            return self.els, self.coords
        els, xs = [], []
        for ligne in lignes[2:2 + n]:
            bouts = ligne.split()
            if len(bouts) >= 4:
                els.append(bouts[0])
                xs.append([float(x) for x in bouts[1:4]])
        if len(els) != n:
            return self.els, self.coords
        return els, np.asarray(xs, float)

    def run_stream(self, cmd, cb, cwd=None, env=None, cancel=None, holder=None):
        self.appels.append(list(cmd))
        d = Path(cwd)
        args = [str(x) for x in cmd]
        els, coords = self._molecule_recue(d)
        texte = SORTIE_XTB % {"E": self.energie, "gap": self.gap}
        # Les fichiers que les tâches relisent ensuite. Les écrire ici, c'est reproduire ce que
        # fait xtb : la géométrie optimisée, les charges, les orbitales.
        (d / "xtbopt.xyz").write_text(xyz(els, coords, "optimise"), encoding="utf-8")
        (d / "charges").write_text("\n".join("%.6f" % (0.01 * i) for i in range(len(els))),
                                   encoding="utf-8")
        (d / "molden.input").write_text(molden(els, coords), encoding="utf-8")
        if "--hess" in args or "--ohess" in args:
            f = dict(zip(("f1", "f2", "f3"), self.freqs))
            f.update({"H": self.energie + 0.05, "G": self.energie - 0.02})
            texte += SORTIE_FREQ % f
            (d / "g98.out").write_text(self._g98(len(els)), encoding="utf-8")
        if "--input" in args:                      # un scan : xtb écrit xtbscan.log
            (d / "xtbscan.log").write_text(self._scan(els, coords), encoding="utf-8")
        for ligne in texte.splitlines():
            cb(ligne)
        return 0

    # ---- morceaux de sortie --------------------------------------------------------------------
    def _g98(self, n: int) -> str:
        """Un fichier g98 : fréquences, intensités IR et déplacements. C'est lui qui porte le
        spectre et l'animation des modes."""
        out = [" Entering Gaussian System", " Harmonic frequencies (cm**-1), IR intensities"]
        for k in range(0, len(self.freqs), 3):
            bloc = self.freqs[k:k + 3]
            out.append("                 " + "".join("%12d" % (k + i + 1)
                                                     for i in range(len(bloc))))
            out.append(" Frequencies --" + "".join("%10.4f" % f for f in bloc))
            out.append(" IR Inten    --" + "".join("%10.4f" % (10.0 + 5 * i)
                                                   for i in range(len(bloc))))
            out.append("  Atom  AN      X      Y      Z        X      Y      Z        X      Y      Z")
            for a in range(n):
                out.append("  %4d %3d" % (a + 1, 6)
                           + "".join("  %6.2f %6.2f %6.2f" % (0.1, 0.0, 0.0)
                                     for _ in range(len(bloc))))
        return "\n".join(out) + "\n"

    def _scan(self, els, coords) -> str:
        """Le journal d'un scan : une image par pas, énergie et géométrie."""
        out = []
        for k in range(7):
            e = self.energie + 0.002 * k * k
            out.append("%d" % len(els))
            out.append("SCAN %d energy: %.10f" % (k + 1, e))
            for el, (x, y, z) in zip(els, coords):
                out.append("%-3s %14.8f %14.8f %14.8f" % (el, x + 0.05 * k, y, z))
        return "\n".join(out) + "\n"


class FauxPyscf:
    """Remplace le lancement du travailleur PySCF. Renvoie ce que `pyscfrun.run` renvoie."""

    def __init__(self, els: Sequence[str], coords, energie: float = -76.4213456789,
                 avec_rmn: bool = False):
        self.els = list(els)
        self.coords = np.asarray(coords, float)
        self.energie = float(energie)
        self.avec_rmn = avec_rmn
        self.appels: List[Dict] = []

    def run(self, workdir, job, log=lambda s: None, cancel=None, holder=None) -> Dict:
        self.appels.append(dict(job))
        # LA MOLÉCULE VIENT DU TRAVAIL, pas du substitut. Un vrai moteur rend autant de valeurs
        # qu'il a reçu d'atomes ; en rendre un nombre fixe produit des tableaux de longueurs
        # différentes, et l'erreur accuse alors le logiciel au lieu du substitut.
        els = list(job.get("els") or job.get("elements") or self.els)
        coords = np.asarray(job.get("coords") if job.get("coords") is not None else self.coords,
                            float)
        d = Path(workdir)
        d.mkdir(parents=True, exist_ok=True)
        log("PySCF : construction de la molécule")
        log("PySCF : convergence du champ auto-cohérent")
        # « energy » ET « E » : le vrai travailleur rend « energy », que la RMN lit directement ;
        # les panneaux, eux, parlent de « E ». Les deux sont présents, comme dans la vraie sortie.
        res = {"ok": True, "energy": self.energie, "E": self.energie, "converged": True,
               "coords": coords.tolist(), "els": list(els),
               "elapsed_s": 1.0, "kind": job.get("task", "opt")}
        if self.avec_rmn:
            # Des écrans σ plausibles : ~190 ppm pour un carbone, ~31 pour un hydrogène.
            res["shieldings"] = [190.0 - 3.0 * i if e == "C" else 31.0 - 0.4 * i
                                 for i, e in enumerate(els)]
            res["geometry"] = coords.tolist()
        (d / "molden.input").write_text(molden(els, coords), encoding="utf-8")
        (d / "result.json").write_text(json.dumps({k: v for k, v in res.items()
                                                   if k != "coords"}), encoding="utf-8")
        return res


def faux_dock(cibles: Sequence[str] = ("1IEP",), n_poses: int = 3,
              score_base: float = -8.4, moteur: str = "vina") -> Callable:
    """Remplace `lilian.dock.run.run`. Rend des poses dont la forme est celle du vrai moteur."""

    def _run(workdir, job, log=lambda s: None, cancel=None, holder=None) -> Dict:
        log("préparation du récepteur (Meeko)")
        log("%s : recherche conformationnelle" % moteur)
        targets = []
        for c in cibles:
            poses = [{"score": score_base + 0.6 * i, "score_base": score_base + 0.6 * i,
                      "rmsd_lb": 0.0 if i == 0 else 1.2 + 0.3 * i,
                      "rmsd_ub": 0.0 if i == 0 else 2.0 + 0.3 * i,
                      "rmsd_heavy": None, "rmsd_h": None, "metal_contacts": [],
                      "xyz": (np.zeros((3, 3)) + 0.1 * i).tolist()}
                     for i in range(n_poses)]
            targets.append({"target": c, "ok": True, "poses": poses, "score_kind": moteur,
                            "dir": str(Path(workdir) / c), "receptor": "%s.pdb" % c})
            (Path(workdir) / c).mkdir(parents=True, exist_ok=True)
        log("terminé")
        return {"ok": True, "targets": targets, "elapsed_s": 2.0, "ligand_xyz": "abc123"}

    return _run
