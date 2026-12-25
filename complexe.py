"""Partir d'un complexe DÉJÀ formé — protéine et ligand dans le même PDB — et n'analyser que lui.

POURQUOI CE FICHIER EXISTE
--------------------------
Le docking QTAIM/MM se déroulait en deux temps : on dockait, puis on analysait les poses obtenues.
C'est le bon enchaînement quand on part d'une molécule à placer. Mais il arrive souvent qu'on ait
DÉJÀ la pose : elle vient d'un docking fait ailleurs, d'une structure cristallographique, d'une
trajectoire dont on a extrait une image. Il fallait alors refaire un docking dont on ne voulait pas,
en espérant qu'il retrouve la pose qu'on avait — ce qui est long, incertain, et change la chose
qu'on voulait mesurer.

Ici, la pose est LUE au lieu d'être calculée. Tout ce qui vient après — région QM, densité,
topologie, figures, tableau, code de reproductibilité — est exactement le même code : la campagne
reçoit simplement une fonction de docking qui rend la pose du fichier. Il n'y a donc pas deux
analyses à maintenir, et ce qu'on obtient se compare sans réserve à ce que donne la voie complète.

CE QUI DEMANDE DU SOIN
----------------------
**Les hydrogènes.** Une structure cristallographique n'en porte presque jamais : les rayons X ne
les voient pas. Or ce sont eux qui portent les liaisons hydrogène, c'est-à-dire l'essentiel de ce
qu'une analyse QTAIM vient mesurer. Analyser un complexe sans hydrogènes ne donne pas un résultat
approximatif : cela donne un résultat qui décrit autre chose. On les ajoute donc, au pH demandé,
exactement comme le docking le fait de son côté.

**Le ligand ne doit pas être protoné par PDBFixer.** PDBFixer connaît les acides aminés ; devant un
ligand quelconque il l'écarte purement et simplement. Si on lui donnait le complexe entier, il
rendrait une protéine protonée SANS LE LIGAND, et l'analyse porterait sur un site vide. On protone
donc le récepteur seul, puis on remet la pose telle qu'elle était — ses coordonnées ne bougent pas
d'un millième, ce qui est la condition pour que l'analyse porte bien sur la pose qu'on a fournie.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

from lilian.dock import pdbio

#: En dessous de cette proportion d'hydrogènes parmi les atomes du récepteur, on considère qu'il
#: n'en porte pas. Une protéine complète en compte à peu près la moitié ; un fichier
#: cristallographique nu en compte zéro. Le seuil est bas exprès : quelques hydrogènes polaires
#: déposés à la main ne font pas une structure protonée, et le cas intermédiaire doit basculer du
#: côté « il faut les ajouter » plutôt que de laisser passer une analyse qui ne mesurerait rien.
SEUIL_HYDROGENES = 0.15


def _tr(s):
    """Traduit un message destiné au journal ou à l'interface."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


def taux_hydrogenes(atoms: Sequence[dict]) -> float:
    """Proportion d'hydrogènes parmi les atomes donnés. 0 s'il n'y en a aucun."""
    if not atoms:
        return 0.0
    return sum(1 for a in atoms if (a.get("el") or "").upper() == "H") / len(atoms)


def separer(atoms: Sequence[dict], resn: Optional[str] = None,
            garder: Optional[Sequence[str]] = None) -> Tuple[List[dict], List[dict], Optional[tuple]]:
    """Sépare le complexe en (récepteur, ligand, identité du ligand).

    `resn` impose le résidu à prendre pour ligand ; sans lui, c'est le plus gros HETATM qui n'est
    ni solvant ni ion — la même règle que pour le ligand co-cristallisé d'un redocking, pour que
    les deux voies désignent le même objet dans le même fichier.

    `garder` est la liste des espèces hétéro à conserver dans le récepteur (eau structurale, zinc,
    sucre…). Ce qui n'y figure pas est écarté : un site noyé d'eaux cristallographiques donne des
    points critiques entre le ligand et des molécules d'eau qu'on n'a pas choisi d'étudier.
    """
    cle, groupe = pdbio.choose_ligand(list(atoms), resn)
    if cle is None:
        return list(atoms), [], None
    garder_set = {str(x).upper() for x in (garder or [])}
    ligand = list(groupe)
    recepteur = []
    for a in atoms:
        ici = (a.get("resn", ""), a.get("chain", ""), a.get("resi", ""))
        if a.get("rec") != "HETATM":
            recepteur.append(a)
            continue
        if ici == cle:
            continue                                   # c'est le ligand : il n'est pas le site
        if (a.get("resn", "") or "").upper() not in garder_set:
            continue
        recepteur.append(a)
    return recepteur, ligand, cle


