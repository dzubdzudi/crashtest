"""Explication des codes de calcul, champ par champ.

Un code comme « LIL1,VINA,3ERT,DOCK,EXH:8,… » est illisible tant qu'on ne sait pas ce que chaque morceau
désigne. Ce module produit, pour quatre exemples typiques, un tableau qui relie chaque partie du code à son
sens — y compris les parties qui n'ont rien d'évident, comme l'étiquette de tête ou l'empreinte de géométrie.
"""
from typing import Dict, List, Tuple

HEAD = {
    "LIL1": ("étiquette de format", "Dit que la ligne est un code Lilian, version 1 du format. Elle sert à "
                                    "reconnaître un code collé au milieu d'un texte et à refuser un code "
                                    "écrit pour une version future. Ce n'est NI un réglage NI un identifiant "
                                    "de calcul."),
}

FIELDS: Dict[str, Tuple[str, str]] = {
    # communs
    "XYZ": ("empreinte de la géométrie de départ",
            "Les huit premiers caractères d'une empreinte SHA-1 calculée sur les éléments et les coordonnées "
            "de la molécule AVANT le calcul. Ce n'est pas un réglage : c'est un témoin. Le code ne contient "
            "pas les coordonnées (ce serait trop long) ; on fournit donc le xyz séparément, et Lilian "
            "recalcule cette empreinte pour vérifier qu'on relance bien sur la MÊME molécule. Si elle diffère, "
            "il le signale au lieu de produire un résultat qu'on croirait comparable."),
    "CHG": ("charge totale", "Charge de l'édifice, en nombre d'électrons manquants ou en trop."),
    "MULT": ("multiplicité de spin", "« auto » = déduite du nombre d'électrons et des fragments."),
    "MAXITER": ("nombre maximal d'itérations", "Plafond du cycle auto-cohérent ou de l'optimisation."),
    "SEED": ("graine du générateur aléatoire",
             "Les moteurs de docking et la dynamique partent de nombres tirés au hasard. Fixer la graine rend "
             "le tirage reproductible : même graine, même suite de nombres, même résultat."),
    # xtb / DFT
    "ALPB": ("solvant implicite ALPB", "Modèle de solvatation de xtb ; la valeur est le solvant."),
    "PCM": ("solvant implicite PCM", "Modèle (C-PCM, IEF-PCM…) puis solvant, séparés par deux-points."),
    "TIGHT": ("convergence resserrée", "1 = critères stricts, 0 = critères par défaut."),
    "PREOPT": ("optimisation préalable", "1 = la géométrie est optimisée avant la tâche principale."),
    "PAIR": ("paire d'atomes scannée", "Numéros des deux atomes dont on fait varier la distance (à partir de 1)."),
    "D1": ("distance finale du scan", "En ångströms. La distance de DÉPART est celle de la géométrie fournie."),
    "N": ("nombre d'images du scan", "Points calculés entre la distance de départ et D1."),
    "FREQ": ("fréquences", "1 = calcul de fréquences à chaque point."),
    "CONS": ("contraintes", "Distances imposées pendant l'optimisation, « atome1-atome2=valeur »."),
    "ARGS": ("arguments libres", "Transmis tels quels au moteur ; les espaces sont écrits « ~ »."),
    # docking
    "EXH": ("exhaustivité", "Effort de recherche du moteur. Plus haut = plus de départs aléatoires explorés, "
                            "donc plus de chances de trouver le meilleur placement, et plus de temps."),
    "NP": ("nombre de poses", "Combien de placements distincts sont conservés et classés."),
    "BOX": ("taille de la boîte", "Arête du cube de recherche, en ångströms, centré sur CTR."),
    "CTR": ("centre de la boîte", "Coordonnées x;y;z en ångströms. Sans ce champ, le centre est recalculé à "
                                  "partir du ligand co-cristallisé, qui peut changer d'une version de la "
                                  "structure à l'autre : c'est pourquoi Lilian l'inscrit après un calcul."),
    "PH": ("pH de préparation", "Fixe l'état de protonation donné au récepteur et au ligand."),
    "SC": ("fonction de score", "vina, vinardo, ad4_scoring… Elle change les valeurs d'énergie."),
    "ER": ("fenêtre d'énergie", "Écart maximal, en kcal/mol, entre la meilleure pose et la dernière gardée."),
    "MET": ("métaux conservés", "Ions gardés dans le récepteur ; ALL = tous."),
    "MT": ("terme métallique", "1 = smina ajoute un terme de coordination aux métaux."),
    "ADD": ("atomes manquants ajoutés", "1 = PDBFixer complète les atomes absents de la structure."),
    "WAT": ("eaux conservées", "1 = les molécules d'eau cristallographiques restent dans le récepteur."),
    "COF": ("cofacteurs conservés", "1 = hèmes, nucléotides et autres cofacteurs restent."),
    "FH": ("hydrogènes du fichier", "1 = on garde ceux du PDB au lieu de les reposer."),
    "LOOP": ("boucles reconstruites", "1 = les segments manquants sont rebâtis."),
    "CH": ("chaînes retenues", "Chaînes du PDB gardées pour le docking."),
    "LIG": ("ligand de référence", "Code de résidu du ligand co-cristallisé à utiliser."),
    # dynamique
    "FF": ("champ de forces", "Jeu de paramètres de la protéine."),
    "WAT_MODEL": ("modèle d'eau", "Jeu de paramètres de la molécule d'eau : tip3p, tip4pew, spc/e. Il change la viscosité et la structure du solvant, donc la dynamique observée."),
    "LFF": ("champ de forces du ligand", "openff-2.x, par exemple."),
    "BOXSHAPE": ("forme de la boîte", "dodécaèdre, octaèdre tronqué ou cube."),
    "PAD": ("marge de solvatation", "Épaisseur d'eau autour du soluté, en nanomètres."),
    "ION": ("force ionique", "Concentration en sel ajouté, en mol/L."),
    "T": ("température", "Température du thermostat, en kelvins. 300 K correspond à peu près aux conditions de laboratoire."),
    "DT": ("pas d'intégration", "En femtosecondes."),
    "HMR": ("masses d'hydrogène redistribuées", "1 = permet un pas de temps plus grand sans perdre la stabilité."),
    "NVT": ("durée d'équilibrage à volume constant", "En picosecondes."),
    "NPT": ("durée d'équilibrage à pression constante", "En picosecondes."),
    "PROD": ("durée de production", "En nanosecondes : c'est la partie analysée."),
    "REP": ("répliques", "Nombre de simulations indépendantes, pour estimer la dispersion."),
    # criblage
    "STEPS": ("enchaînement des filtres", "Blocs appliqués dans l'ordre, séparés par « > »."),
    "IN": ("empreinte du fichier d'entrée", "Témoin du CSV de départ, même rôle que XYZ."),
    "LIP": ("violations de Lipinski tolérées", "Nombre de règles que la molécule peut enfreindre."),
    "PAINS": ("filtre PAINS", "1 = retire les motifs connus pour fausser les tests."),
}

