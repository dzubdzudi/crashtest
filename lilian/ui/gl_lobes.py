"""Rendu des surfaces (orbitales, Fukui) par la carte graphique, avec repli logiciel automatique.

POURQUOI. Le rendu logiciel calcule chaque pixel en Python/numpy : mesuré, 155 ms par image pour une
orbitale en 1200 × 800, soit six images par seconde. Une carte graphique fait le même travail en une
fraction de milliseconde, parce que c'est exactement ce pour quoi elle est faite. C'est la raison pour
laquelle Avogadro tourne sans à-coups.

LICENCE. Rien de nouveau n'est embarqué. OpenGL est une spécification, pas une bibliothèque à redistribuer :
sous Windows, `opengl32.dll` fait partie du système. Les classes utilisées ici (QOpenGLContext,
QOpenGLFramebufferObject, QOpenGLShaderProgram) appartiennent à PySide6, déjà présent, sous LGPL v3 — la
même licence que tout le reste de Qt dans Lilian. Aucun paquet supplémentaire, aucune contrainte nouvelle.

PRUDENCE. Je n'ai pas pu exécuter ce code une seule fois : mon environnement de développement n'a aucune
carte graphique et aucun greffon Qt capable de créer un contexte. Tout est donc écrit pour échouer
PROPREMENT : à la moindre anomalie — module absent, contexte refusé, nuanceur qui ne compile pas, tampon
invalide, exception quelconque — `render()` renvoie None et l'appelant reprend le chemin logiciel, qui n'a
pas bougé. Le diagnostic est conservé dans `LAST_ERROR` et affiché dans le menu de la vue 3D.
"""
import time
from typing import List, Optional

import numpy as np

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)

def _tr(s):
    """Traduit un MODÈLE de message avant que ses valeurs n'y entrent.

    Soudée à sa valeur, une phrase ne correspond plus à aucune entrée du dictionnaire et reste
    telle quelle. C'est ainsi qu'un journal peut rester français au milieu d'une interface
    anglaise, sans que rien ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


LAST_ERROR = ""
#: Durées de la dernière image, en millisecondes, par étape.
TIMES: dict = {}
_STATE = None          # None = pas encore essayé ; False = indisponible ; sinon (contexte, surface)

# La COULEUR est un attribut de sommet et non plus un uniforme. Ce n'est pas un détail d'écriture : c'est
# ce qui permet de dessiner tous les lobes translucides EN UN SEUL APPEL, donc de trier leurs triangles
# ensemble. Tant qu'un lobe bleu et un lobe rouge partaient en deux appels successifs, le mélange suivait
# l'ordre des appels et non la profondeur : un lobe bleu situé DEVANT un lobe rouge disparaissait derrière
# lui. Aucun tri interne à chaque lobe ne pouvait corriger cela.
VERT = """
attribute highp vec3 pos;
attribute highp vec3 nor;
attribute highp vec4 col;
uniform highp mat4 mvp;
uniform highp mat3 nmat;
varying highp vec3 vnor;
varying highp vec4 vcol;
void main() {
    vnor = normalize(nmat * nor);
    vcol = col;
    gl_Position = mvp * vec4(pos, 1.0);
}
"""

# Même éclairage que le rendu logiciel (lilian/ui/raster.py) : direction, ambiant et diffus identiques,
# de sorte que les deux chemins donnent la même image.
FRAG = """
uniform highp vec3 light;
uniform highp vec3 shade;      // x = ambiant, y = diffus (z inutilisé)
varying highp vec3 vnor;
varying highp vec4 vcol;
void main() {
    highp vec3 n = normalize(vnor);
    if (n.z < 0.0) n = -n;     // éclairage à deux faces : l'intérieur d'un lobe n'est pas noir
    highp float d = max(dot(n, normalize(light)), 0.0);
    highp float s = shade.x + shade.y * d;
    gl_FragColor = vec4(vcol.rgb * s, vcol.a);
}
"""


class _Cache:
    """Ce qui est réutilisé d'une image à l'autre.

    Tout était refait à chaque image : compilation des deux nuanceurs, édition de liens, création d'un
    tampon de rendu 4× MSAA, création et destruction d'un tampon de sommets par surface. La compilation
    d'un nuanceur se compte en dizaines de millisecondes chez la plupart des pilotes — à elle seule, elle
    expliquait l'essentiel des 124 ms par image mesurées sur une carte pourtant capable de dessiner ces
    85 000 triangles en moins d'une milliseconde. D'où le symptôme déroutant : réduire le nombre de
    triangles de 85 000 à 25 000 pour la rotation ne changeait presque rien.

    Pendant une rotation, la GÉOMÉTRIE NE BOUGE PAS : seule la matrice change. Positions, normales et
    couleurs sont donc envoyées une fois et gardées ; il ne reste par image qu'un tri et l'envoi des
    indices.
    """

    def __init__(self):
        self.prog = None
        self.vao = None
        self.fbo = None
        self.fbo_size = (0, 0)
        self.vbo_pos = self.vbo_nor = self.vbo_col = self.ibo = None
        self.occ_pos = self.occ_cor = self.occ_rad = None
        self.base_pos = self.base_nor = self.base_col = None
        self.last_order = None
        self.n_drawn = 0
        self.key = None            # identité du lot de surfaces actuellement dans les tampons
        self.hold = []             # références aux tableaux : empêche de réutiliser leur mémoire
        self.centroids = None      # centres des triangles, pour le tri par profondeur
        self.ranges = []           # (premier sommet, nombre, opaque ?, centre) par surface
        self.n_tris = 0
        self.opaque = None         # indices des triangles opaques (dessinés à part, sans tri)
        self.occ_prog = None       # nuanceur des occulteurs (profondeur des atomes)
        self.occ_radm = None       # rayons en ångströms, pour la profondeur sphérique
        self.occ_sphere = False    # vrai si la carte accepte d'écrire la profondeur par fragment
        #: Jeux de tampons déjà envoyés, par identité de maillage : la version allégée des rotations
        #: et la surface complète cohabitent, au lieu de se chasser l'une l'autre à chaque geste.
        self.slots = {}

    def release(self):
        for jeu in list(self.slots.values()):
            for b in jeu[:3]:
                try:
                    if b is not None:
                        b.destroy()
                except Exception:
                    pass
        self.slots = {}
        for b in (self.vbo_pos, self.vbo_nor, self.vbo_col, self.ibo,
                  self.occ_pos, self.occ_cor, self.occ_rad, self.occ_radm):
            try:
                if b is not None:
                    b.destroy()
            except Exception:
                pass
        self.vbo_pos = self.vbo_nor = self.vbo_col = self.ibo = None
        self.key = None
        self.ranges = []
        self.hold = []


_CACHE = _Cache()


def _mesh_key(meshes):
    """Identité du lot de surfaces : forme et ADRESSE des tableaux.

    L'adresse suffit parce que le cache garde une référence forte sur les tableaux : tant qu'il les tient,
    leur mémoire ne peut pas être réattribuée à d'autres, donc une même adresse désigne bien les mêmes
    données. Sans cette référence, un tableau libéré puis un autre alloué au même endroit passeraient
    pour identiques et l'on afficherait l'ancienne géométrie.
    """
    out = []
    for ms in meshes:
        tr = np.asarray(ms.get("tris"))
        no = np.asarray(ms.get("normals"))
        out.append((tr.shape, tr.ctypes.data, no.ctypes.data,
                    tuple(ms.get("color", (0, 0, 0))), int(ms.get("alpha", 255))))
    return tuple(out)


def available() -> bool:
    """True si une carte graphique utilisable a été trouvée. Essaie une fois, puis retient la réponse."""
    return _ensure() is not None


def _ensure():
    global _STATE, LAST_ERROR
    if _STATE is not None:
        return None if _STATE is False else _STATE
    try:
        from PySide6.QtGui import QGuiApplication, QOffscreenSurface, QOpenGLContext, QSurfaceFormat
        # GARDE-FOU INDISPENSABLE. Créer une surface hors écran sans application Qt vivante ne lève pas
        # d'exception : le processus tombe en SEGMENTATION. Constaté ici, sur ce code même. On refuse donc
        # d'essayer tant qu'il n'y a pas d'application et d'écran.
        app = QGuiApplication.instance()
        if app is None:
            raise RuntimeError("pas d'application Qt en cours")
        if not QGuiApplication.primaryScreen():
            raise RuntimeError("aucun écran disponible")
        fmt = QSurfaceFormat()
        fmt.setDepthBufferSize(24)
        fmt.setSamples(4)                     # lissage des bords, gratuit sur une carte graphique
        # Profil de COMPATIBILITÉ demandé explicitement. Les nuanceurs ci-dessous sont écrits en GLSL 1.20
        # (`attribute`, `varying`, `gl_FragColor`), qui est refusé par un profil « core » 3.3+. Sans cette
        # ligne, on dépend du profil que le pilote choisit tout seul.
        fmt.setProfile(QSurfaceFormat.CompatibilityProfile)
        surf = QOffscreenSurface()
        surf.setFormat(fmt)
        surf.create()
        if not surf.isValid():
            raise RuntimeError("surface hors écran refusée")
        ctx = QOpenGLContext()
        ctx.setFormat(fmt)
        if not ctx.create():
            # Message en anglais à la source : le texte d'une exception traverse le journal tel
            # quel, sans passer par l'entonnoir de traduction.
            raise RuntimeError("the system refused to create an OpenGL context")
        if not ctx.makeCurrent(surf):
            raise RuntimeError("contexte OpenGL impossible à activer")
        ctx.doneCurrent()
        _STATE = (ctx, surf)
        return _STATE
    except Exception as e:
        LAST_ERROR = "%s: %s" % (type(e).__name__, e)
        _STATE = False
        return None


def _set(prog, name: str, value):
    """Pose un uniforme, en essayant le nom en texte puis en octets.

    Selon la version de PySide6, certaines surcharges de `setUniformValue` n'acceptent le nom qu'en octets
    (`b"mvp"`), le C++ attendant un `const char *`. Un nom en texte lève alors une TypeError, que le repli
    attrapait en silence : la carte graphique était déclarée inutilisable alors qu'elle fonctionnait très
    bien. On essaie donc les deux formes, et l'échec nomme l'uniforme fautif au lieu de livrer une liste de
    signatures illisible.
    """
    try:
        prog.setUniformValue(name, value)
        return
    except TypeError:
        pass
    try:
        prog.setUniformValue(name.encode("ascii"), value)
    except TypeError as e:
        raise TypeError(_tr("uniforme « %s » refusé (type passé : %s) : %s")
                        % (name, type(value).__name__, str(e).splitlines()[0]))


def _loc(prog, name: str) -> int:
    """Emplacement d'un attribut, en essayant le nom en texte puis en octets."""
    try:
        return prog.attributeLocation(name)
    except TypeError:
        return prog.attributeLocation(name.encode("ascii"))


