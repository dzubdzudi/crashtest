"""La molette fait DÉFILER, elle ne change jamais un réglage.

Qt laisse par défaut la molette modifier la valeur d'une liste déroulante, d'un compteur ou d'un curseur
dès que le pointeur les survole, même sans clic. Dans un panneau de réglages qu'on parcourt de haut en
bas — la configuration d'une dynamique moléculaire, par exemple — il suffit que le pointeur passe au
mauvais endroit pendant qu'on descend pour que plusieurs réglages changent sans qu'on s'en aperçoive.
Le calcul part alors avec des valeurs que personne n'a choisies, et rien ne le signale.

Ce filtre renvoie l'événement au parent défilant : la molette défile, la valeur ne bouge pas. Les
réglages restent modifiables de toutes les autres manières — clic, flèches, saisie — et la molette
fonctionne encore dans un contrôle qu'on a délibérément ouvert (une liste déroulante déployée) ou
sur lequel on a cliqué pour lui donner le clavier.
"""
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSlider, QAbstractSpinBox, QApplication,
                               QComboBox, QScrollArea, QTabBar)

#: Contrôles dont la molette modifiait la valeur.
GUARDED = (QComboBox, QAbstractSpinBox, QAbstractSlider, QTabBar)


class WheelGuard(QObject):
    """Filtre d'événements posé une fois sur l'application entière."""

    def __init__(self, parent=None):
        super().__init__(parent)
        # Verrou de réentrance : renvoyer l'événement à la zone défilante le fait repasser par ce même
        # filtre, et sans ce drapeau l'appel se rappelle jusqu'à épuisement de la pile.
        self._busy = False

    def eventFilter(self, obj, ev):
        if self._busy or ev.type() != QEvent.Wheel or not isinstance(obj, GUARDED):
            return False
        # Une liste déroulante déployée doit garder la molette : on y navigue justement comme ça.
        if isinstance(obj, QAbstractItemView):
            return False
        view = getattr(obj, "view", None)
        if callable(view):
            try:
                if view().isVisible():
                    return False
            except Exception:
                pass
        # Échappatoire explicite, pour les rares contrôles où la molette est le bon geste.
        # La règle ne dépend PAS du focus : « ce contrôle avait-il le clavier ? » est invisible à
        # l'écran, donc le même geste donnerait tantôt un défilement tantôt un changement de valeur,
        # ce qui est pire que l'un ou l'autre pris seul.
        if obj.property("wheel_ok"):
            return False
        self._busy = True
        try:
            _forward(obj, ev)
        finally:
            self._busy = False
        return True


def _forward(obj, ev):
    """Donne la molette à la zone défilante qui contient le contrôle, pour que la page défile quand même.

    Sans cela, passer la molette au-dessus d'une liste déroulante bloquerait net le défilement de la
    page : on aurait corrigé le changement intempestif en créant une zone morte, ce qui est tout aussi
    déroutant.

    L'événement envoyé est une COPIE. Réexpédier l'original, déjà marqué « ignoré », le laisse remonter
    la chaîne des parents et revenir ici indéfiniment.
    """
    target = None
    p = obj.parent()
    while p is not None:
        if isinstance(p, (QScrollArea, QAbstractItemView)):
            target = p.viewport()
            break
        p = p.parent()
    if target is None:
        return
    copy = QWheelEvent(ev.position(), ev.globalPosition(), ev.pixelDelta(), ev.angleDelta(),
                       ev.buttons(), ev.modifiers(), ev.phase(), ev.inverted())
    QApplication.sendEvent(target, copy)


_guard = None


def install(app=None):
    """Pose le filtre sur l'application. Sans effet s'il y est déjà."""
    global _guard
    app = app or QApplication.instance()
    if app is None or _guard is not None:
        return _guard
    _guard = WheelGuard(app)
    app.installEventFilter(_guard)
    return _guard


def allow_wheel(widget):
    """Rend la molette à un contrôle précis, pour les rares cas où elle est le bon geste."""
    widget.setProperty("wheel_ok", True)
    return widget
