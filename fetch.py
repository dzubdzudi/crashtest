"""Récupération d'une structure PDB depuis l'interface : chemin local, cache, ou téléchargement.

Le script de docking sait déjà faire cela, mais il tourne dans un autre interpréteur : son code vit dans
une chaîne de caractères qu'on écrit sur disque avant de la lancer, et rien ne peut l'importer. Les
banques, l'ordre des miroirs et surtout le DOSSIER DE CACHE sont donc repris à l'identique ici — c'est ce
qui fait qu'une structure téléchargée depuis l'onglet de docking n'est pas retéléchargée par le docking
QtaiM/MM, et inversement.
"""
import gzip
import os
import urllib.request
from pathlib import Path
from typing import Callable, Optional

MIRRORS = [("RCSB (États-Unis)", "https://files.rcsb.org/download/%s.pdb"),
           ("PDBe (Europe)", "https://www.ebi.ac.uk/pdbe/entry-files/download/pdb%s.ent"),
           ("PDBj (Japon)", "https://files.pdbj.org/pub/pdb/data/structures/divided/pdb/%s/pdb%s.ent.gz")]


def pdb_cache() -> Path:
    """Même dossier que celui du script de docking : une structure téléchargée une fois sert partout."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = Path(base) / "Lilian" / "pdb_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def looks_like_code(spec: str) -> bool:
    code = (spec or "").strip().upper()
    return len(code) == 4 and code[0].isdigit() and code.isalnum()


def get_pdb(spec: str, log: Callable[[str], None] = lambda s: None,
            timeout: float = 25.0) -> Path:
    """Chemin local, structure déjà en cache, ou téléchargement depuis l'une des trois banques.

    Les trois miroirs sont essayés dans l'ordre : une banque peut être en maintenance ou bloquée par un
    réseau d'établissement, et abandonner au premier refus obligerait à télécharger le fichier à la main
    alors qu'une autre banque répond.
    """
    p = Path(spec)
    if p.exists():
        return p
    code = (spec or "").strip().upper()
    if not looks_like_code(code):
        raise RuntimeError("« %s » n'est ni un fichier existant ni un code PDB à 4 caractères." % spec)
    cached = pdb_cache() / (code + ".pdb")
    if cached.exists() and cached.stat().st_size > 1000:
        log("structure %s déjà téléchargée : reprise du cache" % code)
        return cached
    errors = []
    for name, pattern in MIRRORS:
        url = pattern % ((code[1:3].lower(), code.lower()) if pattern.count("%s") == 2 else code.lower())
        try:
            log("téléchargement de %s depuis %s…" % (code, name))
            with urllib.request.urlopen(url, timeout=timeout) as r:
                data = r.read()
            if url.endswith(".gz"):
                data = gzip.decompress(data)
            if len(data) < 1000 or b"ATOM" not in data[:200000]:
                raise RuntimeError("réponse vide ou sans coordonnées")
            cached.write_bytes(data)
            log("structure %s reçue de %s (%.1f Mo)" % (code, name, len(data) / 1e6))
            return cached
        except Exception as e:
            errors.append("%s : %s" % (name, str(e)[:90]))
    raise RuntimeError(
        "Impossible de télécharger %s.\n\n%s\n\nSi le réseau de ton établissement bloque ces sites, "
        "récupère le fichier %s.pdb depuis rcsb.org sur un autre poste et donne son chemin à la place "
        "du code." % (code, "\n".join(errors), code))
