# -*- coding: utf-8 -*-
"""Un xtb de substitution qui RESPECTE VRAIMENT les contraintes de distance.

POURQUOI UN SECOND FAUX MOTEUR. Celui de `aide_xtb_factice` calcule un gradient mais n'écrit
jamais `xtbopt.xyz` : la géométrie rendue après une optimisation est donc celle qu'on lui a
donnée, aux distances de départ. C'est sans importance tant qu'on éprouve la mécanique d'un
chemin — mais cela rend intestable tout ce qui DÉPEND de la contrainte réellement atteinte, car
elle ne l'est jamais. Un test écrit sur ce moteur-là passerait sans rien vérifier.

CE QUE CELUI-CI FAIT. Il lit le bloc `$constrain` du fichier d'entrée, déplace les atomes pour que
chaque distance imposée soit exacte, écrit `xtbopt.xyz`, et annonce la convergence. Son énergie est
une fonction déterministe de la géométrie : deux appels sur la même géométrie rendent la même
valeur, ce qui est exactement la propriété qu'on veut pouvoir mettre en défaut.

Avec `biais=True`, il ajoute une pénalité à l'énergie des appels SOUS CONTRAINTE, comme le ferait
un moteur dont le ressort entre dans l'énergie rapportée. C'est le cas où l'économie d'un appel
n'est PAS permise, et où le logiciel doit s'en apercevoir tout seul.
"""
import os
import pathlib
import stat
import sys

PROGRAMME = r'''#!/usr/bin/env python3
BIAIS = @@BIAIS@@
import math
import pathlib
import sys


def lire(p):
    l = pathlib.Path(p).read_text().splitlines()
    n = int(l[0].split()[0])
    els = [x.split()[0] for x in l[2:2 + n]]
    xyz = [[float(v) for v in x.split()[1:4]] for x in l[2:2 + n]]
    return els, xyz


def contraintes(texte):
    """Les (i, j, d) du bloc $constrain, en indices à partir de zéro."""
    out = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne.startswith("distance:"):
            continue
        bouts = [b.strip() for b in ligne.split(":", 1)[1].split(",")]
        if len(bouts) != 3 or bouts[2] == "auto":
            continue
        out.append((int(bouts[0]) - 1, int(bouts[1]) - 1, float(bouts[2])))
    return out


def energie(xyz):
    """Une fonction déterministe de la géométrie — ni physique, ni arbitraire d'un appel à l'autre."""
    e = 0.0
    for a in range(len(xyz)):
        for b in range(a + 1, len(xyz)):
            d = math.dist(xyz[a], xyz[b])
            if d > 1e-9:
                e += 1.0 / d
    return -e / 100.0


def poser(xyz, i, j, cible):
    """Place l'atome j à la distance voulue de i, le long de la direction qui les sépare."""
    v = [xyz[j][k] - xyz[i][k] for k in range(3)]
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    for k in range(3):
        xyz[j][k] = xyz[i][k] + v[k] / n * cible


ici = pathlib.Path.cwd()
src = next((a for a in sys.argv[1:] if a.endswith(".xyz")), "mol.xyz")
els, xyz = lire(ici / src)
entree = next((a for i, a in enumerate(sys.argv) if sys.argv[i - 1] == "--input"), "")
texte = (ici / entree).read_text() if entree and (ici / entree).exists() else ""
cs = contraintes(texte)
sous_contrainte = bool(cs)
for i, j, d in cs:
    poser(xyz, i, j, d)
if "--opt" in " ".join(sys.argv):
    lignes = [str(len(els)), "optimise"]
    for el, p in zip(els, xyz):
        lignes.append("%-3s %18.12f %18.12f %18.12f" % (el, p[0], p[1], p[2]))
    (ici / "xtbopt.xyz").write_text("\n".join(lignes) + "\n")
    print("GEOMETRY OPTIMIZATION CONVERGED AFTER 3 ITERATIONS")
e = energie(xyz)
if BIAIS and sous_contrainte:
    e -= 0.25
print("TOTAL ENERGY %.10f Eh" % e)
'''


def installer(dossier, biais: bool = False) -> pathlib.Path:
    """Écrit le faux xtb dans `dossier` et rend son chemin."""
    d = pathlib.Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    prog = d / ("faux_xtb_contraint_%s.py" % ("biais" if biais else "net"))
    prog.write_text(PROGRAMME.replace("@@BIAIS@@", "True" if biais else "False"),
                    encoding="utf-8")
    exe = d / (("xtb_%s.bat" if os.name == "nt" else "xtb_%s") % ("biais" if biais else "net"))
    if os.name == "nt":
        exe.write_text('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, prog), encoding="utf-8")
    else:
        exe.write_text("#!/bin/sh\nexec %s %s \"$@\"\n" % (sys.executable, prog), encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return exe
