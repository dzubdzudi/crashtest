"""Fenêtre « AIR » : choisir des molécules de l'air à poser sur le dessin, ou toutes les ajouter d'un coup.

Chaque ligne indique la proportion dans l'air sec au niveau de la mer, et dit clairement « variable » pour les
espèces dont la teneur dépend du lieu et du moment (eau, ozone, NO₂, SO₂, NH₃) : donner un chiffre fixe pour
celles-là serait faux. Les cinq constituants majeurs sont cochés au départ.
"""
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from lilian.chem.air import AIR, AirSpecies


class AirDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Molécules de l'air")
        self.resize(430, 520)
        self.chosen: List[AirSpecies] = []
        v = QVBoxLayout(self)
        head = QLabel("Chaque molécule cochée est ajoutée <b>en un seul exemplaire</b>, posée à côté du dessin "
                      "existant sans rien recouvrir.")
        head.setWordWrap(True)
        v.addWidget(head)

        inner = QWidget()
        iv = QVBoxLayout(inner)
        iv.setSpacing(2)
        self.boxes = []
        for sp in AIR:
            cb = QCheckBox("%s — %s" % (sp.formula, sp.name))
            cb.setChecked(sp.major)
            lab = QLabel(sp.amount)
            lab.setStyleSheet("color:#555;")
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(cb, 1)
            row.addWidget(lab, 0, Qt.AlignRight)
            w = QWidget()
            w.setLayout(row)
            iv.addWidget(w)
            self.boxes.append((cb, sp))
        iv.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(inner)
        v.addWidget(sc, 1)

        note = QLabel("Proportions de l'air sec au niveau de la mer (ordres de grandeur). CO₂ et CH₄ augmentent "
                      "d'année en année ; les espèces notées « variable » dépendent du lieu et de la météo.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#555;font-size:11px;")
        v.addWidget(note)

        row = QHBoxLayout()
        b_all = QPushButton("Tout cocher")
        b_all.clicked.connect(lambda: [cb.setChecked(True) for cb, _ in self.boxes])
        b_none = QPushButton("Tout décocher")
        b_none.clicked.connect(lambda: [cb.setChecked(False) for cb, _ in self.boxes])
        row.addWidget(b_all)
        row.addWidget(b_none)
        row.addStretch(1)
        v.addLayout(row)

        row2 = QHBoxLayout()
        b_add_all = QPushButton("Ajouter tout (add all)")
        b_add_all.setStyleSheet("QPushButton{background:#2f6fd0;color:white;font-weight:bold;padding:6px 12px;}")
        b_add_all.clicked.connect(self._all)
        b_ok = QPushButton("Ajouter la sélection")
        b_ok.clicked.connect(self._selection)
        b_cancel = QPushButton("Annuler")
        b_cancel.clicked.connect(self.reject)
        row2.addWidget(b_add_all)
        row2.addWidget(b_ok)
        row2.addStretch(1)
        row2.addWidget(b_cancel)
        v.addLayout(row2)

    def _all(self):
        self.chosen = list(AIR)
        self.accept()

    def _selection(self):
        self.chosen = [sp for cb, sp in self.boxes if cb.isChecked()]
        self.accept()
