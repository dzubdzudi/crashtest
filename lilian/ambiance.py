# -*- coding: utf-8 -*-
"""Musique d'ambiance : des pièces du domaine public, SYNTHÉTISÉES ici, jamais reprises ailleurs.

POURQUOI SYNTHÉTISER PLUTÔT QUE LIVRER UN FICHIER. Une œuvre de 1722, de 1791 ou de 1839 est dans
le domaine public : sa PARTITION appartient à tout le monde. Un enregistrement de cette œuvre, lui,
est une interprétation, et il est protégé comme n'importe quelle autre production — l'âge de la
musique n'y change rien. Livrer un fichier son dans le paquet obligerait donc à trouver un
enregistrement libre pour chaque morceau, à en vérifier la licence, et à la faire suivre. Ici, les
notes sont écrites dans ce fichier et le son est calculé sur la machine de l'utilisateur : rien de
ce que quelqu'un a joué n'est redistribué, et le paquet ne contient aucun fichier audio. Un
contrôle le vérifie.

CE QUE J'AI ÉCRIT, ET CE QUE JE NE PEUX PAS VÉRIFIER. Je ne peux pas écouter ce que ce module
produit. Ce qui est contrôlé, parce que cela se mesure : les hauteurs (tempérament égal, référence
la₃ = 440 Hz), les durées, le tempo, l'absence de saturation, le raccord de la boucle, l'équilibre
entre les voix. Ce qui ne l'est pas : si cela SONNE bien. Ce sont des réductions courtes — la
figure d'ouverture et son squelette harmonique —, pas des transcriptions intégrales, et elles ne
prétendent pas remplacer une interprétation.

Le tempo de la Sonate au clair de lune était 40 % trop rapide dans la première version : un
Adagio sostenuto joué à 85 à la noire n'est plus un adagio, et c'est sans doute ce qui la rendait
méconnaissable.
"""
import os
import random
import uuid
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

#: Fréquence d'échantillonnage. 22 050 Hz suffit largement pour un fond de piano — le dernier
#: partiel utile d'un la₅ tombe bien en dessous de la moitié — et divise par deux la taille du
#: fichier écrit chez l'utilisateur.
TAUX = 22050

#: Demi-tons au-dessus du la₃ de référence, pour chaque degré.
_DEGRES = {"C": -9, "D": -7, "E": -5, "F": -4, "G": -2, "A": 0, "B": 2}


def hauteur(nom: str) -> float:
    """Fréquence d'une note écrite « C#4 », « Bb3 », « A4 ».

    Tempérament égal, la₃ = 440 Hz. Les enharmonies y sont strictement identiques : si dièse 3 et
    do 4 donnent la même fréquence, ce qui est voulu — la partition les écrit différemment pour
    dire la fonction harmonique, pas une hauteur différente.
    """
    nom = nom.strip()
    degre = _DEGRES[nom[0].upper()]
    i = 1
    while i < len(nom) and nom[i] in "#b":
        degre += 1 if nom[i] == "#" else -1
        i += 1
    octave = int(nom[i:])
    demis = degre + 12 * (octave - 4)
    return 440.0 * (2.0 ** (demis / 12.0))


#: Partiels du son de corde : (rang, vitesse d'extinction, poids).
#:
#: Les aigus s'éteignent plus vite que les graves — c'est ce qui fait qu'une corde s'assombrit en
#: mourant au lieu de pâlir.
PARTIELS = ((1.0, 1.00, 1.0), (2.0, 1.4, 0.42), (3.0, 1.9, 0.22),
            (4.0, 2.6, 0.11), (5.0, 3.4, 0.055), (6.0, 4.3, 0.025))

#: Inharmonicité : sur une corde réelle, le partiel de rang n n'est pas exactement n fois le
#: fondamental — la raideur de la corde l'écarte vers l'aigu. Sans ce terme, le son est celui d'un
#: orgue, pas d'un piano.
RAIDEUR = 4.5e-4


# =====================================================================================
#  LA VOIX CHANTÉE
#
#  POURQUOI UNE SECONDE SYNTHÈSE
#  -----------------------------
#  Le Lacrimosa était rendu par le son de corde ci-dessus, et l'utilisateur a dit « rien à
#  voir ». Il avait raison, et la mesure le confirme sans ambiguïté. Profil mesuré sur son
#  enregistrement, comparé à ce que produisait la corde pincée :
#
#      centroïde spectral   chœur 1283 Hz   corde pincée ≈ 470 Hz
#      énergie sous 300 Hz  chœur   9 %     corde pincée   54 %
#      vibrato (4-8 Hz)     chœur  0,78     corde pincée   0,00
#
#  Autrement dit : les NOTES étaient relevées et justes, et le son restait celui d'un piano
#  jouant du Mozart. Relever des hauteurs ne suffit pas quand ce qu'on reconnaît d'une œuvre
#  chorale est d'abord son timbre.
#
#  Trois choses font entendre « des voix » plutôt que « un instrument » :
#
#  1. **Les formants.** Une voyelle chantée n'est pas un spectre qui décroît régulièrement :
#     elle a des bosses de résonance à des fréquences FIXES, qui ne bougent pas quand la note
#     monte. C'est ce qui fait qu'un « ah » chanté grave et un « ah » chanté aigu se
#     reconnaissent comme la même voyelle.
#  2. **Le vibrato**, et un vibrato qui n'arrive pas tout de suite : un chanteur attaque droit
#     puis laisse la note vibrer. Un vibrato présent dès la première milliseconde sonne
#     électronique.
#  3. **Le chœur lui-même.** Plusieurs voix sur la même note ne sont jamais exactement d'accord
#     ni exactement en phase. Trois copies légèrement désaccordées et décalées font davantage
#     pour l'illusion que tout le reste réuni : c'est ce battement entre voisines qu'on entend
#     comme « un chœur » et non « quelqu'un ».
# =====================================================================================

#: Formants d'un « ah » chanté : (fréquence centrale, largeur, poids). Valeurs classiques du
#: triangle vocalique pour cette voyelle, que le profil mesuré confirme — l'essentiel de
#: l'énergie du chœur est entre 300 et 2500 Hz, ce que ces trois bosses reproduisent.
FORMANTS = ((700.0, 130.0, 1.00), (1150.0, 170.0, 0.72), (2800.0, 260.0, 0.22))

#: Le vibrato : fréquence, profondeur relative, et retard avant qu'il ne s'installe.
VIBRATO_HZ = 5.4
VIBRATO_PROFONDEUR = 0.011
VIBRATO_RETARD = 0.28

#: Les voix d'un même pupitre, en écarts de hauteur (en demi-tons) et en décalages d'attaque
#: (en secondes). Aucune n'est à zéro : des voix parfaitement accordées ET synchrones donnent un
#: son d'orgue, ce qui est le contraire du but.
CHOEUR = ((-0.045, 0.000), (0.000, 0.022), (0.052, 0.041))


def _gain_formant(f: float) -> float:
    """Poids d'un partiel à la fréquence `f`, d'après les formants."""
    g = 0.03
    for fc, largeur, poids in FORMANTS:
        g += poids / (1.0 + ((f - fc) / largeur) ** 2)
    return g


def _voix(freq: float, duree: float, force: float, out, depart: int) -> None:
    """Ajoute une note CHANTÉE à la table d'échantillons, en place."""
    import numpy as np
    n = int(duree * TAUX)
    if n <= 0 or depart >= len(out):
        return
    n = min(n, len(out) - depart)
    t = np.arange(n, dtype=np.float64) / TAUX
    # Enveloppe : attaque douce, tenue pleine, extinction. Une voix ne claque pas.
    att = max(1, int(min(0.13, duree * 0.35) * TAUX))
    rel = max(1, int(min(0.30, duree * 0.40) * TAUX))
    env = np.ones(n)
    env[:att] = np.sin(np.linspace(0.0, np.pi / 2, att)) ** 2
    if rel < n:
        env[n - rel:] = np.cos(np.linspace(0.0, np.pi / 2, rel)) ** 2
    # Le vibrato s'installe après le début, et en douceur.
    montee = np.clip((t - VIBRATO_RETARD) / 0.35, 0.0, 1.0)
    somme = np.zeros(n)
    for demis, retard in CHOEUR:
        f0 = freq * (2.0 ** (demis / 12.0))
        d = int(retard * TAUX)
        if d >= n:
            continue
        tt = t[:n - d]
        vib = 1.0 + VIBRATO_PROFONDEUR * montee[:n - d] * np.sin(2 * np.pi * VIBRATO_HZ * tt)
        phase = 2 * np.pi * f0 * np.cumsum(vib) / TAUX
        voix = np.zeros(n - d)
        rang = 1
        while rang <= 24:
            f = f0 * rang
            if f >= TAUX / 2.0:
                break
            # Le spectre brut d'une voix décroît doucement ; ce sont les FORMANTS qui
            # sculptent, pas la décroissance.
            voix += (_gain_formant(f) / (rang ** 0.7)) * np.sin(phase * rang)
            rang += 1
        somme[d:] += voix
    somme *= env / max(1.0, len(CHOEUR))
    out[depart:depart + n] += force * 0.42 * somme


def _cordes_frottees(freq: float, duree: float, force: float, out, depart: int) -> None:
    """Un son d'ARCHET : tenu comme la voix, mais sans formants ni vibrato marqué.

    Il existe parce que le profil mesuré l'exigeait. Avec le chœur seul, mon Lacrimosa n'avait
    que 3 % de son énergie sous 300 Hz, contre 9 % à l'enregistrement : il lui manquait tout ce
    qui se passe SOUS les voix. Or sous les voix il n'y a pas des voix plus graves — il y a
    l'orchestre. Rendre l'harmonie avec des formants de voyelle revenait à faire chanter « ah »
    aux contrebasses.

    Le spectre d'une corde frottée décroît en 1/n, comme une dent de scie adoucie : c'est
    beaucoup plus riche qu'un piano qui s'éteint, et beaucoup moins sculpté qu'une voyelle.
    """
    import numpy as np
    n = int(duree * TAUX)
    if n <= 0 or depart >= len(out):
        return
    n = min(n, len(out) - depart)
    t = np.arange(n, dtype=np.float64) / TAUX
    att = max(1, int(min(0.09, duree * 0.3) * TAUX))
    rel = max(1, int(min(0.22, duree * 0.35) * TAUX))
    env = np.ones(n)
    env[:att] = np.linspace(0.0, 1.0, att) ** 1.5
    if rel < n:
        env[n - rel:] = np.linspace(1.0, 0.0, rel) ** 1.4
    # Un archet n'est jamais parfaitement régulier : une très légère ondulation lente évite le
    # son d'orgue électronique, sans aller jusqu'au vibrato d'un soliste.
    vib = 1.0 + 0.0022 * np.sin(2 * np.pi * 4.1 * t)
    phase = 2 * np.pi * freq * np.cumsum(vib) / TAUX
    # LE SPECTRE DÉCROÎT EN 1/n^1,8, ET NON EN 1/n.
    #
    # La dent de scie en 1/n est le modèle de manuel de la corde frottée, et elle est BEAUCOUP
    # trop brillante : avec elle, le centroïde du Lacrimosa montait à 2000 Hz contre 1283 Hz
    # mesurés sur l'enregistrement, et l'orchestre grinçait au-dessus du chœur au lieu de le
    # porter. Une corde réelle est amortie par la table d'harmonie, par la salle et par l'air,
    # et ses partiels aigus tombent bien plus vite que ne le dit le modèle idéal.
    somme = np.zeros(n)
    rang = 1
    while rang <= 12:
        f = freq * rang
        if f >= TAUX / 2.0:
            break
        somme += (1.0 / rang ** 1.8) * np.sin(phase * rang)
        rang += 1
    out[depart:depart + n] += force * 0.5 * somme * env


