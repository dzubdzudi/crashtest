# -*- coding: utf-8 -*-
"""Lecture de la musique d'ambiance, et sa fenêtre de réglage.

CE QUI EST DÉSACTIVÉ PAR DÉFAUT RESTE DÉSACTIVÉ. Un logiciel qui se met à jouer de la musique au
premier lancement, dans un bureau ou une bibliothèque, ne fait pas une bonne surprise. Le réglage
part donc à l'arrêt, et rien n'est même calculé tant que personne ne l'a demandé.

POURQUOI UN EFFET SONORE ET NON UN LECTEUR MULTIMÉDIA. `QSoundEffect` lit un WAV sans dépendre
d'un décodeur installé sur la machine, sait boucler indéfiniment, et accepte un volume. Un lecteur
multimédia saurait lire du MP3 ou de l'OGG, mais il dépend des codecs du système — ce qui, sous
Windows, veut dire « cela marche chez celui qui a développé ». Pour un fond sonore, la robustesse
vaut mieux que la variété des formats.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSlider, QVBoxLayout)



def _tr(s: str) -> str:
    """Traduit un texte posé ici. Correspondance EXACTE : un texte inconnu traverse intact."""
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



CLE_ACTIVE = "musique_active"
CLE_VOLUME = "musique_volume"
CLE_FICHIER = "musique_fichier"

#: Volume de départ : assez bas pour être un fond, pas un accompagnement.
VOLUME_PAR_DEFAUT = 25


def _reglages() -> QSettings:
    return QSettings("Lilian", "Lilian")


def active() -> bool:
    v = _reglages().value(CLE_ACTIVE, False)
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no", "")
    return bool(v)


def volume() -> int:
    """Volume en pour cent, borné : une valeur abîmée dans les réglages ne doit pas hurler."""
    try:
        return max(0, min(100, int(_reglages().value(CLE_VOLUME, VOLUME_PAR_DEFAUT))))
    except (TypeError, ValueError):
        return VOLUME_PAR_DEFAUT


def fichier_choisi() -> str:
    return str(_reglages().value(CLE_FICHIER, "") or "")


def poser(active_: Optional[bool] = None, volume_: Optional[int] = None,
          fichier: Optional[str] = None) -> None:
    r = _reglages()
    if active_ is not None:
        r.setValue(CLE_ACTIVE, bool(active_))
    if volume_ is not None:
        r.setValue(CLE_VOLUME, max(0, min(100, int(volume_))))
    if fichier is not None:
        r.setValue(CLE_FICHIER, str(fichier))


class Ambiance:
    """Garde l'effet sonore vivant aussi longtemps que la fenêtre principale.

    Un `QSoundEffect` détruit par le ramasse-miettes s'arrête de jouer sans rien dire : c'est
    pourquoi il est tenu ici, par la fenêtre, et non créé dans la fonction qui le lance.
    """

    def __init__(self, parent=None):
        self.parent = parent
        self.effet = None
        self._pourquoi_pas = ""

    # ------------------------------------------------------------------ mise en route
    def demarrer_si_demande(self) -> None:
        """Au lancement : ne fait rien si le réglage est à l'arrêt, ce qui est le cas par défaut."""
        if active():
            self.appliquer(True)

    def appliquer(self, marche: bool) -> None:
        poser(active_=marche)
        if not marche:
            self.arreter()
            return
        chemin = self._chemin_a_jouer()
        if not chemin:
            return
        if not self._preparer(chemin):
            return
        self.effet.setVolume(volume() / 100.0)
        self.effet.play()

    def arreter(self) -> None:
        if self.effet is not None:
            try:
                self.effet.stop()
            except Exception:
                pass

    def regler_le_volume(self, pour_cent: int) -> None:
        poser(volume_=pour_cent)
        if self.effet is not None:
            try:
                self.effet.setVolume(max(0, min(100, int(pour_cent))) / 100.0)
            except Exception:
                pass

    # ------------------------------------------------------------------ détails
    def _chemin_a_jouer(self) -> str:
        """Le fichier de l'utilisateur s'il en a désigné un, sinon celui que Lilian calcule."""
        perso = fichier_choisi()
        if perso and Path(perso).exists():
            return perso
        from lilian import ambiance
        cible = ambiance.fichier_de_musique()
        if cible.exists():
            return str(cible)
        try:
            return str(ambiance.rendre(cible))
        except Exception as e:
            self._pourquoi_pas = str(e)
            return ""

    def _preparer(self, chemin: str) -> bool:
        try:
            from PySide6.QtMultimedia import QSoundEffect
        except Exception as e:
            # Qt Multimedia peut manquer d'une installation à l'autre. Mieux vaut une interface
            # qui le dit qu'un bouton qui ne fait rien.
            self._pourquoi_pas = str(e)
            return False
        if self.effet is None:
            self.effet = QSoundEffect(self.parent)
            # `QSoundEffect.Infinite` est un MEMBRE D'ÉNUMÉRATION, et `setLoopCount` veut un
            # entier : lui passer l'énumération lève une TypeError au premier clic. Le nom se lit
            # pourtant comme une constante entière, ce qui est exactement le genre de piège qu'on
            # ne voit qu'à l'exécution — et que mes essais ne voyaient pas, puisqu'ils
            # éprouvaient tout ce qui entoure cette ligne sans jamais l'exécuter.
            self.effet.setLoopCount(int(QSoundEffect.Infinite.value))
        self.effet.setSource(QUrl.fromLocalFile(str(chemin)))
        return True

    def souci(self) -> str:
        return self._pourquoi_pas


