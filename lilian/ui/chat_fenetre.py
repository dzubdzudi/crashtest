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
from typing import List, Optional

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
CLE_NOMBRE = "chat_nombre"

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
    """Y a-t-il des chats ? ÉTEINT par défaut, comme la musique.

    Le réglage historique `chat_actif` reste lu pour ne pas perdre le choix de ceux qui l'avaient
    déjà activé, mais c'est le NOMBRE qui décide : zéro chat, c'est éteint.
    """
    if _reglages().value(CLE_NOMBRE, None) is not None:
        return nombre() > 0
    return _bool(CLE_ACTIF, False)


def devant() -> bool:
    """Doit-il passer devant toutes les fenêtres ? Oui par défaut : c'est sa raison d'être."""
    return _bool(CLE_DEVANT, True)


def cote_pour(chaton: bool) -> int:
    """Le côté de la fenêtre d'un chat, en pixels. Un chaton en fait la MOITIÉ.

    POURQUOI LA TAILLE ET NON LES PROPORTIONS
    -----------------------------------------
    Le chaton se distinguait jusqu'ici par ses seules proportions : grosse tête, corps tassé,
    pattes courtes — dessiné dans une fenêtre de la même taille que l'adulte. À côté d'un
    adulte, on voyait donc deux chats de même stature dont l'un avait un gros crâne, ce qui se
    lit comme une race, pas comme un âge. Un chaton est d'abord PETIT ; les proportions ne font
    que confirmer. Les deux ensemble, et l'âge se lit d'un coup d'œil.
    """
    return max(24, int(taille() * (0.5 if chaton else 1.0)))


#: Les bornes des réglages, DÉFINIES UNE SEULE FOIS.
#:
#: POURQUOI DES CONSTANTES PLUTÔT QUE DES NOMBRES ÉCRITS SUR PLACE
#: ---------------------------------------------------------------
#: Elles l'étaient : « 1000 » dans le réglage de la taille, « 200 » dans la fonction qui la
#: relit ; « 20 » dans le compteur de chats, « 8 » dans la fonction qui le relit. Élargir les
#: contrôles n'a donc rien changé — la valeur saisie était bien enregistrée, puis ramenée à
#: l'ancienne borne à chaque lecture. L'utilisateur voyait un curseur qui monte jusqu'à mille
#: et un chat qui refusait de dépasser deux cents, ce qui est la pire forme de défaut : le
#: logiciel dit oui et fait non.
#:
#: Une borne écrite à deux endroits finit toujours par diverger, et rien ne le signale. Elles
#: sont donc ici, et un test vérifie que les contrôles s'y accordent.
TAILLE_MIN, TAILLE_MAX = 40, 1000
NOMBRE_MAX = 20


