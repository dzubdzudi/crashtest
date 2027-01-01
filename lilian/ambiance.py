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
import random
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
    quoi: str = ""                  # ce que la réduction contient


def _notes_de(motif, depart: float, duree: float, force: float):
    """Une note par nom : [(temps, durée, nom, force)]."""
    return [(depart, duree, n, force) for n in motif]


# ---------------------------------------------------------------- Beethoven, clair de lune
#: Harmonie de chaque DEMI-MESURE : (arpège de la main droite, octave de la main gauche).
#: L'ouverture tient deux mesures sur l'accord de do dièse mineur, puis la troisième mesure change
#: d'accord en son milieu — ce que la première version ne savait pas faire, faute de pouvoir
#: découper une mesure en deux.
_CLAIR_DE_LUNE = [
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),      # mesure 1
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),      # mesure 2
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),
    (("A3", "C#4", "E4"), ("A1", "A0")),         # mesure 3 : la majeur…
    (("F#3", "A3", "D4"), ("F#1", "F#0")),       #            … puis ré majeur sur fa dièse
    (("G#3", "B#3", "F#4"), ("G#1", "G#0")),     # mesure 4 : la dominante
    (("G#3", "C#4", "F#4"), ("G#1", "G#0")),
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),      # mesure 5 : retour, la mélodie entre
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),      # mesure 6
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),
    (("A3", "C#4", "E4"), ("A1", "A0")),         # mesure 7
    (("F#3", "A3", "D4"), ("F#1", "F#0")),
    (("G#3", "B#3", "F#4"), ("G#1", "G#0")),     # mesure 8
    (("G#3", "C#4", "E4"), ("C#2", "C#1")),
]

#: La mélodie — le sol dièse répété en valeurs pointées — entre à la cinquième mesure.
#: (mesure, retard en triolets, note, durée en triolets)
_MELODIE_LUNE = ((4, 0, "G#4", 9), (4, 9, "G#4", 3),
                 (5, 0, "G#4", 9), (5, 9, "G#4", 3),
                 (6, 0, "G#4", 9), (6, 9, "A4", 3),
                 (7, 0, "G#4", 12))


