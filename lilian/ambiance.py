# -*- coding: utf-8 -*-
"""Musique d'ambiance : Lilian joue lui-même, plutôt que de distribuer un enregistrement.

POURQUOI LILIAN SYNTHÉTISE AU LIEU D'EMBARQUER UN FICHIER. La sonate « au clair de lune » a été
composée en 1801 : l'ŒUVRE est dans le domaine public, et personne n'a plus de droits dessus. Mais
un ENREGISTREMENT est une œuvre distincte, avec ses propres droits — ceux de l'interprète et du
producteur — et ils durent, eux, plusieurs décennies. Joindre au paquet un fichier trouvé quelque
part reviendrait donc à redistribuer l'enregistrement de quelqu'un, ce que Lilian ne peut pas faire
en restant libre de redistribution.

Il reste un chemin, et c'est le bon : écrire les notes et les jouer. Les notes relèvent de l'œuvre,
donc du domaine public ; le son produit est fabriqué par Lilian, donc libre comme le reste. Rien
n'est téléchargé, rien n'est embarqué, et le paquet ne grossit pas d'un octet — la musique est
calculée à la première écoute et gardée dans le dossier de l'utilisateur.

CE QUI EST JOUÉ, EXACTEMENT. La figure d'ouverture du premier mouvement — l'arpège en triolets de
la main droite sur les octaves de la main gauche — et son squelette harmonique : i, VI, V⁷, i, en
do dièse mineur. Ce n'est PAS une transcription du mouvement entier, et ce n'est pas une
interprétation : c'est un fond sonore qui cite l'ouverture. Qui veut la sonate entière, jouée par
un pianiste, désigne son propre fichier dans les réglages — Lilian le lit sans en redistribuer
quoi que ce soit.

LE SYNTHÉTISEUR. Un son de piano se décrit honnêtement par peu de choses : des partiels dont le
rang n'est pas tout à fait entier (la corde est raide, donc inharmonique), qui s'éteignent d'autant
plus vite qu'ils sont aigus, et une attaque brève. C'est ce que fait `_corde` ci-dessous. Ce n'est
pas un piano ; c'est un son de corde pincée assez doux pour qu'on l'oublie en travaillant, ce qui
est précisément ce qu'on demande à une musique d'ambiance.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Optional, Sequence, Tuple

#: Fréquence d'échantillonnage. 22 050 Hz suffit très largement pour des notes de piano graves et
#: médiums, et divise par deux la taille du fichier comme le temps de calcul.
TAUX = 22050

#: Durée d'un triolet de croche, en secondes. L'indication est « Adagio sostenuto » : on prend un
#: tempo lent, celui qu'on entend le plus souvent, sans chercher à imiter une interprétation.
PAS = 0.235

#: Demi-tons depuis le la₄ (440 Hz) pour chaque note nommée. Les altérations sont écrites comme
#: dans la partition — si dièse, et non do — parce que c'est ce que dit l'harmonie : le si dièse est
#: la sensible de do dièse mineur, et l'appeler do effacerait la raison de sa présence.
_DEMI_TONS = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "E#": -4, "F": -4, "F#": -3,
              "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2, "B#": 3}


def hauteur(nom: str) -> float:
    """Fréquence d'une note écrite « G#3 », en hertz, tempérament égal."""
    i = len(nom) - 1
    while i > 0 and not nom[i].isdigit() and nom[i] != "-":
        i -= 1
    lettre, octave = nom[:i], int(nom[i:])
    return 440.0 * (2.0 ** ((_DEMI_TONS[lettre] + (octave - 4) * 12) / 12.0))


#: Les quatre accords du squelette, chacun donné par son arpège de main droite (trois notes, jouées
#: en triolets) et son octave de main gauche. L'ordre des notes est celui de la partition : la
#: basse, puis l'arpège qui monte.
#:
#: i   — do dièse mineur, premier renversement à la main droite : sol dièse, do dièse, mi
#: VI  — la majeur
#: V⁷  — sol dièse septième : sol dièse, si dièse (la sensible), fa dièse
ACCORDS: Sequence[Tuple[str, Tuple[str, str, str], Tuple[str, str]]] = (
    ("i",  ("G#3", "C#4", "E4"),  ("C#2", "C#1")),
    ("VI", ("A3",  "C#4", "E4"),  ("A1",  "A0")),
    ("V7", ("G#3", "B#3", "F#4"), ("G#1", "G#0")),
    ("i",  ("G#3", "C#4", "E4"),  ("C#2", "C#1")),
)

