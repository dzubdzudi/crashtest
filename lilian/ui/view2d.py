"""Éditeur 2D : on dessine, la 3D suit en direct.

Disposition : outils en haut, éléments à gauche, cycles à droite, couleurs en bas.
"""
import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF, QCursor
from PySide6.QtWidgets import (QApplication, QFontDialog, QFrame, QGridLayout, QHBoxLayout, QInputDialog, QMenu,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from lilian.chem import edit
from lilian.chem import pka as pkamod
from lilian.chem import rdkit_bridge as rb
from lilian.chem.molecule import Atom, Molecule
from lilian.chem.sync import finish_edit, pre_state
from lilian.ui.arrows import ARROW_KINDS, draw_arrow
from lilian.ui.icons import icon
from lilian.ui.ptable import PeriodicTable

BL = edit.BL2D
ICON = 19                       # taille des icônes de la barre du haut (réduite de 20 %)
HOTKEYS = {"c": "C", "n": "N", "o": "O", "s": "S", "p": "P", "f": "F", "i": "I", "h": "H", "l": "Cl", "r": "Br", "b": "B"}
SUB = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")
PALETTE = [None, (200, 30, 30), (235, 130, 20), (215, 175, 0), (40, 150, 60), (0, 150, 160), (40, 90, 220),
           (120, 60, 200), (200, 50, 160), (110, 110, 110)]
RING_TOOLS = [("r3", "ring3", "Cyclopropane"), ("r4", "ring4", "Cyclobutane"), ("r5", "ring5", "Cyclopentane"),
              ("r6", "ring6", "Cyclohexane"), ("r7", "ring7", "Cycloheptane"), ("r8", "ring8", "Cyclooctane"),
              ("benz", "benz", "Benzène")]
from lilian.ui.theme import BAR_CSS

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


FRAME_CSS = BAR_CSS


def _fl(*flags) -> int:
    """Combine des drapeaux Qt de types différents (alignement + retour à la ligne) en entier."""
    v = 0
    for f in flags:
        v |= int(getattr(f, "value", f))
    return v


def _bar(parent):
    f = QFrame(parent)
    f.setObjectName("bar")
    f.setStyleSheet(FRAME_CSS)
    return f


class View2D(QWidget):
    def __init__(self, mol: Molecule = None):
        super().__init__()
        self.mol = None
        self.tool = "select"
        self.element = "C"
        self.cur_color = None
        self.scale = 30.0
        self.off = np.array([200.0, 300.0])
        self.selected = set()
        self.show_h2d = False
        self.show_smiles = False
        self.show_props = False
        self.text_value = "+"
        self.font_family = ""
        self._drag = None
        self._hover = None
        self._hover_bond = None
        self._moved = False
        self._preview = None
        self._pre = None
        self._new_start = False
        self._info = {}
        self.sel_shape = None
        self.sel_info = None
        self.info_off = {"smiles": [0.0, 0.0], "props": [0.0, 0.0]}
        self._info_rects = {}
        self._hover_info = None
        self._hover_shape = None
        self.swatches = []
        self.show_stereo = False
        self._stereo = ({}, {})
        self._pka_atoms = []
        # CALQUE D'IMAGES. Il vit dans son propre module et porte son propre historique : une image
        # n'est ni un atome ni une liaison, et la mêler à l'historique de la molécule rendrait
        # l'annulation incompréhensible. Le moteur 2D ne l'appelle qu'en trois endroits.
        from lilian.ui.images2d import CalqueImages
        self.images = CalqueImages()
        self.setMinimumSize(300, 300)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.tool_buttons = {}
        self._build_ui()
        # RACCOURCIS CHIFFRÉS, dans l'ordre de la rangée principale : les outils de dessin
        # d'abord, puisque ce sont ceux qu'on alterne sans arrêt.
        from lilian.ui import raccourcis_outils
        raccourcis_outils.numeroter(
            self, ["select", "hand", "draw", "wedge", "hash", "erase", "brush", "image"],
            taille=ICON)
        # LETTRES DES ÉLÉMENTS : « N » pour l'azote, « O » pour l'oxygène, et ainsi de suite.
        raccourcis_outils.lettres_elements(self, self.choose_element)
        self.set_molecule(mol or Molecule())

    # ------------------------------------------------------------ interface
    def _tbtn(self, parent_layout, key, ic, tip, checkable=True, text=None):
        b = QToolButton()
        if text and not ic:
            b.setToolButtonStyle(Qt.ToolButtonTextOnly)
        if ic:
            b.setIcon(icon(ic))
            b.setIconSize(QSize(ICON, ICON))
        if text:
            b.setText(text)
        b.setToolTip(tip)
        b.setCheckable(checkable)
        if checkable and key.startswith("t:"):
            self.tool_buttons[key[2:]] = b
            b.clicked.connect(lambda _=False, k=key[2:]: self.set_tool(k))
        parent_layout.addWidget(b)
        return b

    def _build_ui(self):
        # --- haut : outils sur DEUX lignes (saut de ligne après le smiley SMILES)
        self.top = _bar(self)
        col = QVBoxLayout(self.top)
        col.setContentsMargins(5, 3, 5, 3)
        col.setSpacing(1)
        h = QHBoxLayout()
        h.setSpacing(2)
        col.addLayout(h)
        for key, ic, tip in (("select", "select", "Déplacer / sélectionner (double-clic = toute la molécule)"),
                             ("hand", "hand", "Main : déplacer la page, ou un atome seul (molette = zoom)"),
                             ("draw", "pencil", "Dessin : atome, liaison, clic sur une liaison = simple/double/triple"),
                             ("wedge", "wedge", "Liaison en coin plein (stéréochimie)"),
                             ("hash", "hash", "Liaison hachurée (stéréochimie)"),
                             ("erase", "eraser", "Gomme")):
            self._tbtn(h, "t:" + key, ic, tip)
        h.addSpacing(6)
        self._tbtn(h, "t:brush", "brush", "Pinceau : dessin libre")
        h.addSpacing(6)
        # IMAGE IMPORTÉE. Son propre outil, et non un mode d'un outil existant : tant qu'il n'est pas
        # choisi, aucun clic ne peut attraper une image, et le dessin se comporte comme avant.
        # UN SEUL BOUTON, QUI FAIT CE QU'IL ANNONCE.
        #
        # Il y en avait deux, « IMG » et « +IMG » : l'un choisissait l'outil de manipulation, l'autre
        # ouvrait le sélecteur de fichier. Deux boutons voisins aux noms presque identiques, dont le
        # premier ne sert à rien tant qu'aucune image n'est posée — et c'est pourtant celui qu'on
        # essaie d'abord. « +PIC » importe une image ET passe à l'outil qui permet de la bouger :
        # c'est la suite qu'on veut dans tous les cas.
        self.b_img = QToolButton()
        self.b_img.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.b_img.setText("+PIC")
        self.b_img.setToolTip(_tr(
            "Importer une image (PNG, JPEG) et la poser sur la page.\n"
            "Une fois posée : la déplacer, la redimensionner par les coins et les milieux de bord "
            "(Maj garde les proportions), Suppr l'efface."))
        self.b_img.clicked.connect(lambda _=False: self.importer_image())
        self.tool_buttons["image"] = self.b_img
        h.addWidget(self.b_img)
        h.addSpacing(6)
        # Longueurs de liaison : imposées (vert) ou libres (rouge).
        self.snap_btn = QToolButton()
        self.snap_btn.setText("A–A")
        self.snap_btn.setCheckable(True)
        self.snap_btn.setChecked(True)
        self.snap_btn.setToolTip("Permet de dessiner par défaut des distances normales pour des liaisons. "
                                 "Désactiver permet plus de liberté, au risque d'obtenir des structures "
                                 "moins belles (n'affecte pas la 3D).")
        self.snap_btn.toggled.connect(self._set_snap_bond)
        h.addWidget(self.snap_btn)
        self._paint_snap_btn()
        ab = QToolButton()
        ab.setIcon(icon("arrows"))
        ab.setIconSize(QSize(ICON, ICON))
        ab.setToolTip("Flèches de réaction")
        ab.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(ab)
        for kind, label in ARROW_KINDS:
            act = menu.addAction(icon("arrow_" + kind), label)
            act.triggered.connect(lambda _=False, k=kind: self.set_tool("arrow:" + k))
        ab.setMenu(menu)
        h.addWidget(ab)
        sb = QToolButton()
        sb.setText("Txt")
        sb.setToolTip("Signes et texte entre les molécules")
        sb.setPopupMode(QToolButton.InstantPopup)
        sm = QMenu(sb)
        for txt in ("+", "−", "Texte…"):
            sm.addAction(txt).triggered.connect(lambda _=False, t=txt: self._pick_text(t))
        sb.setMenu(sm)
        h.addWidget(sb)
        h.addSpacing(6)
        self.b_smiles = self._tbtn(h, "x:smiles", "smile", "Afficher le SMILES sous la molécule")
        self.b_smiles.clicked.connect(self._toggle_smiles)
        h.addStretch()
        h2 = QHBoxLayout()
        h2.setSpacing(2)
        col.addLayout(h2)
        self.b_logp = self._tbtn(h2, "x:logp", None, "Prédire logP (Crippen) et propriétés", text="logP")
        self.b_logp.clicked.connect(self._toggle_props)
        self._tbtn(h2, "t:pka", None, "Estimer le pKa : clique sur un atome (ou sur un H si les H explicites sont affichés)", text="pKa")
        h2.addSpacing(6)
        b = self._tbtn(h2, "x:smi", None, "Dessiner une molécule depuis un SMILES (ajoutée au dessin)", checkable=False, text="SMILES+")
        b.clicked.connect(self._from_smiles)
        h2.addSpacing(6)
        self.b_pains = self._tbtn(h2, "x:pains", None, "PAINS : détecter et colorer en rouge (re-clic pour retirer)", text="PAINS")
        self.b_pains.clicked.connect(self._toggle_pains)
        self.b_config = self._tbtn(h2, "x:config", None, "Config : afficher R/S et E/Z, et les liaisons devant/derrière issues de la 3D", text="Config")
        self.b_config.clicked.connect(lambda: self._toggle_stereo(self.b_config.isChecked()))
        h2.addSpacing(6)
        self.b_h = self._tbtn(h2, "x:h", "hshow", "Afficher / cacher les H explicites (2D)")
        self.b_h.clicked.connect(self._toggle_h)
        b = self._tbtn(h2, "x:clean", "clean", "Nettoyer : redessiner proprement (RDKit)", checkable=False)
        b.clicked.connect(self.clean_2d)
        b = self._tbtn(h2, "x:to3d", None, "Régénérer la 3D depuis ce dessin (stéréochimie)", checkable=False, text="→3D")
        b.clicked.connect(self.to_3d)
        self.lock_btn = QToolButton()
        self.lock_btn.setObjectName("lock")
        self.lock_btn.setCheckable(True)
        self.lock_btn.setText("Verrouiller")
        self.lock_btn.setToolTip("Verrouiller la structure : plus aucune modification (après une optimisation, elle se verrouille seule)")
        self.lock_btn.clicked.connect(lambda: self.mol.set_locked(self.lock_btn.isChecked()))
        h2.addWidget(self.lock_btn)
        h2.addStretch()
        self.top.adjustSize()

        # --- gauche : éléments
        self.left = _bar(self)
        v = QVBoxLayout(self.left)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(2)
        self.el_buttons = {}
        for sym in ("C", "H", "O", "N", "S", "B"):
            self._el_button(v, sym)
        self.x_btn = QToolButton()
        self.x_btn.setText("X")
        self.x_btn.setToolTip("Halogènes")
        self.x_btn.setCheckable(True)
        self.x_btn.clicked.connect(self._toggle_halogens)
        v.addWidget(self.x_btn)
        # ---- LES HALOGÈNES SORTENT SUR LE CÔTÉ, en bande horizontale.
        #
        # Dépliés vers le bas, ils allongeaient la barre d'outils de quatre boutons et poussaient tout ce
        # qui suit : la barre changeait de hauteur et se recentrait, si bien que les boutons du dessous se
        # déplaçaient sous le curseur au moment même où on allait cliquer. Une bande qui déborde vers la
        # droite ne touche à rien d'autre.
        self.hal = QWidget(self)
        hl = QHBoxLayout(self.hal)
        hl.setContentsMargins(3, 3, 3, 3)
        hl.setSpacing(2)
        for sym in ("F", "Cl", "Br", "I"):
            self._el_button(hl, sym)
        # Même fond que la barre d'outils : la bande doit se lire comme son prolongement, et surtout
        # rester opaque — posée sur le dessin, un fond transparent la rendrait illisible.
        self.hal.setObjectName("bar")
        self.hal.setStyleSheet(FRAME_CSS)
        self.hal.setAutoFillBackground(True)
        self.hal.hide()
        tab = QToolButton()
        tab.setText("TAB")
        tab.setToolTip("Tableau périodique")
        tab.clicked.connect(self._open_table)
        v.addWidget(tab)
        v.addSpacing(4)
        for key, ic, tip in (("charge+", "plus", "Ajouter une charge +"), ("charge-", "minus", "Ajouter une charge −"),
                             ("radical", "radical", "Électron célibataire (radical)"),
                             ("lp", "lp", "Doublet non liant (clics successifs : 1 à 4)")):
            self._tbtn(v, "t:" + key, ic, tip)
        self.left.adjustSize()

        # --- droite : cycles
        self.right = _bar(self)
        rv = QVBoxLayout(self.right)
        rv.setContentsMargins(4, 4, 4, 4)
        rv.setSpacing(2)
        for key, ic, tip in RING_TOOLS:
            self._tbtn(rv, "t:" + key, ic, tip)
        b = self._tbtn(rv, "x:cat", None, "Ajouter la molécule « CAT » au dessin", checkable=False, text="CAT")
        b.clicked.connect(self._add_cat)
        b = self._tbtn(rv, "x:air", None, "Molécules de l'air : en choisir, ou tout ajouter d'un coup",
                       checkable=False, text="AIR")
        b.clicked.connect(self._add_air)
        # Un seul bouton pour toutes les structures biologiques : il ouvre un arbre où l'on déplie la
        # catégorie voulue. Quatre boutons séparés encombraient la colonne et séparaient artificiellement
        # des familles qu'on cherche de la même façon.
        b = self._tbtn(rv, "x:bio", None,
                       "Structures biologiques : acides aminés, lipides, acides nucléiques, sucres, "
                       "hormones, vitamines, médicaments — avec les configurateurs de peptide, d'acide "
                       "gras, de séquence et de sucre", checkable=False, text="BIO")
        b.clicked.connect(self._add_bio)
        self.right.adjustSize()

        # --- bas : couleurs
        # Petite barre en haut à droite : capture de la page de dessin, en net.
        self.snapbar = _bar(self)
        sh = QHBoxLayout(self.snapbar)
        sh.setContentsMargins(5, 3, 5, 3)
        sh.setSpacing(2)
        for txt, tip, fn in (("PNG", "Enregistrer la page en PNG 600 dpi (sans les barres d'outils)",
                              lambda: self._snap(True)),
                             ("Copier", "Copier la page en 600 dpi : un Ctrl+V suffit ensuite",
                              lambda: self._snap(False))):
            b = QToolButton()
            b.setObjectName("txt")
            b.setText(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            sh.addWidget(b)
        self.bottom = _bar(self)
        bl = QHBoxLayout(self.bottom)
        bl.setContentsMargins(5, 3, 5, 3)
        bl.setSpacing(3)
        for rgb in PALETTE:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setToolTip("Couleur des atomes sélectionnés (et des suivants)" if rgb else "Noir (défaut)")
            b.clicked.connect(lambda _=False, c=rgb: self._apply_color(c))
            bl.addWidget(b)
            self.swatches.append((rgb, b))
        self._mark_swatch()
        self.bottom.adjustSize()
        self.tool_buttons[self.tool].setChecked(True)
        self.el_buttons[self.element].setChecked(False)

    def _el_button(self, layout, sym):
        b = QToolButton()
        b.setText(sym)
        b.setCheckable(True)
        b.setToolTip(_tr("Dessiner avec ") + sym)
        b.clicked.connect(lambda _=False, s=sym: self.choose_element(s))
        layout.addWidget(b)
        self.el_buttons[sym] = b

    def resizeEvent(self, e):
        w, h = self.width(), self.height()
        self.top.move(8, 8)
        self.left.move(8, max(self.top.height() + 16, (h - self.left.height()) // 2))
        self.right.move(w - self.right.width() - 8, max(self.top.height() + 16, (h - self.right.height()) // 2))
        self.bottom.move((w - self.bottom.width()) // 2, h - self.bottom.height() - 8)
        self.snapbar.move(w - self.snapbar.width() - 8, 8)
        super().resizeEvent(e)

    # ------------------------------------------------------------ outils
    def _snap(self, save: bool):
        """Capture de la page de dessin, 600 dpi, sans les barres d'outils posées dessus."""
        from lilian.ui import snapshot
        hide = [self.top, self.left, self.right, self.bottom, self.snapbar]
        if save:
            snapshot.save(self, self, "dessin_2d.png", 600, hide)
        else:
            snapshot.copy(self, 600, hide)

    def set_tool(self, k):
        if self.tool == "pka" and k != "pka" and self._pka_atoms:       # comme le logP : changer d'outil efface les pKa
            for a in self._pka_atoms:
                a.note, a.note_color = "", None
            self._pka_atoms = []
            if self.mol is not None:
                self.mol.changed("geom")
        self.tool = k
        for key, b in self.tool_buttons.items():
            b.setChecked(key == k)
        if k.startswith("arrow:") or k in ("text", "brush"):
            for b in self.tool_buttons.values():
                b.setChecked(False)
            if k == "brush":
                self.tool_buttons["brush"].setChecked(True)
        if k in ("draw", "wedge", "hash"):
            for sym, b in self.el_buttons.items():
                b.setChecked(sym == self.element)
        else:
            for b in self.el_buttons.values():
                b.setChecked(False)
        self.update()

    def choose_element(self, sym):
        self.element = sym
        self.set_tool("draw")            # un clic sur un élément = on passe en dessin

    def _toggle_halogens(self):
        """Déplie la bande des halogènes à DROITE du bouton X, à sa hauteur."""
        on = self.x_btn.isChecked()
        if on:
            self.hal.adjustSize()
            self._place_halogens()
            self.hal.raise_()
        self.hal.setVisible(on)

    def _place_halogens(self):
        """Pose la bande juste à côté du bouton X, sans jamais sortir du cadre."""
        if not hasattr(self, "hal"):
            return
        p = self.x_btn.mapTo(self, self.x_btn.rect().topRight())
        x = p.x() + 6
        y = p.y() + (self.x_btn.height() - self.hal.height()) // 2
        x = min(x, max(0, self.width() - self.hal.width() - 4))
        self.hal.move(x, max(0, y))

    def _open_table(self):
        dlg = PeriodicTable(self)
        if dlg.exec() and dlg.chosen:
            self.choose_element(dlg.chosen)

    def _pick_text(self, t):
        if t == "Texte…":
            txt, ok = QInputDialog.getText(self, "Texte", _tr("Texte à placer :"))
            if not ok or not txt:
                return
            self.text_value = txt
        else:
            self.text_value = t
        self.set_tool("text")

    def _mark_swatch(self):
        """Petit cadre bleu autour de la couleur actuellement choisie."""
        for rgb, b in self.swatches:
            col = "rgb(%d,%d,%d)" % (rgb if rgb else (0, 0, 0))
            border = "3px solid #2a6df4" if rgb == self.cur_color else "1px solid #888"
            b.setStyleSheet(f"background:{col};border:{border};border-radius:3px;")

    def _apply_color(self, rgb):
        self.cur_color = rgb
        self._mark_swatch()
        if self.selected:
            self.mol.push_undo()
            for i in self.selected:
                if i < len(self.mol.atoms):
                    self.mol.atoms[i].color = rgb
            self.mol.changed("geom")
        self.update()

    def _toggle_pains(self):
        if self.b_pains.isChecked():
            self._detect_pains()
        else:
            self.mol.flag_atoms = set()
            self._say = ""
            self.mol.changed("geom")

    def _detect_pains(self):
        try:
            res = rb.pains(self.mol)
        except Exception as e:
            self.say("PAINS : " + str(e)[:90])
            self.mol.flag_atoms = set()
            return
        self.mol.flag_atoms = {i for _n, atoms in res for i in atoms if self.mol.atoms[i].el != "H"}
        self.say("⚠ PAINS : " + ", ".join(n for n, _ in res) if res else _tr("Aucun PAINS détecté (filtres PAINS A/B/C)."))
        self.mol.changed("geom")

    def _detect_pains_quiet(self):
        try:
            res = rb.pains(self.mol)
            self.mol.flag_atoms = {i for _n, atoms in res for i in atoms if self.mol.atoms[i].el != "H"}
        except Exception:
            self.mol.flag_atoms = set()

    def _toggle_stereo(self, on):
        self.show_stereo = on
        if on:
            rb.wedges_from_3d(self.mol)          # la 2D montre les liaisons devant/derrière de la 3D
        self._refresh_stereo()

    def _refresh_stereo(self):
        self._stereo = (rb.stereo_labels(self.mol) if (self.show_stereo and rb.HAS_RDKIT)
                        else ({}, {}, set()))
        self.update()

    def _toggle_h(self):
        self.show_h2d = self.b_h.isChecked()
        self.update()

    def _toggle_smiles(self):
        self.show_smiles = self.b_smiles.isChecked()
        self._refresh_info()

    def _toggle_props(self):
        self.show_props = self.b_logp.isChecked()
        self._refresh_info()

    def say(self, text):
        # Le message est rangé dans une variable puis PEINT : il n'est le texte d'aucun widget et
        # échappe à l'enrobage. C'est ici que les messages d'état se traduisent.
        self._say = _tr(text)
        self.update()

    # ------------------------------------------------------------ modèle
    def set_molecule(self, mol: Molecule):
        if self.mol is not None and self._on_mol in self.mol.listeners:
            self.mol.listeners.remove(self._on_mol)
        self.mol = mol
        mol.listeners.append(self._on_mol)
        self.selected.clear()
        self._say = ""
        self.fit_view()
        self._refresh_info()

    EDIT_TOOLS = ("draw", "wedge", "hash", "erase", "chain", "r3", "r4", "r5", "r6", "r7", "r8", "benz", "charge+", "charge-",
                  "radical")

    def _locked(self) -> bool:
        if self.mol.locked:
            self.say("Structure verrouillée (bouton « Verrouiller ») : déverrouille-la pour la modifier.")
            return True
        return False

    def _sync_lock(self):
        lk = self.mol.locked
        self.lock_btn.blockSignals(True)
        self.lock_btn.setChecked(lk)
        self.lock_btn.setText("✕ Verrouillée" if lk else "Verrouiller")
        self.lock_btn.blockSignals(False)

    def _on_mol(self, kind):
        if kind == "lock":
            self._sync_lock()
            self.update()
            return
        n = len(self.mol.atoms)
        self.selected = {i for i in self.selected if i < n}
        if self.show_stereo:
            if kind in ("topo", "geom") and not self._drag:
                rb.wedges_from_3d(self.mol)
            self._stereo = rb.stereo_labels(self.mol)
        if kind == "topo" and getattr(self, "b_pains", None) is not None and self.b_pains.isChecked():
            self._detect_pains_quiet()
        self._refresh_info()
        self.update()

    def _refresh_info(self):
        info = {}
        m = self.mol
        if m.atoms and (self.show_smiles or self.show_props):
            try:
                if self.show_smiles:
                    info["smiles"] = _tr("SMILES : ") + (rb.smiles(m) or "—")
                if self.show_props:
                    d = rb.descriptors(m)
                    # LE GABARIT EST TRADUIT PUIS FORMATÉ.
                    #
                    # Écrit en f-string, le texte portait déjà ses nombres au moment de s'afficher :
                    # il ne correspondait plus à aucune entrée de table, et « liaisons rotatives »
                    # restait français sous une interface anglaise.
                    info["props"] = (
                        _tr("logP (Crippen) %.2f   ·   MR %.1f   ·   TPSA %.1f Å²") %
                        (d["logP"], d["MR"], d["TPSA"]) + "\n" +
                        _tr("M %.2f   ·   HBD %d   ·   HBA %d   ·   liaisons rotatives %d") %
                        (d["MW"], d["HBD"], d["HBA"], d["rotb"]))
            except Exception as e:
                info["props"] = _tr("RDKit indisponible ou structure invalide : ") + tr_erreur(str(e))[:80]
        self._info = info
        self.update()

    def _from_smiles(self):
        if self._locked():
            return
        txt, ok = QInputDialog.getText(self, "SMILES", _tr("SMILES de la molécule :"))
        if not ok or not txt.strip():
            return
        try:
            new = rb.from_smiles(txt)
        except Exception as e:
            self.say("SMILES : " + str(e)[:90])
            return
        m = self.mol
        m.push_undo()
        rb.append_molecule(m, new)                      # AJOUTÉE au dessin existant, rien n'est supprimé
        m.no_h = False
        m.changed("topo")
        self.fit_view()

    # ------------------------------------------------------------ molécules toutes faites
    CAT_SMILES = "CC1(C)CC2CCC3CC3C3CC3C2=C2C=C3C=C(\\C=C\\C=C\\O)CC(C)(C)C3CC21"

    # ------------------------------------------------------------------ copier / coller
    def copy_selection(self) -> bool:
        """Met la sélection dans le presse-papier, en SMILES et sous forme interne.

        Le SMILES part dans le presse-papier du système, ce qui permet de coller la structure dans un
        autre logiciel ; la forme interne, gardée de côté, conserve les positions exactes et la
        stéréochimie, pour que le collage dans Lilian redonne très précisément le même dessin.
        """
        from PySide6.QtGui import QGuiApplication
        idx = sorted(self.selected) or self._drawn()
        idx = [i for i in idx if 0 <= i < len(self.mol.atoms)]
        if not idx:
            self.say("Rien à copier : sélectionne d'abord des atomes.")
            return False
        keep = set(idx)
        # on emporte les hydrogènes implicites des atomes retenus, sinon la valence change au collage
        for i in list(keep):
            for j in self.mol.neighbors(i):
                if self.mol.atoms[j].el == "H":
                    keep.add(j)
        order = sorted(keep)
        pos = {k: n for n, k in enumerate(order)}
        frag = {"atoms": [{"el": self.mol.atoms[k].el, "u": self.mol.atoms[k].u, "v": self.mol.atoms[k].v,
                           "charge": getattr(self.mol.atoms[k], "charge", 0)} for k in order],
                "bonds": [{"a": pos[b.a], "b": pos[b.b], "order": int(getattr(b, "order", 1)),
                           "wedge": getattr(b, "wedge", 0)}
                          for b in self.mol.bonds if b.a in keep and b.b in keep]}
        View2D._clip = frag
        try:
            smi = rb.to_smiles_subset(self.mol, order) if hasattr(rb, "to_smiles_subset") else ""
        except Exception:
            smi = ""
        if smi:
            QGuiApplication.clipboard().setText(smi)
        self.say(_tr("%d atome(s) copié(s) — Ctrl+V pour coller, puis clic pour poser.") % len(order))
        return True

    def start_paste(self):
        """Prépare un collage : le fragment suit le curseur, un clic le pose."""
        from PySide6.QtGui import QGuiApplication
        frag = View2D._clip
        if frag is None:
            txt = (QGuiApplication.clipboard().text() or "").strip()
            if txt and len(txt) < 400:
                m2 = rb.from_smiles(txt)
                if m2 is not None and m2.atoms:
                    frag = {"atoms": [{"el": a.el, "u": a.u, "v": a.v, "charge": 0} for a in m2.atoms],
                            "bonds": [{"a": b.a, "b": b.b, "order": int(getattr(b, "order", 1)),
                                       "wedge": 0} for b in m2.bonds]}
        if not frag or not frag.get("atoms"):
            self.say("Presse-papier vide : copie d'abord une sélection (Ctrl+C) ou un SMILES.")
            return
        if self._locked():
            return
        cu = sum(a["u"] for a in frag["atoms"]) / len(frag["atoms"])
        cv = sum(a["v"] for a in frag["atoms"]) / len(frag["atoms"])
        self._paste = {"atoms": [dict(a, u=a["u"] - cu, v=a["v"] - cv) for a in frag["atoms"]],
                       "bonds": frag["bonds"]}
        self.setMouseTracking(True)
        self.say("Clic pour poser le fragment — Échap pour annuler.")
        self.update()

    def _drop_paste(self, x, y):
        """Pose le fragment en attente à l'endroit cliqué."""
        frag = self._paste
        self._paste = None
        if not frag:
            return
        u0, v0 = self._m(x, y)
        m = self.mol
        m.push_undo()
        base = len(m.atoms)
        for a in frag["atoms"]:
            m.atoms.append(Atom(el=a["el"], u=u0 + a["u"], v=v0 + a["v"]))
            if a.get("charge"):
                m.atoms[-1].charge = a["charge"]
        for b in frag["bonds"]:
            m.add_bond(base + b["a"], base + b["b"], int(b.get("order", 1)))
        self.selected = set(range(base, len(m.atoms)))
        m.changed("topo")
        self.say(_tr("Fragment collé (%d atomes).") % len(frag["atoms"]))

    def _append_smiles(self, smiles: str, label: str) -> bool:
        """Ajoute une molécule au dessin, décalée pour ne rien recouvrir (le placement est fait par append_molecule)."""
        try:
            new = rb.from_smiles(smiles)
        except Exception as e:
            self.say(_tr("%s : %s") % (label, str(e)[:80]))
            return False
        rb.append_molecule(self.mol, new, gap_2d=5.5, gap_3d=5.0)
        return True

    def _add_cat(self):
        if self._locked():
            return
        self.mol.push_undo()
        if self._append_smiles(self.CAT_SMILES, "CAT"):
            self.mol.no_h = False
            self.mol.changed("topo")
            self.fit_view()
            self.say("CAT ajouté au dessin.")

    def _set_snap_bond(self, on: bool):
        self.snap_bond = bool(on)
        self._paint_snap_btn()
        self.say(_tr("Longueurs de liaison imposées.") if on
                 else _tr("Longueurs de liaison libres : la liaison va exactement où tu relâches."))

    def _paint_snap_btn(self):
        vert = "#2e9e45"
        rouge = "#C0392B"
        c = vert if self.snap_bond else rouge
        self.snap_btn.setStyleSheet("QToolButton{background:%s;color:white;font-weight:bold;"
                                    "border-radius:4px;padding:2px 6px}" % c)

    def _add_bio(self):
        """Bibliothèque de structures biologiques : pose les entrées choisies, ou la structure configurée."""
        if self._locked():
            return
        from lilian.ui.bio_dialog import BioDialog
        dlg = BioDialog(self)
        if not dlg.exec() or not dlg.chosen:
            return
        self.mol.push_undo()
        added, failed = [], []
        for smi, name in dlg.chosen:
            if self._append_smiles(smi, name):
                added.append(name)
            else:
                failed.append(name)
        if added:
            self.mol.no_h = False
            self.mol.changed("topo")
            self.fit_view()
        # LE MESSAGE EST TRADUIT COMME UN TOUT, et non assemblé à partir de morceaux.
        #
        # « Ajouté : » avait bien sa traduction dans les tables — et ne servait à rien : le
        # traducteur d'interface ne reconnaît que des chaînes ENTIÈRES, or celle qui s'affichait
        # était « Ajouté : glycine, alanine », qui ne figure évidemment nulle part. Un fragment
        # traduit noyé dans une chaîne assemblée reste en français, table ou pas.
        msg = (_tr("Ajouté : %s") % ", ".join(added)) if added \
            else _tr("Rien n'a pu être ajouté.")
        if failed:
            msg += _tr(" — échec : %s") % ", ".join(failed)
        self.say(msg)

    def _add_air(self):
        """Fenêtre des molécules de l'air : cases à cocher + « tout ajouter en un exemplaire »."""
        if self._locked():
            return
        from lilian.ui.air_dialog import AirDialog
        dlg = AirDialog(self)
        if not dlg.exec() or not dlg.chosen:
            return
        self.mol.push_undo()
        added, failed, spans = [], [], []
        for sp in dlg.chosen:
            start = len(self.mol.atoms)
            if self._append_smiles(sp.smiles, sp.name):
                added.append(sp.formula)
                spans.append((start, len(self.mol.atoms)))
            else:
                failed.append(sp.formula)
        if len(spans) > 4:
            self._reflow(spans)                          # en ligne, 17 molécules donneraient un dessin interminable
        self.mol.no_h = False
        self.mol.changed("topo")
        self.fit_view()
        msg = _tr("Air : %d molécule(s) ajoutée(s) — %s") % (len(added), ", ".join(added))
        self.say(msg + (_tr(" ; échec : ") + ", ".join(failed) if failed else ""))

    def _reflow(self, spans, per_row: int = 5, gap: float = 2.2):
        """Range les fragments qui viennent d'être ajoutés en grille, à droite du dessin d'origine."""
        import numpy as np
        if not spans:
            return
        before = [a for i, a in enumerate(self.mol.atoms) if i < spans[0][0]]
        x0 = (max(a.u for a in before) + 4.0) if before else 0.0
        y0 = (max(a.v for a in before)) if before else 0.0
        sizes = []
        for s, e in spans:
            us = [a.u for a in self.mol.atoms[s:e]]
            vs = [a.v for a in self.mol.atoms[s:e]]
            sizes.append((max(us) - min(us), max(vs) - min(vs), min(us), min(vs)))
        cw = max(s[0] for s in sizes) + gap
        ch = max(s[1] for s in sizes) + gap
        for k, (s, e) in enumerate(spans):
            w, h, umin, vmin = sizes[k]
            cx = x0 + (k % per_row) * cw
            cy = y0 - (k // per_row) * ch
            du, dv = cx - umin + (cw - gap - w) / 2, cy - vmin - (ch - gap - h) / 2
            for a in self.mol.atoms[s:e]:
                a.u += du
                a.v += dv
                a.x += du                                # la 3D suit, sinon les fragments se superposeraient en 3D
                a.y += dv
        _ = np

    def fit_view(self):
        keep = set(self._drawn())
        pts = [(a.u, a.v) for i, a in enumerate(self.mol.atoms) if i in keep]
        w, h = max(self.width(), 500), max(self.height(), 400)
        if not pts:
            self.scale = 30.0
            self.off = np.array([w / 2, h / 2])
        else:
            P = np.array(pts)
            lo, hi = P.min(axis=0), P.max(axis=0)
            span = max(hi[0] - lo[0], hi[1] - lo[1], 2.0)
            self.scale = max(12.0, min(40.0, 0.62 * min(w - 220, h - 200) / span))
            c = (lo + hi) / 2
            self.off = np.array([w / 2 - c[0] * self.scale, h / 2 + c[1] * self.scale])
        self.update()

    def clean_2d(self):
        self.mol.push_undo()
        if not (rb.layout_2d_from_3d(self.mol) or rb.layout_2d(self.mol)):
            self.mol.layout_2d_simple()
        # Les centres sp ressortent coudés du calcul de disposition : le CO₂ à 150° au lieu de 180°.
        edit.straighten_sp(self.mol)
        self.mol.changed("topo")
        self.fit_view()

    def _stereo_to_3d(self):
        """Un coin plein / hachuré vient d'être modifié : la 3D est régénérée avec cette stéréochimie (annulable)."""
        m = self.mol
        if rb.HAS_RDKIT and rb.embed_3d_from_2d(m):
            m.changed("topo")
            self.say("Stéréochimie appliquée à la 3D.")

    def to_3d(self):
        if self._locked():
            return
        m = self.mol
        m.push_undo()
        if not rb.embed_3d_from_2d(m):
            rb.relax(m, maxits=500)
        m.changed("topo")

    def _s(self, u, v):
        return self.off[0] + u * self.scale, self.off[1] - v * self.scale

    def _m(self, x, y):
        return (x - self.off[0]) / self.scale, -(y - self.off[1]) / self.scale

    def _heavy(self):
        return [i for i, a in enumerate(self.mol.atoms) if a.el != "H"]

    # Écrire les H portés par un hétéroatome comme des atomes à part (O—H) plutôt que groupés dans
    # l'étiquette (OH). DÉSACTIVÉ PAR DÉFAUT : la forme groupée (−NH₂, −OH) est la convention du dessin
    # chimique, et c'est celle qui était en place. Les H portés par un carbone restent toujours implicites,
    # et un H isolé est toujours visible quoi qu'il arrive : c'était le seul vrai défaut signalé.
    write_hetero_h = False

    #: longueurs de liaison imposées dans le dessin 2D (bouton « A–A »)
    snap_bond = True

    #: presse-papier interne, partagé entre les vues : conserve positions et stéréochimie exactes
    _clip = None

    #: fragment en attente de pose, qui suit le curseur après Ctrl+V
    _paste = None

    def _lone_set(self):
        """`_lone_h` mis en cache pour la durée d'un rendu : `_label` est appelé une fois par atome."""
        m = self.mol
        key = (id(m), len(m.atoms), len(m.bonds))
        if getattr(self, "_lone_key", None) != key:
            self._lone_key = key
            self._lone_cache = set(self._lone_h())
        return self._lone_cache

    def _lone_h(self):
        """Hydrogènes qui doivent se voir COMME DES ATOMES à part entière.

        La convention du dessin chimique veut qu'on n'écrive pas les H portés par un carbone : c'est ce qui
        rend une formule lisible. Partout ailleurs, l'hydrogène s'écrit. Avant cette correction, tout H était
        traité comme implicite, y compris un H isolé : on pouvait en poser sept sans en voir aucun, et sans
        pouvoir les sélectionner, alors que la composition en bas à droite les comptait bien.

        Est donc visible tout H qui n'est lié à AUCUN carbone : H isolé, H₂, H d'un hydrure métallique, H
        porté par un azote ou un oxygène dessiné sans son support, etc.
        """
        m = self.mol
        out = []
        for i, a in enumerate(m.atoms):
            if a.el != "H":
                continue
            nb = m.neighbors(i)
            if not nb:
                out.append(i)                     # H vraiment isolé : toujours visible
            elif not any(m.atoms[j].el == "C" for j in nb) and self.write_hetero_h:
                # GARDE-FOU. Un H ajouté automatiquement reçoit EXACTEMENT les coordonnées 2D de son
                # parent (voir edit.adjust_hydrogens) : le dessiner le ferait apparaître par-dessus
                # l'hétéroatome, et on lisait « −H » au lieu de « −NH₂ ». On ne l'écrit donc que s'il a
                # une position propre.
                a2 = m.atoms[i]
                if all(abs(a2.u - m.atoms[j].u) > 1e-6 or abs(a2.v - m.atoms[j].v) > 1e-6 for j in nb):
                    out.append(i)
        return out

    def _drawn(self):
        """Atomes réellement dessinés et sélectionnables : les atomes lourds, plus les H ci-dessus."""
        return sorted(self._heavy() + self._lone_h())

    # ------------------------------------------------------------ rendu
    def _label(self, i):
        m = self.mol
        a = m.atoms[i]
        # UN CARBONE LINÉAIRE S'ÉCRIT. Dans une formule topologique un carbone est un sommet, donc un
        # coude : à 180° il n'y a plus de coude, et O=C=O se dessinait comme quatre traits parallèles
        # alignés, qu'on lisait comme une seule longue liaison O=O. C'est pourquoi tous les manuels
        # écrivent le carbone du dioxyde de carbone, des allènes et des nitriles.
        if m.atoms[i].el == "C" and edit.is_linear_centre(m, i):
            return "C"
        heavy_nb = [j for j in m.neighbors(i) if m.atoms[j].el != "H"]
        # Un H dessiné comme atome à part entière ne doit PAS être recompté dans l'étiquette, sinon le
        # phénol afficherait « HO » et, juste à côté, un atome H : le même hydrogène deux fois.
        shown = self._lone_set()
        nh = edit.implicit_h(m, i) - sum(1 for j in m.neighbors(i)
                                         if m.atoms[j].el == "H" and j in shown)
        nh = max(0, nh)
        if a.el == "C" and heavy_nb and a.charge == 0 and not a.radical:
            return None
        if self.show_h2d and not m.no_h:
            nh = 0                                  # les H sont dessinés un par un
        hs = "" if nh == 0 else ("H" if nh == 1 else "H" + str(nh).translate(SUB))
        right = sum(m.atoms[j].u - a.u for j in heavy_nb)
        txt = (hs + a.el) if (right > 0.3 and nh) else (a.el + hs)
        return txt

    def _font(self, a=None):
        size = max(9.0, min(20.0, self.scale * 0.42))
        if a is not None and a.fs:
            size = a.fs
        f = QFont(self.font_family or self.font().family())
        f.setPixelSize(int(size))
        f.setBold(True)
        return f

    def _h_positions(self):
        """Positions 2D (u,v) des H explicites quand on les affiche : dans les plus grands vides autour de l'atome."""
        out = []
        m = self.mol
        shown = set(self._lone_h())
        for i in self._heavy():
            hs = [j for j in m.neighbors(i) if m.atoms[j].el == "H" and j not in shown]
            if not hs:
                continue
            a = m.atoms[i]
            angs = sorted(math.atan2(m.atoms[j].v - a.v, m.atoms[j].u - a.u) for j in m.neighbors(i)
                          if m.atoms[j].el != "H" and (m.atoms[j].u != a.u or m.atoms[j].v != a.v))
            for hj in hs:
                if not angs:
                    ang = math.radians(90)
                elif len(angs) == 1:
                    ang = angs[0] + math.pi
                else:
                    gaps = [((angs[(k + 1) % len(angs)] - angs[k]) % (2 * math.pi), angs[k]) for k in range(len(angs))]
                    g, st = max(gaps)
                    ang = st + g / 2
                angs = sorted(angs + [ang])
                out.append((i, hj, a.u + 0.85 * BL * math.cos(ang), a.v + 0.85 * BL * math.sin(ang)))
        return out

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        # Les images importées sont un CALQUE DE FOND : on dessine par-dessus, on décalque, puis on
        # les retire. Dessinées après la molécule, elles la cacheraient.
        if self.images.images:
            self.images.peindre(p, self._s)
        m = self.mol
        heavy = self._drawn()
        if not heavy and not m.shapes:
            p.setPen(QColor(150, 150, 150))
            p.drawText(self.rect(), Qt.AlignCenter, _tr("Choisis un élément à gauche ou un cycle à droite, puis clique ici"))
        labels = {i: self._label(i) for i in heavy}
        font = self._font()
        p.setFont(font)
        fm = QFontMetrics(font)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 170, 255, 90))
        _drawn = set(self._drawn())
        for i in self.selected:
            if i in _drawn:
                x, y = self._s(m.atoms[i].u, m.atoms[i].v)
                p.drawEllipse(QPointF(x, y), 13, 13)
        if self._hover is not None and self._hover < len(m.atoms) and self.tool not in ("select", "hand", "brush"):
            x, y = self._s(m.atoms[self._hover].u, m.atoms[self._hover].v)
            p.setBrush(QColor(255, 200, 60, 110))
            p.drawEllipse(QPointF(x, y), 13, 13)
        if self._hover_bond is not None and self._hover_bond in m.bonds:
            b = self._hover_bond
            A, B = m.atoms[b.a], m.atoms[b.b]
            p.setPen(QPen(QColor(255, 200, 60, 140), 8, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(*self._s(A.u, A.v)), QPointF(*self._s(B.u, B.v)))
        for b in m.bonds:
            # une liaison vers un H visible se dessine comme les autres ; seules les liaisons vers un H
            # implicite (porté par un carbone) restent tracées à part, en fin de rendu
            if (m.atoms[b.a].el == "H" and b.a not in _drawn) or \
               (m.atoms[b.b].el == "H" and b.b not in _drawn):
                continue
            self._draw_bond(p, b, labels)
        # H explicites
        if self.show_h2d and not m.no_h:
            p.setFont(self._font())
            for (i, hj, hu, hv) in self._h_positions():
                a = m.atoms[i]
                x1, y1 = self._s(a.u, a.v)
                x2, y2 = self._s(hu, hv)
                d = np.array([x2 - x1, y2 - y1])
                L = float(np.hypot(*d)) or 1.0
                u = d / L
                gap = 11.0 if labels.get(i) else 0.0
                p.setPen(QPen(QColor(90, 90, 90), 1.6))
                p.drawLine(QPointF(x1 + u[0] * gap, y1 + u[1] * gap), QPointF(x2 - u[0] * 8, y2 - u[1] * 8))
                p.setPen(QColor(60, 60, 60))
                p.drawText(QRectF(x2 - 8, y2 - 9, 16, 18), Qt.AlignCenter, "H")
                if m.atoms[hj].note:
                    p.setFont(QFont(self.font().family(), 8, QFont.Bold))
                    p.setPen(QColor(*m.atoms[hj].note_color) if m.atoms[hj].note_color else QColor(190, 30, 30))
                    p.drawText(QPointF(x2 + 8, y2 - 8), m.atoms[hj].note)
                    p.setFont(self._font())
        # étiquettes
        for i, t in labels.items():
            if not t:
                continue
            a = m.atoms[i]
            f = self._font(a)
            p.setFont(f)
            fmi = QFontMetrics(f)
            x, y = self._s(a.u, a.v)
            wtxt = fmi.horizontalAdvance(t)
            p.setBrush(QColor("white"))
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(x - wtxt / 2 - 2, y - fmi.height() / 2 + 2, wtxt + 4, fmi.height() - 3))
            p.setPen(QColor(215, 30, 30) if i in m.flag_atoms else QColor(*(a.color or (0, 0, 0))))
            p.drawText(QRectF(x - wtxt / 2 - 4, y - fmi.height() / 2, wtxt + 8, fmi.height()), Qt.AlignCenter, t)
            if a.charge:                                           # charge dans un cercle (⊕ / ⊖), en exposant
                cx, cy = x + wtxt / 2 + 9, y - fmi.height() / 2 + 3
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(*(a.color or (0, 0, 0))), 1.4))
                p.drawEllipse(QPointF(cx, cy), 6, 6)
                p.drawLine(QPointF(cx - 3, cy), QPointF(cx + 3, cy))
                if a.charge > 0:
                    p.drawLine(QPointF(cx, cy - 3), QPointF(cx, cy + 3))
                if abs(a.charge) > 1:
                    p.setFont(QFont(self.font().family(), 8, QFont.Bold))
                    p.drawText(QPointF(cx - 15, cy + 4), str(abs(a.charge)))
                    p.setFont(f)
        # radicaux, doublets, notes
        for i in heavy:
            a = m.atoms[i]
            x, y = self._s(a.u, a.v)
            col = QColor(*(a.color or (0, 0, 0)))
            r = 14 if labels.get(i) else 6
            if a.radical:                                            # points collés, comme un exposant
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                fmr = QFontMetrics(self._font(a))
                half = fmr.horizontalAdvance(labels[i]) / 2 if labels.get(i) else 0
                ox = x + half + (2.5 if labels.get(i) else 4.5)
                oy = y - (fmr.height() / 2 - 2 if labels.get(i) else 6)
                for k in range(a.radical):
                    p.drawEllipse(QPointF(ox + 4.6 * k, oy), 1.9, 1.9)
            for k in range(a.lp):
                ang = math.radians(90 + 90 * k)
                cx, cy = x + (r + 3) * math.cos(ang), y - (r + 3) * math.sin(ang)
                tx, ty = -math.sin(ang), -math.cos(ang)
                p.setPen(QPen(col, 2.2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx - tx * 4, cy - ty * 4), QPointF(cx + tx * 4, cy + ty * 4))
            txt = a.note
            if not self.show_h2d or m.no_h:                       # H cachés : on ajoute leurs valeurs (RMN 1H) à celle du carbone
                hn = [m.atoms[j].note for j in m.neighbors(i) if m.atoms[j].el == "H" and m.atoms[j].note]
                if hn:
                    txt = (txt + "  |  " if txt else "") + " / ".join(dict.fromkeys(hn))
            if txt:
                p.setFont(QFont(self.font().family(), 9, QFont.Bold))
                p.setPen(QColor(*a.note_color) if a.note_color else QColor(190, 30, 30))
                p.drawText(QPointF(x + 10, y - 12), txt)
        if self.show_stereo:
            self._draw_stereo(p)
        self._draw_shapes(p)
        if self._drag in ("bond", "chain") and self._preview:
            p.setPen(QPen(QColor(230, 140, 0), 2, Qt.DashLine))
            pts = self._preview
            for a_, c_ in zip(pts[:-1], pts[1:]):
                p.drawLine(QPointF(*a_), QPointF(*c_))
        if self._drag == "band":
            p.setBrush(QColor(80, 130, 230, 40))
            p.setPen(QPen(QColor(80, 130, 230), 1, Qt.DashLine))
            x0, y0 = self._band0
            x1, y1 = self._band1
            p.drawRect(QRectF(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)))
        # infos sous la molécule (SMILES, propriétés) : texte à la ligne, déplaçable, sélectionnable
        self._info_rects = {}
        if self._info and heavy:
            ys = [self._s(m.atoms[i].u, m.atoms[i].v)[1] for i in heavy]
            left = self.left.x() + self.left.width() + 18
            right = self.right.x() - 18
            width = max(220, right - left)
            y = max(ys) + 46
            f = QFont(self.font().family(), 10)
            p.setFont(f)
            fmi = QFontMetrics(f)
            for key in ("smiles", "props"):
                text = self._info.get(key)
                if not text:
                    continue
                ox, oy = self.info_off[key]
                box = QRectF(left + ox, y + oy, width, 4000)
                br = fmi.boundingRect(box.toRect(), _fl(Qt.AlignHCenter, Qt.TextWordWrap), text)
                rect = QRectF(br).adjusted(-8, -4, 8, 4)
                if key in (self.sel_info, self._hover_info):
                    p.setPen(QPen(QColor(42, 109, 244), 1.5, Qt.DashLine))
                    p.setBrush(QColor(42, 109, 244, 25))
                    p.drawRoundedRect(rect, 4, 4)
                p.setPen(QColor(40, 40, 40))
                p.drawText(box, _fl(Qt.AlignHCenter, Qt.AlignTop, Qt.TextWordWrap), text)
                self._info_rects[key] = rect
                y += br.height() + 14
        p.setPen(QColor(120, 120, 120))
        p.setFont(QFont(self.font().family(), 8))
        p.drawText(self.width() - 150, self.height() - 12, f"{m.formula()}" if m.atoms else "")
        if getattr(self, "_say", ""):
            p.setPen(QColor(160, 60, 20))
            p.setFont(QFont(self.font().family(), 10, QFont.Bold))
            p.drawText(QRectF(0, self.top.height() + 14, self.width(), 22), Qt.AlignHCenter, self._say)
        self._draw_valence_badge(p)
        # Les poignées de l'image choisie passent PAR-DESSUS le dessin : sous un atome posé dessus,
        # elles seraient introuvables.
        if self.images.images:
            self.images.peindre_poignees(p, self._s)
        # Le fragment en attente de collage se dessine en dernier, par-dessus tout le reste.
        self._draw_paste(p)

    # ---- avertissement de valence -------------------------------------------------------------
    def _draw_valence_badge(self, p: QPainter):
        """Pictogramme d'avertissement quand un atome porte un nombre inhabituel de liaisons.

        Il AVERTIT, il n'interdit rien : le chercheur décide, le logiciel suit. Un azote neutre à quatre
        liaisons, un oxygène à trois, un carbone à cinq sont des états qu'on dessine parfois exprès — une
        forme limite, un intermédiaire, ou des charges qu'on n'a pas encore notées. Mais exportés en
        SMILES, ils peuvent se relire tout autrement ailleurs, et mieux vaut l'apprendre en dessinant
        qu'en comparant deux fichiers.

        Les atomes concernés sont aussi cerclés, pour qu'on sache LESQUELS sans avoir à chercher.
        """
        from lilian.chem import valence_check as V
        from lilian.ui.reperes import montrer_valence
        if not montrer_valence():
            # L'AVERTISSEMENT SE COUPE. Il ne gênait rien, mais il se voyait sur chaque dessin où
            # l'on travaille exprès hors des valences usuelles — une forme limite, un intermédiaire
            # — et un repère qu'on ne veut plus voir est un repère qui encombre.
            self._valence_odds = []
            self._valence_rect = None
            return
        try:
            odds = V.check(self.mol)
        except Exception:
            self._valence_odds = []
            self._valence_rect = None
            return
        self._valence_odds = odds
        if not odds:
            self._valence_rect = None
            return
        # UN HALO, PAS UN CERCLE EN POINTILLÉ.
        #
        # Le trait orange épais en pointillé se lisait comme une faute à corriger alors qu'il ne
        # signale qu'un écart peut-être voulu, et il coupait les liaisons qui passent sous l'atome.
        # Un halo mince et translucide se voit sans crier, et laisse le dessin intact.
        drawn = set(self._drawn())
        p.setBrush(Qt.NoBrush)
        for o in odds:
            if o.index in drawn and o.index < len(self.mol.atoms):
                a = self.mol.atoms[o.index]
                x, y = self._s(a.u, a.v)
                p.setPen(QPen(QColor(226, 142, 24, 46), 4.0))
                p.drawEllipse(QPointF(x, y), 13.0, 13.0)
                p.setPen(QPen(QColor(226, 142, 24, 120), 1.0))
                p.drawEllipse(QPointF(x, y), 13.0, 13.0)
        # Pictogramme en haut à droite
        side = 26.0
        rect = QRectF(self.width() - side - 14, self.top.height() + 10, side, side)
        self._valence_rect = rect
        tri = QPolygonF([QPointF(rect.center().x(), rect.top() + 2),
                         QPointF(rect.right() - 1, rect.bottom() - 3),
                         QPointF(rect.left() + 1, rect.bottom() - 3)])
        p.setBrush(QColor(255, 198, 60))
        p.setPen(QPen(QColor(150, 104, 10), 1.6))
        p.drawPolygon(tri)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(90, 62, 6)))
        f = QFont(self.font().family(), 11, QFont.Bold)
        p.setFont(f)
        p.drawText(QRectF(rect.left(), rect.top() + 7, rect.width(), rect.height() - 7),
                   Qt.AlignHCenter | Qt.AlignVCenter, "!")
        if len(odds) > 1:
            p.setFont(QFont(self.font().family(), 7, QFont.Bold))
            p.setPen(QPen(QColor(120, 80, 8)))
            p.drawText(QRectF(rect.left() - 14, rect.top() + 2, 14, 14), Qt.AlignRight, str(len(odds)))
        self.setToolTip(V.summary(odds))

    def _draw_stereo(self, p):
        m = self.mol
        at, bd, undef = (list(self._stereo) + [set()])[:3]
        # `_drawn` était une variable LOCALE de paintEvent, lue ici comme si elle était globale : la
        # moindre configuration à afficher levait un NameError. Le défaut dormait parce que les
        # dictionnaires étaient toujours vides — une molécule dessinée à plat n'a pas de R/S à montrer.
        drawn = set(self._drawn())
        p.setFont(QFont(self.font().family(), 10, QFont.Bold))
        p.setPen(QColor(20, 110, 60))
        for i, c in at.items():
            if i in drawn and i < len(m.atoms):
                x, y = self._s(m.atoms[i].u, m.atoms[i].v)
                p.drawText(QPointF(x - 22, y - 12), f"({c})")
        for (a, b), c in bd.items():
            if a < len(m.atoms) and b < len(m.atoms):
                A, B = m.atoms[a], m.atoms[b]
                x, y = self._s((A.u + B.u) / 2, (A.v + B.v) / 2)
                p.drawText(QPointF(x + 6, y - 8), f"({c})")
        # ---- Centres asymétriques SANS configuration précisée.
        #
        # Sans eux, rien ne s'affichait sur une molécule pourtant pleine de carbones asymétriques, et
        # l'on croyait la fonction en panne. Un « ? » dit la différence entre « aucun centre » et
        # « centre non précisé » — et c'est le second qu'il faut corriger, en traçant une liaison en coin.
        p.setPen(QColor(200, 120, 10))
        for i in undef:
            if i in drawn and i < len(m.atoms):
                x, y = self._s(m.atoms[i].u, m.atoms[i].v)
                p.drawText(QPointF(x - 22, y - 12), "(?)")
        if undef:
            p.setFont(QFont(self.font().family(), 9))
            p.drawText(QPointF(10, self.height() - 10),
                       _tr("%d centre(s) asymétrique(s) sans configuration précisée : trace une "
                           "liaison en coin pour choisir l'énantiomère.") % len(undef))

    def _draw_shapes(self, p):
        for sh in self.mol.shapes:
            col = QColor(*(sh.get("color") or (0, 0, 0)))
            if sh["type"] == "arrow":
                draw_arrow(p, sh["kind"], QPointF(*self._s(*sh["p1"])), QPointF(*self._s(*sh["p2"])), col, 2.0)
            elif sh["type"] == "text":
                p.setPen(col)
                f = QFont(self.font_family or self.font().family())
                f.setPixelSize(int(max(14, self.scale * 0.8)))
                p.setFont(f)
                x, y = self._s(*sh["p"])
                p.drawText(QRectF(x - 60, y - 16, 120, 32), Qt.AlignCenter, sh["txt"])
            elif sh["type"] == "stroke":
                p.setPen(QPen(col, sh.get("w", 2.5), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                pts = [QPointF(*self._s(*q)) for q in sh["pts"]]
                for a_, c_ in zip(pts[:-1], pts[1:]):
                    p.drawLine(a_, c_)
        sh = self.sel_shape
        if sh is not None and sh in self.mol.shapes:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(42, 109, 244), 1.5, Qt.DashLine))
            if sh["type"] == "arrow":
                hd = self._handles(sh)
                p.drawLine(QPointF(*hd["p1"]), QPointF(*hd["p2"]))
                for k in ("p1", "p2"):
                    p.setBrush(QColor("white"))
                    p.setPen(QPen(QColor(42, 109, 244), 1.5))
                    p.drawRect(QRectF(hd[k][0] - 4, hd[k][1] - 4, 8, 8))
                rx, ry = hd["rot"]
                p.setBrush(QColor("white"))
                p.drawEllipse(QPointF(rx, ry), 8, 8)
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(rx - 4.5, ry - 4.5, 9, 9), 40 * 16, 270 * 16)     # petite flèche circulaire
                p.drawLine(QPointF(rx + 3.2, ry - 3.2), QPointF(rx + 6, ry - 0.5))
                p.drawLine(QPointF(rx + 3.2, ry - 3.2), QPointF(rx + 0.5, ry - 6))
            else:
                x0, y0, x1, y1 = self._shape_bbox(sh)
                p.drawRect(QRectF(x0 - 5, y0 - 5, x1 - x0 + 10, y1 - y0 + 10))
        if self._drag == "arrow" and self._preview:
            draw_arrow(p, self.tool[6:], QPointF(*self._preview[0]), QPointF(*self._preview[1]), QColor(230, 140, 0), 2.0)
        if self._drag == "brush" and self._stroke:
            p.setPen(QPen(QColor(*(self.cur_color or (0, 0, 0))), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            pts = [QPointF(*self._s(*q)) for q in self._stroke]
            for a_, c_ in zip(pts[:-1], pts[1:]):
                p.drawLine(a_, c_)

    def _end_gap(self, i, labels):
        return 11.0 if labels.get(i) else 0.0

    def _bond_color(self, b):
        fl = self.mol.flag_atoms
        if b.a in fl and b.b in fl:
            return QColor(215, 30, 30)
        A, B = self.mol.atoms[b.a], self.mol.atoms[b.b]
        c = A.color if A.color == B.color else None
        return QColor(*(c or (0, 0, 0)))

    def _draw_bond(self, p, b, labels):
        m = self.mol
        A, B = m.atoms[b.a], m.atoms[b.b]
        x1, y1 = self._s(A.u, A.v)
        x2, y2 = self._s(B.u, B.v)
        d = np.array([x2 - x1, y2 - y1])
        L = float(np.hypot(*d))
        if L < 2:
            return
        u = d / L
        n = np.array([-u[1], u[0]])
        g1, g2 = self._end_gap(b.a, labels), self._end_gap(b.b, labels)
        P1 = np.array([x1, y1]) + u * g1
        P2 = np.array([x2, y2]) - u * g2
        col = self._bond_color(b)
        lw = b.lw or 2.0
        p.setPen(QPen(col, lw, Qt.SolidLine, Qt.RoundCap))
        if b.stereo == 1:
            w = 4.5
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(*P1), QPointF(*(P2 + n * w)), QPointF(*(P2 - n * w))]))
            return
        if b.stereo == 2:
            for k in range(1, 8):
                t = k / 8.0
                c = P1 + (P2 - P1) * t
                w = 4.5 * t
                p.drawLine(QPointF(*(c + n * w)), QPointF(*(c - n * w)))
            return
        if b.order == 1:
            p.drawLine(QPointF(*P1), QPointF(*P2))
        elif b.order == 2:
            side = self._side(b)
            if side == 0:
                for s in (-3.2, 3.2):
                    p.drawLine(QPointF(*(P1 + n * s)), QPointF(*(P2 + n * s)))
            else:
                p.drawLine(QPointF(*P1), QPointF(*P2))
                off = n * 6.5 * (-side)
                sh = (P2 - P1) * 0.12 if not labels.get(b.a) and not labels.get(b.b) else 0
                p.drawLine(QPointF(*(P1 + off + (sh if not labels.get(b.a) else 0))),
                           QPointF(*(P2 + off - (sh if not labels.get(b.b) else 0))))
        else:
            p.drawLine(QPointF(*P1), QPointF(*P2))
            for s in (-5.5, 5.5):
                p.drawLine(QPointF(*(P1 + n * s)), QPointF(*(P2 + n * s)))

    def _side(self, b):
        m = self.mol
        A, B = m.atoms[b.a], m.atoms[b.b]
        dx, dy = B.u - A.u, B.v - A.v
        nrm = (-dy, dx)
        tot = 0.0
        for end in (b.a, b.b):
            for j in m.neighbors(end):
                if j in (b.a, b.b) or m.atoms[j].el == "H":
                    continue
                o = m.atoms[j]
                tot += (o.u - A.u) * nrm[0] + (o.v - A.v) * nrm[1]
        if abs(tot) < 1e-6:
            return 0
        return 1 if tot > 0 else -1

    # ------------------------------------------------------------ picking
    def _pick_atom(self, x, y, r=13):
        best, bd = None, r
        for i in self._drawn():
            a = self.mol.atoms[i]
            sx, sy = self._s(a.u, a.v)
            d = math.hypot(sx - x, sy - y)
            if d < bd:
                best, bd = i, d
        return best

    def _pick_bond(self, x, y):
        best, bd = None, 6.0
        vis = set(self._drawn())
        for b in self.mol.bonds:
            A, B = self.mol.atoms[b.a], self.mol.atoms[b.b]
            if (A.el == "H" and b.a not in vis) or (B.el == "H" and b.b not in vis):
                continue
            a = np.array(self._s(A.u, A.v))
            c = np.array(self._s(B.u, B.v))
            d = c - a
            L2 = float(d @ d)
            t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, float(((np.array([x, y]) - a) @ d) / L2)))
            dist = float(np.hypot(*(a + t * d - np.array([x, y]))))
            if dist < bd:
                best, bd = b, dist
        return best

    def _handles(self, sh):
        """Positions écran des poignées d'une flèche : extrémités et cercle de rotation (perpendiculaire au milieu)."""
        x1, y1 = self._s(*sh["p1"])
        x2, y2 = self._s(*sh["p2"])
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        L = math.hypot(x2 - x1, y2 - y1) or 1.0
        nx, ny = (y2 - y1) / L, -(x2 - x1) / L
        return {"p1": (x1, y1), "p2": (x2, y2), "rot": (mx + nx * 26, my + ny * 26)}

    def _shape_bbox(self, sh):
        if sh["type"] == "text":
            x, y = self._s(*sh["p"])
            return x - 20, y - 14, x + 20, y + 14
        pts = [self._s(*q) for q in sh["pts"]]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def _hit_handle(self, x, y):
        sh = self.sel_shape
        if sh is None or sh not in self.mol.shapes or sh["type"] != "arrow":
            return None
        for k, (hx, hy) in self._handles(sh).items():
            if math.hypot(hx - x, hy - y) <= 10:
                return k
        return None

    def _pick_info(self, x, y):
        for key, r in self._info_rects.items():
            if r.contains(x, y):
                return key
        return None

    def _pick_shape(self, x, y):
        best, bd = None, 8.0
        for sh in self.mol.shapes:
            if sh["type"] == "text":
                px, py = self._s(*sh["p"])
                d = math.hypot(px - x, py - y) - 8
            else:
                pts = [sh["p1"], sh["p2"]] if sh["type"] == "arrow" else sh["pts"]
                d = 1e9
                S = [np.array(self._s(*q)) for q in pts]
                for a_, c_ in zip(S[:-1], S[1:]):
                    dd = c_ - a_
                    L2 = float(dd @ dd)
                    t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, float(((np.array([x, y]) - a_) @ dd) / L2)))
                    d = min(d, float(np.hypot(*(a_ + t * dd - np.array([x, y])))))
            if d < bd:
                best, bd = sh, d
        return best

    # ------------------------------------------------------------ utilitaires d'édition
    def _snap(self, src, x, y):
        """Position du nouvel atome tiré depuis `src`.

        Par défaut (bouton « A–A » vert) l'angle est ramené au multiple de 30° le plus proche et la
        longueur à la liaison type : c'est ce qui donne des structures régulières sans y penser. Bouton
        rouge : on prend exactement le point visé, angle et longueur libres, pour les cas où l'on a une
        géométrie précise en tête. La 3D n'est pas concernée — elle a ses propres longueurs.
        """
        a = self.mol.atoms[src]
        sx, sy = self._s(a.u, a.v)
        if not self.snap_bond:
            u, v = self._m(x, y)
            d = math.hypot(u - a.u, v - a.v)
            if d < 0.25 * BL:                 # trop court : on ne crée pas un atome collé au précédent
                ang = math.atan2(-(y - sy), x - sx)
                return a.u + 0.25 * BL * math.cos(ang), a.v + 0.25 * BL * math.sin(ang)
            return u, v
        ang = math.atan2(-(y - sy), x - sx)
        ang = round(ang / (math.pi / 6)) * (math.pi / 6)
        return a.u + BL * math.cos(ang), a.v + BL * math.sin(ang)

    def _pos3_for(self, u, v):
        m = self.mol
        if not m.atoms:
            return np.array([u, v, 0.0])
        c3 = m.center()
        heavy = [a for a in m.atoms if a.el != "H"]
        cu = sum(a.u for a in heavy) / max(len(heavy), 1)
        cv = sum(a.v for a in heavy) / max(len(heavy), 1)
        return np.array([c3[0] + (u - cu), c3[1] + (v - cv), c3[2]])

    def _commit(self, pre, relax3d=True):
        if getattr(self, "_pending_stereo", False):          # le coin/hachure modifié pilote la 3D
            self._pending_stereo = False
            self._stereo_to_3d()
            relax3d = False
        _, ids = pre
        if self.cur_color:
            for a in self.mol.atoms:
                if id(a) not in ids and a.el != "H":
                    a.color = self.cur_color
        finish_edit(self.mol, pre, layout2d=False, relax3d=relax3d)

    ORDER = {"draw": 1, "wedge": 1, "hash": 1}

    # ------------------------------------------------------------ souris
    def _draw_paste(self, p):
        """Aperçu du fragment en attente, accroché au curseur."""
        frag = getattr(self, "_paste", None)
        if not frag:
            return
        pos = self.mapFromGlobal(QCursor.pos())
        u0, v0 = self._m(pos.x(), pos.y())
        pts = [self._s(u0 + a["u"], v0 + a["v"]) for a in frag["atoms"]]
        p.save()
        p.setOpacity(0.65)
        pen = QPen(QColor(90, 180, 255), 2.0)
        p.setPen(pen)
        for b in frag["bonds"]:
            if b["a"] < len(pts) and b["b"] < len(pts):
                x1, y1 = pts[b["a"]]
                x2, y2 = pts[b["b"]]
                p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        p.setBrush(QColor(90, 180, 255))
        for (x, y), a in zip(pts, frag["atoms"]):
            if a["el"] != "H":
                p.drawEllipse(QPointF(x, y), 3.0, 3.0)
        p.restore()

    def mousePressEvent(self, e):
        x, y = e.position().x(), e.position().y()
        self.setFocus()
        # Un fragment en attente se pose au clic, avant toute autre interprétation du clic.
        if getattr(self, "_paste", None) is not None and e.button() == Qt.LeftButton:
            self._drop_paste(x, y)
            return
        self._last = (x, y)
        self._moved = False
        self._preview = None
        self._say = ""
        m = self.mol
        # L'OUTIL « IMAGE » EST LE SEUL À TOUCHER AUX IMAGES. Tous les autres outils gardent
        # exactement le comportement qu'ils avaient : aucun clic de dessin ne peut attraper une
        # image par mégarde, et le calque ne change rien tant qu'on ne l'a pas demandé.
        if self.tool == "image" and e.button() == Qt.LeftButton:
            if self._image_appui(x, y):
                return
        if e.button() == Qt.MiddleButton:
            self._drag = "pan"
            return
        if e.button() == Qt.RightButton:
            self._drag, self._rc = "pan", (x, y)
            return
        if e.button() != Qt.LeftButton:
            return
        t = self.tool
        if t in self.EDIT_TOOLS and self._locked():
            return
        ai = self._pick_atom(x, y)
        bi = self._pick_bond(x, y) if ai is None else None
        pre = pre_state(m)
        if t == "hand":
            if ai is not None:                               # la main déplace aussi un atome seul
                self._drag, self._move_atom, self._undo = "move1", ai, False
            else:
                self._drag = "pan"
        elif t == "pka":
            self._pka_click(x, y, ai)
        elif t == "select":
            hh = self._hit_handle(x, y) if ai is None else None
            if hh is not None:
                m.push_undo()
                self._drag = "shape_" + hh
            elif ai is None and self._pick_info(x, y) is not None:
                self.sel_info = self._pick_info(x, y)
                self.sel_shape = None
                self.selected = set()
                self._drag = "info"
            elif ai is None and bi is None and self._pick_shape(x, y) is not None:
                self.sel_shape = self._pick_shape(x, y)
                self.sel_info = None
                self.selected = set()
                m.push_undo()
                self._drag = "shape_move"
            elif ai is not None:
                self.sel_shape = self.sel_info = None
                if e.modifiers() & Qt.ShiftModifier:
                    self.selected ^= {ai}
                elif ai not in self.selected:
                    self.selected = {ai}
                self._drag, self._undo = "move", False
            else:
                if not (e.modifiers() & Qt.ShiftModifier):
                    self.selected = set()
                self.sel_shape = self.sel_info = None
                self._drag, self._band0, self._band1 = "band", (x, y), (x, y)
            self.update()
        elif t in self.ORDER:
            self._src, self._press_xy, self._pre = ai, (x, y), pre
            if ai is None and bi is not None:                       # clic sur une liaison
                m.push_undo()
                if t == "draw":
                    bi.order = bi.order % 3 + 1
                    bi.stereo = bi.sclick = 0
                else:                                    # 1er clic : pose ; 2e : inverse le sens ; 3e : retire
                    want = 1 if t == "wedge" else 2
                    if bi.stereo != want:
                        bi.stereo, bi.sclick = want, 1
                    elif bi.sclick == 1:
                        bi.a, bi.b, bi.sclick = bi.b, bi.a, 2
                    else:
                        bi.stereo = bi.sclick = 0
                    self._pending_stereo = True
                edit.adjust_hydrogens(m, [m.atoms[bi.a], m.atoms[bi.b]])
                self._commit(pre)
                return
            self._new_start = ai is None
            if ai is None:
                u, v = self._m(x, y)
                m.push_undo()
                a = edit.add_free_atom(m, self.element, self._pos3_for(u, v), u, v)
                self._src = m.atoms.index(a)
            self._drag = "bond"
            self._preview = [self._s(m.atoms[self._src].u, m.atoms[self._src].v)] * 2
        elif t == "erase":
            if ai is not None:
                m.push_undo()
                edit.delete_atoms(m, [ai])
                self._commit(pre)
            elif bi is not None:
                m.push_undo()
                edit.delete_bond(m, bi)
                self._commit(pre)
            else:
                sh = self._pick_shape(x, y)
                if sh is not None:
                    m.push_undo()
                    m.shapes.remove(sh)
                    m.changed("geom")
        elif t.startswith("r") and t[1:].isdigit() or t == "benz":
            m.push_undo()
            n, arom = (6, True) if t == "benz" else (int(t[1:]), False)
            u, v = self._m(x, y)
            if ai is not None:
                edit.add_ring(m, n, arom, anchor_atom=ai)
            elif bi is not None:
                edit.add_ring(m, n, arom, anchor_bond=bi)
            else:
                edit.add_ring(m, n, arom, at=(u, v))
            self._commit(pre)
        elif t in ("charge+", "charge-") and ai is not None:
            m.push_undo()
            edit.change_charge(m, ai, 1 if t == "charge+" else -1)
            self._commit(pre, relax3d=False)
        elif t == "radical" and ai is not None:
            m.push_undo()
            a = m.atoms[ai]
            a.radical = (a.radical + 1) % 3
            edit.adjust_hydrogens(m, [a])
            self._commit(pre)
        elif t == "lp" and ai is not None:
            m.push_undo()
            m.atoms[ai].lp = (m.atoms[ai].lp + 1) % 5
            m.changed("geom")
        elif t == "brush":
            self._drag, self._stroke = "brush", [self._m(x, y)]
        elif t.startswith("arrow:"):
            self._drag, self._apress = "arrow", (x, y)
            self._preview = [(x, y), (x, y)]
        elif t == "text":
            m.push_undo()
            m.shapes.append({"type": "text", "txt": self.text_value, "p": self._m(x, y), "color": self.cur_color})
            m.changed("geom")

    # ---- images importées ----------------------------------------------------------------------
    def _image_appui(self, x, y) -> bool:
        """Appui de souris avec l'outil « image ». Rend vrai si l'image l'a pris en charge.

        L'ordre compte : une poignée d'abord, le corps de l'image ensuite. Les poignées sont
        posées SUR le bord, donc dans l'image : tester le corps en premier rendrait tout
        redimensionnement impossible.
        """
        self._img_depart = (x, y)
        nom = self.images.poignee_sous(x, y, self._s)
        if nom:
            self.images.commencer(nom, self.images.choisie)
            return True
        i = self.images.sous(*self._m(x, y))
        if i >= 0:
            self.images.choisie = i
            self.images.commencer("deplacer", i)
            self.update()
            return True
        # Clic dans le vide : on désélectionne, et le clic s'arrête là plutôt que d'aller dessiner.
        if self.images.choisie >= 0:
            self.images.choisie = -1
            self.update()
        return True

    def importer_image(self, chemin: str = "") -> bool:
        """Pose un PNG ou un JPEG sur la page. Sans chemin, demande le fichier."""
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from lilian.ui.images2d import FILTRE
        if not chemin:
            chemin, _ = QFileDialog.getOpenFileName(self, "Importer une image", "", FILTRE)
            if not chemin:
                return False
        # Au centre de ce qu'on regarde, et non à l'origine du monde : l'image doit arriver sous les
        # yeux, pas quelque part hors de l'écran.
        u, v = self._m(self.width() / 2, self.height() / 2)
        i = self.images.ajouter(chemin, u, v, largeur_monde=max(4.0, self.width() / self.scale * 0.5))
        if i is None:
            QMessageBox.warning(self, "Importer une image",
                                "Ce fichier n'a pas pu être lu comme une image PNG ou JPEG.")
            return False
        self.set_tool("image")
        self.update()
        return True

    def supprimer_image(self) -> bool:
        if self.images.retirer(self.images.choisie):
            self.update()
            return True
        return False

    def mouseMoveEvent(self, e):
        if getattr(self, "_paste", None) is not None:
            self.update()          # le fragment suit le curseur
        x, y = e.position().x(), e.position().y()
        m = self.mol
        if self.images.en_cours():
            u0, v0 = self._m(*self._img_depart)
            u1, v1 = self._m(x, y)
            self.images.avancer(u1 - u0, v1 - v0,
                                garder_rapport=bool(e.modifiers() & Qt.ShiftModifier))
            self._moved = True
            self.update()
            return
        if self.tool == "image" and self._drag is None:
            # Le curseur dit ce que la poignée va faire : sans cela, il faut deviner.
            nom = self.images.poignee_sous(x, y, self._s)
            from lilian.ui.images2d import CURSEURS
            self.setCursor(CURSEURS.get(nom, Qt.OpenHandCursor if
                                        self.images.sous(*self._m(x, y)) >= 0 else Qt.ArrowCursor))
        if self._drag is None:
            h = self._pick_atom(x, y)
            hb = self._pick_bond(x, y) if h is None else None
            hi = self._pick_info(x, y) if h is None else None
            hs = self._pick_shape(x, y) if (h is None and hb is None and hi is None) else None
            if (h != self._hover or hb is not self._hover_bond or hi != self._hover_info
                    or hs is not self._hover_shape):
                self._hover, self._hover_bond, self._hover_info, self._hover_shape = h, hb, hi, hs
                self.update()
            return
        dx, dy = x - self._last[0], y - self._last[1]
        self._last = (x, y)
        if abs(dx) + abs(dy) > 0:
            self._moved = True
        if self._drag == "pan":
            self.off += np.array([dx, dy])
        elif self._drag == "move":
            if not self._undo:
                m.push_undo()
                self._undo = True
            for i in self.selected:
                m.atoms[i].u += dx / self.scale
                m.atoms[i].v -= dy / self.scale
                for j in m.neighbors(i):
                    if m.atoms[j].el == "H":
                        m.atoms[j].u, m.atoms[j].v = m.atoms[i].u, m.atoms[i].v
            m.changed("geom")
        elif self._drag == "move1":
            if not self._undo:
                m.push_undo()
                self._undo = True
            i = self._move_atom
            m.atoms[i].u += dx / self.scale
            m.atoms[i].v -= dy / self.scale
            for j in m.neighbors(i):
                if m.atoms[j].el == "H":
                    m.atoms[j].u, m.atoms[j].v = m.atoms[i].u, m.atoms[i].v
            m.changed("geom")
        elif self._drag == "info":
            self.info_off[self.sel_info][0] += dx
            self.info_off[self.sel_info][1] += dy
        elif self._drag and self._drag.startswith("shape_"):
            sh = self.sel_shape
            kind = self._drag[6:]
            du, dv = dx / self.scale, -dy / self.scale
            if sh is not None and sh in m.shapes:
                if kind == "move":
                    if sh["type"] == "arrow":
                        sh["p1"] = (sh["p1"][0] + du, sh["p1"][1] + dv)
                        sh["p2"] = (sh["p2"][0] + du, sh["p2"][1] + dv)
                    elif sh["type"] == "text":
                        sh["p"] = (sh["p"][0] + du, sh["p"][1] + dv)
                    else:
                        sh["pts"] = [(q[0] + du, q[1] + dv) for q in sh["pts"]]
                elif kind in ("p1", "p2"):
                    sh[kind] = self._m(x, y)
                elif kind == "rot":
                    mx, my = (sh["p1"][0] + sh["p2"][0]) / 2, (sh["p1"][1] + sh["p2"][1]) / 2
                    L = math.hypot(sh["p2"][0] - sh["p1"][0], sh["p2"][1] - sh["p1"][1])
                    mu, mv = self._m(x, y)
                    # la poignée est à +90° (sens trigonométrique, repère du modèle) de la direction de la flèche
                    th = math.atan2(mv - my, mu - mx) - math.pi / 2
                    ux, uy = math.cos(th), math.sin(th)
                    sh["p1"] = (mx - ux * L / 2, my - uy * L / 2)
                    sh["p2"] = (mx + ux * L / 2, my + uy * L / 2)
        elif self._drag == "band":
            self._band1 = (x, y)
        elif self._drag == "bond":
            src = self._src
            tgt = self._pick_atom(x, y)
            a = m.atoms[src]
            p0 = self._s(a.u, a.v)
            if tgt is not None and tgt != src:
                t_ = m.atoms[tgt]
                self._preview = [p0, self._s(t_.u, t_.v)]
            else:
                u, v = self._snap(src, x, y)
                self._preview = [p0, self._s(u, v)]
        elif self._drag == "arrow":
            self._preview = [self._apress, (x, y)]
        elif self._drag == "brush":
            self._stroke.append(self._m(x, y))
        self.update()

    def mouseReleaseEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self.images.en_cours():
            self.images.finir()
            self._drag = None
            self.update()
            return
        mode, self._drag = self._drag, None
        m = self.mol
        if mode == "pan" and e.button() == Qt.RightButton and not self._moved:
            self._context_menu(e)
        elif mode == "band":
            x0, y0 = self._band0
            sel = set(self.selected) if (e.modifiers() & Qt.ShiftModifier) else set()
            for i in self._drawn():
                a = m.atoms[i]
                sx, sy = self._s(a.u, a.v)
                if min(x0, x) <= sx <= max(x0, x) and min(y0, y) <= sy <= max(y0, y):
                    sel.add(i)
            self.selected = sel
        elif mode == "bond":
            self._finish_bond(x, y)
        elif mode == "arrow":
            if math.hypot(x - self._apress[0], y - self._apress[1]) > 12:
                m.push_undo()
                m.shapes.append({"type": "arrow", "kind": self.tool[6:], "p1": self._m(*self._apress),
                                 "p2": self._m(x, y), "color": self.cur_color})
                m.changed("geom")
        elif mode == "brush":
            if len(self._stroke) > 1:
                m.push_undo()
                m.shapes.append({"type": "stroke", "pts": list(self._stroke), "color": self.cur_color, "w": 2.5})
                m.changed("geom")
            self._stroke = []
        self._preview = None
        self.update()

    def _finish_bond(self, x, y):
        m = self.mol
        pre = self._pre
        if not self._new_start:
            m.push_undo()
        # L'INDICE RETENU À L'APPUI PEUT ÊTRE PÉRIMÉ AU RELÂCHEMENT.
        #
        # Entre les deux, la molécule a pu changer — un réajustement des hydrogènes, une annulation
        # — et l'indice désigne alors un AUTRE atome, ou plus rien du tout. Lu sans précaution, il
        # levait un IndexError en plein geste, ou pire, posait la liaison sur le mauvais atome.
        if not (0 <= int(self._src) < len(m.atoms)):
            self._new_start = False
            self._commit(pre)
            return
        src_atom = m.atoms[self._src]
        moved = math.hypot(x - self._press_xy[0], y - self._press_xy[1]) > 8
        t = self.tool
        new_bond = None

        def i_src():
            """Position ACTUELLE de l'atome de départ, ou None s'il a disparu en cours de route.

            POURQUOI CETTE PRÉCAUTION. Poser une liaison déclenche le réajustement des hydrogènes,
            qui RETIRE les H devenus excédentaires. Quand le geste partait d'un hydrogène isolé et
            le rattachait à un atome déjà saturé — un azote auquel on veut une cinquième liaison —
            cet hydrogène était précisément celui que le réajustement supprimait. L'appel suivant à
            `index()` cherchait alors un atome absent de la liste et levait un ValueError en plein
            relâchement de la souris : le dessin était perdu et le geste semblait « refusé ».

            La position est donc redemandée après CHAQUE édition, jamais retenue d'avant.
            """
            try:
                return m.atoms.index(src_atom)
            except ValueError:
                return None

        depart = i_src()
        if depart is None:
            self._new_start = False
            self._commit(pre)
            return
        tgt = self._pick_atom(x, y) if moved else None
        if tgt is not None and m.atoms[tgt] is not src_atom:
            new_bond = edit.bond_atoms(m, depart, tgt, 1)
        elif moved:
            u, v = self._snap(depart, x, y)
            na = edit.attach_atom(m, depart, self.element, u, v, 1)
            apres = i_src()
            new_bond = None if apres is None else m.bond_between(apres, m.atoms.index(na))
        elif not self._new_start:
            # simple clic sur un atome : même élément -> on ajoute un substituant (CH3…) ; sinon on REMPLACE l'atome
            if src_atom.el == self.element:
                na = edit.attach_atom(m, depart, self.element, None, None, 1)
                apres = i_src()
                new_bond = None if apres is None else m.bond_between(apres, m.atoms.index(na))
            else:
                edit.set_element(m, depart, self.element)
        if new_bond is not None and t in ("wedge", "hash"):
            if m.atoms[new_bond.a] is not src_atom:
                new_bond.a, new_bond.b = new_bond.b, new_bond.a
            new_bond.stereo = 1 if t == "wedge" else 2
        self._new_start = False
        if t in ("wedge", "hash"):
            self._pending_stereo = True
        self._commit(pre)

    # ------------------------------------------------------------ pKa
    def _pick_h(self, x, y):
        if not self.show_h2d or self.mol.no_h:
            return None
        for (i, hj, hu, hv) in self._h_positions():
            sx, sy = self._s(hu, hv)
            if math.hypot(sx - x, sy - y) <= 11:
                return hj
        return None

    def _pka_click(self, x, y, ai):
        m = self.mol
        target = self._pick_h(x, y)
        if target is None:
            target = ai
        if target is None:
            return
        try:
            res = pkamod.estimate(m, target)
        except Exception as e:
            self.say("pKa : " + str(e)[:90])
            return
        owner = target if m.atoms[target].el != "H" else (m.neighbors(target) or [target])[0]
        m.push_undo()
        m.atoms[owner].note = pkamod.short(res)
        self._pka_atoms.append(m.atoms[owner])
        m.changed("geom")
        self.say(pkamod.describe(res))

    # ------------------------------------------------------------ clic droit : style
    def _context_menu(self, e):
        x, y = e.position().x(), e.position().y()
        m = self.mol
        ai = self._pick_atom(x, y)
        bi = self._pick_bond(x, y) if ai is None else None
        targets = set(self.selected)
        if ai is not None and ai not in targets:
            targets = {ai}
        menu = QMenu(self)
        a_size = menu.addAction("Taille de l'atome…")
        b_size = menu.addAction("Épaisseur de la liaison…")
        a_font = menu.addAction("Police…")
        a_reset = menu.addAction("Réinitialiser le style")
        menu.addSeparator()
        a_hh = menu.addAction("Écrire les H des hétéroatomes (O—H) plutôt que groupés (OH)")
        a_hh.setCheckable(True)
        a_hh.setChecked(self.write_hetero_h)
        menu.addSeparator()
        # ---- Forcer un hydrogène de plus.
        #
        # Le chercheur décide, le logiciel suit : si quelqu'un veut un azote à cinq liaisons, Lilian le
        # dessine. L'avertissement de valence le signalera, mais rien ne l'empêche.
        a_addh = menu.addAction("Ajouter un hydrogène (au-delà de la valence usuelle)")
        a_delh = menu.addAction("Retirer un hydrogène ajouté")
        a_addh.setEnabled(bool(targets))
        a_delh.setEnabled(any(int(getattr(m.atoms[i], "extra_h", 0) or 0) > 0
                              for i in targets if i < len(m.atoms)))
        menu.addSeparator()
        # ---- Aplatir la stéréochimie du dessin.
        #
        # Une liaison « orientée » est une liaison en coin ou en hachures : elle sort du plan de
        # la feuille vers le lecteur ou s'en éloigne. C'est ce qu'on veut aplatir quand on
        # reprend un dessin importé dont les coins sont faux ou surabondants.
        #
        # CE QUE CELA NE FAIT PAS, et qu'il serait tentant d'annoncer : cela ne rend PAS les
        # configurations indéterminées. Les étiquettes R/S et E/Z sont lues sur la GÉOMÉTRIE 3D,
        # que cette commande ne touche pas — elle n'agit que sur le dessin. Une alanine dont on
        # aplatit le coin reste un (S)-alanine, et l'étiquette continue de l'afficher. Promettre
        # l'inverse dans l'infobulle aurait été une faute : l'utilisateur aplatirait son dessin
        # en croyant avoir effacé une configuration qu'il a toujours.
        orientees = sum(1 for b in m.bonds if int(getattr(b, "stereo", 0) or 0) != 0)
        a_plat = menu.addAction(_tr("Remplacer toutes les liaisons orientées par des liaisons "
                                    "dans le plan"))
        # TOUJOURS ACTIVE, MÊME QUAND IL N'Y A RIEN À APLATIR.
        #
        # Elle était grisée quand le dessin ne contenait aucune liaison orientée. C'est logique
        # et c'est mauvais : l'utilisateur ne trouvait pas la commande et ne pouvait pas savoir
        # si elle manquait ou si elle était seulement inactive. Une commande grisée sans
        # explication se lit comme une commande absente. Elle reste donc cliquable et dit
        # combien de liaisons elle a changées — zéro compris, ce qui est une réponse.
        a_plat.setText(a_plat.text() + (_tr(" (%d)") % orientees if orientees else ""))
        a_plat.setToolTip(_tr("Les liaisons en coin et en hachures redeviennent des traits "
                              "ordinaires DANS LE DESSIN. La géométrie 3D n'est pas touchée : "
                              "les configurations R/S et E/Z, qui se lisent sur elle, restent "
                              "affichées."))
        menu.addSeparator()
        a_smi = menu.addAction("Copier le SMILES")
        a_notes = menu.addAction("Effacer les annotations (pKa…)")
        if not targets and bi is None:
            a_size.setEnabled(False)
        act = menu.exec(self.mapToGlobal(e.position().toPoint()))
        if act is None:
            return
        if act in (a_addh, a_delh):
            step = 1 if act is a_addh else -1
            for i in sorted(targets):
                if i < len(m.atoms):
                    a = m.atoms[i]
                    a.extra_h = max(0, int(getattr(a, "extra_h", 0) or 0) + step)
            edit.adjust_hydrogens(m)
            m.changed("topo", self)
            self.update()
            return
        if act is a_plat:
            m.push_undo()
            n = 0
            for b in m.bonds:
                if int(getattr(b, "stereo", 0) or 0) != 0:
                    b.stereo = 0
                    n += 1
            # « topo » et non « geom » : la stéréochimie fait partie de la structure, et c'est
            # ce genre de changement qui doit faire relire les configurations et l'aperçu 3D.
            m.changed("topo", self)
            self.say(_tr("%d liaison(s) orientée(s) remises dans le plan.") % n if n
                     else _tr("Aucune liaison orientée dans ce dessin."))
            self.update()
            return
        if act is a_hh:
            View2D.write_hetero_h = bool(act.isChecked())
            self._lone_key = None
            self.update()
            return
        if act is a_size and targets:
            v, ok = QInputDialog.getDouble(self, "Taille de l'atome", "Police (px) :", 14.0, 6.0, 60.0, 0)
            if ok:
                m.push_undo()
                for i in targets:
                    m.atoms[i].fs = v
        elif act is b_size:
            v, ok = QInputDialog.getDouble(self, "Épaisseur de la liaison", _tr("Épaisseur (px) :"), 2.0, 0.5, 12.0, 1)
            if ok:
                m.push_undo()
                if bi is not None:
                    bi.lw = v
                for b in m.bonds:
                    if b.a in targets and b.b in targets:
                        b.lw = v
        elif act is a_font:
            ok, f = QFontDialog.getFont(self.font(), self)
            if ok:
                self.font_family = f.family()
        elif act is a_reset:
            m.push_undo()
            for i in (targets or range(len(m.atoms))):
                m.atoms[i].fs, m.atoms[i].color = 0.0, None
            for b in m.bonds:
                b.lw = 0.0
        elif act is a_notes:
            m.push_undo()
            for a in m.atoms:
                a.note, a.note_color = "", None
        elif act is a_smi:
            try:
                QApplication.clipboard().setText(rb.smiles(m))
                self.say("SMILES copié.")
            except Exception as ex:
                self.say(_tr("SMILES indisponible :") + " " + str(ex)[:60])
        m.changed("geom")

    # ------------------------------------------------------------ molette, clavier
    def wheelEvent(self, e):
        from lilian.ui.zoom import delta_zoom
        f = 1.0015 ** delta_zoom(e)
        x, y = e.position().x(), e.position().y()
        new = max(8.0, min(150.0, self.scale * f))
        k = new / self.scale
        self.off = np.array([x, y]) + (self.off - np.array([x, y])) * k
        self.scale = new
        self.update()

    def _basculer_stereo(self, x: float, y: float) -> bool:
        """Bascule R/S ou E/Z si un descripteur est sous le curseur. Rend True si c'est fait."""
        if not (self.show_stereo and rb.HAS_RDKIT):
            return False
        at, bo, _flous = self._stereo if isinstance(self._stereo, tuple) else ({}, {}, set())
        if not at and not bo:
            return False
        m = self.mol
        # Le descripteur est écrit à côté de son atome : on accepte un clic dans ce voisinage.
        ai = self._pick_atom(x, y, 26)
        if ai is not None and ai in at:
            m.push_undo()
            if rb.basculer_centre(m, ai):
                m.changed("geom")
                self._stereo = rb.stereo_labels(m)
                self.update()
                return True
            return False
        for (a, b) in bo:
            if a >= len(m.atoms) or b >= len(m.atoms):
                continue
            ua, va = self._s(m.atoms[a].u, m.atoms[a].v)
            ub, vb = self._s(m.atoms[b].u, m.atoms[b].v)
            if (x - (ua + ub) / 2) ** 2 + (y - (va + vb) / 2) ** 2 <= 26 ** 2:
                m.push_undo()
                if rb.basculer_double_liaison(m, a, b):
                    m.changed("geom")
                    self._stereo = rb.stereo_labels(m)
                    self.update()
                    return True
                return False
        return False

    def mouseDoubleClickEvent(self, e):
        x, y = e.position().x(), e.position().y()
        # DOUBLE-CLIC SUR UN DESCRIPTEUR : on bascule la configuration.
        #
        # Quand le dessin donne l'énantiomère qu'on ne voulait pas, il fallait effacer la liaison en
        # coin et la redessiner dans l'autre sens, en espérant que la 3D suive. Un double-clic sur le
        # « R » ou le « Z » affiché bascule directement, et la 3D se met à jour puisque ce sont les
        # coordonnées qui changent.
        if self._basculer_stereo(x, y):
            return
        if self.tool == "select":
            ai = self._pick_atom(x, y, 20)
            if ai is None:                       # molécule la plus proche (rayon 60 px)
                best, bd = None, 60.0
                for i in self._drawn():
                    a = self.mol.atoms[i]
                    sx, sy = self._s(a.u, a.v)
                    d = math.hypot(sx - x, sy - y)
                    if d < bd:
                        best, bd = i, d
                ai = best
            if ai is not None:
                keep = set(self._drawn())
                self.selected = {i for i in self.mol.component(ai) if i in keep}
                self.update()
        elif self.tool == "hand":
            self.fit_view()

    def keyPressEvent(self, e):
        k = e.text().lower()
        m = self.mol
        ctrl = bool(e.modifiers() & Qt.ControlModifier)
        # L'OUTIL IMAGE PREND SES TOUCHES EN PREMIER, et seulement quand il est choisi : Suppr efface
        # l'image désignée, Ctrl+Z annule le geste sur l'image. Hors de cet outil, rien ne change.
        if self.tool == "image" and self.images.choisie >= 0:
            if e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
                self.supprimer_image()
                return
            if e.key() == Qt.Key_Z and ctrl:
                if self.images.annuler():
                    self.update()
                    return
            if e.key() in (Qt.Key_BracketRight,):
                self.images.devant(self.images.choisie)
                self.update()
                return
            if e.key() in (Qt.Key_BracketLeft,):
                self.images.derriere(self.images.choisie)
                self.update()
                return
        if e.key() == Qt.Key_A and ctrl:
            self.selected = set(self._drawn())
            self.update()
        elif e.key() == Qt.Key_C and ctrl:
            self.copy_selection()
        elif e.key() == Qt.Key_V and ctrl:
            self.start_paste()
        elif e.key() == Qt.Key_X and ctrl:
            if self.copy_selection():
                self._delete_selection()
        elif e.key() == Qt.Key_Escape and self._paste is not None:
            self._paste = None
            self.setMouseTracking(True)
            self.say("Collage annulé.")
            self.update()
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace) and m.locked and (self.selected or self._hover is not None or self._hover_bond is not None):
            self._locked()
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            pre = pre_state(m)
            info_key = self.sel_info or self._hover_info
            shape = self.sel_shape if self.sel_shape in m.shapes else self._hover_shape
            if self.selected:
                m.push_undo()
                edit.delete_atoms(m, sorted(self.selected))
                self.selected.clear()
                self._commit(pre)
            elif info_key is not None:                        # SMILES / propriétés : on les masque
                if info_key == "smiles":
                    self.show_smiles = False
                    self.b_smiles.setChecked(False)
                else:
                    self.show_props = False
                    self.b_logp.setChecked(False)
                self.sel_info = self._hover_info = None
                self._refresh_info()
            elif shape is not None and shape in m.shapes:
                m.push_undo()
                m.shapes.remove(shape)
                self.sel_shape = self._hover_shape = None
                m.changed("geom")
            elif self._hover is not None:                     # atome survolé : suppression directe
                m.push_undo()
                edit.delete_atoms(m, [self._hover])
                self._hover = None
                self._commit(pre)
            elif self._hover_bond is not None and self._hover_bond in m.bonds:
                m.push_undo()
                edit.delete_bond(m, self._hover_bond)
                self._hover_bond = None
                self._commit(pre)
        elif e.key() == Qt.Key_Escape:
            self.selected.clear()
            self.update()
        elif k in HOTKEYS and not (e.modifiers() & (Qt.ControlModifier | Qt.AltModifier)):
            el = HOTKEYS[k]
            if self._hover is not None and self._locked():
                return
            if self._hover is not None:
                pre = pre_state(m)
                m.push_undo()
                edit.set_element(m, self._hover, el)
                self._commit(pre)
            else:
                self.choose_element(el)
        else:
            super().keyPressEvent(e)