def _ecrire_pdb(atoms: Sequence[dict], chemin: Path) -> None:
    """Réécrit des atomes en PDB, en gardant LA LIGNE D'ORIGINE quand elle existe.

    Recomposer la ligne à partir des champs relus ferait perdre tout ce qu'on n'a pas relu —
    occupation, facteur de température, numéro de modèle — et surtout risquerait de décaler les
    colonnes, car le format PDB est à colonnes fixes et ne pardonne pas un caractère de trop.
    """
    lignes = [a["line"] for a in atoms if a.get("line")]
    chemin.write_text("\n".join(lignes) + "\nEND\n", encoding="utf-8")


#: Le script exécuté dans le Python des moteurs. Il n'y a que là que PDBFixer et OpenMM existent.
_SCRIPT_PROTONATION = '''
import json, sys
src, dst, ph = sys.argv[1], sys.argv[2], float(sys.argv[3])
try:
    from pdbfixer import PDBFixer
    from openmm.app import PDBFile
    fx = PDBFixer(filename=src)
    fx.findMissingResidues()
    fx.missingResidues = {}          # on ne reconstruit AUCUNE boucle : ce serait inventer
    fx.findNonstandardResidues()
    fx.replaceNonstandardResidues()
    fx.findMissingAtoms()
    fx.addMissingAtoms()
    fx.addMissingHydrogens(ph)
    with open(dst, "w") as f:
        PDBFile.writeFile(fx.topology, fx.positions, f, keepIds=True)
    print("LILIANPROT" + json.dumps({"ok": True}))
except Exception as e:
    print("LILIANPROT" + json.dumps({"ok": False,
                                     "error": "%s: %s" % (type(e).__name__, str(e)[:300])}))
'''


def protoner_recepteur(atoms: Sequence[dict], ph: float = 7.4,
                       log: Callable[[str], None] = lambda s: None) -> Tuple[List[dict], str]:
    """Ajoute les hydrogènes au récepteur, au pH demandé. Renvoie (atomes, raison d'échec).

    En cas d'échec on rend les atomes D'ORIGINE et la raison : il vaut mieux une analyse qu'on
    sait incomplète, et qui le dit, qu'un refus sec devant un fichier que le chercheur a peut-être
    protoné lui-même autrement.
    """
    from lilian.engines import manager
    py = manager.python_exe()
    if py is None:
        return list(atoms), _tr("Python des moteurs absent (compilation sans moteurs)")
    travail = Path(tempfile.mkdtemp())
    src, dst = travail / "recepteur.pdb", travail / "recepteur_H.pdb"
    script = travail / "protoner.py"
    try:
        _ecrire_pdb(atoms, src)
        script.write_text(_SCRIPT_PROTONATION, encoding="utf-8")
        from lilian.engines.preamble import PREAMBLE
        enrobe = travail / "lance.py"
        enrobe.write_text(PREAMBLE + "\n" + _SCRIPT_PROTONATION, encoding="utf-8")
        r = subprocess.run([str(py), str(enrobe), str(src), str(dst), str(ph)],
                           capture_output=True, text=True, timeout=900,
                           env=manager.child_env(), cwd=str(travail))
        lignes = [l for l in (r.stdout or "").splitlines() if l.startswith("LILIANPROT")]
        rep = json.loads(lignes[-1][10:]) if lignes else {"ok": False, "error": _tr(
            "PDBFixer n'a rien répondu")}
        if not rep.get("ok"):
            return list(atoms), str(rep.get("error") or _tr("échec de PDBFixer"))
        neufs = pdbio.parse_pdb(dst.read_text(encoding="utf-8", errors="replace"))
        if not neufs:
            return list(atoms), _tr("le fichier protoné est vide")
        log(_tr("hydrogènes ajoutés au récepteur à pH %.1f : %d atomes → %d")
            % (ph, len(atoms), len(neufs)))
        return neufs, ""
    except Exception as e:
        return list(atoms), "%s: %s" % (type(e).__name__, str(e)[:200])
    finally:
        shutil.rmtree(travail, ignore_errors=True)


