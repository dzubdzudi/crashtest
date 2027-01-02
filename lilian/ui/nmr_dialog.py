"""Résultats de RMN quantique (GIAO) : spectre en bâtons + tableau des déplacements."""
from typing import Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTabWidget,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import math

from lilian.nmr.display import COLORS

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


#: Ce que veut dire chaque niveau de confiance, en infobulle.
#:
#: CETTE TABLE N'AVAIT QU'UNE SEULE CLÉ, « qm », alors que `COLORS` en a quatre. Toute
#: prédiction EMPIRIQUE — donc tout résultat qui n'est pas un calcul GIAO — levait une
#: `KeyError` en construisant le tableau, et la fenêtre de résultats ne s'ouvrait pas du tout.
#: Vu de l'utilisateur : « les résultats ne se rouvrent pas en double-cliquant ». Un dictionnaire
#: incomplet lu par un indexage direct ne rate pas une infobulle : il fait tomber la fenêtre
#: entière, et l'on cherche la panne du côté du double-clic.
CONF_TXT = {
    "qm": "valeur calculée (GIAO)",
    "green": "valeur tirée d'environnements très proches : estimation sûre",
    "orange": "valeur tirée d'environnements voisins : estimation indicative",
    "grey": "aucun environnement comparable : valeur par défaut de la famille",
}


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
        #: L'échelle CONVENTIONNELLE du noyau (0-12 ppm en ¹H, 0-220 en ¹³C). On y revient d'un
        #: double-clic. Elle est gardée à part parce que le zoom la remplace sans la détruire.
        self.plein = (lo, hi)
        self.mol = mol
        self.tous = list(tous if tous is not None else preds)
        self.montrer_integration = False
        self.montrer_multiplicite = True
        self._glisse = None
        self.setMinimumHeight(210)
        self.setMouseTracking(True)
        self.setToolTip(_tr("Molette : zoomer. Glisser : déplacer. Double-clic : échelle entière."))

    # ------------------------------------------------------------------ zoom et déplacement
    #: Marge laissée de chaque côté des pics par l'ajustement automatique, en ppm.
    MARGE_AUTO = 0.25

    def etendue_des_pics(self):
        """(min, max) des déplacements affichés, ou None s'il n'y en a aucun."""
        vals = [float(p["shift"]) for p in self.preds if p.get("shift") is not None]
        return (min(vals), max(vals)) if vals else None

    def ajuster_aux_pics(self):
        """Cadre l'axe sur les pics.

        C'est la réponse à un cas concret : le propane donne deux signaux ¹H, à 0,86 et 0,98 ppm.
        Tracés sur l'échelle conventionnelle de 0 à 12 ppm, ils tombent dans le même millimètre
        et le spectre ne montre plus rien — alors que c'est justement l'écart entre les deux
        qu'on veut lire. L'échelle entière reste à un double-clic.
        """
        e = self.etendue_des_pics()
        if e is None:
            return False
        lo, hi = e
        marge = max(self.MARGE_AUTO, (hi - lo) * 0.18)
        self.poser_echelle(lo - marge, hi + marge)
        return True

    def echelle_entiere(self):
        """Revient à l'échelle conventionnelle du noyau."""
        self.poser_echelle(*self.plein)

    def poser_echelle(self, lo: float, hi: float):
        """Fixe l'axe, en refusant une fenêtre absurde.

        La borne basse n'est pas un caprice : sous un millième de ppm, l'écartement des raies
        d'un massif — qui est en PIXELS et non à l'échelle, voir la note de classe — deviendrait
        plus large que la fenêtre, et le dessin mentirait sur la position des raies.
        """
        lo, hi = float(min(lo, hi)), float(max(lo, hi))
        if hi - lo < 0.01:
            milieu = (lo + hi) / 2.0
            lo, hi = milieu - 0.005, milieu + 0.005
        self.lo, self.hi = lo, hi
        self.update()

    # LE ZOOM À LA MOLETTE ET LE DÉPLACEMENT AU GLISSÉ ONT ÉTÉ RETIRÉS.
    #
    # Il y avait ici quatre gestes : molette pour zoomer autour du curseur, glissé pour
    # déplacer, double-clic pour tout revoir, et une ligne d'aide sous le tracé pour les
    # annoncer. L'utilisateur les a fait retirer — « c'est juste chiant », et l'aide avec.
    #
    # Le motif tient, et il n'est pas seulement affaire de goût : la molette sert d'abord à
    # FAIRE DÉFILER le panneau, et un tracé qui la capture pour zoomer piège le geste le plus
    # banal — on veut descendre la page, on se retrouve à dix fois l'échelle sans comprendre.
    # Le réglage de l'axe se fait maintenant au chiffre, dans les deux champs d'intervalle
    # placés au-dessus : on DIT la fenêtre qu'on veut au lieu de la chercher à tâtons, ce qui
    # est plus sûr et se note dans un cahier.

    def poser_integration(self, on: bool):
        self.montrer_integration = bool(on)
        self.update()

    def poser_multiplicite(self, on: bool):
        self.montrer_multiplicite = bool(on)
        self.update()

    def _pas_de_graduation(self):
        """Le pas des graduations principales et secondaires, pour l'étendue affichée.

        On cherche le pas « rond » le plus proche d'un dixième de l'étendue : 1, 2 ou 5 fois
        une puissance de dix. C'est la règle ordinaire des axes, et elle vaut ici parce qu'un
        spectre se lit en comparant des positions — un repère à 0,17 ppm n'aide personne.
        """
        etendue = max(1e-6, self.hi - self.lo)
        dix = 10.0 ** math.floor(math.log10(etendue / 10.0))
        # ON PREND LE PAS QUI APPROCHE LE MIEUX DIX INTERVALLES, et non le premier pas rond
        # au-dessus du dixième de l'étendue. Cette première formule ARRONDISSAIT TOUJOURS VERS
        # LE HAUT : sur 0–12 ppm elle retenait 2 ppm, soit six intervalles là où un pas de
        # 1 ppm en donne douze et serre bien mieux la cible ; sur 0–220 elle retenait 50, soit
        # quatre intervalles pour tout un spectre carbone. Comparer les candidats et garder le
        # plus proche de la cible coûte quatre divisions et donne la bonne densité partout.
        candidats = [f * dix for f in (0.5, 1.0, 2.0, 5.0, 10.0, 20.0)]
        grand = min(candidats, key=lambda pas: abs(etendue / pas - 10.0))
        # Cinq subdivisions sous un pas de 1, 5 ou 10 ; quatre sous un pas de 2. Dans tous les
        # cas un nombre entier de traits, donc aucun reste visible en bout d'axe.
        rapport = grand / dix
        sous = 4.0 if abs(rapport - 2.0) < 1e-9 or abs(rapport - 20.0) < 1e-9 else 5.0
        return grand, grand / sous

    def _x(self, ppm):
        """L'abscisse d'un déplacement, en pixels. Les marges suivent l'échelle du dessin.

        Elles étaient écrites en dur — 30 à gauche, 44 en tout. Sur une figure exportée quatre
        mille pixels de large, une marge de trente pixels disparaît : le cadre et l'axe, eux,
        sont tracés à l'échelle, de sorte que les raies se retrouvaient décalées par rapport à
        leurs propres graduations. Une conversion de coordonnées doit employer les mêmes marges
        que ce qui les dessine, faute de quoi la figure se ment à elle-même.
        """
        e = self._echelle()
        gauche, droite = 34.0 * e, 12.0 * e
        util = max(1.0, self.width() - gauche - droite)
        return gauche + (self.hi - ppm) / max(1e-9, self.hi - self.lo) * util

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

    #: Largeur pour laquelle toutes les dimensions de ce tracé ont été réglées. Voir `_echelle`.
    LARGEUR_DE_REFERENCE = 760.0

    def _echelle(self) -> float:
        """Le facteur par lequel multiplier TOUTES les dimensions du dessin.

        POURQUOI LES SPECTRES EXPORTÉS ÉTAIENT ILLISIBLES
        --------------------------------------------------
        L'export à 600 points par pouce ne capture pas l'écran : il REDIMENSIONNE le tracé à
        quatre mille pixels de large et le fait redessiner à cette taille, ce qui donne des
        traits nets au lieu d'une image agrandie. Le principe est bon ; il supposait seulement
        que le dessin s'adapte à la taille qu'on lui donne.

        Il ne s'adaptait pas. Les polices, les graduations, les épaisseurs de trait et les
        marges étaient écrites en pixels fixes, réglés pour une fenêtre de sept cents pixels.
        Portés tels quels sur quatre mille, les chiffres de l'axe occupaient trois millièmes de
        la largeur : le fichier était juste, la figure inutilisable.

        Tout passe donc par ce facteur. C'est la seule façon qu'une figure exportée ressemble à
        ce qu'on voit à l'écran, en plus fin — et non en plus petit.
        """
        return max(0.75, min(8.0, self.width() / self.LARGEUR_DE_REFERENCE))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.fillRect(self.rect(), QColor("white"))
        w, h = self.width(), self.height()
        e = self._echelle()
        marge_g, marge_d = 34.0 * e, 12.0 * e
        base = h - 30.0 * e
        # De la place en haut pour les étiquettes : le nom du massif, et l'accolade avec le
        # nombre de hydrogènes quand il est demandé.
        haut = (34 if self.montrer_integration else 20) * e
        # LE CADRE. Il n'y avait qu'une ligne d'axe ; un spectre publié se présente dans un
        # cadre, qui donne une référence au regard et délimite la zone de mesure.
        p.setPen(QPen(QColor(150, 150, 156), max(1.0, 1.1 * e)))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(marge_g, 6.0 * e, w - marge_g - marge_d, base - 6.0 * e))
        p.setPen(QPen(QColor(110, 110, 110), max(1.0, 1.3 * e)))
        p.drawLine(QPointF(marge_g, base), QPointF(w - marge_d, base))
        # LE PAS SUIT L'ÉTENDUE AFFICHÉE.
        #
        # Il valait 1 ppm dès que l'étendue descendait sous 100, quelle qu'elle fût ensuite.
        # Sur l'axe complet de l'hydrogène — 0 à 12 ppm — cela donne treize repères, ce qui
        # va ;
        # mais resserré sur 0–2 ppm, justement pour séparer deux signaux voisins, il n'en
        # restait plus que TROIS. On venait de gagner la résolution et l'on perdait la règle
        # qui permet de la lire.
        #
        # On vise donc une dizaine d'intervalles quelle que soit l'étendue, en s'arrêtant sur
        # un pas « rond » — 1, 2 ou 5 fois une puissance de dix — parce qu'une graduation à
        # 0,17 ppm ne se lit pas. Des traits SECONDAIRES, non étiquetés, subdivisent chaque
        # intervalle : ils donnent la position à l'œil sans encombrer de chiffres.
        grand, petit = self._pas_de_graduation()
        p.setPen(QPen(QColor(168, 168, 176), max(1.0, 0.9 * e)))
        v = math.floor(self.lo / petit) * petit
        while v <= self.hi + 1e-9:
            if v >= self.lo - 1e-9:
                x = self._x(v)
                p.drawLine(QPointF(x, base), QPointF(x, base - 4.0 * e))
            v += petit
        p.setPen(QPen(QColor(90, 90, 96), max(1.0, 1.2 * e)))
        chiffres = QFont(self.font())
        chiffres.setPixelSize(max(9, int(round(12.0 * e))))
        p.setFont(chiffres)
        decimales = max(0, min(3, -int(math.floor(math.log10(grand))) if grand < 1 else 0))
        v = math.floor(self.lo / grand) * grand
        while v <= self.hi + 1e-9:
            if v >= self.lo - 1e-9:
                x = self._x(v)
                # Les graduations pointent VERS L'INTÉRIEUR du cadre, comme sur un spectre
                # publié : à l'extérieur, elles empiètent sur les chiffres.
                p.drawLine(QPointF(x, base), QPointF(x, base - 8.0 * e))
                p.drawText(QRectF(x - 40.0 * e, base + 3.0 * e, 80.0 * e, 18.0 * e),
                           Qt.AlignHCenter | Qt.AlignTop,
                           ("%.*f" % (decimales, v)) if decimales else str(int(round(v))))
            v += grand
        titre = QFont(self.font())
        titre.setPixelSize(max(10, int(round(13.0 * e))))
        titre.setBold(True)
        p.setFont(titre)
        # Le libellé est posé À L'INTÉRIEUR du cadre, avec sa propre marge : collé au bord
        # gauche, son delta était rogné d'un pixel ou deux — peu de chose, mais visible sur une
        # figure destinée à être publiée.
        p.drawText(QRectF(marge_g + 8.0 * e, 9.0 * e, 200.0 * e, 22.0 * e),
                   Qt.AlignLeft | Qt.AlignTop, _tr("δ (ppm)"))

        massifs = self._massifs()
        mx = max([m["n"] for m in massifs], default=1)
        petite = QFont(self.font())
        petite.setPixelSize(max(8, int(round(10.5 * e))))
        for m in massifs:
            x = self._x(min(max(m["ppm"], self.lo), self.hi))
            hauteur = (0.35 + 0.65 * m["n"] / mx) * (h - 52.0 * e - haut)
            couleur = QColor(*COLORS.get(m["conf"], COLORS["grey"]))
            forme = m["forme"]
            intensites = forme["intensites"] if forme else [1.0]
            # La raie la plus intense du massif atteint la hauteur du signal : c'est l'AIRE
            # totale qui porte le nombre de hydrogènes, pas la hauteur d'une raie.
            pic = max(intensites) or 1.0
            n_raies = len(intensites)
            ecart = self.ECART_PX * e
            x0 = x - (n_raies - 1) * ecart / 2.0
            p.setPen(QPen(couleur, (2 if n_raies > 1 else 3) * e))
            for k, inten in enumerate(intensites):
                xi = x0 + k * ecart
                p.drawLine(QPointF(xi, base), QPointF(xi, base - hauteur * inten / pic))
            sommet = base - hauteur
            if forme and n_raies > 1:
                p.setFont(petite)
                p.setPen(QColor(90, 94, 104))
                # Les noms de massifs étaient dessinés tels quels, donc en français, y
                # compris dans l'interface anglaise — ils ne passaient par aucun traducteur.
                etiquette = _tr(forme["abrege"])
                if forme["premier_ordre_douteux"]:
                    # Δν ≈ J : le massif réel n'est plus un multiplet de Pascal. On le signale
                    # plutôt que de laisser croire que la forme dessinée est celle qu'on verra.
                    etiquette += " ?"
                p.drawText(QRectF(x - 40.0 * e, sommet - 17.0 * e, 80.0 * e, 15.0 * e),
                           Qt.AlignCenter, etiquette)
            if self.montrer_integration and m["n"] > 0 and self.preds[0]["nucleus"] == "1H":
                self._accolade(p, x0 - 3.0 * e, x0 + (n_raies - 1) * ecart + 3.0 * e,
                               sommet - (30.0 if forme and n_raies > 1 else 18.0) * e,
                               _tr("%dH") % m["n"], petite, e)

    def _accolade(self, p, gauche: float, droite: float, y: float, texte: str, police,
                  e: float = 1.0):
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
        LARGEUR_MIN = 26.0 * e
        if droite - gauche < LARGEUR_MIN:
            milieu = (gauche + droite) / 2.0
            gauche, droite = milieu - LARGEUR_MIN / 2.0, milieu + LARGEUR_MIN / 2.0
        milieu = (gauche + droite) / 2.0
        creux = 5.0 * e
        che = QPainterPath()
        che.moveTo(gauche, y)
        che.quadTo(gauche, y - creux, gauche + creux, y - creux)
        che.lineTo(milieu - creux, y - creux)
        che.quadTo(milieu, y - creux, milieu, y - 2 * creux)
        che.quadTo(milieu, y - creux, milieu + creux, y - creux)
        che.lineTo(droite - creux, y - creux)
        che.quadTo(droite, y - creux, droite, y)
        p.setPen(QPen(QColor(110, 114, 126), max(1.0, 1.3 * e)))
        p.drawPath(che)
        p.setFont(police)
        p.setPen(QColor(60, 64, 74))
        p.drawText(QRectF(milieu - 40.0 * e, y - 2 * creux - 16.0 * e, 80.0 * e, 15.0 * e),
                   Qt.AlignCenter, texte)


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
            # LES COMMANDES D'ÉCHELLE SONT ICI AUSSI.
            #
            # Elles n'avaient été posées que sur le panneau RMN. Or c'est CETTE fenêtre que l'on
            # ouvre pour regarder un spectre, et l'utilisateur n'a donc rien vu changer : le
            # zoom existait, sur l'autre tracé. Deux endroits créent un `StickPlot` ; ajouter une
            # commande à un seul des deux revient à ne l'ajouter nulle part pour qui utilise
            # l'autre.
            trace = StickPlot(sel, lo, hi, mol=mol, tous=preds)
            l.addWidget(trace)
            rang = QHBoxLayout()
            b_fit = QPushButton(_tr("Ajuster aux pics"))
            b_fit.setToolTip(_tr("Cadre l'axe sur les signaux calculés, avec une petite marge."))
            b_fit.clicked.connect(lambda _c=False, tr=trace: tr.ajuster_aux_pics())
            b_plein = QPushButton(_tr("Échelle entière"))
            b_plein.setToolTip(_tr("Revient à l'échelle conventionnelle du noyau."))
            b_plein.clicked.connect(lambda _c=False, tr=trace: tr.echelle_entiere())
            rang.addWidget(b_fit)
            rang.addWidget(b_plein)
            rang.addWidget(QLabel(_tr("molette : zoomer · glisser : déplacer · "
                                      "double-clic : tout voir")))
            rang.addStretch(1)
            l.addLayout(rang)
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
                        it.setForeground(QColor(*COLORS.get(q["conf"], COLORS["grey"])))
                        it.setToolTip(_tr(CONF_TXT.get(q["conf"], "")))
                    tb.setItem(r, c, it)
            tb.resizeColumnsToContents()
            l.addWidget(tb)
            tabs.addTab(page, "13C" if nuc == "13C" else "1H")
