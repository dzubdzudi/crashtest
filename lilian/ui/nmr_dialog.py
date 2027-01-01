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
    """Spectre en bâtons, avec la MULTIPLICITÉ et, au choix, le nombre de hydrogènes.

    Un bâton par signal ne dit pas ce qu'on lit sur un spectre réel : un massif a une forme, et
    c'est elle qui renseigne sur l'environnement. Le CH₃ d'un éthyle n'est pas une raie, c'est un
    triplet 1:2:1 — et c'est ce triplet qui dit qu'il a deux voisins.

    DEUX HONNÊTETÉS À TENIR DANS LE DESSIN.

    * L'ÉCARTEMENT N'EST PAS À L'ÉCHELLE, et ne peut pas l'être. Un couplage de 7 Hz à 400 MHz
      vaut 0,0175 ppm : sur un axe de 0 à 12 ppm large de sept cents pixels, le triplet entier
      tiendrait dans un pixel. Les raies sont donc écartées d'un nombre fixe de pixels, et la
      légende le dit. La FORME — combien de raies, dans quelles proportions — est juste.
    * Le couplage n'est pas calculé. Rien dans un calcul GIAO ne donne un J ; l'obtenir demande
      un tout autre calcul. La valeur employée est nominale, et annoncée comme telle.
    """

    #: Écartement des raies d'un massif, en pixels. Voir la note sur l'échelle ci-dessus.
    ECART_PX = 4.0

    def __init__(self, preds: List[Dict], lo: float, hi: float, mol=None,
                 tous: Optional[List[Dict]] = None):
        super().__init__()
        self.preds, self.lo, self.hi = preds, lo, hi
        self.mol = mol
        self.tous = list(tous if tous is not None else preds)
        self.montrer_integration = False
        self.montrer_multiplicite = True
        self.setMinimumHeight(210)

    def poser_integration(self, on: bool):
        self.montrer_integration = bool(on)
        self.update()

    def poser_multiplicite(self, on: bool):
        self.montrer_multiplicite = bool(on)
        self.update()

    def _x(self, ppm):
        return 30 + (self.hi - ppm) / (self.hi - self.lo) * (self.width() - 44)

    # ------------------------------------------------------------------ contenu
    def _massifs(self) -> List[Dict]:
        """Un massif par signal : position, hauteur, raies, nom, intégration.

        Les signaux de même déplacement sont réunis — ce que fait un spectre — mais seulement
        s'ils ont AUSSI la même forme : deux massifs différents qui tombent au même endroit se
        recouvrent sur un vrai spectre, ils ne fusionnent pas en un bâton plus haut.
        """
        from lilian.nmr import multiplicite as MU
        vus: Dict = {}
        for q in self.preds:
            n = max(1, len(q.get("hs") or [])) if q["nucleus"] == "1H" else 1
            forme = None
            if q["nucleus"] == "1H" and self.mol is not None and self.montrer_multiplicite:
                try:
                    forme = MU.decrire(self.mol, q, self.tous)
                except Exception:
                    forme = None
            cle = (round(q["shift"], 2), q["conf"], None if forme is None else forme["nom"])
            if cle in vus:
                vus[cle]["n"] += n
                continue
            vus[cle] = {"ppm": q["shift"], "conf": q["conf"], "n": n, "forme": forme}
        return list(vus.values())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("white"))
        w, h = self.width(), self.height()
        base = h - 26
        # De la place en haut pour les étiquettes : le nom du massif, et l'accolade avec le
        # nombre de hydrogènes quand il est demandé.
        haut = 34 if self.montrer_integration else 20
        p.setPen(QColor(110, 110, 110))
        p.drawLine(30, base, w - 8, base)
        step = 20 if self.hi - self.lo > 100 else 1
        v = int(self.lo // step * step)
        while v <= self.hi:
            if v >= self.lo:
                x = self._x(v)
                p.drawLine(QPointF(x, base), QPointF(x, base + 5))
                p.drawText(QRectF(x - 20, base + 6, 40, 14), Qt.AlignCenter, str(v))
            v += step
        p.drawText(4, 14, _tr("δ (ppm)"))

        massifs = self._massifs()
        mx = max([m["n"] for m in massifs], default=1)
        petite = QFont(self.font())
        petite.setPixelSize(9)
        for m in massifs:
            x = self._x(min(max(m["ppm"], self.lo), self.hi))
            hauteur = (0.35 + 0.65 * m["n"] / mx) * (h - 52 - haut)
            couleur = QColor(*COLORS[m["conf"]])
            forme = m["forme"]
            intensites = forme["intensites"] if forme else [1.0]
            # La raie la plus intense du massif atteint la hauteur du signal : c'est l'AIRE
            # totale qui porte le nombre de hydrogènes, pas la hauteur d'une raie.
            pic = max(intensites) or 1.0
            n_raies = len(intensites)
            x0 = x - (n_raies - 1) * self.ECART_PX / 2.0
            p.setPen(QPen(couleur, 2 if n_raies > 1 else 3))
            for k, inten in enumerate(intensites):
                xi = x0 + k * self.ECART_PX
                p.drawLine(QPointF(xi, base), QPointF(xi, base - hauteur * inten / pic))
            sommet = base - hauteur
            if forme and n_raies > 1:
                p.setFont(petite)
                p.setPen(QColor(90, 94, 104))
                etiquette = forme["abrege"]
                if forme["premier_ordre_douteux"]:
                    # Δν ≈ J : le massif réel n'est plus un multiplet de Pascal. On le signale
                    # plutôt que de laisser croire que la forme dessinée est celle qu'on verra.
                    etiquette += " ?"
                p.drawText(QRectF(x - 24, sommet - 14, 48, 12), Qt.AlignCenter, etiquette)
            if self.montrer_integration and m["n"] > 0 and self.preds[0]["nucleus"] == "1H":
                self._accolade(p, x0 - 3, x0 + (n_raies - 1) * self.ECART_PX + 3,
                               sommet - (26 if forme and n_raies > 1 else 16),
                               _tr("%dH") % m["n"], petite)

    def _accolade(self, p, gauche: float, droite: float, y: float, texte: str, police):
        """Une accolade COUCHÉE sur le massif, le nombre de hydrogènes au-dessus.

        C'est la notation d'une partie expérimentale : l'accolade embrasse le massif entier —
        toutes ses raies — pour dire que ces 3H sont ceux de CE signal et non d'une seule raie.
        Un simple chiffre posé au-dessus laisse croire qu'il compte la raie qu'il surmonte.
        """
        from PySide6.QtGui import QPainterPath
        gauche, droite = float(gauche), float(droite)
        # UNE ACCOLADE TROP COURTE NE SE LIT PAS COMME UNE ACCOLADE : à dix pixels de large elle
        # ressemble à un accent circonflexe posé au hasard. On lui donne une largeur minimale,
        # quitte à déborder un peu du massif — ce que fait aussi une accolade tracée à la main.
        LARGEUR_MIN = 26.0
        if droite - gauche < LARGEUR_MIN:
            milieu = (gauche + droite) / 2.0
            gauche, droite = milieu - LARGEUR_MIN / 2.0, milieu + LARGEUR_MIN / 2.0
        milieu = (gauche + droite) / 2.0
        creux = 5.0
        che = QPainterPath()
        che.moveTo(gauche, y)
        che.quadTo(gauche, y - creux, gauche + creux, y - creux)
        che.lineTo(milieu - creux, y - creux)
        che.quadTo(milieu, y - creux, milieu, y - 2 * creux)
        che.quadTo(milieu, y - creux, milieu + creux, y - creux)
        che.lineTo(droite - creux, y - creux)
        che.quadTo(droite, y - creux, droite, y)
        p.setPen(QPen(QColor(110, 114, 126), 1.3))
        p.drawPath(che)
        p.setFont(police)
        p.setPen(QColor(60, 64, 74))
        p.drawText(QRectF(milieu - 24, y - 2 * creux - 13, 48, 12), Qt.AlignCenter, texte)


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
