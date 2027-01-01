"""Le comportement du chat : où il va, ce qu'il fait, et ce à quoi il réagit.

POURQUOI CE MODULE NE CONNAÎT PAS QT
------------------------------------
Tout ce qui suit est du calcul : des positions, des durées, des transitions d'état. Rien n'y
dessine et rien n'y ouvre de fenêtre. C'est délibéré — un comportement mêlé au dessin ne
s'éprouve qu'à l'œil, donc ne s'éprouve pas : il faudrait regarder l'écran pendant dix minutes
pour voir si le chat finit par dormir. Séparé, il se fait avancer de mille secondes en une
milliseconde, et l'on vérifie qu'il a bien dormi, grimpé, et qu'il n'est jamais sorti de l'écran.

CE QUI FAIT QU'UN CHAT N'EST PAS UN ÉCONOMISEUR D'ÉCRAN
-------------------------------------------------------
Trois choses, et aucune n'est le nombre de poses :

1. **Il ne fait pas deux fois de suite la même chose.** Un tirage indépendant à chaque
   transition ramène la même activité une fois sur N, et cela se remarque immédiatement. Le
   tirage exclut donc ce qui vient d'être fait.
2. **Ses gestes ont des durées inégales.** Se lécher trois secondes puis marcher trois secondes
   puis dormir trois secondes donne une horloge, pas un animal. Chaque activité a sa propre
   plage de durée, et le sommeil dure bien plus longtemps que le reste.
3. **Il réagit.** C'est le plus important, et c'est ce qui le relie au logiciel : quand une
   molécule est dessinée ou qu'un résultat s'affiche, `regarder()` lui dit OÙ, et il lève la
   tête dans cette direction avant de reprendre ce qu'il faisait.

LA GRIMPE
---------
C'est une SÉQUENCE et non un état : rejoindre le bord, monter, traverser le haut de l'écran la
tête en bas, lâcher, tomber, atterrir. Chaque étape a sa pose. Une séquence est nécessaire parce
que ces étapes ne peuvent pas s'enchaîner au hasard — on ne tombe pas avant d'avoir grimpé — et
parce qu'elle doit pouvoir être interrompue proprement si l'on attrape le chat en plein vol.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

#: Vitesses, en pixels par seconde.
V_MARCHE = 42.0
V_COURSE = 150.0
V_GRIMPE = 55.0
V_PLAFOND = 38.0
#: Pesanteur de la chute, en pixels par seconde carrée. Volontairement plus faible que la vraie
#: (≈ 3 700 px/s² sur un écran ordinaire) : à l'échelle de l'écran, la vraie pesanteur fait
#: disparaître le chat en trois images et l'on ne voit rien tomber.
PESANTEUR = 900.0
V_CHUTE_MAX = 520.0

#: La caresse. On la reconnaît à une agitation du curseur SUR le corps du chat : il faut du
#: mouvement, et du mouvement qui change de sens. Un curseur qui traverse le chat en ligne
#: droite n'est pas une caresse, c'est quelqu'un qui va ailleurs.
CARESSE_SEUIL = 260.0          # pixels d'agitation cumulée avant que ça compte
CARESSE_OUBLI = 2.2            # secondes : l'agitation s'oublie à cette vitesse
CARESSE_DUREE = (2.5, 5.0)

#: Durées des activités au repos, en secondes : (minimum, maximum). Elles sont INÉGALES, et
#: c'est le point — voir l'en-tête du module.
DUREES = {
    "assis": (3.0, 9.0),
    "debout": (0.8, 2.0),
    "toilette": (4.0, 11.0),
    "etire": (1.2, 2.2),
    "dort": (14.0, 32.0),
    "boule": (16.0, 38.0),
    "regarde": (1.6, 3.2),
    "miaule": (0.9, 1.6),
    "affut": (1.0, 2.5),
    "atterrit": (0.25, 0.35),
    "caresse": CARESSE_DUREE,
    "saut": (0.45, 0.65),
}

#: Activités que le chat peut choisir tout seul quand il ne fait rien de particulier, avec leur
#: poids. Dormir est rare à choisir mais long à faire : c'est ce qui donne un chat qui dort la
#: moitié du temps sans qu'on ait l'impression qu'il ne fait que ça.
#: Un vrai chat dort seize heures par jour, et une simulation fidèle donnait 57 % de sommeil sur
#: quinze minutes. C'est juste et c'est ennuyeux : ce chat-là est une présence à l'écran, pas une
#: étude d'éthologie. Les durées de sommeil ont donc été raccourcies et les poids de déplacement
#: relevés, pour arriver autour de 25 % de sommeil et plus de la moitié du temps en mouvement.
REPOS = [("assis", 3.5), ("toilette", 2.5), ("debout", 1.5), ("marche", 7.0),
         ("course", 2.0), ("dort", 0.9), ("boule", 0.8), ("etire", 1.2), ("affut", 1.4)]


@dataclass
class Monde:
    """Ce que le cerveau sait de l'extérieur. Tout en pixels d'écran."""

    x: float = 0.0
    y: float = 0.0
    largeur: float = 1280.0
    hauteur: float = 800.0
    curseur: Tuple[float, float] = (0.0, 0.0)
    taille: int = 80
    #: Rectangles des boutons de l'application, en coordonnées d'écran : (x, y, largeur,
    #: hauteur). Le chat s'en sert pour aller dormir DESSUS, ce qui en bloque l'accès — c'est
    #: une nuisance voulue, et elle n'a de sens que si les rectangles sont ceux des vrais
    #: boutons. La liste peut être vide : il dort alors où il se trouve.
    boutons: List[Tuple[float, float, float, float]] = field(default_factory=list)

    @property
    def sol(self) -> float:
        """Ordonnée du COIN HAUT-GAUCHE d'un chat posé au sol."""
        return self.y + self.hauteur - self.taille

    @property
    def plafond(self) -> float:
        return self.y

    @property
    def gauche(self) -> float:
        return self.x

    @property
    def droite(self) -> float:
        return self.x + self.largeur - self.taille


