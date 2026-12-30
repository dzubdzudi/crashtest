"""Choix du type de scan : une coordonnée, une grille à deux coordonnées, ou deux scans enchaînés.

Les trois répondent à des questions différentes, et les confondre fait perdre du temps de calcul :

* **Scan simple** — une distance varie. C'est le profil d'une étape élémentaire.
* **Scan 2D** — deux distances varient ensemble, sur toute leur grille. On obtient une SURFACE d'énergie
  potentielle, donc les vallées, les cols et les chemins possibles. C'est le seul des trois qui montre
  qu'un mécanisme peut passer par plusieurs routes. Il coûte le produit des deux nombres d'images.
* **Scan 1D puis 1D** — deux scans à la suite, le second partant de la géométrie d'arrivée du premier.
  C'est le déroulé d'un mécanisme en deux temps (approcher, puis rompre), pour le prix de la SOMME des
  deux séries et non de leur produit. On n'a pas la surface, mais on a le film complet.

Le coût est affiché en clair, parce que c'est lui qui décide : une grille 15 × 15 représente 225
optimisations sous contrainte, soit deux ordres de grandeur de plus qu'un scan simple.
"""
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QRadioButton, QSpinBox, QVBoxLayout, QWidget)
def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


MODES = [
    ("simple", "Scan simple — une coordonnée",
     "Une distance varie. Profil d'énergie, animation, et recherche du maximum."),
    ("grid", "Scan 2D — deux coordonnées (surface)",
     "Les deux distances balayent toute leur grille. Donne une surface d'énergie potentielle, en carte "
     "2D et en relief 3D, l'une et l'autre exportables."),
    ("seq", "Scan 1D puis 1D — deux étapes enchaînées",
     "Un premier scan sur le couple BLEU, puis un second sur le couple ROUGE à partir de la géométrie "
     "d'arrivée. Un seul calcul, un seul graphe, une seule animation."),
]


class _Leg(QWidget):
    """Réglages d'une coordonnée : départ, arrivée, nombre d'images."""

    def __init__(self, title: str, color: str, d0=1.5, d1=3.0, n=12, parent=None):
        super().__init__(parent)
        f = QFormLayout(self)
        f.setContentsMargins(8, 6, 8, 6)
        f.setSpacing(4)
        self.cap = QLabel(title)
        self.cap.setStyleSheet("font-weight:bold;color:%s;" % color)
        self.cap.setWordWrap(True)
        f.addRow(self.cap)
        self.d0 = QDoubleSpinBox()
        self.d1 = QDoubleSpinBox()
        for s, v in ((self.d0, d0), (self.d1, d1)):
            s.setRange(0.4, 12.0)
            s.setSingleStep(0.1)
            s.setDecimals(3)
            s.setSuffix(" Å")
            s.setValue(v)
        self.n = QSpinBox()
        self.n.setRange(3, 120)
        self.n.setValue(n)
        f.addRow("De", self.d0)
        f.addRow(_tr("À"), self.d1)
        f.addRow("Images", self.n)

    def preset(self, d_now: float, label: str = ""):
        """Pré-remplit le DÉPART avec la distance actuelle, et propose une arrivée à 1,5 Å de plus.

        Une distance de départ saisie à la main est au mieux une perte de temps, au pire une erreur : si
        elle ne correspond pas à la géométrie réelle, la première image du scan commence par un saut, et
        le profil démarre sur une énergie qui ne veut rien dire. La valeur mesurée est la seule qui ait
        un sens comme premier point, et c'est aussi elle qui sert de zéro aux énergies relatives.
        """
        self.d0.setValue(round(float(d_now), 3))
        self.d1.setValue(round(float(d_now) + 1.5, 3))
        if label:
            self.cap.setText("%s — actuellement %.3f Å" % (label, d_now))

    def values(self) -> Dict:
        return {"from": float(self.d0.value()), "to": float(self.d1.value()), "steps": int(self.n.value())}

    def targets(self) -> List[float]:
        v = self.values()
        n = max(2, v["steps"])
        step = (v["to"] - v["from"]) / (n - 1)
        return [v["from"] + k * step for k in range(n)]


