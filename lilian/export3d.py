"""Export d'un modèle 3D au format glTF binaire (.glb).

Le .glb est le format qu'ouvrent directement PowerPoint, Word, l'explorateur de Windows et la plupart des
visionneuses : un seul fichier, géométrie et couleurs comprises, sans dépendance. Il est écrit ici à la main —
quelques centaines d'octets d'en-tête JSON et un bloc binaire — pour ne rien ajouter aux paquets embarqués.

On exporte des TUBES (liaisons, ruban) et des SPHÈRES (atomes) construits en maillage : c'est ce que les
visionneuses savent afficher, contrairement à des lignes d'épaisseur variable.
"""
import json
import struct
from typing import Dict, List, Sequence, Tuple

import numpy as np


def srgb_to_linear(c: int) -> float:
    """Convertit une composante sRGB (0–255) en valeur LINÉAIRE, comme l'exige glTF.

    C'est la cause des couleurs délavées : `baseColorFactor` est défini en espace linéaire, alors qu'une
    couleur d'écran est en sRGB. En écrivant la valeur sRGB telle quelle, le visualiseur applique ensuite sa
    propre conversion linéaire → sRGB et éclaircit tout. Un bleu à 0,29 devient 0,58 à l'affichage, soit deux
    fois trop clair. La conversion ci-dessous est celle de la norme sRGB.
    """
    x = max(0.0, min(1.0, c / 255.0))
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def saturate(color, factor: float = 1.25, floor: float = 0.45):
    """Avive une couleur pour l'export. La palette de l'écran est volontairement posée, sur fond sombre ;
    sur le fond blanc d'une diapositive, les mêmes teintes paraissent fades."""
    import colorsys
    r, g, b = [x / 255.0 for x in color[:3]]
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s <= 0.05:
        # Gris et blancs : on n'y touche pas. Aviver n'a pas de sens sans teinte, et le plafond de
        # luminosité ci-dessous transformait l'hydrogène blanc (235,235,235) en gris moyen.
        return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))
    s = min(1.0, max(s * factor, floor))
    l = min(0.62, l)
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def _cylinder(a, b, r: float, sides: int = 8):
    """Maillage d'un tube de a à b."""
    a = np.asarray(a, float)
    b = np.asarray(b, float)
    d = b - a
    L = float(np.linalg.norm(d))
    if L < 1e-6:
        return np.zeros((0, 3)), np.zeros((0, 3), dtype=np.uint32)
    z = d / L
    x = np.array([1.0, 0.0, 0.0])
    if abs(float(z @ x)) > 0.9:
        x = np.array([0.0, 1.0, 0.0])
    u = np.cross(z, x)
    u /= np.linalg.norm(u)
    v = np.cross(z, u)
    ang = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False)
    ring = (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * v) * r
    verts = np.vstack([a + ring, b + ring])
    faces = []
    for i in range(sides):
        j = (i + 1) % sides
        faces.append((i, j, sides + i))
        faces.append((j, sides + j, sides + i))
    return verts, np.asarray(faces, dtype=np.uint32)


def _sphere(c, r: float, nu: int = 8, nv: int = 6):
    c = np.asarray(c, float)
    th = np.linspace(0.0, np.pi, nv + 1)
    ph = np.linspace(0.0, 2.0 * np.pi, nu, endpoint=False)
    pts = []
    for t in th:
        for p in ph:
            pts.append([np.sin(t) * np.cos(p), np.sin(t) * np.sin(p), np.cos(t)])
    verts = c + np.asarray(pts) * r
    faces = []
    for i in range(nv):
        for j in range(nu):
            a = i * nu + j
            b = i * nu + (j + 1) % nu
            d = (i + 1) * nu + j
            e = (i + 1) * nu + (j + 1) % nu
            faces.append((a, b, d))
            faces.append((b, e, d))
    return verts, np.asarray(faces, dtype=np.uint32)


