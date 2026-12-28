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
    # NOMS DE MOLÉCULES ET LIBELLÉS INVARIANTS.
    #
    # Le détecteur de français travaille par mots : « Cyclopropane » déclenche parce qu'un de ses
    # fragments figure dans le vocabulaire dérivé des tables, et « +PIC » parce qu'il contient
    # « pic ». Or ces textes s'écrivent de la même façon dans les deux langues — un nom de
    # molécule est international —, donc les traduire n'aurait aucun sens et les signaler fait
    # échouer le balayage pour rien. Ces échecs n'apparaissaient qu'une fois sur deux, selon que
    # le panneau des gabarits de cycles avait déjà été construit ou non par un test précédent :
    # un faux positif intermittent, la pire sorte à diagnostiquer.
    "pic", "bio", "cat", "air", "cyclopropane", "cyclobutane", "cyclopentane", "cyclohexane",
    "cycloheptane", "cyclooctane", "benzene", "naphtalene", "toluene", "phenol", "aniline",
    # Noms de fonctionnelles, de bases et de palettes : ce sont des noms propres du domaine, qui
    # s'écrivent partout de la même façon. « Pastel » est une palette, « revPBE » une
    # fonctionnelle ; les traduire reviendrait à rendre le logiciel illisible pour un chimiste.
    "pastel", "revpbe", "tpssh", "bhandhlyp", "sto", "pbe", "blyp", "tpss", "scan", "wb97x",
    "def2", "aug", "cc", "pvdz", "pvtz", "lanl", "svp", "tzvp",
    # Noms des chimistes qui ont donné leur nom à une famille de bases : des patronymes.
    "pople", "ahlrichs", "dunning", "karlsruhe", "jensen",
}


_NOM_DU_DOMAINE = re.compile(r"^[A-Za-z][A-Za-z0-9]*(?:[-+/][A-Za-z0-9]+)*$")


def est_nom_du_domaine(texte: str) -> bool:
    """Ce texte est-il un nom propre du domaine plutôt que de la prose ?

    Les noms de bases et de fonctionnelles — def2-TZVPD, revPBE, BHandHLYP, STO-3G — s'écrivent
    partout de la même façon : les traduire rendrait le logiciel illisible pour un chimiste. Les
    énumérer un par un serait sans fin, car chaque base ajoutée demanderait une entrée de plus.
    On les reconnaît donc à leur FORME, qui n'est pas celle d'un mot français : un seul bloc sans
    espace, mêlant chiffres et majuscules internes, parfois coupé de tirets.

    Les chaînes d'ornement sont traitées ici aussi : les « • » qui notent le coût et les « ─ » qui
    tracent les séparateurs ne sont pas du texte, et ce qu'il en reste est souvent un simple nom.
    """
    noyau = texte.replace("\u2022", " ").replace("\u2500", " ").replace(":", " ").strip()
    jetons = [j for j in noyau.split() if any(c.isalpha() for c in j)]
    if not jetons:
        return True
    if len(jetons) > 2:
        return False
    for j in jetons:
        if not _NOM_DU_DOMAINE.match(j):
            return False
        interne = j[1:]
        # Un mot français n'a ni chiffre ni majuscule au milieu, et commence rarement par une
        # minuscule suivie de capitales. Sans l'un de ces signes, on ne tranche pas.
        if not (any(c.isdigit() for c in j) or any(c.isupper() for c in interne)):
            return False
    return True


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
        if est_nom_du_domaine(txt):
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
