"""Panneau « Dock » : AutoDock Vina (simple, détaillé, plusieurs cibles), métalloprotéines (métaux conservés + contacts), redocking."""
import tempfile
import time
import traceback
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
from PySide6.QtCore import Qt, Signal, QThread
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHeaderView, QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QScrollArea, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from lilian.chem import rdkit_bridge as rb
from lilian.dock import run as dockrun
from lilian.dock.run import write_complex_pdb
from lilian.engines import manager
from lilian.ui import panes
from lilian.ui.cartoon import CartoonView
from lilian.ui.interactions_view import InteractionsView

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr_journal(s) -> str:
    """Traduit une LIGNE DE JOURNAL avant de l'afficher.

    Les moteurs écrivent leurs messages en français, depuis une centaine d'endroits répartis dans
    `screen/`, `dock/`, `qm/` et `nmr/`. Les traduire un par un demanderait de toucher chacun de ces
    endroits, et le prochain message ajouté serait de nouveau en français sans que rien ne le
    signale. Ils convergent tous ici, au moment d'être affichés : un seul point à traduire, et ce
    qui s'y ajoutera plus tard passera par le même chemin. Les parties variables — un nombre, un nom
    de molécule, un chemin — traversent intactes, la traduction ne portant que sur les morceaux
    connus.
    """
    from lilian.traduction import tr_riche
    return tr_riche(str(s)) or str(s)