class ScanDialog(QDialog):
    """Fenêtre de configuration du scan. `values()` décrit le scan demandé."""

    def __init__(self, parent=None, current: Optional[Dict] = None):
        super().__init__(parent)
        self.setWindowTitle("Scan — type de balayage")
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.setSpacing(8)

        self.group = QButtonGroup(self)
        self._radios = {}
        for key, title, note in MODES:
            box = QFrame()
            box.setFrameShape(QFrame.StyledPanel)
            bv = QVBoxLayout(box)
            bv.setContentsMargins(8, 6, 8, 6)
            bv.setSpacing(2)
            r = QRadioButton(title)
            r.setStyleSheet("font-weight:600;")
            lab = QLabel(note)
            lab.setWordWrap(True)
            lab.setStyleSheet("color:#5c6170;font-size:11px;")
            bv.addWidget(r)
            bv.addWidget(lab)
            v.addWidget(box)
            self.group.addButton(r)
            self._radios[key] = r
            r.toggled.connect(self._sync)
        self._radios["simple"].setChecked(True)

        row = QHBoxLayout()
        self.leg1 = _Leg("Couple BLEU — 1ʳᵉ coordonnée", "#0E6FB8")
        self.leg2 = _Leg("Couple ROUGE — 2ᵉ coordonnée", "#C0392B", d0=1.8, d1=3.4, n=12)
        for w in (self.leg1, self.leg2):
            row.addWidget(w)
        v.addLayout(row)
        for s in (self.leg1.n, self.leg2.n, self.leg1.d0, self.leg1.d1, self.leg2.d0, self.leg2.d1):
            s.valueChanged.connect(self._sync)

        self.cost = QLabel("")
        self.cost.setWordWrap(True)
        self.cost.setStyleSheet("font-size:11px;")
        v.addWidget(self.cost)

        self.picked = QLabel("")
        self.picked.setWordWrap(True)
        self.picked.setStyleSheet("color:#2c6e49;font-size:11px;")
        v.addWidget(self.picked)

        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#5c6170;font-size:11px;")
        v.addWidget(self.hint)

        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText("Choisir les atomes…")
        self.bb.accepted.connect(self.accept)
        self.bb.rejected.connect(self.reject)
        v.addWidget(self.bb)
        self._boxes = [w for w in self.findChildren(QFrame) if w.findChild(QRadioButton)]
        if current and current.get("mode") in self._radios:
            self._radios[current["mode"]].setChecked(True)
        self.set_phase("mode")
        self._sync()

    # ------------------------------------------------------------------ phases
    def set_phase(self, phase: str):
        """« mode » : on choisit le type de scan. « ranges » : on règle les distances, déjà remplies.

        Les deux étaient dans la même fenêtre, et il fallait taper soi-même la distance de départ avant
        même d'avoir désigné les atomes — donc avant que Lilian puisse la connaître. En séparant, la
        seconde étape arrive quand les atomes sont choisis, et les valeurs y sont déjà justes.
        """
        self.phase = phase
        ranges = phase == "ranges"
        for b in self._boxes:
            b.setVisible(not ranges)
        self.leg1.setVisible(ranges)
        self.leg2.setVisible(ranges)
        self.picked.setVisible(ranges)
        self.bb.button(QDialogButtonBox.Ok).setText(_tr("Lancer le scan") if ranges else "Choisir les atomes…")
        self.setWindowTitle(_tr("Scan — distances à balayer") if ranges else "Scan — type de balayage")
        self._sync()
        self.adjustSize()

    def preset_from(self, labels, dists):
        """Remplit les deux blocs avec les atomes désignés et leurs distances mesurées."""
        for leg, k in ((self.leg1, 0), (self.leg2, 1)):
            if k < len(dists):
                leg.preset(float(dists[k]), labels[k] if k < len(labels) else "")
        self.picked.setText("Le premier point du scan sera la géométrie actuelle : c'est lui qui servira "
                            "de zéro aux énergies relatives.")

    def mode(self) -> str:
        for key, r in self._radios.items():
            if r.isChecked():
                return key
        return "simple"

    def _sync(self, *_a):
        # Les boutons radio émettent leur signal dès leur création, avant que les deux blocs de réglages
        # existent : on ne fait rien tant que la fenêtre n'est pas complète.
        if not hasattr(self, "picked"):
            return
        mode = self.mode()
        two = mode in ("grid", "seq")
        self.leg2.setEnabled(two)
        if getattr(self, "phase", "mode") == "ranges":
            self.leg2.setVisible(two)
        n1 = self.leg1.values()["steps"]
        n2 = self.leg2.values()["steps"]
        if mode == "simple":
            n = n1
            why = "%d optimisations sous contrainte." % n
        elif mode == "grid":
            n = n1 * n2
            why = (_tr("%d × %d = <b>%d</b> optimisations sous contrainte. Le coût d'une grille est le PRODUIT "
                   "des deux séries : doubler la finesse d'un axe double le temps total." )% (n1, n2, n))
        else:
            n = n1 + n2
            why = (_tr("%d + %d = <b>%d</b> optimisations sous contrainte — la SOMME des deux séries, et non "
                   "leur produit.") % (n1, n2, n))
        warn = ""
        if n > 150:
            warn = ("<br><span style='color:#C0392B'>Au-delà d'une centaine d'images, prévoyez un niveau "
                    "semi-empirique ou une petite base : chaque image est une optimisation complète.</span>")
        self.cost.setText(why + warn)
        self.hint.setText({
            "simple": "Vous désignerez ensuite DEUX atomes dans la vue 3D.",
            "grid": "Vous désignerez QUATRE atomes : d'abord le couple bleu, puis le couple rouge.",
            "seq": "Vous désignerez QUATRE atomes : le couple bleu (premier scan), puis le couple rouge "
                   "(second scan, lancé depuis la géométrie d'arrivée du premier).",
        }[mode])

    def values(self) -> Dict:
        mode = self.mode()
        out = {"mode": mode, "legs": [self.leg1.values()]}
        out["targets"] = [self.leg1.targets()]
        if mode in ("grid", "seq"):
            out["legs"].append(self.leg2.values())
            out["targets"].append(self.leg2.targets())
        return out