def _clair_de_lune():
    """Ouverture du premier mouvement : triolets continus, octaves tenues, mélodie pointée."""
    out = []
    par_demi = 6                                  # six triolets par demi-mesure
    for k, (arpege, basse) in enumerate(_CLAIR_DE_LUNE):
        t0 = k * par_demi
        for note in basse:
            # L'octave soutient, elle ne domine pas : un do dièse 1 porte beaucoup d'énergie et
            # presque aucune information, et sur des haut-parleurs d'ordinateur il ne resterait
            # qu'un bourdon.
            out.append((t0, par_demi * 1.2, note, 0.15))
        for groupe in range(par_demi // 3):
            for i, note in enumerate(arpege):
                out.append((t0 + groupe * 3 + i, 3.4, note, 0.22))
    for mesure, retard, note, duree in _MELODIE_LUNE:
        out.append((mesure * 12 + retard, duree * 1.1, note, 0.30))
    return out


# ---------------------------------------------------------------- Mozart, Lacrimosa
#: Progression des deux premières mesures : ré mineur, puis la marche qui monte.
_LACRIMOSA_ACCORDS = [("D3", "F3", "A3"), ("D3", "F3", "A3"),
                      ("Bb2", "D3", "G3"), ("A2", "C#3", "E3"),
                      ("D3", "F3", "A3"), ("D3", "F3", "A3"),
                      ("G2", "Bb2", "E3"), ("A2", "C#3", "G3"),
                      ("D3", "F3", "A3")]

#: Le soupir : deux notes liées qui montent. C'est la figure des cordes des DEUX PREMIÈRES
#: MESURES, celle qu'on entend avant que les voix n'entrent. Elle reste ici parce que le chœur
#: entre après elle, et non à sa place.
_LACRIMOSA_SOUPIRS = ["A3", "Bb3", "Bb3", "C4", "C4", "D4", "D4", "E4",
                      "E4", "F4", "F4", "G4", "G4", "A4", "A4", "Bb4"]

#: LA LIGNE DE CHANT DU CHŒUR — la voix de soprano, phrase par phrase.
#:
#: Ce qui est écrit ici suit la description concordante de deux relevés de la partition :
#: 12/8 à quatre temps lents, Larghetto, ré mineur, vingt-sept mesures ; les quatre voix entrent
#: ensemble à la mesure 3, après deux mesures de cordes ; « Lacrimosa dies illa » se tient
#: surtout sur ré ; « qua resurget ex favilla » remonte du ré à l'octave, une note brève par
#: temps avec un silence après chacune ; « judicandus homo reus » monte PAR DEMI-TONS
#: (mi♭, mi, fa, fa♯, sol, sol♯) jusqu'à l'unique la aigu, sur le « re- » du premier « reus »,
#: en croissant jusqu'au forte ; « Huic ergo parce Deus » avance en notes longues et égales ;
#: l'unique do♯ grave tombe sur le « re- » du dernier « requiem » ; l'Amen est fait de deux
#: accords longs, une mesure chacun, de sol mineur à ré majeur.
#:
#: Ce que je ne peux PAS garantir : le rythme exact de chaque syllabe et les notes intérieures
#: des phrases que les relevés décrivent sans les énumérer. L'arc est juste ; une transcription
#: mesure à mesure demanderait la partition elle-même. Et je ne peux pas écouter ce que je
#: produis — seules les propriétés mesurables (hauteurs, durées, ambitus) sont vérifiées ici.
_LACRIMOSA_CHANT = [
    # (temps, durée en temps, note, syllabe)   — un temps = une noire pointée du 12/8
    # mes. 3-4 : « La-cri-mo-sa di-es il-la », surtout sur ré, entrée piano
    (8.0, 1.0, "D4", "La"), (9.0, 1.0, "D4", "cri"), (10.0, 1.0, "F4", "mo"), (11.0, 1.0, "D4", "sa"),
    (12.0, 1.0, "D4", "di"), (13.0, 1.0, "E4", "es"), (14.0, 1.5, "D4", "il"), (15.5, 0.5, "E4", "la"),
    # mes. 5-6 : « qua re-sur-get ex fa-vil-la », du ré au ré, une note brève par temps
    (16.0, 0.55, "D4", "qua"), (17.0, 0.55, "E4", "re"), (18.0, 0.55, "F4", "sur"), (19.0, 0.55, "G4", "get"),
    (20.0, 0.55, "A4", "ex"), (21.0, 0.55, "B4", "fa"), (22.0, 0.55, "C5", "vil"), (23.0, 0.9, "D5", "la"),
    # mes. 7-8 : « ju-di-can-dus ho-mo re-us », montée par demi-tons jusqu'au la aigu
    (24.0, 0.9, "Eb5", "ju"), (25.0, 0.9, "E5", "di"), (26.0, 0.9, "F5", "can"), (27.0, 0.9, "F#5", "dus"),
    (28.0, 0.9, "G5", "ho"), (29.0, 0.9, "G#5", "mo"), (30.0, 1.6, "A5", "re"), (31.6, 0.4, "A4", "us"),
    # mes. 9-12 : la reprise du même texte, plus bas — le chœur redit les deux premières phrases
    (32.0, 1.0, "D4", "La"), (33.0, 1.0, "D4", "cri"), (34.0, 1.0, "F4", "mo"), (35.0, 1.0, "D4", "sa"),
    (36.0, 1.0, "A4", "di"), (37.0, 1.0, "G4", "es"), (38.0, 1.5, "F4", "il"), (39.5, 0.5, "E4", "la"),
    (40.0, 0.55, "D4", "qua"), (41.0, 0.55, "E4", "re"), (42.0, 0.55, "F4", "sur"), (43.0, 0.55, "G4", "get"),
    (44.0, 0.55, "A4", "ex"), (45.0, 0.55, "Bb4", "fa"), (46.0, 0.55, "A4", "vil"), (47.0, 0.9, "G4", "la"),
    # mes. 13-16 : « Huic er-go par-ce De-us », notes longues et égales, une par temps
    (48.0, 1.0, "F4", "Hu"), (49.0, 1.0, "G4", "ic"), (50.0, 1.0, "A4", "er"), (51.0, 1.0, "A4", "go"),
    (52.0, 1.0, "Bb4", "par"), (53.0, 1.0, "A4", "ce"), (54.0, 1.6, "G4", "De"), (55.6, 0.4, "F4", "us"),
    # mes. 17-20 : « pi-e Je-su Do-mi-ne »
    (56.0, 1.2, "A4", "pi"), (57.2, 0.8, "G4", "e"), (58.0, 1.2, "F4", "Je"), (59.2, 0.8, "E4", "su"),
    (60.0, 1.0, "D4", "Do"), (61.0, 1.0, "F4", "mi"), (62.0, 2.0, "E4", "ne"),
    # mes. 21-24 : « do-na e-is re-qui-em » — la musique du début revient ;
    #              l'unique do♯ grave sur le « re- » du dernier « requiem »
    (64.0, 1.0, "D4", "do"), (65.0, 1.0, "D4", "na"), (66.0, 1.0, "F4", "e"), (67.0, 1.0, "D4", "is"),
    (68.0, 1.2, "E4", "re"), (69.2, 0.8, "D4", "qui"), (70.0, 2.0, "D4", "em"),
    (72.0, 1.0, "D4", "do"), (73.0, 1.0, "F4", "na"), (74.0, 1.0, "E4", "e"), (75.0, 1.0, "D4", "is"),
    (76.0, 1.4, "C#4", "re"), (77.4, 0.6, "D4", "qui"), (78.0, 2.0, "E4", "em"),
    # mes. 25-27 : l'Amen — deux accords longs, une mesure chacun, sol mineur puis ré majeur
    (80.0, 3.6, "D5", "A"), (84.0, 4.0, "D5", "men"),
]

#: Deux contraintes que les relevés posent explicitement et que le code respecte, vérifiées par
#: un test : l'ambitus de la soprano va de DO♯4 à LA5, et ces deux notes extrêmes ne paraissent
#: QU'UNE FOIS chacune — le la aigu sur le « re- » du premier « reus », le do♯ grave sur le
#: « re- » du dernier « requiem ». Une note hors de cet ambitus, ou un deuxième do♯ grave,
#: signalerait une ligne écrite de mémoire plutôt que relevée.

#: L'harmonie sous le chant. Un accord par mesure de 12/8 (quatre temps), balancé en croches
#: comme le fait l'accompagnement du mouvement. Le dernier couple est celui de l'Amen :
#: sol mineur, puis ré MAJEUR — la tierce picarde sur laquelle le mouvement se ferme.
_LACRIMOSA_ACCORDS = [
    ("D3", "F3", "A3"), ("D3", "F3", "A3"),          # mes. 1-2, les cordes seules
    ("D3", "F3", "A3"), ("A2", "C#3", "E3"),         # mes. 3-4
    ("D3", "F3", "A3"), ("G2", "Bb2", "D3"),         # mes. 5-6
    ("Eb3", "G3", "Bb3"), ("A2", "C#3", "E3"),       # mes. 7-8, la montée chromatique
    ("D3", "F3", "A3"), ("A2", "C#3", "E3"),         # mes. 9-10
    ("Bb2", "D3", "F3"), ("G2", "Bb2", "E3"),        # mes. 11-12
    ("F3", "A3", "C4"), ("Bb2", "D3", "F3"),         # mes. 13-14
    ("G2", "Bb2", "D3"), ("A2", "C#3", "E3"),        # mes. 15-16
    ("D3", "F3", "A3"), ("A2", "C#3", "E3"),         # mes. 17-18
    ("Bb2", "D3", "F3"), ("A2", "C#3", "E3"),        # mes. 19-20
    ("D3", "F3", "A3"), ("D3", "F3", "A3"),          # mes. 21-22
    ("G2", "Bb2", "D3"), ("A2", "C#3", "E3"),        # mes. 23-24
    ("G2", "Bb2", "D3"),                             # mes. 25, Amen I : sol mineur
    ("D3", "F#3", "A3"),                             # mes. 26, Amen II : ré MAJEUR
]

#: Temps par mesure du 12/8 ressenti à quatre.
_LACRIMOSA_TEMPS_PAR_MESURE = 4


def _lacrimosa():
    """La ligne de chant du chœur, précédée de ses deux mesures de cordes.

    Ce qui était écrit ici n'était QUE l'introduction d'orchestre, et le disait. C'est maintenant
    le « Lacrimosa dies illa » lui-même : le chœur entre à la troisième mesure, comme dans la
    partition, et la montée par demi-tons de « judicandus homo reus » va chercher l'unique la
    aigu sur « reus ». Voir `_LACRIMOSA_CHANT` pour ce qui est vérifié et ce qui ne l'est pas.
    """
    out = []
    tpm = _LACRIMOSA_TEMPS_PAR_MESURE
    for k, accord in enumerate(_LACRIMOSA_ACCORDS):
        t0 = k * tpm
        for note in accord:
            out.append((t0, tpm * 0.96, note, 0.085))
        basse = accord[0].replace("3", "2").replace("2", "1")
        out.append((t0, tpm * 0.98, basse, 0.075))
    # Les deux mesures de cordes : la figure qui monte par soupirs, deux notes par temps.
    for i, note in enumerate(_LACRIMOSA_SOUPIRS):
        out.append((i * 0.5, 0.95, note, min(0.12 + 0.008 * i, 0.22)))
    # La voix. Le crescendo est écrit dans la partition sur « judicandus homo reus » : il est donc
    # porté par la force de chaque note, et non par un réglage global.
    for t0, duree, note, _syllabe in _LACRIMOSA_CHANT:
        if 24.0 <= t0 < 32.0:                      # « judicandus homo reus » : crescendo au forte
            force = 0.22 + 0.030 * (t0 - 24.0)
        elif t0 >= 80.0:                           # l'Amen, tenu et large
            force = 0.26
        else:
            force = 0.21
        out.append((t0, duree, note, min(force, 0.40)))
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
    # Adagio sostenuto : environ 54 à la noire, donc trois triolets par seconde.
    pas=0.333, notes=_clair_de_lune, queue=2.0, en_evidence=True,
    quoi="Ouverture du premier mouvement : les triolets continus, les octaves tenues et la "
         "mélodie pointée qui entre à la cinquième mesure."))

