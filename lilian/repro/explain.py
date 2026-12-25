"""Explication des codes de calcul, champ par champ.

Un code comme « LIL1,VINA,3ERT,DOCK,EXH:8,… » est illisible tant qu'on ne sait pas ce que chaque morceau
désigne. Ce module produit, pour quatre exemples typiques, un tableau qui relie chaque partie du code à son
sens — y compris les parties qui n'ont rien d'évident, comme l'étiquette de tête ou l'empreinte de géométrie.
"""
from typing import Dict, List, Tuple


def _tr(s):
    """Traduit un libellé du glossaire des codes de calcul.

    Cette page explique comment un code est construit — c'est elle qu'on ouvre pour comprendre une
    ligne trouvée dans la partie expérimentale d'un article. La laisser en français la rendait
    inutile pour exactement les lecteurs à qui elle s'adresse.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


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
    # ---- dock QTAIM/MM (campagne). Cette campagne n'avait aucun code jusqu'au lot 53.
    "CSEED": ("graine des conformères",
              "Graine du plongement des conformères. Elle valait 7 en dur : reproductible, mais "
              "invisible, donc impossible à faire varier pour vérifier qu'un résultat ne tient pas "
              "au tirage."),
    "SRC": ("source des molécules", "« current » = la molécule dessinée, « csv » = un fichier."),
    "GC": ("génération des conformères", "1 = Lilian les engendre, 0 = la géométrie telle quelle."),
    "NC": ("nombre de conformères", "Combien sont engendrés avant élagage."),
    "CRMS": ("élagage des conformères", "Deux conformères plus proches que cette valeur, en Å de "
                                        "RMSD, comptent pour un seul."),
    "BZ": ("pondération de Boltzmann", "1 = les poses sont pondérées par l'énergie du conformère."),
    "ENG": ("moteur de docking",
            "vina ou smina. smina lit directement un récepteur .pdb et un ligand .sdf, et accepte "
            "une fonction de score personnalisée : c'est lui que Lilian emploie pour les "
            "métalloprotéines, avec un terme de coordination explicite."),
    "KEEP": ("composants conservés", "Les HETATM gardés dans le récepteur : eau, métaux, "
                                     "cofacteurs, écrits « RESN|chaîne|numéro »."),
    "DRMS": ("élagage des poses", "Deux poses plus proches que cette valeur en RMSD comptent pour "
                                  "une seule."),
    "QM": ("niveau de la région quantique", "gfn2, gfn1, gfnff ou un niveau PySCF."),
    "MM": ("champ de forces de la région classique", "Celui qui décrit tout ce qui entoure la "
                                                     "région QM."),
    "RAD": ("rayon de la région QM", "En ångströms autour du ligand. C'est le réglage qui décide de "
                                     "la taille du calcul, donc de sa durée."),
    "SC": ("chaînes latérales entières", "1 = un résidu entre en QM avec toute sa chaîne latérale, "
                                         "plutôt que coupé au rayon."),
    "QMC": ("composants toujours en QM", "Métaux et cofacteurs forcés dans la région quantique."),
    "QMODE": ("mode de la région QM", "« adaptative » = une région par pose ; « comparative » = "
                                      "l'union des résidus de toutes les poses, la même pour "
                                      "toutes, seule façon de comparer des poses entre elles."),
    "DPI": ("résolution des figures", "600 pour l'impression et les articles."),
    "GOPT": ("contenu du graphe QTAIM", "Les familles de points critiques et les éléments affichés, "
                                        "« clé=0 » pour ce qui est masqué."),
    "PLANE": ("plan de projection", "Origine et deux vecteurs, choisis à la main dans la vue 3D. "
                                    "Sans lui, refaire la figure reprend le plan qui étale le plus "
                                    "l'agrégat, qui n'est pas forcément celui sous lequel on avait "
                                    "vu quelque chose."),
    "FOPT": ("réglages de chaque figure",
             "Écrit « figure[réglage=valeur|…] ». Ces réglages changent ce que la figure MONTRE — "
             "les bornes d'une carte, le seuil d'un graphe en bâtons, les bornes d'un diagramme "
             "NCI — donc ce qu'on en conclut : deux figures produites avec des bornes différentes "
             "sous la même référence diraient deux choses."),
    "COLS": ("colonnes du tableau final", "Les grandeurs retenues, dans l'ordre."),
    # ---- dynamique : les réglages ajoutés au lot 53
    "SHAPE": ("forme de la boîte", "dodecahedron, octahedron ou cube. Le dodécaèdre contient la "
                                   "même sphère de solvatation qu'un cube avec environ 29 % de "
                                   "volume en moins, donc autant d'eau en moins à intégrer."),
    "SOFT": ("départ en douceur", "1 = montée en température par paliers, le soluté retenu puis "
                                  "relâché, au lieu de lâcher tout le système à pleine énergie "
                                  "cinétique au premier pas."),
    "KWAT": ("eau cristallographique conservée", "1 = l'eau du fichier est gardée."),
    "KCOF": ("cofacteurs conservés", "1 = hème, NAD, FAD et autres HETATM non solvants sont gardés."),
    "LED": ("ligand pris dans l'éditeur", "1 = le ligand dessiné dans Lilian, 0 = le fichier donné."),
    "RES": ("contraintes supplémentaires",
            "Ressorts ajoutés entre paires d'atomes, « i-j=k@d » : les indices, la constante de "
            "force et la longueur d'équilibre. Sans elles dans le code, deux calculs portant la "
            "même référence pouvaient tirer sur des atomes différents."),
    "CNM": ("distance de contact", "En nanomètres : en deçà, un contact est compté dans l'analyse."),
    "HBO": ("occupation minimale", "Fraction du temps au-delà de laquelle une liaison hydrogène est "
                                   "retenue."),
    "SKIP": ("début de trajectoire ignoré", "En nanosecondes : l'équilibrage résiduel qu'on écarte "
                                            "de l'analyse."),
    "USSMD": ("fenêtres prises sur le tirage", "1 = les points de départ de l'umbrella sampling "
                                               "viennent de la trajectoire SMD."),
    "WTOL": ("tolérance de WHAM", "Critère d'arrêt de l'itération auto-cohérente."),
    "DEL": ("résidus retirés",
            "Résidus sans modèle dans le champ de force que le chercheur a décidé de retirer du "
            "système, notés « chaîne.nom.numéro ». Ils changent le système simulé, donc ils font "
            "partie du code."),
    # ---- tags qui n'avaient jamais eu d'explication. Un code qu'on ne sait pas lire ne sert à
    # rien : c'est tout l'objet de cette page.
    "TASK": ("tâche de dynamique", "md, smd, umbrella ou pmf."),
    "STAGE": ("étape conduite", "prep, minimize, nvt, npt, production, smd, us, wham, analysis ou "
                                "mmgbsa. Une dynamique se mène étape par étape et inscrit un "
                                "résultat par étape : sans ce champ, deux codes du même calcul ne "
                                "se distinguaient par rien."),
    "PDB": ("structure de départ", "Nom du fichier .pdb. Le chemin complet n'y figure pas : il ne "
                                   "regarde personne et changerait d'une machine à l'autre."),
    "CSV": ("fichier de molécules", "Nom du CSV lu, sans son chemin."),
    "COL": ("colonne des SMILES", "Vide = la première colonne qui ressemble à des SMILES."),
    "INT": ("intégrateur", "LangevinMiddle, Langevin, NoseHoover ou Verlet."),
    "GAM": ("frottement", "En ps⁻¹ : le couplage au thermostat de Langevin."),
    "P": ("pression", "En bars, pour l'équilibrage NPT."),
    "CUT": ("rayon de coupure", "En nanomètres, pour les interactions non liées."),
    "MIN": ("pas de minimisation", "Nombre maximal d'itérations avant la dynamique."),
    "G1": ("premier groupe tiré", "« ligand », « protein », ou une sélection de résidus."),
    "G2": ("second groupe tiré", "L'autre extrémité du ressort de tirage."),
    "V": ("vitesse de tirage", "En nm/ps. Un tirage rapide biaise l'estimation de Jarzynski."),
    "KS": ("raideur du ressort de tirage", "En kJ/mol/nm²."),
    "D": ("distance de tirage", "En nanomètres : le déplacement total imposé."),
    "USLO": ("début de la coordonnée", "En nanomètres : la première fenêtre d'umbrella sampling."),
    "USHI": ("fin de la coordonnée", "La dernière fenêtre."),
    "USN": ("nombre de fenêtres", "Des fenêtres qui ne se recouvrent pas donnent un PMF sans sens ; "
                                  "Lilian mesure ce recouvrement et le signale."),
    "USK": ("raideur des fenêtres", "En kJ/mol/nm² : elle décide de la largeur de chaque fenêtre."),
    "USEQ": ("équilibrage par fenêtre", "En picosecondes, avant de commencer à compter."),
    "USPR": ("production par fenêtre", "En picosecondes : c'est elle qui remplit l'histogramme."),
    "BINS": ("classes de WHAM", "Nombre de classes de l'histogramme reconstruit."),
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
    ("Dock QTAIM/MM",
     "LIL1,QTAIMMM,gfn2,CAMP,SRC:current,GC:1,NC:10,CRMS:0.5,CSEED:7,BZ:1,T:298.15,ENG:smina,"
     "PDB:1IEP.pdb,KEEP:ZN%7CA%7C401,CTR:12.5;-3.25;8,BOX:22,EXH:16,NP:9,PH:7.4,SEED:1234567890,"
     "DRMS:1.5,QM:gfn2,MM:amber14-all.xml,RAD:4,SC:1,QMODE:comparative,CHG:0,MULT:1,DPI:600,"
     "FOPT:nci%5Bs_max=1.2%7Cbandes=0%5D",
     "Une campagne entière : conformères, docking avec sa graine, région QM comparative de 4 Å, et "
     "les bornes du diagramme NCI. C'est le code le plus long de Lilian, et c'est voulu — la "
     "campagne est son calcul le plus coûteux, et le seul qu'on ne pouvait pas refaire avant."),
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
           "<p>" + _tr(
               "Un <b>code de calcul</b> est une ligne qui contient tous les réglages d'un "
               "calcul. Avec le fichier de géométrie, il suffit à le refaire à l'identique — chez "
               "soi, des mois plus tard, ou sur la machine d'un relecteur. Les virgules séparent "
               "les champs ; chaque champ est soit une valeur à sa place (moteur, niveau, tâche), "
               "soit une paire <code>CLÉ:valeur</code>.") + "</p>"]
    for title, code, what in EXAMPLES:
        out.append("<h3>%s</h3><p>%s</p><p><code>%s</code></p><table>"
                   % (_tr(title), _tr(what), code))
        for part, name, why in rows(code):
            out.append("<tr><td class='k'>%s</td><td class='n'>%s</td><td>%s</td></tr>"
                       % (part, _tr(name), _tr(why)))
        out.append("</table>")
    return "".join(out)
