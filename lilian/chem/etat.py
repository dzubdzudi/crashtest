# -*- coding: utf-8 -*-
"""État complet d'une page de travail : la molécule ET ce qu'on a dessiné autour.

POURQUOI UN FORMAT DE PLUS. Les molécules étaient enregistrées en SDF ou en XYZ. Ces formats
décrivent une structure chimique, et rien d'autre : ni les flèches, ni les textes, ni les traits au
pinceau, ni les images importées, ni les couleurs et les notes posées sur les atomes. Tout cela
disparaissait à l'enregistrement — sans message, puisque du point de vue du SDF rien n'était perdu.
Or une page de travail, c'est précisément cet ensemble : un mécanisme réactionnel sans ses flèches
n'est plus un mécanisme.

CE QUI EST GARDÉ. Tout ce qui se voit à l'écran, images comprises, écrites dans le fichier lui-même
et non référencées par leur chemin : un projet doit pouvoir partir seul par courriel et s'ouvrir
ailleurs à l'identique. Une image dont on ne garderait que le chemin serait introuvable chez le
destinataire, et la page s'ouvrirait avec un trou.

COMPATIBILITÉ. La lecture accepte les anciens enregistrements (SDF, XYZ) : un projet existant
s'ouvre sans rien perdre de ce qu'il contenait.
"""
import base64
import json
from typing import Dict, List, Optional

VERSION = 1


def _nombre(v, defaut=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return defaut


def molecule_vers_dict(m) -> Dict:
    """Tout ce qui définit la molécule à l'écran, y compris ce qui n'est pas de la chimie."""
    atomes = []
    for a in m.atoms:
        d = {"el": a.el, "x": a.x, "y": a.y, "z": a.z, "u": a.u, "v": a.v}
        # Les valeurs par défaut ne sont pas écrites : un fichier de molécule ordinaire reste lisible
        # à l'œil, et ce qui s'y trouve est ce que l'utilisateur a réellement posé.
        for champ, defaut in (("charge", 0), ("radical", 0), ("lp", 0), ("fs", 0.0),
                              ("note", ""), ("extra_h", 0)):
            val = getattr(a, champ, defaut)
            if val != defaut:
                d[champ] = val
        for champ in ("color", "note_color", "col3", "r3"):
            val = getattr(a, champ, None)
            if val is not None:
                d[champ] = list(val) if isinstance(val, (tuple, list)) else val
        atomes.append(d)

    liaisons = []
    for b in m.bonds:
        d = {"a": b.a, "b": b.b, "order": b.order}
        for champ, defaut in (("stereo", 0), ("lw", 0.0), ("sclick", 0)):
            val = getattr(b, champ, defaut)
            if val != defaut:
                d[champ] = val
        liaisons.append(d)

    return {"name": m.name or "", "atoms": atomes, "bonds": liaisons,
            "shapes": list(getattr(m, "shapes", []) or []),
            "charges": dict(getattr(m, "charges", {}) or {}),
            "no_h": bool(getattr(m, "no_h", False)),
            "auto_h": bool(getattr(m, "auto_h", True)),
            "locked": bool(getattr(m, "locked", False))}


def dict_vers_molecule(d: Dict):
    """Refait la molécule à partir de ce qui a été écrit."""
    from lilian.chem.molecule import Atom, Bond, Molecule
    m = Molecule()
    m.name = d.get("name", "") or ""
    for a in d.get("atoms", []):
        at = Atom(el=a.get("el", "C"))
        for champ in ("x", "y", "z", "u", "v", "fs"):
            setattr(at, champ, _nombre(a.get(champ, 0.0)))
        for champ in ("charge", "radical", "lp", "extra_h"):
            try:
                setattr(at, champ, int(a.get(champ, 0) or 0))
            except (TypeError, ValueError):
                pass
        at.note = str(a.get("note", "") or "")
        for champ in ("color", "note_color", "col3"):
            v = a.get(champ)
            if v is not None:
                setattr(at, champ, tuple(v))
        if a.get("r3") is not None:
            at.r3 = _nombre(a["r3"], None)
        m.atoms.append(at)
    for b in d.get("bonds", []):
        bo = Bond(a=int(b.get("a", 0)), b=int(b.get("b", 0)), order=int(b.get("order", 1) or 1))
        bo.stereo = int(b.get("stereo", 0) or 0)
        bo.lw = _nombre(b.get("lw", 0.0))
        bo.sclick = int(b.get("sclick", 0) or 0)
        m.bonds.append(bo)
    m.shapes = list(d.get("shapes", []) or [])
    m.charges = dict(d.get("charges", {}) or {})
    m.no_h = bool(d.get("no_h", False))
    m.auto_h = bool(d.get("auto_h", True))
    m.locked = bool(d.get("locked", False))
    return m


def images_vers_liste(calque) -> List[Dict]:
    """Les images de la page, AVEC LEURS OCTETS et non leur chemin.

    Garder le chemin reviendrait à ne rien garder dès que le fichier part ailleurs : l'image serait
    introuvable chez le destinataire, et la page s'ouvrirait avec un trou à l'endroit exact où l'on
    avait posé quelque chose.
    """
    out = []
    for im in getattr(calque, "images", []) or []:
        octets = getattr(im, "octets", None)
        if not octets:
            try:
                with open(im.chemin, "rb") as f:
                    octets = f.read()
            except OSError:
                octets = b""
        out.append({"x": im.x, "y": im.y, "w": im.w, "h": im.h,
                    "opacite": getattr(im, "opacite", 1.0),
                    "verrouillee": bool(getattr(im, "verrouillee", False)),
                    "rapport": getattr(im, "rapport", 1.0),
                    "nom": str(im.chemin or ""),
                    "donnees": base64.b64encode(octets).decode("ascii") if octets else ""})
    return out


def liste_vers_images(calque, liste) -> int:
    """Repose les images sur la page. Rend le nombre d'images retrouvées."""
    from PySide6.QtGui import QImage
    from lilian.ui.images2d import Image2D
    calque.images = []
    for d in liste or []:
        octets = base64.b64decode(d.get("donnees", "") or "")
        img = QImage()
        if octets:
            img.loadFromData(octets)
        if img.isNull():
            continue
        it = Image2D(img=img, x=_nombre(d.get("x")), y=_nombre(d.get("y")),
                     w=_nombre(d.get("w"), 1.0), h=_nombre(d.get("h"), 1.0),
                     chemin=str(d.get("nom", "") or ""),
                     opacite=_nombre(d.get("opacite"), 1.0),
                     verrouillee=bool(d.get("verrouillee", False)),
                     rapport=_nombre(d.get("rapport"), 1.0))
        it.octets = octets                 # pour pouvoir réenregistrer sans relire le disque
        calque.images.append(it)
    return len(calque.images)


def ecrire(m, calque=None) -> str:
    """Le texte à ranger dans le projet, au format « lilian »."""
    return json.dumps({"version": VERSION,
                       "molecule": molecule_vers_dict(m),
                       "images": images_vers_liste(calque) if calque is not None else []},
                      ensure_ascii=False)


def lire(texte: str):
    """Rend (molécule, images). Lève ValueError si ce n'est pas un état « lilian »."""
    d = json.loads(texte)
    if not isinstance(d, dict) or "molecule" not in d:
        raise ValueError("ce n'est pas un état Lilian")
    return dict_vers_molecule(d["molecule"]), list(d.get("images") or [])