def report() -> str:
    """Texte de diagnostic affichable, pour savoir ce qui se passe réellement sur la machine."""
    lines = []
    try:
        from PySide6.QtGui import QGuiApplication, QOpenGLContext, QSurfaceFormat
        st = _ensure()
        if st is None:
            lines.append(_tr("État : rendu par le PROCESSEUR (la carte graphique n'est pas utilisée)."))
            lines.append(_tr("Cause : ") + (LAST_ERROR or _tr("inconnue")))
        else:
            ctx, surf = st
            if ctx.makeCurrent(surf):
                f = ctx.format()
                prof = {QSurfaceFormat.NoProfile: _tr("aucun"), QSurfaceFormat.CoreProfile: "core",
                        QSurfaceFormat.CompatibilityProfile: _tr("compatibilité")}.get(f.profile(), "?")
                lines.append(_tr("État : rendu par la CARTE GRAPHIQUE."))
                lines.append(_tr("Version OpenGL obtenue : %d.%d, profil %s")
                             % (f.majorVersion(), f.minorVersion(), prof))
                lines.append(_tr("Échantillons (lissage) : %d  |  profondeur : %d bits")
                             % (f.samples(), f.depthBufferSize()))
                # CE QUI A SERVI À MASQUER LES ATOMES. Sans cette ligne, « l'orbitale traverse
                # encore les atomes » ne dit pas QUEL chemin a tourné, et on corrige à l'aveugle
                # du code qui ne s'exécute pas chez la personne qui le signale.
                lines.append(_tr("Occultation des atomes : %s") % LAST_OCC[0])
                if TIMES:
                    lines.append(_tr("Dernière image : envoi de la géométrie %.1f ms, dessin %.1f ms, "
                                 "relecture de l'image %.1f ms")
                                 % (TIMES.get("envoi", 0.0), TIMES.get("dessin", 0.0),
                                    TIMES.get("relecture", 0.0)))
                try:
                    fn = ctx.functions()
                    lines.append(_tr("Pilote : %s") % (bytes(fn.glGetString(0x1F01) or b"?").decode("latin-1")))
                    lines.append(_tr("Carte : %s") % (bytes(fn.glGetString(0x1F00) or b"?").decode("latin-1")))
                except Exception:
                    pass
                ctx.doneCurrent()
            else:
                lines.append(_tr("État : contexte créé mais impossible à activer."))
    except Exception as e:
        lines.append(_tr("Diagnostic impossible : %s: %s") % (type(e).__name__, tr_erreur(e)))
    if LAST_ERROR and len(lines) > 1 and lines[0].startswith("État : rendu par la CARTE"):
        lines.append(_tr("Dernier incident signalé : ") + LAST_ERROR)
    return "\n".join(lines)