_poser(Morceau(
    "lacrimosa", "Lacrimosa, Requiem — Mozart",
    # UN TEMPS = UNE NOIRE POINTÉE DU 12/8, et le Larghetto est donné à 44-48 à la noire pointée
    # par les deux relevés consultés. 60/46 = 1,304 s par temps. L'ancien réglage valait 0,46 s
    # par unité sur six unités par mesure, soit 87 à la noire pointée : le double du tempo écrit.
    "Wolfgang Amadeus Mozart", 1791, pas=60.0 / 46.0, notes=_lacrimosa, queue=3.0, en_evidence=True,
    quoi="La ligne de chant du chœur : « Lacrimosa dies illa », avec la montée par demi-tons de "
         "« judicandus homo reus » jusqu'à l'unique la aigu. Les deux mesures de cordes qui "
         "ouvrent le mouvement la précèdent, comme dans la partition."))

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
def _table(m: Morceau):
    """La pièce entière, échantillon par échantillon."""
    import numpy as np
    evts = m.notes()
    if not evts:
        return np.zeros(1, dtype=np.float64)
    fin = max(t + d for t, d, _n, _f in evts)
    total = int((fin * m.pas + m.queue) * TAUX) + 1
    out = np.zeros(total, dtype=np.float64)
    for t, duree, note, force in evts:
        _corde(hauteur(note), duree * m.pas, force, out, int(t * m.pas * TAUX))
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
    with wave.open(str(chemin), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(TAUX)
        ech = np.clip(out * gain, -1.0, 1.0)
        f.writeframes((ech * 32767.0).astype("<i2").tobytes())
    return chemin


def duree_secondes(cle: Optional[str] = None) -> float:
    """Durée de la boucle, calculée par la MÊME formule que le fichier.

    Écrite à part, elle oubliait la résonance laissée après la dernière mesure et annonçait une
    seconde de moins que la réalité. Une durée affichée qui ne décrit pas le fichier produit n'est
    pas une approximation : c'est une erreur.
    """
    m = morceau(cle)
    evts = m.notes()
    fin = max((t + d for t, d, _n, _f in evts), default=0.0)
    return (fin * m.pas + m.queue) - m.fondu


def credit(langue: str = "fr", cle: Optional[str] = None) -> str:
    """Ce qu'il faut dire de l'œuvre et de sa synthèse. Jamais approximatif."""
    from lilian.traduction import tr_texte
    m = morceau(cle)
    gabarit = ("%s — %s, %d. L'œuvre est dans le domaine public. Ce que vous entendez n'est pas "
               "un enregistrement : Lilian le synthétise à partir des notes, de sorte que rien de "
               "ce que quelqu'un a joué n'est redistribué. %s")
    if langue == "en":
        return (tr_texte(gabarit) % (tr_texte(m.titre), m.compositeur, m.annee, tr_texte(m.quoi)))
    return gabarit % (m.titre, m.compositeur, m.annee, m.quoi)


def credits_de_tous(langue: str = "fr") -> List[str]:
    """Le crédit de chaque morceau, dans l'ordre de la liste."""
    return [credit(langue, m.cle) for m in liste()]


def fichier_de_musique(dossier: Optional[Path] = None, cle: Optional[str] = None) -> Path:
    """Où un morceau est gardé une fois calculé."""
    if dossier is None:
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or "."
        dossier = Path(base)
    return Path(dossier) / ("ambiance-%s.wav" % morceau(cle).cle)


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
