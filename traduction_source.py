"""Traduire AU MOMENT OÙ LE TEXTE EST POSÉ, et non après l'affichage.

LE DÉFAUT QUE CE FICHIER CORRIGE
--------------------------------
L'interface s'affichait en français, puis basculait en anglais sous les yeux de l'utilisateur. Ce
n'était pas un raté d'ici ou là : c'était le fonctionnement même du mécanisme. Les fenêtres étaient
traduites à leur affichage, et une repasse toutes les neuf cents millisecondes rattrapait ce qui
avait été écrit depuis — une étiquette d'état, un titre recalculé, une cellule remplie après coup.
Tout texte écrit après l'ouverture de la fenêtre apparaissait donc en français, restait ainsi
jusqu'à une seconde, puis changeait. Sur un panneau qui s'actualise en marchant, cela donnait un
texte qui vacille.

La correction ne consiste pas à repasser plus souvent — ce serait le même défaut, plus rapide. Elle
consiste à traduire à la SOURCE : les méthodes de Qt qui posent du texte sont enrobées une fois pour
toutes, si bien qu'un texte français ne peut plus être posé. Il n'y a donc rien à rattraper, et plus
rien à repasser.

POURQUOI PAS DE MORCEAUX ICI
-----------------------------
`tr_riche` traduit aussi les MORCEAUX connus d'un texte composé. C'est indispensable pour les lignes
de journal, dont le texte entier ne peut pas figurer dans un dictionnaire. Mais appliqué à tout ce
qui passe, c'est dangereux, et cela s'est vu : le morceau « contient » venait du tableau des
moteurs, et il transformait « le dossier existe mais ne contient pas de fichier de résultat » en
« ne artifact holds pas de fichier de résultat ». Un morceau ne sait pas d'où vient le texte qu'il
coupe.

Ici on ne traduit donc que sur correspondance EXACTE (aux signes qui entourent près). Un texte
inconnu — un chemin de fichier, un nom de molécule, une valeur — traverse intact. C'est la seule
règle qui ne puisse pas abîmer ce qu'elle ne comprend pas.
"""
from __future__ import annotations

from typing import Any, Callable

from lilian import i18n

#: Marque posée sur une méthode déjà enrobée, pour ne pas l'enrober deux fois.
_MARQUE = "_lilian_traduit"


def _tr(s: Any) -> Any:
    """Traduit une chaîne, et rend tout le reste inchangé."""
    if not isinstance(s, str) or not s or i18n.lang() != "en":
        return s
    from lilian.traduction import tr_texte
    return tr_texte(s)


def _enrober(cls, nom: str, indices=(0,)) -> None:
    """Enrobe `cls.nom` pour traduire ses arguments de rang `indices`.

    Les rangs comptent les arguments positionnels APRÈS `self`. Les traduire tous serait plus
    simple et faux : `setTabText(i, texte)` prendrait l'index pour un texte, et `addItem(icone,
    texte)` l'icône.
    """
    vrai = getattr(cls, nom, None)
    if vrai is None or getattr(vrai, _MARQUE, False):
        return

    def neuf(self, *a, **k):
        if a and i18n.lang() == "en":
            a = tuple(_tr(x) if i in indices else x for i, x in enumerate(a))
        return vrai(self, *a, **k)

    setattr(neuf, _MARQUE, True)
    try:
        setattr(cls, nom, neuf)
    except (AttributeError, TypeError):
        pass          # certaines méthodes de Qt ne se remplacent pas : on s'en passe


def _enrober_tous(cls, nom: str) -> None:
    """Enrobe une méthode qui reçoit une LISTE de textes (`addItems`, `setHorizontalHeaderLabels`)."""
    vrai = getattr(cls, nom, None)
    if vrai is None or getattr(vrai, _MARQUE, False):
        return

    def neuf(self, *a, **k):
        if a and i18n.lang() == "en" and isinstance(a[0], (list, tuple)):
            a = ([_tr(x) for x in a[0]],) + a[1:]
        return vrai(self, *a, **k)

    setattr(neuf, _MARQUE, True)
    try:
        setattr(cls, nom, neuf)
    except (AttributeError, TypeError):
        pass


