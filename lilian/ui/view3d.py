"""Vue 3D : projection + tri en profondeur (même principe que le moteur de l'appli mobile).

Outils et icônes inspirés d'Avogadro 2 (Hanwell et al., J. Cheminform. 2012, 4, 17).
"""
import math
from typing import List, Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (QAction, QActionGroup, QBrush, QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF,
                           QRadialGradient)
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QHBoxLayout, QMenu, QToolButton, QWidget, QLabel)

from lilian.chem import edit, geom
from lilian.chem import elements as E
from lilian.chem import rdkit_bridge as rb
from lilian.chem.molecule import Molecule
from lilian.chem.sync import finish_edit, pre_state
from lilian.ui import raster, theme
from lilian.ui.camera import Camera
from lilian.ui.gizmo import COLORS as GCOL, NAMES as GNAMES, Gizmo
from lilian.ui.icons import icon
from lilian.ui.ptable import PeriodicTable

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr_cause(s: str) -> str:
    """Traduit la cause d'un échec de rendu, qui arrive préfixée du nom de son exception.

    `LAST_ERROR` vaut « RuntimeError: contexte OpenGL refusé par le système ». Le nom de
    l'exception n'est pas du texte d'interface et ne se traduit pas ; la phrase qui suit, si.
    """
    if not s:
        return s
    tete, sep, reste = s.partition(": ")
    if sep and tete.endswith("Error"):
        return tete + sep + (_tr(reste) or reste)
    return _tr(s) or s


def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


STYLES = [("Boules et bâtons", "ballstick"), ("Bâtons", "sticks"), ("Sphères", "spheres"), ("Fil", "wire")]
ELEMENTS = ["C", "H", "N", "O", "F", "P", "S", "Cl", "Br", "I", "B", "Si"]
TOOLS = [("nav", "nav", "Navigation : tourner (clic gauche), déplacer (clic droit), zoom (molette)"),
         ("draw", "pencil", "Dessiner : clic = atome / changer l'élément · glisser = liaison"),
         ("erase", "eraser", "Supprimer un atome ou une liaison"),
         ("select", "select", "Sélectionner une zone (double-clic = toute la molécule)"),
         ("move", "move", "Déplacer un atome ou la sélection"),
         ("measure", "ruler", "Mesurer : 2 atomes = distance, 3 = angle, 4 = dièdre")]


def qc(rgb, a=255):
    return QColor(rgb[0], rgb[1], rgb[2], a)


