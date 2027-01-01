"""Fenêtre du docking QtaiM/MM : molécules, conformères, docking, région QM.

Quatre onglets qui suivent l'ordre dans lequel on prend les décisions, et pas l'ordre dans lequel le
programme les exécute : on choisit ce qu'on teste, on regarde ce qui a été généré, on dit où ça se docke,
on dit ce qui sera traité quantiquement. Chaque onglet n'ouvre le suivant que lorsqu'il est renseigné —
une campagne lancée avec une région QM mal définie coûte des heures pour un tableau inexploitable.

Le déroulement se fait en **deux temps**, et non d'un bloc. D'abord le docking de tous les conformères,
qui rend un tableau de poses et de scores ; on le regarde, on écarte ce qui ne va pas. Ensuite seulement
l'analyse topologique, qui coûte mille fois plus cher. Lancer les deux d'un seul geste reviendrait à
engager des heures de calcul quantique sur un docking qu'on n'a pas encore vu.

Le point à garder en tête, rappelé à l'écran : **l'analyse topologique ne voit que la région QM**. Un
résidu traité par le champ de forces n'a pas de densité électronique, donc aucune de ses interactions
n'apparaîtra, si proche soit-il.
"""
import math
from pathlib import Path
from typing import Callable, Dict, List, Optional

import numpy as np
from PySide6.QtCore import QThread, QUrl, Qt, Signal, QTimer
from PySide6.QtGui import QColor, QDesktopServices, QFont, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QDoubleSpinBox, QStackedWidget,
                               QFileDialog, QFormLayout, QPlainTextEdit,
                               QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
                               QRadioButton, QScrollArea, QSpinBox, QSplitter, QTabWidget,
                               QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from lilian.dock import qtaimmm as Q
from lilian.ui import journal as J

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



#: Figures proposées à l'onglet 5. Chacune coûte du temps de calcul : on choisit.
FIGURES = [
    ("graphe", "Graphe moléculaire QTAIM",
     "Noyaux, chemins de liaison et points critiques ; les contacts ligand–site ressortent en trait fort."),
    ("barres", "Énergies des contacts (bâtons)",
     "Un bâton par contact, trié du plus fort au plus faible : la hiérarchie d'un coup d'œil."),
    ("correlation", "Densité contre énergie du contact",
     "La relation ρ–E attendue pour les liaisons hydrogène, avec sa droite et le contact qui en sort."),
    ("nci", "Diagramme NCI (interactions non covalentes)",
     "Gradient de densité réduit contre sign(λ₂)·ρ. Bleu : attractif et dirigé. Vert : van der Waals. "
     "Rouge : gêne stérique. La figure attendue aujourd'hui dans une étude d'interface — elle décrit "
     "tout le volume, et non les seuls points critiques."),
    ("surface", "Surface d'isodensité (PNG et .glb)",
     "Teintée par fragment : la couture entre les deux teintes marque l'endroit du contact."),
    ("densite", "Carte de densité ρ",
     "Coupe dans le plan du contact dominant, échelle logarithmique."),
    ("laplacien", "Carte du laplacien ∇²ρ",
     "Concentration et déplétion de charge, avec le jeu de niveaux classique."),
    ("deformation", "Carte de densité de déformation",
     "Ce que la liaison a déplacé. Demande PySCF pour les atomes de référence."),
    ("radar", "Graphe en radar de la campagne",
     "Une molécule par polygone ; tous les axes orientés « vers l'extérieur = meilleur »."),
]


