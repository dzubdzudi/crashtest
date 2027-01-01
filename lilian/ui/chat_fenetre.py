"""Le chat à l'écran : une fenêtre sans cadre, transparente, et TOUJOURS DEVANT.

POURQUOI UNE FENÊTRE ET NON UN WIDGET DANS L'INTERFACE
------------------------------------------------------
Dessiner le chat dans la fenêtre principale serait plus simple, et faux : il disparaîtrait
derrière le moindre panneau, derrière une boîte de dialogue, derrière la vue 3D. La demande est
l'inverse — rien ne doit le cacher, quelle que soit la fenêtre qui passe devant. Cela exige une
fenêtre de premier niveau portant `WindowStaysOnTopHint`, c'est-à-dire un objet que le
gestionnaire de fenêtres tient au-dessus de TOUT, y compris des fenêtres d'autres programmes.

Ce drapeau est une chose qu'on impose au bureau de quelqu'un. Il est donc révocable : le réglage
`chat_devant` le retire, et `chat_actif` retire le chat entièrement. Le chat est d'ailleurs
ÉTEINT par défaut, comme la musique — un logiciel de chimie qui lâche un animal sur l'écran au
premier lancement serait une mauvaise surprise, pas une bonne.

CE QUI EST FAIT ICI, ET CE QUI NE L'EST PAS
-------------------------------------------
Fait : la fenêtre toujours devant, le tirage au sort de la robe et du style, les animations de
repos (queue, oreilles, clignement, respiration), et le fait de prendre le chat par la nuque —
la nuque reste sous le curseur et le corps balance, comme sur la photo de référence.

Pas encore fait, et annoncé comme tel : les deux modes de déplacement (bas d'écran et libre), le
sommeil en boule à des endroits au hasard, la caresse en agitant le curseur, le miaulement après
dix secondes de maintien, et le mode chasse sur la touche X.
"""
from __future__ import annotations

import random
from typing import Optional

from PySide6.QtCore import QPoint, QSettings, Qt, QTimer
from PySide6.QtGui import QCursor, QPainter
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from lilian.ui import chat_sprite as CS
from lilian.ui.chat_vie import Cerveau, Monde


def _tr(s: str) -> str:
    """Traduit un texte d'interface."""
    try:
        from lilian.traduction import tr_texte
    except Exception:
        return s
    return tr_texte(s)

CLE_ACTIF = "chat_actif"
CLE_DEVANT = "chat_devant"
CLE_TAILLE = "chat_taille"
CLE_MODE = "chat_mode"

#: Cadence de rafraîchissement. Trente images par seconde suffisent largement pour un
#: balancement de queue, et coûtent assez peu pour ne pas se voir dans l'usage du processeur
#: pendant un calcul — ce qui compte dans un logiciel dont le métier est de calculer.
MS_PAR_IMAGE = 33


def _reglages() -> QSettings:
    return QSettings("Lilian", "Lilian")


def _bool(cle: str, defaut: bool) -> bool:
    v = _reglages().value(cle, defaut)
    if isinstance(v, str):
        return v.strip().lower() not in ("false", "0", "no", "")
    return bool(v)


def actif() -> bool:
    """Le chat est-il demandé ? ÉTEINT par défaut, comme la musique."""
    return _bool(CLE_ACTIF, False)


def devant() -> bool:
    """Doit-il passer devant toutes les fenêtres ? Oui par défaut : c'est sa raison d'être."""
    return _bool(CLE_DEVANT, True)


def taille() -> int:
    """Côté du sprite, en pixels."""
    try:
        return max(40, min(200, int(_reglages().value(CLE_TAILLE, CS.TAILLE))))
    except (TypeError, ValueError):
        return CS.TAILLE


def mode() -> str:
    """« bas » : il vit en bas de l'écran. « libre » : il va partout."""
    v = str(_reglages().value(CLE_MODE, "bas") or "bas")
    return v if v in ("bas", "libre") else "bas"


def poser_mode(v: str):
    _reglages().setValue(CLE_MODE, v if v in ("bas", "libre") else "bas")


def poser_actif(on: bool):
    _reglages().setValue(CLE_ACTIF, bool(on))


def poser_devant(on: bool):
    _reglages().setValue(CLE_DEVANT, bool(on))


