# -*- coding: utf-8 -*-
"""Le graphe QTAIM de la région QM, EN TROIS DIMENSIONS, qu'on tourne à la souris.

POURQUOI. Un graphe moléculaire projeté sur un plan superpose des atomes, et plus la région QM est
grande, plus il en superpose. On choisissait jusqu'ici le plan qui étale le plus l'agrégat ; c'est le
moins mauvais plan en moyenne, ce qui ne veut pas dire qu'il montre le contact dont on veut parler.
Devant une figure illisible, la seule chose à faire est de la tourner — et c'est précisément ce qu'une
image ne permet pas.

Cette fenêtre montre la même chose en trois dimensions : noyaux, points critiques, contacts. On tourne
jusqu'à l'angle qui dit quelque chose, et un bouton refait la figure 2D sous CET angle. La figure
imprimée hérite ainsi d'un choix fait à l'œil, au lieu d'un plan calculé en aveugle.

LE MOTEUR 3D N'EST PAS TOUCHÉ. Tout passe par une molécule ordinaire : les points critiques sont des
atomes fictifs dont la couleur est imposée par `Atom.col3`, et les contacts des liaisons ordinaires.
C'est la vue habituelle qui s'en charge, avec sa rotation, sa molette, son export en GLB.
"""
from __future__ import annotations

