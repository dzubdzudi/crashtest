"""Fenêtre « Screening » : criblage virtuel et calcul de propriétés, par briques emboîtées.

Elle s'ouvre PAR-DESSUS le reste de Lilian, parce que c'est un travail à part entière. La disposition suit un seul
principe : **le canevas est l'essentiel**, il occupe la plus grande partie de la fenêtre, et tout le reste est réduit
à des bandes étroites.

* en haut, les options générales : code de reproductibilité, image 600 dpi, liaison automatique des blocs proches,
  annulation (Ctrl+Z) ;
* à gauche, les cinq catégories de difficulté, à la couleur du code employé partout ailleurs. Cliquer sur une
  catégorie ouvre son catalogue en bas, au centre ;
* au centre, le canevas de briques. Chaque brique porte ses réglages, ses grandeurs calculées et ses bornes : une
  capture d'écran suffit à décrire la stratégie dans une figure. Les réglages s'ouvrent au double-clic ;
* à droite, le lancement et les sorties : CSV final, CSV par étape (avec la raison de chaque retrait), CSV complet,
  console.

Les briques ne sont **pas liées par défaut** : on tire les fils à la main, ou on laisse « lier les blocs proches »
le faire. L'ordre d'exécution suit les liaisons ; sans liaison, il suit la position horizontale.
"""
import copy
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QMimeData, Qt, QThread, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QFrame, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSpinBox, QTableWidget,
                               QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from lilian.repro import code as repro
from lilian.screen import blocks as B
from lilian.screen import pipeline as P
from lilian.ui.blueprint import BlueprintCanvas
from lilian.ui import journal as J

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr_journal(s) -> str:
    """Traduit une LIGNE DE JOURNAL avant de l'afficher (voir `calc_panel._tr_journal`)."""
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


CSS = """
QWidget#side{background:#171C22;border:1px solid #333B45;border-radius:6px;}
QLabel#sidetitle{color:#80D8FF;font-weight:bold;font-size:11px;}
QPushButton#cat{text-align:left;font-weight:bold;color:#10141A;}
"""


class BrickChip(QFrame):
    """Brique du catalogue : on la glisse sur le canevas (ou on double-clique pour l'ajouter)."""

    def __init__(self, d: B.BlockDef, on_add: Callable[[str], None]):
        super().__init__()
        self.kind = d.kind
        self.on_add = on_add
        col = B.DIFFICULTY_COLOR.get(d.difficulty, (150, 150, 150))
        self.setFixedSize(186, 62)
        self.setCursor(Qt.OpenHandCursor)
        # Le FORMAT ne suffit pas : ce qu'on insère dedans est du français lui aussi — l'aide du
        # bloc, le libellé de difficulté, le coût. Traduire le moule et y verser du français donne
        # une phrase à moitié traduite, ce qui est pire que pas de traduction du tout.
        self.setToolTip(_tr("%s\n\nDifficulté %d/5 — %s\nCoût : %s\n\nGlisse-la sur le canevas.")
                        % (_tr(d.help), d.difficulty,
                           _tr(B.DIFFICULTY_LABEL[d.difficulty]), _tr(d.cost)))
        self.setStyleSheet("QFrame{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 rgb%s,stop:0.35 #fafafc,"
                           "stop:1 #e9ebf1);border:2px solid rgb%s;border-radius:7px;}"
                           % (str(col), str(tuple(int(c * 0.72) for c in col))))
        v = QVBoxLayout(self)
        v.setContentsMargins(7, 4, 7, 4)
        v.setSpacing(1)
        t = QLabel(_tr(d.label))
        t.setWordWrap(True)
        t.setStyleSheet("font-weight:bold;font-size:11px;color:#16181c;background:transparent;border:none;")
        v.addWidget(t)
        s = QLabel(_tr("difficulté %d/5") % d.difficulty)
        s.setStyleSheet("font-size:10px;color:#3c3f47;background:transparent;border:none;")
        v.addWidget(s)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        md = QMimeData()
        md.setText(self.kind)
        drag = QDrag(self)
        drag.setMimeData(md)
        drag.setPixmap(self.grab())
        drag.exec(Qt.CopyAction)

    def mouseDoubleClickEvent(self, e):
        self.on_add(self.kind)


class CsvViewer(QDialog):
    """Visionneuse de CSV : sert pour le fichier final, les fichiers par étape et le fichier complet."""

    def __init__(self, parent, path: Path, title: str, note: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(1100, 640)
        v = QVBoxLayout(self)
        head = QLabel("<b>%s</b><br><small>%s</small>" % (path.name, str(path)))
        head.setTextFormat(Qt.RichText)
        v.addWidget(head)
        if note:
            n = QLabel(note)
            n.setWordWrap(True)
            v.addWidget(n)
        self.table = QTableWidget(0, 0)
        v.addWidget(self.table, 1)
        self.info = QLabel("")
        v.addWidget(self.info)
        row = QHBoxLayout()
        b = QPushButton("Ouvrir dans le tableur par défaut")
        b.clicked.connect(lambda: self._open(path))
        row.addWidget(b)
        b2 = QPushButton("Copier le chemin")
        b2.clicked.connect(lambda: QApplication.clipboard().setText(str(path)))
        row.addWidget(b2)
        row.addStretch(1)
        c = QPushButton("Fermer")
        c.clicked.connect(self.accept)
        row.addWidget(c)
        v.addLayout(row)
        self._load(path)

    @staticmethod
    def _open(path: Path):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _load(self, path: Path, limit: int = 4000):
        import csv as _csv
        try:
            txt = Path(path).read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError as e:
            self.info.setText(_tr("illisible : %s") % tr_erreur(e))
            return
        rows = [r for r in _csv.reader(txt, delimiter=";")]
        comment = ""
        if rows and rows[0] and rows[0][0].startswith("#"):
            comment = rows[0][0].lstrip("# ")
            rows = rows[1:]
        if not rows:
            self.info.setText("fichier vide")
            return
        head, body = rows[0], rows[1:limit]
        self.table.setColumnCount(len(head))
        self.table.setHorizontalHeaderLabels(head)
        self.table.setRowCount(len(body))
        # Repérer la colonne qui porte le motif d'écartement : c'est elle qui dit si la ligne est sortie
        # du criblage, et pourquoi.
        why_col = next((k for k, h in enumerate(head) if h in ("raison", "_out")), None)
        for r, line in enumerate(body):
            why = (line[why_col] if why_col is not None and why_col < len(line) else "") or ""
            # ---- Une LIGNE ENTIÈRE en rouge quand le SMILES n'a pas été compris.
            #
            # Seule la cellule « raison » était colorée, tout au bout du tableau, souvent hors de l'écran :
            # une molécule que Lilian n'a jamais pu lire se présentait comme les autres, avec des colonnes
            # vides qu'on prenait pour des calculs ratés. Une ligne rouge se voit sans faire défiler, et
            # dit tout de suite que le problème est à l'entrée, pas dans le calcul.
            illisible = "illisible" in why.lower() or "smiles" in why.lower()
            for c, val in enumerate(line[:len(head)]):
                it = QTableWidgetItem(val)
                if illisible:
                    it.setBackground(QColor(255, 226, 224))
                    it.setForeground(QColor(140, 32, 28))
                elif head[c] in ("raison", "_out") and val:
                    it.setForeground(QColor(185, 60, 55))
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        self.info.setText((comment + " — " if comment else "")
                          + _tr("%d ligne(s) affichée(s)%s" )% (len(body), " (tronqué)" if len(rows) - 1 > limit else ""))


class ScreenThread(QThread):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)

    def __init__(self, chain: List[Dict], workdir: Path, resume: bool = True):
        super().__init__()
        self.chain, self.workdir, self.resume, self._stop = chain, workdir, resume, False

    def run(self):
        try:
            res = P.run_chain(self.chain, self.workdir, self.log.emit, self.progress.emit,
                              lambda: self._stop, self.resume)
        except Exception:
            res = {"ok": False, "error": traceback.format_exc()}
        self.done.emit(res)

    def stop(self):
        self._stop = True