class FenetreChat(QWidget):
    """La fenêtre qui porte le chat. Une seule par session."""

    def __init__(self, parent=None, rng: Optional[random.Random] = None):
        super().__init__(None)           # SANS PARENT : une fenêtre enfant ne passe pas devant
        self._rng = rng or random.Random()
        self.robe, self.style = CS.au_hasard(self._rng)
        self.anim = CS.Anim(t=0.0, graine=self._rng.randrange(1000))
        self.cerveau = Cerveau(mode=mode(), _rng=self._rng)
        self.pose = "assis"
        self._cote = taille()
        self._porte = False
        self._appui = None                # instant du dernier appui, pour le miaulement à 10 s
        self._derniere_souris = None      # dernière position du curseur SUR le corps
        self._hote = None                 # la fenêtre principale, pour y trouver des boutons
        self._boutons = []
        self._boutons_age = 0.0
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._poser_les_drapeaux()
        self.resize(self._cote, self._cote)
        self._horloge = QTimer(self)
        self._horloge.timeout.connect(self._battement)
        self._horloge.setInterval(MS_PAR_IMAGE)

    # ------------------------------------------------------------------ fenêtre
    def _poser_les_drapeaux(self):
        """`Tool` plutôt que `Window` : pas d'entrée dans la barre des tâches, pas de vignette
        dans le sélecteur de fenêtres. Un chat n'est pas un document ouvert."""
        f = Qt.Tool | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint
        if devant():
            f |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(f)

    def appliquer_les_reglages(self):
        """Relit les réglages et se montre ou se cache en conséquence.

        Les drapeaux de fenêtre ne peuvent pas être changés sur une fenêtre visible sans la
        recréer : Qt la détruit et la reconstruit, ce qui la fait disparaître. On la cache donc
        d'abord, puis on la remontre — sinon basculer « toujours devant » laissait un chat
        invisible que seul un redémarrage ramenait.
        """
        visible = self.isVisible()
        if visible:
            self.hide()
        self._poser_les_drapeaux()
        self._cote = taille()
        self.resize(self._cote, self._cote)
        if actif():
            self.montrer()
        elif visible:
            self.cacher()

    def montrer(self):
        if not self._horloge.isActive():
            self._horloge.start()
        self.show()
        self.raise_()

    def cacher(self):
        self._horloge.stop()
        self.hide()

    def changer_de_chat(self):
        """Retire une robe et un style au sort — ce qui arrive à chaque fois qu'on le montre."""
        self.robe, self.style = CS.au_hasard(self._rng)
        self.anim.graine = self._rng.randrange(1000)
        self.update()

    # ------------------------------------------------------------------ vie
    def poser_l_hote(self, fenetre):
        """Dit au chat quelle fenêtre regarder pour trouver des boutons où dormir."""
        self._hote = fenetre

    def _rectangles_des_boutons(self):
        """Les boutons VISIBLES de l'application, en coordonnées d'écran.

        Relevés toutes les deux secondes et non à chaque image : parcourir l'arbre des widgets
        trente fois par seconde pour un chat qui dort serait un gaspillage visible dans l'usage
        du processeur — or ce logiciel sert d'abord à calculer.

        Seuls les boutons VISIBLES comptent : un bouton dans un onglet caché a bien des
        coordonnées, mais un chat endormi dessus dormirait dans le vide.
        """
        if self._hote is None:
            return []
        from PySide6.QtWidgets import QAbstractButton
        out = []
        for b in self._hote.findChildren(QAbstractButton):
            if not b.isVisible() or b.width() < 24 or b.height() < 14:
                continue
            c = b.mapToGlobal(b.rect().topLeft())
            out.append((float(c.x()), float(c.y()), float(b.width()), float(b.height())))
        return out[:120]

    def _monde(self) -> Monde:
        """Ce que le cerveau sait de l'écran. `availableGeometry` et non `geometry` : la barre
        des tâches n'est pas du sol, et un chat qui marche dessous est un chat caché."""
        ecran = self.screen() or QApplication.primaryScreen()
        r = ecran.availableGeometry() if ecran is not None else None
        q = QCursor.pos()
        if self._boutons_age <= 0.0:
            self._boutons = self._rectangles_des_boutons()
            self._boutons_age = 2.0
        if r is None:
            return Monde(0, 0, 1280, 800, (q.x(), q.y()), self._cote, list(self._boutons))
        return Monde(r.x(), r.y(), r.width(), r.height(), (q.x(), q.y()), self._cote,
                     list(self._boutons))

    def _battement(self):
        dt = MS_PAR_IMAGE / 1000.0
        self.anim.t += dt
        self._boutons_age -= dt
        if self._porte:
            self._suivre_le_curseur()
            self._peut_etre_miauler()
        else:
            monde = self._monde()
            self.cerveau.avancer(dt, monde)
            self.pose = self.cerveau.pose()
            self.move(int(self.cerveau.x), int(self.cerveau.y))
        self.update()

    def _peut_etre_miauler(self):
        """Tenu dix secondes sans être lâché, il proteste."""
        if self._appui is None:
            return
        from time import monotonic
        if monotonic() - self._appui > 10.0:
            self._appui = monotonic() + 3.0      # il miaule, puis se tait un moment
            self.pose = "miaule"

    def signaler(self, px: float, py: float, duree: float = 2.4):
        """« Il se passe quelque chose à cet endroit de l'écran. »

        C'est par ici que le logiciel parle au chat : une molécule qu'on vient de dessiner, un
        résultat qui s'affiche. Le chat lève la tête dans cette direction. Il ne se déplace pas :
        un animal qui accourt à chaque trait de crayon deviendrait vite insupportable.
        """
        self.cerveau.regarder(px, py, duree)

    def chasser(self, on: bool):
        """Mode chasse : il poursuit le curseur. Bascule par la touche X."""
        self.cerveau.chasse = bool(on)
        self.cerveau.reste = 0.0

    def _suivre_le_curseur(self):
        """LA NUQUE SOUS LA SOURIS, et non le coin de la fenêtre.

        Le point d'accroche de la pose « porté » est la nuque. Placer la fenêtre de façon que son
        coin haut-gauche tombe sur le curseur mettrait la souris à côté de l'oreille ; c'est la
        nuque qu'on tient, donc c'est elle qui doit être sous le doigt.
        """
        ax, ay = CS.ancrage("porte", self._cote)
        q = QCursor.pos()
        self.move(QPoint(int(q.x() - ax), int(q.y() - ay)))

    def prendre(self):
        """Soulève le chat par la nuque."""
        from time import monotonic
        self._porte = True
        self._appui = monotonic()
        self.cerveau.prendre()
        self.pose = "porte"
        self._suivre_le_curseur()
        self.update()

    def poser(self):
        """Le repose. S'il est en l'air, il tombe ; au sol, il se rassoit."""
        self._porte = False
        self._appui = None
        monde = self._monde()
        self.cerveau.x, self.cerveau.y = float(self.x()), float(self.y())
        self.cerveau.poser(monde)
        self.pose = self.cerveau.pose()
        self.update()

    def keyPressEvent(self, e):
        """X bascule le mode chasse, comme demandé."""
        if e.key() == Qt.Key_X:
            self.chasser(not self.cerveau.chasse)
            e.accept()
            return
        super().keyPressEvent(e)

    # ------------------------------------------------------------------ souris
    def mouseMoveEvent(self, e):
        """Le curseur se promène SUR le chat : c'est une caresse s'il s'agite.

        La fenêtre ne reçoit ces événements que lorsque le curseur est au-dessus d'elle, donc
        au-dessus du chat : il n'y a rien à vérifier de plus. Le cerveau décide si l'agitation
        suffit — un simple passage en ligne droite ne doit pas déclencher de ronronnement.
        """
        q = e.position() if hasattr(e, "position") else e.pos()
        if self._derniere_souris is not None and not self._porte:
            self.cerveau.frotter(q.x() - self._derniere_souris[0],
                                 q.y() - self._derniere_souris[1],
                                 MS_PAR_IMAGE / 1000.0)
        self._derniere_souris = (q.x(), q.y())
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self._derniere_souris = None
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.poser() if self._porte else self.prendre()
            e.accept()
            return
        super().mousePressEvent(e)

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            CS.dessiner(p, self.robe, self.style, self.pose, self._cote, 0.0, 0.0, self.anim,
                        miroir=self.cerveau.miroir, regard=self.cerveau.regard)
        finally:
            p.end()