def taille() -> int:
    """Côté du sprite, en pixels."""
    try:
        return max(TAILLE_MIN, min(TAILLE_MAX,
                                   int(_reglages().value(CLE_TAILLE, CS.TAILLE))))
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
        self.chaton = self._rng.random() < 0.3
        self.anim = CS.Anim(t=0.0, graine=self._rng.randrange(1000))
        self.cerveau = Cerveau(mode=mode(), _rng=self._rng)
        self.pose = "assis"
        self._cote = cote_pour(self.chaton)
        self._porte = False
        self._appui = None                # instant du dernier appui, pour le miaulement à 10 s
        self._derniere_souris = None      # dernière position du curseur SUR le corps
        self._miaule_jusqu_a = 0.0
        self._miaou = None
        self._hote = None                 # la fenêtre principale, pour y trouver des boutons
        self._boutons = []
        self._boutons_age = 0.0
        # SANS CECI, LA CARESSE NE PEUT PAS FONCTIONNER.
        #
        # Qt n'envoie `mouseMoveEvent` que pendant un clic maintenu, sauf si le suivi de souris
        # est demandé explicitement. La caresse était donc branchée sur un événement qui
        # n'arrivait jamais : passer le curseur sur le chat ne produisait rien du tout.
        self.setMouseTracking(True)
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
        self.cerveau.mode = mode()       # relu ici, sinon changer de mode ne fait rien
        self._cote = cote_pour(self.chaton)
        self.resize(self._cote, self._cote)
        if actif():
            self.montrer()
        else:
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
        """Retire une robe, un style et un âge au sort.

        N'EST APPELÉ QUE PAR LE BOUTON « UN AUTRE CHAT ». Cette méthode était aussi appelée par
        `appliquer()`, donc à chaque ouverture du réglage et à chaque changement de taille : le
        chat changeait de couleur sous les yeux de l'utilisateur, sans qu'il ait rien demandé.
        Un compagnon qu'on ne reconnaît plus d'une fois sur l'autre n'est pas un compagnon.
        """
        self.robe, self.style = CS.au_hasard(self._rng)
        self.chaton = self._rng.random() < 0.3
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
        from PySide6.QtWidgets import QAbstractButton, QPushButton, QToolBar
        out = []
        for b in self._hote.findChildren(QAbstractButton):
            if not b.isVisible() or b.width() < 24 or b.height() < 14:
                continue
            c = b.mapToGlobal(b.rect().topLeft())
            out.append((float(c.x()), float(c.y()), float(b.width()), float(b.height()),
                        self._importance(b, QPushButton, QToolBar)))
        # Les plus importants d'abord : si la liste est tronquée, ce sont les boutons utiles
        # qui survivent, et non les cent vingt premiers de l'arbre des widgets.
        out.sort(key=lambda r: -r[4])
        return out[:120]

    @staticmethod
    def _importance(b, QPushButton, QToolBar) -> float:
        """À quel point ce bouton compte. Sert à choisir sur LEQUEL aller dormir.

        POURQUOI UNE NOTE ET NON UNE LISTE DE NOMS
        -------------------------------------------
        La tentation était d'écrire les noms des boutons qui comptent — « Lancer », « Docker »,
        « Optimiser ». C'eût été faux de trois façons : la liste vieillit à chaque bouton
        ajouté, elle ne marche que dans une langue, et elle ne dit rien des boutons des
        fenêtres que l'on ouvre. On note donc ce qui se mesure sur le widget lui-même, ce qui
        reste juste quoi qu'on ajoute au logiciel :

          * le bouton PAR DÉFAUT d'une fenêtre est celui que la touche Entrée déclenche, donc
            l'action principale : c'est le signal le plus fort et il vaut un facteur trois ;
          * la SURFACE dit l'intention du concepteur — on fait grand ce qui est important ;
          * un bouton DÉSACTIVÉ ne gêne personne, puisqu'on ne peut pas cliquer dessus ;
          * une case à cocher ou un bouton radio n'est presque jamais l'action principale ;
          * un bouton de BARRE D'OUTILS est une action fréquente, donc une bonne cible.
        """
        note = 1.0
        if isinstance(b, QPushButton) and b.isDefault():
            note *= 3.0
        aire = b.width() * b.height()
        note *= max(0.45, min(2.6, (aire / 2600.0) ** 0.5))
        if not b.isEnabled():
            note *= 0.25
        if b.isCheckable() and not isinstance(b, QPushButton):
            note *= 0.4
        try:
            if b.parent() is not None and isinstance(b.parent(), QToolBar):
                note *= 1.6
        except Exception:
            pass
        return note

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
            self._verifier_la_prise()
            if self._porte:
                self._suivre_le_curseur()
                self._peut_etre_miauler()
        if not self._porte:
            monde = self._monde()
            self.cerveau.avancer(dt, monde)
            self.pose = self.cerveau.pose()
            # LA PHASE DU BOND, transmise au dessin. Sans elle, la pose « saut » est la même
            # image du décollage à la réception et le chat glisse en l'air au lieu de bondir.
            self.anim.saut = self.cerveau.phase_du_saut()
            self.move(int(self.cerveau.x), int(self.cerveau.y))
        self.update()

    def _peut_etre_miauler(self):
        """Tenu dix secondes sans être lâché, il proteste — PUIS REPREND LA POSE PORTÉE.

        Il restait en pose « miaule » jusqu'au relâchement : un chat tenu par la nuque, assis en
        l'air, la gueule ouverte en permanence. Le miaulement est un ÉVÉNEMENT, il dure une
        seconde et demie et l'on revient à ce qu'on faisait.
        """
        from time import monotonic
        if self._miaule_jusqu_a and monotonic() < self._miaule_jusqu_a:
            self.pose = "miaule"
            return
        # IL NE MIAULE PLUS PARCE QU'ON LE TIENT.
        #
        # Le chat tenu depuis plus de dix secondes miaulait et prenait la pose correspondante.
        # À l'usage, le geste le plus courant est de l'attraper pour le DÉPLACER quelque part,
        # et le déplacement prend facilement dix secondes : le miaulement se déclenchait donc
        # presque à chaque fois, sans rien dire de ce que faisait l'utilisateur. Un signal qui
        # se répète à chaque geste ordinaire cesse d'être un signal. Il reste le miaulement du
        # relâchement, qui, lui, marque un vrai changement.
        self.pose = "porte"

    def miauler(self):
        """Fait entendre le miaulement. Sans son, « il miaule » n'est qu'un dessin de gueule."""
        try:
            from PySide6.QtMultimedia import QSoundEffect
            from PySide6.QtCore import QUrl
            from lilian import ambiance
            if self._miaou is None:
                self._miaou = QSoundEffect(self)
                self._miaou.setSource(QUrl.fromLocalFile(
                    str(ambiance.fichier_de_miaou(chaton=self.chaton))))
                self._miaou.setVolume(0.55)
            self._miaou.play()
        except Exception:
            pass                       # pas de son disponible : le dessin reste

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
        """Soulève le chat par la nuque.

        LA SOURIS EST CAPTURÉE, et c'est ce qui rend le relâchement fiable.
        Sans capture, les événements vont à la fenêtre qui se trouve sous le curseur. Or la
        fenêtre du chat se REPLACE sous le curseur à chaque image : au moment du second clic,
        elle vient de bouger, et le clic part parfois à la fenêtre d'en dessous — d'où
        « relâcher les chats est galère et souvent ça marche pas ». Avec `grabMouse`, tous les
        événements de souris viennent ici tant que le chat est tenu, quoi qu'il y ait dessous.
        """
        from time import monotonic
        self._porte = True
        self._appui = monotonic()
        self.cerveau.prendre()
        self.pose = "porte"
        self._suivre_le_curseur()
        try:
            self.grabMouse()
        except Exception:
            pass                 # la capture est un confort : sans elle on retombe sur l'ancien
        self.update()

    def poser(self):
        """Le repose. S'il est en l'air, il tombe ; au sol, il se rassoit."""
        if not self._porte:
            return               # reposer un chat qu'on ne tient pas n'a pas de sens
        self._porte = False
        self._appui = None
        try:
            self.releaseMouse()
        except Exception:
            pass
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
        if self._porte:
            self._a_glisse = True        # un cliquer-glisser : le lâcher reposera le chat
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
        """Un clic le prend, un autre le repose.

        Le relâchement ne marchait pas, et la cause est bête : en pose « porté », la fenêtre
        suit le curseur à chaque image. Le second clic tombait donc sur une fenêtre qui venait
        de se déplacer sous lui, et Qt ne le reliait pas toujours au même widget. On repose
        maintenant aussi sur le RELÂCHEMENT du bouton, ce qui donne deux occasions plutôt qu'une
        et rend le geste sûr : cliquer, ou cliquer-glisser-lâcher, reposent tous deux le chat.
        """
        if e.button() == Qt.LeftButton:
            if self._porte:
                self.poser()
            else:
                self.prendre()
                self._pris_a = __import__("time").monotonic()
                self._a_glisse = False
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        """Lâcher le bouton repose le chat, SAUF juste après l'avoir pris.

        Les deux gestes doivent marcher, parce que les deux sont naturels : cliquer pour
        prendre puis cliquer pour reposer, et cliquer-glisser-lâcher. Le délai distingue les
        deux — en deçà d'un quart de seconde sans avoir bougé, c'est le premier clic d'un
        cliquer-pour-prendre, et le chat reste en main.
        """
        from time import monotonic
        if e.button() == Qt.LeftButton and self._porte:
            assez_long = monotonic() - getattr(self, "_pris_a", 0.0) > 0.25
            if assez_long or getattr(self, "_a_glisse", False):
                self.poser()
                e.accept()
                return
        super().mouseReleaseEvent(e)

    def _verifier_la_prise(self):
        """Filet de sécurité, appelé à chaque image : on ne reste pas accroché pour rien.

        Un événement de relâchement peut se perdre — fenêtre qui disparaît, capture volée par
        le système, clic parti pendant un gel de l'interface. Le chat restait alors collé au
        curseur sans moyen de s'en défaire, ce qui est le pire des deux défauts possibles. On
        regarde donc l'état RÉEL des boutons : si l'on croit tenir le chat depuis plus d'une
        demi-seconde alors qu'aucun bouton n'est enfoncé et que le curseur s'est éloigné de la
        nuque, c'est qu'on ne le tient plus.
        """
        if not self._porte:
            return
        from time import monotonic
        if monotonic() - getattr(self, "_pris_a", 0.0) < 0.5:
            return
        try:
            from PySide6.QtWidgets import QApplication
            if QApplication.mouseButtons() != Qt.NoButton:
                return
            ax, ay = CS.ancrage("porte", self._cote)
            q = QCursor.pos()
            loin = abs(q.x() - (self.x() + ax)) + abs(q.y() - (self.y() + ay))
            if loin > max(40, self._cote * 0.75):
                self.poser()
        except Exception:
            pass

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, _e):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            CS.dessiner(p, self.robe, self.style, self.pose, self._cote, 0.0, 0.0, self.anim,
                        miroir=self.cerveau.miroir, regard=self.cerveau.regard,
                        chaton=self.chaton)
        finally:
            p.end()