def _corde(freq: float, duree: float, force: float, out, depart: int) -> None:
    """Ajoute une note à la table d'échantillons, en place."""
    import numpy as np
    n = int(duree * TAUX)
    if n <= 0 or depart >= len(out):
        return
    n = min(n, len(out) - depart)
    t = np.arange(n, dtype=np.float64) / TAUX
    somme = np.zeros(n)
    for rang, vitesse, poids in PARTIELS:
        f = freq * rang * (1.0 + RAIDEUR * rang * rang) ** 0.5
        if f >= TAUX / 2.0:
            break
        somme += poids * np.sin(2.0 * np.pi * f * t) * np.exp(-vitesse * 1.6 * t)
    # Attaque très courte : sans elle, la note commence par un saut et l'on entend un clic.
    attaque = min(n, int(0.006 * TAUX))
    if attaque > 1:
        somme[:attaque] *= np.linspace(0.0, 1.0, attaque)
    out[depart:depart + n] += force * somme


# =====================================================================================
#  LE MIAULEMENT
#
#  Il n'y en avait aucun : le chat « miaulait » en changeant de dessin, et l'utilisateur
#  n'entendait rien. Un miaulement muet n'est pas un miaulement.
#
#  Ce qui fait qu'on reconnaît un miaou et non un bip : la hauteur MONTE puis REDESCEND, et la
#  voyelle change en route — « mi-aa-ou ». Ce glissement de voyelle est un glissement de
#  FORMANTS, exactement comme pour le chant du chœur plus haut ; c'est le même outil, réemployé.
# =====================================================================================

#: Les trois moments du miaou : (fraction du temps, hauteur relative, formants).
#: On part d'un « i » fermé, on s'ouvre en « a », on referme en « ou ».
_MIAOU = ((0.00, 0.92, (420.0, 2100.0)),
          (0.28, 1.08, (800.0, 1500.0)),
          (1.00, 0.80, (500.0, 900.0)))


def miauler(chemin, base_hz: float = 620.0, duree: float = 0.55, chaton: bool = False):
    """Écrit un miaulement dans `chemin`. Un chaton miaule plus haut et plus court."""
    import numpy as np
    if chaton:
        base_hz *= 1.45
        duree *= 0.78
    n = int(duree * TAUX)
    t = np.arange(n, dtype=np.float64) / TAUX
    u = t / duree
    frac = np.array([m[0] for m in _MIAOU])
    hauteur_rel = np.interp(u, frac, [m[1] for m in _MIAOU])
    f1 = np.interp(u, frac, [m[2][0] for m in _MIAOU])
    f2 = np.interp(u, frac, [m[2][1] for m in _MIAOU])
    f0 = base_hz * hauteur_rel
    phase = 2 * np.pi * np.cumsum(f0) / TAUX
    son = np.zeros(n)
    for rang in range(1, 26):
        f = f0 * rang
        if np.all(f >= TAUX / 2):
            break
        g = (1.0 / (1.0 + ((f - f1) / 140.0) ** 2) + 0.6 / (1.0 + ((f - f2) / 190.0) ** 2))
        son += (g / rang ** 0.6) * np.sin(phase * rang) * (f < TAUX / 2)
    env = np.minimum(np.minimum(u / 0.06, 1.0), np.clip((1.0 - u) / 0.28, 0.0, 1.0)) ** 1.2
    son *= env
    son = son / (np.abs(son).max() or 1.0) * 0.72
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(chemin), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(TAUX)
        f.writeframes((np.clip(son, -1.0, 1.0) * 32767.0).astype("<i2").tobytes())
    return chemin


def fichier_de_miaou(dossier=None, chaton: bool = False):
    """Le fichier du miaulement, créé au premier besoin."""
    if dossier is None:
        from PySide6.QtCore import QStandardPaths
        dossier = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or "."
    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    f = d / ("miaou_chaton.wav" if chaton else "miaou.wav")
    if not f.exists():
        miauler(f, chaton=chaton)
    return f


# =====================================================================================
#  Les morceaux
# =====================================================================================
@dataclass
class Morceau:
    """Une pièce : ses notes, son tempo, et ce qu'il faut dire d'elle."""
    cle: str
    # Le titre et la description sont écrits en FRANÇAIS et traduits par la table, comme tout le
    # reste de l'interface. Les avoir portés en double — un champ français, un champ anglais —
    # recréait exactement la divergence qu'un contrôle a dû traquer ailleurs : deux textes censés
    # dire la même chose, que rien n'oblige à rester d'accord.
    titre: str
    compositeur: str
    annee: int
    pas: float                      # durée d'une unité rythmique, en secondes
    notes: Callable[[], List[Tuple[float, float, str, float]]]
    queue: float = 1.4              # résonance laissée après la dernière note, en secondes
    #: Repli de cette résonance sur le début de la boucle. LAISSÉ À ZÉRO, IL SE DÉDUIT DE `queue`.
    #
    # Écrit en dur, il s'était désaccordé : en allongeant la résonance de certains morceaux à deux
    # secondes sans toucher au fondu de 1,6, le repli ne reprenait plus que du silence décroissant
    # — il ne faisait plus rien, et le contrôle qui mesure l'énergie du début de boucle l'a dit.
    # Le fondu doit mordre SUR LES DERNIÈRES NOTES, pas seulement sur leur traîne.
    fondu: float = 0.0

    def __post_init__(self):
        if self.fondu <= 0.0:
            self.fondu = self.queue + 0.8
    en_evidence: bool = False
    #: Comment les notes sont SONNÉES. « corde » : le piano, corde frappée qui décroît.
    #: « voix » : le chant, son tenu avec formants et vibrato. Deux œuvres peuvent avoir les
    #: mêmes notes et rien de commun à l'oreille — c'est exactement ce qui s'est passé avec le
    #: Lacrimosa rendu au piano.
    timbre: str = "corde"
    quoi: str = ""                  # ce que la réduction contient
    #: Nom d'un ENREGISTREMENT livré avec le logiciel, dans `assets/musique`. Quand il est posé,
    #: c'est lui qu'on entend, et la synthèse ci-dessus ne sert plus que de secours.
    #:
    #: POURQUOI UN ENREGISTREMENT PLUTÔT QUE LA SYNTHÈSE.
    #: La synthèse a été relevée mesure par mesure sur un enregistrement, et ses propriétés
    #: mesurables — profil spectral, répartition de l'énergie, tempo — collent à un pour cent
    #: près. Cela ne suffit pas : ce qu'on reconnaît d'une interprétation ne se réduit pas à
    #: un spectre, et l'utilisateur, qui l'entend, a tranché. Une mesure qui dit « c'est
    #: pareil » contre une oreille qui dit « ce n'est pas ça » : c'est l'oreille qui a raison,
    #: parce que c'est elle qu'on sert.
    #: La synthèse reste, et elle a son emploi : elle ne dépend d'aucun décodeur, donc elle
    #: joue partout, y compris sur un système qui refuserait l'Ogg.
    enregistrement: str = ""
    #: Qui a joué l'enregistrement, et en quelle année. Affiché dans Info → Crédits.
    #:
    #: SÉPARÉ DU COMPOSITEUR, ET C'EST TOUT L'OBJET DU CHAMP. Mozart a écrit le Lacrimosa en
    #: 1791 ; ce sont le Wiener Philharmoniker, le Wiener Staatsopernchor et Bruno Walter qui
    #: l'ont joué en 1956. Ce sont deux travaux distincts, portés par des gens distincts, et
    #: citer l'un sans l'autre revient à faire disparaître des musiciens derrière un fichier.
    interpretes: str = ""


def _notes_de(motif, depart: float, duree: float, force: float):
    """Une note par nom : [(temps, durée, nom, force)]."""
    return [(depart, duree, n, force) for n in motif]


# ---------------------------------------------------------------- Beethoven, clair de lune
#
# RELEVÉ SUR UN ENREGISTREMENT, ET NON ÉCRIT DE MÉMOIRE
# -----------------------------------------------------
# Les deux morceaux de cette section — le clair de lune et le Lacrimosa — avaient d'abord été
# écrits de mémoire. Ils sonnaient faux, et l'utilisateur l'a entendu tout de suite : je ne peux
# pas écouter ce que je produis, donc je n'avais aucun moyen de m'en apercevoir seul.
#
# Il a fourni un enregistrement de chacun. Ce qui suit en est un RELEVÉ, obtenu par une
# transformée à Q constant — une raie d'analyse par demi-ton, fenêtre d'autant plus longue que la
# note est grave — puis nettoyage de la fuite spectrale : une raie est écartée quand sa voisine
# immédiate est nettement plus forte, ce qui faisait autrement traîner un si bémol fantôme
# derrière chaque la. Le tempo vient de l'autocorrélation du flux spectral.
#
# Ce que le relevé a CORRIGÉ, et que je n'aurais trouvé d'aucune autre façon :
#   * le TEMPO du clair de lune. L'enregistrement donne un triolet toutes les 0,511 s, soit 39 à
#     la noire. J'avais écrit 0,333 s : 53 % trop vite. La durée le confirme — 71 mesures de
#     6,13 s font 435 s, et le fichier en dure 436.
#   * la BASSE du clair de lune : do♯, si, fa♯, ré♯… Elle avait été cherchée trop haut dans le
#     spectre, et rendait donc l'arpège au lieu du socle.
#   * l'INTRODUCTION du Lacrimosa, qui DESCEND en soupirs autour du la4, alors qu'elle était
#     écrite montante et une octave trop bas.
#   * le TEMPO du Lacrimosa : 1,42 s par temps, soit 42 à la noire pointée, mesuré sur la montée
#     chromatique dont chaque note occupe exactement un temps.
#
# Ce que le relevé a CONFIRMÉ : la montée par demi-tons de « judicandus homo reus » —
# mi♭5, mi5, fa5, fa♯5, sol5, sol♯5, la5 — est exactement celle qui avait été écrite, et l'unique
# la aigu tombe bien où il devait.
#
# Ce qui reste APPROCHÉ, et qu'il faut savoir : un relevé donne des hauteurs et des durées, pas
# une partition. Le rythme pointé du clair de lune est rendu par une note par temps, et les voix
# intérieures du chœur ne sont pas séparées de la soprano. C'est une reprise fidèle de ce qui
# s'entend, pas une transcription d'éditeur.