class View3D(QWidget):
    def __init__(self, bg: QColor, mol: Molecule = None):
        super().__init__()
        self.bg = bg
        self.cam = Camera()
        self.gizmo = Gizmo()
        self.mol = None
        self.style = "ballstick"
        self.tool = "nav"
        self.element = "C"
        self.shaping = False
        self.show_h = True
        self.show_charge = None
        self.overlays = []                 # structures additionnelles (docking : poche, ligands) : {xyz, bonds, color, width, elements}
        self.hide_main = False
        self.overlay_points = []           # points colorés (métaux) : (x, y, z, (r, g, b))
        self.show_stereo = False
        self._stereo = ({}, {})
        self.on_gizmo_size = None
        self.on_ph = None
        self.selected = set()
        self.measure_ids = []
        self.status = ""
        self.meshes = []                 # lobes d'orbitales / densités : [{"tris": (T,3,3), "color": (r,g,b), "alpha": a}]
        self._anim = None                # animation : liste de jeux de coordonnées
        # Liaisons recalculées à chaque image. Utilisé UNIQUEMENT par l'animation d'un scan relaxé, où une
        # liaison qu'on étire reste sinon dessinée comme un bâton de 3 Å. Hors de ce cas, l'attribut reste à
        # False et le dessin des liaisons est exactement celui d'avant, à l'octet près.
        self.dynamic_bonds = False
        #: Image de référence d'un chemin : celle à laquelle on compare les longueurs pour savoir
        #: si une liaison a VRAIMENT changé, ou si elle est simplement celle qu'elle a toujours été.
        self._anim_ref = None
        # ---- niveau de détail pendant la manipulation -------------------------------------------------
        # Les lobes d'orbitales sont rastérisés en logiciel : à la résolution de rendu définitive, une image
        # coûte environ 190 ms, donc cinq images par seconde — on ne peut pas tourner la molécule. Pendant
        # qu'on la manipule, on rastérise donc plus petit et Qt agrandit ; dès qu'on lâche, l'image est
        # refaite à pleine résolution. L'image qu'on REGARDE est inchangée : seules les images intermédiaires,
        # celles qui défilent, sont calculées plus grossièrement, et elles sont en mouvement.
        self._interacting = False
        self._lobe_cache = None          # (clé, image) : voir _draw_meshes
        # Rendu des surfaces par la carte graphique. Actif par défaut, et SILENCIEUSEMENT abandonné au
        # premier problème : le chemin logiciel reste la référence et n'a pas changé d'une ligne.
        self.on_palette = None           # prévenu quand la palette change (pour la vue 2D et le ruban)
        self.surfaces_shown = True       # surfaces affichées (piloté par le panneau de calcul)
        self.marks = []                  # points marqués (points critiques QTAIM)
        self.mark_scale = 1.0            # multiplicateur de taille des points marqués
        self.mark_labels = False         # écrire le numéro à côté de chaque point
        self.esp_scale = None            # échelle graduée de la carte ESP
        self.esp_labels = []             # valeurs posées sur la surface, aux extrema
        self.use_gpu = True
        self._gpu_warned = False
        self._gpu_checked = False
        # Transparence des surfaces, réglable : 0 = invisible, 100 = opaque. Les lobes cachent la molécule
        # quand ils sont opaques, et on veut parfois voir les atomes au travers.
        self.mesh_opacity = 92
        self._lod_timer = QTimer(self)
        self._lod_timer.setSingleShot(True)
        self._lod_timer.setInterval(160)
        self._lod_timer.timeout.connect(self._end_interaction)
        self._anim_i = 0
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._anim_tick)
        self._drag = None
        self._press = None
        self._cursor = None
        self._press_xy = None
        self._moved = False
        self._shaper = None
        self._band = None
        self._scr = np.zeros((0, 2))
        self._z = np.zeros(0)
        self._k = np.zeros(0)
        self.on_gizmo_mode = None          # rappel (mode) pour mémoriser le réglage
        self.setMinimumSize(200, 200)
        self.setFocusPolicy(Qt.StrongFocus)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self._build_bar()
        self.set_molecule(mol or Molecule())

    # ------------------------------------------------------------ barre d'outils (icônes seules)
    def _build_bar(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("bar")
        self.bar.setStyleSheet(theme.BAR_CSS)
        lay = QHBoxLayout(self.bar)
        lay.setContentsMargins(5, 3, 5, 3)
        lay.setSpacing(2)
        self.tool_group = QButtonGroup(self)
        self.tool_buttons = {}
        for key, ic, tip in TOOLS:
            b = QToolButton()
            b.setIcon(icon(ic))
            b.setIconSize(QSize(21, 21))
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setChecked(key == self.tool)
            b.clicked.connect(lambda _=False, k=key: self.set_tool(k))
            self.tool_group.addButton(b)
            self.tool_buttons[key] = b
            lay.addWidget(b)
        # RACCOURCIS CHIFFRÉS : changer d'outil sans quitter la molécule des yeux.
        from lilian.ui import raccourcis_outils
        raccourcis_outils.numeroter(self, [k for k, _ic, _tip in TOOLS], taille=21)
        raccourcis_outils.lettres_elements(self, self._choisir_element)
        # LISTE DES ÉLÉMENTS : le tableau périodique passe EN BAS de la liste, après tous les éléments.
        # En bouton séparé il prenait une place que l'écran 3D n'a pas, et on finissait par ne plus voir le
        # choix d'élément lui-même.
        self.el_combo = QComboBox()
        self.el_combo.addItems(ELEMENTS)
        self.el_combo.insertSeparator(self.el_combo.count())
        self.el_combo.addItem("Tableau périodique…")
        self.el_combo.setToolTip("Élément utilisé par l'outil Dessiner. Le tableau périodique complet est "
                                 "en bas de cette liste.")
        # Une liste déroulante se dimensionne par défaut sur son entrée la plus longue : « Tableau
        # périodique… » lui donnait une largeur démesurée pour afficher un « C ». On la fixe à la largeur
        # d'un symbole à deux lettres ; la liste déroulée, elle, s'élargit toute seule.
        self.el_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.el_combo.setMinimumContentsLength(3)
        self.el_combo.setMaximumWidth(78)
        self.el_combo.view().setMinimumWidth(190)
        self.el_combo.currentTextChanged.connect(self._element_chosen)
        lay.addWidget(self.el_combo)
        # ----- un seul bouton « Outils » pour ce qui encombrait la barre. L'écran 3D n'est pas large, et
        # chaque bouton de plus mangeait la place du choix d'élément, qui sert à chaque trait.
        self.b_tools = QToolButton()
        self.b_tools.setObjectName("txt")
        self.b_tools.setText(_tr("Outils"))
        self.b_tools.setPopupMode(QToolButton.InstantPopup)
        self.b_tools.setToolTip("Couleurs, style de rendu, tableau périodique, hydrogènes, "
                                "configuration R/S–E/Z, sphère armillaire, export d'image, diagnostic")
        tools = QMenu(self.b_tools)
        self._tools_menu = tools
        tools.addAction("Couleurs des atomes…").triggered.connect(lambda: self._edit_colors())
        # ---- PALETTES : un seul choix actif, une coche qui dit la vérité, et un retour en arrière.
        #
        # Les coches étaient posées une fois pour toutes à la construction et jamais revues : après deux
        # changements, deux entrées paraissaient cochées à la fois et aucune ne correspondait forcément à
        # la palette réellement employée. Et une couleur imposée à un atome ne se retirait que depuis une
        # fenêtre qu'il fallait savoir ouvrir — d'où l'impression qu'elle restait pour toujours.
        pal = tools.addMenu("Palette d'éléments")
        self._pal_group = QActionGroup(self)
        self._pal_group.setExclusive(True)
        self._pal_actions = {}
        for _name in E.PALETTES:
            _a = pal.addAction(_name)
            _a.setCheckable(True)
            _a.setActionGroup(self._pal_group)
            _a.setChecked(_name == E.palette_name)
            _a.triggered.connect(lambda _c=False, n=_name: self._set_palette(n))
            self._pal_actions[_name] = _a
        pal.aboutToShow.connect(self._sync_palette_menu)
        tools.addAction("Couleurs d'origine (annuler les couleurs imposées)").triggered.connect(
            self._reset_colors)
        style = tools.addMenu("Style de rendu")
        self._style_actions = {}
        for lab, key in STYLES:
            _a = style.addAction(lab)
            _a.setCheckable(True)
            _a.setChecked(key == self.style)
            _a.triggered.connect(lambda _c=False, k=key: self.set_style(k))
            self._style_actions[key] = _a
        tools.addSeparator()
        tools.addSeparator()
        tools.addAction("Enregistrer les surfaces en 3D (.glb)…").triggered.connect(
            lambda: self._export_surfaces())
        tools.addAction("Tableau périodique…").triggered.connect(lambda: self._open_table())
        lay.addWidget(self.b_tools)

        # LE BOUTON « … » A ÉTÉ RETIRÉ.
        #
        # Il ouvrait le diagnostic du rendu des surfaces, qui se trouve désormais dans Réglages.
        # Deux chemins vers la même fenêtre, dont l'un porte un libellé qui ne dit rien de ce qu'il
        # fait, encombraient une barre d'outils déjà dense. L'attribut reste pour qui le consulte,
        # mais plus rien ne l'affiche.
        # L'INDICATION GPU / CPU A ÉTÉ RETIRÉE DE LA BARRE.
        #
        # Elle y occupait une place pour une information qu'on ne consulte qu'une fois, le jour où
        # l'on se demande pourquoi les surfaces rament. Ce jour-là, le diagnostic complet de
        # Réglages dit bien davantage qu'un mot de trois lettres. L'attribut reste à None pour que
        # ce qui le consultait ne tombe pas.
        self.b_render = None

        opt = QToolButton()
        opt.setObjectName("txt")
        opt.setText("Opt")
        opt.setToolTip("Optimisation de géométrie complète (MMFF94, plusieurs conformères)")
        opt.clicked.connect(lambda _=False: self.full_relax())
        lay.addWidget(opt)
        fit = QToolButton()
        fit.setIcon(icon("fit"))
        fit.setIconSize(QSize(21, 21))
        fit.setToolTip("Recentrer la vue sur la molécule")
        fit.clicked.connect(lambda _=False: self.fit_view())
        lay.addWidget(fit)
        self.shape_btn = QToolButton()
        self.shape_btn.setObjectName("shape")
        self.shape_btn.setText("Shaping")
        self.shape_btn.setCheckable(True)
        self.shape_btn.setToolTip(_tr("Shaping : la molécule suit quand on déplace un atome (vert = actif)"))
        self.shape_btn.toggled.connect(self.set_shaping)
        lay.addWidget(self.shape_btn)
        self.lock_btn = QToolButton()
        self.lock_btn.setObjectName("lock")
        self.lock_btn.setCheckable(True)
        self.lock_btn.setText(_tr("Verrouiller"))
        self.lock_btn.setToolTip("Verrouiller la structure : plus aucune modification (après une optimisation, elle se verrouille seule)")
        self.lock_btn.clicked.connect(lambda: self.mol.set_locked(self.lock_btn.isChecked()))
        lay.addWidget(self.lock_btn)
        # ---- UN SEUL MENU « OUTILS ».
        #
        # Il y en avait deux : « Outils » et « Tool ▾ » — le même mot dans deux langues, donc deux endroits
        # où chercher la même chose sans savoir lequel. Tout est réuni ici, en sections séparées par des
        # traits : rendu et couleurs d'abord, puis hydrogènes et affichage, puis la sphère armillaire.
        menu = self._tools_menu
        menu.addSeparator()
        menu.addAction("Ajouter les H").triggered.connect(lambda: self.add_hydrogens())
        menu.addAction("Retirer les H").triggered.connect(lambda: self.remove_hydrogens())
        menu.addAction("Ajouter les H selon le pH…").triggered.connect(lambda: self.on_ph() if self.on_ph else None)
        menu.addSeparator()
        # Sans cette case, impossible de dessiner une espèce dont la valence n'est pas celle du tableau :
        # effacer un H de l'eau pour obtenir HO⁻ le faisait aussitôt remettre, puisque l'oxygène neutre en
        # réclame deux. Décochée, la molécule garde exactement les atomes posés.
        # Capture de la vue : exactement ce qui est à l'écran — fond, molécule, orbitales, charges — mais
        # à 600 points par pouce au lieu des 96 d'une copie d'écran, donc net une fois collé ou imprimé.
        from lilian.ui import gl_lobes as _gl
        act_gpu = menu.addAction("Surfaces dessinées par la carte graphique")
        act_gpu.setCheckable(True)
        act_gpu.setChecked(self.use_gpu)
        act_gpu.setToolTip(_tr("Décocher pour revenir au rendu logiciel. État :") + " "
                           + (_tr("carte graphique utilisée") if _gl.available()
                              else _tr("indisponible") + " (%s)"
                              % (_tr_cause(_gl.LAST_ERROR[:80]) or _tr("cause inconnue"))))
        act_gpu.toggled.connect(self._set_gpu)
        # (le diagnostic du rendu est déjà dans la première section : une seule entrée par action)
        menu.addSeparator()
        menu.addAction("Enregistrer l'image (PNG 600 dpi)…").triggered.connect(lambda: self._snap(save=True))
        menu.addAction("Copier l'image (600 dpi)").triggered.connect(lambda: self._snap(save=False))
        menu.addSeparator()
        self.act_auto_h = menu.addAction("Compléter les H automatiquement")
        self.act_auto_h.setCheckable(True)
        self.act_auto_h.setChecked(True)
        self.act_auto_h.setToolTip("Décocher pour garder exactement les atomes posés (HO⁻, radicaux, "
                                   "intermédiaires de réaction).")
        self.act_auto_h.toggled.connect(self._set_auto_h)
        menu.addSeparator()
        self.act_show_h = menu.addAction("Afficher les H")
        self.act_show_h.setCheckable(True)
        self.act_show_h.setChecked(True)
        self.act_show_h.toggled.connect(self.set_show_h)
        self.act_stereo = menu.addAction("Afficher la configuration R/S et E/Z")
        self.act_stereo.setCheckable(True)
        self.act_stereo.toggled.connect(self.set_show_stereo)
        self.charge_menu = menu.addMenu("Charges atomiques (après calcul)")
        self.charge_menu.aboutToShow.connect(self._fill_charge_menu)
        menu.addSeparator()
        sz = menu.addMenu("Taille de la sphère armillaire")
        self._size_group = QActionGroup(self)
        self._size_actions = []
        for n in range(4):
            a = sz.addAction(f"{n}" + (_tr(" (masquée)") if n == 0 else ""))
            a.setCheckable(True)
            a.setChecked(n == self.gizmo.size)
            a.triggered.connect(lambda _=False, n=n: self._menu_size(n))
            self._size_group.addAction(a)
            self._size_actions.append(a)
        md = menu.addMenu("Mode de la sphère")
        self._mode_group = QActionGroup(self)
        self._mode_actions = {}
        for key, lab in (("move", "Déplacement (perles)"), ("auto", "Rotation automatique")):
            a = md.addAction(lab)
            a.setCheckable(True)
            a.setChecked(key == "move")
            a.triggered.connect(lambda _=False, k=key: self._menu_mode(k))
            self._mode_group.addAction(a)
            self._mode_actions[key] = a
        self.b_tools.setMenu(menu)      # le menu complet n'est posé qu'une fois toutes ses sections prêtes

        self.bar.adjustSize()
        self.bar.move(8, 8)

    def set_tool(self, k):
        """Change d'outil, et ABANDONNE la sélection en cours.

        Une sélection appartient à ce qu'on était en train de faire. En la gardant d'un outil à
        l'autre, on se retrouve à dessiner ou à mesurer avec trois atomes encore surlignés, dont on
        ne sait plus ni pourquoi ni depuis quand ils le sont — et le geste suivant s'applique
        parfois à eux, ce qui n'est jamais ce qu'on voulait. `measure_ids` était déjà vidé pour
        cette raison exacte ; la sélection suit la même règle.
        """
        change = (k != self.tool)
        self.tool = k
        if k != "measure":
            self.measure_ids = []
        if change and self.selected:
            self.selected = set()
        if k in self.tool_buttons:
            self.tool_buttons[k].setChecked(True)
        self.update()

    def _style_changed(self, _):
        self.style = STYLES[0][1]
        self.update()

    # ------------------------------------------------------------ API
    def set_background(self, c: QColor):
        self.bg = c
        self.update()

    def set_shaping(self, on: bool):
        self.shaping = on
        if self.shape_btn.isChecked() != on:
            self.shape_btn.setChecked(on)
        self.update()

    def _open_table(self):
        dlg = PeriodicTable(self)
        if dlg.exec() and dlg.chosen:
            if self.el_combo.findText(dlg.chosen) < 0:
                self.el_combo.addItem(dlg.chosen)
            self.el_combo.setCurrentText(dlg.chosen)
            self.set_tool("draw")

    def set_show_h(self, on: bool):
        self.show_h = on
        self.update()

    def _menu_size(self, n):
        self.set_gizmo_size(n)
        if self.on_gizmo_size:
            self.on_gizmo_size(n)

    def _menu_mode(self, k):
        self.set_gizmo_mode(k)
        if self.on_gizmo_mode:
            self.on_gizmo_mode(k)

    def set_gizmo_size(self, n: int):
        self.gizmo.size = max(0, min(3, int(n)))
        if getattr(self, "_size_actions", None):
            self._size_actions[self.gizmo.size].setChecked(True)
        self.update()

    def set_gizmo_mode(self, mode: str):
        self.gizmo.auto = (mode == "auto")
        if getattr(self, "_mode_actions", None):
            self._mode_actions["auto" if self.gizmo.auto else "move"].setChecked(True)
        self.gizmo.auto_angle = [0.0, 0.0, 0.0]
        self._sync_timer()
        self.update()

    def set_molecule(self, mol: Molecule):
        if self.mol is not None and self._on_mol in self.mol.listeners:
            self.mol.listeners.remove(self._on_mol)
        self.set_meshes([])                              # autre molécule : les anciens lobes n'ont plus de sens
        self.mol = mol
        mol.listeners.append(self._on_mol)
        self.selected.clear()
        self.measure_ids = []
        self.fit_view()

    def _fill_charge_menu(self):
        self.charge_menu.clear()
        names = list(self.mol.charges.keys()) if self.mol else []
        a = self.charge_menu.addAction("Masquer les charges")
        a.triggered.connect(lambda: self.set_show_charge(None))
        if not names:
            self.charge_menu.addAction("(lance d'abord un calcul quantique)").setEnabled(False)
        for n in names:
            act = self.charge_menu.addAction(_tr("Afficher : %s") % n)
            act.setCheckable(True)
            act.setChecked(self.show_charge == n)
            act.triggered.connect(lambda _=False, nn=n: self.set_show_charge(nn))

    def set_show_charge(self, name):
        self.show_charge = name
        self.update()

    def _locked(self) -> bool:
        if self.mol.locked:
            self.say("Structure verrouillée : déverrouille-la (bouton rouge) pour la modifier.")
            return True
        return False

    def _sync_lock(self):
        lk = self.mol.locked
        self.lock_btn.blockSignals(True)
        self.lock_btn.setChecked(lk)
        self.lock_btn.setText("✕ Verrouillée" if lk else "Verrouiller")
        self.lock_btn.blockSignals(False)

    def set_show_stereo(self, on: bool):
        self.show_stereo = on
        self._stereo = rb.stereo_labels(self.mol) if (on and rb.HAS_RDKIT) else ({}, {}, set())
        self.update()

    def _on_mol(self, kind):
        if kind == "lock":
            self._sync_lock()
            self.update()
            return
        if self.show_stereo and self.mol is not None:
            self._stereo = rb.stereo_labels(self.mol)
        n = len(self.mol.atoms)
        if self._anim and len(self._anim[0]) != n:
            self.stop_frames()
        if self.meshes and n != getattr(self, "_mesh_natoms", n):
            # Les lobes appartiennent à la molécule qui les a produits. En changer — effacer le cyclopentane puis
            # poser CAT, par exemple — laissait les surfaces flotter seules dans le vide.
            self.set_meshes([])
        self.selected = {i for i in self.selected if i < n}
        self.measure_ids = [i for i in self.measure_ids if i < n]
        self.measure_ids2 = [i for i in getattr(self, 'measure_ids2', []) if i < n]
        if kind == "topo":
            self.ensure_in_view()
        self.update()

    def say(self, text: str, ms: int = 6000):
        # Le message est rangé dans une variable, puis PEINT à chaque repeinture : il n'est le
        # texte d'aucun widget et échappe donc à l'enrobage. C'est ici, au seul endroit par où ils
        # passent tous, que les messages d'état se traduisent — « Structure verrouillée » compris.
        text = _tr(text)
        self.status = text
        self.update()
        QTimer.singleShot(ms, self._clear_status)

    def _clear_status(self):
        self.status = ""
        self.update()

    def fit_view(self):
        self.cam.center = self.mol.center()
        self.cam.fit(self.mol.radius(), self.width() or 600, self.height() or 600)
        self.cam.reset()
        self.update()

    def refocus(self):
        """Recentre et recadre SANS toucher à l'orientation."""
        self.cam.center = self.mol.center()
        self.cam.fit(self.mol.radius(), self.width() or 600, self.height() or 600)
        self.update()

    def ensure_in_view(self):
        """Focus automatique : si la molécule sort du cadre (ou devient minuscule), on recadre."""
        if not self.mol.atoms:
            return
        w, h = self.width() or 600, self.height() or 600
        S, _, _ = self.cam.project(self.mol.coords(), w / 2, h / 2)
        lo, hi = S.min(axis=0), S.max(axis=0)
        outside = lo[0] < 40 or lo[1] < 60 or hi[0] > w - 40 or hi[1] > h - 40
        tiny = (hi[0] - lo[0]) < 0.2 * w and (hi[1] - lo[1]) < 0.2 * h
        if outside or tiny:
            self.refocus()

    # ------------------------------------------------------------ animation (vibrations, scan) et lobes
    def play_frames(self, frames, fps: float = 24.0, loop: bool = True):
        """Joue une suite de géométries (liste de tableaux (n,3)) sans modifier la molécule."""
        self._anim = [np.asarray(f, float) for f in frames]
        self._anim_i = 0
        self._anim_loop = loop
        self.meshes_hidden = True
        self._anim_timer.start(int(1000 / fps))
        self.update()

    def _gpu_image(self, prep, w, h):
        """Rend les surfaces avec la carte graphique. Renvoie None si elle n'a pas pu : on reprend alors le
        chemin logiciel, inchangé."""
        from lilian.ui import gl_lobes, raster
        if not self._gpu_checked:
            self._gpu_checked = True
            why = gl_lobes.selftest()
            if why:
                import sys as _sys
                print(_tr("Lilian : surfaces rendues par le processeur (%s)") % why[:140], file=_sys.stderr)
                return None
        # LA GÉOMÉTRIE RESTE DANS LE REPÈRE DE LA MOLÉCULE, et c'est la carte qui la transforme.
        #
        # Elle arrivait jusqu'ici déjà projetée à l'écran par le processeur : à chaque image, les
        # 59 000 triangles étaient retransformés en numpy, leurs normales tournées, un tableau neuf
        # assemblé — puis, parce que ce tableau était neuf, les trois tampons de la carte étaient
        # réalloués et renvoyés en entier. La carte ne faisait que la rastérisation, c'est-à-dire la
        # seule partie qui ne coûtait rien. D'où 88 ms par image pour un travail qu'une carte graphique
        # expédie en moins d'une milliseconde.
        #
        # Les tableaux passés sont désormais CEUX DE LA SURFACE, inchangés d'une image à l'autre : ils
        # ne partent qu'une fois. Une rotation ne coûte plus qu'une matrice.
        source = self.meshes
        fastm = getattr(self, "meshes_fast", None)
        if self._interacting and fastm is not None and len(fastm):
            source = fastm
        meshes = []
        for ms in source:
            tris = ms.get("tris")
            if tris is None or len(tris) == 0:
                continue
            meshes.append({"tris": tris, "normals": ms.get("normals"), "color": ms["color"],
                           "alpha": int(round(int(ms.get("alpha", 245)) * self.mesh_opacity / 100.0))})
        if not meshes:
            return None
        # Les coins des boules, pour que la plage de profondeur les contienne : c'est la surface de la
        # sphère, et non son centre, qui doit tenir dans la boîte.
        boites = None
        try:
            m0 = self.mol
            if m0 is not None and m0.atoms:
                p0 = np.asarray(m0.coords(), float)
                r0 = np.array([[self._ball_r(a.el, a)] for a in m0.atoms], float)
                boites = np.vstack([p0 - r0, p0 + r0])
        except Exception:
            boites = None
        mvp, z0, z1 = self._gpu_matrix(meshes, w, h, extra=boites)
        # PENDANT UNE ROTATION, ON REND PLUS PETIT. La relecture de l'image oblige la carte à terminer
        # tout son travail puis à redescendre l'image vers le processeur : son coût suit le nombre de
        # pixels, pas le nombre de triangles. Aux trois quarts, c'est 44 % de pixels en moins pour une
        # image qu'on ne regarde pas fixement — c'est déjà pour cela qu'un maillage allégé est utilisé
        # au même moment. À l'arrêt, pleine résolution.
        # SURÉCHANTILLONNAGE À L'ARRÊT. Ce qu'on voit encore « en triangles » sur le CONTOUR d'un lobe
        # n'est pas un défaut d'éclairage — les normales viennent du gradient et sont continues, c'est
        # mesuré — mais la silhouette elle-même : une surface faite de triangles a un contour en ligne
        # brisée, et le lissage de bord de la carte ne travaille que sur quatre échantillons par pixel.
        # On dessine donc l'image fixe une fois et demie plus grande dans chaque direction, puis on la
        # réduit : chaque pixel final est la moyenne de plus de deux pixels, et le contour devient net.
        # Pendant qu'on tourne, l'inverse : plus petit, car un contour parfait ne se voit pas sur une
        # image qui bouge, alors qu'une saccade se voit.
        ech = 0.75 if self._interacting else 1.5
        rw, rh = max(2, int(w * ech)), max(2, int(h * ech))
        occ = self._atom_occluders(w, h, z0, z1)
        if occ is not None and len(occ) and ech != 1.0:
            # Le rayon des occulteurs est en PIXELS : il suit la résolution à laquelle on rend.
            occ = np.asarray(occ, np.float32).copy()
            occ[:, 3] *= ech
        img = gl_lobes.render(meshes, mvp, self.cam.matrix(), rw, rh,
                              raster.LIGHT, raster.AMBIENT, raster.DIFFUSE, occluders=occ)
        if img is not None and (rw, rh) != (int(w), int(h)):
            from PySide6.QtCore import Qt as _Qt
            img = img.scaled(int(w), int(h), _Qt.IgnoreAspectRatio, _Qt.SmoothTransformation)
        if img is None and not self._gpu_warned:
            # Une seule trace, sur la sortie de diagnostic : l'utilisateur n'a pas à être interrompu pour
            # un repli qui ne change rien à ce qu'il voit. L'état exact est lisible dans le menu de la vue.
            self._gpu_warned = True
            import sys as _sys
            print(_tr("Lilian : surfaces rendues par le processeur (%s)") % gl_lobes.LAST_ERROR[:120],
                  file=_sys.stderr)
        return img

    def _gpu_matrix(self, meshes, w, h, extra=None):
        """Matrice qui mène du repère de la molécule aux coordonnées de projection, et l'étendue en z.

        Elle refait exactement ce que calculait `Camera.project`, perspective comprise, mais une fois
        pour toutes au lieu d'une fois par sommet. La profondeur est tirée des COINS de la boîte
        englobante : il n'est pas utile de parcourir tous les sommets pour connaître une étendue, et
        c'est ce parcours qu'on cherche à supprimer.
        """
        cam = self.cam
        M = np.asarray(cam.matrix(), float)
        c = np.asarray(cam.center, float)
        lo = np.minimum.reduce([np.asarray(m["tris"], np.float32).reshape(-1, 3).min(axis=0)
                                for m in meshes])
        hi = np.maximum.reduce([np.asarray(m["tris"], np.float32).reshape(-1, 3).max(axis=0)
                                for m in meshes])
        # LES ATOMES COMPTENT DANS LA PLAGE DE PROFONDEUR. Elle était tirée des seuls lobes : un atome
        # placé plus près de l'œil que le lobe le plus proche tombait DEVANT le plan avant et se
        # faisait découper — son occulteur n'écrivait donc aucune profondeur, et le lobe derrière lui
        # se dessinait par-dessus. L'atome paraissait transparent, et d'autant plus sûrement qu'il
        # était loin devant. On élargit la boîte pour les contenir, rayon compris.
        if extra is not None and len(extra):
            e = np.asarray(extra, float)
            lo = np.minimum(lo, e.min(axis=0))
            hi = np.maximum(hi, e.max(axis=0))
        coins = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1])
                          for z in (lo[2], hi[2])], float)
        pz = ((coins - c) @ M.T)[:, 2]
        z0, z1 = float(pz.min()), float(pz.max())
        if z1 - z0 < 1e-6:
            z1 = z0 + 1.0
        cx, cy = w / 2.0 + float(cam.pan[0]), h / 2.0 + float(cam.pan[1])
        zoom = float(cam.zoom)
        P = float(getattr(cam, "persp", 0.0) or 0.0)
        # Repère caméra : p = (X − centre) · Mᵀ, écrit comme une matrice 4×4.
        A = np.eye(4)
        A[:3, :3] = M
        A[:3, 3] = -M @ c
        # Puis l'écran. Sans perspective, w vaut 1 et tout est affine. Avec, w = 1 − p_z/P reproduit
        # exactement le facteur k = P/(P − p_z) de la caméra, et le z de projection est choisi pour que
        # z0 et z1 retombent sur −1 et +1 une fois divisés par w — l'ordre est ce qui importe ici.
        B = np.zeros((4, 4))
        # ndc_x = 2·sx/w − 1 et ndc_y = 1 − 2·sy/h. Comme l'écran descend alors que la caméra monte,
        # le signe se trouve DÉJÀ dans sy = cy − zoom·p_y : le coefficient de p_y est donc positif ici,
        # et seule la constante porte le renversement.
        kx, ky = 2.0 / w, 2.0 / h
        B[0, 0] = kx * zoom
        B[0, 3] = kx * cx - 1.0
        B[1, 1] = ky * zoom
        B[1, 3] = 1.0 - ky * cy
        if P > 0:
            B[0, 2] = -B[0, 3] / P
            B[1, 2] = -B[1, 3] / P
            B[3, 2] = -1.0 / P
            B[3, 3] = 1.0
            w0, w1 = 1.0 - z0 / P, 1.0 - z1 / P
            a = (-w1 - w0) / (z1 - z0)
            b = w0 - a * z0
            B[2, 2] = a
            B[2, 3] = b
        else:
            B[2, 2] = -2.0 / (z1 - z0)
            B[2, 3] = (z1 + z0) / (z1 - z0)
            B[3, 3] = 1.0
        return B @ A, z0, z1

    def _occulteurs_ecran(self, w, h, echelle):
        """Les boules des atomes, EN COORDONNÉES D'ÉCRAN, pour le rastériseur du processeur.

        Le chemin de la carte graphique reçoit les centres dans le repère de la molécule et leur
        applique lui-même la matrice ; celui du processeur travaille sur des sommets déjà projetés,
        et veut donc des occulteurs déjà projetés eux aussi — à la même échelle que les surfaces,
        qui sont agrandies ou réduites selon le budget de pixels.

        Rend (N, 5) : x, y, rayon en pixels, profondeur du centre, rayon dans le repère de la
        molécule — ce dernier sert à reconstruire la demi-sphère avant.
        """
        try:
            m = self.mol
            if m is None or not m.atoms:
                return None
            xyz = np.asarray(m.coords(), float)
            S, Z, K = self.cam.project(xyz, w / 2.0, h / 2.0)
            rmod = np.array([self._ball_r(a.el, a) for a in m.atoms], float)
            rpx = rmod * float(self.cam.zoom) * K
            garde = np.array([self._vis(i) for i in range(len(m.atoms))], bool) \
                & np.isfinite(Z) & (rmod > 1e-6)
            if not garde.any():
                return None
            out = np.zeros((int(garde.sum()), 5), np.float64)
            out[:, 0] = S[garde, 0] * echelle
            out[:, 1] = S[garde, 1] * echelle
            out[:, 2] = np.maximum(rpx[garde] * echelle, 1.0)
            out[:, 3] = Z[garde]
            out[:, 4] = rmod[garde]
            return out
        except Exception:
            # Une occultation manquante donne une image moins juste ; une exception ici donnerait
            # une vue vide. On préfère l'image.
            return None

    def _atom_occluders(self, w, h, z0, z1):
        """Atomes vus comme de simples disques, pour la PROFONDEUR seulement : (x, y, z, rayon).

        La surface calculée par la carte graphique est posée par-dessus la molécule déjà peinte, sans
        profondeur commune : un atome situé DEVANT un lobe se retrouvait donc recouvert par lui. Le
        chemin logiciel n'a pas ce défaut, puisqu'il partage un seul tampon de profondeur.

        ET UNE SPHÈRE, PAS UN DISQUE. On avait d'abord écrit un disque plat, à la profondeur du centre
        de l'atome, en pensant que l'écart ne se verrait que sur la silhouette. C'était faux : tout
        lobe passant dans la moitié AVANT de la boule est plus proche que ce disque, franchit donc le
        test et se dessine par-dessus. L'atome paraissait transparent, l'orbitale semblant le
        traverser alors qu'elle passait dans son épaisseur — plusieurs dixièmes d'ångström pour un
        carbone. On renvoie donc aussi le rayon en ångströms, avec quoi le nuanceur reconstruit la
        profondeur de la surface.
        """
        try:
            m = self.mol
            if not m.atoms:
                return None
            xyz = m.coords()
            S, Z, K = self.cam.project(np.asarray(xyz, float), w / 2.0, h / 2.0)
            # Le rayon à l'écran est celui qu'emploie le dessin des boules, converti en pixels par le
            # même facteur que la caméra — le facteur de perspective `K` compris, sinon l'occulteur ne
            # collerait plus à la boule dès qu'on s'approche.
            rad = np.array([self._ball_r(a.el, a) for a in m.atoms], float) * float(self.cam.zoom) * K
            keep = np.array([self._vis(i) for i in range(len(m.atoms))], bool) & np.isfinite(Z)
            if not keep.any():
                return None
            out = np.zeros((int(keep.sum()), 5), np.float32)
            # Le CENTRE est donné dans le repère de la molécule, comme la surface : la carte applique
            # la même matrice aux deux, donc leurs profondeurs sont comparables. Seul le rayon reste en
            # pixels, puisque c'est en pixels qu'un disque est dilaté à l'écran.
            out[:, :3] = np.asarray(xyz, np.float32)[keep]
            out[:, 3] = np.maximum(rad[keep], 1.0)
            # Cinquième colonne : le MÊME rayon, non converti. Le nuanceur en a besoin dans le repère
            # de la molécule pour placer la surface de la sphère ; le rayon en pixels, lui, ne sert
            # qu'à dilater le carré qui porte le disque.
            out[:, 4] = np.array([self._ball_r(a.el, a) for a in m.atoms], np.float32)[keep]
            return out
        except Exception:
            # Un occulteur manquant ne doit jamais empêcher l'orbitale de s'afficher : au pire on
            # retrouve le comportement précédent.
            return None

    def _bond_list(self, m, xyz):
        """Liaisons à dessiner. Par défaut, celles de la molécule, inchangées.

        En mode `dynamic_bonds` (animation d'un scan), on relit les distances de l'image courante : une liaison
        trop étirée disparaît, une paire devenue assez proche apparaît. Sans cela, le chemin de réaction montre
        un bâton qui s'allonge indéfiniment entre deux atomes qui ne sont plus liés, puis aucun bâton là où la
        nouvelle liaison se forme.
        """
        if not self.dynamic_bonds or self._anim is None or len(xyz) != len(m.atoms):
            return m.bonds
        from lilian.chem.molecule import Bond
        from lilian.chem import elements as E
        els = [a.el for a in m.atoms]
        cut = np.array([E.cov(e) for e in els], dtype=float)
        ref = self._anim_ref if (self._anim_ref is not None
                                 and len(self._anim_ref) == len(xyz)) else None
        # QUELLES LIAISONS EXISTENT — inchangé : une liaison du fichier survit tant qu'elle
        # n'est pas trop étirée, et une paire assez proche en crée une nouvelle.
        paires = []
        deja_aromatiques = []
        have = set()
        for b in m.bonds:
            d = float(np.linalg.norm(xyz[b.a] - xyz[b.b]))
            if d <= (cut[b.a] + cut[b.b]) * 1.35:
                if b.order == self.AROMATIQUE:
                    deja_aromatiques.append(len(paires))
                paires.append((b.a, b.b))
                have.add((min(b.a, b.b), max(b.a, b.b)))
        n = len(els)
        for i in range(n):
            for j in range(i + 1, n):
                if (i, j) in have:
                    continue
                d = float(np.linalg.norm(xyz[i] - xyz[j]))
                if d <= (cut[i] + cut[j]) * 1.15:
                    paires.append((i, j))
        # QUEL ORDRE ELLES ONT — entièrement délégué, et sur la molécule ENTIÈRE.
        #
        # La version précédente décidait liaison par liaison, sur le seul rapport de sa longueur
        # à la somme des rayons covalents. Deux choses lui échappaient par construction, et
        # toutes deux ont été rapportées depuis l'usage : le dioxyde de carbone, dont les C=O à
        # 1,16 Å tombaient sous le seuil « triple » calibré sur C–C, et le benzène, dont les six
        # liaisons à 1,39 Å devenaient six doubles et donnaient cinq liaisons par carbone.
        # Aucune règle locale ne peut trancher ces deux cas : le premier demande une longueur de
        # référence propre au couple C–O, le second demande de regarder le CYCLE. D'où un appel
        # unique qui voit toute la molécule.
        from lilian.chem.ordre_liaison import ordres_des_liaisons
        try:
            ordres = ordres_des_liaisons(els, xyz, paires, deja_aromatiques)
        except Exception:
            # Le dessin passe avant l'analyse : une molécule exotique qui mettrait le lecteur
            # d'ordre en défaut doit rester visible, quitte à montrer des traits simples.
            ordres = [1] * len(paires)
        return [Bond(i, j, o) for (i, j), o in zip(paires, ordres)]

    #: Rapports de longueur qui séparent les ordres de liaison.
    #
    # Pour les couples qu'on rencontre dans une réaction organique, le rapport entre la longueur
    # d'une liaison et la somme des rayons covalents est remarquablement constant : C–C 1,54 Å,
    # C=C 1,34 Å (0,87), C≡C 1,20 Å (0,78) ; C–N 1,47, C=N 1,28 (0,87), C≡N 1,16 (0,79) ; C–O
    # 1,43, C=O 1,23 (0,86). On coupe aux milieux de ces paliers.
    # Les seuils sont posés sur le couple C–C, que l'utilisateur a nommé : 1,25 Å et 1,43 Å.
    # En deçà de 1,25 c'est un alcyne, entre les deux un alcène, au-delà un alcane. La somme des
    # rayons covalents de deux carbones vaut 1,52 Å, d'où les rapports ci-dessous ; exprimés en
    # rapport et non en ångströms, ils valent aussi pour C–N et C–O, dont les paliers tombent au
    # même endroit relatif (C–N 1,47 / C=N 1,28 / C≡N 1,16 ; C–O 1,43 / C=O 1,23).
    RAPPORT_TRIPLE = 1.25 / 1.52          # 0,822
    RAPPORT_DOUBLE = 1.43 / 1.52          # 0,941
    #: Ordre conventionnel d'une liaison aromatique dans ce code.
    AROMATIQUE = 4

    @classmethod
    def _ordre_par_longueur(cls, d, somme_rayons):
        """Ordre déduit de la seule longueur."""
        r = d / somme_rayons if somme_rayons > 0 else 1.0
        if r <= cls.RAPPORT_TRIPLE:
            return 3
        return 2 if r <= cls.RAPPORT_DOUBLE else 1

    def _ordre_vu(self, b, d, cut, ref, xyz):
        """L'ordre à dessiner pour une liaison existante : celui que dit sa LONGUEUR.

        CE QUI A ÉTÉ RETIRÉ, ET POURQUOI
        --------------------------------
        Cette méthode gardait l'ordre connu d'une liaison tant que sa longueur n'avait pas bougé
        d'au moins 0,08 Å depuis l'image de départ. L'intention était d'éviter qu'un
        benzène ne s'alterne en simples et doubles au premier frémissement de sa géométrie.

        Le prix de cette prudence était une contradiction affichée : une liaison mesurée à 1,45 Å
        restait dessinée DOUBLE parce qu'elle l'était au départ et n'avait pas assez bougé, tandis
        qu'une autre à 1,34 Å restait SIMPLE pour la même raison. L'utilisateur lisait donc une
        longueur sur l'écran et un ordre qui la démentait — et c'est l'ordre qu'il croyait.
        Un verrou qui protège d'un faux positif en produisant un faux négatif affiché ne protège
        de rien : il déplace l'erreur là où elle est moins visible, ce qui est pire.

        L'ordre suit maintenant la longueur, sans exception pour les liaisons immobiles. Le
        benzène, lui, reste protégé — non par un verrou sur le mouvement, mais par ce qu'il est :
        une liaison déclarée AROMATIQUE garde son ordre aromatique, ce qui est la vérité chimique
        et non une précaution d'affichage.
        """
        # PAS DE GARDE « SANS RÉFÉRENCE, ON GARDE L'ORDRE DÉCLARÉ ».
        #
        # Il y en avait une, héritée de la version qui comparait à l'image de départ, et je l'ai
        # laissée en réécrivant le reste. Elle annulait le correctif dans le cas le PLUS COURANT :
        # quand on joue simplement un scan sans avoir « adopté » une image, `_anim_ref` n'est
        # jamais posé, donc `ref` vaut None, donc la fonction rendait l'ordre du fichier sans
        # même regarder la distance. L'utilisateur voyait toujours sa liaison de 1,34 Å dessinée
        # simple, et mon test passait parce qu'il fournissait une référence.
        #
        # La règle ne dépend plus d'aucune référence : la longueur suffit, c'est tout l'objet du
        # changement. Le paramètre `ref` est gardé dans la signature parce que `_bond_list` le
        # passe, mais il n'est plus consulté.
        if b.order == self.AROMATIQUE:
            # UN CYCLE AROMATIQUE NE S'ALTERNE PAS PARCE QU'UNE RÉACTION SE PASSE À CÔTÉ. Ses
            # liaisons valent toutes 1,39 Å, ce que la seule longueur lit comme « double ».
            return b.order
        return self._ordre_par_longueur(d, cut[b.a] + cut[b.b])

    def liaisons_de_l_image(self, coords):
        """Les liaisons telles que l'ANIMATION les montre pour cette image.

        Exister séparément a un but précis : « appliquer cette image » changeait les coordonnées
        de la molécule et laissait sa TABLE DE LIAISONS intacte. On obtenait donc un produit dont
        la géométrie est celle de l'arrivée et les liaisons celles du départ — une double liaison
        toujours inscrite entre deux carbones désormais à 1,54 Å, plus la liaison nouvellement
        formée que la reperception ajoute : un carbone à cinq liaisons, que rien dans la chimie ne
        justifie. Ce que l'écran montrait était juste ; c'est l'application qui ne le reprenait pas.
        """
        import numpy as _np
        xyz = _np.asarray(coords, float)
        m = self.mol
        if m is None or len(xyz) != len(m.atoms):
            return None if m is None else list(m.bonds)
        avant_anim, avant_dyn = self._anim, self.dynamic_bonds
        try:
            self._anim = [xyz]
            self.dynamic_bonds = True
            return self._bond_list(m, xyz)
        finally:
            self._anim, self.dynamic_bonds = avant_anim, avant_dyn

    def show_frame(self, coords):
        self._anim = [np.asarray(coords, float)]
        self._anim_i = 0
        self._anim_timer.stop()
        self.update()

    def poser_reference(self, coords) -> None:
        """Fixe l'image à laquelle comparer les longueurs de liaison.

        Sans elle, « cette liaison a-t-elle changé ? » n'a pas de sens : on ne peut que lire la
        longueur du moment, et il faut alors décider de l'ordre de TOUTES les liaisons à chaque
        image — y compris celles qui n'ont rien fait.
        """
        self._anim_ref = None if coords is None else np.asarray(coords, float)

    def adopter_image_affichee(self) -> bool:
        """Écrit dans la molécule les coordonnées de l'image affichée, puis quitte le défilement.

        Rend True si quelque chose a été adopté. Sans image affichée, ou si le nombre d'atomes ne
        correspond pas — une image venue d'une autre structure —, rien n'est touché : mieux vaut
        laisser la molécule intacte que lui coller des coordonnées qui ne sont pas les siennes.
        """
        images = getattr(self, "_anim", None)
        if not images or self.mol is None or not self.mol.atoms:
            return False
        try:
            i = int(getattr(self, "_anim_i", 0) or 0)
            coords = np.asarray(images[min(i, len(images) - 1)], float).reshape(-1, 3)
        except Exception:
            return False
        if len(coords) != len(self.mol.atoms):
            self.stop_frames()
            return False
        if self._locked():
            return False
        self.mol.push_undo()
        for a, (x, y, z) in zip(self.mol.atoms, coords):
            a.x, a.y, a.z = float(x), float(y), float(z)
        self.stop_frames()
        self.mol.changed("geom")
        return True

    def stop_frames(self):
        self._anim_timer.stop()
        self._anim = None
        self.meshes_hidden = False
        self.update()

    def _anim_tick(self):
        if not self._anim:
            return
        self._anim_i += 1
        if self._anim_i >= len(self._anim):
            if getattr(self, "_anim_loop", True):
                self._anim_i = 0
            else:
                self._anim_timer.stop()
                self._anim_i = len(self._anim) - 1
        self.update()

    def set_overlays(self, overlays, hide_main: bool = True, points=None):
        self.overlays = overlays or []
        self.hide_main = bool(overlays) and hide_main
        self.overlay_points = points or []
        self.update()

    def fit_overlays(self):
        pts = [o["xyz"] for o in self.overlays if len(o["xyz"])]
        if not pts:
            return
        P = np.vstack(pts)
        # on cadre sur le dernier élément (ligand) s'il existe : c'est lui qui nous intéresse
        focus = self.overlays[-1]["xyz"] if len(self.overlays[-1]["xyz"]) else P
        self.cam.center = focus.mean(axis=0)
        r = float(np.linalg.norm(focus - focus.mean(axis=0), axis=1).max()) + 6.0
        self.cam.fit(r, self.width() or 600, self.height() or 600)
        self.update()

    def _draw_overlays(self, p, w, h):
        for ov in self.overlays:
            P = ov["xyz"]
            if len(P) == 0:
                continue
            S, Z, K = self.cam.project(np.asarray(P, float), w / 2, h / 2)
            col = QColor(*ov["color"])
            p.setPen(QPen(col, ov.get("width", 2.0), Qt.SolidLine, Qt.RoundCap))
            for i, j in ov["bonds"]:
                p.drawLine(QPointF(*S[i]), QPointF(*S[j]))
            if ov.get("width", 2.0) >= 2.5:                      # ligands : petites boules aux atomes
                p.setBrush(col)
                for k in range(len(S)):
                    p.drawEllipse(QPointF(*S[k]), 2.6, 2.6)
        for (x, y, z, rgb) in self.overlay_points:
            S, Z, K = self.cam.project(np.array([[x, y, z]]), w / 2, h / 2)
            p.setPen(QPen(QColor(255, 255, 255), 1.5))
            p.setBrush(QColor(*rgb))
            p.drawEllipse(QPointF(*S[0]), 7, 7)

    def set_meshes(self, meshes, fast=None):
        """Pose les surfaces. `fast` est la même surface sur une grille plus lâche, affichée en rotation."""
        self.meshes = meshes or []
        self.meshes_fast = list(fast or [])
        # Nombre d'atomes au moment du calcul des surfaces : sert à les retirer si la molécule change.
        self._mesh_natoms = len(self.mol.atoms) if self.mol is not None else 0
        self._lobe_cache = None
        # Le bouton « Lobes » a été retiré de la barre : les surfaces s'affichent dès qu'elles arrivent, et
        # c'est le panneau qui les a calculées qui sait les masquer.
        self.surfaces_shown = True
        if self.meshes:
            self.refresh_render_badge()
        self.update()

    def _coords_now(self):
        if self._anim:
            c = self._anim[min(self._anim_i, len(self._anim) - 1)]
            if len(c) == len(self.mol.atoms):
                return c
        return self.mol.coords()

    def _export_surfaces(self):
        """Écrit les surfaces affichées (orbitales, lobes de Fukui, carte ESP) dans un fichier .glb.

        Même format que l'export du docking, donc lisible par PowerPoint, Blender et les visionneuses 3D de
        Windows. Les couleurs sont converties en espace linéaire, sans quoi elles ressortent délavées.
        """
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        if not self.meshes:
            QMessageBox.information(self, "Surfaces 3D",
                                    "Aucune surface affichée : lance d'abord un calcul d'orbitales, de "
                                    "Fukui ou de carte ESP.")
            return
        path, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer les surfaces"), "surfaces.glb",
                                              "glTF binaire (*.glb)")
        if not path:
            return
        from lilian.export3d import Scene
        sc = Scene(vivid=False)
        n = 0
        for ms in self.meshes:
            tris = np.asarray(ms.get("tris"), float)
            if not len(tris):
                continue
            sc.triangles(tris, tuple(ms.get("color", (160, 160, 200))),
                         alpha=int(ms.get("alpha", 255)))
            n += len(tris)
        try:
            sc.write(path)
        except Exception as e:
            QMessageBox.warning(self, "Surfaces 3D", _tr("Écriture impossible : %s" )% tr_erreur(e))
            return
        QMessageBox.information(self, "Surfaces 3D",
                                _tr("%d triangles écrits dans :\n%s") % (n, path))

    def _element_chosen(self, text: str):
        """Dernière entrée de la liste : ouvrir le tableau périodique au lieu de choisir un élément."""
        if text == "Tableau périodique…":
            self._open_table()
            return
        if text:
            self.element = text

    def set_style(self, key: str):
        """Change le style de rendu depuis le menu Outils."""
        self.style = key
        for k, a in getattr(self, "_style_actions", {}).items():
            a.setChecked(k == key)
        self._lobe_cache = None
        self.update()
        if getattr(self, "on_style", None):
            self.on_style(key)

    def _sync_palette_menu(self):
        """Remet les coches en accord avec la palette réellement active, à chaque ouverture du menu."""
        for name, act in getattr(self, "_pal_actions", {}).items():
            act.setChecked(name == E.palette_name)

    def _reset_colors(self):
        """Enlève toutes les couleurs imposées aux atomes et revient à la palette par défaut."""
        if self.mol is not None:
            self.mol.push_undo()
            n = sum(1 for a in self.mol.atoms if getattr(a, "col3", None) is not None)
            for a in self.mol.atoms:
                a.col3 = None
            self.mol.changed("geom")
        else:
            n = 0
        E.set_palette("Classique (CPK/Jmol)")
        self._sync_palette_menu()
        if self.on_palette:
            self.on_palette(E.palette_name)
        self.update()
        self.say(_tr("Couleurs d'origine rétablies")
                 + (_tr(" (%d atome(s) remis)") % n if n else ""))

    def _set_palette(self, name: str):
        E.set_palette(name)
        self.update()
        if self.on_palette:
            self.on_palette(name)

    def _edit_colors(self):
        """« Couleurs des atomes » : peindre la sélection, ou tous les atomes d'un même élément."""
        from lilian.ui.colors_dialog import ColorsDialog
        dlg = ColorsDialog(self, self.mol, sorted(self.selected))
        if dlg.exec():
            self.update()

    def set_points(self, pts, scale: float = 1.0, labels: bool = False):
        """Points marqués dans la scène. Surcouche purement additive.

        Chaque point est (x, y, z en Å, (r, g, b)) et peut porter un cinquième champ : son étiquette, qui
        s'écrit à côté quand `labels` est vrai. `scale` multiplie le rayon. Une liste vide ne dessine rien,
        donc le moteur se comporte exactement comme avant quand personne ne s'en sert.
        """
        self.marks = list(pts or [])
        self.mark_scale = float(scale)
        self.mark_labels = bool(labels)
        self.update()

    def set_esp_scale(self, scale):
        """Échelle graduée de la carte ESP : {"vmin", "vmax", "palette", "title"}, ou None pour l'enlever."""
        self.esp_scale = scale or None
        self.update()

    def set_esp_labels(self, labels):
        """Valeurs posées sur la surface : [{"xyz", "value", "color"}], ou rien pour les enlever."""
        self.esp_labels = list(labels or [])
        self.update()

    def _draw_points(self, p, S, Z, zoom):
        """Petites sphères aux points marqués, projetées par la MÊME caméra que le reste de la scène.

        Les points sont dessinés après les atomes et les surfaces, donc toujours visibles : ce sont des
        repères d'analyse, pas des objets de la molécule, et les chercher derrière une sphère n'aurait
        aucun intérêt.
        """
        marks = getattr(self, "marks", None)
        if not marks:
            return
        pts = np.array([[float(m[0]), float(m[1]), float(m[2])] for m in marks], float)
        SS, ZZ, KK = self.cam.project(pts, self.width() / 2.0, self.height() / 2.0)
        order = np.argsort(ZZ)                      # du plus loin au plus près
        for idx in order:
            col = marks[int(idx)][3]
            sx, sy = float(SS[idx, 0]), float(SS[idx, 1])
            r = max(2.0, 0.16 * zoom * float(KK[idx]) * getattr(self, "mark_scale", 1.0))
            c = QColor(int(col[0]), int(col[1]), int(col[2]))
            g = QRadialGradient(QPointF(sx - r * 0.3, sy - r * 0.3), r * 1.6)
            g.setColorAt(0.0, c.lighter(150))
            g.setColorAt(1.0, c.darker(140))
            p.setBrush(g)
            p.setPen(QPen(c.darker(190), 1.0))
            p.drawEllipse(QPointF(sx, sy), r, r)
            mk = marks[int(idx)]
            if getattr(self, "mark_labels", False) and len(mk) > 4 and mk[4]:
                p.setPen(QColor(245, 245, 245) if self.bg.lightness() <= 128 else QColor(20, 20, 20))
                p.setFont(QFont(self.font().family(), 8, QFont.Bold))
                p.drawText(QPointF(sx + r + 3, sy - r - 2), str(mk[4]))

    def points_behind(self, pts) -> List[bool]:
        """Lesquels de ces points sont sur la face CACHÉE de la molécule, vus d'ici.

        ATTENTION au sens de la profondeur : la caméra la renvoie CROISSANTE vers l'observateur — c'est la
        convention dont dépend déjà le tri des triangles (`argsort`, du plus loin au plus près). Un point
        est donc derrière quand sa profondeur est PLUS PETITE que celle du centre de la molécule. Pris à
        l'envers, le test marquait comme cachée l'étiquette qu'on avait sous les yeux et traitait comme
        visible celle qui était de l'autre côté : exactement le contresens qu'il devait éviter.
        """
        q = np.asarray(pts, float).reshape(-1, 3)
        if not len(q):
            return []
        mid = np.asarray(self.mol.center(), float) if self.mol is not None else q.mean(axis=0)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        _s, z, _k = self.cam.project(q, cx, cy)
        _s0, z0, _k0 = self.cam.project(mid.reshape(1, 3), cx, cy)
        return [bool(float(zz) < float(z0[0])) for zz in z]

    def _draw_esp_labels(self, p):
        """Valeur du potentiel écrite AUX EXTREMA, sur la surface, avec un repère et un filet de rappel.

        Le texte est posé un peu à côté du point et relié par un trait : collé dessus, il se confond avec
        la couleur de la surface, qui est précisément la plus saturée à cet endroit. Il est écrit en noir
        sur une pastille blanche, lisible sur fond clair comme sur fond sombre et à l'impression.
        """
        labels = getattr(self, "esp_labels", None)
        if not labels or not getattr(self, "surfaces_shown", True):
            return
        pts = np.array([lb["xyz"] for lb in labels], float)
        S, Z, _K = self.cam.project(pts, self.width() / 2.0, self.height() / 2.0)
        # Un extremum peut se trouver DERRIÈRE la surface, cachée par elle. Dessiné comme les autres, il
        # ferait croire que la valeur appartient à la face qu'on regarde — un contresens sur une carte dont
        # tout l'intérêt est de dire où est le creux. On compare donc sa profondeur à celle du centre de la
        # molécule : au-delà, l'étiquette est estompée et son filet passe en pointillé. Elle reste visible,
        # parce que la faire disparaître laisserait croire qu'il n'y a qu'un seul extremum.
        behind = self.points_behind(pts)
        f = QFont(self.font().family(), 9, QFont.Bold)
        p.setFont(f)
        fm = p.fontMetrics()
        # ---- on place D'ABORD les deux étiquettes, on règle les collisions, et seulement après on dessine.
        #
        # Le maximum part vers le haut et le minimum vers le bas, mais cela ne suffit pas : quand les deux
        # extrema se projettent presque au même endroit — ce qui arrive dès qu'on tourne la molécule de
        # profil — les deux pastilles se recouvrent et aucune des deux valeurs n'est lisible. On les écarte
        # donc jusqu'à ce qu'elles ne se touchent plus, en allongeant le filet qui les relie à leur point.
        boxes = []
        for i, lb in enumerate(labels):
            txt = "%+.1f" % lb["value"]
            tw = fm.horizontalAdvance(txt) + 12
            dy = -26.0 if lb["value"] >= 0 else 26.0
            boxes.append([float(S[i, 0]) + 20.0, float(S[i, 1]) + dy, tw, txt, dy])
        for _ in range(40):
            hit = False
            for a in range(len(boxes)):
                for b in range(a + 1, len(boxes)):
                    xa, ya, wa, _ta, _da = boxes[a]
                    xb, yb, wb, _tb, _db = boxes[b]
                    if abs(xa - xb) < (wa + wb) / 2.0 + 4 and abs(ya - yb) < 22:
                        hit = True
                        up, dn = (a, b) if ya <= yb else (b, a)
                        boxes[up][1] -= 6.0
                        boxes[dn][1] += 6.0
            if not hit:
                break
        for i, lb in enumerate(labels):
            sx, sy = float(S[i, 0]), float(S[i, 1])
            back = behind[i]
            tx, ty, tw, txt, _dy = boxes[i]
            box = QRectF(tx - tw / 2.0, ty - 9, tw, 18)
            col = QColor(int(lb["color"][0]), int(lb["color"][1]), int(lb["color"][2]))
            p.setPen(QPen(col.darker(130), 1.2, Qt.DotLine if back else Qt.SolidLine))
            p.drawLine(QPointF(sx, sy), QPointF(tx - tw / 2.0 + 3, ty))
            p.setBrush(QColor(255, 255, 255, 150 if back else 235))
            p.setPen(QPen(col.darker(130), 1.0, Qt.DotLine) if back else Qt.NoPen)
            p.drawRoundedRect(box, 4, 4)
            p.setPen(QColor(110, 114, 122) if back else QColor(25, 28, 34))
            p.drawText(box, Qt.AlignCenter, txt)
            # le repère sur la surface elle-même
            p.setBrush(QColor(255, 255, 255, 140 if back else 255))
            p.setPen(QPen(col.darker(140), 1.4))
            p.drawEllipse(QPointF(sx, sy), 3.2, 3.2)

    def _draw_esp_scale(self, p, w, h):
        """Barre de couleur graduée, en bas à droite : quelle couleur vaut quel potentiel.

        Une carte colorée sans échelle ne se lit pas : on voit que c'est rouge quelque part, sans savoir
        si cela vaut −10 ou −80 kcal/mol.
        """
        sc = getattr(self, "esp_scale", None)
        if not sc:
            return
        from lilian.qm import surfaces
        vmin, vmax = sc.get("vmin", 0.0), sc.get("vmax", 0.0)
        ticks = surfaces.scale_ticks(vmin, vmax, 5)
        p.setFont(QFont(self.font().family(), 8))
        fm = p.fontMetrics()
        lw = max(fm.horizontalAdvance(lab) for _t, lab in ticks)
        bw, bh = 20, min(260, int(h * 0.48))
        unit = sc.get("unit") or "kcal/mol"
        # Panneau opaque derrière l'échelle : les graduations étaient écrites à même la scène et devenaient
        # illisibles dès qu'une protéine claire passait dessous. Une barre de couleur qu'on ne peut pas
        # lire ne sert à rien.
        pad = 8
        pw = bw + 7 + lw + 2 * pad
        ph = bh + 2 * pad + 16
        x0 = w - pw - 12
        y0 = (h - ph) // 2
        dark = self.bg.lightness() <= 128
        p.setBrush(QColor(28, 30, 36, 205) if dark else QColor(255, 255, 255, 215))
        p.setPen(QPen(QColor(90, 94, 104, 150) if dark else QColor(185, 190, 200, 190), 1))
        p.drawRoundedRect(QRectF(x0, y0, pw, ph), 5, 5)
        ink = QColor(236, 238, 242) if dark else QColor(32, 35, 42)
        p.setPen(ink)
        p.drawText(QRectF(x0, y0 + 3, pw, 13), Qt.AlignCenter, unit)
        bx, by = x0 + pad, y0 + pad + 16
        for k in range(bh):
            tt = 1.0 - k / max(1, bh - 1)
            c = surfaces.colormap(sc.get("palette", surfaces.DEFAULT_PALETTE), tt)
            p.setPen(QColor(*c))
            p.drawLine(bx, by + k, bx + bw, by + k)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(120, 124, 132), 1))
        p.drawRect(bx, by, bw, bh)
        p.setPen(ink)
        for tt, lab in ticks:
            yy = by + int((1.0 - tt) * (bh - 1))
            p.drawLine(bx + bw, yy, bx + bw + 4, yy)
            p.drawText(QRectF(bx + bw + 7, yy - 7, lw + 2, 14), Qt.AlignLeft | Qt.AlignVCenter, lab)

    def _toggle_surfaces(self, on: bool):
        """Masque les surfaces sans jeter le calcul : on les retrouve d'un clic."""
        self.surfaces_shown = bool(on)
        self._lobe_cache = None
        self.update()

    def refresh_render_badge(self):
        """Ne fait plus rien : l'indication GPU / CPU a quitté la barre d'outils.

        La méthode est gardée parce que plusieurs endroits l'appellent après une initialisation
        graphique ; la supprimer obligerait à les retoucher tous pour aucun gain.
        """
        return

    def _render_timing(self) -> str:
        """Mesure, ici et maintenant, le temps d'une image de surface — en mouvement et à l'arrêt.

        Sans ce relevé, « ça rame » est invérifiable à distance : on ne sait ni combien de triangles sont
        peints, ni si la carte graphique sert vraiment, ni où passent les millisecondes. Avec, le rapport
        se lit en une ligne et se copie.
        """
        import time as _t
        from PySide6.QtGui import QImage, QPainter
        if not self.meshes:
            return "\n" + _tr("Temps de rendu : aucune surface affichée pour l'instant — affiche "
                               "une orbitale, puis rouvre ce diagnostic.")
        def _ntri(seq):
            # `m.get("tris") or ()` déclenche l'évaluation booléenne d'un tableau numpy, qui lève une
            # exception dès qu'il a plus d'un élément : le test doit être explicite.
            n = 0
            for m in seq or []:
                tr = m.get("tris")
                if tr is not None:
                    n += len(tr)
            return n
        n_fine = _ntri(self.meshes)
        n_fast = _ntri(getattr(self, "meshes_fast", None))
        w, h = max(200, self.width()), max(200, self.height())
        out = ["", _tr("Temps de rendu mesuré à l'instant (fenêtre %d x %d) :") % (w, h),
               _tr("  triangles : %d (surface affichée) / %d (version allégée des rotations)")
               % (n_fine, n_fast)]
        keep_cache, keep_inter = self._lobe_cache, self._interacting
        for label, interacting in ((_tr("en rotation"), True), (_tr("à l'arrêt  "), False)):
            ts = []
            for k in range(3):
                self._lobe_cache = None
                self._interacting = interacting
                img = QImage(w, h, QImage.Format_ARGB32)
                p2 = QPainter(img)
                t0 = _t.perf_counter()
                self._draw_meshes(p2, w, h)
                ts.append(_t.perf_counter() - t0)
                p2.end()
            ms = sorted(ts)[len(ts) // 2] * 1000.0
            out.append(_tr("  %s : %6.1f ms par image  (%.0f images/s)") % (label, ms, 1000.0 / max(ms, 0.01)))
        self._lobe_cache, self._interacting = keep_cache, keep_inter
        out.append(_tr("  (l'image à l'arrêt n'est calculée qu'une fois : elle est ensuite gardée en mémoire)"))
        return "\n".join(out)

    def _gpu_report(self):
        """Diagnostic du rendu, dans une fenêtre dont le texte se SÉLECTIONNE et se copie.

        La version précédente utilisait une boîte de message : le texte y était illisible et impossible à
        copier, ce qui est exactement ce qu'il faut pouvoir faire d'un message d'erreur.
        """
        from PySide6.QtGui import QFont, QGuiApplication
        from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QPlainTextEdit, QPushButton, QVBoxLayout)
        from lilian.ui import gl_lobes
        dlg = QDialog(self)
        dlg.setWindowTitle(_tr("Rendu des surfaces"))
        dlg.resize(760, 420)
        v = QVBoxLayout(dlg)
        txt = QPlainTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Consolas", 9))
        txt.setPlainText(gl_lobes.report() + "\n" + self._render_timing()
                         + _tr("\n\nLes orbitales, les fonctions de Fukui, les cartes ESP et les densités sont"
                           " concernées.\nLe rendu par le processeur donne exactement la même image, mais"
                           " beaucoup plus lentement."))
        v.addWidget(txt, 1)
        b_copy = QPushButton("Copier tout le texte")
        b_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(txt.toPlainText()))
        v.addWidget(b_copy)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Close).setText("Fermer")
        bb.rejected.connect(dlg.reject)
        bb.accepted.connect(dlg.accept)
        v.addWidget(bb)
        dlg.exec()

    def _set_gpu(self, on: bool):
        self.use_gpu = bool(on)
        self._lobe_cache = None
        self.update()

    def _snap(self, save: bool):
        from lilian.ui import snapshot
        hide = [getattr(self, "bar", None)]
        if save:
            snapshot.save(self, self, "vue_3d.png", 600, hide)
        else:
            snapshot.copy(self, 600, hide)

    def _set_auto_h(self, on: bool):
        m = self.mol
        if m is not None:
            m.auto_h = bool(on)
        self.status(_tr("Complétion automatique des H : %s." )% ("activée" if on else "désactivée")) \
            if hasattr(self, "status") else None

    def add_hydrogens(self):
        if self._locked():
            return
        pre = pre_state(self.mol)
        self.mol.push_undo()
        edit.add_all_h(self.mol)
        finish_edit(self.mol, pre, layout2d=False, relax3d=self.shaping)

    def remove_hydrogens(self):
        if self._locked():
            return
        self.mol.push_undo()
        edit.remove_all_h(self.mol)
        self.mol.changed("topo")

    def full_relax(self):
        """Relaxation MMFF94 EN PLACE : rapide, et elle dit ce qu'elle a fait.

        Le bouton appelait `rb.optimize`, qui ne relaxe pas la géométrie : il REFAIT la molécule.
        Seize conformères sont replongés depuis le dessin 2D, le plus bas est retenu, puis superposé
        sur la position d'arrivée. Trois conséquences, dont aucune n'est ce qu'on attend d'un bouton
        « opt » :

        * la conformation posée à la main est perdue, puisqu'elle est remplacée par une autre ;
        * la liste des atomes est RÉORDONNÉE (les lourds d'abord, les H ensuite), donc toute
          sélection, mesure ou contrainte repérée par numéro d'atome désigne ensuite autre chose ;
        * quand le dessin 2D est absent — une molécule bâtie directement en 3D n'en a pas — le
          replongement part de coordonnées plates, et le résultat n'a plus de rapport avec ce qui
          était à l'écran.

        `rb.relax` fait ce que le nom promet : elle minimise la géométrie actuelle avec MMFF94 (UFF
        en second choix), sans rien réordonner ni rien replonger. Mesuré ici : une chaîne de six
        carbones passe de 1,785 ± 0,733 Å à 1,525 ± 0,004 Å en 14 ms, et vingt carbones en 61 ms —
        dix fois plus vite que l'ancien chemin, pour la même géométrie finale.

        Le compte rendu n'est pas décoratif : sans lui, un échec de paramétrage retombe en silence
        sur les ressorts numpy, qui ne corrigent presque rien, et le bouton paraît ne rien faire.
        """
        import time
        if not self.mol.atoms or self._locked():
            return
        # On optimise ce qui est à l'écran, pas ce qui était là avant le scan.
        self.adopter_image_affichee()
        avant = np.array([[a.x, a.y, a.z] for a in self.mol.atoms], float)
        self.mol.push_undo()
        t0 = time.time()
        methode = rb.relax(self.mol)
        duree = time.time() - t0
        # « geom » et non « topo » : ni les atomes ni les liaisons ne changent, seules les positions.
        self.mol.changed("geom")
        apres = np.array([[a.x, a.y, a.z] for a in self.mol.atoms], float)
        if apres.shape == avant.shape:
            bouge = float(np.sqrt(((apres - avant) ** 2).sum(axis=1).mean()))
        else:
            bouge = float("nan")
        if methode == "ressorts":
            self.say(_tr("Relax : MMFF94 et UFF n'ont pas tous les paramètres de cette "
                         "structure — repli sur les ressorts, qui ne corrigent que grossièrement "
                         "(%.2f Å de déplacement moyen, %.2f s).") % (bouge, duree))
        elif bouge == bouge and bouge < 1e-3:
            self.say(_tr("Relax %s : la géométrie est déjà au minimum, rien n'a bougé "
                         "(%.2f s).") % (methode, duree))
        else:
            self.say(_tr("Relax %s : %.2f Å de déplacement moyen en %.2f s.")
                     % (methode, bouge, duree))

    # ------------------------------------------------------------ rotation automatique
    def _sync_timer(self):
        if self.gizmo.moving():
            if not self.timer.isActive():
                self.timer.start(33)
        else:
            self.timer.stop()

    def _tick(self):
        for i in range(3):
            sp = self.gizmo.speed_deg_s(i)
            if sp:
                self.cam.rotate_screen(i, sp * 0.033)
        self.update()

    # ------------------------------------------------------------ rendu
    def _vis(self, i) -> bool:
        return self.show_h or self.mol.atoms[i].el != "H"

    def _ball_r(self, el: str, atome=None) -> float:
        """Rayon (Å) de la sphère de l'atome selon le style.

        `atome` est facultatif : s'il porte un rayon imposé (`r3`), c'est lui qui vaut, quel que soit le
        style. Sert aux objets qui ne sont pas des atomes mais qu'on représente comme tels — un point
        critique, qui doit rester discret, ou une pastille de résidu, qu'on veut au contraire bien
        visible. Sans cet attribut, le comportement est exactement celui d'avant.
        """
        r = getattr(atome, "r3", None) if atome is not None else None
        if r:
            return float(r)
        if self.style == "spheres":
            return E.vdw(el) * 0.8
        if self.style == "sticks":
            return 0.11
        if self.style == "wire":
            return 0.0
        return 0.22 + 0.2 * E.cov(el)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), self.bg)
        w, h = self.width(), self.height()
        m = self.mol
        light = self.bg.lightness() > 128
        fg = QColor(20, 20, 20) if light else QColor(220, 220, 220)
        if self.overlays or self.overlay_points:
            self._draw_overlays(p, w, h)
        if m.atoms and not self.hide_main:
            self._draw_molecule(p, m, w, h)
        elif not m.atoms and not self.overlays:
            p.setPen(fg)
            p.drawText(self.rect(), Qt.AlignCenter, _tr("Molécule vide — outil Dessiner (crayon), puis clique ici"))
        p.setPen(fg)
        p.setFont(QFont(self.font().family(), 9))
        if self.tool == "draw":                         # pastille : l'élément actuellement choisi
            col = qc(E.color(self.element))
            p.setPen(QPen(QColor(255, 255, 255), 2))
            p.setBrush(col)
            p.drawEllipse(QPointF(30, 76), 17, 17)
            p.setPen(QColor(20, 20, 20) if sum(E.color(self.element)) > 380 else QColor(255, 255, 255))
            p.setFont(QFont(self.font().family(), 13, QFont.Bold))
            p.drawText(QRectF(13, 59, 34, 34), Qt.AlignCenter, self.element)
        if self.show_stereo:
            self._draw_stereo(p, w, h)
        # Une f-string n'est PAS une chaîne constante : le traducteur ne la voit pas et le
        # contrôle non plus. « 6 atomes » restait donc en français sous une vue anglaise.
        info = (_tr("%s  ·  %d atomes") % (m.formula(), len(m.atoms))) if m.atoms else ""
        if self.shaping:
            info += "  ·  shaping actif"
        p.drawText(10, h - 10, info)
        top = self._measure_text()
        if self.status:
            top = self.status
        if top:
            p.setFont(QFont(self.font().family(), 10, QFont.Bold))
            p.drawText(QRectF(0, 52, w, 24), Qt.AlignHCenter | Qt.AlignVCenter, top)
        if self._drag == "draw" and self._cursor is not None and self._press_xy is not None:
            p.setPen(QPen(QColor(255, 220, 80), 2, Qt.DashLine))
            p.drawLine(QPointF(*self._press_xy), QPointF(*self._cursor))
        if self._drag == "band" and self._band:
            x0, y0, x1, y1 = self._band
            p.setBrush(QColor(90, 140, 240, 40))
            p.setPen(QPen(QColor(90, 140, 240), 1, Qt.DashLine))
            p.drawRect(QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)))
        self._draw_gizmo(p, w, h)

    def _measure_text(self) -> str:
        """Ce que la règle affiche — LES DEUX SÉRIES, et pas seulement la bleue.

        Le choix des atomes d'un scan à deux couples se fait avec cette même règle, et laisse la
        série ROUGE active. Tout ce qu'on mesurait ensuite partait donc dans une série dont le
        texte n'était jamais écrit : on cliquait deux atomes, les repères s'allumaient à l'écran,
        et aucune distance n'apparaissait. On concluait, raisonnablement, que la règle ne marchait
        pas — alors qu'elle mesurait, en silence.
        """
        bleu = self._texte_d_une_serie(self.measure_ids)
        rouge = self._texte_d_une_serie(getattr(self, "measure_ids2", []))
        if bleu and rouge:
            return bleu + "   ·   " + rouge
        return bleu or rouge

    def _texte_d_une_serie(self, ids) -> str:
        ids = list(ids or [])
        if self.tool != "measure" or len(ids) < 2 or max(ids) >= len(self.mol.atoms):
            return ""
        # On mesure sur les coordonnées RÉELLEMENT AFFICHÉES, pas sur celles enregistrées dans la molécule.
        # Pendant une animation (scan, mode de vibration) ou pendant qu'on déplace un atome, les deux
        # diffèrent : la règle restait figée sur l'ancienne valeur alors que la molécule bougeait sous les
        # yeux. Elle suit maintenant l'image en cours, image par image.
        try:
            xyz = self._coords_now()
            P = [np.asarray(xyz[i], float) for i in ids] if len(xyz) == len(self.mol.atoms) \
                else [self.mol.atoms[i].pos3() for i in ids]
        except Exception:
            P = [self.mol.atoms[i].pos3() for i in ids]
        lab = " – ".join(f"{self.mol.atoms[i].el}{i + 1}" for i in ids)
        if len(ids) == 2:
            return f"{lab} : {geom.distance(*P):.3f} Å"
        if len(ids) == 3:
            return _tr("%s : %.1f°") % (lab, geom.angle(*P))
        return _tr("%s : %.1f° (dièdre)") % (lab, geom.dihedral(*P))

    def _draw_stereo(self, p, w, h):
        m = self.mol
        if len(self._scr) != len(m.atoms):
            return
        at, bd = (list(self._stereo) + [set()])[:2]   # le 3e élément (centres non définis) est pour la 2D
        p.setFont(QFont(self.font().family(), 10, QFont.Bold))
        p.setPen(QColor(90, 220, 140) if self.bg.lightness() < 128 else QColor(20, 110, 60))
        for i, c in at.items():
            if i < len(self._scr) and self._vis(i):
                p.drawText(QPointF(self._scr[i][0] + 10, self._scr[i][1] - 10), f"({c})")
        for (a, b), c in bd.items():
            if a < len(self._scr) and b < len(self._scr):
                x, y = (self._scr[a] + self._scr[b]) / 2
                p.drawText(QPointF(x + 6, y - 8), f"({c})")

    def _draw_molecule(self, p, m, w, h):
        xyz = self._coords_now()
        S, Z, K = self.cam.project(xyz, w / 2, h / 2)
        self._scr, self._z, self._k = S, Z, K
        zoom = self.cam.zoom
        stick = {"ballstick": 0.11, "sticks": 0.2, "spheres": 0.0, "wire": 0.03}[self.style]
        items = []
        if self.style != "spheres":
            seg = []                                  # (i, début 3D, milieu 3D, ordre)
            for b in self._bond_list(m, xyz):
                if not (self._vis(b.a) and self._vis(b.b)):
                    continue
                A, B = xyz[b.a], xyz[b.b]
                d = B - A
                L = float(np.linalg.norm(d))
                if L < 1e-6:
                    continue
                u = d / L
                mid = (A + B) / 2
                # chaque extrémité part de la SURFACE de sa sphère : plus de bâton qui traverse l'atome
                sa = A + u * min(self._ball_r(m.atoms[b.a].el, m.atoms[b.a]) * 0.92, L * 0.45)
                sb = B - u * min(self._ball_r(m.atoms[b.b].el, m.atoms[b.b]) * 0.92, L * 0.45)
                red = b.a in m.flag_atoms and b.b in m.flag_atoms           # PAINS : liaison en rouge
                # On compare les COULEURS, pas les éléments : deux carbones peuvent désormais être peints
                # différemment (coloration d'une sélection), et la liaison doit alors être coupée en deux.
                if (self._acol(b.a, m.atoms[b.a].el) == self._acol(b.b, m.atoms[b.b].el)) or red:
                    seg.append((b.a, sa, sb, b.order, True, red))
                else:
                    seg.append((b.a, sa, mid, b.order, True, False))
                    seg.append((b.b, sb, mid, b.order, False, False))
            if seg:
                SS, ZS, KS = self.cam.project(np.array([s_[1] for s_ in seg] + [s_[2] for s_ in seg]), w / 2, h / 2)
                n = len(seg)
                for k, (i, _st, _md, order, first, red) in enumerate(seg):
                    items.append((float(ZS[k] + ZS[n + k]) / 2 + (1e-4 if first else 0.0), "bond",
                                  (SS[k], SS[n + k], i, order, stick * zoom * float(KS[k] + KS[n + k]) / 2, red)))
        for i, a in enumerate(m.atoms):
            if not self._vis(i):
                continue
            r = self._ball_r(a.el, a) * zoom * float(K[i])
            items.append((float(Z[i]), "atom", (i, S[i], r, a.el)))
        items.sort(key=lambda t: t[0])
        # halo de sélection : dessiné DERRIÈRE tout, pour que l'atome reste bien visible dedans
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 210, 40, 130))
        for i in self.selected:
            if i < len(S) and self._vis(i):
                r = max(self._ball_r(m.atoms[i].el, m.atoms[i]) * zoom * float(K[i]), 6) + 8
                p.drawEllipse(QPointF(*S[i]), r, r)
        for _, kind, d in items:
            if kind == "bond":
                self._draw_bond(p, *d)
            else:
                self._draw_atom(p, *d)
        # sélection / mesure / notes
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 215, 0), 2))
        for i in self.selected:
            if i < len(S) and self._vis(i):
                r = max(self._ball_r(m.atoms[i].el, m.atoms[i]) * zoom * float(K[i]), 6) + 4
                p.drawEllipse(QPointF(*S[i]), r, r)
        if self.tool == "measure" and (self.measure_ids or getattr(self, "measure_ids2", None)):
            # DEUX séries de mesure : la première en bleu, la seconde en rouge. Un scan à deux coordonnées
            # demande de désigner quatre atomes, et sans distinction de couleur on ne sait plus lesquels
            # forment le premier couple — ni, à la relecture, quelle courbe correspond à quoi.
            for ids, ring, line in ((self.measure_ids, QColor(0, 176, 255), QColor(80, 200, 255)),
                                    (getattr(self, "measure_ids2", []), QColor(240, 70, 60),
                                     QColor(255, 130, 120))):
                if not ids:
                    continue
                p.setPen(QPen(ring, 2.4))
                for i in ids:                            # atomes mesurés cerclés, comme sur mobile
                    if i < len(S) and self._vis(i):
                        r = max(self._ball_r(m.atoms[i].el, m.atoms[i]) * zoom * float(K[i]), 6) + 5
                        p.drawEllipse(QPointF(*S[i]), r, r)
                p.setPen(QPen(line, 2))
                pts = [QPointF(*S[i]) for i in ids if i < len(S)]
                for a, c in zip(pts[:-1], pts[1:]):
                    p.drawLine(a, c)
                for pt in pts:
                    p.drawEllipse(pt, 9, 9)
        self._draw_meshes(p, w, h)
        self._draw_points(p, S, Z, zoom)
        self._draw_esp_labels(p)
        self._draw_esp_scale(p, w, h)
        light = self.bg.lightness() > 128
        if self.show_charge and m.charges.get(self.show_charge) and len(m.charges[self.show_charge]) == len(m.atoms):
            qv = m.charges[self.show_charge]
            p.setFont(QFont(self.font().family(), 9, QFont.Bold))
            for i, a in enumerate(m.atoms):
                if self._vis(i):
                    r = self._ball_r(a.el, a) * zoom * float(K[i])
                    p.setPen(QColor(90, 150, 255) if qv[i] > 0 else QColor(255, 110, 110))
                    p.drawText(QPointF(S[i][0] + r * 0.6, S[i][1] + r + 11), f"{qv[i]:+.2f}")
        default_note = QColor(10, 10, 10) if light else QColor(250, 250, 160)
        p.setFont(QFont(self.font().family(), 9, QFont.Bold))
        for i, a in enumerate(m.atoms):
            if a.note and self._vis(i):
                r = self._ball_r(a.el, a) * zoom * float(K[i])
                p.setPen(QColor(*a.note_color) if a.note_color else default_note)
                p.drawText(QPointF(S[i][0] + r + 3, S[i][1] - r - 2), a.note)

    def _draw_meshes(self, p, w, h):
        """Surfaces (lobes d'orbitales, densités, Fukui) : rendu identique à la version mobile de Lilian.

        Chaque sommet porte sa couleur, calculée à partir de la normale issue du gradient de la fonction d'onde, et
        la couleur est interpolée à l'intérieur de chaque triangle (ombrage de Gouraud). QPainter ne sait pas faire
        cela — il ne remplit un triangle que d'une couleur unie, d'où l'aspect « polygones » de la version
        précédente — donc les surfaces sont rastérisées dans une image avec un tampon de profondeur, puis
        superposées. Le reste du moteur 3D n'est pas concerné.
        """
        if not getattr(self, "surfaces_shown", True):
            return                       # bouton « Lobes » décoché : on masque sans jeter le calcul
        if not self.meshes or getattr(self, "meshes_hidden", False):
            return
        if self.mesh_opacity <= 0:
            return
        # Cache : le rendu logiciel d'une surface coûte cher, et la vue se repeint pour bien d'autres raisons
        # que le déplacement de la caméra (survol d'un atome, info-bulle, retour de la fenêtre au premier
        # plan). Tant que la caméra, la taille et les surfaces n'ont pas changé, on réaffiche l'image déjà
        # calculée au lieu de tout refaire.
        # LES POSITIONS DES ATOMES ENTRENT DANS LA CLÉ depuis qu'ils occultent les surfaces.
        #
        # Sans elles, l'image gardée en mémoire resterait valable alors que les boules qui la
        # découpent ont bougé : pendant un scan, l'orbitale serait découpée par la molécule de
        # l'image précédente. Une somme des coordonnées suffit à le détecter, et coûte bien moins
        # que le rendu qu'elle évite.
        try:
            empreinte = float(np.asarray(self.mol.coords(), float).sum()) if self.mol.atoms else 0.0
        except Exception:
            empreinte = 0.0
        key = (tuple(np.round(self.cam.matrix().ravel(), 6)), round(self.cam.zoom, 4),
               tuple(np.round(self.cam.pan, 4)), tuple(np.round(self.cam.center, 4)),
               w, h, id(self.meshes), len(self.meshes), self._interacting, self.mesh_opacity,
               id(getattr(self, "meshes_fast", None)), round(empreinte, 5), self.style)
        if self._lobe_cache is not None and self._lobe_cache[0] == key:
            p.drawImage(0, 0, self._lobe_cache[1])
            return
        R = self.cam.matrix()
        prep = []
        # ---- MAILLAGE ALLÉGÉ PENDANT LE MOUVEMENT.
        #
        # Le coût d'une image est dominé par le rastériseur, lui-même à peu près proportionnel au nombre
        # de triangles tant que les pixels sont plafonnés (mesuré sur l'orbitale frontière de CO₂ :
        # 23,7 ms de rastérisation sur 28,7 ms au total). Pendant une rotation, on affiche donc une
        # surface extraite d'une GRILLE PLUS LÂCHE, préparée en même temps que la vraie.
        #
        # Il ne s'agit surtout pas de garder un triangle sur quatre : le maillage d'une isosurface n'est
        # pas un nuage de facettes interchangeables, et en retirer périodiquement donne une passoire
        # d'éclats flottants, pas une surface simplifiée. Il faut une seconde extraction, moins fine.
        source = self.meshes
        fastm = getattr(self, "meshes_fast", None)
        if self._interacting and fastm is not None and len(fastm):
            source = fastm
        for ms in source:
            tris = ms.get("tris")
            if tris is None or len(tris) == 0:
                continue
            S, Z, _K = self.cam.project(np.asarray(tris, float).reshape(-1, 3), w / 2, h / 2)
            nor = ms.get("normals")
            if nor is not None and len(nor) == len(tris):
                Nc = np.asarray(nor, float).reshape(-1, 3) @ R.T
            else:                                     # anciennes surfaces sans normales : normale de facette
                fn = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]) @ R.T
                fn = fn / (np.linalg.norm(fn, axis=1)[:, None] + 1e-12)
                Nc = np.repeat(fn, 3, axis=0)
            Nc = Nc / (np.linalg.norm(Nc, axis=1)[:, None] + 1e-12)
            Nc = Nc * np.where(Nc[:, 2:3] < 0, -1.0, 1.0)      # on éclaire la face tournée vers l'observateur
            Sv = S.reshape(-1, 3, 2)
            e1 = Sv[:, 1] - Sv[:, 0]
            e2 = Sv[:, 2] - Sv[:, 0]
            front = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) <= 0     # orientation à l'écran
            if front.sum() < len(front) * 0.15:                          # surface ouverte : on garde tout
                front = None
            prep.append({"normals_cam": Nc.astype(np.float32),
                         "screen": Sv.astype(np.float32),
                         "depth": Z.reshape(-1, 3).astype(np.float32),
                         "front": front,
                         "color": ms["color"],
                         "alpha": int(round(int(ms.get("alpha", 245)) * self.mesh_opacity / 100.0))})
        if not prep:
            return
        # ---- chemin carte graphique -------------------------------------------------------------------
        # On ne lui donne PAS une matrice de caméra reconstruite : on lui passe les sommets DÉJÀ projetés
        # par la même caméra que le chemin logiciel, plus une projection orthographique triviale qui envoie
        # les pixels de la fenêtre dans le cube de rendu. La géométrie est donc rigoureusement la même des
        # deux côtés, et les normales sont déjà dans le repère de la caméra.
        if self.use_gpu:
            img = self._gpu_image(prep, w, h)
            if img is not None:
                self._lobe_cache = (key, img)
                p.drawImage(0, 0, img)
                return
        # Repli logiciel : c'est seulement ici que l'ombrage par sommet devient nécessaire.
        for m in prep:
            m["shade"] = raster.shade(m.pop("normals_cam").astype(float)).reshape(-1, 3)
        # Budget de pixels : une orbitale qui remplit une grande fenêtre demanderait des millions de pixels et la
        # rotation deviendrait pâteuse. Au-delà du budget on rastérise plus petit puis on agrandit : l'interpolation
        # bilinéaire de Qt conserve la continuité du dégradé (elle l'adoucit même), pour un coût divisé par le carré
        # du facteur.
        # On rastérise à DEUX FOIS la résolution d'affichage, puis on réduit : sans cela, les bords des triangles
        # et la silhouette de la surface tombent sur des pixels entiers et se voient comme des marches — c'est ce
        # qui donnait encore un aspect « polygones » malgré l'ombrage continu. La réduction bilinéaire de Qt fait
        # office de lissage. Le budget de pixels borne le coût : sur une grande fenêtre, le facteur descend.
        est = sum(float(np.clip(m["screen"][:, :, 0].max(axis=1) - m["screen"][:, :, 0].min(axis=1), 0, w).sum()
                        * np.clip(m["screen"][:, :, 1].max(axis=1) - m["screen"][:, :, 1].min(axis=1), 0, h).mean())
                  for m in prep if len(m["screen"]))
        # Budget de pixels. Pendant une rotation, un déplacement ou un zoom, on en accorde beaucoup moins :
        # mesuré sur une orbitale réelle en 1200 × 800, 189 ms par image à pleine résolution contre 44 ms
        # allégée, soit 5 images par seconde contre 23. Dès que la main s'arrête, l'image est refaite à pleine
        # résolution, identique à ce qu'elle a toujours été.
        # ---- BUDGET DE PIXELS, et un plancher pour l'image fixe.
        #
        # Pendant une rotation on accepte de rendre plus petit puis d'agrandir : l'œil ne suit pas le
        # détail d'une image qui bouge, et l'image suivante arrive aussitôt. Mais l'image À L'ARRÊT est
        # celle qu'on REGARDE, et c'est elle qui était parfois rendue SOUS la résolution de l'écran puis
        # agrandie : sur une grande fenêtre, le budget faisait tomber le facteur sous 1, et la surface
        # ressortait floue avec des contours en escalier — exactement le « c'est encore moche » qu'on
        # croyait venir du maillage. Le facteur ne descend donc jamais en dessous de 1 à l'arrêt : cette
        # image-là n'est calculée qu'une fois et reste en mémoire, son coût est payé une seule fois.
        budget = 170_000 if self._interacting else 2_600_000
        ss = 2.0
        if est * ss * ss > budget:
            ss = (budget / max(est, 1.0)) ** 0.5
        ss = max(0.4, ss) if self._interacting else max(1.0, ss)
        rw, rh = max(1, int(w * ss)), max(1, int(h * ss))
        if abs(ss - 1.0) > 1e-6:
            for m in prep:
                m["screen"] = m["screen"] * np.float32(ss)
        buf = raster.rasterize(prep, rw, rh, occulteurs=self._occulteurs_ecran(w, h, ss))
        if buf is None:
            return
        self._mesh_buf = np.ascontiguousarray(buf)         # référence gardée : QImage ne copie pas les octets
        img = QImage(self._mesh_buf.data, rw, rh, 4 * rw, QImage.Format_RGBA8888)
        # On garde l'image À LA TAILLE DE LA VUE, prête à être recollée telle quelle au prochain repaint.
        shown = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        shown.fill(0)
        q = QPainter(shown)
        if abs(ss - 1.0) > 1e-6:
            q.setRenderHint(QPainter.SmoothPixmapTransform, True)
            q.drawImage(QRectF(0, 0, w, h), img, QRectF(0, 0, rw, rh))
        else:
            q.drawImage(0, 0, img)
        q.end()
        self._lobe_cache = (key, shown)
        p.drawImage(0, 0, shown)

    def _acol(self, i, el):
        """Couleur de l'atome `i` : celle qu'on lui a imposée, sinon celle de son élément dans la palette."""
        if 0 <= i < len(self.mol.atoms):
            c = getattr(self.mol.atoms[i], "col3", None)
            if c:
                return qc(tuple(c))
        return qc(E.color(el))

    def _draw_bond(self, p, a, b, i, order, wpx, red=False):
        wpx = max(2.0, wpx)
        el = self.mol.atoms[i].el if 0 <= i < len(self.mol.atoms) else "C"
        base = QColor(225, 40, 40) if red else self._acol(i, el)
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        L = float(np.hypot(*d))
        if L < 0.6:
            return
        n = np.array([-d[1], d[0]]) / L
        offs = {1: [0.0], 2: [-0.8, 0.8], 3: [-1.5, 0.0, 1.5]}.get(order, [0.0])
        lw = wpx if order == 1 else wpx * 0.62
        p.setPen(Qt.NoPen)
        for o in offs:
            sh = n * o * wpx * 0.85
            a1, b1 = a + sh, b + sh
            g = QLinearGradient(QPointF(*((a1 + b1) / 2 - n * lw / 2)), QPointF(*((a1 + b1) / 2 + n * lw / 2)))
            g.setColorAt(0.0, base.darker(190))
            g.setColorAt(0.35, base.lighter(125))
            g.setColorAt(1.0, base.darker(200))
            p.setBrush(QBrush(g))
            p.drawPolygon(QPolygonF([QPointF(*(a1 + n * lw / 2)), QPointF(*(b1 + n * lw / 2)),
                                     QPointF(*(b1 - n * lw / 2)), QPointF(*(a1 - n * lw / 2))]))

    def _draw_atom(self, p, i, c, r, el):
        if r < 1.0:
            if el != "C" and self.style == "wire":
                p.setPen(Qt.NoPen)
                p.setBrush(self._acol(i, el))
                p.drawEllipse(QPointF(*c), 3, 3)
            return
        col = QColor(225, 40, 40) if i in self.mol.flag_atoms else self._acol(i, el)
        g = QRadialGradient(QPointF(c[0] - r * 0.35, c[1] - r * 0.35), r * 1.25)
        g.setColorAt(0.0, col.lighter(170))
        g.setColorAt(0.55, col)
        g.setColorAt(1.0, col.darker(210))
        p.setPen(QPen(QColor(0, 0, 0, 120), 1))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(*c), r, r)

    # ------------------------------------------------------------ sphère armillaire
    def _draw_gizmo(self, p, w, h):
        g = self.gizmo
        if not g.visible():
            return
        light = self.bg.lightness() > 128
        cx, cy = g.center(w, h)
        r = g.radius()
        # bouton Auto, juste au-dessus
        x, y, bw, bh = g.auto_button_rect(w, h)
        p.setPen(QPen(QColor(150, 150, 150), 1))
        p.setBrush(QColor(60, 110, 210) if g.auto else QColor(60, 60, 66, 210))
        p.drawRoundedRect(QRectF(x, y, bw, bh), 6, 6)
        p.setPen(QColor(255, 255, 255))
        p.setFont(QFont(self.font().family(), 8))
        p.drawText(QRectF(x, y, bw, bh), Qt.AlignCenter, "Auto")
        # globe translucide
        gr = QRadialGradient(QPointF(cx - r * 0.3, cy - r * 0.35), r * 1.15)
        gr.setColorAt(0.0, QColor(255, 255, 255, 60 if not light else 90))
        gr.setColorAt(1.0, QColor(120, 140, 190, 25))
        p.setPen(QPen(QColor(150, 160, 190, 90), 1))
        p.setBrush(QBrush(gr))
        p.drawEllipse(QPointF(cx, cy), r, r)
        rings = []
        for i in range(3):
            pts, dep = g.ring_screen(i, w, h)
            rings.append((pts, dep))
        # moitiés arrière (fines) puis moitiés avant (épaisses) ; l'anneau sélectionné ressort
        for front in (False, True):
            for i, (pts, dep) in enumerate(rings):
                col = GCOL[i]
                sel = (g.selected == i)
                pen = QPen(qc(col, 235 if front else 90), (3.2 if sel else 2.4) if front else 1.2)
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                n = len(pts)
                for k in range(n):
                    k2 = (k + 1) % n
                    if (dep[k] + dep[k2]) / 2 >= 0 if front else (dep[k] + dep[k2]) / 2 < 0:
                        p.drawLine(QPointF(*pts[k]), QPointF(*pts[k2]))
        # perles + lettres
        for i in range(3):
            col = GCOL[i]
            bx, by, bz = g.bead_pos(i, w, h, self.cam.angles[i])
            p.setBrush(qc(col))
            p.setPen(QPen(QColor(255, 255, 255), 1.5))
            p.drawEllipse(QPointF(bx, by), 5.5, 5.5)
            rx, ry, _ = g.rest_pos(i, w, h)
            # lettre au repos (haut de l'anneau), légèrement vers l'extérieur
            vx, vy = rx - cx, ry - cy
            nrm = math.hypot(vx, vy) or 1.0
            p.setPen(qc(col))
            p.setFont(QFont(self.font().family(), 9, QFont.Bold))
            p.drawText(QRectF(rx + vx / nrm * 8 - 8, ry + vy / nrm * 8 - 8, 16, 16), Qt.AlignCenter, GNAMES[i])
            if not g.auto and r >= 60:
                p.setPen(QColor(30, 30, 30) if light else QColor(225, 225, 225))
                p.setFont(QFont(self.font().family(), 7))
                p.drawText(QRectF(bx - 20, by + 6, 40, 12), Qt.AlignCenter, f"{self.cam.angles[i]:.0f}°")

    # ------------------------------------------------------------ sélection d'objets
    def _pick_atom(self, x, y):
        best, bd = None, 1e9
        for i in range(min(len(self.mol.atoms), len(self._scr))):
            if not self._vis(i):
                continue
            r = max(self._ball_r(self.mol.atoms[i].el) * self.cam.zoom * float(self._k[i]), 9)
            d = math.hypot(self._scr[i][0] - x, self._scr[i][1] - y)
            if d <= r:
                score = d - float(self._z[i]) * 2
                if score < bd:
                    best, bd = i, score
        return best

    def _pick_bond(self, x, y):
        best, bd = None, 7.0
        for b in self.mol.bonds:
            if b.a >= len(self._scr) or b.b >= len(self._scr) or not (self._vis(b.a) and self._vis(b.b)):
                continue
            a, c = self._scr[b.a], self._scr[b.b]
            d = c - a
            L2 = float(d @ d)
            t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, float(((np.array([x, y]) - a) @ d) / L2)))
            dist = float(np.hypot(*(a + t * d - np.array([x, y]))))
            if dist < bd:
                best, bd = b, dist
        return best

    # ------------------------------------------------------------ souris
    def _apply_gizmo(self, x, y):
        g, i = self.gizmo, self._gi
        w, h = self.width(), self.height()
        if g.auto:
            g.set_auto_from_mouse(i, x, y, w, h)
            self._sync_timer()
        else:
            self.cam.set_angle(i, g.angle_from_mouse(i, x, y, w, h))
        self.update()

    def _begin_interaction(self):
        """Passe en rendu allégé le temps de la manipulation, et arme le retour à la pleine qualité."""
        if self.meshes and not getattr(self, "meshes_hidden", False):
            self._interacting = True
            self._lod_timer.start()

    def _end_interaction(self):
        if self._interacting:
            self._interacting = False
            self.update()

    def _choisir_element(self, symbole: str) -> None:
        """Choisit l'élément du crayon depuis un raccourci clavier, et passe en dessin.

        On aligne la liste déroulante sur la frappe, sinon elle afficherait encore l'élément
        précédent alors que le crayon en pose un autre — l'écran dirait le contraire du geste.
        """
        i = self.el_combo.findText(symbole)
        if i < 0:
            return
        self.el_combo.setCurrentIndex(i)
        self.set_tool("draw")
        bouton = (getattr(self, "tool_buttons", {}) or {}).get("draw")
        if bouton is not None and bouton.isCheckable():
            bouton.setChecked(True)

    def mousePressEvent(self, e):
        x, y = e.position().x(), e.position().y()
        self.setFocus()
        # TOUCHER LA STRUCTURE, C'EST SORTIR DU DÉFILEMENT D'IMAGES.
        #
        # Après un scan, la vue n'affiche plus la molécule mais les images du chemin, rangées dans
        # `_anim` : la molécule, elle, garde la géométrie d'avant le calcul. Tout ce qui s'appuie
        # sur elle travaille alors sur une structure différente de celle qu'on a sous les yeux —
        # une optimisation déclarait « déjà au minimum, rien n'a bougé » parce qu'elle portait sur
        # l'ancienne géométrie, et la règle ne trouvait rien à mesurer là où on cliquait, puisque
        # les atomes étaient dessinés ailleurs. C'est le même défaut, vu de deux côtés.
        #
        # L'image affichée devient donc la molécule dès qu'on prend un outil qui la touche : si on
        # édite en regardant l'image 17, c'est l'image 17 qu'on veut éditer.
        if self.tool != "nav":
            self.adopter_image_affichee()
        w, h = self.width(), self.height()
        self._moved = False
        self._last = (x, y)
        if e.button() == Qt.LeftButton:
            if self.gizmo.hit_auto_button(x, y, w, h):
                self.set_gizmo_mode("move" if self.gizmo.auto else "auto")
                if self.on_gizmo_mode:
                    self.on_gizmo_mode("auto" if self.gizmo.auto else "move")
                return
            gi = self.gizmo.hit_ring(x, y, w, h)
            if gi is not None:
                self._drag, self._gi = "gizmo", gi
                self.gizmo.selected = gi
                self._apply_gizmo(x, y)
                return
        if e.button() == Qt.RightButton or (e.button() == Qt.LeftButton and (e.modifiers() & Qt.ControlModifier)):
            self._drag = "pan"
            return
        if e.button() == Qt.MiddleButton:
            self._drag = "rotate"
            return
        if e.button() != Qt.LeftButton:
            return
        ai = self._pick_atom(x, y)
        # UN CLIC DANS LE VIDE ABANDONNE LA SÉLECTION, quel que soit l'outil.
        #
        # L'outil « sélection » le faisait déjà, les autres non : on cliquait à côté pour « laisser
        # tomber », et les atomes restaient surlignés. Maj est l'exception convenue — c'est le
        # geste qui ajoute à une sélection, et il ne doit pas la défaire.
        if (ai is None and self.tool != "select" and self.selected
                and e.button() == Qt.LeftButton
                and not (e.modifiers() & (Qt.ShiftModifier | Qt.ControlModifier))):
            self.selected = set()
            self.update()
        t = self.tool
        if t in ("draw", "erase", "move") and (ai is not None or t != "move") and self._locked():
            return
        if t == "nav":
            self._drag = "rotate"
        elif t == "erase":
            pre = pre_state(self.mol)
            if ai is not None:
                self.mol.push_undo()
                edit.delete_atoms(self.mol, [ai])
                finish_edit(self.mol, pre, layout2d=True, relax3d=self.shaping)
            else:
                b = self._pick_bond(x, y)
                if b is not None:
                    self.mol.push_undo()
                    edit.delete_bond(self.mol, b)
                    finish_edit(self.mol, pre, layout2d=True, relax3d=self.shaping)
        elif t == "draw":
            if ai is None:
                bnd = self._pick_bond(x, y)
                if bnd is not None:                                   # clic sur une liaison : change l'ordre
                    pre = pre_state(self.mol)
                    self.mol.push_undo()
                    bnd.order = bnd.order % 3 + 1
                    edit.adjust_hydrogens(self.mol, [self.mol.atoms[bnd.a], self.mol.atoms[bnd.b]])
                    finish_edit(self.mol, pre, layout2d=False, relax3d=self.shaping)
                    return
            self._drag, self._press, self._press_xy, self._cursor = "draw", ai, (x, y), (x, y)
        elif t == "measure":
            # `measure_slot` dit laquelle des deux séries reçoit les clics : 0 = bleue, 1 = rouge.
            slot = int(getattr(self, "measure_slot", 0))
            ids = self.measure_ids if slot == 0 else self.measure_ids2
            if ai is None:
                ids.clear()
            else:
                if len(ids) >= 4:
                    ids.clear()
                if ai not in ids:
                    ids.append(ai)
            self.update()
        elif t == "select":
            if ai is not None:
                if e.modifiers() & Qt.ShiftModifier:
                    self.selected ^= {ai}
                else:
                    self.selected = {ai}
                self.update()
            else:
                if not (e.modifiers() & Qt.ShiftModifier):
                    self.selected = set()
                self._drag, self._band = "band", (x, y, x, y)
        elif t == "move":
            if ai is not None:
                if ai not in self.selected:
                    self.selected = {ai}
                self._drag, self._ai = "atom", ai
                self._depth = self.cam.depth_of(self.mol.atoms[ai].pos3())
                self._undo_pushed = False
                self._targets = sorted(self.selected)
                self._shaper = rb.Shaper(self.mol, fixed=self._targets) if self.shaping else None
            else:
                self._drag = "rotate"

    def mouseMoveEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self._drag is None:
            return
        dx, dy = x - self._last[0], y - self._last[1]
        self._last = (x, y)
        if abs(dx) + abs(dy) > 0:
            self._moved = True
            self._begin_interaction()          # rendu allégé tant que la souris bouge
        if self._drag == "gizmo":
            self._apply_gizmo(x, y)
        elif self._drag == "pan":
            self.cam.pan += np.array([dx, dy])
            self.update()
        elif self._drag == "rotate":
            self.cam.rotate_screen(1, dx * 0.5)
            self.cam.rotate_screen(0, dy * 0.5)
            self.update()
        elif self._drag == "draw":
            self._cursor = (x, y)
            self.update()
        elif self._drag == "band":
            x0, y0, _, _ = self._band
            self._band = (x0, y0, x, y)
            self.update()
        elif self._drag == "atom":
            m = self.mol
            if not self._undo_pushed:
                m.push_undo()
                self._undo_pushed = True
            newp = self.cam.unproject(x, y, self.width() / 2, self.height() / 2, self._depth)
            delta = newp - m.atoms[self._ai].pos3()
            for i in self._targets:
                t = m.atoms[i]
                t.x += float(delta[0]); t.y += float(delta[1]); t.z += float(delta[2])
            if self._shaper is not None and self._shaper.ok:
                for i in self._targets:
                    self._shaper.move(i, m.atoms[i].pos3())
                if not self._shaper.step(m, 30):
                    self._shaper = None
            m.changed("geom")

    def mouseReleaseEvent(self, e):
        x, y = e.position().x(), e.position().y()
        mode, self._drag = self._drag, None
        self._lod_timer.start()               # la main s'arrête : l'image repasse en pleine résolution
        if mode == "gizmo":
            self.gizmo.selected = None
            self.update()
        elif mode == "atom":
            self._shaper = None
        elif mode == "band":
            x0, y0, x1, y1 = self._band
            self._band = None
            lo_x, hi_x, lo_y, hi_y = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
            if hi_x - lo_x > 3 or hi_y - lo_y > 3:
                for i in range(min(len(self.mol.atoms), len(self._scr))):
                    sx, sy = self._scr[i]
                    if self._vis(i) and lo_x <= sx <= hi_x and lo_y <= sy <= hi_y:
                        self.selected.add(i)
            self.update()
        elif mode == "draw":
            self._finish_draw(x, y)
            self._press = None
            self._press_xy = None
            self.update()

    def _finish_draw(self, x, y):
        m = self.mol
        pre = pre_state(m)
        m.push_undo()
        el = self.element
        tgt = self._pick_atom(x, y)
        src = self._press
        if src is None:
            p3 = self.cam.unproject(self._press_xy[0], self._press_xy[1], self.width() / 2, self.height() / 2, 0.0)
            edit.add_free_atom(m, el, p3, float(p3[0]), float(p3[1]))
        elif tgt is None:
            edit.attach_atom(m, src, el)
        elif tgt == src:
            if m.atoms[src].el != el:
                edit.set_element(m, src, el)          # autre élément : on REMPLACE l'atome
            else:
                edit.attach_atom(m, src, el)          # même élément : on ajoute un substituant
        else:
            edit.bond_atoms(m, src, tgt)
        finish_edit(m, pre, layout2d=True, relax3d=self.shaping)

    def wheelEvent(self, e):
        from lilian.ui.zoom import delta_zoom
        f = 1.0015 ** delta_zoom(e)
        self.cam.zoom = max(4.0, min(600.0, self.cam.zoom * f))
        self._begin_interaction()
        self.update()

    def mouseDoubleClickEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self.gizmo.hit_ring(x, y, self.width(), self.height()) is not None:
            return
        if self.tool == "select":
            ai = self._pick_atom(x, y)
            if ai is None:                           # atome le plus proche dans un rayon raisonnable
                best, bd = None, 60.0
                for i in range(min(len(self.mol.atoms), len(self._scr))):
                    d = math.hypot(self._scr[i][0] - x, self._scr[i][1] - y)
                    if self._vis(i) and d < bd:
                        best, bd = i, d
                ai = best
            if ai is not None:
                self.selected = self.mol.component(ai)
                self.update()
        else:
            self.fit_view()

    #: Presse-papiers des structures, PARTAGÉ PAR TOUTES LES VUES 3D de l'application.
    #
    # Il est volontairement de classe et non d'instance : copier dans la fenêtre principale pour
    # coller dans un volet NEB est précisément l'usage qu'on en attend. Une molécule du presse-
    # papiers est une copie profonde, donc modifier l'original après la copie ne la change pas —
    # sans quoi coller deux fois donnerait deux fois la même structure, liée à la première.
    presse_papiers: Optional[Molecule] = None

    def copier_selection(self) -> int:
        """Met la sélection (ou toute la molécule, si rien n'est sélectionné) au presse-papiers.

        Rend le nombre d'atomes copiés, 0 s'il n'y avait rien à prendre.
        """
        import copy
        if self.mol is None or not self.mol.atoms:
            return 0
        indices = sorted(self.selected) if self.selected else list(range(len(self.mol.atoms)))
        if not indices:
            return 0
        morceau = Molecule()
        rang = {}
        for nouveau, i in enumerate(indices):
            a = self.mol.atoms[i]
            morceau.atoms.append(copy.deepcopy(a))
            rang[i] = nouveau
        # Les liaisons INTERNES au morceau suivent ; celles qui sortaient de la sélection n'ont
        # plus de second atome et seraient des liaisons vers le vide.
        for b in self.mol.bonds:
            if b.a in rang and b.b in rang:
                nb = copy.deepcopy(b)
                nb.a, nb.b = rang[b.a], rang[b.b]
                morceau.bonds.append(nb)
        View3D.presse_papiers = morceau
        self.say(_tr("%d atome(s) copié(s).") % len(morceau.atoms))
        return len(morceau.atoms)

    def coller(self) -> int:
        """Ajoute le contenu du presse-papiers à la molécule, décalé pour rester visible.

        Le morceau collé devient la nouvelle sélection : c'est lui qu'on vient d'ajouter et qu'on
        voudra sans doute déplacer tout de suite.
        """
        import copy
        morceau = View3D.presse_papiers
        if morceau is None or not morceau.atoms:
            self.say(_tr("Rien à coller."))
            return 0
        if self._locked():
            return 0
        if self.mol is None:
            return 0
        self.mol.push_undo()
        base = len(self.mol.atoms)
        # DÉCALAGE : collé exactement au même endroit, le morceau se superposerait à l'original et
        # paraîtrait n'avoir rien fait, tout en créant des distances nulles que l'optimisation
        # refuse. On l'écarte de l'étendue de la molécule plus une marge.
        ecart = 2.5
        if self.mol.atoms:
            xs = [a.x for a in self.mol.atoms]
            ecart = max(2.5, (max(xs) - min(xs)) * 0.5 + 2.5)
        for a in morceau.atoms:
            na = copy.deepcopy(a)
            na.x += ecart
            self.mol.atoms.append(na)
        for b in morceau.bonds:
            nb = copy.deepcopy(b)
            nb.a, nb.b = b.a + base, b.b + base
            self.mol.bonds.append(nb)
        self.selected = set(range(base, len(self.mol.atoms)))
        self.mol.changed("topo")
        self.say(_tr("%d atome(s) collé(s).") % len(morceau.atoms))
        return len(morceau.atoms)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_C and (e.modifiers() & Qt.ControlModifier):
            self.copier_selection()
        elif e.key() == Qt.Key_V and (e.modifiers() & Qt.ControlModifier):
            self.coller()
            self.update()
        elif e.key() == Qt.Key_A and (e.modifiers() & Qt.ControlModifier):
            self.selected = {i for i in range(len(self.mol.atoms)) if self._vis(i)}
            self.update()
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and self.selected and self._locked():
            pass
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            pre = pre_state(self.mol)
            if self.selected:
                self.mol.push_undo()
                edit.delete_atoms(self.mol, sorted(self.selected))
                self.selected.clear()
                finish_edit(self.mol, pre, layout2d=True, relax3d=self.shaping)
        elif e.key() == Qt.Key_Escape:
            self.selected.clear()
            self.measure_ids = []
            self.update()
        else:
            super().keyPressEvent(e)