def _enrober_init(cls) -> None:
    """Enrobe le constructeur : il pose le texte sans passer par `setText`.

    `QLabel("Lancer")` écrit son texte directement en C++. Sans cet enrobage, tout texte donné à la
    construction — c'est-à-dire la plus grande partie de l'interface — échapperait à la traduction.
    """
    vrai = cls.__init__
    if getattr(vrai, _MARQUE, False):
        return

    def neuf(self, *a, **k):
        if a and i18n.lang() == "en":
            # Une LISTE de textes compte aussi : `QTreeWidgetItem(["Médicaments", ""])` pose ses
            # colonnes d'un coup, et c'est ainsi que sont bâtis les catalogues AIR et BIO. Ne
            # traiter que les chaînes laissait donc tout l'arbre en français.
            a = tuple([_tr(y) for y in x] if isinstance(x, list) else _tr(x) for x in a)
        return vrai(self, *a, **k)

    setattr(neuf, _MARQUE, True)
    try:
        cls.__init__ = neuf
    except (AttributeError, TypeError):
        pass


def _enrober_statique(cls, nom: str, indices) -> None:
    """Enrobe une méthode statique de boîte de dialogue (`QMessageBox.information`, etc.)."""
    vrai = getattr(cls, nom, None)
    if vrai is None or getattr(vrai, _MARQUE, False):
        return

    def neuf(*a, **k):
        if i18n.lang() == "en":
            a = tuple(_tr(x) if i in indices else x for i, x in enumerate(a))
        return vrai(*a, **k)

    setattr(neuf, _MARQUE, True)
    try:
        setattr(cls, nom, staticmethod(neuf))
    except (AttributeError, TypeError):
        pass


_POSE = False