class FenetreCode(QDialog):
    """Le code dans les deux sens : on le prend, et on en rend un.

    Le champ est en lecture seule mais SÉLECTIONNABLE, et le bouton met le code dans le
    presse-papiers : un code de quatre-vingts caractères ne se recopie pas à la main sans faute, et
    une faute ne se voit pas — elle ressort en « code invalide » trois jours plus tard.
    """

    def __init__(self, parent, code: str, relire):
        super().__init__(parent)
        self.setWindowTitle(_tr("Code de reproductibilité"))
        self._relire = relire
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(_tr("Code de la chaîne affichée :")))
        ligne = QHBoxLayout()
        self.champ = QLineEdit(code)
        self.champ.setReadOnly(True)
        self.champ.setCursorPosition(0)
        self.champ.setFont(QFont("monospace"))
        ligne.addWidget(self.champ, 1)
        self.b_copier = QPushButton(_tr("Copier"))
        self.b_copier.clicked.connect(self._copier)
        ligne.addWidget(self.b_copier)
        lay.addLayout(ligne)
        lay.addWidget(QLabel(_tr("Ce code contient la chaîne complète : les briques, leurs réglages et "
                                 "leurs bornes. Le relire reconstruit exactement le même criblage.")))
        lay.addSpacing(10)
        lay.addWidget(QLabel(_tr("Ouvrir une chaîne à partir d'un code :")))
        ligne2 = QHBoxLayout()
        self.saisie = QLineEdit()
        self.saisie.setPlaceholderText(_tr("colle ici un code LIL1,SCREEN,…"))
        self.saisie.returnPressed.connect(self._ouvrir)
        ligne2.addWidget(self.saisie, 1)
        self.b_ouvrir = QPushButton(_tr("Ouvrir cette chaîne"))
        self.b_ouvrir.clicked.connect(self._ouvrir)
        ligne2.addWidget(self.b_ouvrir)
        lay.addLayout(ligne2)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        b = QPushButton(_tr("Fermer"))
        b.clicked.connect(self.accept)
        lay.addWidget(b, 0, Qt.AlignRight)
        self.resize(640, self.sizeHint().height())

    def _copier(self):
        QApplication.clipboard().setText(self.champ.text())
        self.etat.setText(_tr("Code copié."))

    def _ouvrir(self):
        code = self.saisie.text().strip()
        if not code:
            self.etat.setText(_tr("Aucun code saisi."))
            return
        try:
            self.etat.setText(self._relire(code))
        except Exception as e:
            self.etat.setText(_tr("Code refusé : %s") % tr_erreur(e))