import math
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from lilian.chem.molecule import Atom, Bond, Molecule
from lilian.dock.qtaimmm_figs import CP_COLORS, GREEN_EL

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr(s: str) -> str:
    """Traduit une chaîne de FORMAT avant que `%` ne la remplisse : le texte
    rempli est différent à chaque appel et ne peut pas figurer au dictionnaire."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


#: Les points critiques, avec le nom que porte la case à cocher et ce qu'il faut en comprendre.
FAMILLES = [
    ("bcp", "Points de liaison (3,−1)", "une liaison ou un contact"),
    ("rcp", "Points de cycle (3,+1)", "au centre d'un cycle"),
    ("ccp", "Points de cage (3,+3)", "au centre d'une cage"),
    ("ncp", "Points de noyau (3,−3)", "sur un noyau"),
]

#: Rayon du pseudo-atome qui porte un point critique, en ångströms. Trois fois plus petit qu'un noyau :
#: un point critique n'est pas un atome, et la vue ne doit pas laisser croire le contraire. Il n'était
#: pas appliqué du tout, et les points sortaient à la taille d'un hélium.
def nom_atome(cl: Dict, i: int) -> str:
    """« 13H » pour le ligand, « 53N ARG394 » pour le site.

    Au niveau du module, et non dans la méthode qui remplit le tableau : la ligne d'état et le
    tableau doivent nommer un atome de la même façon, et deux copies d'une même règle finissent
    toujours par diverger.
    """
    els = list(cl["els"])
    lig = np.asarray(cl["is_ligand"], bool)
    lab = list(cl.get("labels") or [])
    el = els[i]
    if lig[i]:
        return "%d%s" % (i + 1, el)
    mots = str(lab[i]).split() if i < len(lab) else []
    res = mots[1].split(":")[0] if len(mots) > 1 else ""
    return "%d%s %s" % (i + 1, el, res) if res else "%d%s" % (i + 1, el)


R_CP = 0.11

#: Couleur du point critique désigné. Volontairement hors de la palette des types (rouge, orange,
#: bleu, gris) : s'il reprenait l'une d'elles, on ne saurait pas si la bille est mise en avant ou
#: si elle est simplement d'un autre type.
CP_ACTIF = (255, 0, 220)

#: Rayon de la pastille qui porte le nom d'un résidu. Grosse exprès : c'est un repère, pas un atome, et
#: on doit la reconnaître comme telle au premier coup d'œil.
R_RESIDU = 0.95


def charger_job(dossier) -> Optional[Dict]:
    """Relit le travail de figures laissé dans le dossier d'une pose.

    On s'appuie sur ce fichier plutôt que de garder la région QM en mémoire : il est écrit de toute
    façon, il contient exactement ce qu'il faut, et il permet de rouvrir une campagne terminée.
    """
    d = Path(dossier)
    for nom in ("figures_job_graphe.pkl", "figures_job.pkl", "figures_job_cartes.pkl",
                "figures_job_surface.pkl"):
        f = d / nom
        if f.exists():
            try:
                with open(f, "rb") as fh:
                    return pickle.load(fh)
            except Exception:
                continue
    return None


HARTREE_KCAL = 627.5094740631


def atomes_du_cp(cp, P, els, n=2):
    """Les atomes que ce point critique rattache, avec leur numéro et leur élément.

    Le champ `atoms` du point les porte quand la recherche les connaît ; sinon on prend les plus
    proches, ce qui revient au même pour un point de liaison. Sans cette colonne, le tableau donne des
    nombres sans sujet : on sait qu'un contact vaut −0,6 kcal/mol, sans savoir entre quoi et quoi.
    """
    idx = [int(i) for i in (getattr(cp, "atoms", None) or []) if 0 <= int(i) < len(els)]
    if len(idx) < n:
        d = np.linalg.norm(P - np.asarray(cp.pos, float), axis=1)
        idx = [int(i) for i in np.argsort(d)[:n]]
    return idx


def classer_cps(job):
    """Numérote les points critiques et les trie : ceux qui touchent le ligand d'abord.

    Un tableau de deux cents lignes dont les quatre qui intéressent sont au milieu est un tableau
    qu'on ne lit pas. L'ordre : contacts ligand–site, puis points internes au ligand, puis le reste.
    Le NUMÉRO, lui, ne bouge pas — c'est celui du calcul, et c'est lui qu'on lit dans la vue.
    """
    cps = job.get("cps") or []
    cl = job["cluster"]
    P = np.asarray(cl["xyz"], float)
    els = list(cl["els"])
    lig = np.asarray(cl["is_ligand"], bool)
    interface = {int(c["cp"]): c for c in (job.get("iface") or [])}
    out = []
    for n, cp in enumerate(cps):
        at = atomes_du_cp(cp, P, els)
        cote = {bool(lig[i]) for i in at} if at else set()
        if n in interface:
            rang, famille = 0, "interaction"
        elif cote == {True}:
            rang, famille = 1, "ligand"
        elif cote == {False}:
            rang, famille = 3, "site"
        else:
            rang, famille = 2, "mixte"
        out.append({"n": n, "cp": cp, "atomes": at, "famille": famille, "rang": rang,
                    "iface": interface.get(n)})
    # Trié par famille, puis par densité décroissante. `getattr` plutôt que l'attribut direct : un
    # point critique relu d'un fichier ancien peut ne pas porter toutes les grandeurs, et l'ordre
    # d'affichage n'est pas une raison de faire échouer la fenêtre.
    out.sort(key=lambda d: (d["rang"], -float(getattr(d["cp"], "rho", 0.0) or 0.0)))
    return out


def molecule_du_graphe(job: Dict, montre: Dict, caches=None, actif: Optional[int] = None) -> Molecule:
    """Bâtit une molécule ordinaire qui REPRÉSENTE le graphe QTAIM.

    Les noyaux sont de vrais atomes, pour que le moteur leur donne leurs rayons et leurs liaisons. Les
    points critiques sont des atomes fictifs d'hélium — un élément absent de toute région QM d'intérêt
    biologique, donc jamais confondu — dont la couleur et le rayon sont imposés atome par atome.

    `caches` est l'ensemble des numéros de points critiques masqués un par un depuis le tableau.
    """
    cl = job["cluster"]
    P = np.asarray(cl["xyz"], float)
    els = list(cl["els"])
    lig = np.asarray(cl["is_ligand"], bool)
    caches = set(caches or ())
    classes = {d["n"]: d for d in classer_cps(job)}
    # QUELS HYDROGÈNES DU SITE on garde. Ceux portés par un carbone d'acide aminé sont les plus
    # nombreux et les moins instructifs : ils ne font ni liaison hydrogène ni contact dirigé, et sur
    # une région QM protonée ils doublent le nombre d'objets à dessiner.
    voisin_lourd = {}
    if not montre.get("h_carbone_site", True):
        from lilian.dock.qtaimmm_figs import _covalent_pairs
        for a, b in _covalent_pairs(P, els):
            if els[a] == "H":
                voisin_lourd[a] = b
            if els[b] == "H":
                voisin_lourd[b] = a
    m = Molecule()
    m.auto_h = False
    index = {}
    for i, (el, p) in enumerate(zip(els, P)):
        if el == "H" and not montre.get("hydrogenes", True):
            continue
        if lig[i] and not montre.get("ligand", True):
            continue
        if not lig[i] and not montre.get("site", True):
            continue
        if (el == "H" and not lig[i] and not montre.get("h_carbone_site", True)
                and els[voisin_lourd.get(i, i)] == "C"):
            continue
        a = Atom(el=el, x=float(p[0]), y=float(p[1]), z=float(p[2]))
        if not lig[i]:
            a.col3 = GREEN_EL.get(el, (150, 170, 150))
        index[i] = len(m.atoms)
        m.atoms.append(a)
    if montre.get("squelette", True):
        from lilian.dock.qtaimmm_figs import _covalent_pairs
        for a, b in _covalent_pairs(P, els):
            if a in index and b in index and bool(lig[a]) == bool(lig[b]):
                m.bonds.append(Bond(a=index[a], b=index[b], order=1))
    cps = job.get("cps") or []
    pos_cp = {}
    numeros = []
    for n, cp in enumerate(cps):
        if not montre.get(cp.kind, True) or n in caches:
            continue
        fam = classes.get(n, {}).get("famille", "site")
        if fam == "site" and not montre.get("cp_site", True):
            continue
        if fam == "interaction" and not montre.get("cp_interaction", True):
            continue
        if fam == "ligand" and not montre.get("cp_ligand", True):
            continue
        p = np.asarray(cp.pos, float)
        numeros.append((n + 1, p, CP_COLORS.get(cp.kind, (120, 120, 120))))
        a = Atom(el="He", x=float(p[0]), y=float(p[1]), z=float(p[2]))
        a.col3 = CP_COLORS.get(cp.kind, (120, 120, 120))
        a.r3 = R_CP
        if actif is not None and n == int(actif):
            # LE POINT DÉSIGNÉ SE VOIT. Un tableau de deux cents lignes ne sert à rien si la ligne
            # qu'on lit ne se retrouve pas dans la vue : on la cherche parmi des dizaines de billes
            # identiques, et on renonce. Le point désigné est donc trois fois plus gros et porte une
            # couleur qu'aucun type de point critique n'emploie.
            a.r3 = R_CP * 3.0
            a.col3 = CP_ACTIF
        pos_cp[n] = len(m.atoms)
        m.atoms.append(a)
    if montre.get("contacts", True):
        for c in job.get("iface") or []:
            a, b, n = int(c["i_lig"]), int(c["i_rec"]), int(c["cp"])
            if a not in index or b not in index:
                continue
            if n in pos_cp:
                m.bonds.append(Bond(a=index[a], b=pos_cp[n], order=1))
                m.bonds.append(Bond(a=pos_cp[n], b=index[b], order=1))
            else:
                m.bonds.append(Bond(a=index[a], b=index[b], order=1))
    m.pos_cp = pos_cp
    m.numeros = numeros
    m.numeros_atomes = [(i + 1, P[i]) for i in index] if montre.get("num_atomes", False) else []
    m.residus = []
    if montre.get("residus", True) and montre.get("site", True):
        from lilian.dock.qtaimmm_figs import _covalent_pairs
        liens = {}
        for a, b in _covalent_pairs(P, els):
            liens.setdefault(a, set()).add(b)
            liens.setdefault(b, set()).add(a)
        for nom, membres in residus_du_site(cl).items():
            vus = [i for i in membres if i in index]
            if not vus:
                continue
            # LA PASTILLE PREND LA PLACE DU CARBONE ALPHA. Une chaîne latérale s'écrit R–reste, où R
            # est le carbone alpha : c'est à cette place que le nom du résidu doit se trouver, et la
            # chaîne doit partir de lui. Posée sur le barycentre et reliée au premier atome venu, la
            # pastille se retrouvait collée au soufre d'une méthionine, avec la chaîne de part et
            # d'autre — une structure que personne ne reconnaît.
            ca = None
            for i in membres:
                lab = str((cl.get("labels") or [""] * len(els))[i]).split()
                if lab and lab[0] in ("CA", "C"):
                    ca = i
                    break
            if ca is None:
                # Pas d'étiquette exploitable : on prend l'atome du résidu le plus lié au reste.
                ca = max(membres, key=lambda i: len(liens.get(i, ())))
            c = P[ca]
            a = Atom(el="He", x=float(c[0]), y=float(c[1]), z=float(c[2]))
            a.col3 = (70, 150, 90)
            a.r3 = R_RESIDU
            k = len(m.atoms)
            m.atoms.append(a)
            # La pastille REMPLACE le carbone alpha : elle hérite de ses liaisons, et l'atome qu'elle
            # recouvre n'est plus dessiné.
            for j in liens.get(ca, ()):
                if j in index and j in membres:
                    m.bonds.append(Bond(a=k, b=index[j], order=1))
            m.residus.append((nom, c))
    return m


def residus_du_site(cl) -> Dict[str, list]:
    """Atomes de chaque résidu, d'après les étiquettes « CA LEU346:A ».

    Mêmes règles qu'en deux dimensions : seul ce qui ressemble à un nom de résidu en est un, pour que
    les hydrogènes de rebouchage ne se retrouvent pas réunis sous un résidu nommé « de ».
    """
    from lilian.dock.qtaimmm_figs import _RES_RE
    lab = list(cl.get("labels") or [])
    lig = np.asarray(cl["is_ligand"], bool)
    out: Dict[str, list] = {}
    for i, l in enumerate(lab):
        if i < len(lig) and lig[i]:
            continue
        mots = str(l).split()
        if len(mots) < 2:
            continue
        res = mots[1].split(":")[0]
        if not _RES_RE.match(res):
            continue
        out.setdefault(res, []).append(i)
    return out


def hydrogenes_du_site(cl) -> tuple:
    """Combien d'hydrogènes porte le site, et combien ne sont là que pour reboucher les liaisons.

    Question posée telle quelle : « je ne vois quasi aucun H d'acide aminé, c'est une question
    d'affichage ou une absence de prise en compte ? » C'est une absence, et elle vient du fichier PDB :
    la cristallographie aux rayons X ne voit pas les hydrogènes, et la plupart des structures n'en
    portent aucun. Les seuls présents sont ceux que Lilian ajoute pour refermer les liaisons coupées au
    bord de la région QM. Mieux vaut le dire que laisser croire à un défaut d'affichage.
    """
    els = list(cl["els"])
    lig = np.asarray(cl["is_ligand"], bool)
    lab = list(cl.get("labels") or [])
    site_h = cap = 0
    for i, e in enumerate(els):
        if e != "H" or (i < len(lig) and lig[i]):
            continue
        if i < len(lab) and "rebouchage" in str(lab[i]):
            cap += 1
        else:
            site_h += 1
    return site_h, cap


def plan_depuis_camera(cam, origine: np.ndarray) -> Dict:
    """Traduit l'orientation de la caméra en plan de projection pour la figure 2D.

    La matrice de la caméra a pour lignes ses propres axes, exprimés dans le repère de la molécule :
    la première est la droite de l'écran, la deuxième son haut, la troisième la direction du regard.
    C'est exactement ce que `_project` attend. L'angle choisi à l'œil devient donc l'angle de la figure,
    sans rien convertir.
    """
    M = np.asarray(cam.matrix(), float)
    return {"origin": np.asarray(origine, float), "u": M[0].copy(), "v": M[1].copy(),
            "n": M[2].copy()}


class Etiquettes(QWidget):
    """Les noms des résidus, peints par-dessus la vue.

    Le moteur 3D ne sait pas écrire un texte quelconque à côté d'un atome, et il n'est pas question d'y
    toucher pour cela : il marche. On superpose donc un calque transparent qui projette lui-même les
    centres de résidus avec la caméra de la vue, et y écrit les noms. Il suit la rotation puisqu'il lit
    la même caméra, et il ne reçoit aucun clic — tout passe à la vue, dessous.
    """

    def __init__(self, vue, parent):
        super().__init__(parent)
        self.vue = vue
        self.points = []          # [(texte, xyz)] : noms de résidus
        self.numeros = []         # [(numéro, xyz, couleur)] : points critiques
        self.atomes = []          # [(numéro, xyz)] : numéros d'atomes
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

    def _ecran(self, xyz):
        """Projette avec LA caméra de la vue. `project` attend le CENTRE de la zone, pas sa taille :
        lui passer la largeur et la hauteur plaçait tout au double de la bonne distance, donc hors du
        cadre, et aucune étiquette n'apparaissait."""
        s, _z, _k = self.vue.cam.project(np.asarray(xyz, float).reshape(-1, 3),
                                         self.vue.width() / 2.0, self.vue.height() / 2.0)
        return s

    def paintEvent(self, _e):
        if not self.points and not self.numeros and not self.atomes:
            return
        from PySide6.QtGui import QFont, QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        if self.numeros:
            f = QFont()
            f.setPointSizeF(8.0)
            f.setBold(True)
            p.setFont(f)
            try:
                s = self._ecran([x for _n, x, _c in self.numeros])
            except Exception:
                s = []
            for (num, _x, col), pt in zip(self.numeros, s):
                x, y = float(pt[0]), float(pt[1])
                if not (0 <= x <= self.width() and 0 <= y <= self.height()):
                    continue
                boite = QRectF(x + 5, y - 15, 26, 13)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 205))
                p.drawRoundedRect(boite, 3, 3)
                p.setPen(QPen(QColor(*col).darker(160)))
                p.drawText(boite, Qt.AlignCenter, str(num))
        if self.atomes:
            f = QFont()
            f.setPointSizeF(7.5)
            p.setFont(f)
            try:
                s = self._ecran([x for _n, x in self.atomes])
            except Exception:
                s = []
            p.setPen(QPen(QColor(40, 48, 66)))
            for (num, _x), pt in zip(self.atomes, s):
                x, y = float(pt[0]), float(pt[1])
                if 0 <= x <= self.width() and 0 <= y <= self.height():
                    p.drawText(QRectF(x - 16, y + 4, 32, 12), Qt.AlignCenter, str(num))
        if self.points:
            f = QFont()
            f.setPointSizeF(10.0)
            f.setBold(True)
            p.setFont(f)
            fm = p.fontMetrics()
            try:
                s = self._ecran([x for _n, x in self.points])
            except Exception:
                s = []
            for (nom, _x), pt in zip(self.points, s):
                x, y = float(pt[0]), float(pt[1])
                if not (0 <= x <= self.width() and 0 <= y <= self.height()):
                    continue
                w = fm.horizontalAdvance(nom) + 12
                boite = QRectF(x - w / 2.0, y - 9, w, 18)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(248, 255, 248, 232))
                p.drawRoundedRect(boite, 5, 5)
                p.setPen(QPen(QColor(20, 70, 42)))
                p.drawText(boite, Qt.AlignCenter, nom)
        p.end()


