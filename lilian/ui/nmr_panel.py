"""Panneau RMN quantique (GIAO), à droite, dans la même disposition que le panneau de calcul quantique.

Pourquoi un panneau et non une fenêtre : un calcul de RMN dure longtemps — écrans magnétiques, parfois plusieurs
conformères, plus la référence TMS — et il faut pouvoir suivre ce qui se passe sans bloquer le reste du logiciel.
On retrouve donc la même organisation que pour les calculs quantiques :

* **la configuration en haut**, avec les quatre volets de réglages (niveau et milieu, conformères, correction des
  H échangeables, référence et présentation) ;
* **une barre d'avancement** qui dit l'étape en cours : conformère, étape d'optimisation, écrans GIAO, TMS. Sans
  elle, on ne savait pas si le calcul tournait encore ;
* **les résultats au milieu** : le tableau des déplacements avec le numéro d'atome, copiable d'un bouton, et le
  spectre en bâtons ;
* **le journal en bas**.

La correction empirique des protons échangeables est désactivée par défaut, et son décalage part de zéro : il n'y a
pas de valeur universelle. Le bouton « Calibrer » la détermine à partir d'une valeur expérimentale que l'on connaît.
"""
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
                               QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                               QWidget)

from lilian.nmr import display, qmnmr
from lilian.ui.nmr_dialog import StickPlot
from lilian.ui.qmnmr_dialog import NmrSettingsWidget
from lilian.ui import journal as J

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



class NmrThread(QThread):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)

    def __init__(self, mol, workdir, settings):
        super().__init__()
        self.mol, self.workdir, self.settings = mol, workdir, settings
        self._stop = False
        self.holder: list = []

    def run(self):
        import traceback
        try:
            res = qmnmr.run_nmr(self.mol, self.workdir, self.settings, self.log.emit,
                                lambda f, t: self.progress.emit(float(f), str(t)),
                                lambda: self._stop, self.holder)
        except Exception:
            res = {"ok": False, "error": traceback.format_exc()}
        self.done.emit(res)

    def stop(self):
        self._stop = True
        for p in list(self.holder):
            try:
                p.terminate()
            except Exception:
                pass


