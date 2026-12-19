"""Superposition d'une pose calculée et du ligand co-cristallisé.

Le redocking n'a d'intérêt que si l'on peut REGARDER le résultat : un écart quadratique de 1,8 Å peut
correspondre à une pose quasi identique mal appariée, ou à un cycle retourné. La vue ci-dessous dessine les
deux ligands dans le même repère, en bâtons, avec un code couleur donné à côté de l'image et non dessus —
pour que l'image enregistrée reste propre.
"""
from typing import List, Optional, Tuple

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

POSE = (236, 112, 99)          # pose calculée : rouge brique
REF = (93, 173, 226)           # ligand cristallographique : bleu


def _heavy(m):
    """Coordonnées et liaisons des atomes LOURDS seulement, renumérotés.

    `removeHs=True` ne retire rien quand le fichier n'a pas été assaini — et ces fichiers viennent d'un
    moteur de docking, donc sans perception chimique. On filtre donc nous-mêmes, sur le numéro atomique.
    """
    keep = [a.GetIdx() for a in m.GetAtoms() if a.GetAtomicNum() > 1]
    pos = {o: i for i, o in enumerate(keep)}
    xyz = m.GetConformer().GetPositions()[keep]
    bonds = [(pos[b.GetBeginAtomIdx()], pos[b.GetEndAtomIdx()]) for b in m.GetBonds()
             if b.GetBeginAtomIdx() in pos and b.GetEndAtomIdx() in pos]
    return np.asarray(xyz, float), bonds


def read_mol(path: str):
    from rdkit import Chem
    m = Chem.MolFromMolFile(str(path), removeHs=False, sanitize=False)
    if m is None or m.GetNumConformers() == 0:
        return None, []
    return _heavy(m)


def read_pose(path: str, index: int):
    from rdkit import Chem
    mols = [x for x in Chem.SDMolSupplier(str(path), removeHs=False, sanitize=False) if x is not None]
    if not mols:
        return None, []
    return _heavy(mols[min(max(0, index), len(mols) - 1)])


class SuperposeView(QWidget):
    """Deux jeux de coordonnées, dessinés dans le même repère, tournables à la souris."""

    def __init__(self, pose, pose_bonds, ref, ref_bonds, parent=None):
        super().__init__(parent)
        self.sets = [(np.asarray(ref, float), list(ref_bonds), REF),
                     (np.asarray(pose, float), list(pose_bonds), POSE)]
        allp = np.vstack([s[0] for s in self.sets if len(s[0])])
        self.mid = allp.mean(axis=0)
        self.span = float(np.abs(allp - self.mid).max()) or 1.0
        self.yaw, self.pitch = 0.5, 0.25
        self._last = None
        self.setMinimumSize(420, 340)
        self.setMouseTracking(True)

    def matrix(self):
        cy, sy = np.cos(self.yaw), np.sin(self.yaw)
        cp, sp = np.cos(self.pitch), np.sin(self.pitch)
        return np.array([[cy, 0, -sy], [sp * sy, cp, sp * cy], [cp * sy, -sp, cp * cy]])

    def mousePressEvent(self, e):
        self._last = (e.position().x(), e.position().y())

    def mouseMoveEvent(self, e):
        if self._last is None or not (e.buttons() & Qt.LeftButton):
            return
        x, y = e.position().x(), e.position().y()
        self.yaw += (x - self._last[0]) * 0.012
        self.pitch += (y - self._last[1]) * 0.012
        self._last = (x, y)
        self.update()

    def mouseReleaseEvent(self, _e):
        self._last = None

    def render_to(self, p: QPainter, w: int, h: int, scale: float = 1.0):
        p.setRenderHint(QPainter.Antialiasing, True)
        R = self.matrix()
        k = min(w, h) * 0.40 / self.span
        cx, cy = w / 2.0, h / 2.0
        for xyz, bonds, col in self.sets:
            if not len(xyz):
                continue
            q = (xyz - self.mid) @ R.T
            S = np.column_stack([cx + q[:, 0] * k, cy - q[:, 1] * k])
            order = np.argsort(q[:, 2])
            c = QColor(*col)
            p.setPen(QPen(c, 3.2 * scale, Qt.SolidLine, Qt.RoundCap))
            for a, b in bonds:
                if a < len(S) and b < len(S):
                    p.drawLine(QPointF(*S[a]), QPointF(*S[b]))
            p.setPen(QPen(c.darker(150), 1.0 * scale))
            p.setBrush(c)
            for i in order:
                p.drawEllipse(QPointF(*S[i]), 3.0 * scale, 3.0 * scale)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(255, 255, 255))
        self.render_to(p, self.width(), self.height())
        p.end()

    def image(self, dpi: int = 600, inches: float = 5.0) -> QImage:
        """Image carrée à la résolution demandée. Aucun texte dessus : la légende est à côté."""
        n = max(300, int(dpi * inches))
        img = QImage(n, n, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        self.render_to(p, n, n, scale=n / 500.0)
        p.end()
        img.setDotsPerMeterX(int(dpi / 0.0254))
        img.setDotsPerMeterY(int(dpi / 0.0254))
        return img
