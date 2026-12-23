"""Une barre de titre de panneau qui sait aussi le REPLIER.

POURQUOI
--------
Un panneau n'a que deux issues : le fermer, ou le détacher. Quand on veut seulement respirer — rendre
de la place à la zone de dessin sans perdre l'endroit où l'on en était — aucune des deux ne convient :
fermer fait oublier au panneau où il en était, détacher le met devant le reste.

Replier garde le panneau en place, réduit à une bande de la largeur d'une flèche. Un clic sur la
flèche inverse le rend tel qu'il était, avec sa largeur d'avant : c'est le même panneau, pas un
nouveau. Les deux autres boutons restent accessibles pendant qu'il est replié.
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (QDockWidget, QHBoxLayout, QLabel, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

#: Largeur de la bande une fois replié : celle des boutons, et rien de plus.
LARGEUR_BANDE = 26


def _bouton(texte: str, infobulle: str, fn) -> QToolButton:
    b = QToolButton()
    b.setText(texte)
    b.setToolTip(infobulle)
    b.setAutoRaise(True)
    b.setFixedSize(QSize(20, 18))
    b.clicked.connect(lambda _=False: fn())
    return b


class BarreTitre(QWidget):
    """Barre de titre d'un panneau : son nom, puis replier, détacher, fermer — dans cet ordre."""

    def __init__(self, dock: QDockWidget, titre: str):
        super().__init__(dock)
        self.dock = dock
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 2, 2, 2)
        h.setSpacing(2)
        self.titre = QLabel(titre)
        self.titre.setStyleSheet("font-weight:600;")
        h.addWidget(self.titre, 1)
        self.b_replier = _bouton("◀", "Replier le panneau : il ne reste qu'une bande, "
                                      "et la flèche inverse le rouvre tel qu'il était.",
                                 lambda: self.dock.replier(True))
        h.addWidget(self.b_replier)
        h.addWidget(_bouton("❐", "Détacher le panneau",
                            lambda: self.dock.setFloating(not self.dock.isFloating())))
        h.addWidget(_bouton("✕", "Fermer le panneau", self.dock.close))


class BandeRepliee(QWidget):
    """Ce qui reste d'un panneau replié : la flèche pour le rouvrir, et le nom à la verticale."""

    def __init__(self, dock: QDockWidget, titre: str):
        super().__init__(dock)
        self.setFixedWidth(LARGEUR_BANDE)
        v = QVBoxLayout(self)
        v.setContentsMargins(2, 4, 2, 4)
        v.setSpacing(4)
        v.addWidget(_bouton("▶", "Rouvrir le panneau", lambda: dock.replier(False)))
        v.addWidget(_bouton("❐", "Détacher le panneau",
                            lambda: dock.setFloating(not dock.isFloating())))
        v.addWidget(_bouton("✕", "Fermer le panneau", dock.close))
        etiquette = QLabel(titre)
        etiquette.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        # Le nom écrit à la verticale : une bande de vingt-six pixels n'en accepte pas d'autre, et
        # un panneau replié sans nom devient une bande grise dont on ne sait plus ce qu'elle cache.
        etiquette.setText("<br>".join(titre))
        etiquette.setStyleSheet("color:#7a8090;font-size:10px;")
        etiquette.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        v.addWidget(etiquette, 1)


class DockRepliable(QDockWidget):
    """Panneau qui se replie en une bande au lieu de disparaître."""

    def __init__(self, titre: str, parent=None):
        super().__init__(titre, parent)
        self._titre = titre
        self._contenu: Optional[QWidget] = None
        self._bande: Optional[BandeRepliee] = None
        self._largeur_avant = 0
        self._min_avant = 0
        self._max_avant = 0
        self._replie = False
        self.setTitleBarWidget(BarreTitre(self, titre))

    def setWidget(self, w):
        self._contenu = w
        super().setWidget(w)

    @property
    def replie(self) -> bool:
        return self._replie

    def replier(self, oui: bool = True):
        if oui == self._replie:
            return
        if oui:
            # On retient la largeur AVANT de la contraindre : c'est elle qu'on rendra, et la lire
            # après coup ne donnerait que la largeur de la bande.
            self._largeur_avant = max(self.width(), 160)
            self._min_avant, self._max_avant = self.minimumWidth(), self.maximumWidth()
            if self._contenu is not None:
                self._contenu.hide()
            self._bande = BandeRepliee(self, self._titre)
            super().setWidget(self._bande)
            self.setTitleBarWidget(QWidget())        # barre vide : la bande porte déjà ses boutons
            self.setMinimumWidth(LARGEUR_BANDE)
            self.setMaximumWidth(LARGEUR_BANDE)
            self._replie = True
        else:
            self.setMinimumWidth(self._min_avant or 120)
            self.setMaximumWidth(self._max_avant or 16777215)
            self.setTitleBarWidget(BarreTitre(self, self._titre))
            if self._bande is not None:
                self._bande.setParent(None)
                self._bande.deleteLater()
                self._bande = None
            if self._contenu is not None:
                super().setWidget(self._contenu)
                self._contenu.show()
            self._replie = False
            parent = self.parent()
            if parent is not None and hasattr(parent, "resizeDocks"):
                parent.resizeDocks([self], [self._largeur_avant or 250], Qt.Horizontal)

    def basculer(self):
        self.replier(not self._replie)
