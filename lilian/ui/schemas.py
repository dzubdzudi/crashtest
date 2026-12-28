"""Petits schémas dessinés au-dessus de l'explication d'une brique.

Certaines briques se comprennent en une image et mal en un paragraphe. Le tri par diversité en est
l'exemple : « on découpe l'espace physico-chimique en cases et on n'en garde qu'un petit nombre par
case » demande un effort de représentation que le dessin fait à la place du lecteur.

Les schémas sont dessinés au trait, sans image à embarquer : ils suivent le thème clair ou sombre,
restent nets à n'importe quelle échelle, et ne pèsent rien dans l'exécutable.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

#: Les trois grandeurs portées par les arêtes du cube, dans l'ordre (x, y, profondeur).
AXES = ("MW", "logP", "TPSA")


class CubeDiversite(QWidget):
    """Un cube découpé en seize petits cubes, semé de points, avec ses trois axes nommés.

    CE QUE LE DESSIN DOIT FAIRE COMPRENDRE, et que le texte seul rend mal :

    1. chaque molécule est UN POINT, placé par ses trois nombres ;
    2. l'espace est découpé en petits cubes RÉGULIERS — d'où le réglage par largeur et non par
       bornes ;
    3. les points ne sont pas répartis uniformément : certains petits cubes en contiennent une
       grappe, d'autres un seul, beaucoup aucun. C'est exactement la situation que le tri corrige ;
    4. ce qu'on garde, c'est quelques points PAR petit cube — les pleins sont dégarnis, les
       solitaires sont conservés.

    Les points gardés sont pleins, les écartés sont creux : on lit la règle sans légende.
    """

    #: Quatre cases par arête visible donnent seize petits cubes sur la face avant.
    PAR_ARETE = 2
    #: Nombre maximal de points gardés par petit cube, tel que le dessin l'illustre.
    GARDES_PAR_CASE = 2
    #: Longueur des flèches du repère, en pixels.
    LONGUEUR_AXE = 40.0
    #: Profondeur de la projection cavalière, en fraction du côté, et son angle.
    FUITE = 0.34
    ANGLE_FUITE = 32.0
    #: Hauteur réservée sous le cube, pour la légende.
    BAS_RESERVE = 34.0
    #: Hauteur réservée en haut, contre l'arête supérieure arrière.
    #
    # Il n'y a PLUS de réserve latérale : les flèches ne parcourent plus l'arête entière, leurs
    # noms se tiennent près du coin d'origine, et aucun ne déborde du cube sur les côtés. La
    # réserve d'alors était du vide que personne n'occupait, et c'est le cube qui rétrécissait
    # pour rien — aucun test ne pouvait d'ailleurs la distinguer de zéro, à aucune taille.
    MARGE_HAUT = 12.0

    def __init__(self, parent=None, hauteur: int = 250):
        super().__init__(parent)
        self.setMinimumHeight(hauteur)
        self.setMinimumWidth(320)
        self._points = self._semer()

    # ---------------------------------------------------------------- disposition des points
    def _semer(self):
        """Place des points de façon reproductible, avec des grappes et des vides.

        Un semis uniforme ne montrerait rien : c'est le DÉSÉQUILIBRE qui justifie le tri. On place
        donc une grappe dense dans un coin — la famille de molécules que le score récompense —, et
        quelques points isolés ailleurs.
        """
        import random
        a = random.Random(7)
        pts = []
        # LA GRAPPE TIENT DANS UNE SEULE CASE, et c'est tout l'objet du dessin : neuf molécules
        # presque identiques, dont sept seront écartées. Étalée sur plusieurs cases, elle ne
        # montrerait rien — le tri n'aurait presque rien à retirer et l'image dirait le contraire
        # de la règle qu'elle illustre.
        for _ in range(9):
            pts.append((a.uniform(0.28, 0.47), a.uniform(0.28, 0.47), a.uniform(0.28, 0.47)))
        # Le reste de l'espace, clairsemé : des molécules seules dans leur case, toutes gardées.
        for _ in range(13):
            pts.append((a.uniform(0.04, 0.96), a.uniform(0.04, 0.96), a.uniform(0.05, 0.95)))
        return pts

    def _case(self, p):
        n = self.PAR_ARETE * 2
        return tuple(min(n - 1, int(v * n)) for v in p)

    def _gardes(self):
        """Quels points restent : au plus GARDES_PAR_CASE par petit cube, les premiers venus."""
        compte = {}
        garde = set()
        for i, p in enumerate(self._points):
            c = self._case(p)
            compte[c] = compte.get(c, 0) + 1
            if compte[c] <= self.GARDES_PAR_CASE:
                garde.add(i)
        return garde

    # ------------------------------------------------------------------------- projection
    #: Les trois arêtes qui portent les flèches, dans l'ordre de AXES.
    ARETES_REPERE = ((1, 0, 0), (0, 1, 0), (0, 0, 1))

    def origine_repere(self, rect):
        """Le coin du cube d'où partent les trois flèches : (0, 0, 0), le zéro des trois grandeurs.

        Le repère n'est plus posé À CÔTÉ du cube, il EST le cube : chaque flèche est une arête, et
        leur point commun est le coin le plus proche du lecteur. Un repère séparé disait les mêmes
        directions, mais laissait au lecteur le soin de les reporter sur le dessin ; porté par les
        arêtes, il ne peut plus désigner autre chose que ce qu'on voit.

        Ce coin est en bas à droite À L'ÉCRAN, ce qui impose le sens de la projection : MW croît
        vers la gauche. C'est le prix à payer pour que les trois flèches partent toutes de ce
        coin-là en pointant vers les valeurs CROISSANTES ; les faire partir d'un coin où deux
        grandeurs décroissent aurait été un repère faux.
        """
        return self._projeter(0, 0, 0, rect)

    def _projeter(self, x, y, z, rect):
        """Projection cavalière : simple, lisible, et sans perspective trompeuse.

        Une vraie perspective rendrait les petits cubes du fond plus petits, et l'on croirait que
        les cases n'ont pas toutes la même taille — ce qui est précisément le contraire de ce que
        le dessin doit dire.
        """
        # LA PLACE DES NOMS ET DE LA LÉGENDE EST PRISE D'ABORD ; le cube occupe le reste.
        # C'est l'inverse qui échouait : le cube se taillait la part du lion et ce qui devait
        # l'entourer sortait du cadre. Les noms bordent maintenant le cube des deux côtés, puisque
        # les flèches sont ses arêtes.
        utile = QRectF(rect.x(), rect.y() + self.MARGE_HAUT,
                       max(60.0, rect.width()),
                       max(60.0, rect.height() - self.MARGE_HAUT - self.BAS_RESERVE))
        # ---- LA TAILLE SE DÉDUIT DE L'ENCOMBREMENT RÉEL, profondeur comprise.
        #
        # Le cube projeté n'occupe pas un carré de côté `cote` : la fuyante ajoute `dx` en largeur
        # et `dy` en hauteur. Les ignorer faisait sortir le dessin du cadre par le haut — l'arête
        # supérieure arrière se retrouvait au-dessus du widget, coupée net. On résout donc dans
        # l'autre sens : quelle taille tient, sachant ce que la profondeur ajoute.
        fx = self.FUITE * math.cos(math.radians(self.ANGLE_FUITE))
        fy = self.FUITE * math.sin(math.radians(self.ANGLE_FUITE))
        cote = min(utile.width() / (1.0 + fx), utile.height() / (1.0 + fy)) * 0.96
        dx, dy = cote * fx, cote * fy
        # Centrage sur l'encombrement, qui vaut (cote + dx) en largeur et (cote + dy) en hauteur.
        ox = utile.x() + (utile.width() - cote - dx) * 0.5
        # L'origine est le coin BAS AVANT DROIT : l'ordonnée écran y décroît quand y et z
        # croissent, si bien que le dessin occupe [oy − cote − dy, oy]. Centrer cet intervalle
        # donne directement la ligne ci-dessous ; un `− dy` de plus l'aurait fait remonter d'autant,
        # et c'est ainsi que l'arête supérieure arrière sortait du cadre.
        oy = utile.y() + (utile.height() + cote + dy) * 0.5
        # LE CUBE EST RETOURNÉ : x croît vers la GAUCHE, pour que le coin (0, 0, 0) tombe en bas à
        # droite de l'écran. Sans ce retournement, ce coin-là serait (1, 0, 0) et la flèche MW
        # qui en part pointerait vers les masses DÉCROISSANTES : un repère qui ment.
        return QPointF(ox + (1.0 - x) * cote + z * dx, oy - y * cote - z * dy)

    # ------------------------------------------------------------------------------ dessin
    def paintEvent(self, _e):                       # noqa: N802 (API Qt)
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            rect = QRectF(self.rect()).adjusted(8, 6, -8, -6)
            sombre = self.palette().window().color().lightness() < 128
            trait = QColor(150, 156, 168) if sombre else QColor(120, 126, 138)
            faible = QColor(100, 106, 118, 110) if sombre else QColor(165, 170, 180, 140)
            plein = QColor(90, 169, 230) if sombre else QColor(31, 119, 180)
            creux = QColor(255, 122, 122) if sombre else QColor(214, 39, 40)
            texte = QColor(200, 204, 212) if sombre else QColor(70, 75, 85)

            self._grille(p, rect, trait, faible)
            self._points_dessines(p, rect, plein, creux)
            self._axes(p, rect, trait, texte)
            self._legende(p, rect, plein, creux, texte)
        finally:
            p.end()

    def _grille(self, p, rect, trait, faible):
        """Le cube, ses découpes, et son INTÉRIEUR en pointillé.

        Un cube dessiné de ses seules faces visibles ne montre qu'une grille plate : on voit seize
        carrés et l'on croit à un découpage en deux dimensions. Ce qu'il faut faire comprendre,
        c'est que les cases sont des VOLUMES et qu'il y en a derrière — une molécule peut tomber
        au milieu du cube, loin de toute face. Les plans intérieurs et les arêtes cachées sont donc
        tracés, en pointillé fin pour qu'ils se lisent sans écraser les points.
        """
        # TROIS POIDS DE TRAIT, ET C'EST CE QUI REND LE VOLUME LISIBLE.
        #
        # Tout tracé du même gris donnait une bouillie où le quadrillage de la face avant — celui
        # qu'on lit en premier, et qui porte les seize cases — se perdait parmi les lignes du fond.
        # Ce qui est devant est net, ce qui est sur une face vue l'est un peu moins, ce qui est à
        # l'intérieur est pointillé et clair.
        n = self.PAR_ARETE * 2
        clair = QColor(faible)
        clair.setAlpha(max(130, faible.alpha() - 10))
        pointille = QPen(clair, 1.0, Qt.DotLine)
        # Un pointillé plus espacé se distingue d'un trait plein même en petit : c'est ce qui
        # permet de lire « derrière » sans compter les points.
        pointille.setDashPattern([1.0, 3.0])
        cotes = QPen(faible, 1.0)
        continu = QPen(trait, 1.1)

        def ligne(a, b, pen):
            p.setPen(pen)
            p.drawLine(self._projeter(*a, rect=rect), self._projeter(*b, rect=rect))

        # ---- PLANS INTÉRIEURS, parallèles à la face avant : ce sont les tranches du cube.
        for k in range(1, n):
            z = k / float(n)
            for i in range(n + 1):
                f = i / float(n)
                ligne((f, 0, z), (f, 1, z), pointille)
                ligne((0, f, z), (1, f, z), pointille)

        # ---- FACE ARRIÈRE, vue à travers le cube : pointillée elle aussi.
        for i in range(n + 1):
            f = i / float(n)
            ligne((f, 0, 1), (f, 1, 1), pointille)
            ligne((0, f, 1), (1, f, 1), pointille)

        # ---- FUYANTES : continues sur les faces vues, pointillées là où elles passent derrière.
        for i in range(n + 1):
            f = i / float(n)
            # LE CUBE EST RETOURNÉ : c'est la face x = 0 qui est à DROITE, donc vue, et la face
            # x = 1 qui passe derrière. Les laisser comme avant dessinait en trait plein une face
            # qu'on ne voit pas, et en pointillé celle qu'on a sous les yeux.
            ligne((f, 1, 0), (f, 1, 1), cotes)          # face du dessus, vue
            ligne((0, f, 0), (0, f, 1), cotes)          # face de droite à l'écran, vue
            ligne((f, 0, 0), (f, 0, 1), pointille)      # dessous, caché
            ligne((1, f, 0), (1, f, 1), pointille)      # gauche à l'écran, cachée

        # ---- FACE AVANT, le quadrillage que l'on lit en premier.
        p.setPen(continu)
        for i in range(n + 1):
            f = i / float(n)
            ligne((f, 0, 0), (f, 1, 0), continu)
            ligne((0, f, 0), (1, f, 0), continu)

        # ---- LES DOUZE ARÊTES, pour que le volume se détache du quadrillage.
        #
        # Les trois qui se rejoignent au coin du fond — celui qu'on ne voit pas — sont pointillées :
        # c'est la convention du dessin technique, et elle dit d'un coup d'œil ce qui est devant.
        plein = QPen(trait, 1.7)
        cache = QPen(trait, 1.2, Qt.DashLine)
        sommets = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                   (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
        aretes = [(0, 1), (1, 2), (2, 3), (3, 0),        # face avant
                  (4, 5), (5, 6), (6, 7), (7, 4),        # face arrière
                  (0, 4), (1, 5), (2, 6), (3, 7)]        # fuyantes
        # Le sommet caché est celui qui est diagonalement opposé au plus proche. Le plus proche est
        # (0, 1, 0), où se rejoignent les trois faces vues (avant, dessus, droite à l'écran) ; son
        # opposé est donc (1, 0, 1), au fond, en bas, à gauche de l'écran.
        invisible = 5                                    # le sommet (1, 0, 1)
        for a, b in aretes:
            ligne(sommets[a], sommets[b], cache if invisible in (a, b) else plein)

    def _points_dessines(self, p, rect, plein, creux):
        """Les molécules : pleines si gardées, creuses si écartées parce que la case était pleine."""
        garde = self._gardes()
        for i, (x, y, z) in enumerate(self._points):
            c = self._projeter(x, y, z, rect)
            if i in garde:
                p.setPen(Qt.NoPen)
                p.setBrush(plein)
                p.drawEllipse(c, 4.0, 4.0)
            else:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(creux, 1.4))
                p.drawEllipse(c, 3.4, 3.4)

    def _axes(self, p, rect, trait, texte):
        """Les trois arêtes qui se rejoignent au coin le plus proche, fléchées et nommées.

        POURQUOI SUR LE CUBE ET NON À CÔTÉ. Un repère posé dans un coin libre donne bien les trois
        directions, mais laisse au lecteur le soin de les reporter sur le dessin : il doit vérifier
        lui-même que la flèche « MW » est parallèle à l'arête qu'il regarde. Porté par les arêtes
        elles-mêmes, il ne peut plus désigner autre chose que ce qui est dessiné — et l'on voit du
        même coup que le découpage se fait le long de ces trois directions, pas d'autres.

        Les trois partent de (0, 0, 0), en bas à droite de l'écran : le zéro des trois grandeurs.
        Chacune pointe donc vers les valeurs CROISSANTES.
        """
        from PySide6.QtGui import QPolygonF

        origine = self.origine_repere(rect)
        milieu = self._projeter(0.5, 0.5, 0.5, rect)
        # UNE CASE DE LONG, PAS UNE ARÊTE ENTIÈRE.
        #
        # Repassée sur toute sa longueur, l'arête devenait le trait le plus lourd du dessin : on
        # voyait trois barres avant de voir le cube, et les points se lisaient par-dessus un
        # cadre criard. Une flèche d'UNE CASE suffit à donner la direction et le sens — et elle
        # dit en plus ce qu'est une case, puisqu'elle en mesure exactement une.
        part = 1.0 / float(self.PAR_ARETE * 2)
        surligne = QColor(trait)
        surligne.setAlpha(80)

        f = QFont(self.font())
        f.setPointSizeF(max(7.5, f.pointSizeF() - 0.5))
        f.setBold(True)
        p.setFont(f)
        for nom, coin in zip(AXES, self.ARETES_REPERE):
            bout = self._projeter(*[c * part for c in coin], rect=rect)
            # ---- LE SURLIGNAGE, posé SOUS le trait : c'est lui qui désigne l'arête sans
            # l'alourdir, comme on passe un marqueur sur une ligne d'un texte.
            stylo = QPen(surligne, 7.0)
            stylo.setCapStyle(Qt.RoundCap)
            p.setPen(stylo)
            p.setBrush(Qt.NoBrush)
            p.drawLine(origine, bout)
            # ---- LA FLÈCHE elle-même, fine : l'arête reste l'arête.
            p.setPen(QPen(trait, 1.8))
            p.drawLine(origine, bout)
            # ---- POINTE DE FLÈCHE, pleine : c'est elle qui donne le sens.
            ang = math.atan2(bout.y() - origine.y(), bout.x() - origine.x())
            t1 = QPointF(bout.x() - 7.0 * math.cos(ang - 0.40),
                         bout.y() - 7.0 * math.sin(ang - 0.40))
            t2 = QPointF(bout.x() - 7.0 * math.cos(ang + 0.40),
                         bout.y() - 7.0 * math.sin(ang + 0.40))
            p.setPen(Qt.NoPen)
            p.setBrush(trait)
            p.drawPolygon(QPolygonF([bout, t1, t2]))
            # ---- NOM AU-DELÀ DE LA POINTE, ET ÉCARTÉ DU CUBE.
            #
            # Posé dans le seul prolongement de l'arête, le nom de logP se retrouvait au-dessus du
            # cube, par-dessus le quadrillage de la face du dessus : lisible, mais mêlé au dessin.
            # On l'écarte donc aussi du centre, ce qui le sort du volume quel que soit l'axe.
            lon = math.hypot(bout.x() - origine.x(), bout.y() - origine.y()) or 1.0
            ux, uy = (bout.x() - origine.x()) / lon, (bout.y() - origine.y()) / lon
            ex, ey = bout.x() - milieu.x(), bout.y() - milieu.y()
            en = math.hypot(ex, ey) or 1.0
            # LE NOM SE POSE À CÔTÉ DE SA FLÈCHE, pas dans son prolongement.
            #
            # Écartés du centre du cube, les trois noms partaient dans trois directions qui n'ont
            # rien à voir avec leurs flèches : « logP » retombait sur la face de droite, loin de
            # l'arête qu'il nomme. On le décale donc perpendiculairement à SA flèche, du côté qui
            # sort du volume — ce qui le colle à son arête et l'en sort en même temps.
            px, py = -uy, ux
            if px * ex + py * ey < 0.0:
                px, py = -px, -py
            c = QPointF(bout.x() + ux * 11.0 + px * 13.0,
                        bout.y() + uy * 9.0 + py * 12.0)
            p.setPen(QPen(texte, 1.0))
            p.setBrush(Qt.NoBrush)
            # Le rectangle du nom est juste assez large pour « TPSA » : plus large, il déborde du
            # cadre alors même que le texte, centré, y tiendrait.
            p.drawText(QRectF(c.x() - 22, c.y() - 9, 44, 18), Qt.AlignCenter, nom)
        # Le coin commun, marqué : on voit que les trois arêtes partent bien du même point.
        p.setPen(Qt.NoPen)
        p.setBrush(trait)
        p.drawEllipse(origine, 2.6, 2.6)

    def _legende(self, p, rect, plein, creux, texte):
        f = QFont(self.font())
        f.setPointSizeF(max(7.0, f.pointSizeF() - 1.0))
        p.setFont(f)
        y = rect.bottom() - 4
        x = rect.x() + 2
        from lilian.traduction import tr_texte as _t
        for couleur, remplir, mot in ((plein, True, _t("gardée")),
                                      (creux, False, _t("écartée : la case était pleine"))):
            c = QPointF(x + 5, y - 4)
            if remplir:
                p.setPen(Qt.NoPen)
                p.setBrush(couleur)
                p.drawEllipse(c, 4.0, 4.0)
            else:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(couleur, 1.4))
                p.drawEllipse(c, 3.4, 3.4)
            p.setPen(QPen(texte, 1.0))
            largeur = p.fontMetrics().horizontalAdvance(mot) + 8
            p.drawText(QRectF(x + 13, y - 13, largeur + 10, 18), Qt.AlignVCenter | Qt.AlignLeft, mot)
            x += 13 + largeur + 16


#: Les schémas disponibles, par le nom que porte la brique.
SCHEMAS = {"cube_diversite": CubeDiversite}


def schema_pour(nom: str, parent=None):
    """Rend le schéma demandé, ou None si la brique n'en a pas — l'appelant n'a rien à vérifier."""
    cls = SCHEMAS.get(str(nom or ""))
    return cls(parent) if cls is not None else None