@dataclass
class Cerveau:
    """L'état du chat et son évolution dans le temps."""

    mode: str = "bas"                    # « bas » : il vit en bas de l'écran ; « libre » : partout
    etat: str = "assis"
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    miroir: bool = False                 # True : tourné vers la gauche
    regard: Tuple[float, float] = (0.0, 0.0)
    reste: float = 2.0                   # secondes avant de changer d'activité
    cible_x: Optional[float] = None
    interet: Optional[Tuple[float, float]] = None
    interet_reste: float = 0.0
    sequence: List[str] = field(default_factory=list)
    porte: bool = False
    chasse: bool = False
    agitation: float = 0.0              # cumul du frottement du curseur sur le corps
    cible_y: Optional[float] = None     # seulement en mode libre
    apres_le_trajet: str = ""           # activité à prendre en ARRIVANT, et non au bout du temps
    _etape_chasse: str = ""
    _feinte_sens: float = 1.0
    _saut_h: float = 50.0
    _saut_d: float = 0.5
    _saut_t: float = 0.0
    _rng: random.Random = field(default_factory=random.Random)
    _depuis_grimpe: float = 0.0
    _dernier: str = ""

    # ------------------------------------------------------------------ extérieur
    def regarder(self, px: float, py: float, duree: float = 2.4):
        """« Quelque chose se passe là. » Appelé par le logiciel, pas par le chat.

        C'est le fil qui relie l'animal à l'application : une molécule dessinée, un résultat qui
        s'affiche, une fenêtre qui s'ouvre. Le chat lève la tête dans cette direction, et
        reprend ensuite ce qu'il faisait — il ne se déplace pas, sinon la moindre action du
        chercheur le ferait courir à travers l'écran.
        """
        if self.porte:
            return
        self.interet = (float(px), float(py))
        self.interet_reste = float(duree)
        if self.etat in ("dort", "boule"):
            self._changer("etire", 1.4)          # on se réveille avant de regarder
        elif self.etat in ("assis", "debout", "toilette", "marche"):
            self._changer("regarde", duree)

    def frotter(self, dx: float, dy: float, dt: float):
        """Le curseur bouge SUR le corps du chat. Appelé par la fenêtre, à chaque mouvement.

        On cumule le chemin parcouru et on l'oublie avec le temps : caresser est un geste
        SOUTENU, et un simple passage de souris ne doit pas déclencher de ronronnement. Le seuil
        est atteint en une seconde environ de va-et-vient franc, et jamais par une traversée en
        ligne droite, qui n'a pas le temps d'accumuler assez avant de sortir du corps.
        """
        if self.porte:
            return
        self.agitation += math.hypot(dx, dy)
        if self.agitation >= CARESSE_SEUIL and self.etat not in ("caresse", "tombe", "grimpe",
                                                                 "accroche"):
            self.agitation = 0.0
            self._changer("caresse", self._duree("caresse"))

    def prendre(self):
        """Soulevé par la nuque : tout s'arrête."""
        self.porte = True
        self.sequence = []
        self.vx = self.vy = 0.0
        self.etat = "porte"

    def poser(self, monde: "Monde"):
        """Reposé : il tombe s'il est en l'air, sinon il se rassoit."""
        self.porte = False
        if self.y < monde.sol - 2.0:
            self._changer("tombe", 9.9)
            self.vy = 0.0
        else:
            self.y = monde.sol
            self._changer("atterrit", self._duree("atterrit"))

    # ------------------------------------------------------------------ horloge
    def avancer(self, dt: float, monde: Monde):
        """Fait vivre le chat pendant `dt` secondes."""
        dt = max(0.0, min(0.25, float(dt)))      # un bond de temps ne doit pas le téléporter
        if self.porte:
            self.regard = (0.0, 0.2)
            return
        self._suivre_l_interet(dt, monde)
        # L'agitation s'oublie : sans cela, deux passages de souris séparés d'une minute
        # finiraient par s'additionner et le chat se mettrait à ronronner tout seul.
        self.agitation = max(0.0, self.agitation - CARESSE_SEUIL * dt / CARESSE_OUBLI)
        self.reste -= dt
        # LA CHASSE A LA MAIN ENTIÈRE, sinon deux pilotes se disputent l'état.
        #
        # Premier essai : `_chasser` choisissait l'étape suivante, puis `_decider` s'exécutait
        # quand même et remplaçait tout par « assis ». Le chat avait donc une étape de chasse
        # en cours et une pose de repos : il restait assis pendant que son automate courait.
        # Un état ne peut avoir qu'un seul maître à la fois.
        if self.chasse and not self.sequence:
            self._chasser(dt, monde)
            self._borner(monde)
            return
        if self.etat == "tombe":
            self._chuter(dt, monde)
        elif self.etat == "grimpe":
            self._monter(dt, monde)
        elif self.etat == "accroche":
            self._traverser_le_plafond(dt, monde)
        elif self.etat in ("marche", "course"):
            self._aller(dt, monde)
        if self.reste <= 0.0 and self.etat not in ("tombe", "grimpe", "accroche"):
            self._decider(monde)
        self._borner(monde)

    # ------------------------------------------------------------------ dedans
    def _duree(self, etat: str) -> float:
        lo, hi = DUREES.get(etat, (2.0, 5.0))
        return self._rng.uniform(lo, hi)

    def _changer(self, etat: str, reste: float):
        self._dernier = self.etat
        self.etat = etat
        self.reste = reste

    def _suivre_l_interet(self, dt: float, monde: Monde):
        """Oriente le regard vers le point d'intérêt, puis le laisse retomber."""
        if self.interet_reste > 0.0:
            self.interet_reste -= dt
            cx = self.x + monde.taille / 2.0
            cy = self.y + monde.taille / 2.0
            dx, dy = self.interet[0] - cx, self.interet[1] - cy
            n = math.hypot(dx, dy) or 1.0
            self.regard = (max(-1.0, min(1.0, dx / n)), max(-1.0, min(1.0, dy / n)))
            # Il se TOURNE vers ce qu'il regarde : un chat qui fixe quelque chose derrière lui,
            # la tête à l'envers, est une image d'épouvante et non de curiosité.
            if abs(dx) > monde.taille * 0.6:
                self.miroir = dx < 0
        else:
            self.interet = None
            self.regard = (self.regard[0] * 0.9, self.regard[1] * 0.9)

    def _decider(self, monde: Monde):
        """Choisit la prochaine activité. N'est jamais appelé pendant une séquence en cours."""
        if self.sequence:
            self._etape_suivante(monde)
            return
        if self.chasse:
            self._etape_chasse_suivante(abs(monde.curseur[0] - self.x), monde)
            return
        # Grimper : rare, et jamais deux fois coup sur coup. Le compteur garantit un long
        # moment au sol entre deux escalades, sans quoi le chat passerait sa vie au plafond.
        self._depuis_grimpe += self.reste if self.reste > 0 else 0.0
        # LA GRIMPE VAUT POUR LES DEUX MODES. Elle était réservée au mode « bas », où elle est
        # la seule façon de quitter le sol ; mais c'est justement en mode libre qu'un chat
        # accroché au plafond a le plus de sens, puisqu'il y va déjà de son propre chef.
        if self._depuis_grimpe > 45.0 and self._rng.random() < 0.18:
            self._depuis_grimpe = 0.0
            self._lancer_la_grimpe(monde)
            return
        choix = [(e, w) for e, w in REPOS if e != self._dernier]
        total = sum(w for _e, w in choix)
        r = self._rng.uniform(0.0, total)
        for e, w in choix:
            r -= w
            if r <= 0:
                break
        if e in ("dort", "boule") and monde.boutons and self._rng.random() < 0.45:
            self._aller_dormir_sur_un_bouton(e, monde)
            return
        if e in ("marche", "course"):
            self._viser_au_hasard(monde)
            self._changer(e, 30.0)               # le trajet finit en ARRIVANT, pas au temps
        else:
            self._changer(e, self._duree(e))
        self._depuis_grimpe += 1.0

    def _viser_au_hasard(self, monde: Monde):
        """Choisit où aller. En mode libre, la destination a aussi une hauteur."""
        self.cible_x = self._rng.uniform(monde.gauche, monde.droite)
        self.cible_y = (self._rng.uniform(monde.plafond, monde.sol)
                        if self.mode == "libre" else None)
        self.miroir = self.cible_x < self.x
        self.apres_le_trajet = ""

    def _aller_dormir_sur_un_bouton(self, comment: str, monde: Monde):
        """Va se rouler en boule SUR un bouton, ce qui en bloque l'accès.

        C'est une nuisance voulue — c'est même tout le sel de la chose — mais elle n'a de sens
        que si le chat dort sur un VRAI bouton. D'où les rectangles fournis par la fenêtre
        plutôt qu'une position au hasard : un chat endormi à côté du bouton ne bloque rien et
        ne fait rire personne.

        En mode « bas », il reste au sol : il ne va que vers les boutons qu'il peut atteindre
        en marchant, c'est-à-dire ceux dont la hauteur est proche de la sienne. Sans ce filtre,
        il partirait se coucher dans le vide au milieu de l'écran.
        """
        candidats = list(monde.boutons)
        if self.mode == "bas":
            candidats = [b for b in candidats if abs(b[1] - monde.sol) < monde.taille * 1.6]
        if not candidats:
            self._changer(comment, self._duree(comment))
            return
        bx, by, bw, bh = self._rng.choice(candidats)
        self.cible_x = max(monde.gauche, min(monde.droite, bx + bw / 2.0 - monde.taille / 2.0))
        self.cible_y = (max(monde.plafond, min(monde.sol, by + bh / 2.0 - monde.taille / 2.0))
                        if self.mode == "libre" else None)
        self.miroir = self.cible_x < self.x
        self.apres_le_trajet = comment
        self._changer("marche", 30.0)

    # ------------------------------------------------------------------ déplacements
    def _aller(self, dt: float, monde: Monde):
        """Va vers la cible. En mode libre, la cible a DEUX coordonnées.

        Un chat ne vole pas, et pourtant le mode libre demande qu'il aille partout, y compris
        de haut en bas. Le parti pris est assumé : en mode libre il se déplace dans les deux
        axes, et la pose devient « grimpe » dès que le déplacement est surtout vertical — ce
        qui le fait lire comme un chat qui escalade quelque chose d'invisible plutôt que comme
        un chat qui lévite.
        """
        if self.cible_x is None and self.cible_y is None:
            self._arriver()
            return
        v = V_COURSE if self.etat == "course" else V_MARCHE
        dx = (self.cible_x - self.x) if self.cible_x is not None else 0.0
        dy = (self.cible_y - self.y) if self.cible_y is not None else 0.0
        dist = math.hypot(dx, dy)
        if dist <= v * dt or dist < 0.5:
            if self.cible_x is not None:
                self.x = self.cible_x
            if self.cible_y is not None:
                self.y = self.cible_y
            self.cible_x = self.cible_y = None
            self._arriver()
            return
        self.x += v * dt * dx / dist
        self.y += v * dt * dy / dist
        if abs(dx) > 1.0:
            self.miroir = dx < 0

    def _arriver(self):
        """Ce qu'on fait UNE FOIS ARRIVÉ. C'est là que « va dormir sur ce bouton » se termine."""
        suite = self.apres_le_trajet or "assis"
        self.apres_le_trajet = ""
        self._changer(suite, self._duree(suite))

    #: Les sauts de la chasse : (hauteur en pixels, durée en secondes). Ils sont VARIÉS, et
    #: c'est ce qui distingue un chat qui joue d'un automate : le petit bond sur place, le saut
    #: franc, et le grand saut rare qui va chercher le curseur loin au-dessus.
    SAUTS = ((38.0, 0.42), (62.0, 0.55), (95.0, 0.72), (26.0, 0.34))

    def _chasser(self, dt: float, monde: Monde):
        """La chasse au curseur : guetter, feinter, courir, bondir.

        POURQUOI UNE SUITE D'ÉTAPES ET NON UNE POURSUITE
        -------------------------------------------------
        Un chat qui va droit sur le curseur à vitesse constante est un curseur qui en suit un
        autre : on le regarde trois secondes et on éteint. Ce qui rend la chasse amusante est
        qu'elle est FAITE DE PAUSES — il s'accroupit, il attend, il fait un faux départ, puis
        il détale d'un coup. La feinte est le détail qui fait tout : c'est un départ vif dans
        la MAUVAISE direction, aussitôt arrêté, et elle donne l'impression d'une décision.
        """
        cx = monde.curseur[0] - monde.taille / 2.0
        d = cx - self.x
        self.regard = (0.0 if abs(d) < 6 else (1.0 if d > 0 else -1.0), 0.25)
        if self._etape_chasse == "saut":
            self._bondir(dt, monde)
            return
        if self.reste > 0.0:
            if self._etape_chasse == "course":
                pas = min(V_COURSE * dt, abs(d))
                self.x += math.copysign(pas, d) if abs(d) > 2.0 else 0.0
                self.miroir = d < 0
            elif self._etape_chasse == "feinte":
                self.x += math.copysign(V_COURSE * 0.55 * dt, self._feinte_sens)
            return
        self._etape_chasse_suivante(abs(d), monde)

    def _etape_chasse_suivante(self, ecart: float, monde: Monde):
        """Choisit l'étape suivante de la chasse."""
        precedent = self._etape_chasse
        if precedent in ("saut", "feinte"):
            self._etape_chasse = "affut"
            self.etat = "affut"
            self.reste = self._rng.uniform(0.35, 0.9)
            return
        if precedent == "affut" and ecart < monde.taille * 1.4 and self._rng.random() < 0.7:
            self._lancer_un_saut()
            return
        if precedent == "affut" and self._rng.random() < 0.3:
            # LA FEINTE : un départ vif du MAUVAIS côté, aussitôt arrêté.
            self._etape_chasse = "feinte"
            self.etat = "course"
            self._feinte_sens = -1.0 if (monde.curseur[0] - self.x) > 0 else 1.0
            self.miroir = self._feinte_sens < 0
            self.reste = self._rng.uniform(0.12, 0.26)
            return
        if precedent == "course":
            self._etape_chasse = "affut"
            self.etat = "affut"
            self.reste = self._rng.uniform(0.3, 0.8)
            return
        self._etape_chasse = "course"
        self.etat = "course"
        self.reste = self._rng.uniform(0.5, 1.4)

    def _lancer_un_saut(self):
        self._etape_chasse = "saut"
        self.etat = "saut"
        self._saut_h, self._saut_d = self._rng.choice(self.SAUTS)
        self._saut_t = 0.0
        self.reste = self._saut_d

    def _bondir(self, dt: float, monde: Monde):
        """Le saut : une parabole au-dessus du sol, vers le curseur.

        La hauteur suit `4·h·u·(1−u)` avec `u` la fraction du saut écoulée : c'est la parabole
        qui vaut 0 aux deux bouts et `h` au milieu. Écrite ainsi, elle ne dépend pas de la
        pesanteur et l'on choisit directement la hauteur et la durée — donc la VARIÉTÉ des
        sauts, qui est ce qu'on veut régler.
        """
        self._saut_t += dt
        u = min(1.0, self._saut_t / max(0.01, self._saut_d))
        cx = monde.curseur[0] - monde.taille / 2.0
        d = cx - self.x
        self.x += math.copysign(min(V_COURSE * 1.25 * dt, abs(d)), d) if abs(d) > 2.0 else 0.0
        self.miroir = d < 0
        self.y = monde.sol - 4.0 * self._saut_h * u * (1.0 - u)
        if u >= 1.0:
            self.y = monde.sol
            self._etape_chasse = "atterrit"
            self.etat = "atterrit"
            self.reste = self._duree("atterrit")

    # ------------------------------------------------------------------ la grimpe
    def _lancer_la_grimpe(self, monde: Monde):
        """Prépare la séquence complète : bord, montée, plafond, lâcher, chute, atterrissage."""
        bord = monde.gauche if self._rng.random() < 0.5 else monde.droite
        self.cible_x = bord
        # On rejoint le SOL avant de monter, même en mode libre : une escalade qui commence à
        # mi-hauteur ne se lit pas comme une escalade.
        self.cible_y = monde.sol if self.mode == "libre" else None
        self.apres_le_trajet = ""
        self.miroir = bord < self.x
        self.sequence = ["grimpe", "accroche", "tombe", "atterrit"]
        self._changer("marche", 30.0)

    def _etape_suivante(self, monde: Monde):
        etape = self.sequence.pop(0)
        if etape == "grimpe":
            self._changer("grimpe", 30.0)
        elif etape == "accroche":
            self.y = monde.plafond
            # Il traverse vers l'AUTRE bord : partir du bord gauche pour y revenir ne montrerait
            # rien. La distance parcourue fait tout l'intérêt du moment.
            self.cible_x = monde.droite if self.x <= (monde.gauche + monde.droite) / 2 else monde.gauche
            self.miroir = self.cible_x < self.x
            self._changer("accroche", 60.0)
        elif etape == "tombe":
            self.vy = 0.0
            self._changer("tombe", 30.0)
        elif etape == "atterrit":
            self._changer("atterrit", self._duree("atterrit"))

    def _monter(self, dt: float, monde: Monde):
        self.y -= V_GRIMPE * dt
        if self.y <= monde.plafond:
            self.y = monde.plafond
            self.reste = 0.0
            self._etape_suivante(monde)

    def _traverser_le_plafond(self, dt: float, monde: Monde):
        if self.cible_x is None:
            self.reste = 0.0
            self._etape_suivante(monde)
            return
        d = self.cible_x - self.x
        if abs(d) <= V_PLAFOND * dt:
            self.x = self.cible_x
            self.cible_x = None
            self._etape_suivante(monde)
            return
        self.x += math.copysign(V_PLAFOND * dt, d)
        self.miroir = d < 0

    def _chuter(self, dt: float, monde: Monde):
        self.vy = min(V_CHUTE_MAX, self.vy + PESANTEUR * dt)
        self.y += self.vy * dt
        if self.y >= monde.sol:
            self.y = monde.sol
            self.vy = 0.0
            if self.sequence:
                self._etape_suivante(monde)
            else:
                self._changer("atterrit", self._duree("atterrit"))

    def _borner(self, monde: Monde):
        """Le chat ne sort JAMAIS de l'écran.

        En mode « bas » il reste collé au sol, SAUF pendant la grimpe : c'est tout l'intérêt de
        la séquence, et un bornage appliqué sans exception la rendrait impossible — le chat
        serait reposé au sol à chaque image de sa montée.
        """
        self.x = max(monde.gauche, min(monde.droite, self.x))
        self.y = max(monde.plafond, min(monde.sol, self.y))
        if self.mode == "bas" and self.etat not in ("grimpe", "accroche", "tombe", "saut"):
            self.y = monde.sol

    # ------------------------------------------------------------------ rendu
    def pose(self) -> str:
        """La pose à dessiner pour l'état courant."""
        if self.etat in ("marche", "course") and self.cible_y is not None:
            dy = abs(self.cible_y - self.y)
            dx = abs((self.cible_x - self.x) if self.cible_x is not None else 0.0)
            if dy > dx * 1.3:
                return "grimpe"
        return self.etat