def hydrogener_ligand(els: Sequence[str], xyz: np.ndarray,
                      smiles: str = "", log: Callable[[str], None] = lambda s: None):
    """Ajoute les hydrogènes manquants du LIGAND, sans bouger les atomes lourds.

    IL FAUT UN GABARIT, et ce n'est pas une facilité d'implémentation. Retrouver les hydrogènes à
    partir des seuls atomes lourds demande de deviner les ordres de liaison, et c'est une question
    sans réponse unique : un cycle à six carbones équidistants peut être aromatique ou cyclohexène,
    et un carboxylate ne se distingue d'un acide que par un hydrogène — justement celui qu'on
    cherche. Essayé ici sur l'aspirine, l'ibuprofène et la caféine, RDKit refuse l'exercice et
    annonce une charge impossible ; sur le benzène il n'ajoute rien du tout, sans rien dire.

    Avec le SMILES du ligand, en revanche, il n'y a plus rien à deviner : les ordres de liaison
    viennent du gabarit, les positions restent celles du fichier, et les hydrogènes se placent
    d'après la géométrie. C'est la méthode qu'emploient les logiciels de référence pour relire une
    pose, et elle est fiable.

    `smiles` vide : on renonce, et on le DIT. Un ligand sans hydrogènes passé en force donnerait
    des énergies de contact fortement sous-estimées, sans aucun signe que quelque chose cloche —
    ce qui est bien pire qu'un refus.

    Renvoie (éléments, coordonnées, raison d'échec).
    """
    xyz = np.asarray(xyz, float)
    if not str(smiles or "").strip():
        return list(els), xyz, _tr(
            "le SMILES du ligand est nécessaire pour placer ses hydrogènes sans deviner ses "
            "liaisons")
    try:
        from rdkit import Chem
        from rdkit.Chem import AllChem
    except Exception as e:
        return list(els), xyz, "%s: %s" % (type(e).__name__, str(e)[:160])
    try:
        # 1. la pose, telle qu'elle est dans le fichier, sans aucune liaison ;
        bloc = ("%d\n\n" % len(els)) + "\n".join(
            "%s %.6f %.6f %.6f" % (e, x, y, z) for e, (x, y, z) in zip(els, xyz))
        pose = Chem.MolFromXYZBlock(bloc)
        if pose is None:
            return list(els), xyz, _tr("coordonnées du ligand illisibles")
        # La CONNECTIVITÉ, déduite des distances. Elle, ne se devine pas : deux atomes à 1,4 Å sont
        # liés, et cela ne dépend d'aucun hydrogène. Seuls les ORDRES sont ambigus, et c'est le
        # gabarit qui les apportera. Sans cette étape, le gabarit n'a rien à quoi s'apparier — un
        # nuage d'atomes sans liaison ne contient aucune sous-structure — et l'appariement échoue
        # avec « No matching found », ce qui ne désigne pas la vraie cause.
        from rdkit.Chem import rdDetermineBonds
        rdDetermineBonds.DetermineConnectivity(pose)
        if pose.GetNumBonds() == 0:
            return list(els), xyz, _tr("aucune liaison perçue dans le ligand")
        # 2. le gabarit, qui apporte les ORDRES DE LIAISON — et eux seuls. Les positions restent
        #    celles du fichier : `AssignBondOrdersFromTemplate` ne touche pas aux coordonnées.
        gabarit = Chem.MolFromSmiles(str(smiles).strip())
        if gabarit is None:
            return list(els), xyz, _tr("SMILES du ligand illisible : %s") % smiles
        gabarit = Chem.RemoveHs(gabarit)
        if gabarit.GetNumAtoms() != len(els):
            return list(els), xyz, _tr(
                "le SMILES décrit %d atomes lourds, le fichier en contient %d : ce n'est pas la "
                "même molécule") % (gabarit.GetNumAtoms(), len(els))
        rd = Chem.RWMol(AllChem.AssignBondOrdersFromTemplate(gabarit, pose))
        # 3. LE NOMBRE D'HYDROGÈNES VIENT DU GABARIT, atome par atome.
        #
        #    On pourrait croire qu'une fois les ordres de liaison posés, RDKit saurait compter les
        #    hydrogènes manquants tout seul. Il ne le fait pas pour les atomes AROMATIQUES : chez
        #    eux le nombre d'hydrogènes est une DONNÉE de la perception aromatique, pas un résultat
        #    — un azote de pyrrole en porte un, un azote de pyridine aucun, et leurs liaisons sont
        #    les mêmes. RDKit laisse donc zéro partout, sans erreur, et pas un hydrogène n'est
        #    ajouté. C'est un échec parfaitement silencieux, et il a fallu le prendre pas à pas
        #    pour le voir.
        #
        #    Le gabarit, lui, sait : le SMILES fixe les hydrogènes et les charges. On les recopie
        #    donc, par l'appariement, plutôt que de les faire deviner.
        match = rd.GetSubstructMatch(gabarit)
        if len(match) != gabarit.GetNumAtoms():
            return list(els), xyz, _tr("le ligand du fichier ne correspond pas au SMILES fourni")
        for i_t in range(gabarit.GetNumAtoms()):
            src, dst = gabarit.GetAtomWithIdx(i_t), rd.GetAtomWithIdx(match[i_t])
            dst.SetNoImplicit(True)
            dst.SetNumExplicitHs(src.GetTotalNumHs())
            dst.SetFormalCharge(src.GetFormalCharge())
        rd.UpdatePropertyCache(strict=False)
        # 4. `addCoords=True` place les hydrogènes d'après la géométrie et NE DÉPLACE AUCUN atome
        #    lourd : c'est bien la pose fournie qu'on analysera.
        rdh = Chem.AddHs(rd, addCoords=True)
        conf = rdh.GetConformer()
        els2 = [a.GetSymbol() for a in rdh.GetAtoms()]
        xyz2 = np.array([[conf.GetAtomPosition(i).x, conf.GetAtomPosition(i).y,
                          conf.GetAtomPosition(i).z] for i in range(rdh.GetNumAtoms())], float)
        if len(els2) <= len(els):
            return list(els), xyz, _tr("aucun hydrogène n'a pu être placé")
        # Les atomes lourds doivent être RESTÉS EN PLACE. On le vérifie plutôt que de l'espérer :
        # une pose déplacée d'un dixième d'ångström n'est plus la pose qu'on nous a confiée, et
        # l'analyse porterait sur autre chose sans que rien ne le signale.
        bouge = float(np.max(np.abs(xyz2[:len(els)] - xyz))) if len(els) else 0.0
        if bouge > 1e-6:
            return list(els), xyz, _tr(
                "l'ajout des hydrogènes a déplacé les atomes lourds de %.3f Å : abandonné") % bouge
        log(_tr("hydrogènes ajoutés au ligand : %d atomes → %d") % (len(els), len(els2)))
        return els2, xyz2, ""
    except Exception as e:
        return list(els), xyz, "%s: %s" % (type(e).__name__, str(e)[:160])


