"""Données élémentaires : symboles, couleurs CPK, rayons, valences usuelles."""
SYMBOLS = ("X H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn "
           "Ga Ge As Se Br Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe").split()
Z = {s: i for i, s in enumerate(SYMBOLS)}

# couleurs CPK/Jmol (r, g, b)
COLORS = {
    "H": (255, 255, 255), "C": (144, 144, 144), "N": (48, 80, 248), "O": (255, 13, 13),
    "F": (144, 224, 80), "Cl": (31, 240, 31), "Br": (166, 41, 41), "I": (148, 0, 148),
    "S": (255, 255, 48), "P": (255, 128, 0), "B": (255, 181, 181), "Si": (240, 200, 160),
    "Fe": (224, 102, 51), "Zn": (125, 128, 176), "Cu": (200, 128, 51), "Mg": (138, 255, 0),
    "Na": (171, 92, 242), "K": (143, 64, 212), "Ca": (61, 255, 0), "Li": (204, 128, 255),
    "Pd": (0, 105, 133), "Pt": (208, 208, 224), "Ni": (80, 208, 80), "Co": (240, 144, 160),
    "Mn": (156, 122, 199), "Se": (255, 161, 0), "Al": (191, 166, 166),
}
DEFAULT_COLOR = (255, 20, 147)

# ---------------------------------------------------------------- palettes d'éléments
# `COLORS` est la table ACTIVE : tout le logiciel la lit à travers `color()`. Changer de palette remplace
# son contenu sur place, de sorte que la vue 3D, la vue 2D, le ruban et les exports suivent sans avoir à se
# prévenir les uns les autres. La palette classique ci-dessus (CPK/Jmol) reste la référence.
_CLASSIC = dict(COLORS)

#: chaque palette ne redéfinit que ce qui change ; le reste vient de la classique
PALETTES = {
    "Classique (CPK/Jmol)": {},
    "Très colorée": {
        "C": (90, 95, 105), "H": (245, 245, 250), "N": (30, 120, 255), "O": (255, 45, 45),
        "S": (255, 215, 0), "P": (255, 120, 0), "F": (120, 255, 140), "Cl": (0, 230, 90),
        "Br": (205, 70, 40), "I": (190, 20, 190), "B": (255, 150, 150), "Si": (230, 185, 130),
        "Se": (255, 140, 0), "Fe": (255, 110, 40), "Zn": (130, 140, 210), "Cu": (225, 130, 40),
    },
    "Fond clair (impression)": {
        "C": (60, 60, 60), "H": (150, 150, 150), "N": (20, 60, 190), "O": (200, 10, 10),
        "S": (190, 165, 0), "P": (200, 100, 0), "F": (60, 170, 60), "Cl": (20, 160, 20),
        "Br": (140, 40, 40), "I": (120, 0, 120), "Si": (170, 140, 100),
    },
    "Carbone clair": {            # carbone pâle : met en valeur les hétéroatomes
        "C": (210, 210, 215), "H": (255, 255, 255),
    },
    "Pastel": {
        "C": (168, 178, 190), "H": (248, 248, 248), "N": (130, 170, 240), "O": (240, 140, 140),
        "S": (240, 225, 140), "P": (245, 180, 130), "F": (170, 230, 180), "Cl": (150, 220, 170),
        "Br": (205, 150, 140), "I": (195, 150, 205), "Si": (225, 205, 180),
    },
    "Monochrome (gris)": {
        "C": (150, 150, 150), "H": (240, 240, 240), "N": (110, 110, 110), "O": (80, 80, 80),
        "S": (190, 190, 190), "P": (170, 170, 170), "F": (130, 130, 130), "Cl": (120, 120, 120),
        "Br": (100, 100, 100), "I": (90, 90, 90), "Si": (160, 160, 160),
    },
    "Fort contraste": {
        "C": (40, 40, 44), "H": (255, 255, 255), "N": (0, 90, 255), "O": (255, 0, 0),
        "S": (255, 230, 0), "P": (255, 110, 0), "F": (0, 220, 120), "Cl": (0, 200, 0),
        "Br": (180, 50, 20), "I": (160, 0, 160), "Si": (220, 180, 120),
    },
}
palette_name = "Classique (CPK/Jmol)"


def set_palette(name: str) -> bool:
    """Active une palette d'éléments. Renvoie False si le nom est inconnu (rien n'est changé)."""
    global palette_name
    if name not in PALETTES:
        return False
    COLORS.clear()
    COLORS.update(_CLASSIC)
    COLORS.update(PALETTES[name])
    palette_name = name
    return True

# rayons covalents (Å)
COV = {"H": 0.31, "He": 0.28, "Li": 1.28, "Be": 0.96, "B": 0.84, "C": 0.76, "N": 0.71, "O": 0.66,
       "F": 0.57, "Ne": 0.58, "Na": 1.66, "Mg": 1.41, "Al": 1.21, "Si": 1.11, "P": 1.07, "S": 1.05,
       "Cl": 1.02, "Ar": 1.06, "K": 2.03, "Ca": 1.76, "Sc": 1.70, "Ti": 1.60, "V": 1.53, "Cr": 1.39,
       "Mn": 1.39, "Fe": 1.32, "Co": 1.26, "Ni": 1.24, "Cu": 1.32, "Zn": 1.22, "Ga": 1.22, "Ge": 1.20,
       "As": 1.19, "Se": 1.20, "Br": 1.20, "Kr": 1.16, "Pd": 1.39, "Ag": 1.45, "Pt": 1.36, "I": 1.39}
# rayons de van der Waals (Å)
VDW = {"H": 1.10, "C": 1.70, "N": 1.55, "O": 1.52, "F": 1.47, "Cl": 1.75, "Br": 1.85, "I": 1.98,
       "S": 1.80, "P": 1.80, "B": 1.92, "Si": 2.10, "Na": 2.27, "K": 2.75, "Mg": 1.73, "Ca": 2.31}

# valence « organique » par défaut (pour compléter avec des H)
VALENCE = {"H": 1, "B": 3, "C": 4, "N": 3, "O": 2, "F": 1, "Si": 4, "P": 3, "S": 2,
           "Cl": 1, "Br": 1, "I": 1, "Se": 2}


def color(sym: str):
    return COLORS.get(sym, DEFAULT_COLOR)


def cov(sym: str) -> float:
    return COV.get(sym, 1.5)


def vdw(sym: str) -> float:
    return VDW.get(sym, 2.0)