EXAMPLES: List[Tuple[str, str, str]] = [
    ("Calcul quantique",
     "LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:3fa9c1d0",
     "Optimisation de géométrie avec xtb au niveau GFN2-xTB, dans l'eau implicite."),
    ("Docking",
     "LIL1,VINA,3ERT,DOCK,EXH:8,NP:9,BOX:20,CTR:30.1;-1.4;24.8,SEED:580197533,PH:7.4,SC:vina,ER:3,"
     "MET:ALL,ADD:1,XYZ:1d688e44",
     "Docking AutoDock Vina sur la structure 3ERT, boîte de 20 Å centrée sur le ligand co-cristallisé."),
    ("Dynamique moléculaire",
     "LIL1,OPENMM,AMBER14,MD,WAT_MODEL:tip3p,LFF:openff-2.2.0,BOXSHAPE:dodecahedron,PAD:1.0,ION:0.15,"
     "T:300,DT:4,HMR:1,NVT:100,NPT:500,PROD:10,REP:3,SEED:2026,XYZ:e4d9b76b",
     "Dix nanosecondes de production en trois répliques, boîte dodécaédrique, pas de 4 fs."),
    ("Criblage virtuel",
     "LIL1,SCREEN,CSV,RUN,STEPS:csv>standardise>lipinski>pains,LIP:1,PAINS:1,IN:7b2c9f01",
     "Chaîne de filtres appliquée à un fichier de molécules : nettoyage, Lipinski, puis PAINS."),
]


def rows(code: str) -> List[Tuple[str, str, str]]:
    """Découpe un code en (morceau, nom, explication), dans l'ordre où il se lit."""
    out: List[Tuple[str, str, str]] = []
    parts = [x for x in code.split(",") if x.strip()]
    for i, part in enumerate(parts):
        if i == 0:
            name, why = HEAD.get(part, ("étiquette de format", "Début d'un code Lilian."))
            out.append((part, name, why))
            continue
        if ":" in part:
            key = part.split(":", 1)[0]
            name, why = FIELDS.get(key, ("réglage " + key, "Réglage propre à ce moteur."))
            out.append((part, name, why))
            continue
        if i == 1:
            out.append((part, "moteur de calcul", "Programme qui fait le travail : XTB, PYSCF, VINA, SMINA, "
                                                  "OPENMM, ou SCREEN pour le criblage."))
        elif i == 2:
            out.append((part, "niveau ou cible",
                        "Pour un calcul quantique, le niveau de théorie. Pour un docking, la ou les "
                        "structures visées (code PDB ou nom de fichier). Pour une dynamique, le champ de "
                        "forces de la protéine."))
        elif i == 3:
            out.append((part, "tâche", "Ce qui est demandé : OPT, FREQ, SCAN, NMR, DOCK, MD, RUN…"))
        else:
            out.append((part, "champ positionnel", "Valeur attendue à cette place par ce moteur."))
    return out


def html() -> str:
    """Page d'explication complète, prête à afficher."""
    css = ("<style>body{font-family:sans-serif;font-size:13px}"
           "h3{margin:16px 0 4px}code{background:#eef1f5;padding:1px 4px;border-radius:3px}"
           "table{border-collapse:collapse;margin:4px 0 10px}"
           "td{vertical-align:top;padding:3px 8px;border-bottom:1px solid #dde2ea}"
           ".k{white-space:nowrap;font-family:monospace;color:#1b4f9c}"
           ".n{white-space:nowrap;font-weight:600}</style>")
    out = [css,
           "<p>Un <b>code de calcul</b> est une ligne qui contient tous les réglages d'un calcul. Avec le "
           "fichier de géométrie, il suffit à le refaire à l'identique — chez soi, des mois plus tard, ou "
           "sur la machine d'un relecteur. Les virgules séparent les champs ; chaque champ est soit une "
           "valeur à sa place (moteur, niveau, tâche), soit une paire <code>CLÉ:valeur</code>.</p>"]
    for title, code, what in EXAMPLES:
        out.append("<h3>%s</h3><p>%s</p><p><code>%s</code></p><table>" % (title, what, code))
        for part, name, why in rows(code):
            out.append("<tr><td class='k'>%s</td><td class='n'>%s</td><td>%s</td></tr>" % (part, name, why))
        out.append("</table>")
    return "".join(out)
