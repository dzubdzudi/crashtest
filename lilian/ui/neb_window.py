# -*- coding: utf-8 -*-
"""La bande élastique dans sa propre fenêtre, assez grande pour qu'on voie les deux structures.

POURQUOI UNE FENÊTRE ET NON UN ONGLET. Régler un NEB, c'est comparer DEUX géométries en trois
dimensions, côte à côte, et les tourner. Logées dans le panneau de calcul — un tiers d'écran de
large, partagé avec la configuration et le journal — les deux vues tombaient sous deux cents
pixels chacune : on n'y distinguait pas les atomes, encore moins l'orientation d'un groupe. Ici
elles occupent le centre de l'écran, et le reste des réglages tient autour.
"""
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QVBoxLayout

from lilian.chem.molecule import Molecule


def _tr(s: str) -> str:
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


class FenetreNEB(QDialog):
    """Fenêtre non modale : on continue de dessiner dans Lilian pendant qu'elle est ouverte."""

    def __init__(self, prendre_molecule: Callable[[], Optional[Molecule]], parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Bande élastique (NEB)"))
        # NON MODALE, ET SANS « RESTER AU-DESSUS ».
        #
        # On s'en sert en allers-retours avec le dessin 2D : figer Lilian derrière elle
        # obligerait à la fermer pour reprendre la structure finale, c'est-à-dire à tout perdre.
        self.setModal(False)
        self.setWindowFlag(Qt.Window, True)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        from lilian.ui.neb_panel import PanneauNEB
        self.panneau = PanneauNEB(prendre_molecule, self)
        v.addWidget(self.panneau)
        self._dimensionner()

    def _dimensionner(self):
        """Grande, mais jamais plus grande que l'écran utile — barre des tâches comprise.

        Une fenêtre dimensionnée sur la résolution brute passe SOUS la barre des tâches : le bas,
        c'est-à-dire le bouton de lancement, devient inatteignable.
        """
        ecran = QGuiApplication.primaryScreen()
        dispo = ecran.availableGeometry() if ecran else None
        if dispo is None:
            self.resize(1280, 820)
            return
        # TOUTE LA PLACE UTILE, pas un cadre de 1400 × 900 au milieu d'un grand écran.
        #
        # Les deux vues 3D se partagent la largeur : chaque pixel retiré à la fenêtre est retiré
        # en double au travail de réglage. Les bornes servaient à ne pas déborder, mais elles
        # bridaient aussi les écrans qui avaient la place — et sur un 27 pouces la fenêtre
        # occupait la moitié de l'écran pour rien.
        self.setGeometry(dispo)

    def closeEvent(self, e):
        # On CACHE au lieu de détruire : les deux structures posées et les réglages survivent à une
        # fermeture, et rouvrir la fenêtre retrouve le travail en cours.
        e.ignore()
        self.hide()
