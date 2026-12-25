"""Caméra 3D : orientation = 3 angles d'Euler (R = Rz·Ry·Rx), un par cercle de rotation.

Les cercles du bas à droite affichent exactement ces trois angles ; tourner la molécule à la souris
met à jour les trois curseurs (on ré-extrait les angles de la matrice).
"""
import math

import numpy as np


def _rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def _ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def rot_axis(axis: int, deg: float) -> np.ndarray:
    return (_rx, _ry, _rz)[axis](math.radians(deg))


class Camera:
    def __init__(self):
        self.angles = [0.0, 0.0, 0.0]      # degrés autour de x, y, z
        self.zoom = 40.0                   # pixels par Å
        self.pan = np.zeros(2)
        self.center = np.zeros(3)
        self.persp = 0.0                   # distance caméra (Å), 0 = orthographique

    # ---- orientation ----
    def matrix(self) -> np.ndarray:
        ax, ay, az = (math.radians(a) for a in self.angles)
        return _rz(az) @ _ry(ay) @ _rx(ax)

    def set_matrix(self, R: np.ndarray):
        ay = -math.asin(max(-1.0, min(1.0, R[2, 0])))
        if abs(math.cos(ay)) > 1e-6:
            ax = math.atan2(R[2, 1], R[2, 2])
            az = math.atan2(R[1, 0], R[0, 0])
        else:                               # blocage de cardan
            ax = math.atan2(-R[1, 2], R[1, 1])
            az = 0.0
        self.angles = [math.degrees(ax), math.degrees(ay), math.degrees(az)]

    def rotate_screen(self, axis: int, deg: float):
        """Rotation incrémentale autour d'un axe de l'ÉCRAN (0 = x, 1 = y, 2 = z)."""
        self.set_matrix(rot_axis(axis, deg) @ self.matrix())

    def set_angle(self, axis: int, deg: float):
        self.angles[axis] = ((deg + 180.0) % 360.0) - 180.0

    def reset(self):
        self.angles = [0.0, 0.0, 0.0]
        self.pan = np.zeros(2)

    # ---- projection ----
    def project(self, pts: np.ndarray, cx: float, cy: float):
        p = (pts - self.center) @ self.matrix().T
        if self.persp > 0:
            k = self.persp / np.clip(self.persp - p[:, 2], 0.2 * self.persp, None)
        else:
            k = np.ones(len(p))
        sx = cx + self.pan[0] + p[:, 0] * self.zoom * k
        sy = cy + self.pan[1] - p[:, 1] * self.zoom * k
        return np.c_[sx, sy], p[:, 2], k

    def unproject(self, sx: float, sy: float, cx: float, cy: float, depth: float = 0.0) -> np.ndarray:
        """Point 3D situé à la profondeur caméra `depth` sous le pixel (orthographique)."""
        px = (sx - cx - self.pan[0]) / self.zoom
        py = -(sy - cy - self.pan[1]) / self.zoom
        return np.array([px, py, depth]) @ self.matrix() + self.center

    def depth_of(self, p3: np.ndarray) -> float:
        return float(((p3 - self.center) @ self.matrix().T)[2])

    def fit(self, radius: float, w: int, h: int):
        self.zoom = max(8.0, 0.45 * min(w, h) / max(radius, 1.0))
        self.pan = np.zeros(2)