def selftest() -> str:
    """Rend un triangle et vérifie qu'un pixel est bien peint. Renvoie "" si tout va bien, sinon la cause.

    Un contexte qui se crée ne garantit pas un rendu correct : certains pilotes acceptent tout puis
    renvoient une image vide. On le constate donc au lieu de l'espérer.
    """
    tri = np.array([[[10.0, 10.0, 0.0], [54.0, 10.0, 0.0], [10.0, 54.0, 0.0]]], dtype=np.float32)
    nor = np.array([[[0.0, 0.0, 1.0]] * 3], dtype=np.float32)
    mvp = np.array([[2.0 / 64, 0, 0, -1.0], [0, -2.0 / 64, 0, 1.0], [0, 0, -1.0, 0.0], [0, 0, 0, 1.0]])
    img = render([{"tris": tri, "normals": nor, "color": (255, 80, 80), "alpha": 255}],
                 mvp, np.eye(3), 64, 64, (0.3, 0.4, 0.9), 0.35, 0.65)
    if img is None:
        return LAST_ERROR or "la carte graphique n'a rien renvoyé"
    try:
        painted = sum(1 for y in range(64) for x in range(64) if img.pixelColor(x, y).alpha() > 0)
    except Exception as e:
        return _tr("image illisible : %s") % tr_erreur(e)
    if painted < 100:
        disable(_tr("la carte graphique renvoie une image vide (%d pixels peints)") % painted)
        return LAST_ERROR
    return ""


def disable(reason: str = "disabled"):
    """Coupe définitivement le chemin graphique pour cette session, et lâche tout ce qu'il retenait."""
    try:
        _CACHE.release()
        _CACHE.prog = None
        _CACHE.occ_prog = None
        _CACHE.vao = None
        _CACHE.fbo = None
        _CACHE.fbo_size = (0, 0)
    except Exception:
        pass
    global _STATE, LAST_ERROR
    _STATE = False
    LAST_ERROR = reason


# Occulteurs : les atomes, dessinés dans la seule PROFONDEUR, pour qu'ils cachent ce qui passe derrière
# eux. Pas de couleur, pas d'éclairage — uniquement une profondeur à écrire.
#
# CE SONT DES QUADRILATÈRES, et non des points. `gl_PointSize` est PLAFONNÉ par le pilote — souvent à
# 63 ou 255 pixels, parfois moins. Dès qu'on zoome, un atome dépasse ce plafond : son occulteur reste
# petit, la surface repasse par-dessus le pourtour de la boule et il ne subsiste qu'une pastille au
# centre. Un quadrilatère dilaté dans le nuanceur n'a aucune limite de taille et ne dépend d'aucune
# extension de points.
OCC_VERT = """
attribute highp vec3 pos;
attribute highp vec2 corner;
attribute highp float rad;
attribute highp float radm;     // le même rayon, mais en ångströms
uniform highp mat4 mvp;
uniform highp vec3 vp;          // x = largeur, y = hauteur, en pixels
varying highp vec2 vc;
varying highp vec3 vcen;        // centre de l'atome, dans le repère de la molécule
varying highp float vrm;        // rayon de l'atome, dans le même repère
void main() {
    highp vec4 q = mvp * vec4(pos, 1.0);
    vc = corner;
    vcen = pos;
    vrm = radm;
    // Un pixel vaut 2/largeur en coordonnées normalisées, donc 2*w/largeur en coordonnées de projection.
    q.xy += corner * rad * q.w * vec2(2.0 / vp.x, 2.0 / vp.y);
    gl_Position = q;
}
"""

#: Occulteur SPHÉRIQUE. Le disque plat était posé à la profondeur du CENTRE de l'atome : tout lobe
#: passant dans la moitié AVANT de la boule était plus proche que ce disque, franchissait le test et
#: se dessinait par-dessus. L'atome paraissait alors transparent, l'orbitale semblant le traverser,
#: alors qu'elle passait simplement dans l'épaisseur de la boule — épaisseur qui, pour un carbone,
#: vaut plusieurs dixièmes d'ångström, pas « un ou deux pixels ».
#:
#: On écrit donc la profondeur de la SURFACE de la sphère, atteinte à la distance r·√(1−d²) du centre
#: vers l'observateur. Le point est reconstruit dans le repère de la molécule puis projeté par la même
#: matrice que les lobes : les deux profondeurs restent comparables par construction. Le décalage
#: latéral du point de la sphère est négligé — perpendiculaire au regard, il ne change la profondeur
#: qu'au second ordre, par la perspective.
OCC_FRAG_SPHERE = """
varying highp vec2 vc;
varying highp vec3 vcen;
varying highp float vrm;
uniform highp mat4 mvp;
uniform highp vec3 eye;         // vers l'observateur, dans le repère de la molécule
void main() {
    highp float d2 = dot(vc, vc);
    if (d2 > 1.0) discard;                  // le carré ramené à un disque
    highp vec3 p = vcen + eye * vrm * sqrt(1.0 - d2);
    highp vec4 q = mvp * vec4(p, 1.0);
    gl_FragDepth = (q.z / q.w) * 0.5 + 0.5;
    gl_FragColor = vec4(0.0, 0.0, 0.0, 0.0);
}
"""

#: Repli : le disque plat d'avant. `gl_FragDepth` n'existe pas partout (il demande une extension sur
#: les cartes qui ne parlent qu'OpenGL ES). Mieux vaut l'ancien défaut que pas d'orbitale du tout.
OCC_FRAG = """
varying highp vec2 vc;
varying highp vec3 vcen;
varying highp float vrm;
void main() {
    if (dot(vc, vc) > 1.0) discard;     // le carré ramené à un disque
    // Les deux varyings sont employés, multipliés par zéro : sans cela le compilateur les supprime,
    // l'attribut qui les alimente perd sa position, et on se retrouve à décrire à la carte un tableau
    // qui ne va nulle part.
    gl_FragColor = vec4(0.0, 0.0, 0.0, 0.0) + vec4(vcen * 0.0, vrm * 0.0);
}
"""

