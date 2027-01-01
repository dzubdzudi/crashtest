"""Vue des interactions protéine–ligand : diagramme 2D (ligand au centre, résidus autour) + tableau + légende.

La présentation s'inspire du diagramme 2D de Discovery Studio Visualizer (cercles de résidus, traits pointillés
colorés par type d'interaction), mais tout est dessiné par Lilian : aucun logiciel privateur n'est utilisé ni
redistribué, et Lilian reste libre.
"""
import math
import re
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (QToolTip, QApplication, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from lilian.ui import panes
from lilian.ui.enrouler import Enrouler
from lilian.dock.interactions import COLORS, LABELS, Interaction
from lilian.dock.interactions import group_of as I_group

def _tr(s: str) -> str:
    """Traduit un texte PEINT. Le parcours des widgets ne voit pas `drawText` :
    ce texte n'est le texte d'aucun widget, il est tracé à chaque repeinture."""
    # `tr_texte` et non `tr_riche` : la correspondance est EXACTE, donc un texte inconnu traverse
    # intact. `tr_riche` traduit aussi les morceaux connus, ce qui est juste pour une ligne de
    # journal et dangereux ailleurs — le morceau « contient » a transformé « ne contient pas de
    # fichier de résultat » en « ne artifact holds pas de fichier de résultat ».
    from lilian.traduction import tr_texte
    return tr_texte(s) or s




# Rayon des pastilles de résidu. « TRP » en gras sur la première ligne et « A:293 » sur la seconde tiennent
# tout juste dans 29 px : en dessous le texte déborde du cercle, au-dessus le diagramme se vide.
CHIP_R = 29.0

# Un pointillé par type, en plus de la couleur : une figure imprimée en noir et blanc, ou lue par quelqu'un
# qui distingue mal le rouge du vert, reste déchiffrable. Les traits longs vont aux interactions
# directionnelles (hydrogène, halogène, métal), les pointillés fins aux contacts diffus, et le trait très
# serré au contact défavorable, qu'on doit repérer immédiatement.
DASHES = {
    "hydrogene": Qt.DashLine,
    "halogene": Qt.DashLine,
    "metal": Qt.DashDotLine,
    "hydrophobe": Qt.DotLine,
    "pi-alkyle": Qt.DotLine,
    "pi-pi": Qt.DashDotLine,
    "pi-pi-T": Qt.DashDotDotLine,
    "pi-cation": Qt.DashDotLine,
    "pont-salin": Qt.DashDotDotLine,
    "defavorable": Qt.DotLine,
}


def _el_pen(sym: str) -> QColor:
    """Teinte d'un hétéroatome, assombrie juste ce qu'il faut pour rester lisible sur fond blanc."""
    from lilian.chem import elements as E
    r, g, b = E.color(sym)
    # Le jaune du soufre et le blanc de l'hydrogène disparaissent sur fond blanc. Le critère est la
    # LUMINANCE perçue et non la somme des canaux : le jaune (222, 222, 42) ne totalise que 486 mais se voit
    # presque aussi peu que du blanc, parce que l'œil est surtout sensible au vert.
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    if lum > 150:
        k = 150.0 / lum
        r, g, b = int(r * k), int(g * k), int(b * k)
    return QColor(r, g, b).darker(115)


def _tint(c: QColor, amount: float) -> QColor:
    """Couleur éclaircie vers le blanc : `amount` = 0 garde la teinte, 1 donne du blanc."""
    a = max(0.0, min(1.0, amount))
    return QColor(round(c.red() + (255 - c.red()) * a),
                  round(c.green() + (255 - c.green()) * a),
                  round(c.blue() + (255 - c.blue()) * a))


def _split_res(key: str) -> str:
    """« MET318A » -> « MET:A318 », pour écrire le nom sur une ligne et le numéro sur l'autre."""
    m = re.match(r"^([A-Za-z]{1,3})(\d+)([A-Za-z]?)$", key or "")
    if not m:
        return (key or "") + ":"
    return "%s:%s%s" % (m.group(1).upper(), m.group(3).upper(), m.group(2))


class DiagramWidget(QWidget):
    # Les H portés par un carbone restent cachés : c'est la convention du dessin chimique, et ils
    # chargeaient inutilement un diagramme déjà dense. Les H polaires, eux, sont ceux que le fichier de
    # docking contient et ceux qui participent aux liaisons hydrogène : ils restent visibles.
    show_ch = False
    """Ligand dessiné en 2D au centre, résidus en cercles autour, traits pointillés colorés."""
    W0, H0 = 900, 700

    def __init__(self, res: Optional[Dict] = None):
        super().__init__()
        self.res = res
        self.hidden_kinds = set()
        #: Décalage imposé à la main pour chaque résidu, en pixels, par rapport à la place que le
        #: placement automatique lui donne. Il est gardé par NOM et non par indice : masquer un
        #: type d'interaction change la liste des résidus dessinés, et un décalage rangé par
        #: indice se retrouverait alors sur le voisin.
        self._decalages: Dict[str, QPointF] = {}
        self._tire = None
        self.setMinimumHeight(420)
        self.setMouseTracking(True)

    def set_result(self, res: Dict):
        self.res = res
        self.update()

    # -------------------------------------------------- géométrie du ligand en 2D
    def _ligand_2d(self) -> Tuple[Dict[int, Tuple[float, float]], List[Tuple[int, int, int]], Dict[int, str]]:
        """{indice d'atome : (x, y) normalisé}, liaisons, symboles — par une dépiction 2D RDKit."""
        mol = self.res.get("ligand_mol") if self.res else None
        if mol is None:
            return {}, [], {}
        from rdkit import Chem
        from rdkit.Chem import rdDepictor
        # Les hydrogènes du ligand sont CONSERVÉS. Les retirer renumérotait les atomes, si bien que le nom
        # d'atome porté par une interaction (« O12 ») ne désignait plus le bon sommet du dessin ; et surtout,
        # une liaison hydrogène sans son H dessiné ne se lit pas.
        m = Chem.Mol(mol)
        if getattr(self, "show_ch", True):
            # AddHs AJOUTE à la fin : les indices existants sont conservés, donc les noms d'atomes portés
            # par les interactions (« O12 ») continuent de désigner le bon sommet.
            try:
                m = Chem.AddHs(m, addCoords=True)
            except Exception:
                pass
        rdDepictor.SetPreferCoordGen(True)
        rdDepictor.Compute2DCoords(m)
        conf = m.GetConformer()
        pts = {i: (conf.GetAtomPosition(i).x, conf.GetAtomPosition(i).y) for i in range(m.GetNumAtoms())}
        if not pts:
            return {}, [], {}
        # ---- hydrogènes portés par un carbone : MASQUÉS, pas supprimés.
        #
        # Ils n'apportent rien au schéma (un carbone complète toujours sa valence) et encombrent le dessin,
        # alors qu'un H porté par un azote ou un oxygène est le donneur d'une liaison hydrogène : sans lui
        # le trait part de nulle part. Les atomes sont MASQUÉS et non retirés de la molécule, parce que
        # supprimer un atome renumérote tous les suivants : le nom porté par une interaction (« O12 ») ne
        # désignerait plus le bon sommet. Un H impliqué dans une interaction reste visible quoi qu'il porte.
        used = set()
        for x in (self.res.get("interactions") or []):
            k = self._atom_index(x.lig_atom)
            if k is not None:
                used.add(k)
        hide = set()
        for a in m.GetAtoms():
            i = a.GetIdx()
            if a.GetSymbol() != "H" or i in used:
                continue
            nb = [z.GetSymbol() for z in a.GetNeighbors()]
            if nb and all(s == "C" for s in nb):
                hide.add(i)
        if hide and len(hide) < len(pts):
            pts = {i: q for i, q in pts.items() if i not in hide}
        # Le cadrage se calcule sur ce qui RESTE : sinon les hydrogènes masqués continuaient d'élargir la
        # boîte et la molécule se retrouvait dessinée en tout petit au milieu d'un grand vide.
        xs = [p[0] for p in pts.values()]
        ys = [p[1] for p in pts.values()]
        w = max(1e-6, max(xs) - min(xs))
        h = max(1e-6, max(ys) - min(ys))
        s = 1.0 / max(w, h)
        cx = (max(xs) + min(xs)) / 2
        cy = (max(ys) + min(ys)) / 2
        pts = {i: ((x - cx) * s, -(y - cy) * s) for i, (x, y) in pts.items()}
        # KÉKULISATION INDISPENSABLE. Pour une liaison aromatique, GetBondTypeAsDouble() vaut 1,5, et
        # int(1,5) donne 1 : tous les cycles aromatiques étaient dessinés en liaisons simples, benzène
        # compris. Kékuliser les transforme en liaisons simples et doubles alternées, qui est ce qu'on
        # attend d'un dessin.
        try:
            Chem.Kekulize(m, clearAromaticFlags=True)
        except Exception:
            pass
        bonds = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx(), int(round(b.GetBondTypeAsDouble())))
                 for b in m.GetBonds()
                 if b.GetBeginAtomIdx() in pts and b.GetEndAtomIdx() in pts]   # pas de liaison en l'air
        syms = {i: m.GetAtomWithIdx(i).GetSymbol() for i in range(m.GetNumAtoms())}
        return pts, bonds, syms

    def _atom_index(self, name: str) -> Optional[int]:
        """« C12 » -> 11 (les noms de ligand sont construits comme symbole + indice + 1)."""
        digits = "".join(ch for ch in name if ch.isdigit())
        return int(digits) - 1 if digits else None

    # -------------------------------------------------- déplacement des pastilles
    def _pastille_sous(self, q):
        """Le nom du résidu dont la pastille contient `q`, ou None."""
        for nom, c in (getattr(self, "_last_pos", None) or {}).items():
            if (q.x() - c.x()) ** 2 + (q.y() - c.y()) ** 2 <= CHIP_R * CHIP_R:
                return nom
        return None

    def mousePressEvent(self, e):
        """Prend la pastille sous le curseur. Les traits la suivent d'eux-mêmes.

        C'est tout l'intérêt : ils sont tracés de la pastille vers l'atome du ligand avec lequel
        le résidu interagit, à chaque repeinture. Déplacer la pastille déplace donc l'origine du
        trait sans rien casser — on écarte un résidu d'une zone encombrée et l'on VOIT toujours
        ce à quoi il se lie.
        """
        nom = self._pastille_sous(e.position() if hasattr(e, "position") else e.pos())
        if nom is not None:
            q = e.position() if hasattr(e, "position") else e.pos()
            d = self._decalages.get(nom, QPointF(0.0, 0.0))
            self._tire = (nom, q.x() - d.x(), q.y() - d.y())
            self.setCursor(Qt.ClosedHandCursor)
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        q = e.position() if hasattr(e, "position") else e.pos()
        if self._tire is not None:
            nom, ax, ay = self._tire
            self._decalages[nom] = QPointF(q.x() - ax, q.y() - ay)
            self.update()
            e.accept()
            return
        self.setCursor(Qt.OpenHandCursor if self._pastille_sous(q) else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._tire is not None:
            self._tire = None
            self.setCursor(Qt.ArrowCursor)
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        """Double-clic : le résidu sous le curseur retrouve sa place, ou tous si l'on clique à côté."""
        q = e.position() if hasattr(e, "position") else e.pos()
        nom = self._pastille_sous(q)
        if nom is not None:
            self._decalages.pop(nom, None)
        else:
            self._decalages.clear()
        self.update()
        e.accept()

    def remettre_en_place(self):
        """Annule tous les déplacements manuels."""
        self._decalages.clear()
        self.update()

    # -------------------------------------------------- dessin
    def event(self, e):
        """Infobulle sur une pastille : c'est là que vit le détail retiré du dessin."""
        from PySide6.QtCore import QEvent
        if e.type() == QEvent.ToolTip and getattr(self, "_last_pos", None):
            q = e.pos()
            for name, c in self._last_pos.items():
                if (q.x() - c.x()) ** 2 + (q.y() - c.y()) ** 2 <= CHIP_R * CHIP_R:
                    lines = []
                    for it in self.res.get("interactions", []):
                        if it.residue != name or it.kind in self.hidden_kinds:
                            continue
                        grp = I_group(it.residue, it.rec_atom)
                        lines.append(_tr("• %s — %s%s, %.2f Å")
                                     % (_tr(LABELS.get(it.kind, it.kind)), it.rec_atom,
                                        (" (%s)" % grp) if grp else "", it.distance))
                    d = (self.res.get("residue_dist") or {}).get(name)
                    head = "<b>%s</b>" % name + ("" if d is None else _tr(" — à %.2f Å du ligand") % d)
                    body = "<br>".join(lines) if lines else _tr("aucune interaction retenue (résidu de bordure)")
                    QToolTip.showText(e.globalPos(), head + "<br>" + body, self)
                    return True
            QToolTip.hideText()
        return super().event(e)

    # Largeur d'une colonne de légende : « van der Waals (bordure de poche) » est le plus long libellé et
    # tient dans 215 px à 10 px de corps. En dessous il était coupé en plein mot.
    LEG_COL = 215.0

    def _legend_rect(self, kinds, w, h) -> Optional[QRectF]:
        """Emplacement du cadre de légende. Calculé AVANT de placer les résidus, parce que le cadre est une
        zone INTERDITE : sans cela il se posait par-dessus une pastille et masquait un acide aminé."""
        if not kinds:
            return None
        rows = (len(kinds) + 1) // 2
        cols = 2 if len(kinds) > 1 else 1
        bw = 14 + cols * self.LEG_COL
        bh = 20 + rows * 19
        return QRectF(10.0, float(h - bh - 10), bw, bh)

    def _place(self, names, w, h, cx, cy, scale, lig_pts, keep_out=None):
        """Place chaque résidu d'après sa position réelle dans la poche.

        Projection sur le plan principal du ligand, mise à l'échelle sur la même règle que le dessin du
        ligand (1 Å = `scale`/rayon), puis quelques passes de répulsion pour que deux étiquettes ne se
        recouvrent pas. Le repère est fixé par le ligand, donc il ne dépend ni du nombre de résidus affichés
        ni de l'ordre dans lequel ils arrivent.
        """
        import numpy as np
        xyz = self.res.get("residue_xyz") or {}
        lig = self.res.get("ligand") or []
        P = np.array([a.xyz for a in lig], dtype=float) if lig else np.zeros((0, 3))
        if len(P) < 3 or not xyz or any(r not in xyz for r in names):
            return self._place_ring(names, w, h, cx, cy, keep_out)   # repli : ancien cercle
        mid = P.mean(axis=0)
        # axes propres du ligand : les deux directions dans lesquelles il s'étend le plus
        _u, _s, vt = np.linalg.svd(P - mid, full_matrices=False)
        ex, ey = vt[0], vt[1]
        Q = np.array([xyz[r] for r in names], dtype=float) - mid
        u = Q @ ex
        v = Q @ ey
        # 1 Å à l'écran : même règle que le ligand, pour que les distances se comparent à l'œil
        rad = float(np.abs((P - mid) @ ex).max()) or 1.0
        k = scale / max(1.0, rad)
        X = cx + u * k
        Y = cy - v * k
        # ---- un résidu qui INTERAGIT est placé en face de son atome partenaire.
        #
        # Sans cela, les traits traversaient tout le dessin : les résidus étaient placés d'après la géométrie
        # 3D de la poche, alors que le ligand est dessiné par une mise en page 2D qui n'a rien à voir avec
        # elle. Un acide aminé en haut à gauche pouvait donc être relié à un atome situé en bas à droite.
        # En orientant chaque résidu vers son partenaire — direction du centre du ligand vers cet atome dans
        # LE DESSIN —, les traits deviennent courts et ne se croisent plus, comme sur les schémas publiés.
        if lig_pts:
            px = np.array([q[0] for q in lig_pts.values()], dtype=float)
            py = np.array([q[1] for q in lig_pts.values()], dtype=float)
            ox, oy = float(px.mean()), float(py.mean())
            partners: Dict[str, List[int]] = {}
            for it in self.res.get("interactions", []):
                idx = self._atom_index(it.lig_atom)
                if idx is not None and idx in lig_pts:
                    partners.setdefault(it.residue, []).append(idx)
            for i, r in enumerate(names):
                ids = partners.get(r)
                if not ids:
                    continue
                ax = float(np.mean([lig_pts[j][0] for j in ids])) - ox
                ay = float(np.mean([lig_pts[j][1] for j in ids])) - oy
                n = math.hypot(ax, ay)
                if n < 1e-6:                       # partenaire au centre : on garde l'orientation 3D
                    continue
                X[i] = cx + ax / n * scale * 2.1
                Y[i] = cy + ay / n * scale * 2.1
        # ---- les résidus qui tombent sur le ligand sont repoussés vers l'extérieur.
        #
        # La distance minimale tient compte du RAYON de la pastille : le ligand s'étend jusqu'à `scale`
        # depuis le centre, donc un cercle dont le centre est à 1,55 × scale mordait dessus dès que `scale`
        # descendait sous 50 px, c'est-à-dire dans toute fenêtre un peu étroite.
        rmin = scale * 1.1 + CHIP_R + 8
        for i in range(len(names)):
            dx, dy = X[i] - cx, Y[i] - cy
            d = math.hypot(dx, dy)
            if d < 1e-6:
                dx, dy, d = 1.0, 0.0, 1.0
            if d < rmin:
                X[i], Y[i] = cx + dx / d * rmin, cy + dy / d * rmin
        # ---- personne ne part dans un coin.
        #
        # Les résidus sans interaction gardaient leur position projetée à l'échelle de la poche : dans une
        # poche large, un résidu de bordure atterrissait à 400 px du ligand, collé au bord de la fenêtre,
        # avec un grand vide au milieu. On plafonne leur éloignement en gardant leur DIRECTION, qui est la
        # seule chose qu'ils apportent.
        rmax = scale * 2.4 + CHIP_R
        for i in range(len(names)):
            dx, dy = X[i] - cx, Y[i] - cy
            d = math.hypot(dx, dy)
            if d > rmax:
                X[i], Y[i] = cx + dx / d * rmax, cy + dy / d * rmax
        X0, Y0 = X.copy(), Y.copy()
        # Si des étiquettes se recouvrent, on ÉCARTE la poche au lieu de la resserrer — resserrer les
        # rapproche, ce qui est exactement le contraire de ce qu'il faut. L'homothétie garde les positions
        # relatives, donc la géométrie reste lisible ; on s'arrête dès que plus rien ne se recouvre, ou quand
        # la poche remplit la fenêtre.
        for grow in (1.0, 1.15, 1.35, 1.6, 1.9, 2.3, 2.8):
            X = cx + (X0 - cx) * grow
            Y = cy + (Y0 - cy) * grow
            X, Y, clean = self._spread(X, Y, w, h, keep_out)
            if clean:
                break
        return {r: QPointF(float(X[i]), float(Y[i])) for i, r in enumerate(names)}

    def _spread(self, X, Y, w, h, keep_out=None):
        """Écarte les pastilles qui se recouvrent. Renvoie (X, Y, propre).

        La zone d'évitement est celle du cercle RÉELLEMENT dessiné, plus 4 px de blanc. Elle était auparavant
        fixée à 64 × 40 px alors que les pastilles font 58 px de diamètre : deux résidus l'un au-dessus de
        l'autre à 45 px d'écart étaient déclarés « sans chevauchement » tout en se touchant visiblement.
        """
        keep = 2 * CHIP_R + 4
        import numpy as np
        for _ in range(200):
            # Le recadrage dans les bornes passe EN PREMIER. Placé après le contrôle, il pouvait lui-même
            # coller deux étiquettes l'une contre l'autre en les ramenant sur le même bord — et la passe se
            # terminait en annonçant « plus aucun chevauchement » juste après en avoir créé un.
            X = np.clip(X, CHIP_R + 5, w - CHIP_R - 5)
            Y = np.clip(Y, CHIP_R + 3, h - CHIP_R - 3)
            moved = False
            if keep_out is not None:                 # cadre de légende : on en sort par le côté le plus proche
                for i in range(len(X)):
                    if not keep_out.adjusted(-CHIP_R, -CHIP_R, CHIP_R, CHIP_R).contains(QPointF(X[i], Y[i])):
                        continue
                    moved = True
                    up = Y[i] - (keep_out.top() - CHIP_R)
                    right = (keep_out.right() + CHIP_R) - X[i]
                    if up <= right:
                        Y[i] = keep_out.top() - CHIP_R - 1
                    else:
                        X[i] = keep_out.right() + CHIP_R + 1
                X = np.clip(X, CHIP_R + 5, w - CHIP_R - 5)
                Y = np.clip(Y, CHIP_R + 3, h - CHIP_R - 3)
            for i in range(len(X)):
                for j in range(i + 1, len(X)):
                    dx, dy = X[j] - X[i], Y[j] - Y[i]
                    ox, oy = keep - abs(dx), keep - abs(dy)
                    if ox > 0 and oy > 0:
                        moved = True
                        if ox < oy:
                            s = (ox / 2 + 0.5) * (1 if dx >= 0 else -1)
                            X[i] -= s
                            X[j] += s
                        else:
                            s = (oy / 2 + 0.5) * (1 if dy >= 0 else -1)
                            Y[i] -= s
                            Y[j] += s
            if not moved:
                return X, Y, True
        return X, Y, False

    def _place_ring(self, names, w, h, cx, cy, keep_out=None):
        """Repli lorsque les positions 3D manquent (ancien résultat rechargé, ligand à moins de 3 atomes)."""
        ring_r = min(w, h) * 0.40
        n = max(1, len(names))
        import numpy as np
        X = np.array([cx + ring_r * math.cos(-math.pi / 2 + 2 * math.pi * k / n) * (w / min(w, h)) * 0.86
                      for k in range(len(names))])
        Y = np.array([cy + ring_r * math.sin(-math.pi / 2 + 2 * math.pi * k / n) * (h / min(w, h)) * 0.86
                      for k in range(len(names))])
        X, Y, _ok = self._spread(X, Y, w, h, keep_out)
        return {r: QPointF(float(X[i]), float(Y[i])) for i, r in enumerate(names)}

    def draw(self, p: QPainter, w: int, h: int):
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(QRectF(0, 0, w, h), QColor("white"))
        if not self.res or not self.res.get("interactions"):
            p.setPen(QColor(110, 110, 110))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter,
                       _tr("Aucune interaction à afficher.\nLance un docking puis choisis une pose."))
            return
        pts, bonds, syms = self._ligand_2d()
        cx, cy = w / 2, h / 2
        scale = min(w, h) * 0.20
        inter: List[Interaction] = [i for i in self.res["interactions"] if i.kind not in self.hidden_kinds]

        # ---- disposition : les acides aminés sont placés LÀ OÙ ILS SONT, pas sur un cercle.
        #
        # Le cercle répartissait les résidus à intervalle régulier, dans leur ordre d'apparition : deux
        # résidus voisins dans la poche pouvaient se retrouver aux antipodes, et le dessin ne disait plus rien
        # de la géométrie. On projette maintenant la poche sur son plan principal — celui du ligand, obtenu
        # par analyse en composantes principales de ses atomes, comme le font les schémas d'interaction
        # publiés — puis on écarte les étiquettes qui se chevauchent sans leur faire quitter leur secteur.
        #
        # Les places sont calculées sur TOUS les résidus, masqués compris : décocher « liaison hydrogène » ne
        # doit enlever que des traits, jamais déplacer ou faire surgir un acide aminé.
        every: List[str] = []
        for it in self.res["interactions"]:
            if it.residue not in every:
                every.append(it.residue)
        # Les résidus seulement PROCHES sont plafonnés : sur un gros ligand, la poche en compte trente, et
        # le dessin redevient illisible alors qu'ils n'apportent qu'un contour. On garde les plus proches,
        # et d'autant moins qu'il y a déjà d'interactions à montrer.
        dist = self.res.get("residue_dist") or {}
        pool = [r for r in (self.res.get("nearby") or []) if r not in every]
        cap = max(4, 16 - len(every))
        nearby = sorted(pool, key=lambda r: dist.get(r, 99.0))[:cap]
        shown = {it.residue for it in inter}
        residues = [r for r in every if r in shown]
        pale = [r for r in every if r not in shown] + nearby
        allr = every + nearby
        leg_kinds = []
        for it in inter:
            if it.kind not in leg_kinds:
                leg_kinds.append(it.kind)
        if pale:
            leg_kinds.append("vdw")
        leg = self._legend_rect(leg_kinds, w, h)
        # La zone réservée au cadre est calculée sur TOUS les types du résultat, pas seulement sur ceux qui
        # restent affichés : sinon décocher « liaison hydrogène » raccourcissait la légende, libérait de la
        # place, et les acides aminés se déplaçaient. Masquer un type ne doit enlever que des traits.
        every_kind = []
        for it in self.res["interactions"]:
            if it.kind not in every_kind:
                every_kind.append(it.kind)
        if pale:
            every_kind.append("vdw")
        pos = self._place(allr, w, h, cx, cy, scale, pts, self._legend_rect(every_kind, w, h))
        # LE DÉCALAGE IMPOSÉ À LA MAIN S'AJOUTE AU PLACEMENT AUTOMATIQUE, il ne le remplace pas.
        #
        # Ainsi un résidu qu'on n'a pas touché continue de suivre le placement — qui dépend de la
        # taille de la fenêtre et de la légende —, tandis qu'un résidu déplacé garde l'écart qu'on
        # lui a donné même si la fenêtre change de taille. Mémoriser une position ABSOLUE ferait
        # l'inverse : au premier redimensionnement, les résidus déplacés resteraient cloués sur
        # place pendant que les autres s'écartent, et le dessin se déchirerait en deux.
        for nom, d in self._decalages.items():
            if nom in pos:
                pos[nom] = QPointF(pos[nom].x() + d.x(), pos[nom].y() + d.y())
        self._last_pos = dict(pos)        # relu par les tests : les places ne doivent pas bouger
        f = QFont(self.font().family())
        f.setPixelSize(11)
        p.setFont(f)
        # ---- pastilles des résidus, à la manière des schémas d'interaction publiés.
        #
        # Ce qui rendait le diagramme illisible n'était pas la disposition mais le TEXTE SUR LES TRAITS :
        # chaque interaction y portait sa distance, le nom de l'atome du récepteur et son groupe chimique.
        # Sur vingt interactions cela fait soixante étiquettes qui se croisent. Tout cela est désormais dans
        # l'infobulle de la pastille et dans le tableau des poses ; le dessin ne garde que ce qui se regarde :
        # un rond par acide aminé, coloré selon l'interaction, relié au ligand par un trait de cette couleur.
        groups: Dict[str, List[Interaction]] = {}
        for it in inter:
            groups.setdefault(it.residue, []).append(it)

        def chip(c: QPointF, label: str, base: QColor, dashed: bool, tip: str = ""):
            """Un acide aminé : rond TEINTÉ CLAIR cerclé de la couleur pleine, texte noir sur deux lignes.

            Le remplissage était auparavant la couleur pleine à peine transparente. Deux défauts : le texte
            gris foncé posé dessus devenait illisible dès que la teinte était sombre (magenta de l'empilement
            π, rouge du contact défavorable), et l'œil voyait d'abord un aplat de couleur au lieu du nom du
            résidu. Les schémas publiés font l'inverse — un lavis pâle, un cercle franc, un texte noir — et
            c'est ce qui rend la couleur lisible SANS qu'elle écrase l'information.
            """
            p.setBrush(_tint(base, 0.80))
            p.setPen(QPen(base, 2.0, Qt.DashLine if dashed else Qt.SolidLine))
            p.drawEllipse(c, CHIP_R, CHIP_R)
            p.setPen(QColor(20, 22, 28))
            name, _, num = label.partition(":")
            fb = QFont(self.font().family())
            fb.setPixelSize(12)
            fb.setBold(True)
            p.setFont(fb)
            p.drawText(QRectF(c.x() - CHIP_R, c.y() - 16, 2 * CHIP_R, 15), Qt.AlignCenter, name)
            fb.setBold(False)
            fb.setPixelSize(11)
            p.setFont(fb)
            p.setPen(QColor(60, 64, 72))
            p.drawText(QRectF(c.x() - CHIP_R, c.y() + 1, 2 * CHIP_R, 14), Qt.AlignCenter, num)

        # ---- traits d'interaction.
        #
        # Ils s'arrêtent AU BORD de la pastille, pas en son centre : avec un remplissage pâle, un trait qui
        # continue sous le cercle se voit par transparence et donne l'impression d'un dessin bâclé. Les
        # plusieurs interactions d'un même résidu sont éventaillées de quelques degrés, sinon deux liaisons
        # hydrogène vers deux atomes voisins se superposent en un seul trait et le diagramme ment sur leur
        # nombre.
        seen: Dict[Tuple[str, int], int] = {}
        for it in inter:
            idx = self._atom_index(it.lig_atom)
            if idx is not None and idx in pts:
                x, y = pts[idx]
                target = QPointF(cx + x * scale * 2.0, cy + y * scale * 2.0)
            else:
                target = QPointF(cx, cy)
            a = pos[it.residue]
            dx, dy = target.x() - a.x(), target.y() - a.y()
            ln = math.hypot(dx, dy)
            if ln < 1e-6:
                continue
            k = (it.residue, idx if idx is not None else -1)
            rank = seen.get(k, 0)
            seen[k] = rank + 1
            if rank:                                   # éventail : ±4 px perpendiculaires par doublon
                off = ((rank + 1) // 2) * (4.0 if rank % 2 else -4.0)
                a = QPointF(a.x() - dy / ln * off, a.y() + dx / ln * off)
                target = QPointF(target.x() - dy / ln * off, target.y() + dx / ln * off)
                dx, dy = target.x() - a.x(), target.y() - a.y()
                ln = max(1e-6, math.hypot(dx, dy))
            start = QPointF(a.x() + dx / ln * CHIP_R, a.y() + dy / ln * CHIP_R)
            stop = QPointF(target.x() - dx / ln * 9.0, target.y() - dy / ln * 9.0)
            col = QColor(*COLORS.get(it.kind, (130, 130, 130)))
            pen = QPen(col, 1.8, DASHES.get(it.kind, Qt.DashLine))
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawLine(start, stop)

        # ligand : liaisons puis hétéroatomes
        p.setPen(QPen(QColor(40, 40, 40), 2.0))
        for i, j, order in bonds:
            if i not in pts or j not in pts:
                continue
            a = QPointF(cx + pts[i][0] * scale * 2.0, cy + pts[i][1] * scale * 2.0)
            b = QPointF(cx + pts[j][0] * scale * 2.0, cy + pts[j][1] * scale * 2.0)
            if order >= 2:
                d = QPointF(b.y() - a.y(), a.x() - b.x())
                ln = max(1e-6, math.hypot(d.x(), d.y()))
                off = QPointF(d.x() / ln * 2.0, d.y() / ln * 2.0)
                p.drawLine(a + off, b + off)
                p.drawLine(a - off, b - off)
            else:
                p.drawLine(a, b)
        _f = QFont(self.font().family()); _f.setPixelSize(12); _f.setBold(True); p.setFont(_f)
        for i, (x, y) in pts.items():
            s = syms.get(i, "C")
            if s == "C":
                continue
            q = QPointF(cx + x * scale * 2.0, cy + y * scale * 2.0)
            p.setBrush(QColor("white"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(q, 8, 8)
            # Couleur conventionnelle de l'élément (O rouge, N bleu, S jaune…) et non « rouge pour O et N » :
            # un azote rouge se lit comme un oxygène, ce qui fausse la lecture du squelette.
            p.setPen(_el_pen(s))
            p.drawText(QRectF(q.x() - 9, q.y() - 8, 18, 16), Qt.AlignCenter, s)

        # ---- pastilles, au PREMIER PLAN : elles doivent couvrir les traits, pas l'inverse
        for r in pale:                      # contour de la poche : van der Waals, cercle en pointillé
            chip(pos[r], _split_res(r), QColor(*COLORS["vdw"]), True)
        for r in residues:
            kinds = [x.kind for x in groups.get(r, [])]
            main = max(set(kinds), key=kinds.count) if kinds else "hydrophobe"
            chip(pos[r], _split_res(r), QColor(*COLORS.get(main, (130, 130, 130))), False)

        # ---- légende, en bas à gauche : uniquement ce qui est RÉELLEMENT dessiné.
        #
        # Les pastilles sont échantillonnées comme des ronds et les traits comme des traits, dans le style
        # exact du dessin. Un carré de couleur pleine ne disait ni que le résidu est un cercle pâle cerclé,
        # ni à quoi ressemble le pointillé correspondant : il fallait faire l'aller-retour avec le dessin
        # pour comprendre. Là, la légende se lit comme un extrait du diagramme.
        if leg is not None:
            kinds = leg_kinds
            fl = QFont(self.font().family())
            fl.setPixelSize(10)
            rows = (len(kinds) + 1) // 2
            bx, by, bw = leg.x(), leg.y(), leg.width()
            p.setBrush(QColor(255, 255, 255, 240))
            p.setPen(QPen(QColor(200, 206, 216), 1.0))
            p.drawRoundedRect(leg, 4, 4)
            fb = QFont(fl)
            fb.setBold(True)
            p.setFont(fb)
            p.setPen(QColor(45, 48, 56))
            p.drawText(QRectF(bx + 8, by + 3, bw - 16, 14), Qt.AlignLeft | Qt.AlignVCenter, "Interactions")
            p.setFont(fl)
            for k, kind in enumerate(kinds):
                ex = bx + 8 + (k // rows) * self.LEG_COL
                ey = by + 20 + (k % rows) * 19
                base = QColor(*COLORS.get(kind, (130, 130, 130)))
                # le rond, comme la pastille : lavis pâle + cercle franc
                p.setBrush(_tint(base, 0.80))
                p.setPen(QPen(base, 1.6, Qt.DashLine if kind == "vdw" else Qt.SolidLine))
                p.drawEllipse(QPointF(ex + 7, ey + 7), 6.5, 6.5)
                # l'échantillon de trait, dans son propre pointillé (sauf van der Waals : pas de trait)
                if kind != "vdw":
                    pen = QPen(base, 1.8, DASHES.get(kind, Qt.DashLine))
                    pen.setCapStyle(Qt.FlatCap)
                    p.setPen(pen)
                    p.drawLine(QPointF(ex + 18, ey + 7), QPointF(ex + 38, ey + 7))
                p.setPen(QColor(55, 58, 66))
                p.drawText(QRectF(ex + 44, ey, self.LEG_COL - 50, 14), Qt.AlignLeft | Qt.AlignVCenter,
                           _tr(LABELS.get(kind, kind)))

    def paintEvent(self, _):
        p = QPainter(self)
        self.draw(p, self.width(), self.height())

    def save_png(self, path: str, dpi: int = 600) -> bool:
        k = max(1, int(round(6.5 * dpi / self.W0)))
        img = QImage(self.W0 * k, self.H0 * k, QImage.Format_ARGB32)
        img.fill(QColor("white"))
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        p = QPainter(img)
        p.scale(k, k)
        self.draw(p, self.W0, self.H0)
        p.end()
        return img.save(path, "PNG")


class InteractionsView(QWidget):
    """Onglet complet : diagramme, cases pour masquer un type, tableau détaillé, export."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.res: Optional[Dict] = None
        v = QVBoxLayout(self)
        self.head = QLabel(_tr("Choisis une pose dans le tableau du docking pour voir ses interactions."))
        self.head.setWordWrap(True)
        v.addWidget(self.head)
        self.diagram = DiagramWidget()
        v.addWidget(self.diagram, 1)
        # ENROULÉE, ET NON EN RANGÉE FIXE : une QHBoxLayout prend la SOMME des largeurs de ses
        # cases comme largeur minimale, ce qui interdisait de rétrécir la fenêtre (voir
        # `lilian.ui.enrouler`). Enroulée, la fenêtre descend jusqu'à la plus large des cases.
        row = Enrouler()
        self.boxes: Dict[str, QCheckBox] = {}
        for kind, label in LABELS.items():
            # LES LIBELLÉS VIENNENT D'UN DICTIONNAIRE D'UN AUTRE MODULE.
            #
            # Aucune règle ne peut les voir au point où ils sont dessinés : ce n'est pas un texte
            # littéral, c'est `LABELS.get(kind)`. « Contact hydrophobe » et « Empilement π–π »
            # restaient donc en français dans la légende du diagramme et sur ces cases, alors que
            # tout ce qui les entoure était traduit.
            c = QCheckBox(_tr(label))
            c.setChecked(True)
            c.setStyleSheet(f"color: rgb{COLORS[kind]}; font-weight: bold;")
            c.toggled.connect(lambda on, k=kind: self._toggle(k, on))
            self.boxes[kind] = c
            row.addWidget(c)
        # Les hydrogènes portés par un carbone ne figurent pas dans le fichier du docking : le format PDBQT
        # suit le modèle « atomes unis » et ne conserve que les H polaires. On les reconstruit donc pour le
        # dessin. Décochable, parce qu'ils chargent le diagramme.
        self.chk_ch = QCheckBox(_tr("H sur carbone"))
        self.chk_ch.setChecked(False)
        self.chk_ch.setToolTip(_tr("Reconstruit les hydrogènes portés par les carbones, absents du fichier de "
                               "docking (le format PDBQT ne garde que les H polaires). Décocher allège le "
                               "diagramme."))
        self.chk_ch.toggled.connect(self._toggle_ch)
        row.addWidget(self.chk_ch)
        v.addLayout(row)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([_tr(x) for x in ("Type", "Résidu", "Atome du récepteur",
                                      "Atome du ligand", "Distance (Å)", "Angle (°) / remarque")])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setMinimumHeight(0)
        v.addWidget(self.table, 1)
        # Le diagramme était à égalité de hauteur avec le tableau, donc tassé dans la moitié de la vue. Il
        # reçoit maintenant le triple, et la poignée entre les deux reste réglable à la souris.
        self.panes = panes.split_vertical(v, [self.diagram, self.table], stretch=(3, 1), minimums=(180, 0))
        row2 = Enrouler()
        b_place = QPushButton(_tr("Remettre les résidus en place"))
        b_place.setToolTip(_tr("Annule les déplacements faits à la main. On peut aussi "
                               "double-cliquer un résidu pour lui seul, ou le fond pour tous."))
        b_place.clicked.connect(lambda: self.diagram.remettre_en_place())
        row2.addWidget(b_place)
        b1 = QPushButton(_tr("Enregistrer le diagramme (PNG 600 dpi)"))
        b1.clicked.connect(self._save)
        b2 = QPushButton(_tr("Copier le tableau"))
        b2.clicked.connect(self._copy)
        row2.addWidget(b1)
        row2.addWidget(b2)
        v.addLayout(row2)
        self.foot = QLabel("")
        self.foot.setWordWrap(True)
        v.addWidget(self.foot)

    def _toggle_ch(self, on: bool):
        self.diagram.show_ch = bool(on)
        self.diagram.update()

    def _toggle(self, kind: str, on: bool):
        if on:
            self.diagram.hidden_kinds.discard(kind)
        else:
            self.diagram.hidden_kinds.add(kind)
        self.diagram.update()

    def set_result(self, res: Dict, title: str = ""):
        from lilian.dock import interactions as I
        self.res = res
        self.diagram.set_result(res)
        inter: List[Interaction] = res["interactions"]
        self.head.setText(f"<b>{title}</b><br>{I.summary(res)}")
        self.head.setTextFormat(Qt.RichText)
        self.table.setRowCount(len(inter))
        for r, it in enumerate(inter):
            vals = [it.label, it.residue, it.rec_atom, it.lig_atom, f"{it.distance:.2f}",
                    (f"{it.angle:.0f}" if it.angle is not None else "") + (f"  {it.note}" if it.note else "")]
            for c, tx in enumerate(vals):
                item = QTableWidgetItem(tx)
                if c == 0:
                    item.setForeground(QColor(*it.color))
                self.table.setItem(r, c, item)
        self.table.resizeColumnsToContents()
        cr = res["criteria"]
        self.foot.setText(
            _tr("Critères employés : liaison H ≤ %g Å et angle ≥ %g° ; hydrophobe ≤ %g Å ; "
                "π ≤ %g Å ; π–cation ≤ %g Å ; pont salin ≤ %g Å ; halogène ≤ %g Å ; "
                "métal ≤ %g Å. Les liaisons hydrogène dont l'angle n'a pas pu être vérifié (pas "
                "d'hydrogène explicite) sont signalées dans la dernière colonne.")
            % (cr.hbond_dist, cr.hbond_angle, cr.hydrophobic_dist, cr.pi_dist,
               cr.pi_cation_dist, cr.salt_dist, cr.halogen_dist, cr.metal_dist))

    def _save(self):
        f, _ = QFileDialog.getSaveFileName(self, _tr("Enregistrer le diagramme"), "interactions.png", "Image PNG (*.png)")
        if f:
            ok = self.diagram.save_png(f, 600)
            self.foot.setText(_tr("Diagramme enregistré (600 dpi).") if ok else _tr("Échec de l'enregistrement."))

    def _copy(self):
        if not self.res:
            return
        lines = ["Type\tRésidu\tAtome récepteur\tAtome ligand\tDistance (Å)\tAngle (°)\tRemarque"]
        for it in self.res["interactions"]:
            lines.append(f"{it.label}\t{it.residue}\t{it.rec_atom}\t{it.lig_atom}\t{it.distance:.2f}\t"
                         f"{'' if it.angle is None else f'{it.angle:.0f}'}\t{it.note}")
        QApplication.clipboard().setText("\n".join(lines))
        self.foot.setText("Tableau copié (collable dans un tableur).")
