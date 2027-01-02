import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QColorDialog, QDockWidget, QFileDialog,
                               QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QMainWindow,
                               QMessageBox, QPushButton, QSplitter, QTabWidget, QVBoxLayout, QWidget)

from lilian import APP_NAME, __version__, i18n
from lilian.i18n import t
from lilian.project import MOL_EXT
from lilian.project2 import LilianProject
from lilian.ui.info_dialog import InfoDialog
from lilian.chem import edit, rdkit_bridge as rb
from lilian.chem.sync import finish_edit, pre_state
from lilian.chem.molecule import Molecule
from lilian.chem.xyzio import write_xyz
from lilian.ui import theme
from lilian.ui.calc_panel import CalcPanel
from lilian.engines import manager
from lilian.ui.dock_panel import DockPanel
from lilian.ui.md_panel import MdPanel
from lilian.ui.engines_dialog import EnginesDialog
from lilian.ui.project_panel import ProjectPanel
from lilian.ui.repro_dialog import ReproDialog
from lilian.ui.view2d import View2D
from lilian.ui.view3d import View3D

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



def asset(name: str) -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return str(base / "assets" / name)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.s = QSettings("Lilian", "Lilian")
        i18n.set_lang(self.s.value("lang", "fr"))
        self.project = None
        self.ui_mode = self.s.value("ui_mode", "sombre") or "sombre"
        self.scratch = True            # projet sans nom, dans un dossier temporaire
        self.dirty = False             # du travail non enregistré ?
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        from lilian.ui.capture import Captureur
        self._captureur = Captureur(self, "P")
        # Les copies de travail vont dans les données de l'application, jamais à côté des fichiers
        # de l'utilisateur : il ne doit pas voir apparaître des fichiers qu'il n'a pas demandés.
        try:
            from lilian.project2 import poser_dossier_travail
            poser_dossier_travail(self.dossier_brouillons().parent / "travail")
        except Exception:
            pass
        self.setWindowIcon(QIcon(asset("lilian.png")))
        self.resize(1400, 850)
        self.setAcceptDrops(True)

        default_bg = theme.BG_DEEP if self.ui_mode == "sombre" else "#FFFFFF"
        bg = QColor(self.s.value("bg3d", default_bg))
        self.mol = Molecule()
        self.mol.listeners.append(self.mark_dirty)     # toute modification du dessin rend le projet « non enregistré »
        self.mol.listeners.append(self._prevenir_le_chat)
        QShortcut(QKeySequence("X"), self, self._bascule_chasse)
        self.view3d, self.view2d = View3D(bg, self.mol), View2D(self.mol)
        self.split = QSplitter(Qt.Horizontal)
        self.split.addWidget(self.view3d)
        self.split.addWidget(self.view2d)
        self.split.setChildrenCollapsible(False)

        # Bande du haut : 3D | 2D/3D | 2D (défaut : les deux)
        band = QWidget()
        bl = QHBoxLayout(band)
        bl.setContentsMargins(0, 4, 0, 4)
        bl.addStretch()
        self.modes = QButtonGroup(self)
        for i, label in enumerate(("3D", "2D/3D", "2D")):
            b = QPushButton(label)
            b.setCheckable(True)
            b.setMinimumWidth(90)
            self.modes.addButton(b, i)
            bl.addWidget(b)
        bl.addStretch()
        self.modes.button(1).setChecked(True)
        self.modes.idClicked.connect(self.set_view_mode)

        central = QWidget()
        cl = QVBoxLayout(central)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(band)
        cl.addWidget(self.split, 1)
        self.setCentralWidget(central)

        # Panneau projet : sessions (haut) + Results (bas), étroit
        self.project = None
        self.session_id = None
        self.cur_mol_id = None
        self._sessions = {}                 # {id de session : (molécule, id de molécule enregistrée)}
        self.proj_panel = ProjectPanel()
        from lilian.ui.dock_repliable import DockRepliable
        self.proj_dock = DockRepliable("Projet", self)
        self.proj_dock.setWidget(self.proj_panel)
        self.proj_dock.setMinimumWidth(120)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.proj_dock)
        self.proj_panel.session_changed.connect(self._session_changed)
        self.proj_panel.molecule_activated.connect(self.load_molecule_id)
        self.proj_panel.code_activated.connect(self._load_code)
        self.proj_panel.result_activated.connect(self._reopen_result)

        self.calc = CalcPanel(lambda: self.mol, lambda: self.view3d, self._workdir, self._record_result)
        self.calc_dock = QDockWidget(_tr("Calcul"), self)
        self.calc_dock.setWidget(self.calc)
        self.calc_dock.setMinimumWidth(380)
        self.addDockWidget(Qt.RightDockWidgetArea, self.calc_dock)
        self.calc_dock.hide()
        self.dock_panel = DockPanel(lambda: self.mol, lambda: self.view3d, self._workdir, self._record_result)
        self.dock_dock = QDockWidget("Dock", self)
        self.dock_dock.setWidget(self.dock_panel)
        self.dock_dock.setMinimumWidth(430)
        self.addDockWidget(Qt.RightDockWidgetArea, self.dock_dock)
        self.dock_dock.hide()
        self.md_panel = MdPanel(lambda: self.mol, lambda: self.view3d, self._workdir, self._record_result)
        from lilian.ui.nmr_panel import NmrPanel
        self.nmr_panel = NmrPanel(lambda: self.mol, lambda: self.view3d,
                                  lambda: self._workdir("nmr", {}), on_result=self._nmr_result)
        self.nmr_dock = QDockWidget(_tr("RMN quantique"), self)
        self.nmr_dock.setWidget(self.nmr_panel)
        self.nmr_dock.setMinimumWidth(430)
        self.addDockWidget(Qt.RightDockWidgetArea, self.nmr_dock)
        self.nmr_dock.hide()

        self.md_dock = QDockWidget("MD", self)
        self.md_dock.setWidget(self.md_panel)
        self.md_dock.setMinimumWidth(460)
        self.addDockWidget(Qt.RightDockWidgetArea, self.md_dock)
        self.md_dock.hide()
        # Refermer un panneau le remet à neuf. Le résultat du dernier calcul est déjà rangé dans l'onglet
        # « Résultats » de la session (c'est `_record_result` qui l'y met quand le calcul se termine) ; garder en
        # plus l'affichage précédent dans le panneau n'apporte rien et laisse croire qu'un calcul est encore en
        # cours. On ne remet rien à zéro tant qu'un calcul tourne : refermer le panneau ne doit jamais
        # interrompre un travail en route.
        # NE PAS SE FIER À visibilityChanged. Qt l'émet avec False à chaque fois qu'un panneau est
        # DÉPLACÉ — détaché, rattaché, glissé d'un bord à l'autre — et pas seulement quand on le ferme.
        # Branché là-dessus, un simple glissement de fenêtre effaçait un calcul terminé : une carte ESP de
        # plus de six minutes a été perdue comme ça. On écoute donc l'événement de FERMETURE, qui n'est
        # émis que lorsqu'on clique la croix ou qu'on décoche le panneau dans le menu.
        self._dock_panels = {}
        for d, panel in ((self.calc_dock, self.calc), (self.dock_dock, self.dock_panel),
                         (self.nmr_dock, self.nmr_panel), (self.md_dock, self.md_panel)):
            self._dock_panels[d] = panel
            d.installEventFilter(self)
        self.build_menus()
        self.view3d.set_gizmo_size(int(self.s.value("gizmo_size", 1)))
        self.view3d.set_gizmo_mode(self.s.value("gizmo_mode", "move"))
        self.view3d.on_gizmo_mode = self._gizmo_mode_from_view
        self.view3d.on_gizmo_size = self._gizmo_size_from_view
        self.view3d.on_ph = self.add_h_ph
        QTimer.singleShot(0, lambda: self.resizeDocks([self.proj_dock], [175], Qt.Horizontal))   # moitié moins large
        self._open_startup_project()
        # LA MUSIQUE REPREND SI, ET SEULEMENT SI, ELLE A ÉTÉ DEMANDÉE.
        #
        # Elle part APRÈS l'ouverture de la fenêtre, parce que la première écoute calcule le son :
        # le faire avant retarderait l'affichage d'une fraction de seconde sans raison. Un réglage
        # qu'on a mis en marche et qui ne reprend pas au lancement suivant n'est pas un réglage.
        QTimer.singleShot(400, self._reprendre_la_musique)

    def _reopen_result(self, record: dict):
        """Double-clic sur un résultat de l'historique : on le rouvre tel quel, sans recalculer."""
        from PySide6.QtWidgets import QMessageBox
        record = dict(record or {})
        # Le chemin est enregistré relativement au projet : on le ramène ici à l'endroit où le
        # dossier se trouve réellement, pour que les panneaux n'aient pas à connaître le projet.
        if self.project is not None and record.get("folder"):
            abs_ = self.project.chemin_absolu(record["folder"])
            if abs_ is not None:
                record["folder"] = str(abs_)
        kind = record.get("kind") or ""
        # Le dock QTAIM/MM a sa propre fenêtre : son genre commence par « dock », et il partait donc
        # vers le panneau de docking ordinaire, qui ne sait rien en faire. Il se teste EN PREMIER,
        # avant le test de préfixe.
        if kind == "dock_qtaimmm":
            self._rouvrir_qtaimmm(record)
            return
        # LE CRIBLAGE A SA PROPRE FENÊTRE, ET SON PROPRE FORMAT D'ÉTAT.
        #
        # Il partait vers le panneau de docking, qui lit un `result.json` ; une campagne n'en écrit
        # pas — elle garde son état dans `state.json`. La réouverture répondait donc que le dossier
        # ne contenait aucun résultat exploitable, alors que les CSV y étaient tous.
        if kind == "screen":
            self._rouvrir_criblage(record)
            return
        panel, dock = self.calc, self.calc_dock
        if kind.startswith("dock") or kind == "screen":
            panel, dock = self.dock_panel, self.dock_dock
        elif kind.startswith("nmr"):
            panel, dock = self.nmr_panel, self.nmr_dock
        elif kind.startswith("md"):
            panel, dock = self.md_panel, self.md_dock
        dock.show()
        dock.raise_()
        if not hasattr(panel, "restore"):
            return
        # Une exception qui s'échappe d'ici laisse le panneau ouvert sur ses réglages, sans
        # résultat et sans message — l'apparence exacte d'un travail perdu. Elle est donc rattrapée
        # et dite, avec le dossier où les fichiers se trouvent toujours.
        try:
            why = panel.restore(record)
        except Exception as e:
            QMessageBox.warning(
                self, "Rouvrir le résultat",
                _tr("Ce calcul n'a pas pu être rouvert : %s\n\nSes fichiers sont intacts dans "
                    "%s — rien n'est perdu.") % (tr_erreur(e), record.get("folder", "")))
            return
        if why:
            # Le titre passe par le mécanisme d'enrobage ; le corps, lui, est formaté ici, donc
            # il doit être traduit AVANT que la raison n'y entre.
            QMessageBox.information(self, "Rouvrir le résultat",
                                    _tr("Impossible de rouvrir ce calcul :\n\n%s") % why)

    def _rouvrir_criblage(self, record: dict):
        """Rouvre une campagne de criblage : sa fenêtre, sa chaîne, son bilan, ses fichiers."""
        from PySide6.QtWidgets import QMessageBox
        self.open_screening()
        fen = getattr(self, "_screen_win", None)
        if fen is None:
            return
        try:
            pourquoi = fen.rouvrir(record)
        except Exception as e:
            QMessageBox.warning(
                self, "Rouvrir le résultat",
                _tr("Cette campagne n'a pas pu être rouverte : %s\n\nSes fichiers sont intacts "
                    "dans %s — rien n'est perdu.") % (tr_erreur(e), record.get("folder", "")))
            return
        if pourquoi:
            QMessageBox.information(self, "Rouvrir le résultat",
                                    _tr("Impossible de rouvrir cette campagne :\n\n%s") % pourquoi)

    def _rouvrir_qtaimmm(self, record: dict):
        """Rouvre une campagne QTAIM/MM : la fenêtre, puis sa galerie remplie depuis le disque."""
        from PySide6.QtWidgets import QMessageBox
        self.open_qtaimmm()
        fen = getattr(self, "_qtaimmm", None)
        if fen is None:
            return
        n = fen.gallery.charger_dossier(record.get("folder") or "")
        if n:
            fen.tabs.setCurrentIndex(5)
            fen.lbl_state.setText(_tr("Campagne rouverte : %d pose(s) relues sur le disque.") % n)
        else:
            QMessageBox.information(
                self, "Rouvrir le résultat",
                "Le dossier de cette campagne ne contient aucune figure à relire.\n\n"
                "Son code de reproductibilité reste disponible par le clic droit, pour la refaire.")

    def eventFilter(self, obj, ev):
        """Remet un panneau à zéro quand il est réellement FERMÉ, jamais quand il est seulement déplacé."""
        from PySide6.QtCore import QEvent
        if ev.type() == QEvent.Close and obj in getattr(self, "_dock_panels", {}):
            self._dock_panels[obj].reset_panel()
        return super().eventFilter(obj, ev)

    # ---- modes d'affichage ----
    def set_view_mode(self, i: int):
        self.view3d.setVisible(i in (0, 1))
        self.view2d.setVisible(i in (1, 2))
        if i == 1:
            self.split.setSizes([1, 1])

    def ecran_fin_de_scan(self):
        """Dispose l'écran pour LIRE un scan : la 3D seule, et moitié-moitié avec le résultat.

        Un scan se lit en regardant le profil et la géométrie ENSEMBLE — on pointe une image sur
        la courbe et l'on veut voir à quoi elle ressemble. Or l'écran reste disposé comme pour
        dessiner : l'éditeur 2D occupe la moitié gauche alors qu'il n'a plus rien à montrer, et le
        volet de résultat garde sa largeur de volet. Il fallait donc, à chaque fin de scan,
        masquer la 2D à la main puis tirer la séparation — deux gestes, toujours les mêmes.

        Rien n'est verrouillé : les boutons de mode et la poignée du volet restent libres, et
        celui qui préfère son propre partage le reprend d'un geste.
        """
        self.set_view_mode(0)
        b = self.modes.button(0)
        if b is not None:
            b.setChecked(True)
        # LE VOLET DE CALCUL EST MONTRÉ, PAS ATTENDU.
        #
        # Cette méthode abandonnait quand le volet n'était pas visible. C'est précisément le cas à
        # la fin d'une bande élastique : son éditeur occupe tout l'écran, le volet est masqué
        # derrière, et la fenêtre se retrouvait donc disposée en 3D seule — grande, et vide,
        # puisque le résultat est justement dans le volet qu'on venait de renoncer à montrer. Il
        # fallait alors aller rouvrir le résultat à la main pour voir le graphe qui venait d'être
        # calculé. Disposer l'écran pour lire un résultat implique de montrer le résultat.
        if not self.calc_dock.isVisible():
            self.calc_dock.show()
        self.calc_dock.raise_()
        largeur = max(0, self.width())
        if largeur > 0:
            self.resizeDocks([self.calc_dock], [largeur // 2], Qt.Horizontal)

    # ---- menus ----
    def build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu(t("file"))
        m.addAction(_tr("Nouveau projet (.lilian)…"), self.new_project)
        m.addAction(_tr("Ouvrir un projet (.lilian)…"), lambda: self.open_project(None))
        self.recent_menu = m.addMenu(t("recent"))
        self.update_recent_menu()
        m.addSeparator()
        m.addAction(_tr("Enregistrer le projet"), self.save_project, "Ctrl+S")
        m.addAction(_tr("Enregistrer le projet sous…"), self.save_project_as, "Ctrl+Shift+S")
        m.addSeparator()
        m.addAction(t("new_mol"), self.new_molecule, "Ctrl+N")
        m.addAction(t("save_mol"), self.save_current)
        m.addAction(_tr("Ouvrir un fichier (.mol, .sdf, .xyz, .pdb, .lilian)…"), self.open_any, "Ctrl+O")
        m.addSeparator()
        m.addAction(t("import_mol"), self.import_molecule)
        a_img = m.addAction(_tr("Importer une image (PNG, JPEG)…"), self.importer_image_2d)
        a_img.setToolTip(_tr("Pose une image derrière le dessin : on décalque une figure "
                             "d'article ou une photo de cahier, puis on la retire."))
        m.addAction(t("export_xyz"), self.export_selected)
        m.addSeparator()
        m.addAction(t("quit"), self.close)

        em = mb.addMenu(t("edit"))
        em.addAction(t("undo"), self.mol_undo, "Ctrl+Z")
        em.addAction(t("redo"), self.mol_redo, "Ctrl+Y")

        dm = mb.addMenu("DFT")
        dm.addAction(self.calc_dock.toggleViewAction())
        dm.addAction(_tr("RMN quantique (GIAO) — conformères, Boltzmann, TMS…"), self.quantum_nmr)
        dm.addAction(_tr("Scan relaxé — choisir les deux atomes…"), self.relaxed_scan)
        dm.addAction(_tr("Bande élastique (NEB) — structure initiale et finale…"), self.open_neb)
        # « Moteurs de calcul » N'EST PLUS ICI. Ce panneau ne sert pas à calculer : il dit ce que
        # Lilian a sous le capot, ce qui est la question de l'onglet Info. Il y est désormais, comme
        # sous-onglet « Moteurs ».

        km = mb.addMenu("Dock")
        # ---- TROIS CHOIX, pas davantage.
        #
        # Le menu listait une douzaine de modes, dont la plupart ne sont que des variantes de réglage à
        # l'intérieur du même panneau : la liste faisait hésiter avant même d'avoir commencé. Il ne reste
        # que le choix qui compte vraiment — avec quel moteur — et la méthode poussée, qui est un travail
        # d'une autre nature.
        from lilian.ui.dock_panel import METAL_MODES, MODES
        md_ok = manager.status().get("smina", False)
        km.addAction("Vina", lambda: (self.dock_panel.set_mode(MODES[0][0]), self.dock_dock.show()))
        a_sm = km.addAction("smina", lambda: (self.dock_panel.set_mode(
            (METAL_MODES[0] if METAL_MODES else MODES[0][0])), self.dock_dock.show()))
        a_sm.setEnabled(md_ok)
        if not md_ok:
            a_sm.setToolTip(_tr("smina est absent de cette installation — voir Info → Moteurs"))
        km.addSeparator()
        a_q = km.addAction("dock QtaiM/MM", self.open_qtaimmm)
        a_q.setToolTip(_tr("Docking puis analyse topologique de la densité sur un modèle réduit "
                           "du site : conformères, région QM figée, descripteurs par point "
                           "critique."))
        km.addSeparator()
        km.addAction(_tr("Interactions de la pose choisie"), lambda: (self.dock_dock.show(),
                                                                 self.dock_panel.tabs.setCurrentIndex(1)))
        mm_ = mb.addMenu("MD")
        from lilian.md import run as mdrun
        for key, label, _desc in mdrun.TASKS:
            mm_.addAction(_tr(label), lambda k=key: self._open_md(k))
        mm_.addSeparator()
        mm_.addAction(_tr("Panneau MD"), lambda: self.md_dock.show())

        sc = mb.addMenu("Screening")
        sc.addAction(_tr("Ouvrir le criblage et le calcul de propriétés…"), self.open_screening)

        mb.addAction("Reproducibility", lambda: ReproDialog(self).exec())
        # Learning : un menu, une entrée par fiche, et sous chacune les langues disponibles. Le
        # survol suffit à dérouler, comme pour n'importe quel sous-menu.
        self.menu_learning = mb.addMenu("Learning")
        self._remplir_learning()

        sm = mb.addMenu(t("settings"))
        lm = sm.addMenu(t("language"))
        g3 = QActionGroup(self)
        for code, lab in (("fr", "Français"), ("en", "English")):
            a = QAction(lab, self, checkable=True)
            a.setChecked(i18n.lang() == code)
            a.triggered.connect(lambda _=False, c=code: self.change_lang(c))
            g3.addAction(a)
            lm.addAction(a)
        sm.addAction(t("bg3d"), self.pick_bg)
        # LE DIAGNOSTIC DU RENDU EST UN RÉGLAGE, pas un outil de dessin.
        #
        # Il était rangé dans le menu « Outils » de la vue 3D, où l'on vient pour dessiner et
        # mesurer. Or on l'ouvre quand on se demande pourquoi l'affichage rame : c'est une question
        # de configuration de la machine, et c'est ici qu'on la cherche.
        a_gpu = sm.addAction(t("surface_rendering"), self._diagnostic_rendu)
        a_gpu.setToolTip(t("surface_rendering_tip"))
        # SENS DU ZOOM AU PAVÉ TACTILE, réglable sans reconstruire le logiciel : le signe rapporté
        # par le matériel diffère d'une machine à l'autre, et seul l'utilisateur voit le sien.
        from lilian.ui import zoom as _zoom
        self.act_zoom = sm.addAction(t("invert_zoom"))
        self.act_zoom.setCheckable(True)
        self.act_zoom.setChecked(_zoom.inverse())
        self.act_zoom.toggled.connect(_zoom.poser)
        # MUSIQUE D'AMBIANCE, à l'arrêt par défaut. Un logiciel qui se met à jouer tout seul au
        # premier lancement, dans un bureau ou une bibliothèque, ne fait pas une bonne surprise.
        a_mus = sm.addAction(_tr("Musique d'ambiance…"), self._reglage_musique)
        sm.addAction(_tr("Le chat…"), self._reglage_chat)
        a_mus.setToolTip(_tr("Un fond sonore, à l'arrêt par défaut : l'ouverture de la sonate au "
                             "clair de lune, que Lilian synthétise lui-même à partir des notes."))
        from lilian.ui import reperes as _rep
        self.act_valence = sm.addAction(t("valence_badge"))
        self.act_valence.setCheckable(True)
        self.act_valence.setChecked(_rep.montrer_valence())
        self.act_valence.toggled.connect(self._poser_valence)
        a_cap = sm.addAction(_tr("Capture d'écran haute qualité (P)"), self.capture_haute_qualite)
        a_cap.setToolTip(_tr("Choisis un rectangle : l'image est redessinée à 600 dpi, "
                             "enregistrée en PNG et copiée dans le presse-papiers. "
                             "Raccourci : la touche P."))
        tm = sm.addMenu(_tr("Apparence"))
        g4 = QActionGroup(self)
        g4.setExclusive(True)
        for code, lab in (("clair", _tr("Mode clair")), ("sombre", _tr("Mode sombre"))):
            a = QAction(lab, self, checkable=True)
            a.setChecked(self.ui_mode == code)
            a.triggered.connect(lambda _=False, c=code: self.change_mode(c))
            g4.addAction(a)
            tm.addAction(a)

        mb.addAction(t("info"), lambda: InfoDialog(self).exec())

    def _poser_valence(self, montrer: bool):
        from lilian.ui import reperes
        reperes.poser_valence(bool(montrer))
        self.view2d.update()

    def _reprendre_la_musique(self):
        """Relance la musique si le réglage est en marche. Ne fait rien dans le cas contraire."""
        try:
            from lilian.ui.musique import Ambiance, active
            if not active():
                return
            if getattr(self, "_ambiance", None) is None:
                self._ambiance = Ambiance(self)
            self._ambiance.demarrer_si_demande()
        except Exception:
            # Un fond sonore ne doit jamais empêcher le logiciel de s'ouvrir.
            pass

    def _reglage_musique(self):
        """Ouvre le réglage de la musique, en gardant le lecteur vivant avec la fenêtre.

        Un `QSoundEffect` tenu par une variable locale est détruit par le ramasse-miettes dès que
        la fonction rend la main, et la musique s'arrête sans rien dire. Il appartient donc à la
        fenêtre principale, qui vit aussi longtemps que le logiciel.
        """
        from lilian.ui.musique import Ambiance, FenetreMusique
        if getattr(self, "_ambiance", None) is None:
            self._ambiance = Ambiance(self)
        FenetreMusique(self._ambiance, self).exec()

    def _prevenir_le_chat(self, _genre="topo"):
        """Dit au chat qu'il se passe quelque chose, et OÙ.

        C'est le fil qui relie l'animal au logiciel : sans lui, il n'est qu'un décor qui bouge.
        On lui donne le centre de la vue 2D à l'écran, c'est-à-dire l'endroit où la molécule
        vient de changer ; il lève la tête dans cette direction.

        La fonction est branchée sur les écouteurs de la molécule, donc appelée à CHAQUE trait
        de crayon. Elle doit rester sans effet quand le chat est éteint, et ne jamais lever :
        un écouteur de molécule qui lève interromprait le dessin lui-même.
        """
        try:
            from lilian.ui import chat_fenetre as cf
            if not cf.actif():
                return
            vue = getattr(self, "view2d", None)
            if vue is None or not vue.isVisible():
                return
            c = vue.mapToGlobal(vue.rect().center())
            cf.signaler_a_tous(float(c.x()), float(c.y()))
        except Exception:
            pass

    def _bascule_chasse(self):
        """Touche X : les chats poursuivent le curseur.

        LE RACCOURCI EST POSÉ SUR LA FENÊTRE PRINCIPALE, ET NON SUR CELLE DU CHAT. Celle du chat
        porte `WA_ShowWithoutActivating` et le drapeau `Tool` : elle ne prend JAMAIS le focus
        clavier — c'est voulu, sans quoi le chat volerait le curseur de saisie à chaque passage.
        Un `keyPressEvent` sur cette fenêtre ne pouvait donc jamais se déclencher, et la touche X
        ne faisait rien du tout.
        """
        from lilian.ui import chat_fenetre as cf
        cf.chasser_tout(not cf.en_chasse())

    def _reglage_chat(self):
        """Ouvre le réglage du chat. Il est éteint par défaut, comme la musique."""
        from lilian.ui.chat_fenetre import FenetreReglageChat
        FenetreReglageChat(self).exec()

    def _diagnostic_rendu(self):
        """Ouvre le diagnostic du rendu des surfaces, qui vit dans la vue 3D."""
        v = getattr(self, "view3d", None)
        if v is None or not hasattr(v, "_gpu_report"):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self, t("surface_rendering"), t("no3d"))
            return
        v._gpu_report()

    def importer_image_2d(self):
        """Importe une image dans l'éditeur 2D. Le calque vit dans la vue 2D elle-même."""
        v = getattr(self, "view2d", None)
        if v is None or not hasattr(v, "importer_image"):
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(self, "Importer une image",
                                    "L'éditeur 2D n'est pas ouvert.")
            return
        v.importer_image()

    def capture_haute_qualite(self):
        """Lance la capture. Le raccourci « P » passe aussi par ici."""
        self._captureur.commencer()

    def _open_md(self, task: str):
        """TOUTES les dynamiques s'ouvrent en conduite par étapes, chacune avec ses étapes.

        C'est la seule façon raisonnable de mener une dynamique : on prépare, on minimise, on
        chauffe, on équilibre, on produit — et on regarde entre chaque étape. Lancer tout d'un bloc,
        c'est découvrir au bout de plusieurs heures que la préparation était fautive. Cela vaut
        autant pour un SMD ou un umbrella sampling, qui ajoutent chacun leur propre étape au bout.

        LA TÂCHE EST POSÉE AVANT D'OUVRIR. Elle ne l'était pas pour la dynamique classique : la
        liste gardait la tâche d'avant, et demander « dynamique classique » après avoir regardé un
        umbrella rouvrait la fenêtre de l'umbrella. Le menu disait une chose, la fenêtre en montrait
        une autre, et rien n'indiquait laquelle faisait foi.
        """
        i = self.md_panel.task.findData(task)
        if i >= 0:
            self.md_panel.task.setCurrentIndex(i)
        self.md_panel.open_staged()

    def open_screening(self):
        """Le criblage s'ouvre PAR-DESSUS tout le reste : c'est un travail à part, pas un panneau de côté."""
        from lilian.ui.screening_window import ScreeningWindow
        if getattr(self, "_screen_win", None) is None:
            self._screen_win = ScreeningWindow(self, self.project, self._record_result)
        self._screen_win.set_project(self.project, self.session_id)
        self._screen_win.showMaximized()
        self._screen_win.raise_()
        self._screen_win.activateWindow()

    # ---- molécule courante ----
    def _gizmo_mode_from_view(self, mode):
        self.s.setValue("gizmo_mode", mode)

    def _gizmo_size_from_view(self, n):
        self.s.setValue("gizmo_size", n)

    def add_h_ph(self):
        if self.mol.locked:
            self.view3d.say("Structure verrouillée : déverrouille-la pour changer les H.")
            return
        ph, ok = QInputDialog.getDouble(self, t("ph_h"), "pH :", 7.4, 0.0, 14.0, 1)
        if not ok or not self.mol.atoms:
            return
        m = self.mol
        pre = pre_state(m)
        m.push_undo()
        edit.add_all_h(m)
        log = rb.protonate_ph(m, ph) if rb.HAS_RDKIT else []
        finish_edit(m, pre, layout2d=False, relax3d=True)
        self.view3d.say(f"pH {ph:g} : " + ("; ".join(log) if log else _tr("aucun groupe ionisable modifié")), 9000)

    def quantum_nmr(self):
        """Ouvre le panneau RMN à droite. Le calcul se lance depuis le panneau, avec sa barre d'avancement."""
        if not self.mol.atoms:
            self.view3d.say("Dessine d'abord une molécule.")
            return
        self.nmr_dock.show()
        self.nmr_dock.raise_()
        self.nmr_panel.raise_()

    def _montrer_la_3d(self):
        """S'assure que la vue 3D est à l'écran : c'est dans elle qu'on désigne les atomes.

        En mode « 2D » seul, l'instruction « désigne deux atomes dans la vue 3D » parle d'une vue
        qui n'est pas affichée. On clique dans le dessin, rien ne se passe, et la commande paraît
        sans effet — le panneau s'ouvre, mais le scan reste impossible à lancer.
        """
        if not self.view3d.isVisible():
            self.set_view_mode(1)                 # 2D/3D : le dessin reste sous les yeux
            for b in getattr(self, "view_btns", []) or []:
                b.setChecked(b.text() == "2D/3D")

    def relaxed_scan(self):
        """Scan relaxé depuis le menu DFT : ouvre le panneau de calcul et demande les deux atomes."""
        if not self.mol.atoms:
            self.view3d.say(_tr("Dessine d'abord une molécule."))
            return
        self.calc_dock.show()
        self.calc_dock.raise_()
        self.calc.raise_()
        self._montrer_la_3d()
        self.calc.begin_scan_pick()

    def open_neb(self):
        """Bande élastique : sa propre fenêtre, au centre de l'écran, assez grande pour les deux vues.

        LE PANNEAU DE CALCUL N'EST PAS OUVERT AVEC ELLE.
        #
        Il l'était, et cela faisait surgir une configuration quantique — fonctionnelle B3LYP, base
        def2-SVP — dont la fenêtre NEB ne se sert pas : elle a son propre choix de niveau. Deux
        réglages visibles en même temps pour un seul calcul, dont un seul compte, ne peuvent que
        tromper.
        """
        return self.calc.ouvrir_neb()

    def _nmr_result(self, res):
        """Inscrit un calcul RMN dans la liste des résultats de la session.

        LE DOSSIER ET LE CODE ÉTAIENT PASSÉS VIDES, et c'est toute l'explication de
        « le double-clic ne rouvre rien ». Les deux derniers arguments valaient `""` : la
        liste recevait une entrée qui ne désignait aucun calcul, et la réouverture répondait —
        correctement — qu'il n'y avait rien à rouvrir. On ne peut pas rouvrir ce qu'on n'a
        jamais noté.

        Les paramètres aussi étaient lus aux mauvaises clés : `res["level"]` et
        `res["solvent"]` n'existent pas à la racine du résultat, de sorte que la ligne
        affichait deux fois « None » dans la liste.
        """
        try:
            params = dict(res.get("params") or {})
            self._record_result(
                "nmr", "RMN quantique (GIAO)",
                params or {"level": res.get("level"), "solvent": res.get("solvent")},
                {"n": len(res.get("preds") or []),
                 "reference": res.get("reference_how")},
                res.get("code") or "", res.get("dir") or "")
        except Exception:
            pass

    def _locked_msg(self) -> bool:
        if self.mol.locked:
            self.view3d.say("Structure verrouillée : déverrouille-la pour annuler / rétablir.")
            return True
        return False

    def mol_undo(self):
        if not self._locked_msg():
            self.mol.undo()

    def mol_redo(self):
        if not self._locked_msg():
            self.mol.redo()

    def set_current(self, mol):
        self.cur_mol_id = None
        self.mol = mol
        # L'écouteur « projet non enregistré » suit la molécule courante : sans cela, charger ou créer une molécule
        # décrochait la détection et on pouvait fermer le logiciel en perdant tout, sans question.
        if self.mark_dirty not in mol.listeners:
            mol.listeners.append(self.mark_dirty)
        self.view3d.set_molecule(mol)
        self.view2d.set_molecule(mol)

    def new_molecule(self):
        self.set_current(Molecule())

    def change_lang(self, code):
        self.s.setValue("lang", code)
        QMessageBox.information(self, APP_NAME, t("restart"))

    def change_mode(self, mode: str):
        """Bascule clair / sombre. Le mode clair rend l'apparence d'avant l'étape 17."""
        self.ui_mode = mode
        self.s.setValue("ui_mode", mode)
        app = QApplication.instance()
        if app is not None:
            theme.apply(app, mode)
        # le fond des vues suit le mode, sauf si l'utilisateur a choisi sa propre couleur
        if not self.s.value("bg3d_custom", False, type=bool):
            bg = QColor(theme.BG_DEEP if mode == "sombre" else "#FFFFFF")
            self.view3d.set_background(bg)
            self.s.setValue("bg3d", bg.name())
            self.view2d.update()
        self.statusBar().showMessage("Mode %s." % mode, 4000)

    def pick_bg(self):
        c = QColorDialog.getColor(self.view3d.bg, self)
        if c.isValid():
            self.view3d.set_background(c)
            self.s.setValue("bg3d", c.name())
            self.s.setValue("bg3d_custom", True)   # couleur choisie à la main : le mode ne l'écrasera plus

    # ---- projets ----
    # ---- projet .lilian, sessions, molécules, résultats ----
    def _default_project_path(self) -> Path:
        docs = Path.home() / "Documents" / "Lilian"
        try:
            docs.mkdir(parents=True, exist_ok=True)
            return docs / "Projet.lilian"
        except OSError:
            return Path.home() / "Projet.lilian"

    def _open_startup_project(self):
        """Au démarrage : un brouillon VIDE, pas le dessin de la dernière fois.

        Le travail précédent n'est pas perdu pour autant — il est dans son fichier `.lilian`, qui se retrouve dans
        « Fichier → Récents ». Ouvrir le logiciel sur le dessin de la veille empêchait de commencer quelque chose de
        neuf sans tout effacer d'abord, et faisait écrire par-dessus un projet sans s'en rendre compte.
        """
        self._new_scratch()

    def dossier_brouillons(self) -> Path:
        """Où vivent les projets qui n'ont pas encore de nom.

        PAS DANS LE DOSSIER TEMPORAIRE DU SYSTÈME. C'était le cas, au nom d'un principe raisonnable :
        ne rien écrire chez l'utilisateur avant qu'il ne le demande. Mais un projet brouillon n'est pas
        vide — il contient les calculs qu'on vient de lancer, et une dynamique moléculaire y laisse des
        heures de travail. Windows vide ce dossier quand il l'entend, et de toute façon au prochain
        grand nettoyage : le travail disparaissait sans que personne ne l'ait supprimé.

        Les brouillons sont donc rangés dans les données de l'application, qui durent. Ils restent
        invisibles du dossier Documents, donc on n'encombre rien ; et « Enregistrer sous » les déplace
        là où l'utilisateur veut, dossier des calculs compris.
        """
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation) \
            or QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)
        d = Path(base) / "brouillons"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def _new_scratch(self):
        """Projet brouillon, rangé dans les données de l'application : il survit à un redémarrage.

        `self.scratch` retient qu'il n'a pas encore de nom, pour que « Enregistrer » propose un endroit.
        """
        import time
        try:
            d = self.dossier_brouillons() / time.strftime("%Y%m%d_%H%M%S")
            d.mkdir(parents=True, exist_ok=True)
            self._set_project(LilianProject.create(d / "Sans titre.lilian", "Sans titre"), remember=False)
            self.scratch = True
            self.dirty = False
            self.setWindowTitle("%s %s — %s" % (APP_NAME, __version__, _tr("Sans titre")))
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, _tr("Projet de travail impossible : %s") % tr_erreur(e))
            self._set_project(None)

    # ------------------------------------------------------------ enregistrement du projet
    def mark_dirty(self, *_):
        """Appelé à chaque modification du dessin ou à chaque résultat ajouté."""
        if not self.dirty:
            self.dirty = True
            self._update_title()

    def a_des_modifications(self) -> bool:
        """Y a-t-il quelque chose à perdre si l'on ferme maintenant ?

        On interroge le PROJET autant que le drapeau de l'interface. Le drapeau était seul à décider,
        et il fallait penser à l'allumer à chaque endroit : supprimer une session ne l'allumait pas,
        la fermeture ne proposait donc rien, et comme les écritures partaient directement dans le
        fichier, la suppression était déjà définitive. Le projet, lui, sait toujours s'il a changé.
        """
        if self.project is None:
            return False
        return bool(self.dirty or self.project.modifie)

    def _update_title(self):
        name = _tr("Sans titre") if self.scratch else (self.project.name if self.project else "")
        self.setWindowTitle(f"{APP_NAME} {__version__} — {name}" + (" •" if self.dirty else ""))

    def save_project(self) -> bool:
        """Enregistre tout le projet. Un brouillon demande d'abord où aller."""
        if self.project is None:
            return False
        self._save_session_state()
        if self.scratch:
            return self.save_project_as()
        try:
            # `enregistrer`, et non `commit` : c'est ici que la copie de travail est reportée dans le
            # fichier de l'utilisateur. `commit` n'écrit que dans la copie.
            self.project.enregistrer()
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, _tr("Enregistrement impossible : %s") % tr_erreur(e))
            return False
        self.dirty = False
        self._update_title()
        self.statusBar().showMessage(_tr("Projet enregistré : %s" )% self.project.path, 6000)
        return True

    def save_project_as(self) -> bool:
        """« Enregistrer sous » : copie le fichier `.lilian` complet — sessions, molécules, résultats — à l'endroit
        choisi, puis continue de travailler dedans."""
        import shutil
        start = str(Path.home() / "Documents" / ((self.project.name if self.project else "Projet") + ".lilian"))
        f, _ = QFileDialog.getSaveFileName(self, "Enregistrer le projet", start, "Projet Lilian (*.lilian)")
        if not f:
            return False
        if not f.lower().endswith(".lilian"):
            f += ".lilian"
        try:
            self._save_session_state()
            self.project.commit()
            # AVEC LE DOSSIER DES CALCULS. Le .lilian ne contient que des résumés et des chemins ;
            # tout ce qui pèse vit à côté, dans « <projet>.lilian.files ». Copier le seul fichier
            # donnait un projet dont chaque résultat désignait un dossier resté ailleurs.
            neuf = self.project.enregistrer_sous(f)
            ancien = Path(self.project.path)
            self.project.close()
            self._set_project(neuf)
            self._nettoyer_brouillon(ancien)
            self.scratch = False
            self.dirty = False
            self._update_title()
            self.statusBar().showMessage(_tr("Projet enregistré : %s" )% f, 6000)
            return True
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, _tr("Enregistrement impossible : %s") % tr_erreur(e))
            return False

    def _nettoyer_brouillon(self, ancien: Path):
        """Efface le brouillon une fois qu'il a été enregistré ailleurs, et lui seul.

        On ne touche qu'à ce qui est sous le dossier des brouillons : un projet que l'utilisateur avait
        rangé lui-même n'est jamais supprimé, même si « Enregistrer sous » l'a recopié ailleurs.
        """
        try:
            ancien = Path(ancien).resolve()
            racine = self.dossier_brouillons().resolve()
            if racine not in ancien.parents:
                return
            import shutil as _sh
            _sh.rmtree(ancien.parent, ignore_errors=True)
        except Exception:
            pass

    def _set_project(self, proj, remember: bool = True):
        if self.project is not None:
            try:
                self.project.close()
            except Exception:
                pass
        self.project = proj
        self.cur_mol_id = None
        self._sessions = {}
        if proj:
            self.scratch = False
            if remember:
                self.s.setValue("last_project", str(proj.path))
            if remember:
                rec = [r for r in self.s.value("recent", []) or [] if r != str(proj.path)]
                self.s.setValue("recent", ([str(proj.path)] + rec)[:8])
                self.update_recent_menu()
        self.proj_panel.set_project(proj)
        self.session_id = self.proj_panel.session_id
        if self.session_id is not None:
            self._load_session_state(self.session_id)
        self.setWindowTitle(f"{APP_NAME} {__version__}" + (f" — {proj.name}" if proj else ""))

    # ---- sessions : chaque session est un onglet indépendant (sa propre molécule à l'écran)
    def _noter_dossiers_orphelins(self, restes):
        """Écrit la liste des dossiers que le projet abandonné ne référence plus.

        Elle remplace la boîte de dialogue qui s'ouvrait à la fermeture : l'information est la même,
        mais elle attend qu'on vienne la chercher au lieu de barrer la sortie.
        """
        if not restes:
            return
        import datetime
        for base in [Path(x).parent for x in restes[:1]] + [Path.home()]:
            try:
                f = Path(base) / "calculs-non-references.txt"
                with f.open("a", encoding="utf-8") as fh:
                    fh.write(_tr("# %s — projet quitté sans enregistrer ; ces dossiers restent sur le "
                             "disque\n") % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
                    for r in restes:
                        fh.write("%s\n" % r)
                return
            except OSError:
                continue

    def _save_session_state(self):
        """Mémorise la molécule affichée dans la session courante (en mémoire et dans le fichier .lilian)."""
        if self.session_id is None:
            return
        # LE CACHE GARDE AUSSI LES IMAGES.
        #
        # Il ne retenait que la molécule : en revenant sur un onglet, les images importées avaient
        # disparu, alors même qu'elles étaient dans le fichier. On les saisit ici, sous la forme
        # qu'elles prennent dans le projet.
        self._sessions[self.session_id] = (self.mol, self.cur_mol_id, self._saisir_images())
        if not self.project:
            return
        try:
            if self.mol.atoms:
                text, fmt = self._molecule_text()
                self.project.set_draft(self.session_id, text, fmt, self.cur_mol_id)
            else:
                self.project.clear_draft(self.session_id)
        except Exception:
            pass                                    # un brouillon illisible ne doit jamais bloquer le changement d'onglet

    def _load_session_state(self, sid: int):
        """Remet à l'écran la molécule de la session demandée ; écran vide si la session n'a rien."""
        if sid in self._sessions:
            garde = self._sessions[sid]
            mol, mol_id = garde[0], garde[1]
            self.set_current(mol)
            self.cur_mol_id = mol_id
            self._reposer_images(garde[2] if len(garde) > 2 else [])
            return
        mol, mol_id, images = Molecule(), None, []
        d = self.project.draft(sid) if self.project else None
        if d:
            # LE BROUILLON EST ÉCRIT AU FORMAT NATIF : IL DOIT ÊTRE RELU AINSI.
            #
            # Il était enregistré au format natif — celui qui garde les flèches, les traits au
            # pinceau et les images — mais relu en l'écrivant dans un fichier « draft.lilian »
            # confié à RDKit, qui ne connaît pas ce format. L'exception était avalée, la molécule
            # revenait VIDE, et le dessin comme les images disparaissaient : tout était pourtant
            # bien dans le fichier.
            if (d.get("fmt") or "") == "lilian":
                from lilian.chem import etat
                try:
                    mol, images = etat.lire(d["data"])
                    mol_id = d.get("current_mol")
                except Exception as e:
                    self.statusBar().showMessage(
                        _tr("Le dessin enregistré n'a pas pu être relu : %s") % tr_erreur(e), 8000)
                    mol, mol_id, images = Molecule(), None, []
            else:
                try:
                    import tempfile
                    f = Path(tempfile.mkdtemp()) / f"draft.{d['fmt']}"
                    f.write_text(d["data"], encoding="utf-8")
                    mol = rb.read_molecule(f)
                    mol_id = d.get("current_mol")
                except Exception:
                    mol, mol_id = Molecule(), None
        self.set_current(mol)
        self.cur_mol_id = mol_id
        # Les images sont reposées APRÈS la molécule : `set_current` remet la page à neuf.
        self._reposer_images(images)
        self._sessions[sid] = (self.mol, self.cur_mol_id, self._saisir_images())

    def _saisir_images(self):
        """Les images de la page, sous la forme qu'elles prennent dans le projet."""
        calque = getattr(getattr(self, "view2d", None), "images", None)
        if calque is None:
            return []
        from lilian.chem import etat
        try:
            return etat.images_vers_liste(calque)
        except Exception:
            return []

    def _reposer_images(self, images):
        """Remet les images importées sur la page 2D. Rend le nombre reposé."""
        calque = getattr(getattr(self, "view2d", None), "images", None)
        if calque is None:
            return 0
        from lilian.chem import etat
        try:
            n = etat.liste_vers_images(calque, images or [])
        except Exception:
            return 0
        self.view2d.update()
        return n

    def _session_changed(self, sid: int):
        if sid == self.session_id:
            return
        self._save_session_state()
        self.session_id = sid
        self._load_session_state(sid)
        self.calc.reset_results()
        self.statusBar().showMessage(
            _tr("Session « %s » : les molécules et les résultats sont propres à cette session.")
            % self._session_name(sid), 6000)

    def _session_name(self, sid: int) -> str:
        if not self.project:
            return ""
        r = self.project.session(sid)
        return r["name"] if r else ""

    def new_project(self):
        f, _ = QFileDialog.getSaveFileName(self, _tr("Nouveau projet Lilian"), str(Path.home() / "Documents" / "Projet.lilian"),
                                           "Projet Lilian (*.lilian)")
        if not f:
            return
        try:
            self._set_project(LilianProject.create(f))
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, str(e))

    def open_project(self, path=None):
        path = path or QFileDialog.getOpenFileName(self, _tr("Ouvrir un projet Lilian"), str(Path.home() / "Documents"),
                                                   "Projet Lilian (*.lilian)")[0]
        if not path:
            return
        try:
            recup = LilianProject.copie_a_recuperer(path)
            if recup is not None:
                r = QMessageBox.question(
                    self, APP_NAME,
                    _tr("<b>Une séance de travail ne s'est pas terminée normalement.</b><br><br>"
                    "Lilian a gardé l'état du projet tel qu'il était à ce moment-là, et il est plus "
                    "récent que le fichier. Veux-tu le récupérer ?<br><br>"
                    "<b>Oui</b> : ouvrir cet état (rien n'est écrit tant que tu n'enregistres pas).<br>"
                    "<b>Non</b> : ouvrir le fichier tel qu'il est, et oublier cet état."),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
                if r == QMessageBox.Yes:
                    pr = LilianProject.recuperer(path)
                    self._set_project(pr)
                    self.dirty = True
                    self._update_title()
                    return
            self._set_project(LilianProject.open(path))
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, str(e))

    def _remplir_learning(self):
        """Une entrée par fiche, avec ses langues en sous-menu."""
        from lilian.ui.learning import fiches_disponibles
        m = self.menu_learning
        m.clear()
        fiches = fiches_disponibles()
        if not fiches:
            a = m.addAction("Aucune fiche n'accompagne cette installation")
            a.setEnabled(False)
            return
        noms = {"fr": "Lilian FR", "en": "Lilian EN"}
        for cle, titre, fichiers in fiches:
            sous = m.addMenu(titre)
            for lang in ("fr", "en"):
                if lang in fichiers:
                    sous.addAction(noms.get(lang, lang.upper()),
                                   lambda c=cle, l=lang: self.ouvrir_fiche(c, l))
            sous.addSeparator()
            sous.addAction("Download PDF", lambda c=cle: self.ouvrir_fiche(c, None, telecharger=True))

    def ouvrir_fiche(self, cle: str, lang=None, telecharger: bool = False):
        """Ouvre la fenêtre des fiches sur celle-ci, dans cette langue."""
        from lilian.ui.learning import FenetreFiches
        f = getattr(self, "_fiches", None)
        if f is None:
            f = FenetreFiches(self)
            self._fiches = f
        i = f.cb_fiche.findText(cle, Qt.MatchFixedString)
        if i < 0:
            for k in range(f.cb_fiche.count()):
                d = f.cb_fiche.itemData(k)
                if d and d[0] == cle:
                    i = k
                    break
        if i >= 0:
            f.cb_fiche.setCurrentIndex(i)
        if lang:
            j = f.cb_langue.findData(lang)
            if j >= 0:
                f.cb_langue.setCurrentIndex(j)
        f.show()
        f.raise_()
        f.activateWindow()
        if telecharger:
            f._telecharger()

    def update_recent_menu(self):
        self.recent_menu.clear()
        for r in self.s.value("recent", []) or []:
            self.recent_menu.addAction(r, lambda r=r: self.open_project(r))

    def _molecule_text(self):
        """(texte, format) de la page courante, au format natif « lilian ».

        C'était du SDF, ou du XYZ sans RDKit. Ces formats décrivent une structure chimique et rien
        d'autre : les flèches, les textes, les traits au pinceau, les images importées, les couleurs
        et les notes posées sur les atomes disparaissaient à l'enregistrement — sans message,
        puisque du point de vue du SDF rien n'était perdu. Un mécanisme réactionnel réenregistré
        revenait sans ses flèches.

        Le format natif garde tout, images comprises, écrites DANS le projet : un fichier .lilian
        doit pouvoir partir seul par courriel et s'ouvrir ailleurs à l'identique.
        """
        from lilian.chem import etat
        calque = getattr(self.view2d, "images", None)
        return etat.ecrire(self.mol, calque), "lilian"

    def save_current(self):
        m = self.mol
        if not m.atoms or not self.project:
            return
        try:
            text, fmt = self._molecule_text()
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        if self.cur_mol_id:
            self.project.save_molecule(self.session_id, m.name or m.formula(), text, fmt, self.cur_mol_id)
        else:
            name, ok = QInputDialog.getText(self, t("save_mol"), t("name"), text=m.name or m.formula())
            if not ok or not name.strip():
                return
            m.name = name.strip()
            self.cur_mol_id = self.project.save_molecule(self.session_id, m.name, text, fmt)
        self.proj_panel.refresh()

    def load_molecule_id(self, mol_id: int):
        row = self.project.load_molecule(mol_id) if self.project else None
        if not row:
            return
        import tempfile
        name, fmt, data = row
        images = []
        if fmt == "lilian":
            from lilian.chem import etat
            try:
                mol, images = etat.lire(data)
            except Exception as e:
                QMessageBox.warning(self, APP_NAME, f"{name}\n{e}")
                return
        else:
            # Les enregistrements d'avant restent lisibles : un projet existant ne doit rien perdre.
            f = Path(tempfile.mkdtemp()) / f"{name}.{fmt}"
            f.write_text(data, encoding="utf-8")
            try:
                mol = rb.read_molecule(f)
            except Exception as e:
                QMessageBox.warning(self, APP_NAME, f"{name}\n{e}")
                return
        mol.name = name
        self.set_current(mol)
        # Les images sont reposées APRÈS la molécule : `set_current` remet la page à neuf.
        calque = getattr(self.view2d, "images", None)
        if calque is not None:
            from lilian.chem import etat
            try:
                etat.liste_vers_images(calque, images)
                self.view2d.update()
            except Exception:
                pass
        self.cur_mol_id = mol_id

    OPEN_FILTER = ("Tous les fichiers compris (*.lilian *.mol *.sdf *.xyz *.pdb *.mol2 *.cif);;"
                   "Projet Lilian (*.lilian);;MDL molfile (*.mol);;SDF (*.sdf);;XYZ (*.xyz);;PDB (*.pdb);;"
                   "Mol2 (*.mol2);;CIF (*.cif);;Tous (*)")

    def open_any(self, path: str = ""):
        """Une seule entrée pour tout ouvrir : un .lilian ouvre le projet, les autres formats la molécule."""
        if not path:
            path, _ = QFileDialog.getOpenFileName(self, _tr("Ouvrir un fichier"), str(Path.home()), self.OPEN_FILTER)
        if not path:
            return
        p = Path(path)
        if p.suffix.lower() == ".lilian":
            self.open_project(str(p))
            return
        self.open_molecule_file(p)

    def open_molecule_file(self, p: Path):
        """Charge une molécule à l'écran dans la session courante et l'ajoute à la session du projet."""
        try:
            mol = rb.read_molecule(p)
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, f"{p.name}\n{e}")
            return
        mol.name = mol.name or p.stem
        self.set_current(mol)
        if self.project and self.session_id is not None:
            try:
                self.cur_mol_id = self.project.save_molecule(
                    self.session_id, mol.name, p.read_text(encoding="utf-8", errors="replace"),
                    p.suffix.lower().lstrip("."))
                self.proj_panel.refresh()
            except Exception:
                pass
        self._save_session_state()
        self.view3d.say(_tr("%s ouvert dans la session « %s ».")
                        % (p.name, self._session_name(self.session_id)), 6000)

    def import_molecule(self):
        if not self.project:
            return
        exts = " ".join("*" + e for e in sorted(MOL_EXT))
        files, _ = QFileDialog.getOpenFileNames(self, t("import_mol"), "",
                                                _tr("Molécules (%s)") % exts)
        self._import(files)

    def _import(self, files):
        for f in files:
            p = Path(f)
            try:
                self.project.save_molecule(self.session_id, p.stem, p.read_text(encoding="utf-8", errors="replace"),
                                           p.suffix.lower().lstrip("."))
            except Exception as e:
                QMessageBox.warning(self, APP_NAME, f"{f}\n{e}")
        self.proj_panel.refresh()

    def export_selected(self):
        if not self.mol.atoms:
            return
        dest, _ = QFileDialog.getSaveFileName(self, t("export_xyz"), (self.mol.name or self.mol.formula()) + ".xyz",
                                              "XYZ (*.xyz);;SDF (*.sdf)")
        if not dest:
            return
        try:
            if dest.lower().endswith(".sdf"):
                rb.save_sdf(self.mol, dest)
            else:
                Path(dest).write_text(write_xyz([(a.el, a.x, a.y, a.z) for a in self.mol.atoms], self.mol.name or ""),
                                      encoding="utf-8")
        except Exception as e:
            QMessageBox.warning(self, APP_NAME, str(e))

    def open_qtaimmm(self):
        """Ouvre la fenêtre de docking QtaiM/MM, en lui donnant la molécule dessinée."""
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        if getattr(self, "_qtaimmm", None) is None:
            self._qtaimmm = QtaimMmWindow(self, get_mol=lambda: self.mol,
                                          on_result=self._record_result)
        self._qtaimmm.show()
        self._qtaimmm.raise_()
        self._qtaimmm.activateWindow()

    def _workdir(self, label, params):
        """Dossier du calcul : dans le dossier du projet (« .lilian.files ») sinon dossier temporaire."""
        import tempfile
        if self.project:
            return self.project.new_run_dir(label)
        return Path(tempfile.mkdtemp(prefix="lilian_" + label + "_"))

    #: Ce qu'on sait du dernier calcul lancé, pour le rapport d'incident. Il n'est PAS enregistré
    #: dans le projet : c'est un renseignement de session, et il doit rester disponible même quand
    #: le calcul a échoué — c'est-à-dire précisément quand il n'y a pas de résultat à enregistrer.
    dernier_calcul = None

    def _record_result(self, kind, title, params, summary, code, folder):
        self.dernier_calcul = dict(params or {}, code=code, dir=str(folder), kind=kind,
                                   title=title)
        if self.project and self.session_id:
            # UN CALCUL CONDUIT PAR ÉTAPES RESTE UN CALCUL.
            #
            # Chaque étape inscrivait son propre résultat : une dynamique en laissait sept, un
            # docking QTAIM/MM deux, pour un seul travail et un seul dossier. La liste devenait
            # illisible, et l'on ne savait plus lequel rouvrir. Quand une entrée existe déjà pour ce
            # dossier et ce genre, elle est mise à jour : le titre suit l'avancement, le code devient
            # celui de la dernière étape, et le résumé s'enrichit au lieu de se multiplier.
            ancien = self.project.result_du_dossier(self.session_id, kind, str(folder))
            if ancien is not None:
                fusion = dict(ancien.get("summary") or {})
                fusion.update(summary or {})
                self.project.maj_result(ancien["id"], title, params, fusion, code, str(folder))
            else:
                self.project.add_result(self.session_id, kind, title, params, summary, code,
                                        str(folder))
            self.proj_panel._fill_results()
            self.mark_dirty()              # un résultat de plus à ne pas perdre

    def _load_code(self, code):
        try:
            self.calc.apply_code(code)
            self.calc_dock.show()
        except Exception as e:
            QMessageBox.information(self, "Code de calcul", str(e))

    def closeEvent(self, e):
        """Demande ce qu'on fait du travail en cours avant de fermer.

        Raccourcis : <b>Entrée</b> enregistre puis quitte, <b>Suppr</b> quitte sans enregistrer, <b>Échap</b> annule
        la fermeture. Rien n'est jeté par inadvertance, et rien n'est écrit sans qu'on l'ait demandé.
        """
        if self.a_des_modifications():
            box = QMessageBox(self)
            box.setWindowTitle(APP_NAME)
            box.setIcon(QMessageBox.Question)
            box.setTextFormat(Qt.RichText)
            box.setText("<b>Le projet n'est pas enregistré.</b>")
            box.setInformativeText(
                (_tr("Il n'a pas encore de fichier : il faudra choisir où le mettre.<br><br>") if self.scratch else
                 _tr("Fichier : %s<br><br>") % self.project.path)
                + "Les dossiers de calcul de cette séance restent sur le disque dans les deux "
                  "cas : quitter sans enregistrer ne perd aucun calcul, seulement le projet qui "
                  "les référence.<br><br>"
                + _tr("<b>Entrée</b> : enregistrer et quitter &nbsp;·&nbsp; <b>Suppr</b> : quitter sans enregistrer "
                  "&nbsp;·&nbsp; <b>Échap</b> : annuler"))
            b_save = box.addButton(_tr("Enregistrer et quitter"), QMessageBox.AcceptRole)
            b_drop = box.addButton(_tr("Quitter sans enregistrer"), QMessageBox.DestructiveRole)
            b_cancel = box.addButton("Annuler", QMessageBox.RejectRole)
            box.setDefaultButton(b_save)                 # Entrée
            box.setEscapeButton(b_cancel)                # Échap
            QShortcut(QKeySequence(Qt.Key_Delete), box, b_drop.click)
            box.exec()
            clicked = box.clickedButton()
            if clicked is b_cancel:
                e.ignore()
                return
            if clicked is b_save and not self.save_project():
                e.ignore()                               # l'enregistrement a échoué ou a été annulé
                return
            if clicked is b_drop:
                # Les résultats lourds, eux, sont déjà sur le disque : on dit où, plutôt que de les
                # effacer. Personne ne doit perdre quatre heures de calcul sur un clic.
                #
                # Cette information arrivait AUTREFOIS dans une seconde boîte, juste après le clic
                # sur « Quitter sans enregistrer ». On venait de dire qu'on voulait partir, et il
                # fallait congédier une fenêtre de plus pour y arriver : la réponse à une question
                # qu'on n'avait pas posée, au moment où l'on en avait le moins envie. Les chemins
                # sont désormais ÉCRITS dans un fichier à côté des calculs, et la boîte du dessus
                # prévient d'avance, en une ligne, que les dossiers restent. Quitter ne demande donc
                # plus qu'un clic, et rien n'est perdu pour qui veut retrouver ses dossiers.
                try:
                    restes = self.project.dossiers_orphelins()
                except Exception:
                    restes = []
                self._noter_dossiers_orphelins(restes)
                self.project.abandonner()
                self.project = None
        self._save_session_state()
        if self.project:
            try:
                self.project.close()
            except Exception:
                pass
        # ON NE QUITTE PAS PENDANT QU'UNE SYNTHÈSE ÉCRIT UN FICHIER.
        #
        # La synthèse d'un morceau se fait dans un fil et peut durer quelques secondes. Couper
        # le logiciel au milieu laisse un .wav TRONQUÉ dans le cache, que le lancement suivant
        # prendra pour un fichier valide : la musique se coupera alors en plein milieu, et le
        # défaut se reproduira à chaque démarrage jusqu'à ce qu'on pense à vider le cache à la
        # main. L'attente est plafonnée pour qu'une synthèse bloquée n'empêche jamais de
        # fermer : au pire on quitte, ce qui est toujours préférable à une fenêtre qui refuse.
        try:
            from lilian.ui.musique import attendre_les_syntheses
            attendre_les_syntheses(4000)
        except Exception:
            pass
        super().closeEvent(e)

    # ---- glisser-déposer ----
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        files = [u.toLocalFile() for u in e.mimeData().urls()]
        for f in files:
            if Path(f).suffix.lower() == ".lilian":
                self.open_project(f)
                return
        mols = [f for f in files if Path(f).suffix.lower() in MOL_EXT]
        if len(mols) == 1:
            self.open_molecule_file(Path(mols[0]))
        elif mols and self.project:
            self._import(mols)