class ScreeningWindow(QMainWindow):
    def __init__(self, parent=None, project=None, on_result: Optional[Callable] = None):
        super().__init__(parent)
        self.setWindowTitle("Lilian — criblage virtuel et calcul de propriétés")
        self.resize(1500, 900)
        self.project = project
        self.session_id = None
        self.on_result = on_result
        self.chain: List[Dict] = [self._new_block("csv")]      # le bloc CSV est là dès l'ouverture
        self.links: List = []
        self.thread: Optional[ScreenThread] = None
        self.result: Dict = {}
        self._undo: List = []
        self._metric_rows: List = []
        self._smarts_field = None
        self._build()
        self.canvas.set_blocks(self.chain, 0, self.links, relayout=True)

    def set_project(self, project, session_id=None):
        self.project = project
        self.session_id = session_id

    # ------------------------------------------------------------ briques
    @staticmethod
    def _new_block(kind: str) -> Dict:
        b = B.default_block(kind)
        b["id"] = uuid.uuid4().hex[:8]
        if kind == "csv":
            b["no_left"] = True          # rien avant l'entrée : pas d'encoche à gauche
        return b

    def _brick_look(self, blk: Dict):
        """Aspect d'une brique : nom court, puis sa raison d'être, puis les réglages.

        Le nom et la ligne de but ne changent JAMAIS, même après avoir réglé la brique : c'est l'étiquette de la
        pièce. Seules les lignes de réglages en dessous évoluent.
        """
        d = B.BY_KIND[blk["kind"]]
        lines = ["· " + _tr(d.purpose or d.label)] + B.brick_lines(blk)
        return (_tr(d.short or d.label), lines, d.difficulty,
                B.DIFFICULTY_COLOR.get(d.difficulty, (160, 160, 160)))

    # ------------------------------------------------------------ interface
    def _build(self):
        central = QWidget()
        central.setStyleSheet(CSS)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(5)

        # ---------------- barre du haut : options générales
        top = QHBoxLayout()
        top.setSpacing(5)
        self.b_code = QPushButton("Code de reproductibilité")
        self.b_code.setToolTip("Chaîne complète (blocs, réglages, bornes, graines) en une ligne : la recoller "
                               "reconstruit exactement le même criblage")
        self.b_code.clicked.connect(self._show_code)
        self.b_png = QPushButton("Save picture (PNG 600 dpi)")
        self.b_png.setToolTip("Image du canevas entier en 600 dpi — directement utilisable comme figure de "
                              "« Materials and Methods »")
        self.b_png.clicked.connect(self._save_png)
        self.b_link = QPushButton("Lier les blocs proches")
        self.b_link.setToolTip("Crée une liaison entre chaque brique et la plus proche à sa droite. "
                               "Par défaut, aucune brique n'est liée : les fils se tirent à la main.")
        self.b_link.clicked.connect(self._link_close)
        self.b_unlink = QPushButton("Couper toutes les liaisons")
        self.b_unlink.clicked.connect(self._unlink_all)
        self.b_undo = QPushButton("↶ Annuler (Ctrl+Z)")
        self.b_undo.setToolTip("Annule la dernière action, y compris la suppression d'une brique")
        self.b_undo.clicked.connect(self.undo)
        self.c_invert = QCheckBox("zoom inversé")
        self.c_invert.setChecked(True)
        self.c_invert.setToolTip("Coché : vers le haut on zoome, vers le bas on dézoome (pavé tactile). "
                                 "Décoche si ton matériel fait l'inverse.")
        self.c_invert.toggled.connect(lambda v: setattr(self.canvas, "invert_zoom", bool(v)))
        self.preset = QComboBox()
        self.preset.addItem(_tr("chaînes prêtes à l'emploi…"), None)
        self.preset.addItem(_tr("propriétés : CSV → standardiser → physico-chimie → accessibilité"),
                            ["csv", "standardise", "physchem", "sa"])
        self.preset.addItem(_tr("criblage : CSV → standardiser → physico-chimie → Lipinski → PAINS → docking → classement"),
                            ["csv", "standardise", "physchem", "lipinski", "pains", "dock", "rank"])
        self.preset.currentIndexChanged.connect(self._preset_chosen)
        self.b_full = QPushButton("⛶ Canevas seul (F11)")
        self.b_full.setToolTip(_tr("Masque les bandes latérales et le catalogue : tout l'écran "
                                   "pour les briques"))
        self.b_full.setCheckable(True)
        self.b_full.toggled.connect(self._only_canvas)
        for w in (self.b_code, self.b_png, self.b_link, self.b_unlink, self.b_undo, self.b_full, self.c_invert):
            top.addWidget(w)
        top.addWidget(self.preset, 1)
        root.addLayout(top)

        body = QHBoxLayout()
        body.setSpacing(5)
        root.addLayout(body, 1)

        # ---------------- gauche : les cinq catégories de difficulté
        left = QWidget()
        left.setObjectName("side")
        left.setFixedWidth(124)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(6, 6, 6, 6)
        lv.setSpacing(4)
        cap = QLabel("CATÉGORIES")
        cap.setObjectName("sidetitle")
        lv.addWidget(cap)
        lv.addStretch(1)
        self.cat_buttons = {}
        for diff in (1, 2, 3, 4, 5):
            n = sum(1 for d in B.BLOCKS if d.difficulty == diff)
            col = B.DIFFICULTY_COLOR[diff]
            # LE GABARIT PASSE PAR LE TRADUCTEUR AVANT D'ÊTRE REMPLI.
            #
            # Formaté d'abord, il devient une chaîne que plus aucune table ne peut reconnaître :
            # « 6 briques » restait donc en français au milieu d'une interface anglaise, sur la
            # colonne des catégories, c'est-à-dire la première chose qu'on lit en ouvrant la page.
            b = QPushButton(_tr("%d/5\n%d briques") % (diff, n))
            b.setObjectName("cat")
            b.setCheckable(True)
            b.setMinimumHeight(40)
            b.setToolTip(B.DIFFICULTY_LABEL[diff])
            b.setStyleSheet("QPushButton#cat{background:rgb%s;border:2px solid rgb%s;}"
                            "QPushButton#cat:checked{border:3px solid white;}"
                            % (str(col), str(tuple(int(c * 0.7) for c in col))))
            b.clicked.connect(lambda _=False, dd=diff: self._show_category(dd))
            lv.addWidget(b)
            self.cat_buttons[diff] = b
        lv.addStretch(2)
        note = QLabel("Place les briques du moins cher au plus cher : un docking lancé avant un filtre de masse "
                      "coûte des heures pour rien.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#aeb3c0;font-size:10px;")
        lv.addWidget(note)
        body.addWidget(left)

        # ---------------- centre : canevas (l'essentiel) + catalogue en bas
        mid = QWidget()
        mv = QVBoxLayout(mid)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(4)
        self.canvas = BlueprintCanvas(self._brick_look)
        self.canvas.selected.connect(self._on_selected)
        self.canvas.removed.connect(self._remove)
        self.canvas.edit_asked.connect(self._edit_block)
        self.canvas.dropped_kind.connect(self._drop_brick)
        self.canvas.moved.connect(self._push_undo_light)
        self.canvas.links_changed.connect(self._on_links_changed)
        mv.addWidget(self.canvas, 1)
        self.catalog = QWidget(self.canvas)        # flottant AU-DESSUS du canevas, en bas au centre
        self.catalog.setAutoFillBackground(True)
        self.catalog.setStyleSheet("QWidget{background:rgba(30,32,38,235);border:1px solid #585c6b;border-radius:7px;}")
        cv = QVBoxLayout(self.catalog)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(2)
        self.cat_title = QLabel("")
        self.cat_title.setStyleSheet("font-weight:bold;color:#cfd4e2;border:none;background:transparent;")
        cv.addWidget(self.cat_title)
        self.cat_area = QScrollArea()
        self.cat_area.setWidgetResizable(True)
        self.cat_area.setFixedHeight(76)
        self.cat_area.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        self.cat_host_css = "QWidget{background:transparent;border:none;}"
        self.cat_host = QWidget()
        self.cat_layout = QHBoxLayout(self.cat_host)
        self.cat_layout.setContentsMargins(4, 4, 4, 4)
        self.cat_layout.setSpacing(6)
        self.cat_host.setStyleSheet(self.cat_host_css)
        self.cat_area.setWidget(self.cat_host)
        cv.addWidget(self.cat_area)
        close = QPushButton("masquer le catalogue")
        close.setStyleSheet("QPushButton{background:#3a3e4a;color:#dfe3ee;border:1px solid #585c6b;font-size:10px;"
                            "padding:2px 6px;}")
        close.clicked.connect(self._hide_catalog)
        cv.addWidget(close, 0, Qt.AlignRight)
        self.catalog.hide()
        body.addWidget(mid, 1)

        # ---------------- droite : lancement et sorties
        right = QWidget()
        right.setFixedWidth(166)
        rv = QVBoxLayout(right)
        rv.setContentsMargins(4, 0, 0, 0)
        rv.setSpacing(5)
        g_run = QGroupBox("Lancer")
        gl = QVBoxLayout(g_run)
        self.b_run = QPushButton("▶ Lancer le script")
        self.b_run.setObjectName("go")
        self.b_run.setMinimumHeight(34)
        self.b_run.clicked.connect(self.start)
        self.b_stop = QPushButton("■ Arrêter")
        self.b_stop.setObjectName("stop")
        self.b_stop.setEnabled(False)
        self.b_stop.clicked.connect(lambda: self.thread and self.thread.stop())
        self.b_resume = QCheckBox("reprendre où ça s'était arrêté")
        self.b_resume.setChecked(True)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        for w in (self.b_run, self.b_stop, self.b_resume, self.bar):
            gl.addWidget(w)
        rv.addWidget(g_run)
        g_out = QGroupBox("Voir les résultats")
        ol = QVBoxLayout(g_out)
        self.out_buttons = []
        for txt, tip, fn in (
                ("CSV final", "Les molécules retenues, avec toutes les propriétés calculées", self._show_final),
                ("CSV intermédiaires", "Un fichier par étape : les molécules retirées, la raison du retrait et "
                                        "leur ID, pour les retrouver dans le fichier d'origine", self._show_steps),
                ("CSV entier", "Toutes les molécules, retirées comprises ; les propriétés manquent là où le "
                               "calcul n'a pas été fait", self._show_full),
                ("Bilan par bloc", "Entrées, restantes, écartées et erreurs pour chaque brique", self._show_summary),
                # TOUS les fichiers, pas seulement les quatre que ces boutons montrent. Le criblage
                # est le calcul qui en produit le plus — un dossier par molécule, les géométries, les
                # poses — et c'était le seul à n'avoir aucun moyen de les récupérer.
                ("Files…", "Tous les fichiers du criblage, avec ce que chacun contient, et de quoi "
                           "les enregistrer un par un ou en archive", self._ouvrir_fichiers)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            b.setEnabled(False)
            ol.addWidget(b)
            self.out_buttons.append(b)
        b_cons = QPushButton("Afficher la console")
        b_cons.setToolTip("Tout ce que le criblage a écrit : avancement, avertissements, plantages")
        b_cons.clicked.connect(self._show_console)
        ol.addWidget(b_cons)
        rv.addWidget(g_out)
        self.lbl = QLabel("")
        self.lbl.setWordWrap(True)
        rv.addWidget(self.lbl)
        rv.addStretch(1)
        body.addWidget(right)

        # ---------------- fenêtres annexes
        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setObjectName("console")
        self.console.setFont(QFont("Consolas", 9))
        self.console_dlg = QDialog(self)
        self.console_dlg.setWindowTitle("Criblage — console")
        self.console_dlg.resize(900, 560)
        dv = QVBoxLayout(self.console_dlg)
        dv.addWidget(self.console, 1)
        b = QPushButton("Copier tout")
        b.clicked.connect(lambda: QApplication.clipboard().setText(self.console.toPlainText()))
        dv.addWidget(b)
        self.logbox = self.console                       # nom conservé pour le reste du code

        self.summary = QTableWidget(0, 7)
        self.summary.setHorizontalHeaderLabels(["Bloc", "Difficulté", "Entrées", "Restantes", "Écartées", "Erreurs",
                                                "Fichier des retirées"])
        self.summary_dlg = QDialog(self)
        self.summary_dlg.setWindowTitle("Criblage — bilan par bloc")
        self.summary_dlg.resize(1000, 460)
        sv = QVBoxLayout(self.summary_dlg)
        sv.addWidget(self.summary, 1)

        QShortcut(QKeySequence.Undo, self, self.undo)
        QShortcut(QKeySequence("F11"), self, lambda: self.b_full.toggle())
        # et le même geste depuis le canevas, quel que soit le focus (voir blueprint.keyPressEvent)
        self.canvas.basculer_canevas_seul = lambda: self.b_full.toggle()
        self._side_left, self._side_right = left, right
        self._show_category(1)

    def _place_catalog(self):
        if not self.catalog.isVisible():
            return
        w = max(360, min(self.canvas.width() - 28, 1180))
        h = self.catalog.sizeHint().height()
        self.catalog.setGeometry(int((self.canvas.width() - w) / 2), max(4, self.canvas.height() - h - 8), w, h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place_catalog()

    def _hide_catalog(self):
        self.catalog.hide()
        for b in self.cat_buttons.values():
            b.setChecked(False)
        self.cat_title.setText("")

    def _only_canvas(self, on: bool):
        """Canevas plein écran : les bandes latérales et le catalogue disparaissent."""
        self._side_left.setVisible(not on)
        self._side_right.setVisible(not on)
        self.catalog.setVisible(not on and bool(self.cat_title.text()))

    def canvas_share(self) -> float:
        """Part de la surface de la fenêtre occupée par le canevas (sert aussi de test)."""
        total = max(1, self.width() * self.height())
        return self.canvas.width() * self.canvas.height() / total

    # ------------------------------------------------------------ catalogue
    def _show_category(self, diff: int):
        for d, b in self.cat_buttons.items():
            b.setChecked(d == diff)
        while self.cat_layout.count():
            w = self.cat_layout.takeAt(0).widget()
            if w:
                w.deleteLater()
        for d in B.BLOCKS:
            if d.difficulty == diff:
                self.cat_layout.addWidget(BrickChip(d, self._add_kind))
        self.cat_layout.addStretch(1)
        self.cat_title.setText(_tr("Catégorie %d/5 — %s   (glisse une brique sur le canevas, ou double-clique dessus)")
                               % (diff, _tr(B.DIFFICULTY_LABEL[diff])))
        self.catalog.show()
        self.catalog.raise_()
        self._place_catalog()

    # ------------------------------------------------------------ annulation
    def _snapshot(self):
        return (copy.deepcopy(self.chain), list(self.canvas.links), self.canvas.current)

    def _push_undo(self):
        self._undo.append(self._snapshot())
        if len(self._undo) > 60:
            self._undo.pop(0)
        self.b_undo.setEnabled(True)

    def _push_undo_light(self):
        """Déplacement de briques : on ne garde qu'un état par rafale, sinon la pile se remplit de micro-pas."""
        if self._undo and self._undo[-1][0] == self.chain:
            return
        self._push_undo()

    def undo(self):
        if not self._undo:
            self.lbl.setText("Rien à annuler.")
            return
        chain, links, cur = self._undo.pop()
        self.chain = chain
        self.canvas.set_blocks(self.chain, cur, links)
        self.b_undo.setEnabled(bool(self._undo))
        self.lbl.setText("Action annulée.")

    # ------------------------------------------------------------ modification de la chaîne
    def _add_kind(self, kind: str):
        d = B.BY_KIND.get(kind)
        if d is None:
            return
        if d.unique and any(b["kind"] == kind for b in self.chain):
            self.lbl.setText(_tr("« %s » ne peut figurer qu'une fois.") % _tr(d.label))
            return
        self._push_undo()
        blk = self._new_block(kind)
        xs = [float(b["pos"][0]) for b in self.chain if b.get("pos")]
        ys = [float(b["pos"][1]) for b in self.chain if b.get("pos")]
        blk["pos"] = [(max(xs) + 336.0) if xs else 20.0, (ys[-1] + 30.0) if ys else 36.0]
        self.chain.append(blk)
        self.canvas.set_blocks(self.chain, len(self.chain) - 1, self.canvas.links)
        self.lbl.setText(_tr("« %s » ajoutée. Double-clique dessus pour ses réglages.") % _tr(d.label))

    def _drop_brick(self, kind: str, x: float, y: float):
        d = B.BY_KIND.get(kind)
        if d is None:
            return
        if d.unique and any(b["kind"] == kind for b in self.chain):
            self.lbl.setText(_tr("« %s » ne peut figurer qu'une fois.") % _tr(d.label))
            return
        self._push_undo()
        blk = self._new_block(kind)
        blk["pos"] = [x - 60.0, y - 20.0]
        self.chain.append(blk)
        self.canvas.set_blocks(self.chain, len(self.chain) - 1, self.canvas.links)
        # pas d'ouverture automatique des réglages : une fenêtre modale qui surgit à chaque dépôt empêche
        # d'enchaîner les briques. Le double-clic (ou le menu contextuel) ouvre les réglages quand on le veut.
        self.lbl.setText(_tr("« %s » posée. Double-clique dessus pour ses réglages, tire un fil depuis son tenon "
                         "pour la relier.") % _tr(d.label))

    def _remove(self, i: int):
        if not (0 <= i < len(self.chain)):
            return
        d = B.BY_KIND[self.chain[i]["kind"]]
        self._push_undo()
        bid = self.chain[i].get("id")
        del self.chain[i]
        self.canvas.links = [(a, b) for a, b in self.canvas.links if a != bid and b != bid]
        self.canvas.set_blocks(self.chain, max(0, i - 1), self.canvas.links)
        self.lbl.setText(_tr("« %s » retirée — Ctrl+Z pour la remettre.") % _tr(d.label))

    def _preset_chosen(self, _idx: int):
        kinds = self.preset.currentData()
        if not kinds:
            return
        self._push_undo()
        self.chain = [self._new_block(k) for k in kinds]
        self.canvas.set_blocks(self.chain, 0, [], relayout=True)
        self.canvas.link_close_blocks()
        self.canvas.fit()
        self.preset.setCurrentIndex(0)
        self.lbl.setText(_tr("Chaîne posée et liée. Double-clique sur le bloc CSV pour indiquer le fichier."))

    def _link_close(self):
        self._push_undo()
        n = self.canvas.link_close_blocks()
        self.lbl.setText(_tr("%d liaison(s) créée(s).") % n if n else _tr("Aucune brique assez proche d'une autre à sa droite."))

    def _unlink_all(self):
        self._push_undo()
        self.canvas.clear_links()
        self.lbl.setText(_tr("Toutes les liaisons sont coupées."))

    def _on_links_changed(self):
        self.lbl.setText(_tr("Ordre d'exécution :") + " " + " → ".join(
            "%d" % (i + 1) for i in self.canvas.order()))

    def _on_selected(self, i: int):
        if 0 <= i < len(self.chain):
            d = B.BY_KIND[self.chain[i]["kind"]]
            self.lbl.setText(_tr("%d. %s — difficulté %d/5. Double-clic = réglages.")
                             % (i + 1, _tr(d.label), d.difficulty))

    # ------------------------------------------------------------ réglages d'une brique
    def _edit_block(self, i: int):
        """Petite fenêtre de réglages, à côté de la brique : le canevas garde toute la place."""
        dlg = self._fenetre_de_reglages(i)
        if dlg is not None:
            dlg.exec()

    def _fenetre_de_reglages(self, i: int):
        """Construit la fenêtre de réglages SANS l'ouvrir, et la rend.

        Construire et ouvrir dans la même fonction rendait la mise en page intestable : y toucher
        demandait d'ouvrir une fenêtre modale, donc d'arrêter le programme pour l'inspecter. Séparer
        les deux laisse vérifier ce qui est dessiné sans jamais rendre la main à l'utilisateur.
        """
        if not (0 <= i < len(self.chain)):
            return None
        blk = self.chain[i]
        d = B.BY_KIND[blk["kind"]]
        self._push_undo()
        dlg = QDialog(self)
        # LE TITRE EST ASSEMBLÉ APRÈS TRADUCTION DE SES MORCEAUX.
        #
        # Formaté d'abord, il devenait une chaîne qu'aucune table ne peut plus reconnaître :
        # « 5. Tri par diversité physico-chimique » restait donc en français en haut de la
        # fenêtre de réglages, alors même que le libellé de la brique, lui, était traduit.
        dlg.setWindowTitle("%d. %s" % (i + 1, _tr(d.label)))
        dlg.resize(560, 620)
        v = QVBoxLayout(dlg)
        col = B.DIFFICULTY_COLOR.get(d.difficulty, (120, 120, 120))
        head = QLabel(_tr("<p style='color:rgb%s'><b>Difficulté %d/5 — %s</b><br>Coût : %s</p>"
                          "<p>%s</p>")
                      % (str(col), d.difficulty, _tr(B.DIFFICULTY_LABEL[d.difficulty]),
                         _tr(d.cost), _tr(d.help)))
        head.setWordWrap(True)
        head.setTextFormat(Qt.RichText)
        area = QScrollArea()
        area.setWidgetResizable(True)
        host = QWidget()
        hv = QVBoxLayout(host)
        # LE SCHÉMA ET L'EXPLICATION DÉFILENT AVEC LE RESTE.
        #
        # Posés hors de la zone défilante, ils gardaient leur hauteur quoi qu'il arrive : sur un
        # écran modeste, l'explication se faisait couper par le bas sans aucun moyen d'en voir la
        # fin, et les réglages se retrouvaient écrasés dans ce qui restait. Un texte qu'on ne peut
        # pas faire défiler est un texte qu'on n'a pas écrit.
        #
        # LE SCHÉMA VIENT AVANT L'EXPLICATION, quand la brique en a un : « on découpe l'espace
        # physico-chimique en cases et on n'en garde qu'un petit nombre par case » demande au
        # lecteur de se représenter un volume à trois dimensions découpé en cubes. Le dessin le
        # fait à sa place, et le texte n'a plus qu'à le commenter.
        if getattr(d, "illustration", ""):
            from lilian.ui import schemas
            fig = schemas.schema_pour(d.illustration, dlg)
            if fig is not None:
                hv.addWidget(fig)
        hv.addWidget(head)
        if d.params:
            g = QGroupBox("Réglages")
            f = QFormLayout(g)
            for prm in d.params:
                w = self._param_widget(blk, prm)
                f.addRow(_tr(prm.label) if prm.kind != "bool" else "", w)
                if prm.help:
                    note = QLabel(_tr(prm.help))
                    note.setWordWrap(True)
                    f.addRow("", note)
            hv.addWidget(g)
        if blk["kind"] == "substructure":
            g3 = QGroupBox("Exemples de motifs (clique pour l'utiliser)")
            f3 = QVBoxLayout(g3)
            note = QLabel("Un SMARTS décrit un <b>motif</b>, pas une molécule : les minuscules désignent un atome "
                          "aromatique, <code>[OX2H]</code> un oxygène à deux liaisons portant un H, <code>[#7]</code> "
                          "n'importe quel azote, <code>[r3]</code> un atome dans un cycle à trois.")
            note.setWordWrap(True)
            note.setTextFormat(Qt.RichText)
            f3.addWidget(note)
            for name, sma, where, _demo in B.SMARTS_EXAMPLES:
                b = QPushButton("%s   —   %s" % (name, sma))
                b.setToolTip(_tr("se rencontre dans : ") + where)
                b.setStyleSheet("QPushButton{text-align:left;}")
                b.clicked.connect(lambda _=False, s=sma: self._set_smarts(blk, s))
                f3.addWidget(b)
            hv.addWidget(g3)
        if d.metrics:
            g2 = QGroupBox("Grandeurs à calculer, et restrictions")
            f2 = QVBoxLayout(g2)
            h = QLabel("Coche une grandeur pour la calculer. Coche « filtrer » pour imposer une restriction : les "
                       "bornes min et max apparaissent alors. Tout ce qui est coché s'écrit sur la brique.")
            h.setWordWrap(True)
            f2.addWidget(h)
            self._metric_rows = []
            rows = [self._metric_row(blk, m, d) for m in d.metrics]
            bar = QHBoxLayout()
            bar.setSpacing(4)
            bar.addWidget(QLabel("colonne « calculer » :"))
            for txt, col, val in (("tout", 0, True), ("rien", 0, False)):
                b = QPushButton(_tr(txt))
                b.setMaximumWidth(64)
                b.clicked.connect(lambda _=False, c=col, v=val, rr=rows: self._set_column(rr, c, v))
                bar.addWidget(b)
            bar.addSpacing(10)
            bar.addWidget(QLabel("colonne « filtrer » :"))
            for txt, col, val in (("tout", 1, True), ("rien", 1, False)):
                b = QPushButton(_tr(txt))
                b.setMaximumWidth(64)
                b.clicked.connect(lambda _=False, c=col, v=val, rr=rows: self._set_column(rr, c, v))
                bar.addWidget(b)
            bar.addStretch(1)
            f2.addLayout(bar)
            for r in rows:
                f2.addWidget(r)
            hv.addWidget(g2)
        hv.addStretch(1)
        area.setWidget(host)
        v.addWidget(area, 1)
        bas = QHBoxLayout()
        b_compter = QPushButton(_tr("Combien en reste-t-il ?"))
        b_compter.setToolTip(_tr("Fait tourner la chaîne jusqu'à cette brique incluse, sur un "
                                 "échantillon, et dit combien de molécules survivent."))
        b_compter.clicked.connect(lambda _=False, k=i: self._combien_reste(k))
        bas.addWidget(b_compter)
        bas.addStretch(1)
        b = QPushButton(_tr("Fermer"))
        b.clicked.connect(dlg.accept)
        bas.addWidget(b)
        v.addLayout(bas)
        return dlg

    #: Au-delà, on prévient avant de lancer : compter coûte alors le prix du calcul lui-même.
    DIFFICULTE_LOURDE = 4
    ECHANTILLON = 500

    def _combien_reste(self, index: int):
        """Dit combien de molécules survivent à la chaîne jusqu'à la brique `index` incluse.

        POURQUOI CE BOUTON. Un criblage se règle à l'aveugle : on empile des conditions sans savoir
        si la première en a déjà écarté quatre-vingt-dix-neuf pour cent, et l'on ne s'en aperçoit
        qu'après le docking, des heures plus tard, devant une liste vide. Savoir ce qui reste AVANT
        de payer l'étape suivante, c'est ce qui permet de desserrer une borne au bon moment.

        LE COMPTE EST FAIT SUR UN ÉCHANTILLON, et le dit. Compter sur le lot entier reviendrait à
        faire le criblage pour savoir s'il faut le faire ; la proportion, elle, se lit très bien sur
        quelques centaines de molécules, et l'extrapolation est annoncée comme telle.
        """
        import tempfile
        from pathlib import Path as _P
        from lilian.screen import pipeline as PL
        if not (0 <= index < len(self.chain)):
            return
        sous_chaine = [dict(b) for b in self.chain[:index + 1]]
        if not sous_chaine or sous_chaine[0].get("kind") != "csv":
            self._dire_au_comptage(_tr("La chaîne doit commencer par une entrée CSV."))
            return
        chemin = str((sous_chaine[0].get("params") or {}).get("path") or "")
        if not chemin or not _P(chemin).exists():
            self._dire_au_comptage(_tr("Indique d'abord le fichier CSV d'entrée."))
            return
        lourdes = [_tr(B.BY_KIND[b["kind"]].label) for b in sous_chaine
                   if B.BY_KIND[b["kind"]].difficulty >= self.DIFFICULTE_LOURDE]
        if lourdes:
            boite = QMessageBox(self)
            boite.setIcon(QMessageBox.Question)
            boite.setWindowTitle(_tr("Compter coûtera le prix du calcul"))
            boite.setText(
                _tr("La chaîne contient %d brique(s) lourde(s) — %s. Les compter revient à les "
                    "faire tourner sur l'échantillon : cela peut prendre longtemps.")
                % (len(lourdes), ", ".join(lourdes)))
            oui = boite.addButton(_tr("Compter quand même"), QMessageBox.AcceptRole)
            boite.addButton(_tr("Annuler"), QMessageBox.RejectRole)
            boite.exec()
            if boite.clickedButton() is not oui:
                return
        params = dict(sous_chaine[0].get("params") or {})
        total_demande = int(params.get("limit") or 0)
        params["limit"] = min(self.ECHANTILLON, total_demande) if total_demande else self.ECHANTILLON
        sous_chaine[0]["params"] = params
        dossier = _P(tempfile.mkdtemp(prefix="combien_"))
        lignes_journal = []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            res = PL.run_chain(sous_chaine, dossier, log=lignes_journal.append, resume=False)
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            self._dire_au_comptage(_tr("Le comptage n'a pas abouti : %s") % tr_erreur(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self._montrer_le_compte(res, sous_chaine, dossier, chemin)

    def _montrer_le_compte(self, res, sous_chaine, dossier, chemin):
        """Affiche le compte étape par étape, et les repères de la chimiothèque s'il y a lieu."""
        from lilian.screen import chimie
        from lilian.screen import pipeline as PL
        rows = (res or {}).get("rows") or []
        stats = (res or {}).get("stats") or []
        vivantes = PL.alive(rows)
        lignes = ["<table cellpadding=4>",
                  "<tr><th align=left>%s</th><th align=right>%s</th><th align=right>%s</th></tr>"
                  % (_tr("Étape"), _tr("Entrées"), _tr("Restantes"))]
        for k, s in enumerate(stats, 1):
            d = B.BY_KIND.get(s.get("kind"))
            lignes.append("<tr><td>%d. %s</td><td align=right>%s</td><td align=right><b>%s</b></td></tr>"
                          % (k, _tr(d.label) if d else s.get("kind"),
                             s.get("entrees", "—"), s.get("sorties", "—")))
        lignes.append("</table>")
        n_ech = len(rows)
        reste = len(vivantes)
        part = (reste / n_ech) if n_ech else 0.0
        texte = ["<p><b>%s</b></p>" % (_tr("%d molécule(s) sur %d survivent à l'échantillon — %.1f %%")
                                       % (reste, n_ech, 100.0 * part))]
        total = self._compter_lignes(chemin)
        if total and total > n_ech:
            # EXTRAPOLATION ANNONCÉE COMME TELLE : c'est une proportion mesurée sur un échantillon,
            # pas un décompte. Présentée comme un chiffre ferme, elle induirait en erreur.
            texte.append("<p>%s</p>" % (_tr("Sur les %d molécules du fichier, cela ferait de l'ordre "
                                            "de <b>%d</b> — proportion mesurée sur l'échantillon, "
                                            "pas un décompte exact.")
                                        % (total, int(round(part * total)))))
        texte.append("".join(lignes))
        if any(b["kind"] == "diversity" for b in sous_chaine):
            reperes = []
            for cle, nom in (("mw", _tr("Masse molaire")), ("logp", "logP"), ("tpsa", "TPSA")):
                r = chimie.reperes_de_la_chimiotheque([x.get(cle) for x in rows])
                if r:
                    reperes.append("<tr><td>%s</td><td align=right>%s</td><td align=right>%s</td>"
                                   "<td align=right>%s</td><td align=right>%s</td>"
                                   "<td align=right>%s</td></tr>"
                                   % (nom, r["min"], r["q1"], r["median"], r["q3"], r["max"]))
            if reperes:
                texte.append("<p><b>%s</b></p><table cellpadding=4>"
                             "<tr><th align=left>%s</th><th>min</th><th>Q1</th><th>%s</th>"
                             "<th>Q3</th><th>max</th></tr>%s</table>"
                             % (_tr("Repères de ta chimiothèque, pour poser les bornes"),
                                _tr("Grandeur"), _tr("médiane"), "".join(reperes)))
        boite = QMessageBox(self)
        boite.setWindowTitle(_tr("Combien en reste-t-il ?"))
        boite.setTextFormat(Qt.RichText)
        boite.setText("".join(texte))
        boite.setInformativeText(_tr("Échantillon traité dans un dossier temporaire ; "
                                     "ton criblage n'a pas été lancé."))
        boite.exec()

    def _dire_au_comptage(self, message: str):
        """Un message du comptage, toujours par une instance : éprouvable, et jamais bloquant."""
        b = QMessageBox(self)
        b.setIcon(QMessageBox.Information)
        b.setWindowTitle(_tr("Combien en reste-t-il ?"))
        b.setText(message)
        b.exec()

    @staticmethod
    def _compter_lignes(chemin) -> int:
        """Nombre de molécules du fichier d'entrée, en-tête non comptée."""
        try:
            with open(chemin, "r", encoding="utf-8", errors="replace") as fh:
                return max(0, sum(1 for _ in fh) - 1)
        except Exception:
            return 0
        self.canvas.set_blocks(self.chain, i, self.canvas.links)

    def _set_smarts(self, blk: Dict, smarts: str):
        blk.setdefault("params", {})["smarts"] = smarts
        if self._smarts_field is not None:
            self._smarts_field.setText(smarts)
        self.canvas.update()

    @staticmethod
    def _set_column(rows, col: int, value: bool):
        """« tout cocher / tout décocher » sur une colonne entière de l'éditeur de brique."""
        for host in rows:
            boxes = getattr(host, "_boxes", None)
            if boxes and boxes[col].isChecked() != value:
                boxes[col].setChecked(value)

    # ------------------------------------------------------------ image et sorties
    def _save_png(self):
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le canevas"), "strategie_criblage.png",
                                           "Image PNG (*.png)")
        if not f:
            return
        # Fond sombre et quadrillé, c'est-à-dire EXACTEMENT ce qu'on voit à l'écran. Le fond blanc donnait
        # une image qui ne ressemblait pas au plan qu'on vient de composer, et les briques claires y
        # perdaient leur contraste.
        img = self.canvas.render_image(600, dark=True)
        if img.save(f, "PNG"):
            self.lbl.setText(_tr("Figure enregistrée en 600 dpi (%d × %d pixels).") % (img.width(), img.height()))
        else:
            self.lbl.setText("⚠ enregistrement impossible.")

    def _files(self) -> Dict:
        return (self.result or {}).get("files") or {}

    def _show_final(self):
        f = self._files().get("final")
        if f and Path(f).exists():
            CsvViewer(self, Path(f), "CSV final — molécules retenues",
                      "Les molécules encore en course à la fin, avec toutes les propriétés calculées.").exec()
        else:
            self.lbl.setText("Lance d'abord le script.")

    def _show_full(self):
        f = self._files().get("complet")
        if f and Path(f).exists():
            CsvViewer(self, Path(f), "CSV entier — toutes les molécules",
                      "Toutes les molécules, retirées comprises. Les colonnes de propriétés sont vides là où le "
                      "calcul n'a pas eu lieu : une molécule écartée au deuxième bloc n'a pas été docké.").exec()
        else:
            self.lbl.setText("Lance d'abord le script.")

    def _show_steps(self):
        files = [Path(f) for f in self._files().get("etapes") or [] if Path(f).exists()]
        if not files:
            self.lbl.setText("Aucun fichier intermédiaire : lance le script (ou aucune molécule n'a été écartée).")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("CSV intermédiaires — molécules retirées, étape par étape")
        dlg.resize(560, 360)
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel("Un fichier par étape. Chaque ligne donne l'<b>ID</b>, le SMILES, la <b>raison du "
                           "retrait</b> et les valeurs calculées à cette étape."))
        for f in files:
            b = QPushButton(f.name)
            b.clicked.connect(lambda _=False, p=f: CsvViewer(self, p, _tr("Molécules retirées — ") + p.name).exec())
            v.addWidget(b)
        v.addStretch(1)
        c = QPushButton("Fermer")
        c.clicked.connect(dlg.accept)
        v.addWidget(c)
        dlg.exec()

    def _show_summary(self):
        self.summary_dlg.show()
        self.summary_dlg.raise_()

    def _show_console(self):
        self.console_dlg.show()
        self.console_dlg.raise_()

    def _param_widget(self, blk: Dict, prm: B.Param) -> QWidget:
        cur = (blk.setdefault("params", {})).get(prm.key, prm.default)
        if prm.kind == "bool":
            w = QCheckBox(_tr(prm.label))
            w.setChecked(bool(cur))
            w.toggled.connect(lambda on, k=prm.key: self._set_param(blk, k, on))
            return w
        if prm.kind == "int":
            w = QSpinBox()
            w.setRange(int(prm.minimum), int(min(prm.maximum, 2_000_000_000)))
            w.setValue(int(cur or 0))
            w.valueChanged.connect(lambda v, k=prm.key: self._set_param(blk, k, v))
            return w
        if prm.kind == "float":
            w = QDoubleSpinBox()
            w.setRange(float(prm.minimum), float(prm.maximum))
            w.setDecimals(3)
            w.setValue(float(cur or 0.0))
            w.valueChanged.connect(lambda v, k=prm.key: self._set_param(blk, k, v))
            return w
        if prm.kind == "choice":
            w = QComboBox()
            w.addItems(list(prm.choices))
            w.setCurrentText(str(cur))
            w.currentTextChanged.connect(lambda v, k=prm.key: self._set_param(blk, k, v))
            return w
        if prm.kind == "column":
            # Liste des colonnes réellement produites en amont, et non un champ libre : une faute de
            # casse (« logP » pour « logp ») ne lève aucune erreur, le tri ne trouve rien, garde tout
            # et le criblage se termine sans classement — on ne s'en aperçoit qu'à la fin.
            w = QComboBox()
            w.setEditable(True)            # une colonne venue d'un CSV d'entrée reste saisissable
            try:
                cols = B.columns_before(self.chain, self.chain.index(blk))
            except Exception:
                cols = []
            w.addItems(cols)
            if cur and str(cur) not in cols:
                # Valeur enregistrée qui ne correspond à rien en amont — le cas du défaut « dock_score »
                # quand le classement est placé AVANT le docking. On la garde sélectionnable, mais dite
                # pour ce qu'elle est : sinon le tri ne trouve aucune valeur et ne classe rien, en
                # silence.
                w.insertItem(0, _tr("%s  (non produite en amont)") % cur)
                w.setItemData(0, str(cur))
            w.setCurrentIndex(0 if (cur and str(cur) not in cols)
                              else max(0, w.findText(str(cur)) if cur else len(cols) - 1))
            w.currentTextChanged.connect(
                lambda v, k=prm.key, c=w: self._set_param(blk, k, c.currentData() or v))
            if not cols:
                w.setToolTip("Aucun bloc placé avant celui-ci ne produit de colonne.")
            return w
        host = QWidget()
        h = QHBoxLayout(host)
        h.setContentsMargins(0, 0, 0, 0)
        w = QLineEdit(str(cur or ""))
        w.textChanged.connect(lambda v, k=prm.key: self._set_param(blk, k, v))
        h.addWidget(w, 1)
        if prm.key == "smarts":
            self._smarts_field = w           # les boutons d'exemples écrivent dedans
        if prm.key == "path":
            b = QPushButton("…")
            b.clicked.connect(lambda: self._pick_csv(w))
            h.addWidget(b)
        return host

    def _pick_csv(self, line: QLineEdit):
        f, _ = QFileDialog.getOpenFileName(self, _tr("Choisir le fichier CSV"), "", _tr("CSV (*.csv *.txt *.tsv);;Tous (*)"))
        if f:
            line.setText(f)
            try:
                sep, cols = P.sniff_csv(Path(f))
                self.lbl.setText(
                    _tr("Colonnes lues : %s (séparateur %r).") % (cols, sep)
                    + " " + ("" if cols[:2] and cols[0].upper() == "ID" else
                             _tr("⚠ la première colonne doit s'appeler « ID » et la deuxième "
                                 "« SMILES »."))) 
            except Exception as e:
                self.lbl.setText("⚠ " + str(e))

    def _expliquer_grandeur(self, m: "B.Metric"):
        """Montre comment une grandeur est obtenue, en toutes lettres."""
        b = QMessageBox(self)
        b.setIcon(QMessageBox.Information)
        b.setWindowTitle(_tr(m.label))
        b.setTextFormat(Qt.RichText)
        b.setText("<b>%s</b>%s" % (_tr(m.label), (" (%s)" % _tr(m.unit)) if m.unit else ""))
        b.setInformativeText(_tr(m.help))
        b.exec()

    def _set_param(self, blk: Dict, key: str, value):
        blk.setdefault("params", {})[key] = value
        self.canvas.update()

    def _metric_row(self, blk: Dict, m: B.Metric, d: B.BlockDef) -> QWidget:
        host = QWidget()
        self._metric_rows.append((blk, m, host))
        h = QHBoxLayout(host)
        h.setContentsMargins(0, 0, 0, 0)
        # LE LIBELLÉ EST TRADUIT AVANT D'ÊTRE ASSEMBLÉ AVEC SON UNITÉ.
        #
        # Collés d'abord, les deux morceaux forment une chaîne qu'aucune table ne contient —
        # « log S estimé (ESOL) (log mol/L) » — et le traducteur, qui cherche la chaîne entière,
        # passe à côté. Le libellé restait donc en français dans une interface anglaise.
        on = QCheckBox(_tr(m.label) + (f" ({_tr(m.unit)})" if m.unit else ""))
        on.setChecked(m.key in blk.setdefault("metrics", []))
        h.addWidget(on, 1)
        if m.help:
            # UN « ? » DIT D'OÙ SORT LE NOMBRE. Un nom de colonne ne le dit pas, et une case
            # cochée « franchit probablement la barrière » se lit comme une prédiction alors que
            # c'est un seuil sur quatre descripteurs.
            q = QToolButton()
            q.setText("?")
            q.setAutoRaise(True)
            q.setToolTip(_tr(m.help))
            q.setFixedWidth(20)
            q.clicked.connect(lambda _=False, _m=m: self._expliquer_grandeur(_m))
            h.addWidget(q)
        filt = blk.setdefault("filters", {}).setdefault(m.key, {"on": False, "min": m.default_min,
                                                                "max": m.default_max})
        chk = QCheckBox("filtrer")
        chk.setChecked(bool(filt.get("on")))
        h.addWidget(chk)
        lo = QLineEdit("" if filt.get("min") is None else f"{float(filt['min']):g}")
        lo.setPlaceholderText("min")
        lo.setMaximumWidth(70)
        hi = QLineEdit("" if filt.get("max") is None else f"{float(filt['max']):g}")
        hi.setPlaceholderText("max")
        hi.setMaximumWidth(70)
        h.addWidget(lo)
        h.addWidget(hi)

        def refresh():
            lo.setVisible(chk.isChecked())
            hi.setVisible(chk.isChecked())
        refresh()
        host._boxes = (on, chk)                          # pour « tout cocher / tout décocher »

        def set_on(v):
            if v and m.key not in blk["metrics"]:
                blk["metrics"].append(m.key)
            elif not v and m.key in blk["metrics"]:
                blk["metrics"].remove(m.key)
            self.canvas.update()

        def set_filter(v):
            filt["on"] = bool(v)
            if v and m.key not in blk["metrics"]:
                on.setChecked(True)
            refresh()
            self.canvas.update()

        def set_bound(which, text):
            try:
                filt[which] = float(text.replace(",", ".")) if text.strip() else None
            except ValueError:
                filt[which] = None
            self.canvas.update()
        on.toggled.connect(set_on)
        chk.toggled.connect(set_filter)
        lo.textChanged.connect(lambda t: set_bound("min", t))
        hi.textChanged.connect(lambda t: set_bound("max", t))
        if not d.filters:
            chk.setVisible(False)
            lo.setVisible(False)
            hi.setVisible(False)
        return host

    # ------------------------------------------------------------ exécution
    def ordered_chain(self) -> List[Dict]:
        """Chaîne dans l'ordre d'exécution : les liaisons d'abord, à défaut la position horizontale."""
        return [self.chain[i] for i in self.canvas.order() if 0 <= i < len(self.chain)]

    def _code(self) -> str:
        chain = self.ordered_chain()
        csv_name = Path(str((chain[0].get("params") or {}).get("path") or "entree")).name if chain else "entree"
        seed = 0
        for b in chain:
            if b["kind"] == "dock":
                seed = int((b.get("params") or {}).get("seed") or 0)
        return repro.encode_screen(chain, csv_name, seed)

    def _show_code(self):
        """Montre le code, et accepte d'en RELIRE un.

        C'était une boîte d'information : le texte n'en sort pas proprement, il n'y a pas de bouton
        pour le prendre, et surtout elle ne va que dans un sens. Or un code de reproductibilité ne
        sert que si quelqu'un peut le rendre à la chaîne dont il vient — c'est le sens du mot.
        """
        FenetreCode(self, self._code(), self._relire_un_code).exec()

    def _relire_un_code(self, code: str) -> str:
        """Reconstruit la chaîne décrite par `code`. Rend un message à afficher, ou lève ValueError."""
        d = repro.decode(code)
        if str(d.get("engine", "")).upper() != "SCREEN":
            raise ValueError(_tr("Ce code décrit un calcul %s, pas un criblage.") % d.get("engine", "?"))
        blocs = d.get("blocks") or []
        if not blocs:
            raise ValueError(_tr("Ce code ne contient aucune brique."))
        self._push_undo()
        chaine = []
        for b in blocs:
            nb = self._new_block(b.get("kind", ""))
            nb.setdefault("params", {}).update(b.get("params") or {})
            if b.get("metrics"):
                nb["metrics"] = list(b["metrics"])
            if b.get("filters"):
                nb["filters"] = dict(b["filters"])
            chaine.append(nb)
        self.chain = chaine
        self.canvas.set_blocks(self.chain, 0, [], relayout=True)
        self.canvas.link_close_blocks()
        self.canvas.fit()
        msg = _tr("Chaîne reconstruite : %d brique(s).") % len(chaine)
        self.lbl.setText(msg)
        return msg

    def _workdir(self) -> Path:
        ch = self.ordered_chain()
        name = Path(str(((ch[0] if ch else {}).get("params") or {}).get("path") or "criblage")).stem
        if self.project:
            base = self.project.files_dir / "screening" / name
        else:
            base = Path.home() / "Lilian_screening" / name
        base.mkdir(parents=True, exist_ok=True)
        return base

    def start(self):
        if self.thread and self.thread.isRunning():
            return
        chain = self.ordered_chain()
        if not chain or chain[0]["kind"] != "csv":
            QMessageBox.information(self, _tr("Criblage"),
                                    _tr("La chaîne doit COMMENCER par le bloc « Entrée : fichier CSV ».\n\n"
                                    "L'ordre suit les liaisons que tu as tirées ; sans liaison, il suit la position "
                                    "horizontale des briques. Place donc le bloc CSV le plus à gauche, ou relie-le "
                                    "au premier filtre."))
            return
        path = str((chain[0].get("params") or {}).get("path") or "")
        if not path:
            QMessageBox.information(self, _tr("Criblage"), "Indique le fichier CSV (colonne 1 « ID », colonne 2 « SMILES »).")
            return
        from lilian.engines import manager
        st = manager.status()
        missing = []
        for b in chain:
            for need in B.BY_KIND[b["kind"]].needs:
                if not st.get(need) and need not in missing:
                    missing.append(need)
        if missing:
            QMessageBox.information(self, _tr("Criblage"), _tr("Ces blocs ont besoin de composants absents : ") +
                                    ", ".join(missing) + _tr(".\nRetire-les de la chaîne, ou regarde "
                                    "Info → Moteurs pour le détail."))
            return
        heavy_first = [i for i, b in enumerate(chain)
                       if B.BY_KIND[b["kind"]].difficulty >= 4 and
                       any(B.BY_KIND[c["kind"]].difficulty <= 2 for c in chain[i + 1:])]
        if heavy_first:
            r = QMessageBox.question(self, "Ordre des blocs",
                                     _tr("Un bloc lourd est placé AVANT un bloc rapide : tu vas payer le calcul coûteux "
                                     "sur des molécules que le filtre rapide aurait écartées.\n\nLancer quand même ?"))
            if r != QMessageBox.Yes:
                return
        wd = self._workdir()
        self.logbox.clear()
        self.logbox.appendPlainText("Code : " + self._code() + _tr("\nDossier : ") + str(wd) + "\n")
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        self.t0 = time.time()
        self.thread = ScreenThread(list(chain), wd, self.b_resume.isChecked())
        # Les lignes passent par la traduction avant l'affichage : les blocs du criblage écrivent
        # leurs messages en français depuis `screen/pipeline.py`, qui n'a pas à les connaître.
        self.thread.log.connect(lambda s: J.ajouter(self.logbox, _tr_journal(s)))
        self.thread.progress.connect(self._progress)
        self.thread.done.connect(self._finished)
        self.thread.start()

    def _progress(self, f: float, text: str):
        self.bar.setValue(int(max(0.0, min(1.0, f)) * 1000))
        self.lbl.setText(text)

    def _finished(self, res: Dict):
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.result = res
        rows = res.get("rows") or []
        if rows:
            self._fill_summary(res.get("stats") or [])
        if not res.get("ok"):
            self.lbl.setText("⚠ " + str(res.get("error"))[:300])
            self.logbox.appendPlainText("\n" + str(res.get("error")))
            return
        for b in self.out_buttons:
            b.setEnabled(True)
        dt = time.time() - self.t0
        self.lbl.setText(
            _tr("Terminé en %.0f s : %s molécule(s) retenue(s) sur %s. Fichiers « resultats.csv » "
                "(toutes, avec la raison de leur sortie) et « survivantes.csv » dans %s")
            % (dt, res["survivors"], res["total"], self._workdir()))
        if self.on_result:
            ch = self.ordered_chain()
            params = {"engine": "screen", "blocks": [b["kind"] for b in ch], "chain": ch,
                      "csv": str((ch[0].get("params") or {}).get("path") or "") if ch else "",
                      "links": list(self.canvas.links)}
            summary = {"survivors": res["survivors"], "total": res["total"]}
            self.on_result("screen", f"criblage {len(self.chain)} bloc(s)", params, summary, self._code(),
                           str(self._workdir()))

    def _ouvrir_fichiers(self):
        """Tous les fichiers du criblage, dans la fenêtre Files commune."""
        from lilian.ui.fichiers import ouvrir_fenetre
        ch = self.ordered_chain()
        res = self.result or {}
        ouvrir_fenetre(self, self._workdir(),
                       {"title": "criblage %d bloc(s)" % len(self.chain), "kind": "screen",
                        "params": {"blocks": [b["kind"] for b in ch], "chain": ch},
                        "code": self._code()},
                       {"survivors": res.get("survivors"), "total": res.get("total"),
                        "dir": str(self._workdir())},
                       titre="Files — criblage")

    def _fill_summary(self, stats: List[Dict]):
        self.summary.setRowCount(len(stats))
        for r, s in enumerate(stats):
            d = B.BY_KIND.get(s["kind"])
            vals = [_tr(d.label) if d else s["kind"], f"{d.difficulty}/5" if d else "", str(s.get("entrees", "")),
                    str(s.get("sorties", "")), str(s.get("ecartees", "")), str(s.get("erreurs", "")),
                    Path(s["fichier_retirees"]).name if s.get("fichier_retirees") else ""]
            for c, t in enumerate(vals):
                self.summary.setItem(r, c, QTableWidgetItem(t))
        self.summary.resizeColumnsToContents()

    def _export(self):
        rows = self.result.get("rows") or []
        if not rows:
            QMessageBox.information(self, "Export", "Lance d'abord un criblage.")
            return
        f, _ = QFileDialog.getSaveFileName(self, "Exporter", "criblage.csv", "CSV (*.csv)")
        if not f:
            return
        import csv as _csv
        cols = P.columns_of(rows)
        with open(f, "w", encoding="utf-8-sig", newline="") as fh:
            w = _csv.writer(fh, delimiter=";")
            w.writerow(cols)
            for row in rows:
                w.writerow([row.get(c, "") for c in cols])
        self.lbl.setText(_tr("Tableau exporté : " )+ f)