class Graphe3D(QWidget):
    """Le panneau : la vue à droite, ce qu'on montre à gauche.

    C'est un widget et non une fenêtre, pour pouvoir être posé AUSSI dans l'onglet des images : le
    graphe en trois dimensions se lit mieux que sa projection, et c'est donc lui qu'on doit voir en
    premier. `FenetreGraphe3D` l'enveloppe quand on veut une fenêtre à part.
    """

    def __init__(self, parent, dossier, titre="Graphe QTAIM en 3D"):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.dossier = Path(dossier)
        self.job = charger_job(dossier)
        self.plan = None
        self._vu_une_fois = False
        self._remplissage = False
        lay = QHBoxLayout(self)
        gauche = QVBoxLayout()
        gauche.addWidget(QLabel("<b>Ce que la vue montre</b>"))
        self.cases: Dict[str, QCheckBox] = {}
        presents = {}
        for cp in (self.job or {}).get("cps", []) or []:
            presents[cp.kind] = presents.get(cp.kind, 0) + 1
        for cle, nom, expl in FAMILLES:
            n = presents.get(cle, 0)
            cb = QCheckBox("%s — %d" % (nom, n))
            cb.setChecked(cle == "bcp")      # les autres encombrent plus qu'ils n'apprennent
            cb.setEnabled(n > 0)
            cb.setToolTip(expl)
            pastille = QColor(*CP_COLORS[cle]).name()
            cb.setStyleSheet("QCheckBox{color:%s;font-weight:600}" % pastille)
            cb.toggled.connect(self._refaire)
            self.cases[cle] = cb
            gauche.addWidget(cb)
        gauche.addSpacing(10)
        for cle, nom in (("ligand", "Ligand"), ("site", "Atomes du site"),
                         ("hydrogenes", "Hydrogènes"), ("squelette", "Liaisons internes"),
                         ("contacts", "Contacts ligand–site"), ("residus", "Pastilles de résidu"),
                         ("cp_interaction", "Points critiques d'interaction (ligand ⋯ site)"),
                         ("cp_ligand", "Points critiques internes au ligand"),
                         ("cp_site", "Points critiques internes au site"),
                         ("h_carbone_site", "Hydrogènes portés par les carbones du site"),
                         ("numeros", "Numéros des points critiques"),
                         ("num_atomes", "Numéros des atomes")):
            cb = QCheckBox(nom)
            # Les numéros sont décochés au départ : il y en a autant que de points critiques, et sur
            # une région QM un peu grande ils couvrent la vue. On les allume pour lire le tableau.
            # Décochés au départ : les numéros, parce qu'il y en a autant que de points, et les
            # points internes au site, qui sont les plus nombreux et ne disent rien du contact.
            cb.setChecked(cle not in ("numeros", "num_atomes", "cp_site"))
            cb.toggled.connect(self._refaire)
            self.cases[cle] = cb
            gauche.addWidget(cb)
        # TABLEAU DES POINTS CRITIQUES. Le numéro écrit dans la vue ne vaut que s'il renvoie quelque
        # part : c'est ici. Cliquer une ligne ne change pas la vue — on lit, on compare, on revient.
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["", "n°", "type", "atomes", "ρ", "∇²ρ", "E (kcal/mol)"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.ResizeToContents)
        h.setSectionResizeMode(3, QHeaderView.Stretch)      # la colonne des atomes respire
        self.table.setColumnWidth(0, 26)
        self.table.setMinimumHeight(300)
        self.table.setStyleSheet("QTableWidget{font-size:12px}")
        self.caches = set()
        self.cp_actif = -1
        self._appui = None
        self._sig_cam = None
        self.table.itemChanged.connect(self._case_changee)
        self.table.itemSelectionChanged.connect(self._ligne_choisie)
        gauche.addWidget(QLabel("<b>Points critiques</b> — contacts ligand–site en premier"))
        gauche.addWidget(self.table, 1)
        self.b_angle = QPushButton("Refaire la figure 2D sous cet angle")
        self.b_angle.setStyleSheet("QPushButton{background:#1f7a3f;color:white;font-weight:600;"
                                   "padding:7px;border-radius:5px}")
        self.b_angle.setToolTip(
            "Le plan de projection de la figure imprimée devient celui que tu vois ici.")
        self.b_angle.clicked.connect(self._figer_angle)
        gauche.addWidget(self.b_angle)
        self.b_cartes = QPushButton("Refaire les cartes sous cet angle")
        self.b_cartes.setToolTip(
            "Les cartes de densité et de laplacien sont des COUPES : tout dépend du plan choisi.\n"
            "Il était imposé par le premier contact, ce qui ne montre pas forcément ce qu'on cherche.\n"
            "Ce bouton prend le plan de l'écran, tel que tu l'as orienté.")
        self.b_cartes.clicked.connect(self._cartes_sous_cet_angle)
        gauche.addWidget(self.b_cartes)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#7A8294")
        gauche.addWidget(self.etat)
        boite = QWidget()
        boite.setLayout(gauche)
        # UN SÉPARATEUR, PAS UNE LARGEUR FIGÉE. À 330 pixels imposés, les sept colonnes du tableau ne
        # tenaient jamais : il était coupé dès l'ouverture, et le passage en grand écran puis le
        # retour laissaient une disposition de travers dont rien ne permettait de sortir. Avec un
        # séparateur, la largeur est celle qu'on veut, et elle survit aux changements de taille.
        from PySide6.QtWidgets import QSplitter, QScrollArea
        self.separateur = QSplitter(Qt.Horizontal, self)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(boite)
        zone.setMinimumWidth(300)
        self.separateur.addWidget(zone)
        from lilian.ui.view3d import View3D
        self.vue = View3D(QColor(255, 255, 255))
        self.separateur.addWidget(self.vue)
        self.separateur.setStretchFactor(0, 0)
        self.separateur.setStretchFactor(1, 1)
        # Assez large pour que les sept colonnes tiennent sans être coupées ; déplaçable ensuite.
        self.separateur.setSizes([560, 940])
        lay.addWidget(self.separateur, 1)
        self.etiquettes = Etiquettes(self.vue, self.vue)
        self.etiquettes.setGeometry(self.vue.rect())
        self.vue.installEventFilter(self)
        if self.job is None:
            self.etat.setText("Aucun travail de figures trouvé dans ce dossier : la région QM ne peut "
                              "pas être reconstruite.")
            self.b_angle.setEnabled(False)
        else:
            self._refaire()

    def showEvent(self, ev):
        """Recadre UNE FOIS que la vue a sa vraie taille.

        Le premier cadrage se fait dans le constructeur, quand la vue n'a pas encore été disposée :
        sa taille y est celle que Qt lui donne par défaut, pas celle qu'elle aura. La caméra étant
        ensuite conservée d'une reconstruction à l'autre — pour ne pas perdre l'angle à chaque case
        cochée — ce mauvais cadrage ne se corrigeait jamais, et la molécule restait minuscule dans
        un grand vide. On refait donc le cadrage au premier affichage, et une seule fois.
        """
        super().showEvent(ev)
        if not getattr(self, "_cadre_fait", False) and self.job is not None:
            self._cadre_fait = True
            QTimer.singleShot(0, self._recadrer_une_fois)

    def _recadrer_une_fois(self):
        self._vu_une_fois = False
        self._refaire()

    def eventFilter(self, obj, ev):
        """Le calque des noms suit la vue, et un clic sur un point critique le désigne.

        Ce filtre NE CONSOMME RIEN : il rend toujours False, et la vue reçoit tous ses événements
        comme avant. C'est la condition pour ajouter la désignation sans toucher au moteur 3D — un
        clic sans déplacement ne fait de toute façon pas tourner la vue, il n'y a donc rien à lui
        retirer. On observe l'appui, puis le relâchement, et on tranche sur la distance parcourue.
        """
        from PySide6.QtCore import QEvent
        if obj is self.vue:
            if ev.type() == QEvent.Resize:
                self.etiquettes.setGeometry(self.vue.rect())
                self._sig_cam = None
            if ev.type() in (QEvent.Paint, QEvent.Resize):
                # LE CALQUE NE SE REPEINT QUE SI LA CAMÉRA A BOUGÉ.
                #
                # C'ÉTAIT LA CAUSE DU RALENTISSEMENT. Le calque est un enfant translucide de la vue :
                # le repeindre oblige Qt à repeindre la vue dessous, ce qui produit un nouvel
                # événement Paint, qui redemandait un repeint du calque. La boucle tournait à la
                # vitesse de la machine — mesuré ici : 119 repeintures en deux secondes alors que
                # personne ne touchait à rien, et sur une vue de deux cent cinquante sphères avec un
                # vrai contexte graphique, cela consomme tout. Masquer des atomes n'y changeait rien :
                # cela rendait seulement chaque tour moins cher.
                #
                # Une signature de la caméra et de la taille suffit à trancher : si rien n'a bougé,
                # le calque est déjà juste, et il n'y a aucune raison de le refaire.
                sig = self._signature_camera()
                if sig != getattr(self, "_sig_cam", None):
                    self._sig_cam = sig
                    self.etiquettes.update()
            if ev.type() == QEvent.MouseButtonPress:
                self._appui = ev.position()
            elif ev.type() == QEvent.MouseButtonRelease and self._appui is not None:
                d = ev.position() - self._appui
                self._appui = None
                if math.hypot(d.x(), d.y()) <= 4.0:
                    n = self.cp_sous_le_curseur(ev.position())
                    if n >= 0:
                        self.designer_cp(n)
        return False

    def _signature_camera(self):
        """Ce dont dépend la position des étiquettes à l'écran, et rien d'autre."""
        cam = self.vue.cam
        # `angles`, et non `rot` : c'est le nom que porte l'orientation dans la caméra. Avec le
        # mauvais nom, la signature ignorait la rotation — les étiquettes seraient restées sur place
        # pendant qu'on tourne la molécule, ce qui est pire que la boucle qu'on vient d'enlever.
        return (tuple(float(x) for x in getattr(cam, "angles", ())),
                float(getattr(cam, "zoom", 0.0)), tuple(np.asarray(cam.pan, float).ravel().tolist()),
                tuple(np.asarray(cam.center, float).ravel().tolist()),
                float(getattr(cam, "persp", 0.0)), self.vue.width(), self.vue.height())

    def cp_sous_le_curseur(self, pos) -> int:
        """Numéro du point critique visible le plus proche du curseur, ou −1.

        On ne compare qu'aux points RÉELLEMENT AFFICHÉS : les filtres en masquent une partie, et
        désigner un point invisible laisserait l'utilisateur devant une ligne de tableau mise en
        avant sans rien voir bouger dans la vue.
        """
        mol = getattr(self.vue, "mol", None)
        pos_cp = getattr(mol, "pos_cp", None) if mol is not None else None
        if not pos_cp:
            return -1
        nums = sorted(pos_cp)
        pts = np.array([[mol.atoms[pos_cp[n]].x, mol.atoms[pos_cp[n]].y, mol.atoms[pos_cp[n]].z]
                        for n in nums], float)
        s, z, _k = self.vue.cam.project(pts, self.vue.width() / 2.0, self.vue.height() / 2.0)
        best, bd = -1, 16.0
        for idx, n in enumerate(nums):
            d = math.hypot(float(s[idx][0]) - pos.x(), float(s[idx][1]) - pos.y())
            # À égalité de distance à l'écran, le point le plus PROCHE DE L'ŒIL l'emporte : c'est
            # celui qu'on croit cliquer, les autres étant derrière lui.
            if d < bd or (d < 16.0 and best >= 0 and d < bd + 3.0 and z[idx] < z[nums.index(best)]):
                best, bd = n, min(bd, d)
        return best

    def designer_cp(self, n: int, depuis_table: bool = False):
        """Met un point critique en avant, dans la vue ET dans le tableau.

        Les deux sens passent par ici, ce qui garantit qu'ils ne peuvent pas diverger : désigner
        depuis la vue sélectionne la ligne, désigner depuis la ligne grossit la bille.
        """
        n = int(n)
        if n == self.cp_actif and not depuis_table:
            return
        self.cp_actif = n
        # LA SÉLECTION VIENT APRÈS LA RECONSTRUCTION. `_refaire` vide le tableau et le remplit à
        # nouveau : une ligne sélectionnée avant disparaît avec l'ancien contenu, et le clic en 3D
        # mettait bien la bille en avant sans que la ligne correspondante soit jamais désignée.
        self._refaire()
        if not depuis_table and not self._selectionner_ligne(n):
            self.etat.setText(
                _tr("Le point critique n° %d n'est pas dans le tableau : il est écarté par l'un des "
                "filtres cochés à gauche. Remets le filtre correspondant pour le voir listé.") % (n + 1))
            return
        d = {x["n"]: x for x in classer_cps(self.job)}.get(n)
        if d is not None:
            cp = d["cp"]
            self.etat.setText(
                _tr("Point critique n° %d — %s · %s · ρ = %.4f · ∇²ρ = %+.4f · E ≈ %.2f kcal/mol")
                % (n + 1, cp.kind, " · ".join(nom_atome(self.job["cluster"], i)
                                              for i in d["atomes"]),
                   cp.rho, cp.lap, 0.5 * float(cp.v_pot) * HARTREE_KCAL))

    def _selectionner_ligne(self, n: int) -> bool:
        """Sélectionne la ligne de ce point critique et l'amène sous les yeux. Rend False s'il n'y est pas."""
        self._remplissage = True
        try:
            for ligne in range(self.table.rowCount()):
                it = self.table.item(ligne, 0)
                if it is not None and it.data(Qt.UserRole) == n:
                    self.table.selectRow(ligne)
                    self.table.scrollToItem(self.table.item(ligne, 1),
                                            QAbstractItemView.PositionAtCenter)
                    return True
            return False
        finally:
            self._remplissage = False

    def _ligne_choisie(self):
        """Une ligne sélectionnée désigne son point critique dans la vue."""
        if self._remplissage:
            return
        ligne = self.table.currentRow()
        if not (0 <= ligne < self.table.rowCount()):
            return
        it = self.table.item(ligne, 0)
        if it is None:
            return
        n = it.data(Qt.UserRole)
        if n is not None:
            self.designer_cp(int(n), depuis_table=True)

    # ------------------------------------------------------------------ interne
    def _montre(self) -> Dict:
        return {k: cb.isChecked() for k, cb in self.cases.items()}

    def _case_changee(self, item):
        """Une case cochée dans le tableau masque ou remontre CE point critique."""
        if self._remplissage or item.column() != 0:
            return
        n = item.data(Qt.UserRole)
        if n is None:
            return
        if item.checkState() == Qt.Checked:
            self.caches.discard(int(n))
        else:
            self.caches.add(int(n))
        self._refaire()

    def _remplir_table(self, _m=None):
        """Toutes les grandeurs de chaque point critique, contacts ligand–site en tête.

        L'ÉNERGIE EST DONNÉE POUR TOUS. Elle suit Espinosa, E ≈ ½·V : la formule s'applique à tout
        point de liaison, et c'est son INTERPRÉTATION comme énergie d'interaction qui est réservée aux
        contacts à couche fermée. Ne rien écrire ailleurs laissait un tableau à trous où l'on croyait
        à un calcul manquant ; la colonne « type » dit ce qu'on regarde, et c'est au chercheur de
        savoir ce qu'il lit.

        LA COLONNE DES ATOMES est l'autre moitié de l'information : sans elle, le tableau donne des
        nombres sans sujet.
        """
        lignes = classer_cps(self.job)
        montre = self._montre()
        cl = self.job["cluster"]
        els = list(cl["els"])
        lig = np.asarray(cl["is_ligand"], bool)
        lab = list(cl.get("labels") or [])

        visibles = {n for n, _x, _c in (getattr(self.vue.mol, "numeros", None) or [])} \
            if False else None
        self._remplissage = True
        self.table.setRowCount(0)
        garde = []
        for d in lignes:
            cp, n = d["cp"], d["n"]
            if not montre.get(cp.kind, True):
                continue
            fam = d["famille"]
            if fam == "site" and not montre.get("cp_site", True):
                continue
            if fam == "interaction" and not montre.get("cp_interaction", True):
                continue
            if fam == "ligand" and not montre.get("cp_ligand", True):
                continue
            garde.append(d)
        self.table.setRowCount(len(garde))
        for ligne, d in enumerate(garde):
            cp, n = d["cp"], d["n"]
            case = QTableWidgetItem("")
            case.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
            case.setCheckState(Qt.Unchecked if n in self.caches else Qt.Checked)
            case.setData(Qt.UserRole, n)
            self.table.setItem(ligne, 0, case)
            noms = " · ".join(nom_atome(cl, i) for i in d["atomes"])
            e = "%.2f" % (0.5 * float(cp.v_pot) * HARTREE_KCAL)
            for col, txt in enumerate((str(n + 1), cp.kind, noms, "%.4f" % cp.rho,
                                       "%+.4f" % cp.lap, e), start=1):
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter if col == 3
                                    else Qt.AlignCenter)
                if d["famille"] == "interaction":
                    it.setBackground(QColor(232, 246, 236))
                self.table.setItem(ligne, col, it)
        self._remplissage = False

    def _refaire(self, *_a):
        if self.job is None:
            return
        try:
            m = molecule_du_graphe(self.job, self._montre(), caches=self.caches,
                                   actif=(self.cp_actif if self.cp_actif >= 0 else None))
        except Exception as e:
            self.etat.setText(_tr("Reconstruction impossible : %s") % tr_erreur(e))
            return
        # LA VUE NE DOIT PAS BOUGER quand on coche une case. `set_molecule` recadre, ce qui est juste
        # quand la molécule change — mais ici elle ne change pas, on ne fait qu'en montrer une part
        # différente, et perdre son angle à chaque clic rend le réglage inutilisable.
        cam = self.vue.cam
        # L'ANGLE AUSSI DOIT ÊTRE CONSERVÉ. Ce code lisait `cam.rot`, qui n'existe pas : le test
        # `hasattr` rendait toujours False, l'orientation n'était jamais reprise, et la vue
        # retrouvait son angle par défaut à chaque case cochée. On ne s'en apercevait pas tout de
        # suite parce que le zoom et le centrage, eux, étaient bien repris. L'orientation s'appelle
        # `angles`.
        garde = (list(getattr(cam, "angles", [0.0, 0.0, 0.0])),
                 float(cam.zoom), tuple(cam.pan), np.array(cam.center, copy=True), float(cam.persp))
        self.vue.set_molecule(m)
        if self._vu_une_fois:
            try:
                cam.angles = list(garde[0])
                cam.zoom, cam.pan = garde[1], list(garde[2])
                cam.center, cam.persp = garde[3], garde[4]
            except Exception:
                pass
        self._vu_une_fois = True
        self._remplir_table(m)
        self.etiquettes.atomes = list(getattr(m, "numeros_atomes", []) or [])
        self.etiquettes.numeros = list(getattr(m, "numeros", []) or []) \
            if self.cases["numeros"].isChecked() else []
        self.etiquettes.points = list(getattr(m, "residus", []) or [])
        self.etiquettes.update()
        site_h, cap = hydrogenes_du_site(self.job["cluster"])
        mot = ""
        if site_h == 0:
            mot = (_tr("  Le site ne porte aucun hydrogène : les structures cristallographiques n'en "
                   "contiennent presque jamais, les rayons X ne les voyant pas. Les %d seuls présents "
                   "ferment les liaisons coupées au bord de la région QM.") % cap)
        self.etat.setText(_tr("%d objets affichés, %d traits.%s\nTourne avec le bouton gauche, zoome à la "
                          "molette.") % (len(m.atoms), len(m.bonds), mot))

    def _cartes_sous_cet_angle(self):
        """Refait les cartes de densité et de laplacien dans le plan de l'écran."""
        if self.job is None:
            return
        P = np.asarray(self.job["cluster"]["xyz"], float)
        plan = plan_depuis_camera(self.vue.cam, P.mean(axis=0))
        self.b_cartes.setEnabled(False)
        self.etat.setText("cartes en cours de production sous cet angle…")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        try:
            faites = refaire_cartes(self.dossier, plan)
            self.etat.setText(_tr("cartes refaites : %s") % ", ".join(sorted(faites)) if faites
                              else _tr("aucune carte produite"))
        except Exception as e:
            QMessageBox.warning(self, "Cartes", _tr("Les cartes n'ont pas pu être refaites :\n%s") % tr_erreur(e))
        self.b_cartes.setEnabled(True)

    def _figer_angle(self):
        """Refait la figure 2D sous l'angle courant, dans le dossier de la pose."""
        if self.job is None:
            return
        P = np.asarray(self.job["cluster"]["xyz"], float)
        self.plan = plan_depuis_camera(self.vue.cam, P.mean(axis=0))
        self.b_angle.setEnabled(False)
        self.etat.setText("Figure en cours de production sous cet angle…")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        try:
            chemin = refaire_graphe(self.dossier, plan=self.plan,
                                    opts=self.job.get("opts"))
        except Exception as e:
            chemin = None
            QMessageBox.warning(self, "Figure", _tr("La figure n'a pas pu être refaite :\n%s") % tr_erreur(e))
        self.b_angle.setEnabled(True)
        if chemin:
            self.etat.setText(_tr("Figure refaite sous cet angle :\n%s") % chemin)