#: Suite des accords, chacun tenu deux mesures comme à l'ouverture.
SUITE = (0, 0, 1, 1, 2, 2, 3, 3)

#: Nombre de triolets par mesure : quatre groupes de trois.
TRIOLETS_PAR_MESURE = 4

#: La mélodie — le sol dièse répété, en valeurs pointées — entre après les quatre premières mesures,
#: comme dans la partition. (mesure, retard en triolets, note, durée en triolets)
MELODIE: Sequence[Tuple[int, int, str, int]] = (
    (4, 0, "G#4", 9), (4, 9, "G#4", 3),
    (5, 0, "G#4", 9), (5, 9, "G#4", 3),
    (6, 0, "G#4", 9), (6, 9, "A4", 3),
    (7, 0, "G#4", 12),
)


#: Partiels du son de corde : (rang, vitesse d'extinction, poids).
#:
#: Les aigus s'éteignent plus vite que les graves — c'est ce qui fait qu'une corde s'assombrit en
#: mourant au lieu de pâlir.
PARTIELS = ((1.0, 1.00, 1.0), (2.0, 1.4, 0.42), (3.0, 1.9, 0.22),
            (4.0, 2.6, 0.11), (5.0, 3.4, 0.055), (6.0, 4.3, 0.025))


def _corde(freq: float, duree: float, force: float, out, depart: int) -> None:
    """Ajoute une note à la table.

    Le calcul est vectorisé : écrit en boucles Python, il demandait quatre secondes pour vingt-deux
    secondes de musique — supportable une fois, mais c'est justement le genre d'attente inexpliquée
    au premier lancement qui fait croire à un blocage. Le rang des partiels est légèrement
    supérieur à un entier, parce qu'une corde raide ne vibre pas exactement en multiples de sa
    fondamentale.
    """
    import numpy as np
    n = min(int(duree * TAUX), len(out) - depart)
    if n <= 0:
        return
    k = np.arange(n, dtype=np.float64)
    attaque = max(1, int(0.012 * TAUX))
    montee = np.minimum(k / attaque, 1.0)
    bout = np.zeros(n)
    for rang, vitesse, poids in PARTIELS:
        # Inharmonicité : le partiel de rang n est un peu plus haut que n fois la fondamentale.
        f = freq * rang * (1.0 + 0.00035 * rang * rang)
        if f > TAUX * 0.45:
            break
        w = 2.0 * math.pi * f / TAUX
        tau = TAUX * (3.2 / vitesse)
        bout += (poids * force) * np.exp(-k / tau) * np.sin(w * k)
    out[depart:depart + n] += bout * montee


#: Résonance laissée après la dernière mesure, en secondes : la boucle s'y replie.
QUEUE = 1.0
#: Longueur du fondu enchaîné de la fin sur le début, en secondes.
FONDU = 1.6


def _table():
    """La pièce entière, échantillon par échantillon."""
    import numpy as np
    par_mesure = TRIOLETS_PAR_MESURE * 3
    total = int((len(SUITE) * par_mesure * PAS + QUEUE) * TAUX)
    out = np.zeros(total, dtype=np.float64)
    for mesure, idx in enumerate(SUITE):
        _nom, arpege, basse = ACCORDS[idx]
        debut = mesure * par_mesure
        # Main gauche : l'octave, tenue toute la mesure, EN PÉDALE ET NON AU PREMIER PLAN.
        #
        # À poids égal, les deux notes graves écrasaient tout : un do dièse 1 à 35 Hz porte
        # beaucoup d'énergie et presque aucune information, et sur des haut-parleurs
        # d'ordinateur portable il ne reste qu'un bourdon. C'est l'arpège qui porte la figure ;
        # l'octave le soutient.
        for note in basse:
            _corde(hauteur(note), PAS * par_mesure * 1.15, 0.15, out,
                   int(debut * PAS * TAUX))
        # Main droite : l'arpège en triolets, quatre fois.
        for groupe in range(TRIOLETS_PAR_MESURE):
            for i, note in enumerate(arpege):
                pos = debut + groupe * 3 + i
                _corde(hauteur(note), PAS * 3.4, 0.22, out, int(pos * PAS * TAUX))
    for mesure, retard, note, duree in MELODIE:
        pos = mesure * par_mesure + retard
        _corde(hauteur(note), PAS * duree * 1.1, 0.30, out, int(pos * PAS * TAUX))
    return out


