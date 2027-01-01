"""Panneau « MD » : OpenMM — dynamique classique, SMD (tirage), umbrella sampling, PMF (WHAM), minimisation.

Le système peut être une protéine seule, un complexe protéine + ligand, n'importe quel autre `.pdb` (acides nucléiques,
lipides, polysaccharides) ou le ligand seul en solution. Toutes les options sont modifiables ici, et chaque simulation
produit un code de calcul qui permet de la refaire à l'identique.
"""
import time
import traceback
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from lilian.chem import rdkit_bridge as rb
from lilian.engines import manager
from lilian.md import run as mdrun
from lilian.repro import code as repro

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
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



class CurveWidget(QWidget):
    """Tracé simple x/y avec axes légendés (force/distance, PMF, RMSD…)."""
    W0, H0 = 820, 460

    def __init__(self, xlabel: str = "", ylabel: str = ""):
        super().__init__()
        self.series: List[Dict] = []
        self.xlabel, self.ylabel = xlabel, ylabel
        self.setMinimumHeight(240)

    def set_series(self, series: List[Dict], xlabel: str = "", ylabel: str = ""):
        """series : [{x: [...], y: [...], color: (r,g,b), name: str, style: 'line'|'dots'}]"""
        self.series = [s for s in series if s.get("x") and s.get("y")]
        if xlabel:
            self.xlabel = xlabel
        if ylabel:
            self.ylabel = ylabel
        self.update()

    def draw(self, p: QPainter, w: int, h: int):
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(QRectF(0, 0, w, h), QColor("white"))
        left, right, top, bot = 72, 18, 20, 52
        p.setPen(QColor(70, 70, 70))
        p.drawLine(left, h - bot, w - right, h - bot)
        p.drawLine(left, top, left, h - bot)
        # Taille en pixels : en points, l'export 600 dpi donnait des caractères cinq fois trop grands et coupés.
        _f = QFont(self.font().family())
        _f.setPixelSize(12)
        p.setFont(_f)
        p.drawText(QRectF(left, h - 26, w - left - right, 16), Qt.AlignCenter, self.xlabel)
        p.save()
        p.translate(16, (top + h - bot) / 2)
        p.rotate(-90)
        p.drawText(QRectF(-140, -10, 280, 18), Qt.AlignCenter, self.ylabel)
        p.restore()
        if not self.series:
            p.drawText(QRectF(left, top, w - left - right, h - top - bot), Qt.AlignCenter,
                       _tr("Lance une simulation pour voir les courbes."))
            return
        xs = [v for s in self.series for v in s["x"]]
        ys = [v for s in self.series for v in s["y"] if v is not None]
        if not xs or not ys:
            return
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        if x1 - x0 < 1e-12:
            x1 = x0 + 1
        if y1 - y0 < 1e-12:
            y1 = y0 + 1
        fx = lambda v: left + (v - x0) / (x1 - x0) * (w - left - right)
        fy = lambda v: (h - bot) - (v - y0) / (y1 - y0) * (h - top - bot)
        for k in range(5):                                  # graduations
            vx = x0 + (x1 - x0) * k / 4
            vy = y0 + (y1 - y0) * k / 4
            p.setPen(QColor(70, 70, 70))
            p.drawLine(QPointF(fx(vx), h - bot), QPointF(fx(vx), h - bot + 4))
            p.drawText(QRectF(fx(vx) - 40, h - bot + 5, 80, 14), Qt.AlignCenter, f"{vx:.3g}")
            p.drawLine(QPointF(left - 4, fy(vy)), QPointF(left, fy(vy)))
            p.drawText(QRectF(left - 68, fy(vy) - 7, 62, 14), Qt.AlignRight | Qt.AlignVCenter, f"{vy:.3g}")
            p.setPen(QPen(QColor(235, 235, 235), 1))
            p.drawLine(QPointF(left, fy(vy)), QPointF(w - right, fy(vy)))
        for si, s in enumerate(self.series):
            col = QColor(*s.get("color", (30, 80, 190)))
            p.setPen(QPen(col, 1.8))
            if s.get("style") == "dots":
                p.setBrush(col)
                for vx, vy in zip(s["x"], s["y"]):
                    if vy is not None:
                        p.drawEllipse(QPointF(fx(vx), fy(vy)), 2.4, 2.4)
            else:
                path = None
                for vx, vy in zip(s["x"], s["y"]):
                    if vy is None:
                        path = None
                        continue
                    pt = QPointF(fx(vx), fy(vy))
                    if path is None:
                        path = QPainterPath(pt)
                    else:
                        path.lineTo(pt)
                        p.drawPath(path)
            if s.get("name"):
                p.setPen(col)
                p.drawText(QRectF(w - right - 190, top + 2 + si * 15, 185, 14), Qt.AlignRight, s["name"])

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p, self.width(), self.height())

    def save_png(self, path: str, dpi: int = 600) -> bool:
        k = max(1, int(round(6.5 * dpi / self.W0)))
        img = QImage(self.W0 * k, self.H0 * k, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        p = QPainter(img)
        p.scale(k, k)
        self.draw(p, self.W0, self.H0)
        p.end()
        return img.save(path, "PNG")


class MdThread(QThread):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)

    def __init__(self, workdir: Path, job: Dict):
        super().__init__()
        self.workdir, self.job, self._stop, self.holder = workdir, job, False, []

    def run(self):
        def on_log(line: str):
            if line.startswith("PROGRESS"):
                parts = line.split(None, 3)
                try:
                    self.progress.emit(int(parts[1]) / max(1, int(parts[2])), parts[3] if len(parts) > 3 else "")
                except (ValueError, IndexError):
                    pass
            else:
                self.log.emit(line)
        try:
            res = mdrun.run(self.workdir, self.job, on_log, lambda: self._stop, self.holder)
        except Exception:
            res = {"ok": False, "error": traceback.format_exc()}
        if self._stop:
            res = {"ok": False, "error": "Simulation arrêtée."}
        self.done.emit(res)

    def stop(self):
        self._stop = True
        for p in list(self.holder):
            try:
                p.terminate()
            except Exception:
                pass


MD_CSS = ""        # le thème de l'application (lilian/ui/theme.py) fournit tous les styles


def _duration(sec: float) -> str:
    """Durée en clair, arrondie à ce qu'on peut raisonnablement promettre."""
    sec = max(0.0, float(sec))
    if sec < 90:
        return "%d s" % int(sec)
    if sec < 5400:
        return "%d min" % round(sec / 60.0)
    h = sec / 3600.0
    return "%.0f h %02d" % (int(h), round((h - int(h)) * 60))