#: Les chats vivants. Plusieurs, et chacun indépendant : sa robe, son âge, son cerveau et ses
#: phases d'animation lui appartiennent. C'est la raison de la graine par chat — deux chats qui
#: battraient de la queue à l'unisson se verraient immédiatement comme un seul chat dupliqué.
_CHATS: List["FenetreChat"] = []


def nombre() -> int:
    """Combien de chats. ZÉRO par défaut."""
    try:
        return max(0, min(NOMBRE_MAX, int(_reglages().value(CLE_NOMBRE, 0))))
    except (TypeError, ValueError):
        return 0


def poser_nombre(n: int):
    _reglages().setValue(CLE_NOMBRE, max(0, min(NOMBRE_MAX, int(n))))


def chats() -> List["FenetreChat"]:
    """Les chats actuellement vivants."""
    return list(_CHATS)


def fenetre(parent=None) -> "FenetreChat":
    """Le premier chat, créé au besoin. Gardée pour les appels qui n'en veulent qu'un."""
    if not _CHATS:
        _CHATS.append(FenetreChat(parent))
    return _CHATS[0]


def _ajuster_le_nombre(n: int, parent=None):
    """Crée ou retire des chats pour en avoir exactement `n`.

    Les chats EXISTANTS ne sont pas touchés : on n'ajoute qu'à la fin et on ne retire que par la
    fin. Recréer toute la troupe à chaque changement ferait changer de robe ceux qui étaient
    déjà là, ce qui est précisément le défaut qu'on vient de corriger ailleurs.
    """
    while len(_CHATS) > n:
        f = _CHATS.pop()
        f.cacher()
        f.deleteLater()
    while len(_CHATS) < n:
        f = FenetreChat(parent)
        if parent is not None:
            f.poser_l_hote(parent.window() if hasattr(parent, "window") else parent)
        _CHATS.append(f)


