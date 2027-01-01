"""Fenêtre de dynamique moléculaire : une frise d'étapes, et les réglages de celle qu'on a choisie.

L'organisation suit ce qu'on fait réellement. En haut les entrées — la structure, où écrire. Au milieu
la frise : une étape par cercle, de la préparation à l'analyse, coloriée selon son état. En dessous les
réglages de la SEULE étape sélectionnée, pour ne pas chercher un champ parmi quatre-vingts. Puis
l'avancement, et le journal du moteur.

Pourquoi des étapes séparées plutôt qu'un seul bouton : une dynamique rate presque toujours à la
préparation — un ligand mal reconstruit, une boîte trop petite, un résidu manquant — et cela ne se voit
qu'à la fin si tout s'enchaîne. En menant les étapes une à une, on regarde entre chacune, et une erreur
coûte dix minutes au lieu d'une nuit.
"""
import tempfile
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog,
                               QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QSplitter,
                               QVBoxLayout, QWidget)

from lilian.md import run as mdrun
from lilian.ui.md_steps import DONE, RUNNING, STALE, TODO, StepBar

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr_journal(s) -> str:
    """Traduit une LIGNE DE JOURNAL avant de l'afficher (voir `dock_panel._tr_journal`).

    `md/worker_src.py` tourne dans un sous-processus : il n'a pas accès au module de traduction et
    écrit donc en français, de la préparation jusqu'au rapport final. Le docking, le criblage et le
    quantique traduisent déjà leurs lignes à l'arrivée ; la dynamique était la seule à les afficher
    telles quelles. Le faire ici traduit du même coup les journaux relus d'anciens calculs.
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



def _note(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setWordWrap(True)
    lab.setTextFormat(Qt.RichText)
    lab.setStyleSheet("color:#5c6170;font-size:11px;")
    return lab


class MdWindow(QDialog):
    """Conduite d'une dynamique, étape par étape."""

    def __init__(self, parent, runner: Callable, get_mol: Callable = None, task: str = "md"):
        super().__init__(parent)
        # LES ÉTAPES DÉPENDENT DE LA TÂCHE.
        #
        # La fenêtre montrait les étapes de la dynamique classique quelle que soit la tâche, et
        # `collect` imposait « task = md » en dur : demander un SMD puis ouvrir la conduite pas à pas
        # donnait la même fenêtre que pour une MD, et lançait une MD. Le tirage n'était pas caché
        # quelque part, il n'existait pas sur ce chemin.
        self.task = str(task or "md")
        # UNE SEULE FRISE POUR LES QUATRE TÂCHES.
        #
        # Les quatre premières étapes — préparation, minimisation, chauffage, équilibrage — sont
        # littéralement les mêmes : le moteur les exécute de la même façon, dans le même dossier,
        # et écrit le même rapport. Seule la cinquième diverge. Ouvrir quatre fenêtres distinctes
        # obligeait donc à refaire un équilibrage entier pour essayer une autre suite, alors que
        # l'équilibrage déjà fait attendait dans le dossier.
        #
        # La frise les porte donc toutes, et seule la branche choisie est visible.
        self.branche = mdrun.branche_de(self.task)
        self.stages = mdrun.etapes_unifiees()
        titres = {"md": "Dynamique moléculaire — OpenMM",
                  "smd": "SMD, tirage à vitesse constante — OpenMM",
                  "us": "Umbrella sampling — OpenMM",
                  "pmf": "PMF par WHAM — OpenMM",
                  "minimize": "Minimisation — OpenMM"}
        self.setWindowTitle(_tr(titres.get(self.task, titres["md"])))
        # LA FENÊTRE TIENT DANS LA ZONE UTILISABLE, pas dans l'écran entier.
        #
        # 1500 × 950 déborde sous la barre des tâches sur un écran courant : le bas de la fenêtre —
        # c'est-à-dire les DERNIÈRES lignes du journal, les seules qu'on regarde pendant qu'un
        # calcul tourne — passait derrière elle. On prend donc la zone que le système déclare
        # disponible, et on lui laisse une marge.
        from PySide6.QtGui import QGuiApplication
        ecran = QGuiApplication.primaryScreen()
        dispo = ecran.availableGeometry() if ecran is not None else None
        if dispo is not None and dispo.height() > 200:
            self.resize(min(1500, dispo.width() - 40), min(950, dispo.height() - 40))
        else:
            self.resize(1500, 950)
        # Une dynamique se suit longtemps : la fenêtre doit pouvoir être agrandie et mise de côté comme
        # n'importe quelle autre, pas rester une boîte figée au milieu de l'écran.
        self.setWindowFlags(self.windowFlags() | Qt.WindowMaximizeButtonHint
                            | Qt.WindowMinimizeButtonHint | Qt.WindowCloseButtonHint)
        self.runner = runner
        self.get_mol = get_mol
        self.current: Optional[str] = None
        self.done_stages: List[str] = []
        self.reported: set = set()
        # Réglages sous lesquels chaque étape a été menée : une étape reste faite, mais devient PÉRIMÉE
        # si l'on change ensuite un réglage dont elle dépend, ou si une étape amont est relancée.
        self.stage_params: dict = {}
        self.detected_ligand: Optional[Dict] = None
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._build()
        # La frise porte les étapes des quatre suites ; on masque celles qui ne sont pas du chemin
        # choisi. À faire APRÈS la construction, puisque les ronds n'existent pas avant.
        for _cle, _l, _d in self.stages:
            self.bar.set_visible(_cle, self._etape_visible(_cle))
        # Une dynamique se suit longtemps et sa frise tient mal dans une petite fenêtre : on l'ouvre en
        # grand d'emblée plutôt que d'obliger à l'agrandir chaque fois.
        self.showMaximized()

    # ------------------------------------------------------------------ construction
    def _build(self):
        v = QVBoxLayout(self)

        # ---- Entrées
        box = QGroupBox("Entrées")
        g = QVBoxLayout(box)
        self.pdb = QLineEdit()
        self.pdb.setPlaceholderText("complexe protéine + ligand au format .pdb, ou code PDB à 4 caractères")
        self.pdb.textChanged.connect(lambda *_a: self._pdb_changed())
        g.addLayout(_row("Complexe PDB (protéine + ligand) :", self.pdb,
                         ("Parcourir…", self._browse_pdb), ("Télécharger", self._fetch_pdb)))
        self.out = QLineEdit()
        self.out.setPlaceholderText("dossier où seront écrits trajectoire, graphiques et rapport")
        g.addLayout(_row("Dossier de résultats :", self.out, ("Parcourir…", self._browse_out)))

        # ---- Détection du ligand inclus dans le PDB.
        #
        # C'est ainsi qu'on enchaîne après un docking : la pose est déjà dans le complexe, et aller
        # rechercher un .sdf séparé n'ajoute rien qu'une occasion de se tromper de fichier. Le bouton
        # « voir en 2D » est là pour vérifier que c'est bien la bonne molécule avant d'y passer la nuit.
        self.chk_detect = QCheckBox("Détecter le ligand inclus dans le PDB")
        self.chk_detect.setChecked(True)
        self.chk_detect.toggled.connect(lambda *_a: self._pdb_changed())
        self.b_see_lig = QPushButton("Voir le ligand détecté en 2D")
        self.b_see_lig.setMaximumWidth(240)
        self.b_see_lig.setEnabled(False)
        self.b_see_lig.clicked.connect(self._show_ligand)
        rl = QHBoxLayout()
        rl.addWidget(self.chk_detect)
        rl.addWidget(self.b_see_lig)
        rl.addStretch(1)
        g.addLayout(rl)
        self.lig = QLineEdit()
        self.lig.setPlaceholderText("ligand séparé (.sdf/.mol2) — seulement si le PDB n'en contient pas")
        g.addLayout(_row("Ligand séparé (facultatif) :", self.lig, ("Parcourir…", self._browse_lig)))

        rs = QHBoxLayout()
        self.summary = QLabel("Choisis un fichier PDB de complexe protéine-ligand.")
        self.summary.setWordWrap(True)
        self.b_test = QPushButton(_tr("Tester l'environnement"))
        self.b_test.clicked.connect(self._test_env)
        rs.addWidget(self.summary, 1)
        rs.addWidget(self.b_test)
        g.addLayout(rs)
        v.addWidget(box)

        # ---- Frise des étapes
        steps_box = QGroupBox("Étapes (clique sur une étape pour régler ses paramètres)")
        sv = QVBoxLayout(steps_box)
        items = [("general", "⚙", "Réglages généraux")]
        items += [(k, str(i + 1), l) for i, (k, l, _d) in enumerate(self.stages)]
        self.bar = StepBar(items)
        self.bar.selected.connect(self._select)
        self.bar.launch.connect(self.launch)
        self.buttons = {k: c.button for k, c in self.bar.circles.items() if k != "general"}
        self.bar.circles["general"].button.setVisible(False)
        sv.addWidget(self.bar)
        v.addWidget(steps_box)

        # ---- Réglages de l'étape choisie
        self.panel = QGroupBox("Paramètres de l'étape sélectionnée")
        pv = QVBoxLayout(self.panel)
        self.panel_title = QLabel("")
        self.panel_title.setStyleSheet("font-size:16px;font-weight:600;")
        self.panel_desc = QLabel("")
        self.panel_desc.setWordWrap(True)
        self.panel_desc.setStyleSheet("color:#5c6170;")
        pv.addWidget(self.panel_title)
        pv.addWidget(self.panel_desc)
        self.pages: Dict[str, QWidget] = {}
        for key in [k for k, _n, _l in items]:
            page = self._make_page(key)
            page.setVisible(False)
            self.pages[key] = page
            pv.addWidget(page)
        self.hint = _note("")
        pv.addWidget(self.hint)
        pv.addStretch(1)

        # ---- RÉGLAGES ET JOURNAL SÉPARÉS PAR UNE POIGNÉE.
        #
        # La console était coincée à 110 pixels pendant que les réglages prenaient tout le reste : sur
        # un grand écran, on voyait trois lignes de journal. Or c'est là que le moteur écrit l'heure de
        # chaque sauvegarde — ce qui dit quand on peut quitter — et le détail d'un échec. Une poignée
        # laisse ce partage à celui qui regarde, au lieu de le figer dans le code.
        bas = QWidget()
        v_bas = QVBoxLayout(bas)
        v_bas.setContentsMargins(0, 0, 0, 0)
        split = QSplitter(Qt.Vertical)
        split.addWidget(self.panel)
        split.addWidget(bas)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setChildrenCollapsible(False)
        self.panel.setMinimumHeight(260)
        bas.setMinimumHeight(210)
        self._split = split
        self._split_fait = False
        v.addWidget(split, 1)
        v = v_bas              # ce qui suit descend dans la partie basse

        # ---- Avancement, PUIS journal : la barre doit être au-dessus de la console, là où on regarde.
        self.state = QLabel("Prêt.")
        self.state.setStyleSheet("font-weight:600;")
        v.addWidget(self.state)
        rb = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(True)
        self.progress.setStyleSheet(
            "QProgressBar{border:1px solid #9aa2b4;border-radius:4px;height:18px;text-align:center;}"
            "QProgressBar::chunk{background:#2EA456;border-radius:3px;}")
        self.eta = QLabel("")
        self.eta.setStyleSheet("color:#5c6170;")
        self.b_stop = QPushButton("■ Arrêter")
        self.b_stop.setObjectName("stop")
        self.b_stop.setEnabled(False)
        self.b_stop.setMaximumWidth(130)
        self.b_stop.clicked.connect(self._stop)
        # LE RAPPORT DOIT POUVOIR SE ROUVRIR.
        #
        # La page HTML s'ouvrait toute seule à la fin de l'analyse, puis plus jamais : fermée par
        # mégarde, ou simplement laissée derrière en quittant le logiciel, elle devenait
        # introuvable — alors que le fichier n'a pas bougé du dossier de travail. Un résultat
        # qu'on ne peut consulter qu'une fois n'est pas un résultat consultable.
        self.b_rapport = QPushButton(_tr("Rapport final"))
        self.b_rapport.setToolTip(_tr("Rouvre la page du rapport : courbes survolables, résumé "
                                      "chiffré, réglages employés et méthode."))
        self.b_rapport.setMaximumWidth(150)
        self.b_rapport.clicked.connect(self._ouvrir_le_rapport)
        rb.addWidget(self.progress, 4)
        rb.addWidget(self.eta, 2)
        rb.addWidget(self.b_rapport)
        rb.addWidget(self.b_stop)
        v.addLayout(rb)

        jb = QGroupBox("Journal du moteur")
        jv = QVBoxLayout(jb)
        barre = QHBoxLayout()
        barre.setContentsMargins(0, 0, 0, 2)
        barre.addWidget(QLabel("<b>Journal du moteur</b>"))
        barre.addStretch(1)
        self.b_copier = QPushButton("Copier le journal")
        self.b_copier.setToolTip("Copie tout le journal, pour le coller dans un rapport ou un message.")
        self.b_copier.clicked.connect(self._copier_journal)
        barre.addWidget(self.b_copier)
        self.b_grand = QPushButton("Agrandir")
        self.b_grand.setToolTip("Ouvre le journal dans une grande fenêtre, où il se lit et se "
                                "sélectionne confortablement.")
        self.b_grand.clicked.connect(self._agrandir_journal)
        barre.addWidget(self.b_grand)
        self.b_enreg = QPushButton("Enregistrer…")
        self.b_enreg.clicked.connect(self._enregistrer_journal)
        barre.addWidget(self.b_enreg)
        jv.addLayout(barre)
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setMinimumHeight(150)
        self.console.setStyleSheet("background:#11131a;color:#c9cfdd;border:none;"
                                   "font-family:Consolas,monospace;font-size:11px;")
        jv.addWidget(self.console)
        jv.setContentsMargins(6, 6, 6, 6)
        v.addWidget(jb, 1)

        self._select("general")
        self._refresh_buttons()

    # ------------------------------------------------------------------ pages de réglages
    def _make_page(self, key: str) -> QWidget:
        w = QWidget()
        f = QGridLayout(w)
        f.setHorizontalSpacing(18)
        f.setVerticalSpacing(7)
        if key == mdrun.CLE_BIFURCATION:
            # La page de l'embranchement pose sa PROPRE disposition : une grille à hauteur de
            # rangée fixe écrase des paragraphes de deux ou trois lignes.
            return self._page_de_bifurcation()
        if key == "general":
            self.temp = _dsp(1.0, 1000.0, 300.0, " K")
            self.dt = _dsp(0.1, 10.0, 2.0, " fs")
            self.friction = _dsp(0.01, 50.0, 1.0, " /ps")
            self.seed = QSpinBox()
            self.seed.setRange(0, 2_000_000_000)
            self.seed.setValue(2026)
            self.restraint = _dsp(0.0, 100000.0, 1000.0, " kJ/mol/nm²")
            self.hmr = QCheckBox("HMR (masse des H = 3 u) — pris en compte à la Préparation")
            self.doux = QCheckBox("Démarrage progressif (chauffage par paliers, soluté retenu)")
            self.doux.setChecked(True)
            self.doux.setToolTip(
                "Une structure qui sort de minimisation est immobile. Lui donner d'un coup les vitesses\n"
                "de 300 K suffit souvent à faire diverger la production : une chaîne un peu tendue, un\n"
                "angle du ligand mal paramétré, et un atome part à l'autre bout de la boîte.\n\n"
                "Avec cette option, la température monte en six paliers pendant que les atomes lourds du\n"
                "soluté sont tenus par un ressort qu'on desserre à chaque palier : le solvant s'organise\n"
                "autour, et plus rien n'est tendu quand on relâche. Coûte une douzaine de picosecondes."),
            self.platform = QComboBox()
            self.platform.addItems(["auto", "CUDA", "OpenCL", "CPU"])
            self.threads = QSpinBox()
            self.threads.setRange(0, 256)
            # AVERTISSEMENT AVANT, pas après. Un pas de 4 fs sans alourdissement des hydrogènes ne
            # diverge pas « parfois » : il diverge. Autant le dire au moment où on le règle, plutôt
            # que de l'expliquer une demi-heure plus tard dans un diagnostic.
            self.avert_dt = QLabel("")
            self.avert_dt.setWordWrap(True)
            self.avert_dt.setStyleSheet("color:#B3261E;font-weight:600;")
            self.avert_dt.setVisible(False)
            _grid(f, [("Température", self.temp, "Pas de temps", self.dt),
                      ("Friction Langevin", self.friction, "Graine aléatoire", self.seed),
                      ("Contraintes de position", self.restraint, None, None),
                      (None, self.avert_dt, None, None),
                      (None, self.hmr, None, None),
                      (None, self.doux, None, None),
                      ("Plateforme de calcul", self.platform, "Cœurs CPU (0 = auto)", self.threads)])
            for wdg in (self.temp, self.dt, self.friction, self.restraint, self.platform, self.threads):
                _on_change(wdg, self._settings_changed)
            self.hmr.toggled.connect(lambda *_a: self._settings_changed())
            self.doux.toggled.connect(lambda *_a: self._settings_changed())
            self.hmr.toggled.connect(lambda *_a: self._verifier_pas())
            self.dt.valueChanged.connect(lambda *_a: self._verifier_pas())
        elif key == "prep":
            self.lig_choice = QComboBox()
            self.lig_choice.addItem("Automatique", "")
            self.lig_smiles = QLineEdit()
            self.charge = QSpinBox()
            self.charge.setRange(-10, 10)
            self.ff = _combo(mdrun.PROTEIN_FF, "amber14-all.xml")
            self.ligff = _combo(getattr(mdrun, "LIGAND_FF", ["openff-2.2.0"]), "openff-2.2.0")
            self.water = _combo(mdrun.WATER_MODELS, "tip3p")
            self.ph = _dsp(0.0, 14.0, 7.4, "")
            self.shape = _combo(["dodecahedron", "octahedron", "cube"], "dodecahedron")
            self.pad = _dsp(0.4, 5.0, 1.2, " nm")
            self.salt = _dsp(0.0, 2.0, 0.15, " mol/L")
            self.cutoff = _dsp(0.6, 2.0, 1.0, " nm")
            self.add_h = QCheckBox("Ajouter les H de la protéine")
            self.add_h.setChecked(True)
            self.keep_water = QCheckBox("Garder l'eau cristallographique")
            self.keep_cof = QCheckBox("Garder les cofacteurs")
            self.loops = QCheckBox("Reconstruire les résidus manquants (boucles)")
            _grid(f, [("Ligand à simuler", self.lig_choice, None, None),
                      ("…ou SMILES du ligand (facultatif)", self.lig_smiles, None, None)])
            _grid(f, [("Charge nette", self.charge, "Champ de force ligand", self.ligff),
                      ("Champ de force protéine", self.ff, "Modèle d'eau", self.water),
                      ("Forme de la boîte", self.shape, "pH (protonation)", self.ph),
                      ("Marge boîte", self.pad, "Coupure non liée", self.cutoff),
                      ("NaCl", self.salt, None, None),
                      (None, self.add_h, None, self.loops),
                      (None, self.keep_water, None, self.keep_cof)])
            for wdg in (self.ff, self.ligff, self.water, self.ph, self.shape, self.pad, self.salt,
                        self.cutoff, self.charge, self.lig_choice):
                _on_change(wdg, self._settings_changed)
        elif key == "minimize":
            self.min_tol = _dsp(0.1, 1000.0, 10.0, " kJ/mol/nm")
            self.min_steps = QSpinBox()
            self.min_steps.setRange(0, 1_000_000)
            self.min_steps.setValue(0)
            _grid(f, [("Tolérance", self.min_tol, "Itérations max (0 = jusqu'à convergence)",
                       self.min_steps)])
            for wdg in (self.min_tol, self.min_steps):
                _on_change(wdg, self._settings_changed)
        elif key == "nvt":
            self.nvt_ps = _dsp(1.0, 100000.0, 100.0, " ps")
            self.nvt_start = _dsp(1.0, 500.0, 50.0, " K")
            self.nvt_steps_n = QSpinBox()
            self.nvt_steps_n.setRange(1, 100)
            self.nvt_steps_n.setValue(10)
            _grid(f, [("Durée", self.nvt_ps, "Température de départ", self.nvt_start),
                      ("Nombre de paliers", self.nvt_steps_n, None, None)])
            for wdg in (self.nvt_ps, self.nvt_start, self.nvt_steps_n):
                _on_change(wdg, self._settings_changed)
        elif key == "npt":
            self.npt_ps = _dsp(1.0, 100000.0, 500.0, " ps")
            self.press = _dsp(0.0, 1000.0, 1.0, " bar")
            self.baro_freq = QSpinBox()
            self.baro_freq.setRange(1, 10000)
            self.baro_freq.setValue(25)
            self.restraint_plan = QLineEdit("1,0.5,0.1,0.01,0")
            _grid(f, [("Durée totale", self.npt_ps, "Pression", self.press),
                      ("Fréquence du barostat (pas)", self.baro_freq, None, None)])
            _grid(f, [("Calendrier des contraintes", self.restraint_plan, None, None)])
            for wdg in (self.npt_ps, self.press, self.baro_freq, self.restraint_plan):
                _on_change(wdg, self._settings_changed)
        elif key == "production":
            self.prod_ns = _dsp(0.001, 10000.0, 10.0, " ns")
            self.report_ps = _dsp(0.1, 10000.0, 10.0, " ps")
            self.replicas = QSpinBox()
            self.replicas.setRange(1, 64)
            self.autosave = QSpinBox()
            self.autosave.setRange(1, 1440)
            self.autosave.setValue(30)
            _grid(f, [("Durée par réplique", self.prod_ns, "Image enregistrée tous les", self.report_ps),
                      ("Nombre de répliques", self.replicas, "Sauvegarde auto (minutes)", self.autosave)])
            for wdg in (self.prod_ns, self.report_ps, self.replicas, self.autosave):
                _on_change(wdg, self._settings_changed)
        elif key == "smd":
            # CE QUI FAIT LE SMD : deux groupes, une vitesse, un ressort, une distance.
            # Ces réglages n'existaient que dans le mode « d'un coup » ; la conduite pas à pas ne les
            # offrait nulle part, ce qui revenait à proposer un tirage sans dire sur quoi ni comment.
            self.smd_g1 = QLineEdit("ligand")
            self.smd_g2 = QLineEdit("protein")
            self.smd_vel = _dsp(0.0001, 1.0, 0.01, " nm/ps")
            self.smd_k = _dsp(1.0, 100000.0, 1000.0, " kJ/mol/nm²")
            self.smd_dist = _dsp(0.1, 20.0, 3.0, " nm")
            self.smd_rep = QSpinBox()
            self.smd_rep.setRange(1, 64)
            self.smd_rep.setValue(1)
            _grid(f, [("Groupe tiré", self.smd_g1, "Groupe de référence", self.smd_g2),
                      ("Vitesse de tirage", self.smd_vel, "Raideur du ressort", self.smd_k),
                      ("Distance totale", self.smd_dist, "Tirages répétés", self.smd_rep)])
            f.addWidget(_note(_tr(
                "« ligand », « protein », ou une liste de résidus (« 45,78A »). La vitesse décide de "
                "tout : trop vite, le travail mesuré s'éloigne de l'énergie libre et l'estimation de "
                "Jarzynski devient fausse. Plusieurs tirages donnent la dispersion.")),
                f.rowCount(), 0, 1, 4)
            for wdg in (self.smd_g1, self.smd_g2, self.smd_vel, self.smd_k, self.smd_dist,
                        self.smd_rep):
                _on_change(wdg, self._settings_changed)
        elif key == "us":
            self.us_g1 = QLineEdit("ligand")
            self.us_g2 = QLineEdit("protein")
            self.us_lo = _dsp(0.0, 20.0, 0.3, " nm")
            self.us_hi = _dsp(0.1, 30.0, 3.0, " nm")
            self.us_n = QSpinBox()
            self.us_n.setRange(2, 200)
            self.us_n.setValue(28)
            self.us_k = _dsp(1.0, 100000.0, 1000.0, " kJ/mol/nm²")
            self.us_eq = _dsp(0.0, 10000.0, 100.0, " ps")
            self.us_pr = _dsp(1.0, 100000.0, 500.0, " ps")
            self.us_depuis_smd = QCheckBox(_tr("Points de départ pris sur la trajectoire SMD"))
            self.us_depuis_smd.setChecked(True)
            _grid(f, [("Groupe tiré", self.us_g1, "Groupe de référence", self.us_g2),
                      ("Coordonnée : minimum", self.us_lo, "Coordonnée : maximum", self.us_hi),
                      ("Nombre de fenêtres", self.us_n, "Raideur des fenêtres", self.us_k),
                      ("Équilibrage par fenêtre", self.us_eq, "Production par fenêtre", self.us_pr)])
            f.addWidget(self.us_depuis_smd, f.rowCount(), 0, 1, 4)
            f.addWidget(_note(_tr(
                "Chaque fenêtre est une simulation : le total vaut le nombre de fenêtres multiplié "
                "par leur durée. Des fenêtres qui ne se recouvrent pas donnent un PMF dénué de sens "
                "— le recouvrement est mesuré et rapporté à la fin de l'étape.")),
                f.rowCount(), 0, 1, 4)
            for wdg in (self.us_g1, self.us_g2, self.us_lo, self.us_hi, self.us_n, self.us_k,
                        self.us_eq, self.us_pr, self.us_depuis_smd):
                _on_change(wdg, self._settings_changed)
        elif key == "wham":
            self.wham_bins = QSpinBox()
            self.wham_bins.setRange(10, 2000)
            self.wham_bins.setValue(100)
            self.wham_tol = QLineEdit("1e-5")
            _grid(f, [("Nombre de classes", self.wham_bins, "Tolérance", self.wham_tol)])
            f.addWidget(_note(_tr(
                "Aucune dynamique : la reconstruction relit les fenêtres déjà écrites dans le "
                "dossier de travail. On peut donc la relancer autant qu'on veut pour changer ces "
                "deux réglages, sans refaire une seule fenêtre.")),
                f.rowCount(), 0, 1, 4)
            for wdg in (self.wham_bins, self.wham_tol):
                _on_change(wdg, self._settings_changed)
        elif key == "analysis":
            self.contact_nm = _dsp(0.1, 2.0, 0.4, " nm")
            self.hbond_occ = _dsp(0.0, 1.0, 0.1, "")
            self.skip_ns = _dsp(0.0, 1000.0, 0.0, " ns")
            self.view_frames = QSpinBox()
            self.view_frames.setRange(1, 10000)
            self.view_frames.setValue(100)
            _grid(f, [("Distance de contact", self.contact_nm, "Occupation H-bond minimale",
                       self.hbond_occ),
                      ("ns skipped for RMSD", self.skip_ns, "Images du PDB de visualisation",
                       self.view_frames)])
            for wdg in (self.contact_nm, self.hbond_occ, self.skip_ns, self.view_frames):
                _on_change(wdg, self._settings_changed)
        else:                                            # mmgbsa
            self.gb_frames = QSpinBox()
            self.gb_frames.setRange(1, 100000)
            self.gb_frames.setValue(100)
            self.gb_skip = _dsp(0.0, 1000.0, 0.0, " ns")
            self.eps_in = _dsp(1.0, 20.0, 1.0, "")
            self.eps_out = _dsp(1.0, 100.0, 78.5, "")
            _grid(f, [("Images analysées (max)", self.gb_frames, "Ignorer les premières", self.gb_skip),
                      ("Diélectrique interne", self.eps_in, "Diélectrique du solvant", self.eps_out)])
            for wdg in (self.gb_frames, self.gb_skip, self.eps_in, self.eps_out):
                _on_change(wdg, self._settings_changed)
        return w

    def _partage(self):
        """Fixe une fois le partage entre réglages et journal, en PROPORTION de la hauteur réelle.

        Les facteurs d'étirement d'un séparateur ne servent qu'à répartir la place EN PLUS : à
        l'ouverture, chaque partie reçoit sa taille naturelle, et comme celle des réglages est grande,
        le journal se retrouvait réduit à son minimum — on lisait son titre et rien d'autre. Réduire
        puis ré-agrandir la fenêtre faisait repasser par les facteurs et basculait dans l'excès
        inverse. On pose donc explicitement les deux hauteurs, une seule fois ; ensuite la poignée
        appartient à celui qui regarde, et on n'y retouche plus.
        """
        if getattr(self, "_split_fait", False) or not hasattr(self, "_split"):
            return
        h = self._split.height()
        if h < 200:                       # la fenêtre n'a pas encore sa taille définitive
            return
        # 68/32. À 80/20 la console montrait cinq ou six lignes : de quoi voir la dernière, pas de
        # quoi suivre une préparation, qui écrit une ligne par étape — et c'est précisément pendant
        # cette attente qu'on la regarde. Les réglages gardent la part principale, parce qu'ils
        # sont nombreux ; la poignée reste là pour celui qui veut l'un ou l'autre en grand.
        self._split.setSizes([int(h * 0.68), h - int(h * 0.68)])
        # LA PROPORTION EST TENUE, ET LE CHERCHEUR PEUT TOUJOURS LA REPRENDRE.
        #
        # Laissée à Qt, la répartition dérive dès que la fenêtre change de taille : le journal
        # finissait par occuper la moitié de la hauteur et mangeait la frise des étapes. On la
        # réapplique donc à chaque redimensionnement — mais plus du tout dès que la poignée a été
        # déplacée à la main : ce réglage-là appartient à celui qui regarde le calcul.
        self._split_a_la_main = False
        self._split.splitterMoved.connect(lambda *_: setattr(self, "_split_a_la_main", True))
        self._split_fait = True

    def showEvent(self, ev):
        super().showEvent(ev)
        self._partage()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._partage()
        # Un changement de taille doit relancer le calcul de la page visible : c'est exactement ce que
        # faisait, par accident, le fait de changer d'étape puis de revenir.
        page = self.pages.get(self.bar.current()) if hasattr(self, "pages") else None
        if page is not None and page.layout() is not None:
            page.layout().activate()

    def _select(self, key: str):
        self.bar.select(key)
        for k, page in self.pages.items():
            page.setVisible(k == key)
        if key == "general":
            self.panel_title.setText("Réglages généraux")
            self.panel_desc.setText("Valeurs communes à plusieurs étapes : thermostat, pas de temps, "
                                    "contraintes de position et matériel de calcul.")
        else:
            i = [k for k, _l, _d in self.stages].index(key)
            label, desc = self.stages[i][1], self.stages[i][2]
            # On numérote sur les étapes VISIBLES : un rond caché ne doit pas laisser un trou dans
            # la suite des numéros.
            visibles = [k for k, _l, _d in self.stages if self._etape_visible(k)]
            num = visibles.index(key) + 1 if key in visibles else i + 1
            # Le libellé vient du moteur, donc en français : il passe par le traducteur comme
            # tout ce qui s'affiche, sinon le titre reste « Suite » sous une frise qui dit « Next ».
            self.panel_title.setText("%d · %s" % (num, _tr(label)))
            self.panel_desc.setText(_tr(desc))
        self._refresh_buttons()

    def _settings_changed(self):
        """Un réglage a bougé : les étapes déjà menées peuvent être devenues périmées."""
        self._refresh_buttons()

    # ------------------------------------------------------------------ entrées
    def _browse_pdb(self):
        f, _ = QFileDialog.getOpenFileName(self, "Complexe", "", _tr("PDB (*.pdb *.PDB);;Tous (*)"))
        if f:
            self.pdb.setText(f)

    def _browse_out(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier de résultats")
        if d:
            self.out.setText(d)

    def _browse_lig(self):
        f, _ = QFileDialog.getOpenFileName(self, "Ligand", "", _tr("Molécules (*.sdf *.mol *.mol2);;Tous (*)"))
        if f:
            self.lig.setText(f)

    def _fetch_pdb(self):
        from lilian.dock import fetch
        src = self.pdb.text().strip()
        if not src or Path(src).exists():
            return
        self.b_test.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.pdb.setText(str(fetch.get_pdb(src, log=self.on_log)))
        except Exception as e:
            QMessageBox.warning(self, "Structure", str(e))
        finally:
            QApplication.restoreOverrideCursor()
            self.b_test.setEnabled(True)

    def _pdb_changed(self):
        """Relit le complexe et dit ce qu'il contient : nombre de résidus, chaînes, ligand détecté."""
        self.detected_ligand = None
        self.b_see_lig.setEnabled(False)
        src = self.pdb.text().strip()
        if not src:
            self.summary.setText("Choisis un fichier PDB de complexe protéine-ligand.")
            self._refresh_buttons()
            return
        if not Path(src).exists():
            from lilian.dock import fetch
            self.summary.setText(_tr("« %s » : appuie sur « Télécharger » pour récupérer la structure.")
                                 % src if fetch.looks_like_code(src) else
                                 _tr("Fichier introuvable : %s") % src)
            self._refresh_buttons()
            return
        try:
            from lilian.dock import pdbio
            atoms = pdbio.parse_pdb(Path(src).read_text(encoding="utf-8", errors="replace"))
            res = {(a.get("chain", ""), a.get("resi", "")) for a in atoms if a["rec"] == "ATOM"}
            chains = sorted({a.get("chain", "") for a in atoms if a["rec"] == "ATOM"})
            # LE GABARIT EST TRADUIT PUIS FORMATÉ, ET NON L'INVERSE.
            #
            # Formaté d'abord, le texte portait déjà un nombre : il ne correspondait plus à
            # aucune entrée de table, et restait français au milieu d'une interface anglaise.
            txt = _tr("Protéine : %d résidus (chaînes %s)") % (len(res), ", ".join(chains) or "—")
            if self.chk_detect.isChecked():
                key, g = pdbio.choose_ligand(atoms)
                if g:
                    heavy = sum(1 for a in g if a["el"] != "H")
                    hs = len(g) - heavy
                    self.detected_ligand = {"key": key, "atoms": g}
                    self.b_see_lig.setEnabled(True)
                    txt += _tr(" • Ligand : %s, %d atomes lourds, %d H") % (key[0], heavy, hs)
                    self._fill_ligand_choice(atoms, key)
                else:
                    txt += _tr(" • aucun ligand reconnu dans le fichier")
            self.summary.setText(txt)
        except Exception as e:
            self.summary.setText(_tr("Lecture impossible : %s") % tr_erreur(e))
        self._refresh_buttons()

    def _fill_ligand_choice(self, atoms, chosen):
        from lilian.dock import pdbio
        if not hasattr(self, "lig_choice"):
            return
        self.lig_choice.blockSignals(True)
        self.lig_choice.clear()
        self.lig_choice.addItem(_tr("Automatique → %s (%d atomes lourds)")
                                % (chosen[0], sum(1 for a in self.detected_ligand["atoms"]
                                                  if a["el"] != "H")), "")
        for key, g in pdbio.het_groups(atoms).items():
            self.lig_choice.addItem(_tr("%s %s%s (%d atomes)") % (key[0], key[1], key[2], len(g)),
                                    "%s|%s|%s" % key)
        self.lig_choice.blockSignals(False)

    def _show_ligand(self):
        """Montre en 2D le ligand détecté, pour vérifier que c'est bien lui avant d'y passer la nuit."""
        if not self.detected_ligand:
            return
        try:
            from lilian.chem import rdkit_bridge as rb
            from lilian.ui.formula_dialog import show_molecule_2d
        except Exception:
            show_molecule_2d = None
        try:
            mol = _mol_from_atoms(self.detected_ligand["atoms"])
        except Exception as e:
            QMessageBox.warning(self, "Ligand", _tr("Reconstruction impossible : %s") % tr_erreur(e))
            return
        if mol is None:
            QMessageBox.warning(self, "Ligand", "La chimie du ligand n'a pas pu être reconstruite à "
                                                "partir des seules coordonnées.")
            return
        _Ligand2D(self, mol, self.detected_ligand["key"]).exec()

    def _test_env(self):
        """Dit ce qui est disponible pour la dynamique, AVANT de lancer quoi que ce soit."""
        from lilian.engines import manager
        lines = []
        st = manager.status()
        for name in ("openmm", "pdbfixer", "openff", "openmmforcefields", "lxml", "nagl", "mdtraj"):
            ok = st.get(name)
            lines.append("%-20s %s" % (name, "présent" if ok else "ABSENT"))
        # IMPORTÉS POUR DE VRAI, et pas seulement cherchés sur le disque : un paquet présent n'est pas
        # un paquet importable, et c'est justement un import manquant au fond d'openmmforcefields
        # (lxml) qui faisait échouer la préparation après plusieurs minutes de travail.
        try:
            essais = manager.probe_modules(["openmm", "pdbfixer", "openff.toolkit",
                                            "openmmforcefields.generators", "lxml.etree"], force=True)
            for nom, err in essais.items():
                lines.append("%-20s %s" % ("import " + nom, "ok" if not err else _tr("ÉCHEC : ") + err[:70]))
        except Exception as e:
            lines.append(_tr("essais d'import impossibles : %s") % e)
        self.on_log("\n--- environnement ---\n" + "\n".join(lines))
        manquants = [n for n in ("openmm", "pdbfixer") if not st.get(n)]
        if not st.get("lxml"):
            manquants.append(_tr("lxml (nécessaire au ligand)"))
        if manquants:
            QMessageBox.warning(self, "Environnement",
                                _tr("Il manque : %s.\n\nReconstruis les moteurs depuis « Info → Moteurs ».") % ", ".join(manquants))
        else:
            QMessageBox.information(self, "Environnement",
                                    "Tout ce qu'il faut pour la dynamique est présent.\nDétail dans le "
                                    "journal du moteur.")


    # ------------------------------------------------------------------ réglages
    def appliquer_reglages(self, s) -> int:
        """Remet les REGLAGES D'UN CALCUL dans la fenêtre : l'inverse exact de `collect`.

        Sans cela, rouvrir un dossier de travail affichait les réglages par défaut : une dynamique
        menée avec redistribution des masses d'hydrogène et un pas de 4 fs se rouvrait en 2 fs sans
        redistribution, et toutes les étapes déjà franchies se trouvaient marquées « à refaire »
        parce que les réglages ne correspondaient plus. Le logiciel accusait l'utilisateur d'avoir
        changé d'avis alors que c'était lui qui avait oublié.

        Rend le nombre de réglages repris, pour que l'appelant puisse le dire.
        """
        def pose(widget, valeur, comment):
            if widget is None or valeur is None:
                return 0
            try:
                comment(widget, valeur)
                return 1
            except Exception:
                return 0

        v = lambda w, x: w.setValue(type(w.value())(x))
        c = lambda w, x: w.setChecked(bool(x))
        txt = lambda w, x: w.setText(str(x))

        def donnee(w, x):
            i = w.findData(x)
            if i < 0:
                i = w.findText(str(x))
            if i >= 0:
                w.setCurrentIndex(i)

        def texte(w, x):
            i = w.findText(str(x))
            if i >= 0:
                w.setCurrentIndex(i)

        g = lambda nom: getattr(s, nom, None)
        n = 0
        n += pose(self.pdb, g("pdb"), txt)
        n += pose(self.lig, g("ligand_sdf"), txt)
        n += pose(self.keep_water, g("keep_water"), c)
        n += pose(self.keep_cof, g("keep_cofactors"), c)
        n += pose(self.ph, g("ph"), v)
        n += pose(self.ff, g("protein_ff"), donnee)
        n += pose(self.water, g("water_model"), donnee)
        n += pose(self.ligff, g("ligand_ff"), donnee)
        n += pose(self.shape, g("box_shape"), donnee)
        n += pose(self.pad, g("box_padding"), v)
        n += pose(self.salt, g("ion_concentration"), v)
        n += pose(self.dt, g("timestep_fs"), v)
        n += pose(self.temp, g("temperature"), v)
        n += pose(getattr(self, "press", None), g("pressure_bar"), v)
        n += pose(self.friction, g("friction"), v)
        n += pose(self.cutoff, g("nonbonded_cutoff"), v)
        n += pose(self.hmr, g("hydrogen_mass_repartition"), c)
        n += pose(self.doux, g("soft_start"), c)
        n += pose(self.seed, g("seed"), v)
        n += pose(self.platform, g("platform"), texte)
        n += pose(self.threads, g("threads"), v)
        n += pose(getattr(self, "min_steps", None), g("minimize_steps"), v)
        n += pose(getattr(self, "nvt_ps", None), g("nvt_ps"), v)
        n += pose(getattr(self, "npt_ps", None), g("npt_ps"), v)
        n += pose(getattr(self, "prod_ns", None), g("production_ns"), v)
        n += pose(getattr(self, "report_ps", None), g("report_ps"), v)
        n += pose(getattr(self, "contact_nm", None), g("contact_nm"), v)
        n += pose(getattr(self, "hbond_occ", None), g("hbond_occupancy"), v)
        n += pose(getattr(self, "skip_ns", None), g("skip_ns"), v)
        n += pose(getattr(self, "view_frames", None), g("view_frames"), v)
        n += pose(getattr(self, "smd_g1", None), g("smd_group1"), txt)
        n += pose(getattr(self, "smd_g2", None), g("smd_group2"), txt)
        n += pose(getattr(self, "smd_vel", None), g("smd_velocity"), v)
        n += pose(getattr(self, "smd_k", None), g("smd_spring"), v)
        n += pose(getattr(self, "smd_dist", None), g("smd_distance"), v)
        n += pose(getattr(self, "smd_rep", None), g("smd_repeats"), v)
        n += pose(getattr(self, "us_g1", None), g("smd_group1"), txt)
        n += pose(getattr(self, "us_g2", None), g("smd_group2"), txt)
        n += pose(getattr(self, "us_lo", None), g("us_min"), v)
        n += pose(getattr(self, "us_hi", None), g("us_max"), v)
        n += pose(getattr(self, "us_n", None), g("us_windows"), v)
        n += pose(getattr(self, "us_k", None), g("us_spring"), v)
        n += pose(getattr(self, "us_eq", None), g("us_equil_ps"), v)
        n += pose(getattr(self, "us_pr", None), g("us_prod_ps"), v)
        n += pose(getattr(self, "us_depuis_smd", None), g("us_from_smd"), c)
        n += pose(getattr(self, "wham_bins", None), g("wham_bins"), v)
        n += pose(getattr(self, "wham_tol", None), g("wham_tolerance"), txt)
        # Le ligand « pris dans l'éditeur » est déduit : une case cochée et aucun fichier.
        n += pose(self.chk_detect, not bool(g("ligand_from_editor")), c)
        return n

    def collect(self, stage: str) -> mdrun.MdSettings:
        """Assemble les réglages pour l'étape demandée."""
        s = mdrun.MdSettings()
        # « md » ÉTAIT ÉCRIT EN DUR ICI. La fenêtre lançait donc une dynamique classique même quand
        # on lui avait demandé un SMD ou un umbrella sampling : les réglages de tirage n'étaient pas
        # seulement invisibles, ils n'étaient jamais transmis.
        s.task = self.task
        s.stage = stage
        s.pdb = self.pdb.text().strip()
        s.ligand_sdf = self.lig.text().strip()
        # Le ligand vient du complexe lui-même quand on a demandé de le détecter : c'est ainsi qu'on
        # enchaîne après un docking, sans aller rechercher un fichier séparé.
        s.ligand_from_editor = not self.chk_detect.isChecked() and not s.ligand_sdf
        if self.chk_detect.isChecked() and not s.ligand_sdf:
            # ÉCRIT EXPLICITEMENT, avec ses ordres de liaison et ses hydrogènes. Un ligand pris tel quel
            # dans un PDB n'a ni l'un ni l'autre : le champ de force lui attribue alors des paramètres
            # qui ne correspondent à rien, le système tient pendant la minimisation puis la production
            # part en « Particle position is NaN » un quart d'heure plus tard. C'est exactement la
            # molécule montrée par « Voir le ligand détecté en 2D » qui est simulée.
            chemin = self._write_detected_ligand()
            if chemin:
                s.ligand_sdf = chemin
        s.keep_water = bool(self.keep_water.isChecked())
        s.keep_cofactors = bool(self.keep_cof.isChecked())
        s.ph = float(self.ph.value())
        s.protein_ff = self.ff.currentData()
        s.water_model = self.water.currentData()
        s.ligand_ff = self.ligff.currentData()
        s.box_shape = self.shape.currentData()
        s.box_padding = float(self.pad.value())
        s.ion_concentration = float(self.salt.value())
        s.timestep_fs = float(self.dt.value())
        self._verifier_pas()
        s.temperature = float(self.temp.value())
        if hasattr(self, "press"):            # page NPT : absente d'une minimisation seule
            s.pressure_bar = float(self.press.value())
        s.friction = float(self.friction.value())
        s.nonbonded_cutoff = float(self.cutoff.value())
        s.hydrogen_mass_repartition = bool(self.hmr.isChecked())
        s.soft_start = bool(self.doux.isChecked())
        s.seed = int(self.seed.value())
        s.platform = self.platform.currentText()
        s.threads = int(self.threads.value())
        # LES RÉGLAGES SONT LUS PAR PAGE, ET UNE PAGE N'EXISTE QUE POUR LES ÉTAPES DE LA TÂCHE.
        #
        # Ils étaient tous lus sans condition, ce qui convenait tant que la fenêtre ne connaissait
        # qu'une seule tâche. Dès qu'elle en connaît plusieurs, lire « durée de production » dans un
        # SMD lève une erreur d'attribut — à l'instant précis où l'on clique sur Lancer. Les groupes
        # ci-dessous suivent donc exactement le découpage des pages ; la valeur par défaut du
        # dataclass sert pour une étape absente, et elle ne part de toute façon pas au moteur,
        # puisque `reglages_de_l_etape` ne retient que ceux dont l'étape dépend.
        if hasattr(self, "min_steps"):
            s.minimize_steps = int(self.min_steps.value())
        if hasattr(self, "nvt_ps"):
            s.nvt_ps = float(self.nvt_ps.value())
        if hasattr(self, "npt_ps"):
            s.npt_ps = float(self.npt_ps.value())
        if hasattr(self, "prod_ns"):
            s.production_ns = float(self.prod_ns.value())
            s.report_ps = float(self.report_ps.value())
        if hasattr(self, "contact_nm"):
            s.contact_nm = float(self.contact_nm.value())
            s.hbond_occupancy = float(self.hbond_occ.value())
            s.skip_ns = float(self.skip_ns.value())
            s.view_frames = int(self.view_frames.value())
        # Réglages propres à la tâche : les pages ne sont construites que pour les étapes de la
        # tâche en cours, d'où la vérification de présence.
        if hasattr(self, "smd_g1"):
            s.smd_group1 = self.smd_g1.text().strip() or "ligand"
            s.smd_group2 = self.smd_g2.text().strip() or "protein"
            s.smd_velocity = float(self.smd_vel.value())
            s.smd_spring = float(self.smd_k.value())
            s.smd_distance = float(self.smd_dist.value())
            s.smd_repeats = int(self.smd_rep.value())
        if hasattr(self, "us_lo"):
            s.smd_group1 = self.us_g1.text().strip() or "ligand"
            s.smd_group2 = self.us_g2.text().strip() or "protein"
            s.us_min = float(self.us_lo.value())
            s.us_max = float(self.us_hi.value())
            s.us_windows = int(self.us_n.value())
            s.us_spring = float(self.us_k.value())
            s.us_equil_ps = float(self.us_eq.value())
            s.us_prod_ps = float(self.us_pr.value())
            s.us_from_smd = bool(self.us_depuis_smd.isChecked())
        if hasattr(self, "wham_bins"):
            s.wham_bins = int(self.wham_bins.value())
            try:
                s.wham_tolerance = float(self.wham_tol.text().strip())
            except ValueError:
                s.wham_tolerance = 1e-5
        return s

    def _write_detected_ligand(self) -> str:
        """Écrit le ligand repéré dans le PDB en .sdf, ordres de liaison et hydrogènes compris."""
        try:
            from lilian.chem import rdkit_bridge as rb
            d = getattr(self, "detected_ligand", None) or {}
            atoms = d.get("atoms") or []
            if not atoms:
                return ""
            m = _mol_from_atoms(atoms)
            if m is None or not m.atoms:
                return ""
            dossier = Path(self.out.text().strip() or tempfile.gettempdir())
            dossier.mkdir(parents=True, exist_ok=True)
            p = dossier / "ligand_detecte.sdf"
            rb.save_sdf(m, p)
            self.on_log(_tr("ligand détecté écrit en %s : %s (%d atomes, %d liaisons dont %d multiples)")
                        % (p.name, rb.smiles(m) or "?", len(m.atoms), len(m.bonds),
                           sum(1 for b in m.bonds if b.order > 1)))
            return str(p)
        except Exception as e:
            self.on_log(_tr("ligand détecté : impossible de l'écrire en .sdf (%s) — le champ de force "
                        "devra le deviner, ce qui finit souvent en « Particle position is NaN ». "
                        "Donne un .sdf de référence pour lever le doute.") % tr_erreur(e))
            return ""

    def _params(self, stage: str) -> tuple:
        """Réglages dont dépend une étape — CEUX-LÀ SEULEMENT.

        On comparait la totalité des réglages. Changer la durée de production, qui ne concerne
        qu'une étape pas encore lancée, faisait donc passer la préparation, la minimisation, le
        chauffage et l'équilibration en « réglages changés » : après deux heures d'équilibration,
        une invitation à tout refaire pour rien. La liste des dépendances vit dans `lilian.md.run`,
        à côté des réglages eux-mêmes, pour que l'ajout d'un réglage se décide au même endroit.
        """
        return mdrun.reglages_de_l_etape(self.collect(stage), stage)

    #: Part de la hauteur laissée au journal. Au-delà, la frise des étapes devient illisible ;
    #: en deçà, on ne voit plus assez de lignes pour suivre un calcul.
    PART_JOURNAL = 0.32

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "_split_a_la_main", False) or not hasattr(self, "_split"):
            return
        h = self._split.height()
        if h > 200:
            bas = int(h * self.PART_JOURNAL)
            self._split.setSizes([h - bas, bas])

    def marquer_faites(self, faites):
        """Reprend les étapes déjà passées dans le dossier de travail, après réouverture de Lilian.

        Sans cela, rouvrir le projet le lendemain montrait une conduite vierge alors que l'état des
        étapes précédentes était bien là, sur le disque, prêt à être repris.
        """
        order = [k for k, _l, _d in self.stages]
        for k in faites:
            if k in order and k not in self.done_stages:
                self.done_stages.append(k)
            # LES RÉGLAGES DE L'ÉTAPE SONT REPRIS EUX AUSSI.
            #
            # Seule la liste des étapes l'était. `stale_stages` compare alors des réglages absents
            # à ceux affichés, et conclut que TOUTES les étapes reprises ont changé de réglages :
            # une conduite rouverte s'affichait entièrement en orange, « attention, ce n'est plus
            # pareil », alors que rien n'avait bougé. Un avertissement qui se déclenche toujours
            # n'avertit plus de rien. Les réglages viennent d'être remis depuis le dossier (voir
            # `MdPanel._reprendre_reglages`, appelé avant celui-ci), donc ce que l'on relève ici est
            # bien ce sous quoi l'étape a tourné.
            if k in order:
                try:
                    self.stage_params[k] = self._params(k)
                except Exception:
                    pass
        try:
            self._refresh_buttons()
        except Exception:
            pass

    def stale_stages(self) -> list:
        """Étapes faites, mais sous d'autres réglages que ceux affichés."""
        out = []
        for k in self.done_stages:
            was = self.stage_params.get(k)
            if was is None or was != self._params(k):
                out.append(k)
        return out

    # ------------------------------------------------------------------ état des étapes
    # ------------------------------------------------------------------ embranchement
    def _etape_visible(self, cle: str) -> bool:
        """Cette étape fait-elle partie du chemin actuellement choisi ?"""
        if cle in mdrun.ETAPES_COMMUNES or cle == mdrun.CLE_BIFURCATION or cle == "general":
            return True
        return cle in mdrun.BRANCHES[self.branche]["etapes"]

    def _page_de_bifurcation(self):
        """Le choix de la suite : trois chemins, et ce que chacun donne.

        On pose la question avec des phrases plutôt qu'avec un menu déroulant parce que c'est la
        seule décision de la fenêtre qui change ce qu'on obtient à la fin — tout le reste est un
        réglage. Le menu d'origine la rendait aussi discrète qu'un choix de thermostat.
        """
        from PySide6.QtWidgets import (QFrame, QRadioButton, QScrollArea, QSizePolicy,
                                       QVBoxLayout)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(2)
        self.radios_branche = {}
        for nom in ("md", "smd", "us", "pmf"):
            b = mdrun.BRANCHES[nom]
            r = QRadioButton(_tr(b["titre"]))
            r.setChecked(nom == self.branche)
            r.toggled.connect(lambda on, n=nom: on and self.poser_la_branche(n))
            police = r.font()
            police.setBold(True)
            r.setFont(police)
            self.radios_branche[nom] = r
            v.addWidget(r)
            quoi = QLabel(_tr(b["quoi"]))
            quoi.setWordWrap(True)
            # UN LIBELLÉ REPLIÉ NE SAIT PAS DIRE SA HAUTEUR. Qt calcule son indication de taille
            # avant de connaître la largeur sur laquelle le texte ira se replier : la disposition
            # lui accorde une ligne, et les paragraphes se chevauchaient. On impose donc une
            # politique qui grandit, et un plancher.
            quoi.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
            quoi.setMinimumHeight(40)
            quoi.setStyleSheet("color:#5c6170;")
            rang = QHBoxLayout()
            rang.setContentsMargins(24, 0, 0, 8)
            rang.addWidget(quoi, 1)
            v.addLayout(rang)
        note = QLabel(_tr(
            "Les quatre étapes précédentes ne dépendent pas de ce choix : le moteur les exécute de "
            "la même façon pour les quatre suites, dans le même dossier. Changer de suite ne les "
            "refait donc pas — on peut équilibrer une fois, produire, puis revenir tirer le ligand "
            "sans repasser par la préparation."))
        note.setWordWrap(True)
        note.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.MinimumExpanding)
        note.setMinimumHeight(54)
        note.setStyleSheet("color:#5c6170;margin-top:6px;")
        v.addWidget(note)
        v.addStretch(1)
        # LE PANNEAU DES RÉGLAGES A UNE HAUTEUR IMPOSÉE par la poignée qui le sépare du journal.
        # Sur une fenêtre courte, cette page demande plus de place qu'elle n'en reçoit, et les
        # paragraphes se chevauchaient — illisibles, et rien n'indiquait qu'il manquait de la
        # place. Une zone défilante règle le cas sans rien sacrifier du texte.
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.NoFrame)
        zone.setWidget(w)
        return zone

    def poser_la_branche(self, nom: str):
        """Change la suite montrée par la frise, sans toucher aux étapes déjà faites."""
        nom = mdrun.branche_de(nom)
        if nom == self.branche:
            return
        self.branche = nom
        self.task = nom
        for cle, _l, _d in self.stages:
            self.bar.set_visible(cle, self._etape_visible(cle))
        titres = {"md": "Dynamique moléculaire — OpenMM",
                  "smd": "SMD, tirage à vitesse constante — OpenMM",
                  "us": "Umbrella sampling — OpenMM",
                  "pmf": "PMF par WHAM — OpenMM"}
        self.setWindowTitle(_tr(titres.get(nom, titres["md"])))
        if not self._etape_visible(self.bar.current()):
            self._select(mdrun.CLE_BIFURCATION)
        else:
            self._select(self.bar.current())
        self.console.appendPlainText(
            _tr("Suite choisie : %s. Les étapes communes déjà faites sont conservées.")
            % _tr(mdrun.BRANCHES[nom]["titre"]))

    def _refresh_buttons(self):
        """Couleur et disponibilité de chaque étape.

        Une étape ne se lance que si la structure existe vraiment. Un chemin qui ne mène à rien ne
        débloque pas : l'étape échouerait aussitôt sur un fichier introuvable, et on en chercherait la
        cause dans les réglages.
        """
        src = self.pdb.text().strip()
        has_pdb = bool(src) and Path(src).exists()
        stale = set(self.stale_stages())
        order = [k for k, _l, _d in self.stages]
        for k in order:
            if self.current == k:
                self.bar.set_state(k, RUNNING)
            elif k in stale:
                self.bar.set_state(k, STALE)
            elif k in self.done_stages:
                self.bar.set_state(k, DONE)
            else:
                self.bar.set_state(k, TODO)
            # L'EMBRANCHEMENT NE SE LANCE PAS : rien ne s'y calcule, on y choisit. Laisser un
            # bouton « lancer » dessus promettrait un calcul qui n'existe pas.
            if k == mdrun.CLE_BIFURCATION:
                # PAS DE COCHE VERTE SUR UN CHOIX. Le vert dit « cette étape a tourné » ; ici rien
                # ne tourne, et une coche laisserait croire qu'un calcul est derrière nous.
                self.bar.set_state(k, TODO)
                self.bar.set_enabled(k, False)
                continue
            self.bar.set_enabled(k, has_pdb and self.current is None
                                 and self._etape_visible(k))
        if not has_pdb:
            self._hint("<i>" + _tr("Choisis d'abord un complexe .pdb en haut de la fenêtre.")
                       + "</i>")
            return
        cur = self.bar.current()
        if cur in stale:
            self._hint("<span style='color:#E88A24'>" + _tr(
                "Cette étape est déjà passée, mais sous d'autres réglages : son résultat ne "
                "correspond plus à ce qui est affiché. Relance-la avant de continuer.") + "</span>")
        elif cur in order:
            i = order.index(cur)
            if i > 0 and order[i - 1] not in self.done_stages:
                # ON NE PEUT PAS la lancer quand même : le moteur la refuse, et il a raison. Une
                # structure qui sort de la solvatation porte des contacts que personne n'a défaits ;
                # la lancer en dynamique ne donne pas une trajectoire médiocre, elle n'en donne
                # aucune. Le message disait le contraire, et c'est ce qui a coûté une semaine.
                self._hint("<span style='color:#B3261E'>" + _tr(
                    "L'étape « %s » n'est pas encore passée. Celle-ci sera refusée : elle "
                    "n'aurait aucun état à reprendre, et une structure non équilibrée part en NaN "
                    "au premier pas.") % _tr(self.stages[i - 1][1]) + "</span>")
            else:
                self._hint("")
        else:
            self._hint("")

    def _hint(self, text: str):
        self.hint.setText(text)

    # ------------------------------------------------------------------ exécution
    def launch(self, stage: str):
        if stage == "general" or self.current is not None:
            return
        s = self.collect(stage)
        if not s.pdb or not Path(s.pdb).exists():
            QMessageBox.information(self, _tr("Dynamique"), "Choisis un complexe .pdb qui existe.")
            return
        if stage in ("analysis", "mmgbsa") and "production" not in self.done_stages:
            QMessageBox.information(
                self, self.stages[[k for k, _l, _d in self.stages].index(stage)][1],
                "Cette étape se calcule sur la trajectoire de production : lance d'abord « Production ».")
            return
        self.current = stage
        self.reported.discard(stage)
        self.t0 = time.time()
        self._last_frac = 0.0
        self.progress.setValue(0)
        self.b_stop.setEnabled(True)
        self._refresh_buttons()
        label = next(l for k, l, _d in self.stages if k == stage)
        self.state.setText(_tr("%s en cours…") % label)
        self.on_log("\n=== %s ===" % label)
        self._timer.start(1000)
        self.runner(s, stage, self.on_log, self.on_progress, self.on_done)

    def _agrandir_journal(self):
        """Le journal dans une fenêtre à part, grande et redimensionnable.

        La console vit au bas d'une fenêtre déjà chargée : elle y tient sur quatre lignes, et un
        diagnostic de divergence en fait trente. Plutôt que de disputer la place au reste de
        l'interface, on en ouvre une copie en grand, qui se lit, se sélectionne et se referme.
        Elle suit le journal tant qu'elle est ouverte.
        """
        dlg = QDialog(self)
        dlg.setWindowTitle("Journal du moteur")
        dlg.resize(1100, 740)
        v = QVBoxLayout(dlg)
        vue = QPlainTextEdit()
        vue.setReadOnly(True)
        vue.setLineWrapMode(QPlainTextEdit.NoWrap)
        vue.setStyleSheet("font-family:Consolas,'DejaVu Sans Mono',monospace;font-size:12px;")
        vue.setPlainText(self.console.toPlainText())
        vue.moveCursor(QTextCursor.End)
        v.addWidget(vue, 1)
        barre = QHBoxLayout()
        barre.addStretch(1)
        b1 = QPushButton("Copier tout")
        b1.clicked.connect(lambda: self._copier_journal())
        barre.addWidget(b1)
        b2 = QPushButton("Enregistrer…")
        b2.clicked.connect(self._enregistrer_journal)
        barre.addWidget(b2)
        b3 = QPushButton("Fermer")
        b3.clicked.connect(dlg.accept)
        barre.addWidget(b3)
        v.addLayout(barre)
        self._journal_grand = vue
        try:
            dlg.exec()
        finally:
            self._journal_grand = None

    def _verifier_pas(self):
        """Le pas de temps est-il compatible avec la masse donnée aux hydrogènes ?

        Deux femtosecondes demandent que les liaisons avec l'hydrogène soient contraintes ; au-delà,
        il faut leur avoir transféré de la masse. Ce n'est pas un conseil de prudence mais une
        condition de stabilité de l'intégration : le pas doit rester bien en dessous de la période du
        mouvement le plus rapide qui subsiste.
        """
        w = getattr(self, "avert_dt", None)
        if w is None:
            return
        dt = float(self.dt.value())
        hmr = bool(self.hmr.isChecked()) if hasattr(self, "hmr") else False
        if dt > 2.5 and not hmr:
            w.setText(_tr("⚠ %.1f fs sans répartition de masse des hydrogènes : la trajectoire divergera. "
                      "Reviens à 2 fs, ou coche « HMR » ci-dessous ET refais la Préparation — "
                      "l'alourdissement se décide à la construction du système.") % dt)
            w.setVisible(True)
        elif dt > 4.5:
            w.setText(_tr("⚠ %.1f fs est au-delà de ce que la répartition de masse permet (4 fs).") % dt)
            w.setVisible(True)
        else:
            w.setVisible(False)

    def _ouvrir_le_rapport(self):
        """Rouvre la page du rapport, cherchée dans le dossier de travail affiché."""
        from PySide6.QtWidgets import QMessageBox
        panneau = self.parent()
        dossier = ""
        try:
            dossier = self.out.text().strip()
        except Exception:
            pass
        page = ""
        if panneau is not None and hasattr(panneau, "_retrouver_le_rapport"):
            page = panneau._retrouver_le_rapport(dossier)
        if page:
            import webbrowser
            from pathlib import Path as _P
            webbrowser.open(_P(page).as_uri())
            return
        QMessageBox.information(
            self, _tr("Rapport final"),
            _tr("Aucune page de rapport dans ce dossier pour l'instant : elle est écrite par "
                "l'étape d'analyse, à la fin de la production."))

    def _copier_journal(self):
        """Tout le journal dans le presse-papiers.

        Un diagnostic de quinze lignes se recopie mal à la main, et c'est précisément celui-là qu'on
        veut coller dans un message quand on demande de l'aide.
        """
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.console.toPlainText())
        self.state.setText("journal copié dans le presse-papiers")

    def _enregistrer_journal(self):
        chemin, _f = QFileDialog.getSaveFileName(self, "Enregistrer le journal", "journal_md.txt",
                                                 "Texte (*.txt)")
        if not chemin:
            return
        try:
            Path(chemin).write_text(self.console.toPlainText(), encoding="utf-8")
            self.state.setText(_tr("journal enregistré : %s") % chemin)
        except Exception as e:
            self.state.setText(_tr("journal non enregistré : %s") % tr_erreur(e))

    def on_log(self, line: str):
        # TOUT passe par ici, y compris les échecs : c'est cette méthode qui ramène la vue sur la
        # dernière ligne. Le message d'échec s'ajoutait directement à la console et ne faisait donc
        # pas défiler ; comme c'est de loin le plus long, il restait sous le bord inférieur.
        line = _tr_journal(line)
        self.console.appendPlainText(str(line))
        grand = getattr(self, "_journal_grand", None)
        if grand is not None:
            try:
                grand.appendPlainText(str(line))
                grand.moveCursor(QTextCursor.End)
            except Exception:
                pass
        sb = self.console.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_progress(self, frac: float, text: str = ""):
        self._last_frac = max(0.0, min(1.0, float(frac)))
        self.progress.setValue(int(self._last_frac * 1000))
        if text:
            self.state.setText(text)

    def _tick(self):
        if self.current is None:
            return
        done = time.time() - self.t0
        f = getattr(self, "_last_frac", 0.0)
        if f > 0.02:
            left = max(0.0, done / f - done)
            self.eta.setText(_tr("écoulé %s — reste ≈ %s") % (_hms(done), _hms(left)))
        else:
            self.eta.setText(_tr("écoulé %s") % _hms(done))

    def on_done(self, res: Dict):
        self._timer.stop()
        stage = self.current
        self.current = None
        self.b_stop.setEnabled(False)
        dt = time.time() - self.t0
        self.reported.add(stage)
        if res.get("error"):
            self.state.setText(_tr("Échec de « %s » : %s")
                               % (next(l for k, l, _d in self.stages if k == stage),
                                  mdrun.explain(str(res["error"]))[:300]))
            # Le texte de l'erreur vient du sous-processus, donc en français : il passe par
            # le traducteur de journal, comme les lignes qui le précèdent.
            self.on_log(_tr("ÉCHEC : %s") % _tr_journal(res["error"]))
        else:
            if stage not in self.done_stages:
                self.done_stages.append(stage)
            self.stage_params[stage] = self._params(stage)
            # Relancer une étape périme tout ce qui en découle : les étapes suivantes ont été menées à
            # partir d'un état qui n'existe plus.
            order = [k for k, _l, _d in self.stages]
            for later in order[order.index(stage) + 1:]:
                self.stage_params.pop(later, None)
            label = next(l for k, l, _d in self.stages if k == stage)
            # Le compte rendu dit ce qu'il FAUT REGARDER pour savoir si l'étape s'est bien passée : une
            # minimisation peut « réussir » sans que l'énergie ait bougé, et on ne s'en aperçoit qu'à la
            # production si personne ne l'a écrit noir sur blanc.
            bilan = _summary(stage, res)
            self.state.setText(_tr("%s terminée en %s.%s") % (label, _hms(dt), "  " + bilan if bilan else ""))
            self.on_log(_tr("=== %s terminée en %s ===") % (label, _hms(dt)))
            if bilan:
                self.on_log(bilan)
            self.progress.setValue(1000)
        self.eta.setText("")
        self._refresh_buttons()

    def _stop(self):
        self.on_log("arrêt demandé…")
        self.b_stop.setEnabled(False)