class MdPanel(QWidget):
    _staged = None            # fenêtre de conduite par étapes (créée au premier appel)
    _staged_dir = None        # dossier de travail COMMUN à toutes les étapes
    def __init__(self, get_mol: Callable, get_view: Callable, make_workdir: Callable,
                 on_result: Optional[Callable] = None, parent=None):
        super().__init__(parent)
        self.get_mol, self.get_view, self.make_workdir, self.on_result = get_mol, get_view, make_workdir, on_result
        self.thread: Optional[MdThread] = None
        self.result: Dict = {}
        self._cache: Dict = {}
        self._build()
        self._task_changed()

    # ------------------------------------------------------------ interface
        # La fenêtre pas à pas ne s'ouvre qu'une fois le panneau construit et réellement
        # utilisé : pendant la construction, personne n'a encore choisi quoi que ce soit.
        self._pret = True

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(4)
        self.setStyleSheet(MD_CSS)
        self.task = QComboBox()
        for key, label, _desc in mdrun.TASKS:
            self.task.addItem(label, key)
        self.task.currentIndexChanged.connect(self._task_changed)
        outer.addWidget(self.task)
        self.task_desc = QLabel("")
        self.task_desc.setWordWrap(True)
        self.task_desc.setStyleSheet("color:#3a3a45;font-size:11px;")
        outer.addWidget(self.task_desc)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        v = QVBoxLayout(holder)
        v.setContentsMargins(0, 0, 0, 0)

        # --- système
        g = QGroupBox("Système")
        f = QFormLayout(g)
        row = QHBoxLayout()
        self.pdb = QLineEdit()
        self.pdb.setPlaceholderText("fichier .pdb — protéine, acides nucléiques, lipides, polysaccharides… "
                                    "(laisser vide = ligand seul en solution)")
        b = QPushButton("…")
        b.clicked.connect(self._browse_pdb)
        row.addWidget(self.pdb, 1)
        row.addWidget(b)
        f.addRow("Structure", row)
        self.lig_editor = QCheckBox("Prendre le ligand dessiné dans l'éditeur")
        self.lig_editor.setChecked(True)
        self.lig_editor.toggled.connect(lambda on: self.lig_file.setEnabled(not on))
        row2 = QHBoxLayout()
        self.lig_file = QLineEdit()
        self.lig_file.setPlaceholderText("ou un .sdf / .mol de ligand")
        self.lig_file.setEnabled(False)
        b2 = QPushButton("…")
        b2.clicked.connect(self._browse_lig)
        row2.addWidget(self.lig_file, 1)
        row2.addWidget(b2)
        f.addRow(self.lig_editor)
        f.addRow("Ligand (fichier)", row2)
        self.no_ligand = QCheckBox("Aucun ligand (structure seule)")
        self.no_ligand.toggled.connect(lambda on: (self.lig_editor.setEnabled(not on),
                                                   self.lig_file.setEnabled(not on and not self.lig_editor.isChecked())))
        f.addRow(self.no_ligand)
        self.water = QCheckBox("Garder l'eau cristallographique")
        self.cofactors = QCheckBox("Garder les cofacteurs (hème, NAD…)")
        self.ph = QDoubleSpinBox(); self.ph.setRange(0, 14); self.ph.setValue(7.4); self.ph.setSingleStep(0.1)
        self.ff = QComboBox(); self.ff.addItems(mdrun.PROTEIN_FF)
        self.wat_model = QComboBox(); self.wat_model.addItems(mdrun.WATER_MODELS)
        self.lig_ff = QComboBox(); self.lig_ff.addItems(mdrun.LIGAND_FF)
        self.pad = QDoubleSpinBox(); self.pad.setRange(0.6, 3.0); self.pad.setValue(1.0); self.pad.setSuffix(" nm")
        self.shape = QComboBox()
        for lab, key in (("Dodécaèdre rhombique (≈ 29 % d'eau en moins)", "dodecahedron"),
                         ("Octaèdre tronqué (≈ 23 % en moins)", "octahedron"),
                         ("Cube", "cube")):
            self.shape.addItem(lab, key)
        self.shape.setToolTip("La forme de la boîte ne change pas la physique : elle change le nombre de molécules "
                              "d'eau nécessaires pour entourer le soluté de la même épaisseur de solvant. Moins "
                              "d'eau, moins de calcul à chaque pas.")
        self.ions = QDoubleSpinBox(); self.ions.setRange(0.0, 1.0); self.ions.setDecimals(3); self.ions.setValue(0.15)
        self.ions.setSuffix(" mol/L NaCl")
        f.addRow(self.water)
        f.addRow(self.cofactors)
        f.addRow("pH de protonation", self.ph)
        f.addRow("Champ de force", self.ff)
        f.addRow("Modèle d'eau", self.wat_model)
        f.addRow("Forme de la boîte", self.shape)
        f.addRow("Champ de force du ligand", self.lig_ff)
        note_ff = QLabel("Le ligand est paramétré par <b>OpenFF</b> (SMIRNOFF) via OpenFF Interchange. GAFF n'est pas "
                         "proposé : il exige AmberTools, qui n'a aucun binaire Windows. La MD de la structure "
                         "<b>seule</b> (protéine, acides nucléiques, lipides, polysaccharides) n'a besoin de rien de "
                         "tout cela.")
        note_ff.setWordWrap(True)
        note_ff.setTextFormat(Qt.RichText)
        f.addRow("", note_ff)
        f.addRow("Marge de boîte", self.pad)
        f.addRow("Sel", self.ions)
        v.addWidget(g)

        # --- intégration
        g2 = QGroupBox("Intégration")
        f2 = QFormLayout(g2)
        self.integ = QComboBox(); self.integ.addItems(mdrun.INTEGRATORS)
        self.dt = QDoubleSpinBox(); self.dt.setRange(0.5, 4.0); self.dt.setValue(2.0); self.dt.setSuffix(" fs")
        self.temp = QDoubleSpinBox(); self.temp.setRange(1, 1000); self.temp.setValue(300.0); self.temp.setSuffix(" K")
        self.fric = QDoubleSpinBox(); self.fric.setRange(0.01, 100); self.fric.setValue(1.0); self.fric.setSuffix(" /ps")
        self.press = QDoubleSpinBox(); self.press.setRange(0.1, 1000); self.press.setValue(1.0); self.press.setSuffix(" bar")
        self.cons = QComboBox(); self.cons.addItems(["HBonds", "AllBonds", "None"])
        self.cutoff = QDoubleSpinBox(); self.cutoff.setRange(0.6, 2.0); self.cutoff.setValue(1.0); self.cutoff.setSuffix(" nm")
        self.hmr = QCheckBox("Répartir la masse des hydrogènes (permet un pas plus long)")
        self.platform = QComboBox(); self.platform.addItems(mdrun.PLATFORMS)
        self.threads = QSpinBox(); self.threads.setRange(0, 128); self.threads.setValue(0)
        self.threads.setToolTip("0 = laisser OpenMM décider")
        self.seed = QLineEdit(); self.seed.setPlaceholderText("vide = aléatoire (notée dans le code)")
        for lab, wdg in (("Intégrateur", self.integ), ("Pas de temps", self.dt), ("Température", self.temp),
                         ("Friction", self.fric), ("Pression", self.press), ("Contraintes", self.cons),
                         ("Rayon de coupure", self.cutoff), ("", self.hmr), ("Plateforme", self.platform),
                         ("Fils (CPU)", self.threads), ("Graine", self.seed)):
            f2.addRow(lab, wdg) if lab else f2.addRow(wdg)
        v.addWidget(g2)

        # --- durées
        g3 = QGroupBox("Durées")
        f3 = QFormLayout(g3)
        self.minsteps = QSpinBox(); self.minsteps.setRange(0, 1000000); self.minsteps.setValue(5000)
        self.nvt = QDoubleSpinBox(); self.nvt.setRange(0, 100000); self.nvt.setValue(100.0); self.nvt.setSuffix(" ps")
        self.npt = QDoubleSpinBox(); self.npt.setRange(0, 100000); self.npt.setValue(200.0); self.npt.setSuffix(" ps")
        self.prod = QDoubleSpinBox(); self.prod.setRange(0.001, 10000); self.prod.setDecimals(3); self.prod.setValue(1.0)
        self.prod.setSuffix(" ns")
        self.report = QDoubleSpinBox(); self.report.setRange(0.1, 1000); self.report.setValue(10.0); self.report.setSuffix(" ps")
        f3.addRow("Minimisation (itérations)", self.minsteps)
        f3.addRow("Équilibrage NVT", self.nvt)
        f3.addRow("Équilibrage NPT", self.npt)
        f3.addRow("Production", self.prod)
        f3.addRow("Enregistrement", self.report)
        v.addWidget(g3)

        # --- SMD
        self.g_smd = QGroupBox("SMD — tirage à vitesse constante")
        f4 = QFormLayout(self.g_smd)
        self.g1 = QLineEdit("ligand")
        self.g1.setToolTip("« ligand », « protein », « backbone », ou des numéros de résidus séparés par des virgules")
        self.g2 = QLineEdit("protein")
        self.vel = QDoubleSpinBox(); self.vel.setRange(0.0001, 1.0); self.vel.setDecimals(4); self.vel.setValue(0.01)
        self.vel.setSuffix(" nm/ps")
        self.kspring = QDoubleSpinBox(); self.kspring.setRange(1, 100000); self.kspring.setValue(1000.0)
        self.kspring.setSuffix(" kJ/mol/nm²")
        self.pull = QDoubleSpinBox(); self.pull.setRange(0.1, 20.0); self.pull.setValue(3.0); self.pull.setSuffix(" nm")
        self.repeats = QSpinBox(); self.repeats.setRange(1, 50); self.repeats.setValue(1)
        self.repeats.setToolTip("Plusieurs tirages : travail moyen et estimation de Jarzynski")
        f4.addRow("Groupe tiré", self.g1)
        f4.addRow("Groupe de référence", self.g2)
        f4.addRow("Vitesse", self.vel)
        f4.addRow("Raideur du ressort", self.kspring)
        f4.addRow("Déplacement total", self.pull)
        f4.addRow("Nombre de tirages", self.repeats)
        v.addWidget(self.g_smd)

        # --- umbrella sampling / PMF
        self.g_us = QGroupBox("Umbrella sampling et PMF")
        f5 = QFormLayout(self.g_us)
        self.us_lo = QDoubleSpinBox(); self.us_lo.setRange(0.0, 20.0); self.us_lo.setValue(0.3); self.us_lo.setSuffix(" nm")
        self.us_hi = QDoubleSpinBox(); self.us_hi.setRange(0.1, 30.0); self.us_hi.setValue(3.0); self.us_hi.setSuffix(" nm")
        self.us_n = QSpinBox(); self.us_n.setRange(2, 200); self.us_n.setValue(28)
        self.us_k = QDoubleSpinBox(); self.us_k.setRange(1, 100000); self.us_k.setValue(1000.0)
        self.us_k.setSuffix(" kJ/mol/nm²")
        self.us_eq = QDoubleSpinBox(); self.us_eq.setRange(0, 10000); self.us_eq.setValue(100.0); self.us_eq.setSuffix(" ps")
        self.us_pr = QDoubleSpinBox(); self.us_pr.setRange(1, 100000); self.us_pr.setValue(500.0); self.us_pr.setSuffix(" ps")
        self.bins = QSpinBox(); self.bins.setRange(10, 1000); self.bins.setValue(100)
        f5.addRow("Coordonnée : minimum", self.us_lo)
        f5.addRow("Coordonnée : maximum", self.us_hi)
        f5.addRow("Nombre de fenêtres", self.us_n)
        f5.addRow("Raideur des fenêtres", self.us_k)
        f5.addRow("Équilibrage par fenêtre", self.us_eq)
        f5.addRow("Production par fenêtre", self.us_pr)
        f5.addRow("Classes du WHAM", self.bins)
        note = QLabel("Le recouvrement des histogrammes voisins est vérifié et affiché : un PMF calculé sur des "
                      "fenêtres qui ne se recouvrent pas n'a pas de sens, et Lilian le dit au lieu de le cacher.")
        note.setWordWrap(True)
        f5.addRow(note)
        v.addWidget(self.g_us)
        v.addStretch()
        scroll.setWidget(holder)
        self.opt_dialog = QDialog(self)
        self.opt_dialog.setWindowTitle("Dynamique moléculaire — options")
        self.opt_dialog.resize(620, 740)
        ov = QVBoxLayout(self.opt_dialog)
        ov.addWidget(scroll, 1)
        b_close = QPushButton("Fermer")
        b_close.clicked.connect(self.opt_dialog.accept)
        ov.addWidget(b_close)
        # dans le panneau : seulement la structure, le ligand et la durée de production
        quick = QFormLayout()
        quick.setContentsMargins(0, 0, 0, 0)
        self.pdb_quick = QLabel("aucune structure choisie")
        self.pdb_quick.setStyleSheet("color:#3a3a45;font-size:11px;")
        self.pdb.textChanged.connect(lambda s: self.pdb_quick.setText(
            ("structure : " + s.split("/")[-1].split("\\")[-1]) if s.strip() else _tr("ligand seul en solution")))
        b_pick = QPushButton("Choisir un .pdb…")
        b_pick.clicked.connect(self._browse_pdb)
        quick.addRow(b_pick)
        quick.addRow(self.pdb_quick)
        outer.addLayout(quick)

        # --- lancement
        row3 = QHBoxLayout()
        self.b_run = QPushButton("▶ Lancer")
        self.b_run.clicked.connect(self.start)
        self.b_report = QPushButton("Ouvrir le rapport")
        self.b_residus = QPushButton(_tr("Résidus sans modèle…"))
        self.b_residus.setToolTip(_tr(
            "Montre les résidus que le champ de force ne sait pas décrire, et permet de choisir\n"
            "lesquels retirer."))
        self.b_residus.setVisible(False)
        self.b_residus.clicked.connect(self._montrer_residus)
        self._residus_en_cause = []
        self.b_report.setEnabled(False)
        self.b_report.setToolTip("Page HTML autonome : courbes survolables, résumé chiffré, réglages et "
                                 "méthode. Elle s'ouvre dans n'importe quel navigateur, sans Lilian.")
        self.b_report.clicked.connect(self._open_report)
        self.b_stop = QPushButton("■ Stop")
        self.b_stop.setEnabled(False)
        self.b_stop.clicked.connect(self._stop)
        self.b_code = QPushButton("Code")
        self.b_code.clicked.connect(self._show_code)
        self.b_staged = QPushButton("Conduite par étapes…")
        self.b_staged.setToolTip("Ouvre une fenêtre plein écran où l'on lance une étape à la fois : "
                                 "préparation, minimisation, chauffage NVT, équilibrage NPT, production, "
                                 "MM-GBSA. Chaque étape reprend l'état laissé par la précédente, ce qui "
                                 "permet de vérifier avant de continuer.")
        self.b_staged.clicked.connect(self.open_staged)
        self.b_opts = QPushButton("⚙ Options…")
        self.b_opts.setToolTip("Système, champ de force, intégration, durées, SMD, umbrella sampling")
        self.b_opts.clicked.connect(lambda: (self.opt_dialog.show(), self.opt_dialog.raise_()))
        self.b_run.setObjectName("go")
        self.b_stop.setObjectName("stop")
        self.b_stop.setText("■")
        self.bar = QProgressBar(); self.bar.setRange(0, 1000)
        row3.addWidget(self.b_run, 1); row3.addWidget(self.b_stop); row3.addWidget(self.b_report)
        row3.addWidget(self.b_residus)
        row3.addWidget(self.b_opts)
        row3.addWidget(self.b_staged)
        row3.addWidget(self.b_code); row3.addWidget(self.bar, 1)
        outer.addLayout(row3)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        self.lbl.setObjectName("status")
        outer.addWidget(self.lbl)

        self.res_box = QGroupBox("Résultats")
        self.res_box.setObjectName("res")
        rl = QHBoxLayout(self.res_box)
        rl.setContentsMargins(6, 4, 6, 6)
        rl.setSpacing(4)
        self.res_dialog = QDialog(self)
        self.res_dialog.setWindowTitle("Dynamique moléculaire — résultats")
        self.res_dialog.resize(900, 620)
        self.tabs = QTabWidget()
        from lilian.ui.fichiers import PanneauFichiers
        self.files_tab = PanneauFichiers()
        self.logbox = QPlainTextEdit(); self.logbox.setReadOnly(True)
        self.logbox.setFont(QFont("Consolas", 8))
        self.tabs.addTab(self.logbox, "Journal")
        self.curve = CurveWidget("temps (ps)", "énergie (kJ/mol)")
        self.tabs.addTab(self.curve, "Courbes")
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Grandeur", "Valeur"])
        self.tabs.addTab(self.table, "Rapport")
        self.tabs.addTab(self.files_tab, "Files")
        dv = QVBoxLayout(self.res_dialog)
        dv.addWidget(self.tabs, 1)
        row4 = QHBoxLayout()
        b3 = QPushButton("Enregistrer la courbe (PNG 600 dpi)")
        b3.clicked.connect(self._save_png)
        b4 = QPushButton("Copier le rapport")
        b4.clicked.connect(self._copy)
        row4.addWidget(b3); row4.addWidget(b4); row4.addStretch()
        dv.addLayout(row4)
        self.boutons_onglets = {}
        for txt, tab in (("Courbes", 1), ("Rapport", 2), ("Journal", 0)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, k=tab: (self.tabs.setCurrentIndex(k), self.res_dialog.show(),
                                                      self.res_dialog.raise_()))
            rl.addWidget(b)
            self.boutons_onglets[txt] = b
        outer.addWidget(self.res_box)
        self.minilog = QPlainTextEdit()
        self.minilog.setReadOnly(True)
        self.minilog.setObjectName("journal")
        self.minilog.setMaximumHeight(72)
        outer.addWidget(self.minilog)
        outer.addStretch(1)

    def _task_changed(self):
        k = self.task.currentData()
        self.task_desc.setText(next(d for key, _l, d in mdrun.TASKS if key == k))
        pas_a_pas = k in mdrun.PAS_A_PAS_SEULEMENT
        # LES RÉGLAGES DU TIRAGE NE SONT PLUS ICI POUR CES TÂCHES : ils sont dans la fenêtre pas à
        # pas, sur l'étape à laquelle ils servent. Les laisser aux deux endroits obligeait à les
        # régler deux fois sans dire lequel faisait foi.
        self.g_smd.setVisible(k in ("smd", "us", "pmf") and not pas_a_pas)
        self.g_us.setVisible(k in ("us", "pmf") and not pas_a_pas)
        self.prod.setEnabled(k == "md")
        self.b_run.setVisible(not pas_a_pas)
        self.b_stop.setVisible(not pas_a_pas)
        if pas_a_pas:
            self.b_staged.setText(_tr("Conduire pas à pas…"))
            self.lbl.setText(_tr(
                "Cette tâche se mène pas à pas : chaque étape — préparation, minimisation, "
                "chauffage, équilibrage, puis l'étape propre à la tâche — se lance et se vérifie "
                "séparément. La fenêtre s'ouvre d'elle-même."))
        else:
            self.b_staged.setText(_tr("Conduite par étapes…"))
        # Et on ouvre la fenêtre, puisque c'est la seule façon de mener ces tâches. Pas pendant la
        # construction du panneau, où rien n'est encore en place et où personne n'a rien demandé.
        # Une fenêtre restée de la tâche précédente est jetée tout de suite, et pas seulement
        # quand on redemande une ouverture : sinon elle attend, périmée, qu'un chemin l'oublie.
        self._accorder_fenetre(k)
        if pas_a_pas and getattr(self, "_pret", False):
            self.open_staged()

    def _browse_pdb(self):
        f, _ = QFileDialog.getOpenFileName(self, _tr("Choisir une structure"), "", _tr("PDB (*.pdb *.ent);;Tous (*)"))
        if f:
            self.pdb.setText(f)

    def _browse_lig(self):
        f, _ = QFileDialog.getOpenFileName(self, _tr("Choisir un ligand"), "", _tr("SDF/MOL (*.sdf *.mol);;Tous (*)"))
        if f:
            self.lig_file.setText(f)
            self.lig_editor.setChecked(False)

    # ------------------------------------------------------------ réglages
    def settings(self, ligand_path: str = "") -> mdrun.MdSettings:
        return mdrun.MdSettings(
            task=self.task.currentData(), pdb=self.pdb.text().strip(), ligand_sdf=ligand_path,
            ligand_from_editor=self.lig_editor.isChecked(), keep_water=self.water.isChecked(),
            keep_cofactors=self.cofactors.isChecked(), ph=self.ph.value(), protein_ff=self.ff.currentText(),
            water_model=self.wat_model.currentText(), ligand_ff=self.lig_ff.currentText(),
            box_padding=self.pad.value(), box_shape=self.shape.currentData(),
            ion_concentration=self.ions.value(),
            integrator=self.integ.currentText(), timestep_fs=self.dt.value(), temperature=self.temp.value(),
            friction=self.fric.value(), pressure_bar=self.press.value(), constraints=self.cons.currentText(),
            nonbonded_cutoff=self.cutoff.value(), hydrogen_mass_repartition=self.hmr.isChecked(),
            minimize_steps=self.minsteps.value(), nvt_ps=self.nvt.value(), npt_ps=self.npt.value(),
            production_ns=self.prod.value(), report_ps=self.report.value(),
            seed=int(self.seed.text()) if self.seed.text().strip().isdigit() else 0,
            platform=self.platform.currentText(), threads=self.threads.value(),
            smd_group1=self.g1.text().strip() or "ligand", smd_group2=self.g2.text().strip() or "protein",
            smd_velocity=self.vel.value(), smd_spring=self.kspring.value(), smd_distance=self.pull.value(),
            smd_repeats=self.repeats.value(),
            us_min=self.us_lo.value(), us_max=self.us_hi.value(), us_windows=self.us_n.value(),
            us_spring=self.us_k.value(), us_equil_ps=self.us_eq.value(), us_prod_ps=self.us_pr.value(),
            wham_bins=self.bins.value())

    def apply_code(self, text: str):
        p = repro.decode(text)
        o = p.get("md_options", {})
        i = self.task.findData(p.get("task", "md"))
        if i >= 0:
            self.task.setCurrentIndex(i)
        if o.get("pdb"):
            self.pdb.setText(o["pdb"])
        for key, wdg in (("ph", self.ph), ("box_padding", self.pad), ("ion_concentration", self.ions),
                         ("timestep_fs", self.dt), ("temperature", self.temp), ("friction", self.fric),
                         ("pressure_bar", self.press), ("nonbonded_cutoff", self.cutoff),
                         ("nvt_ps", self.nvt), ("npt_ps", self.npt), ("production_ns", self.prod),
                         ("smd_velocity", self.vel), ("smd_spring", self.kspring), ("smd_distance", self.pull),
                         ("us_min", self.us_lo), ("us_max", self.us_hi), ("us_spring", self.us_k),
                         ("us_equil_ps", self.us_eq), ("us_prod_ps", self.us_pr)):
            if key in o:
                wdg.setValue(float(o[key]))
        for key, wdg in (("minimize_steps", self.minsteps), ("us_windows", self.us_n), ("wham_bins", self.bins),
                         ("smd_repeats", self.repeats)):
            if key in o:
                wdg.setValue(int(o[key]))
        for key, wdg in (("protein_ff", self.ff), ("water_model", self.wat_model), ("ligand_ff", self.lig_ff),
                         ("integrator", self.integ), ("constraints", self.cons)):
            if key in o:
                wdg.setCurrentText(str(o[key]))
        for key, wdg in (("smd_group1", self.g1), ("smd_group2", self.g2)):
            if key in o:
                wdg.setText(str(o[key]))
        if o.get("seed"):
            self.seed.setText(str(o["seed"]))
        self._task_changed()
        return p

    def _log_line(self, line: str):
        """Journal complet dans la fenêtre des résultats, dernières lignes dans le petit journal du panneau."""
        line = _tr_journal(line)
        self.logbox.appendPlainText(line)
        self.minilog.appendPlainText(line)
        if self.minilog.blockCount() > 400:              # le petit journal ne garde que la fin
            from PySide6.QtGui import QTextCursor
            self.minilog.setPlainText("\n".join(self.minilog.toPlainText().splitlines()[-120:]))
            self.minilog.moveCursor(QTextCursor.End)

    def _show_code(self):
        """Montre le code dans une fenêtre faite pour un texte long et sans espaces.

        Une boîte de message ne replie qu'aux espaces : le code, qui n'en a aucun, était coupé à
        la largeur de la boîte, et l'on n'en voyait jamais la fin.
        """
        from lilian.ui import code_dialog
        s = self.settings("ligand.sdf" if not self.no_ligand.isChecked() else "")
        code_dialog.montrer(
            self, repro.encode_md(s.__dict__), _tr("Calculation code"),
            _tr("This code plus the starting structure is enough to run exactly this simulation "
                "again. Paste it into the Reproducibility tab."))

    # ------------------------------------------------------------ exécution
    def _ligand_path(self, workdir: Path) -> str:
        if self.no_ligand.isChecked():
            return ""
        if not self.lig_editor.isChecked():
            return self.lig_file.text().strip()
        m = self.get_mol()
        if not m.atoms:
            return ""
        if not rb.HAS_RDKIT:
            QMessageBox.information(self, "MD", "RDKit est nécessaire pour exporter le ligand de l'éditeur.")
            return ""
        from lilian.chem import edit
        if m.no_h:
            edit.add_all_h(m)
            m.changed("topo")
        p = workdir / "ligand_input.sdf"
        rb.save_sdf(m, p)
        return str(p)

    def start(self):
        if self.thread and self.thread.isRunning():
            return
        # On IMPORTE vraiment les modules au lieu de regarder si leur dossier existe : « OpenMM introuvable »
        # était annoncé alors que le paquet était bien installé mais ne se chargeait pas (DLL non trouvées).
        # Le message dit maintenant ce qui s'est réellement passé.
        need = ["openmm", "pdbfixer"] + ([] if self.no_ligand.isChecked() else ["openff.toolkit"])
        self.lbl.setText("Vérification des moteurs…")
        QApplication.processEvents()
        probe = manager.probe_modules(need)
        bad = {n: e for n, e in probe.items() if e}
        self.lbl.setText("Prêt.")
        if bad:
            detail = "\n".join(_tr("• %s : %s") % (n, e) for n, e in bad.items())
            # Si l'échec vient du chargement des bibliothèques, Windows ne dit pas lesquelles manquent. On
            # joint donc le relevé : où se trouve la bibliothèque d'OpenMM, et quels dossiers ont été cherchés.
            extra = ""
            if any("DLL" in e or "dynamic" in e or "shared" in e for e in bad.values()):
                extra = _tr("\n\nRelevé des bibliothèques :\n") + manager.dll_report()
            QMessageBox.information(self, "MD", _tr("La dynamique moléculaire ne peut pas démarrer : ces modules ne "
                                                "se chargent pas dans l'environnement des moteurs.\n\n") + detail +
                                    extra + "\n\nInfo → Moteurs → Vérifier donne le détail complet.")
            return
        workdir = Path(self.make_workdir("md_" + self.task.currentData(), {}))
        lig = self._ligand_path(workdir)
        s = self.settings(lig)
        if not s.pdb and not lig:
            QMessageBox.information(self, "MD", "Indique une structure .pdb, ou dessine un ligand à simuler seul.")
            return
        self._appliquer_retraits(s)
        job = mdrun.build_job(s)
        code = repro.encode_md(job["settings"])
        self._cache = {"job": job, "code": code, "workdir": workdir, "settings": s}
        self.logbox.clear()
        self.logbox.appendPlainText(_tr("Code de calcul : ") + code + "\n")
        self.tabs.setCurrentIndex(0)
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        self.bar.setRange(0, 0)
        self.lbl.setText(_tr("Simulation en cours… (dossier : ") + str(workdir) + ")")
        self.t0 = time.time()
        self._last_params = dict(job.get("settings") or job)      # réglages, pour le rapport final
        self._last_dir = str(workdir)
        self.thread = MdThread(workdir, job)
        self.thread.log.connect(self._log_line)
        self.thread.progress.connect(self._progress)
        self.thread.done.connect(self._finished)
        self.thread.start()

    def _dossier_etapes(self) -> Path:
        """Le dossier de la conduite pas à pas, REPRIS d'une fois sur l'autre.

        Un nouveau dossier horodaté était créé à chaque ouverture de la fenêtre. Les étapes d'une même
        séance se retrouvaient donc bien ensemble, mais fermer Lilian jetait tout : rouvrir le projet
        le lendemain repartait d'un dossier vide, et un chauffage de vingt-sept minutes était à refaire.
        On garde maintenant le MÊME dossier tant qu'il existe, dans le projet — où il survit à la
        fermeture comme au redémarrage.
        """
        # LE DOSSIER CHOISI PAR L'UTILISATEUR L'EMPORTE. La reprise ne regardait que les dossiers
        # du projet. Rouvrir seulement le fichier .pdb le lendemain, sans projet, et désigner le même
        # dossier de résultats ne retrouvait donc rien : les étapes étaient pourtant là, à l'endroit
        # exact qu'on venait d'indiquer. On le regarde en premier.
        choisi = ""
        try:
            choisi = (self._staged.out.text().strip() if getattr(self, "_staged", None) else "")
        except Exception:
            choisi = ""
        if choisi:
            d = Path(choisi) / "etapes"
            d.mkdir(parents=True, exist_ok=True)
            return d
        garde = Path(self.make_workdir("md_etapes", {}))
        try:
            racine = garde.parent
            anciens = sorted((d for d in racine.glob("*_md_etapes")
                              if d.is_dir() and (d / "system.xml").exists()),
                             key=lambda d: d.stat().st_mtime, reverse=True)
            if anciens:
                import shutil
                if not any(garde.iterdir()):
                    shutil.rmtree(garde, ignore_errors=True)   # le dossier neuf qu'on vient de créer
                return anciens[0]
        except Exception:
            pass
        return garde

    def _dossier_change(self):
        """L'utilisateur a désigné un autre dossier de résultats : on y cherche les étapes faites."""
        if not getattr(self, "_staged", None):
            return
        self._staged_dir = self._dossier_etapes()
        self._staged.console.appendPlainText(_tr("Dossier de travail : %s") % self._staged_dir)
        # LES RÉGLAGES SONT REPRIS AVANT LES ÉTAPES, et non après : une étape n'est « déjà
        # franchie » que par rapport à des réglages donnés. Les marquer d'abord les ferait comparer
        # aux réglages par défaut, c'est-à-dire les déclarer aussitôt périmées.
        repris = self._reprendre_reglages()
        if repris:
            self._staged.console.appendPlainText(
                _tr("Réglages du calcul repris depuis le dossier (%d valeurs).") % repris)
        faites = self._etapes_faites()
        if faites:
            self._staged.console.appendPlainText(
                _tr("Étapes déjà franchies dans ce dossier : %s") % ", ".join(faites))
            self._staged.marquer_faites(faites)

    def _etapes_faites(self):
        import json
        f = Path(self._staged_dir) / "etapes_faites.json"
        try:
            return list(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            return []

    def _garder_reglages(self, reglages):
        """Écrit les réglages du calcul dans le dossier de travail, pour pouvoir les reprendre."""
        import json
        try:
            d = Path(self._staged_dir)
            d.mkdir(parents=True, exist_ok=True)
            brut = dict(reglages) if isinstance(reglages, dict) else dict(vars(reglages))
            brut.pop("stage", None)         # l'étape change à chaque lancement : elle n'en fait pas partie
            (d / "reglages.json").write_text(json.dumps(brut, default=str, indent=1),
                                             encoding="utf-8")
        except Exception:
            pass                            # ne jamais empêcher un calcul de partir pour cela

    def _reprendre_reglages(self) -> int:
        """Remet dans la fenêtre les réglages du calcul trouvé dans ce dossier.

        Sans cela, rouvrir un dossier affichait les réglages par défaut : les étapes déjà franchies
        passaient aussitôt en « à refaire », avec un point d'exclamation accusant l'utilisateur
        d'avoir changé les réglages — alors que c'est le logiciel qui les avait oubliés.
        """
        import json
        from lilian.md.run import MdSettings
        fen = getattr(self, "_staged", None)
        if fen is None:
            return 0
        try:
            brut = json.loads((Path(self._staged_dir) / "reglages.json").read_text(encoding="utf-8"))
        except Exception:
            return 0
        s = MdSettings()
        for k, v in brut.items():
            if hasattr(s, k):
                attendu = type(getattr(s, k))
                try:
                    setattr(s, k, attendu(v) if attendu in (int, float, bool, str) else v)
                except (TypeError, ValueError):
                    setattr(s, k, v)
        return fen.appliquer_reglages(s)

    def _graine_du_dossier(self) -> int:
        """La graine de ce dossier de travail : relue si elle existe, tirée et gardée sinon."""
        import random
        chemin = Path(self._staged_dir) / "graine.txt"
        try:
            return int(chemin.read_text(encoding="utf-8").strip())
        except Exception:
            pass
        graine = random.randint(1, 2_000_000_000)
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(str(graine), encoding="utf-8")
        except Exception:
            pass                       # sans écriture, on reste au moins cohérent dans la session
        return graine

    def _accorder_fenetre(self, voulue: str):
        """Jette la fenêtre pas à pas si elle ne correspond plus à la tâche demandée.

        Une fenêtre gardée telle quelle montre les étapes de la tâche précédente. Le contrôle est
        fait ICI, à un seul endroit, et appelé aussi bien au changement de tâche qu'à l'ouverture :
        le posséder à un seul endroit est ce qui empêche qu'un troisième chemin l'oublie — et c'est
        exactement ainsi que le défaut était né, le menu « dynamique classique » ouvrant la fenêtre
        sans jamais remettre la tâche.
        """
        fen = getattr(self, "_staged", None)
        if fen is None:
            return
        try:
            depassee = getattr(fen, "task", "md") != voulue
        except RuntimeError:               # fenêtre déjà détruite côté Qt
            self._staged = None
            return
        if not depassee:
            return
        try:
            if fen.isVisible():
                fen.close()
            fen.deleteLater()
        except RuntimeError:
            pass
        self._staged = None

    def open_staged(self):
        """Ouvre la conduite pas à pas, en plein écran. Les étapes partagent UN SEUL dossier de travail :
        c'est ce qui permet à chacune de reprendre l'état laissé par la précédente."""
        from lilian.ui.md_window import MdWindow
        voulue = self.task.currentData() or "md"
        self._accorder_fenetre(voulue)
        if getattr(self, "_staged", None) is None:
            self._staged = MdWindow(self, self._run_stage, get_mol=self.get_mol, task=voulue)
            self._staged_dir = self._dossier_etapes()
            # Changer de dossier de résultats doit faire reprendre les étapes qui s'y trouvent :
            # c'est le geste exact de quelqu'un qui revient le lendemain sur un calcul en cours.
            self._staged.out.editingFinished.connect(self._dossier_change)
            # `editingFinished` ne vient pas d'un `setText()` : sans cette seconde liaison, choisir
            # le dossier au bouton « Parcourir… » n'annonçait pas les étapes déjà franchies qui s'y
            # trouvent, alors que c'est le geste de quelqu'un qui revient sur un calcul en cours.
            self._staged.out.textChanged.connect(lambda _s: self._dossier_change())
            self._staged.console.appendPlainText(_tr("Dossier de travail : %s") % self._staged_dir)
            faites = self._etapes_faites()
            if faites:
                self._staged.console.appendPlainText(
                    _tr("Étapes déjà faites dans ce dossier : %s. Les suivantes reprendront l'état laissé.")
                    % ", ".join(faites))
                try:
                    self._staged.marquer_faites(faites)
                except Exception:
                    pass
        # Reprendre la structure du panneau À CHAQUE OUVERTURE, et non à la seule création : sinon,
        # choisir un PDB dans le panneau puis rouvrir la conduite par étapes laissait l'ancien champ.
        here = self.pdb.text().strip()
        if here and not self._staged.pdb.text().strip():
            self._staged.pdb.setText(here)
        self._staged.show()
        self._staged.raise_()
        self._staged.activateWindow()

    def _run_stage(self, settings, stage, on_log, on_progress, on_done):
        """Lance UNE étape dans le dossier commun, avec le même fil d'exécution que le mode d'un bloc."""
        if self.thread and self.thread.isRunning():
            on_done({"error": "une simulation est déjà en cours"})
            return
        # LE DOSSIER EST RÉSOLU ICI, AU LANCEMENT, ET NON À L'OUVERTURE DE LA FENÊTRE.
        #
        # Il ne l'était qu'une fois, puis sur « editingFinished » du champ. Or `setText()` — ce que
        # fait le bouton « Parcourir… », c'est-à-dire le geste normal — n'émet PAS ce signal. Choisir
        # un dossier au bouton laissait donc le dossier de travail sur le dossier temporaire calculé
        # à l'ouverture : la production s'y déroulait entièrement, et le dossier désigné restait
        # vide. Des heures de calcul écrites à un endroit que personne ne regarde, et un « résultat »
        # introuvable à la réouverture. Relire le champ au moment du lancement rend le choix
        # certain, quelle que soit la façon dont il a été fait : saisi, collé, ou pris au bouton.
        self._staged_dir = self._dossier_etapes()
        on_log(_tr("Dossier de travail : %s") % self._staged_dir)
        lig = self._ligand_path(self._staged_dir) if settings.ligand_from_editor else settings.ligand_sdf
        settings.ligand_sdf = lig or ""
        # UNE GRAINE AUTOMATIQUE EST TIRÉE UNE FOIS POUR TOUT LE CALCUL, PAS À CHAQUE ÉTAPE.
        #
        # Avec « graine = 0 », `build_job` en tire une au hasard. Conduite pas à pas, chaque étape en
        # recevait donc une différente : les étapes d'un même calcul ne se suivaient plus, et aucun
        # des codes inscrits ne décrivait l'ensemble — alors que c'est précisément ce à quoi un code
        # sert. Elle est donc tirée à la première étape et gardée dans le dossier de travail, où la
        # suite du calcul la retrouve, même après avoir quitté le logiciel.
        if not getattr(settings, "seed", 0):
            settings.seed = self._graine_du_dossier()
        self._appliquer_retraits(settings)
        job = mdrun.build_job(settings)
        code = repro.encode_md(job["settings"])
        self._garder_reglages(job["settings"])
        on_log(_tr("Code de calcul : ") + code)
        self.thread = MdThread(self._staged_dir, job)
        self.thread.log.connect(on_log)
        self.thread.progress.connect(on_progress)
        self.thread.done.connect(on_done)
        # UNE ÉTAPE TERMINÉE S'ENREGISTRE COMME RÉSULTAT.
        #
        # Seul le mode « d'un coup » appelait `on_result` : conduire la dynamique par étapes — la
        # seule façon raisonnable de mener une production de plusieurs heures — ne laissait aucune
        # entrée dans la liste des résultats. Les fichiers étaient sur le disque, mais rien dans
        # Lilian ne s'y rapportait : rouvrir le projet ne montrait rien, et le dossier lui-même
        # n'était plus retrouvable. Chaque étape réussie est donc inscrite, avec son code de
        # reproductibilité et son dossier.
        self.thread.done.connect(
            lambda res, s=stage, j=job, c=code, d=self._staged_dir: self._noter_etape(res, s, j, c, d))
        self.thread.start()

    def _cumuler_rapport(self, workdir, report) -> dict:
        """Accumule les rapports des étapes dans un seul fichier du dossier de travail.

        Chaque étape écrit son propre `result.json`, et la suivante l'écrase : l'analyse produit les
        courbes, le MM-GBSA l'énergie, et aucun des deux fichiers ne contient les deux. Le rapport
        final, lui, doit porter l'ensemble — c'est tout son objet.
        """
        import json
        f = Path(workdir) / "rapport_md.json"
        cumul = {}
        try:
            cumul = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            pass
        cumul.update({k: v for k, v in dict(report or {}).items() if v is not None})
        try:
            f.write_text(json.dumps(cumul, default=str), encoding="utf-8")
        except Exception:
            pass
        return cumul

    def _ecrire_rapport(self, workdir, report, reglages, montrer: bool = False):
        """Écrit la page HTML du rapport, et l'ouvre en grand si on le demande."""
        from lilian.md import rapport_html
        cumul = self._cumuler_rapport(workdir, report)
        brut = dict(reglages) if isinstance(reglages, dict) else dict(vars(reglages or object()))
        sous = []
        if brut.get("pdb"):
            sous.append("Structure: %s" % Path(str(brut["pdb"])).name)
        if cumul.get("frames"):
            sous.append("%d frames analysed" % int(cumul["frames"]))
        if brut.get("production_ns"):
            sous.append("%g ns production" % float(brut["production_ns"]))
        chemin = ""
        try:
            chemin = rapport_html.ecrire(Path(workdir) / "md_report.html", cumul, brut,
                                         sous_titre=" \u00b7 ".join(sous))
            if self._staged is not None:
                self._staged.console.appendPlainText(_tr("Rapport final écrit : %s") % chemin)
        except Exception as e:
            if self._staged is not None:
                self._staged.console.appendPlainText(
                    _tr("Rapport final non écrit (%s)") % tr_erreur(e))
        if montrer:
            try:
                from lilian.md import rapport_html as RH
                from lilian.ui.md_rapport import RapportMd
                fen = RapportMd(self._staged or self, RH.construire(cumul, brut),
                                dossier=str(workdir), html_path=chemin)
                fen.show()
                self._rapport_fenetre = fen        # sinon Python la ramasse aussitôt
            except Exception as e:
                if self._staged is not None:
                    self._staged.console.appendPlainText(
                        _tr("Fenêtre de rapport indisponible (%s)") % tr_erreur(e))

    def _noter_etape(self, res, stage, job, code, workdir):
        """Inscrit une étape réussie dans la liste des résultats."""
        if not res or not res.get("ok") or not self.on_result:
            return
        rep = res.get("report") or {}
        # LE RAPPORT FINAL : écrit dès l'analyse, complété par le MM-GBSA, et montré en grand à la
        # fin. C'est le moment où l'on regarde un calcul : il est fini, et les courbes ont besoin de
        # toute la place.
        if stage in ("analysis", "mmgbsa", "production"):
            reglages = job.get("settings") if isinstance(job, dict) else job
            self._ecrire_rapport(workdir, rep, reglages, montrer=(stage == "mmgbsa"))
        resume = {k: rep.get(k) for k in ("atoms_solvated", "energy_after_min") if rep.get(k) is not None}
        fichiers = rep.get("fichiers") or []
        if fichiers:
            resume["fichiers"] = len(fichiers)
        try:
            # Le titre nomme le CALCUL et jusqu'où il est allé, et non la seule dernière étape :
            # c'est ce qu'on lit dans la liste des résultats pour savoir ce qu'on rouvre.
            libelle = dict((k, l) for k, l, _d in mdrun.stages_de(getattr(job["settings"],
                                                                         "task", "md")))
            self.on_result("md", _tr("Dynamique OpenMM — jusqu'à « %s »")
                           % _tr(libelle.get(stage, stage)),
                           job["settings"], resume, code, str(workdir))
        except Exception as e:                      # l'enregistrement ne doit jamais coûter l'étape
            try:
                self._staged.console.appendPlainText(
                    _tr("Résultat non inscrit dans le projet : %s") % tr_erreur(e))
            except Exception:
                pass

    def _accorder_onglet_courbes(self, visible: bool):
        """Montre ou retire la page « Courbes » selon que la tâche en a une à montrer."""
        try:
            i = self.tabs.indexOf(self.curve)
            if visible and i < 0:
                self.tabs.insertTab(1, self.curve, _tr("Courbes"))
            elif not visible and i >= 0:
                self.tabs.removeTab(i)
            b = getattr(self, "boutons_onglets", {}).get("Courbes")
            if b is not None:
                b.setVisible(bool(visible))
        except Exception:
            pass

    def _open_report(self):
        import webbrowser
        from PySide6.QtWidgets import QMessageBox
        page = getattr(self, "_report", "") or self._retrouver_le_rapport(
            getattr(self, "_last_dir", "") or "")
        if page and Path(page).exists():
            webbrowser.open(Path(page).as_uri())
            return
        # UN BOUTON QUI NE FAIT RIEN EST PIRE QU'UN BOUTON ABSENT : il laisse croire que la page
        # a été ouverte quelque part, et on la cherche.
        QMessageBox.information(
            self, _tr("Rapport de dynamique"),
            _tr("La page du rapport n'a pas été retrouvée dans le dossier de ce calcul. Les "
                "fichiers de la trajectoire, eux, y sont toujours : relancer l'étape d'analyse "
                "la réécrit."))

    def _progress(self, f: float, text: str):
        # Temps restant estimé : une dynamique dure des heures, et une barre sans échéance n'aide pas à
        # décider si on attend ou si on part. L'estimation part de la vitesse moyenne depuis le début ; elle
        # est donc grossière au départ et se resserre ensuite, ce que le libellé dit franchement.
        try:
            done = max(0.0, min(1.0, float(f)))
            el = time.time() - self.t0
            if done > 0.02 and el > 20:
                left = el * (1.0 - done) / done
                text = "%s — reste environ %s" % (text, _duration(left))
        except Exception:
            pass
        self.bar.setRange(0, 1000)
        self.bar.setValue(int(max(0.0, min(1.0, f)) * 1000))
        self.lbl.setText(text)

    def _stop(self):
        if self.thread:
            self.thread.stop()

    # ------------------------------------------------------------ résultats
    def reset_panel(self) -> bool:
        """Remet le panneau à neuf quand on le referme : les résultats sont déjà enregistrés dans l'onglet
        « Résultats » de la session, et rouvrir le panneau doit offrir une page blanche prête pour un nouveau
        calcul. Renvoie False si un calcul tourne — dans ce cas on ne touche à rien."""
        if self.thread and self.thread.isRunning():
            return False
        self.result = {}
        self.logbox.clear()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.lbl.setText("Prêt.")
        return True

    def restore(self, record: dict) -> str:
        """Rouvre une dynamique déjà faite : les courbes, le rapport, les étapes franchies.

        `t0` est remis à l'heure du calcul et non à maintenant : sans cela, la « durée réelle »
        affichée serait le temps écoulé depuis la réouverture, c'est-à-dire zéro.
        """
        import time as _t
        from lilian.ui import relire

        def avant(res):
            self._last_params = relire.parametres(record)
            self._last_dir = (record or {}).get("folder") or ""
            self.t0 = _t.time() - float(res.get("elapsed_s") or 0.0)
            self.logbox.clear()
            self.logbox.appendPlainText(_tr("Résultat rouvert depuis %s") % self._last_dir)
            journal = relire.dossier_du_resultat(record, relire.projet_de(self))[0]
            if journal is not None and (journal / "journal.txt").exists():
                try:
                    self.logbox.appendPlainText("\n" + (journal / "journal.txt").read_text(
                        encoding="utf-8", errors="replace")[-20000:])
                except Exception:
                    pass

        pourquoi = relire.rejouer(self, record, avant)
        if not pourquoi:
            self._rouvrir_comme_a_la_fin(record)
        return pourquoi

    def _rouvrir_comme_a_la_fin(self, record):
        """Rouvre une dynamique finie comme elle s'était terminée : le rapport, et la conduite.

        POURQUOI PAS LES ONGLETS DE RÉSULTAT. Rouvrir un calcul montrait une fenêtre d'onglets dont
        la page « Courbes » était vide : les séries ne sont reconstruites que par le chemin de fin
        de calcul, et une relecture n'y passe pas. Le lecteur tombait donc sur un graphique blanc
        et concluait que son calcul était perdu — alors que la page HTML du rapport, elle, était
        intacte sur le disque, avec toutes ses courbes.

        Un double-clic sur un résultat veut dire « montre-moi celui-là ». Ce qu'il y a à montrer,
        c'est le rapport final et la frise des étapes franchies, c'est-à-dire exactement l'écran
        sur lequel le calcul s'était arrêté.
        """
        dossier = (record or {}).get("folder") or getattr(self, "_last_dir", "") or ""
        self._retrouver_le_rapport(dossier)
        try:
            self.open_staged()
        except Exception:
            pass
        self._open_report()

    def _retrouver_le_rapport(self, dossier) -> str:
        """Retrouve `md_report.html` sur le disque et le rend rouvrable.

        Le chemin du rapport ne vivait qu'en mémoire : fermer la page, ou simplement rouvrir le
        logiciel, et il n'existait plus aucun moyen de la retrouver — alors que le fichier n'avait
        pas bougé du dossier de travail.
        """
        from pathlib import Path as _P
        # LA PAGE DU DOSSIER PASSE AVANT CELLE QU'ON A EN MÉMOIRE.
        #
        # `_report` pouvait désigner une page écrite plus tôt, avec moins de données que celle que
        # l'étape d'analyse a déposée depuis dans le dossier. Faire confiance au souvenir plutôt
        # qu'au disque revenait à ouvrir la plus pauvre des deux.
        if dossier:
            page = _P(str(dossier)) / "md_report.html"
            if page.exists():
                self._report = str(page)
                try:
                    self.b_report.setEnabled(True)
                except Exception:
                    pass
                return str(page)
        if getattr(self, "_report", None) and _P(str(self._report)).exists():
            return str(self._report)
        if not dossier:
            return ""
        page = _P(str(dossier)) / "md_report.html"
        if not page.exists():
            trouves = sorted(_P(str(dossier)).rglob("md_report.html"))
            page = trouves[0] if trouves else None
        if page is None or not page.exists():
            return ""
        self._report = str(page)
        try:
            self.b_report.setEnabled(True)
        except Exception:
            pass
        return str(page)

    def _poser_fichiers(self, res, record=None):
        """Remplit l'onglet Files depuis le dossier du calcul."""
        f = getattr(self, "files_tab", None)
        if f is None:
            return
        d = (res or {}).get("dir") or getattr(self, "_last_dir", "") or (record or {}).get("folder", "")
        try:
            f.poser(d, record or {"title": "", "kind": "md",
                                  "params": getattr(self, "_last_params", {}),
                                  "code": (res or {}).get("code", "")}, res)
        except Exception:
            pass

    def _appliquer_retraits(self, s):
        """Porte dans les réglages les résidus que le chercheur a décidé de retirer.

        Un seul endroit pour les deux chemins de lancement — la course complète et le pas à pas —
        sans quoi la décision prise dans la fenêtre ne serait suivie que dans l'un des deux.
        """
        cles = list(getattr(self, "_residus_retires", []) or [])
        if cles:
            s.residus_retires = cles
        return cles

    def _montrer_residus(self):
        """Montre les résidus non paramétrés et applique la décision du chercheur."""
        from lilian.ui.md_residus import ResidusSansModele
        if not self._residus_en_cause:
            return
        d = ResidusSansModele(self, self._residus_en_cause)
        if d.exec() != d.Accepted:
            return
        cles = d.a_retirer()
        self._residus_retires = list(cles)
        if not cles:
            self.logbox.appendPlainText(_tr(
                "Aucun résidu retiré : la construction s'arrêtera de nouveau sur eux."))
            return
        self.logbox.appendPlainText(_tr(
            "%d résidu(s) seront retirés du système au prochain lancement.") % len(cles))
        self.b_residus.setVisible(False)

    def _finished(self, res: Dict):
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.result = res
        if not res.get("ok"):
            self.lbl.setText("⚠ " + mdrun.explain(res.get("error")))
            self.logbox.appendPlainText("\n" + _tr("ERREUR :") + "\n" + tr_erreur(res.get("error")))
            # UN ÉCHEC SUR UN RÉSIDU NON PARAMÉTRÉ N'EST PAS UNE IMPASSE.
            #
            # « No template found » laissait le chercheur devant un calcul mort, sans savoir sur
            # quel résidu ni quoi en faire. On lui montre lesquels et on lui laisse la main.
            self._residus_en_cause = list((res.get("report") or {}).get("residus_sans_modele") or [])
            if self._residus_en_cause:
                self.b_residus.setVisible(True)
                self.b_residus.setEnabled(True)
                self.logbox.appendPlainText(_tr(
                    "\n%d résidu(s) n'ont pas de modèle dans le champ de force. "
                    "Utilisez « Résidus sans modèle… » pour les voir et décider.")
                    % len(self._residus_en_cause))
            return
        # Rapport HTML autonome : un dossier de .dcd et de .csv ne se relit pas six mois plus tard.
        #
        # UN SEUL FICHIER, ET C'EST CELUI QUE L'ANALYSE A ÉCRIT.
        #
        # Deux pages étaient produites pour la même simulation, au même endroit : `md_report.html`
        # par l'étape d'analyse, avec le rapport CUMULÉ de toutes les étapes — donc les courbes —
        # et `rapport.html` ici, avec le seul résultat de la dernière étape, donc sans elles. Le
        # constructeur est pourtant le même : les deux pages ne diffèrent que par ce qu'on leur
        # donne à montrer. Le bouton retenait la seconde, et l'on ouvrait la page vide en croyant
        # ouvrir le rapport. Deux fichiers dont l'un est un piège valent moins qu'un seul.
        try:
            import datetime
            folder = Path(res.get("dir") or getattr(self, "_last_dir", ".") or ".")
            res.setdefault("generated", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
            res.setdefault("system_note", _tr("%s atomes") % res.get("n_atoms", "?"))
            page = folder / "md_report.html"
            if page.exists():
                # L'analyse a déjà écrit la bonne page. La réécrire avec le résultat de la seule
                # dernière étape lui ferait PERDRE ses courbes : on s'en garde, et on se contente
                # de la désigner.
                self._report = str(page)
            else:
                from lilian.md import report as mdreport
                self._report = mdreport.build(res, dict(self._last_params or {}), page)
            self.b_report.setEnabled(True)
            self.logbox.appendPlainText(_tr("\nRapport écrit : %s") % self._report)
        except Exception as e:
            self.logbox.appendPlainText(_tr("\nRapport non écrit : %s") % tr_erreur(e))
        rep = res.get("report", {})
        task = res.get("task", "md")
        dt = time.time() - self.t0
        rows: List[tuple] = [("Durée réelle", f"{dt:.0f} s"), ("Tâche", task)]
        for key, lab, fmt in (("atoms", "Atomes du soluté", "{:.0f}"), ("atoms_solvated", "Atomes solvatés", "{:.0f}"),
                              ("residues", "Résidus", "{:.0f}"),
                              ("energy_before_min", "Énergie avant minimisation (kJ/mol)", "{:.1f}"),
                              ("energy_after_min", "Énergie après minimisation (kJ/mol)", "{:.1f}")):
            if rep.get(key) is not None:
                rows.append((lab, fmt.format(float(rep[key]))))
        if rep.get("unmatched_residues"):
            rows.append(("Résidus sans modèle", ", ".join(rep["unmatched_residues"])[:200]))
        if rep.get("residue_kinds"):
            rows.append(("Composition", ", ".join(f"{n}×{r}" for r, n in rep["residue_kinds"][:12])))
        series: List[Dict] = []
        # POUR UNE DYNAMIQUE ORDINAIRE, LA PAGE « COURBES » EST EN DOUBLE ET PERD À CHAQUE FOIS.
        #
        # Le rapport HTML porte les mêmes grandeurs, mais toutes : RMSD du ligand ajusté sur la
        # protéine ET sur lui-même, contacts, rayon de giration, MM-GBSA image par image, chacune
        # survolable image par image. L'onglet, lui, n'en montre qu'une, sans légende utile — et
        # il reste vide après une relecture, puisque les séries ne sont reconstruites qu'en fin de
        # calcul. Garder la moins bonne des deux vues, et la montrer vide une fois sur deux, ne
        # rend service à personne. Elle reste pour le SMD et l'ombrelle, où elle porte le PMF,
        # qui n'est nulle part ailleurs.
        self._accorder_onglet_courbes(task != "md")
        if task == "md":
            sd = rep.get("state_data") or {}
            tkey = next((k for k in sd if k.lower().startswith("time")), None)
            ekey = next((k for k in sd if "Potential" in k), None)
            if tkey and ekey:
                series.append({"x": sd[tkey], "y": sd[ekey], "color": (30, 80, 190), "name": "énergie potentielle"})
                self.curve.set_series(series, "temps (ps)", "énergie potentielle (kJ/mol)")
            if rep.get("rmsd_nm"):
                t = rep.get("time_ps") or list(range(len(rep["rmsd_nm"])))
                self.curve.set_series([{"x": t, "y": [x * 10 for x in rep["rmsd_nm"]], "color": (200, 80, 40),
                                        "name": "RMSD (Å)"}], "temps (ps)", "RMSD (Å)")
                rows.append(("RMSD final (Å)", f"{rep['rmsd_nm'][-1] * 10:.2f}"))
                rows.append(("RMSD moyen (Å)", f"{sum(rep['rmsd_nm']) / len(rep['rmsd_nm']) * 10:.2f}"))
            if rep.get("rg_nm"):
                rows.append(("Rayon de giration moyen (Å)", f"{sum(rep['rg_nm']) / len(rep['rg_nm']) * 10:.2f}"))
            if rep.get("analysis_error"):
                rows.append(("Analyse de trajectoire", _tr("impossible : ") + str(rep["analysis_error"])[:120]))
        elif task == "smd":
            cols = [(30, 80, 190), (200, 80, 40), (40, 150, 70), (150, 80, 200)]
            for k, r in enumerate(rep.get("smd_runs", [])):
                series.append({"x": r["distance_nm"], "y": r["force"], "color": cols[k % len(cols)],
                               "name": f"tirage {k + 1}"})
                rows.append((_tr("Tirage %d : force maximale (kJ/mol/nm)") % (k + 1), f"{r['max_force']:.0f}"))
                rows.append((_tr("Tirage %d : travail total (kJ/mol)") % (k + 1), f"{r['total_work']:.1f}"))
            self.curve.set_series(series, "distance entre centres de masse (nm)", "force (kJ/mol/nm)")
            if rep.get("jarzynski_dG") is not None:
                rows.append(("ΔG estimé (Jarzynski, kJ/mol)", f"{rep['jarzynski_dG']:.1f}"))
                rows.append(("Travail moyen ± écart-type (kJ/mol)",
                             f"{rep['work_mean']:.1f} ± {rep['work_std']:.1f}"))
                rows.append(("Remarque", rep.get("jarzynski_note", "")))
        elif task in ("us", "pmf"):
            wins = rep.get("windows", [])
            rows.append(("Fenêtres", str(len(wins))))
            series.append({"x": [w["center"] for w in wins], "y": [w["mean"] for w in wins], "style": "dots",
                           "color": (40, 150, 70), "name": "distance moyenne par fenêtre"})
            ov = rep.get("overlap", {})
            if ov.get("poor"):
                rows.append(("⚠ Recouvrement insuffisant", ", ".join(ov["poor"])))
            if ov.get("scores"):
                rows.append(("Recouvrement minimal entre fenêtres voisines", f"{min(ov['scores']):.3f}"))
            pmf = rep.get("pmf")
            if pmf:
                self.curve.set_series([{"x": pmf["x_nm"], "y": pmf["pmf_kj"], "color": (30, 80, 190),
                                        "name": "PMF (WHAM)"}], "coordonnée (nm)", "PMF (kJ/mol)")
                if pmf.get("barrier_kj") is not None:
                    rows.append(("Profondeur du PMF (kJ/mol)", f"{pmf['barrier_kj']:.1f}"))
                    rows.append(("Profondeur du PMF (kcal/mol)", f"{pmf['barrier_kj'] / 4.184:.1f}"))
            else:
                self.curve.set_series(series, "centre de la fenêtre (nm)", "distance moyenne (nm)")
        self.table.setRowCount(len(rows))
        for r, (a, b) in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(str(a)))
            self.table.setItem(r, 1, QTableWidgetItem(str(b)))
        self.table.resizeColumnsToContents()
        self.tabs.setCurrentIndex(1 if series or rep.get("pmf") or rep.get("rmsd_nm") else 2)
        self.lbl.setText(_tr("Terminé en %.0f s — onglets « Courbes » et « Rapport ».") % dt)
        if self.on_result and self._cache:
            summary = {k: rep.get(k) for k in ("atoms_solvated", "energy_after_min") if rep.get(k) is not None}
            if rep.get("jarzynski_dG") is not None:
                summary["dG_jarzynski"] = rep["jarzynski_dG"]
            if rep.get("pmf", {}).get("barrier_kj") is not None:
                summary["pmf_depth_kj"] = rep["pmf"]["barrier_kj"]
            self.on_result("md", f"openmm {task}", self._cache["job"]["settings"], summary,
                           self._cache["code"], self._cache["workdir"])

    def _save_png(self):
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer la courbe"), "md_courbe.png", "Image PNG (*.png)")
        if f:
            ok = self.curve.save_png(f, 600)
            self.lbl.setText(_tr("Courbe enregistrée (600 dpi).") if ok else _tr("Échec de l'enregistrement."))

    def _copy(self):
        lines = []
        for r in range(self.table.rowCount()):
            a = self.table.item(r, 0)
            b = self.table.item(r, 1)
            lines.append(f"{a.text() if a else ''}\t{b.text() if b else ''}")
        QApplication.clipboard().setText("\n".join(lines))
        self.lbl.setText("Rapport copié.")
