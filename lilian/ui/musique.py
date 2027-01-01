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
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPushButton, QSlider, QVBoxLayout)



def _tr(s: str) -> str:
    """Traduit un texte posé ici. Correspondance EXACTE : un texte inconnu traverse intact."""
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



CLE_ACTIVE = "musique_active"
CLE_VOLUME = "musique_volume"
CLE_FICHIER = "musique_fichier"
CLE_MORCEAU = "musique_morceau"
CLE_ALEATOIRE = "musique_aleatoire"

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


def morceau_choisi() -> str:
    from lilian import ambiance
    try:
        c = str(_reglages().value(CLE_MORCEAU, ambiance.DEFAUT) or ambiance.DEFAUT)
    except Exception:
        c = ambiance.DEFAUT
    return c if c in ambiance.MORCEAUX else ambiance.DEFAUT


def aleatoire() -> bool:
    try:
        v = _reglages().value(CLE_ALEATOIRE, False)
    except Exception:
        return False
    return str(v).lower() in ("1", "true", "yes", "oui")


def fichier_choisi() -> str:
    return str(_reglages().value(CLE_FICHIER, "") or "")


def poser_le_morceau(cle: str) -> None:
    _reglages().setValue(CLE_MORCEAU, str(cle))


def poser_l_aleatoire(on: bool) -> None:
    _reglages().setValue(CLE_ALEATOIRE, bool(on))


def poser(active_: Optional[bool] = None, volume_: Optional[int] = None,
          fichier: Optional[str] = None) -> None:
    r = _reglages()
    if active_ is not None:
        r.setValue(CLE_ACTIVE, bool(active_))
    if volume_ is not None:
        r.setValue(CLE_VOLUME, max(0, min(100, int(volume_))))
    if fichier is not None:
        r.setValue(CLE_FICHIER, str(fichier))


#: Les fils de synthèse encore en marche. Voir `_calculer_a_cote` : un QThread détruit pendant
#: qu'il tourne est un arrêt brutal, et il suffit que l'objet qui l'a lancé disparaisse.
_FILS_EN_COURS: "set" = set()


def attendre_les_syntheses(ms: int = 15000) -> bool:
    """Attend la fin des synthèses en cours. Rend True si tout est terminé.

    Sert à la fermeture du logiciel et aux tests : on ne quitte pas en laissant un fil écrire
    un fichier, sous peine de laisser un .wav tronqué que le lancement suivant croira valide.
    """
    fils = list(_FILS_EN_COURS)
    fini = True
    for f in fils:
        try:
            if f.isRunning() and not f.wait(ms):
                fini = False
        except RuntimeError:
            pass                                 # déjà détruit proprement entre-temps
    return fini


