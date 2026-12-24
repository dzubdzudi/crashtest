"""Résultats de RMN quantique (GIAO) : spectre en bâtons + tableau des déplacements."""
from typing import Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from lilian.nmr.display import COLORS

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


CONF_TXT = {"qm": "valeur calculée (GIAO)"}


class StickPlot(QWidget):
    def __init__(self, preds: List[Dict], lo: float, hi: float):
        super().__init__()
        self.preds, self.lo, self.hi = preds, lo, hi
        self.setMinimumHeight(190)

    def _x(self, ppm):
        return 30 + (self.hi - ppm) / (self.hi - self.lo) * (self.width() - 44)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        w, h = self.width(), self.height()
        p.setPen(QColor(110, 110, 110))
        p.drawLine(30, h - 26, w - 8, h - 26)
        step = 20 if self.hi - self.lo > 100 else 1
        v = int(self.lo // step * step)
        while v <= self.hi:
            if v >= self.lo:
                x = self._x(v)
                p.drawLine(QPointF(x, h - 26), QPointF(x, h - 21))
                p.drawText(QRectF(x - 20, h - 20, 40, 14), Qt.AlignCenter, str(v))
            v += step
        p.drawText(4, 14, "δ (ppm)")
        # regroupe les signaux identiques (même valeur, même confiance) : hauteur = nombre d'atomes
        groups: Dict = {}
        for q in self.preds:
            n = max(1, len(q["hs"])) if q["nucleus"] == "1H" else 1
            k = (round(q["shift"], 2), q["conf"])
            groups[k] = groups.get(k, 0) + n
        mx = max(groups.values()) if groups else 1
        for (ppm, conf), n in groups.items():
            x = self._x(min(max(ppm, self.lo), self.hi))
            p.setPen(QPen(QColor(*COLORS[conf]), 3))
            p.drawLine(QPointF(x, h - 26), QPointF(x, h - 26 - (0.35 + 0.65 * n / mx) * (h - 52)))


class NmrDialog(QDialog):
    def __init__(self, parent, preds: List[Dict], mol, qm: Optional[Dict] = None):
        super().__init__(parent)
        self.setWindowTitle("RMN quantique (GIAO)")
        self.resize(820, 700)
        v = QVBoxLayout(self)
        if qm:
            ref = qm.get("reference")
            txt = [_tr("Niveau : <b>%s</b> — milieu : <b>%s</b> — %s/%s conformère(s) retenu(s) "
                       "à %g K.")
                   % (qm.get("level", "?"), qm.get("solvent", "?"), qm.get("n_kept", "?"),
                      qm.get("n_conf", "?"), qm.get("temperature", 298.15))]
            if qm.get("weights"):
                txt.append(_tr("Poids de Boltzmann : ") + ", ".join(f"{w * 100:.1f} %" for w in qm["weights"]) + ".")
            if ref:
                txt.append(
                    _tr("Référence TMS calculée au même niveau : σ(C) = %.2f ppm, "
                        "σ(H) = %.2f ppm (%s) ; δ = σ(TMS) − σ(atome).")
                    % (ref["C"], ref["H"], qm.get("reference_how", "")))
            else:
                txt.append(_tr("<b>Sans référence TMS</b> : les valeurs du tableau sont des écrans σ, pas des déplacements δ."))
            for nt in qm.get("notes", []):
                txt.append("⚠ " + nt)
            head = QLabel("<br>".join(txt))
            head.setWordWrap(True)
            head.setTextFormat(Qt.RichText)
            v.addWidget(head)
        else:
            leg = QLabel("<span style='color:rgb(30,150,60)'>■ vert : fiable</span> &nbsp; "
                         "<span style='color:rgb(230,130,0)'>■ orange : moyen</span> &nbsp; "
                         "<span style='color:rgb(130,130,130)'>■ gris : pas assez d'information</span> &nbsp;&nbsp; "
                         "Méthode et limites : Info → Détails.")
            leg.setTextFormat(Qt.RichText)
            v.addWidget(leg)
        tabs = QTabWidget()
        v.addWidget(tabs)
        self.qm = qm
        for nuc, lo, hi in (("13C", -10, 230), ("1H", -1, 13)):
            sel = [q for q in preds if q["nucleus"] == nuc]
            page = QWidget()
            l = QVBoxLayout(page)
            l.addWidget(StickPlot(sel, lo, hi))
            if qm:
                cols = ["Atome(s)", "δ (ppm)", "σ (ppm)", "Correction H polaire", "Conformères", "Dispersion σ"]
            else:
                cols = ["Atome", "δ (ppm)", "Confiance", "Exemples", "Rayon", "Écart-type"]
            tb = QTableWidget(len(sel), len(cols))
            tb.setHorizontalHeaderLabels(cols)
            for r, q in enumerate(sorted(sel, key=lambda q: -q["shift"])):
                a = mol.atoms[q["atom"]]
                if qm:
                    ats = q.get("atoms") or [q["atom"]]
                    label = ", ".join(f"{mol.atoms[i].el}{i + 1}" for i in ats[:6]) + ("…" if len(ats) > 6 else "")
                    corr = q.get("polar_correction", 0.0)
                    vals = [label, f"{q['shift']:.2f}", f"{q.get('sigma', 0.0):.2f}",
                            (f"{q.get('polar', '')} {corr:+.2f}" if corr else "—"),
                            str(q["n"]), f"{q['sd']:.2f}"]
                else:
                    vals = [f"{a.el}{q['atom'] + 1}" + (f" ({len(q['hs'])} H)" if nuc == "1H" and q["hs"] else ""),
                            f"{q['shift']:.2f}", q["conf"], str(q["n"]), str(q["r"]), f"{q['sd']:.2f}"]
                for c, tx in enumerate(vals):
                    it = QTableWidgetItem(tx)
                    if c == 2 and not qm:
                        it.setForeground(QColor(*COLORS[q["conf"]]))
                        it.setToolTip(CONF_TXT[q["conf"]])
                    tb.setItem(r, c, it)
            tb.resizeColumnsToContents()
            l.addWidget(tb)
            tabs.addTab(page, "13C" if nuc == "13C" else "1H")