def install_error_reporter():
    """Fait remonter les erreurs Python qui surviennent DANS un bouton ou un menu.

    Qt attrape les exceptions levées à l'intérieur d'un slot, les écrit sur la sortie d'erreur — invisible
    dans une application empaquetée — et continue. Le bouton paraît alors simplement inerte, sans le moindre
    message : c'est exactement ce qui est arrivé au bouton « Lancer » du redocking, où une référence à un
    widget détruit levait une exception à chaque clic. Désormais, l'erreur est affichée, et écrite dans un
    fichier à côté des réglages pour qu'on puisse la copier.
    """
    import traceback
    from PySide6.QtWidgets import QMessageBox

    seen = set()

    def hook(kind, value, tb):
        text = "".join(traceback.format_exception(kind, value, tb))
        key = text.strip().splitlines()[-1] if text.strip() else str(value)
        sys.__excepthook__(kind, value, tb)
        try:
            d = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "Lilian"
            d.mkdir(parents=True, exist_ok=True)
            with open(d / "erreurs.log", "a", encoding="utf-8") as fh:
                fh.write("\n" + "-" * 70 + "\n" + text)
        except Exception:
            pass
        if key in seen:                     # une erreur qui se répète à chaque image ne doit pas noyer l'écran
            return
        seen.add(key)
        try:
            box = QMessageBox()
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("Lilian — erreur interne")
            box.setText(_tr("Une action n'a pas pu aboutir.\n\n%s") % key)
            box.setDetailedText(text)
            # LE RAPPORT COMPLET, EN UN BOUTON. La trace seule ne suffit presque jamais : il faut
            # aussi la version, la plateforme, l'état des moteurs et le dernier calcul lancé — et
            # ces renseignements vivaient dans quatre endroits différents, qu'il fallait aller
            # chercher un par un. C'est exactement la liste qu'on réclame à qui signale une panne.
            b_rap = box.addButton(_tr("Copier le rapport complet"),
                                  QMessageBox.ButtonRole.ActionRole)
            box.addButton(QMessageBox.Ok)

            def _copier():
                from lilian import rapport as _R
                from PySide6.QtWidgets import QApplication as _QA
                dernier = None
                for w in _QA.topLevelWidgets():
                    dernier = getattr(w, "dernier_calcul", None)
                    if dernier:
                        break
                txt = _R.rapport_incident(trace=text, dernier=dernier)
                _QA.clipboard().setText(txt)
                f = _R.ecrire(trace=text, dernier=dernier)
                QMessageBox.information(
                    None, "Rapport d'incident",
                    _tr("Le rapport est dans le presse-papiers")
                    + (_tr(" et dans « %s ».") % f.name if f else ".")
                    + _tr("\n\nIl contient la version, la machine, l'état des moteurs, le dernier "
                      "calcul et la fin des journaux. Aucun chemin de fichier personnel : "
                      "seulement des noms."))

            b_rap.clicked.connect(_copier)
            box.exec()
        except Exception:
            pass

    sys.excepthook = hook


def run():
    app = QApplication(sys.argv)
    from lilian.ui import wheel
    wheel.install(app)          # la molette défile, elle ne change plus un réglage au survol
    install_error_reporter()
    app.setApplicationName(APP_NAME)
    reglages = QSettings("Lilian", "Lilian")
    mode = reglages.value("ui_mode", "sombre") or "sombre"
    theme.apply(app, mode)               # couleurs reprises de la version Android de Lilian
    # LA LANGUE EST POSÉE AVANT DE BÂTIR LA FENÊTRE, et le traducteur juste après : il travaille au
    # moment où chaque fenêtre s'affiche, y compris celles qui n'existent pas encore.
    from lilian import i18n
    from lilian import traduction
    i18n.set_lang(str(reglages.value("lang", "fr") or "fr"))
    traduction.installer(app)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
