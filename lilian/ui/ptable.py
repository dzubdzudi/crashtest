"""Tableau périodique (jusqu'au xénon), version « Can I lick it? » — blague, aucun conseil de sécurité."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget, QHBoxLayout

ROWS = [
    {1: "H", 18: "He"},
    {1: "Li", 2: "Be", **{13 + k: s for k, s in enumerate("B C N O F Ne".split())}},
    {1: "Na", 2: "Mg", **{13 + k: s for k, s in enumerate("Al Si P S Cl Ar".split())}},
    {1: "K", 2: "Ca", **{3 + k: s for k, s in enumerate("Sc Ti V Cr Mn Fe Co Ni Cu Zn".split())},
     **{13 + k: s for k, s in enumerate("Ga Ge As Se Br Kr".split())}},
    {1: "Rb", 2: "Sr", **{3 + k: s for k, s in enumerate("Y Zr Nb Mo Tc Ru Rh Pd Ag Cd".split())},
     **{13 + k: s for k, s in enumerate("In Sn Sb Te I Xe".split())}},
]

# 4 catégories (0 vert … 3 rouge) — classement humoristique inspiré du mème « Can I lick it? »
LICK = {}
for cat, syms in enumerate((
        "He Ne Ar Kr Xe C N O Si Ti Zr Ag",
        "H B Mg Al S Fe Zn Cu Sc Y V Mn Mo Nb Ga Ge Sn Ru Rh Pd",
        "Li Na K Ca Sr Rb Cr Co Ni I Te Se Sb In",
        "Be F P Cl Br As Cd Tc")):
    for s in syms.split():
        LICK[s] = cat

CATS = [("#5cb85c", "black", "Sure, lick away"), ("#f0d84a", "black", "Maybe? Hmm…"),
        ("#f0a030", "black", "Please don't"), ("#d9534f", "white", "Absolutely not")]
FOOTER = "For humor only — never lick chemicals. This is not safety advice."


class PeriodicTable(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Periodic table — Can I lick it?")
        self.chosen = None
        root = QVBoxLayout(self)
        title = QLabel("<b>Can I lick it?</b>")
        title.setAlignment(Qt.AlignCenter)
        root.addWidget(title)
        grid = QWidget()
        g = QGridLayout(grid)
        g.setSpacing(2)
        for r, row in enumerate(ROWS):
            for c, sym in row.items():
                b = QPushButton(sym)
                b.setFixedSize(42, 36)
                bg, fg, tip = CATS[LICK.get(sym, 1)]
                b.setStyleSheet(f"background:{bg};color:{fg};font-weight:bold;border:1px solid #555;border-radius:3px;")
                b.setToolTip(tip)
                b.clicked.connect(lambda _=False, s=sym: self._pick(s))
                g.addWidget(b, r, c - 1)
        root.addWidget(grid)
        leg = QWidget()
        h = QHBoxLayout(leg)
        for bg, fg, txt in CATS:
            lab = QLabel(txt)
            lab.setStyleSheet(f"background:{bg};color:{fg};padding:3px 8px;border-radius:3px;font-weight:bold;")
            h.addWidget(lab)
        root.addWidget(leg)
        foot = QLabel(FOOTER)
        foot.setAlignment(Qt.AlignCenter)
        foot.setStyleSheet("color:#777;font-style:italic;")
        root.addWidget(foot)

    def _pick(self, s):
        self.chosen = s
        self.accept()
