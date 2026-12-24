"""Coloration des atomes : la sélection, ou tous les atomes d'un élément.

Deux besoins différents, d'où deux boutons et non une case à cocher :

* **ces atomes-là** — on a sélectionné trois carbones d'un cycle et on veut les distinguer. La couleur est
  posée sur ces atomes précis (`Atom.col3`) et ne concerne personne d'autre.
* **tous les atomes de cet élément** — « mets-moi tous les carbones en cyan ». La couleur va dans la palette
  active, donc la vue 3D, le ruban et les exports suivent, y compris pour les atomes dessinés plus tard.

Un troisième bouton rend aux atomes leur couleur d'élément, parce qu'une coloration qu'on ne peut pas
défaire est un piège.
"""
from typing import List, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QHBoxLayout,
                               QLabel, QPushButton, QRadioButton, QVBoxLayout)

from lilian.chem import elements as E

def _tr(s: str) -> str:
    """Traduit une chaîne de FORMAT avant que `%` ne la remplisse : le texte
    rempli est différent à chaque appel et ne peut pas figurer au dictionnaire."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



class ColorsDialog(QDialog):
    def __init__(self, parent, mol, selected: Sequence[int]):
        super().__init__(parent)
        self.setWindowTitle("Couleurs des atomes")
        self.mol = mol
        self.sel: List[int] = [i for i in selected if 0 <= i < len(mol.atoms)]
        self.color = QColor(0, 200, 255)
        v = QVBoxLayout(self)

        els = sorted({a.el for a in mol.atoms})
        sel_els = sorted({mol.atoms[i].el for i in self.sel})
        v.addWidget(QLabel(_tr("<b>%d atom(s) selected</b>") % len(self.sel)
                           + ((" — " + ", ".join(sel_els)) if sel_els else "")))

        row = QHBoxLayout()
        self.swatch = QPushButton("Choisir la couleur…")
        self.swatch.clicked.connect(self._pick)
        row.addWidget(self.swatch)
        v.addLayout(row)
        self._paint_swatch()

        self.r_sel = QRadioButton("Colorer seulement les atomes sélectionnés")
        self.r_el = QRadioButton("Colorer tous les atomes d'un élément :")
        self.r_sel.setChecked(bool(self.sel))
        self.r_el.setChecked(not self.sel)
        self.r_sel.setEnabled(bool(self.sel))
        g = QButtonGroup(self)
        g.addButton(self.r_sel)
        g.addButton(self.r_el)
        v.addWidget(self.r_sel)
        row2 = QHBoxLayout()
        row2.addWidget(self.r_el)
        self.el_pick = QComboBox()
        self.el_pick.addItems(els or ["C"])
        if sel_els:
            k = self.el_pick.findText(sel_els[0])
            if k >= 0:
                self.el_pick.setCurrentIndex(k)
        row2.addWidget(self.el_pick)
        row2.addStretch()
        v.addLayout(row2)

        v.addWidget(QLabel("<i>Colorer un élément agit aussi sur les atomes dessinés plus tard, et sur les "
                           "images et modèles 3D exportés.</i>"))

        b_reset = QPushButton("Rendre leur couleur d'élément aux atomes sélectionnés")
        b_reset.clicked.connect(self._reset_sel)
        b_reset.setEnabled(bool(self.sel))
        v.addWidget(b_reset)
        b_reset_all = QPushButton("Tout remettre à la palette (annule toutes les colorations)")
        b_reset_all.clicked.connect(self._reset_all)
        v.addWidget(b_reset_all)

        bb = QDialogButtonBox(QDialogButtonBox.Apply | QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Apply).setText("Appliquer")
        bb.button(QDialogButtonBox.Close).setText("Fermer")
        bb.button(QDialogButtonBox.Apply).clicked.connect(self._apply)
        bb.button(QDialogButtonBox.Close).clicked.connect(self.accept)
        v.addWidget(bb)

    # ------------------------------------------------------------------ actions
    def _paint_swatch(self):
        c = self.color
        dark = (c.red() * 0.299 + c.green() * 0.587 + c.blue() * 0.114) < 140
        self.swatch.setStyleSheet("QPushButton{background:%s;color:%s;padding:6px 14px;border-radius:5px;"
                                  "border:1px solid #777}" % (c.name(), "#fff" if dark else "#111"))
        self.swatch.setText(_tr("Couleur : %s") % c.name().upper())

    def _pick(self):
        c = QColorDialog.getColor(self.color, self, "Couleur des atomes")
        if c.isValid():
            self.color = c
            self._paint_swatch()

    def _apply(self):
        rgb = (self.color.red(), self.color.green(), self.color.blue())
        if self.r_sel.isChecked() and self.sel:
            self.mol.push_undo()
            for i in self.sel:
                self.mol.atoms[i].col3 = rgb
        else:
            el = self.el_pick.currentText()
            E.COLORS[el] = rgb
            E.PALETTES.setdefault("Personnalisée", {})[el] = rgb
            # Un atome peint individuellement garderait sa couleur et masquerait le changement d'élément :
            # on lui rend donc sa couleur d'élément.
            for a in self.mol.atoms:
                if a.el == el:
                    a.col3 = None
        self.mol.changed("geom")
        if self.parent() is not None:
            self.parent().update()

    def _reset_sel(self):
        self.mol.push_undo()
        for i in self.sel:
            self.mol.atoms[i].col3 = None
        self.mol.changed("geom")
        if self.parent() is not None:
            self.parent().update()

    def _reset_all(self):
        self.mol.push_undo()
        for a in self.mol.atoms:
            a.col3 = None
        E.set_palette("Classique (CPK/Jmol)")
        self.mol.changed("geom")
        if self.parent() is not None:
            self.parent().update()