def poser() -> None:
    """Enrobe les méthodes de Qt qui posent du texte. Idempotent.

    L'enrobage est permanent et ne regarde la langue qu'au moment de l'appel : en français il laisse
    tout passer, et il n'y a donc rien à défaire quand on change de langue.
    """
    global _POSE
    if _POSE:
        return
    _POSE = True

    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (QAbstractButton, QComboBox, QDockWidget, QFileDialog, QGroupBox,
                                   QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                                   QMenu, QMenuBar, QMessageBox, QPlainTextEdit, QProgressDialog,
                                   QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
                                   QTextBrowser, QTextEdit, QToolBar, QToolButton, QTreeWidget,
                                   QTreeWidgetItem, QWidget)
    from PySide6.QtWidgets import QCheckBox, QRadioButton

    # --- ce que tout widget porte
    for nom in ("setToolTip", "setWindowTitle", "setStatusTip", "setWhatsThis", "setAccessibleName"):
        _enrober(QWidget, nom)

    # --- les textes propres à chaque sorte de widget
    for cls in (QLabel, QAbstractButton, QAction, QLineEdit, QGroupBox, QTextEdit, QTextBrowser,
                QPlainTextEdit, QListWidgetItem, QTableWidgetItem):
        for nom in ("setText", "setTitle", "setPlaceholderText", "setHtml", "setPlainText",
                    "setMarkdown"):
            _enrober(cls, nom)
    for cls in (QPlainTextEdit, QTextEdit, QTextBrowser):
        for nom in ("appendPlainText", "appendHtml", "append", "insertPlainText"):
            _enrober(cls, nom)

    # --- listes déroulantes et onglets : le texte n'est pas le premier argument partout
    _enrober(QComboBox, "addItem", indices=(0, 1))     # addItem(texte) ou addItem(icône, texte)
    _enrober(QComboBox, "insertItem", indices=(1, 2))  # insertItem(rang, texte[, données])
    _enrober(QComboBox, "setItemText", indices=(1,))
    _enrober_tous(QComboBox, "addItems")
    _enrober_tous(QComboBox, "insertItems")
    _enrober(QTabWidget, "addTab", indices=(1, 2))     # addTab(widget, texte) ou (w, icône, texte)
    _enrober(QTabWidget, "insertTab", indices=(2, 3))
    _enrober(QTabWidget, "setTabText", indices=(1,))
    _enrober(QTabWidget, "setTabToolTip", indices=(1,))

    # --- tableaux, arbres, listes
    _enrober_tous(QTableWidget, "setHorizontalHeaderLabels")
    _enrober_tous(QTableWidget, "setVerticalHeaderLabels")
    _enrober_tous(QTreeWidget, "setHeaderLabels")
    _enrober(QTreeWidget, "setHeaderLabel")
    _enrober(QListWidget, "addItem")
    _enrober_tous(QListWidget, "addItems")
    _enrober(QTreeWidgetItem, "setText", indices=(1,))  # setText(colonne, texte)
    _enrober(QTreeWidgetItem, "setToolTip", indices=(1,))

    # --- menus et barres d'outils
    # Le texte est en PREMIER argument sans icône, en DEUXIÈME avec : `addAction("Ouvrir")` mais
    # `addAction(icone, "Flèche de réaction")`. Ne traiter que le premier laissait en français
    # toutes les entrées qui portent une icône — c'est-à-dire la barre de dessin entière. Donner
    # les deux rangs ne risque rien : une icône n'est pas une chaîne et traverse intacte.
    for _cls in (QMenu, QMenuBar, QToolBar):
        _enrober(_cls, "addAction", indices=(0, 1))
        _enrober(_cls, "addMenu", indices=(0, 1))

    # QAction n'est PAS un widget : il hérite de QObject, et l'enrobage de `QWidget.setToolTip`
    # ci-dessus ne le touche donc pas. Ses info-bulles sont celles des menus et des barres d'outils.
    for nom in ("setToolTip", "setStatusTip", "setWhatsThis", "setIconText"):
        _enrober(QAction, nom)

    # --- boîtes de dialogue
    for nom in ("setText", "setInformativeText", "setDetailedText"):
        _enrober(QMessageBox, nom)
    _enrober(QProgressDialog, "setLabelText")
    _enrober(QFileDialog, "setNameFilter")
    _enrober(QDockWidget, "setWindowTitle")

    # Les méthodes STATIQUES : (parent, titre, texte, …)
    for nom in ("information", "warning", "critical", "question", "about"):
        _enrober_statique(QMessageBox, nom, indices=(1, 2))
    for nom in ("getText", "getItem", "getInt", "getDouble", "getMultiLineText"):
        _enrober_statique(QInputDialog, nom, indices=(1, 2))
    for nom in ("getOpenFileName", "getOpenFileNames", "getSaveFileName",
                "getExistingDirectory"):
        # (parent, légende, dossier, filtre) : le DOSSIER n'est pas du texte d'interface.
        _enrober_statique(QFileDialog, nom, indices=(1, 3))

    # --- les dispositions qui fabriquent elles-mêmes leur étiquette
    # `QFormLayout.addRow("Opacité", curseur)` crée un QLabel en interne : le texte n'est posé par
    # aucune méthode d'un widget, et il échappait donc à tout le reste.
    from PySide6.QtWidgets import QFormLayout
    _enrober(QFormLayout, "addRow")
    _enrober(QFormLayout, "insertRow", indices=(1,))

    # --- les constructeurs, qui écrivent le texte sans passer par les méthodes ci-dessus
    # `QStandardItem` vit dans QtGui et n'est pas un widget : rien de ce qui précède ne le touche,
    # et c'est lui qui porte les familles de fonctionnelles et les entrées des listes à modèle.
    from PySide6.QtGui import QStandardItem
    _enrober(QStandardItem, "setText")
    _enrober(QStandardItem, "setToolTip")
    _enrober_init(QStandardItem)

    from PySide6.QtWidgets import QTreeWidgetItem as _TWI
    for cls in (QLabel, QPushButton, QToolButton, QCheckBox, QRadioButton, QGroupBox, QAction,
                QMenu, QListWidgetItem, QTableWidgetItem, _TWI, QDockWidget, QToolBar):
        _enrober_init(cls)
