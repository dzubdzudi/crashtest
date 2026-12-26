# -*- coding: utf-8 -*-
"""Un xtb de substitution, qui calcule vraiment un gradient.

POURQUOI. OptTS, IRC et NEB partent désormais dans un SOUS-PROCESSUS, parce que geomeTRIC ne vit
pas dans l'exécutable gelé. Les éprouver en appelant geomeTRIC dans le processus de test ne
vérifierait donc plus le chemin qui part chez l'utilisateur : ni le programme embarqué, ni le
fichier d'échange, ni la lecture du gradient au format Turbomole.

CE QUE CE MODULE FOURNIT. Un exécutable qui se comporte comme xtb sur le peu dont ces tâches ont
besoin : il lit `mol.xyz`, calcule énergie et gradient par MMFF94 (RDKit, toujours embarqué) et
écrit un fichier `gradient` au format Turbomole. Les barrières obtenues sont celles de MMFF94, ce
qui suffit : on vérifie la mécanique, pas la chimie de GFN2.
"""
import os
import pathlib
import stat
import sys

PROGRAMME = r'''#!/usr/bin/env python3
SMILES = "@@SMILES@@"
import sys, pathlib
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem

BOHR = 0.52917721092

def lire(p):
    l = pathlib.Path(p).read_text().splitlines()
    n = int(l[0].split()[0])
    els = [x.split()[0] for x in l[2:2 + n]]
    xyz = np.array([[float(v) for v in x.split()[1:4]] for x in l[2:2 + n]])
    return els, xyz

def main():
    ici = pathlib.Path.cwd()
    src = next((a for a in sys.argv[1:] if a.endswith(".xyz")), "mol.xyz")
    els, xyz = lire(ici / src)
    # On rebâtit la molécule à partir du MODÈLE INSCRIT DANS CE PROGRAMME : la perception des
    # liaisons à chaque appel donnerait une topologie qui change d'un point à l'autre du chemin,
    # donc une surface d'énergie discontinue. Et le modèle ne peut pas être un fichier posé à
    # côté : le programme est lancé dans un dossier différent pour chaque image.
    smi = SMILES
    m = Chem.AddHs(Chem.MolFromSmiles(smi)) if smi else None
    if m is None or m.GetNumAtoms() != len(els):
        raise SystemExit("faux xtb : modèle incompatible (%d atomes attendus)" % len(els))
    AllChem.EmbedMolecule(m, randomSeed=1)
    c = m.GetConformer()
    for i, p in enumerate(xyz):
        c.SetAtomPosition(i, [float(p[0]), float(p[1]), float(p[2])])
    props = AllChem.MMFFGetMoleculeProperties(m)
    ff = AllChem.MMFFGetMoleculeForceField(m, props)
    e = ff.CalcEnergy() / 627.509474            # kcal/mol -> hartree
    g = np.array(ff.CalcGrad()).reshape(-1, 3) / 627.509474 * BOHR   # -> hartree/bohr
    lignes = ["$grad", "  cycle =      1    SCF energy = %.10f   |dE/dxyz| = 0.0" % e]
    for el, p in zip(els, xyz):
        lignes.append("  %19.14f %19.14f %19.14f      %s" % (p[0] / BOHR, p[1] / BOHR, p[2] / BOHR, el))
    for row in g:
        lignes.append("  %19.14E %19.14E %19.14E" % (row[0], row[1], row[2]))
    lignes.append("$end")
    (ici / "gradient").write_text("\n".join(lignes) + "\n")
    print("TOTAL ENERGY %.10f Eh" % e)

main()
'''


def installer(dossier, smiles: str) -> pathlib.Path:
    """Écrit le faux xtb dans `dossier` et rend son chemin. `smiles` décrit la molécule attendue."""
    d = pathlib.Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    prog = d / "faux_xtb.py"
    prog.write_text(PROGRAMME.replace("@@SMILES@@", smiles), encoding="utf-8")
    exe = d / ("xtb.bat" if os.name == "nt" else "xtb")
    if os.name == "nt":
        exe.write_text('@echo off\r\n"%s" "%s" %%*\r\n' % (sys.executable, prog), encoding="utf-8")
    else:
        exe.write_text("#!/bin/sh\nexec %s %s \"$@\"\n" % (sys.executable, prog), encoding="utf-8")
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)
    return exe
