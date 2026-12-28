# -*- coding: utf-8 -*-
"""Outils communs aux tests de dynamique : exécuter le programme embarqué et bâtir des trajectoires.

`md/worker_src.py` porte le programme du sous-processus dans un littéral. Pour éprouver ce qu'il
calcule — et non seulement ce qu'il contient — on en extrait les fonctions voulues et on les exécute
pour de bon, contre des trajectoires dont on connaît le résultat d'avance.
"""
import ast
import pathlib
import re
import sys

RACINE = pathlib.Path(__file__).resolve().parent.parent


def source_embarquee() -> str:
    src = (RACINE / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
    m = re.search(r"WORKER = PREAMBLE \+ r'''(.*)'''", src, re.S)
    assert m, "le programme embarqué est introuvable"
    return m.group(1)


def charger(noms, journal=None):
    """Extrait des fonctions du programme embarqué et les rend appelables.

    `journal` reçoit les lignes que la fonction écrirait dans le journal : c'est parfois la seule
    trace observable de ce qu'elle a décidé, par exemple le nombre d'images retenues.
    """
    import json
    import math
    import os
    import time

    import numpy as np

    # LES AUXILIAIRES APPELÉS PAR LES FONCTIONS DEMANDÉES SONT CHARGÉS AUSSI.
    #
    # Un test nomme la fonction qu'il éprouve, pas la liste de celles qu'elle appelle — il ne peut
    # pas la connaître, et elle change avec le code. Sans cela, ajouter un auxiliaire dans le
    # moteur fait tomber d'anciens tests sur un NameError qui ne dit rien du défaut cherché : le
    # test échoue parce que son bac à sable est incomplet, pas parce que le logiciel a régressé.
    arbre = ast.parse(source_embarquee())
    toutes = {n.name: n for n in arbre.body if isinstance(n, ast.FunctionDef)}
    besoin, a_voir = set(noms), list(noms)
    while a_voir:
        courant = toutes.get(a_voir.pop())
        if courant is None:
            continue
        for n in ast.walk(courant):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) \
                    and n.func.id in toutes and n.func.id not in besoin:
                besoin.add(n.func.id)
                a_voir.append(n.func.id)
    # LES CONSTANTES DU MODULE VIENNENT AUSSI.
    #
    # Une fonction chargée seule tombe sur un NameError dès qu'elle lit une table définie au niveau
    # du module — et ce NameError ne dit rien du défaut cherché : le test échoue parce que son bac
    # à sable est incomplet. On embarque donc les affectations simples, qui ne coûtent rien à
    # exécuter et n'ont aucun effet de bord.
    def _litterale(noeud):
        """Vrai si l'affectation ne dépend de rien d'autre : que des valeurs écrites en clair.

        Une affectation qui lit une autre variable — les réglages du travail, par exemple — n'a
        pas sa place dans un bac à sable de test : elle y échouerait, et l'exécuter n'apporterait
        rien puisque sa valeur dépend d'un contexte que le test ne reproduit pas.
        """
        valeur = getattr(noeud, "value", None)
        if not isinstance(valeur, (ast.Constant, ast.Tuple, ast.List, ast.Set, ast.Dict)):
            return False
        return not any(isinstance(x, (ast.Name, ast.Call, ast.Attribute))
                       for x in ast.walk(valeur))

    constantes = [n for n in arbre.body
                  if isinstance(n, (ast.Assign, ast.AnnAssign)) and _litterale(n)]
    voulues = constantes + [n for nom, n in toutes.items() if nom in besoin]
    manquantes = set(noms) - {x.name for x in voulues if isinstance(x, ast.FunctionDef)}
    assert not manquantes, "fonctions absentes du programme embarqué : %s" % sorted(manquantes)
    espace = {"np": np, "math": math, "json": json, "os": os, "sys": sys, "time": time,
              "log": (journal.append if journal is not None else (lambda *a: None))}
    try:
        from openmm import app, unit
        import openmm as mm
        espace.update({"app": app, "mm": mm, "unit": unit, "KJ": unit.kilojoule_per_mole})
    except Exception:
        pass
    exec(compile(ast.Module(body=voulues, type_ignores=[]), "<worker>", "exec"), espace)
    # LE JOURNAL DU TEST REPREND LA MAIN APRÈS L'EXÉCUTION.
    #
    # Le moteur définit lui-même une fonction `log`, et le chargement des dépendances peut
    # l'amener ici : elle écraserait alors celle du test, qui n'observerait plus rien. On la
    # repose donc en dernier, car c'est souvent la seule trace de ce que le code a décidé.
    if journal is not None:
        espace["log"] = journal.append
    return espace