class FenetreGraphe3D(QDialog):
    """Le panneau dans une fenêtre, pour l'ouvrir à part."""

    def __init__(self, parent, dossier, titre="Graphe QTAIM en 3D"):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.resize(1320, 820)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.panneau = Graphe3D(self, dossier, titre)
        lay.addWidget(self.panneau)


def refaire_cartes(dossier, plan) -> Dict[str, str]:
    """Reproduit les cartes de densité et de laplacien dans un plan imposé.

    Une carte est une COUPE : ce qu'on y voit dépend entièrement du plan. Il était choisi par le
    premier contact de la liste, ce qui est un choix défendable mais aveugle — rien ne dit que ce
    contact soit celui dont on veut parler, ni que son plan montre le reste.
    """
    d = Path(dossier)
    job = charger_job(d)
    if job is None:
        raise RuntimeError(_tr("aucun travail de figures dans %s") % d)
    job = dict(job)
    job["dir"] = str(d)
    job["want"] = ["densite", "laplacien"]
    job["plane"] = plan
    job["plane_impose"] = True
    cible = d / "figures_job_cartes.pkl"
    with open(cible, "wb") as f:
        pickle.dump(job, f, protocol=4)
    from lilian.dock.qtaimmm_run import _run_figure_process
    code, sortie = _run_figure_process(cible)
    if sortie and sortie.get("figures"):
        return {k: v for k, v in sortie["figures"].items() if v}
    if sortie and sortie.get("echecs"):
        raise RuntimeError(str(sortie["echecs"][0][1])[:300])
    from lilian.md.run import exit_reason
    raise RuntimeError(_tr("le processus des figures s'est arrêté (code %s).%s")
                       % (code, exit_reason(code) or ""))