def _note(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setStyleSheet("color:#5c6170;font-size:11px;")
    return lab


class QtaimMmWindow(QMainWindow):
    """Configuration complète d'une campagne. `get_mol` donne la molécule dessinée."""

    launched = Signal(dict)

    def __init__(self, parent=None, get_mol: Callable = None, runner: Optional[Callable] = None,
                 on_result: Optional[Callable] = None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Lilian — docking QTAIM/MM"))
        self.resize(1500, 920)
        self.get_mol = get_mol
        self.runner = runner
        # Une campagne terminée N'APPARAISSAIT PAS dans « Results » : cette fenêtre était la seule à
        # ne recevoir aucun collecteur. Le calcul le plus long du logiciel était donc le seul dont
        # il ne restait aucune trace dans le projet, et il fallait retrouver son dossier à la main.
        self.on_result = on_result
        self.s = Q.Settings()
        self.molecules: List[Dict] = []        # [{"name", "smiles", "mol", "confs": [ndarray]}]
        self.rec_atoms: List[dict] = []
        self.components: List[Dict] = []
        self.pdb_path = ""
        self.docked = False          # le docking a-t-il déjà tourné dans cette fenêtre ?
        self.thread = None
        self.overlay = None
        self._build()
        self._refresh_molecules()

    # ------------------------------------------------------------------ construction
    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        v = QVBoxLayout(central)
        self.tabs = QTabWidget()
        v.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_molecules(), "1 · Molécules")
        self.tabs.addTab(self._tab_conformers(), "2 · Conformères")
        self.tabs.addTab(self._tab_docking(), "3 · Docking")
        self.tabs.addTab(self._tab_qm(), "4 · Région QM")
        self.tabs.addTab(self._tab_output(), "5 · Résultats et figures")
        self.gallery = Gallery()
        self.tabs.addTab(self.gallery, "6 · Figures")
        self._refresh_qm()          # l'avertissement de coût et le compte d'atomes dès l'ouverture

        # Une seule ligne d'état en bas. Le bouton de lancement n'est PAS ici : chacun des deux temps a
        # le sien, au bas de son propre onglet. Un bouton global invite à appuyer depuis l'onglet 1,
        # avant même d'avoir choisi la structure.
        bar = QHBoxLayout()
        self.lbl_state = QLabel("")
        self.lbl_state.setWordWrap(True)
        self.prog = QProgressBar()
        self.prog.setMaximumWidth(280)
        self.prog.setVisible(False)
        bar.addWidget(self.lbl_state, 1)
        bar.addWidget(self.prog)
        v.addLayout(bar)

    # ------------------------------------------------------------------ onglet 1
    def _tab_molecules(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()
        #: Ce qu'on a tiré du complexe choisi : récepteur, pose, avertissements. None tant
        #: qu'aucun complexe n'a été lu — c'est aussi ce qui dit si la voie est utilisable.
        self._cplx = None

        src = QGroupBox("Que teste-t-on ?")
        f = QVBoxLayout(src)
        self.rb_current = QRadioButton("La molécule actuellement dessinée")
        self.rb_csv = QRadioButton("Une liste de SMILES dans un fichier CSV")
        self.rb_current.setChecked(True)
        self.csv_path = QLineEdit()
        self.csv_path.setPlaceholderText("aucun fichier choisi")
        b_csv = QPushButton("Choisir le CSV…")
        b_csv.clicked.connect(self._pick_csv)
        row = QHBoxLayout()
        row.addWidget(self.csv_path, 1)
        row.addWidget(b_csv)
        f.addWidget(self.rb_current)
        f.addWidget(self.rb_csv)
        f.addLayout(row)
        f.addWidget(_note("Le CSV accepte la virgule comme le point-virgule, avec ou sans ligne "
                          "d'entête. Une colonne « nom » est reprise si elle existe."))

        # ---- Un complexe DÉJÀ formé : on n'a plus rien à docker ---------------------------------
        #
        # La pose vient souvent d'ailleurs : d'un docking fait avec un autre logiciel, d'une
        # structure cristallographique, d'une image extraite d'une trajectoire. Il fallait alors
        # relancer un docking dont on ne voulait pas, en espérant qu'il retrouve la pose qu'on
        # avait déjà — ce qui est long, incertain, et finit par mesurer autre chose.
        self.rb_complexe = QRadioButton("Un complexe déjà formé (PDB contenant protéine + ligand)")
        self.rb_complexe.setToolTip(
            "La pose est LUE dans le fichier : aucun docking n'est lancé. Tout le reste — région "
            "QM, densité, topologie, figures, tableau — est le calcul habituel.")
        f.addWidget(self.rb_complexe)
        self.cplx_path = QLineEdit()
        self.cplx_path.setPlaceholderText("aucun fichier choisi")
        b_cplx = QPushButton("Choisir le PDB…")
        b_cplx.clicked.connect(self._pick_complexe)
        rowc = QHBoxLayout()
        rowc.addWidget(self.cplx_path, 1)
        rowc.addWidget(b_cplx)
        f.addLayout(rowc)
        fc = QFormLayout()
        self.cplx_resn = QLineEdit()
        self.cplx_resn.setPlaceholderText("détecté tout seul")
        self.cplx_resn.setToolTip(
            "Le code à trois lettres du ligand dans le PDB. Laissé vide, Lilian prend le plus gros "
            "résidu HETATM qui ne soit ni un solvant ni un ion.")
        fc.addRow("Code du ligand", self.cplx_resn)
        self.cplx_smiles = QLineEdit()
        self.cplx_smiles.setPlaceholderText("nécessaire seulement si le ligand n'a pas ses H")
        self.cplx_smiles.setToolTip(
            "Le SMILES sert UNIQUEMENT à replacer les hydrogènes du ligand s'il n'en porte pas. "
            "Les atomes lourds ne bougent pas : c'est bien la pose du fichier qui est analysée.")
        fc.addRow("SMILES du ligand", self.cplx_smiles)
        self.cplx_ph = QDoubleSpinBox()
        self.cplx_ph.setRange(0.0, 14.0)
        self.cplx_ph.setSingleStep(0.5)
        self.cplx_ph.setValue(7.4)
        self.cplx_ph.setToolTip(
            "pH auquel les hydrogènes manquants du récepteur sont ajoutés, si le fichier n'en "
            "porte pas.")
        fc.addRow("pH de protonation", self.cplx_ph)
        f.addLayout(fc)
        f.addWidget(_note(
            "Une structure cristallographique ne porte presque jamais d'hydrogènes : les rayons X "
            "ne les voient pas. Or ce sont eux qui portent les liaisons hydrogène, c'est-à-dire "
            "l'essentiel de ce qu'une analyse QTAIM mesure. Lilian les ajoute, et dit toujours ce "
            "qu'il a ajouté."))

        for rb in (self.rb_current, self.rb_csv, self.rb_complexe):
            rb.toggled.connect(self._refresh_molecules)
        left.addWidget(src)

        conf = QGroupBox("Conformères")
        cf = QFormLayout(conf)
        self.chk_conf = QCheckBox("Générer des conformères")
        self.chk_conf.setChecked(True)
        self.sp_conf = QSpinBox()
        self.sp_conf.setRange(1, 10)
        self.sp_conf.setValue(10)
        self.sp_rms = QDoubleSpinBox()
        self.sp_rms.setRange(0.1, 3.0)
        self.sp_rms.setSingleStep(0.1)
        self.sp_rms.setValue(0.5)
        self.sp_rms.setSuffix(" Å")
        self.chk_bolt = QCheckBox("Calculer les populations de Boltzmann")
        self.chk_bolt.setChecked(True)
        self.sp_temp = QDoubleSpinBox()
        self.sp_temp.setRange(1.0, 1000.0)
        self.sp_temp.setValue(298.15)
        self.sp_temp.setSuffix(" K")
        cf.addRow(self.chk_conf)
        cf.addRow("Au plus, par molécule", self.sp_conf)
        cf.addRow("Élagage RMSD", self.sp_rms)
        cf.addRow(self.chk_bolt)
        cf.addRow("Température", self.sp_temp)
        cf.addRow(_note("Deux conformères plus proches que l'élagage sont considérés comme le même : "
                        "les garder tous deux compterait deux fois la même interaction."))
        self.chk_conf.toggled.connect(lambda on: (self.sp_conf.setEnabled(on), self.sp_rms.setEnabled(on)))
        left.addWidget(conf)

        out = QGroupBox("Dossier de sortie")
        of = QVBoxLayout(out)
        # Deux champs séparés : OÙ, puis SOUS QUEL NOM. Un seul champ obligeait à retaper tout le chemin
        # pour renommer une campagne, et on finissait par écraser la précédente en réutilisant le même.
        self.out_path = QLineEdit()
        self.out_path.setPlaceholderText(_tr("emplacement (ex. D:/travaux)"))
        b_out = QPushButton("Parcourir…")
        b_out.clicked.connect(self._pick_out)
        r2 = QHBoxLayout()
        r2.addWidget(QLabel(_tr("Emplacement")))
        r2.addWidget(self.out_path, 1)
        r2.addWidget(b_out)
        of.addLayout(r2)
        self.out_name = QLineEdit(_tr("campagne_qtaimmm"))
        self.out_name.setPlaceholderText("nom du dossier à créer")
        r2b = QHBoxLayout()
        r2b.addWidget(QLabel("Nom du dossier"))
        r2b.addWidget(self.out_name, 1)
        of.addLayout(r2b)
        self.lbl_out = _note("")
        of.addWidget(self.lbl_out)
        for _w in (self.out_path, self.out_name):
            _w.textChanged.connect(self._refresh_out)
        of.addWidget(_note("On y trouvera : le tableau des molécules et de leurs conformères, un "
                           "sous-dossier par molécule avec les <code>.xyz</code> de chaque conformère "
                           "retenu, les <code>.pdbqt</code> du docking, les fichiers cube, les "
                           "géométries optimisées, et le journal des conformères écartés."))
        left.addWidget(out)
        left.addStretch(1)
        lay.addLayout(left, 3)

        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Molécules retenues</b>"))
        self.tbl_mol = QTableWidget(0, 3)
        self.tbl_mol.setHorizontalHeaderLabels(["Molécule", "SMILES", "Conformères"])
        self.tbl_mol.horizontalHeader().setStretchLastSection(True)
        right.addWidget(self.tbl_mol, 1)
        self.b_gen = QPushButton("Générer les conformères")
        self.b_gen.setObjectName("go")          # vert : l'étape à franchir avant de pouvoir continuer
        self.b_gen.setMinimumHeight(32)
        self.b_gen.clicked.connect(self._generate)
        right.addWidget(self.b_gen)
        lay.addLayout(right, 4)
        return w

    # ------------------------------------------------------------------ onglet 2
    def _tab_conformers(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        self.list_mol = QListWidget()
        self.list_mol.currentRowChanged.connect(self._show_confs)
        self.list_conf = QListWidget()
        self.list_conf.currentRowChanged.connect(self._show_conf3d)
        colm = QVBoxLayout()
        colm.addWidget(QLabel("<b>Molécules</b>"))
        colm.addWidget(self.list_mol, 1)
        colc = QVBoxLayout()
        colc.addWidget(QLabel("<b>Conformères</b>"))
        colc.addWidget(self.list_conf, 1)
        b_del = QPushButton("Supprimer ce conformère")
        b_del.clicked.connect(self._del_conf)
        colc.addWidget(b_del)
        colc.addWidget(_note("Un conformère manifestement tordu, ou replié d'une façon que la molécule "
                             "n'adopte pas en solution, ne mérite pas qu'on docke dessus."))
        lay.addLayout(colm, 2)
        lay.addLayout(colc, 2)
        self.view_conf = self._make_view()
        lay.addWidget(self.view_conf, 5)
        return w

    def _make_view(self, editable: bool = False):
        """Vue 3D de prévisualisation.

        La barre d'édition est masquée : ici on REGARDE un conformère ou une poche, on ne les dessine
        pas. La laisser inviterait à modifier une géométrie que la campagne a déjà enregistrée, et les
        deux divergeraient en silence — ce qu'on verrait à l'écran ne serait plus ce qui serait docké.
        """
        from lilian.chem.molecule import Molecule
        from lilian.ui.view3d import View3D
        v = View3D(QColor(18, 20, 26), Molecule())
        v.setMinimumWidth(380)
        if not editable:
            try:
                v.bar.setVisible(False)
            except Exception:
                pass
        return v

    # ------------------------------------------------------------------ onglet 3
    def _tab_docking(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()

        box = QGroupBox("Structure")
        f = QFormLayout(box)
        self.ed_pdb = QLineEdit()
        self.ed_pdb.setPlaceholderText("code PDB à 4 caractères (ex. 1HVR) ou chemin d'un fichier")
        self.b_load = QPushButton(_tr("Charger"))
        self.b_load.setObjectName("go")     # vert : rien ne peut avancer tant que ce n'est pas fait
        self.b_load.setMinimumHeight(30)
        self.b_load.clicked.connect(self._load_pdb)
        b_file = QPushButton("Fichier…")
        b_file.clicked.connect(self._pick_pdb)
        r = QHBoxLayout()
        r.addWidget(self.ed_pdb, 1)
        r.addWidget(b_file)
        r.addWidget(self.b_load)
        f.addRow("PDB", r)
        f.addRow(_note("Un code à 4 caractères est téléchargé depuis RCSB, PDBe ou PDBj et gardé pour "
                       "les fois suivantes — le même cache que l'onglet de docking habituel."))
        self.cb_engine = QComboBox()
        self.cb_engine.addItems(["vina", "smina"])
        f.addRow("Moteur", self.cb_engine)
        self.sp_exh = QSpinBox()
        self.sp_exh.setRange(1, 64)
        self.sp_exh.setValue(8)                 # la valeur par défaut de Vina, et le bon compromis
        f.addRow("Exhaustivité", self.sp_exh)
        f.addRow(_note(
            "Vina ne balaie pas la boîte : il lance plusieurs recherches INDÉPENDANTES, chacune partant "
            "d'une orientation tirée au sort et descendant vers le minimum le plus proche, puis garde "
            "les meilleures. L'exhaustivité est le NOMBRE DE CES DÉPARTS. Avec peu de départs on "
            "trouve le minimum de la région où l'on est tombé, et deux exécutions de la même molécule "
            "peuvent rendre deux poses différentes ; en multipliant les départs, la probabilité de "
            "manquer le meilleur mode diminue. Ce n'est donc ni une finesse de grille ni une précision "
            "d'énergie : la fonction de score ne change pas, seule la recherche est plus large.<br>"
            "<b>8</b> est la valeur par défaut de Vina et suffit pour un ligand ordinaire — moins d'une "
            "dizaine de liaisons tournantes, poche bien définie. <b>16 à 32</b> pour un ligand souple ou "
            "une poche ouverte, et quand on veut que deux exécutions donnent la même réponse. Le temps "
            "croît à peu près proportionnellement : de 8 à 32, c'est quatre fois plus long."))
        self.sp_box = QDoubleSpinBox()
        self.sp_box.setRange(8.0, 60.0)
        self.sp_box.setValue(22.0)
        self.sp_box.setSuffix(" Å")
        self.sp_box.valueChanged.connect(self._refresh_box)
        self.chk_auto_box = QCheckBox("Taille déduite de la plus grande molécule à tester")
        self.chk_auto_box.setChecked(True)
        self.chk_auto_box.toggled.connect(self._auto_box)
        f.addRow("Côté de la boîte", self.sp_box)
        f.addRow(self.chk_auto_box)
        self.lbl_box = _note("")
        f.addRow(self.lbl_box)
        # LA GRAINE. Elle n'existait pas : aucune n'était passée à Vina, qui est stochastique, de
        # sorte que deux campagnes aux mêmes réglages ne donnaient ni les mêmes poses ni les mêmes
        # scores — et toute l'analyse QTAIM qui suit portait sur une pose impossible à retrouver.
        self.ed_seed = QLineEdit()
        self.ed_seed.setPlaceholderText("vide = tirée au hasard, puis écrite dans le code")
        self.ed_seed.setToolTip("Graine du docking. Deux campagnes avec la même graine et les mêmes "
                                "réglages donnent exactement les mêmes poses.")
        f.addRow("Graine du docking", self.ed_seed)
        self.sp_cseed = QSpinBox()
        self.sp_cseed.setRange(0, 2_000_000_000)
        self.sp_cseed.setValue(7)
        self.sp_cseed.setToolTip("Graine du plongement des conformères. La changer vérifie qu'un "
                                 "résultat ne tient pas au tirage des conformères.")
        f.addRow("Graine des conformères", self.sp_cseed)
        self.sp_poses = QSpinBox()
        self.sp_poses.setRange(1, 20)
        # UNE SEULE POSE PAR CONFORMÈRE PAR DÉFAUT.
        #
        # Neuf poses par conformère, multipliées par le nombre de conformères, font des dizaines de
        # régions quantiques à calculer — des heures — pour des placements qui ne diffèrent souvent
        # que de quelques dixièmes d'ångström. La meilleure pose de chaque conformère suffit à
        # comparer les conformères entre eux, qui est la question posée. Le réglage reste là pour
        # qui veut explorer les poses d'un même conformère.
        self.sp_poses.setValue(1)
        f.addRow("Poses par conformère", self.sp_poses)
        left.addWidget(box)

        cen = QGroupBox("Centre de la boîte")
        cf = QVBoxLayout(cen)
        self.rb_colig = QRadioButton("Sur le ligand co-cristallisé")
        self.rb_manual = QRadioButton("Coordonnées choisies à la main")
        self.rb_colig.setChecked(True)
        self.cxyz = []
        rr = QHBoxLayout()
        for lab in ("x", "y", "z"):
            s = QDoubleSpinBox()
            s.setRange(-999.0, 999.0)
            s.setDecimals(3)
            s.setSuffix(" Å")
            s.valueChanged.connect(self._refresh_box)
            self.cxyz.append(s)
            rr.addWidget(QLabel(lab))
            rr.addWidget(s)
        cf.addWidget(self.rb_colig)
        cf.addWidget(self.rb_manual)
        cf.addLayout(rr)
        self.lbl_colig = _note("")
        cf.addWidget(self.lbl_colig)
        self.rb_colig.toggled.connect(self._refresh_box)
        left.addWidget(cen)

        comp = QGroupBox("Composants de la structure à conserver")
        cl = QVBoxLayout(comp)
        self.list_comp = QListWidget()
        self.list_comp.itemChanged.connect(self._components_changed)
        cl.addWidget(self.list_comp, 1)
        cl.addWidget(_note("Eaux, ions, solvants de cristallisation et autres molécules présentes dans "
                           "le fichier. Une eau de structure peut porter une interaction essentielle ; "
                           "une eau de surface n'ajoute que du bruit."))
        left.addWidget(comp, 1)
        lay.addLayout(left, 3)

        right = QVBoxLayout()
        # ---- RUBAN, et non nuage de points.
        #
        # Une protéine affichée atome par atome, c'est plusieurs milliers de points gris : la vue rame
        # et l'on n'y distingue rien — ni les hélices, ni les feuillets, ni où tombe la boîte. Le ruban
        # coloré du bleu au rouge le long de la chaîne est exactement ce que montre le docking classique
        # après calcul ; c'est la même vue, donc la même lecture.
        from lilian.ui.cartoon import CartoonView
        self.view_prot = CartoonView()
        self.view_prot.setMinimumWidth(420)
        right.addWidget(self.view_prot, 1)
        rr2 = QHBoxLayout()
        b_glb = QPushButton("Enregistrer la protéine et la boîte en .glb")
        b_glb.clicked.connect(self._export_box_glb)
        rr2.addWidget(b_glb)
        # Le ligand du cristal n'est PAS docké — notre molécule vient prendre sa place — mais le voir
        # dit d'un coup d'œil si la boîte tombe au bon endroit. On le montre, on le masque.
        self.chk_colig = QCheckBox("Montrer le ligand co-cristallisé")
        self.chk_colig.setChecked(True)
        self.chk_colig.toggled.connect(lambda *_a: self._refresh_box())
        rr2.addWidget(self.chk_colig)
        rr2.addStretch(1)
        # ---- PREMIER TEMPS : le docking seul.
        #
        # Il rend un tableau de poses et de scores qu'on regarde avant d'engager la suite. L'analyse
        # topologique coûte mille fois plus : la lancer sur un docking non vérifié, c'est découvrir au
        # bout de plusieurs heures que la boîte était mal placée.
        self.b_dock = QPushButton("▶ Lancer le docking de tous les conformères")
        self.b_dock.setObjectName("go")
        self.b_dock.setMinimumHeight(36)
        self.b_dock.clicked.connect(self._launch_dock)
        rr2.addWidget(self.b_dock)
        self.b_code = QPushButton("Code…")
        self.b_code.setToolTip("Le code de reproductibilité de la campagne : les deux graines, la "
                               "boîte, le pH, la région QM et les réglages de chaque figure.")
        self.b_code.clicked.connect(self._montrer_code)
        rr2.addWidget(self.b_code)
        right.addLayout(rr2)
        self.lbl_dock = _note("")
        right.addWidget(self.lbl_dock)
        lay.addLayout(right, 6)
        return w

    # ------------------------------------------------------------------ onglet 4
    def _tab_qm(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()

        warn = QLabel(
            "<b>L'analyse topologique ne voit que la région QM.</b> Un résidu traité par le champ de "
            "forces n'a pas de densité électronique : aucune de ses interactions n'apparaîtra, si proche "
            "soit-il. La région est <b>figée</b> — mêmes règles pour tous les ligands — afin que les "
            "colonnes du tableau restent comparables d'une molécule à l'autre.")
        warn.setWordWrap(True)
        warn.setTextFormat(Qt.RichText)
        warn.setStyleSheet("background:#FFF4E5;border:1px solid #E8C48A;padding:7px;color:#5a4420;")
        left.addWidget(warn)

        lv = QGroupBox("Niveaux de théorie")
        f = QFormLayout(lv)
        from lilian.qm import catalog as C
        self.cb_qm = QComboBox()
        for fn in C.FUNCTIONALS:
            self.cb_qm.addItem("%s — %s" % (fn.name, _tr(fn.family)), fn.key)
        self.cb_qm.setCurrentIndex([i for i, fn in enumerate(C.FUNCTIONALS) if fn.key == "gfn2"][0])
        self.cb_qm.currentIndexChanged.connect(self._refresh_qm)
        f.addRow("QM", self.cb_qm)
        self.cb_ff = QComboBox()
        for key, lab, note in Q.FORCE_FIELDS:
            self.cb_ff.addItem("%s — %s" % (lab, note), key)
        f.addRow("Champ de forces", self.cb_ff)
        self.lbl_cost = _note("")
        f.addRow(self.lbl_cost)
        left.addWidget(lv)

        reg = QGroupBox("Définition de la région QM (figée)")
        rf = QFormLayout(reg)
        self.sp_radius = QDoubleSpinBox()
        self.sp_radius.setRange(2.0, 12.0)
        self.sp_radius.setSingleStep(0.5)
        self.sp_radius.setValue(4.0)
        self.sp_radius.setSuffix(" Å")
        self.sp_radius.valueChanged.connect(self._refresh_qm)
        self.cb_qmmode = QComboBox()
        self.cb_qmmode.addItem("Adaptative — chaque pose a sa propre région", "adaptative")
        self.cb_qmmode.addItem("Comparative — tous les résidus vus par au moins une pose", "comparative")
        # Changer de mode change la liste des résidus : il faut la refaire, sinon on lit celle de
        # l'autre mode sans savoir qu'elle ne correspond plus.
        self.cb_qmmode.currentIndexChanged.connect(self._test_qm_si_deja_fait)
        rf.addRow("Région QM", self.cb_qmmode)
        rf.addRow(_note(
            "<b>Adaptative</b> : le rayon est appliqué autour de CHAQUE ligand, conformère et pose, "
            "chacun recevant la région qui lui correspond. C'est le plus économique et le plus juste "
            "pour décrire une pose isolée. Le risque est de comparer ce qui ne l'est pas : deux ligands "
            "qui ne se posent pas tout à fait au même endroit se retrouvent entourés d'acides aminés "
            "différents, et leurs énergies d'interaction ne portent plus sur le même objet.<br>"
            "<b>Comparative</b> : on relève d'abord les résidus proches de chaque pose, puis l'UNION de "
            "tous est traitée en QM pour toutes. Chaque ligand est alors décrit dans le même "
            "environnement, ce qui est la condition d'une comparaison rigoureuse. Le coût monte "
            "nettement — le temps d'un calcul croît bien plus vite que le nombre d'atomes — et il faut "
            "surveiller le compte annoncé par le test ci-dessous."))
        rf.addRow("Rayon autour du ligand", self.sp_radius)
        self.sp_ph = QDoubleSpinBox()
        self.sp_ph.setRange(0.0, 14.0)
        self.sp_ph.setSingleStep(0.5)
        self.sp_ph.setDecimals(1)
        self.sp_ph.setValue(7.4)
        self.sp_ph.setToolTip(
            "pH auquel le récepteur est protoné avant toute chose.\n\n"
            "Une structure cristallographique ne contient presque jamais d'hydrogènes : les rayons X ne\n"
            "les voient pas. PDBFixer les ajoute, et l'état des chaînes acides et basiques — aspartate,\n"
            "glutamate, histidine, lysine — dépend du pH choisi.\n\n"
            "La région quantique est découpée dans ce récepteur protoné. En QTAIM, cela décide de\n"
            "l'existence même des liaisons hydrogène du site.")
        self.sp_cores = QSpinBox()
        self.sp_cores.setRange(0, 256)
        self.sp_cores.setValue(0)
        self.sp_cores.setSpecialValueText(_tr("automatique"))
        rf.addRow("pH de protonation", self.sp_ph)
        rf.addRow("Cœurs de calcul", self.sp_cores)
        self.sp_dpi = QSpinBox()
        self.sp_dpi.setRange(96, 1200)
        self.sp_dpi.setSingleStep(96)
        self.sp_dpi.setValue(600)
        self.sp_dpi.setSuffix(" dpi")
        rf.addRow("Résolution des figures", self.sp_dpi)
        rf.addRow(_note(
            "Le point simple et la recherche des points critiques sont les deux parties lourdes, et "
            "toutes deux se répartissent sur plusieurs cœurs. <b>Automatique</b> prend tous les cœurs "
            "sauf un, pour que la machine reste utilisable pendant le calcul. Sur une machine partagée "
            "ou si tu veux continuer à travailler, mets une valeur plus basse ; au-delà du nombre de "
            "cœurs physiques, rien n'est gagné."))
        self.chk_side = QCheckBox("Chaîne latérale entière des résidus concernés")
        self.chk_side.setChecked(True)
        self.chk_side.toggled.connect(self._refresh_qm)
        rf.addRow(self.chk_side)
        rf.addRow(_note("Sans cela, le rayon coupe au milieu d'un groupe fonctionnel : on garderait un "
                        "oxygène de carboxylate sans l'autre, et la densité ne décrirait plus le groupe "
                        "qui interagit."))
        self.list_qmcomp = QListWidget()
        self.list_qmcomp.setMaximumHeight(120)
        self.list_qmcomp.addItem("— charge une structure dans l'onglet 3 —")
        self.list_qmcomp.item(0).setFlags(Qt.NoItemFlags)
        self.list_qmcomp.itemChanged.connect(lambda *_a: self._refresh_qm())
        rf.addRow("Toujours en QM", self.list_qmcomp)
        rf.addRow(_note("Un ion métallique traité classiquement n'a pas de densité : aucune de ses "
                        "liaisons de coordination n'apparaîtrait."))
        # Le bouton de test est à DROITE, à côté de la liste des résidus qu'il remplit. Il y en avait
        # un second ici, resté d'avant cette liste : deux boutons pour la même action, et le libellé
        # `lbl_region` construit deux fois, le premier n'étant plus relié à rien.
        left.addWidget(reg)
        left.addStretch(1)
        lay.addLayout(left, 4)

        # ---- À DROITE : ce que la région contiendra RÉELLEMENT.
        #
        # Un rayon en ångströms ne dit rien tant qu'on ne voit pas quels résidus il attrape. La première
        # liste les nomme avec leur numéro ; la seconde propose ceux qui sont juste en dehors : si l'un
        # d'eux est connu pour porter l'interaction clé, on le coche et il entre quoi qu'il arrive.
        right = QVBoxLayout()
        self.b_test = QPushButton("Test QM : compter les atomes et lister les résidus")
        self.b_test.setObjectName("go")
        self.b_test.setMinimumHeight(32)
        self.b_test.clicked.connect(lambda: self._test_qm(quiet=False))
        right.addWidget(self.b_test)
        self.lbl_region = _note("")
        right.addWidget(self.lbl_region)
        right.addWidget(QLabel("<b>Résidus inclus dans la région QM</b>"))
        self.list_in = QListWidget()
        right.addWidget(self.list_in, 3)
        right.addWidget(QLabel("<b>Résidus proches, à inclure si besoin</b>"))
        self.list_near = QListWidget()
        self.list_near.itemChanged.connect(self._forced_changed)
        right.addWidget(self.list_near, 2)
        right.addWidget(_note("Cochés, ils entrent dans la région pour TOUS les ligands : la règle reste "
                              "la même d'une molécule à l'autre, sans quoi les colonnes du tableau ne se "
                              "compareraient plus."))
        lay.addLayout(right, 5)
        return w

    # ------------------------------------------------------------------ onglet 5
    def _tab_output(self) -> QWidget:
        """Ce qui sera écrit, et le lancement du SECOND temps."""
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()
        left.addWidget(QLabel("<b>Colonnes du tableau final</b>"))
        self.list_cols = QListWidget()
        self.list_cols.setWordWrap(True)
        self.list_cols.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for key, lab, note in Q.COLUMNS:
            it = QListWidgetItem("%s — %s" % (lab, note))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if key in Q.DEFAULT_COLUMNS else Qt.Unchecked)
            it.setData(Qt.UserRole, key)
            self.list_cols.addItem(it)
        left.addWidget(self.list_cols, 1)
        ff = QFormLayout()
        self.sp_dedup = QDoubleSpinBox()
        self.sp_dedup.setRange(0.1, 5.0)
        self.sp_dedup.setSingleStep(0.1)
        self.sp_dedup.setValue(1.5)
        self.sp_dedup.setSuffix(" Å")
        ff.addRow("Poses jugées identiques en dessous de", self.sp_dedup)
        ff.addRow(_note("RMSD des atomes lourds <b>sur place</b>, sans superposer : deux poses aux deux "
                        "bouts de la poche se superposeraient parfaitement et passeraient pour la même. "
                        "Les poses écartées sont notées dans un fichier texte."))
        left.addLayout(ff)
        lay.addLayout(left, 5)

        right = QVBoxLayout()
        right.addWidget(QLabel("<b>Figures produites pour chaque pose</b>"))
        self.figs = {}
        for key, lab, note in FIGURES:
            cb = QCheckBox(lab)
            cb.setChecked(True)
            self.figs[key] = cb
            right.addWidget(cb)
            right.addWidget(_note(note))
        right.addStretch(1)
        self.lbl_ready = _note("")
        right.addWidget(self.lbl_ready)
        # ---- SECOND TEMPS : l'analyse topologique, une fois le docking vu et accepté.
        self.b_qtaim = QPushButton("▶ Lancer l'analyse QTAIM sur les poses retenues")
        self.b_qtaim.setObjectName("go")
        self.b_qtaim.setMinimumHeight(38)
        self.b_qtaim.clicked.connect(self._launch_qtaim)
        right.addWidget(self.b_qtaim)
        lay.addLayout(right, 4)
        return w

    # ------------------------------------------------------------------ onglet 1 : actions
    def _pick_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, _tr("Liste de SMILES"), "", "Tableur (*.csv *.txt)")
        if path:
            self.csv_path.setText(path)
            self.rb_csv.setChecked(True)
            self._refresh_molecules()

    def _pick_complexe(self):
        path, _ = QFileDialog.getOpenFileName(self, "Complexe protéine + ligand", "",
                                              "Structure (*.pdb *.ent)")
        if path:
            self.cplx_path.setText(path)
            self.rb_complexe.setChecked(True)
            self._refresh_molecules()

    def _preparer_complexe(self):
        """Lit le complexe choisi et en tire le récepteur et la pose. Renvoie None en cas d'échec.

        Ce qui est préparé ici est GARDÉ (`self._cplx`) : le récepteur protoné et la pose servent
        au lancement, et les avertissements doivent être redits dans le journal de la campagne.
        Les recalculer au moment de partir ferait relancer PDBFixer pour rien.
        """
        from lilian.dock import complexe as CX
        chemin = self.cplx_path.text().strip()
        if not chemin:
            return None
        prep = CX.preparer(chemin, resn=self.cplx_resn.text().strip() or None,
                           ph=float(self.cplx_ph.value()),
                           garder=self._checked(self.list_comp),
                           smiles=self.cplx_smiles.text().strip(),
                           log=lambda m: None)
        if not prep.get("ok"):
            QMessageBox.warning(self, "Complexe", str(prep.get("error") or ""))
            self._cplx = None
            return None
        self._cplx = prep
        return prep

    def _pick_out(self):
        path = QFileDialog.getExistingDirectory(self, _tr("Emplacement du dossier de sortie"))
        if path:
            self.out_path.setText(path)
            self._refresh_out()

    def out_dir(self) -> Optional[Path]:
        base, name = self.out_path.text().strip(), self.out_name.text().strip()
        return (Path(base) / name) if (base and name) else None

    def _refresh_out(self):
        d = self.out_dir()
        if d is None:
            self.lbl_out.setText("Indique un emplacement et un nom de dossier.")
            return
        self.lbl_out.setText(_tr("Tout sera écrit dans <code>%s</code>%s")
                             % (d, " — <b>ce dossier existe déjà</b>" if d.exists() else ""))

    def _refresh_molecules(self):
        from lilian.chem import rdkit_bridge as rb
        self.molecules = []
        if self.rb_complexe.isChecked():
            # La pose est LUE. Un seul « conformère », celui du fichier : il n'y a rien à engendrer,
            # et proposer des conformères ici laisserait croire qu'on va en docker plusieurs.
            prep = self._preparer_complexe()
            if prep is not None:
                from lilian.dock import complexe as CX
                nom = "%s %s" % (prep["ligand"][0], prep["ligand"][2]) if prep.get("ligand") \
                    else "ligand"
                mol = CX.molecule_du_ligand(prep["lig_els"], prep["lig_xyz"], nom)
                mol["smiles"] = self.cplx_smiles.text().strip()
                self.molecules.append(mol)
            self._fill_mol_table()
            return
        if self.rb_csv.isChecked() and self.csv_path.text().strip():
            try:
                for name, smi in Q.read_smiles_csv(self.csv_path.text().strip()):
                    m = rb.from_smiles(smi)
                    if m is not None and len(m.atoms):
                        self.molecules.append({"name": name, "smiles": smi, "mol": m, "confs": []})
            except Exception as e:
                QMessageBox.warning(self, "CSV", _tr("Lecture impossible : %s") % tr_erreur(e))
        elif self.get_mol is not None:
            m = self.get_mol()
            if m is not None and len(m.atoms):
                smi = ""
                try:
                    smi = rb.smiles(m)
                except Exception:
                    pass
                self.molecules.append({"name": _tr("molécule dessinée"), "smiles": smi, "mol": m,
                                       "confs": [np.asarray(m.coords(), float)]})
        self._fill_mol_table()

    def _fill_mol_table(self):
        self.tbl_mol.setRowCount(len(self.molecules))
        self.list_mol.clear()
        for r, d in enumerate(self.molecules):
            self.tbl_mol.setItem(r, 0, QTableWidgetItem(d["name"]))
            self.tbl_mol.setItem(r, 1, QTableWidgetItem(d["smiles"][:60]))
            self.tbl_mol.setItem(r, 2, QTableWidgetItem(str(len(d["confs"]))))
            self.list_mol.addItem("%s  (%d)" % (d["name"], len(d["confs"])))
        if self.molecules and self.list_mol.currentRow() < 0:
            # Sans sélection, l'onglet 2 s'ouvre sur deux listes vides et une vue noire : il faut
            # désigner une molécule pour que ses conformères apparaissent.
            self.list_mol.setCurrentRow(0)
        n = sum(len(d["confs"]) for d in self.molecules)
        self.lbl_state.setText(_tr("%d molécule(s), %d conformère(s) au total.") % (len(self.molecules), n))

    def _generate(self):
        if not self.molecules:
            QMessageBox.information(self, "Conformères", "Choisis d'abord une molécule ou un CSV.")
            return
        n = int(self.sp_conf.value()) if self.chk_conf.isChecked() else 1
        rms = float(self.sp_rms.value())
        self.prog.setRange(0, len(self.molecules))
        for k, d in enumerate(self.molecules):
            try:
                # La graine vient des réglages : elle figure dans le code de reproductibilité et
                # peut être changée pour vérifier qu'un résultat ne tient pas au tirage.
                d["confs"] = Q.conformers_of(d["mol"], n, rms,
                                             seed=int(getattr(self.settings(), "conf_seed", 7)))
            except Exception:
                d["confs"] = [np.asarray(d["mol"].coords(), float)]
            # Énergies et RMSD portent sur les conformères QU'ON VIENT DE REMPLACER : garder les anciens
            # afficherait les écarts d'une série qui n'existe plus, et la liste n'en montrerait qu'un.
            d.pop("energies", None)
            d.pop("rmsds", None)
            self.prog.setValue(k + 1)
        self.prog.setRange(0, 1)
        self.prog.setValue(0)
        self._fill_mol_table()
        self._auto_box()     # la taille de boîte dépend de la plus grande molécule : elle vient d'arriver
        self._test_qm(quiet=True)
        self.tabs.setCurrentIndex(1)

    # ------------------------------------------------------------------ onglet 2 : actions
    def _show_confs(self, row: int):
        """Liste les conformères avec leur ÉNERGIE et leur écart au premier.

        « conformère 3 » ne dit rien. « conformère 3 — +2,4 kcal/mol, RMSD 1,8 Å » dit tout : à quel
        point il est peuplé, et à quel point il diffère de celui qu'on regarde d'habitude. C'est ce qui
        permet d'écarter d'un coup d'œil un repli aberrant ou un doublon.
        """
        self.list_conf.clear()
        if not (0 <= row < len(self.molecules)):
            return
        d = self.molecules[row]
        geoms = d["confs"]
        els = [a.el for a in d["mol"].atoms]
        if "energies" not in d:
            d["energies"] = Q.conformer_energies(d["mol"], geoms)
            d["rmsds"] = Q.conformer_rmsds(geoms, els)
        for k in range(len(geoms)):
            e = d["energies"][k] if k < len(d["energies"]) else float("nan")
            r = d["rmsds"][k] if k < len(d["rmsds"]) else float("nan")
            # TEXTE ASSEMBLÉ : chaque morceau est traduit avant d'être joint.
            #
            # Collé d'un bloc, le résultat ne ressemble à aucune entrée de table — c'est une
            # concaténation, et aucune table ne peut en contenir toutes les combinaisons. La ligne
            # restait donc en français dans l'interface anglaise.
            bits = [_tr("conformère %d") % (k + 1)]
            if e == e:
                bits.append("+%.2f kcal/mol" % e if e > 1e-6 else _tr("minimum"))
            if r == r and k:
                bits.append("RMSD %.2f Å" % r)
            self.list_conf.addItem("  ·  ".join(bits))
        if self.list_conf.count():
            self.list_conf.setCurrentRow(0)

    def _show_conf3d(self, row: int):
        mi = self.list_mol.currentRow()
        if not (0 <= mi < len(self.molecules)) or not (0 <= row < len(self.molecules[mi]["confs"])):
            return
        import copy
        m = copy.deepcopy(self.molecules[mi]["mol"])
        xyz = self.molecules[mi]["confs"][row]
        if len(xyz) == len(m.atoms):
            for a, p in zip(m.atoms, xyz):
                a.x, a.y, a.z = float(p[0]), float(p[1]), float(p[2])
        self.view_conf.set_molecule(m)

    def _del_conf(self):
        mi, ci = self.list_mol.currentRow(), self.list_conf.currentRow()
        if not (0 <= mi < len(self.molecules)):
            return
        confs = self.molecules[mi]["confs"]
        if not (0 <= ci < len(confs)):
            return
        if len(confs) == 1:
            QMessageBox.information(self, "Conformères",
                                    "C'est le dernier conformère de cette molécule : il doit en rester un.")
            return
        del confs[ci]
        for key in ("energies", "rmsds"):
            self.molecules[mi].pop(key, None)      # les écarts se recalculent sur ce qui reste
        self._fill_mol_table()
        self.list_mol.setCurrentRow(mi)
        self._show_confs(mi)

    # ------------------------------------------------------------------ onglet 3 : actions
    def _pick_pdb(self):
        path, _ = QFileDialog.getOpenFileName(self, "Structure", "", "Structure (*.pdb *.ent *.cif)")
        if path:
            self.ed_pdb.setText(path)
            self._load_pdb()

    def _load_pdb(self):
        """Charge la structure : chemin local, cache, ou téléchargement depuis les banques.

        Refuser un code à 4 caractères obligeait à aller chercher le fichier à la main alors que l'onglet
        de docking habituel sait le télécharger. Le cache est le même, donc une structure déjà récupérée
        là-bas ne repasse pas par le réseau.
        """
        from lilian.dock import fetch, pdbio
        src = self.ed_pdb.text().strip()
        if not src:
            QMessageBox.information(self, "PDB", "Donne un code PDB à 4 caractères, ou choisis un fichier.")
            return
        self.b_load.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            path = fetch.get_pdb(src, log=self.lbl_state.setText)
            txt = Path(path).read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            QMessageBox.warning(self, "PDB", str(e))
            self.lbl_state.setText("")
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.b_load.setEnabled(True)
        self.pdb_path = str(path)
        self.rec_atoms = pdbio.parse_pdb(txt)
        if not self.rec_atoms:
            QMessageBox.warning(self, "PDB", "Aucun atome lu dans ce fichier.")
            return
        self._fill_components()
        self._guess_center()
        self._auto_box()
        self._refresh_box()
        self._test_qm(quiet=True)
        self.lbl_state.setText(_tr("structure chargée : %d atomes, %d composant(s) hétéro")
                               % (len(self.rec_atoms), self.list_comp.count()))

    def _fill_components(self):
        """Composants hétéro du fichier, REGROUPÉS PAR ESPÈCE.

        Une structure contient couramment quatre-vingts molécules d'eau, chacune un groupe distinct : la
        liste devenait quatre-vingts lignes « HOH A1 », « HOH A2 »… qu'on ne pouvait ni lire ni cocher
        une à une. Ce qu'on décide, c'est « garde-t-on les eaux ? », pas « garde-t-on celle-ci ». Une
        espèce présente en plusieurs exemplaires fait donc une seule ligne, et la cocher les prend
        toutes.
        """
        from lilian.dock import pdbio
        self.components = []
        self.list_comp.clear()
        self.list_qmcomp.clear()
        groups = pdbio.het_groups(self.rec_atoms)
        by_species: Dict[str, List] = {}
        for key, g in groups.items():
            by_species.setdefault(key[0], []).append((key, g))
        for resn, items in sorted(by_species.items(), key=lambda kv: -sum(len(g) for _k, g in kv[1])):
            n = len(items)
            heavy = sum(1 for _k, g in items for a in g if a["el"] != "H")
            if n == 1:
                (key, g) = items[0]
                label = _tr("%s  %s%s  (%d atomes)") % (resn, key[1], key[2], heavy)
            else:
                label = _tr("%s  ×%d  (%d atomes au total)") % (resn, n, heavy)
            atoms = [a for _k, g in items for a in g]
            self.components.append({"key": resn, "resn": resn, "atoms": atoms,
                                    "keys": [k for k, _g in items]})
            for lst in (self.list_comp, self.list_qmcomp):
                it = QListWidgetItem(label)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(Qt.Unchecked)
                it.setData(Qt.UserRole, resn)
                it.setToolTip(_tr("%d exemplaire(s) : %s") % (n, ", ".join(_tr("%s%s") % (k[1], k[2])
                                                                      for k, _g in items[:20])))
                lst.addItem(it)

    def _guess_center(self):
        from lilian.dock import pdbio
        try:
            key, g = pdbio.choose_ligand(self.rec_atoms)
        except Exception:
            key, g = None, []
        if g:
            c = pdbio.centroid(g)
            for s, val in zip(self.cxyz, c):
                s.setValue(float(val))
            self.rb_colig.setChecked(True)
            self.lbl_colig.setText(_tr("Ligand co-cristallisé : <b>%s</b> %s%s — centre %.3f, %.3f, %.3f Å")
                                   % (key[0], key[1], key[2], c[0], c[1], c[2]))
        else:
            self.rb_manual.setChecked(True)
            self.lbl_colig.setText("Aucun ligand co-cristallisé reconnu : donne un centre à la main.")

    def _auto_box(self):
        """Côté de la boîte déduit de la PLUS GRANDE molécule à tester.

        Vina exige que le ligand tienne dans la boîte, rotations comprises. Une boîte fixe de 22 Å
        convient à un fragment et étrangle un peptide : le docking rend alors des poses repliées, ou
        rien du tout, sans dire pourquoi. On prend donc l'encombrement de la plus grande molécule, plus
        la marge nécessaire à ses rotations.
        """
        if not getattr(self, "chk_auto_box", None) or not self.chk_auto_box.isChecked():
            if getattr(self, "lbl_box", None):
                self.lbl_box.setText("Taille fixée à la main.")
            return
        span, who = 0.0, ""
        for d in self.molecules:
            for xyz in (d["confs"] or [np.asarray(d["mol"].coords(), float)]):
                xyz = np.asarray(xyz, float)
                if len(xyz) < 2:
                    continue
                s = float(np.linalg.norm(xyz - xyz.mean(axis=0), axis=1).max() * 2.0)
                if s > span:
                    span, who = s, d["name"]
        if span <= 0:
            self.lbl_box.setText("Aucune molécule chargée : taille laissée telle quelle.")
            return
        side = max(16.0, min(60.0, span + 10.0))
        self.sp_box.blockSignals(True)
        self.sp_box.setValue(side)
        self.sp_box.blockSignals(False)
        self.lbl_box.setText(_tr("%.0f Å : la plus grande molécule (<i>%s</i>) mesure %.1f Å, plus 10 Å de "
                             "marge pour ses rotations.") % (side, who, span))
        self._refresh_box()

    def _components_changed(self, *_a):
        """Cocher un composant le fait entrer dans le récepteur ET apparaître dans la vue 3D."""
        self._refresh_box()
        self._test_qm(quiet=True)

    def _checked(self, lst: QListWidget) -> List[str]:
        return [lst.item(i).data(Qt.UserRole) for i in range(lst.count())
                if lst.item(i).checkState() == Qt.Checked]

    def center(self):
        return tuple(float(s.value()) for s in self.cxyz)

    def _refresh_box(self):
        """Montre la protéine et la BOÎTE DE DOCKING en 3D.

        C'est le seul moyen de voir si la boîte tombe sur le site avant de lancer des heures de calcul.
        Un centre recopié depuis un article, ou pris sur le mauvais ligand d'une structure qui en compte
        plusieurs, donne une boîte posée dans le solvant — et un docking qui s'exécute sans rien trouver.
        """
        for s in self.cxyz:
            s.setEnabled(self.rb_manual.isChecked())
        if not self.rec_atoms:
            return
        try:
            if getattr(self, "_shown_pdb", None) != self.pdb_path and self.pdb_path:
                if self.view_prot.load_pdb(self.pdb_path):
                    self._shown_pdb = self.pdb_path
            self.view_prot.set_box(self.center(), float(self.sp_box.value()))
            self.view_prot.set_extra(self._kept_atoms())
            self.view_prot.set_ligand(*self._colig(), hide_key=self._colig_key)
        except Exception:
            pass

    def _colig(self):
        """Ligand co-cristallisé : coordonnées, éléments et liaisons, ou rien s'il est masqué.

        Il passe par le même chemin que la pose d'un docking classique, donc il est tracé en bâtons avec
        son halo — et non en semis de pastilles, où l'on ne distingue pas sa forme.
        """
        self._colig_key = ""
        try:
            from lilian.dock import pdbio
            from lilian.ui.cartoon import het_key
            key, g = pdbio.choose_ligand(self.rec_atoms)
        except Exception:
            key, g = None, None
        if key:
            # La cle est posée MÊME QUAND le ligand est masqué : c'est elle qui retire ses atomes du
            # semis d'hétéro-atomes. Sans cela, décocher la case laissait les atomes à l'écran, privés
            # de leurs liaisons.
            self._colig_key = het_key(key[0], key[1], key[2])
        if not g or not getattr(self, "chk_colig", None) or not self.chk_colig.isChecked():
            return None, (), ()
        xyz = np.array([[a["x"], a["y"], a["z"]] for a in g], float)
        els = [a["el"] for a in g]
        bonds = []
        if len(xyz) > 1:
            d = np.linalg.norm(xyz[:, None, :] - xyz[None, :, :], axis=2)
            for i in range(len(xyz)):
                for j in range(i + 1, len(xyz)):
                    if 0.4 < d[i, j] < 1.95:
                        bonds.append((i, j))
        return xyz, els, bonds

    def _test_qm_si_deja_fait(self, *_a):
        """Refait le test de région dès qu'on change de mode, mais seulement s'il avait déjà tourné."""
        self._refresh_qm()
        if getattr(self, "_qm_teste", False):
            try:
                self._test_qm()
            except Exception:
                pass

    def _kept_atoms(self):
        """Atomes des composants cochés : ils doivent SE VOIR dans la poche.

        Cocher « HOH » sans rien montrer revient à décider à l'aveugle : une eau au cœur du site et une
        eau de surface se cochent du même geste et n'ont pas du tout le même effet.
        """
        keep = set(self._checked(self.list_comp))
        out = []
        for a in self.rec_atoms:
            if a["rec"] == "HETATM" and a.get("resn", "") in keep and a["el"] != "H":
                out.append((float(a["x"]), float(a["y"]), float(a["z"]), a["el"]))
        return out

    def _overlays(self):
        """(calques, points) : la boîte en arêtes, la protéine en points colorés.

        La protéine passe par les POINTS et non par un calque à liaisons : tracer les liaisons de
        plusieurs milliers d'atomes coûterait cher pour une information qu'on ne lit pas à cette échelle,
        alors qu'un nuage dit immédiatement où est la poche.
        """
        c = np.asarray(self.center(), float)
        half = float(self.sp_box.value()) / 2.0
        # La vue montre le récepteur TEL QUE LE DOCKING LE VOIT : sans le ligand du cristal, dont la
        # place est précisément celle que notre molécule vient prendre. Le montrer donnerait l'illusion
        # d'une poche déjà occupée et ferait douter du centrage de la boîte.
        pts = []
        for a in self.receptor_atoms():
            if a["el"] == "H":
                continue
            # Un composant qu'on vient de cocher doit se VOIR dans la poche : c'est le seul moyen de
            # savoir si cette eau est au cœur du site ou perdue à la surface.
            rgb = (255, 170, 40) if a["rec"] == "HETATM" else (130, 142, 162)
            pts.append((float(a["x"]), float(a["y"]), float(a["z"]), rgb))
        corners = np.array([[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
                           float) * half + c
        bonds = []
        for i in range(8):
            for j in range(i + 1, 8):
                if np.count_nonzero(np.abs(corners[i] - corners[j]) > 1e-6) == 1:
                    bonds.append((i, j))             # arête : un seul axe diffère
        box = {"xyz": corners, "bonds": bonds, "color": (80, 200, 255), "width": 2.0}
        return [box], pts

    def _export_box_glb(self):
        if not self.rec_atoms:
            QMessageBox.information(self, "Export", "Charge d'abord une structure.")
            return
        path, _ = QFileDialog.getSaveFileName(self, _tr("Protéine et boîte"), "site.glb",
                                              "glTF binaire (*.glb)")
        if not path:
            return
        try:
            n = self._write_box_glb(path)
        except Exception as e:
            QMessageBox.warning(self, "Export", _tr("Échec : %s") % tr_erreur(e))
            return
        QMessageBox.information(self, "Export", _tr("%d atomes et la boîte enregistrés.") % n)

    def _write_box_glb(self, path: str) -> int:
        """Protéine en petites sphères et boîte en barres, dans un seul fichier glTF."""
        from lilian.ui.pes_views import _write_glb, _srgb_to_linear
        c = np.asarray(self.center(), float)
        half = float(self.sp_box.value()) / 2.0
        verts, cols, idx = [], [], []
        base = 0

        def cube(center, r, rgb):
            nonlocal base
            o = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                          [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float) * r + center
            fa = [(0, 1, 2), (0, 2, 3), (4, 6, 5), (4, 7, 6), (0, 4, 5), (0, 5, 1),
                  (1, 5, 6), (1, 6, 2), (2, 6, 7), (2, 7, 3), (3, 7, 4), (3, 4, 0)]
            verts.append(o.astype(np.float32))
            cols.append(np.tile(np.asarray(_srgb_to_linear(rgb), np.float32), (8, 1)))
            idx.append(np.asarray([[base + a, base + b, base + d] for a, b, d in fa], np.uint32).ravel())
            base += 8

        n = 0
        for a in self.receptor_atoms():
            if a["el"] == "H":
                continue
            rgb = (240, 180, 60) if a["rec"] == "HETATM" else (150, 160, 180)
            cube(np.array([a["x"], a["y"], a["z"]]), 0.28, rgb)
            n += 1
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    cube(c + np.array([sx, sy, sz]) * half, 0.35, (60, 200, 255))
        _write_glb(path, np.concatenate(verts), np.concatenate(cols), np.concatenate(idx))
        return n

    # ------------------------------------------------------------------ onglet 4 : actions
    def _refresh_qm(self):
        from lilian.qm import catalog as C
        key = self.cb_qm.currentData(Qt.UserRole) or "gfn2"
        fn = C.FUNCTIONAL_BY_KEY.get(key)
        self.cb_ff.setEnabled(True)
        if fn is not None and fn.engine == "pyscf":
            self.lbl_cost.setText(
                "<span style='color:#C0392B'><b>Attention au coût.</b></span> Une fonctionnelle DFT sur "
                "un agrégat de cent atomes et plus, répétée pour chaque pose de chaque conformère de "
                "chaque molécule, se compte en heures. GFN2-xTB donne la même topologie qualitative en "
                "quelques secondes ; garde la DFT pour les quelques poses qui comptent.")
        else:
            self.lbl_cost.setText("Semi-empirique : quelques secondes par pose. Le bon choix pour une "
                                  "série ; les valeurs de ρ sont qualitativement correctes.")
        self._test_qm(quiet=True)

    def forced_residues(self) -> List[str]:
        """Résidus cochés dans « à inclure si besoin » : ils entrent quoi qu'il arrive."""
        return [self.list_near.item(k).data(Qt.UserRole)
                for k in range(self.list_near.count())
                if self.list_near.item(k).checkState() == Qt.Checked]

    def _forced_changed(self, *_a):
        self._test_qm(quiet=True)

    def _test_qm(self, quiet: bool = False):
        """Compte les atomes traités en QM et NOMME les résidus concernés.

        Lancer sans ce compte, c'est découvrir après deux heures que la région est soit vide — centre mal
        placé — soit à quatre cents atomes, c'est-à-dire hors de portée. Et un nombre d'atomes ne suffit
        pas : savoir QUELS résidus sont dedans, et lesquels passent juste à côté, est ce qui permet de
        juger si le rayon est le bon.
        """
        self.list_in.clear()
        self.list_near.blockSignals(True)
        forced = set(self.forced_residues())
        self.list_near.clear()
        self.list_near.blockSignals(False)
        if not self.rec_atoms:
            self.lbl_region.setText("Charge une structure dans l'onglet 3, puis reviens ici pour compter.")
            return
        if not self.molecules:
            self.lbl_region.setText("Choisis une molécule dans l'onglet 1 pour compter.")
            return
        d = max(self.molecules, key=lambda m: len(m["mol"].atoms))
        xyz = np.asarray(d["confs"][0] if d["confs"] else d["mol"].coords(), float)
        xyz = xyz - xyz.mean(axis=0) + np.asarray(self.center(), float)
        extra = list(self._checked(self.list_qmcomp)) + sorted(forced)
        rec = self.receptor_atoms()
        comparatif = (self.cb_qmmode.currentData() == "comparative")
        note_mode = ""
        if comparatif:
            # EN MODE COMPARATIF, la région est l'union sur toutes les molécules et tous leurs
            # conformères : la montrer ici évite de découvrir après coup qu'elle est deux fois plus
            # grosse que prévu. Les poses du docking s'y ajouteront, elles ne sont pas encore connues.
            union = set(extra)
            for m in self.molecules:
                for conf in (m["confs"] or [m["mol"].coords()]):
                    c = np.asarray(conf, float)
                    c = c - c.mean(axis=0) + np.asarray(self.center(), float)
                    inf2 = Q.qm_region(rec, c, float(self.sp_radius.value()), self.chk_side.isChecked())
                    for r in inf2.get("residues", []):
                        union.add(r if isinstance(r, str) else "%s|%s|%s" % tuple(r))
            extra = sorted(union)
            note_mode = (_tr("<br><b>Région comparative</b> : union sur %d molécule(s) et leurs "
                         "conformères — %d résidu(s) imposés. Les poses du docking s'y ajouteront, "
                         "donc le compte final peut encore monter.") % (len(self.molecules), len(extra)))
        info = Q.qm_region(rec, xyz, float(self.sp_radius.value()),
                           self.chk_side.isChecked(), extra)
        self._qm_teste = True
        self.lbl_region.setText(
            _tr("%s<br>Essai fait avec <i>%s</i>, la plus grosse molécule, posée au centre de la boîte.%s")
            % (Q.region_report(info, float(self.sp_radius.value()), self.chk_side.isChecked()),
               d["name"], note_mode))
        inside = self._residues_of(info["indices"], rec)
        for key, n in inside:
            # La formule de la chaîne latérale est écrite à côté : c'est elle qui dit ce que le résidu
            # APPORTE à la densité. « SER 10 » ne se juge pas, « SER 10 — CH2–OH » si.
            sc = Q.side_chain(key[0])
            self.list_in.addItem(_tr("%s %s%s — %d atome(s)%s")
                                 % (key[0], key[1], key[2], n, ("   %s" % sc) if sc else ""))
        # Résidus juste en dehors : entre le rayon et le rayon + 3 Å.
        near = self._residues_within(xyz, float(self.sp_radius.value()) + 3.0, rec)
        have = {k for k, _n in inside}
        self.list_near.blockSignals(True)
        for key, dmin in near:
            if key in have:
                continue
            tag = "%s|%s|%s" % key
            sc = Q.side_chain(key[0])
            it = QListWidgetItem(_tr("%s %s%s — à %.1f Å%s")
                                 % (key[0], key[1], key[2], dmin, ("   %s" % sc) if sc else ""))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if tag in forced else Qt.Unchecked)
            it.setData(Qt.UserRole, tag)
            self.list_near.addItem(it)
        self.list_near.blockSignals(False)
        if not quiet and info["n_atoms"] == 0:
            QMessageBox.information(
                self, "Test QM",
                _tr("Aucun atome de la protéine dans le rayon : le centre de la boîte est probablement mal "
                "placé, ou la structure ne contient pas de site à cet endroit."))

    def receptor_atoms(self) -> List[dict]:
        """Le récepteur TEL QUE LE DOCKING LE VOIT : sans le ligand co-cristallisé, et sans les
        hétéro-composants qu'on n'a pas cochés.

        Le fichier PDB brut contient le ligand du cristal. Le docking le retire — c'est sa place que
        notre molécule vient prendre. Si la région QM était découpée dans le fichier brut, elle
        contiendrait les deux ligands superposés : des atomes à quelques dixièmes d'ångström les uns des
        autres, une densité absurde, et des points critiques qui ne décrivent rien. Le filtre appliqué
        ici est donc le même que celui du docking.
        """
        # SUR UN COMPLEXE DÉJÀ FORMÉ, le récepteur est celui du complexe — protoné s'il a fallu
        # l'être — et non la cible chargée séparément. Les deux fichiers n'ont aucune raison de
        # coïncider, et découper la région QM dans le mauvais ne donnerait pas un résultat
        # approximatif : il porterait sur un autre site.
        if getattr(self, "rb_complexe", None) is not None and self.rb_complexe.isChecked():
            return list((getattr(self, "_cplx", None) or {}).get("rec_atoms") or [])
        if not self.rec_atoms:
            return []
        keep = set(self._checked(self.list_comp))          # noms d'espèce : HOH, ZN, NAG…
        drop = None
        try:
            from lilian.dock import pdbio
            key, _g = pdbio.choose_ligand(self.rec_atoms)
            if key is not None:
                drop = key                                 # CE ligand-là, pas toute son espèce
        except Exception:
            pass
        out = []
        for a in self.rec_atoms:
            if a["rec"] != "HETATM":
                out.append(a)
                continue
            here = (a.get("resn", ""), a.get("chain", ""), a.get("resi", ""))
            if drop is not None and here == drop:
                continue
            if here[0] not in keep:
                continue
            out.append(a)
        return out

    def _residues_of(self, indices, rec=None) -> List:
        """Résidus représentés dans la région, avec le nombre d'atomes de chacun."""
        rec = self.rec_atoms if rec is None else rec
        counts = {}
        for i in indices:
            a = rec[i]
            key = (a.get("resn", ""), a.get("chain", ""), a.get("resi", ""))
            counts[key] = counts.get(key, 0) + 1
        return sorted(counts.items(), key=lambda kv: (kv[0][1], _num_or(kv[0][2])))

    def _residues_within(self, lig_xyz, radius: float, rec=None) -> List:
        """Résidus dont un atome au moins est à moins de `radius` du ligand, avec leur distance."""
        rec = self.rec_atoms if rec is None else rec
        P = np.array([[a["x"], a["y"], a["z"]] for a in rec], float)
        if not len(P):
            return []
        d = np.linalg.norm(P[:, None, :] - np.asarray(lig_xyz, float)[None, :, :], axis=2).min(axis=1)
        best = {}
        for i, dist in enumerate(d):
            if dist > radius:
                continue
            a = rec[i]
            key = (a.get("resn", ""), a.get("chain", ""), a.get("resi", ""))
            if key not in best or dist < best[key]:
                best[key] = float(dist)
        return sorted(best.items(), key=lambda kv: kv[1])

    # ------------------------------------------------------------------ réglages
    def settings(self) -> Q.Settings:
        s = Q.Settings()
        s.source = "csv" if self.rb_csv.isChecked() else "current"
        s.csv_path = self.csv_path.text().strip()
        s.gen_conformers = self.chk_conf.isChecked()
        s.n_conf = int(self.sp_conf.value())
        s.conf_rms = float(self.sp_rms.value())
        s.boltzmann = self.chk_bolt.isChecked()
        s.temperature = float(self.sp_temp.value())
        d = self.out_dir()
        s.out_dir = str(d) if d else ""
        s.engine = self.cb_engine.currentText()
        s.pdb = getattr(self, "pdb_path", "") or self.ed_pdb.text().strip()
        s.keep = self._checked(self.list_comp)
        s.center = self.center()
        s.box = float(self.sp_box.value())
        s.exhaustiveness = int(self.sp_exh.value())
        s.n_poses = int(self.sp_poses.value())
        s.qm_level = self.cb_qm.currentData(Qt.UserRole) or "gfn2"
        s.mm_forcefield = self.cb_ff.currentData(Qt.UserRole) or "amber14-all.xml"
        s.qm_radius = float(self.sp_radius.value())
        s.qm_mode = self.cb_qmmode.currentData() or "adaptative"
        s.ph = float(self.sp_ph.value())
        s.n_threads = int(self.sp_cores.value())
        s.fig_dpi = int(self.sp_dpi.value())
        s.whole_sidechains = self.chk_side.isChecked()
        s.qm_components = list(self._checked(self.list_qmcomp)) + self.forced_residues()
        s.dedup_rmsd = float(self.sp_dedup.value())
        s.columns = [self.list_cols.item(i).data(Qt.UserRole) for i in range(self.list_cols.count())
                     if self.list_cols.item(i).checkState() == Qt.Checked]
        # LES GRAINES ET LES RÉGLAGES DE FIGURES. Sans eux dans `Settings`, ils ne pouvaient pas
        # entrer dans le code de reproductibilité, et la campagne restait irreproductible même avec
        # un code en main.
        txt = self.ed_seed.text().strip()
        if txt.isdigit():
            s.seed = int(txt)
        else:
            # Tirée une fois, pour TOUTE la campagne, et conservée : le code doit porter la valeur
            # employée, pas la case vide.
            import random
            s.seed = random.randint(1, 2_000_000_000)
            self.ed_seed.setText(str(s.seed))
        s.conf_seed = int(self.sp_cseed.value())
        s.graph_options = dict(getattr(self, "_graph_options", None) or {})
        s.graph_plane = getattr(self, "_graph_plane", None)
        s.fig_opts = {k: dict(v) for k, v in (getattr(self, "_fig_opts", None) or {}).items()}
        return s

    # ------------------------------------------------------------------ code de reproductibilité
    def code_repro(self) -> str:
        """Le code d'une ligne de la campagne."""
        from lilian.repro import code as repro
        return repro.encode_qtaimmm(self.settings())

    def _montrer_code(self):
        """Affiche le code et le met dans le presse-papiers."""
        from PySide6.QtWidgets import QApplication as _QA
        c = self.code_repro()
        _QA.clipboard().setText(c)
        b = QMessageBox(self)
        b.setWindowTitle("Code de calcul")
        b.setTextFormat(Qt.PlainText)
        b.setText(_tr("Ce code contient TOUT ce qui change le résultat de la campagne : les deux "
                  "graines, la boîte, le pH, les composants conservés, la région QM et les réglages "
                  "de chaque figure.\n\nIl est déjà copié dans le presse-papiers.\n\n") + c)
        b.setDetailedText(c)
        b.exec()

    def appliquer_code(self, c: str) -> bool:
        """Repose un code sur les champs de la fenêtre. Rend vrai si le code a été compris."""
        from lilian.repro import code as repro
        try:
            d = repro.decode(c)
        except ValueError:
            return False
        if d.get("engine") != "QTAIMMM":
            return False
        o = d.get("qtaimmm") or {}
        if "seed" in o:
            self.ed_seed.setText(str(int(o["seed"])))
        if "conf_seed" in o:
            self.sp_cseed.setValue(int(o["conf_seed"]))
        for cle, widget, conv in (("n_conf", self.sp_conf, int), ("conf_rms", self.sp_rms, float),
                                  ("temperature", self.sp_temp, float), ("box", self.sp_box, float),
                                  ("exhaustiveness", self.sp_exh, int),
                                  ("n_poses", self.sp_poses, int), ("ph", self.sp_ph, float),
                                  ("qm_radius", self.sp_radius, float),
                                  ("fig_dpi", self.sp_dpi, int),
                                  ("dedup_rmsd", self.sp_dedup, float)):
            if cle in o:
                try:
                    widget.setValue(conv(o[cle]))
                except (TypeError, ValueError):
                    pass
        if "gen_conformers" in o:
            self.chk_conf.setChecked(bool(o["gen_conformers"]))
        if "boltzmann" in o:
            self.chk_bolt.setChecked(bool(o["boltzmann"]))
        if "whole_sidechains" in o:
            self.chk_side.setChecked(bool(o["whole_sidechains"]))
        # Les réglages de figures et le plan ne sont pas des champs de la fenêtre : ils sont gardés
        # tels quels et repartiront dans le prochain `settings()`.
        self._fig_opts = {k: dict(v) for k, v in (o.get("fig_opts") or {}).items()}
        self._graph_options = dict(o.get("graph_options") or {})
        self._graph_plane = o.get("graph_plane")
        return True

    def chosen_figures(self) -> List[str]:
        return [k for k, cb in self.figs.items() if cb.isChecked()]

    # ------------------------------------------------------------------ premier temps : docking
    def _launch_dock(self):
        why = self._missing_for_dock()
        if why:
            QMessageBox.information(self, "Docking", why)
            return
        s = self.settings()
        n_conf = sum(len(d["confs"]) for d in self.molecules)
        if QMessageBox.question(
                self, "Lancer le docking",
                _tr("%d molécule(s), %d conformère(s), jusqu'à %d poses.\n\nMoteur %s, exhaustivité %d, "
                "boîte de %.0f Å.\n\nLe tableau des scores sera écrit dans le dossier de sortie ; "
                "l'analyse QTAIM viendra ensuite, depuis l'onglet 5.")
                % (len(self.molecules), n_conf, n_conf * s.n_poses, s.engine, s.exhaustiveness, s.box),
        ) != QMessageBox.Yes:
            return
        self._start(phase="dock")

    def _missing_for_dock(self) -> str:
        if not self.molecules:
            return "Choisis une molécule ou un fichier CSV dans l'onglet 1."
        if not any(d["confs"] for d in self.molecules):
            return "Génère les conformères dans l'onglet 1."
        if not self.rec_atoms:
            return "Charge une structure dans l'onglet 3."
        if self.out_dir() is None:
            return "Indique un emplacement et un nom de dossier dans l'onglet 1."
        return ""

    # ------------------------------------------------------------------ second temps : QTAIM
    def _launch_qtaim(self):
        why = self._missing_for_dock()
        if why:
            QMessageBox.information(self, "Analyse QTAIM", why)
            return
        if not self.docked:
            if QMessageBox.question(
                    self, "Analyse QTAIM",
                    _tr("Le docking n'a pas encore été lancé depuis cette fenêtre.\n\nL'analyse va donc "
                    "docker puis analyser d'un seul tenant, sans que tu aies pu regarder les poses. "
                    "Continuer quand même ?")) != QMessageBox.Yes:
                return
        s = self.settings()
        info_region = ""
        if self.rec_atoms and self.molecules:
            d = max(self.molecules, key=lambda m: len(m["mol"].atoms))
            xyz = np.asarray(d["confs"][0] if d["confs"] else d["mol"].coords(), float)
            xyz = xyz - xyz.mean(axis=0) + np.asarray(self.center(), float)
            info = Q.qm_region(self.receptor_atoms(), xyz, s.qm_radius, s.whole_sidechains,
                               s.qm_components)
            info_region = _tr(" Région figée : %d atomes de protéine, %d liaison(s) rebouchée(s).") % (
                info["n_atoms"], info["cut_bonds"])
        if QMessageBox.question(
                self, "Lancer l'analyse QTAIM",
                _tr("Niveau %s, rayon %.1f Å%s.%s\n\nUn point simple et une recherche de points critiques "
                "par pose retenue : c'est la partie coûteuse. Lancer ?")
                % (s.qm_level, s.qm_radius,
                   ", chaînes latérales entières" if s.whole_sidechains else "", info_region),
        ) != QMessageBox.Yes:
            return
        self._start(phase="qtaim")

    # ------------------------------------------------------------------ fil d'exécution
    def _start(self, phase: str):
        if getattr(self, "thread", None) is not None and self.thread.isRunning():
            return
        # Sur un complexe déjà formé, il n'y a RIEN à docker : le bouton « docking » ne mène nulle
        # part, et la seule phase qui ait un sens est l'analyse.
        if self.rb_complexe.isChecked():
            if not getattr(self, "_cplx", None) and self._preparer_complexe() is None:
                return
            phase = "qtaim"
        s = self.settings()
        # LE CODE EST ÉCRIT AVANT DE PARTIR. Il voyage dans le payload, il est inscrit en tête du
        # journal et déposé dans le dossier de sortie : une campagne de plusieurs heures dont on ne
        # retrouverait pas les réglages n'aurait servi à rien.
        from lilian.repro import code as repro
        code_campagne = repro.encode_qtaimmm(s)
        payload = {"settings": s, "molecules": self.molecules, "receptor": self.receptor_atoms(),
                   "phase": phase, "figures": self.chosen_figures(), "code": code_campagne}
        d = self.out_dir()
        if d is not None:
            try:
                d.mkdir(parents=True, exist_ok=True)
                (d / "code_reproductibilite.txt").write_text(
                    code_campagne + "\n", encoding="utf-8")
            except OSError:
                pass                 # un dossier non inscriptible ne doit pas empêcher la campagne
        self.lbl_state.setText(_tr("Code de calcul : ") + code_campagne)
        self.launched.emit(payload)
        if self.runner is not None:
            self.runner(payload)
            return
        from lilian.dock import qtaimmm_run as R
        # SUR UN COMPLEXE DÉJÀ FORMÉ, LE « DOCKING » REND LA POSE DU FICHIER.
        #
        # C'est la seule différence entre les deux voies : la campagne appelle sa fonction de
        # docking sans savoir d'où vient la pose, et tout ce qui suit — région QM, densité,
        # topologie, figures, tableau — est le code habituel, éprouvé. Il n'y a donc pas deux
        # analyses à tenir à jour, et ce qu'on obtient se compare sans réserve.
        dock = self._dock_one
        if self.rb_complexe.isChecked() and getattr(self, "_cplx", None):
            from lilian.dock import complexe as CX
            dock = CX.dock_fixe(self._cplx["lig_els"], self._cplx["lig_xyz"])
        self.thread = CampaignThread(payload, self.out_dir(), dock,
                                     R.xtb_single_point(s.qm_level,
                                                        cores=R._resolve_threads(s.n_threads)),
                                     basis="6-31G*")
        self.overlay = RunOverlay(self.centralWidget())
        self.overlay.setGeometry(self.centralWidget().rect())
        self.overlay.title.setText(
            _tr("Analyse QTAIM de la pose fournie") if self.rb_complexe.isChecked()
            else (_tr("Docking de tous les conformères") if phase == "dock"
                  else _tr("Analyse QTAIM des poses retenues")))
        self.overlay.show()
        self.overlay.raise_()
        self.overlay.stopped.connect(self.thread.stop)
        self.thread.progress.connect(self.overlay.set_progress)
        self.thread.log.connect(self.lbl_state.setText)
        self.thread.log.connect(self.overlay.append)
        # CE QUI A ÉTÉ AJOUTÉ AU COMPLEXE DOIT FIGURER DANS LE JOURNAL, en tête, avant tout le
        # reste. Les hydrogènes ajoutés — ou manquants — décident de ce que les énergies de contact
        # veulent dire : les montrer une fois dans une boîte, puis les oublier, reviendrait à
        # laisser lire les résultats sans savoir sur quoi ils portent.
        for avert in (getattr(self, "_cplx", None) or {}).get("avertissements", []):
            self.overlay.append("⚠ " + avert)
        self.thread.done.connect(lambda res, ph=phase: self._finished(res, ph))
        for b in (self.b_dock, self.b_qtaim, self.b_gen):
            b.setEnabled(False)
        self.thread.start()

    def _dock_one(self, mol: Dict, k: int, xyz, folder: Path) -> List[Dict]:
        """Docking d'un conformère, délégué au moteur déjà en place dans Lilian.

        Rien n'est réécrit ici : le même `build_job` / `run` que l'onglet de docking habituel, donc la
        même préparation du récepteur — préparée une seule fois et réutilisée — et les mêmes scores. Un
        second chemin de docking donnerait des nombres non comparables à ceux que Lilian affiche
        partout ailleurs.
        """
        from lilian.dock import run as D
        from lilian.dock import qtaimmm_run as R
        s = self.settings()
        work = Path(folder) / ("dock_%02d" % (k + 1))
        work.mkdir(parents=True, exist_ok=True)
        sdf = _write_sdf(mol["mol"], xyz, work / "ligand_input.sdf")
        opts = {"center": list(s.center), "box": float(s.box), "exhaustiveness": s.exhaustiveness,
                "n_poses": s.n_poses, "keep_cofactors": bool(s.keep),
                # Le pH décide de l'état de protonation des chaînes acides et basiques, donc des
                # hydrogènes que PDBFixer ajoute — et c'est dans CE récepteur-là que la région QM est
                # ensuite découpée. En QTAIM, un site sans hydrogènes n'a pas de liaisons hydrogène.
                "ph": float(getattr(s, "ph", 7.4)),
                # LA GRAINE. Sans elle, Vina tire au hasard et deux campagnes aux mêmes réglages ne
                # donnent pas les mêmes poses : l'analyse QTAIM qui suit porte alors sur une pose
                # qu'on ne sait pas retrouver. Tirée une fois pour toute la campagne, puis écrite
                # dans le code de reproductibilité.
                "seed": int(getattr(s, "seed", 0) or 0)}
        job = D.build_job("simple", [s.pdb], sdf, opts, engine=s.engine)
        # Le journal du moteur doit REMONTER. Il était jeté (`lambda m: None`) : quand le docking
        # échouait — moteur absent, récepteur illisible, boîte vide — la campagne se terminait en une
        # seconde sur « aucune pose retenue après élagage », ce qui accusait l'élagage alors qu'il
        # n'avait jamais rien eu à élaguer.
        res = D.run(work, job, self._dock_log)
        if not res.get("ok", True):
            raise RuntimeError(str(res.get("error") or "le moteur de docking n'a rien renvoyé"))
        if not res.get("targets"):
            raise RuntimeError("le moteur n'a produit aucune cible exploitable — voir le journal")
        want = [a.el for a in mol["mol"].atoms]
        out: List[Dict] = []
        for tgt in res.get("targets", []):
            poses_sdf = tgt.get("poses_sdf", "")
            if not poses_sdf or not Path(poses_sdf).exists():
                continue
            for i, pose in enumerate(tgt.get("poses", [])):
                els, crd = R.pose_atoms(poses_sdf, i)
                if crd is None or not len(crd):
                    continue
                if sorted(els) != sorted(want):
                    # COMPOSITION, pas ordre. Open Babel et Meeko réécrivent le fichier et replacent
                    # couramment les hydrogènes en fin de liste : exiger le même ORDRE faisait jeter
                    # TOUTES les poses, avec un message absurde — « 31 atomes au lieu de 31 » — et la
                    # campagne se terminait sans rien retenir. Ce qui compte est que ce soit la même
                    # molécule ; l'ordre propre à la pose voyage avec elle, ci-dessous, et c'est lui
                    # qui sera associé aux coordonnées.
                    self._dock_log(_tr("pose %d ignorée : %s au lieu de %s")
                                   % (i + 1, _formula(els), _formula(want)))
                    continue
                out.append({"xyz": np.asarray(crd, float), "els": list(els),
                            "score": float(pose.get("score", float("nan"))),
                            "boltzmann": float("nan"), "charge": 0, "rank": i + 1})
        return out

    def _dock_log(self, line: str):
        """Renvoie une ligne du moteur vers le journal de l'écran de chargement."""
        th = getattr(self, "thread", None)
        if th is not None:
            th.log.emit(str(line))

    def _finished(self, res: Dict, phase: str):
        for b in (self.b_dock, self.b_qtaim, self.b_gen):
            b.setEnabled(True)
        if getattr(self, "overlay", None) is not None:
            self.overlay.hide()
            self.overlay.deleteLater()
            self.overlay = None
        if not res.get("ok"):
            QMessageBox.warning(self, "Campagne",
                                _tr("L'exécution s'est arrêtée :\n\n%s") % str(res.get("error", ""))[-1200:])
            return
        n = len(res.get("rows", []))
        where = str(Path(res.get("csv", "")).parent)
        echecs = res.get("failures") or []
        if not n and echecs:
            QMessageBox.warning(
                self, "Campagne",
                _tr("Aucune pose : le docking a échoué sur %d conformère(s).\n\n%s\n\nLe journal complet "
                "est dans l'écran de chargement.") % (len(echecs), "\n".join(echecs[:4])))
            self.lbl_state.setText(_tr("Docking en échec : %s") % echecs[0][:160])
            return
        if phase == "dock":
            self.docked = True
            msg = _tr("Docking terminé : %d pose(s) retenue(s) après élagage.") % n
            self.lbl_dock.setText(_tr("%s Tableau et fichiers dans %s. Choisis les poses à analyser.")
                                  % (msg, where))
            # L'onglet 4 est celui où l'on CHOISIT ce qu'on analyse ; sauter directement au 5 faisait
            # passer par-dessus cette décision.
            self.tabs.setCurrentIndex(3)
        else:
            msg = _tr("Analyse terminée : %d pose(s) analysée(s).") % n
            # Les images s'ouvrent DANS le logiciel : le dossier reste disponible, il n'est plus
            # obligatoire. S'il en manque, la galerie dit pourquoi au lieu de laisser un vide.
            self.gallery.charger(res.get("rows") or [], res.get("failed_figures") or [])
            n_fig = sum(len(r.get("figures") or {}) for r in (res.get("rows") or []))
            rates = res.get("failed_figures") or []
            if n_fig:
                msg += _tr(" %d figure(s) : onglet « 6 · Figures ».") % n_fig
                self.tabs.setCurrentIndex(5)
            if rates:
                msg += _tr(" %d figure(s) n'ont pas pu être produites (%s).") % (
                    len(rates), "; ".join(_tr("%s : %s") % (a, str(b)[:80]) for a, b in rates[:2]))
        if res.get("stopped"):
            msg = _tr("Arrêté — ") + msg
        self._enregistrer_resultat(res, phase, where, n)
        QMessageBox.information(self, "Campagne", _tr("%s\n\nRésultats dans :\n%s") % (msg, where))
        self.lbl_state.setText("%s — %s" % (msg, where))

    def _enregistrer_resultat(self, res: Dict, phase: str, where: str, n: int):
        """Inscrit la campagne dans « Results », avec son code et son dossier.

        Les deux phases sont enregistrées séparément : un docking sans analyse reste un résultat
        qu'on veut retrouver — ses poses sont sur le disque et son code les refait à l'identique.
        """
        if not self.on_result:
            return
        try:
            s = self.settings()
            # LES DEUX PHASES SONT UN SEUL TRAVAIL, dans un seul dossier : le titre dit jusqu'où on
            # est allé, et la fusion par dossier (côté projet) fait qu'une seule entrée paraît.
            titre = (_tr("Docking QTAIM/MM — %d pose(s) placée(s)") % n if phase == "dock"
                     else _tr("Docking QTAIM/MM — %d pose(s) analysée(s)") % n)
            params = {"engine": "qtaimmm", "phase": phase,
                      "receptor": getattr(s, "receptor", "") or "",
                      "molecules": len(getattr(self, "molecules", []) or []),
                      "level": getattr(s, "level", "") or ""}
            resume = {"poses": n, "figures": sum(len(r.get("figures") or {})
                                                 for r in (res.get("rows") or [])),
                      "csv": res.get("csv", "")}
            self.on_result("dock_qtaimmm", titre, params, resume, self.code_repro(), where)
        except Exception as e:                      # l'enregistrement ne doit jamais perdre un calcul
            self.lbl_state.setText(_tr("%s — résultat non inscrit au projet (%s)")
                                   % (self.lbl_state.text(), tr_erreur(e)))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if getattr(self, "overlay", None) is not None:
            self.overlay.setGeometry(self.centralWidget().rect())


def _num_or(s, default: float = 1e9) -> float:
    try:
        return float(str(s).strip() or default)
    except (TypeError, ValueError):
        return default


def _write_sdf(mol, xyz, path: Path) -> Path:
    """Écrit le conformère en SDF pour le moteur de docking, sans toucher à la molécule dessinée."""
    import copy
    m = copy.deepcopy(mol)
    for a, p in zip(m.atoms, np.asarray(xyz, float)):
        a.x, a.y, a.z = float(p[0]), float(p[1]), float(p[2])
    from lilian.chem import rdkit_bridge as rb
    path.parent.mkdir(parents=True, exist_ok=True)
    rb.save_sdf(m, path)
    return path


# ---------------------------------------------------------------------------------- exécution
class CampaignThread(QThread):
    """Déroule la campagne hors du fil de l'interface. Les signaux sont le seul lien avec elle."""
    log = Signal(str)
    progress = Signal(float, str, float)
    done = Signal(object)

    def __init__(self, payload: Dict, out_dir: Path, dock: Callable, single_point: Callable,
                 basis: str = "6-31G*"):
        super().__init__()
        self.payload = payload
        self.out_dir = Path(out_dir)
        self.dock = dock
        self.single_point = single_point
        self.basis = basis
        self._stop = False

    def run(self):
        import traceback
        from lilian.dock import qtaimmm_run as R
        try:
            phase = self.payload.get("phase", "qtaim")
            camp = R.Campaign(self.payload["settings"], self.payload["receptor"],
                              self.payload["molecules"], self.dock, self.single_point,
                              log=self.log.emit, progress=self.progress.emit,
                              cancel=lambda: self._stop, basis=self.basis,
                              figures=self.payload.get("figures") if phase == "qtaim" else [],
                              phase=phase)
            csv_path = camp.run(self.out_dir)
            self.done.emit({"ok": True, "csv": str(csv_path), "rows": camp.rows,
                            "dropped": camp.dropped, "failures": camp.failures,
                            "failed_figures": camp.failed_figures,
                            "stopped": self._stop})
        except Exception:
            self.done.emit({"ok": False, "error": traceback.format_exc()})

    def stop(self):
        self._stop = True


def _formula(els) -> str:
    """Formule brute d'une liste de symboles : C7H9N2 plutôt qu'un nombre d'atomes.

    « 31 atomes au lieu de 31 » n'apprenait rien. Une formule dit tout de suite s'il s'agit d'une autre
    molécule, d'un hydrogène perdu ou d'un simple réordonnancement.
    """
    from collections import Counter
    n = Counter(els)
    ordre = ["C", "H"] + sorted(k for k in n if k not in ("C", "H"))
    return "".join("%s%s" % (e, n[e] if n[e] > 1 else "") for e in ordre if n.get(e))


# Ce que chaque figure montre, à quoi elle sert, et comment la lire. Une figure qu'on ne sait pas lire
# ne sert à rien, et ces conventions ne sont évidentes pour personne : il faut les écrire.
AIDE_FIGURES = {
    "graphe": (
        "Graphe moléculaire QTAIM",
        "<b>Ce que c'est.</b> La carte des atomes et de ce qui les relie, vue dans le plan qui montre le "
        "mieux le contact. Le squelette est tracé d'après les rayons covalents ; les points critiques de "
        "la densité sont posés par-dessus.<br><br>"
        "<b>À quoi ça sert.</b> Voir d'un coup d'œil QUELS atomes du ligand touchent QUELS résidus, et à "
        "quel titre. C'est la figure à regarder en premier.<br><br>"
        "<b>Comment la lire.</b> Les atomes du ligand sont gros, cerclés de noir et nommés ; ceux du site "
        "sont petits et pâles, avec le nom de leur résidu écrit une fois (SER102, LEU55). Un trait "
        "pointillé <b>vert</b> signale un contact qui a l'allure d'une liaison hydrogène ; un pointillé "
        "<b>rouge</b>, un autre type de contact. La pastille au milieu du pointillé est le point de "
        "liaison (3,−1) : c'est là que sont mesurés ρ et l'énergie reportées dans la légende.<br><br>"
        "<b>Ce qu'elle ne dit pas.</b> Un trait n'est pas une force : il dit qu'un chemin de densité "
        "existe. L'intensité se lit dans ρ et dans l'énergie d'Espinosa, pas dans l'épaisseur du trait."),
    "surface": (
        "Surface d'isodensité",
        "<b>Ce que c'est.</b> La surface où la densité électronique vaut une valeur fixée (0,02 u.a. par "
        "défaut), c'est-à-dire à peu près l'enveloppe de la matière.<br><br>"
        "<b>À quoi ça sert.</b> Montrer la FORME du contact : qui s'emboîte dans quoi, sur quelle "
        "étendue, et si le ligand est serré ou flotte.<br><br>"
        "<b>Comment la lire.</b> Teinte froide : le site. Teinte chaude : le ligand. Là où les deux "
        "surfaces se touchent, la couture marque l'aire de contact. Les pastilles jaunes sont les "
        "points de liaison d'interface, chacun étiqueté par sa valeur de ρ — plus elle est grande, plus "
        "le contact est serré.<br><br>"
        "<b>Repère d'ordre de grandeur.</b> ρ ≈ 0,002 à 0,005 : contact faible, de type van der Waals. "
        "0,01 à 0,03 : liaison hydrogène franche. Au-delà de 0,1 : on n'est plus dans une interaction "
        "mais dans une liaison chimique."),
    "densite": (
        "Carte de densité électronique",
        "<b>Ce que c'est.</b> ρ dans le plan du contact, en échelle logarithmique.<br><br>"
        "<b>À quoi ça sert.</b> Voir si la densité se referme entre les deux partenaires — un pont — ou "
        "si elle s'effondre entre eux — deux objets qui se frôlent sans se lier.<br><br>"
        "<b>Comment la lire.</b> Rouge sombre : les noyaux. La zone pâle entre deux atomes est le col de "
        "densité ; sa hauteur est ρ au point de liaison. L'échelle est logarithmique parce que ρ varie "
        "d'un facteur mille entre un noyau et une interface : une échelle linéaire ne montrerait que "
        "les noyaux."),
    "laplacien": (
        "Laplacien de la densité",
        "<b>Ce que c'est.</b> ∇²ρ, la courbure de la densité, dans le même plan.<br><br>"
        "<b>À quoi ça sert.</b> Distinguer une interaction PARTAGÉE (covalente) d'une interaction de "
        "COUCHE FERMÉE (électrostatique, liaison hydrogène, van der Waals). C'est le critère le plus "
        "employé de la théorie.<br><br>"
        "<b>Comment la lire.</b> Rouge : ∇²ρ &lt; 0, la charge est concentrée — doublets libres, liaisons "
        "covalentes. Bleu : ∇²ρ &gt; 0, la charge est dépeuplée — couches fermées. À l'interface d'un "
        "complexe non covalent, on attend du bleu entre les partenaires ; du rouge y signalerait un "
        "début de liaison chimique, qui mérite d'être regardé de près."),
    "deformation": (
        "Densité de déformation",
        "<b>Ce que c'est.</b> ρ(complexe) − Σ ρ(atomes isolés) : ce que la formation du complexe a "
        "déplacé, et rien d'autre.<br><br>"
        "<b>À quoi ça sert.</b> Isoler l'effet de l'interaction. La densité totale est écrasée par les "
        "couches de cœur, qui ne participent à rien ; la différence les élimine.<br><br>"
        "<b>Comment la lire.</b> Les zones positives ont gagné de la densité, les négatives en ont "
        "perdu. Un transfert de charge du site vers le ligand se voit comme un couple perte/gain de part "
        "et d'autre du contact."),
    "barres": (
        "Énergies des contacts",
        "<b>Ce que c'est.</b> Un bâton par contact ligand–site, trié du plus fort au plus faible. La "
        "longueur est l'énergie d'Espinosa, E ≈ ½·V mesurée au point critique du contact.<br><br>"
        "<b>À quoi ça sert.</b> Le tableau donne les mêmes nombres ; le bâton donne la HIÉRARCHIE. "
        "C'est ce qu'on regarde quand on compare deux ligands, ou quand on cherche quel contact on "
        "perdrait en modifiant une partie de la molécule.<br><br>"
        "<b>Comment le lire.</b> Vert : le contact a l'allure d'une liaison hydrogène. Rouge : un autre "
        "type de contact. La distance est écrite à côté de l'énergie, car deux contacts de même énergie "
        "à des distances différentes ne sont pas de même nature.<br><br>"
        "<b>Ce qu'elle ne dit pas.</b> La somme des bâtons n'est pas l'énergie d'interaction du "
        "complexe. L'estimation d'Espinosa a été établie sur des liaisons hydrogène ; appliquée à un "
        "contact dispersif, elle donne un ordre de grandeur, pas une mesure.<br><br>"
        "<b>Le texte sur l'image.</b> La phrase qui explique comment la figure est construite n'est PAS écrite dessus : une figure se télécharge pour être publiée, et cette explication appartient à la légende de l'article, pas à l'image. Ce qui reste sur la figure est ce qu'il faut pour la lire — le titre, la clé des couleurs, et ce qui a été écarté. La phrase se remet dans les réglages de figure, sous « Phrase d'explication sur la figure »."),
    "correlation": (
        "Densité contre énergie du contact",
        "<b>Ce que c'est.</b> Chaque contact porté par ρ au point critique en abscisse et par |E| en "
        "ordonnée, avec la droite des moindres carrés et son coefficient.<br><br>"
        "<b>À quoi ça sert.</b> Deux choses. Vérifier que la série se tient : la relation entre ρ au "
        "point critique et l'énergie d'interaction est l'un des résultats les mieux établis de "
        "l'analyse QTAIM des liaisons hydrogène, et une série qui s'y conforme est une série qu'on peut "
        "présenter. Et repérer le point qui sort du lot, qui est souvent le plus intéressant.<br><br>"
        "<b>Comment la lire.</b> Un r proche de 1 dit que les contacts sont de même nature. Un nuage "
        "dispersé dit qu'ils ne le sont pas — typiquement un mélange de liaisons hydrogène et de "
        "contacts dispersifs, qui ne suivent pas la même loi.<br><br>"
        "<b>Ce qu'elle ne dit pas.</b> La droite est descriptive. Elle ne sert pas à prédire l'énergie "
        "d'un contact qu'on n'aurait pas calculé."),
    "nci": (
        "Diagramme NCI",
        "<b>Ce que c'est.</b> Le gradient de densité réduit s = |∇ρ| / (2(3π²)^⅓ ρ^(4/3)) porté en "
        "fonction de sign(λ₂)·ρ, sur tout un volume autour du ligand et non aux seuls points "
        "critiques.<br><br>"
        "<b>À quoi ça sert.</b> Le graphe moléculaire dit OÙ sont les contacts. Celui-ci dit de quelle "
        "NATURE ils sont, et il voit les interactions trop diffuses pour produire un point critique — "
        "l'empilement de deux cycles, par exemple. C'est la figure attendue aujourd'hui dans une étude "
        "d'interface.<br><br>"
        "<b>Comment le lire.</b> Chaque pointe qui descend vers l'axe est une interaction. Sa position "
        "horizontale dit sa force. Sa couleur dit sa nature : <b>bleu</b> pour une interaction "
        "attractive et dirigée (liaison hydrogène, halogène), <b>vert</b> pour van der Waals, "
        "<b>rouge</b> pour une gêne stérique — le centre d'un cycle, deux groupes qui se repoussent. "
        "C'est le signe de λ₂ qui fait cette distinction : ρ seule ne peut pas la faire.<br><br>"
        "<b>Ce qu'il ne dit pas.</b> Un complexe tenu uniquement par la dispersion donne un diagramme "
        "tout vert sans pointe bleue. Ce n'est pas un échec du calcul : c'est le résultat.<br><br>"
        "<b>Coût.</b> C'est la figure la plus chère : elle échantillonne un volume et calcule des "
        "courbures. Elle a son propre processus, pour qu'un incident de sa part n'emporte pas les "
        "autres figures."),
    "radar": (
        "Radar comparatif",
        "<b>Ce que c'est.</b> Les molécules de la campagne superposées sur les mêmes axes, chacune sur sa "
        "MEILLEURE pose.<br><br>"
        "<b>À quoi ça sert.</b> Classer, pas quantifier. On y voit tout de suite laquelle domine et sur "
        "quel critère.<br><br>"
        "<b>Comment le lire.</b> Chaque axe est normalisé sur l'étendue de la campagne : la forme ne "
        "veut rien dire dans l'absolu, seulement les unes par rapport aux autres. Les axes où « moins "
        "vaut mieux » (score de docking, énergie d'Espinosa) sont retournés, de sorte que vers "
        "l'extérieur signifie toujours « meilleur ».<br><br>"
        "<b>Le texte sur l'image.</b> La phrase qui explique comment la figure est construite n'est PAS écrite dessus : une figure se télécharge pour être publiée, et cette explication appartient à la légende de l'article, pas à l'image. Ce qui reste sur la figure est ce qu'il faut pour la lire — le titre, la clé des couleurs, et ce qui a été écarté. La phrase se remet dans les réglages de figure, sous « Phrase d'explication sur la figure »."),
}


def aide_figure(cle: str):
    """La fiche d'une figure, dans la langue courante.

    Les fiches expliquent COMMENT LIRE une figure QTAIM : ce sont donc celles dont un lecteur non
    francophone a le plus besoin, et elles étaient restées en français quand les pages Info sont
    passées en anglais. Le français reste où il est, l'anglais vit à côté, et un test vérifie que les
    deux portent les mêmes clés.
    """
    from lilian import i18n
    if i18n.lang() == "en":
        from lilian.ui.aide_figures_en import AIDE_FIGURES_EN
        d = AIDE_FIGURES_EN.get(cle)
        if d:
            return d
        return (cle, "No explanation for this figure.")
    return AIDE_FIGURES.get(cle, ("Figure", "Pas d'explication pour cette figure."))


#: Rôle sous lequel la CLÉ d'une figure est rangée dans son élément de liste. Un rôle à part, et
#: non `Qt.UserRole` qui porte déjà le chemin : les deux sont nécessaires, et les confondre
#: reviendrait à redéduire l'un de l'autre, ce qui est précisément ce qui ne marchait pas.
ROLE_CLE = Qt.UserRole + 11


class AideFigures(QDialog):
    """Comment lire TOUTES les figures, en un seul texte.

    Il y avait une fiche par figure, ouverte par un bouton qui montrait celle de la figure
    choisie — et qui se trompait de figure, le rang de la ligne ne correspondant pas à celui de la
    clé. Une fiche par figure obligeait de toute façon à ouvrir, lire, fermer, changer de figure,
    rouvrir : neuf fois, pour comparer deux cartes que l'on regarde côte à côte. Un seul texte se
    parcourt d'un trait et se garde ouvert à côté des figures.
    """

    def __init__(self, parent=None, cle: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Comment lire ces figures")
        self.resize(720, 620)
        v = QVBoxLayout(self)
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        morceaux = []
        for k in OPTIONS_FIGURES:
            titre, corps = aide_figure(k)
            morceaux.append("<h3 style='margin-bottom:2px'>%s</h3>%s" % (titre, corps))
        lab = QLabel("<hr>".join(morceaux))
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        lab.setAlignment(Qt.AlignTop)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(lab)
        v.addWidget(zone)
        b = QPushButton("Fermer")
        b.clicked.connect(self.accept)
        v.addWidget(b, 0, Qt.AlignRight)
        self._lab = lab
        # On s'ouvre sur la figure regardée quand on en connaît une : le texte entier reste
        # accessible d'un coup de molette, mais on n'a pas à la chercher.
        if cle:
            QTimer.singleShot(0, lambda: self._aller_a(cle))

    def _aller_a(self, cle: str):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        ordre = list(OPTIONS_FIGURES)
        if cle not in ordre:
            return
        zone = self.findChild(QScrollArea)
        if zone is None:
            return
        barre = zone.verticalScrollBar()
        part = ordre.index(cle) / max(1, len(ordre))
        barre.setValue(int(barre.maximum() * part))


class AideFigure(QDialog):
    """Fiche d'explication d'une figure, ouverte par le « ? » posé à côté d'elle."""

    def __init__(self, parent, cle: str):
        super().__init__(parent)
        titre, corps = aide_figure(cle)
        self.setWindowTitle(titre)
        self.resize(620, 480)
        v = QVBoxLayout(self)
        lab = QLabel("<h3>%s</h3>%s" % (titre, corps))
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.RichText)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setWidget(lab)
        v.addWidget(zone)
        b = QPushButton("Fermer")
        b.clicked.connect(self.accept)
        v.addWidget(b, 0, Qt.AlignRight)
        # Le corps de la fiche est déjà dans la bonne langue ; le reste de la fenêtre suit la
        # traduction au moment de l'affichage, comme n'importe quel autre widget.


class ReglagesGraphe(QDialog):
    """Ce que le graphe QTAIM montre. Une case par famille.

    REMPLACÉE PAR `ReglagesFigure`, qui fait la même chose pour les neuf figures depuis leur propre
    table de réglages. Gardée parce qu'elle est simple et qu'un code extérieur peut l'ouvrir ; elle
    n'est plus appelée par la galerie.

    Un graphe d'interface porte vite deux cents points critiques, dont la plupart ne disent rien du
    contact dont on veut parler. Les masquer n'est pas cosmétique : c'est la seule façon de rendre la
    figure lisible, et personne d'autre que le chercheur ne sait ce dont il parle.
    """

    def __init__(self, parent, opts=None):
        super().__init__(parent)
        self.setWindowTitle("Personnaliser le graphe QTAIM")
        from lilian.dock.qtaimmm_figs import GRAPH_OPTIONS, CP_COLORS, options_graphe
        self.setMinimumWidth(460)
        lay = QVBoxLayout(self)
        lay.addWidget(_note("Décoche ce dont tu ne parles pas : c'est ce qui rend un graphe chargé "
                            "lisible. La légende suit et n'annonce que ce qui reste."))
        o = options_graphe(opts)
        self.cases = {}
        for cle, nom, expl, kind in GRAPH_OPTIONS:
            cb = QCheckBox(nom)
            cb.setChecked(bool(o.get(cle, True)))
            cb.setToolTip(expl)
            if kind:
                cb.setStyleSheet("QCheckBox{color:%s;font-weight:600}"
                                 % QColor(*CP_COLORS[kind]).name())
            lay.addWidget(cb)
            lay.addWidget(_note("        " + expl))
            self.cases[cle] = cb
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        lay.addWidget(b)

    def options(self):
        return {k: cb.isChecked() for k, cb in self.cases.items()}


class ReglagesFigure(QDialog):
    """Les réglages de LA figure qu'on regarde, construits depuis sa propre table.

    Avant, le bouton « Personnaliser cette figure… » ouvrait toujours les réglages du graphe QTAIM —
    familles de points critiques, contacts, résidus — qui ne veulent rien dire pour un diagramme NCI
    ou un graphe en bâtons. On croyait régler une figure et l'on en réglait une autre ; et les
    réglages qui comptent vraiment (les bornes d'une carte, l'isovaleur d'une surface, le seuil d'un
    graphe en bâtons) n'existaient pas.

    Le panneau est maintenant bâti depuis `OPTIONS_FIGURES[clé]` : une ligne par réglage, le widget
    choisi d'après son type, et l'explication écrite dessous. Ajouter un réglage à une figure ne
    demande donc rien d'autre que de l'ajouter à la table.
    """

    def __init__(self, parent, cle: str, opts=None):
        super().__init__(parent)
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES, CP_COLORS, options_figure
        titre = aide_figure(cle)[0]
        self.cle = cle
        # Composé sans passer par la traduction, ce titre restait français au-dessus d'un dialogue
        # entièrement anglais — « Personnaliser — Contact energies ».
        self.setWindowTitle(_tr("Personnaliser — %s") % titre)
        self.setMinimumWidth(520)
        spec = OPTIONS_FIGURES.get(cle, [])
        o = options_figure(cle, opts)
        exterieur = QVBoxLayout(self)
        if not spec:
            exterieur.addWidget(_note("Cette figure n'a pas de réglage."))
            b = QDialogButtonBox(QDialogButtonBox.Ok)
            b.accepted.connect(self.accept)
            exterieur.addWidget(b)
            self.widgets = {}
            return
        exterieur.addWidget(_note(_tr("Ces réglages ne concernent que « %s ». Chaque figure a "
                                      "les siens.") % titre))
        # Dans une zone défilante : la surface a sept réglages et le graphe dix, ce qui dépasse la
        # hauteur utile sur un petit écran.
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        dedans = QWidget()
        lay = QVBoxLayout(dedans)
        self.widgets = {}
        for entree in spec:
            cle_o, nom, expl, typ, defaut, mini, maxi, pas = entree
            if typ == "bool":
                wd = QCheckBox(nom)
                wd.setChecked(bool(o.get(cle_o, defaut)))
                # Le graphe colore ses familles de points critiques comme sur la figure : c'est le
                # seul moyen de savoir laquelle on décoche sans aller voir.
                if cle == "graphe":
                    kind = next((k for k, _n, _e, k2 in
                                 __import__("lilian.dock.qtaimmm_figs", fromlist=["x"]).GRAPH_OPTIONS
                                 if k == cle_o for k2 in [k2]), None)
                    coul = CP_COLORS.get(kind) if kind else None
                    if coul:
                        wd.setStyleSheet("QCheckBox{color:%s;font-weight:600}"
                                         % QColor(*coul).name())
                lay.addWidget(wd)
            elif typ == "choix":
                ligne = QHBoxLayout()
                ligne.addWidget(QLabel(nom))
                wd = QComboBox()
                for v in mini:
                    wd.addItem(str(v), v)
                i = wd.findData(o.get(cle_o, defaut))
                wd.setCurrentIndex(max(0, i))
                ligne.addWidget(wd, 1)
                lay.addLayout(ligne)
            else:
                ligne = QHBoxLayout()
                ligne.addWidget(QLabel(nom))
                if typ == "int":
                    wd = QSpinBox()
                    wd.setRange(int(mini), int(maxi))
                    wd.setSingleStep(max(1, int(pas)))
                    wd.setValue(int(o.get(cle_o, defaut)))
                else:
                    wd = QDoubleSpinBox()
                    wd.setRange(float(mini), float(maxi))
                    wd.setSingleStep(float(pas))
                    # Assez de décimales pour que le pas serve : avec deux décimales, un pas de
                    # 0,001 ne changeait rien à l'affichage et la case paraissait bloquée.
                    wd.setDecimals(max(2, min(6, len(("%g" % pas).split(".")[-1])
                                              if "." in ("%g" % pas) else 2)))
                    wd.setValue(float(o.get(cle_o, defaut)))
                ligne.addWidget(wd, 1)
                lay.addLayout(ligne)
            if expl:
                lay.addWidget(_note("        " + expl))
            self.widgets[cle_o] = (wd, typ)
        lay.addStretch()
        zone.setWidget(dedans)
        exterieur.addWidget(zone, 1)
        row = QHBoxLayout()
        b_def = QPushButton("Valeurs par défaut")
        b_def.setToolTip("Remet les réglages d'origine de cette figure.")
        b_def.clicked.connect(self._defauts)
        row.addWidget(b_def)
        row.addStretch()
        exterieur.addLayout(row)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(self.accept)
        b.rejected.connect(self.reject)
        exterieur.addWidget(b)

    def _defauts(self):
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        for cle_o, nom, expl, typ, defaut, mini, maxi, pas in OPTIONS_FIGURES.get(self.cle, []):
            wd, _t = self.widgets[cle_o]
            if typ == "bool":
                wd.setChecked(bool(defaut))
            elif typ == "choix":
                wd.setCurrentIndex(max(0, wd.findData(defaut)))
            elif typ == "int":
                wd.setValue(int(defaut))
            else:
                wd.setValue(float(defaut))

    def options(self) -> dict:
        out = {}
        for cle_o, (wd, typ) in self.widgets.items():
            if typ == "bool":
                out[cle_o] = bool(wd.isChecked())
            elif typ == "choix":
                out[cle_o] = wd.currentData()
            else:
                out[cle_o] = wd.value()
        return out


class Gallery(QWidget):
    """Les figures produites, VUES DANS LE LOGICIEL. Passer par l'explorateur devient facultatif.

    Une campagne écrit des dizaines d'images réparties dans un dossier par pose. Les ouvrir une à une
    dans une autre fenêtre fait perdre le fil de la comparaison, qui est pourtant tout l'objet de la
    manœuvre. Ici, une pose se choisit à gauche, sa figure à droite, et l'image occupe la place
    disponible.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        lay = QHBoxLayout(self)
        gauche = QVBoxLayout()
        gauche.addWidget(QLabel("<b>Poses</b>"))
        self.list_poses = QListWidget()
        self.list_poses.currentRowChanged.connect(self._pose_changee)
        gauche.addWidget(self.list_poses, 3)
        gauche.addWidget(QLabel("<b>Figures</b>"))
        self.list_figs = QListWidget()
        self.list_figs.currentRowChanged.connect(lambda *_a: self._montrer())
        gauche.addWidget(self.list_figs, 2)
        # Le « ? » en tête était un reste d'icône : il se lisait comme une question posée au
        # lecteur, et « À quoi sert cette figure » traduit mot à mot donnait « What this figure is
        # for », qui ne se dit pas. Le bouton dit maintenant ce qu'il fait : lire la figure.
        self.b_aide = QPushButton("Comment lire ces figures")
        self.b_aide.clicked.connect(self._aide)
        gauche.addWidget(self.b_aide)
        self.b_save = QPushButton("Enregistrer cette figure…")
        self.b_save.clicked.connect(self._enregistrer)
        gauche.addWidget(self.b_save)
        self.b_zoom = QPushButton("Recadrer la figure (zoom ×1)")
        self.b_zoom.setToolTip("La molette grossit la figure ; ce bouton revient au cadrage complet.")
        self.b_zoom.clicked.connect(self._zoom_reset)
        gauche.addWidget(self.b_zoom)
        self.b_3d = QPushButton("Vue 3D du graphe QTAIM…")
        self.b_3d.setToolTip(
            "Le même graphe, en trois dimensions, qu'on tourne à la souris.\n"
            "Un graphe projeté superpose des atomes, et le plan calculé automatiquement est le moins\n"
            "mauvais en moyenne — pas forcément celui qui montre le contact dont tu veux parler.\n"
            "Tourne jusqu'à l'angle qui dit quelque chose, puis refais la figure 2D sous cet angle.")
        self.b_3d.clicked.connect(self._vue3d)
        gauche.addWidget(self.b_3d)
        self.b_opts = QPushButton("Personnaliser cette figure…")
        self.b_opts.setToolTip("Les réglages de la figure affichée — ils diffèrent d'une figure à "
                               "l'autre — puis la figure est refaite avec.")
        self.b_opts.clicked.connect(self._personnaliser)
        gauche.addWidget(self.b_opts)
        self.b_files = QPushButton("Files…")
        self.b_files.setToolTip("Tous les fichiers de cette pose, avec ce que chacun contient : "
                                "fonction d'onde, points critiques, grilles, figures, et le résumé "
                                "du calcul. De quoi refaire l'analyse ailleurs.")
        self.b_files.clicked.connect(self._ouvrir_fichiers)
        gauche.addWidget(self.b_files)
        self.b_folder = QPushButton("Ouvrir le dossier de la pose")
        self.b_folder.clicked.connect(self._ouvrir_dossier)
        gauche.addWidget(self.b_folder)
        lay.addLayout(gauche, 2)
        droite = QVBoxLayout()
        self.view = QLabel("Aucune figure pour l'instant.")
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setMinimumSize(420, 320)
        self.view.setStyleSheet("background:#0e1016;border:1px solid #2b3040;border-radius:6px;"
                                "color:#8E97A8;")
        # Dans une zone défilante : une figure grossie doit pouvoir être parcourue, sinon le zoom ne
        # sert qu'à cacher ce qu'on voulait voir.
        # LE GRAPHE EN TROIS DIMENSIONS EST LA VUE PAR DÉFAUT. Une projection superpose des atomes
        # et fige un angle ; la vue qu'on tourne montre la même chose et laisse choisir. Les images
        # restent accessibles dans la liste, et l'on passe de l'une à l'autre d'un clic.
        self.pile = QStackedWidget()
        self.panneau3d = None
        self.zone_img = QScrollArea()
        self.zone_img.setWidget(self.view)
        self.zone_img.setWidgetResizable(True)
        self.zone_img.setAlignment(Qt.AlignCenter)
        self.zone_img.setStyleSheet("border:none;background:#0e1016;")
        # LA MOLETTE DOIT ARRIVER ICI. Posée sur la galerie, elle était mangée par la zone défilante,
        # qui s'en sert pour faire défiler : le zoom ne se déclenchait jamais. Et le recadrage doit
        # être refait quand la zone change de taille, sinon l'image garde celle qu'elle avait au
        # moment où la fenêtre n'était pas encore affichée — d'où une figure minuscule au milieu d'un
        # grand rectangle sombre.
        self.zone_img.viewport().installEventFilter(self)
        self.zone_img.installEventFilter(self)
        self.pile.addWidget(self.zone_img)
        self.hote3d = QWidget()
        self.hote3d.setLayout(QVBoxLayout())
        self.hote3d.layout().setContentsMargins(0, 0, 0, 0)
        self.pile.addWidget(self.hote3d)
        # Troisième page : les cartes qu'on promène. Elle est bâtie à la demande, parce qu'elle lit
        # le fichier Molden de la pose et qu'il n'y a aucune raison de le faire tant qu'on regarde
        # des images.
        self.hote_cartes = QWidget()
        self.hote_cartes.setLayout(QVBoxLayout())
        self.hote_cartes.layout().setContentsMargins(0, 0, 0, 0)
        self.pile.addWidget(self.hote_cartes)
        self.panneau_cartes = None
        droite.addWidget(self.pile, 1)
        self.caption = _note("")
        droite.addWidget(self.caption)
        lay.addLayout(droite, 6)
        self._courant = ""
        self._zoom = 1.0

    def charger_dossier(self, dossier) -> int:
        """Remplit la galerie depuis un dossier de campagne DÉJÀ CALCULÉ, sans rien relancer.

        Une campagne écrit un sous-dossier par pose, avec ses figures en PNG et son travail de
        figures. Tout est donc sur le disque : rouvrir un résultat n'a pas à refaire l'analyse, il
        suffit de relire ce que la campagne a laissé. C'est ce qui permet au double-clic sur un
        résultat de montrer les figures en une seconde plutôt qu'en une heure.
        """
        from lilian.ui.qtaim3d import GROUPE_DE
        d = Path(dossier or "")
        if not d.is_dir():
            return 0
        lignes = []
        for sub in sorted(x for x in d.rglob("*") if x.is_dir()):
            figures = {}
            for png in sorted(sub.glob("*.png")):
                figures[png.stem] = str(png)
            if not figures and not list(sub.glob("figures_job_*.pkl")):
                continue
            # Le nom de la molécule et le numéro de pose se lisent sur le chemin : c'est la campagne
            # qui les a écrits ainsi, et c'est la seule source quand le tableau n'est plus en mémoire.
            rel = sub.relative_to(d)
            parties = list(rel.parts)
            lignes.append({"molecule": parties[0] if parties else sub.name,
                           "pose": parties[-1] if len(parties) > 1 else "1",
                           "folder": str(sub), "figures": figures})
        self.charger(lignes)
        return len(lignes)

    def charger(self, rows, failed=()):
        """Remplit la galerie depuis les lignes du tableau final."""
        self.rows = [r for r in (rows or []) if r.get("figures") or r.get("folder")]
        self.list_poses.clear()
        for r in self.rows:
            self.list_poses.addItem("%s — %s" % (r.get("molecule", "?"), r.get("pose", "?")))
        self.manques = list(failed or [])
        if self.rows:
            self.list_poses.setCurrentRow(0)
        else:
            self.view.setText("Aucune figure pour l'instant.")

    def _pose_changee(self, i):
        self.list_figs.clear()
        if not (0 <= i < len(self.rows)):
            return
        figs = self.rows[i].get("figures") or {}
        noms = dict((k, lab) for k, lab, _n in FIGURES)
        # EN PREMIER, et sélectionné d'office : la vue en trois dimensions. Elle montre ce que montre
        # le graphe projeté, sans en figer l'angle ni superposer les atomes.
        from lilian.ui.qtaim3d import charger_job
        d = self.rows[i].get("folder")
        if d and charger_job(d) is not None:
            self.list_figs.addItem("Graphe QTAIM en 3D (interactif)")
            self.list_figs.item(0).setData(Qt.UserRole, "::3d::")
            self.list_figs.addItem("Cartes QTAIM pilotables (interactif)")
            self.list_figs.item(1).setData(Qt.UserRole, "::cartes::")
        for key, path in figs.items():
            if path and Path(path).exists():
                self.list_figs.addItem(noms.get(key, key))
                it = self.list_figs.item(self.list_figs.count() - 1)
                it.setData(Qt.UserRole, path)
                # LA CLÉ EST RANGÉE DANS L'ÉLÉMENT, et non déduite de son rang.
                #
                # `_cle_courante` reconstruisait la liste des clés et prenait la n-ième, n étant la
                # ligne choisie. Or la liste commence par deux entrées interactives — le graphe 3D
                # et les cartes pilotables — quand le travail de figures existe : le rang était donc
                # décalé de deux. Cliquer sur « Carte de densité » donnait la fiche de la TROISIÈME
                # figure, et « personnaliser » ouvrait les réglages d'une autre. Le décalage
                # dépendait de la présence du travail de figures, ce qui le rendait intermittent.
                it.setData(ROLE_CLE, key)
        if self.list_figs.count():
            self.list_figs.setCurrentRow(0)
        else:
            raison = "; ".join(_tr("%s : %s") % (n, e) for n, e in self.manques[:3])
            self.view.setText(_tr("Aucune figure pour cette pose.") + ("\n" + raison if raison else ""))

    def _montrer(self):
        it = self.list_figs.currentItem()
        if it is None:
            return
        nouveau = it.data(Qt.UserRole) or ""
        if nouveau == "::3d::":
            self._montrer_3d()
            return
        if nouveau == "::cartes::":
            self._montrer_cartes()
            return
        self.pile.setCurrentWidget(self.zone_img)
        if nouveau != self._courant:
            self._zoom = 1.0                 # on change de figure : on repart cadré
        self._courant = nouveau
        pm = QPixmap(self._courant)
        if pm.isNull():
            self.view.setText(_tr("Image illisible : %s") % self._courant)
            return
        # ZOOM. Une figure rendue à 600 points par pouce fait plusieurs milliers de pixels de côté ;
        # réduite à la taille du panneau, elle devient un timbre-poste où l'on ne lit plus les
        # étiquettes. On garde le cadrage automatique comme point de départ, et la molette grossit
        # à partir de là — sans jamais dépasser la résolution réelle de l'image, au-delà de quoi on
        # n'agrandirait que des pixels.
        vp = self.zone_img.viewport()
        base = pm.scaled(max(16, vp.width() - 8), max(16, vp.height() - 8),
                         Qt.KeepAspectRatio, Qt.SmoothTransformation)
        z = float(getattr(self, "_zoom", 1.0))
        if abs(z - 1.0) < 1e-3:
            self.zone_img.setWidgetResizable(True)
            self.view.setPixmap(base)
        else:
            w = min(int(base.width() * z), pm.width())
            self.zone_img.setWidgetResizable(False)
            self.view.setPixmap(pm.scaledToWidth(max(16, w), Qt.SmoothTransformation))
            self.view.resize(self.view.pixmap().size())
        self.caption.setText("%s%s" % (self._courant,
                                       "" if abs(z - 1.0) < 1e-3 else "   —   zoom ×%.1f" % z))

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj in (self.zone_img, self.zone_img.viewport()):
            if ev.type() == QEvent.Wheel:
                self.wheelEvent(ev)
                return True
            if ev.type() == QEvent.Resize and self._courant:
                self._montrer()
        return super().eventFilter(obj, ev)

    def showEvent(self, ev):
        super().showEvent(ev)
        if self._courant:
            self._montrer()

    def wheelEvent(self, ev):
        """Molette : zoom sur la figure. Ctrl n'est pas exigé — dans un panneau qui ne montre qu'une
        image, la molette ne peut raisonnablement servir à rien d'autre."""
        from lilian.ui.zoom import delta_zoom, brut
        if not brut(ev):
            return super().wheelEvent(ev)
        d = delta_zoom(ev)
        self._zoom = max(1.0, min(8.0, float(getattr(self, "_zoom", 1.0)) * (1.15 if d > 0 else 1 / 1.15)))
        self._montrer()
        ev.accept()

    def _zoom_reset(self):
        self._zoom = 1.0
        self._montrer()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        if self._courant:
            self._montrer()

    def _cle_courante(self) -> str:
        """La clé de la figure CHOISIE, lue sur l'élément lui-même."""
        it = self.list_figs.currentItem()
        return str(it.data(ROLE_CLE) or "") if it is not None else ""

    def _dossier_courant(self):
        i = self.list_poses.currentRow()
        if not (0 <= i < len(self.rows)):
            return None
        d = self.rows[i].get("folder")
        if d and Path(d).exists():
            return Path(d)
        # Repli : le dossier de la figure affichée. Une campagne rouverte n'a pas toujours gardé
        # le chemin d'origine, mais les images, elles, sont bien là.
        if self._courant:
            return Path(self._courant).parent
        return None

    def _montrer_3d(self):
        """Pose le panneau 3D de la pose courante dans la zone d'affichage."""
        d = self._dossier_courant()
        from lilian.ui.qtaim3d import Graphe3D, charger_job
        if d is None or charger_job(d) is None:
            self.pile.setCurrentWidget(self.zone_img)
            self.view.setText("Cette pose n'a pas de travail de figures : relance-la pour disposer "
                              "du graphe en trois dimensions.")
            return
        if self.panneau3d is not None and getattr(self.panneau3d, "dossier", None) == d:
            self.pile.setCurrentWidget(self.hote3d)
            return
        if self.panneau3d is not None:
            self.panneau3d.setParent(None)
            self.panneau3d.deleteLater()
        self.panneau3d = Graphe3D(self.hote3d, d)
        self.hote3d.layout().addWidget(self.panneau3d)
        self.pile.setCurrentWidget(self.hote3d)
        self.caption.setText(_tr("graphe QTAIM en trois dimensions — %s") % d)

    def _montrer_cartes(self):
        """Pose le panneau de cartes de la pose courante, en le bâtissant la première fois."""
        d = self._dossier_courant()
        from lilian.ui.qtaim3d import charger_job
        job = charger_job(d) if d is not None else None
        if job is None or not job.get("molden"):
            self.pile.setCurrentWidget(self.zone_img)
            self.view.setText("Cette pose n'a pas gardé sa fonction d'onde : les cartes pilotables "
                              "demandent le fichier Molden, que porte le travail de figures. "
                              "Relance la pose pour en disposer.")
            return
        if self.panneau_cartes is not None and getattr(self.panneau_cartes, "dossier", None) == d:
            self.pile.setCurrentWidget(self.hote_cartes)
            return
        if self.panneau_cartes is not None:
            self.panneau_cartes.setParent(None)
            self.panneau_cartes.deleteLater()
            self.panneau_cartes = None
        from lilian.qm.orbitals import parse_molden
        from lilian.ui.cartes import PageCartes
        try:
            md = parse_molden(job["molden"])
        except Exception as e:
            self.pile.setCurrentWidget(self.zone_img)
            self.view.setText(_tr("Fonction d'onde illisible : %s") % tr_erreur(e))
            return
        self.panneau_cartes = PageCartes(self.hote_cartes)
        self.panneau_cartes.cp_designe.connect(self._cp_designe_depuis_carte)
        self.hote_cartes.layout().addWidget(self.panneau_cartes)
        self.panneau_cartes.poser(md, job["cluster"], job.get("cps") or [],
                                  job.get("iface") or [], d)
        self.pile.setCurrentWidget(self.hote_cartes)
        self.caption.setText("cartes QTAIM pilotables — %s" % d)

    def _cp_designe_depuis_carte(self, k: int):
        """Un point critique désigné sur la carte l'est aussi dans la vue 3D, si elle est bâtie."""
        if self.panneau3d is not None:
            try:
                self.panneau3d.designer_cp(int(k))
            except Exception:
                pass

    def _vue3d(self):
        d = self._dossier_courant()
        if d is None:
            QMessageBox.information(self, "Vue 3D", "Aucune pose sélectionnée.")
            return
        from lilian.ui.qtaim3d import Graphe3D, charger_job
        if charger_job(d) is None:
            QMessageBox.information(
                self, "Vue 3D",
                _tr("Le dossier de cette pose ne contient pas le travail de figures (figures_job_*.pkl), "
                "qui porte la région QM et ses points critiques. Une pose calculée avant cette version "
                "ne l'a pas ; relance la pose pour en disposer."))
            return
        Graphe3D(self, d).exec()
        self._montrer()                      # la figure a pu être refaite sous un autre angle

    def _ouvrir_fichiers(self):
        """Les fichiers de la pose affichée, dans la fenêtre Files commune.

        La campagne QTAIM/MM produit, par pose, la fonction d'onde de la région QM, la liste des
        points critiques, les grilles et les figures. Rien ne permettait de les récupérer autrement
        qu'en ouvrant le dossier dans l'explorateur et en devinant à quoi sert chaque fichier.
        """
        from lilian.ui.fichiers import ouvrir_fenetre
        d = self._dossier_courant()
        if d is None:
            QMessageBox.information(self, "Files", "Aucune pose sélectionnée.")
            return
        i = self.list_poses.currentRow()
        ligne = self.rows[i] if 0 <= i < len(self.rows) else {}
        ouvrir_fenetre(self, d,
                       {"title": "%s — %s" % (ligne.get("molecule", "?"), ligne.get("pose", "?")),
                        "kind": "qtaimmm", "params": ligne,
                        "code": ligne.get("code", "")},
                       dict(ligne, dir=str(d)),
                       titre="Files — %s" % ligne.get("molecule", "pose"))

    def _personnaliser(self):
        """Ouvre les réglages de LA figure affichée, et la refait avec.

        Le bouton ouvrait toujours les réglages du graphe QTAIM, quelle que soit la figure sous les
        yeux. On croyait régler le diagramme NCI et l'on décochait des familles de points critiques
        qui n'y figurent pas.
        """
        d = self._dossier_courant()
        if d is None:
            return
        cle = self._cle_courante()
        if not cle:
            QMessageBox.information(self, "Figure", "Aucune figure sélectionnée.")
            return
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
        if cle not in OPTIONS_FIGURES:
            QMessageBox.information(self, "Figure",
                                    _tr("« %s » n'a pas de réglage.") % cle)
            return
        from lilian.ui.qtaim3d import charger_job, refaire_figure, reglages_enregistres
        if charger_job(d) is None:
            QMessageBox.information(self, "Figure", _tr("Le travail de figures de cette pose est absent. "
                                                    "Une pose calculée avant cette version ne le "
                                                    "porte pas ; relance-la pour en disposer."))
            return
        # On rouvre sur les réglages de la DERNIÈRE fois, pas sur les valeurs d'origine : sinon on
        # défait son propre travail sans s'en apercevoir.
        dlg = ReglagesFigure(self, cle, reglages_enregistres(d, cle))
        if not dlg.exec():
            return
        opts = dlg.options()
        anc = self.b_opts.text()
        self.b_opts.setEnabled(False)
        self.b_opts.setText("Figure en cours…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            refaire_figure(d, cle, opts=opts)
        except Exception as e:
            QMessageBox.warning(self, "Figure", _tr("La figure n'a pas pu être refaite :\n%s") % tr_erreur(e))
            return
        finally:
            QApplication.restoreOverrideCursor()
            self.b_opts.setEnabled(True)
            self.b_opts.setText(anc)
        # CE QU'ON VIENT DE RÉGLER DOIT ENTRER DANS LE CODE. Les réglages sont déposés dans le
        # travail de la pose par `refaire_figure`, mais le code de reproductibilité de la campagne
        # est bâti depuis la fenêtre : sans ce report, régler une figure puis copier le code donnait
        # un code qui décrivait les figures d'ORIGINE, donc pas celles qu'on regarde.
        fen = self.window()
        if hasattr(fen, "_fig_opts"):
            courant = dict(getattr(fen, "_fig_opts", None) or {})
            courant[cle] = dict(opts)
            fen._fig_opts = courant
        self._montrer()

    def _aide(self):
        """Ouvre le texte de TOUTES les figures, positionné sur celle qu'on regarde."""
        AideFigures(self, self._cle_courante()).exec()

    def _enregistrer(self):
        if not self._courant:
            return
        src = Path(self._courant)
        dest, _f = QFileDialog.getSaveFileName(self, _tr("Enregistrer la figure"), src.name,
                                               "Image PNG (*.png)")
        if dest:
            QPixmap(str(src)).save(dest)

    def _ouvrir_dossier(self):
        i = self.list_poses.currentRow()
        if 0 <= i < len(self.rows):
            d = self.rows[i].get("folder") or ""
            if d:
                QDesktopServices.openUrl(QUrl.fromLocalFile(d))


class RunOverlay(QWidget):
    """Écran de chargement : avancement, étape en cours, temps restant, arrêt.

    Le temps restant est estimé sur le rythme réellement observé, et il est présenté comme une estimation
    — une campagne dont les poses vont de dix secondes à dix minutes ne peut pas annoncer mieux, et une
    minuterie fausse qui se fige est pire qu'une fourchette honnête.
    """

    stopped = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAutoFillBackground(True)
        self.setStyleSheet("QWidget{background:rgba(18,20,26,238);}")
        v = QVBoxLayout(self)
        v.addStretch(1)
        self.title = QLabel("Campagne QtaiM/MM")
        self.title.setAlignment(Qt.AlignCenter)
        self.title.setStyleSheet("color:#F2F4F8;font-size:22px;font-weight:600;background:transparent;")
        self.step = QLabel("")
        self.step.setAlignment(Qt.AlignCenter)
        self.step.setWordWrap(True)
        self.step.setStyleSheet("color:#AEB6C6;font-size:14px;background:transparent;")
        # Cadran plutôt que barre : une barre traverse la fenêtre pour une seule information, et son
        # extrémité est loin du texte qui dit ce qui se passe.
        from lilian.ui.pie_progress import PieProgress
        self.bar = PieProgress(diametre=132)
        self.eta = QLabel("")
        self.eta.setAlignment(Qt.AlignCenter)
        self.eta.setStyleSheet("color:#8E97A8;font-size:13px;background:transparent;")
        # ---- JOURNAL.
        #
        # Sans lui, une panne du moteur de docking ne laisse aucune trace : la campagne se termine en une
        # seconde et le seul message visible accuse l'élagage. Ce qui se passe doit être lisible pendant
        # que ça se passe.
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(170)
        self.log.setStyleSheet("background:#11131a;color:#c9cfdd;border:1px solid #333a4a;"
                               "border-radius:5px;font-family:Consolas,monospace;font-size:11px;")
        self.b_stop = QPushButton("■ Arrêter")
        self.b_stop.setObjectName("stop")
        self.b_stop.setMinimumHeight(32)
        self.b_stop.setMaximumWidth(200)
        self.b_stop.clicked.connect(self._ask_stop)
        for wgt in (self.title, self.step):
            v.addWidget(wgt)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.bar)
        row.addStretch(1)
        v.addLayout(row)
        v.addWidget(self.eta)
        rowlog = QHBoxLayout()
        rowlog.addStretch(1)
        rowlog.addWidget(self.log, 6)
        rowlog.addStretch(1)
        v.addLayout(rowlog)
        row2 = QHBoxLayout()
        row2.addStretch(1)
        row2.addWidget(self.b_stop)
        row2.addStretch(1)
        v.addSpacing(10)
        v.addLayout(row2)
        v.addStretch(1)

    def _ask_stop(self):
        self.b_stop.setEnabled(False)
        self.b_stop.setText("arrêt demandé…")
        self.stopped.emit()

    def append(self, line: str):
        J.ajouter(self.log, _tr_journal(line))
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def paintEvent(self, ev):
        """Peint le fond à la main.

        Une feuille de style ne peint PAS le fond d'une classe dérivée de QWidget : Qt ne le fait que
        pour les widgets qu'il connaît, ou si l'on repasse par le style dans `paintEvent`. Le voile
        restait donc transparent et le texte se lisait par-dessus le ruban de la protéine, l'un sur
        l'autre. On peint directement, sans dépendre de la feuille de style.
        """
        from PySide6.QtGui import QColor, QPainter
        q = QPainter(self)
        q.fillRect(self.rect(), QColor(18, 20, 26, 244))
        q.end()
        super().paintEvent(ev)

    def set_progress(self, frac: float, text: str, eta: float):
        self.bar.setValue(max(0.0, min(1.0, frac)) * 100.0)
        self.step.setText(text)
        self.eta.setText("%.1f %% · %s" % (frac * 100.0, _eta_text(eta)))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)


def _eta_text(seconds: float) -> str:
    """Temps restant en mots. Au-delà d'une heure on arrondit : annoncer « 2 h 14 min 09 s » afficherait
    une précision que l'estimation n'a pas."""
    if not seconds or seconds <= 0 or seconds != seconds:
        return _tr("estimation du temps restant en cours")
    if seconds < 90:
        return _tr("environ %d s restantes") % int(seconds)
    if seconds < 5400:
        return _tr("environ %d min restantes") % int(round(seconds / 60.0))
    return _tr("environ %d h %02d min restantes") % (int(seconds // 3600),
                                                     int((seconds % 3600) // 60))