class Ambiance:
    """Garde l'effet sonore vivant aussi longtemps que la fenêtre principale.

    Un `QSoundEffect` détruit par le ramasse-miettes s'arrête de jouer sans rien dire : c'est
    pourquoi il est tenu ici, par la fenêtre, et non créé dans la fonction qui le lance.
    """

    def __init__(self, parent=None):
        self.parent = parent
        self.effet = None
        self._pourquoi_pas = ""
        self._prog = None
        self._en_cours = ""
        self._veille = None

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
        enchaine = aleatoire() or self._prog is not None
        cle = self._programme().suivant() if enchaine else morceau_choisi()
        chemin = self._chemin_a_jouer(cle)
        if not chemin:
            return
        if not self._preparer(chemin, boucler=not enchaine):
            return
        self._en_cours = cle
        self.effet.setVolume(volume() / 100.0)
        self.effet.play()
        self._surveiller(enchaine)

    def _surveiller(self, enchaine: bool) -> None:
        """Réveil périodique pour passer au morceau suivant.

        Une seconde suffit : le silence entre deux pièces est au pire d'une seconde, ce qui ne
        s'entend pas sur un fond sonore, et l'on ne réveille pas la machine pour rien.
        """
        from PySide6.QtCore import QTimer
        if not enchaine:
            if self._veille is not None:
                self._veille.stop()
            return
        if self._veille is None:
            self._veille = QTimer(self.parent)
            self._veille.setInterval(1000)
            self._veille.timeout.connect(self._enchainer)
        self._veille.start()

    def rejouer(self) -> None:
        """Reprend la lecture depuis le réglage courant : morceau, ordre, volume."""
        if not active():
            return
        self._prog = None
        self.arreter()
        self.appliquer(True)

    def arreter(self) -> None:
        if self._veille is not None:
            try:
                self._veille.stop()
            except Exception:
                pass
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
    def _chemin_a_jouer(self, cle: Optional[str] = None) -> str:
        """Le fichier de l'utilisateur s'il en a désigné un, sinon celui que Lilian calcule."""
        perso = fichier_choisi()
        if perso and Path(perso).exists():
            return perso
        from lilian import ambiance
        cle = cle or morceau_choisi()
        # UN ENREGISTREMENT LIVRÉ PASSE AVANT LA SYNTHÈSE.
        #
        # Deux morceaux sont livrés joués plutôt que calculés : le clair de lune et le
        # Lacrimosa. La synthèse de ces deux-là a été relevée mesure par mesure et ses
        # propriétés mesurables collent à un pour cent près — ce qui n'a pas suffi, parce que
        # ce qu'on reconnaît d'une interprétation ne se réduit pas à un spectre. Entre une
        # mesure qui dit « c'est pareil » et une oreille qui dit « ce n'est pas ça », c'est
        # l'oreille qui tranche.
        #
        # L'enregistrement est en Ogg, que `QSoundEffect` ne sait pas lire : il est converti
        # UNE FOIS vers le cache, par le même chemin que les fichiers de l'utilisateur. Si la
        # conversion échoue — système sans décodeur Ogg —, on retombe sur la synthèse, qui ne
        # dépend de rien. C'est précisément pour ce cas qu'elle est conservée.
        livre = ambiance.enregistrement_livre(cle)
        if livre is not None:
            joue = ambiance.dossier_des_sons() / ("joue-%s.wav" % ambiance.morceau(cle).cle)
            if ambiance.est_lisible(joue):
                return str(joue)
            self._convertir_a_cote(livre, joue, cle)
            return ""
        cible = ambiance.fichier_de_musique(cle=cle)
        # `est_lisible` et non `exists` : un cache laissé à demi écrit par une fermeture
        # brutale existe bel et bien, et ne contient pas de musique. On le refait plutôt que de
        # jouer dix-neuf octets de silence.
        if ambiance.est_lisible(cible):
            return str(cible)
        # LA SYNTHÈSE SE FAIT HORS DU FIL DE L'INTERFACE.
        #
        # Elle était faite ici même, donc sur le fil qui repeint l'écran. Tant que les morceaux
        # tenaient en quelques dizaines de secondes, l'attente passait inaperçue. Depuis qu'ils
        # sont relevés sur enregistrement, le clair de lune dure SEPT MINUTES : sa synthèse prend
        # près de quatre secondes, pendant lesquelles la fenêtre entière est gelée — au moment
        # précis où l'on vient de cliquer sur « jouer », donc là où un gel se lit comme une panne.
        #
        # On rend donc "" tout de suite, et on calcule à côté. Le fichier est écrit une fois pour
        # toutes : le morceau démarre à la fin du calcul, et instantanément à tous les lancements
        # suivants.
        self._calculer_a_cote(cible, cle)
        return ""

    def _convertir_a_cote(self, source, cible, cle: str):
        """Décode un enregistrement livré vers le cache, hors du fil de l'interface.

        Même raison que pour la synthèse : décoder cinq minutes d'Ogg prend plusieurs secondes,
        et les prendre sur le fil qui repeint l'écran gèle la fenêtre juste après le clic sur
        « jouer » — c'est-à-dire là où un gel se lit comme une panne.
        """
        from lilian import ambiance
        if getattr(self, "_fil", None) is not None and self._fil.isRunning():
            return
        from PySide6.QtCore import QThread, Signal

        class _FilDeConversion(QThread):
            fini = Signal(str)

            def run(self):
                try:
                    fait = ambiance.convertir_en_wav(source, cible)
                except Exception:
                    fait = None
                self.fini.emit(str(fait) if fait else "")

        self._fil = _FilDeConversion(self.parent)
        _FILS_EN_COURS.add(self._fil)
        self._fil.finished.connect(lambda f=self._fil: _FILS_EN_COURS.discard(f))
        self._fil.fini.connect(lambda chemin: self._apres_la_conversion(chemin, cle))
        self._pourquoi_pas = _tr("préparation du morceau en cours…")
        self._fil.start()

    def _apres_la_conversion(self, chemin: str, cle: str):
        """La conversion est finie. Si elle a échoué, on se rabat sur la synthèse."""
        if chemin:
            self._quand_c_est_pret(chemin, cle)
            return
        # PAS DE SILENCE EN CAS D'ÉCHEC. Un système sans décodeur Ogg existe ; la synthèse,
        # elle, ne dépend de rien, et c'est exactement pour ce cas qu'on l'a gardée.
        from lilian import ambiance
        self._pourquoi_pas = _tr("l'enregistrement n'a pas pu être lu ; on joue la version "
                                 "calculée par Lilian")
        self._calculer_a_cote(ambiance.fichier_de_musique(cle=cle), cle)

    def _calculer_a_cote(self, cible, cle: str):
        """Lance la synthèse dans un fil, puis joue le morceau quand le fichier est prêt."""
        from PySide6.QtCore import QThread, Signal

        if getattr(self, "_fil", None) is not None and self._fil.isRunning():
            return                              # une synthèse est déjà en cours

        class _Fil(QThread):
            fini = Signal(str)

            def run(self):
                from lilian import ambiance
                try:
                    self.fini.emit(str(ambiance.rendre(cible, cle=cle)))
                except Exception as e:          # noqa: BLE001 - on veut le dire, pas planter
                    self.erreur = str(e)
                    self.fini.emit("")

        # LE FIL DOIT SURVIVRE À L'OBJET QUI L'A LANCÉ.
        #
        # Sans la liste ci-dessous, la seule référence au fil était `self._fil`. Dès que
        # l'objet `Ambiance` était ramassé — ce qui arrive dès qu'on ferme la fenêtre de
        # réglage, ou à la fin d'un test — Qt détruisait un QThread ENCORE EN MARCHE. Le
        # symptôme visible est l'avertissement « QThread: Destroyed while thread is still
        # running » ; le symptôme invisible est un arrêt brutal du logiciel, car détruire un
        # fil qui écrit un fichier est un comportement indéfini. On garde donc une référence
        # hors de l'objet, et on la retire quand le fil a fini de lui-même.
        self._fil = _Fil(self.parent)
        _FILS_EN_COURS.add(self._fil)
        self._fil.finished.connect(lambda f=self._fil: _FILS_EN_COURS.discard(f))
        self._fil.fini.connect(lambda chemin: self._quand_c_est_pret(chemin, cle))
        self._pourquoi_pas = _tr("synthèse du morceau en cours…")
        self._fil.start()

    def _quand_c_est_pret(self, chemin: str, cle: str):
        """Le fichier vient d'être écrit : on joue, si l'utilisateur veut toujours écouter."""
        self._pourquoi_pas = getattr(self._fil, "erreur", "") if not chemin else ""
        if chemin and active():
            self._preparer(chemin, boucler=not aleatoire())
            if self.effet is not None:
                self.effet.play()

    # ------------------------------------------------------------------ enchaînement
    def _programme(self):
        """L'ordre de lecture, refait dès que le réglage change."""
        from lilian import ambiance
        voulu = (True if aleatoire() else False)
        if self._prog is None or self._prog.aleatoire != voulu:
            self._prog = ambiance.Programme([m.cle for m in ambiance.liste()], aleatoire=voulu)
        return self._prog

    def _enchainer(self) -> None:
        """Passe au morceau suivant quand celui-ci est fini.

        QSoundEffect NE SAIT QUE RÉPÉTER LE MÊME FICHIER : sa boucle infinie rejoue la source, elle
        ne connaît pas de liste. On la met donc sur un seul tour et l'on surveille son état pour
        enchaîner soi-même — c'est ce qui permet l'ordre aléatoire, qu'aucune boucle de Qt ne
        saurait produire.
        """
        if self.effet is None or not active():
            return
        try:
            en_cours = self.effet.isPlaying()
        except Exception:
            return
        if en_cours:
            return
        cle = self._programme().suivant()
        chemin = self._chemin_a_jouer(cle)
        if not chemin:
            return
        self.effet.setSource(QUrl.fromLocalFile(str(chemin)))
        self.effet.setVolume(volume() / 100.0)
        self.effet.play()
        self._en_cours = cle

    def _preparer(self, chemin: str, boucler: bool = True) -> bool:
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
        # UN SEUL TOUR QUAND LES MORCEAUX S'ENCHAÎNENT. La boucle infinie de Qt rejoue LE MÊME
        # fichier : elle ne connaît pas de liste, et laissée en place elle empêcherait le morceau
        # suivant de venir. On la remet quand un seul morceau est demandé.
        self.effet.setLoopCount(int(QSoundEffect.Infinite.value) if boucler else 1)
        self.effet.setSource(QUrl.fromLocalFile(str(chemin)))
        return True

    def en_cours(self) -> str:
        """Clé du morceau qui joue, pour que la fenêtre puisse le dire."""
        return self._en_cours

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
        self._amb = amb
        self._langue = i18n.lang()

        self.case = QCheckBox(_tr("Jouer une musique d'ambiance"))
        self.case.setChecked(active())
        self.case.toggled.connect(self._basculer)
        v.addWidget(self.case)

        # ---- CHOIX DU MORCEAU
        choix = QHBoxLayout()
        choix.addWidget(QLabel(_tr("Morceau")))
        self.liste_morceaux = QComboBox()
        for m in amb.liste():
            titre = _tr(m.titre)
            # Les deux que l'utilisateur a nommés passent devant et portent une étoile : une
            # liste alphabétique les aurait noyés au milieu des autres.
            self.liste_morceaux.addItem(("★ " if m.en_evidence else "") + titre, m.cle)
        i = self.liste_morceaux.findData(morceau_choisi())
        if i >= 0:
            self.liste_morceaux.setCurrentIndex(i)
        self.liste_morceaux.currentIndexChanged.connect(self._morceau)
        choix.addWidget(self.liste_morceaux, 1)
        v.addLayout(choix)

        self.case_aleatoire = QCheckBox(_tr("Tout jouer dans un ordre aléatoire, en boucle"))
        self.case_aleatoire.setChecked(aleatoire())
        self.case_aleatoire.setToolTip(_tr(
            "Les morceaux sont battus comme un jeu de cartes : chacun passe une fois avant que le "
            "tour ne recommence, et jamais deux fois de suite. Tirer au hasard à chaque fois "
            "donnerait des répétitions immédiates, qui s'entendent comme un défaut."))
        self.case_aleatoire.toggled.connect(self._aleatoire)
        self.liste_morceaux.setEnabled(not aleatoire())
        v.addWidget(self.case_aleatoire)

        credit = QLabel(amb.credit(self._langue, morceau_choisi()))
        credit.setWordWrap(True)
        credit.setMaximumWidth(520)
        credit.setStyleSheet("color: palette(mid);")
        self.credit = credit
        v.addWidget(credit)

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

    def _morceau(self, _i: int) -> None:
        cle = self.liste_morceaux.currentData()
        if not cle:
            return
        poser_le_morceau(str(cle))
        self.credit.setText(self._amb.credit(self._langue, str(cle)))
        self.ambiance.rejouer()

    def _aleatoire(self, on: bool) -> None:
        poser_l_aleatoire(on)
        # Le choix du morceau ne sert plus à rien quand tout s'enchaîne : le griser le dit mieux
        # qu'une note, et évite de laisser croire qu'il est ignoré par erreur.
        self.liste_morceaux.setEnabled(not on)
        self.ambiance.rejouer()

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
        """Choisit un fichier, et le CONVERTIT s'il n'est pas déjà un WAV.

        Le sélecteur n'acceptait que le WAV, ce qui revenait à demander à l'utilisateur de
        convertir lui-même ses enregistrements avant de les donner au logiciel — un travail
        imposé sans raison, puisque la machine sait le faire. Il accepte désormais les formats
        courants, audio comme vidéo, et ne garde du film que la bande-son.

        La conversion n'a lieu QU'UNE FOIS : le nom du fichier produit porte la taille et la
        date du fichier d'origine, de sorte que redésigner le même fichier retrouve la
        conversion déjà faite, et que modifier le fichier en refait une.
        """
        nom, _f = QFileDialog.getOpenFileName(
            self, _tr("Fichier de musique"), "",
            _tr("Audio et vidéo (*.wav *.mp3 *.m4a *.aac *.ogg *.oga *.opus *.flac *.wma "
                "*.mp4 *.m4v *.mkv *.avi *.mov *.webm);;Tous les fichiers (*)"))
        if not nom:
            return
        from pathlib import Path as _P
        from lilian import ambiance as _amb
        src = _P(nom)
        if src.suffix.lower() != ".wav":
            cible = _amb.dossier_des_sons() / ("importe-" + _amb._nom_de_fichier_sur(src) + ".wav")
            if _amb.est_lisible(cible):
                nom = str(cible)                      # déjà converti : on reprend le fichier
            else:
                from PySide6.QtWidgets import QProgressDialog
                from PySide6.QtCore import Qt as _Qt
                barre = QProgressDialog(
                    _tr("Extraction de la bande-son…\n%s") % src.name,
                    _tr("Annuler"), 0, 100, self)
                barre.setWindowModality(_Qt.WindowModal)
                barre.setMinimumDuration(300)
                barre.setValue(0)
                try:
                    fait = _amb.convertir_en_wav(
                        src, cible, avancement=lambda f: barre.setValue(int(100 * f)))
                finally:
                    barre.close()
                if fait is None:
                    QMessageBox.warning(
                        self, _tr("Fichier de musique"),
                        _tr("Ce fichier n'a pas pu être décodé.\n\nIl est peut-être abîmé, ou "
                            "bien ce système n'a pas le décodeur qu'il demande. Un fichier WAV "
                            "fonctionne toujours, sans décodeur."))
                    return
                nom = str(fait)
        self.champ.setText(nom)
        poser(fichier=nom)
        if self.case.isChecked():
            self.ambiance.appliquer(True)

    def _vider(self) -> None:
        self.champ.clear()
        poser(fichier="")
        if self.case.isChecked():
            self.ambiance.appliquer(True)