def _tr(s: str) -> str:
    """Traduit une chaîne de FORMAT avant que `%` ne la remplisse : le texte
    rempli est différent à chaque appel et ne peut pas figurer au dictionnaire."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


# (clé, étiquette) — les quatre mêmes sous-options pour les deux moteurs
MODES = [("simple", "AutoDock Vina — dock simple (un PDB + le ligand de l'éditeur)"),
         ("detail", "AutoDock Vina — dock poussé (on choisit ce qu'on garde de la structure)"),
         ("multi", "AutoDock Vina — une molécule sur plusieurs cibles"),
         ("redock", "AutoDock Vina — redocking (ligand co-cristallisé, RMSD)"),
         ("metal_simple", "smina (métalloprotéines) — dock simple"),
         ("metal_detail", "smina (métalloprotéines) — dock poussé"),
         ("metal_multi", "smina (métalloprotéines) — une molécule sur plusieurs cibles"),
         ("metal_redock", "smina (métalloprotéines) — redocking (RMSD)")]
DETAIL_MODES = ("detail", "multi", "metal_detail", "metal_multi")
REDOCK_MODES = ("redock", "metal_redock")
METAL_MODES = ("metal_simple", "metal_detail", "metal_multi", "metal_redock")
BLUE, MAGENTA = (40, 110, 240), (220, 40, 200)       # co-cristallisé = bleu ; redocké / pose = magenta

# Panneau volontairement petit et coloré : l'essentiel visible, le reste dans « Options… », les résultats dans leur
# propre fenêtre. Les couleurs servent à repérer d'un coup d'œil le bouton qui lance et celui qui arrête.
PANEL_CSS = ""        # le thème de l'application (lilian/ui/theme.py) fournit tous les styles


class DockThread(QThread):
    log = Signal(str)
    done = Signal(object)

    def __init__(self, workdir: Path, job: Dict):
        super().__init__()
        self.workdir, self.job, self._stop, self.holder = workdir, job, False, []

    def run(self):
        try:
            res = dockrun.run(self.workdir, self.job, self.log.emit, lambda: self._stop, self.holder)
        except Exception:
            res = {"ok": False, "error": traceback.format_exc()}
        if self._stop:
            res = {"ok": False, "error": "Docking arrêté."}
        self.done.emit(res)

    def stop(self):
        self._stop = True
        for p in list(self.holder):
            try:
                p.terminate()
            except Exception:
                pass


class DockPanel(QWidget):
    def __init__(self, get_mol: Callable, get_view: Callable, make_workdir: Callable, on_result: Optional[Callable] = None,
                 parent=None):
        super().__init__(parent)
        self.get_mol, self.get_view, self.make_workdir, self.on_result = get_mol, get_view, make_workdir, on_result
        self.result: Dict = {}
        self.rows: List[Dict] = []
        self._interactions: Optional[Dict] = None
        self._job_cache: Dict = {}
        self.thread: Optional[DockThread] = None
        self.res_buttons: List[QPushButton] = []
        self._build()
        self._mode_changed()

    # ------------------------------------------------------------ interface
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(4)
        self.setStyleSheet(PANEL_CSS)
        # Choix du moteur et du mode : deux colonnes dans un cadre — Vina à gauche, smina à droite — plutôt qu'une
        # liste déroulante de huit lignes. On voit d'un coup les deux moteurs, ce qui les distingue, et les quatre
        # façons de docker. `self.mode` reste une liste déroulante cachée : tout le reste du code s'y réfère.
        self.mode = QComboBox()
        for k, lab in MODES:
            self.mode.addItem(lab, k)
        self.mode.hide()
        self.mode.currentIndexChanged.connect(self._mode_changed)
        v.addWidget(self.mode)
        v.addWidget(self._engine_box())
        f = QFormLayout()
        row = QHBoxLayout()
        self.target = QLineEdit()
        self.target.setPlaceholderText("Code PDB (ex. 1IEP) ou fichier .pdb")
        b = QPushButton("…")
        b.setToolTip("Choisir un fichier .pdb local")
        b.clicked.connect(self._browse)
        row.addWidget(self.target, 1)
        row.addWidget(b)
        f.addRow("Cible(s)", row)
        self.example = QLabel("plusieurs cibles : séparées par « ; »")
        self.example.setStyleSheet("color:#4a4a55;font-size:11px;")
        self.target.setToolTip("Code PDB (téléchargé depuis RCSB) ou chemin d'un fichier .pdb local. "
                               "Plusieurs cibles : AB1C; 2FAS; E1FS")
        self.exh = QSpinBox(); self.exh.setRange(1, 100); self.exh.setValue(8)
        self.exh.setToolTip("Exhaustiveness : 8 par défaut ; jusqu'à 100 pour un échantillonnage plus poussé (plus lent)")
        self.box = QDoubleSpinBox(); self.box.setRange(8, 60); self.box.setValue(20); self.box.setSuffix(" Å")
        self.box.setToolTip("Taille de la boîte autour du ligand co-cristallisé (détecté automatiquement)")
        self.npose = QSpinBox(); self.npose.setRange(1, 30); self.npose.setValue(9)
        self.seed = QLineEdit(); self.seed.setPlaceholderText("vide = aléatoire (notée ensuite dans le code)")
        grid = QHBoxLayout()
        grid.setSpacing(6)
        for lab, wdg in (("Exhaust.", self.exh), ("Boîte", self.box), ("Poses", self.npose)):
            cell = QVBoxLayout()
            cell.setSpacing(1)
            q = QLabel(lab)
            q.setStyleSheet("font-size:11px;color:#3a3a45;")
            cell.addWidget(q)
            cell.addWidget(wdg)
            grid.addLayout(cell)
        cell = QVBoxLayout()
        cell.setSpacing(1)
        q = QLabel("Graine")
        q.setStyleSheet("font-size:11px;color:#3a3a45;")
        self.seed.setPlaceholderText("aléatoire")
        cell.addWidget(q)
        cell.addWidget(self.seed)
        grid.addLayout(cell, 1)
        f.addRow(self.example)
        v.addLayout(f)
        v.addLayout(grid)
        self.adv = QGroupBox("Options avancées")
        af = QFormLayout(self.adv)
        self.water = QCheckBox("Garder l'eau cristallographique")
        mrow = QHBoxLayout()
        self.metal_boxes = {}
        for m in dockrun.METAL_CHOICES:
            c = QCheckBox(m)
            self.metal_boxes[m] = c
            mrow.addWidget(c)
        self.ph = QDoubleSpinBox(); self.ph.setRange(0, 14); self.ph.setValue(7.4); self.ph.setSingleStep(0.1)
        self.chains = QLineEdit(); self.chains.setPlaceholderText("toutes (ex. A,B)")
        self.resn = QLineEdit(); self.resn.setPlaceholderText("auto (ex. STI)")
        self.score = QComboBox(); self.score.addItems(["vina", "vinardo"])
        self.erange = QSpinBox(); self.erange.setRange(1, 10); self.erange.setValue(3)
        self.ctr = QLineEdit(); self.ctr.setPlaceholderText("auto — ou x;y;z (Å)")
        self.cpu = QSpinBox(); self.cpu.setRange(1, 64); self.cpu.setValue(4)
        # « dock poussé » : ce qu'on garde de la structure d'origine
        self.cofactors = QCheckBox("Garder les cofacteurs (hème, NAD, FAD… : tout HETATM qui n'est ni solvant ni ion)")
        self.file_h = QCheckBox("Garder les hydrogènes présents dans le fichier (sinon PDBFixer les remet au pH choisi)")
        self.add_atoms = QCheckBox("Compléter les atomes manquants des résidus")
        self.add_atoms.setChecked(True)
        self.loops = QCheckBox("Reconstruire les résidus manquants (boucles) — à utiliser en connaissance de cause")
        self.altloc = QLineEdit(); self.altloc.setPlaceholderText("A")
        self.altloc.setToolTip("Conformation alternative à garder quand le cristal en propose plusieurs")
        self.drop = QLineEdit()
        self.drop.setPlaceholderText("ex. NAG, SO4, ou GLU286A — séparés par des virgules")
        self.drop.setToolTip("Résidus à retirer du récepteur, par nom (NAG) ou par résidu précis (GLU286A)")
        af.addRow(self.water)
        af.addRow("Métaux conservés", mrow)
        af.addRow("pH de protonation", self.ph)
        af.addRow("Chaînes gardées", self.chains)
        af.addRow("Résidu du ligand", self.resn)
        af.addRow("Fonction de score", self.score)
        af.addRow("Plage d'énergie", self.erange)
        af.addRow("Centre de boîte", self.ctr)
        af.addRow("Cœurs", self.cpu)
        af.addRow(self.cofactors)
        af.addRow(self.file_h)
        af.addRow(self.add_atoms)
        af.addRow(self.loops)
        af.addRow("Altloc gardée", self.altloc)
        af.addRow("Résidus retirés", self.drop)
        # Mode métalloprotéine : smina + terme de coordination
        self.metal_box = QGroupBox("Métalloprotéines (smina) — terme de coordination")
        mf = QFormLayout(self.metal_box)
        self.metal_term = QCheckBox("Ajouter le terme de coordination métal–donneur")
        self.metal_term.setChecked(True)
        self.metal_base = QComboBox()
        self.metal_base.addItem("Vina (poids d'origine)", "vina")
        self.metal_base.addItem("Vinardo (reparamétrée)", "vinardo")
        self.metal_w = QDoubleSpinBox(); self.metal_w.setRange(-5.0, 0.0); self.metal_w.setDecimals(2)
        self.metal_w.setSingleStep(0.1); self.metal_w.setValue(-0.5); self.metal_w.setSuffix(" kcal/mol")
        self.metal_d = QDoubleSpinBox(); self.metal_d.setRange(1.5, 3.5); self.metal_d.setDecimals(2)
        self.metal_d.setSingleStep(0.05); self.metal_d.setValue(2.05); self.metal_d.setSuffix(" Å")
        self.metal_d.setToolTip("Distance métal–donneur où le terme est maximal (distance de coordination visée)")
        self.metal_width = QDoubleSpinBox(); self.metal_width.setRange(0.1, 1.5); self.metal_width.setDecimals(2)
        self.metal_width.setSingleStep(0.05); self.metal_width.setValue(0.4); self.metal_width.setSuffix(" Å")
        mf.addRow(self.metal_term)
        mf.addRow("Fonction de base", self.metal_base)
        mf.addRow("Poids par contact idéal", self.metal_w)
        mf.addRow("Distance visée", self.metal_d)
        mf.addRow("Largeur", self.metal_width)
        warn = QLabel("smina lit directement le .pdb et le .sdf (pas de conversion PDBQT, pas de Meeko). La boîte est "
                      "centrée sur le métal conservé. <b>Le poids est un choix de Lilian, pas un paramètre publié</b> : "
                      "le tableau affiche à côté le score de la fonction de base seule, pour que tu voies ce que le "
                      "terme a changé.")
        warn.setWordWrap(True)
        warn.setTextFormat(Qt.RichText)
        mf.addRow(warn)
        # Redocking : on peut repartir d'un code de calcul (reproductibilité totale)
        self.redock_box = QGroupBox("Redocking : reprendre un calcul à l'identique")
        rf = QFormLayout(self.redock_box)
        self.redock_code = QLineEdit()
        self.redock_code.setPlaceholderText("colle ici un code LIL1,VINA,… (ou LIL1,MDOCK,…) puis « Reprendre »")
        b_apply = QPushButton("Reprendre ce code")
        b_apply.clicked.connect(self._apply_pasted_code)
        self.redock_engine = QComboBox()
        self.redock_engine.addItem("AutoDock Vina", "vina")
        self.redock_engine.addItem("smina (métalloprotéines)", "smina")
        rf.addRow("Moteur", self.redock_engine)
        rf.addRow("Code de calcul", self.redock_code)
        rf.addRow(b_apply)
        rf.addRow(QLabel("Le code contient la graine, la boîte, le pH, les métaux gardés et tout le reste : "
                         "en le reprenant, le calcul est strictement reproductible."))
        row2 = QHBoxLayout()
        row2.setSpacing(4)
        self.b_run = QPushButton("▶ Lancer"); self.b_run.setObjectName("go"); self.b_run.clicked.connect(self.start)
        self.b_stop = QPushButton("■"); self.b_stop.setObjectName("stop"); self.b_stop.setEnabled(False)
        self.b_new = QPushButton("Nouveau docking")
        self.b_new.setToolTip("Revenir au choix du moteur et du type de docking.")
        self.b_new.clicked.connect(self._new_run)
        self.b_new.hide()
        self.b_stop.setToolTip("Arrêter le calcul en cours")
        self.b_stop.clicked.connect(self._stop)
        self.b_opts = QPushButton("⚙ Options…"); self.b_opts.setToolTip("Préparation du récepteur, métaux, score, "
                                                                        "métalloprotéines, redocking")
        self.b_opts.clicked.connect(self._open_options)
        self.b_code = QPushButton("Code"); self.b_code.setToolTip("Code de calcul (reproductibilité)")
        self.b_code.clicked.connect(self._show_code)
        self.bar = QProgressBar(); self.bar.setRange(0, 0); self.bar.hide()
        row2.addWidget(self.b_run, 1); row2.addWidget(self.b_new); row2.addWidget(self.b_stop); row2.addWidget(self.b_opts)
        row2.addWidget(self.b_code); row2.addWidget(self.bar, 1)
        v.addLayout(row2)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        self.lbl.setObjectName("status")
        v.addWidget(self.lbl)
        self.res_box = QGroupBox("Résultats")
        self.res_box.setObjectName("res")
        rl = QVBoxLayout(self.res_box)
        rl.setContentsMargins(6, 4, 6, 6)
        rl.setSpacing(4)
        self.res_lbl = QLabel("—")
        self.res_lbl.setWordWrap(True)
        rl.addWidget(self.res_lbl)
        self.redock_rmsd = QLabel()
        self.redock_rmsd.setWordWrap(True)
        self.redock_rmsd.setTextFormat(Qt.RichText)
        self.redock_rmsd.hide()
        rl.addWidget(self.redock_rmsd)
        self.b_super = QPushButton("Superposition : pose calculée vs ligand co-cristallisé")
        self.b_super.setToolTip("Les deux ligands superposés, avec un code couleur, et l'image enregistrable "
                                "en 600 dpi.")
        self.b_super.clicked.connect(self._show_superposition)
        self.b_super.hide()
        rl.addWidget(self.b_super)
        g1 = QHBoxLayout()
        g1.setSpacing(4)
        for txt, tip, fn in (("Poses et interactions", "Tableau des poses à gauche, diagramme des interactions à "
                                                      "droite : un clic sur une pose met les deux à jour",
                              self._open_results),
                             ("Code", "Code de reproductibilité de ce docking : centre de la boîte, "
                                      "empreinte du ligand de départ, et tous les réglages",
                              self._show_code)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            g1.addWidget(b)
            self.res_buttons.append(b)
        rl.addLayout(g1)
        # Sélecteur de cible : en docking multicible, rien n'indiquait comment passer d'une protéine à
        # l'autre. Les lignes de toutes les cibles étaient bien dans le tableau, mais mélangées et sans
        # repère. On choisit maintenant la cible ici, et le tableau, la vue 3D et le diagramme suivent.
        trow = QHBoxLayout()
        self.tgt_lbl = QLabel("Cible :")
        self.tgt_pick = QComboBox()
        self.tgt_pick.currentIndexChanged.connect(self._target_changed)
        trow.addWidget(self.tgt_lbl)
        trow.addWidget(self.tgt_pick, 1)
        self.tgt_row = QWidget()
        self.tgt_row.setLayout(trow)
        self.tgt_row.hide()
        rl.addWidget(self.tgt_row)
        g2 = QHBoxLayout()
        g2.setSpacing(4)
        for txt, tip, fn in (("Tableau en CSV", "Enregistrer le tableau des poses (scores, RMSD, interactions) "
                                                "en CSV, ouvrable dans un tableur", self._save_csv),
                             ("RMSD des poses", "Matrice des RMSD entre les poses : dit si le moteur a trouvé un "
                                                "seul mode de liaison ou plusieurs", self._pose_rmsd),
                             ("Meilleure pose + protéine (.pdb)",
                              "Enregistre un seul fichier .pdb contenant la protéine préparée ET la meilleure "
                              "pose du ligand : utilisable tel quel dans un autre logiciel, ou comme point de "
                              "départ d'une dynamique moléculaire", self._save_complex),
                             ("Files…",
                              "Tous les fichiers produits par ce docking : récepteur préparé, PDBQT, "
                              "poses, journal, résumé. De quoi refaire ou vérifier le calcul ailleurs",
                              self._ouvrir_fichiers)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            g2.addWidget(b)
            self.res_buttons.append(b)
        rl.addLayout(g2)
        self.res_box.setEnabled(False)
        v.addWidget(self.res_box)
        self.log = QPlainTextEdit(); self.log.setReadOnly(True); self.log.setMinimumHeight(48)
        self.log.setObjectName("journal")
        self.log.setToolTip("Journal du calcul (sortie de PDBFixer, Meeko, Vina ou smina)")
        v.addWidget(self.log)
        # La cible en ruban, sous le journal : la protéine entière dans l'éditeur 3D donnait un enchevêtrement de
        # traits. Ici on ne dessine que le chemin du squelette, et l'éditeur n'est pas touché.
        self.cartoon = CartoonView()
        self.cartoon.setMinimumHeight(150)
        self.cartoon.setToolTip("Cible en ruban : glisser pour tourner, molette pour zoomer. La pose choisie "
                                "apparaît en bâtons jaunes.")
        # Petit bouton posé en haut à gauche de la vue : enregistrer ce qu'on regarde, en modèle 3D ou en image.
        self.b_cart_save = QPushButton("Enregistrer", self.cartoon)
        self.b_cart_save.setToolTip("Modèle 3D .glb (s'ouvre dans PowerPoint, Word, l'explorateur Windows) "
                                    "ou image PNG 600 dpi.")
        self.b_cart_save.setStyleSheet("QPushButton{background:rgba(255,255,255,0.88);color:#1b2229;"
                                       "border:1px solid #9aa3b2;border-radius:5px;padding:2px 8px;font-size:11px}")
        self.b_cart_save.clicked.connect(self._save_cartoon)
        self.b_cart_save.move(8, 8)
        self.b_cart_save.raise_()
        v.addWidget(self.cartoon, 1)
        # Blocs à taille réglable : configuration, résultats, journal, vue de la cible. On glisse la poignée
        # pour donner de la place à ce qu'on regarde, et un double-clic la rend à sa place de départ.
        self.panes = panes.split_vertical(
            v, [self.res_box, self.log, self.cartoon], stretch=(0, 1, 3), minimums=(0, 0, 90))

        # ----- fenêtre des résultats : tableau des poses + interactions (hors du panneau, pour qu'il reste petit)
        self.res_dialog = QDialog(self)
        self.res_dialog.setWindowTitle("Docking — résultats")
        # La fenêtre des résultats prend TOUT l'écran disponible : neuf colonnes de tableau, le diagramme et
        # la vue en ruban ne tiennent pas dans une petite fenêtre, et 92 % laissait encore des éléments rognés.
        # La fenêtre ne doit JAMAIS dépasser l'écran : avec neuf colonnes, un diagramme et une vue 3D, la
        # taille minimale demandée par les widgets dépassait l'écran et Qt agrandissait la fenêtre en
        # conséquence. On borne donc la taille maximale, et le contenu défile à l'intérieur.
        _g = QApplication.primaryScreen().availableGeometry()
        self.res_dialog.resize(int(_g.width() * 0.96), int(_g.height() * 0.92))
        dv = QVBoxLayout(self.res_dialog)
        # Un seul écran : le tableau des poses à gauche, le diagramme à droite. Avant, les deux étaient dans des
        # onglets séparés, donc choisir une pose demandait d'ouvrir, cliquer, fermer, rouvrir l'autre onglet.
        self.tabs = QSplitter(Qt.Horizontal)
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        self.table = QTableWidget(0, 9)
        # En-têtes COURTS : les intitulés complets ne tenaient pas dans la largeur de la colonne et étaient
        # rognés au milieu (« ase (sans terme », « e métal et un do »), donc illisibles. Le libellé entier est
        # maintenant dans l'infobulle de l'en-tête, et les colonnes s'ajustent à leur contenu.
        heads = [("Cible", "Structure cible du docking"),
                 ("Pose", "Numéro de la pose, par score croissant"),
                 ("Score (kcal/mol)", "Score du moteur. Plus il est négatif, meilleur est l'ajustement."),
                 ("Score base", "Score sans le terme métal ajouté (référence de comparaison)"),
                 ("Écart entre poses", "Écarts quadratiques bornes basse et haute entre poses, renvoyés par "
                                       "le moteur. Ce N'EST PAS l'écart au ligand cristallographique."),
                 ("RMSD réf. sans H (Å)", "Écart quadratique à la pose cristallographique, atomes lourds. "
                                          "C'est LE résultat d'un redocking : sous 2 Å, le moteur retrouve "
                                          "la pose expérimentale."),
                 ("RMSD réf. avec H (Å)", "Le même écart, hydrogènes compris."),
                 ("Contacts métal", "Nombre de contacts avec un métal du site"),
                 ("Interactions", "Interactions détectées pour cette pose")]
        self.table.setHorizontalHeaderLabels([h for h, _ in heads])
        for c, (_h, tip) in enumerate(heads):
            self.table.horizontalHeaderItem(c).setToolTip(tip)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setMinimumSectionSize(60)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.itemSelectionChanged.connect(self._show_selected)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setWordWrap(False)
        pl.addWidget(QLabel("<b>Poses</b> — clique une ligne : le diagramme et la vue 3D suivent."))
        pl.addWidget(self.table)
        self.tabs.addWidget(page)
        self.inter = InteractionsView()
        self.tabs.addWidget(self.inter)
        # Le diagramme est la pièce importante de cet écran, et il était tassé dans un peu plus de la
        # moitié de la largeur. Le tableau des poses est donc fortement réduit — il garde ses neuf colonnes
        # et défile — pour laisser au diagramme à peu près le double de place. La poignée reste réglable.
        self.tabs.setStretchFactor(0, 1)
        self.tabs.setStretchFactor(1, 4)
        self.tabs.setSizes([max(300, int(_g.width() * 0.22)), int(_g.width() * 0.74)])
        self.table.setMinimumWidth(260)
        dv.addWidget(self.tabs, 1)
        self.legend = QLabel("")
        leg = self.legend
        leg.setTextFormat(Qt.RichText)
        leg.setWordWrap(True)
        dv.addWidget(leg)

        # ----- fenêtre des options (tout ce qui n'est pas nécessaire au quotidien)
        self.opt_dialog = QDialog(self)
        self.opt_dialog.setWindowTitle("Docking — options")
        self.opt_dialog.resize(640, 720)
        ov = QVBoxLayout(self.opt_dialog)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        inner = QWidget()
        iv = QVBoxLayout(inner)
        iv.addWidget(self.adv)
        iv.addWidget(self.metal_box)
        iv.addWidget(self.redock_box)
        iv.addStretch(1)
        sc.setWidget(inner)
        ov.addWidget(sc, 1)
        b_close = QPushButton("Fermer")
        b_close.clicked.connect(self.opt_dialog.accept)
        ov.addWidget(b_close)

    ENGINE_COLS = (
        ("AutoDock Vina", "#3A6FD8", "le moteur de référence, rapide et bien validé",
         (("simple", "Dock simple", "un PDB (ou un code) + la molécule de l'éditeur"),
          ("detail", "Dock poussé", "on choisit ce qu'on garde de la structure : eaux, métaux, cofacteurs, chaînes"),
          ("multi", "Plusieurs cibles", "la même molécule sur plusieurs protéines, d'affilée"),
          ("redock", "Redocking", "on redocke le ligand co-cristallisé et on mesure le RMSD"))),
        ("smina", "#00897B", "fourche de Vina, pour les métalloprotéines : terme de coordination explicite",
         (("metal_simple", "Dock simple", "un PDB + la molécule, boîte centrée sur le métal"),
          ("metal_detail", "Dock poussé", "mêmes réglages fins, avec le terme métal"),
          ("metal_multi", "Plusieurs cibles", "la même molécule sur plusieurs métalloprotéines"),
          ("metal_redock", "Redocking", "ligand co-cristallisé et RMSD, avec le terme métal"))),
    )

    def _engine_box(self):
        from PySide6.QtWidgets import QButtonGroup, QFrame, QGridLayout
        box = QFrame()
        self._engine_frame = box          # replié une fois le docking fini, pour laisser la place à la 3D
        box.setFrameShape(QFrame.StyledPanel)
        box.setStyleSheet("QFrame{background:#1B2229;border:1px solid #333B45;border-radius:7px;}")
        g = QGridLayout(box)
        g.setContentsMargins(7, 6, 7, 7)
        g.setHorizontalSpacing(9)
        g.setVerticalSpacing(3)
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        self._mode_buttons = {}
        for col, (name, colour, sub, modes) in enumerate(self.ENGINE_COLS):
            head = QLabel(name)
            head.setStyleSheet("QLabel{color:%s;font-weight:bold;font-size:12px;border:none;"
                               "background:transparent;}" % colour)
            head.setToolTip(sub)
            g.addWidget(head, 0, col)
            note = QLabel(sub)
            note.setWordWrap(True)
            note.setStyleSheet("QLabel{color:#9AA3B2;font-size:10px;border:none;background:transparent;}")
            g.addWidget(note, 1, col)
            for r, (key, label, tip) in enumerate(modes):
                b = QPushButton(label)
                b.setCheckable(True)
                b.setToolTip(tip)
                b.setStyleSheet(
                    "QPushButton{background:#232A33;color:#E6E9F0;border:1px solid #333B45;border-radius:5px;"
                    "padding:5px 6px;text-align:left;}"
                    "QPushButton:hover{border-color:%s;}"
                    "QPushButton:checked{background:%s;color:white;font-weight:bold;border:1px solid white;}"
                    % (colour, colour))
                b.clicked.connect(lambda _=False, k=key: self._pick_mode(k))
                self._mode_group.addButton(b)
                self._mode_buttons[key] = b
                g.addWidget(b, 2 + r, col)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        self._mode_buttons["simple"].setChecked(True)
        return box

    def _pick_mode(self, key: str):
        i = self.mode.findData(key)
        if i >= 0:
            self.mode.setCurrentIndex(i)
        b = self._mode_buttons.get(key)
        if b is not None:
            b.setChecked(True)

    def _open_options(self):
        self.opt_dialog.show()
        self.opt_dialog.raise_()

    def _fit_to_screen(self, dlg):
        """Borne une fenêtre à l'écran disponible et autorise ses enfants à rétrécir.

        Sans cela, la taille minimale réclamée par le tableau, le diagramme et la vue 3D l'emportait sur la
        géométrie demandée et Qt agrandissait la fenêtre au-delà de l'écran : des colonnes, dont justement
        les écarts quadratiques du redocking, se retrouvaient hors champ.
        """
        # On MAXIMISE au lieu de fixer la géométrie. `setGeometry` règle la zone CLIENT : le système ajoute
        # ensuite la barre de titre et les bordures par-dessus, si bien que la fenêtre dépassait l'écran et
        # que la croix de fermeture passait au-dessus du bord haut. Maximiser laisse le gestionnaire de
        # fenêtres placer le cadre, barre de titre comprise, à l'intérieur de l'écran.
        # UNE QDialog N'A PAS DE BOUTON D'AGRANDISSEMENT SOUS WINDOWS, et le gestionnaire de fenêtres y
        # ignore alors `showMaximized()` : c'est pourquoi la fenêtre restait à sa taille. On lui donne donc
        # explicitement les attributs d'une vraie fenêtre (agrandir, réduire) AVANT de l'afficher.
        g = QApplication.primaryScreen().availableGeometry()
        for w in dlg.findChildren(QWidget):
            w.setMinimumSize(0, 0)
        dlg.setMaximumSize(16777215, 16777215)
        dlg.setWindowFlags(dlg.windowFlags() | Qt.Window | Qt.WindowMaximizeButtonHint
                           | Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint)
        dlg.showMaximized()
        # Repli : si le gestionnaire de fenêtres refuse quand même d'agrandir, on place la fenêtre à la
        # main dans l'écran disponible — cadre compris, pour que la croix de fermeture reste atteignable.
        if not dlg.isMaximized():
            frame = dlg.frameGeometry().height() - dlg.geometry().height()
            dlg.setGeometry(g.x() + 4, g.y() + max(4, frame),
                            g.width() - 8, g.height() - max(8, frame + 4))

    def _open_results(self):
        self._fit_to_screen(self.res_dialog)
        self.res_dialog.show()
        self.res_dialog.raise_()

    def _save_complex(self):
        """Écrit un .pdb unique : protéine préparée + meilleure pose du ligand (résidu LIG, chaîne Z).

        C'est le fichier qu'attendent les autres logiciels et, surtout, la dynamique moléculaire : un complexe
        prêt à solvater. Le ligand est écrit en HETATM sous un nom de résidu qui ne risque pas de heurter la
        nomenclature des acides aminés, et ses liaisons sont consignées en CONECT pour que la perception des
        liaisons ne dépende pas des distances.
        """
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        row = self.rows[rows[0].row()] if rows else (self.rows[0] if self.rows else None)
        if not row or not row.get("t") or row.get("i") is None:
            QMessageBox.information(self, "Enregistrer", "Lance d'abord un docking et choisis une pose.")
            return
        t = row["t"]
        if not (t.get("receptor") and t.get("poses_sdf")):
            QMessageBox.information(self, "Enregistrer", "Cette cible n'a pas de récepteur ou de pose à écrire.")
            return
        name = "%s_pose%d_complexe.pdb" % (Path(str(t.get("receptor"))).parent.name or "cible", row["i"] + 1)
        out, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le complexe"), name, _tr("Fichier PDB (*.pdb)"))
        if not out:
            return
        try:
            n = write_complex_pdb(t["receptor"], t["poses_sdf"], row["i"], out)
        except Exception as e:
            QMessageBox.warning(self, "Enregistrer", _tr("Écriture impossible : %s" )% tr_erreur(str(e))[:200])
            return
        self.lbl.setText(_tr("Complexe écrit : %s (%d atomes de ligand).") % (Path(out).name, n))

    def _cartoon_pose(self, t: Dict, index: int):
        """Charge la cible dans la vue en ruban et y place la pose choisie."""
        try:
            if getattr(self, "_cartoon_pdb", None) != t.get("receptor"):
                # UN RÉCEPTEUR INTROUVABLE DOIT SE DIRE. Rouvrir une campagne dont les fichiers
                # ont été déplacés donnait une vue en ruban vide et aucune interaction, pendant
                # que le tableau des poses, lui, s'affichait complet : tout avait l'air en ordre.
                if not Path(str(t.get("receptor") or "")).exists():
                    self.log.appendPlainText(
                        _tr("protéine introuvable : %s") % (t.get("receptor") or "—"))
                elif self.cartoon.load_pdb(t["receptor"]):
                    self._cartoon_pdb = t.get("receptor")
            if t.get("poses_sdf") and index is not None:
                from rdkit import Chem
                mols = [m for m in Chem.SDMolSupplier(str(t["poses_sdf"]), removeHs=False, sanitize=False)
                        if m is not None]
                if index < len(mols):
                    mol = mols[index]
                    xyz = mol.GetConformer().GetPositions()
                    els = [a.GetSymbol() for a in mol.GetAtoms()]
                    bonds = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol.GetBonds()]
                    self.cartoon.set_ligand(xyz, els, bonds)
        except Exception as e:
            self.log.appendPlainText(_tr("vue en ruban : %s") % tr_erreur(e))

    def _save_csv(self):
        """Tableau des poses en CSV : scores, RMSD, contacts métal, résumé des interactions."""
        import csv
        if not self.rows:
            self.lbl.setText("Aucune pose à enregistrer.")
            return
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le tableau"), "poses.csv", "CSV (*.csv)")
        if not f:
            return
        heads = [self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount())]
        with open(f, "w", encoding="utf-8-sig", newline="") as fh:
            wr = csv.writer(fh, delimiter=";")
            wr.writerow(heads)
            for r in range(self.table.rowCount()):
                wr.writerow([(self.table.item(r, c).text() if self.table.item(r, c) else "")
                             for c in range(self.table.columnCount())])
        self.lbl.setText(_tr("Tableau enregistré : %s") % f)

    @staticmethod
    def _rmsd_pair(p) -> str:
        return _rmsd_pair(p)

    def _pose_rmsd(self):
        """Matrice des RMSD entre poses d'une même cible : combien de modes de liaison distincts ?

        Le RMSD est calculé sur les atomes lourds, dans l'ordre des atomes (les poses d'un même ligand sont
        identiques en topologie), sans réalignement : c'est bien ce qu'on veut ici, puisque les poses sont déjà
        dans le repère de la protéine.
        """
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        row = self.rows[rows[0].row()] if rows else (self.rows[0] if self.rows else None)
        t = (row or {}).get("t")
        if not t or not t.get("poses_sdf"):
            self.lbl.setText("Pas de poses à comparer.")
            return
        try:
            from rdkit import Chem
            mols = [m for m in Chem.SDMolSupplier(str(t["poses_sdf"]), removeHs=False, sanitize=False)
                    if m is not None]
            P = []
            for m in mols:
                pos = m.GetConformer().GetPositions()
                keep = [i for i, a in enumerate(m.GetAtoms()) if a.GetSymbol() != "H"]
                P.append(np.array(pos)[keep])
            n = len(P)
            if n < 2:
                self.lbl.setText("Une seule pose : rien à comparer.")
                return
            M = np.zeros((n, n))
            for i in range(n):
                for j in range(i + 1, n):
                    M[i, j] = M[j, i] = float(np.sqrt(((P[i] - P[j]) ** 2).sum(axis=1).mean()))
        except Exception as e:
            self.lbl.setText(_tr("RMSD impossible : ") + tr_erreur(str(e))[:140])
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("RMSD entre poses (Å, atomes lourds)")
        dlg.resize(90 + 70 * n, 150 + 26 * n)
        v = QVBoxLayout(dlg)
        groups = int((M[0, 1:] > 2.0).sum()) if n > 1 else 0
        v.addWidget(QLabel(_tr("Un RMSD inférieur à <b>2 Å</b> par rapport à la meilleure pose signifie le même mode de "
                           "liaison. Ici, %d pose(s) sur %d s'en écartent : %s")
                           % (groups, n - 1,
                              "le moteur hésite entre plusieurs modes." if groups else
                              "toutes les poses décrivent le même mode de liaison.")))
        tb = QTableWidget(n, n)
        tb.setHorizontalHeaderLabels(["P%d" % (i + 1) for i in range(n)])
        tb.setVerticalHeaderLabels(["Pose %d" % (i + 1) for i in range(n)])
        for i in range(n):
            for j in range(n):
                it = QTableWidgetItem("—" if i == j else "%.2f" % M[i, j])
                if i != j and M[i, j] < 2.0:
                    it.setForeground(QColor(46, 204, 113))
                tb.setItem(i, j, it)
        tb.resizeColumnsToContents()
        v.addWidget(tb, 1)
        b = QPushButton("Fermer")
        b.clicked.connect(dlg.accept)
        v.addWidget(b)
        dlg.exec()

    def _show_methods(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Docking — Materials and Methods")
        dlg.resize(760, 420)
        v = QVBoxLayout(dlg)
        box = QPlainTextEdit()
        from lilian import methods
        res = self.result or {}
        recs = [{"kind": "dock", "params": (self._job_cache or {}).get("params") or {}, "summary": res}]
        try:
            box.setPlainText(methods.generate(recs))
        except Exception as e:
            box.setPlainText(_tr("Paragraphe indisponible : %s") % tr_erreur(e))
        box.setReadOnly(True)
        v.addWidget(box, 1)
        b = QPushButton("Copier")
        b.clicked.connect(lambda: QApplication.clipboard().setText(box.toPlainText()))
        v.addWidget(b)
        dlg.exec()

    def _apply_pasted_code(self):
        txt = self.redock_code.text().strip()
        if not txt:
            return
        try:
            self.apply_code(txt)
            self.lbl.setText("Code repris : tous les réglages ci-dessus viennent de ce code.")
        except Exception as e:
            QMessageBox.information(self, "Code de calcul", _tr("Code illisible : %s") % tr_erreur(e))

    def set_mode(self, key: str):
        i = self.mode.findData(key)
        if i >= 0:
            self.mode.setCurrentIndex(i)

    def _sync_mode_buttons(self):
        b = self._mode_buttons.get(self.mode.currentData())
        if b is not None and not b.isChecked():
            b.setChecked(True)

    def _mode_changed(self):
        k = self.mode.currentData()
        self._sync_mode_buttons()
        self.adv.setVisible(k in DETAIL_MODES)
        self.metal_box.setVisible(k in METAL_MODES)
        self.example.setVisible(k in ("multi", "metal_multi"))
        metal = k in METAL_MODES
        for m, c in self.metal_boxes.items():
            c.setChecked(metal)
        self.water.setChecked(False)
        self.redock_box.setVisible(k in REDOCK_MODES)
        self.score.setEnabled(not metal)             # en mode métal, la fonction se choisit dans le groupe ci-dessus
        self.erange.setEnabled(not metal)            # smina ne prend pas --energy_range
        self.lbl.setText("")
        if metal and not manager.status().get("smina"):
            self.lbl.setText("smina est absent de cette installation (Info → Moteurs pour le détail).")

    def _browse(self):
        f, _ = QFileDialog.getOpenFileName(self, _tr("Choisir un fichier PDB"), "", "PDB (*.pdb *.ent)")
        if f:
            self.target.setText(f)

    # ------------------------------------------------------------ options / codes
    def options(self) -> Dict:
        k = self.mode.currentData()
        o: Dict = {"exhaustiveness": self.exh.value(), "n_poses": self.npose.value(), "box": self.box.value(),
                   "seed": int(self.seed.text()) if self.seed.text().strip().isdigit() else 0}
        if k in METAL_MODES:
            o.update({"metal_term": self.metal_term.isChecked(),
                      "scoring": self.metal_base.currentData(),
                      "metal_weight": self.metal_w.value(),
                      # l'interface demande une distance ; smina travaille en distance de surface (− 2,9 Å)
                      "metal_offset": round(self.metal_d.value() - 2.9, 3),
                      "metal_width": self.metal_width.value()})
        if k in DETAIL_MODES:
            metals = [m for m, c in self.metal_boxes.items() if c.isChecked()]
            o.update({"keep_water": self.water.isChecked(), "metals": metals, "ph": self.ph.value(),
                      "chains": [c.strip() for c in self.chains.text().replace(";", ",").split(",") if c.strip()],
                      "ligand_resn": self.resn.text().strip().upper(), "scoring": self.score.currentText(),
                      "energy_range": self.erange.value(), "cpu": self.cpu.value(),
                      "keep_cofactors": self.cofactors.isChecked(),
                      "keep_file_hydrogens": self.file_h.isChecked(),
                      "add_missing_atoms": self.add_atoms.isChecked(),
                      "rebuild_loops": self.loops.isChecked(),
                      "altloc": (self.altloc.text().strip() or "A")[:1].upper(),
                      "drop_residues": [x.strip().upper() for x in self.drop.text().replace(";", ",").split(",")
                                        if x.strip()]})
            c = self.ctr.text().strip()
            if c:
                try:
                    o["center"] = [float(x) for x in c.replace(",", ".").split(";")][:3]
                except ValueError:
                    pass
        return o

    def code(self, job: Dict, xyz_hash: str) -> str:
        from lilian.repro import code as repro
        o = job["options"]
        return repro.encode_dock({"mode": self.mode.currentData(), "targets": job["targets"], "options": o, "xyz": xyz_hash})

    def apply_code(self, text: str):
        from lilian.repro import code as repro
        p = repro.decode(text)
        self.set_mode(p["mode"])
        self.target.setText("; ".join(p["targets"]))
        o = p["dock_options"]
        self.exh.setValue(o.get("exhaustiveness", 8)); self.npose.setValue(o.get("n_poses", 9)); self.box.setValue(o.get("box", 20))
        self.seed.setText(str(o.get("seed", "")) if o.get("seed") else "")
        self.ph.setValue(o.get("ph", 7.4)); self.water.setChecked(bool(o.get("keep_water")))
        for m, c in self.metal_boxes.items():
            c.setChecked(m in o.get("metals", []))
        self.chains.setText(",".join(o.get("chains", []))); self.resn.setText(o.get("ligand_resn", ""))
        self.score.setCurrentText(o.get("scoring", "vina")); self.erange.setValue(o.get("energy_range", 3))
        self.ctr.setText(";".join(str(x) for x in o["center"]) if o.get("center") else "")
        self.metal_term.setChecked(bool(o.get("metal_term", True)))
        i = self.metal_base.findData(o.get("scoring", "vina"))
        if i >= 0:
            self.metal_base.setCurrentIndex(i)
        self.metal_w.setValue(float(o.get("metal_weight", -0.5)))
        self.metal_d.setValue(round(float(o.get("metal_offset", -0.85)) + 2.9, 2))
        self.metal_width.setValue(float(o.get("metal_width", 0.4)))
        self.cofactors.setChecked(bool(o.get("keep_cofactors")))
        self.file_h.setChecked(bool(o.get("keep_file_hydrogens")))
        self.add_atoms.setChecked(bool(o.get("add_missing_atoms", True)))
        self.loops.setChecked(bool(o.get("rebuild_loops")))
        self.altloc.setText(str(o.get("altloc", "A")))
        self.drop.setText(", ".join(o.get("drop_residues", [])))
        return p

    # ------------------------------------------------------------ exécution
    def _ligand_sdf(self, workdir: Path) -> Optional[Path]:
        m = self.get_mol()
        if not rb.HAS_RDKIT or not m.atoms:
            QMessageBox.information(self, "Dock", "Dessine (ou charge) d'abord la molécule à docker dans l'éditeur.")
            return None
        from lilian.chem import edit
        if m.no_h:
            edit.add_all_h(m)
            m.changed("topo")
        import numpy as _np
        if len(m.atoms) > 2 and float(_np.abs(m.coords()[:, 2]).max()) < 0.05:
            # Molécule encore plate : elle vient d'être dessinée en 2D sans passer par la 3D. Docker un cycle
            # aplati n'a aucun sens — autant le dire et construire la géométrie avant de lancer le moteur.
            self.log.appendPlainText(_tr("ligand plat (dessin 2D) : construction de la géométrie 3D avant docking"))
            try:
                how, en = rb.optimize(m)
                m.changed("geom")
                self.log.appendPlainText(_tr("  géométrie 3D par %s%s")
                                         % (how, "" if en is None else " (MMFF %.1f kcal/mol)" % en))
            except Exception as e:
                QMessageBox.warning(self, "Dock", _tr("La molécule est encore plate et la géométrie 3D a échoué "
                                                  "(%s). Relaxe-la dans l'éditeur avant de docker." )% tr_erreur(e))
                return None
        p = workdir / "ligand_input.sdf"
        rb.save_sdf(m, p)
        return p

    def _redock_engine_for(self, mode: str) -> str:
        """Moteur du redocking. Il découle du MODE choisi (colonne Vina ou colonne smina) ; la liste
        déroulante de la boîte « reprendre un code » ne sert qu'à rejouer un code collé, et ne doit jamais
        empêcher un lancement si elle n'est pas là."""
        if mode not in REDOCK_MODES:
            return ""
        # C'est la COLONNE choisie qui décide : « Redocking » sous Vina lance Vina, sous smina lance smina.
        # La liste déroulante de la boîte « reprendre un code » ne concerne que le rejeu d'un code collé.
        return "smina" if mode in METAL_MODES else "vina"

    def _job(self, workdir: Path):
        targets = dockrun.split_targets(self.target.text())
        if not targets:
            QMessageBox.information(self, "Dock", "Indique un code PDB (ou plusieurs séparés par « ; »).")
            return None
        mode = self.mode.currentData()
        lig = workdir / "ligand_input.sdf"
        if mode != "redock":
            lig = self._ligand_sdf(workdir)
            if lig is None:
                return None
        engine = self._redock_engine_for(mode)
        return dockrun.build_job(mode, targets, lig, self.options(), engine)

    def start(self):
        if self.thread and self.thread.isRunning():
            return
        st = manager.status()
        mode = self.mode.currentData()
        needed = (["smina", "pdbfixer"] if mode in METAL_MODES else ["vina", "meeko", "pdbfixer"])
        missing = [n for n in needed if not st.get(n)]
        if missing:
            QMessageBox.information(self, "Dock", _tr("Il manque dans cette compilation : ") + ", ".join(missing) + _tr(".\n"
                                    "Info → Moteurs → Vérifier pour le détail ; le journal de compilation (étape « moteurs ») "
                                    "contient le rapport des outils embarqués."))
            return
        params0 = {"engine": "vina", "mode": self.mode.currentData()}
        workdir = Path(self.make_workdir("vina_" + self.mode.currentData(), params0))
        job = self._job(workdir)
        if job is None:
            return
        from lilian.repro import code as repro
        m = self.get_mol()
        xh = repro.xyz_hash([a.el for a in m.atoms], m.coords()) if (m.atoms and self.mode.currentData() != "redock") else ""
        self._job_cache = {"job": job, "code": self.code(job, xh), "workdir": workdir, "xyz": xh}
        self.log.clear()
        self.log.appendPlainText(_tr("Code de calcul : ") + self._job_cache["code"] + "\n")
        self.table.setRowCount(0)
        self.b_run.setEnabled(False); self.b_stop.setEnabled(True); self.bar.show()
        self.lbl.setText("Docking en cours… (la graine est notée dans le code ci-dessus)")
        self.t0 = time.time()
        self.thread = DockThread(workdir, job)
        self.thread.log.connect(self._on_log)
        self.thread.done.connect(self._finished)
        self.thread.start()

    def _on_log(self, line: str):
        if line.startswith("PROGRESS"):
            self.lbl.setText(line.split(" ", 3)[3] if len(line.split(" ", 3)) > 3 else line)
        else:
            self.log.appendPlainText(_tr_journal(line))

    def _stop(self):
        if self.thread:
            self.thread.stop()

    def _show_code(self):
        """Code de reproductibilité, copiable. Après un calcul, il porte les valeurs RÉELLEMENT utilisées.

        Le centre de la boîte n'est presque jamais saisi à la main : il est déduit du ligand co-cristallisé.
        Sans lui dans le code, relancer plus tard sur une autre version de la structure ne donne pas la même
        boîte, et le code ne reproduit donc pas le calcul. Idem pour l'empreinte du ligand de départ : c'est
        elle qui atteste qu'on relance bien sur la même molécule.
        """
        try:
            opts = dict(self.options())
            xyz = _tr("(empreinte ajoutée au lancement)")
            res = self.result or {}
            done = [x for x in res.get("targets", []) if x.get("ok")]
            if done:
                opts["center"] = [round(float(c), 3) for c in done[0].get("center", [])] or opts.get("center")
                xyz = res.get("ligand_xyz") or xyz
            job = dockrun.build_job(self.mode.currentData(), dockrun.split_targets(self.target.text()) or ["PDB"],
                                    Path("ligand.sdf"), opts,
                                    self._redock_engine_for(self.mode.currentData()))
            code = self.code(job, xyz)
        except Exception as e:
            code = _tr("Code indisponible : %s") % e
        dlg = QDialog(self)
        dlg.setWindowTitle("Code de reproductibilité — docking")
        dlg.resize(760, 230)
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel("Ce code rejoue le docking à l'identique. L'onglet « Reproductibilité » explique "
                           "chaque partie."))
        box = QPlainTextEdit(code)
        box.setReadOnly(True)
        box.setMaximumHeight(110)
        v.addWidget(box)
        row = QHBoxLayout()
        b = QPushButton("Copier")
        b.clicked.connect(lambda: QApplication.clipboard().setText(code))
        row.addStretch(1)
        row.addWidget(b)
        v.addLayout(row)
        dlg.exec()

    # ------------------------------------------------------------ résultats
    def _save_cartoon(self):
        """Enregistre la protéine et son ligand : modèle 3D (.glb) ou image nette (.png)."""
        out, sel = QFileDialog.getSaveFileName(
            self, _tr("Enregistrer le modèle"), "complexe.glb",
            _tr("Modèle 3D glTF binaire (*.glb);;Image PNG 600 dpi (*.png)"))
        if not out:
            return
        try:
            if out.lower().endswith(".png") or "PNG" in sel:
                from lilian.ui import snapshot
                snapshot.grab(self.cartoon, 600).save(out, "PNG")
                self.lbl.setText(_tr("Image enregistrée : %s") % Path(out).name)
            else:
                n = self.cartoon.export_scene().write(out)
                self.lbl.setText(_tr("Modèle 3D enregistré : %s (%d triangles). Il s'ouvre directement dans "
                                 "PowerPoint, Word ou l'explorateur Windows.") % (Path(out).name, n))
        except Exception as e:
            QMessageBox.warning(self, "Enregistrer", _tr("Écriture impossible : %s" )% tr_erreur(str(e))[:200])

    def _show_superposition(self):
        """Pose calculée et ligand co-cristallisé, superposés, avec la légende À CÔTÉ de l'image."""
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        row = self.rows[rows[0].row()] if rows else (self.rows[0] if self.rows else None)
        if not row or not row.get("t"):
            return
        t = row["t"]
        if not (t.get("reference") and t.get("poses_sdf")):
            QMessageBox.information(self, "Superposition",
                                    "Cette cible n'a pas de ligand co-cristallisé de référence.")
            return
        from lilian.ui import superpose as SP
        ref, rb = SP.read_mol(t["reference"])
        pose, pb = SP.read_pose(t["poses_sdf"], row.get("i") or 0)
        if ref is None or pose is None:
            QMessageBox.information(self, "Superposition", "Impossible de relire les deux ligands.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Superposition — pose calculée et ligand co-cristallisé")
        dlg.resize(820, 640)
        v = QVBoxLayout(dlg)
        view = SP.SuperposeView(pose, pb, ref, rb)
        v.addWidget(view, 1)
        p = row.get("p", {})
        leg = QLabel(
            _tr("<span style='color:#5DADE2'>■</span> <b>ligand co-cristallisé</b> (pose expérimentale)   "
            "&nbsp;&nbsp; <span style='color:#EC7063'>■</span> <b>pose calculée</b> n° %s<br>"
            "Écart quadratique : <b>%s</b> sur les atomes lourds, <b>%s</b> hydrogènes compris. "
            "Glisser avec la souris pour tourner.") %
            (row.get("pose"),
             ("%.2f Å" % p["rmsd_heavy"]) if p.get("rmsd_heavy") is not None else "—",
             ("%.2f Å" % p["rmsd_h"]) if p.get("rmsd_h") is not None else "—"))
        leg.setTextFormat(Qt.RichText)
        leg.setWordWrap(True)
        v.addWidget(leg)
        row2 = QHBoxLayout()
        b1 = QPushButton("Enregistrer l'image (PNG 600 dpi)")
        b1.clicked.connect(lambda: self._save_image(view.image(600), "superposition.png"))
        b2 = QPushButton("Copier l'image")
        b2.clicked.connect(lambda: QApplication.clipboard().setImage(view.image(600)))
        row2.addStretch(1)
        row2.addWidget(b2)
        row2.addWidget(b1)
        v.addLayout(row2)
        dlg.exec()

    def _save_image(self, img, default_name: str):
        out, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer l'image"), default_name, "Image PNG (*.png)")
        if out:
            img.save(out, "PNG")
            self.lbl.setText(_tr("Image enregistrée : %s") % Path(out).name)

    def _fill_redock_banner(self, res: Dict):
        """En redocking, les deux écarts quadratiques à la pose cristallographique sont LE résultat.

        Ils étaient dans deux colonnes du tableau, tout à droite, donc hors de l'écran dès que la fenêtre
        était étroite. Ils ont maintenant leur propre bandeau, au-dessus de tout le reste, avec le verdict
        usuel : sous 2 Å, le moteur retrouve la pose expérimentale.
        """
        best = None
        for t in res.get("targets", []):
            for p in (t.get("poses") or []):
                if p.get("rmsd_heavy") is not None and (best is None or p["score"] < best[0]):
                    best = (p["score"], p["rmsd_heavy"], p.get("rmsd_h"), t["target"])
        if best is None:
            self.redock_rmsd.hide()
            return
        score, heavy, with_h, tgt = best
        ok = heavy < 2.0
        self.redock_rmsd.setStyleSheet(
            "QLabel{padding:7px;border-radius:6px;background:%s;color:#10240f;font-size:13px}"
            % ("#BFEFC2" if ok else "#FBD2CE"))
        self.redock_rmsd.setText(
            _tr("<b>Redocking %s</b> — écart à la pose cristallographique : "
            "<b>%.2f Å</b> sur les atomes lourds, <b>%s</b> hydrogènes compris. %s")
            % (tgt, heavy, ("%.2f Å" % with_h) if with_h is not None else "—",
               "Le moteur retrouve la pose expérimentale (critère usuel : moins de 2 Å)." if ok
               else "Au-delà de 2 Å : le moteur ne retrouve PAS la pose expérimentale. "
                    "Augmenter l'exhaustivité ou resserrer la boîte aide souvent."))
        self.redock_rmsd.show()
        self.b_super.setVisible(True)

    def _fill_targets(self):
        """Remplit la liste des cibles ; elle n'apparaît que s'il y en a plus d'une."""
        names = []
        for r in self.rows:
            n = str(r.get("target") or "")
            if n and n not in names:
                names.append(n)
        self.tgt_pick.blockSignals(True)
        self.tgt_pick.clear()
        if len(names) > 1:
            self.tgt_pick.addItem(_tr("Toutes les cibles (%d)") % len(names), None)
        for n in names:
            best = min((r["score"] for r in self.rows
                        if str(r.get("target")) == n and isinstance(r.get("score"), (int, float))), default=None)
            self.tgt_pick.addItem("%s%s" % (n, "" if best is None else "   —   %.2f kcal/mol" % best), n)
        self.tgt_pick.blockSignals(False)
        self.tgt_row.setVisible(len(names) > 1)

    def _target_changed(self):
        """N'affiche que les poses de la cible choisie, et sélectionne sa meilleure pose."""
        want = self.tgt_pick.currentData()
        first = None
        for k, r in enumerate(self.rows):
            hide = want is not None and str(r.get("target")) != want
            self.table.setRowHidden(k, hide)
            if not hide and first is None:
                first = k
        if first is not None:
            self.table.selectRow(first)

    def reset_panel(self) -> bool:
        """Remet le panneau à neuf quand on le referme : les résultats sont déjà enregistrés dans l'onglet
        « Résultats » de la session, et rouvrir le panneau doit offrir une page blanche prête pour un nouveau
        calcul. Renvoie False si un calcul tourne — dans ce cas on ne touche à rien."""
        if self.thread and self.thread.isRunning():
            return False
        # Fermer le panneau emporte aussi ce qu'il avait posé sur la vue 3D de dessin, le cas échéant.
        try:
            v = self.get_view()
            if v is not None:
                v.set_overlays([])
        except Exception:
            pass
        self.result = {}
        self.rows = []
        self.table.setRowCount(0)
        self.tgt_pick.clear()
        self.tgt_row.hide()
        self.log.clear()
        self.bar.hide()
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.res_box.setEnabled(False)
        self.redock_rmsd.hide()
        self.b_super.hide()
        self._show_chooser(True)
        self.res_lbl.setText("Lance un docking : les poses et les interactions s'afficheront ici.")
        self.lbl.setText("Prêt.")
        for w, meth in ((self.inter, "set_data"), (self.cartoon, "set_structure")):
            try:
                getattr(w, meth)(None)
            except Exception:
                pass
        return True

    def _show_chooser(self, on: bool):
        """Affiche ou replie le choix du moteur et du type de docking.

        Une fois le calcul terminé, ces huit boutons ne servent plus à rien tant qu'on regarde les résultats,
        et ils prennent la hauteur dont la protéine a besoin. Le bouton « Nouveau docking » les ramène.
        """
        f = getattr(self, "_engine_frame", None)
        if f is not None:
            f.setVisible(bool(on))
        if hasattr(self, "b_new"):
            self.b_new.setVisible(not on)

    def _new_run(self):
        self._show_chooser(True)
        self.lbl.setText("Choisis le moteur et le type de docking, puis lance.")

    def restore(self, record: dict) -> str:
        """Rouvre un docking déjà fait : les poses, les scores, les contacts, sans relancer Vina."""
        from lilian.ui import relire

        def avant(res):
            import time as _t
            self._last_params = relire.parametres(record)
            self._last_dir = (record or {}).get("folder") or ""
            # L'heure de départ est remise à celle du calcul : l'affichage montre une durée, et
            # depuis une réouverture elle vaudrait zéro seconde.
            self.t0 = _t.time() - float(res.get("elapsed_s") or 0.0)
            self.log.clear()
            self.log.appendPlainText(_tr("Résultat rouvert depuis %s" )% self._last_dir)

        return relire.rejouer(self, record, avant)

    def _ouvrir_fichiers(self):
        """Ouvre la liste des fichiers du docking dans une fenêtre à part.

        Le panneau de docking n'a pas d'onglets — tout y est côte à côte — et y glisser un tableau
        de fichiers écraserait le reste. Une fenêtre convient mieux : on la garde ouverte à côté
        pendant qu'on regarde les poses.
        """
        from lilian.ui.fichiers import PanneauFichiers
        from PySide6.QtCore import Qt as _Qt
        d = (self.result or {}).get("dir") or getattr(self, "_last_dir", "")
        if not d:
            QMessageBox.information(self, "Files", _tr("Lance d'abord un docking."))
            return
        f = getattr(self, "_fen_fichiers", None)
        if f is None:
            f = PanneauFichiers()
            f.setWindowFlag(_Qt.Window, True)
            f.setWindowTitle("Files — docking")
            f.resize(960, 620)
            self._fen_fichiers = f
        f.poser(d, {"title": "Docking", "kind": "dock",
                    "params": getattr(self, "_last_params", {}),
                    "code": (self.result or {}).get("code", "")}, self.result)
        f.show()
        f.raise_()

    def _finished(self, res: Dict):
        self.b_run.setEnabled(True); self.b_stop.setEnabled(False); self.bar.hide()
        self.result = res
        if not res.get("ok"):
            err = res.get("error") or "; ".join(f"{t['target']}: {t.get('error', '')[-200:]}" for t in res.get("targets", []) if not t.get("ok"))
            self.lbl.setText("⚠ " + str(err)[:300])
            self.log.appendPlainText("\n" + _tr("ERREUR :") + "\n" + tr_erreur(err))
            self.res_box.setEnabled(False)
            self.res_lbl.setText("Échec — le journal ci-dessous dit à quelle étape.")
            return
        self._show_chooser(False)        # place à la protéine : le choix du moteur n'a plus d'usage ici
        self.rows = []
        best = None
        for t in res["targets"]:
            if not t["ok"]:
                self.rows.append({"target": t["target"], "pose": "—", "score": "échec", "t": t, "i": None, "err": t["error"]})
                continue
            for i, p in enumerate(t["poses"]):
                self.rows.append({"target": t["target"], "pose": i + 1, "score": p["score"], "p": p, "t": t, "i": i})
                if best is None or p["score"] < best[0]:
                    best = (p["score"], t["target"])
        self.table.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            p = row.get("p", {})
            mc = "; ".join(f"{c['atom']}–{c['metal']} {c['dist']} Å" for c in p.get("metal_contacts", []))
            base = p.get("score_base")
            vals = [row["target"], str(row["pose"]), str(row["score"]),
                    "" if base is None else f"{base:.2f}",
                    # Les RMSD de Vina sont des flottants : les laisser s'afficher tels quels donnait
                    # « 0.0/0.0 » ou « 2/3 » selon la valeur, et on ne distinguait plus 2,1 Å de 2,9 Å
                    # — or c'est justement autour de 2 Å que se décide « même mode de liaison ou non ».
                    _rmsd_pair(p) if p else "",
                    "—" if p.get("rmsd_heavy") is None else "%.2f" % float(p["rmsd_heavy"]),
                    "—" if p.get("rmsd_h") is None else "%.2f" % float(p["rmsd_h"]), mc,
                    _tr("clic pour analyser") if row.get("i") is not None else ""]
            for c, tx in enumerate(vals):
                it = QTableWidgetItem(tx)
                if c == 5 and p.get("rmsd_heavy") is not None:
                    it.setForeground(Qt.darkGreen if p["rmsd_heavy"] < 2.0 else Qt.red)
                if c == 6:
                    # UN TIRET MUET NE DIT PAS POURQUOI. L'écart avec hydrogènes manque le plus
                    # souvent parce que le ligand du cristal n'en porte pas — la diffraction ne les
                    # voit pas —, et parfois parce que les deux molécules ne sont pas protonées de
                    # la même façon. Ce ne sont pas du tout les mêmes nouvelles, et le lecteur ne
                    # pouvait pas les distinguer.
                    note = p.get("rmsd_h_note") or ""
                    if note:
                        it.setToolTip(_tr(note))
                        if p.get("rmsd_h") is None:
                            it.setText("—  ⓘ")
                self.table.setItem(r, c, it)
        has_ref = any(p.get("rmsd_heavy") is not None for r in self.rows for p in [r.get("p", {})])
        for c in (5, 6):
            self.table.setColumnHidden(c, not has_ref)
        self.table.setColumnHidden(3, not any((r.get("p") or {}).get("score_base") is not None
                                              for r in self.rows))
        self._fill_targets()
        self._fill_redock_banner(res)
        kinds = {t.get("score_kind") for t in res["targets"] if t.get("score_kind")}
        # L'intitulé reste « Score (kcal/mol) » : le nom du barème (vina, vinardo…) encombrait l'en-tête et
        # le faisait rogner. Il est dans l'infobulle et dans le paragraphe de méthodes.
        self.table.horizontalHeaderItem(2).setToolTip(
            _tr("Score du moteur, en kcal/mol%s. Plus il est négatif, meilleur est l'ajustement.")
            % ((_tr(" — barème %s") % ", ".join(sorted(kinds))) if kinds else ""))
        dt = time.time() - self.t0
        ok = [t for t in res["targets"] if t["ok"]]
        self.lbl.setText(
            _tr("Terminé en %.0f s : %d/%d cible(s)") % (dt, len(ok), len(res["targets"]))
            + (_tr(" ; meilleur score %s kcal/mol (%s)") % (best[0], best[1]) if best else ""))
        if self.on_result and self._job_cache:
            o = self._job_cache["job"]["options"]
            summary = {"best_score": best[0] if best else None, "targets": [{"target": t["target"], "ok": t["ok"],
                                                                         "best": t["poses"][0]["score"] if t.get("poses") else None,
                                                                         "rmsd": t["poses"][0].get("rmsd_heavy") if t.get("poses") else None,
                                                                         "site": t.get("site", "")} for t in res["targets"]]}
            # LE CENTRE DE LA BOÎTE EST ENREGISTRÉ CIBLE PAR CIBLE. Il n'est pas dans les options quand il
            # a été déduit du site : il n'est connu qu'une fois le calcul fait. Sans lui, le paragraphe de
            # méthodes est inutilisable — un docking ne se reproduit pas sans l'endroit où l'on a cherché.
            centers = {}
            for tg in res["targets"]:
                c = tg.get("center")
                if c is not None and len(c) == 3:
                    centers[tg["target"]] = [round(float(x), 3) for x in c]
            params = {"engine": "vina", "mode": self.mode.currentData(),
                      "targets": self._job_cache["job"]["targets"], "options": o,
                      "centers": centers,
                      "box": o.get("box"), "exhaustiveness": o.get("exhaustiveness")}
            if len(centers) == 1:
                params["center"] = next(iter(centers.values()))
            self.on_result("dock", f"vina {self.mode.currentData()} {', '.join(self._job_cache['job']['targets'])[:30]}", params, summary,
                           self._job_cache["code"], self._job_cache["workdir"])
        if self.rows:
            self.table.selectRow(0)
        self.res_box.setEnabled(True)
        # Le bleu ne veut dire quelque chose que s'il y a un ligand co-cristallisé à comparer, donc en redocking.
        redock = self.mode.currentData() in REDOCK_MODES and any(x.get("reference") for x in res["targets"])
        self.legend.setText(
            (_tr("Vue 3D : <span style='color:rgb(40,110,240)'><b>bleu</b></span> = ligand co-cristallisé ; "
             "<span style='color:rgb(220,40,200)'><b>magenta</b></span> = pose redockée ; gris = résidus de la "
             "poche ; orange = métal.") if redock else
             _tr("Vue 3D : <span style='color:rgb(220,40,200)'><b>magenta</b></span> = pose sélectionnée ; "
             "gris = résidus de la poche ; orange = métal.")))
        warn = [t.get("preparation_warning") for t in res["targets"] if t.get("preparation_warning")]
        self.res_lbl.setText(
            (_tr("%d pose(s) sur %d cible(s)") % (sum(1 for r in self.rows if r.get("i") is not None), len(res["targets"])))
            + (_tr(" — meilleur score %s kcal/mol") % best[0] if best else "")
            + ("<br><span style='color:#a3271f'>⚠ %s</span>" % warn[0] if warn else ""))
        self.res_lbl.setTextFormat(Qt.RichText)

    def _show_selected(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return
        row = self.rows[rows[0].row()]
        t = row.get("t")
        if not t or not t.get("ok") or row["i"] is None:
            return
        try:
            lig = dockrun.pose_coords(t["poses_sdf"], row["i"]) if t.get("poses_sdf") else None
            self._cartoon_pose(t, row["i"])
            # L'ÉCRAN DE DESSIN N'EST JAMAIS TOUCHÉ. Le docking y envoyait autrefois le récepteur et les
            # poses en surcouche : la molécule en cours de dessin se retrouvait couverte de traits. Les
            # résultats vivent dans la vue en ruban de ce panneau, et la case qui permettait de forcer
            # l'affichage dans l'éditeur a été retirée — elle ne produisait rien de visible.
        except Exception as e:
            self.lbl.setText(_tr("Affichage impossible : ") + tr_erreur(str(e))[:160])
        self._analyse_interactions(t, row)

    def _analyse_interactions(self, t: Dict, row: Dict):
        """Détection géométrique des interactions de la pose sélectionnée, affichée dans l'onglet Interactions."""
        if not (t.get("receptor") and t.get("poses_sdf")):
            return
        try:
            from lilian.dock import interactions as I
            res = I.analyse(t["receptor"], t["poses_sdf"], row["i"] or 0)
            self.inter.set_result(res, _tr("%s — pose %s (score %s)")
                                  % (t["target"], row["pose"], row.get("score", "?")))
            self._interactions = res
            r = self.table.selectionModel().selectedRows()[0].row()
            self.table.setItem(r, 8, QTableWidgetItem(I.summary(res)))
        except Exception as e:
            self.inter.head.setText(_tr("Analyse des interactions impossible : ") + tr_erreur(str(e))[:300])

    def _save_diagram(self):
        """Diagramme des interactions en image : la vue 3D s'enregistre déjà depuis l'éditeur."""
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le diagramme"), "interactions.png", "Image PNG (*.png)")
        if f and hasattr(self.inter, "save_png"):
            self.inter.save_png(f, 600)


def _rmsd_pair(p) -> str:
    """« borne basse / borne haute » en dixièmes, ou vide si Vina ne les a pas données."""
    lo, hi = p.get("rmsd_lb"), p.get("rmsd_ub")
    if lo is None and hi is None:
        return ""
    fmt = lambda v: "—" if v is None else ("%.2f" % float(v))
    return "%s / %s" % (fmt(lo), fmt(hi))