class Scene:
    """Accumule des formes colorées, puis écrit le .glb."""

    def __init__(self, vivid: bool = True):
        self.vivid = vivid          # avive les teintes : la palette de l'écran pâlit sur fond blanc
        self.groups: Dict[Tuple[int, int, int], List[Tuple[np.ndarray, np.ndarray]]] = {}

    def tube(self, a, b, r, color):
        v, f = _cylinder(a, b, r)
        if len(v):
            self.groups.setdefault(tuple(color), []).append((v, f))

    def ball(self, c, r, color):
        v, f = _sphere(c, r)
        self.groups.setdefault(tuple(color), []).append((v, f))

    def triangles(self, tris, color, alpha: int = 255):
        """Ajoute un maillage déjà triangulé : (n, 3, 3) sommets en Å.

        Sert aux surfaces calculées — orbitales, lobes de Fukui, carte ESP — qui arrivent déjà sous forme
        de triangles et n'ont pas à être reconstruites à partir de formes élémentaires. Les sommets ne sont
        pas fusionnés : chaque triangle garde les siens, ce qui préserve les arêtes franches entre deux
        bandes de couleur d'une carte ESP.
        """
        a = np.asarray(tris, float).reshape(-1, 3, 3)
        if not len(a):
            return
        v = a.reshape(-1, 3)
        f = np.arange(len(v), dtype=np.uint32).reshape(-1, 3)
        key = (int(color[0]), int(color[1]), int(color[2]), int(alpha))
        self.groups.setdefault(key, []).append((v, f))

    def write(self, path) -> int:
        """Écrit le fichier. Renvoie le nombre de triangles."""
        bin_parts: List[bytes] = []
        views, accs, meshes, mats, nodes = [], [], [], [], []
        offset = 0
        ntri = 0
        for color, items in self.groups.items():
            alpha = (color[3] / 255.0) if len(color) > 3 else 1.0
            color = color[:3]
            V = np.vstack([x[0] for x in items]).astype(np.float32)
            F = []
            base = 0
            for v, f in items:
                F.append(f + base)
                base += len(v)
            F = np.vstack(F).astype(np.uint32)
            ntri += len(F)
            # normales : moyenne des normales de facette, pour un rendu lisse
            N = np.zeros_like(V)
            tri = V[F]
            fn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            for k in range(3):
                np.add.at(N, F[:, k], fn)
            ln = np.linalg.norm(N, axis=1, keepdims=True)
            N = (N / np.maximum(ln, 1e-9)).astype(np.float32)
            for data, comp, typ, count, mn, mx in (
                    (V.tobytes(), 5126, "VEC3", len(V), V.min(axis=0).tolist(), V.max(axis=0).tolist()),
                    (N.tobytes(), 5126, "VEC3", len(N), None, None),
                    (F.ravel().tobytes(), 5125, "SCALAR", F.size, None, None)):
                pad = (-len(data)) % 4
                bin_parts.append(data + b"\x00" * pad)
                views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data)})
                acc = {"bufferView": len(views) - 1, "componentType": comp, "count": count, "type": typ}
                if mn is not None:
                    acc["min"], acc["max"] = mn, mx
                accs.append(acc)
                offset += len(data) + pad
            i = len(accs) - 3
            c = saturate(color) if self.vivid else color
            mat = {"pbrMetallicRoughness": {
                "baseColorFactor": [srgb_to_linear(c[0]), srgb_to_linear(c[1]), srgb_to_linear(c[2]),
                                    float(alpha)],
                "metallicFactor": 0.0, "roughnessFactor": 0.45}}
            if alpha < 0.999:
                # Sans ce mode, les visionneuses ignorent purement et simplement la transparence : une
                # surface à 90 % d'opacité ressortirait parfaitement opaque.
                mat["alphaMode"] = "BLEND"
                mat["doubleSided"] = True
            mats.append(mat)
            meshes.append({"primitives": [{"attributes": {"POSITION": i, "NORMAL": i + 1},
                                           "indices": i + 2, "material": len(mats) - 1}]})
            nodes.append({"mesh": len(meshes) - 1})
        blob = b"".join(bin_parts)
        gltf = {"asset": {"version": "2.0", "generator": "Lilian"},
                "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
                "nodes": nodes, "meshes": meshes, "materials": mats,
                "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
        js = json.dumps(gltf, separators=(",", ":")).encode()
        js += b" " * ((-len(js)) % 4)
        total = 12 + 8 + len(js) + 8 + len(blob)
        with open(path, "wb") as fh:
            fh.write(struct.pack("<III", 0x46546C67, 2, total))
            fh.write(struct.pack("<II", len(js), 0x4E4F534A))
            fh.write(js)
            fh.write(struct.pack("<II", len(blob), 0x004E4942))
            fh.write(blob)
        return ntri