def _boucler(out):
    """Replie la résonance finale sur le début : le tour suivant commence sous la fin du précédent.

    CE QUE CELA NE FAIT PAS, contrairement à ce qui était écrit ici d'abord. On lit souvent qu'un
    fondu évite le clic de raccord ; mesure faite, il n'y a pas de clic à éviter : la première note
    part de zéro et la dernière s'éteint, si bien que les deux bouts se raccordent déjà à un niveau
    comparable (0,11 contre 0,12 en valeur efficace sur cinquante millisecondes). Garder cette
    justification aurait été garder une raison fausse pour une bonne pratique.

    CE QUE CELA FAIT. Sans repli, chaque tour recommence sur du silence sous la première note ;
    avec, il recommence sous la résonance du tour précédent — ce qui est ce qu'on entend d'un
    piano, où la mesure suivante arrive pendant que la précédente s'éteint encore. La différence se
    mesure : le début de la boucle porte près du double d'énergie. Qu'elle s'entende mieux, je ne
    peux pas en juger ; qu'elle existe, oui.
    """
    import numpy as np
    fondu = int(FONDU * TAUX)
    n = len(out)
    if n <= 2 * fondu:
        return out
    corps = np.array(out[: n - fondu])
    poids = np.linspace(1.0, 0.0, fondu)
    corps[:fondu] += out[n - fondu:] * poids
    return corps


def rendre(chemin: Path) -> Path:
    """Écrit la musique en WAV à `chemin` et rend ce chemin.

    Le fichier est volontairement un WAV sans compression : c'est le seul format que l'effet sonore
    de Qt lit partout sans dépendre d'un décodeur installé sur la machine, et il est produit ici, à
    côté des réglages de l'utilisateur, jamais livré dans le paquet.
    """
    import numpy as np
    out = _boucler(_table())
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


def duree_secondes() -> float:
    """Durée de la boucle, calculée par la MÊME formule que le fichier.

    Écrite à part, elle oubliait la résonance laissée après la dernière mesure et annonçait une
    seconde de moins que la réalité. Une durée affichée qui ne décrit pas le fichier produit n'est
    pas une approximation : c'est une erreur, et elle se serait vue au premier recoupement.
    """
    return (len(SUITE) * TRIOLETS_PAR_MESURE * 3 * PAS + QUEUE) - FONDU


def credit(langue: str = "fr") -> str:
    """Ce qu'il faut dire de l'œuvre et de son interprétation. Jamais tu, jamais approximatif."""
    if langue == "en":
        return ("Piano Sonata No. 14 in C♯ minor, Op. 27 No. 2 (\"Moonlight\"), first movement — "
                "Ludwig van Beethoven, 1801. The work is in the public domain. What you hear is "
                "not a recording: Lilian synthesises the opening figure and its harmonic skeleton "
                "from the notes, so that nothing anyone performed is redistributed.")
    return ("Sonate pour piano nº 14 en do dièse mineur, op. 27 nº 2 (« au clair de lune »), "
            "premier mouvement — Ludwig van Beethoven, 1801. L'œuvre est dans le domaine public. "
            "Ce que vous entendez n'est pas un enregistrement : Lilian synthétise la figure "
            "d'ouverture et son squelette harmonique à partir des notes, de sorte que rien de ce "
            "que quelqu'un a joué n'est redistribué.")


def fichier_de_musique(dossier: Optional[Path] = None) -> Path:
    """Où la musique est gardée une fois calculée."""
    if dossier is None:
        from PySide6.QtCore import QStandardPaths
        base = QStandardPaths.writableLocation(QStandardPaths.AppDataLocation) or "."
        dossier = Path(base)
    return Path(dossier) / "ambiance-clair-de-lune.wav"
