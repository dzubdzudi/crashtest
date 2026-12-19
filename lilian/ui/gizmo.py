"""Sphère armillaire : trois anneaux (x, y, z) en bas à droite — logique pure (géométrie, angles, vitesses).

Les anneaux sont dessinés dans une vue oblique FIXE (comme une vraie sphère armillaire). Chaque anneau porte
une perle : en mode normal sa position = l'angle actuel de la molécule autour de l'axe (elle bouge quand on
tourne la molécule à la main) ; en mode auto elle part de sa position de repos (haut de l'anneau = arrêt) et
l'écart d'angle donne la vitesse de rotation (de plus en plus vite en s'éloignant).
"""
import math
from typing import List, Optional, Tuple

import numpy as np

DIAMETERS = [0, 92, 132, 180]          # taille 0 (masquée) … 3 (très gros)
AUTO_MAX_DEG_S = 240.0
DEAD_ZONE_DEG = 6.0
COLORS = [(230, 70, 70), (70, 190, 90), (80, 130, 240)]
NAMES = ["X", "Y", "Z"]

# bases (e1, e2) de chaque plan, avec e1 × e2 = axe (rotation positive = sens direct autour de l'axe)
_BASES = [
    (np.array([0, 1.0, 0]), np.array([0, 0, 1.0])),     # anneau X
    (np.array([0, 0, 1.0]), np.array([1.0, 0, 0])),     # anneau Y
    (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])),     # anneau Z
]


def _view() -> np.ndarray:
    ax, ay = math.radians(24), math.radians(-32)
    rx = np.array([[1, 0, 0], [0, math.cos(ax), -math.sin(ax)], [0, math.sin(ax), math.cos(ax)]])
    ry = np.array([[math.cos(ay), 0, math.sin(ay)], [0, 1, 0], [-math.sin(ay), 0, math.cos(ay)]])
    return rx @ ry


VIEW = _view()
_T = np.linspace(0, 2 * math.pi, 361)[:-1]


def _unit_ring(i: int) -> np.ndarray:
    """Points 3D d'un anneau de rayon 1 (N,3)."""
    e1, e2 = _BASES[i]
    return np.outer(np.cos(_T), e1) + np.outer(np.sin(_T), e2)


def _top_param(i: int) -> float:
    q = _unit_ring(i) @ VIEW.T
    return float(_T[int(np.argmax(q[:, 1]))])       # point le plus haut à l'écran = position de repos


def _choose_rests():
    """Position de repos de chaque perle : face visible, trois points bien séparés, plutôt en haut."""
    cands = []
    for i in range(3):
        q = _unit_ring(i) @ VIEW.T
        cands.append([(float(_T[k]), float(q[k, 0]), float(q[k, 1])) for k in range(0, 360, 6) if q[k, 2] > 0.15])
    best, bs = None, -1e9
    for a in cands[0]:
        for b in cands[1]:
            for c in cands[2]:
                P = [(a[1], a[2]), (b[1], b[2]), (c[1], c[2])]
                d = min(math.hypot(P[0][0] - P[1][0], P[0][1] - P[1][1]),
                        math.hypot(P[0][0] - P[2][0], P[0][1] - P[2][1]),
                        math.hypot(P[1][0] - P[2][0], P[1][1] - P[2][1]))
                score = d + 0.1 * (a[2] + b[2] + c[2]) / 3
                if score > bs:
                    best, bs = (a[0], b[0], c[0]), score
    return list(best) if best else [_top_param(i) for i in range(3)]


TOP = _choose_rests()                  # « repos » = angle 0 = vitesse nulle


class Gizmo:
    def __init__(self):
        self.size = 1
        self.auto = False
        self.selected: Optional[int] = None
        self.auto_angle = [0.0, 0.0, 0.0]          # mode auto : écart de la perle en degrés (−180…180)

    # ---- géométrie ----
    def visible(self) -> bool:
        return self.size > 0

    def radius(self) -> float:
        return DIAMETERS[max(0, min(3, self.size))] / 2

    def center(self, w: int, h: int) -> Tuple[float, float]:
        r = self.radius()
        return (w - r - 18, h - r - 18)

    def auto_button_rect(self, w: int, h: int):
        cx, cy = self.center(w, h)
        r = self.radius()
        return (cx - 24, cy - r - 30, 48, 20)

    def ring_screen(self, i: int, w: int, h: int):
        """(points écran (N,2), profondeur (N)) de l'anneau i."""
        cx, cy = self.center(w, h)
        r = self.radius()
        q = _unit_ring(i) @ VIEW.T * r
        return np.c_[cx + q[:, 0], cy - q[:, 1]], q[:, 2]

    def _pos_at(self, i: int, t: float, w: int, h: int):
        cx, cy = self.center(w, h)
        r = self.radius()
        q = (math.cos(t) * _BASES[i][0] + math.sin(t) * _BASES[i][1]) @ VIEW.T * r
        return (cx + q[0], cy - q[1], q[2])

    def bead_pos(self, i: int, w: int, h: int, angle_deg: float):
        a = self.auto_angle[i] if self.auto else angle_deg
        return self._pos_at(i, TOP[i] + math.radians(a), w, h)

    def rest_pos(self, i: int, w: int, h: int):
        """Position de repos de la perle : angle 0 / vitesse nulle."""
        return self._pos_at(i, TOP[i], w, h)

    # ---- interaction ----
    def hit_ring(self, mx: float, my: float, w: int, h: int) -> Optional[int]:
        if not self.visible():
            return None
        best, bd = None, 9.0
        for i in range(3):
            pts, _ = self.ring_screen(i, w, h)
            d = float(np.min(np.hypot(pts[:, 0] - mx, pts[:, 1] - my)))
            if d < bd:
                best, bd = i, d
        return best

    def hit_auto_button(self, mx: float, my: float, w: int, h: int) -> bool:
        if not self.visible():
            return False
        x, y, bw, bh = self.auto_button_rect(w, h)
        return x <= mx <= x + bw and y <= my <= y + bh

    def angle_from_mouse(self, i: int, mx: float, my: float, w: int, h: int) -> float:
        """Angle (−180…180) de la perle si on la glisse vers la souris : point de l'anneau le plus proche."""
        pts, _ = self.ring_screen(i, w, h)
        k = int(np.argmin(np.hypot(pts[:, 0] - mx, pts[:, 1] - my)))
        a = math.degrees(_T[k] - TOP[i])
        return ((a + 180.0) % 360.0) - 180.0

    def speed_deg_s(self, i: int) -> float:
        a = self.auto_angle[i]
        if abs(a) < DEAD_ZONE_DEG:
            return 0.0
        f = abs(a) / 180.0
        return math.copysign(f * f, a) * AUTO_MAX_DEG_S      # quadratique : plus loin = bien plus vite

    def set_auto_from_mouse(self, i: int, mx: float, my: float, w: int, h: int):
        a = self.angle_from_mouse(i, mx, my, w, h)
        self.auto_angle[i] = 0.0 if abs(a) < DEAD_ZONE_DEG else a

    def moving(self) -> bool:
        return self.auto and any(abs(a) >= DEAD_ZONE_DEG for a in self.auto_angle)
