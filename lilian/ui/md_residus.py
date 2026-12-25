# -*- coding: utf-8 -*-
"""Que faire des résidus que le champ de force ne sait pas décrire.

Un champ de force protéique ne connaît que les acides aminés standards, quelques ions et l'eau. Dès
qu'une structure contient un cofacteur (hème, NADH), un sucre, un résidu modifié (phosphorylé,
méthylé) ou un ligand non paramétré, la construction du système s'arrête — et le message d'OpenMM ne
dit qu'une chose : « No template found ». Le chercheur voit son calcul échouer sans savoir sur quoi.

Cette fenêtre montre de quoi il s'agit — nom, chaîne, numéro, nombre d'atomes — et laisse DÉCIDER :
garder, ou retirer. Elle ne décide à la place de personne, car la bonne réponse dépend de la
question posée : un hème au cœur du site actif ne se retire pas, un glycérol de cristallisation posé
en surface n'a aucune raison de rester.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout,
                               QHeaderView, QLabel, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from lilian.traduction import tr_texte as _tr


class ResidusSansModele(QDialog):
    """Liste les résidus non couverts et recueille ceux que l'on veut retirer."""

    def __init__(self, parent, residus):
        super().__init__(parent)
        self.setWindowTitle(_tr("Résidus sans modèle dans le champ de force"))
        self.resize(640, 420)
        self._residus = list(residus or [])

        v = QVBoxLayout(self)
        self.intro = intro = QLabel(_tr(
            "Le champ de force n'a pas de modèle pour les résidus ci-dessous : le système ne peut pas "
            "être construit tel quel. Décidez pour chacun : le garder demande des paramètres que le "
            "champ de force ne fournit pas, le retirer l'efface du système simulé.\n\n"
            "Il n'y a pas de bonne réponse générale : un cofacteur dans le site actif doit être "
            "gardé et paramétré, un cryoprotecteur posé en surface se retire sans dommage."))
        intro.setWordWrap(True)
        v.addWidget(intro)

        self.table = QTableWidget(len(self._residus), 5, self)
        self.table.setHorizontalHeaderLabels([_tr("Retirer"), _tr("Résidu"), _tr("Chaîne"),
                                              _tr("Numéro"), _tr("Atomes")])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self._cases = []
        for i, r in enumerate(self._residus):
            case = QCheckBox()
            case.setToolTip(_tr("Coché : ce résidu est effacé du système avant la solvatation."))
            self._cases.append(case)
            # La case est centrée dans sa colonne : collée au bord gauche, on ne voit plus à quelle
            # ligne elle appartient dès que la fenêtre s'élargit.
            boite = QWidget()
            hb = QHBoxLayout(boite)
            hb.setContentsMargins(0, 0, 0, 0)
            hb.addStretch(1)
            hb.addWidget(case)
            hb.addStretch(1)
            self.table.setCellWidget(i, 0, boite)
            for col, texte in ((1, str(r.get("nom", "?"))),
                               (2, str(r.get("chaine", "") or "—")),
                               (3, str(r.get("numero", "") or "—")),
                               (4, str(r.get("atomes", "")))):
                it = QTableWidgetItem(texte)
                if col >= 2:
                    it.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(i, col, it)
        # AUCUNE LIGNE N'EST CHOISIE AU DÉPART. Qt surligne la première, ce qui désigne un résidu au
        # hasard comme s'il était celui à retirer — exactement la décision qu'on vient de rendre au
        # chercheur.
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)
        v.addWidget(self.table, 1)

        self.note = QLabel("")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        for c in self._cases:
            c.toggled.connect(self._resumer)
        self._resumer()

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        bb.button(QDialogButtonBox.Ok).setText(_tr("Appliquer et reconstruire"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def _resumer(self):
        n = sum(1 for c in self._cases if c.isChecked())
        if n == 0:
            self.note.setText(_tr(
                "Rien n'est retiré : la construction s'arrêtera de nouveau sur ces résidus, sauf si "
                "le champ de force ou un jeu de paramètres supplémentaire les couvre."))
        else:
            garde = len(self._cases) - n
            self.note.setText(_tr(
                "%d résidu(s) seront effacés du système, %d gardés. Retirer un résidu change le "
                "système simulé : dites-le en rapportant les résultats.") % (n, garde))

    def a_retirer(self):
        """Clés des résidus cochés, telles que le moteur les attend."""
        return [str(r.get("cle", "")) for r, c in zip(self._residus, self._cases)
                if c.isChecked() and r.get("cle")]
