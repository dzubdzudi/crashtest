"""Fenêtre « BIO » : une seule porte d'entrée vers toutes les structures biologiques.

Un arbre à deux niveaux (catégorie → sous-groupe → molécule) qu'on déplie, un champ de recherche qui
filtre tout l'arbre, et deux façons d'ajouter : double-clic sur une molécule, ou sélection (plusieurs à la
souris ou au clavier) puis Entrée.

Les configurateurs ne sont pas des onglets à part : chaque catégorie qui en a un l'affiche sous son arbre,
replié, et il n'apparaît que quand cette catégorie est celle qu'on regarde. Un peptide se configure donc
dans « Acides aminés », une séquence dans « Acides nucléiques », et ainsi de suite.
"""
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QGroupBox,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                               QRadioButton, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from lilian.chem import library as LIB

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception levée par la bibliothèque.

    Les messages de `lilian.chem.library` sont écrits en français (« Lettre(s) impossible(s) en
    %s : %s ») : affichés bruts, ils traversaient l'interface anglaise sans être traduits.
    """
    return _tr(str(e))


def _tr(s: str) -> str:
    """Traduit une chaîne de FORMAT avant que `%` ne la remplisse : le texte
    rempli est différent à chaque appel et ne peut pas figurer au dictionnaire."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


ROLE = Qt.UserRole + 1


class _Peptide(QWidget):
    """Configurateur de peptide : code à une lettre ou à trois lettres, au choix."""

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        row = QHBoxLayout()
        self.one = QRadioButton("Code à une lettre (ACDEFG…)")
        self.three = QRadioButton("Code à trois lettres (Ala-Cys-Asp…)")
        self.one.setChecked(True)
        row.addWidget(self.one)
        row.addWidget(self.three)
        row.addStretch()
        v.addLayout(row)
        self.seq = QPlainTextEdit("ACDEFG")
        self.seq.setMaximumHeight(64)
        self.seq.setToolTip("Séquence écrite de l'extrémité N vers l'extrémité C. En code à trois lettres, "
                            "les résidus peuvent être séparés par un tiret, une virgule ou une espace.")
        v.addWidget(self.seq)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel(_tr("Extrémité N :")))
        self.capn = QComboBox()
        self.capn.addItem(_tr("amine libre (H₂N–)"), "")
        self.capn.addItem(_tr("N-acétylée (Ac–)"), "acetyl")
        row2.addWidget(self.capn)
        row2.addWidget(QLabel(_tr("Extrémité C :")))
        self.capc = QComboBox()
        self.capc.addItem(_tr("acide libre (–COOH)"), "")
        self.capc.addItem(_tr("amide (–CONH₂)"), "amide")
        self.capc.addItem(_tr("ester méthylique (–COOCH₃)"), "methyl")
        row2.addWidget(self.capc)
        row2.addStretch()
        v.addLayout(row2)
        self.preview = QLabel("")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#9AA3B2")
        v.addWidget(self.preview)
        self.seq.textChanged.connect(self._update)
        self.one.toggled.connect(self._update)
        self.capn.currentIndexChanged.connect(self._update)
        self.capc.currentIndexChanged.connect(self._update)
        self._update()

    def _update(self):
        try:
            smi, name = self.build()
            n = len(LIB.parse_sequence(self.seq.toPlainText(), self.three.isChecked()))
            self.preview.setText(_tr("<b>%s</b> — %d résidu(s)<br><code>%s</code>")
                                 % (_tr(name), n, smi if len(smi) < 420 else smi[:420] + "…"))
        except ValueError as e:
            self.preview.setText("<span style='color:#FF8A80'>%s</span>" % tr_erreur(e))

    def build(self) -> Tuple[str, str]:
        return LIB.peptide_smiles(self.seq.toPlainText(), self.three.isChecked(),
                                  self.capn.currentData(), self.capc.currentData())


