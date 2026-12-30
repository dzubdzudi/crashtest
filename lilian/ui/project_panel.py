"""Panneau de gauche : SESSIONS du projet (avec leurs molécules) en haut, RÉSULTATS de la session en bas (+ Mat & Meth)."""
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem,
                               QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QToolButton, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget, QApplication)

from lilian import methods
from lilian.project2 import KINDS, LilianProject

def _tr(s):
    """Traduit un texte que l'enrobage de Qt ne voit pas.

    `QMessageBox.addButton` n'est pas enrobé — ce n'est pas `setText` — et un texte déjà formaté
    avec sa valeur ne correspond plus à aucune entrée du dictionnaire. Ces deux cas-là se
    traduisent donc à la main, ici.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s



def dot_icon(rgb) -> QIcon:
    pm = QPixmap(16, 16)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(*rgb))
    p.setPen(QColor(255, 255, 255, 200))
    p.drawEllipse(2, 2, 12, 12)
    p.end()
    return QIcon(pm)


def confirm(parent, text: str) -> bool:
    """« Êtes-vous sûr ? » : bouton Oui par défaut, donc Entrée valide."""
    box = QMessageBox(parent)
    box.setWindowTitle("Confirmation")
    box.setText(text + _tr("\n\nÊtes-vous sûr ?"))
    yes = box.addButton("Oui", QMessageBox.AcceptRole)
    box.addButton("Non", QMessageBox.RejectRole)
    box.setDefaultButton(yes)
    box.exec()
    return box.clickedButton() is yes


class MethodsDialog(QDialog):
    def __init__(self, parent, text: str):
        super().__init__(parent)
        self.setWindowTitle("Mat & Meth — Materials and Methods")
        self.resize(760, 620)
        v = QVBoxLayout(self)
        self.box = QPlainTextEdit(text)
        v.addWidget(self.box)
        row = QHBoxLayout()
        b1 = QPushButton("Copier")
        b1.clicked.connect(lambda: QApplication.clipboard().setText(self.box.toPlainText()))
        b2 = QPushButton("Enregistrer en .txt…")
        b2.clicked.connect(self._save)
        row.addWidget(b1)
        row.addWidget(b2)
        v.addLayout(row)

    def _save(self):
        f, _ = QFileDialog.getSaveFileName(self, "Enregistrer", "Materials_and_Methods.txt", "Texte (*.txt)")
        if f:
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(self.box.toPlainText())


class SessionRow(QWidget):
    def __init__(self, name: str, on_rename: Callable, on_delete: Callable):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(2)
        self.label = QLabel(name)
        h.addWidget(self.label, 1)
        self.on_delete = on_delete
        # PLUS DE CORBEILLE SUR LA LIGNE.
        #
        # Elle était à trois pixels du crayon, sur une ligne qu'on clique pour changer de session :
        # un doigt qui ripe, et c'est une session entière — avec tous ses résultats — qui part.
        # Une action qu'on ne peut pas défaire ne se met pas sous le pouce de quelqu'un qui visait
        # autre chose. Elle reste au clic droit, où il faut l'avoir voulue, et elle demande
        # confirmation.
        for txt, tip, fn in (("✎", "Renommer la session", on_rename),):
            b = QToolButton()
            b.setText(txt)
            b.setToolTip(tip)
            b.setAutoRaise(True)
            b.clicked.connect(lambda _=False, f=fn: f())
            h.addWidget(b)

    def contextMenuEvent(self, e):
        """Le clic droit garde la suppression, sous confirmation."""
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("Renommer la session", lambda: None)
        m.addSeparator()
        m.addAction("Supprimer la session…", self._demander_la_suppression)
        m.exec(e.globalPos())

    def _demander_la_suppression(self):
        """Une session supprimée emporte ses résultats : on le dit avant, pas après."""
        b = QMessageBox(self)
        b.setIcon(QMessageBox.Warning)
        b.setWindowTitle("Supprimer la session")
        b.setText(_tr("Supprimer la session « %s » ?") % self.label.text())
        b.setInformativeText("Tous les résultats qu'elle contient seront perdus. "
                             "Cette action ne peut pas être annulée.")
        oui = b.addButton("Supprimer", QMessageBox.DestructiveRole)
        b.addButton(QMessageBox.Cancel)
        b.exec()
        if b.clickedButton() is oui:
            self.on_delete()


class ProjectPanel(QWidget):
    session_changed = Signal(int)
    molecule_activated = Signal(int)
    code_activated = Signal(str)
    #: double-clic sur un résultat : on demande sa RÉOUVERTURE complète, pas seulement son code
    result_activated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.project: Optional[LilianProject] = None
        self.session_id = None
        self.setMaximumWidth(250)                       # étroit : ce ne sont que des noms de sessions
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        split = QSplitter(Qt.Vertical)
        v.addWidget(split)
        top = QWidget()
        tl = QVBoxLayout(top)
        tl.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        self.title = QLabel("<b>Projet</b>")
        head.addWidget(self.title, 1)
        add = QToolButton()
        add.setText("＋")
        add.setToolTip("Ajouter une session")
        add.clicked.connect(self._add_session)
        head.addWidget(add)
        tl.addLayout(head)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self._clicked)
        self.tree.itemDoubleClicked.connect(self._double)
        tl.addWidget(self.tree)
        split.addWidget(top)
        bot = QWidget()
        bl = QVBoxLayout(bot)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.addWidget(QLabel("<b>Results</b>"))
        self.results = QListWidget()
        self.results.setContextMenuPolicy(Qt.CustomContextMenu)
        self.results.customContextMenuRequested.connect(self._menu_resultat)
        from PySide6.QtGui import QKeySequence, QShortcut
        # F2 renomme, comme partout ailleurs dans un système de fichiers.
        QShortcut(QKeySequence(Qt.Key_F2), self.results,
                  activated=lambda: self._renommer_resultat()).setContext(Qt.WidgetShortcut)
        self.results.itemDoubleClicked.connect(self._result_double)
        bl.addWidget(self.results)
        # UN BOUTON POUR RENOMMER, et pas seulement F2 et le clic droit.
        #
        # Les deux existaient, et c'est justement le problème : un raccourci qu'on ne connaît pas
        # et un menu qu'on n'ouvre pas sont invisibles. Un résultat s'appelle « xtb opt --gfn 2 »
        # tant qu'on ne l'a pas renommé, et au bout de dix calculs la liste n'aide plus à s'y
        # retrouver — c'est précisément là qu'on cherche comment les nommer.
        rnrow = QHBoxLayout()
        self.b_ren = QPushButton("Renommer…")
        self.b_ren.setToolTip("Donner un nom parlant au résultat choisi — « Eau — opt GFN2 » "
                              "plutôt que « xtb opt ». Raccourci : F2.")
        self.b_ren.clicked.connect(lambda: self._renommer_resultat())
        self.b_open = QPushButton("Rouvrir")
        self.b_open.setToolTip("Rouvrir le résultat choisi, sans rien relancer. Double-clic dans "
                               "la liste fait la même chose.")
        self.b_open.clicked.connect(self._rouvrir_courant)
        rnrow.addWidget(self.b_ren)
        rnrow.addWidget(self.b_open)
        bl.addLayout(rnrow)
        # Ils n'ont de sens que sur un résultat choisi.
        self.results.currentItemChanged.connect(
            lambda cur, _old: [self.b_ren.setEnabled(cur is not None),
                               self.b_open.setEnabled(cur is not None)])
        self.b_ren.setEnabled(False)
        self.b_open.setEnabled(False)

        selrow = QHBoxLayout()
        self.b_all = QPushButton("Select all")
        self.b_all.setToolTip("Cocher tous les résultats de la session")
        self.b_all.clicked.connect(lambda: self._check_all(True))
        self.b_none = QPushButton("Tout décocher")
        self.b_none.clicked.connect(lambda: self._check_all(False))
        selrow.addWidget(self.b_all)
        selrow.addWidget(self.b_none)
        bl.addLayout(selrow)
        row = QHBoxLayout()
        self.b_mm = QPushButton("Mat & Meth")
        self.b_mm.setToolTip("Texte « Materials and Methods » des résultats cochés (avec références)")
        self.b_mm.clicked.connect(self._methods)
        self.b_del = QPushButton("Supprimer")
        self.b_del.clicked.connect(self._delete_results)
        row.addWidget(self.b_mm)
        row.addWidget(self.b_del)
        bl.addLayout(row)
        split.addWidget(bot)
        split.setSizes([300, 300])

    # ------------------------------------------------------------ données
    #: Session affichée. L'affectation NOTE AUSSITÔT le choix dans le projet.
    #:
    #: Le marquage aurait pu être répété aux cinq endroits où la session change ; c'est exactement
    #: ainsi que la panne est née, en oubliant le sixième. Un accesseur le fait une fois pour
    #: toutes, y compris pour le prochain endroit qu'on ajoutera sans y penser.
    _session_id: Optional[int] = None

    @property
    def session_id(self) -> Optional[int]:
        return self._session_id

    @session_id.setter
    def session_id(self, sid: Optional[int]):
        self._session_id = sid
        projet = getattr(self, "project", None)
        if projet is not None and sid is not None:
            try:
                projet.noter_reperes("session_active", str(int(sid)))
            except Exception:
                pass                       # noter la session ne doit jamais empêcher d'en changer

    def set_project(self, project: Optional[LilianProject]):
        """Ouvre un projet SUR LA SESSION OÙ L'ON TRAVAILLAIT, et non sur la première.

        C'est toujours la première session qui était sélectionnée. Comme la liste des résultats est
        propre à une session, rouvrir un projet où l'on avait travaillé ailleurs présentait une
        liste vide : les calculs étaient bel et bien dans le fichier, mais rien ne les montrait, et
        la seule conclusion possible était qu'ils n'avaient pas été enregistrés. Sauvegarder,
        quitter, rouvrir — et un projet entier paraissait perdu.

        La session active est donc notée dans le projet, et reprise si elle existe encore.
        """
        self.project = project
        ss = project.sessions() if project else []
        # LE REPÈRE EST LU AVANT TOUTE AFFECTATION. L'accesseur de `session_id` écrit le repère :
        # poser d'abord la session de repli l'écrasait, et c'est cette valeur de repli qu'on
        # relisait ensuite. La correction ne corrigeait donc rien.
        voulue = 0
        if project:
            try:
                voulue = int(project.meta("session_active", "") or 0)
            except (TypeError, ValueError):
                voulue = 0
        if ss and any(s["id"] == voulue for s in ss):
            self.session_id = voulue
        else:
            self.session_id = ss[0]["id"] if ss else None
        self.refresh()

    def refresh(self):
        self.tree.clear()
        self.results.clear()
        if not self.project:
            self.title.setText("<b>Projet</b> : aucun")
            return
        self.title.setText(f"<b>{self.project.name}</b>")
        for s in self.project.sessions():
            it = QTreeWidgetItem(self.tree)
            it.setData(0, Qt.UserRole, ("session", s["id"]))
            self.tree.setItemWidget(it, 0, SessionRow(s["name"], lambda sid=s["id"]: self._rename(sid),
                                                      lambda sid=s["id"]: self._delete_session(sid)))
            for m in self.project.molecules(s["id"]):
                ch = QTreeWidgetItem(it)
                ch.setText(0, m["name"])
                ch.setData(0, Qt.UserRole, ("mol", m["id"]))
            it.setExpanded(s["id"] == self.session_id)
            if s["id"] == self.session_id:
                self.tree.setCurrentItem(it)
        self._fill_results()

    def _fill_results(self):
        self.results.clear()
        if not (self.project and self.session_id):
            return
        for r in self.project.results(self.session_id):
            label, rgb = KINDS.get(r["kind"], (r["kind"], (120, 120, 120)))
            when = r["created"] or ""
            day, _, clock = when.partition(" ")
            stamp = f"{day} {clock[:5]}" if day else when
            nom = r["title"] if r.get("titre_choisi") else f"{label} · {r['title']}"
            it = QListWidgetItem(dot_icon(rgb), f"{nom}  ({stamp})")
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked)
            it.setData(Qt.UserRole, r)
            it.setToolTip(r["created"] + ("\n" + r["code"] if r["code"] else ""))
            self.results.addItem(it)

    def _menu_resultat(self, pos):
        """Clic droit sur un résultat : le renommer, le rouvrir, le supprimer."""
        it = self.results.itemAt(pos)
        if it is None or not self.project:
            return
        rid = it.data(Qt.UserRole)
        if rid is None:
            return
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("Rouvrir le résultat", lambda: self._result_double(it))
        m.addAction("Renommer…\tF2", lambda: self._renommer_resultat(it))
        m.addSeparator()
        m.addAction("Supprimer", lambda: self._supprimer_resultat(it))
        m.exec(self.results.viewport().mapToGlobal(pos))

    def _rouvrir_courant(self):
        """Rouvre le résultat choisi — exactement ce que fait le double-clic."""
        it = self.results.currentItem()
        if it is not None:
            self._result_double(it)

    @staticmethod
    def _id_de(item):
        """L'identifiant d'un résultat, quelle que soit la forme stockée dans l'élément.

        `setData(Qt.UserRole, …)` reçoit le DICTIONNAIRE complet du résultat, et non son
        identifiant. Renommer et supprimer lisaient pourtant cette donnée comme un identifiant :
        le renommage cherchait `r["id"] == {dictionnaire}`, ne trouvait rien et sortait EN SILENCE
        — on croyait le menu décoratif ; la suppression, elle, appelait `int({dictionnaire})` et
        levait une TypeError. Les deux lisaient la même donnée de travers, d'où cet accesseur
        unique : il n'y a plus qu'un endroit où se tromper.
        """
        d = item.data(Qt.UserRole)
        if isinstance(d, dict):
            return d.get("id")
        return d

    def _renommer_resultat(self, item=None):
        item = item or self.results.currentItem()
        if item is None or not self.project:
            return
        rid = self._id_de(item)
        if rid is None:
            return
        ligne = next((r for r in self.project.results(self.session_id)
                      if str(r["id"]) == str(rid)), None)
        if ligne is None:
            return
        # Le champ est prérempli avec le nom ENTIER tel qu'il s'affiche, genre compris : c'est ce
        # qu'on veut pouvoir corriger, et non la seule moitié que le renommage touchait avant.
        etiquette = KINDS.get(ligne["kind"], (ligne["kind"], None))[0]
        actuel = (str(ligne["title"]) if ligne.get("titre_choisi")
                  else "%s · %s" % (etiquette, ligne["title"]))
        nom, ok = QInputDialog.getText(self, _tr("Renommer le résultat"),
                                       _tr("Nom (la date et l'heure restent ajoutées) :"),
                                       text=actuel)
        if ok and nom.strip():
            self.project.rename_result(int(rid), nom.strip())
            self.refresh()

    def _supprimer_resultat(self, item=None):
        item = item or self.results.currentItem()
        if item is None or not self.project:
            return
        rid = self._id_de(item)
        if rid is None:
            return
        if confirm(self, "Supprimer ce résultat de la liste ?\n\n"
                         "Le dossier de calcul reste sur le disque."):
            self.project.delete_result(int(rid))
            self.refresh()

    def _check_all(self, on: bool):
        for i in range(self.results.count()):
            self.results.item(i).setCheckState(Qt.Checked if on else Qt.Unchecked)

    # ------------------------------------------------------------ sessions
    def _add_session(self):
        if not self.project:
            return
        self.session_id = self.project.add_session()
        self.refresh()
        self.session_changed.emit(self.session_id)

    def _rename(self, sid: int):
        old = next((s["name"] for s in self.project.sessions() if s["id"] == sid), "")
        name, ok = QInputDialog.getText(self, "Renommer la session", "Nom :", text=old)
        if ok and name.strip():
            self.project.rename_session(sid, name)
            self.refresh()

    def _delete_session(self, sid: int):
        if len(self.project.sessions()) <= 1:
            QMessageBox.information(self, "Session", "Un projet doit garder au moins une session.")
            return
        if confirm(self, "Supprimer cette session, ses molécules et ses résultats ?"):
            self.project.delete_session(sid)
            if self.session_id == sid:
                self.session_id = self.project.sessions()[0]["id"]
            self.refresh()
            self.session_changed.emit(self.session_id)

    def _clicked(self, item, _col=0):
        kind, ident = item.data(0, Qt.UserRole) or (None, None)
        if kind == "session":
            self.session_id = ident
            self._fill_results()
            self.session_changed.emit(ident)
        elif kind == "mol":
            parent = item.parent().data(0, Qt.UserRole)[1]
            if parent != self.session_id:
                self.session_id = parent
                self._fill_results()
                self.session_changed.emit(parent)

    def _double(self, item, _col=0):
        kind, ident = item.data(0, Qt.UserRole) or (None, None)
        if kind == "mol":
            self.molecule_activated.emit(ident)

    # ------------------------------------------------------------ résultats
    def _checked(self) -> List[Dict]:
        out = []
        for i in range(self.results.count()):
            it = self.results.item(i)
            if it.checkState() == Qt.Checked:
                out.append(it.data(Qt.UserRole))
        return out

    def _methods(self):
        sel = self._checked() or [self.results.item(i).data(Qt.UserRole) for i in range(self.results.count())]
        if not sel:
            QMessageBox.information(self, "Mat & Meth", "Aucun résultat dans cette session.")
            return
        MethodsDialog(self, methods.generate(list(reversed(sel)))).exec()

    def _delete_results(self):
        sel = self._checked()
        if not sel:
            QMessageBox.information(self, "Supprimer", "Coche d'abord les résultats à supprimer.")
            return
        if confirm(self, _tr("Supprimer %d résultat(s) de la liste ?") % len(sel)):
            for r in sel:
                self.project.delete_result(r["id"])
            self._fill_results()

    def _result_double(self, item):
        """Double-clic : on ROUVRE le résultat, et on ne relance rien.

        Deux défauts se cachaient dans les trois lignes que cette méthode comptait.

        Le premier : tout était sous `if r.get("code")`. Un résultat sans code de reproductibilité
        — une campagne de docking QTAIM/MM, un criblage, un résultat importé — ne faisait donc
        STRICTEMENT RIEN au double-clic. Pas de message, pas de refus : rien. On croyait avoir mal
        cliqué.

        Le second, plus sournois : les DEUX signaux partaient. Le résultat se rouvrait, puis le code
        de reproductibilité était appliqué par-dessus, ce qui remet les réglages du panneau et peut
        remplacer la molécule dessinée par celle du code. On croyait que la réouverture ne marchait
        pas, alors qu'elle marchait puis était défaite dans la foulée. Reprendre le code reste
        possible, mais c'est une action à part, dans le menu du clic droit : elle RELANCE un calcul,
        là où le double-clic ne fait que montrer ce qui est déjà calculé.
        """
        r = dict(item.data(Qt.UserRole) or {})
        if r.get("folder"):
            self.result_activated.emit(r)
            return
        from PySide6.QtWidgets import QMessageBox
        # SANS DOSSIER, ON NE RELANCE PAS DE SOI-MÊME.
        #
        # Le code de reproductibilité était appliqué directement, ce qui RELANCE un calcul. Or un
        # double-clic sur un résultat veut dire « montre-moi celui-là », jamais « refais-le » : on
        # demandait à voir et on déclenchait des heures de calcul, en remplaçant au passage les
        # réglages du panneau et parfois la molécule dessinée. Quand le code était en plus mal
        # formé, la seule réponse obtenue était un reproche sur le format du code — à côté de la
        # question posée, et déroutant pour qui voulait juste consulter un résultat.
        #
        # Reprendre le code reste à une touche près, mais c'est le chercheur qui le décide.
        if r.get("code"):
            boite = QMessageBox(self)
            boite.setWindowTitle("Rouvrir le résultat")
            boite.setIcon(QMessageBox.Question)
            boite.setText("Ce résultat ne garde pas de dossier de calcul : il n'y a rien à "
                          "rouvrir tel quel.")
            boite.setInformativeText(
                _tr("Il garde en revanche son code de reproductibilité. Le reprendre REMET LES "
                    "RÉGLAGES de ce calcul et en lance un nouveau — ce qui peut durer longtemps "
                    "et remplacer la molécule en cours.\n\nCode : %s") % r["code"])
            relancer = boite.addButton(_tr("Reprendre le code et relancer"),
                                       QMessageBox.AcceptRole)
            boite.addButton(_tr("Annuler"), QMessageBox.RejectRole)
            boite.setDefaultButton(relancer)
            boite.exec()
            if boite.clickedButton() is relancer:
                self.code_activated.emit(r["code"])
            return
        QMessageBox.information(
            self, "Rouvrir le résultat",
            "Ce résultat ne garde ni dossier de calcul ni code de reproductibilité : il n'y a rien "
            "à rouvrir.")