def _hms(sec: float) -> str:
    sec = int(max(0.0, sec))
    if sec < 60:
        return "%d s" % sec
    if sec < 3600:
        return "%d min %02d s" % (sec // 60, sec % 60)
    return "%d h %02d min" % (sec // 3600, (sec % 3600) // 60)


def _row(label: str, edit: QLineEdit, *buttons) -> QHBoxLayout:
    r = QHBoxLayout()
    lab = QLabel(label)
    lab.setMinimumWidth(230)
    r.addWidget(lab)
    r.addWidget(edit, 1)
    for text, slot in buttons:
        b = QPushButton(text)
        b.clicked.connect(slot)
        r.addWidget(b)
    return r


def _dsp(lo: float, hi: float, val: float, suffix: str) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setMinimumHeight(24)
    s.setRange(lo, hi)
    s.setDecimals(3 if hi <= 10 else 2)
    s.setValue(val)
    if suffix:
        s.setSuffix(suffix)
    return s


def _combo(values, default) -> QComboBox:
    c = QComboBox()
    c.setMinimumHeight(24)
    for v in values:
        c.addItem(str(v).replace(".xml", "").replace("amber14-all", "amber14"), v)
    i = c.findData(default)
    if i >= 0:
        c.setCurrentIndex(i)
    return c


def _grid(form, rows):
    """Deux colonnes de réglages par ligne, comme dans les captures.

    Une vraie GRILLE, et non des widgets-conteneurs empilés dans un formulaire. Avec les conteneurs, la
    hauteur de chaque ligne était calculée avant que les textes ne soient en place : au passage en plein
    écran, les libellés se retrouvaient rognés à mi-hauteur et il fallait changer d'étape pour forcer un
    recalcul. Une QGridLayout gère elle-même la hauteur de ses lignes et n'a pas ce défaut.
    """
    r = form.rowCount()
    for left_label, left, right_label, right in rows:
        # Hauteur imposée aux contrôles : sans elle, la grille les comprime quand la fenêtre change de
        # taille et le texte des valeurs est rogné à mi-hauteur — c'est ce qu'on voyait au passage en
        # plein écran, jusqu'à ce qu'un changement d'étape force un recalcul.
        for wdg in (left, right):
            if wdg is not None:
                wdg.setMinimumHeight(24)
        if left is not None:
            if left_label:
                form.addWidget(QLabel(left_label), r, 0)
            form.addWidget(left, r, 1)
        if right is not None:
            if right_label:
                form.addWidget(QLabel(right_label), r, 2)
            form.addWidget(right, r, 3)
        r += 1
    form.setColumnMinimumWidth(0, 190)
    form.setColumnMinimumWidth(2, 190)
    form.setColumnStretch(1, 1)
    form.setColumnStretch(3, 1)


def _on_change(widget, slot):
    for sig in ("valueChanged", "currentIndexChanged", "textChanged", "toggled"):
        s = getattr(widget, sig, None)
        if s is not None:
            try:
                s.connect(lambda *_a: slot())
                return
            except Exception:
                continue


def _mol_from_atoms(atoms):
    """Reconstruit une molécule à partir des atomes d'un hétéro-groupe du PDB, puis la met à plat.

    Trois étapes, et chacune manquait : poser les atomes, DÉDUIRE LES LIAISONS de leurs distances, et
    calculer une disposition 2D. Sans les deux dernières, la fenêtre affichait des symboles isolés
    alignés en colonne — la formule brute était juste, mais la molécule était méconnaissable.

    Les ordres de liaison sont déduits de la géométrie seule : un PDB ne les porte pas. C'est suffisant
    pour reconnaître la molécule d'un coup d'œil, ce qui est tout ce qu'on demande ici.
    """
    from lilian.chem import rdkit_bridge as rb
    from lilian.chem.molecule import Molecule
    m = Molecule()
    for a in atoms:
        if a["el"] == "H":
            continue          # les PDB en manquent souvent, et ils encombrent la vue 2D
        m.add_atom(a["el"], x=a["x"], y=a["y"], z=a["z"])
    if not m.atoms:
        return None
    # ORDRES DE LIAISON, pas seulement liaisons : un PDB ne les porte pas, et une perception par
    # distances les met tous à un. Le cycle d'une benzamidine ressortait en hexagone de simples
    # traits. Ils se lisent dans les LONGUEURS, comme on lit une structure cristalline.
    from lilian.chem import bond_orders
    bond_orders.from_geometry(m)
    # Puis les hydrogènes manquants : un PDB n'en a généralement aucun, et c'est l'éditeur 2D habituel
    # qui décide ensuite lesquels se voient — ceux des hétéroatomes — et lesquels restent implicites.
    try:
        from lilian.chem.edit import adjust_hydrogens
        adjust_hydrogens(m)
    except Exception:
        pass
    # Mise à plat : d'abord d'après la 3D, qui garde la disposition réelle ; à défaut, une disposition
    # calculée de zéro. Sans l'une ou l'autre, tous les atomes restent à l'origine du plan.
    if not rb.layout_2d_from_3d(m):
        if not rb.layout_2d(m):
            m.layout_2d_simple()
    return m


class _Ligand2D(QDialog):
    """Petite fenêtre qui montre le ligand détecté, en 2D."""

    def __init__(self, parent, mol, key):
        super().__init__(parent)
        self.setWindowTitle(_tr("Ligand détecté : %s %s%s") % key)
        self.resize(560, 480)
        v = QVBoxLayout(self)
        v.addWidget(_note("Reconstruit à partir des coordonnées du PDB : les ordres de liaison sont "
                          "déduits des distances. Si la molécule ne ressemble pas à ce que tu attends, "
                          "donne plutôt un fichier .sdf de référence."))
        from lilian.ui.view2d import View2D
        self.view = View2D(mol)
        try:
            self.view.top.setVisible(False)     # on REGARDE le ligand, on ne le dessine pas
        except Exception:
            pass
        v.addWidget(self.view, 1)
        b = QPushButton("Fermer")
        b.clicked.connect(self.accept)
        v.addWidget(b)


def _summary(stage: str, res: Dict) -> str:
    """Une ligne de ce qu'il faut regarder pour savoir si l'étape s'est bien passée."""
    r = res.get("report") or {}
    if stage == "minimize":
        a, b = r.get("energy_before_min"), r.get("energy_after_min")
        if a is not None and b is not None:
            return _tr("Énergie %.0f → %.0f kJ/mol (elle doit chuter franchement).") % (a, b)
    if stage == "prep":
        n = r.get("n_atoms") or r.get("atoms")
        return _tr("Système construit%s.") % (_tr(" : %s atomes") % n if n else "")
    if stage == "mmgbsa":
        g = r.get("mmgbsa") or {}
        if g:
            return (_tr("ΔH ≈ %.1f ± %.1f kcal/mol sur %d images — sans entropie, à ne comparer qu'à d'autres "
                    "ligands du même protocole.") % (g.get("dG_kcal", 0.0),
                                                    g.get("sem_kj", 0.0) / 4.184, g.get("frames", 0)))
        if r.get("mmgbsa_error"):
            return r["mmgbsa_error"]
    if stage == "production":
        rm = r.get("rmsd")
        if rm:
            try:
                return "RMSD final %.2f Å." % (float(rm[-1]) * 10.0)
            except Exception:
                pass
    return ""