#: À quel groupe de travail appartient chaque figure. Refaire une figure demande de relancer son
#: groupe — c'est la découpe du processus de figures, faite pour qu'un incident sur la plus coûteuse
#: n'emporte pas les autres.
GROUPE_DE = {"graphe": "graphe", "barres": "graphe", "correlation": "graphe",
             "surface": "surface",
             "densite": "cartes", "laplacien": "cartes", "deformation": "cartes",
             "nci": "nci"}

#: Nom du fichier produit par chaque figure, pour le retrouver après coup.
FICHIER_DE = {"graphe": "graphe_qtaim.png", "barres": "contacts_barres.png",
              "correlation": "correlation_rho_energie.png", "surface": "surface_densite.png",
              "densite": "carte_densite.png", "laplacien": "carte_laplacien.png",
              "deformation": "carte_deformation.png", "nci": "diagramme_nci.png"}


def refaire_figure(dossier, cle: str, opts: Optional[dict] = None, plan=None) -> Optional[str]:
    """Reproduit UNE figure d'une pose avec ses propres réglages.

    `refaire_graphe` ne savait refaire que le graphe, et le bouton « personnaliser » n'ouvrait que
    les réglages du graphe : les huit autres figures n'étaient pas reprenables du tout. Celle-ci
    prend la clé de la figure, dépose ses réglages dans `fig_opts` et relance le groupe de travail
    auquel elle appartient — le même processus séparé que la campagne, pour la même raison.
    """
    d = Path(dossier)
    job = charger_job(d)
    if job is None:
        raise RuntimeError(_tr("aucun travail de figures dans %s") % d)
    job = dict(job)
    job["dir"] = str(d)
    job["want"] = [cle]
    if plan is not None:
        job["plane"] = plan
    reglages = dict(job.get("fig_opts") or {})
    if opts is not None:
        reglages[cle] = dict(opts)
        # Le graphe garde AUSSI son ancien emplacement : un travail relu par une version précédente
        # doit continuer d'y trouver ses réglages.
        if cle == "graphe":
            job["opts"] = dict(opts)
    job["fig_opts"] = reglages
    cible = d / ("figures_job_%s.pkl" % cle)
    with open(cible, "wb") as f:
        pickle.dump(job, f, protocol=4)
    from lilian.dock.qtaimmm_run import _run_figure_process
    code, sortie = _run_figure_process(cible)
    if sortie and sortie.get("figures", {}).get(cle):
        return sortie["figures"][cle]
    if sortie and sortie.get("echecs"):
        raise RuntimeError(str(sortie["echecs"][0][1])[:300])
    from lilian.md.run import exit_reason
    raise RuntimeError(_tr("le processus des figures s'est arrêté (code %s).%s")
                       % (code, exit_reason(code) or ""))


