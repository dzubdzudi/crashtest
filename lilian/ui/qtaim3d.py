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

import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView,
                               QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from lilian.chem.molecule import Atom, Bond, Molecule
from lilian.dock.qtaimmm_figs import CP_COLORS, GREEN_EL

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
R_CP = 0.11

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


def molecule_du_graphe(job: Dict, montre: Dict) -> Molecule:
    """Bâtit une molécule ordinaire qui REPRÉSENTE le graphe QTAIM.

    Les noyaux sont de vrais atomes, pour que le moteur leur donne leurs rayons et leurs liaisons. Les
    points critiques sont des atomes fictifs d'hélium — un élément absent de toute région QM d'intérêt
    biologique, donc jamais confondu — dont la couleur est imposée atome par atome.
    """
    cl = job["cluster"]
    P = np.asarray(cl["xyz"], float)
    els = list(cl["els"])
    lig = np.asarray(cl["is_ligand"], bool)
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
        a = Atom(el=el, x=float(p[0]), y=float(p[1]), z=float(p[2]))
        if not lig[i]:
            # Le site reprend le vert de la figure 2D : les deux images parlent alors la même langue.
            a.col3 = GREEN_EL.get(el, (150, 170, 150))
        index[i] = len(m.atoms)
        m.atoms.append(a)
    # Le squelette : les liaisons de la chimie, pas les chemins de liaison. Même raison qu'en 2D.
    if montre.get("squelette", True):
        from lilian.dock.qtaimmm_figs import _covalent_pairs
        for a, b in _covalent_pairs(P, els):
            if a in index and b in index and bool(lig[a]) == bool(lig[b]):
                m.bonds.append(Bond(a=index[a], b=index[b], order=1))
    # Les points critiques.
    cps = job.get("cps") or []
    pos_cp = {}
    numeros = []
    for n, cp in enumerate(cps):
        if not montre.get(cp.kind, True):
            continue
        numeros.append((n + 1, np.asarray(cp.pos, float), CP_COLORS.get(cp.kind, (120, 120, 120))))
        p = np.asarray(cp.pos, float)
        a = Atom(el="He", x=float(p[0]), y=float(p[1]), z=float(p[2]))
        a.col3 = CP_COLORS.get(cp.kind, (120, 120, 120))
        a.r3 = R_CP
        pos_cp[n] = len(m.atoms)
        m.atoms.append(a)
    # Les contacts ligand–site, en passant par leur point critique quand il est montré.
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
    # PASTILLES DE RÉSIDU. Une grosse boule verte au milieu des atomes d'un résidu, reliée à chacun
    # d'eux : on sait alors de quel acide aminé on parle sans suivre les traits un par un. Son nom est
    # écrit par-dessus la vue, dans la fenêtre, et non dans le moteur 3D.
    m.residus = []
    m.numeros = numeros
    if montre.get("residus", True) and montre.get("site", True):
        for nom, membres in residus_du_site(cl).items():
            membres = [i for i in membres if i in index]
            if not membres:
                continue
            c = P[membres].mean(axis=0)
            # DÉCALÉE HORS DU RÉSIDU, et reliée par UN SEUL TRAIT. Posée au barycentre et reliée à
            # chacun de ses atomes, elle faisait un éventail de traits au milieu de la molécule : on
            # ne voyait plus que lui. On l'écarte le long de la direction qui s'éloigne le plus du
            # reste de la région QM, et on ne garde qu'un trait, vers l'atome dont elle est la plus
            # proche. La pastille devient une étiquette posée à côté, ce qu'elle est.
            vers = c - P.mean(axis=0)
            n = float(np.linalg.norm(vers))
            c = c + (vers / n) * 1.9 if n > 1e-6 else c
            a = Atom(el="He", x=float(c[0]), y=float(c[1]), z=float(c[2]))
            a.col3 = (70, 150, 90)
            a.r3 = R_RESIDU
            k = len(m.atoms)
            m.atoms.append(a)
            proche = min(membres, key=lambda i: float(np.linalg.norm(P[i] - c)))
            m.bonds.append(Bond(a=k, b=index[proche], order=1))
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
        if not self.points and not self.numeros:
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


