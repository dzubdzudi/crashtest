"""Configuration d'un calcul quantique : fonctionnelle, base, mots-clés, et ce qu'ils donneront.

L'ancienne configuration tenait en deux menus déroulants : un « niveau » qui mariait d'office une
fonctionnelle à une base, et un « mot-clé » unique. Deux conséquences gênantes. On ne pouvait pas garder
B3LYP en changeant de base. Et surtout, on ne savait qu'APRÈS le calcul ce qu'on allait pouvoir regarder :
on lançait vingt minutes de calcul pour découvrir que le spectre IR n'était pas là, faute d'avoir demandé
les fréquences.

D'où cette disposition :

    [ Fonctionnelle ▾ ]  [ Base ▾ ]  [ Extras… ]
    [SP] [Opt] [OptTS] [Freq] [NMR] [ESP] [Fukui] [TDDFT] [TightSCF] …     ← on clique, ça se surligne
    Vous pourrez ensuite voir :  ✓ Orbitales  ✓ Spectre IR  ✗ Carte ESP (demande ESP)  …

La troisième ligne se met à jour à chaque clic. C'est elle qui porte l'essentiel : elle répond à la
question « si je lance ça, qu'est-ce que j'obtiens ? » au moment où on la pose.
"""
from typing import Callable, Dict, List, Optional, Set

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import (QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QSizePolicy,
                               QToolButton, QVBoxLayout, QWidget)

from lilian.qm import catalog as C