def preparer(pdb_path: str, resn: Optional[str] = None, ph: float = 7.4,
             garder: Optional[Sequence[str]] = None, protoner: bool = True,
             smiles: str = "", log: Callable[[str], None] = lambda s: None) -> Dict:
    """Tout ce qu'il faut pour lancer la seule phase QTAIM/MM sur un complexe déjà formé.

    Renvoie un dictionnaire : `ok`, `rec_atoms`, `lig_els`, `lig_xyz`, `ligand` (son identité),
    `avertissements` et, si quelque chose a empêché d'aller au bout, `error`.

    Les avertissements ne sont pas du décor : ils disent ce qui a été ajouté ou ce qui manque, et
    c'est de cela que dépend la lecture des résultats. Ils sont donc remontés jusqu'au journal de
    la campagne et jusqu'au tableau, et non seulement affichés une fois puis oubliés.
    """
    p = Path(pdb_path)
    if not p.exists():
        return {"ok": False, "error": _tr("fichier introuvable : %s") % p}
    try:
        atoms = pdbio.parse_pdb(p.read_text(encoding="utf-8", errors="replace"))
    except Exception as e:
        return {"ok": False, "error": _tr("lecture du PDB impossible : %s") % e}
    if not atoms:
        return {"ok": False, "error": _tr("ce fichier ne contient aucun atome (ni ATOM ni HETATM).")}

    rec, lig, cle = separer(atoms, resn, garder)
    if not lig:
        return {"ok": False, "error": _tr(
            "aucun ligand trouvé dans ce fichier.\n\nLilian cherche le plus gros résidu HETATM qui "
            "ne soit ni un solvant, ni un ion, et qui porte au moins six atomes lourds. Si le "
            "ligand est là sous un autre nom, indique son code de résidu.")}
    if not rec:
        return {"ok": False, "error": _tr(
            "ce fichier ne contient que le ligand : il n'y a pas de site à analyser.")}

    avertissements: List[str] = []
    lig_els = [a["el"] for a in lig]
    lig_xyz = np.array([[a["x"], a["y"], a["z"]] for a in lig], float)

    if protoner and taux_hydrogenes(rec) < SEUIL_HYDROGENES:
        log(_tr("le récepteur ne porte pas d'hydrogènes : ajout à pH %.1f") % ph)
        rec2, pourquoi = protoner_recepteur(rec, ph, log)
        if pourquoi:
            avertissements.append(_tr(
                "les hydrogènes du récepteur n'ont PAS pu être ajoutés (%s). Les liaisons "
                "hydrogène du site seront absentes de l'analyse : c'est la plus grande part de ce "
                "qu'une analyse QTAIM mesure, et les énergies de contact en seront fortement "
                "sous-estimées.") % pourquoi)
        else:
            rec = rec2
            avertissements.append(_tr(
                "les hydrogènes du récepteur ont été ajoutés par PDBFixer à pH %.1f : ils ne "
                "viennent pas du fichier d'origine.") % ph)

    if not any((e or "").upper() == "H" for e in lig_els):
        els2, xyz2, pourquoi = hydrogener_ligand(lig_els, lig_xyz, smiles, log)
        if pourquoi:
            avertissements.append(_tr(
                "LE LIGAND NE PORTE PAS D'HYDROGÈNES et ils n'ont pas pu être ajoutés (%s). "
                "L'analyse portera sur le squelette lourd seul : ses liaisons hydrogène seront "
                "absentes et les énergies de contact fortement sous-estimées. Donne le SMILES du "
                "ligand pour que ses hydrogènes soient placés sans rien deviner.") % pourquoi)
        else:
            lig_els, lig_xyz = els2, xyz2
            avertissements.append(_tr(
                "les hydrogènes du ligand ont été ajoutés d'après la géométrie : les atomes "
                "lourds, eux, n'ont pas bougé."))

    return {"ok": True, "rec_atoms": rec, "lig_els": lig_els, "lig_xyz": lig_xyz,
            "ligand": cle, "avertissements": avertissements}