def trajectoire_connue(dossier, n_frames=10, decalage_ligand=0.0, tag="production",
                       dt_ps=10.0, avec_ligand=True):
    """Écrit `system.pdb` et `<tag>.dcd` dont on connaît exactement le contenu.

    Le squelette subit une TRANSLATION D'ENSEMBLE : après superposition, son écart quadratique doit
    être nul. Le ligand, lui, s'éloigne d'une distance imposée — c'est la seule chose qui doit
    bouger, et la mesure doit le dire.
    """
    import mdtraj as md
    import numpy as np

    top = md.Topology()
    ch = top.add_chain()
    for i in range(4):
        r = top.add_residue("ALA", ch, resSeq=i + 1)
        top.add_atom("CA", md.element.carbon, r)
    # Quatre carbones NON alignés : trois points colinéaires rendent la rotation de superposition
    # indéterminée, ce que mdtraj signale bruyamment sans que cela concerne le calcul testé.
    base = [[0.0, 0.0, 0.0], [0.4, 0.1, 0.0], [0.8, 0.0, 0.15], [0.4, -0.2, 0.3]]
    if avec_ligand:
        ch2 = top.add_chain()
        rl = top.add_residue("LIG", ch2, resSeq=99)
        top.add_atom("C1", md.element.carbon, rl)
        base.append([0.0, 0.3, 0.0])
    base = np.array(base)
    xyz = np.zeros((n_frames, len(base), 3), dtype=np.float32)
    for k in range(n_frames):
        pos = base.copy()
        pos += np.array([0.05 * k, 0.0, 0.0])
        if avec_ligand and n_frames > 1:
            pos[-1] += np.array([0.0, decalage_ligand * k / (n_frames - 1), 0.0])
        xyz[k] = pos
    t = md.Trajectory(xyz, top)
    t.time = np.arange(n_frames, dtype=np.float64) * dt_ps
    t[0].save_pdb(str(pathlib.Path(dossier) / "system.pdb"))
    t.save_dcd(str(pathlib.Path(dossier) / ("%s.dcd" % tag)))
    return t


def tripeptide(dossier):
    """Un ALA-ALA-ALA complété par PDBFixer et minimisé : une vraie protéine pour amber14."""
    import openmm as mm
    from openmm import app, unit
    from pdbfixer import PDBFixer

    dossier = pathlib.Path(dossier)
    lignes, n = [], 0
    for i in range(3):
        x = i * 3.8
        for nom, el, dx, dy in (("N", "N", 0.0, 0.0), ("CA", "C", 1.2, 0.5), ("C", "C", 2.4, 0.0),
                                ("O", "O", 2.5, -1.2), ("CB", "C", 1.2, 1.9)):
            n += 1
            lignes.append("ATOM  %5d  %-3s ALA A%4d    %8.3f%8.3f%8.3f  1.00  0.00          %2s"
                          % (n, nom, i + 1, x + dx, dy, 0.0, el))
    (dossier / "brut.pdb").write_text("\n".join(lignes) + "\nTER\nEND\n", encoding="utf-8")

    f = PDBFixer(filename=str(dossier / "brut.pdb"))
    f.findMissingResidues()
    f.missingResidues = {}
    f.findMissingAtoms()
    f.addMissingAtoms()
    f.addMissingHydrogens(7.0)
    with open(dossier / "pep.pdb", "w") as fh:
        app.PDBFile.writeFile(f.topology, f.positions, fh, keepIds=True)

    ff = app.ForceField("amber14-all.xml", "implicit/gbn2.xml")
    pdb = app.PDBFile(str(dossier / "pep.pdb"))
    systeme = ff.createSystem(pdb.topology, nonbondedMethod=app.NoCutoff, constraints=None)
    integ = mm.LangevinMiddleIntegrator(300 * unit.kelvin, 1 / unit.picosecond,
                                        0.002 * unit.picosecond)
    sim = app.Simulation(pdb.topology, systeme, integ, mm.Platform.getPlatformByName("CPU"))
    sim.context.setPositions(pdb.positions)
    sim.minimizeEnergy(maxIterations=200)
    etat = sim.context.getState(getPositions=True, getEnergy=True)
    with open(dossier / "pep_min.pdb", "w") as fh:
        app.PDBFile.writeFile(pdb.topology, etat.getPositions(), fh, keepIds=True)
    return dossier / "pep_min.pdb", etat.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
