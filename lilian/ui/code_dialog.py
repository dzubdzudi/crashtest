# -*- coding: utf-8 -*-
"""Affiche un code de reproductibilité — qui est long, et fait pour être COPIÉ.

POURQUOI PAS UNE BOÎTE DE MESSAGE. Un code tient en une seule ligne sans espaces : une centaine de
caractères que rien ne permet de couper. Une boîte de message ne replie que sur les espaces, si
bien que le code était tronqué à la largeur de la boîte — on voyait son début, jamais sa fin, et
le sélectionner pour le copier était impossible.

Ce qu'il faut est l'inverse : du texte qui se replie n'importe où, qu'on peut sélectionner, et un
bouton qui le met dans le presse-papiers d'un clic, puisque c'est la seule chose qu'on en fasse.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout)


def _tr(s: str) -> str:
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


class FenetreCode(QDialog):
    """Le code en entier, repliable, sélectionnable et copiable."""

    def __init__(self, parent, code: str, titre: str = "", explication: str = ""):
        super().__init__(parent)
        self.setWindowTitle(titre or _tr("Calculation code"))
        self.resize(640, 260)
        v = QVBoxLayout(self)
        if explication:
            e = QLabel(explication)
            e.setWordWrap(True)
            e.setStyleSheet("color:#555;font-size:11px")
            v.addWidget(e)
        self.zone = QPlainTextEdit(str(code or ""))
        self.zone.setReadOnly(True)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPointSize(9)
        self.zone.setFont(f)
        # Le repli se fait N'IMPORTE OÙ et non aux espaces : un code n'en contient aucun.
        self.zone.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.zone.setWordWrapMode(0 if False else self.zone.wordWrapMode())
        from PySide6.QtGui import QTextOption
        self.zone.setWordWrapMode(QTextOption.WrapAnywhere)
        v.addWidget(self.zone, 1)
        barre = QHBoxLayout()
        self.etat = QLabel("")
        self.etat.setStyleSheet("color:#2e7d32;font-size:11px")
        barre.addWidget(self.etat, 1)
        b_copier = QPushButton(_tr("Copy"))
        b_copier.clicked.connect(self._copier)
        barre.addWidget(b_copier)
        b_fermer = QPushButton(_tr("Close"))
        b_fermer.clicked.connect(self.accept)
        barre.addWidget(b_fermer)
        v.addLayout(barre)

    def _copier(self):
        QGuiApplication.clipboard().setText(self.zone.toPlainText())
        self.etat.setText(_tr("Code copied."))


def montrer(parent, code: str, titre: str = "", explication: str = "") -> None:
    """Ouvre la fenêtre. Non modale pour qu'on puisse coller ailleurs sans la fermer."""
    f = FenetreCode(parent, code, titre, explication)
    f.setModal(False)
    f.show()
    f.raise_()