def appliquer(parent=None):
    """À appeler au démarrage et après un changement de réglage."""
    voulu = nombre() if actif() else 0
    _ajuster_le_nombre(voulu, parent)
    ecran = QApplication.primaryScreen()
    for k, f in enumerate(_CHATS):
        if parent is not None:
            f.poser_l_hote(parent.window() if hasattr(parent, "window") else parent)
        f.appliquer_les_reglages()
        if ecran is not None and f.pos().isNull():
            r = ecran.availableGeometry()
            f.move(r.right() - f.width() - 40 - k * (f.width() + 30),
                   r.bottom() - f.height() - 40)
    return _CHATS[0] if _CHATS else None


def chasser_tout(on: bool):
    """Bascule le mode chasse pour TOUS les chats — c'est ce que fait la touche X."""
    for f in _CHATS:
        f.chasser(on)


def en_chasse() -> bool:
    return any(f.cerveau.chasse for f in _CHATS)


def signaler_a_tous(px: float, py: float, duree: float = 2.4):
    for f in _CHATS:
        f.signaler(px, py, duree)


class FenetreReglageChat(QDialog):
    """Le réglage du chat : l'allumer, le mettre devant ou non, choisir sa taille.

    Le bouton « un autre chat » est là parce que le tirage au sort est silencieux : sans lui, on
    ne peut pas voir les autres robes sans éteindre et rallumer, ce qui ressemble à une panne.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(_tr("Le chat"))
        lay = QVBoxLayout(self)
        rang0 = QHBoxLayout()
        rang0.addWidget(QLabel(_tr("Nombre de chats :")))
        self.nombre = QSpinBox()
        self.nombre.setRange(0, NOMBRE_MAX)
        self.nombre.setValue(nombre())
        self.nombre.setToolTip(_tr("Zéro par défaut, vingt au plus. Chaque chat est "
                                   "indépendant : sa robe, son âge et ce qu'il fait lui "
                                   "appartiennent."))
        rang0.addWidget(self.nombre)
        rang0.addStretch(1)
        lay.addLayout(rang0)
        self.chk_devant = QCheckBox(_tr("Toujours devant les autres fenêtres"))
        self.chk_devant.setChecked(devant())
        self.chk_devant.setToolTip(_tr("Rien ne le cache, pas même une fenêtre d'un autre "
                                       "programme. Décocher le laisse passer derrière."))
        lay.addWidget(self.chk_devant)
        rang = QHBoxLayout()
        rang.addWidget(QLabel(_tr("Taille :")))
        self.taille = QSpinBox()
        self.taille.setRange(TAILLE_MIN, TAILLE_MAX)
        self.taille.setSuffix(" px")
        self.taille.setValue(taille())
        rang.addWidget(self.taille)
        rang.addStretch(1)
        b_autre = QPushButton(_tr("Un autre chat"))
        b_autre.setToolTip(_tr("Retire une robe et un style au sort parmi les %d robes.")
                           % len(CS.ROBES))
        b_autre.clicked.connect(self._changer_les_chats)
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
        # UN BOUTON POUR APPLIQUER, ET C'EST LE RÉGLAGE LUI-MÊME QUI L'EXIGE.
        #
        # Le nombre et la taille s'appliquaient seuls, après un court délai d'inactivité. Ce
        # délai résolvait bien l'emballement du compteur, mais il laissait un défaut plus
        # discret : en tapant une taille au clavier, « 80 » devient successivement 8 puis 80,
        # et l'étape intermédiaire s'applique — on voit les chats rapetisser, puis grandir,
        # puis parfois se figer dans un état transitoire. Avec la souris, chaque cran reste une
        # recréation complète des fenêtres, donc une saccade.
        #
        # Ce réglage-ci a une particularité qui tranche la question : l'appliquer DÉTRUIT et
        # RECRÉE les chats. Ce n'est pas un aperçu qu'on ajuste en continu, c'est une opération.
        # Une opération se déclenche, elle ne se devine pas.
        rangb = QHBoxLayout()
        self.b_appliquer = QPushButton(_tr("Appliquer les changements"))
        self.b_appliquer.setDefault(True)
        self.b_appliquer.clicked.connect(self._appliquer)
        rangb.addStretch(1)
        rangb.addWidget(self.b_appliquer)
        b = QPushButton(_tr("Fermer"))
        b.clicked.connect(self.accept)
        rangb.addWidget(b)
        lay.addLayout(rangb)
        # LE NOMBRE ET LA TAILLE PASSENT PAR UN DÉLAI, LES CASES À COCHER NON.
        #
        # LE DÉFAUT : « le bouton pour augmenter le nombre bug, il passe de 1 à 8 tout seul ».
        # Ce n'est pas le compteur qui s'emballe, c'est l'application qui est lente. Chaque cran
        # créait aussitôt une fenêtre sans cadre, translucide et toujours au-dessus ; pendant
        # que le fil d'interface était occupé à cela, l'AUTO-RÉPÉTITION de Qt continuait
        # d'empiler des clics sur la flèche, et tous étaient traités au retour. Un appui d'une
        # demi-seconde valait donc sept crans.
        #
        # Le remède n'est pas de créer les fenêtres plus vite — sept fenêtres coûteront toujours
        # cher — mais de ne pas les créer à chaque cran. On attend que le compteur se soit
        # arrêté de bouger, et l'on applique une seule fois la valeur finale.
        # Les cases à cocher et le mode restent immédiats : ils ne recréent rien, ils
        # changent un réglage sur des chats déjà là. Seuls le nombre et la taille attendent.
        self.chk_devant.toggled.connect(self._appliquer)
        self.nombre.valueChanged.connect(self._marquer_en_attente)
        self.taille.valueChanged.connect(self._marquer_en_attente)
        self._appliquer()

    def _marquer_en_attente(self, *_a):
        """Dit que quelque chose attend d'être appliqué, sans rien appliquer.

        Sans ce retour, un réglage modifié et non appliqué est indiscernable d'un réglage en
        vigueur : on repart en croyant avoir changé la taille. Le bouton le dit lui-même.
        """
        en_retard = (self.nombre.value() != nombre()
                     or int(self.taille.value()) != taille())
        self.b_appliquer.setText(_tr("Appliquer les changements") +
                                 (" •" if en_retard else ""))
        self.etat.setText(_tr("Changements en attente — cliquez sur « Appliquer ».")
                          if en_retard else "")

    def _changer_les_chats(self):
        """Le SEUL endroit qui change l'apparence des chats."""
        for f in chats():
            f.changer_de_chat()
        self._rafraichir_l_etat()

    def _rafraichir_l_etat(self):
        vivants = chats()
        self.etat.setText(_tr("Aucun chat.") if not vivants else " · ".join(
            _tr("%s (style %s)%s") % (_tr(f.robe.nom), f.style,
                                      _tr(", chaton") if f.chaton else "")
            for f in vivants))

    def _appliquer(self, *_a):
        poser_nombre(self.nombre.value())
        poser_actif(self.nombre.value() > 0)
        poser_devant(self.chk_devant.isChecked())
        poser_mode(self.mode.currentData())
        # `fenetre()` CRÉE UN CHAT quand il n'y en a aucun : l'appeler ici pour poser le mode
        # ressuscitait un chat juste après qu'on eut demandé zéro. On pose le mode sur les chats
        # QUI EXISTENT, ce qui ne ramène personne.
        for f in chats():
            f.cerveau.mode = mode()
        _reglages().setValue(CLE_TAILLE, int(self.taille.value()))
        # Le repère d'attente se rafraîchit APRÈS l'application, sans quoi il resterait allumé
        # alors qu'il n'y a plus rien à appliquer — ce qui est exactement le malentendu qu'il
        # sert à éviter.
        if hasattr(self, "b_appliquer"):
            self._marquer_en_attente()
        appliquer(self.parent())
        vivants = chats()
        if not vivants:
            self.etat.setText(_tr("Aucun chat."))
        else:
            self.etat.setText(" · ".join(
                _tr("%s (style %s)%s") % (_tr(f.robe.nom), f.style,
                                          _tr(", chaton") if f.chaton else "")
                for f in vivants))