class NmrPanel(QWidget):
    """Panneau RMN. `get_mol`, `get_view` et `workdir` sont fournis par la fenêtre principale."""

    def __init__(self, get_mol, get_view, workdir, on_result=None):
        super().__init__()
        self.get_mol, self.get_view, self.workdir = get_mol, get_view, workdir
        self.on_result = on_result
        self.thread: Optional[NmrThread] = None
        self.result: Dict = {}
        self._build()

    # ------------------------------------------------------------ interface
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(5, 5, 5, 5)
        outer.setSpacing(4)
        self.split = QSplitter(Qt.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(6)

        # ---- configuration
        top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(4)
        area = QScrollArea()
        area.setWidgetResizable(True)
        self.cfg = NmrSettingsWidget(self)
        area.setWidget(self.cfg)
        tv.addWidget(area, 1)

        row = QHBoxLayout()
        row.setSpacing(4)
        self.b_run = QPushButton("▶ Lancer la RMN")
        self.b_run.setObjectName("go")
        self.b_run.clicked.connect(self.start)
        self.b_stop = QPushButton("■")
        self.b_stop.setObjectName("stop")
        self.b_stop.setEnabled(False)
        self.b_stop.setToolTip("Arrêter le calcul")
        self.b_stop.clicked.connect(self._stop)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setFormat("%p%")
        row.addWidget(self.b_run, 1)
        row.addWidget(self.b_stop)
        row.addWidget(self.bar, 1)
        tv.addLayout(row)
        self.lbl = QLabel("Prêt. Les écrans GIAO durent plusieurs minutes : l'avancement s'affiche ci-dessus.")
        self.lbl.setWordWrap(True)
        self.lbl.setObjectName("status")
        tv.addWidget(self.lbl)

        # ---- résultats
        self.tabs = QTabWidget()
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Atome", "Noyau", "δ (ppm)", "σ (ppm)", "Équivalents"])
        self.table.horizontalHeader().setStretchLastSection(True)
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(self.table, 1)
        brow = QHBoxLayout()
        b_copy = QPushButton("Copier le tableau")
        b_copy.setToolTip("Copie les déplacements avec le numéro d'atome, en colonnes séparées par des tabulations "
                          "— collable directement dans un tableur")
        b_copy.clicked.connect(self._copy_table)
        b_csv = QPushButton("Enregistrer en CSV")
        b_csv.clicked.connect(self._save_csv)
        self.b_values = QPushButton("Afficher les valeurs sur la molécule")
        self.b_values.setCheckable(True)
        self.b_values.setEnabled(False)
        self.b_values.setToolTip("Écrit chaque déplacement à côté de son atome dans la vue 3D. Les valeurs "
                                 "disparaissent aussi quand on referme ce panneau.")
        self.b_values.toggled.connect(self._toggle_values)
        self.b_cal = QPushButton("Calibrer les H échangeables…")
        self.b_cal.setToolTip("Détermine le décalage empirique à partir d'un déplacement expérimental connu")
        self.b_cal.setEnabled(False)
        self.b_cal.clicked.connect(self._calibrate)
        brow.addWidget(self.b_values)
        brow.addWidget(b_copy)
        brow.addWidget(b_csv)
        brow.addWidget(self.b_cal)
        brow.addStretch(1)
        pl.addLayout(brow)
        self.tabs.addTab(page, "Déplacements")
        self.spec_host = QWidget()
        sv = QVBoxLayout(self.spec_host)
        sv.setContentsMargins(0, 0, 0, 0)
        self.spec: Optional[QWidget] = None
        self._spec_layout = sv
        self.tabs.addTab(self.spec_host, "Spectre")
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.tabs.addTab(self.notes, "Méthode et limites")
        # Les fichiers du calcul, comme pour le quantique et la dynamique : un calcul RMN produit la
        # fonction d'onde, les écrans et la référence TMS, et il n'y avait aucun moyen de les
        # récupérer sans aller fouiller le dossier à la main.
        from lilian.ui.fichiers import PanneauFichiers
        self.files_tab = PanneauFichiers()
        self.tabs.addTab(self.files_tab, "Files")

        # ---- journal
        logw = QWidget()
        lv = QVBoxLayout(logw)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(2)
        cap = QLabel("Journal")
        cap.setStyleSheet("font-size:11px;font-weight:bold;")
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setObjectName("journal")
        lv.addWidget(cap)
        lv.addWidget(self.log, 1)

        self.split.addWidget(top)
        self.split.addWidget(self.tabs)
        self.split.addWidget(logw)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 3)
        self.split.setStretchFactor(2, 1)
        outer.addWidget(self.split, 1)

    # ------------------------------------------------------------ calcul
    def start(self):
        m = self.get_mol()
        if not m.atoms:
            QMessageBox.information(self, "RMN", "Dessine d'abord une molécule.")
            return
        if self.thread and self.thread.isRunning():
            return
        s = self.cfg.values()
        self.log.clear()
        self.bar.setValue(0)
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        n = "1 conformère" if not s.conformers else "jusqu'à %d conformères" % s.n_conf_max
        self.lbl.setText(_tr("Calcul lancé : %s, %s%s.") % (n, qmnmr.pyscfrun.level_slug(s.level_index),
                                                       ", TMS calculé" if s.tms_reference else ""))
        self.thread = NmrThread(m, self.workdir(), s)
        self.thread.log.connect(self._on_log)
        self.thread.progress.connect(self._on_progress)
        self.thread.done.connect(self._finished)
        self.thread.start()

    def _stop(self):
        if self.thread:
            self.thread.stop()
            self.lbl.setText("Arrêt demandé…")

    def _on_log(self, line: str):
        J.ajouter(self.log, _tr_journal(line))

    def _on_progress(self, frac: float, text: str):
        self.bar.setValue(int(max(0.0, min(1.0, frac)) * 1000))
        self.lbl.setText(text)

    def restore(self, record: dict) -> str:
        """Rouvre un calcul RMN déjà fait."""
        from lilian.ui import relire
        return relire.rejouer(self, record,
                              lambda res: setattr(self, "_last_params", relire.parametres(record)))

    def _finished(self, res: Dict):
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.result = res or {}
        if not res.get("ok"):
            self.bar.setValue(0)
            self.lbl.setText("⚠ " + str(res.get("error", "échec"))[:300])
            return
        self.bar.setValue(1000)
        preds = res.get("preds") or []
        self._fill(preds, res)
        self.lbl.setText(_tr("Terminé : %d signal(s). Référence : %s.") % (len(preds), res.get("reference_how", "—")))
        m = self.get_mol()
        m.push_undo()
        self.b_values.setEnabled(True)
        self.b_values.setChecked(True)
        self.b_values.setText("Masquer les valeurs sur la molécule")
        display.apply_notes(m, preds)
        self.b_cal.setEnabled(any(p.get("polar") for p in preds))
        self._poser_fichiers(res)
        if self.on_result:
            self.on_result(res)

    def _poser_fichiers(self, res, record=None):
        """Remplit l'onglet Files depuis le dossier du calcul."""
        f = getattr(self, "files_tab", None)
        if f is None:
            return
        d = (res or {}).get("dir") or (record or {}).get("folder") or ""
        try:
            f.poser(d, record or {"title": "RMN", "kind": "nmr",
                                  "params": getattr(self, "_last_params", {}),
                                  "code": (res or {}).get("code", "")}, res)
        except Exception:
            pass

    def show_values(self, on: bool):
        """Écrit ou efface les déplacements sur la molécule en 3D."""
        m = self.get_mol()
        if m is None or not m.atoms:
            return
        if on and self.result.get("predictions"):
            display.apply_notes(m, self.result["predictions"])
        else:
            display.clear_notes(m)
        v = self.get_view()
        if v is not None:
            v.update()

    def _toggle_values(self, on: bool):
        self.b_values.setText("Masquer les valeurs sur la molécule" if on
                              else "Afficher les valeurs sur la molécule")
        self.show_values(on)

    def reset_panel(self) -> bool:
        """Remet le panneau à neuf. Appelé quand on le referme : les résultats sont déjà dans l'onglet
        « Résultats » de la session, et rouvrir le panneau doit donner une page blanche prête pour un nouveau
        calcul, pas les restes du précédent. Renvoie False si un calcul tourne (on ne touche à rien)."""
        if self.thread and self.thread.isRunning():
            return False
        self.show_values(False)          # les ppm ne doivent pas survivre à la fermeture du panneau
        self.result = {}
        self.b_values.setChecked(False)
        self.b_values.setText("Afficher les valeurs sur la molécule")
        self.b_values.setEnabled(False)
        self.table.setRowCount(0)
        self.log.clear()
        self.bar.setValue(0)
        self.b_run.setEnabled(True)
        self.b_stop.setEnabled(False)
        self.b_cal.setEnabled(False)
        if self.spec is not None:
            self.spec.setParent(None)
            self.spec.deleteLater()
            self.spec = None
        self.lbl.setText("Prêt.")
        return True

    # ------------------------------------------------------------ affichage
    def _fill(self, preds: List[Dict], res: Dict):
        self.table.setRowCount(len(preds))
        for r, p in enumerate(preds):
            el = "C" if p["nucleus"] == "13C" else "H"
            # Les protons ÉCHANGEABLES sont signalés. Leur déplacement expérimental vient pour l'essentiel
            # de liaisons hydrogène entre molécules, que ni le vide ni un solvant implicite ne reproduisent :
            # mesuré ici sur l'éthanol, PBE0/def2-SVP donne le OH à −0,5 ppm contre ~2,6 ppm observé, alors
            # que CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) tombent justes. La valeur n'est pas un
            # bogue, elle décrit une molécule isolée ; la laisser sans mention, en revanche, induit en erreur.
            pol = p.get("polar") or ""
            vals = ["%s%d" % (el, p["atom"] + 1), p["nucleus"],
                    "%.2f" % p["shift"], ("%.2f" % p["sigma"]) if p.get("sigma") is not None else "",
                    ", ".join(str(j + 1) for j in (p.get("atoms") or [])) or ""]
            if pol:
                vals[4] = (vals[4] + "  " if vals[4] else "") + "⚠ %s échangeable" % pol
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 2:
                    it.setForeground(QColor(150, 110, 0) if pol else QColor(58, 111, 216))
                if pol:
                    it.setToolTip(_tr("Proton échangeable (%s) : son déplacement réel vient surtout des liaisons "
                                  "hydrogène entre molécules, absentes d'un calcul sur molécule isolée. "
                                  "Compte plusieurs ppm d'écart, et utilise « Calibrer les H échangeables… » "
                                  "pour recaler sur une valeur mesurée dans TES conditions.") % pol)
                self.table.setItem(r, c, it)
        self.table.resizeColumnsToContents()
        # Deux spectres : 13C (0–220 ppm) et 1H (0–12 ppm), aux échelles usuelles.
        while self._spec_layout.count():
            w = self._spec_layout.takeAt(0).widget()
            if w:
                w.deleteLater()
        for nucleus, lo, hi in (("13C", 0.0, 220.0), ("1H", 0.0, 12.0)):
            sub = [p for p in preds if p["nucleus"] == nucleus]
            if not sub:
                continue
            cap = QLabel("<b>%s</b>  (%d signaux)" % (nucleus, len(sub)))
            cap.setTextFormat(Qt.RichText)
            self._spec_layout.addWidget(cap)
            self._spec_layout.addWidget(StickPlot(sub, lo, hi), 1)
        notes = list(res.get("notes") or [])
        if any(p.get("polar") for p in preds):
            notes.append(
                _tr("Protons échangeables (O–H, N–H, S–H) : leur déplacement expérimental provient en grande "
                "partie de liaisons hydrogène INTERMOLÉCULAIRES, qu'un calcul sur molécule isolée — même "
                "avec un solvant implicite — ne contient pas. Mesuré sur l'éthanol à PBE0/def2-SVP : le OH "
                "ressort à +0,14 ppm avec C-PCM/CDCl₃ et à −0,52 ppm sans solvant, contre environ 2,6 ppm "
                "observé, tandis que "
                "CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) sont justes. Ces lignes sont marquées d'un "
                "⚠ dans le tableau. Le bouton « Calibrer les H échangeables… » permet de recaler à partir "
                "d'un déplacement mesuré dans vos conditions, qui dépendent du solvant, de la concentration "
                "et de la température."))
        txt = ["Écrans magnétiques GIAO calculés par PySCF.",
               "Référence : %s." % res.get("reference_how", "—"),
               "Conformères : %d calculé(s), %d retenu(s) — poids %s."
               % (res.get("n_conf", 1), res.get("n_kept", 1),
                  ", ".join("%.0f %%" % (100 * x) for x in (res.get("weights") or [1.0]))),
               _tr("Niveau : %s ; milieu : %s.")
               % (res.get("level", "—"), res.get("solvent", "—")),
               ""]
        if notes:
            txt.append(_tr("Limites signalées par le calcul :"))
            txt += ["  · " + n for n in notes]
        self.notes.setPlainText("\n".join(txt))

    def _table_text(self, sep: str = "\t") -> str:
        heads = [self.table.horizontalHeaderItem(c).text() for c in range(self.table.columnCount())]
        lines = [sep.join(heads)]
        for r in range(self.table.rowCount()):
            lines.append(sep.join((self.table.item(r, c).text() if self.table.item(r, c) else "")
                                  for c in range(self.table.columnCount())))
        return "\n".join(lines)

    def _copy_table(self):
        QApplication.clipboard().setText(self._table_text())
        self.lbl.setText("Tableau copié (collable dans un tableur).")

    def _save_csv(self):
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer les déplacements"), "rmn.csv", "CSV (*.csv)")
        if not f:
            return
        with open(f, "w", encoding="utf-8-sig") as fh:
            fh.write(self._table_text(";"))
        self.lbl.setText(_tr("Enregistré : %s") % f)

    # ------------------------------------------------------------ calibration des H échangeables
    def _calibrate(self):
        """Détermine le décalage empirique d'un O–H, N–H ou S–H à partir d'un déplacement mesuré.

        Plutôt qu'une constante inventée : l'utilisateur donne le δ expérimental d'un proton échangeable de SA
        molécule, dans SON solvant et à SA concentration, et Lilian retient l'écart avec la valeur calculée. C'est
        la seule façon honnête de corriger ce que le continuum ne décrit pas — la liaison hydrogène.
        """
        preds = [p for p in (self.result.get("preds") or []) if p.get("polar")]
        if not preds:
            QMessageBox.information(self, "Calibration", "Aucun proton échangeable (O–H, N–H, S–H) dans ce résultat.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Calibrer les protons échangeables")
        v = QVBoxLayout(dlg)
        intro = QLabel("Le déplacement d'un proton échangeable dépend du solvant, de la concentration et de la "
                       "température : il n'existe pas de correction universelle. Donne la valeur <b>mesurée</b> "
                       "pour un de ces protons, dans tes conditions, et Lilian en déduit le décalage à appliquer "
                       "aux protons du même type.")
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.RichText)
        v.addWidget(intro)
        f = QFormLayout()
        pick = QSpinBox()
        pick.setRange(1, len(preds))
        rows = QLabel("")
        rows.setText("<br>".join("%d : %s%d (%s) — calculé %.2f ppm"
                                 % (i + 1, "H", p["atom"] + 1, p["polar"], p["shift"])
                                 for i, p in enumerate(preds)))
        rows.setTextFormat(Qt.RichText)
        exp = QDoubleSpinBox()
        exp.setRange(-5.0, 20.0)
        exp.setDecimals(2)
        exp.setValue(float(preds[0]["shift"]))
        exp.setSuffix(" ppm")
        f.addRow(rows)
        f.addRow("Proton n°", pick)
        f.addRow(_tr("δ expérimental"), exp)
        v.addLayout(f)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        if not dlg.exec():
            return
        p = preds[pick.value() - 1]
        kind = p["polar"]
        delta = float(exp.value()) - float(p["shift"])
        box = self.cfg.ps.get(kind)
        if box is not None:
            box.setValue(round(box.value() + delta, 2))
        self.cfg.polar.setChecked(True)
        self.lbl.setText(_tr("Décalage %s réglé à %+.2f ppm d'après ta mesure. Relance le calcul pour l'appliquer.")
                         % (kind, self.cfg.ps[kind].value()))