_FENETRE: Optional[FenetreChat] = None


def fenetre(parent=None) -> FenetreChat:
    """La fenêtre du chat, créée au premier appel.

    Une seule : deux fenêtres « toujours devant » se disputeraient le dessus de l'écran, et le
    gestionnaire de fenêtres les ferait clignoter l'une par-dessus l'autre.
    """
    global _FENETRE
    if _FENETRE is None:
        _FENETRE = FenetreChat(parent)
    return _FENETRE


def appliquer(parent=None):
    """À appeler au démarrage et après un changement de réglage."""
    f = fenetre(parent)
    if parent is not None:
        f.poser_l_hote(parent.window() if hasattr(parent, "window") else parent)
    if actif():
        f.changer_de_chat()
        f.appliquer_les_reglages()
        ecran = QApplication.primaryScreen()
        if ecran is not None and f.pos().isNull():
            r = ecran.availableGeometry()
            f.move(r.right() - f.width() - 40, r.bottom() - f.height() - 40)
    else:
        f.cacher()
    return f


class FenetreReglageChat(QDialog):
    """Le réglage du chat : l'allumer, le mettre devant ou non, choisir sa taille.

    Le bouton « un autre chat » est là parce que le tirage au sort est silencieux : sans lui, on
    ne peut pas voir les autres robes sans éteindre et rallumer, ce qui ressemble à une panne.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Le chat"))
        lay = QVBoxLayout(self)
        self.chk_actif = QCheckBox(_tr("Montrer le chat"))
        self.chk_actif.setChecked(actif())
        self.chk_actif.setToolTip(_tr("Éteint par défaut. Le chat apparaît dans un coin de "
                                      "l'écran et vit sa vie."))
        lay.addWidget(self.chk_actif)
        self.chk_devant = QCheckBox(_tr("Toujours devant les autres fenêtres"))
        self.chk_devant.setChecked(devant())
        self.chk_devant.setToolTip(_tr("Rien ne le cache, pas même une fenêtre d'un autre "
                                       "programme. Décocher le laisse passer derrière."))
        lay.addWidget(self.chk_devant)
        rang = QHBoxLayout()
        rang.addWidget(QLabel(_tr("Taille :")))
        self.taille = QSpinBox()
        self.taille.setRange(40, 200)
        self.taille.setSuffix(" px")
        self.taille.setValue(taille())
        rang.addWidget(self.taille)
        rang.addStretch(1)
        b_autre = QPushButton(_tr("Un autre chat"))
        b_autre.setToolTip(_tr("Retire une robe et un style au sort parmi les %d robes.")
                           % len(CS.ROBES))
        b_autre.clicked.connect(lambda: fenetre().changer_de_chat())
        rang.addWidget(b_autre)
        lay.addLayout(rang)
        rang2 = QHBoxLayout()
        rang2.addWidget(QLabel(_tr("Où il vit :")))
        self.mode = QComboBox()
        self.mode.addItem(_tr("en bas de l'écran"), "bas")
        self.mode.addItem(_tr("partout sur l'écran"), "libre")
        self.mode.setCurrentIndex(0 if mode() == "bas" else 1)
        self.mode.setToolTip(_tr("En bas : il se promène le long du bord inférieur, et grimpe "
                                 "parfois jusqu'au plafond. Partout : il va où il veut."))
        self.mode.currentIndexChanged.connect(self._appliquer)
        rang2.addWidget(self.mode)
        rang2.addStretch(1)
        lay.addLayout(rang2)
        lay.addWidget(QLabel(_tr("Touche X : mode chasse — il poursuit le curseur.")))
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#5c6170;font-size:11px;")
        lay.addWidget(self.etat)
        b = QPushButton(_tr("Fermer"))
        b.clicked.connect(self.accept)
        lay.addWidget(b, 0, Qt.AlignRight)
        for w in (self.chk_actif, self.chk_devant):
            w.toggled.connect(self._appliquer)
        self.taille.valueChanged.connect(self._appliquer)
        self._appliquer()

    def _appliquer(self, *_a):
        poser_actif(self.chk_actif.isChecked())
        poser_devant(self.chk_devant.isChecked())
        poser_mode(self.mode.currentData())
        fenetre().cerveau.mode = mode()
        _reglages().setValue(CLE_TAILLE, int(self.taille.value()))
        f = appliquer(self.parent())
        self.etat.setText(_tr("Robe tirée : %s (style %s).") % (_tr(f.robe.nom), f.style)
                          if actif() else _tr("Le chat est éteint."))