# Les quatre coins d'un quadrilatère, en deux triangles.
_CORNERS = np.array([[-1.0, -1.0], [1.0, -1.0], [1.0, 1.0],
                     [-1.0, -1.0], [1.0, 1.0], [-1.0, 1.0]], np.float32)


#: Occulteur en VRAIE GÉOMÉTRIE. Aucun `gl_FragDepth`, aucune extension : des triangles, et la
#: profondeur que la carte interpole elle-même. C'est le seul moyen qui ne dépende de rien.
OCC_MESH_VERT = """
attribute highp vec3 pos;
uniform highp mat4 mvp;
void main() { gl_Position = mvp * vec4(pos, 1.0); }
"""

OCC_MESH_FRAG = """
void main() { gl_FragColor = vec4(0.0, 0.0, 0.0, 0.0); }
"""

#: Au-delà, on repasse au panneau : la géométrie des sphères deviendrait plus lourde que la surface
#: qu'elle sert à masquer. Une orbitale se regarde sur une molécule, pas sur une protéine entière.
MAX_ATOMES_SPHERES = 400

_SPHERE_CACHE: dict = {}


def sphere_unite(subdivisions: int = 2) -> np.ndarray:
    """Triangles d'une sphère de rayon 1, centrée à l'origine : (N, 3, 3).

    Un octaèdre subdivisé deux fois donne 128 triangles — assez pour que la silhouette ne se voie
    pas à la taille d'un atome, assez peu pour que quelques centaines d'atomes restent légers.

    UNE SPHÈRE INSCRITE OCCULTE MOINS QUE LA VRAIE : ses facettes passent EN DEÇÀ de la surface,
    et un lobe qui rase l'atome se glisserait dans l'écart. On dilate donc du facteur qui remet les
    centres de facettes sur la sphère, de sorte que la surface facettée contienne la vraie.
    """
    if subdivisions in _SPHERE_CACHE:
        return _SPHERE_CACHE[subdivisions]
    sommets = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4),
             (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    tris = [np.array([sommets[i] for i in f], float) for f in faces]
    for _ in range(max(0, int(subdivisions))):
        suite = []
        for tr in tris:
            a, b, c = tr
            ab, bc, ca = (a + b), (b + c), (c + a)
            ab, bc, ca = [v / np.linalg.norm(v) for v in (ab, bc, ca)]
            suite += [np.array([a, ab, ca]), np.array([ab, b, bc]),
                      np.array([ca, bc, c]), np.array([ab, bc, ca])]
        tris = suite
    tri = np.asarray(tris, np.float32)
    # Rayon du cercle inscrit d'une facette : le centre d'une facette est à `cos` du centre.
    centres = tri.mean(axis=1)
    plus_bas = float(np.linalg.norm(centres, axis=1).min())
    tri = tri / max(plus_bas, 1e-6)
    _SPHERE_CACHE[subdivisions] = tri
    return tri


def spheres_des_atomes(occ: np.ndarray) -> np.ndarray:
    """Les sphères de tous les atomes, en triangles, dans le repère de la molécule.

    `occ` est (N, 5) : x, y, z, rayon en pixels, rayon dans le repère de la molécule.
    """
    o = np.asarray(occ, np.float64)
    unite = sphere_unite().astype(np.float64)                 # (T, 3, 3)
    centres = o[:, None, None, :3]                            # (N, 1, 1, 3)
    rayons = o[:, None, None, 4:5]                            # (N, 1, 1, 1)
    tout = centres + unite[None, :, :, :] * rayons            # (N, T, 3, 3)
    return np.ascontiguousarray(tout.reshape(-1, 3), np.float32)


def render(meshes: List[dict], mvp: np.ndarray, normal_mat: np.ndarray, w: int, h: int,
           light, ambient: float, diffuse: float, occluders: Optional[np.ndarray] = None):
    """Dessine les surfaces et renvoie une QImage RGBA, ou None si la carte graphique n'a pas pu le faire.

    `meshes` : [{"tris": (n,3,3), "normals": (n,3,3), "color": (r,g,b), "alpha": 0-255}].
    `mvp` : matrice 4×4 qui envoie les coordonnées du modèle dans le cube de projection.

    Deux choses ont changé par rapport à la version précédente, et elles expliquent à elles seules le
    passage de 8 à plusieurs dizaines d'images par seconde :

    1. **Rien n'est reconstruit à chaque image.** Les nuanceurs étaient recompilés et réédités, et un
       tampon de rendu 4× MSAA recréé, À CHAQUE IMAGE. Une compilation de nuanceur coûte des dizaines de
       millisecondes chez la plupart des pilotes. Pendant une rotation la géométrie ne change pas : seule
       la matrice bouge.
    2. **Toutes les surfaces translucides partent en un seul appel**, triées ensemble du fond vers
       l'avant. Dessinées l'une après l'autre, le mélange suivait l'ordre des appels : un lobe bleu
       devant un lobe rouge disparaissait derrière lui.
    """
    global LAST_ERROR
    state = _ensure()
    if state is None or not meshes or w < 2 or h < 2:
        return None
    ctx, surf = state
    c = _CACHE
    t_debut = time.perf_counter()
    t_dessin0 = t_debut
    try:
        from PySide6.QtGui import QMatrix3x3, QMatrix4x4, QVector3D
        from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject,
                                      QOpenGLFramebufferObjectFormat, QOpenGLShader,
                                      QOpenGLShaderProgram, QOpenGLVertexArrayObject)
        if not ctx.makeCurrent(surf):
            raise RuntimeError("contexte perdu")

        # ---- nuanceurs : compilés UNE FOIS
        if c.prog is None:
            prog = QOpenGLShaderProgram()
            if not prog.addShaderFromSourceCode(QOpenGLShader.Vertex, VERT):
                raise RuntimeError(_tr("nuanceur de sommets :") + " " + prog.log())
            if not prog.addShaderFromSourceCode(QOpenGLShader.Fragment, FRAG):
                raise RuntimeError(_tr("nuanceur de fragments :") + " " + prog.log())
            if not prog.link():
                raise RuntimeError(_tr("édition de liens des nuanceurs :") + " " + prog.log())
            c.prog = prog
            vao = QOpenGLVertexArrayObject()
            vao.create()
            c.vao = vao
        prog = c.prog
        prog.bind()
        if c.vao is not None and c.vao.isCreated():
            c.vao.bind()

        # ---- tampon de rendu : recréé seulement si la taille a changé
        if c.fbo is None or c.fbo_size != (int(w), int(h)):
            ffmt = QOpenGLFramebufferObjectFormat()
            ffmt.setAttachment(QOpenGLFramebufferObject.Depth)
            ffmt.setSamples(4)
            fbo = QOpenGLFramebufferObject(int(w), int(h), ffmt)
            if not fbo.isValid():
                ffmt.setSamples(0)                              # certaines cartes refusent le lissage
                fbo = QOpenGLFramebufferObject(int(w), int(h), ffmt)
            if not fbo.isValid():
                raise RuntimeError("tampon de rendu invalide")
            c.fbo = fbo
            c.fbo_size = (int(w), int(h))
        c.fbo.bind()

        f = ctx.functions()
        f.glViewport(0, 0, int(w), int(h))
        f.glClearColor(0.0, 0.0, 0.0, 0.0)
        f.glEnable(0x0B71)                                      # GL_DEPTH_TEST
        f.glDepthFunc(0x0203)                                   # GL_LEQUAL
        f.glEnable(0x0BE2)                                      # GL_BLEND
        # MÉLANGE SÉPARÉ POUR L'ALPHA. Avec la même formule sur les quatre canaux, le canal alpha
        # recevait α·α au lieu de α : après une paroi, 0,846 au lieu de 0,92. L'image rendue est
        # ensuite POSÉE SUR LA MOLÉCULE DÉJÀ PEINTE, et Qt se fie à cet alpha : un atome situé derrière
        # une surface transparaissait deux fois trop (mesuré : 22 niveaux de rouge en trop sur un atome
        # clair), et d'autant plus que le nombre de parois superposées variait — d'où des plaques
        # claires qui suivaient la géométrie. Les canaux de couleur gardent SRC_ALPHA/1−SRC_ALPHA, le
        # canal alpha prend ONE/1−SRC_ALPHA : c'est l'opérateur « over » prémultiplié, exactement ce
        # que QOpenGLFramebufferObject.toImage() annonce rendre.
        try:
            f.glBlendFuncSeparate(0x0302, 0x0303, 1, 0x0303)    # SRC_ALPHA, 1−SRC_ALPHA | ONE, 1−SRC_ALPHA
        except Exception:
            f.glBlendFunc(0x0302, 0x0303)                       # pilote sans la version séparée
        f.glClear(0x00004000 | 0x00000100)                      # COLOR | DEPTH

        # LES DEUX CONSTRUCTEURS NE PRENNENT PAS LA MÊME FORME. QMatrix4x4 accepte seize nombres ou une
        # séquence ; QMatrix3x3 n'accepte QU'UNE séquence. On passe une séquence dans les deux cas.
        M = QMatrix4x4([float(x) for x in np.asarray(mvp, float).ravel()])
        N = QMatrix3x3([float(x) for x in np.asarray(normal_mat, float).ravel()])
        _set(prog, "mvp", M)
        _set(prog, "nmat", N)
        # AUCUN UNIFORME SCALAIRE : `setUniformValue(nom, float)` n'existe pas avec un nom en texte selon
        # la version de PySide6. L'ambiant et le diffus voyagent donc dans un vec3.
        lv = np.asarray(light, float).ravel()
        _set(prog, "light", QVector3D(float(lv[0]), float(lv[1]), float(lv[2])))
        _set(prog, "shade", QVector3D(float(ambient), float(diffuse), 0.0))

        # ---- géométrie : envoyée une fois par maillage, et GARDÉE POUR PLUSIEURS MAILLAGES.
        #
        # Un seul emplacement obligeait à tout renvoyer à chaque bascule entre la version allégée des
        # rotations et la surface complète, c'est-à-dire deux fois par geste. Mesuré chez l'utilisateur :
        # 103,6 ms d'envoi contre 0,9 ms de dessin. Deux emplacements suffisent à couvrir ce va-et-vient ;
        # au-delà, on repart du premier.
        key = _mesh_key(meshes)
        if key != c.key:
            garde = c.slots.get(key)
            if garde is not None:
                (c.vbo_pos, c.vbo_nor, c.vbo_col, c.n_tris, c.ranges, c.hold) = garde
            else:
                _upload(c, meshes, prog, QOpenGLBuffer)
                if len(c.slots) >= 3:
                    c.slots.clear()
                c.slots[key] = (c.vbo_pos, c.vbo_nor, c.vbo_col, c.n_tris, c.ranges, c.hold)
            c.key = key

        t_dessin0 = time.perf_counter()
        a_pos, a_nor, a_col = _loc(prog, "pos"), _loc(prog, "nor"), _loc(prog, "col")
        for attr, buf in ((a_pos, c.vbo_pos), (a_nor, c.vbo_nor)):
            buf.bind()
            prog.enableAttributeArray(attr)
            prog.setAttributeBuffer(attr, 0x1406, 0, 3, 0)      # GL_FLOAT
        c.vbo_col.bind()
        prog.enableAttributeArray(a_col)
        prog.setAttributeBuffer(a_col, 0x1406, 0, 4, 0)

        # ---- atomes d'abord, en PROFONDEUR SEULE : un atome devant un lobe doit le cacher
        if occluders is not None and len(occluders):
            try:
                _draw_occluders(c, ctx, f, occluders, M, QOpenGLBuffer, QOpenGLShader,
                                QOpenGLShaderProgram, int(w), int(h), mvp_np=mvp)
                prog.bind()
                if c.vao is not None and c.vao.isCreated():
                    c.vao.bind()
                for attr, buf in ((a_pos, c.vbo_pos), (a_nor, c.vbo_nor)):
                    buf.bind()
                    prog.enableAttributeArray(attr)
                    prog.setAttributeBuffer(attr, 0x1406, 0, 3, 0)
                c.vbo_col.bind()
                prog.enableAttributeArray(a_col)
                prog.setAttributeBuffer(a_col, 0x1406, 0, 4, 0)
            except Exception:
                # Sans occulteurs on retrouve exactement le comportement précédent : l'orbitale
                # s'affiche, simplement posée par-dessus. Mieux vaut cela que pas d'orbitale du tout.
                pass
        # ---- PRÉ-PASSE DE PROFONDEUR, puis une seule passe de couleur.
        #
        # L'ordre de mélange cesse d'exister comme problème, au lieu d'être approché. Première passe :
        # on dessine toutes les surfaces SANS COULEUR, en écrivant la profondeur ; il ne reste dans le
        # tampon que la surface la plus proche de chaque pixel, et celles qu'un atome cache sont déjà
        # écartées. Seconde passe : on redessine avec la couleur, test « égal ou plus proche » et sans
        # écriture ; seul le fragment le plus proche repasse, et il est mélangé UNE FOIS.
        #
        # Conséquences : plus de tri, plus de paquets, plus de double mélange, et deux appels de dessin
        # par image au lieu de plusieurs centaines. Chaque pixel montre le lobe le plus proche, la
        # molécule peinte dessous restant visible au travers — c'est le comportement attendu, et celui
        # de la version mobile.
        n_sommets = int(c.n_tris) * 3
        f.glDepthMask(True)
        f.glDepthFunc(0x0201)                               # GL_LESS
        f.glColorMask(False, False, False, False)
        f.glDisable(0x0BE2)                                 # mélange inutile en profondeur seule
        f.glDrawArrays(0x0004, 0, n_sommets)
        f.glColorMask(True, True, True, True)
        f.glEnable(0x0BE2)
        f.glDepthMask(False)
        f.glDepthFunc(0x0203)                               # GL_LEQUAL
        f.glDrawArrays(0x0004, 0, n_sommets)
        f.glDepthMask(True)
        f.glDepthFunc(0x0201)

        t_dessin = time.perf_counter()
        img = c.fbo.toImage()
        # CHRONOMÈTRE PAR ÉTAPE. Sans lui, « ça lag » ne dit pas si le temps part dans l'envoi de la
        # géométrie, dans le dessin ou dans la RELECTURE de l'image — cette dernière oblige la carte à
        # terminer tout son travail puis à redescendre deux méga-octets vers le processeur, et c'est
        # souvent elle qui domine une fois le reste assaini. Le diagnostic l'affiche.
        TIMES["envoi"] = (t_dessin0 - t_debut) * 1000.0
        TIMES["dessin"] = (t_dessin - t_dessin0) * 1000.0
        TIMES["relecture"] = (time.perf_counter() - t_dessin) * 1000.0
        prog.disableAttributeArray(a_pos)
        prog.disableAttributeArray(a_nor)
        prog.disableAttributeArray(a_col)
        if c.vao is not None and c.vao.isCreated():
            c.vao.release()
        prog.release()
        c.fbo.release()
        ctx.doneCurrent()
        return img
    except Exception as e:
        LAST_ERROR = "%s: %s" % (type(e).__name__, e)
        try:
            c.release()
            if c.fbo is not None and c.fbo.isBound():
                c.fbo.release()
            ctx.doneCurrent()
        except Exception:
            pass
        disable(LAST_ERROR)
        return None


