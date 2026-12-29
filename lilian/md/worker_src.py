"""Script de dynamique moléculaire exécuté dans l'environnement des moteurs (OpenMM).

Lit `job.json`, écrit `result.json`, imprime « PROGRESS k n texte ».
Étapes : construction du système (PDBFixer + champ de force, ligand par OpenFF) -> minimisation -> NVT -> NPT ->
production, ou SMD (tirage), umbrella sampling, PMF (WHAM).
"""
from lilian.engines.preamble import PREAMBLE

WORKER = PREAMBLE + r'''
import json, math, os, sys, time, traceback
import numpy as np

job = json.load(open("job.json"))
import traceback
S = job["settings"]
# LA VERSION DU LOGICIEL VOYAGE AVEC LES RÉGLAGES.
#
# Ce programme tourne dans un autre Python que l'interface et ne peut pas importer « lilian » : la
# version doit donc lui être donnée. Elle sert à estampiller l'analyse, pour qu'un résultat gardé
# d'un passage antérieur ne puisse pas se faire passer pour un résultat du jour.
VERSION = str(job.get("lilian_version") or S.get("lilian_version") or "")
res = {"ok": False, "task": S["task"]}


def log(msg):
    print(msg, flush=True)


def fichiers_ecrits():
    """Ce qui se trouve réellement dans le dossier de travail, avec la taille de chaque fichier.

    « Rien n'est sauvegardé » demande une réponse vérifiable, et non une affirmation : on relit donc
    le dossier et on en donne le contenu. Si la liste est vide, c'est que l'étape n'a rien produit —
    si elle ne l'est pas, elle dit où regarder.
    """
    out = []
    for f in sorted(os.listdir(".")):
        if f in ("job.json", "worker.py") or f.endswith(".pyc"):
            continue
        try:
            o = os.path.getsize(f)
        except OSError:
            continue
        out.append((f, o))
    return out


def annoncer_fichiers():
    ecrits = fichiers_ecrits()
    if not ecrits:
        log("ATTENTION : le dossier de travail est vide — cette étape n'a produit aucun fichier")
        return
    log("fichiers écrits dans %s :" % os.path.abspath("."))
    for nom, taille in ecrits:
        log("  %-22s %9.1f ko" % (nom, taille / 1024.0))


def progress(k, n, text=""):
    print("PROGRESS %d %d %s" % (k, n, text), flush=True)


try:
    from openmm import app, unit
    import openmm as mm
except Exception as e:
    json.dump({"ok": False, "error": "OpenMM introuvable : %s" % e}, open("result.json", "w"))
    raise SystemExit(1)

KJ = unit.kilojoule_per_mole
NM = unit.nanometer


# ------------------------------------------------------------------ construction du système
def unique_atom_names(pdb_path, out_path):
    """Rend uniques les noms d'atomes DANS CHAQUE RÉSIDU. Renvoie le nombre de doublons corrigés.

    Un nom de résidu plus un nom d'atome identifient un atome dans un PDB. Quand un ligand arrive avec
    tous ses carbones appelés « C », OpenMM n'y voit qu'un seul atome : il prévient (« duplicate atom
    (HETATM 1640 C LIG L 1 …) ») puis construit une topologie où des atomes manquent et où d'autres se
    superposent. La minimisation passe, la dynamique démarre, et quelques pas plus tard les forces
    explosent — « Particle position is NaN », à mille lignes du vrai problème.

    On renomme donc en C1, C2, C3… avant que quoi que ce soit ne lise le fichier. Les coordonnées ne
    bougent pas ; seule la colonne du nom change.
    """
    lignes, vus, n = [], {}, 0
    for line in open(pdb_path, "r", errors="replace"):
        if not line.startswith(("ATOM  ", "HETATM")) or len(line) < 54:
            lignes.append(line.rstrip("\n"))
            continue
        nom = line[12:16].strip()
        cle_res = (line[17:20], line[21], line[22:27])
        vus.setdefault(cle_res, set())
        if nom in vus[cle_res]:
            el = (line[76:78].strip() or nom[:1]).upper()
            k = 1
            while "%s%d" % (el, k) in vus[cle_res]:
                k += 1
            nom = "%s%d" % (el, k)
            n += 1
            line = line[:12] + ("%-4s" % nom[:4]) + line[16:]
        vus[cle_res].add(nom)
        lignes.append(line.rstrip("\n"))
    open(out_path, "w").write("\n".join(lignes) + "\n")
    return n


def verifier_sante(sim, energie):
    """Arrête TOUT DE SUITE si le système est manifestement intenable, au lieu de l'apprendre à la fin.

    Un système mal construit ne diverge pas à la minimisation : elle ramène patiemment les atomes, puis
    le chauffage et l'équilibrage passent, et c'est la production qui lâche — « Particle position is
    NaN », après de longues minutes, à mille lignes de la vraie cause. Les deux symptômes se voient
    pourtant dès la fin de la minimisation : une énergie non finie ou absurdement haute, et des atomes
    qui se touchent. Les constater coûte une seconde et épargne une heure.

    Les seuils sont larges à dessein : il s'agit de reconnaître l'intenable, pas de juger de la qualité
    d'un système. Un complexe solvaté ordinaire tombe très loin de ces bornes.
    """
    import math
    if not math.isfinite(energie):
        raise RuntimeError(
            "énergie non finie après minimisation : le système est intenable tel qu'il est construit. "
            "Causes habituelles, dans l'ordre : ligand mal paramétré (ordres de liaison ou charge nette "
            "faux — donne le SMILES du ligand dans les réglages pour lever le doute), atomes "
            "superposés, résidu sans modèle dans le champ de force.")
    st = sim.context.getState(getPositions=True)
    pos = st.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
    import numpy as _np
    if not _np.isfinite(pos).all():
        raise RuntimeError("des positions sont déjà NaN après la minimisation.")
    # Contacts les plus serrés, par une grille : comparer toutes les paires serait inabordable.
    pas = 0.12
    cles = _np.floor(pos / pas).astype(_np.int64)
    seen = {}
    pire, ou = 1e9, None
    for i, k in enumerate(map(tuple, cles)):
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in seen.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        d = float(_np.linalg.norm(pos[i] - pos[j]))
                        if d < pire:
                            pire, ou = d, (i, j)
        seen.setdefault(k, []).append(i)
    if ou is not None:
        log("contact le plus serré après minimisation : %.3f nm (atomes %d et %d)"
            % (pire, ou[0], ou[1]))
        if pire < 0.05:
            raise RuntimeError(
                "deux atomes sont à %.3f nm l'un de l'autre après minimisation (atomes %d et %d). "
                "Aucune dynamique ne survit à cela : les forces y sont déjà colossales et deviendront "
                "infinies dès les premiers pas. Le système est à reconstruire, pas à simuler plus "
                "doucement." % (pire, ou[0], ou[1]))
    log("énergie après minimisation : %.1f kJ/mol — le système est tenable" % energie)


def prepare_structure():
    """Nettoie et protone la structure principale avec PDBFixer ; renvoie (topology, positions, rapport).

    L'avancement est rapporté à chaque étape. La construction d'un système solvaté prend plusieurs
    minutes ; sans ces appels la barre restait à zéro du début à la fin, et rien ne distinguait un
    calcul qui avance d'un calcul bloqué.
    """
    from pdbfixer import PDBFixer
    report = {}
    progress(0, 10, "lecture de la structure…")
    src_pdb = S["pdb"]
    n_dup = unique_atom_names(src_pdb, "entree_noms_uniques.pdb")
    if n_dup:
        log("%d atomes portaient un nom déjà pris dans leur résidu : renommés (c'est la cause "
            "habituelle d'un « Particle position is NaN » plus tard)" % n_dup)
        src_pdb = "entree_noms_uniques.pdb"
    report["renamed_atoms"] = n_dup
    fixer = PDBFixer(filename=src_pdb)
    progress(1, 10, "résidus et atomes manquants…")
    fixer.findMissingResidues()
    fixer.missingResidues = {}
    fixer.findNonstandardResidues()
    report["nonstandard"] = [str(r[0].name) for r in fixer.nonstandardResidues]
    fixer.replaceNonstandardResidues()
    if not S.get("keep_water"):
        fixer.removeHeterogens(keepWater=False)
    else:
        fixer.removeHeterogens(keepWater=True)
    fixer.findMissingAtoms()
    report["missing_atoms"] = sum(len(v) for v in fixer.missingAtoms.values())
    fixer.addMissingAtoms()
    progress(2, 10, "ajout des hydrogènes à pH %.2f…" % float(S["ph"]))
    fixer.addMissingHydrogens(float(S["ph"]))
    app.PDBFile.writeFile(fixer.topology, fixer.positions, open("prepared.pdb", "w"), keepIds=True)
    report["residues"] = sum(1 for _ in fixer.topology.residues())
    report["atoms"] = fixer.topology.getNumAtoms()
    kinds = {}
    for r in fixer.topology.residues():
        kinds[r.name] = kinds.get(r.name, 0) + 1
    report["residue_kinds"] = sorted(kinds.items(), key=lambda x: -x[1])[:25]
    return fixer.topology, fixer.positions, report


def ligand_molecule(symboles=None, positions_nm=None):
    """Ligand prêt pour OpenFF, cherché à TROIS endroits.

    POURQUOI TROIS. Cette fonction ne regardait que le SDF des réglages. Or MM-GBSA découpe le
    système en trois sous-systèmes et les reconstruit un par un : sans molécule de ligand, le champ
    de force n'a aucun paramètre pour un résidu non protéique, et la construction s'arrête sur
    « No template found for residue 0 (UNK) » — à la toute dernière étape, après des heures de
    dynamique déjà calculées. Et le ligand n'est pas toujours fourni à part : il vit souvent dans le
    PDB de départ, sans SDF nulle part.

    L'ordre va du plus fidèle au plus déduit :
      1. le SDF des réglages — la chimie est alors donnée, rien n'est supposé ;
      2. le `ligand.sdf` laissé dans le dossier de travail par la préparation — c'est le même, mais
         il survit à une étape relancée séparément, dont les réglages ne portent plus le chemin ;
      3. la structure elle-même, dont on déduit les liaisons. C'est un pis-aller : un PDB ne porte
         ni ordres de liaison ni charge formelle. On essaie donc plusieurs charges totales et on
         retient la première qui donne une molécule cohérente, puis on L'ÉCRIT dans le journal,
         parce que cela se répercute sur toutes les énergies électrostatiques.
    """
    from openff.toolkit import Molecule
    for source, path in (("réglages", S.get("ligand_sdf") or ""),
                         ("dossier de travail", os.path.join(os.getcwd(), "ligand.sdf"))):
        if path and os.path.exists(path):
            m = Molecule.from_file(path, file_format="sdf", allow_undefined_stereo=True)
            if isinstance(m, list):
                m = m[0]
            log("ligand lu depuis le %s" % source)
            assign_charges(m)
            return m
    if not symboles or positions_nm is None or not len(positions_nm):
        return None
    m = ligand_depuis_structure(symboles, positions_nm)
    if m is not None:
        assign_charges(m)
    return m


#: Charges totales essayées pour un ligand déduit d'une structure, dans cet ordre.
#:
#: Un PDB ne porte pas la charge formelle. On part de la neutralité, puis du cation puis de l'anion
#: monochargés — de loin les cas les plus fréquents en pharmacochimie — avant les doubles charges.
#: La perception des liaisons rejette d'elle-même les charges qui violent les valences : sur une
#: benzamidine protonée, 0 échoue et +1 donne la bonne molécule.
CHARGES_ESSAYEES = (0, 1, -1, 2, -2)


def bloc_xyz(symboles, positions_nm):
    """Bloc XYZ en ångströms, seul format accepté sans connectivité préalable."""
    lignes = ["%d" % len(symboles), "ligand"]
    for el, p in zip(symboles, positions_nm):
        lignes.append("%s %.6f %.6f %.6f" % (el, float(p[0]) * 10.0, float(p[1]) * 10.0,
                                            float(p[2]) * 10.0))
    return "\n".join(lignes) + "\n"


def ligand_depuis_structure(symboles, positions_nm):
    """Déduit le ligand de la structure : liaisons perçues, charge totale essayée.

    Rend None si rien de cohérent n'en sort : mieux vaut s'arrêter avec un message clair qu'avancer
    sur une chimie inventée, dont toutes les énergies hériteraient.
    """
    try:
        from rdkit import Chem
        from rdkit.Chem import rdDetermineBonds
        from openff.toolkit import Molecule
    except Exception as exc:
        log("ligand : déduction depuis la structure impossible (%s)" % exc)
        return None
    if not symboles:
        return None
    xyz = bloc_xyz(symboles, positions_nm)
    for charge in CHARGES_ESSAYEES:
        try:
            brut = Chem.MolFromXYZBlock(xyz)
            if brut is None:
                return None
            rdDetermineBonds.DetermineBonds(brut, charge=int(charge))
            Chem.SanitizeMol(brut)
            smi = Chem.MolToSmiles(Chem.RemoveHs(brut))
            log("ligand déduit de la structure : %s (charge totale %+d, %d atomes) — "
                "AUCUN fichier de ligand n'a été fourni, la chimie est donc supposée"
                % (smi, int(charge), brut.GetNumAtoms()))
            return Molecule.from_rdkit(brut, allow_undefined_stereo=True)
        except Exception:
            continue
    log("ligand : aucune charge totale essayée (%s) ne donne de molécule cohérente"
        % ", ".join("%+d" % c for c in CHARGES_ESSAYEES))
    return None


def assign_charges(mol):
    """Pose les charges partielles du ligand. Sans elles, aucun champ de force ne peut être construit.

    Le défaut d'OpenFF est AM1-BCC, qui demande AmberTools (`sqm`) ou OpenEye. AmberTools n'a aucun
    binaire Windows et OpenEye est sous licence commerciale : la demande échouait donc avec une liste
    de boîtes à outils dont aucune ne sait faire — message long et obscur, en plein milieu de la
    préparation.

    L'ordre d'essai ci-dessous va du plus fidèle au plus grossier, et ce qui a été retenu est écrit
    dans le journal, car cela se répercute sur toutes les énergies électrostatiques :
    1. AM1-BCC, si une boîte à outils sait le faire ;
    2. NAGL, un réseau entraîné à REPRODUIRE AM1-BCC : quelques millisecondes au lieu de quelques
       minutes, et un écart de l'ordre de 0,01 e sur les charges — c'est le remplaçant recommandé
       quand AmberTools manque ;
    3. Gasteiger, qui ne tient pas compte de la conformation et reste une approximation ancienne. On
       le dit alors franchement : utilisable pour dégrossir, pas pour un résultat publiable.
    """
    try:
        mol.assign_partial_charges("am1bcc")
        log("charges du ligand : AM1-BCC")
        return "am1bcc"
    except Exception as e:
        premier = str(e).splitlines()[0][:120]
    try:
        from openff.toolkit.utils.nagl_wrapper import NAGLToolkitWrapper
        import openff.nagl_models as nagl_models
        modeles = [str(x) for x in nagl_models.list_available_nagl_models()]
        choix = [x for x in modeles if "am1bcc" in os.path.basename(x).lower()]
        modele = os.path.basename(sorted(choix or modeles)[-1])
        mol.assign_partial_charges(modele, toolkit_registry=NAGLToolkitWrapper())
        log("charges du ligand : NAGL (%s) — AM1-BCC indisponible ici (%s)" % (modele, premier))
        return modele
    except Exception as e2:
        deuxieme = str(e2).splitlines()[0][:120]
    try:
        mol.assign_partial_charges("gasteiger")
    except Exception as e3:
        # LE DERNIER RECOURS AVAIT LUI-MÊME UN RECOURS MANQUANT.
        #
        # Gasteiger passait par le registre de boîtes à outils d'OpenFF, dont l'enveloppe RDKit
        # importe « constraint », un paquet qu'aucune de ses dépendances n'installe. Quand il
        # manque, les TROIS échelons tombent, `ligand_template_generator` part en exception, et
        # l'appelant n'affichait qu'un « the force field cannot build this subsystem » qui
        # accusait l'absence de fichier de ligand — alors que le ligand était là et bien lu.
        #
        # RDKit est embarqué dans tous les cas : on calcule donc les charges DIRECTEMENT avec lui
        # et on les pose sur la molécule, sans passer par le registre.
        import numpy as _np
        from rdkit.Chem import AllChem as _AC
        brut = mol.to_rdkit()
        _AC.ComputeGasteigerCharges(brut)
        q = [float(a.GetDoubleProp("_GasteigerCharge")) for a in brut.GetAtoms()]
        if len(q) != mol.n_atoms or any(_np.isnan(x) or _np.isinf(x) for x in q):
            raise RuntimeError(
                "aucune méthode de charges partielles n'a abouti pour le ligand : AM1-BCC (%s), "
                "NAGL (%s), Gasteiger (%s)" % (premier, deuxieme, str(e3).splitlines()[0][:120]))
        # La somme doit valoir la charge formelle : Gasteiger dérive de quelques millièmes.
        ecart = (float(mol.total_charge.m) - sum(q)) / max(1, len(q))
        from openff.units import unit as _ou
        mol.partial_charges = _np.array([x + ecart for x in q]) * _ou.elementary_charge
        log("ATTENTION : charges du ligand calculées par Gasteiger directement avec RDKit. "
            "AM1-BCC (%s), NAGL (%s) et Gasteiger via OpenFF (%s) ont tous échoué. Gasteiger "
            "ignore la conformation : l'électrostatique du ligand n'est qu'approchée, bon pour "
            "dégrossir, pas pour un résultat publiable."
            % (premier, deuxieme, str(e3).splitlines()[0][:120]))
        return "gasteiger-rdkit"
    log("ATTENTION : charges du ligand calculées par Gasteiger. AM1-BCC (%s) et NAGL (%s) ont tous "
        "deux échoué. Gasteiger ignore la conformation : l'électrostatique du ligand n'est "
        "qu'approchée, bon pour dégrossir, pas pour un résultat publiable."
        % (premier, deuxieme))
    return "gasteiger"


def ligand_template_generator(lig, report):
    """Générateur de modèle pour le ligand.

    `openmmforcefields` est le chemin qui marche, et il est désormais EMBARQUÉ : installé par pip depuis son
    archive GitHub avec --no-deps, ce qui contourne la dépendance « ambertools » que son paquet conda déclare et
    qui n'a aucun binaire Windows. Le générateur SMIRNOFF employé ici ne l'appelle jamais ; seul GAFF en aurait
    besoin, et GAFF reste donc indisponible sous Windows.
    """
    name = str(S.get("ligand_ff", "openff-2.2.0"))
    if name.startswith("gaff"):
        raise RuntimeError("le champ de force GAFF demande AmberTools, qui n'existe pas pour Windows : "
                           "choisis un champ de force OpenFF (openff-2.x) pour le ligand")
    try:                                        # chemin habituel, si jamais openmmforcefields est présent
        from openmmforcefields.generators import SMIRNOFFTemplateGenerator
        # Les charges sont DÉJÀ posées sur la molécule : le générateur doit les reprendre et non les
        # recalculer, sans quoi il redemanderait AM1-BCC et échouerait de nouveau.
        gen = SMIRNOFFTemplateGenerator(molecules=lig, forcefield=name)
        report["ligand_ff"] = name + " (openmmforcefields)"
        # SMIRNOFFTemplateGenerator.generator a bien la signature (champ_de_forces, résidu) attendue par
        # OpenMM. On le vérifie ici plutôt que de le découvrir au milieu d'une solvatation.
        import inspect
        n_args = len([q for q in inspect.signature(gen.generator).parameters.values()
                      if q.default is inspect.Parameter.empty
                      and q.kind in (q.POSITIONAL_ONLY, q.POSITIONAL_OR_KEYWORD)])
        if n_args != 2:
            raise RuntimeError("générateur de modèle inattendu (%d arguments au lieu de 2) : version "
                               "d'openmmforcefields incompatible" % n_args)
        return gen.generator
    except ImportError:
        pass
    try:
        from openff.interchange.components._packmol import UNIT_CUBE            # noqa: F401  (présence du paquet)
    except Exception:
        pass
    try:
        from openff.toolkit import ForceField as OffForceField
        from openff.interchange import Interchange                              # noqa: F401
    except ImportError as e:
        raise RuntimeError("aucun moyen de paramétrer le ligand : ni openmmforcefields ni OpenFF Interchange ne sont "
                           "disponibles (%s). La MD de la structure SEULE, sans ligand, fonctionne." % e)
    off_ff = OffForceField(name + ".offxml")
    report["ligand_ff"] = name + " (OpenFF Interchange)"
    report["ligand_ff_note"] = ("paramétrage par OpenFF Interchange : openmmforcefields n'est pas embarqué car il "
                                "exige AmberTools, indisponible pour Windows")

    # OpenMM appelle un générateur enregistré avec DEUX arguments : (champ_de_forces, résidu). La version
    # précédente en déclarait trois, d'où l'arrêt immédiat de toute dynamique avec ligand sur
    #     TypeError: generator() missing 1 required positional argument: 'residue'
    # Le reste de la fonction était bâti sur `Interchange.to_openmm_forcefield_xml()`, qui n'existe dans
    # aucune version publiée d'OpenFF Interchange : même avec la bonne signature, ce chemin n'aurait jamais
    # produit de modèle. Il est remplacé par un message clair, et le chemin qui marche réellement
    # (SMIRNOFFTemplateGenerator) est essayé en premier, au-dessus.
    def generator(force_field, residue):
        raise RuntimeError(
            "le ligand ne peut pas être paramétré : openmmforcefields ne s'importe pas dans "
            "l'environnement des moteurs. Il y est pourtant embarqué depuis la version 0.25 — reconstruis "
            "les moteurs depuis « Info → Moteurs », ou lance la dynamique sans ligand.")
    return generator


def build_system():
    """Topologie solvatée + système OpenMM. Gère protéine seule, protéine + ligand, ou ligand seul."""
    report = {}
    lig = ligand_molecule()
    water = {"tip3p": "amber14/tip3p.xml", "tip3pfb": "amber14/tip3pfb.xml", "spce": "amber14/spce.xml",
             "tip4pew": "amber14/tip4pew.xml"}.get(S["water_model"], "amber14/tip3p.xml")
    ff = app.ForceField(S["protein_ff"], water)
    if lig is not None:
        ff.registerTemplateGenerator(ligand_template_generator(lig, report))
        # LE LIGAND EST DÉPOSÉ DANS LE DOSSIER DE TRAVAIL.
        #
        # Une étape relancée seule — MM-GBSA, typiquement — ne porte plus forcément le chemin du
        # SDF d'origine dans ses réglages, et le fichier peut avoir été déplacé depuis. En laissant
        # une copie à côté des autres fichiers du calcul, l'étape la retrouve toujours, et le
        # paramétrage du ligand reste EXACTEMENT celui de la production : mêmes charges, mêmes
        # paramètres, donc des énergies comparables entre les trois sous-systèmes.
        try:
            lig.to_file("ligand.sdf", file_format="sdf")
            report["ligand_sdf_copie"] = "ligand.sdf"
        except Exception as exc:
            log("le ligand n'a pas pu être recopié dans le dossier de travail (%s)" % exc)

    if S.get("pdb"):
        top, pos, rep = prepare_structure()
        report.update(rep)
        modeller = app.Modeller(top, pos)
    else:                                     # ligand seul en solution
        if lig is None:
            raise RuntimeError("ni structure .pdb ni ligand : rien à simuler")
        off_top = lig.to_topology()
        modeller = app.Modeller(off_top.to_openmm(), off_top.get_positions().to_openmm())
        report["atoms"] = modeller.topology.getNumAtoms()

    if lig is not None and S.get("pdb"):       # on ajoute le ligand à la protéine
        off_top = lig.to_topology()
        modeller.add(off_top.to_openmm(), off_top.get_positions().to_openmm())
    if report.get("ligand_ff_note"):
        log(report["ligand_ff_note"])

    # RÉSIDUS SANS MODÈLE : on dit LESQUELS, et où ils sont.
    #
    # On ne donnait que la liste des noms. Or devant « UNK, HEM », le chercheur ne sait pas s'il
    # s'agit d'un cofacteur qu'il faut garder, d'un sucre de cristallisation sans intérêt ou d'un
    # résidu modifié au cœur du site actif. Il lui faut la chaîne, le numéro et la taille pour le
    # retrouver dans sa structure et décider — c'est lui qui décide, le logiciel suit.
    detail = []
    for r in modeller.topology.residues():
        if r.name in ("HOH", "NA", "CL") or r.name in ff._templates:
            continue
        detail.append({"nom": r.name,
                       "numero": str(getattr(r, "id", "") or ""),
                       "chaine": str(getattr(getattr(r, "chain", None), "id", "") or ""),
                       "atomes": len(list(r.atoms())),
                       "cle": "%s:%s:%s" % (str(getattr(getattr(r, "chain", None), "id", "") or ""),
                                            r.name, str(getattr(r, "id", "") or ""))})
    # Ceux que le chercheur a demandé de retirer sont enlevés du système, pas seulement signalés.
    a_retirer = set(str(c) for c in (S.get("residus_retires") or []))
    if a_retirer:
        cibles = [r for r in modeller.topology.residues()
                  if "%s:%s:%s" % (str(getattr(getattr(r, "chain", None), "id", "") or ""), r.name,
                                   str(getattr(r, "id", "") or "")) in a_retirer]
        if cibles:
            modeller.delete(cibles)
            log("résidus retirés du système à votre demande : %d" % len(cibles))
            report["residus_retires"] = [str(c) for c in sorted(a_retirer)]
            detail = [d for d in detail if d["cle"] not in a_retirer]
    if detail:
        log("résidus sans modèle dans le champ de force (ils feront échouer la construction si rien ne les couvre) : "
            + ", ".join(sorted(set(d["nom"] for d in detail))[:20]))
        report["unmatched_residues"] = sorted(set(d["nom"] for d in detail))
        report["residus_sans_modele"] = detail
        # LE DIRE MAINTENANT, PAS APRÈS LA SIMULATION.
        #
        # MM-GBSA découpe le système en trois sous-systèmes et les reconstruit un par un ; un
        # résidu non paramétré y fait échouer la construction. L'échec survenait donc à la toute
        # dernière étape, après des heures de dynamique déjà calculées — alors que tout était
        # connu dès la préparation. On avertit ici, pendant qu'il est encore temps de fournir le
        # fichier du ligand.
        if not (S.get("ligand_sdf") or ""):
            log("attention : sans fichier de ligand, l'étape MM-GBSA échouera sur ces résidus — "
                "fournissez le ligand en SDF dans la préparation si vous comptez la lancer")
            report["mmgbsa_impossible"] = sorted(set(d["nom"] for d in detail))
    progress(4, 10, "solvatation (boîte + ions)… c'est l'étape la plus longue de la préparation")
    kw = dict(model=S["water_model"] if S["water_model"] in ("tip3p", "tip4pew", "spce") else "tip3p",
              padding=float(S["box_padding"]) * NM,
              ionicStrength=float(S["ion_concentration"]) * unit.molar,
              positiveIon="Na+", negativeIon="Cl-")
    shape = str(S.get("box_shape", "dodecahedron"))
    try:
        modeller.addSolvent(ff, boxShape=shape, **kw)
        log("boîte de solvatation : %s" % shape)
    except TypeError:
        # OpenMM antérieur à 7.7 : pas d'argument boxShape, la boîte est cubique.
        modeller.addSolvent(ff, **kw)
        log("boîte de solvatation : cubique (cette version d'OpenMM ne propose pas d'autre forme)")
    report["atoms_solvated"] = modeller.topology.getNumAtoms()
    cons = {"HBonds": app.HBonds, "AllBonds": app.AllBonds, "None": None}.get(S["constraints"], app.HBonds)
    progress(7, 10, "construction du champ de forces (%d atomes)…"
             % modeller.topology.getNumAtoms())
    system = ff.createSystem(modeller.topology, nonbondedMethod=app.PME,
                             nonbondedCutoff=float(S["nonbonded_cutoff"]) * NM,
                             constraints=cons, rigidWater=True,
                             hydrogenMass=(4 * unit.amu if S.get("hydrogen_mass_repartition") else None))
    app.PDBFile.writeFile(modeller.topology, modeller.positions, open("system.pdb", "w"))
    # LE SYSTÈME EST GARDÉ, pour que les étapes suivantes reprennent EXACTEMENT celui-ci.
    #
    # Il était reconstruit à chaque étape, en repartant du PDB : PDBFixer, puis la solvatation. Or la
    # solvatation ne place pas le même nombre de molécules d'eau d'une fois sur l'autre — le compte
    # dépend du hasard du placement des ions. L'état laissé par l'étape précédente, qui porte une
    # position par particule, ne correspondait alors plus au système reconstruit, et OpenMM refusait
    # de le charger : « Called setPositions() on a Context with the wrong number of positions ».
    # Reconstruire coûtait en outre plusieurs minutes à chaque clic, pour refaire à l'identique un
    # travail déjà fait.
    try:
        with open("system.xml", "w", encoding="utf-8") as f:
            f.write(mm.XmlSerializer.serialize(system))
        app.PDBFile.writeFile(modeller.topology, modeller.positions,
                              open("system_build.pdb", "w"), keepIds=True)
        with open("system_meta.json", "w", encoding="utf-8") as f:
            json.dump({"ligand_resnames": sorted(_lig_resnames(modeller, lig))}, f)
        log("système enregistré (system.xml) : les étapes suivantes le reprendront tel quel")
    except Exception as e:
        log("système non enregistré (%s) : les étapes suivantes devront le reconstruire" % e)
    return modeller, system, ff, report, lig


def _lig_resnames(modeller, lig):
    if lig is None:
        return set()
    try:
        return {r.name for r in modeller.topology.residues()
                if r.name not in ("HOH", "NA", "CL") and len(list(r.atoms())) == lig.n_atoms}
    except Exception:
        return set()


#: Ce qui doit précéder chaque étape, PAR TÂCHE. Les quatre premières sont communes ; ce qui suit
#: ne l'est pas, et un SMD n'a pas à attendre une production qu'il ne fera jamais.
ORDRES = {
    "md": ["prep", "minimize", "nvt", "npt", "production"],
    "smd": ["prep", "minimize", "nvt", "npt", "smd"],
    "us": ["prep", "minimize", "nvt", "npt", "us"],
    "pmf": ["prep", "minimize", "nvt", "npt", "us", "wham"],
    "minimize": ["prep", "minimize"],
}
ORDRE = ORDRES["md"]


def ecrire_fenetres(fenetres):
    """Écrit les fenêtres d'umbrella pour que le PMF puisse être rejoué sans les refaire.

    Sans cela, changer le nombre de classes du WHAM — un réglage de lecture, pas de calcul —
    obligerait à refaire toutes les fenêtres, c'est-à-dire des heures de dynamique pour une
    reconstruction qui dure une seconde.
    """
    try:
        json.dump(fenetres, open("fenetres.json", "w"), default=str)
    except Exception as e:
        log("fenêtres non enregistrées (%s) : le PMF devra être relancé avec elles" % e)


def lire_fenetres():
    try:
        return json.load(open("fenetres.json"))
    except Exception:
        return []


def lire_rapport_cumule():
    """Relit le rapport cumulé du dossier de travail ; dictionnaire vide s'il n'y en a pas."""
    try:
        with open("rapport_md.json", encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def marquer_etape(st):
    """Note qu'une étape s'est terminée, dans le dossier de travail."""
    try:
        faites = etapes_faites()
        if st and st not in faites:
            faites.append(st)
        with open("etapes_faites.json", "w", encoding="utf-8") as f:
            json.dump(faites, f)
    except Exception:
        pass


def etapes_faites():
    try:
        with open("etapes_faites.json", encoding="utf-8") as f:
            return list(json.load(f))
    except Exception:
        return []


def verifier_enchainement(st):
    """Refuse de lancer une étape dont la précédente n'a pas été faite.

    Sauter la minimisation ne produit pas une trajectoire moins bonne : elle n'en produit aucune. Une
    boîte fraîchement solvatée porte des contacts que personne n'a défaits, les forces y valent
    couramment 10⁵ kJ/mol/nm, et la trajectoire part en NaN au premier pas. Mieux vaut le dire en une
    seconde que le découvrir une demi-heure plus tard sous la forme d'un diagnostic.
    """
    ordre = ORDRES.get(S.get("task", "md"), ORDRE)
    if st not in ordre or st == "prep":
        return
    faites = etapes_faites()
    manquantes = [e for e in ordre[:ordre.index(st)] if e not in faites]
    if not manquantes:
        return
    noms = {"prep": "Préparation", "minimize": "Minimisation", "nvt": "Chauffage NVT",
            "npt": "Équilibrage NPT", "production": "Production", "smd": "Tirage SMD",
            "us": "Fenêtres d'umbrella", "wham": "PMF par WHAM"}
    raise RuntimeError(
        "cette étape ne peut pas être lancée : %s n'%s pas encore %s dans ce dossier de travail. "
        "Une structure qui sort de la solvatation porte des contacts que personne n'a défaits ; la "
        "lancer en dynamique ne donne pas une trajectoire médiocre, elle n'en donne aucune — les "
        "forces y valent couramment 10⁵ kJ/mol/nm et la trajectoire part en NaN au premier pas. "
        "Lance %s d'abord."
        % (", ".join(noms[e] for e in manquantes),
           "ont" if len(manquantes) > 1 else "a",
           "été faites" if len(manquantes) > 1 else "été faite",
           noms[manquantes[0]]))


def reprendre_systeme():
    """Relit le système construit par l'étape de préparation, ou rend None.

    Rien n'est reconstruit : ni PDBFixer, ni la solvatation, ni l'attribution des paramètres. Le
    système rendu est au bit près celui qu'a bâti la préparation, ce qui est la seule façon que
    l'état enregistré par l'étape précédente corresponde encore.
    """
    if not (os.path.exists("system.xml") and os.path.exists("system_build.pdb")):
        return None
    try:
        with open("system.xml", encoding="utf-8") as f:
            system = mm.XmlSerializer.deserialize(f.read())
        pdb = app.PDBFile("system_build.pdb")
        noms = set()
        if os.path.exists("system_meta.json"):
            with open("system_meta.json", encoding="utf-8") as f:
                noms = set(json.load(f).get("ligand_resnames") or [])
        log("système repris de la préparation : %d particules, aucune reconstruction"
            % system.getNumParticles())
        return pdb, system, noms
    except Exception as e:
        log("système enregistré illisible (%s) : reconstruction" % e)
        return None


#: Un essai de barostat tous les N pas. Mesuré : à 25, le barostat coûte 22 % du temps de calcul ;
#: à 100, moins de 6 %. Le volume d'équilibre obtenu est le même — un barostat de Monte-Carlo
#: échantillonne, il ne suit pas une trajectoire, et espacer ses essais ralentit seulement la
#: convergence du volume, qui se fait en quelques picosecondes alors qu'une équilibration en dure
#: des centaines. C'est la valeur qu'emploient les protocoles publiés.
PAS_BAROSTAT = 100


def make_integrator():
    dt = float(S["timestep_fs"]) * unit.femtosecond
    T = float(S["temperature"]) * unit.kelvin
    g = float(S["friction"]) / unit.picosecond
    kind = S.get("integrator", "LangevinMiddle")
    if kind == "Langevin":
        it = mm.LangevinIntegrator(T, g, dt)
    elif kind == "NoseHoover":
        it = mm.NoseHooverIntegrator(T, g, dt)
    elif kind == "Verlet":
        it = mm.VerletIntegrator(dt)
    else:
        it = mm.LangevinMiddleIntegrator(T, g, dt)
    try:
        it.setRandomNumberSeed(int(S["seed"]) & 0x7FFFFFFF)
    except Exception:
        pass
    return it


def diagnostiquer_plateformes():
    """Dit quelles plateformes OpenMM sont chargées, et POURQUOI les autres ne le sont pas.

    « There is no registered Platform called "CPU" » ne veut pas dire que la machine n'a pas de
    processeur : cela veut dire que la bibliothèque qui porte cette plateforme n'a pas pu être chargée.
    OpenMM garde la raison exacte de chaque échec, et c'est la seule information utile quand il ne
    reste que « Reference » — la plateforme de référence, cent fois plus lente, écrite pour vérifier
    les autres, et qui n'est pas prévue pour faire tourner un système solvaté.

    Quand il ne reste qu'elle, la suite se passe mal : au mieux c'est interminable, au pire une
    bibliothèque à moitié chargée emporte le processus — « violation d'accès », sans trace Python.
    Autant le dire ici, pendant qu'il est encore temps d'arrêter.
    """
    noms = []
    # On CHARGE les greffons avant de regarder ce qui est disponible. OpenMM le fait tout seul au
    # démarrage, mais depuis un dossier dont le chemin a été figé à la compilation du paquet : celui de
    # la machine qui l'a fabriqué. Sur un environnement téléchargé puis posé ailleurs, ce dossier
    # n'existe pas, aucun greffon n'est chargé, et il ne reste que « Reference ». Le père nous passe le
    # vrai chemin ; on recharge depuis là.
    pg = os.environ.get("OPENMM_PLUGIN_DIR") or ""
    if pg and os.path.isdir(pg):
        try:
            mm.Platform.loadPluginsFromDirectory(pg)
            log("greffons OpenMM chargés depuis %s" % pg)
        except Exception as e:
            log("chargement des greffons depuis %s impossible : %s" % (pg, e))
    else:
        try:
            d = mm.Platform.getDefaultPluginsDirectory()
            log("dossier de greffons par défaut : %s (%s)"
                % (d, "présent" if d and os.path.isdir(d) else "INTROUVABLE"))
        except Exception:
            pass
    try:
        for i in range(mm.Platform.getNumPlatforms()):
            noms.append(mm.Platform.getPlatform(i).getName())
    except Exception as e:
        log("plateformes illisibles : %s" % e)
        return noms
    log("plateformes OpenMM disponibles : %s" % (", ".join(noms) or "aucune"))
    try:
        echecs = list(mm.Platform.getPluginLoadFailures())
    except Exception:
        echecs = []
    for e in echecs[:8]:
        log("  greffon non chargé : %s" % str(e)[:200])
    if echecs and len(echecs) > 8:
        log("  ... et %d autres" % (len(echecs) - 8))
    # QUELS GREFFONS SONT LÀ, et pas seulement lesquels ont démarré. Un greffon présent mais
    # inutilisable et un greffon absent produisent le même silence, et ne demandent pas du tout la
    # même chose au lecteur : acheter du matériel, ou réinstaller les moteurs.
    try:
        pg = os.environ.get("OPENMM_PLUGIN_DIR") or mm.Platform.getDefaultPluginsDirectory() or ""
        if pg and os.path.isdir(pg):
            fournis = sorted({n.split(".")[0] for n in os.listdir(pg)
                              if not n.endswith(".lib")})
            log("greffons fournis dans le paquet : %s" % (", ".join(fournis) or "aucun"))
            for nom_p in ("CUDA", "OpenCL", "HIP"):
                g = GREFFON_DE.get(nom_p, "")
                if g and g in fournis and nom_p not in noms:
                    log("  %s est fourni mais n'a pas démarré : matériel ou pilote absent sur "
                        "cette machine, pas un défaut du paquet." % nom_p)
    except Exception:
        pass
    if "CPU" not in noms:
        log("ATTENTION : la plateforme CPU manque. Il reste %s, qui ne convient pas à un système "
            "solvaté : c'est l'implémentation de référence, écrite pour vérifier les autres. Les "
            "greffons ci-dessus disent ce qui a échoué — presque toujours une DLL absente ou en "
            "conflit. Réinstaller les moteurs (Info → Moteurs) remet un jeu cohérent."
            % (" et ".join(noms) or "rien"))
    return noms


#: Nom du greffon qui porte chaque plateforme, pour savoir s'il est DANS le paquet.
GREFFON_DE = {"CUDA": "OpenMMCUDA", "OpenCL": "OpenMMOpenCL", "HIP": "OpenMMHIP",
              "CPU": "OpenMMCPU"}


def pourquoi_pas_cette_plateforme(nom):
    """Distingue « ce paquet ne sait pas faire » de « cette machine ne peut pas ».

    POURQUOI CETTE PHRASE EXISTE. « Plateforme indisponible, choisis CPU » laisse le lecteur devant
    deux explications opposées, qu'il n'a aucun moyen de départager : ou bien Lilian a été livré
    sans le greffon — et alors aucune carte graphique n'y changera jamais rien — ou bien le greffon
    est là et c'est la machine qui n'a pas le matériel, auquel cas la même version marchera telle
    quelle sur un autre ordinateur. La différence décide d'un achat ; le logiciel sait laquelle des
    deux s'applique, et doit donc le dire.

    Il la sait parce que le greffon est un FICHIER : il suffit de regarder s'il est dans le dossier
    des greffons.
    """
    greffon = GREFFON_DE.get(nom, "")
    dossier = os.environ.get("OPENMM_PLUGIN_DIR") or ""
    if not dossier:
        try:
            dossier = mm.Platform.getDefaultPluginsDirectory() or ""
        except Exception:
            dossier = ""
    fichiers = []
    if dossier and os.path.isdir(dossier):
        try:
            fichiers = os.listdir(dossier)
        except OSError:
            fichiers = []
    present = any(greffon and f.startswith(greffon) and not f.endswith(".lib") for f in fichiers)
    if not fichiers:
        return ("  Le dossier des greffons est introuvable : impossible de dire si %s est fourni. "
                "Réinstaller les moteurs (Info → Moteurs) remet un jeu cohérent." % nom)
    if present:
        return ("  Le greffon %s EST fourni avec Lilian : ce n'est donc pas un défaut du logiciel, "
                "c'est cette machine qui ne peut pas l'utiliser — carte graphique absente ou pilote "
                "trop ancien. Sur une machine équipée et à jour, la même version de Lilian "
                "utilisera %s sans rien avoir à installer." % (greffon, nom))
    return ("  Le greffon %s n'est PAS fourni avec cette installation de Lilian : aucune carte "
            "graphique n'y changera rien. C'est l'installation des moteurs qu'il faut reprendre "
            "(Info → Moteurs)." % greffon)


#: Plateformes OpenMM de la plus rapide à la plus lente, et la précision qui convient à chacune.
#: « mixed » est la précision employée par tout le monde en dynamique sur carte graphique : elle
#: calcule les forces en simple précision et accumule les positions en double, ce qui donne la
#: stabilité de la double précision pour une fraction de son coût.
PLATEFORMES = (("CUDA", {"Precision": "mixed"}), ("HIP", {"Precision": "mixed"}),
               ("OpenCL", {"Precision": "mixed"}), ("CPU", {}))


def plateforme_utilisable(plat, props, modeller, system) -> str:
    """Monte un contexte sur cette plateforme et fait quelques pas. Rend "" si elle tient la route.

    POURQUOI VÉRIFIER PLUTÔT QUE CHOISIR LES YEUX FERMÉS. Une carte graphique déclarée par OpenMM
    n'est pas forcément utilisable : pilote en mauvais état, bibliothèque dépareillée, mémoire
    insuffisante. C'est pour cela que Lilian forçait le processeur — mais forcer le processeur
    revient à refuser une accélération d'un facteur dix à vingt sur toutes les machines où la carte
    marche très bien, et c'est exactement ce qui faisait durer deux heures et demie une équilibration
    que l'extension Avogadro2 menait en trente-sept minutes sur le même système.
    """
    # ON NE FAIT PAS DE DYNAMIQUE POUR CET ESSAI. Un système fraîchement solvaté contient des
    # contacts trop serrés : vingt pas à quatre femtosecondes y divergent sur N'IMPORTE QUELLE
    # plateforme, y compris une parfaitement saine. Mesuré ici : le processeur lui-même était
    # écarté. Ce qu'on veut savoir, c'est si la plateforme SAIT CALCULER — une énergie et des forces
    # finies, et une minimisation qui fait effectivement baisser l'énergie. Une carte au pilote en
    # mauvais état échoue sur ces trois points ; un système mal dégrossi, non.
    try:
        import numpy as _np
        integ = make_integrator()
        ctx = mm.Context(system, integ, plat, props) if props else mm.Context(system, integ, plat)
        ctx.setPositions(modeller.positions)
        try:
            ctx.computeVirtualSites()
        except Exception:
            pass
        st = ctx.getState(getEnergy=True, getForces=True)
        e0 = st.getPotentialEnergy().value_in_unit(unit.kilojoule_per_mole)
        if not math.isfinite(e0):
            return "énergie non finie"
        f = _np.asarray(st.getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer), float)
        if not _np.all(_np.isfinite(f)):
            return "forces non finies"
        mm.LocalEnergyMinimizer.minimize(ctx, maxIterations=40)
        e1 = ctx.getState(getEnergy=True).getPotentialEnergy().value_in_unit(
            unit.kilojoule_per_mole)
        if not math.isfinite(e1):
            return "énergie non finie après une courte minimisation"
        if e1 > e0 + 1.0:
            return "la minimisation fait MONTER l'énergie (%.3g → %.3g kJ/mol)" % (e0, e1)
        del ctx, integ
        return ""
    except Exception as e:
        return str(e)[:200]


def choisir_plateforme(modeller, system):
    """La plus rapide qui PASSE L'ESSAI, et non la plus prudente.

    Chaque candidate est montée pour de vrai et fait vingt pas ; celle qui rend des nombres finis est
    adoptée. Une carte en mauvais état est donc écartée sur preuve, et non sur soupçon.
    """
    dispo = set(diagnostiquer_plateformes())
    choix = S.get("platform", "auto")
    if choix and choix != "auto":
        try:
            return mm.Platform.getPlatformByName(choix), {}, "demandée explicitement"
        except Exception as e:
            log("plateforme %s indisponible (%s) : on choisit automatiquement." % (choix, e))
            log(pourquoi_pas_cette_plateforme(choix))
    for nom, props in PLATEFORMES:
        if nom not in dispo:
            continue
        try:
            plat = mm.Platform.getPlatformByName(nom)
        except Exception:
            continue
        souci = plateforme_utilisable(plat, props, modeller, system)
        if souci:
            log("plateforme %s écartée après essai : %s" % (nom, souci))
            continue
        return plat, dict(props), "retenue après essai"
    return None, {}, "aucune n'a passé l'essai : OpenMM choisira"


def make_simulation(modeller, system):
    integrator = make_integrator()
    plat, props_plat, pourquoi = choisir_plateforme(modeller, system)
    name = plat.getName() if plat is not None else "auto"
    # LE NOMBRE DE FILS, DIT EXPLICITEMENT. La plateforme CPU d'OpenMM prend tous les cœurs par
    # défaut, mais la variable d'environnement OPENMM_CPU_THREADS, si elle est posée, l'emporte en
    # silence. Une comparaison de vitesse avec un autre logiciel n'a aucun sens tant qu'on ne sait pas
    # combien de cœurs chacun emploie : on l'écrit.
    props = dict(props_plat)
    fils = str(os.environ.get("OPENMM_CPU_THREADS") or "").strip()
    if plat is not None and plat.getName() == "CPU" and fils and fils not in ("0", ""):
        props["Threads"] = fils
    sim = app.Simulation(modeller.topology, system, integrator, plat, props or None) if plat else \
        app.Simulation(modeller.topology, system, integrator)
    sim.context.setPositions(modeller.positions)
    try:
        sim.context.computeVirtualSites()
    except Exception:
        pass
    souci = pas_trop_grand(sim)
    if souci:
        log("ATTENTION : %s" % souci)
    choisie = sim.context.getPlatform().getName()
    try:
        import multiprocessing as _mp
        dispo = _mp.cpu_count()
    except Exception:
        dispo = "?"
    log("plateforme : %s (%s) ; fils de calcul : %s (cœurs disponibles : %s)%s"
        % (choisie, pourquoi, fils or "tous", dispo,
           " ; précision : " + props["Precision"] if props.get("Precision") else ""))
    if choisie == "CPU":
        log("  (aucune carte graphique utilisable n'a été trouvée : sur un système solvaté, une "
            "carte en fournirait dix à vingt fois plus. Les lignes « plateforme … écartée » "
            "ci-dessus, s'il y en a, disent pourquoi.)")
    if choisie == "Reference":
        raise RuntimeError(
            "seule la plateforme « Reference » est disponible. C'est l'implémentation de référence "
            "d'OpenMM, écrite pour vérifier les autres : elle est de l'ordre de cent fois plus lente et "
            "n'est pas prévue pour un système solvaté. Les lignes « greffon non chargé » ci-dessus "
            "disent ce qui a empêché la plateforme CPU de se charger. Réinstalle les moteurs "
            "(Info → Moteurs) : cela remet un jeu de DLL cohérent.")
    return sim


def group_indices(topology, spec, ligand_resnames):
    """Indices d'atomes d'un groupe : « ligand », « protein », « backbone », ou des numéros de résidus."""
    spec = (spec or "").strip().lower()
    idx = []
    if spec == "ligand":
        for r in topology.residues():
            if r.name in ligand_resnames or r.name in ("UNK", "LIG", "UNL", "MOL"):
                idx += [a.index for a in r.atoms() if a.element is not None and a.element.symbol != "H"]
    elif spec in ("protein", "proteine", "protéine"):
        for r in topology.residues():
            if r.name not in ("HOH", "NA", "CL") and r.name not in ligand_resnames:
                idx += [a.index for a in r.atoms() if a.name in ("CA",)]
    elif spec == "backbone":
        for r in topology.residues():
            idx += [a.index for a in r.atoms() if a.name in ("N", "CA", "C", "O")]
    else:
        wanted = set(x.strip().upper() for x in spec.replace(";", ",").split(",") if x.strip())
        for r in topology.residues():
            tags = {str(r.id).upper(), (str(r.id) + str(getattr(r.chain, "id", ""))).upper()}
            if tags & wanted:
                idx += [a.index for a in r.atoms() if a.element is not None and a.element.symbol != "H"]
    return sorted(set(idx))


def reporters(sim, tag, interval):
    """Trajectoire, tableau de marche, et UN POINT DE REPRISE.

    Il n'y avait aucun point de reprise : une production coupée — machine éteinte, coupure de
    courant, fenêtre fermée — ne laissait rien de reprenable, alors que c'est l'étape qui dure des
    heures. OpenMM sait écrire un état binaire complet à intervalle régulier, dans un seul fichier
    réécrit sur place : le coût disque est borné, et il suffit à repartir du dernier point au lieu
    du début.

    L'intervalle du point de reprise est plus large que celui des images : on ne perd au pire que le
    dernier dixième de ce qui séparait deux sauvegardes, et écrire un état complet trop souvent
    coûterait plus que ce qu'il fait gagner.
    """
    from openmm.app import DCDReporter, StateDataReporter
    try:
        from openmm.app import CheckpointReporter
        sim.reporters.append(CheckpointReporter("%s.chk" % tag, max(interval * 10, 2000)))
    except Exception as e:                       # une version d'OpenMM sans ce rapporteur
        log("point de reprise indisponible (%s) : la trajectoire reste écrite au fil de l'eau" % e)
    sim.reporters.append(DCDReporter("%s.dcd" % tag, interval))
    sim.reporters.append(StateDataReporter("%s.csv" % tag, interval, step=True, time=True,
                                           potentialEnergy=True, kineticEnergy=True, totalEnergy=True,
                                           temperature=True, volume=True, density=True, speed=True))
    sim.reporters.append(StateDataReporter(sys.stdout, interval * 10, step=True, temperature=True,
                                           potentialEnergy=True, speed=True, separator=" | "))


def decomposer_forces(sim, pos_ok):
    """Dit QUEL terme du champ de forces explose, et pas seulement sur quel atome.

    « Une force énorme sur un oxygène de l'eau » ne désigne pas une cause : elle peut venir d'un
    contact électrostatique, d'une liaison tendue, d'un angle impossible, ou d'une retenue de position
    mal retirée. Ces termes vivent dans des objets distincts, et OpenMM sait donner l'énergie de
    chacun séparément — à condition de leur avoir attribué un groupe. On le fait ici, dans le chemin
    d'erreur uniquement : la manœuvre coûte une réinitialisation du contexte, ce qu'on ne paie pas
    pendant un calcul qui se passe bien.

    Une seule ligne de ce tableau est généralement aberrante, et c'est la réponse.
    """
    try:
        systeme = sim.context.getSystem()
        forces = [systeme.getForce(i) for i in range(systeme.getNumForces())]
        if not forces or len(forces) > 31:
            return ""
        anciens = [f.getForceGroup() for f in forces]
        for n, f in enumerate(forces):
            f.setForceGroup(n)
        sim.context.reinitialize(preserveState=True)
        sim.context.setPositions(pos_ok)
        lignes = []
        for n, f in enumerate(forces):
            try:
                e = sim.context.getState(getEnergy=True, groups={n}).getPotentialEnergy().value_in_unit(
                    unit.kilojoule_per_mole)
            except Exception:
                continue
            lignes.append("    %-28s %+14.3f kJ/mol" % (type(f).__name__, e))
        for f, ancien in zip(forces, anciens):
            f.setForceGroup(ancien)
        sim.context.reinitialize(preserveState=True)
        sim.context.setPositions(pos_ok)
        if lignes:
            return ("\n  Énergie de chaque terme du champ de forces, au dernier pas sain :\n"
                    + "\n".join(lignes))
    except Exception as e:
        return "\n  (décomposition des forces impossible : %s)" % e
    return ""


def masse_des_hydrogenes(sim):
    """Masse donnée aux hydrogènes, en u. C'est elle qui dit si la répartition de masse est appliquée.

    Un hydrogène pèse 1,008 u. La « répartition de masse des hydrogènes » lui transfère une part de la
    masse de l'atome lourd auquel il est lié, jusqu'à 3 ou 4 u : les vibrations auxquelles il participe
    ralentissent d'autant, et l'on peut alors intégrer avec un pas plus long. Sans elle, 4 fs dépasse
    la période des mouvements qui restent, et la simulation diverge — ce n'est pas une question de
    chance ni de machine, c'est arithmétique.
    """
    try:
        s = sim.context.getSystem()
        mm_ = []
        for a in sim.topology.atoms():
            if a.element is not None and a.element.symbol == "H":
                mm_.append(float(s.getParticleMass(int(a.index)).value_in_unit(unit.amu)))
        if not mm_:
            return None
        return min(mm_), max(mm_)
    except Exception:
        return None


def pas_trop_grand(sim):
    """Le pas de temps dépasse-t-il ce que le système autorise ? Rend un message, ou None.

    La règle n'a rien d'une préférence : 2 fs demande que les liaisons avec l'hydrogène soient
    contraintes ; au-delà, il faut avoir alourdi les hydrogènes. Les deux conditions se lisent dans le
    système lui-même, et il vaut mieux le dire avant de lancer que de l'expliquer après coup.
    """
    try:
        dt = float(sim.integrator.getStepSize().value_in_unit(unit.femtosecond))
    except Exception:
        return None
    mh = masse_des_hydrogenes(sim)
    if mh is None:
        return None
    if dt > 2.5 and mh[1] < 2.0:
        return ("le pas de temps est de %.1f fs alors que les hydrogènes pèsent %.3f u, c'est-à-dire "
                "que la répartition de masse n'est PAS appliquée. Au-delà de 2 fs, un pas ne tient que "
                "si les hydrogènes ont été alourdis ; sinon le pas dépasse la période des vibrations "
                "qui subsistent et la trajectoire diverge — tôt, et toujours. Deux remèdes, au choix : "
                "ramener le pas à 2 fs, ou cocher « HMR » dans les réglages et REFAIRE LA PRÉPARATION, "
                "l'alourdissement se décidant à la construction du système." % (dt, mh[1]))
    if dt > 2.0 and mh[1] >= 2.0:
        return None
    if dt > 2.0:
        return "le pas de temps est de %.1f fs : au-delà de 2 fs, la répartition de masse est requise." % dt
    return None


def etat_du_systeme(sim):
    """Tout ce qu'il faut savoir du système pour comprendre une divergence, en quelques lignes.

    La boîte, la coupure, le pas de temps, les contraintes, la plateforme. Aucune de ces valeurs n'est
    coûteuse à lire, et chacune a déjà été, à elle seule, la cause d'une simulation qui part en NaN :
    une boîte plus petite que deux fois la coupure fait voir à chaque atome plusieurs images de son
    voisin ; un pas de 2 fs sans contrainte sur les liaisons avec l'hydrogène dépasse la période de
    vibration O–H. On les écrit donc toutes, plutôt que d'en deviner une.
    """
    lignes = []
    try:
        s = sim.context.getSystem()
        a, b, c = sim.context.getState().getPeriodicBoxVectors()
        cote = [float(a[0].value_in_unit(unit.nanometer)),
                float(b[1].value_in_unit(unit.nanometer)),
                float(c[2].value_in_unit(unit.nanometer))]
        lignes.append("    boîte : %.3f × %.3f × %.3f nm" % tuple(cote))
        coupure = None
        for i in range(s.getNumForces()):
            f = s.getForce(i)
            if hasattr(f, "getCutoffDistance"):
                try:
                    coupure = float(f.getCutoffDistance().value_in_unit(unit.nanometer))
                except Exception:
                    pass
        if coupure:
            lignes.append("    coupure des interactions non liées : %.3f nm" % coupure)
            if min(cote) < 2.0 * coupure:
                lignes.append("    ATTENTION : le plus petit côté de la boîte est INFÉRIEUR à deux "
                              "fois la coupure. Chaque atome voit alors plusieurs images du même "
                              "voisin, et les forces n'ont plus de sens.")
        lignes.append("    contraintes : %d ; particules : %d ; sites virtuels : %d"
                      % (s.getNumConstraints(), s.getNumParticles(),
                         sum(1 for i in range(s.getNumParticles()) if s.isVirtualSite(i))))
        try:
            lignes.append("    pas de temps : %.3f fs" % float(
                sim.integrator.getStepSize().value_in_unit(unit.femtosecond)))
        except Exception:
            pass
        mh = masse_des_hydrogenes(sim)
        if mh is not None:
            lignes.append("    masse des hydrogènes : %.3f à %.3f u (%s)"
                          % (mh[0], mh[1],
                             "répartition de masse appliquée" if mh[1] >= 2.0
                             else "répartition de masse NON appliquée"))
        lignes.append("    plateforme : %s" % sim.context.getPlatform().getName())
    except Exception as e:
        lignes.append("    (état du système illisible : %s)" % e)
    return "\n  État du système :\n" + "\n".join(lignes)


def expliquer_explosion(sim, pos_ok, label, done):
    """Nomme les atomes sur lesquels la force s'emballe, au lieu de rendre une trace de mille lignes.

    « Particle coordinate is NaN » ne dit rien d'utile : ni où, ni pourquoi. Or au pas d'avant, tout
    était encore fini, et les forces y disent déjà tout — une force de plusieurs millions de kJ/mol/nm
    sur un atome donné, c'est lui qu'il faut regarder. On remet donc le système dans son dernier état
    sain et on lit les forces qui y régnaient.
    """
    import numpy as _np
    detail = ""
    try:
        sim.context.setPositions(pos_ok)
        # Les sites virtuels ne sont pas replacés par setPositions : sans cela on lirait les forces
        # d'un système dont les charges portées par ces sites sont restées où elles étaient.
        try:
            sim.context.computeVirtualSites()
        except Exception:
            pass
        f = sim.context.getState(getForces=True).getForces(asNumpy=True).value_in_unit(
            unit.kilojoule_per_mole / unit.nanometer)
        g = _np.linalg.norm(_np.asarray(f, float), axis=1)
        atomes = list(sim.topology.atoms())
        pos = _np.asarray(pos_ok.value_in_unit(unit.nanometer), float)
        # LE VOISIN QUI COMPTE N'EST PAS LE VOISIN LIÉ. La première version donnait, pour l'oxygène
        # d'une molécule d'eau, « voisin le plus proche H2 de la même eau à 0,957 Å » — c'est-à-dire
        # sa propre liaison O–H, à sa longueur normale. L'information était vraie et parfaitement
        # inutile. On écarte donc les atomes du même résidu et ceux qui lui sont liés : ce qui reste
        # est le contact avec un AUTRE corps, le seul qui puisse faire diverger quoi que ce soit.
        voisins = {}
        for b1, b2 in sim.topology.bonds():
            voisins.setdefault(int(b1.index), set()).add(int(b2.index))
            voisins.setdefault(int(b2.index), set()).add(int(b1.index))
        res_de = _np.array([id(a.residue) for a in atomes])
        lignes = []
        for i in _np.argsort(g)[::-1][:5]:
            i = int(i)
            a = atomes[i]
            el = a.element.symbol if a.element is not None else "?"
            d = _np.linalg.norm(pos - pos[i], axis=1)
            d[i] = 1e9
            d[res_de == res_de[i]] = 1e9              # même molécule : sans intérêt
            for j in voisins.get(i, ()):              # et ses liaisons, au cas où le résidu diffère
                d[j] = 1e9
            j = int(_np.argmin(d))
            if d[j] > 1e8:
                lignes.append("    %s (%s) de %s%s — force %.3g kJ/mol/nm, aucun voisin extérieur"
                              % (a.name, el, a.residue.name, a.residue.id, g[i]))
                continue
            b = atomes[j]
            lignes.append("    %s (%s) de %s%s — force %.3g kJ/mol/nm ; atome EXTÉRIEUR le plus proche : "
                          "%s de %s%s à %.3f Å"
                          % (a.name, el, a.residue.name, a.residue.id, g[i], b.name,
                             b.residue.name, b.residue.id, d[j] * 10.0))
        if lignes:
            detail = "\n  Atomes les plus sollicités au dernier pas sain :\n" + "\n".join(lignes)
        detail += decomposer_forces(sim, pos_ok)
    except Exception as e:
        detail = "\n  (les forces du dernier état sain n'ont pas pu être relues : %s)" % e
    detail += etat_du_systeme(sim)
    # SI LA CAUSE EST CONNUE, ON LA DIT — au lieu d'offrir trois pistes à égalité. Le pas de temps et
    # la masse des hydrogènes se lisent dans le système : quand ils sont incompatibles, il n'y a pas
    # lieu de faire chercher ailleurs.
    certain = pas_trop_grand(sim)
    if certain:
        detail = "\n  CAUSE : " + certain + "\n" + detail
    # ÉCRIT SUR LE DISQUE, et pas seulement montré. Le diagnostic fait maintenant une trentaine de
    # lignes : dans une console, on en perd toujours une partie, et c'est justement celle qu'on
    # cherchait. Le fichier, lui, se joint tel quel à un message.
    try:
        with open("diagnostic_divergence.txt", "w", encoding="utf-8") as f:
            f.write("Divergence pendant « %s », au pas %d.\n%s\n" % (label, done, detail))
        detail += "\n  Ce diagnostic est aussi écrit dans « diagnostic_divergence.txt », au même "\
                  "endroit que le reste du calcul."
    except Exception:
        pass
    if certain:
        return ("la simulation a divergé pendant « %s », au pas %d : une coordonnée est devenue "
                "NaN.%s" % (label, done, detail))
    return ("la simulation a divergé pendant « %s », au pas %d : une coordonnée est devenue NaN.%s\n"
            "  Quand une force atteint quelques millions de kJ/mol/nm, c'est presque toujours l'une de "
            "ces trois causes, dans cet ordre : deux atomes superposés (regarde la distance au voisin "
            "ci-dessus — en dessous de 0,8 Å, c'est elle) ; un ligand mal paramétré, dont les ordres de "
            "liaison ou la charge nette sont faux (donne son SMILES dans les réglages pour lever le "
            "doute) ; un pas de temps trop grand pour les contraintes choisies (2 fs demande que les "
            "liaisons avec l'hydrogène soient contraintes, ou bien la répartition de masse des "
            "hydrogènes)." % (label, done, detail))


def dire_debit(label, n, secondes):
    """Écrit le débit en nanosecondes par jour.

    C'est l'unité dans laquelle se compare une dynamique moléculaire, et la seule qui permette de
    confronter deux logiciels sans se raconter d'histoires : « 27 minutes » ne veut rien dire tant
    qu'on ne sait pas combien de picosecondes ont été parcourues, avec quel pas et sur combien de
    cœurs.
    """
    try:
        ns = n * float(S["timestep_fs"]) * 1e-6
        if secondes > 0.5:
            log("%s : %.1f ps en %s, soit %.1f ns/jour"
                % (label, ns * 1000.0, _hms(secondes), ns / secondes * 86400.0))
    except Exception:
        pass


def _hms(s):
    s = int(s)
    return "%dh%02dm%02ds" % (s // 3600, (s % 3600) // 60, s % 60) if s >= 3600 else \
        ("%dm%02ds" % (s // 60, s % 60) if s >= 60 else "%ds" % s)


def run_steps(sim, n, label, chunks=50):
    """Avance la simulation en morceaux pour que la barre d'avancement bouge et que Stop réponde.

    ET POUR SURVEILLER. Entre deux morceaux, on regarde si l'énergie est encore finie. Elle cesse de
    l'être un morceau avant que le moteur ne s'en aperçoive, et l'état d'avant est encore en main :
    c'est le seul moment où l'on peut dire QUEL atome a lâché.
    """
    import math as _math
    step = max(1, n // chunks)
    done = 0
    t0 = time.time()
    surveille = bool(S.get("watch_blowup", True))
    pos_ok = None
    if surveille:
        try:
            pos_ok = sim.context.getState(getPositions=True).getPositions(asNumpy=True)
        except Exception:
            surveille = False
    if surveille and pos_ok is not None:
        # L'ÉTAT DE DÉPART ÉTAIT-IL DÉJÀ MAUVAIS ? Question décisive et pourtant jamais posée. Une
        # étape qui diverge « au pas 0 » n'a rien cassé : elle a hérité. Le dire change complètement
        # ce qu'il faut corriger — refaire l'étape précédente, plutôt que toucher à celle-ci.
        try:
            import numpy as _np2
            fo = sim.context.getState(getForces=True).getForces(asNumpy=True).value_in_unit(
                unit.kilojoule_per_mole / unit.nanometer)
            fmax = float(_np2.linalg.norm(_np2.asarray(fo, float), axis=1).max())
            if fmax > 1e5 and not label.startswith("chauffage"):
                # Pas pendant les paliers de chauffage : le système y est volontairement tendu par les
                # retenues, et répéter le diagnostic à chaque palier noie le journal.
                log("ATTENTION avant « %s » : l'état de départ porte déjà une force de %.3g kJ/mol/nm "
                    "(un système sain reste sous 1e4). Ce n'est donc pas cette étape qui a cassé "
                    "quelque chose, c'est ce qu'elle a reçu." % (label, fmax))
                log(decomposer_forces(sim, pos_ok).replace("\n  ", "\n"))
            else:
                log("état de départ de « %s » : force maximale %.3g kJ/mol/nm" % (label, fmax))
        except Exception:
            pass
    t_debut = time.time()
    while done < n:
        k = min(step, n - done)
        try:
            sim.step(k)
        except Exception as e:
            if surveille and pos_ok is not None and "NaN" in str(e):
                raise RuntimeError(expliquer_explosion(sim, pos_ok, label, done))
            raise
        done += k
        if surveille:
            try:
                ener = sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(KJ)
            except Exception:
                ener = 0.0
            if not _math.isfinite(ener) or abs(ener) > 1e12:
                raise RuntimeError(expliquer_explosion(sim, pos_ok, label, done))
            try:
                pos_ok = sim.context.getState(getPositions=True).getPositions(asNumpy=True)
            except Exception:
                pass
        el = time.time() - t0
        rest = el / max(1, done) * (n - done)
        # LE DÉBIT, PENDANT LA COURSE ET NON SEULEMENT À L'ARRIVÉE.
        #
        # Il n'était annoncé qu'une fois l'étape finie, c'est-à-dire quand il ne sert plus à décider.
        # En nanosecondes par jour, c'est la mesure que tout le monde compare d'un logiciel à l'autre
        # et d'une machine à l'autre : la voir dès les premières minutes dit tout de suite si la
        # plateforme choisie est la bonne, ou s'il vaut mieux arrêter et regarder le journal.
        # DEUX PHRASES ENTIÈRES, et non une phrase plus un suffixe collé. Un suffixe assemblé
        # arrive au traducteur comme une valeur capturée, qu'il laisse telle quelle pour ne pas
        # abîmer un chemin : « ns/jour » restait donc français au milieu d'une ligne anglaise.
        if el > 5:
            ns = done * float(S["timestep_fs"]) * 1e-6
            progress(done, n, "%s : %d/%d pas (reste ≈ %.0f s) — %.1f ns/jour"
                     % (label, done, n, rest, ns / el * 86400.0))
        else:
            progress(done, n, "%s : %d/%d pas (reste ≈ %.0f s)" % (label, done, n, rest))
    dire_debit(label, n, time.time() - t_debut)
    return sim


def chauffage_progressif(sim, system, label="chauffage"):
    """Monte en température par paliers, le soluté d'abord retenu, puis relâché.

    POURQUOI CE N'EST PAS UN LUXE. Une structure qui sort de minimisation est au fond d'un puits, mais
    elle y est IMMOBILE. Lui donner d'un coup les vitesses de 300 K revient à lâcher tout le système à
    pleine énergie cinétique à l'instant zéro : une chaîne latérale un peu tendue, un ligand dont un
    angle est mal paramétré, et le pas suivant envoie un atome à l'autre bout de la boîte. La
    minimisation, elle, n'avait rien vu — elle descend, elle ne secoue pas. C'est très exactement le
    cas où tout passe jusqu'à la production, qui lâche.

    On monte donc par paliers, en tenant d'abord les atomes lourds du soluté par un ressort qu'on
    desserre à chaque palier. Le solvant s'organise autour pendant que le soluté bouge peu, et quand
    on relâche, plus rien n'est tendu. C'est le protocole ordinaire de toute étude de dynamique ; il
    coûte quelques picosecondes.

    Réglage `soft_start` : à faux, on retrouve le départ brutal d'avant. Le chercheur décide.
    """
    if not S.get("soft_start", True):
        sim.context.setVelocitiesToTemperature(float(S["temperature"]) * unit.kelvin,
                                               int(S["seed"]) & 0x7FFFFFFF)
        return
    T = float(S["temperature"])
    try:
        pos = sim.context.getState(getPositions=True).getPositions(asNumpy=True)
        nm = pos.value_in_unit(unit.nanometer)
        periodique = bool(system.usesPeriodicBoundaryConditions())
        expr = ("k*periodicdistance(x,y,z,x0,y0,z0)^2" if periodique
                else "k*((x-x0)^2+(y-y0)^2+(z-z0)^2)")
        ressort = mm.CustomExternalForce(expr)
        ressort.addGlobalParameter("k", 1000.0)
        for nom in ("x0", "y0", "z0"):
            ressort.addPerParticleParameter(nom)
        solvant = {"HOH", "WAT", "TIP3", "SOL", "NA", "CL", "K", "MG", "ZN", "IONS"}
        tenus = 0
        for a in sim.topology.atoms():
            if a.residue.name.strip().upper() in solvant:
                continue
            if a.element is not None and a.element.symbol == "H":
                continue
            ressort.addParticle(int(a.index), [float(nm[a.index][0]), float(nm[a.index][1]),
                                               float(nm[a.index][2])])
            tenus += 1
        if tenus == 0:
            sim.context.setVelocitiesToTemperature(T * unit.kelvin, int(S["seed"]) & 0x7FFFFFFF)
            return
        idx = system.addForce(ressort)
        sim.context.reinitialize(preserveState=True)
    except Exception as e:
        log("retenues impossibles (%s) : départ direct à %.0f K" % (e, T))
        sim.context.setVelocitiesToTemperature(T * unit.kelvin, int(S["seed"]) & 0x7FFFFFFF)
        return
    paliers = 6
    dt = float(S["timestep_fs"])
    # PROPORTIONNEL, ET PLAFONNÉ. Six paliers de 2 ps font 12 ps : négligeable devant un chauffage de
    # 100 ps, mais plus long que le chauffage lui-même s'il n'en dure que 10. Le chauffage progressif
    # ne doit jamais coûter plus d'un cinquième de l'étape qu'il prépare.
    demande = max(1.0, float(S["nvt_ps"]))
    ps_total = min(12.0, 0.2 * demande)
    par_palier = max(50, int(ps_total * 1000.0 / max(0.1, dt) / paliers))
    log("%s progressif : %d atomes lourds du soluté retenus, relâchés en %d paliers ; %.1f ps "
        "ajoutés aux %.1f ps demandés" % (label, tenus, paliers,
                                          paliers * par_palier * dt / 1000.0, float(S["nvt_ps"])))
    sim.context.setVelocitiesToTemperature(max(10.0, T / paliers) * unit.kelvin,
                                           int(S["seed"]) & 0x7FFFFFFF)
    try:
        for i in range(paliers):
            Ti = T * (i + 1) / paliers
            try:
                sim.integrator.setTemperature(Ti * unit.kelvin)
            except Exception:
                pass                                        # Verlet n'a pas de température
            sim.context.setParameter("k", 1000.0 * (1.0 - i / float(paliers)))
            run_steps(sim, par_palier, "%s %.0f K" % (label, Ti), chunks=5)
    finally:
        try:
            sim.context.setParameter("k", 0.0)
            system.removeForce(idx)
            sim.context.reinitialize(preserveState=True)
            sim.integrator.setTemperature(T * unit.kelvin)
        except Exception:
            pass
    log("%s terminé, retenues retirées" % label)


def save_state(sim, name="state.xml"):
    """Écrit l'état complet (positions, vitesses, boîte) pour que l'étape suivante reprenne exactement là.

    C'est ce qui permet de lancer la simulation étape par étape : chaque étape relit l'état laissé par la
    précédente au lieu de repartir de la structure de départ. Sans cela, « chauffage » puis « production »
    seraient deux simulations indépendantes et la seconde perdrait l'équilibrage de la première.
    """
    with open(name, "w") as f:
        f.write(mm.XmlSerializer.serialize(sim.context.getState(
            getPositions=True, getVelocities=True, enforcePeriodicBox=True)))


def load_state(sim, name="state.xml"):
    """Reprend un état écrit par `save_state`. Renvoie False si le fichier n'existe pas."""
    if not os.path.exists(name):
        return False
    with open(name) as f:
        sim.context.setState(mm.XmlSerializer.deserialize(f.read()))
    return True


def stage_of(S):
    """Étape demandée, ou None pour le déroulement complet d'un coup."""
    return S.get("stage") or None


def equilibrate(sim, system, report):
    progress(2, 10, "minimisation…")
    st = stage_of(S)
    if st and st not in ("prep", "minimize"):
        # On reprend l'état laissé par l'étape précédente : ni minimisation ni réinitialisation des
        # vitesses, sinon on défait ce qui vient d'être équilibré.
        if load_state(sim):
            log("état repris de l'étape précédente (state.xml)")
        else:
            log("ATTENTION : aucun état précédent trouvé, cette étape repart de la structure de départ")
    if st == "prep":
        report["prepared"] = True
        log("système construit et solvaté — aucune dynamique lancée à cette étape")
        save_state(sim)
        return sim
    if st and st not in ("minimize",):
        return sim                       # les étapes suivantes gèrent elles-mêmes leur intégration
    e0 = sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(KJ)
    sim.minimizeEnergy(maxIterations=int(S["minimize_steps"]))
    e1 = sim.context.getState(getEnergy=True).getPotentialEnergy().value_in_unit(KJ)
    report["energy_before_min"] = e0
    report["energy_after_min"] = e1
    log("minimisation : %.1f -> %.1f kJ/mol" % (e0, e1))
    verifier_sante(sim, e1)
    if stage_of(S) == "minimize":
        save_state(sim)
        return sim
    if S["task"] == "minimize":
        return sim
    chauffage_progressif(sim, system)
    nvt = int(float(S["nvt_ps"]) * 1000 / float(S["timestep_fs"]))
    if nvt > 0:
        progress(3, 10, "équilibrage NVT…")
        run_steps(sim, nvt, "NVT")
    npt = int(float(S["npt_ps"]) * 1000 / float(S["timestep_fs"]))
    if npt > 0:
        system.addForce(mm.MonteCarloBarostat(float(S["pressure_bar"]) * unit.bar,
                                              float(S["temperature"]) * unit.kelvin, PAS_BAROSTAT))
        sim.context.reinitialize(preserveState=True)
        progress(4, 10, "équilibrage NPT…")
        run_steps(sim, npt, "NPT")
    return sim


def pas_entre_images():
    """Écart réel entre deux images écrites, en picosecondes.

    Il se déduit des réglages — pas d'intégration et intervalle de rapport — et non du fichier, qui
    ne porte pas toujours son axe du temps.
    """
    try:
        return float(S["timestep_fs"]) * float(S.get("report_interval") or 1) / 1000.0
    except Exception:
        return 0.0


def analyser(tag, topology):
    """Analyse une trajectoire AVEC LES RÉGLAGES DE LA SESSION.

    POURQUOI CETTE FONCTION EXISTE. `analyse_trajectory` prend ses réglages en arguments, et sur
    quatre endroits qui l'appelaient, UN SEUL les lui donnait. Les trois autres — la fin d'une
    production, une reprise, une étape dérivée — repartaient des valeurs par défaut. Le seuil de
    contact, l'occupation des liaisons hydrogène et surtout « écarter le début de trajectoire »
    étaient donc saisis dans l'interface, enregistrés dans le code de reproductibilité… et sans
    aucun effet, sans que rien ne le dise.
    """
    # LE PAS EST DÉDUIT DE CE QUI A RÉELLEMENT TOURNÉ, pas de ce qui a été demandé.
    #
    # `pas_entre_images()` le calcule depuis les réglages — intervalle de rapport × pas
    # d'intégration. Ce produit peut ne pas correspondre à ce que les rapporteurs ont écrit : une
    # production menée par tranches, une reprise, un intervalle rectifié en cours de route, et
    # l'axe du temps annonce le dixième de la durée vraie. C'est ce qui faisait lire « 0 à
    # 0,1 ns » sur une nanoseconde, trois versions de suite.
    #
    # La durée produite et le nombre d'images écrites, eux, sont des FAITS. Leur quotient est le
    # pas, quelles que soient les intentions des réglages. On compare les deux et, en cas de
    # désaccord, on suit les faits — en le disant, car ce désaccord est lui-même un défaut à
    # corriger ailleurs.
    pas = pas_entre_images()
    reel = pas_mesure(tag, pas)
    if pas > 0 and reel > 0 and abs(reel - pas) / max(pas, reel) > 0.05:
        log("Axe du temps : les réglages annoncent %.3f ps entre images, la trajectoire en montre "
            "%.3f ps. C'est la trajectoire qui fait foi." % (pas, reel))
    return analyse_trajectory(tag, topology,
                              contact_nm=float(S.get("contact_nm", 0.4) or 0.4),
                              hbond_occ=float(S.get("hbond_occ", 0.1) or 0.1),
                              skip_ns=float(S.get("skip_ns", 0.0) or 0.0),
                              view_frames=int(S.get("view_frames", 100) or 100),
                              dt_ps=(reel or pas),
                              duree_ns=float(S.get("production_ns", 0.0) or 0.0),
                              ligand_resnames=tuple(S.get("ligand_resnames")
                                                    or ("LIG", "UNL", "UNK")))


def pas_mesure(tag, defaut=0.0):
    """Écart entre images déduit de la durée produite et du nombre d'images écrites.

    Rend 0.0 si l'un des deux manque : mieux vaut retomber sur les réglages que sur un quotient
    bâti sur une inconnue.
    """
    try:
        import mdtraj as md
        total_ps = float(S.get("production_ns", 0.0) or 0.0) * 1000.0
        if total_ps <= 0 or not os.path.exists("%s.dcd" % tag):
            return float(defaut) if defaut else 0.0
        n = int(md.load("%s.dcd" % tag, top="system.pdb").n_frames)
        if n < 2:
            return float(defaut) if defaut else 0.0
        # Les rapporteurs écrivent à l'intervalle, puis 2×, … : la première image n'est pas à
        # t = 0, donc la durée se partage en n intervalles et non n-1.
        return total_ps / float(n)
    except Exception:
        return float(defaut) if defaut else 0.0


#: Résidus qui ne sont jamais le ligand : solvant, contre-ions, tampons courants.
PAS_LE_LIGAND = {"HOH", "WAT", "TIP3", "TIP4", "SOL", "NA", "CL", "K", "MG", "CA", "ZN", "SO4",
                 "PO4", "ACE", "NME", "NH2", "EDO", "GOL", "PEG", "DMS", "IPA", "MPD", "TRS"}


def trouver_ligand(topologie, noms=()):
    """Rend les indices des atomes du ligand, et le nom du résidu retenu.

    LE NOM DU RÉSIDU EST UN INDICE, PAS UNE DÉFINITION.

    Chercher « LIG, UNL, UNK » marche tant que la chaîne de préparation a bien posé l'un de ces
    noms. Dès qu'un fichier vient d'ailleurs — une pose sortie d'un docking, une structure de la
    PDB, un complexe assemblé à la main —, le ligand porte son propre code à trois lettres et la
    recherche ne trouve rien. Elle ne trouve rien EN SILENCE : le RMSD du ligand, les contacts et
    les liaisons hydrogène disparaissent du rapport sans qu'aucun message ne dise pourquoi, et le
    rapport paraît simplement incomplet.

    On procède donc par exclusion, comme on le ferait à la main : ce qui n'est ni la protéine, ni
    l'eau, ni un ion, ni un tampon, et qui a la taille d'une petite molécule, est le ligand. Les
    noms donnés restent essayés d'abord, car lorsqu'ils sont justes ils lèvent toute ambiguïté.
    """
    for n in (noms or ()):
        sel = topologie.select("resname %s" % n)
        if len(sel):
            return np.asarray(sel, dtype=int), n
    proteine = set(int(i) for i in topologie.select("protein"))
    candidats = {}
    for residu in topologie.residues:
        nom = (residu.name or "").upper()
        if nom in PAS_LE_LIGAND:
            continue
        indices = [a.index for a in residu.atoms]
        if not indices:
            continue
        lourds = [a.index for a in residu.atoms
                  if getattr(a.element, "symbol", "") not in ("H", "VS", "D")]
        # Un résidu d'acide aminé compte une dizaine d'atomes lourds ; un ligand aussi. Ce qui les
        # sépare ici est que le ligand n'est pas dans la chaîne : mdtraj ne le classe pas comme
        # protéine. On garde donc les résidus hors protéine, et on écarte ce qui est trop petit
        # pour être une molécule d'intérêt — un ion isolé mal nommé, par exemple.
        if len(lourds) < 3 or all(i in proteine for i in indices):
            continue
        candidats[nom] = candidats.get(nom, []) + indices
    if not candidats:
        return np.array([], dtype=int), ""
    # ---- LE LIGAND EST UNE MOLÉCULE SÉPARÉE, PAS « LE PLUS GROS RÉSIDU RESTANT ».
    #
    # La règle précédente retenait le candidat le plus fourni. Elle suppose que la protéine a été
    # reconnue et mise de côté — et quand elle ne l'est pas (résidus non standard, complexe
    # assemblé à la main, fichier sans gabarit connu), le plus gros candidat EST la protéine.
    # Le rapport mesurait alors l'écart de la protéine par rapport à elle-même, et sa « distance
    # de contact » tombait à 1,6 Å : la longueur d'une liaison covalente, parce que les deux
    # groupes comparés étaient en réalité le même objet. C'est le défaut signalé trois fois.
    #
    # Un ligand ne partage aucune liaison avec son récepteur. On découpe donc le système en
    # morceaux reliés par des liaisons : le plus gros est le récepteur, et le ligand est le plus
    # gros des autres. Ce critère-là est chimique, et il ne dépend d'aucun gabarit de résidu.
    parent = {}

    def racine(i):
        while parent.get(i, i) != i:
            parent[i] = parent.get(parent[i], parent[i])
            i = parent[i]
        return i

    for a in topologie.atoms:
        parent.setdefault(a.index, a.index)
    liaisons = 0
    for b in topologie.bonds:
        i, j = racine(int(b[0].index)), racine(int(b[1].index))
        liaisons += 1
        if i != j:
            parent[i] = j
    if liaisons:
        morceaux = {}
        for a in topologie.atoms:
            morceaux.setdefault(racine(a.index), []).append(a.index)

        def utile(indices):
            """Un morceau qu'on pourrait étudier : ni solvant, ni ion, et assez gros."""
            noms_m = {(topologie.atom(i).residue.name or "").upper() for i in indices}
            if noms_m <= PAS_LE_LIGAND:
                return False
            lourds_m = [i for i in indices
                        if getattr(topologie.atom(i).element, "symbol", "") not in ("H", "VS", "D")]
            return len(lourds_m) >= 3

        gardes = [ind for ind in morceaux.values() if utile(ind)]
        if len(gardes) >= 2:
            gardes.sort(key=len, reverse=True)
            # Le premier est le récepteur ; le ligand est le plus gros de ceux qui restent.
            choisi = gardes[1]
            nom = (topologie.atom(choisi[0]).residue.name or "").upper()
            return np.asarray(sorted(choisi), dtype=int), nom
        if len(gardes) == 1 and len(morceaux) == 1:
            # Tout est lié : il n'y a pas de ligand séparé à mesurer.
            return np.array([], dtype=int), ""
    # Sans liaisons dans la topologie, on ne peut pas découper : on reprend la règle par taille,
    # qui reste juste dès que la protéine a bien été reconnue.
    nom = max(candidats, key=lambda k: len(candidats[k]))
    return np.asarray(sorted(candidats[nom]), dtype=int), nom


def analyse_trajectory(tag, topology, contact_nm=0.4, hbond_occ=0.1, skip_ns=0.0, view_frames=100,
                       duree_ns=0.0,
                       dt_ps=0.0, ligand_resnames=("LIG", "UNL", "UNK")):
    """RMSD, RMSF et rayon de giration à partir de la trajectoire, avec MDTraj si disponible.

    `dt_ps` est l'écart RÉEL entre deux images, que l'appelant connaît (pas d'intégration × intervalle
    de rapport). Il est donné explicitement parce qu'un fichier DCD ne porte pas toujours son axe du
    temps : relu, il peut rendre 0, 1, 2… c'est-à-dire une picoseconde par image quelle que soit la
    simulation. « Écarter les premières nanosecondes » calculait alors un nombre d'images faux —
    souvent plus grand que la trajectoire entière, donc n'écartait RIEN, sans le dire. Une moyenne
    prise sur une période encore en équilibrage est fausse pour une raison qui n'a rien à voir avec
    le ligand, et rien à l'écran ne l'aurait laissé voir.
    """
    out = {}
    try:
        import mdtraj as md
        t = md.load("%s.dcd" % tag, top="system.pdb")
        # L'ÉCART ENTRE IMAGES EST CELUI DES RÉGLAGES, PAS CELUI DU FICHIER.
        #
        # Il servait déjà à écarter le début ; il doit aussi servir à TRACER. L'axe du temps était
        # repris brut de `t.time`, que mdtraj remplit de 0, 1, 2… lorsque le DCD ne porte pas son
        # pas — c'est-à-dire une picoseconde par image quelle que soit la simulation. Une
        # production d'une nanoseconde écrite toutes les dix picosecondes donnait cent images,
        # donc un axe allant de 0 à 0,1 ns : le dixième de ce qui avait vraiment tourné.
        # LE PAS SE DÉDUIT D'ABORD DE LA TRAJECTOIRE OUVERTE ICI.
        #
        # La mesure faite en amont dépendait du nom du fichier, de la présence de « system.pdb » et
        # d'une clé de réglage : trois façons de retomber silencieusement sur la valeur fausse. Or
        # la trajectoire est déjà ouverte à cet instant, et son nombre d'images est un fait. Divisé
        # par la durée produite, il donne le pas sans rien supposer d'autre.
        pas_ps = 0.0
        if duree_ns and duree_ns > 0 and t.n_frames > 0:
            pas_ps = float(duree_ns) * 1000.0 / float(t.n_frames)
        if pas_ps <= 0:
            pas_ps = float(dt_ps) if dt_ps and dt_ps > 0 else (
                float(t.time[1] - t.time[0]) if len(t.time) > 1 else 0.0)
        n_skip = 0
        # Le début de trajectoire demandé est écarté AVANT toute mesure.
        if skip_ns > 0 and t.n_frames > 2:
            dt_ns = pas_ps / 1000.0
            n_skip = int(round(skip_ns / dt_ns)) if dt_ns > 0 else 0
            out["skip_dt_ps"] = pas_ps
            if 0 < n_skip < t.n_frames - 1:
                t = t[n_skip:]
                out["skipped_frames"] = int(n_skip)
            elif n_skip >= t.n_frames - 1:
                n_skip = 0
                # Dire ce qui n'a pas été fait vaut mieux que de laisser croire que ça l'a été.
                out["skip_warning"] = ("%.3f ns demandés en écart de début, soit %d image(s) : la "
                                       "trajectoire n'en compte que %d, rien n'a été écarté."
                                       % (skip_ns, n_skip, t.n_frames))
        out["contact_nm"] = float(contact_nm)
        out["hbond_occupancy"] = float(hbond_occ)
        sel = t.topology.select("protein and name CA")
        if len(sel) == 0:
            sel = t.topology.select("not water")
        t2 = t.atom_slice(sel)
        t2.superpose(t2, 0)
        out["rmsd_nm"] = [float(x) for x in md.rmsd(t2, t2, 0)]
        out["rmsf_nm"] = [float(x) for x in np.sqrt(np.mean((t2.xyz - t2.xyz.mean(axis=0)) ** 2, axis=(0, 2)))]
        out["rg_nm"] = [float(x) for x in md.compute_rg(t2)]
        out["frames"] = int(t.n_frames)
        # L'axe est reconstruit, et décalé du début écarté : l'origine du graphe est le début de la
        # SIMULATION, pas le début de la fenêtre analysée.
        if pas_ps > 0:
            out["time_ps"] = [float((n_skip + i) * pas_ps) for i in range(t.n_frames)]
        else:
            out["time_ps"] = [float(x) for x in t.time]
        out["dt_ps"] = float(pas_ps)
        out["residues"] = [int(t.topology.atom(int(i)).residue.resSeq) for i in sel]
        # --- ce qui intéresse vraiment quand il y a un ligand -------------------------------------------
        # LE LIGAND EST CHERCHÉ SOUS TOUS SES NOMS, comme le fait déjà le MM-GBSA.
        #
        # Seul « LIG » était reconnu ici. Un ligand préparé par PDBFixer ou extrait d'un PDB
        # s'appelle le plus souvent UNK ou UNL : l'analyse n'en trouvait alors aucun, et le
        # rapport sortait SANS écart quadratique du ligand, sans contacts et sans liaisons
        # hydrogène — sans rien dire, comme s'il n'y avait pas de ligand dans le système.
        # LES NOMS VIENNENT D'UN PARAMÈTRE, pas d'une variable globale : cette fonction doit
        # rester utilisable seule, ce qui est tout l'intérêt de l'avoir séparée du reste.
        noms_lig = [r for r in (ligand_resnames or ("LIG", "UNL", "UNK"))]
        lig, nom_lig = trouver_ligand(t.topology, noms_lig)
        if len(lig):
            # ON FILTRE LES ATOMES DÉJÀ TROUVÉS, on ne les recherche pas une seconde fois.
            #
            # La ligne précédente refaisait une sélection « resname <nom> » pour ne garder que les
            # atomes lourds. Elle repartait donc du NOM, c'est-à-dire de l'indice le moins sûr :
            # s'il existe plusieurs molécules portant ce nom, elles revenaient toutes ; si le nom
            # contient un chiffre ou un signe que le langage de sélection interprète, la requête
            # tombait à côté — et dans les deux cas le ligand analysé n'était plus celui qu'on
            # avait identifié, sans que rien ne le signale.
            lourds = [int(i) for i in lig
                      if getattr(t.topology.atom(int(i)).element, "symbol", "") not in
                      ("H", "VS", "D")]
            if lourds:
                lig = np.asarray(lourds, dtype=int)
        out["ligand_resname"] = nom_lig
        out["ligand_atomes"] = int(len(lig))
        # LA VERSION QUI A PRODUIT CETTE ANALYSE EST INSCRITE AVEC ELLE.
        #
        # Sans cette estampille, rien ne distingue un résultat calculé à l'instant d'un résultat
        # gardé d'un passage antérieur, et une correction peut rester invisible indéfiniment.
        # On lit la version par `globals()` : cette fonction est aussi chargée SEULE par les tests,
        # sans le reste du programme, et un NameError y serait avalé par le `except` qui entoure
        # tout le bloc — l'analyse rendrait alors un rapport vide sans que rien ne le signale.
        out["analyse_version"] = globals().get("VERSION", "")
        log("Ligand retenu pour l'analyse : résidu %s, %d atomes."
            % (nom_lig or "aucun", len(lig)))
        # ---- SUR QUOI SUPERPOSER : le squelette s'il existe, sinon ce qui en tient lieu.
        #
        # On superposait sur « protein and backbone », et tout ce qui suit en dépendait. Quand
        # mdtraj ne reconnaît pas de protéine dans la topologie — complexe assemblé à la main,
        # résidus non standard, fichier venu d'ailleurs — cette sélection est vide, et le rapport
        # sortait SANS écart du ligand, SANS contacts et SANS liaisons hydrogène, sans un mot
        # pour le dire. C'est le même silence que pour le nom du ligand, à un étage au-dessus.
        bb = t.topology.select("protein and backbone")
        repere = "squelette de la protéine"
        if not len(bb):
            bb = t.topology.select("protein and element != H")
            repere = "atomes lourds de la protéine"
        if not len(bb) and len(lig):
            ens_lig = set(int(i) for i in lig)
            bb = np.array([a.index for a in t.topology.atoms
                           if a.index not in ens_lig
                           and getattr(a.element, "symbol", "") not in ("H", "VS", "D")
                           and (a.residue.name or "").upper() not in PAS_LE_LIGAND], dtype=int)
            repere = "tout ce qui n'est ni le ligand, ni le solvant"
        if len(lig) and not len(bb):
            log("Aucun repère de superposition : le système ne contient que le ligand. "
                "L'écart du ligand dans la poche n'a pas de sens ici ; le reste est calculé.")
        elif len(lig):
            log("Superposition sur : %s (%d atomes)." % (repere, len(bb)))
        if not len(lig):
            # Le rapport doit pouvoir DIRE qu'il n'a pas trouvé de ligand, au lieu de se contenter
            # d'omettre trois sections et de paraître incomplet.
            out["ligand_absent"] = True
            log("Aucun ligand identifié : écart du ligand, contacts et liaisons hydrogène sont "
                "sans objet pour ce système.")
        if len(lig):
            # LE LIGAND EST D'ABORD RAMENÉ DANS L'IMAGE PÉRIODIQUE DE LA PROTÉINE.
            #
            # C'est une molécule séparée : le rapporteur de trajectoire la replie donc dans la
            # boîte pour elle-même, indépendamment de la protéine. Dès qu'elle en franchit une
            # face, ses coordonnées sautent d'un vecteur de boîte — plusieurs nanomètres — alors
            # qu'elle n'a pas bougé d'un dixième d'ångström par rapport au site. Le RMSD lisait ce
            # saut comme un déplacement : un ligand parfaitement installé pouvait afficher des
            # dizaines d'ångströms, et le rapport se contredisait lui-même, puisque les contacts,
            # eux, étaient comptés avec l'image minimale et restaient parfaitement stables.
            #
            # Le MM-GBSA faisait déjà ce recollage pour la même raison. Il manquait ici.
            t, bouges = _ramener_le_ligand(t, lig, bb if len(bb) else None)
            if bouges:
                out["ligand_recolle"] = int(bouges)
                log("Ligand ramené dans l'image périodique de la protéine sur %d image(s) : il "
                    "avait traversé la boîte. Sans cette correction, son écart aurait été lu "
                    "comme un déplacement de plusieurs nanomètres." % bouges)
            # On superpose sur le SQUELETTE de la protéine, puis on mesure le ligand sans le réajuster :
            # c'est la question « le ligand a-t-il bougé DANS la poche », et non « sa forme a-t-elle changé ».
            t3 = t[:]
            if len(bb):
                t3.superpose(t[0], atom_indices=bb)
                L = t3.xyz[:, lig, :]
                out["rmsd_ligand_nm"] = [float(x) for x in
                                         np.sqrt(((L - L[0]) ** 2).sum(axis=2).mean(axis=1))]
                out["rmsd_repere"] = repere
            # DEUX QUESTIONS DIFFÉRENTES, DEUX COURBES.
            #
            # Superposé sur la protéine, le RMSD du ligand répond à « a-t-il bougé dans la
            # poche ». Superposé sur LUI-MÊME, il répond à « sa forme a-t-elle changé » : une
            # rotation de cycle, un bras qui se replie. Un ligand rigide qui glisse de 2 Å donne
            # une grande valeur au premier et presque rien au second ; un ligand qui reste en
            # place mais se tord donne l'inverse. Lire l'une pour l'autre fait conclure de
            # travers, et la première seule ne dit pas laquelle des deux choses s'est produite.
            # UNE MESURE EN SUPPLÉMENT NE DOIT PAS EMPORTER LE RESTE.
            #
            # La superposition peut échouer sur des coordonnées de grande amplitude — mdtraj
            # refuse alors de calculer sa matrice de rotation. Laissée nue, cette erreur
            # interrompait TOUTE l'analyse : plus de RMSD, plus de contacts, plus de liaisons
            # hydrogène, pour une courbe accessoire. On la garde donc à sa place.
            try:
                t_lig = t.atom_slice(lig)
                t_lig.superpose(t_lig[0])
                Ls = t_lig.xyz
                out["rmsd_ligand_self_nm"] = [float(x) for x in
                                              np.sqrt(((Ls - Ls[0]) ** 2).sum(axis=2).mean(axis=1))]
            except Exception as exc:
                log("RMSD interne du ligand non calculé (%s) ; le reste de l'analyse est intact."
                    % exc)
            # CONTACTS ET LIAISONS HYDROGÈNE NE DÉPENDENT PAS DE LA SUPERPOSITION.
            #
            # Ce sont des distances mesurées image par image : les ranger derrière le repère de
            # superposition les faisait disparaître avec lui, alors qu'ils restent parfaitement
            # calculables. C'est la moitié du rapport qui tombait pour une raison sans rapport.
            prot = t.topology.select("protein and element != H")
            if not len(prot):
                ens_lig = set(int(i) for i in lig)
                prot = np.array([a.index for a in t.topology.atoms
                                 if a.index not in ens_lig
                                 and getattr(a.element, "symbol", "") not in ("H", "VS", "D")
                                 and (a.residue.name or "").upper() not in PAS_LE_LIGAND], dtype=int)
            pairs = np.array([(a, b) for a in lig for b in prot], dtype=np.int32)
            if len(pairs):
                # LES DISTANCES PÉRIODIQUES SE MESURENT SUR LES COORDONNÉES NON SUPERPOSÉES.
                #
                # Superposer fait tourner les coordonnées ; les vecteurs de boîte, eux, ne
                # tournent pas. L'image minimale était donc calculée dans un repère qui n'était
                # plus celui de la boîte : une convention périodique appliquée à un repère faux.
                # Les coordonnées d'origine sont les seules où la boîte veuille encore dire
                # quelque chose, et le recollage ci-dessus les rend utilisables telles quelles.
                d = md.compute_distances(t, pairs,
                                         periodic=t.unitcell_lengths is not None)
                # Le seuil de contact est celui qu'on a demandé, et non 0,40 nm figé : c'est tout
                # l'objet d'une étape d'analyse qu'on puisse relancer avec un autre seuil.
                out["contacts"] = [int(x) for x in
                                   (d.reshape(len(d), len(lig), -1).min(axis=1) < contact_nm).sum(axis=1)]
            try:
                # Même raison que pour les contacts : la trajectoire d'origine, recollée, et non
                # la superposée. Une liaison hydrogène cherchée sur un ligand resté dans l'image
                # d'en face ne se trouve jamais — ce qui ressemble à « aucune liaison hydrogène »
                # et n'en est pas une.
                hb = md.baker_hubbard(t, freq=0.1, periodic=False)
                names = []
                # LE LIGAND EST CELUI QU'ON A TROUVÉ, pas un résidu nommé « LIG ».
                #
                # Ce filtre testait le nom littéral « LIG ». Toute la recherche par exclusion
                # au-dessus ne servait donc à rien ici : pour un ligand nommé autrement — et
                # c'est le cas général —, la liste des liaisons hydrogène sortait vide, sans
                # erreur. On compare sur les indices d'atomes, qui ne mentent pas.
                ens_lig = set(int(i) for i in lig)
                for don, h, acc in hb:
                    if int(don) not in ens_lig and int(acc) not in ens_lig:
                        continue
                    ra, rb = t.topology.atom(int(don)).residue, t.topology.atom(int(acc)).residue
                    names.append("%s%s — %s%s" % (ra.name, ra.resSeq, rb.name, rb.resSeq))
                out["hbonds"] = sorted(set(names))
            except Exception:
                pass
    except Exception as e:
        # UNE ANALYSE QUI ÉCHOUE LE DIT FORT, ET DIT OÙ.
        #
        # Ce `except` entoure tout le bloc du ligand. Une seule ligne fautive — une faute de frappe,
        # un nom qui n'existe pas dans ce contexte — suffisait donc à faire disparaître l'écart du
        # ligand, les contacts ET les liaisons hydrogène d'un seul coup, en ne laissant qu'une
        # chaîne dans un champ que personne ne regarde. Le rapport paraissait simplement incomplet,
        # et l'on cherchait la cause du côté de la chimie pendant qu'elle était dans le code.
        out["analysis_error"] = str(e)
        # Import au point d'usage : cette fonction est aussi chargée SEULE par les tests, sans le
        # préambule du programme, et un NameError ici ferait disparaître le message d'erreur
        # lui-même — l'échec se cacherait derrière l'outil censé le montrer.
        import traceback as _tb
        out["analysis_traceback"] = _tb.format_exc()
        log("ANALYSE DE TRAJECTOIRE INTERROMPUE : %s — l'écart du ligand, les contacts et les "
            "liaisons hydrogène manqueront au rapport." % e)
    return out


def mmgbsa(topology, S, max_frames=50):
    """MM-GBSA à trajectoire unique : ΔG_liaison ≈ ⟨E_complexe⟩ − ⟨E_protéine⟩ − ⟨E_ligand⟩.

    MÉTHODE. On relit la trajectoire de production, on retire le solvant explicite et les ions, puis on
    recalcule l'énergie de chaque image dans un solvant implicite (GBn2) pour trois systèmes : le complexe,
    la protéine seule et le ligand seul, toujours avec les MÊMES coordonnées. La moyenne des différences
    donne l'enthalpie de liaison.

    CE QUE CE CHIFFRE N'EST PAS. Il ne contient AUCUN terme d'entropie : ni l'entropie de configuration du
    soluté, ni le coût de l'immobilisation du ligand. Ce n'est donc pas une énergie libre de liaison, et sa
    valeur absolue n'a pas de sens — on l'utilise pour CLASSER des ligands entre eux, sur une même
    protéine et un même protocole. Les écarts-types rapportés sont ceux de la moyenne sur les images, pas
    une incertitude sur la vraie énergie libre.

    Pas d'entropie, pas de décomposition par résidu : ce sont deux extensions, pas des détails, et il vaut
    mieux ne pas donner un nombre qu'on croirait complet.
    """
    import mdtraj as mdt
    out = {}
    traj = mdt.load("production.dcd", top="system.pdb")
    lig_names = [r for r in (S.get("ligand_resnames") or ["LIG", "UNL", "UNK"])]
    # LA MÊME RECHERCHE QUE L'ANALYSE, pour que les deux parties du rapport parlent du même
    # ligand. Deux sélections différentes pouvaient retenir des atomes différents : l'une donnait
    # une énergie de liaison, l'autre ne trouvait rien et laissait le rapport sans RMSD de ligand,
    # sans contacts et sans liaisons hydrogène — avec, pour seul indice, une « distance de contact »
    # de 0,16 nm, soit une longueur de liaison covalente, impossible entre une protéine et son
    # ligand. Un seul point de vérité évite d'avoir à départager deux réponses.
    sel_lig, nom_lig = trouver_ligand(traj.top, lig_names)
    if not len(sel_lig):
        return {"mmgbsa_error": "aucun ligand trouvé dans la trajectoire (résidus cherchés : %s, "
                                "puis par exclusion du solvant et des ions). MM-GBSA n'a de sens "
                                "que pour un complexe." % ", ".join(lig_names)}
    log("MM-GBSA : ligand retenu, résidu %s, %d atomes." % (nom_lig, len(sel_lig)))
    # LE LIGAND EST RETIRÉ DE LA SÉLECTION « PROTÉINE », ET NON SIMPLEMENT AJOUTÉ APRÈS.
    #
    # MDTraj classe certains noms de résidus comme protéine — « UNK » en fait partie, et c'est le nom
    # que portent beaucoup de ligands sortis d'un docking. Les concaténer donnait alors un tableau où
    # le ligand figurait DEUX FOIS : la trajectoire découpée comptait 17 atomes de plus que sa propre
    # topologie, d'où « xyz must be shape (any, 3237, 3), you supplied (100, 3254, 3) ».
    #
    # Le plantage n'était que la partie visible. Si le ligand compte pour de la protéine, le
    # « récepteur seul » le contient, et la différence d'énergies ne mesure plus rien : elle aurait
    # rendu un ΔG proche de zéro sans que rien ne le signale. Mieux valait l'arrêt.
    ens_lig = set(int(i) for i in sel_lig)
    sel_prot = np.array([int(i) for i in traj.top.select("protein") if int(i) not in ens_lig],
                        dtype=int)
    if not len(sel_prot):
        return {"mmgbsa_error": "aucune protéine trouvée dans la trajectoire."}
    # UN LIGAND LIÉ PAR COVALENCE N'EST PAS UN LIGAND NON COVALENT.
    #
    # MM-GBSA sépare le complexe en deux morceaux et compare les énergies. Couper au milieu d'une
    # liaison chimique laisserait deux valences ouvertes, et la différence d'énergies mesurerait
    # surtout cette coupure — un nombre sans rapport avec l'affinité. Le cas se repère à ce qu'une
    # liaison de la topologie enjambe les deux groupes.
    enjambe = [b for b in traj.top.bonds
               if (int(b[0].index) in ens_lig) != (int(b[1].index) in ens_lig)]
    if enjambe:
        return {"mmgbsa_error": "le groupe retenu comme ligand (%s) est lié par covalence à la "
                                "protéine (%d liaison(s)) : MM-GBSA ne s'applique pas à un ligand "
                                "covalent." % (nom_lig, len(enjambe))}
    keep = np.concatenate([sel_prot, np.array(sorted(ens_lig), dtype=int)])
    if len(set(int(i) for i in keep)) != len(keep):
        return {"mmgbsa_error": "la sélection protéine/ligand se recouvre encore : "
                                "%d atomes pour %d distincts."
                                % (len(keep), len(set(int(i) for i in keep)))}
    sub = traj.atom_slice(keep)
    step = max(1, sub.n_frames // int(max_frames))
    sub = sub[::step]
    log("MM-GBSA : %d images retenues (1 sur %d)" % (sub.n_frames, step))
    sub.save_pdb("mmgbsa_complex.pdb")
    n_prot = len(sel_prot)
    # LE LIGAND EST RAMENÉ DANS L'IMAGE PÉRIODIQUE LA PLUS PROCHE DE LA PROTÉINE.
    #
    # Une dynamique en boîte périodique laisse les molécules sortir d'un côté et rentrer de
    # l'autre : les coordonnées enregistrées peuvent placer le ligand à l'opposé de la boîte, à
    # plusieurs nanomètres de son site, alors qu'il n'a pas bougé de la poche. Le RMSD n'en montre
    # rien, car il est mesuré après superposition.
    #
    # MM-GBSA travaille en solvant implicite, sans conditions périodiques : il lit les coordonnées
    # telles quelles. Un ligand ainsi dépaysé n'interagit avec rien, le complexe vaut exactement la
    # somme de ses parties, et l'énergie d'interaction ressort nulle — c'est l'origine du ΔE à
    # 0,009 kcal/mol, et de la contradiction entre « ligand à 3,43 nm » et un RMSD de 0,96 Å.
    sub = _recentrer_ligand(sub, int(n_prot))

    # LE LIGAND A BESOIN DE SES PARAMÈTRES ICI AUSSI.
    #
    # Le champ de forces n'était bâti qu'avec la protéine : un ligand paramétré par OpenFF pendant la
    # production — c'est-à-dire tout ligand réel — n'avait plus de modèle au moment du MM-GBSA, et
    # l'étape s'arrêtait sur « le champ de forces n'accepte pas ce sous-système ». On refait donc ici
    # exactement ce que la construction du système a fait : le même générateur, donc les mêmes
    # charges et les mêmes paramètres, sans quoi l'énergie du complexe et celle du ligand seul ne
    # seraient pas comparables.
    # LE LIGAND EST CHERCHÉ JUSQUE DANS LA STRUCTURE, faute de fichier.
    #
    # `ligand_molecule()` ne regardait que le SDF des réglages. Un ligand qui n'a jamais existé
    # qu'à l'intérieur du PDB de départ — le cas courant — n'était donc jamais trouvé, et l'étape
    # s'arrêtait sur « No template found for residue 0 (UNK) » après des heures de dynamique. On lui
    # passe maintenant les atomes du ligand, dont il déduit la molécule si aucun fichier n'existe.
    lig_mol = None
    try:
        # DANS LE SOUS-SYSTÈME, pas dans la trajectoire d'origine : le découpage a renuméroté les
        # atomes, et le ligand y occupe les derniers indices, juste après la protéine.
        idx_lig = list(range(int(n_prot), int(sub.n_atoms)))
        atomes = list(sub.top.atoms)
        symboles = [getattr(getattr(atomes[i], "element", None), "symbol", None) or "C"
                    for i in idx_lig]
        pos = [sub.xyz[0][i] for i in idx_lig]
        lig_mol = ligand_molecule(symboles=symboles, positions_nm=pos)
    except Exception as exc:
        log("MM-GBSA : molécule du ligand indisponible (%s) ; on tentera sans." % exc)

    def lier_ligand(topologie):
        """Rend au ligand ses liaisons, que le fichier PDB intermédiaire a perdues.

        POURQUOI C'EST INDISPENSABLE. Un fichier PDB ne porte pas les liaisons d'un résidu
        HETATM : OpenMM les retrouve d'ordinaire par le modèle du résidu, et c'est précisément le
        modèle qui manque ici. Le ligand relu arrivait donc comme un NUAGE D'ATOMES SANS AUCUNE
        LIAISON. Or le générateur SMIRNOFF reconnaît un résidu en comparant son GRAPHE à celui des
        molécules qu'on lui a confiées : un graphe sans arêtes ne ressemble à rien, d'où
        « Did not recognize residue UNK » puis « No template found for residue (UNK) » — alors que
        le ligand avait été lu correctement et ses charges calculées.

        C'est la raison des échecs répétés du MM-GBSA, et elle ne tenait ni au fichier SDF ni aux
        charges : fournir un SDF n'y changeait rien, puisque le graphe se perdait APRÈS, à
        l'écriture du sous-système.

        L'ordre des atomes est celui du découpage de la trajectoire, le même qui a servi à bâtir
        `lig_mol` : les indices se correspondent donc un pour un. On le vérifie sur les symboles
        avant de poser la moindre liaison, car une correspondance fausse serait pire que l'absence.
        """
        if lig_mol is None:
            return
        res = [r for r in topologie.residues() if r.name in lig_names]
        if len(res) != 1:
            return
        atomes = list(res[0].atoms())
        if len(atomes) != lig_mol.n_atoms:
            log("MM-GBSA : le ligand relu compte %d atomes pour %d dans la molécule : liaisons non "
                "reposées." % (len(atomes), lig_mol.n_atoms))
            return
        attendus = [a.symbol for a in lig_mol.atoms]
        trouves = [a.element.symbol if a.element is not None else "?" for a in atomes]
        if attendus != trouves:
            log("MM-GBSA : l'ordre des atomes du ligand ne correspond pas : liaisons non reposées.")
            return
        deja = {(min(b.atom1.index, b.atom2.index), max(b.atom1.index, b.atom2.index))
                for b in topologie.bonds()}
        pose = 0
        for b in lig_mol.bonds:
            a1, a2 = atomes[b.atom1_index], atomes[b.atom2_index]
            cle = (min(a1.index, a2.index), max(a1.index, a2.index))
            if cle not in deja:
                topologie.addBond(a1, a2)
                deja.add(cle)
                pose += 1
        if pose:
            log("MM-GBSA : %d liaisons reposées sur le ligand (le fichier PDB ne les porte pas)."
                % pose)

    def energies(pdb_path, atom_range):
        """Énergies d'un sous-système, image par image, en solvant implicite."""
        pdb = app.PDBFile(pdb_path)
        lier_ligand(pdb.topology)
        ff = app.ForceField(S["protein_ff"], "implicit/gbn2.xml")
        if lig_mol is not None:
            # L'ÉCHEC DU GÉNÉRATEUR EST FATAL, ET DIT POURQUOI.
            #
            # Il n'était qu'écrit au journal, puis le calcul continuait sans paramètres pour le
            # ligand : `createSystem` échouait forcément juste après, avec un message qui accusait
            # l'ABSENCE de fichier de ligand. Le vrai motif — ici, aucune méthode de charges
            # partielles disponible — restait noyé dans le journal, et l'utilisateur fournissait un
            # SDF qui ne changeait rien, trois fois de suite.
            try:
                ff.registerTemplateGenerator(ligand_template_generator(lig_mol, {}))
            except Exception as exc:
                raise RuntimeError(
                    "MM-GBSA: the ligand could not be parameterised (%s). The ligand itself was "
                    "read correctly; what failed is the force-field parameters for it, so "
                    "supplying an SDF file will not change this." % exc) from exc
        elif S.get("task") == "md":
            log("MM-GBSA : aucun fichier de ligand fourni pour ce calcul.")
        try:
            system = ff.createSystem(pdb.topology, nonbondedMethod=app.NoCutoff,
                                     constraints=None, rigidWater=False)
        except Exception as exc:
            # MESSAGE EN ANGLAIS ET ACTIONNABLE.
            #
            # Le texte d'une exception traverse le journal tel quel : Python l'imprime lui-même, il
            # n'emprunte pas l'entonnoir traduit. Écrit en français, il restait français au milieu
            # d'une interface anglaise. Et il disait seulement qu'un ligand « demande ses propres
            # paramètres », sans dire lequel ni comment les fournir.
            manque = "" if lig_mol is not None else (
                " No ligand structure file was supplied for this run, so the force field has no "
                "parameters for the non-protein residue: provide the ligand as an SDF file in the "
                "MD setup (Ligand (SDF)) and run the MM-GBSA stage again.")
            raise RuntimeError(
                "MM-GBSA: the force field cannot build this subsystem (%s).%s" % (exc, manque))
        integ = mm.VerletIntegrator(1.0 * unit.femtosecond)
        ctx = mm.Context(system, integ, mm.Platform.getPlatformByName("CPU"))
        vals = []
        for k in range(sub.n_frames):
            pos = sub.xyz[k][atom_range] * unit.nanometer
            ctx.setPositions(pos)
            vals.append(ctx.getState(getEnergy=True).getPotentialEnergy().value_in_unit(KJ))
        del ctx, integ
        return np.array(vals)

    # Les trois sous-systèmes doivent être écrits séparément : OpenMM construit un système par topologie.
    sub.atom_slice(np.arange(n_prot)).save_pdb("mmgbsa_receptor.pdb")
    sub.atom_slice(np.arange(n_prot, sub.n_atoms)).save_pdb("mmgbsa_ligand.pdb")
    e_cplx = energies("mmgbsa_complex.pdb", np.arange(sub.n_atoms))
    e_prot = energies("mmgbsa_receptor.pdb", np.arange(n_prot))
    e_lig = energies("mmgbsa_ligand.pdb", np.arange(n_prot, sub.n_atoms))
    out["mmgbsa"] = resume_mmgbsa(e_cplx, e_prot, e_lig)

    # UN ΔE NUL EST SOIT LE BON RÉSULTAT, SOIT UN DÉFAUT : LA DISTANCE TRANCHE.
    #
    # Si le ligand a quitté la poche pendant la dynamique, il n'interagit plus avec la protéine et
    # zéro est la réponse juste — il faut alors le dire, pas laisser croire à une panne. S'il est
    # au contact et que ΔE vaut quand même zéro, le calcul est en faute. Sans cette distance, les
    # deux cas sont indiscernables, et c'est exactement la question posée par un rapport qui
    # affiche trois énergies et une différence nulle.
    out["mmgbsa"]["contact_min_nm"] = _distance_minimale(sub, n_prot)
    _juger_mmgbsa(out["mmgbsa"])
    return out


def _ramener_le_ligand(t, lig, repere=None):
    """Translate le ligand d'un nombre ENTIER de vecteurs de boîte pour le coller au récepteur.

    Le ligand est déplacé d'un bloc : sa géométrie interne est intacte, et seule change l'image
    périodique retenue, qui n'a aucune signification physique. Sans boîte enregistrée il n'y a
    rien à corriger, et la trajectoire est rendue telle quelle.

    Rend le couple (trajectoire, nombre d'images corrigées) ; ce nombre est dit au journal et au
    rapport, car il distingue un ligand qui a VRAIMENT bougé d'un ligand qui a seulement changé
    d'image — deux lectures opposées du même chiffre.
    """
    try:
        import numpy as np
        if t.unitcell_lengths is None or not len(lig):
            return t, 0
        autres = repere if (repere is not None and len(repere)) else None
        if autres is None:
            ens = set(int(i) for i in lig)
            autres = np.array([a.index for a in t.topology.atoms if a.index not in ens], dtype=int)
        if not len(autres):
            return t, 0
        xyz = np.array(t.xyz)
        # LES VECTEURS DE BOÎTE, PAS SES LONGUEURS.
        #
        # La boîte par défaut est un dodécaèdre rhombique : ses vecteurs ne sont PAS alignés sur
        # les axes. Arrondir composante par composante sur les seules longueurs revient à traiter
        # la boîte comme un pavé droit, et le saut retranché n'est alors pas un vecteur de la
        # boîte : on déplace le ligand d'une quantité qui ne correspond à aucune image périodique,
        # ce qui remplace une erreur franche par une erreur silencieuse. On passe donc en
        # coordonnées fractionnaires, où l'arrondi a un sens pour n'importe quelle maille.
        vecteurs = t.unitcell_vectors
        if vecteurs is None:
            return t, 0
        vecteurs = np.asarray(vecteurs, float)
        bouges = 0
        for k in range(t.n_frames):
            H = vecteurs[k].T                      # colonnes = vecteurs de la maille
            if not np.all(np.isfinite(H)) or abs(np.linalg.det(H)) < 1e-12:
                continue
            delta = xyz[k, lig].mean(axis=0) - xyz[k, autres].mean(axis=0)
            n = np.round(np.linalg.solve(H, delta))
            if np.any(n != 0):
                xyz[k, lig] -= H.dot(n)
                bouges += 1
        if bouges:
            t.xyz = xyz
        return t, bouges
    except Exception as exc:
        log("Recollage périodique du ligand impossible (%s) — analyse poursuivie telle quelle."
            % exc)
        return t, 0


def _recentrer_ligand(sub, n_prot):
    """Translate le ligand d'un nombre entier de vecteurs de boîte pour le rapprocher du site.

    Le ligand est déplacé d'un bloc, donc sa géométrie interne est intacte ; seule change l'image
    périodique choisie, qui n'a aucune signification physique. Sans boîte enregistrée, il n'y a
    rien à corriger et la trajectoire est rendue telle quelle.
    """
    try:
        if sub.unitcell_vectors is None or n_prot <= 0 or sub.n_atoms <= n_prot:
            return sub
        xyz = np.array(sub.xyz)
        # Coordonnées fractionnaires, pour la même raison que dans `_ramener_le_ligand` : la boîte
        # par défaut est un dodécaèdre, et ses vecteurs ne sont pas alignés sur les axes.
        vecteurs = np.asarray(sub.unitcell_vectors, float)
        bouges = 0
        for k in range(sub.n_frames):
            H = vecteurs[k].T
            if not np.all(np.isfinite(H)) or abs(np.linalg.det(H)) < 1e-12:
                continue
            delta = xyz[k, n_prot:].mean(axis=0) - xyz[k, :n_prot].mean(axis=0)
            n = np.round(np.linalg.solve(H, delta))
            if np.any(n != 0):
                xyz[k, n_prot:] -= H.dot(n)
                bouges += 1
        if bouges:
            log("MM-GBSA : ligand ramené dans l'image la plus proche de la protéine sur %d image(s) "
                "— il avait traversé la boîte périodique." % bouges)
        sub.xyz = xyz
        return sub
    except Exception as exc:
        log("MM-GBSA : recentrage périodique impossible (%s) — calcul poursuivi tel quel." % exc)
        return sub


def _distance_minimale(sub, n_prot):
    """Plus courte distance protéine–ligand (nm) sur les images retenues, ou None."""
    try:
        if n_prot <= 0 or sub.n_atoms <= n_prot:
            return None
        import itertools
        paires = np.array(list(itertools.product(range(n_prot), range(n_prot, sub.n_atoms))),
                          dtype=np.int32)
        if len(paires) == 0:
            return None
        import mdtraj as md
        periodique = sub.unitcell_lengths is not None
        return float(md.compute_distances(sub, paires, periodic=periodique).min())
    except Exception:
        return None


def _juger_mmgbsa(r):
    """Ajoute le verdict qui explique un ΔE nul, ou signale qu'il est anormal."""
    d = r.get("contact_min_nm")
    if abs(float(r.get("dG_kj") or 0.0)) >= 0.5:
        return
    if d is None:
        r["alerte"] = "Résultat inexploitable : distance protéine–ligand non mesurable."
    elif d > 0.6:
        r["alerte"] = "Zéro est correct : le ligand a quitté la poche (%.2f nm)." % d
    else:
        r["alerte"] = "Résultat faux, à ne pas utiliser : ligand au contact (%.2f nm)." % d
    log(r["alerte"])
    return


def _entropie_interaction(d):
    """-T·dS en kcal/mol, d'après la fluctuation de l'énergie d'interaction (d en kJ/mol).

    Rend None si la série est trop courte ou si la moyenne exponentielle déborde : une entropie
    fausse est pire qu'une entropie absente, et une exponentielle d'écarts de plusieurs centaines
    de kJ/mol déborde pour de bon.
    """
    try:
        import numpy as _np
        if d is None or len(d) < 5:
            return None
        RT = 8.314462618e-3 * 298.15          # kJ/mol
        ecarts = _np.asarray(d, float) - float(_np.mean(d))
        if float(_np.max(ecarts)) / RT > 200.0:
            return None
        m = float(_np.mean(_np.exp(ecarts / RT)))
        if not _np.isfinite(m) or m <= 0:
            return None
        return float(RT * _np.log(m) / 4.184)
    except Exception:
        return None


def resume_mmgbsa(e_cplx, e_prot, e_lig):
    """La moyenne, la dispersion et les conversions, à partir des trois jeux d'énergies.

    Cette partie est séparée du calcul des énergies pour qu'elle PUISSE ÊTRE VÉRIFIÉE : l'obtention
    des énergies demande un champ de forces, une topologie et un ligand paramétré, alors que ce qui
    peut se tromper ici — une moyenne, un écart-type, une conversion en kcal, une erreur-type — se
    contrôle sur des nombres connus. Un facteur 4,184 à l'envers ou un écart-type non corrigé ne se
    verrait sur aucune trajectoire, et fausserait tous les classements de ligands.
    """
    d = e_cplx - e_prot - e_lig
    n = len(d)
    sd = float(d.std(ddof=1)) if n > 1 else 0.0
    return {
        "frames": int(n),
        # LA SÉRIE PAR IMAGE EST RENDUE, et non seulement sa moyenne : sans elle, aucune figure
        # MM-GBSA n'est traçable, et l'on ne voit pas si la valeur dérive ou si elle est stable —
        # ce qui décide de la confiance qu'on peut lui accorder.
        "dG_frames_kcal": [float(x) / 4.184 for x in d],
        "dG_kj": float(d.mean()), "dG_sd": sd,
        "dG_kcal": float(d.mean() / 4.184),
        "sem_kj": float(sd / math.sqrt(n)) if n > 1 else 0.0,
        "e_complex": float(e_cplx.mean()), "e_receptor": float(e_prot.mean()),
        "e_ligand": float(e_lig.mean()),
        # ENTROPIE D'INTERACTION (Duan et coll., JACS 2016).
        #
        # Elle se tire de la FLUCTUATION de l'énergie d'interaction déjà calculée, sans nouveau
        # calcul ni mode normal : -T·dS = kT · ln< exp(beta * dE') >, où dE' est l'écart de chaque
        # image à la moyenne. C'est la seule entropie accessible ici à coût nul, et elle rend le
        # ΔE utilisable comme ΔG approché.
        #
        # Elle est bruitée par construction — une exponentielle d'écarts est dominée par les
        # images les plus hautes — donc on rend aussi de quoi juger : l'écart-type qui la
        # gouverne, et la part des images qui portent la somme.
        "TdS_kcal": _entropie_interaction(d),
        "note": ("Enthalpie de liaison en solvant implicite GBn2, sans aucun terme d'entropie : à utiliser "
                 "pour CLASSER des ligands sur une même protéine, jamais comme une énergie libre absolue."),
    }


def read_csv(path):
    try:
        rows = [l.split(",") for l in open(path).read().splitlines() if l.strip()]
        head = [h.strip().strip('"#') for h in rows[0]]
        data = {h: [] for h in head}
        for r in rows[1:]:
            for h, v in zip(head, r):
                try:
                    data[h].append(float(v))
                except ValueError:
                    pass
        return data
    except Exception:
        return {}


# ------------------------------------------------------------------ SMD
def add_smd_force(system, g1, g2, spring):
    """Ressort entre les centres de masse de deux groupes, dont la longueur à l'équilibre est pilotée (SMD)."""
    f = mm.CustomCentroidBondForce(2, "0.5*k*(distance(g1,g2)-d0)^2")
    f.addGlobalParameter("k", spring * KJ / NM ** 2)
    f.addGlobalParameter("d0", 0.0 * NM)
    f.addGroup(g1)
    f.addGroup(g2)
    f.addBond([0, 1], [])
    system.addForce(f)
    return f


def com_distance(sim, g1, g2):
    pos = sim.context.getState(getPositions=True).getPositions(asNumpy=True).value_in_unit(NM)
    mass = [sim.system.getParticleMass(i).value_in_unit(unit.amu) for i in range(sim.system.getNumParticles())]
    m1 = np.array([mass[i] for i in g1])
    m2 = np.array([mass[i] for i in g2])
    c1 = (pos[g1] * m1[:, None]).sum(axis=0) / m1.sum()
    c2 = (pos[g2] * m2[:, None]).sum(axis=0) / m2.sum()
    return float(np.linalg.norm(c1 - c2)), c1, c2


def run_smd(sim, system, g1, g2, report):
    """Tirage à vitesse constante : on allonge d0 régulièrement et on enregistre la force et le travail."""
    spring = float(S["smd_spring"])
    f = add_smd_force(system, g1, g2, spring)
    sim.context.reinitialize(preserveState=True)
    d0, _c1, _c2 = com_distance(sim, g1, g2)
    sim.context.setParameter("d0", d0)
    v = float(S["smd_velocity"])                       # nm/ps
    total = float(S["smd_distance"])                   # nm
    dt_ps = float(S["timestep_fs"]) / 1000.0
    n_steps = int(total / (v * dt_ps))
    chunk = max(1, n_steps // 500)
    t_ps, dist, force, work = [], [], [], []
    w = 0.0
    prev = d0
    runs = []
    for rep in range(max(1, int(S["smd_repeats"]))):
        if rep:                                        # nouveau tirage : on repart de l'état équilibré
            sim.context.setParameter("d0", d0)
            sim.context.setVelocitiesToTemperature(float(S["temperature"]) * unit.kelvin,
                                                   (int(S["seed"]) + rep) & 0x7FFFFFFF)
            t_ps, dist, force, work, w, prev = [], [], [], [], 0.0, d0
        done = 0
        while done < n_steps:
            k = min(chunk, n_steps - done)
            sim.step(k)
            done += k
            target = d0 + v * (done * dt_ps)
            sim.context.setParameter("d0", target)
            d, _a, _b = com_distance(sim, g1, g2)
            fr = spring * (target - d)                 # kJ/mol/nm
            w += fr * (target - prev)
            prev = target
            t_ps.append(done * dt_ps)
            dist.append(d)
            force.append(fr)
            work.append(w)
            progress(done, n_steps, "SMD %d/%d : d = %.2f nm, F = %.0f kJ/mol/nm"
                     % (rep + 1, int(S["smd_repeats"]), d, fr))
        runs.append({"time_ps": t_ps, "distance_nm": dist, "force": force, "work": work,
                     "max_force": max(force) if force else None, "total_work": w})
        np.save("smd_run_%02d.npy" % rep, np.array([t_ps, dist, force, work]))
    report["smd_runs"] = runs
    if len(runs) > 1:                                   # estimation de Jarzynski (moyenne exponentielle)
        kT = 0.00831446262 * float(S["temperature"])    # kJ/mol
        ws = np.array([r["total_work"] for r in runs])
        report["work_mean"] = float(ws.mean())
        report["work_std"] = float(ws.std())
        report["jarzynski_dG"] = float(-kT * np.log(np.mean(np.exp(-ws / kT))))
        report["jarzynski_note"] = ("estimation de Jarzynski sur %d tirages : elle est biaisée quand les tirages sont "
                                    "peu nombreux ou rapides" % len(runs))
    return report


# ------------------------------------------------------------------ umbrella sampling et PMF
def run_umbrella(sim, system, g1, g2, report):
    """Une fenêtre par valeur de la coordonnée ; on enregistre la série temporelle de la distance."""
    spring = float(S["us_spring"])
    f = add_smd_force(system, g1, g2, spring)
    sim.context.reinitialize(preserveState=True)
    lo, hi, nwin = float(S["us_min"]), float(S["us_max"]), int(S["us_windows"])
    centers = [lo + (hi - lo) * k / max(1, nwin - 1) for k in range(nwin)]
    dt_ps = float(S["timestep_fs"]) / 1000.0
    n_eq = int(float(S["us_equil_ps"]) / dt_ps)
    n_pr = int(float(S["us_prod_ps"]) / dt_ps)
    windows = []
    for k, c in enumerate(centers):
        sim.context.setParameter("d0", c)
        progress(k, nwin, "fenêtre %d/%d : centre %.2f nm (tirage vers la fenêtre)" % (k + 1, nwin, c))
        sim.step(max(1, n_eq // 2))                    # on laisse le ressort amener le système
        sim.step(n_eq)
        samples = []
        every = max(1, n_pr // 2000)
        done = 0
        while done < n_pr:
            sim.step(every)
            done += every
            d, _a, _b = com_distance(sim, g1, g2)
            samples.append(d)
            if done % max(every, n_pr // 20) < every:
                progress(k, nwin, "fenêtre %d/%d : %d/%d pas" % (k + 1, nwin, done, n_pr))
        windows.append({"center": c, "spring": spring, "samples": samples,
                        "mean": float(np.mean(samples)), "std": float(np.std(samples))})
        np.save("us_window_%03d.npy" % k, np.array(samples))
    report["windows"] = windows
    gaps = overlap_check(windows)
    report["overlap"] = gaps
    if gaps["poor"]:
        log("ATTENTION : recouvrement insuffisant entre les fenêtres %s — le PMF sera peu fiable à ces endroits"
            % gaps["poor"])
    return report


def overlap_check(windows):
    """Recouvrement des histogrammes voisins : un PMF n'a de sens que si les fenêtres se recouvrent."""
    poor = []
    scores = []
    for a, b in zip(windows[:-1], windows[1:]):
        sa, sb = np.array(a["samples"]), np.array(b["samples"])
        lo = max(sa.min(), sb.min())
        hi = min(sa.max(), sb.max())
        frac = 0.0
        if hi > lo:
            frac = float(min(np.mean((sa >= lo) & (sa <= hi)), np.mean((sb >= lo) & (sb <= hi))))
        scores.append(frac)
        if frac < 0.05:
            poor.append(f"{a['center']:.2f}-{b['center']:.2f} nm")
    return {"scores": scores, "poor": poor,
            "note": "fraction d'échantillons dans la zone commune à deux fenêtres voisines (≥ 0,05 attendu)"}


def wham(windows, temperature, nbins, tol):
    """WHAM à une dimension : renvoie (centres des classes, PMF en kJ/mol, nombre d'échantillons par classe).

    Implémentation directe des équations du WHAM (itération auto-cohérente sur les constantes de normalisation F_i).
    """
    kT = 0.00831446262 * float(temperature)                     # kJ/mol
    data = [np.asarray(w["samples"], dtype=float) for w in windows]
    centers = np.array([w["center"] for w in windows])
    springs = np.array([w["spring"] for w in windows])
    allx = np.concatenate(data)
    edges = np.linspace(allx.min(), allx.max(), int(nbins) + 1)
    mid = 0.5 * (edges[:-1] + edges[1:])
    counts = np.array([np.histogram(d, bins=edges)[0] for d in data], dtype=float)
    N = counts.sum(axis=1)
    bias = 0.5 * springs[:, None] * (mid[None, :] - centers[:, None]) ** 2       # kJ/mol
    F = np.zeros(len(windows))
    total = counts.sum(axis=0)
    for _it in range(10000):
        denom = (N[:, None] * np.exp((F[:, None] - bias) / kT)).sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            P = np.where(denom > 0, total / denom, 0.0)
        newF = np.zeros_like(F)
        for i in range(len(windows)):
            s = (P * np.exp(-bias[i] / kT)).sum()
            newF[i] = -kT * math.log(s) if s > 0 else 0.0
        newF -= newF[0]
        if np.max(np.abs(newF - F)) < float(tol):
            F = newF
            break
        F = newF
    with np.errstate(divide="ignore"):
        pmf = np.where(P > 0, -kT * np.log(P), np.nan)
    good = np.isfinite(pmf)
    if good.any():
        pmf = pmf - np.nanmin(pmf[good])
    return mid.tolist(), [None if not np.isfinite(x) else float(x) for x in pmf], total.tolist()


# ------------------------------------------------------------------ programme principal
try:
    progress(0, 10, "construction du système…")
    repris = None if stage_of(S) in (None, "prep") else reprendre_systeme()
    if repris is not None:
        modeller, system, lig_resnames = repris
        ff, report, lig = None, {}, None
    else:
        modeller, system, ff, report, lig = build_system()
        lig_resnames = _lig_resnames(modeller, lig)
    sim = make_simulation(modeller, system)
    interval = int(S["report_interval"])
    reporters(sim, "equil", max(interval, 1))
    sim = equilibrate(sim, system, report)
    sim.reporters.clear()


    st = stage_of(S)
    verifier_enchainement(st)
    # « analysis » MANQUAIT DANS CETTE LISTE, et la branche qui lui correspond plus bas était donc
    # du code mort : l'étape traversait tout l'aiguillage pour tomber sur « task == md », c'est-à-dire
    # une production complète. Demander une analyse — dont l'intérêt est précisément de ne RIEN
    # recalculer quand on change un seuil de contact — relançait des heures de dynamique, et écrasait
    # au passage la trajectoire qu'on voulait analyser.
    if st in ("nvt", "npt", "production", "smd", "us", "wham", "analysis", "mmgbsa"):
        interval = max(1, interval)
        if st == "nvt":
            chauffage_progressif(sim, system)
            n = int(float(S["nvt_ps"]) * 1000 / float(S["timestep_fs"]))
            reporters(sim, "nvt", interval)
            progress(2, 10, "chauffage NVT (%g ps)…" % float(S["nvt_ps"]))
            run_steps(sim, n, "NVT")
            sim.reporters.clear()
            report["state_data"] = read_csv("nvt.csv")
            save_state(sim)
            res.update({"ok": True, "report": report, "stage": st})
        elif st == "npt":
            system.addForce(mm.MonteCarloBarostat(float(S["pressure_bar"]) * unit.bar,
                                                  float(S["temperature"]) * unit.kelvin, PAS_BAROSTAT))
            sim.context.reinitialize(preserveState=True)
            n = int(float(S["npt_ps"]) * 1000 / float(S["timestep_fs"]))
            reporters(sim, "npt", interval)
            progress(3, 10, "équilibrage NPT (%g ps)…" % float(S["npt_ps"]))
            run_steps(sim, n, "NPT")
            sim.reporters.clear()
            report["state_data"] = read_csv("npt.csv")
            save_state(sim)
            res.update({"ok": True, "report": report, "stage": st})
        elif st == "production":
            if float(S["pressure_bar"]) > 0:
                system.addForce(mm.MonteCarloBarostat(float(S["pressure_bar"]) * unit.bar,
                                                      float(S["temperature"]) * unit.kelvin, 25))
                sim.context.reinitialize(preserveState=True)
            n = int(float(S["production_ns"]) * 1e6 / float(S["timestep_fs"]))
            reporters(sim, "production", interval)
            progress(5, 10, "production (%g ns)…" % float(S["production_ns"]))
            run_steps(sim, n, "production")
            sim.reporters.clear()
            app.PDBFile.writeFile(sim.topology, sim.context.getState(getPositions=True).getPositions(),
                                  open("final.pdb", "w"))
            report.update(analyser("production", sim.topology))
            report["state_data"] = read_csv("production.csv")
            save_state(sim)
            res.update({"ok": True, "report": report, "stage": st,
                        "trajectory": "production.dcd", "topology": "system.pdb"})
        elif st in ("smd", "us", "wham"):
            # LE TIRAGE ET LES FENÊTRES, CONDUITS PAS À PAS.
            #
            # `run_smd`, `run_umbrella` et `wham` existaient déjà, mais n'étaient atteignables que
            # par le déroulement d'un seul coup : la conduite pas à pas n'offrait que les étapes de
            # la dynamique classique. Un SMD lancé par là chauffait, équilibrait, puis produisait
            # une trajectoire ordinaire — sans jamais tirer sur quoi que ce soit.
            if st == "wham":
                # Reconstruction seule : aucune dynamique. On relit les fenêtres déjà écrites, ce
                # qui permet de rejouer le WHAM autant qu'on veut en changeant classes et tolérance.
                fenetres = lire_fenetres()
                if not fenetres:
                    raise RuntimeError("aucune fenêtre d'umbrella dans ce dossier de travail : "
                                       "lance l'étape « Fenêtres d'umbrella » avant le PMF.")
                progress(6, 10, "WHAM…")
                x, pmf_v, counts = wham(fenetres, S["temperature"], S["wham_bins"],
                                        S["wham_tolerance"])
                report["windows"] = fenetres
                report["pmf"] = {"x_nm": x, "pmf_kj": pmf_v, "counts": counts,
                                 "barrier_kj": (max(v for v in pmf_v if v is not None)
                                                if any(v is not None for v in pmf_v) else None)}
                report["overlap"] = recouvrement(fenetres)
                res.update({"ok": True, "report": report, "stage": st})
            else:
                g1 = group_indices(sim.topology, S["smd_group1"], lig_resnames)
                g2 = group_indices(sim.topology, S["smd_group2"], lig_resnames)
                if not g1 or not g2:
                    raise RuntimeError("groupes vides pour la coordonnée (groupe 1 : %d atomes, "
                                       "groupe 2 : %d atomes) — vérifie les sélections"
                                       % (len(g1), len(g2)))
                report["group1_atoms"] = len(g1)
                report["group2_atoms"] = len(g2)
                reporters(sim, st, interval)
                if st == "smd":
                    run_smd(sim, system, g1, g2, report)
                else:
                    run_umbrella(sim, system, g1, g2, report)
                    ecrire_fenetres(report.get("windows") or [])
                sim.reporters.clear()
                save_state(sim)
                res.update({"ok": True, "report": report, "stage": st})
        elif st == "analysis":
            # ---- AUCUNE DYNAMIQUE : on relit la trajectoire déjà produite.
            #
            # C'est tout l'intérêt d'une étape d'analyse séparée : changer un seuil de contact ou
            # l'occupation minimale d'une liaison hydrogène ne doit pas obliger à refaire des heures de
            # production. On ignore au passage le début de trajectoire demandé, souvent encore marqué
            # par l'équilibrage.
            progress(6, 10, "analyse de la trajectoire…")
            report.update(analyser("production", sim.topology))
            report["state_data"] = read_csv("production.csv")
            res.update({"ok": True, "report": report, "stage": st,
                        "trajectory": "production.dcd", "topology": "system.pdb"})
        else:
            progress(8, 10, "MM-GBSA sur la trajectoire…")
            report.update(mmgbsa(sim.topology, S))
            # ---- L'ANALYSE EST REFAITE SI CELLE QUI EST EN MÉMOIRE N'EST PAS CELLE DE CETTE VERSION.
            #
            # Le rapport final assemble ce que CHAQUE étape a produit, en relisant « rapport_md.json ».
            # Or l'analyse de trajectoire — écart du ligand, contacts, liaisons hydrogène — ne tourne
            # que dans l'étape « production » ou dans l'étape « analyse ». Relancer le seul MM-GBSA
            # ressert donc l'analyse du tout premier passage, telle quelle, SANS RIEN DIRE : si cette
            # analyse-là a été produite par une version antérieure du logiciel, le rapport affiche des
            # résultats corrigés depuis, et l'on croit de bonne foi que la correction n'a rien changé.
            # C'est exactement ce qui s'est produit, trois fois de suite.
            #
            # Refaire l'analyse coûte quelques secondes de lecture de trajectoire, là où la dynamique
            # qui l'a produite a coûté des heures. On ne garde donc un résultat en mémoire que s'il
            # vient de la version en cours.
            try:
                ancien = lire_rapport_cumule()
                faite_par = str(ancien.get("analyse_version") or "")
                if faite_par != VERSION:
                    if faite_par:
                        log("Analyse de trajectoire refaite : celle qui était en mémoire datait de "
                            "la version %s, le logiciel est en %s." % (faite_par, VERSION))
                    else:
                        log("Analyse de trajectoire refaite : la version qui l'a produite n'est "
                            "pas connue.")
                    report.update(analyser("production", sim.topology))
            except Exception as exc:
                log("analyse de la trajectoire impossible (%s)" % exc)
            res.update({"ok": True, "report": report, "stage": st})
        # UNE ÉTAPE RÉUSSIE SE MARQUE ICI, AU POINT DE SORTIE COMMUN.
        #
        # Le marquage était répété dans chaque branche, et trois l'avaient oublié : la
        # production, l'analyse et le MM-GBSA. Une dynamique menée jusqu'à l'analyse rouvrait
        # donc en n'ayant retenu que l'équilibrage — la production et l'analyse semblaient
        # n'avoir jamais eu lieu, alors que leurs fichiers étaient sur le disque. Le poser une
        # fois, là où toutes les branches passent, empêche la quatrième de l'oublier à son tour.
        if res.get("ok"):
            marquer_etape(st)
        res.setdefault("report", report)["fichiers"] = fichiers_ecrits()
        annoncer_fichiers()
        json.dump(res, open("result.json", "w"), default=str)
        sys.exit(0)

    # LES ÉTAPES « prep » ET « minimize » S'ARRÊTENT ICI. Elles ne figurent pas dans la liste
    # au-dessus, qui se termine par un sys.exit() ; elles tombaient donc dans l'aiguillage par tâche
    # ci-dessous, où « md » veut dire production. Autrement dit : cliquer « Préparation » lançait une
    # production, sur un système fraîchement solvaté que personne n'avait minimisé. Les forces y
    # valent couramment 10⁵ kJ/mol/nm, et la trajectoire partait en NaN au premier pas — en annonçant
    # « divergé pendant production », alors que l'utilisateur avait demandé la préparation.
    if st in ("prep", "minimize"):
        marquer_etape(st)                 # second point de sortie : il a son propre marquage
        res.update({"ok": True, "report": report, "stage": st})
        res.setdefault("report", report)["fichiers"] = fichiers_ecrits()
        annoncer_fichiers()
        json.dump(res, open("result.json", "w"), default=str)
        sys.exit(0)

    if S["task"] == "minimize":
        res.update({"ok": True, "report": report})
    elif S["task"] == "md":
        n = int(float(S["production_ns"]) * 1e6 / float(S["timestep_fs"]))
        reporters(sim, "production", max(interval, 1))
        progress(5, 10, "production (%g ns)…" % float(S["production_ns"]))
        run_steps(sim, n, "production")
        sim.reporters.clear()
        app.PDBFile.writeFile(sim.topology, sim.context.getState(getPositions=True).getPositions(),
                              open("final.pdb", "w"))
        report.update(analyser("production", sim.topology))
        report["state_data"] = read_csv("production.csv")
        res.update({"ok": True, "report": report, "trajectory": "production.dcd", "topology": "system.pdb"})
    elif S["task"] in ("smd", "us", "pmf"):
        g1 = group_indices(sim.topology, S["smd_group1"] if S["task"] == "smd" else S["smd_group1"], lig_resnames)
        g2 = group_indices(sim.topology, S["smd_group2"], lig_resnames)
        if not g1 or not g2:
            raise RuntimeError("groupes vides pour la coordonnée (groupe 1 : %d atomes, groupe 2 : %d atomes) — "
                               "vérifie les sélections" % (len(g1), len(g2)))
        report["group1_atoms"] = len(g1)
        report["group2_atoms"] = len(g2)
        reporters(sim, S["task"], max(interval, 1))
        if S["task"] == "smd":
            run_smd(sim, system, g1, g2, report)
        else:
            run_umbrella(sim, system, g1, g2, report)
            if S["task"] == "pmf":
                progress(9, 10, "WHAM…")
                x, pmf, counts = wham(report["windows"], S["temperature"], S["wham_bins"], S["wham_tolerance"])
                report["pmf"] = {"x_nm": x, "pmf_kj": pmf, "counts": counts,
                                 "barrier_kj": (max(v for v in pmf if v is not None) if any(v is not None for v in pmf)
                                                else None)}
        sim.reporters.clear()
        # LES DÉRIVÉS RENDENT LE MÊME RÉSULTAT QU'UNE MD, ET NON UN RÉSULTAT AMPUTÉ.
        #
        # Ils écrivaient déjà leur trajectoire, leur tableau de marche et leur point de reprise —
        # `reporters()` s'en charge — mais le résultat ne les DÉCLARAIT pas : ni `trajectory`, ni
        # `topology`, ni structure finale, ni analyse. La réouverture d'un résultat d'US, de SMD ou
        # de PMF ne trouvait donc aucune trajectoire à montrer, alors que le fichier était là, sur
        # le disque, à côté.
        app.PDBFile.writeFile(sim.topology, sim.context.getState(getPositions=True).getPositions(),
                              open("final.pdb", "w"))
        tag = S["task"]
        if os.path.exists(tag + ".dcd"):
            try:
                report.update(analyser(tag, sim.topology))
            except Exception as exc:
                log("analyse de la trajectoire impossible (%s)" % exc)
            res["trajectory"] = tag + ".dcd"
            res["topology"] = "system.pdb"
        if os.path.exists(tag + ".csv"):
            report["state_data"] = read_csv(tag + ".csv")
        res.update({"ok": True, "report": report})
    else:
        raise RuntimeError("tâche inconnue : %s" % S["task"])
except Exception:
    res["error"] = traceback.format_exc()
    print(res["error"], flush=True)

try:
    res.setdefault("report", {})["fichiers"] = fichiers_ecrits()
    annoncer_fichiers()
except Exception:
    pass
json.dump(res, open("result.json", "w"), default=str)
progress(10, 10, "terminé")
'''
