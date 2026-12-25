"""Composition de l'air : liste de molécules prête à poser sur le dessin 2D.

Les proportions sont celles de l'air sec au niveau de la mer (valeurs usuelles, NASA/NOAA et U.S. Standard
Atmosphere), sauf pour les espèces notées « variable » : vapeur d'eau, ozone, dioxyde d'azote, dioxyde de soufre et
ammoniac dépendent entièrement du lieu, de l'heure et de la météo, et il serait faux d'en donner un chiffre fixe.
Le dioxyde de carbone et le méthane augmentent d'année en année : les valeurs indiquées sont des ordres de grandeur
récents, pas des constantes.

`MAJOR` sert de sélection par défaut : les quatre constituants qui font plus de 99,99 % de l'air sec, plus la vapeur
d'eau, qui est la première espèce réactive de l'atmosphère réelle.
"""
from typing import List, NamedTuple


class AirSpecies(NamedTuple):
    name: str
    formula: str
    smiles: str
    amount: str
    major: bool = False


AIR: List[AirSpecies] = [
    AirSpecies("Diazote", "N₂", "N#N", "78,08 % (air sec)", True),
    AirSpecies("Dioxygène", "O₂", "O=O", "20,95 % (air sec)", True),
    AirSpecies("Argon", "Ar", "[Ar]", "0,934 % (air sec)", True),
    AirSpecies("Eau", "H₂O", "O", "0 à 4 % — variable", True),
    AirSpecies("Dioxyde de carbone", "CO₂", "O=C=O", "≈ 420 ppm, en hausse", True),
    AirSpecies("Néon", "Ne", "[Ne]", "18,2 ppm"),
    AirSpecies("Hélium", "He", "[He]", "5,24 ppm"),
    AirSpecies("Méthane", "CH₄", "C", "≈ 1,9 ppm, en hausse"),
    AirSpecies("Krypton", "Kr", "[Kr]", "1,14 ppm"),
    AirSpecies("Dihydrogène", "H₂", "[H][H]", "≈ 0,55 ppm"),
    AirSpecies("Protoxyde d'azote", "N₂O", "[N-]=[N+]=O", "≈ 0,34 ppm"),
    AirSpecies("Monoxyde de carbone", "CO", "[C-]#[O+]", "0,05 à 0,2 ppm — variable"),
    AirSpecies("Xénon", "Xe", "[Xe]", "0,087 ppm"),
    AirSpecies("Ozone", "O₃", "[O-][O+]=O", "troposphère : 10 à 100 ppb — variable"),
    AirSpecies("Dioxyde d'azote", "NO₂", "[O]N=O", "pollution : 1 à 100 ppb — variable"),
    AirSpecies("Dioxyde de soufre", "SO₂", "O=S=O", "pollution : 1 à 50 ppb — variable"),
    AirSpecies("Ammoniac", "NH₃", "N", "0,1 à 10 ppb — variable"),
]

MAJOR = [s for s in AIR if s.major]