class FenetreMusique(QDialog):
    """Le réglage : marche/arrêt, volume, et le fichier de l'utilisateur s'il préfère le sien."""

    def __init__(self, ambiance: Ambiance, parent=None):
        super().__init__(parent)
        self.ambiance = ambiance
        self.setWindowTitle(_tr("Musique d'ambiance"))
        v = QVBoxLayout(self)

        from lilian import ambiance as amb
        from lilian import i18n
        credit = QLabel(amb.credit(i18n.lang()))
        credit.setWordWrap(True)
        credit.setMaximumWidth(520)
        v.addWidget(credit)

        self.case = QCheckBox(_tr("Jouer une musique d'ambiance"))
        self.case.setChecked(active())
        self.case.toggled.connect(self._basculer)
        v.addWidget(self.case)

        ligne = QHBoxLayout()
        ligne.addWidget(QLabel(_tr("Volume")))
        self.curseur = QSlider(Qt.Horizontal)
        self.curseur.setRange(0, 100)
        self.curseur.setValue(volume())
        self.curseur.valueChanged.connect(self._volume)
        ligne.addWidget(self.curseur, 1)
        self.chiffre = QLabel("%d %%" % volume())
        ligne.addWidget(self.chiffre)
        v.addLayout(ligne)

        v.addWidget(QLabel(_tr("Ou bien ton propre fichier WAV, si tu préfères une vraie "
                               "interprétation :")))
        f = QHBoxLayout()
        self.champ = QLineEdit(fichier_choisi())
        self.champ.setPlaceholderText(_tr("(aucun : Lilian joue sa propre synthèse)"))
        f.addWidget(self.champ, 1)
        b = QPushButton(_tr("Parcourir…"))
        b.clicked.connect(self._choisir)
        f.addWidget(b)
        vider = QPushButton(_tr("Retirer"))
        vider.clicked.connect(self._vider)
        f.addWidget(vider)
        v.addLayout(f)

        note = QLabel(_tr("Un fichier que tu désignes n'est ni copié ni redistribué : Lilian le "
                          "lit depuis l'endroit où il est."))
        note.setWordWrap(True)
        note.setStyleSheet("color: palette(mid); font-size: 11px;")
        v.addWidget(note)

        fermer = QPushButton(_tr("Fermer"))
        fermer.clicked.connect(self.accept)
        v.addWidget(fermer)

    def _basculer(self, marche: bool) -> None:
        self.ambiance.appliquer(marche)
        souci = self.ambiance.souci()
        if marche and souci:
            # UN BOUTON QUI NE FAIT RIEN EST PIRE QU'UN BOUTON ABSENT : on dit pourquoi.
            QMessageBox.information(
                self, _tr("Musique d'ambiance"),
                _tr("La musique n'a pas pu démarrer : %s") % souci)

    def _volume(self, valeur: int) -> None:
        self.chiffre.setText("%d %%" % valeur)
        self.ambiance.regler_le_volume(valeur)

    def _choisir(self) -> None:
        nom, _f = QFileDialog.getOpenFileName(self, _tr("Fichier de musique"), "",
                                              _tr("Son WAV (*.wav)"))
        if nom:
            self.champ.setText(nom)
            poser(fichier=nom)
            if self.case.isChecked():
                self.ambiance.appliquer(True)

    def _vider(self) -> None:
        self.champ.clear()
        poser(fichier="")
        if self.case.isChecked():
            self.ambiance.appliquer(True)