def _tr(s: str) -> str:
    """Traduit une chaîne de FORMAT avant que `%` ne la remplisse : le texte
    rempli est différent à chaque appel et ne peut pas figurer au dictionnaire."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



def _grouped_combo(entries, by_key, current: str) -> QComboBox:
    """Liste déroulante avec des entêtes de famille NON SÉLECTIONNABLES.

    Vingt-deux fonctionnelles à la file forment un mur. Groupées par famille (GGA, hybride, séparation de
    portée…), elles se parcourent. Les entêtes sont désactivées pour qu'un clic distrait ne choisisse pas
    « Hybride » comme s'il s'agissait d'une méthode.
    """
    cb = QComboBox()
    model = QStandardItemModel()
    fam = None
    pick = 0
    for e in entries:
        if e.family != fam:
            fam = e.family
            h = QStandardItem("── %s ──" % _tr(fam))
            h.setFlags(Qt.NoItemFlags)
            f = QFont()
            f.setBold(True)
            h.setData(f, Qt.FontRole)
            model.appendRow(h)
        it = QStandardItem("%s   %s" % (e.name, "•" * e.cost))
        it.setData(e.key, Qt.UserRole)
        # La note passe par `setData`, qui ne pose pas de « texte » au sens de Qt : l'enrobage
        # ne peut pas la voir, elle se traduit donc ici.
        it.setData(_tr(e.note), Qt.ToolTipRole)
        model.appendRow(it)
        if e.key == current:
            pick = model.rowCount() - 1
    cb.setModel(model)
    cb.setCurrentIndex(pick)
    cb.setMaxVisibleItems(22)
    return cb


class QmSetup(QWidget):
    """Choix du niveau de théorie et des mots-clés. Émet `changed` à chaque modification."""

    changed = Signal()
    extras_asked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.selected: Set[str] = {"opt"}
        self._chips: Dict[str, QToolButton] = {}
        self._build()
        self._sync()

    # ------------------------------------------------------------------ construction
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(5)

        # ---- ligne 1 : fonctionnelle et base
        row = QHBoxLayout()
        row.setSpacing(6)
        self.cb_func = _grouped_combo(C.FUNCTIONALS, C.FUNCTIONAL_BY_KEY, C.DEFAULT_FUNCTIONAL)
        self.cb_basis = _grouped_combo(C.BASES, C.BASIS_BY_KEY, C.DEFAULT_BASIS)
        for cb in (self.cb_func, self.cb_basis):
            cb.setMinimumHeight(30)
            cb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            cb.currentIndexChanged.connect(self._sync)
        self.lbl_func = QLabel("Fonctionnelle")
        self.lbl_basis = QLabel("Base")
        for lb in (self.lbl_func, self.lbl_basis):
            lb.setStyleSheet("font-size:10px;color:#6a6f7d;")
        g = QGridLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(2)
        g.addWidget(self.lbl_func, 0, 0)
        g.addWidget(self.lbl_basis, 0, 1)
        g.addWidget(self.cb_func, 1, 0)
        g.addWidget(self.cb_basis, 1, 1)
        self.b_extra = QToolButton()
        self.b_extra.setText("Extras…")
        self.b_extra.setMinimumHeight(30)
        self.b_extra.setToolTip("Contraintes, scan relaxé, seuils, ressources, température…")
        self.b_extra.clicked.connect(self.extras_asked.emit)
        g.addWidget(self.b_extra, 1, 2)
        g.setColumnStretch(0, 3)
        g.setColumnStretch(1, 3)
        g.setColumnStretch(2, 1)
        row.addLayout(g)
        v.addLayout(row)

        # ---- ligne 2 : les mots-clés, en pastilles cliquables
        cap = QLabel("Mots-clés du calcul")
        cap.setStyleSheet("font-size:10px;color:#6a6f7d;")
        v.addWidget(cap)
        self.kwbox = QWidget()
        kg = QGridLayout(self.kwbox)
        kg.setContentsMargins(0, 0, 0, 0)
        kg.setSpacing(4)
        per_row = 4
        # NEB N'EST PAS UNE CASE À COCHER : ELLE A SA PAGE.
        #
        # La bande élastique demande DEUX géométries. Cochée parmi des mots-clés qui n'en
        # décrivent qu'une, elle n'avait aucun endroit où recevoir la seconde, et le lancement
        # finissait par réclamer un fichier sans dire lequel ni dans quel ordre d'atomes. Elle se
        # choisit désormais dans la page NEB, qui montre les deux bouts côte à côte.
        # NEB a sa propre fenêtre ; OptTS et IRC sont reportés (voir C.CACHES_INTERFACE).
        masques = {"neb"} | set(getattr(C, "CACHES_INTERFACE", ()))
        pastilles = [k for k in C.KEYWORDS if k.key not in masques]
        for i, kw in enumerate(pastilles):
            b = QToolButton()
            b.setText(kw.label)
            b.setCheckable(True)
            b.setMinimumHeight(28)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            # Chaque morceau est traduit SÉPARÉMENT : composée d'abord, la phrase ne
            # correspond plus à aucune entrée et reste française dans son entier.
            b.setToolTip("<b>%s</b><br>%s" % (_tr(kw.title), _tr(kw.note)))
            b.clicked.connect(lambda _c=False, k=kw.key: self._toggle(k))
            self._chips[kw.key] = b
            kg.addWidget(b, i // per_row, i % per_row)
        v.addWidget(self.kwbox)

        # ---- ligne 3 : ce que ça donnera
        self.avail = QLabel("")
        self.avail.setWordWrap(True)
        self.avail.setTextFormat(Qt.RichText)
        self.avail.setStyleSheet("font-size:11px;")
        box = QFrame()
        box.setFrameShape(QFrame.StyledPanel)
        bv = QVBoxLayout(box)
        bv.setContentsMargins(7, 5, 7, 5)
        bv.setSpacing(2)
        head = QLabel(_tr("Vous pourrez ensuite voir"))
        head.setStyleSheet("font-size:10px;color:#6a6f7d;font-weight:bold;")
        bv.addWidget(head)
        bv.addWidget(self.avail)
        v.addWidget(box)

    # ------------------------------------------------------------------ état
    def _toggle(self, key: str):
        kw = C.KEYWORD_BY_KEY.get(key)
        if kw is None:
            return
        if key in self.selected:
            self.selected.discard(key)
        else:
            # Les trois mots-clés de géométrie s'excluent : on ne peut pas demander à la fois de ne pas
            # bouger (SP), de descendre (Opt) et de monter (OptTS). Choisir l'un retire l'autre, au lieu
            # de laisser passer une combinaison que le moteur devrait arbitrer en silence.
            for other in kw.excludes:
                self.selected.discard(other)
            self.selected.add(key)
        self._sync()

    def _sync(self, *_a):
        f = self.functional()
        basis_free = bool(f and f.basis_free)
        # Une méthode semi-empirique porte sa propre base minimale : la liste est GRISÉE, et son intitulé
        # dit pourquoi. La masquer ferait croire à un bug, la laisser active ferait croire que le choix
        # compte.
        self.cb_basis.setEnabled(not basis_free)
        self.lbl_basis.setText(_tr("Base — imposée par la méthode") if basis_free else "Base")
        self.lbl_basis.setStyleSheet("font-size:10px;color:%s;" % ("#b06a2a" if basis_free else "#6a6f7d"))
        eng = f.engine if f else "pyscf"
        for key, b in self._chips.items():
            kw = C.KEYWORD_BY_KEY[key]
            ok = not (kw.needs_pyscf and eng == "xtb")
            b.setEnabled(ok)
            b.setChecked(key in self.selected and ok)
            if not ok and key in self.selected:
                self.selected.discard(key)
            b.setStyleSheet(self._chip_style(b.isChecked(), ok))
            if not ok:
                b.setToolTip(_tr("<b>%s</b><br>%s<br><i>Indisponible en semi-empirique.</i>")
                             % (_tr(kw.title), _tr(kw.note)))
        if not (self.selected & set(C.TASK_KEYWORDS)):
            # Sans mot-clé de géométrie, le moteur n'a rien à faire du tout : on remet « point simple »,
            # qui est le calcul minimal, plutôt que de laisser une sélection vide partir au lancement.
            self.selected.add("sp")
            self._chips["sp"].setChecked(True)
            self._chips["sp"].setStyleSheet(self._chip_style(True, True))
        self._refresh_avail(eng)
        self.changed.emit()

    @staticmethod
    def _chip_style(on: bool, enabled: bool) -> str:
        if not enabled:
            return ("QToolButton{border:1px solid #c9ccd4;border-radius:4px;color:#aeb2bb;"
                    "background:transparent;font-size:11px;padding:3px 6px;}")
        if on:
            # Surligné franchement : la question « est-ce que j'ai bien coché freq ? » doit se répondre
            # d'un coup d'œil, pas en comparant deux gris.
            return ("QToolButton{border:1px solid #1d6fb8;border-radius:4px;color:white;"
                    "background:#2A7FD4;font-weight:600;font-size:11px;padding:3px 6px;}")
        return ("QToolButton{border:1px solid #9aa0ad;border-radius:4px;background:transparent;"
                "font-size:11px;padding:3px 6px;}QToolButton:hover{border-color:#2A7FD4;}")

    def _refresh_avail(self, engine: str):
        parts = []
        # Le libellé et la raison viennent du catalogue : ce sont des DONNÉES françaises, et elles
        # se traduisent ici, avant d'entrer dans le fragment HTML qui les entoure.
        for label, ok, why in C.available_after(self.selected, engine):
            if ok:
                parts.append("<span style='color:#1E8E3E'>✓ %s</span>" % _tr(label))
            else:
                parts.append("<span style='color:#C0392B'>✗ %s<span style='color:#9aa0ad'>%s</span></span>"
                             % (_tr(label), (" (%s)" % _tr(why)) if why else ""))
        self.avail.setText(" &nbsp;·&nbsp; ".join(parts))

    # ------------------------------------------------------------------ lecture
    def functional(self) -> Optional[C.Functional]:
        return C.FUNCTIONAL_BY_KEY.get(self.cb_func.currentData(Qt.UserRole) or "")

    def basis_key(self) -> str:
        f = self.functional()
        if f and f.basis_free:
            return ""
        return self.cb_basis.currentData(Qt.UserRole) or C.DEFAULT_BASIS

    def engine(self) -> str:
        f = self.functional()
        return f.engine if f else "pyscf"

    def task(self) -> str:
        return C.resolve_task(self.selected)

    def d3(self) -> bool:
        f = self.functional()
        return bool(f and f.d3)

    def slug(self) -> str:
        f = self.functional()
        return C.slug(f.key, self.basis_key(), self.d3()) if f else ""

    def modifiers(self) -> Dict[str, bool]:
        return {k: (k in self.selected) for k in ("tightscf", "tightopt", "finegrid")}

    def set_state(self, functional: str = "", basis: str = "", keywords=None):
        """Remet la configuration dans un état donné (réouverture d'un ancien calcul)."""
        for cb, key in ((self.cb_func, functional), (self.cb_basis, basis)):
            if not key:
                continue
            for i in range(cb.count()):
                if cb.itemData(i, Qt.UserRole) == key:
                    cb.setCurrentIndex(i)
                    break
        if keywords is not None:
            self.selected = {k for k in keywords if k in C.KEYWORD_BY_KEY}
        self._sync()