def dock_fixe(lig_els: Sequence[str], lig_xyz: np.ndarray,
              score: float = float("nan")) -> Callable:
    """La fonction de « docking » qui rend la pose fournie, sans rien calculer.

    C'est la pièce qui permet de ne pas écrire une seconde analyse : la campagne appelle
    `self.dock(...)` sans savoir si la pose vient d'un moteur ou d'un fichier, et tout ce qui suit
    est le code habituel, éprouvé par la voie complète.

    Le score est laissé à « pas un nombre » : la pose ne vient pas d'un docking de Lilian, et
    inscrire un zéro dans la colonne du score laisserait croire à une affinité calculée. Une case
    vide dit ce qu'elle est.
    """
    xyz = np.asarray(lig_xyz, float)
    els = list(lig_els)

    def _dock(_m, _k, _xyz, _folder):
        return [{"xyz": xyz.copy(), "els": list(els), "score": score, "conformer": 1,
                 "origine": "complexe"}]

    return _dock


def molecule_du_ligand(els: Sequence[str], xyz: np.ndarray, nom: str = "ligand"):
    """L'entrée `molecules` que la campagne attend, pour un ligand unique déjà posé."""
    from lilian.chem.molecule import Molecule
    m = Molecule()
    for e, (x, y, z) in zip(els, np.asarray(xyz, float)):
        m.add_atom(e, float(x), float(y), float(z))
    return {"name": nom, "smiles": "", "mol": m, "confs": [np.asarray(xyz, float)]}
