"""Lecture d'un fichier PDB depuis l'interface : atomes, hétéro-groupes, ligand co-cristallisé.

Ces fonctions existent déjà dans le script de docking, mais il tourne dans un autre interpréteur : son
code vit dans une chaîne de caractères écrite sur disque avant d'être lancée, et rien ne peut l'importer.
Elles sont donc reprises ici À L'IDENTIQUE pour l'interface. Toute correction apportée à l'une doit
l'être à l'autre, sans quoi ce que la fenêtre affiche cesserait de correspondre à ce que le docking
calcule — et l'écart serait invisible.
"""
import re

IGNORED = set("HOH WAT DOD SO4 PO4 GOL EDO PEG PGE PG4 MPD DMS ACT FMT TRS MES BME IOD CL NA K BR EPE ACE NH2 CIT TAR FLC BOG "
              "OGA SCN NO3 CO3 PE4 1PE P6G 15P MLI DTT IPA EOH MOH ACY TFA UNX UNL".split())
METAL_RESN = set("ZN MG FE FE2 MN CA CU CU1 NI CO CD HG MO W NA K LI SR BA PT AU AG PB TL V CR RU RH PD".split())


def element_of(line):
    el = line[76:78].strip().upper()
    if not el:
        el = re.sub(r"[^A-Za-z]", "", line[12:16]).upper()[:2]
        if el and el[0] in "CNOSPH" and len(el) > 1 and el not in ("CL", "BR", "ZN", "MG", "FE", "MN", "CA", "CU", "NI", "CO", "CD", "HG"):
            el = el[0]
    return el


def parse_pdb(text):
    atoms = []
    for line in text.splitlines():
        if line.startswith(("ATOM  ", "HETATM")) and len(line) >= 54:
            try:
                atoms.append({"rec": line[:6].strip(), "serial": int(line[6:11]), "name": line[12:16].strip(), "alt": line[16],
                              "resn": line[17:20].strip(), "chain": line[21], "resi": line[22:26].strip(), "icode": line[26],
                              "x": float(line[30:38]), "y": float(line[38:46]), "z": float(line[46:54]), "el": element_of(line),
                              "line": line})
            except ValueError:
                pass
    return atoms


def het_groups(atoms):
    g = {}
    for a in atoms:
        if a["rec"] == "HETATM":
            g.setdefault((a["resn"], a["chain"], a["resi"]), []).append(a)
    return g


def choose_ligand(atoms, resn=None):
    """Ligand co-cristallisé : plus gros résidu HETATM (≥ 6 atomes lourds) hors solvants/ions/métaux, ou celui demandé."""
    best, bn = None, 0
    for key, g in het_groups(atoms).items():
        heavy = [a for a in g if a["el"] != "H"]
        if resn and key[0] == resn.upper():
            return key, g
        if key[0] in IGNORED or key[0] in METAL_RESN or len(heavy) < 6:
            continue
        if len(heavy) > bn:
            best, bn = (key, g), len(heavy)
    return best if best else (None, [])


def centroid(atoms):
    heavy = [a for a in atoms if a["el"] != "H"] or atoms
    return [sum(a[k] for a in heavy) / len(heavy) for k in ("x", "y", "z")]


def bbox_box(atoms, pad=6.0):
    lo = [min(a[k] for a in atoms) for k in ("x", "y", "z")]
    hi = [max(a[k] for a in atoms) for k in ("x", "y", "z")]
    return [(l + h) / 2 for l, h in zip(lo, hi)], [min(60.0, h - l + 2 * pad) for l, h in zip(lo, hi)]
