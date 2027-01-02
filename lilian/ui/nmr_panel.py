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

La correction empirique des hydrogènes échangeables est désactivée par défaut, et son décalage part de zéro : il n'y a
pas de valeur universelle. Le bouton « Calibrer » la détermine à partir d'une valeur expérimentale que l'on connaît.
"""
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QThread, Signal, QPoint
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QScrollArea, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
                               QTextBrowser, QVBoxLayout, QWidget)

from lilian.ui.enrouler import Enrouler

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
        brow = Enrouler(ecart=6)
        b_copy = QPushButton("Copier le tableau")
        b_copy.setToolTip("Copie les déplacements avec le numéro d'atome, en colonnes séparées par des tabulations "
                          "— collable directement dans un tableur")
        b_copy.clicked.connect(self._copy_table)
        b_csv = QPushButton("Enregistrer en CSV")
        b_csv.clicked.connect(self._save_csv)
        # DEUX BOUTONS, UN PAR NOYAU. Un spectre ¹H et un spectre ¹³C ne se lisent pas au même
        # moment : tout écrire ensemble sur une molécule un peu grande donne un nuage de nombres où
        # l'on ne trouve plus rien. Chacun s'allume et s'éteint de son côté.
        self.b_values_h = QPushButton("Valeurs ¹H sur la molécule")
        self.b_values_c = QPushButton("Valeurs ¹³C sur la molécule")
        for b, aide in ((self.b_values_h, "Écrit chaque déplacement ¹H à côté de son hydrogène dans la "
                                          "vue 3D. Les valeurs disparaissent aussi quand on referme ce "
                                          "panneau."),
                        (self.b_values_c, "Écrit chaque déplacement ¹³C à côté de son carbone dans la "
                                          "vue 3D. Les valeurs disparaissent aussi quand on referme ce "
                                          "panneau.")):
            b.setCheckable(True)
            b.setEnabled(False)
            b.setToolTip(aide)
            b.toggled.connect(self._toggle_values)
        #: Conservé pour le code qui s'adressait à un bouton unique.
        self.b_values = self.b_values_h
        self.b_cal = QPushButton("Calibrer les H échangeables…")
        self.b_cal.setToolTip("Détermine le décalage empirique à partir d'un déplacement expérimental connu")
        self.b_cal.setEnabled(False)
        self.b_cal.clicked.connect(self._calibrate)
        self.b_values_tous = QPushButton(_tr("Valeurs sur TOUS les atomes"))
        self.b_values_tous.setToolTip(_tr("Affiche d'un coup les deux noyaux, ¹H et ¹³C, sur toute "
                                          "la molécule."))
        self.b_values_tous.setEnabled(False)
        self.b_values_tous.clicked.connect(self._valeurs_partout)
        self.chk_sel = QCheckBox(_tr("seulement la sélection"))
        self.chk_sel.setToolTip(_tr("N'écrit les déplacements que sur les atomes sélectionnés dans "
                                    "la vue. Sur une grosse molécule, tout afficher donne un nuage "
                                    "de nombres superposés."))
        self.chk_sel.setEnabled(False)
        self.chk_sel.toggled.connect(lambda *_a: self._toggle_values())
        # LA RANGÉE PASSE À LA LIGNE, et c'est tout le correctif de la largeur bloquée.
        #
        # LE DÉFAUT : « l'onglet RMN est énorme (75 % de l'écran) et j'arrive pas à réduire sa
        # taille, ça bloque comme si la taille minimale était atteinte ». Elle l'était : une
        # rangée horizontale Qt a pour largeur minimale la SOMME des largeurs minimales de ce
        # qu'elle contient. Sept boutons aux intitulés explicites — 162, 167, 179, 151, 111,
        # 123 et 184 pixels — font 1 077 pixels à eux seuls, et le panneau entier 1 127. Sur un
        # écran de 1 500 pixels, cela fait bien les trois quarts, et aucune poignée ne peut
        # descendre en dessous : ce n'était pas un blocage mais une contrainte, correctement
        # appliquée, à partir d'un besoin que personne n'avait voulu.
        #
        # `Enrouler` a pour largeur minimale le MAXIMUM de ses éléments et non leur somme :
        # quand la place manque, les boutons passent à la ligne au lieu d'exiger de la place.
        # Le panneau retombe à la largeur du plus large bouton, soit 184 pixels.
        brow.addWidget(self.b_values_h)
        brow.addWidget(self.b_values_c)
        brow.addWidget(self.b_values_tous)
        brow.addWidget(self.chk_sel)
        brow.addWidget(b_copy)
        brow.addWidget(b_csv)
        brow.addWidget(self.b_cal)
        pl.addLayout(brow)
        # « Déplacements » tout court sert AUSSI à l'outil de déplacement de la vue 3D, et
        # une table de traduction ne distingue pas deux sens du même mot : l'onglet de RMN
        # s'affichait « Displacements », qui ne veut rien dire pour un chimiste.
        self.tabs.addTab(page, "Déplacements chimiques")
        self.spec_host = QWidget()
        hote = QVBoxLayout(self.spec_host)
        hote.setContentsMargins(0, 0, 0, 0)
        hote.setSpacing(3)
        reglages = Enrouler(ecart=6)
        self.chk_multi = QCheckBox("Multiplicité estimée")
        self.chk_multi.setChecked(True)
        self.chk_multi.setToolTip(
            "Règle du n+1 : un hydrogène voisin de n hydrogènes équivalents donne n+1 raies, dans "
            "les proportions du triangle de Pascal. Le CH₃ d'un éthyle, voisin des deux H du "
            "CH₂, sort en triplet 1:2:1.\n\n"
            "L'ÉCARTEMENT N'EST PAS À L'ÉCHELLE : un couplage de 7 Hz à 400 MHz vaut 0,0175 ppm, "
            "soit moins d'un pixel sur cet axe. La forme du massif est juste, son étalement est "
            "indicatif. Aucune constante de couplage n'est calculée — un calcul GIAO n'en donne "
            "pas.")
        self.chk_integration = QCheckBox("Nombre de H au-dessus de chaque pic")
        self.chk_integration.setToolTip(
            "Écrit « 3H », « 2H »… au-dessus de chaque massif, sous une accolade qui embrasse "
            "toutes ses raies. Les H magnétiquement équivalents sont comptés ensemble.")
        self.chk_multi.toggled.connect(self._reglages_du_spectre)
        self.chk_integration.toggled.connect(self._reglages_du_spectre)
        reglages.addWidget(self.chk_multi)
        reglages.addWidget(self.chk_integration)
        self.b_png = QPushButton("Enregistrer en PNG (600 dpi)")
        self.b_png.setToolTip(
            "Écrit le ou les spectres dans une image à 600 points par pouce — la résolution "
            "demandée par la plupart des revues pour une figure au trait.\n\n"
            "Le tracé est REDESSINÉ à cette taille, il n'est pas agrandi : les traits et les "
            "caractères restent nets au lieu de se pixeliser.")
        self.b_png.setEnabled(False)
        self.b_png.clicked.connect(self._enregistrer_le_spectre)
        reglages.addWidget(self.b_png)
        # L'INTERVALLE DE L'AXE, RÉGLÉ AU CHIFFRE.
        #
        # Le propane donne deux signaux ¹H à 0,86 et 0,98 ppm. Sur l'axe conventionnel de 0 à
        # 12 ppm, l'écart entre les deux — précisément ce qu'on veut lire — tombe sous le
        # pixel. Il existait bien une molette et un bouton « ajuster aux pics », mais ni l'un
        # ni l'autre ne permet de DIRE la fenêtre qu'on veut : on tâtonne. Deux champs par
        # noyau règlent la question, et l'axe entier se réétale sur l'intervalle demandé.
        self.ppm = {}
        for noyau, lo, hi, borne in (("1H", 0.0, 12.0, 60.0), ("13C", 0.0, 220.0, 400.0)):
            etiquette = QLabel(_tr("Intervalle %s :") % ("¹H" if noyau == "1H" else "¹³C"))
            a = QDoubleSpinBox()
            b = QDoubleSpinBox()
            for s, v in ((a, lo), (b, hi)):
                s.setRange(-borne, borne)
                s.setDecimals(2)
                s.setSingleStep(0.5 if noyau == "1H" else 5.0)
                s.setValue(v)
                s.setSuffix(_tr(" ppm"))
                s.setMaximumWidth(110)
            a.setToolTip(_tr("Début de l'axe. Resserrer l'intervalle ÉTALE les pics : deux "
                             "signaux à 0,86 et 0,98 ppm se confondent sur 0–12 ppm et se "
                             "séparent nettement sur 0–2."))
            b.setToolTip(a.toolTip())
            a.valueChanged.connect(lambda *_a, n=noyau: self._poser_l_intervalle(n))
            b.valueChanged.connect(lambda *_a, n=noyau: self._poser_l_intervalle(n))
            self.ppm[noyau] = (a, b)
            reglages.addWidget(etiquette)
            reglages.addWidget(a)
            reglages.addWidget(b)
        hote.addLayout(reglages)
        corps = QWidget()
        sv = QVBoxLayout(corps)
        sv.setContentsMargins(0, 0, 0, 0)
        hote.addWidget(corps, 1)
        self.spec: Optional[QWidget] = None
        self._spec_layout = sv
        self._traces: List[QWidget] = []
        self.tabs.addTab(self.spec_host, "Spectre")
        # ---- CE QUI A SERVI AU CALCUL.
        #
        # « c'est très opaque » : le panneau donnait un tableau de déplacements et rien sur ce
        # dont ils sortaient — quelle référence, combien de conformères, lesquels, de combien ils
        # diffèrent. Un écran qu'on ne peut pas rattacher à une structure ne se vérifie pas.
        self.infos = QTextBrowser()
        self.infos.setOpenExternalLinks(False)
        self.tabs.addTab(self.infos, "Informations générales")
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

    def _dossier_de_travail(self) -> str:
        """Le dossier du calcul, que `workdir` soit un chemin ou une fonction qui le donne.

        Les deux usages coexistent : la fenêtre principale passe une fonction, parce que le
        dossier dépend du genre de calcul et n'existe qu'au moment de lancer ; les essais
        passent un chemin déjà créé. Écrire `self._dossier_de_travail()` partout tombe sur le second,
        écrire `self.workdir` tombe sur le premier. Un seul endroit tranche.
        """
        w = self.workdir
        try:
            return str(w() if callable(w) else w)
        except Exception:
            return ""

    # ------------------------------------------------------------ calcul
    def start(self):
        m = self.get_mol()
        if not m.atoms:
            QMessageBox.information(self, "RMN", "Dessine d'abord une molécule.")
            return
        if self.thread and self.thread.isRunning():
            return
        s = self.cfg.values()
        # LE CODE DE REPRODUCTIBILITÉ EST FABRIQUÉ ICI, AU LANCEMENT.
        #
        # Il ne l'était pas, et c'est la cause réelle de « double-clic sur le résultat ne
        # rouvre rien ». Le panneau RMN enregistrait son résultat avec un dossier VIDE et un
        # code VIDE ; la liste des résultats recevait donc une entrée qui ne désignait aucun
        # calcul, et la réouverture répondait, à juste titre, qu'il n'y avait rien à rouvrir.
        # Les correctifs précédents portaient sur la LECTURE de ces données — ils étaient
        # justes et sans objet, puisque rien n'était écrit.
        #
        # Deux chemins mènent à un calcul RMN : le panneau de calcul, qui fabriquait son code
        # depuis toujours, et ce panneau-ci, qui ne le faisait pas. Une obligation du projet —
        # tout calcul produit un code unique — tenue à un endroit sur deux ne tient pas.
        self._params = {
            "engine": "pyscf", "task": "nmr",
            "level": qmnmr.pyscfrun.level_slug(s.level_index),
            "solvent": [s.pcm_model, s.solvent], "charge": s.charge, "mult": s.multiplicity,
            "conformers": s.conformers, "n_conf_max": s.n_conf_max,
            "boltzmann_cut": s.boltzmann_cut, "temperature": s.temperature,
            "optimize": s.optimize, "tms": s.tms_reference,
            "polar_correction": s.polar_correction, "polar_shifts": dict(s.polar_shifts),
            "average_equivalent": s.average_equivalent}
        try:
            from lilian.repro import code as _repro
            els = [a.el for a in m.atoms]
            xyz = [(a.x, a.y, a.z) for a in m.atoms]
            self._params["code"] = _repro.encode_nmr(self._params, _repro.xyz_hash(els, xyz))
        except Exception as e:
            # UN ÉCHEC ICI SE VOIT DANS LE JOURNAL, il ne disparaît pas.
            #
            # La première version de ces lignes lisait `a.element`, attribut qui n'existe pas —
            # il s'appelle `el`. L'exception était avalée par un `except` muet, le code
            # ressortait vide, et le symptôme se manifestait beaucoup plus loin : un résultat
            # sans code, donc impossible à rouvrir. Un `except` qui ne dit rien transforme une
            # faute de frappe en défaut de comportement, et déplace le diagnostic à l'autre
            # bout du logiciel.
            #
            # Le calcul continue tout de même : le dossier suffit à rouvrir le résultat, et
            # perdre un code vaut mieux que perdre un calcul.
            self._params["code"] = ""
            J.ajouter(self.log, _tr("Code de reproductibilité non calculé : %s")
                      % tr_erreur(e))
        self._dossier = self._dossier_de_travail()
        self.log.clear()
        self.bar.setValue(0)
        self.b_run.setEnabled(False)
        self.b_stop.setEnabled(True)
        n = "1 conformère" if not s.conformers else _tr("jusqu'à %d conformères") % s.n_conf_max
        self.lbl.setText(_tr("Calcul lancé : %s, %s%s.") % (n, qmnmr.pyscfrun.level_slug(s.level_index),
                                                       ", TMS calculé" if s.tms_reference else ""))
        self.thread = NmrThread(m, self._dossier_de_travail(), s)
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
        # Le dossier et le code rejoignent le résultat : c'est par eux que la liste des
        # résultats saura quoi rouvrir. `run_nmr` pose déjà « dir » ; on ne l'écrase que s'il
        # manque, pour ne pas contredire le moteur.
        res.setdefault("dir", getattr(self, "_dossier", "") or self._dossier_de_travail())
        if not res.get("code"):
            res["code"] = (getattr(self, "_params", None) or {}).get("code", "")
        res.setdefault("params", getattr(self, "_params", {}) or {})
        preds = res.get("preds") or []
        self._fill(preds, res)
        self.lbl.setText(_tr("Terminé : %d signal(s). Référence : %s.") % (len(preds), res.get("reference_how", "—")))
        m = self.get_mol()
        m.push_undo()
        # Les deux boutons s'activent ; seul ¹H s'allume, parce que c'est le spectre qu'on regarde
        # d'abord et que les deux ensemble se marchent dessus sur une molécule un peu grande.
        for b in (self.b_values_h, self.b_values_c, self.b_values_tous, self.chk_sel):
            b.setEnabled(True)
        self.b_values_c.setChecked(False)
        self.b_values_h.setChecked(True)
        # ÉCRIRE LES VALEURS SUR LA MOLÉCULE EST UN CONFORT, PAS LE RÉSULTAT.
        #
        # Cet appel était nu au milieu de `_finished`. Comme `_finished` sert aussi à ROUVRIR
        # un calcul enregistré, la moindre exception ici — une clé absente dans un vieux
        # fichier, une molécule dont les indices ne correspondent plus à ceux du calcul —
        # emportait toute la réouverture : ni tableau, ni spectre, ni fichiers, et un message
        # parlant d'un affichage impossible. Or le tableau et le spectre étaient déjà prêts.
        # On isole donc l'étape accessoire, et l'on dit ce qui s'est passé sans rien perdre.
        try:
            self._toggle_values()
        except Exception as e:
            self.b_values_h.setChecked(False)
            self.lbl.setText(self.lbl.text() + _tr("  (les valeurs n'ont pas pu être écrites "
                                                   "sur la molécule : %s)") % tr_erreur(e))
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
        """Écrit ou efface les déplacements sur la molécule en 3D.

        LA CLÉ ÉTAIT FAUSSE. On relisait `result["predictions"]`, que rien n'écrit jamais — le
        résultat range ses signaux sous `preds`. La condition était donc toujours fausse et l'on
        tombait dans la branche qui EFFACE : une fois les valeurs cachées, les redemander les
        effaçait à nouveau. Le bouton « afficher » ne remettait rien, et ce silence ressemblait à
        un bouton mort plutôt qu'à une clé mal orthographiée.
        """
        m = self.get_mol()
        if m is None or not m.atoms:
            return
        preds = self.result.get("preds") or []
        noyaux = set()
        if self.b_values_h.isChecked():
            noyaux.add("1H")
        if self.b_values_c.isChecked():
            noyaux.add("13C")
        selection = None
        if self.chk_sel.isChecked():
            selection = self._atomes_selectionnes()
        if on and preds and noyaux:
            display.apply_notes(m, preds, noyaux=noyaux, selection=selection)
        else:
            display.clear_notes(m)
        v = self.get_view()
        if v is not None:
            v.update()

    def _valeurs_partout(self):
        """Les deux noyaux d'un coup, sur toute la molécule."""
        self.chk_sel.setChecked(False)
        self.b_values_h.setChecked(True)
        self.b_values_c.setChecked(True)
        self._toggle_values()

    def _atomes_selectionnes(self):
        """Les indices sélectionnés dans la vue, ou None si la vue n'en propose pas.

        Rendre None plutôt qu'un ensemble vide est important : un ensemble vide signifierait
        « n'écrire sur aucun atome », ce qui n'est pas ce que veut quelqu'un qui coche la case
        sans avoir encore rien sélectionné — il verrait la molécule se vider sans comprendre.
        """
        m = self.get_mol()
        if m is None:
            return None
        sel = {i for i, a in enumerate(m.atoms) if getattr(a, "selected", False)}
        return sel or None

    def _toggle_values(self, _on: bool = False):
        """Les deux boutons écrivent dans la MÊME légende : on la réécrit entière à chaque fois.

        Sans cela, décocher ¹³C effacerait aussi les valeurs ¹H, puisque les notes sont portées par
        les atomes et non par deux couches séparées.
        """
        h, c = self.b_values_h.isChecked(), self.b_values_c.isChecked()
        self.b_values_h.setText("Masquer les valeurs ¹H" if h else "Valeurs ¹H sur la molécule")
        self.b_values_c.setText("Masquer les valeurs ¹³C" if c else "Valeurs ¹³C sur la molécule")
        self.show_values(h or c)

    def reset_panel(self) -> bool:
        """Remet le panneau à neuf. Appelé quand on le referme : les résultats sont déjà dans l'onglet
        « Résultats » de la session, et rouvrir le panneau doit donner une page blanche prête pour un nouveau
        calcul, pas les restes du précédent. Renvoie False si un calcul tourne (on ne touche à rien)."""
        if self.thread and self.thread.isRunning():
            return False
        self.show_values(False)          # les ppm ne doivent pas survivre à la fermeture du panneau
        self.result = {}
        for b in (self.b_values_h, self.b_values_c):
            b.setChecked(False)
            b.setEnabled(False)
        self.b_values_h.setText("Valeurs ¹H sur la molécule")
        self.b_values_c.setText("Valeurs ¹³C sur la molécule")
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
            # Les hydrogènes ÉCHANGEABLES sont signalés. Leur déplacement expérimental vient pour l'essentiel
            # de liaisons hydrogène entre molécules, que ni le vide ni un solvant implicite ne reproduisent :
            # mesuré ici sur l'éthanol, PBE0/def2-SVP donne le OH à −0,5 ppm contre ~2,6 ppm observé, alors
            # que CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) tombent justes. La valeur n'est pas un
            # bogue, elle décrit une molécule isolée ; la laisser sans mention, en revanche, induit en erreur.
            pol = p.get("polar") or ""
            # L'INDEX DE L'ATOME SE LIT AVEC PRUDENCE, et ce n'est pas de la superstition.
            #
            # `p["atom"]` en accès direct faisait tomber TOUTE la réouverture sur une
            # `KeyError` nue dès qu'un résultat ne portait pas exactement cette clé — un
            # fichier écrit par une version antérieure, un résultat importé, un calcul où seul
            # le groupe d'équivalence `atoms` avait été rempli. Le symptôme côté utilisateur
            # est celui qu'il a décrit : « double-clic sur le résultat ne rouvre pas les
            # résultats précédemment calculés ». Rien ne s'ouvrait, et le tableau restait à
            # moitié rempli, parce que l'exception survenait au milieu du remplissage.
            #
            # Le représentant du groupe est une information REDONDANTE : s'il manque, le
            # premier atome du groupe le remplace sans rien perdre. Un résultat sur le disque
            # ne doit jamais devenir illisible pour une clé absente.
            idx = p.get("atom")
            if idx is None:
                grp = p.get("atoms") or []
                idx = grp[0] if grp else 0
            vals = ["%s%d" % (el, int(idx) + 1), p["nucleus"],
                    "%.2f" % p["shift"],
                    ("%.2f" % p["sigma"]) if p.get("sigma") is not None else "",
                    ", ".join(str(j + 1) for j in (p.get("atoms") or [])) or ""]
            if pol:
                # Traduit ICI : la cellule porte un texte composé, que le traducteur d'interface
                # ne peut pas reconnaître — il ne cherche que des chaînes entières.
                vals[4] = (vals[4] + "  " if vals[4] else "") + _tr("⚠ %s échangeable") % pol
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if c == 2:
                    it.setForeground(QColor(150, 110, 0) if pol else QColor(58, 111, 216))
                if pol:
                    it.setToolTip(_tr("Hydrogène échangeable (%s) : son déplacement réel vient surtout des liaisons "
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
        self._traces = []
        mol = self.get_mol()
        for nucleus, lo, hi in (("13C", 0.0, 220.0), ("1H", 0.0, 12.0)):
            champs = getattr(self, "ppm", {}).get(nucleus)
            if champs is not None:
                lo, hi = float(champs[0].value()), float(champs[1].value())
                if hi <= lo:
                    lo, hi = (0.0, 220.0) if nucleus == "13C" else (0.0, 12.0)
            sub = [p for p in preds if p["nucleus"] == nucleus]
            if not sub:
                continue
            cap = QLabel(_tr("<b>%s</b>  (%d signaux)") % (nucleus, len(sub)))
            cap.setTextFormat(Qt.RichText)
            self._spec_layout.addWidget(cap)
            trace = StickPlot(sub, lo, hi, mol=mol, tous=preds)
            trace.noyau = nucleus                 # sert à nommer le fichier quand il y en a deux
            trace.poser_multiplicite(self.chk_multi.isChecked())
            trace.poser_integration(self.chk_integration.isChecked())
            self._traces.append(trace)
            self._spec_layout.addWidget(trace, 1)
            # DEUX BOUTONS D'ÉCHELLE, parce que l'échelle conventionnelle peut tout écraser.
            #
            # Le propane donne deux signaux ¹H, à 0,86 et 0,98 ppm. Sur l'axe de 0 à 12 ppm, ils
            # tombent dans le même millimètre : l'écart entre les deux, qui est précisément ce
            # qu'on veut lire, n'est plus visible. « Ajuster aux pics » cadre sur les signaux ;
            # l'échelle entière reste à un clic, et la molette zoome librement.
            rang = Enrouler(ecart=6)
            b_fit = QPushButton(_tr("Ajuster aux pics"))
            b_fit.setToolTip(_tr("Cadre l'axe sur les signaux calculés, avec une petite marge."))
            b_fit.clicked.connect(lambda _c=False, tr=trace: tr.ajuster_aux_pics())
            b_plein = QPushButton(_tr("Échelle entière"))
            b_plein.setToolTip(_tr("Revient à l'échelle conventionnelle du noyau."))
            b_plein.clicked.connect(lambda _c=False, tr=trace: tr.echelle_entiere())
            rang.addWidget(b_fit)
            rang.addWidget(b_plein)
            # La ligne d'aide « molette : zoomer · glisser : déplacer · double-clic : tout
            # voir » a disparu avec les gestes qu'elle annonçait. Une aide qui décrit ce qui
            # n'existe plus est pire que pas d'aide : elle fait chercher.
            self._spec_layout.addLayout(rang)
        if any(p["nucleus"] == "1H" for p in preds):
            note = QLabel(_tr(
                "Multiplicité au premier ordre (règle du n+1). L'écartement des raies n'est PAS "
                "à l'échelle de l'axe : un couplage de 7 Hz à 400 MHz vaut 0,0175 ppm. Aucune "
                "constante de couplage n'est calculée."))
            note.setWordWrap(True)
            note.setStyleSheet("color:#5c6170;font-size:11px;")
            self._spec_layout.addWidget(note)
        self.b_png.setEnabled(bool(self._traces))
        self._remplir_les_infos(res, preds)
        notes = list(res.get("notes") or [])
        if any(p.get("polar") for p in preds):
            notes.append(
                _tr("Hydrogènes échangeables (O–H, N–H, S–H) : leur déplacement expérimental provient en grande "
                "partie de liaisons hydrogène INTERMOLÉCULAIRES, qu'un calcul sur molécule isolée — même "
                "avec un solvant implicite — ne contient pas. Mesuré sur l'éthanol à PBE0/def2-SVP : le OH "
                "ressort à +0,14 ppm avec C-PCM/CDCl₃ et à −0,52 ppm sans solvant, contre environ 2,6 ppm "
                "observé, tandis que "
                "CH₂ (3,50 contre 3,72) et CH₃ (0,99 contre 1,25) sont justes. Ces lignes sont marquées d'un "
                "⚠ dans le tableau. Le bouton « Calibrer les H échangeables… » permet de recaler à partir "
                "d'un déplacement mesuré dans vos conditions, qui dépendent du solvant, de la concentration "
                "et de la température."))
        txt = ["Écrans magnétiques GIAO calculés par PySCF.",
               _tr("Référence : %s.") % res.get("reference_how", "—"),
               _tr("Conformères : %d calculé(s), %d retenu(s) — poids %s.")
               % (res.get("n_conf", 1), res.get("n_kept", 1),
                  ", ".join("%.0f %%" % (100 * x) for x in (res.get("weights") or [1.0]))),
               _tr("Niveau : %s ; milieu : %s.")
               % (res.get("level", "—"), res.get("solvent", "—")),
               ""]
        if notes:
            txt.append(_tr("Limites signalées par le calcul :"))
            txt += ["  · " + n for n in notes]
        self.notes.setPlainText("\n".join(txt))

    #: Résolution d'impression demandée par la plupart des revues pour une figure au trait.
    DPI_EXPORT = 600
    #: Largeur de la figure, en pouces. Une colonne d'article en fait environ 3,3 ; deux colonnes
    #: 6,8. On vise la pleine largeur, qui est ce qu'on veut pour un spectre.
    POUCES_EXPORT = 6.8

    def _enregistrer_le_spectre(self):
        """Écrit les spectres en PNG à 600 dpi, REDESSINÉS à cette taille.

        Agrandir la copie d'écran donnerait des traits en escalier et des chiffres flous : à 600
        dpi, chaque pixel de l'écran deviendrait un carré de huit. On redimensionne donc le tracé
        lui-même avant de le rendre, de sorte que Qt trace les lignes et compose le texte à la
        résolution finale. C'est la différence entre une figure publiable et une capture agrandie.
        """
        traces = [t for t in getattr(self, "_traces", []) if t is not None]
        if not traces:
            QMessageBox.information(self, _tr("Spectre"), _tr("Il n'y a pas encore de spectre à enregistrer."))
            return
        depart = str(Path(self._dossier_de_sortie()) / "spectre_rmn.png")
        chemin, _f = QFileDialog.getSaveFileName(self, _tr("Enregistrer le spectre"), depart,
                                                 _tr("Image PNG (*.png)"))
        if not chemin:
            return
        if not chemin.lower().endswith(".png"):
            chemin += ".png"
        try:
            ecrits = self._rendre_les_spectres(chemin, traces)
        except Exception as e:
            QMessageBox.warning(self, _tr("Spectre"), _tr("Écriture impossible : %s") % tr_erreur(e))
            return
        QMessageBox.information(
            self, _tr("Spectre"),
            _tr("%d image(s) écrite(s), %d dpi :\n%s") % (len(ecrits), self.DPI_EXPORT,
                                                          "\n".join(ecrits)))

    def _rendre_les_spectres(self, chemin: str, traces) -> List[str]:
        """Rend chaque tracé dans son propre fichier. Rend la liste des chemins écrits."""
        from PySide6.QtGui import QImage, QPainter
        base = Path(chemin)
        largeur = int(round(self.POUCES_EXPORT * self.DPI_EXPORT))
        ecrits = []
        for k, trace in enumerate(traces):
            # On garde les proportions du tracé à l'écran : c'est celles sur lesquelles les
            # positions des étiquettes ont été réglées.
            ratio = max(0.2, trace.height() / max(1, trace.width()))
            hauteur = int(round(largeur * ratio))
            avant = trace.size()
            img = QImage(largeur, hauteur, QImage.Format_RGB32)
            img.fill(Qt.white)
            # Les métadonnées de résolution, pour qu'un traitement de texte place la figure à la
            # bonne taille physique au lieu de la croire immense.
            par_metre = int(round(self.DPI_EXPORT / 0.0254))
            img.setDotsPerMeterX(par_metre)
            img.setDotsPerMeterY(par_metre)
            trace.resize(largeur, hauteur)
            peintre = QPainter(img)
            peintre.setRenderHint(QPainter.Antialiasing, True)
            peintre.setRenderHint(QPainter.TextAntialiasing, True)
            try:
                # `render` avec un peintre exige un décalage : sans lui, Qt croit qu'on lui passe
                # une cible à peindre et refuse l'appel.
                trace.render(peintre, QPoint(0, 0))
            finally:
                peintre.end()
                trace.resize(avant)
            nom = base if len(traces) == 1 else base.with_name(
                "%s_%s%s" % (base.stem, getattr(trace, "noyau", str(k + 1)), base.suffix))
            if not img.save(str(nom), "PNG"):
                raise OSError(_tr("Qt a refusé d'écrire %s") % nom)
            ecrits.append(str(nom))
        return ecrits

    def _dossier_de_sortie(self) -> str:
        d = (self.result or {}).get("dir") or ""
        if d and Path(d).is_dir():
            return d
        try:
            return self.get_dir() or "."
        except Exception:
            return "."

    def _poser_l_intervalle(self, noyau: str):
        """Réétale l'axe du noyau demandé sur l'intervalle saisi.

        On ne redessine QUE le tracé concerné : refaire les deux ferait sauter la vue du ¹³C
        pendant qu'on règle celle du ¹H, ce qui est précisément ce qu'on cherche à éviter.
        """
        champs = self.ppm.get(noyau)
        if not champs:
            return
        lo, hi = float(champs[0].value()), float(champs[1].value())
        if hi <= lo:
            return                      # intervalle vide ou inversé : on attend la suite
        for tr in self._traces:
            if getattr(tr, "noyau", "") == noyau:
                try:
                    tr.poser_echelle(lo, hi)
                except Exception:
                    pass

    def _reglages_du_spectre(self):
        """Les cases agissent sur les tracés DÉJÀ dessinés, sans refaire le calcul."""
        for trace in getattr(self, "_traces", []):
            trace.poser_multiplicite(self.chk_multi.isChecked())
            trace.poser_integration(self.chk_integration.isChecked())

    def _remplir_les_infos(self, res: Dict, preds: List[Dict]):
        """L'onglet « Informations générales » : de quoi juger un écran plutôt que le croire.

        Quatre choses, dans cet ordre, parce que c'est l'ordre dans lequel on doute : à quoi les
        déplacements sont-ils référencés, sur quelles structures ont-ils été calculés, combien
        ces structures pèsent-elles, et à quel point diffèrent-elles.
        """
        def ligne(cle, valeur):
            return "<tr><td style='padding:1px 14px 1px 0;color:#5c6170'>%s</td>" \
                   "<td style='padding:1px 0'><b>%s</b></td></tr>" % (cle, valeur)

        h = ["<div style='font-family:sans-serif;font-size:12px'>"]

        # ---- référence
        #
        # LA RÉFÉRENCE N'A PAS TOUJOURS LA MÊME FORME, ET CE CODE N'EN CONNAISSAIT QU'UNE.
        #
        # Il appelait `.get("C")` dessus, c'est-à-dire qu'il la tenait pour un dictionnaire des
        # écrans du TMS par noyau. Le moteur, lui, rend parfois un simple NOMBRE — l'écran
        # unique employé pour référencer. Sur un tel résultat, la réouverture levait
        # « 'float' object has no attribute 'get' » EN PLEIN MILIEU du remplissage : le tableau
        # et le spectre étaient déjà posés, les informations ne l'étaient pas, et l'utilisateur
        # voyait une réouverture à moitié faite sans comprendre laquelle des deux moitiés était
        # la bonne.
        #
        # On accepte donc les deux formes, ce qui est le minimum pour une donnée relue d'un
        # fichier écrit par une autre version du logiciel.
        ref = res.get("reference")
        if isinstance(ref, (int, float)):
            ref = {"C": float(ref), "H": float(ref)}
        elif not isinstance(ref, dict):
            ref = {}
        h.append("<h3 style='margin:2px 0 4px'>%s</h3><table>" % _tr("Référence"))
        if ref:
            def _sigma(cle):
                v = ref.get(cle)
                return ("σ(%s) = %.2f ppm" % (cle, float(v))) if isinstance(v, (int, float)) \
                    else _tr("non enregistré")
            h.append(ligne(_tr("Écran du TMS, carbone"), _sigma("C")))
            h.append(ligne(_tr("Écran du TMS, hydrogène"), _sigma("H")))
            # Cette valeur vient du moteur, donc en français, et elle porte parfois une partie
            # variable (« TMS : construction impossible (…) ») : `tr_riche` sait traduire ce
            # qui est fixe sans toucher au reste.
            h.append(ligne(_tr("Façon d'obtenir la référence"),
                           _tr_journal(res.get("reference_how", "—"))))
            h.append(ligne(_tr("Relation employée"), _tr("δ = σ(TMS) − σ(atome)")))
        else:
            h.append(ligne(_tr("Référence"), _tr("aucune — les valeurs sont des écrans σ, pas des δ")))
        h.append("</table>")

        # ---- niveau de calcul
        h.append("<h3 style='margin:10px 0 4px'>%s</h3><table>" % _tr("Calcul"))
        h.append(ligne(_tr("Niveau"), res.get("level", "—")))
        # idem : « C-PCM / chloroforme » est composé par le moteur.
        h.append(ligne(_tr("Milieu"), _tr_journal(res.get("solvent", "—"))))
        h.append(ligne(_tr("Température"), "%g K" % float(res.get("temperature") or 298.15)))
        h.append(ligne(_tr("Signaux"), "%d" % len(preds)))
        h.append("</table>")

        # ---- conformères
        confs = res.get("conformeres") or []
        h.append("<h3 style='margin:10px 0 4px'>%s</h3>" % _tr("Conformères"))
        if not confs:
            h.append("<p style='color:#5c6170'>%s</p>" % _tr(
                "Ce résultat date d'une version qui ne gardait pas le détail des conformères. "
                "Relance le calcul pour l'obtenir."))
        else:
            h.append("<p style='color:#5c6170;margin:2px 0 6px'>%s</p>" % _tr(
                "L'écart est mesuré sur les atomes lourds, après le meilleur recalage possible "
                "sur le conformère le plus stable : il décrit une différence de FORME, pas un "
                "déplacement dans l'espace."))
            h.append("<table cellspacing='0'><tr>"
                     "<th align='left' style='padding-right:14px'>%s</th>"
                     "<th align='right' style='padding-right:14px'>%s</th>"
                     "<th align='right' style='padding-right:14px'>%s</th>"
                     "<th align='right' style='padding-right:14px'>%s</th>"
                     "<th align='left'>%s</th></tr>"
                     % (_tr("Conformère"), _tr("E relative (kJ/mol)"), _tr("Poids"),
                        _tr("Écart au plus stable (Å)"), _tr("État")))
            for c in confs:
                ecart = c.get("rmsd_au_plus_stable")
                ecart_txt = "—" if ecart is None or ecart != ecart else "%.3f" % ecart
                etat = _tr("retenu") if c.get("retenu") else _tr("écarté (poids sous le seuil)")
                if c.get("plus_stable"):
                    etat = _tr("le plus stable")
                h.append("<tr><td style='padding-right:14px'>%d</td>"
                         "<td align='right' style='padding-right:14px'>%+.2f</td>"
                         "<td align='right' style='padding-right:14px'>%.1f %%</td>"
                         "<td align='right' style='padding-right:14px'>%s</td>"
                         "<td>%s</td></tr>"
                         % (c["index"] + 1, c.get("energie_relative_kj", float("nan")),
                            100.0 * float(c.get("poids") or 0.0), ecart_txt, etat))
            h.append("</table>")
            h.append("<p style='color:#5c6170;margin:6px 0 0'>%s</p>" % (
                _tr("Seuil de rejet : poids sous %g %%. Les écrans affichés sont la moyenne "
                    "pondérée des conformères retenus.") % float(res.get("boltzmann_cut") or 1.0)))
            h.append("<p style='color:#5c6170;margin:4px 0 0'>%s</p>" % _tr(
                "Les structures sont écrites dans « geometries/ » du dossier du calcul, un "
                "fichier .xyz par conformère — onglet Files."))
        h.append("</div>")
        self.infos.setHtml("".join(h))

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

        Plutôt qu'une constante inventée : l'utilisateur donne le δ expérimental d'un hydrogène échangeable de SA
        molécule, dans SON solvant et à SA concentration, et Lilian retient l'écart avec la valeur calculée. C'est
        la seule façon honnête de corriger ce que le continuum ne décrit pas — la liaison hydrogène.
        """
        preds = [p for p in (self.result.get("preds") or []) if p.get("polar")]
        if not preds:
            QMessageBox.information(self, "Calibration", "Aucun hydrogène échangeable (O–H, N–H, S–H) dans ce résultat.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Calibrer les hydrogènes échangeables")
        v = QVBoxLayout(dlg)
        intro = QLabel(_tr("Le déplacement d'un hydrogène échangeable dépend du solvant, de la concentration et de la "
                       "température : il n'existe pas de correction universelle. Donne la valeur <b>mesurée</b> "
                       "pour un de ces H, dans tes conditions, et Lilian en déduit le décalage à appliquer "
                       "aux H du même type."))
        intro.setWordWrap(True)
        intro.setTextFormat(Qt.RichText)
        v.addWidget(intro)
        f = QFormLayout()
        pick = QSpinBox()
        pick.setRange(1, len(preds))
        rows = QLabel("")
        rows.setText("<br>".join(_tr("%d : %s%d (%s) — calculé %.2f ppm")
                                 % (i + 1, "H", p["atom"] + 1, p["polar"], p["shift"])
                                 for i, p in enumerate(preds)))
        rows.setTextFormat(Qt.RichText)
        exp = QDoubleSpinBox()
        exp.setRange(-5.0, 20.0)
        exp.setDecimals(2)
        exp.setValue(float(preds[0]["shift"]))
        exp.setSuffix(" ppm")
        f.addRow(rows)
        f.addRow("Hydrogène n°", pick)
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
