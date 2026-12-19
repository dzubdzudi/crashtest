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
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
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

#: Rayon du pseudo-atome qui porte un point critique, en ångströms. Nettement plus petit qu'un noyau :
#: un point critique n'est pas un atome, et la figure ne doit pas laisser croire le contraire.
R_CP = 0.14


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
    for n, cp in enumerate(cps):
        if not montre.get(cp.kind, True):
            continue
        p = np.asarray(cp.pos, float)
        a = Atom(el="He", x=float(p[0]), y=float(p[1]), z=float(p[2]))
        a.col3 = CP_COLORS.get(cp.kind, (120, 120, 120))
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
    return m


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


class Graphe3D(QDialog):
    """La fenêtre : la vue à droite, ce qu'on montre à gauche."""

    def __init__(self, parent, dossier, titre="Graphe QTAIM en 3D"):
        super().__init__(parent)
        self.setWindowTitle(titre)
        self.resize(1180, 760)
        self.dossier = Path(dossier)
        self.job = charger_job(dossier)
        self.plan = None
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
                         ("contacts", "Contacts ligand–site")):
            cb = QCheckBox(nom)
            cb.setChecked(True)
            cb.toggled.connect(self._refaire)
            self.cases[cle] = cb
            gauche.addWidget(cb)
        gauche.addStretch(1)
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
        if self.job is None:
            self.etat.setText("Aucun travail de figures trouvé dans ce dossier : la région QM ne peut "
                              "pas être reconstruite.")
            self.b_angle.setEnabled(False)
        else:
            self._refaire()

    # ------------------------------------------------------------------ interne
    def _montre(self) -> Dict:
        return {k: cb.isChecked() for k, cb in self.cases.items()}

    def _refaire(self, *_a):
        if self.job is None:
            return
        try:
            m = molecule_du_graphe(self.job, self._montre())
        except Exception as e:
            self.etat.setText("Reconstruction impossible : %s" % e)
            return
        self.vue.set_molecule(m)
        self.etat.setText("%d atomes affichés, %d liaisons. Tourne avec le bouton gauche, zoome à la "
                          "molette." % (len(m.atoms), len(m.bonds)))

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
