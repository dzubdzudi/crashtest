# -*- coding: utf-8 -*-
"""Détecte le français dans une interface construite en anglais, sans liste de mots écrite à la main.

COMMENT LE VOCABULAIRE EST OBTENU. Les tables de traduction portent des milliers de phrases
françaises d'un côté et anglaises de l'autre. On en tire deux sacs de mots, et l'on garde ceux qui
n'apparaissent QUE du côté français : « outils », « verrouiller », « liaison », « gomme »… Les
faux amis — « configuration », « option », « simple », « orbitale » — vivent des deux côtés et
sont donc écartés d'eux-mêmes.

L'intérêt est qu'il n'y a rien à tenir à jour : toute phrase française ajoutée au logiciel, et donc
à sa table, enrichit le détecteur du même coup.
"""
import re
from typing import Iterable, Set

_MOT = re.compile(r"[^\W\d_]{3,}", re.UNICODE)


def _mots(textes: Iterable[str]) -> Set[str]:
    out: Set[str] = set()
    for t in textes:
        if isinstance(t, str):
            out.update(m.group(0).lower() for m in _MOT.finditer(t))
    return out


def vocabulaire_francais() -> Set[str]:
    """Mots présents du côté français des tables et absents du côté anglais."""
    from lilian import (traduction, traduction_panneaux, traduction_moteurs, traduction_md,
                        traduction_qtaim, traduction_repro)
    fr, en = set(), set()
    for mod in (traduction, traduction_panneaux, traduction_moteurs, traduction_md,
                traduction_qtaim, traduction_repro):
        for nom in dir(mod):
            tab = getattr(mod, nom)
            if isinstance(tab, dict) and tab:
                cles = [k for k in tab if isinstance(k, str)]
                vals = [v for v in tab.values() if isinstance(v, str)]
                if cles and vals:
                    fr |= _mots(cles)
                    en |= _mots(vals)
    from lilian import i18n
    for paire in getattr(i18n, "STR", {}).values():
        if isinstance(paire, (tuple, list)) and len(paire) == 2:
            fr |= _mots([paire[0]])
            en |= _mots([paire[1]])
    return fr - en


def francais_dans(texte: str, vocab: Set[str]) -> Set[str]:
    """Mots français trouvés dans `texte`."""
    if not texte or len(texte.strip()) < 3:
        return set()
    return {m.group(0).lower() for m in _MOT.finditer(texte)} & vocab


# Textes qu'on ne traduit pas : noms propres, formules, unités, symboles chimiques.
TOLERE = {
    "lilian", "xtb", "pyscf", "orca", "vina", "smina", "openmm", "rdkit", "amber", "charmm",
    "gaff", "openff", "mmff", "gfn", "tip3p", "spce", "pdb", "sdf", "mol", "xyz", "csv", "png",
    "html", "json", "dcd", "smiles", "inchi", "qtaim", "elf", "esp", "nci", "fukui", "giao",
    "boltzmann", "crippen", "lipinski", "pains", "tpsa", "hbd", "hba", "logp", "pka", "nmr",
    "cuda", "opencl", "cpu", "gpu", "vulkan", "metal", "gnu", "mit", "apache", "bsd",
    "runtimeerror", "valueerror", "oserror", "importerror", "memoryerror", "keyerror",
}


def textes_suspects(widget, vocab=None, limite=400):
    """Parcourt un widget construit et rend la liste (chemin, propriété, texte, mots français)."""
    from PySide6.QtWidgets import QComboBox, QListWidget, QTabWidget, QWidget
    vocab = vocabulaire_francais() if vocab is None else vocab
    vus, trouves = set(), []

    def noter(chemin, prop, txt):
        # Un chemin de fichier n'est pas de l'interface : il porte les mots de l'utilisateur, et
        # les signaler reviendrait à lui reprocher d'avoir nommé son projet en français.
        if txt.startswith(("/", "\\")) or ":\\" in txt or "/" in txt and "." in txt.rsplit("/", 1)[-1]:
            return
        mots = francais_dans(txt, vocab) - TOLERE
        if mots:
            trouves.append((chemin, prop, txt.replace("\n", " ")[:120], sorted(mots)))

    def balayer(w, chemin=""):
        if id(w) in vus or len(trouves) > limite:
            return
        vus.add(id(w))
        c = "%s/%s" % (chemin, type(w).__name__)
        for prop in ("text", "toolTip", "title", "windowTitle", "placeholderText", "statusTip"):
            f = getattr(w, prop, None)
            if callable(f):
                try:
                    v = f()
                except Exception:
                    continue
                if isinstance(v, str):
                    noter(c, prop, v)
        if isinstance(w, QComboBox):           # les entrées de liste ne passent par aucun enrobage
            for i in range(w.count()):
                noter(c, "item", w.itemText(i))
        if isinstance(w, QListWidget):
            for i in range(w.count()):
                noter(c, "row", w.item(i).text())
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                noter(c, "tab", w.tabText(i))
        for a in getattr(w, "actions", lambda: [])():
            for prop in ("text", "toolTip"):
                try:
                    noter(c + "/QAction", prop, getattr(a, prop)())
                except Exception:
                    pass
        for e in w.findChildren(QWidget):
            balayer(e, c)

    balayer(widget)
    return trouves