#: Ce que la dernière image a fait pour masquer les atomes. Lisible dans le diagnostic de la vue :
#: sans cela, « l'orbitale traverse encore les atomes » ne dit pas QUEL chemin a servi, et on
#: corrige à l'aveugle le code qui ne tourne pas chez la personne qui le signale.
LAST_OCC = ["aucun"]


def _draw_occluders_mesh(c, f, occ, M, QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram):
    """Écrit la profondeur des atomes en dessinant de VRAIES SPHÈRES, en profondeur seule."""
    if getattr(c, "occ_mesh_prog", None) is None:
        pr = QOpenGLShaderProgram()
        if not (pr.addShaderFromSourceCode(QOpenGLShader.Vertex, OCC_MESH_VERT)
                and pr.addShaderFromSourceCode(QOpenGLShader.Fragment, OCC_MESH_FRAG)
                and pr.link()):
            raise RuntimeError(_tr("nuanceur de sphères : %s") % pr.log())
        c.occ_mesh_prog = pr
        c.occ_mesh_buf = None
    pr = c.occ_mesh_prog
    pr.bind()
    _set(pr, "mvp", M)
    sommets = spheres_des_atomes(occ)
    if getattr(c, "occ_mesh_buf", None) is None:
        b = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        b.create()
        c.occ_mesh_buf = b
    c.occ_mesh_buf.bind()
    c.occ_mesh_buf.allocate(sommets.tobytes(), int(sommets.nbytes))
    a = _loc(pr, "pos")
    if a is None or int(a) < 0:
        pr.release()
        raise RuntimeError(_tr("attribut « pos » introuvable"))
    pr.enableAttributeArray(a)
    pr.setAttributeBuffer(a, 0x1406, 0, 3, 0)
    f.glDepthMask(True)
    # Mêmes deux verrous que le chemin du panneau : le masque de couleur, et un mélange qui ne peut
    # rien écrire même si un pilote ignorait le masque.
    f.glColorMask(False, False, False, False)
    f.glBlendFunc(0, 1)                                 # GL_ZERO, GL_ONE
    f.glDrawArrays(0x0004, 0, int(len(sommets)))        # GL_TRIANGLES
    f.glColorMask(True, True, True, True)
    try:
        f.glBlendFuncSeparate(0x0302, 0x0303, 1, 0x0303)
    except Exception:
        f.glBlendFunc(0x0302, 0x0303)
    pr.disableAttributeArray(a)
    pr.release()
    LAST_OCC[0] = _tr("sphères en triangles (%d atomes, %d triangles)") % (
        len(occ), len(sommets) // 3)


def _draw_occluders(c, ctx, f, occ, M, QOpenGLBuffer, QOpenGLShader, QOpenGLShaderProgram,
                    w: int, h: int, mvp_np=None):
    """Écrit la profondeur des atomes, sans toucher à la couleur.

    C'est ce qui manquait pour que la surface et la molécule partagent une profondeur. Le chemin
    logiciel n'avait pas le défaut, parce qu'il rastérise tout dans un seul tampon ; le chemin carte
    graphique, lui, ne recevait que les surfaces et son image était ensuite posée PAR-DESSUS la
    molécule déjà peinte.
    """
    from PySide6.QtGui import QVector3D
    # ---- D'ABORD DE VRAIS TRIANGLES, QUI NE DEMANDENT RIEN À PERSONNE.
    #
    # Les deux nuanceurs ci-dessous dessinent un CARRÉ par atome et y peignent un disque. Le premier
    # reconstruit la profondeur de la sphère avec `gl_FragDepth` ; le second, qui sert quand la carte
    # refuse `gl_FragDepth`, ne peut écrire que la profondeur du carré — c'est-à-dire celle du CENTRE
    # de l'atome. Tout lobe passant dans la moitié AVANT de la boule est alors plus proche que ce
    # plan, franchit le test et se dessine par-dessus : l'atome paraît teinté par une orbitale qui
    # est pourtant derrière lui. C'est exactement le défaut qu'on croyait corrigé, et il revient
    # entier dès que `gl_FragDepth` manque — ce qui est courant sur une carte intégrée.
    #
    # Une sphère en triangles n'a besoin d'aucune extension : la carte interpole la profondeur
    # elle-même, comme pour n'importe quelle géométrie. C'est donc le chemin par défaut.
    o_np = np.asarray(occ, float)
    if len(o_np) <= MAX_ATOMES_SPHERES and o_np.shape[1] > 4 and float(o_np[:, 4].max()) > 1e-6:
        try:
            _draw_occluders_mesh(c, f, o_np, M, QOpenGLBuffer, QOpenGLShader,
                                 QOpenGLShaderProgram)
            return
        except Exception as exc:
            LAST_OCC[0] = _tr("sphères refusées (%s) ; repli sur le panneau") % exc
    if c.occ_prog is None:
        # On tente d'abord la sphère ; le disque plat ne sert que si la carte refuse gl_FragDepth.
        for frag, spherique in ((OCC_FRAG_SPHERE, True), (OCC_FRAG, False)):
            pr = QOpenGLShaderProgram()
            if (pr.addShaderFromSourceCode(QOpenGLShader.Vertex, OCC_VERT)
                    and pr.addShaderFromSourceCode(QOpenGLShader.Fragment, frag)
                    and pr.link()):
                c.occ_prog = pr
                c.occ_sphere = spherique
                break
        if c.occ_prog is None:
            raise RuntimeError("nuanceur d'occulteurs : " + pr.log())
    pr = c.occ_prog
    pr.bind()
    _set(pr, "mvp", M)
    _set(pr, "vp", QVector3D(float(max(1, w)), float(max(1, h)), 0.0))
    if c.occ_sphere:
        # VERS L'OBSERVATEUR, dans le repère de la molécule. La profondeur projetée croît le plus vite
        # le long de la troisième ligne de la matrice ; l'opposé de cette direction pointe donc vers
        # l'œil. Lu sur la matrice employée pour ce rendu-ci, il n'y a rien à tenir en accord.
        g = np.asarray(mvp_np, float).reshape(4, 4)[2, :3]
        n = float(np.linalg.norm(g))
        d = (-g / n) if n > 1e-12 else np.array([0.0, 0.0, 1.0])
        _set(pr, "eye", QVector3D(float(d[0]), float(d[1]), float(d[2])))
    o = np.asarray(occ, float)
    n = len(o)
    # Six sommets par atome : le même centre répété, un coin différent à chaque fois.
    xyz = np.ascontiguousarray(np.repeat(o[:, :3], 6, axis=0), np.float32)
    cor = np.ascontiguousarray(np.tile(_CORNERS, (n, 1)), np.float32)
    rad = np.ascontiguousarray(np.repeat(o[:, 3], 6), np.float32)
    # Cinquième colonne : le rayon en ångströms. Absente (ancien appelant), on retombe sur zéro, ce
    # qui redonne exactement le disque plat.
    rm = np.ascontiguousarray(np.repeat(o[:, 4] if o.shape[1] > 4 else np.zeros(n), 6), np.float32)
    if c.occ_pos is None:
        for name in ("occ_pos", "occ_cor", "occ_rad", "occ_radm"):
            b = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
            b.create()
            setattr(c, name, b)
    attrs = []
    for name, data, size in (("pos", xyz, 3), ("corner", cor, 2), ("rad", rad, 1), ("radm", rm, 1)):
        buf = getattr(c, {"pos": "occ_pos", "corner": "occ_cor",
                          "rad": "occ_rad", "radm": "occ_radm"}[name])
        buf.bind()
        buf.allocate(data.tobytes(), int(data.nbytes))
        a = _loc(pr, name)
        if a is None or int(a) < 0:
            # ATTRIBUT OPTIMISÉ HORS DU PROGRAMME. Le nuanceur de repli n'emploie pas le rayon en
            # ångströms : le compilateur le supprime, et la position devient -1. Qt la transmet telle
            # quelle à la carte, où elle ne désigne rien — certains pilotes écrivent alors dans
            # l'attribut 0, c'est-à-dire la position, et il sort une géométrie parasite en forme de
            # quadrilatère. On ne touche pas à ce qui n'existe pas.
            continue
        pr.enableAttributeArray(a)
        pr.setAttributeBuffer(a, 0x1406, 0, size, 0)
        attrs.append(a)
    f.glDepthMask(True)
    # DEUX VERROUS PLUTÔT QU'UN. Le masque de couleur devrait suffire, mais l'image montrait, dans un
    # disque exactement centré sur chaque atome, le canal dominant du lobe en moins : turquoise au
    # milieu d'un lobe rouge (le rouge écrasé, le vert et le bleu intacts), olive au milieu d'un lobe
    # bleu. Un masque partiel est la seule chose qui produise cela. On ajoute donc un mélange qui, lui,
    # ne peut rien écrire quoi qu'il arrive : ZERO × source + UN × destination laisse le tampon
    # inchangé même si le masque était ignoré.
    LAST_OCC[0] = (_tr("panneaux, profondeur de la SURFACE") if c.occ_sphere
                   else _tr("panneaux, profondeur du CENTRE (gl_FragDepth refusé) — "
                            "une orbitale peut traverser la moitié avant d'un atome"))
    f.glColorMask(False, False, False, False)
    f.glBlendFunc(0, 1)                                 # GL_ZERO, GL_ONE : la couleur ne bouge pas
    f.glDrawArrays(0x0004, 0, int(n * 6))               # GL_TRIANGLES
    f.glColorMask(True, True, True, True)
    try:
        f.glBlendFuncSeparate(0x0302, 0x0303, 1, 0x0303)
    except Exception:
        f.glBlendFunc(0x0302, 0x0303)
    for a in attrs:
        pr.disableAttributeArray(a)
    pr.release()


#: Étiquettes de paquet déjà calculées, par tableau de triangles.
_CHUNK_CACHE: dict = {}
_CHUNK_HOLD: dict = {}


def _chunks(tr: np.ndarray, cible: int = 6000) -> np.ndarray:
    """Groupe les triangles en PAQUETS COMPACTS dans l'espace. Une étiquette par triangle.

    Pourquoi pas les composantes connexes, essayées d'abord : elles séparent bien deux lobes disjoints,
    mais un lobe n'est pas convexe. Un rayon qui le traverse peut couper sa surface quatre fois ou
    davantage — paroi arrière du repli lointain, paroi avant, puis celles du repli proche — et dessiner
    « toutes les parois arrière puis toutes les parois avant » ne rend pas cet ordre. Les plaques plus
    sombres qui marbraient les orbitales étaient exactement cela : des zones où le recouvrement était
    mélangé à l'envers.

    Un découpage en paquets compacts règle le cas sans rien supposer de la forme : les paquets sont
    ordonnés par profondeur à chaque image, et à l'intérieur d'un paquet la surface est presque plane,
    donc son propre recouvrement est négligeable. C'est ce que font les moteurs de rendu pour les
    surfaces translucides, et cela ne coûte RIEN par image : les triangles sont rangés une fois pour
    toutes, et il ne reste qu'à trier une centaine de nombres.

    En prime, cela remplace un étiquetage par composantes qui demandait scipy et jusqu'à 250 ms à
    l'arrivée de chaque maillage — l'essentiel du temps d'affichage dont se plaignait l'utilisateur.
    """
    n = len(tr) // 3
    if n <= cible:
        return np.zeros(max(n, 0), np.int32)
    C = tr.reshape(-1, 3, 3).mean(axis=1)
    lo, hi = C.min(axis=0), C.max(axis=0)
    # Une surface ne remplit pas un volume : elle traverse environ k² cellules d'une grille k³. On règle
    # donc k sur la RACINE du nombre de paquets voulus, et non sur la racine cubique.
    k = int(np.clip(round(float(np.sqrt(max(1.0, n / float(cible))))), 2, 24))
    idx = np.clip(((C - lo) / np.maximum(hi - lo, 1e-9) * k).astype(np.int32), 0, k - 1)
    return ((idx[:, 0] * k + idx[:, 1]) * k + idx[:, 2]).astype(np.int32)


def _upload(c, meshes, prog, QOpenGLBuffer):
    """Concatène toutes les surfaces en trois tampons et les envoie à la carte.

    Un seul jeu de tampons pour tous les lobes : c'est la condition pour pouvoir les trier ensemble.
    Les triangles OPAQUES sont repérés à part — ils se dessinent sans tri, profondeur écrite, et n'ont
    donc pas à entrer dans l'ordre de mélange.
    """
    pos, nor, col, opaque = [], [], [], []
    ranges = []                 # (premier sommet, nombre de sommets, opaque ?) pour chaque surface
    hold, n = [], 0
    for ms in meshes:
        tr = np.ascontiguousarray(ms["tris"], np.float32).reshape(-1, 3)
        no = np.ascontiguousarray(ms["normals"], np.float32).reshape(-1, 3)
        if not len(tr):
            continue
        hold += [ms["tris"], ms["normals"]]
        rgb = ms.get("color", (120, 160, 240))
        a = float(int(ms.get("alpha", 245))) / 255.0
        rgba = np.tile(np.array([rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, a], np.float32),
                       (len(tr), 1))
        # UNE PLAGE PAR PAQUET, et non une par surface. Le maillage « positif » d'une orbitale d
        # contient deux lobes opposés : son centre tombe sur le noyau, pile entre les deux, et trier
        # là-dessus ne veut rien dire. Et même lobe par lobe cela ne suffirait pas, car un lobe n'est
        # pas convexe : il se recouvre lui-même.
        # Gardé AVEC le maillage : passer de la version allégée des rotations à la surface complète
        # et revenir ne doit pas refaire ce travail à chaque fois.
        # UN SEUL BLOC PAR SURFACE. Le découpage en paquets servait à ordonner le mélange ; la
        # pré-passe de profondeur rend cet ordre sans objet, et le découpage avec lui.
        pos.append(tr)
        nor.append(no)
        col.append(rgba)
        k = len(tr) // 3
        if a >= 1.0:
            opaque.append(np.arange(n, n + k, dtype=np.uint32))
        ranges.append((n * 3, len(tr), a >= 1.0, tr.mean(axis=0)))
        n += k
    c.release()
    if not pos:
        c.n_tris = 0
        return
    P = np.concatenate(pos)
    Nn = np.concatenate(nor)
    C = np.concatenate(col)
    c.n_tris = n
    c.centroids = P.reshape(-1, 3, 3).mean(axis=1)        # calculés UNE FOIS, pas à chaque image
    c.opaque = np.concatenate(opaque) if opaque else np.zeros(0, np.uint32)
    c.hold = hold
    c.ranges = ranges
    c.base_pos, c.base_nor, c.base_col = P, Nn, C
    c.last_order = None
    for name, data in (("vbo_pos", P), ("vbo_nor", Nn), ("vbo_col", C)):
        b = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        b.create()
        b.bind()
        b.allocate(np.ascontiguousarray(data).tobytes(), int(data.nbytes))
        setattr(c, name, b)


def _depth_order(c, mvp) -> list:
    """Surfaces translucides, de la plus LOINTAINE à la plus proche. Quelques nombres, pas 100 000.

    Le tri portait sur les TRIANGLES : à chaque image, 103 000 centres transformés, un `argsort`, puis
    la recopie et le renvoi à la carte de onze méga-octets de sommets réordonnés. Mesuré chez
    l'utilisateur : 69 ms par image en rotation et 234 ms sur la surface complète, alors que la carte
    dessine ces triangles en moins d'une milliseconde. Le coût était entièrement du côté processeur, et
    exactement proportionnel au nombre de triangles.

    Un lobe est une surface FERMÉE, et deux lobes se touchent à peine : il suffit de les ordonner ENTRE
    EUX, puis de dessiner chacun en deux passes (paroi arrière, paroi avant). Le tri porte alors sur une
    poignée de surfaces, la géométrie ne repart jamais, et il ne reste par image qu'une matrice à poser.
    """
    M = np.asarray(mvp, float).reshape(4, 4)
    out = []
    for first, count, is_op, cen in (c.ranges or []):
        if is_op:
            continue
        z = float(cen @ M[2, :3] + M[2, 3])
        w = float(cen @ M[3, :3] + M[3, 3])
        out.append((z / w if abs(w) > 1e-9 else z, int(first), int(count)))
    out.sort(key=lambda s: -s[0])          # z croît en s'éloignant : décroissant = du fond vers l'avant
    return [(f, n) for _z, f, n in out]


def _arrange(c, mvp) -> dict:
    """Plan de dessin : les plages opaques, puis les translucides du fond vers l'avant.

    Ne touche à AUCUN tampon. C'est tout l'enjeu : les positions, les normales et les couleurs sont
    envoyées une seule fois, à l'arrivée de la surface, et plus jamais ensuite. Une rotation ne coûte
    donc qu'une matrice et quelques comparaisons.
    """
    opaque = [(int(f), int(n)) for f, n, is_op, _cen in (c.ranges or []) if is_op]
    blend = _depth_order(c, mvp)
    c.n_drawn = sum(n for _f, n in opaque) + sum(n for _f, n in blend)
    return {"opaque": opaque, "blend": blend}