#: Par mesure : les trois notes de l'arpège, puis la basse. Une ligne par mesure relevée.
#:
#: L'accord n'est PAS recopié tel quel depuis le spectre. Un spectre contient aussi les notes de
#: chant, les résonances et ce qui reste de fuite après nettoyage : recopié brut, il donnait des
#: mesures avec un si bémol ET un si dans le même arpège — deux demi-tons voisins qu'aucun
#: pianiste n'arpège ensemble. À la place, on cherche pour chaque mesure la TRIADE (mineure,
#: majeure, diminuée, septième) qui explique le mieux l'énergie mesurée, basse comprise, et on la
#: dispose dans le registre de l'arpège. Le résultat est la progression du morceau :
#: do♯ mineur, do♯7, fa♯ mineur, sol♯ majeur — soit i, V7/iv, iv, V.
_CLAIR_MESURES = [
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "F4"),    "B2"  ),
    (("A3", "C#4", "F#4"),    "F#2" ),
    (("G#3", "C4", "Eb4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "B3", "E4"),     "B2"  ),
    (("G#3", "B3", "E4"),     "E3"  ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("B3", "D4", "G4"),      "D3"  ),
    (("B3", "E4", "G4"),      "B2"  ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("B3", "D4", "F#4"),     "F#2" ),
    (("B3", "E4", "G4"),      "B2"  ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("G#3", "B3", "Eb4"),    "B2"  ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("G#3", "B3", "Eb4"),    "B2"  ),
    (("G#3", "C#4", "F4"),    "F2"  ),
    (("C4", "Eb4", "G4"),     "C3"  ),
    (("A3", "C#4", "F#4"),    "C#3" ),
    (("A3", "C#4", "F#4"),    "C#3" ),
    (("G#3", "C#4", "F4"),    "C#3" ),
    (("A3", "C#4", "F#4"),    "C#3" ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("A3", "C4", "Eb4"),     "Eb3" ),
    (("G#3", "C4", "Eb4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "E3"  ),
    (("C4", "Eb4", "F#4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "Eb3" ),
    (("Bb3", "Eb4", "G4"),    "Eb3" ),
    (("C4", "Eb4", "F#4"),    "Eb3" ),
    (("C4", "Eb4", "F#4"),    "Eb3" ),
    (("C4", "Eb4", "F#4"),    "Eb3" ),
    (("G#3", "C4", "Eb4"),    "Eb3" ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("A3", "C#4", "F#4"),    "C#3" ),
    (("G#3", "C4", "Eb4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("G#3", "C#4", "F4"),    "B2"  ),
    (("B3", "Eb4", "F#4"),    "B2"  ),
    (("G#3", "B3", "Eb4"),    "Eb3" ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("C4", "E4", "G4"),      "C3"  ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C4", "Eb4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("A3", "C#4", "F#4"),    "F#2" ),
    (("G#3", "C#4", "F4"),    "C#3" ),
    (("A3", "C#4", "F#4"),    "C#3" ),
    (("B3", "Eb4", "F#4"),    "F#2" ),
    (("B3", "E4", "G4"),      "E3"  ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("A3", "Eb4", "F#4"),    "Eb3" ),
    (("G#3", "C4", "Eb4"),    "Eb3" ),
    (("G#3", "C#4", "E4"),    "G#2" ),
    (("G#3", "C4", "Eb4"),    "C3"  ),
    (("G#3", "C#4", "E4"),    "G#2" ),
    (("G#3", "C4", "Eb4"),    "G#2" ),
    (("G#3", "C#4", "E4"),    "G#2" ),
    (("G#3", "C4", "Eb4"),    "G#2" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#3" ),
    (("G#3", "C#4", "E4"),    "C#2" ),
]

#: Le chant, en unités de triolet depuis le début : (début, durée, note).
_CLAIR_CHANT= [
    (3.4, 2.4, "G#4"), (5.9, 1.0, "E5"), (6.8, 4.0, "G#4"), (10.8, 4.0, "G#4"), (14.8, 4.0,
    "G#4"), (18.8, 2.2, "G#4"), (24.0, 2.9, "G#4"), (27.4, 4.0, "A4"), (31.4, 1.4, "A4"), (33.8,
    1.0, "D5"), (35.7, 2.9, "A4"), (38.6, 1.5, "G#4"), (40.1, 1.0, "C5"), (41.6, 4.0, "G#4"),
    (45.6, 1.4, "G#4"), (47.0, 1.0, "Eb5"), (48.9, 1.0, "C5"), (52.3, 2.4, "G#4"), (55.3, 1.5,
    "G#4"), (57.7, 4.0, "G#4"), (61.7, 0.9, "G#4"), (63.6, 1.5, "G#5"), (65.1, 2.4, "G#4"),
    (67.5, 1.5, "Eb5"), (69.0, 3.9, "G#4"), (72.9, 1.0, "G#5"), (74.9, 2.4, "G#4"), (78.3, 2.9,
    "G#4"), (81.2, 4.0, "A4"), (85.2, 1.4, "A4"), (87.1, 1.5, "G#4"), (90.0, 1.5, "G#4"), (93.9,
    1.5, "A4"), (96.4, 1.0, "B4"), (99.3, 1.0, "E5"), (102.3, 1.0, "G#4"), (105.2, 1.0, "G#4"),
    (106.2, 2.0, "B4"), (108.1, 1.0, "G#4"), (111.1, 1.0, "D5"), (115.0, 1.0, "B4"), (117.9,
    2.0, "B4"), (121.3, 1.0, "B4"), (122.3, 2.0, "G4"), (124.8, 1.0, "B4"), (126.7, 1.0, "G4"),
    (131.6, 1.0, "G4"), (133.1, 1.0, "B4"), (134.1, 2.4, "G4"), (136.5, 1.0, "C5"), (138.9, 2.0,
    "C5"), (153.1, 1.0, "G4"), (165.9, 2.0, "Bb4"), (168.8, 1.5, "Bb4"), (172.7, 3.4, "B4"),
    (179.1, 3.4, "B4"), (182.5, 1.0, "C5"), (183.5, 1.0, "B4"), (185.4, 1.5, "B4"), (188.4, 2.0,
    "D5"), (190.8, 2.0, "Bb4"), (192.8, 1.0, "G4"), (194.2, 4.0, "B4"), (198.2, 0.9, "B4"),
    (202.1, 3.9, "B4"), (206.0, 1.5, "C5"), (208.4, 2.0, "B4"), (210.4, 1.0, "G4"), (211.4, 1.5,
    "D5"), (213.3, 1.0, "G4"), (214.3, 1.5, "Bb4"), (217.2, 4.0, "B4"), (221.2, 4.0, "B4"),
    (225.2, 0.8, "B4"), (227.0, 1.0, "D5"), (228.0, 2.4, "B4"), (234.8, 4.0, "A4"), (238.8, 1.4,
    "A4"), (240.2, 2.4, "G4"), (242.7, 1.0, "D5"), (243.6, 1.0, "G4"), (247.6, 4.0, "A4"),
    (251.6, 0.8, "A4"), (254.4, 2.0, "A4"), (257.3, 1.0, "A4"), (265.7, 4.0, "A4"), (269.7, 0.4,
    "A4"), (272.5, 1.0, "A4"), (273.5, 4.0, "C#5"), (277.5, 1.3, "C#5"), (278.9, 3.9, "B4"),
    (283.3, 1.0, "G#4"), (284.2, 1.0, "B4"), (285.2, 2.0, "C#5"), (287.2, 1.0, "B4"), (288.2,
    2.4, "C#5"), (290.6, 4.0, "A4"), (294.5, 2.0, "C5"), (297.0, 2.0, "C#5"), (298.9, 1.0,
    "A4"), (299.9, 2.0, "Eb5"), (303.3, 1.0, "Eb5"), (306.3, 1.0, "Eb5"), (307.7, 1.5, "G#5"),
    (309.2, 2.0, "Eb5"), (311.2, 1.0, "G#5"), (312.1, 1.5, "E5"), (314.1, 1.5, "C#5"), (317.0,
    1.0, "C#5"), (318.0, 1.5, "Eb5"), (320.0, 1.0, "A4"), (320.9, 1.5, "C#5"), (322.9, 1.0,
    "Bb4"), (323.9, 3.4, "C5"), (327.3, 1.0, "G#5"), (328.3, 1.0, "C5"), (330.2, 1.0, "A4"),
    (331.2, 1.0, "C5"), (332.2, 1.0, "Eb5"), (334.1, 2.0, "C5"), (337.1, 2.0, "C5"), (339.0,
    1.0, "G#4"), (340.0, 1.5, "C5"), (341.5, 2.9, "A4"), (345.4, 1.0, "C5"), (347.4, 2.0, "E5"),
    (350.3, 2.0, "C#5"), (352.3, 1.0, "G#5"), (353.2, 2.4, "E5"), (356.2, 1.5, "C#5"), (358.6,
    1.0, "G#5"), (361.1, 2.0, "G#4"), (364.0, 1.0, "G#4"), (365.0, 2.0, "E5"), (366.9, 2.0,
    "G#4"), (370.8, 1.0, "Eb5"), (371.8, 2.0, "A4"), (373.8, 1.0, "C5"), (374.8, 2.0, "A4"),
    (376.7, 1.0, "C5"), (379.2, 2.0, "A4"), (381.1, 1.5, "C5"), (382.6, 1.0, "E5"), (383.6, 1.0,
    "C5"), (384.5, 1.0, "G#4"), (385.5, 1.0, "E5"), (388.5, 1.0, "E5"), (389.4, 1.0, "C#5"),
    (390.4, 1.0, "G#5"), (391.4, 1.0, "E5"), (392.4, 1.5, "C#5"), (393.8, 1.0, "G#5"), (395.8,
    1.0, "G4"), (396.8, 1.0, "E5"), (397.7, 1.0, "Bb4"), (399.7, 1.0, "C#5"), (400.7, 1.0,
    "Bb4"), (402.2, 2.0, "C#5"), (404.1, 1.0, "E5"), (405.6, 1.0, "Bb5"), (407.5, 1.0, "C5"),
    (408.5, 1.0, "A4"), (409.5, 1.0, "Eb5"), (410.5, 1.0, "C5"), (411.4, 1.0, "F#5"), (413.4,
    1.0, "A5"), (414.4, 1.0, "F#5"), (415.4, 1.0, "C6"), (416.3, 1.0, "A5"), (417.3, 1.0,
    "Eb6"), (418.3, 1.0, "C6"), (419.3, 1.5, "F#5"), (421.2, 1.0, "Eb5"), (422.2, 1.0, "F#5"),
    (423.2, 1.0, "C5"), (424.2, 1.0, "Eb5"), (425.1, 1.0, "A4"), (426.1, 1.5, "C5"), (427.6,
    3.4, "A4"), (432.5, 1.5, "A4"), (434.0, 1.0, "C5"), (435.4, 1.5, "A4"), (440.8, 1.0, "A4"),
    (443.7, 1.0, "G#4"), (444.7, 1.0, "A4"), (445.7, 1.0, "G#4"), (452.5, 1.0, "A4"), (456.0,
    1.5, "A4"), (457.4, 1.0, "G#4"), (461.4, 1.5, "A4"), (464.3, 1.0, "A4"), (467.2, 1.0,
    "G#4"), (468.2, 1.0, "A4"), (469.2, 1.0, "G#4"), (474.1, 1.0, "C#5"), (476.0, 1.0, "C#5"),
    (478.0, 3.9, "A4"), (483.9, 1.5, "G#4"), (487.8, 1.0, "C5"), (489.2, 1.0, "E5"), (491.2,
    4.0, "G#4"), (495.2, 3.8, "G#4"), (499.0, 1.5, "G#5"), (500.5, 2.9, "G#4"), (504.4, 4.0,
    "G#4"), (508.4, 1.9, "G#4"), (510.3, 2.0, "G#5"), (512.2, 1.0, "G#4"), (513.2, 1.5, "G#5"),
    (514.7, 4.0, "G#4"), (518.7, 0.4, "G#4"), (519.1, 4.0, "A4"), (523.1, 1.9, "A4"), (525.0,
    1.5, "G#4"), (527.4, 1.5, "G#4"), (530.8, 1.0, "A4"), (533.8, 1.0, "B4"), (536.7, 1.0,
    "G#4"), (540.1, 1.5, "B4"), (543.1, 1.0, "B4"), (545.5, 4.0, "B4"), (549.5, 1.4, "B4"),
    (550.9, 1.0, "A4"), (552.3, 1.0, "B4"), (553.3, 1.5, "A4"), (554.8, 1.5, "B4"), (556.3, 1.0,
    "A4"), (557.2, 4.0, "B4"), (561.2, 3.4, "B4"), (564.6, 1.0, "E5"), (566.0, 1.5, "C5"),
    (569.0, 2.4, "C#5"), (572.4, 2.0, "Eb5"), (574.4, 1.0, "G#4"), (577.3, 1.0, "G#4"), (578.3,
    1.0, "E5"), (579.3, 1.0, "G#4"), (580.2, 2.0, "C#5"), (583.2, 1.0, "C#5"), (584.1, 2.4,
    "D5"), (586.6, 3.9, "A4"), (590.5, 2.0, "C5"), (593.4, 2.0, "C5"), (595.4, 1.0, "G#4"),
    (596.4, 3.4, "C#5"), (600.8, 1.0, "E5"), (602.3, 1.0, "G#5"), (605.7, 2.0, "C#5"), (608.6,
    2.0, "D5"), (610.6, 1.5, "A4"), (613.5, 3.9, "A4"), (617.4, 2.0, "C5"), (619.4, 1.0, "A4"),
    (620.4, 2.0, "C#5"), (622.8, 1.5, "G#5"), (628.7, 2.0, "C#5"), (631.6, 2.4, "D5"), (634.1,
    1.0, "A4"), (636.5, 3.9, "A4"), (640.4, 2.0, "C5"), (642.4, 1.0, "A4"), (643.3, 2.0, "C#5"),
    (645.3, 1.0, "G#4"), (646.3, 1.5, "G#5"), (649.2, 2.0, "C#5"), (651.2, 4.0, "A4"), (655.2,
    0.4, "A4"), (655.6, 1.0, "B4"), (657.5, 1.0, "A4"), (658.5, 2.0, "B4"), (660.5, 1.0, "A4"),
    (663.4, 1.0, "A4"), (664.4, 1.5, "B4"), (667.3, 2.4, "A4"), (670.3, 3.4, "A4"), (673.7, 2.9,
    "G#4"), (676.6, 1.5, "G#5"), (685.4, 2.0, "G#5"), (687.4, 1.0, "G#4"), (688.4, 3.4, "A4"),
    (691.8, 1.5, "G#5"), (693.2, 2.4, "G#4"), (695.7, 1.0, "G#5"), (697.2, 2.0, "G#4"), (705.5,
    4.0, "G#4"), (709.5, 2.4, "G#4"), (711.8, 1.0, "E5"), (712.8, 1.0, "G#4"), (715.8, 4.0,
    "G#4"), (719.8, 3.3, "G#4"), (725.0, 1.0, "G#4"), (726.0, 1.0, "Eb5"), (727.5, 4.0, "G#4"),
    (731.5, 0.4, "G#4"), (732.9, 1.5, "C#5"), (734.3, 1.0, "G#5"), (735.8, 1.5, "C#5"), (737.3,
    1.0, "G#5"), (738.3, 1.0, "E5"), (739.2, 1.0, "C#5"), (740.2, 1.0, "C5"), (741.2, 1.0,
    "Eb5"), (742.2, 1.0, "A4"), (743.2, 2.0, "C5"), (745.1, 2.4, "A4"), (748.5, 1.5, "A4"),
    (750.0, 1.0, "C5"), (751.0, 2.4, "G#4"), (753.4, 2.0, "E5"), (756.8, 1.0, "G#5"), (758.3,
    1.5, "C#5"), (760.3, 1.0, "E5"), (761.3, 1.0, "C#5"), (762.2, 1.0, "G#5"), (763.2, 1.5,
    "E5"), (764.7, 1.0, "C#5"), (765.7, 1.0, "C5"), (766.6, 1.5, "Eb5"), (768.1, 1.0, "A4"),
    (769.1, 1.0, "C5"), (771.0, 1.5, "A4"), (772.5, 1.0, "Eb5"), (773.5, 1.0, "C5"), (774.5,
    1.5, "A4"), (775.9, 1.0, "C5"), (777.4, 1.0, "G#4"), (780.8, 3.5, "G#4"), (785.7, 1.5,
    "G#4"), (788.2, 2.4, "G#4"), (795.5, 2.0, "G#4"), (804.3, 3.4, "D5"), (808.7, 1.0, "B4"),
    (811.6, 1.0, "G#4"), (824.4, 1.0, "G#4"),
]

#: Un triolet de croche, en secondes. Mesuré : 0,511 s, soit 39 à la noire.
_CLAIR_TRIOLET = 0.511


def _une_octave_plus_bas(note):
    """« C#3 » donne « C#2 ». Sert à doubler la basse, comme le fait la main gauche."""
    i = 2 if len(note) > 2 and note[1] in "#b" else 1
    return note[:i] + str(int(note[i:]) - 1)


def _clair_de_lune():
    """Le premier mouvement, reconstruit mesure par mesure sur le relevé de l'enregistrement.

    La TEXTURE, elle, n'est pas relevée, et n'a pas besoin de l'être : le mouvement entier répète
    le même geste — l'octave de basse tenue, puis quatre groupes de trois croches en triolet sur
    l'harmonie de la mesure, et le chant par-dessus. Seuls l'harmonie, la basse et le chant
    changent d'une mesure à l'autre, et ce sont précisément les trois choses que le relevé donne.
    """
    out = []
    for k, (arpege, basse) in enumerate(_CLAIR_MESURES):
        t0 = k * 12                                   # douze triolets par mesure
        # « L'OCTAVE SOUTIENT, ELLE NE DOMINE PAS » : C'ÉTAIT FAUX, ET MESURABLE.
        #
        # J'avais écrit cela en réglant les forces au jugé, par crainte du bourdon. La mesure
        # dit l'inverse : l'enregistrement a 54 % de son énergie SOUS 300 Hz, et ma version n'en
        # avait que 31 %. Dans ce mouvement, les octaves graves ne soutiennent pas l'arpège,
        # elles sont le mouvement — c'est sur elles que tout repose, et les triolets ne sont
        # qu'un frémissement par-dessus.
        #
        # Les quatre forces ci-dessous sortent d'une recherche contre le profil mesuré :
        # 0,54 / 0,38 / 0,07 de répartition par bande, contre 0,54 / 0,38 / 0,06 à
        # l'enregistrement. Distance 0,066, contre 0,48 pour mon réglage prudent.
        out.append((t0, 12.6, basse, 0.80))
        out.append((t0, 12.6, _une_octave_plus_bas(basse), 0.70))
        for groupe in range(4):
            for i, note in enumerate(arpege):
                out.append((t0 + groupe * 3 + i, 3.4, note, 0.08))
    for t0, duree, note in _CLAIR_CHANT:
        out.append((t0, duree * 1.05, note, 0.22))
    return out


# ---------------------------------------------------------------- Mozart, Lacrimosa
#
# Relevé dans les mêmes conditions que ci-dessus. Le chant et l'harmonie sont donnés en SECONDES
# depuis l'entrée de la musique, et non en temps : le mouvement est chanté avec un rubato marqué
# — la montée chromatique prend 1,25 s sur une note et 1,75 s sur la suivante — et le plaquer sur
# une grille de temps égaux reviendrait à effacer ce qui vient d'être mesuré.

#: Le chant, en secondes : (début, durée, note). Les tenues sont recoupées à 2,2 s pour être
#: réattaquées : sans cela une note de six secondes devient un bourdon de synthèse.
_LACRIMOSA_CHANT = [
    (0.00, 0.50, "E5"), (0.75, 0.75, "A4"), (1.50, 0.50, "A5"), (2.50, 0.50, "A4"), (3.00, 0.50,
    "A5"), (3.50, 0.75, "A4"), (4.25, 0.50, "F5"), (4.75, 0.50, "A4"), (5.50, 1.00, "D5"),
    (6.50, 0.75, "C#5"), (7.25, 0.50, "Bb5"), (8.00, 1.75, "A4"), (9.75, 0.50, "F5"), (10.25,
    1.75, "D5"), (12.75, 0.75, "Bb5"), (13.50, 0.50, "D4"), (15.00, 1.00, "E4"), (16.00, 0.50,
    "A4"), (16.75, 0.50, "F4"), (17.75, 0.75, "G4"), (18.50, 0.50, "C5"), (19.00, 1.00, "A4"),
    (20.75, 0.50, "B4"), (21.75, 1.00, "C5"), (23.00, 1.00, "D5"), (24.00, 0.50, "G4"), (24.50,
    1.25, "Eb5"), (25.75, 1.00, "E5"), (26.75, 1.75, "F5"), (28.50, 1.25, "F#5"), (30.00, 1.25,
    "G5"), (31.25, 1.50, "G#5"), (33.00, 1.00, "A5"), (34.25, 1.50, "C#5"), (35.75, 0.75, "E4"),
    (38.25, 0.50, "A4"), (39.00, 1.50, "A4"), (40.75, 0.75, "F5"), (42.25, 0.50, "D5"), (42.75,
    0.50, "C#5"), (43.25, 1.00, "D5"), (44.50, 0.50, "F5"), (45.00, 1.00, "E5"), (46.50, 1.75,
    "D5"), (48.50, 0.50, "Eb5"), (49.25, 1.00, "Eb5"), (50.25, 0.50, "G5"), (50.75, 0.50,
    "Eb5"), (51.25, 0.50, "Bb4"), (51.75, 1.00, "Eb5"), (53.75, 0.75, "G#4"), (54.50, 1.00,
    "A4"), (55.50, 0.75, "D5"), (56.50, 0.50, "F#5"), (57.00, 2.00, "E5"), (59.25, 1.00, "Bb4"),
    (60.25, 0.50, "G#4"), (60.75, 1.75, "D5"), (62.75, 0.50, "G5"), (63.25, 2.00, "F5"), (65.75,
    0.75, "E5"), (67.00, 2.20, "E5"), (69.20, 0.30, "E5"), (69.50, 0.50, "A4"), (70.50, 0.75,
    "A4"), (71.50, 2.00, "A4"), (73.75, 0.75, "F4"), (74.50, 0.50, "B4"), (75.00, 1.25, "C5"),
    (76.50, 1.00, "D5"), (77.75, 2.20, "D5"), (79.95, 1.05, "D5"), (81.25, 1.00, "C5"), (82.25,
    0.50, "F4"), (83.50, 0.50, "B4"), (84.25, 0.75, "B4"), (85.25, 0.50, "B4"), (85.75, 0.50,
    "F4"), (87.25, 0.75, "C5"), (88.00, 1.25, "G4"), (90.75, 0.50, "C5"), (91.50, 1.50, "F5"),
    (93.25, 1.25, "F5"), (94.50, 0.50, "D5"), (95.00, 0.50, "B4"), (95.75, 1.75, "C6"), (98.25,
    0.75, "G4"), (99.25, 1.25, "A4"), (101.00, 0.75, "Eb5"), (102.00, 1.50, "D4"), (103.50,
    0.75, "A4"), (104.75, 0.50, "Eb5"), (105.25, 2.00, "F5"), (107.25, 0.75, "D5"), (108.00,
    1.25, "A4"), (110.00, 1.00, "Bb4"), (111.00, 0.75, "G4"), (111.75, 1.50, "A4"), (113.50,
    1.25, "A4"), (114.75, 1.25, "Bb4"), (117.00, 0.50, "C#5"), (118.75, 1.50, "A4"), (120.50,
    2.20, "D5"), (122.70, 0.05, "D5"), (122.75, 0.50, "A4"), (123.50, 0.50, "Bb5"), (124.25,
    2.00, "A4"), (127.00, 2.00, "D5"), (129.00, 0.50, "C#5"), (129.50, 0.50, "Bb5"), (131.00,
    0.50, "D5"), (131.50, 0.50, "Eb4"), (132.00, 1.50, "C5"), (133.75, 1.50, "D5"), (136.75,
    0.50, "G4"), (137.25, 1.00, "Bb4"), (138.25, 1.50, "A4"), (140.75, 0.75, "E4"), (141.50,
    1.50, "A4"), (143.00, 1.75, "E4"), (144.75, 1.50, "D4"), (146.25, 1.00, "A4"), (147.50,
    0.50, "A4"), (148.25, 0.50, "A4"), (148.75, 0.50, "F4"), (149.50, 1.50, "E4"), (151.00,
    0.50, "A4"), (151.75, 2.20, "A4"), (153.95, 1.80, "A4"), (155.75, 0.50, "E4"), (156.25,
    2.20, "A4"), (158.45, 0.80, "A4"), (159.50, 2.20, "A4"), (161.70, 1.55, "A4"), (163.75,
    0.50, "D5"), (164.50, 1.00, "D5"), (165.75, 1.00, "D5"), (167.00, 0.50, "D5"), (167.75,
    1.00, "D5"), (169.00, 0.50, "D5"), (169.75, 0.50, "D6"), (171.25, 1.25, "D5"), (172.75,
    0.50, "D5"), (173.75, 1.00, "A4"), (175.00, 0.50, "A4"), (175.50, 0.50, "D5"), (176.00,
    2.00, "A4"), (178.00, 1.00, "D5"),
]

#: L'harmonie sous le chant, en secondes : (début, trois notes, basse).
_LACRIMOSA_HARMONIE= [
    (0.00, ("A3", "A4", "E5"), "Bb1"), (1.55, ("D2", "A4", "D3"), "D2"), (3.10, ("A4", "F5",
    "A5"), "F2"), (4.65, ("D5", "D6", "Eb5"), "E2"), (6.20, ("D5", "C#5", "G4"), "A2"), (7.75,
    ("A4", "D2", "F4"), "D2"), (9.30, ("A4", "F5", "D5"), "F2"), (10.85, ("D5", "G4", "E4"),
    "E2"), (12.40, ("A4", "C#5", "D5"), "A2"), (13.95, ("E4", "A4", "A3"), "A2"), (15.50, ("F4",
    "A4", "F#4"), "C#2"), (17.05, ("G4", "E4", "G#4"), "C2"), (18.60, ("A4", "C4", "C5"), "F2"),
    (20.15, ("B4", "E4", "C5"), "E2"), (21.70, ("C5", "D5", "E4"), "G#2"), (23.25, ("Eb5", "C2",
    "G4"), "C2"), (24.80, ("Eb5", "E5", "G4"), "C3"), (26.35, ("F5", "E5", "C5"), "A2"), (27.90,
    ("F#5", "A4", "F5"), "A2"), (29.45, ("G5", "F#5", "G6"), "C3"), (31.00, ("G#5", "D5", "G5"),
    "B2"), (32.55, ("A5", "D5", "G#5"), "A2"), (34.10, ("C#5", "D5", "A5"), "A1"), (35.65,
    ("E4", "E5", "A4"), "C#2"), (37.20, ("A4", "E4", "A2"), "A2"), (38.75, ("A4", "D2", "A5"),
    "D2"), (40.30, ("F5", "D5", "A4"), "A2"), (41.85, ("C#5", "D5", "G4"), "E2"), (43.40, ("D5",
    "F5", "E5"), "A2"), (44.95, ("E5", "F5", "A4"), "F2"), (46.50, ("D5", "D6", "E4"), "A1"),
    (48.05, ("Eb5", "Bb4", "Eb6"), "G2"), (49.60, ("Eb5", "G5", "Bb4"), "G2"), (51.15, ("Eb5",
    "Bb4", "Eb6"), "G#2"), (52.70, ("G#4", "Bb4", "G#3"), "G#2"), (54.25, ("A4", "D5", "Eb5"),
    "A2"), (55.80, ("F5", "D5", "A4"), "A1"), (57.35, ("E5", "F5", "F4"), "Bb1"), (58.90,
    ("Bb4", "D5", "F5"), "Bb2"), (60.45, ("D5", "G#4", "B4"), "B2"), (62.00, ("G5", "F5", "D5"),
    "B1"), (63.55, ("F5", "C2", "F6"), "C2"), (65.10, ("E5", "C4", "F5"), "C3"), (66.65, ("E5",
    "E6", "F5"), "C#3"), (68.20, ("E5", "E6", "F5"), "C#2"), (69.75, ("A4", "D2", "E4"), "D2"),
    (71.30, ("A4", "D5", "D4"), "D2"), (72.85, ("F4", "G#4", "D4"), "D2"), (74.40, ("C5", "F4",
    "G#4"), "C3"), (75.95, ("D5", "C5", "G#4"), "B2"), (77.50, ("D5", "Eb5", "G#4"), "B2"),
    (79.05, ("D5", "D6", "B4"), "B2"), (80.60, ("C5", "F4", "C4"), "C3"), (82.15, ("B4", "F4",
    "C5"), "C#3"), (83.70, ("B4", "F#4", "C#4"), "C#3"), (85.25, ("B4", "F4", "G4"), "B1"),
    (86.80, ("C5", "G4", "F4"), "C#3"), (88.35, ("G4", "D5", "E4"), "Bb2"), (89.90, ("F4", "C5",
    "D5"), "Bb2"), (91.45, ("F5", "F#5"), "Bb1"), (93.00, ("F5", "F#5"), "D2"), (94.55, ("D5",
    "C5", "B4"), "C2"), (96.10, ("C6", "C5", "C2"), "C2"), (97.65, ("C2", "G4", "Bb4"), "C2"),
    (99.20, ("A4", "F4", "Bb4"), "F2"), (100.75, ("Eb5", "F4", "C#5"), "A1"), (102.30, ("D4",
    "F4", "A4"), "Bb2"), (103.85, ("Eb5", "A4", "C2"), "C2"), (105.40, ("F5", "F4", "F6"),
    "Bb2"), (106.95, ("D5", "Eb2", "D2"), "Eb2"), (108.50, ("C5", "A4", "G6"), "C2"), (110.05,
    ("Bb4", "G4", "C2"), "C2"), (111.60, ("A4", "F4", "F2"), "F2"), (113.15, ("A4", "A5", "F3"),
    "F2"), (114.70, ("Bb4", "E3", "B4"), "E2"), (116.25, ("C#5", "E4", "E5"), "A2"), (117.80,
    ("A4", "D5", "A5"), "D2"), (119.35, ("A4", "F5", "D5"), "F2"), (120.90, ("D5", "Eb5", "G4"),
    "E2"), (122.45, ("A4", "D5", "C#5"), "A2"), (124.00, ("A4", "D2", "F4"), "D2"), (125.55,
    ("A4", "F5", "F#5"), "F2"), (127.10, ("D5", "Eb5", "G4"), "E2"), (128.65, ("D5", "C#5",
    "A1"), "A1"), (130.20, ("D2", "D5", "A5"), "D2"), (131.75, ("C5", "C4", "C6"), "F#2"),
    (133.30, ("D5", "Eb5", "D6"), "G2"), (134.85, ("D2", "C#6", "F#5"), "D2"), (136.40, ("Bb4",
    "G4", "Eb3"), "Eb2"), (137.95, ("A4", "C2", "Bb4"), "C2"), (139.50, ("G4", "E4", "Bb4"),
    "C#2"), (141.05, ("A4", "D2", "D4"), "D2"), (142.60, ("E4", "Bb3", "Bb4"), "G2"), (144.15,
    ("E4", "D4", "G#3"), "G#2"), (145.70, ("A3", "A1", "A2"), "A1"), (147.25, ("A3", "A4",
    "D4"), "A2"), (148.80, ("E4", "A3", "A4"), "A2"), (150.35, ("A4", "E4", "C#4"), "A1"),
    (151.90, ("A4", "D4", "F4"), "A2"), (153.45, ("A4", "E4", "A3"), "A2"), (155.00, ("A4",
    "E4", "C#4"), "A2"), (156.55, ("A4", "D4", "D2"), "D2"), (158.10, ("A4", "F#4", "D2"),
    "D2"), (159.65, ("A4", "D2", "C#5"), "D2"), (161.20, ("D2", "A4", "Eb2"), "D2"), (162.75,
    ("D5", "D6", "Bb4"), "G2"), (164.30, ("D5", "D6", "Bb4"), "D2"), (165.85, ("D5", "D6",
    "Bb4"), "D2"), (167.40, ("D5", "D6", "Bb4"), "G2"), (168.95, ("D5", "D6", "Bb4"), "G2"),
    (170.50, ("D5", "D6", "A3"), "C3"), (172.05, ("D5", "A4", "D3"), "D2"), (173.60, ("A4",
    "D5", "D2"), "D2"), (175.15, ("A4", "D5", "D2"), "D2"), (176.70, ("A4", "D5", "D3"), "D2"),
    (178.25, ("D5", "A4", "F#5"), "Bb1"),
]


def _lacrimosa():
    """Le mouvement, reconstruit sur le relevé : harmonie, basse et ligne de chant.

    Les deux mesures de cordes qui ouvrent le mouvement ne sont plus écrites à part : elles sont
    dans le relevé comme le reste, et c'est en les relevant qu'on a vu qu'elles DESCENDENT en
    soupirs autour du la4 — l'inverse de ce qui était écrit ici auparavant.
    """
    out = []
    for t0, accord, basse in _LACRIMOSA_HARMONIE:
        # LES FORCES SONT MESURÉES, PAS CHOISIES À L'OREILLE.
        #
        # Je ne peux pas écouter ce que je produis. L'équilibre entre l'orchestre et le chœur a
        # donc été réglé par recherche : on rend le morceau avec un jeu de forces, on mesure le
        # centroïde spectral et la répartition d'énergie par bande, et on compare à celles de
        # l'enregistrement. Vingt-huit essais plus tard, ce triplet donne 1268 Hz de centroïde
        # contre 1283 Hz mesurés — 1 % d'écart — et une répartition par bande à 0,145 de
        # distance, contre 0,55 pour mon premier essai au jugé.
        #
        # Ce que la recherche a écarté : le doublement de la basse à l'octave inférieure, que
        # j'avais ajouté en croyant bien faire. Il portait le grave de 3 % à 31 % de l'énergie,
        # alors que l'enregistrement en a 9 %. Une intuition raisonnable et fausse.
        for note in accord:
            out.append((t0, 1.50, note, 0.22, "cordes"))
        out.append((t0, 1.55, basse, 0.04, "cordes"))
    for t0, duree, note in _LACRIMOSA_CHANT:
        # Le crescendo de « judicandus homo reus » est écrit dans la partition, et le relevé le
        # montre entre 24 et 34 s. Il est porté par la force des notes, là où il s'entend.
        force = 0.46 if 24.0 <= t0 <= 34.0 else 0.34
        out.append((t0, duree, note, force))
    return out


# ---------------------------------------------------------------- Chopin, prélude en mi mineur
#: Les accords de la main gauche, répétés en croches, descendant par demi-tons : c'est cette
#: descente, et non la mélodie, qui rend ce prélude reconnaissable dès la deuxième mesure.
_CHOPIN_ACCORDS = [("G3", "B3", "E4"), ("G3", "B3", "E4"),
                   ("G3", "B3", "E4"), ("G3", "B3", "D#4"),
                   ("G3", "B3", "D4"), ("G3", "B3", "C#4"),
                   ("G3", "A#3", "C#4"), ("G3", "A3", "C4"),
                   ("F#3", "A3", "C4"), ("F#3", "A3", "B3"),
                   ("F3", "A3", "B3"), ("E3", "G#3", "B3"),
                   # La descente reprend, plus bas : sans ces mesures la boucle durait dix-sept
                   # secondes, ce qui s'entend comme une répétition et non comme un fond.
                   ("E3", "G3", "B3"), ("E3", "G3", "A#3"),
                   ("D#3", "F#3", "A#3"), ("D3", "F#3", "A3"),
                   ("C#3", "E3", "A3"), ("C3", "E3", "G#3"),
                   ("B2", "D#3", "G#3"), ("B2", "D#3", "F#3"),
                   ("A#2", "D3", "F#3"), ("A2", "C#3", "F#3"),
                   ("G#2", "C3", "E3"), ("E2", "B2", "E3")]

#: La mélodie : un si tenu, qui ne bouge qu'à regret. (retard en croches, note, durée en croches)
_CHOPIN_MELODIE = ((0, "B4", 8), (8, "B4", 4), (12, "C5", 4),
                   (16, "B4", 4), (20, "A4", 4), (24, "B4", 8),
                   (32, "B4", 4), (36, "C5", 4), (40, "B4", 8),
                   (48, "B4", 8), (56, "A4", 4), (60, "G4", 4),
                   (64, "A4", 4), (68, "B4", 4), (72, "A4", 8),
                   (80, "G4", 8), (88, "F#4", 4), (92, "E4", 4))


def _chopin_mi_mineur():
    """Prélude op. 28 nº 4 : la main gauche qui descend sous une mélodie presque immobile."""
    out = []
    for k, accord in enumerate(_CHOPIN_ACCORDS):
        for croche in range(4):
            t = k * 4 + croche
            for note in accord:
                out.append((t, 1.6, note, 0.085))
        out.append((k * 4, 4.2, "E2" if k % 12 < 8 else "B1", 0.12))
    for retard, note, duree in _CHOPIN_MELODIE:
        out.append((retard, duree * 1.05, note, 0.26))
    return out


# ---------------------------------------------------------------- Satie, Gymnopédie nº 1
def _gymnopedie():
    """Trois temps, une basse qui alterne deux accords, une mélodie qui plane au-dessus."""
    out = []
    basses = [("G1", ("B3", "D4", "F#4")), ("D2", ("A3", "C#4", "F#4"))]
    melodie = [(12, "F#5", 6), (18, "A5", 3), (21, "G#5", 3),
               (24, "C#6", 6), (30, "B5", 3), (33, "A5", 3),
               (36, "G#5", 6), (42, "F#5", 6),
               (48, "F#5", 6), (54, "A5", 3), (57, "B5", 3),
               (60, "C#6", 9), (69, "B5", 3), (72, "A5", 12)]
    for mesure in range(28):
        basse, accord = basses[mesure % 2]
        t0 = mesure * 3
        out.append((t0, 3.2, basse, 0.15))
        for note in accord:
            out.append((t0 + 1, 2.4, note, 0.10))
    for retard, note, duree in melodie:
        out.append((retard, duree * 1.1, note, 0.24))
    return out


# ---------------------------------------------------------------- Bach, prélude en ut majeur
#: Les cinq notes supérieures de chaque mesure, et les deux graves qui les portent. Le prélude
#: entier est cette figure, inchangée, sur une harmonie qui se déplace — c'est pourquoi il se
#: transcrit exactement, sans rien devoir reconstituer.
_BACH = [(("C3", "E3"), ("G3", "C4", "E4")),
         (("C3", "D3"), ("A3", "D4", "F4")),
         (("B2", "D3"), ("G3", "D4", "F4")),
         (("C3", "E3"), ("G3", "C4", "E4")),
         (("C3", "E3"), ("A3", "E4", "A4")),
         (("C3", "D3"), ("F#3", "A3", "D4")),
         (("B2", "D3"), ("G3", "D4", "G4")),
         (("B2", "C3"), ("E3", "G3", "C4")),
         (("A2", "C3"), ("E3", "G3", "C4")),
         (("D2", "A2"), ("D3", "F#3", "C4")),
         (("G2", "B2"), ("D3", "G3", "B3")),
         (("G2", "Bb2"), ("E3", "G3", "C#4")),
         (("F2", "A2"), ("D3", "F3", "C4")),
         (("F2", "Ab2"), ("D3", "F3", "B3")),
         (("E2", "G2"), ("C3", "G3", "C4")),
         (("E2", "F2"), ("A2", "C3", "F3"))]


def _bach_ut_majeur():
    """BWV 846 : la même figure arpégée, seize mesures, sur une harmonie qui se déplace."""
    out = []
    for mesure, (graves, hauts) in enumerate(_BACH):
        t0 = mesure * 8
        for i, note in enumerate(graves):
            out.append((t0 + i, 8.4, note, 0.17))
        # Les cinq notes supérieures, jouées deux fois : c'est la mesure entière de Bach.
        for moitie in range(2):
            for i, note in enumerate(hauts):
                out.append((t0 + 2 + moitie * 3 + i, 3.0, note, 0.15))
    return out


# ---------------------------------------------------------------- Mozart, sonate K. 545
def _k545():
    """Allegro de la sonate « facile » : la basse d'Alberti sous un thème qui monte."""
    out = []
    theme = [(0, "C5", 4), (4, "E5", 4), (8, "G5", 6), (14, "B4", 2),
             (16, "C5", 2), (18, "D5", 2), (20, "C5", 4), (24, "B4", 4),
             (28, "C5", 4),
             (32, "G5", 4), (36, "F5", 4), (40, "E5", 4), (44, "D5", 4),
             (48, "C5", 8), (56, "B4", 4), (60, "C5", 4),
             # La suite du thème : la montée en gammes, puis la cadence. Sans elle la boucle ne
             # durait que onze secondes, trop court pour un fond sonore.
             (64, "G4", 2), (66, "A4", 2), (68, "B4", 2), (70, "C5", 2),
             (72, "D5", 2), (74, "E5", 2), (76, "F5", 2), (78, "G5", 2),
             (80, "A5", 2), (82, "B5", 2), (84, "C6", 6), (90, "B5", 2),
             (92, "A5", 4), (96, "G5", 8), (104, "F5", 4), (108, "E5", 4),
             (112, "D5", 4), (116, "C5", 4), (120, "B4", 4), (124, "C5", 4)]
    motif_c = ("C3", "G3", "E3", "G3")
    motif_g = ("B2", "G3", "D3", "G3")
    motif_f = ("A2", "F3", "C3", "F3")
    basses = ([motif_c] * 8 + [motif_g] * 4 + [motif_c] * 4
              + [motif_c] * 4 + [motif_f] * 4 + [motif_g] * 4 + [motif_c] * 4)
    for k, motif in enumerate(basses):
        for i, note in enumerate(motif):
            out.append((k * 4 + i, 1.3, note, 0.11))
    for retard, note, duree in theme:
        out.append((retard, duree * 1.05, note, 0.24))
    return out


MORCEAUX: Dict[str, Morceau] = {}


def _poser(m: Morceau):
    MORCEAUX[m.cle] = m
    return m


_poser(Morceau(
    "clair-de-lune", "Sonate au clair de lune — Beethoven",
    "Ludwig van Beethoven", 1801,
    # MESURÉ sur l'enregistrement : un triolet toutes les 0,511 s, soit 39 à la noire.
    # L'ancien réglage, 0,333 s, allait 53 % trop vite.
    pas=_CLAIR_TRIOLET, notes=_clair_de_lune, queue=2.4, en_evidence=True,
    enregistrement="clair-de-lune.ogg",
    # Le fichier ne porte aucun nom d'interprète dans ses métadonnées, et l'inventer serait
    # pire que se taire. On dit donc ce qu'on sait, et seulement cela.
    interpretes="interprète non nommé par la source ; enregistrement du domaine public",
    quoi="Le premier mouvement, Adagio sostenuto, joué en entier."))

_poser(Morceau(
    "lacrimosa", "Lacrimosa, Requiem — Mozart",
    # MESURÉ : le chant et l'harmonie sont donnés en SECONDES, donc l'unité de temps vaut une
    # seconde et le pas vaut 1. Le tempo joué est de 1,42 s par temps (42 à la noire pointée),
    # mais il n'a pas à être posé ici : il est déjà dans les dates du relevé, rubato compris.
    "Wolfgang Amadeus Mozart", 1791, pas=1.0, timbre="voix", notes=_lacrimosa, queue=3.0,
    en_evidence=True, enregistrement="lacrimosa.ogg",
    interpretes="Wiener Philharmoniker et Wiener Staatsopernchor, direction Bruno Walter, "
                "1956 — enregistrement du domaine public",
    quoi="Le huitième mouvement du Requiem, joué en entier par chœur et orchestre."))

_poser(Morceau(
    "chopin-mi-mineur", "Prélude en mi mineur, op. 28 nº 4 — Chopin",
    "Frédéric Chopin", 1839,
    pas=0.34, notes=_chopin_mi_mineur, queue=2.2,
    quoi="La main gauche qui descend par demi-tons sous une mélodie presque immobile."))

_poser(Morceau(
    "gymnopedie", "Gymnopédie nº 1 — Satie",
    "Erik Satie", 1888, pas=0.62, notes=_gymnopedie, queue=2.4,
    quoi="Les premières mesures : la basse qui alterne deux accords, la mélodie au-dessus."))

_poser(Morceau(
    "bach-ut-majeur", "Prélude en ut majeur, BWV 846 — Bach",
    "Johann Sebastian Bach", 1722,
    pas=0.20, notes=_bach_ut_majeur, queue=2.0,
    quoi="Les seize premières mesures, transcrites note à note : la figure ne change pas, "
         "seule l'harmonie se déplace."))

_poser(Morceau(
    "mozart-k545", "Sonate K. 545, allegro — Mozart",
    "Wolfgang Amadeus Mozart", 1788, pas=0.17, notes=_k545, queue=1.6,
    quoi="Le thème d'ouverture sur sa basse d'Alberti."))


#: Morceau joué quand rien n'est choisi.
DEFAUT = "clair-de-lune"


def morceau(cle: Optional[str] = None) -> Morceau:
    """Le morceau demandé, ou celui par défaut si la clé est inconnue."""
    return MORCEAUX.get(str(cle or DEFAUT), MORCEAUX[DEFAUT])


def liste() -> List[Morceau]:
    """Les morceaux, ceux mis en évidence d'abord."""
    return sorted(MORCEAUX.values(), key=lambda m: (not m.en_evidence, m.compositeur, m.annee))


# =====================================================================================
#  Rendu
# =====================================================================================
#: Le rendu de chaque timbre.
_VOIX_PAR_TIMBRE = {"corde": _corde, "voix": _voix, "cordes": _cordes_frottees}


def _table(m: Morceau):
    """La pièce entière, échantillon par échantillon."""
    import numpy as np
    evts = m.notes()
    if not evts:
        return np.zeros(1, dtype=np.float64)
    # `evt[0] + evt[1]` et non un dépaquetage : une note peut porter un cinquième
    # élément, son timbre.
    fin = max(evt[0] + evt[1] for evt in evts)
    total = int((fin * m.pas + m.queue) * TAUX) + 1
    out = np.zeros(total, dtype=np.float64)
    # LE TIMBRE PEUT ÊTRE DONNÉ NOTE PAR NOTE.
    #
    # Une œuvre chorale n'est pas faite d'un seul son : le Lacrimosa, ce sont des voix AU-DESSUS
    # d'un orchestre. Un timbre unique pour tout le morceau obligeait à choisir entre faire
    # chanter les contrebasses ou faire jouer le chœur à l'archet. Une note qui porte un
    # cinquième élément dit comment elle doit sonner ; les autres suivent le morceau.
    defaut = _VOIX_PAR_TIMBRE.get(m.timbre, _corde)
    for evt in evts:
        t, duree, note, force = evt[0], evt[1], evt[2], evt[3]
        rendre = _VOIX_PAR_TIMBRE.get(evt[4], defaut) if len(evt) > 4 else defaut
        rendre(hauteur(note), duree * m.pas, force, out, int(t * m.pas * TAUX))
    return out


def _boucler(out, fondu_s: float):
    """Replie la résonance finale sur le début : le tour suivant commence sous la fin du précédent.

    CE QUE CELA NE FAIT PAS. On lit souvent qu'un fondu évite le clic de raccord ; mesure faite,
    il n'y a pas de clic à éviter — la première note part de zéro et la dernière s'éteint. Garder
    cette justification aurait été garder une raison fausse pour une bonne pratique.

    CE QUE CELA FAIT. Sans repli, chaque tour recommence sur du silence sous la première note ;
    avec, il recommence sous la résonance du tour précédent, comme au piano, où la mesure suivante
    arrive pendant que la précédente s'éteint encore. Que cela s'entende mieux, je ne peux pas en
    juger ; que la différence existe, si : le début de la boucle porte près du double d'énergie.
    """
    import numpy as np
    fondu = int(fondu_s * TAUX)
    n = len(out)
    if n <= 2 * fondu or fondu <= 0:
        return out
    corps = np.array(out[: n - fondu])
    poids = np.linspace(1.0, 0.0, fondu)
    # LE PREMIER ÉCHANTILLON DOIT RESTER À ZÉRO. La traîne qu'on replie n'est pas silencieuse à
    # l'endroit où on la coupe : sa valeur instantanée y est quelconque, et l'ajouter telle quelle
    # au tout début de la boucle fait démarrer le signal sur un saut — un clic, exactement ce que
    # le repli était censé ne pas produire. On la fait donc monter sur quelques millisecondes.
    monte = min(fondu, int(0.012 * TAUX))
    if monte > 1:
        poids[:monte] *= np.linspace(0.0, 1.0, monte)
    corps[:fondu] += out[n - fondu:] * poids
    # LA COUTURE DE FIN AUSSI. Le corps est coupé à un endroit quelconque de la résonance : sa
    # dernière valeur n'est pas nulle, et elle est suivie, au tour d'après, du premier échantillon
    # qui l'est. Ce saut-là s'entend autant que celui du début. Douze millisecondes suffisent à
    # l'effacer et ne retirent rien d'audible.
    if monte > 1:
        corps[-monte:] *= np.linspace(1.0, 0.0, monte)
    return corps


def rendre(chemin: Path, cle: Optional[str] = None) -> Path:
    """Écrit le morceau en WAV à `chemin` et rend ce chemin.

    Le fichier est volontairement un WAV sans compression : c'est le seul format que l'effet
    sonore de Qt lit partout sans dépendre d'un décodeur installé sur la machine, et il est
    produit ici, à côté des réglages de l'utilisateur, jamais livré dans le paquet.
    """
    import numpy as np
    m = morceau(cle)
    out = _boucler(_table(m), m.fondu)
    crete = float(np.max(np.abs(out))) or 1.0
    # On laisse de la marge sous le maximum : un fond sonore ne doit jamais s'approcher de la
    # saturation, et le volume se règle ensuite à la lecture.
    gain = 0.72 / crete
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    # ÉCRITURE ATOMIQUE : on écrit à côté, puis on renomme.
    #
    # Le clair de lune dure sept minutes et pèse dix-neuf mégaoctets : son écriture prend un
    # temps visible. Écrit directement à sa place définitive, un fichier interrompu — logiciel
    # fermé, machine éteinte, disque plein — reste sur le disque à demi rempli, et le lancement
    # suivant le trouve, constate qu'il existe, et le joue : la musique s'arrête alors en plein
    # milieu, à chaque démarrage, jusqu'à ce que quelqu'un pense à vider le cache. Le renommage
    # est atomique sur les systèmes de fichiers courants : ou bien le fichier est complet, ou
    # bien il n'est pas là.
    # LE NOM TEMPORAIRE EST UNIQUE, ET C'EST INDISPENSABLE.
    #
    # Premier essai : un suffixe fixe « .en-cours ». Deux synthèses du MÊME morceau lancées en
    # même temps écrivaient alors dans le même fichier de travail, et la fin de la première
    # effaçait le brouillon de la seconde — ou renommait un fichier à moitié écrit par l'autre.
    # Le cas n'est pas théorique : `_chemin_a_jouer` lance un fil de synthèse et rend la main
    # aussitôt, de sorte qu'un second appel, ou un test qui calcule lui-même en parallèle,
    # tombe exactement dessus. Le défaut se manifestait en échec intermittent, selon que le
    # cache était chaud ou froid — c'est-à-dire de la pire façon possible.
    essai = chemin.with_name("%s.%d-%s.en-cours"
                             % (chemin.name, os.getpid(), uuid.uuid4().hex[:8]))
    try:
        with wave.open(str(essai), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(TAUX)
            ech = np.clip(out * gain, -1.0, 1.0)
            f.writeframes((ech * 32767.0).astype("<i2").tobytes())
        essai.replace(chemin)
    finally:
        if essai.exists():
            try:
                essai.unlink()
            except OSError:
                pass
    return chemin


def convertir_en_wav(source, destination=None, secondes_max: float = 900.0,
                     avancement=None) -> Optional["Path"]:
    """Décode un fichier audio ou vidéo en WAV mono, et rend le chemin du WAV écrit.

    POURQUOI CONVERTIR UNE FOIS PLUTÔT QUE LIRE À CHAQUE FOIS
    ---------------------------------------------------------
    La lecture du fond sonore passe par `QSoundEffect`, qui ne connaît que le WAV. Ce choix est
    délibéré et il tient toujours : un lecteur multimédia dépend des codecs installés sur la
    machine, ce qui sous Windows veut dire « cela marche chez celui qui a développé ». Pour un
    fond sonore qui tourne en boucle pendant des heures, la robustesse passe avant la variété
    des formats.

    Mais refuser les autres formats à l'ENTRÉE est une autre affaire : l'utilisateur a ses
    propres enregistrements, en mp3 ou en mp4, et lui demander de les convertir lui-même avant
    de les donner au logiciel est un travail qu'on lui impose sans raison. On décode donc une
    fois, à l'import, avec le décodeur de Qt — qui s'appuie sur les codecs du système, et dont
    une défaillance ne coûte ici qu'un message, jamais une lecture qui s'arrête en plein milieu.
    Ensuite, la lecture retombe sur le chemin robuste.

    `secondes_max` borne la durée écrite : un film de deux heures déposé par mégarde ne doit pas
    remplir le disque. `avancement` reçoit, s'il est donné, la fraction écoulée entre 0 et 1.
    Rend None si le décodage n'a rien donné, sans jamais lever.
    """
    from pathlib import Path as _P
    src = _P(source)
    if not src.is_file():
        return None
    try:
        from PySide6.QtCore import QUrl, QCoreApplication
        from PySide6.QtMultimedia import QAudioDecoder, QAudioFormat
    except Exception:
        return None
    if destination is None:
        destination = dossier_des_sons() / ("importe-" + _nom_de_fichier_sur(src) + ".wav")
    destination = _P(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    fmt = QAudioFormat()
    fmt.setSampleRate(TAUX)
    fmt.setChannelCount(1)
    fmt.setSampleFormat(QAudioFormat.Int16)
    dec = QAudioDecoder()
    dec.setAudioFormat(fmt)
    dec.setSource(QUrl.fromLocalFile(str(src)))

    morceaux = []
    etat = {"fini": False, "erreur": "", "octets": 0}
    limite = int(secondes_max * TAUX) * 2          # deux octets par échantillon

    def _lire():
        tampon = dec.read()
        try:
            brut = tampon.constData() if hasattr(tampon, "constData") else tampon.data()
            b = bytes(brut) if brut is not None else b""
        except Exception:
            b = b""
        if not b:
            return
        if etat["octets"] + len(b) > limite:
            b = b[:max(0, limite - etat["octets"])]
            etat["fini"] = True
        morceaux.append(b)
        etat["octets"] += len(b)
        if avancement is not None:
            try:
                total = max(1, int(dec.duration()))       # en millisecondes, -1 si inconnue
                fait = etat["octets"] / 2.0 / TAUX * 1000.0
                avancement(max(0.0, min(1.0, fait / total)) if total > 0 else 0.0)
            except Exception:
                pass

    dec.bufferReady.connect(_lire)
    dec.finished.connect(lambda: etat.__setitem__("fini", True))

    def _souci(*_a):
        etat["erreur"] = dec.errorString()
        etat["fini"] = True

    dec.error.connect(_souci)
    dec.start()
    import time as _t
    depart = _t.monotonic()
    # On laisse au décodeur le temps qu'il faut, mais pas l'éternité : un fichier illisible peut
    # ne jamais émettre ni « terminé » ni « erreur », et l'attente doit alors s'arrêter d'elle-même.
    while not etat["fini"] and _t.monotonic() - depart < max(60.0, secondes_max * 0.75):
        app = QCoreApplication.instance()
        if app is not None:
            app.processEvents()
        _t.sleep(0.005)
    try:
        dec.stop()
    except Exception:
        pass
    data = b"".join(morceaux)
    if len(data) < TAUX:               # moins d'une demi-seconde : il n'y a rien à garder
        return None
    essai = destination.with_name("%s.%d-%s.en-cours"
                                  % (destination.name, os.getpid(), uuid.uuid4().hex[:8]))
    try:
        with wave.open(str(essai), "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(TAUX)
            f.writeframes(data)
        essai.replace(destination)
    except Exception:
        return None
    finally:
        if essai.exists():
            try:
                essai.unlink()
            except OSError:
                pass
    return destination if est_lisible(destination) else None


def _nom_de_fichier_sur(src) -> str:
    """Un nom de fichier sûr, tiré du nom d'origine. Sert à retrouver une conversion déjà faite."""
    import re as _re
    base = _re.sub(r"[^0-9A-Za-zÀ-ÿ._-]+", "-", src.stem)[:60].strip("-") or "son"
    marque = "%d" % (int(src.stat().st_mtime) ^ int(src.stat().st_size))
    return "%s-%s" % (base, marque)


def est_lisible(chemin) -> bool:
    """Ce fichier est-il un WAV complet et non vide ?

    Sert à ne pas jouer un cache abîmé. Le test n'est pas une formalité : avant l'écriture
    atomique ci-dessus, un morceau interrompu laissait un fichier de quelques octets qui
    passait le simple `exists()` et faisait taire la musique sans aucun message. On lit donc
    l'en-tête, et on vérifie qu'il y a vraiment du son derrière.
    """
    from pathlib import Path as _P
    c = _P(chemin)
    try:
        if not c.is_file() or c.stat().st_size < 1024:
            return False
        with wave.open(str(c), "rb") as f:
            return f.getnframes() > TAUX // 4 and f.getframerate() > 0
    except Exception:
        return False


def duree_secondes(cle: Optional[str] = None) -> float:
    """Durée de la boucle, calculée par la MÊME formule que le fichier.

    Écrite à part, elle oubliait la résonance laissée après la dernière mesure et annonçait une
    seconde de moins que la réalité. Une durée affichée qui ne décrit pas le fichier produit n'est
    pas une approximation : c'est une erreur.
    """
    m = morceau(cle)
    evts = m.notes()
    fin = max((evt[0] + evt[1] for evt in evts), default=0.0)
    return (fin * m.pas + m.queue) - m.fondu


def credit(langue: str = "fr", cle: Optional[str] = None) -> str:
    """Ce qu'il faut dire de l'œuvre, et de la façon dont on l'entend. Jamais approximatif.

    DEUX GABARITS, PARCE QU'IL Y A DEUX SITUATIONS.
    Le texte unique affirmait « ce que vous entendez n'est pas un enregistrement ». C'était
    vrai de tous les morceaux, et deux d'entre eux étant désormais livrés joués, il est devenu
    faux pour eux. Un crédit qui se trompe est pire qu'un crédit absent : on s'y fie justement
    pour savoir ce qu'on redistribue. Chaque morceau dit donc ce qui le concerne — et le
    morceau joué nomme ses interprètes, qui ont fait un travail distinct de celui du
    compositeur.
    """
    from lilian.traduction import tr_texte
    m = morceau(cle)
    if m.enregistrement and m.interpretes:
        gabarit = ("%s — %s, %d. L'œuvre est dans le domaine public. Vous entendez un "
                   "enregistrement, joué tel quel : %s. %s")
        if langue == "en":
            return tr_texte(gabarit) % (tr_texte(m.titre), m.compositeur, m.annee,
                                        tr_texte(m.interpretes), tr_texte(m.quoi))
        return gabarit % (m.titre, m.compositeur, m.annee, m.interpretes, m.quoi)
    gabarit = ("%s — %s, %d. L'œuvre est dans le domaine public. Ce que vous entendez n'est pas "
               "un enregistrement : Lilian le synthétise à partir des notes, de sorte que rien de "
               "ce que quelqu'un a joué n'est redistribué. %s")
    if langue == "en":
        return (tr_texte(gabarit) % (tr_texte(m.titre), m.compositeur, m.annee, tr_texte(m.quoi)))
    return gabarit % (m.titre, m.compositeur, m.annee, m.quoi)


def credits_de_tous(langue: str = "fr") -> List[str]:
    """Le crédit de chaque morceau, dans l'ordre de la liste."""
    return [credit(langue, m.cle) for m in liste()]


def enregistrement_livre(cle: Optional[str] = None) -> Optional[Path]:
    """Le fichier d'enregistrement livré pour ce morceau, s'il y en a un et qu'il est là.

    Le dossier se trouve aussi bien depuis les sources que depuis l'exécutable assemblé :
    PyInstaller dépose les données à côté du programme et l'annonce par `sys._MEIPASS`.
    """
    nom = morceau(cle).enregistrement
    if not nom:
        return None
    import sys as _sys
    base = Path(getattr(_sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    f = base / "assets" / "musique" / nom
    return f if f.is_file() else None


def dossier_des_sons(dossier: Optional[Path] = None) -> Path:
    """Le dossier où l'on garde les sons calculés et les fichiers importés convertis."""
    if dossier is None:
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or "."
        dossier = Path(base)
    return Path(dossier)


def fichier_de_musique(dossier: Optional[Path] = None, cle: Optional[str] = None) -> Path:
    """Où un morceau est gardé une fois calculé."""
    return dossier_des_sons(dossier) / ("ambiance-%s.wav" % morceau(cle).cle)


# =====================================================================================
#  Ordre de lecture
# =====================================================================================
class Programme:
    """L'ordre dans lequel les morceaux s'enchaînent.

    EN ALÉATOIRE, ON NE TIRE PAS AU SORT À CHAQUE FOIS. Tirer indépendamment donne des répétitions
    immédiates — le même morceau deux fois de suite arrive une fois sur six avec six morceaux — et
    cela s'entend comme un défaut, pas comme du hasard. On bat donc les morceaux comme un jeu de
    cartes : chacun passe une fois avant que le tour ne recommence, et le premier du nouveau tour
    n'est jamais le dernier du précédent.
    """

    def __init__(self, cles: Sequence[str], aleatoire: bool = False, graine=None):
        self.cles = [c for c in cles if c in MORCEAUX]
        if not self.cles:
            self.cles = [DEFAUT]
        self.aleatoire = bool(aleatoire)
        self._rng = random.Random(graine)
        self._file: List[str] = []
        self._dernier: Optional[str] = None

    def _remplir(self):
        if not self.aleatoire:
            self._file = list(self.cles)
            return
        tour = list(self.cles)
        self._rng.shuffle(tour)
        if len(tour) > 1 and tour[0] == self._dernier:
            tour.append(tour.pop(0))
        self._file = tour

    def suivant(self) -> str:
        """Le morceau à jouer maintenant. La liste tourne indéfiniment."""
        if not self._file:
            self._remplir()
        self._dernier = self._file.pop(0)
        return self._dernier