class _Fatty(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        g = QGridLayout(self)
        g.addWidget(QLabel(_tr("Carbones :")), 0, 0)
        self.nc = QSpinBox()
        self.nc.setRange(2, 40)
        self.nc.setValue(18)
        g.addWidget(self.nc, 0, 1)
        g.addWidget(QLabel(_tr("Insaturations :")), 0, 2)
        self.nd = QSpinBox()
        self.nd.setRange(0, 8)
        self.nd.setValue(1)
        g.addWidget(self.nd, 0, 3)
        g.addWidget(QLabel("Série ω :"), 1, 0)
        self.om = QComboBox()
        for k in (3, 5, 6, 7, 9, 11):
            self.om.addItem("ω-%d" % k, k)
        self.om.setCurrentIndex(4)
        g.addWidget(self.om, 1, 1)
        self.cis = QRadioButton("cis (Z)")
        self.trans = QRadioButton("trans (E)")
        self.cis.setChecked(True)
        g.addWidget(self.cis, 1, 2)
        g.addWidget(self.trans, 1, 3)
        self.meth = QCheckBox(_tr("Insaturations espacées de 3 carbones (acides gras naturels)"))
        self.meth.setChecked(True)
        g.addWidget(self.meth, 2, 0, 1, 4)
        self.preview = QLabel("")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#9AA3B2")
        g.addWidget(self.preview, 3, 0, 1, 4)
        for w in (self.nc, self.nd):
            w.valueChanged.connect(self._update)
        self.om.currentIndexChanged.connect(self._update)
        self.cis.toggled.connect(self._update)
        self.meth.toggled.connect(self._update)
        self._update()

    def _update(self):
        try:
            smi, name = self.build()
            self.preview.setText("<b>%s</b><br><code>%s</code>" % (_tr(name), smi))
        except ValueError as e:
            self.preview.setText("<span style='color:#FF8A80'>%s</span>" % tr_erreur(e))

    def build(self) -> Tuple[str, str]:
        return LIB.fatty_acid_smiles(self.nc.value(), self.nd.value(), self.om.currentData(),
                                     self.cis.isChecked(), self.meth.isChecked())


class _Nucleic(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        row = QHBoxLayout()
        self.dna = QRadioButton(_tr("ADN (A, T, G, C)"))
        self.rna = QRadioButton(_tr("ARN (A, U, G, C)"))
        self.dna.setChecked(True)
        row.addWidget(self.dna)
        row.addWidget(self.rna)
        row.addStretch()
        v.addLayout(row)
        self.seq = QPlainTextEdit("ATGC")
        self.seq.setMaximumHeight(60)
        self.seq.setToolTip("Séquence écrite 5' → 3'.")
        v.addWidget(self.seq)
        self.preview = QLabel("")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#9AA3B2")
        v.addWidget(self.preview)
        self.seq.textChanged.connect(self._update)
        self.dna.toggled.connect(self._update)
        self._update()

    def _update(self):
        try:
            smi, name = self.build()
            self.preview.setText("<b>%s</b><br><code>%s</code>"
                                 % (_tr(name), smi if len(smi) < 420 else smi[:420] + "…"))
        except ValueError as e:
            self.preview.setText("<span style='color:#FF8A80'>%s</span>" % tr_erreur(e))

    def build(self) -> Tuple[str, str]:
        return LIB.nucleic_smiles(self.seq.toPlainText(), self.dna.isChecked())


class _Sugar(QWidget):
    """Configurateur de sucre : squelette, puis substituant en C2 et en C6."""

    def __init__(self, parent=None):
        super().__init__(parent)
        g = QGridLayout(self)
        g.addWidget(QLabel(_tr("Squelette :")), 0, 0)
        self.base = QComboBox()
        for name in LIB.SUGAR_BASES:
            self.base.addItem(_tr(name), name)
        g.addWidget(self.base, 0, 1)
        g.addWidget(QLabel(_tr("Position 2 :")), 1, 0)
        self.c2 = QComboBox()
        for label, key in LIB.SUGAR_C2.items():
            self.c2.addItem(_tr(label), key)
        g.addWidget(self.c2, 1, 1)
        g.addWidget(QLabel(_tr("Position 6 :")), 2, 0)
        self.c6 = QComboBox()
        for label, key in LIB.SUGAR_C6.items():
            self.c6.addItem(_tr(label), key)
        g.addWidget(self.c6, 2, 1)
        self.preview = QLabel("")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#9AA3B2")
        g.addWidget(self.preview, 3, 0, 1, 2)
        g.setColumnStretch(1, 1)
        for w in (self.base, self.c2, self.c6):
            w.currentIndexChanged.connect(self._update)
        self._update()

    def _update(self):
        try:
            smi, name = self.build()
            self.preview.setText("<b>%s</b><br><code>%s</code>" % (_tr(name), smi))
        except ValueError as e:
            self.preview.setText("<span style='color:#FF8A80'>%s</span>" % tr_erreur(e))

    def build(self) -> Tuple[str, str]:
        return LIB.sugar_smiles(self.base.currentData(), self.c6.currentData(), self.c2.currentData())


BUILDER_CLASSES = {"peptide": _Peptide, "fatty": _Fatty, "nucleic": _Nucleic, "sugar": _Sugar}
BUILDER_TITLES = {"peptide": "Configurer un peptide", "fatty": "Configurer un acide gras",
                  "nucleic": "Configurer une séquence d'ADN ou d'ARN", "sugar": "Configurer un sucre"}


class BioDialog(QDialog):
    """`chosen` : liste de (smiles, nom) à poser dans le dessin."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Structures biologiques"))
        self.resize(820, 680)
        self.chosen: List[Tuple[str, str]] = []
        v = QVBoxLayout(self)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher dans toutes les catégories (nom, code, remarque)…")
        self.search.textChanged.connect(self._filter)
        v.addWidget(self.search)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Structure", "Code"])
        self.tree.setColumnWidth(0, 520)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree.setAlternatingRowColors(True)
        self.tree.itemDoubleClicked.connect(self._double)
        self.tree.currentItemChanged.connect(lambda *_a: self._show_builder())
        bold = QFont()
        bold.setBold(True)
        # TOUT L'ARBRE PASSE PAR LE TRADUCTEUR : catégories, sous-catégories, noms ET notes.
        #
        # Il n'en traversait aucun. Les traductions existaient pourtant — « Acide muramique »,
        # « paroi bactérienne » et des dizaines d'autres sont au dictionnaire depuis longtemps —
        # mais personne ne les demandait : le catalogue posait les chaînes de la bibliothèque
        # telles quelles dans les éléments de l'arbre. C'est la même faute que « CAT ajouté au
        # dessin », sous une autre forme : une traduction écrite n'est pas une traduction
        # affichée, et seule l'interface construite dans la langue cible le montre.
        for cat, subs in LIB.TREE.items():
            top = QTreeWidgetItem([_tr(cat), ""])
            top.setFont(0, bold)
            top.setData(0, ROLE, ("cat", cat))
            n = 0
            for sub, frags in subs.items():
                if not frags:
                    continue
                node = QTreeWidgetItem([_tr(sub), "%d" % len(frags)])
                node.setData(0, ROLE, ("sub", cat))
                for f in frags:
                    etiquette = _tr(f.name) + (("   — " + _tr(f.note)) if f.note else "")
                    it = QTreeWidgetItem([etiquette, f.code])
                    it.setData(0, ROLE, ("frag", f))
                    it.setToolTip(0, f.smiles)
                    node.addChild(it)
                    n += 1
                top.addChild(node)
            top.setText(1, "%d" % n)
            self.tree.addTopLevelItem(top)
        v.addWidget(self.tree, 1)

        self.builders = {}
        self.boxes = {}
        for key, cls in BUILDER_CLASSES.items():
            box = QGroupBox(_tr(BUILDER_TITLES[key]))
            lay = QVBoxLayout(box)
            w = cls()
            lay.addWidget(w)
            box.hide()
            self.builders[key] = w
            self.boxes[key] = box
            v.addWidget(box)

        self.hint = QLabel("Double-clic sur une molécule pour l'ajouter, ou sélection (plusieurs possibles) "
                           "puis <b>Entrée</b>.")
        self.hint.setStyleSheet("color:#9AA3B2")
        v.addWidget(self.hint)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.b_ok = bb.button(QDialogButtonBox.Ok)
        self.b_ok.setText("Ajouter au dessin")
        self.b_ok.setDefault(False)
        self.b_ok.setAutoDefault(False)
        bb.button(QDialogButtonBox.Cancel).setText("Fermer")
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.tree.setFocus()

    # ------------------------------------------------------------------ arbre
    def _category_of(self, item) -> Optional[str]:
        while item is not None:
            d = item.data(0, ROLE)
            if d and d[0] in ("cat", "sub"):
                return d[1]
            if d and d[0] == "frag":
                item = item.parent()
                continue
            item = item.parent()
        return None

    def _show_builder(self):
        cat = self._category_of(self.tree.currentItem())
        key = LIB.BUILDERS.get(cat or "")
        for k, box in self.boxes.items():
            box.setVisible(k == key)

    def _filter(self, text: str):
        q = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            shown_top = False
            for j in range(top.childCount()):
                sub = top.child(j)
                shown_sub = False
                for k in range(sub.childCount()):
                    it = sub.child(k)
                    f = it.data(0, ROLE)[1]
                    hay = (f.name + " " + f.code + " " + f.note).lower()
                    hit = (not q) or (q in hay)
                    it.setHidden(not hit)
                    shown_sub |= hit
                sub.setHidden(not shown_sub)
                sub.setExpanded(bool(q) and shown_sub)
                shown_top |= shown_sub
            top.setHidden(not shown_top)
            top.setExpanded(bool(q) and shown_top)

    # ------------------------------------------------------------------ ajout
    def _selected_frags(self) -> List[Tuple[str, str]]:
        out = []
        for it in self.tree.selectedItems():
            d = it.data(0, ROLE)
            if d and d[0] == "frag":
                out.append((d[1].smiles, d[1].code or d[1].name))
        return out

    def _double(self, item, _col):
        d = item.data(0, ROLE)
        if d and d[0] == "frag":
            self.chosen = [(d[1].smiles, d[1].code or d[1].name)]
            self.accept()
        else:
            item.setExpanded(not item.isExpanded())

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._accept()
            return
        super().keyPressEvent(e)

    def _accept(self):
        got = self._selected_frags()
        if got:
            self.chosen = got
            self.accept()
            return
        # rien de coché dans l'arbre : on prend le configurateur visible, s'il y en a un
        for key, box in self.boxes.items():
            if box.isVisible():
                try:
                    smi, name = self.builders[key].build()
                except ValueError as exc:
                    QMessageBox.warning(self, "Configuration impossible", str(exc))
                    return
                self.chosen = [(smi, name)]
                self.accept()
                return
        QMessageBox.information(self, "Rien à ajouter",
                                "Choisis une molécule dans l'arbre, ou déplie une catégorie qui propose un "
                                "configurateur.")