def reglages_enregistres(dossier, cle: str) -> dict:
    """Les réglages avec lesquels cette figure a été produite la dernière fois.

    Rouvrir le panneau sur les valeurs par défaut alors qu'on vient de régler la figure est le
    meilleur moyen de défaire son propre travail sans s'en apercevoir.
    """
    job = charger_job(Path(dossier))
    if job is None:
        return {}
    if cle == "graphe":
        base = dict(job.get("opts") or {})
        base.update((job.get("fig_opts") or {}).get("graphe") or {})
        return base
    return dict((job.get("fig_opts") or {}).get(cle) or {})


def refaire_graphe(dossier, plan=None, opts=None) -> Optional[str]:
    """Reproduit le graphe 2D d'une pose, sous un autre angle ou avec d'autres options.

    Passe par le même processus séparé que la campagne : ce qui fait tomber le système en produisant
    une figure le ferait tomber ici aussi, et il n'y a aucune raison d'exposer la fenêtre à cela.
    """
    d = Path(dossier)
    job = charger_job(d)
    if job is None:
        raise RuntimeError(_tr("aucun travail de figures dans %s") % d)
    job = dict(job)
    job["dir"] = str(d)
    job["want"] = ["graphe"]
    if plan is not None:
        job["plane"] = plan
    if opts is not None:
        job["opts"] = dict(opts)
    cible = d / "figures_job_graphe.pkl"
    with open(cible, "wb") as f:
        pickle.dump(job, f, protocol=4)
    from lilian.dock.qtaimmm_run import _run_figure_process
    code, sortie = _run_figure_process(cible)
    if sortie and sortie.get("figures", {}).get("graphe"):
        return sortie["figures"]["graphe"]
    if sortie and sortie.get("echecs"):
        raise RuntimeError(str(sortie["echecs"][0][1])[:300])
    from lilian.md.run import exit_reason
    raise RuntimeError(_tr("le processus des figures s'est arrêté (code %s).%s")
                       % (code, exit_reason(code) or ""))