class Graphe3D(QDialog):
    """La fenêtre : la vue à droite, ce qu'on montre à gauche."""

    def __init__(self, parent, dossier, titre="Graphe QTAIM en 3D"):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.resize(1180, 760)
        self.dossier = Path(dossier)
        self.job = charger_job(dossier)
        self.plan = None
        self._vu_une_fois = False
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
                         ("numeros", "Numéros des points critiques")):
            cb = QCheckBox(nom)
            # Les numéros sont décochés au départ : il y en a autant que de points critiques, et sur
            # une région QM un peu grande ils couvrent la vue. On les allume pour lire le tableau.
            cb.setChecked(cle != "numeros")
            cb.toggled.connect(self._refaire)
            self.cases[cle] = cb
            gauche.addWidget(cb)
        # TABLEAU DES POINTS CRITIQUES. Le numéro écrit dans la vue ne vaut que s'il renvoie quelque
        # part : c'est ici. Cliquer une ligne ne change pas la vue — on lit, on compare, on revient.
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["n°", "type", "ρ", "∇²ρ", "E (kcal/mol)"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.setMinimumHeight(220)
        gauche.addWidget(QLabel("<b>Points critiques affichés</b>"))
        gauche.addWidget(self.table, 1)
        self.b_angle = QPushButton("Refaire la figure 2D sous cet angle")
        self.b_angle.setStyleSheet("QPushButton{background:#1f7a3f;color:white;font-weight:600;"
                                   "padding:7px;border-radius:5px}")
        self.b_angle.clicked.connect(self._figer_angle)
        gauche.addWidget(self.b_angle)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#7A8294")
        gauche.addWidget(self.etat)
        boite = QWidget()
        boite.setLayout(gauche)
        boite.setFixedWidth(330)
        lay.addWidget(boite)
        from lilian.ui.view3d import View3D
        self.vue = View3D(QColor(255, 255, 255))
        lay.addWidget(self.vue, 1)
        self.etiquettes = Etiquettes(self.vue, self.vue)
        self.etiquettes.setGeometry(self.vue.rect())
        self.vue.installEventFilter(self)
        if self.job is None:
            self.etat.setText("Aucun travail de figures trouvé dans ce dossier : la région QM ne peut "
                              "pas être reconstruite.")
            self.b_angle.setEnabled(False)
        else:
            self._refaire()

    def eventFilter(self, obj, ev):
        """Le calque des noms suit la taille de la vue, et se repeint quand elle tourne."""
        from PySide6.QtCore import QEvent
        if obj is self.vue:
            if ev.type() == QEvent.Resize:
                self.etiquettes.setGeometry(self.vue.rect())
            if ev.type() in (QEvent.Paint, QEvent.Resize):
                self.etiquettes.update()
        return False

    # ------------------------------------------------------------------ interne
    def _montre(self) -> Dict:
        return {k: cb.isChecked() for k, cb in self.cases.items()}

    def _remplir_table(self, m):
        """Les grandeurs de chaque point critique affiché, dans l'ordre de leurs numéros.

        L'énergie suit Espinosa : E ≈ ½·V, en kcal/mol. Elle n'a de sens que pour un contact non
        liant — c'est pour cela qu'on la laisse vide ailleurs plutôt que d'écrire un nombre qui
        n'en a pas.
        """
        nums = list(getattr(m, "numeros", []) or [])
        cps = self.job.get("cps") or []
        liants = {int(c["cp"]) for c in (self.job.get("iface") or [])}
        self.table.setRowCount(len(nums))
        for ligne, (num, _xyz, _col) in enumerate(nums):
            cp = cps[num - 1]
            e = ""
            if (num - 1) in liants:
                e = "%.2f" % (0.5 * float(cp.v_pot) * 627.5094740631)
            for col, txt in enumerate((str(num), cp.kind, "%.4f" % cp.rho, "%+.4f" % cp.lap, e)):
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(ligne, col, it)

    def _refaire(self, *_a):
        if self.job is None:
            return
        try:
            m = molecule_du_graphe(self.job, self._montre())
        except Exception as e:
            self.etat.setText("Reconstruction impossible : %s" % e)
            return
        # LA VUE NE DOIT PAS BOUGER quand on coche une case. `set_molecule` recadre, ce qui est juste
        # quand la molécule change — mais ici elle ne change pas, on ne fait qu'en montrer une part
        # différente, et perdre son angle à chaque clic rend le réglage inutilisable.
        cam = self.vue.cam
        garde = (np.array(cam.rot, copy=True) if hasattr(cam, "rot") else None,
                 float(cam.zoom), tuple(cam.pan), np.array(cam.center, copy=True), float(cam.persp))
        self.vue.set_molecule(m)
        if self._vu_une_fois:
            try:
                if garde[0] is not None:
                    cam.rot = garde[0]
                cam.zoom, cam.pan = garde[1], list(garde[2])
                cam.center, cam.persp = garde[3], garde[4]
            except Exception:
                pass
        self._vu_une_fois = True
        self._remplir_table(m)
        self.etiquettes.numeros = list(getattr(m, "numeros", []) or []) \
            if self.cases["numeros"].isChecked() else []
        self.etiquettes.points = list(getattr(m, "residus", []) or [])
        self.etiquettes.update()
        site_h, cap = hydrogenes_du_site(self.job["cluster"])
        mot = ""
        if site_h == 0:
            mot = ("  Le site ne porte aucun hydrogène : les structures cristallographiques n'en "
                   "contiennent presque jamais, les rayons X ne les voyant pas. Les %d seuls présents "
                   "ferment les liaisons coupées au bord de la région QM." % cap)
        self.etat.setText("%d objets affichés, %d traits.%s\nTourne avec le bouton gauche, zoome à la "
                          "molette." % (len(m.atoms), len(m.bonds), mot))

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
            QMessageBox.warning(self, "Figure", "La figure n'a pas pu être refaite :\n%s" % e)
        self.b_angle.setEnabled(True)
        if chemin:
            self.etat.setText("Figure refaite sous cet angle :\n%s" % chemin)


def refaire_graphe(dossier, plan=None, opts=None) -> Optional[str]:
    """Reproduit le graphe 2D d'une pose, sous un autre angle ou avec d'autres options.

    Passe par le même processus séparé que la campagne : ce qui fait tomber le système en produisant
    une figure le ferait tomber ici aussi, et il n'y a aucune raison d'exposer la fenêtre à cela.
    """
    d = Path(dossier)
    job = charger_job(d)
    if job is None:
        raise RuntimeError("aucun travail de figures dans %s" % d)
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
    raise RuntimeError("le processus des figures s'est arrêté (code %s).%s"
                       % (code, exit_reason(code) or ""))
