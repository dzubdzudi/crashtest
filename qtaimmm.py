"""Docking suivi d'une analyse QTAIM sur un modèle réduit du site, en QM/MM.

Le principe, et ses limites, d'abord — parce qu'ils décident de tout le reste.

QTAIM lit la TOPOLOGIE DE LA DENSITÉ ÉLECTRONIQUE. Un atome décrit par un champ de forces classique n'a
pas de densité électronique : aucun point critique ne peut donc exister entre le ligand et un résidu
traité en MM. **L'analyse ne porte que sur la région QM.** C'est une contrainte physique, pas une
limitation de Lilian, et elle a une conséquence directe : la taille de la région QM borne ce que
l'analyse peut dire, et c'est elle qui fixe le coût.

D'où le choix d'une RÉGION FIGÉE : même rayon, mêmes règles d'inclusion pour tous les ligands d'une
série. Une région adaptée à chaque ligand coûterait moins cher, mais les colonnes du tableau final ne
seraient plus comparables d'une molécule à l'autre — or comparer est précisément ce qu'on veut faire.

La région QM est traitée comme un MODÈLE RÉDUIT (agrégat) : ligand + résidus retenus, liaisons coupées
rebouchées par des hydrogènes, puis un calcul quantique simple point et l'analyse topologique dessus.
C'est la pratique de la littérature sur les sites de liaison, et c'est un enrobage MÉCANIQUE, pas
électrostatique : le champ de forces sert à placer et à relaxer l'environnement, pas à polariser la
densité. Le compte rendu le dit, pour qu'on ne lise pas ces nombres comme ceux d'un QM/MM polarisé.

Les descripteurs retenus à chaque point critique suivent ce que la littérature protéine–ligand emploie :
ρ, ∇²ρ, G, V, H, le rapport −G/V qui classe l'interaction, l'ellipticité, et l'énergie d'interaction
estimée par la relation d'Espinosa E ≈ ½·V.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


BOHR = 0.52917721092

#: Résidus qu'on ne compte jamais comme « composant à garder » : ce sont le squelette de la protéine.
AMINO = {
    "ALA", "ARG", "ASN", "ASP", "CYS", "GLN", "GLU", "GLY", "HIS", "ILE", "LEU", "LYS", "MET",
    "PHE", "PRO", "SER", "THR", "TRP", "TYR", "VAL", "HID", "HIE", "HIP", "CYX", "SEC", "PYL",
}
#: Atomes du squelette peptidique : tout le reste d'un acide aminé est sa chaîne latérale.
BACKBONE = {"N", "CA", "C", "O", "OXT", "H", "HA", "H1", "H2", "H3"}

#: Champs de forces proposés. Les fichiers viennent d'OpenMM ; les noms sont ceux qu'il attend.
FORCE_FIELDS = [
    ("amber14-all.xml", "Amber14", "Protéines et acides nucléiques. Le choix par défaut."),
    ("amber14/protein.ff14SB.xml", "ff14SB", "Protéines seules, version la plus employée d'Amber."),
    ("charmm36.xml", "CHARMM36", "Alternative à Amber, souvent préférée pour les membranes."),
    ("amber99sbildn.xml", "Amber99SB-ILDN", "Ancien mais très utilisé ; utile pour reproduire un travail publié."),
]


@dataclass
class Settings:
    """Tous les réglages d'une campagne. Ce qui est FIGÉ l'est pour toute la série."""

    # ---- molécules
    source: str = "current"                  # "current" ou "csv"
    csv_path: str = ""
    smiles_column: str = ""                  # vide : première colonne qui ressemble à des SMILES
    gen_conformers: bool = True
    n_conf: int = 10
    conf_rms: float = 0.5                    # élagage des conformères générés
    boltzmann: bool = True
    temperature: float = 298.15

    # ---- sortie
    out_dir: str = ""

    # ---- docking
    engine: str = "vina"
    pdb: str = ""
    keep: List[str] = field(default_factory=list)       # composants HETATM conservés ("HOH|A|301")
    center: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    box: float = 22.0
    exhaustiveness: int = 16
    n_poses: int = 9
    #: pH auquel le récepteur est protoné avant tout. Un PDB cristallographique ne contient presque
    #: jamais d'hydrogènes — les rayons X ne les voient pas — et une analyse QTAIM sans eux est
    #: dépourvue de sens : ce sont eux qui portent les liaisons hydrogène. PDBFixer les ajoute, et
    #: l'état de protonation des chaînes acides et basiques dépend du pH.
    ph: float = 7.4

    # ---- région QM : FIGÉE pour toute la série
    qm_level: str = "gfn2"
    mm_forcefield: str = "amber14-all.xml"
    qm_radius: float = 4.0
    whole_sidechains: bool = True
    qm_components: List[str] = field(default_factory=list)   # composants toujours en QM (Zn, Mg…)
    #: « adaptative » : chaque pose a sa propre région, selon le rayon. « comparative » : la région est
    #: l'UNION des résidus trouvés autour de toutes les poses, et elle est la même pour toutes.
    qm_mode: str = "adaptative"
    #: Cœurs utilisés par le moteur quantique et la topologie. 0 = automatique (tous sauf un).
    n_threads: int = 0
    #: Résolution des figures en points par pouce. 600 pour l'impression et les articles.
    fig_dpi: int = 600
    #: GRAINE DU DOCKING. Elle n'existait pas, et c'est le défaut qui rendait une campagne
    #: irreproductible : Vina est stochastique, et sans graine deux exécutions des mêmes réglages ne
    #: donnent ni les mêmes poses ni les mêmes scores. Toute l'analyse QTAIM qui suit porte donc sur
    #: une pose qu'on ne sait pas retrouver. 0 = tirée au hasard, puis ÉCRITE dans le code.
    seed: int = 0
    #: Graine du plongement des conformères. Elle valait 7, en dur, dans `conformers_of` : la valeur
    #: était reproductible mais invisible, donc impossible à faire varier pour vérifier qu'un
    #: résultat ne tient pas au tirage.
    conf_seed: int = 7
    #: Ce que le graphe QTAIM montre : voir GRAPH_OPTIONS dans qtaimmm_figs. Vide = tout.
    graph_options: dict = field(default_factory=dict)
    #: Réglages de CHAQUE figure : {clé de figure: {réglage: valeur}}. Voir OPTIONS_FIGURES.
    #: Ils changent ce que la figure MONTRE, donc ce qu'on en conclut : ils appartiennent au code.
    fig_opts: dict = field(default_factory=dict)
    #: Angle de projection choisi à la main dans la vue 3D. None = celui qui étale le plus l'agrégat.
    graph_plane: Optional[dict] = None
    charge: int = 0
    multiplicity: int = 1

    # ---- après docking
    dedup_rmsd: float = 1.5

    #: colonnes retenues dans le tableau final
    columns: List[str] = field(default_factory=lambda: list(DEFAULT_COLUMNS))


#: Colonnes proposées, avec ce qu'elles veulent dire.
COLUMNS = [
    ("molecule", "Molécule", "Nom ou identifiant de la molécule."),
    ("conformere", "Conformère", "Numéro du conformère docké."),
    ("score_dock", "Score de docking (kcal/mol)", "Plus négatif = meilleure affinité prédite."),
    ("affinite", "Affinité (score opposé)", "Le score changé de signe : plus grand = meilleur, pratique "
                                            "pour un graphe en radar où l'on veut que le haut soit bon."),
    ("boltzmann", "Population de Boltzmann (%)", "Poids du conformère à la température choisie."),
    ("n_bcp", "Points de liaison (3,−1)", "Nombre d'interactions au sens topologique."),
    ("n_bcp_inter", "dont ligand–protéine", "Les seuls qui décrivent la liaison au site."),
    ("n_ncp", "Noyaux (3,−3)", "Contrôle : un par atome de la région QM."),
    ("n_rcp", "Cycles (3,+1)", "Points critiques de cycle."),
    ("n_ccp", "Cages (3,+3)", "Points critiques de cage."),
    ("rho_moy", "ρ moyen aux BCP d'interface (u.a.)", "Force moyenne des interactions."),
    ("rho_max", "ρ maximal (u.a.)", "L'interaction la plus serrée."),
    ("e_espinosa", "Σ E(Espinosa) (kcal/mol)", "Somme des énergies d'interaction estimées par E ≈ ½·V."),
    ("n_hbond", "Interactions d'allure liaison H", "BCP satisfaisant les critères topologiques usuels."),
    ("n_covalent", "Interactions covalentes", "−G/V < 0,5 : à surveiller, c'est inhabituel dans un site."),
    ("residus", "Résidus en interaction", "Liste des acides aminés portant au moins un BCP d'interface."),
    ("n_qm", "Atomes en QM", "Taille réelle du modèle réduit."),
    ("poincare", "Poincaré–Hopf", "Doit valoir 1 : contrôle de cohérence de la topologie trouvée."),
]
DEFAULT_COLUMNS = [k for k, _l, _d in COLUMNS if k not in ("n_ncp", "n_rcp", "n_ccp", "poincare")]
COLUMN_LABEL = {k: lab for k, lab, _d in COLUMNS}

# Entêtes du CSV : ANGLAIS, SANS ACCENT, abrégées. Un tableur ouvre un .csv dans l'encodage de la
# machine, pas dans celui du fichier : en France, « ligand–protéine » devenait « ligandâ€“protÃ©ine ».
# On écrit bien le fichier en UTF-8 avec signature, mais une entête en ASCII pur ne dépend plus de rien
# — et « BCP », « RCP », « CCP » sont de toute façon les noms que la littérature emploie.
COLUMN_CSV = {
    "molecule": "Molecule", "conformere": "Conformer", "pose": "Pose",
    "score_dock": "Dock score (kcal/mol)", "affinite": "Affinity (-score)",
    "boltzmann": "Boltzmann population (%)",
    "n_bcp": "BCP (3,-1)", "n_bcp_inter": "BCP ligand-protein",
    "n_ncp": "NCP (3,-3)", "n_rcp": "RCP (3,+1)", "n_ccp": "CCP (3,+3)",
    "rho_moy": "mean rho at interface BCP (a.u.)", "rho_max": "max rho (a.u.)",
    "e_espinosa": "sum E Espinosa (kcal/mol)", "n_hbond": "H-bond-like contacts",
    "n_covalent": "covalent contacts", "residus": "interacting residues",
    "n_qm": "QM atoms", "poincare": "Poincare-Hopf",
}


# ------------------------------------------------------------------------------ lecture des molécules
def read_smiles_csv(path, column: str = "") -> List[Tuple[str, str]]:
    """[(nom, SMILES)] depuis un CSV. Accepte le point-virgule comme la virgule, avec ou sans entête.

    Un fichier exporté depuis un tableur français utilise le point-virgule ; refuser ce cas obligerait à
    convertir à la main un fichier qu'on vient justement d'exporter.
    """
    import csv
    import io
    raw = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    sep = ";" if raw.count(";") > raw.count(",") else ","
    rows = list(csv.reader(io.StringIO(raw), delimiter=sep))
    rows = [r for r in rows if any(x.strip() for x in r)]
    if not rows:
        return []
    head = [x.strip().lower() for x in rows[0]]
    icol, iname, start = 0, None, 0
    looks_header = any(h in ("smiles", "smile", "structure", "canonical_smiles") for h in head)
    if looks_header:
        start = 1
        for k, h in enumerate(head):
            if (column and h == column.strip().lower()) or (not column and h.startswith("smil")):
                icol = k
        for k, h in enumerate(head):
            if h in ("name", "nom", "id", "identifiant", "molecule", "molécule", "title"):
                iname = k
    out = []
    for n, r in enumerate(rows[start:], 1):
        if icol >= len(r):
            continue
        smi = r[icol].strip()
        if not smi:
            continue
        nom = (r[iname].strip() if iname is not None and iname < len(r) and r[iname].strip()
               else "mol%03d" % n)
        out.append((nom, smi))
    return out


def conformers_of(mol, n_max: int, rms: float, seed: int = 7) -> List[np.ndarray]:
    # La graine vient des réglages (`Settings.conf_seed`) et non plus de ce défaut : elle doit
    # pouvoir figurer dans le code de reproductibilité et varier pour contrôler un résultat.
    """Conformères élagués par RMSD. Réutilise la génération déjà employée par la RMN quantique."""
    from lilian.nmr import qmnmr
    if n_max <= 1:
        return [np.asarray(mol.coords(), float)]
    out = qmnmr.conformers(mol, n_max=int(n_max), seed=seed)
    return out[: int(n_max)]


def boltzmann_percent(energies_hartree: Sequence[float], temperature: float) -> List[float]:
    """Populations de Boltzmann en POURCENTAGE, sommant à 100."""
    from lilian.nmr import qmnmr
    w = qmnmr.boltzmann(list(energies_hartree), float(temperature), 0.0)
    return [100.0 * float(x) for x in w]


# ---------------------------------------------------------------------------- doublons après docking
def heavy_rmsd(a: np.ndarray, b: np.ndarray, elements: Sequence[str], superpose: bool = False) -> float:
    """RMSD sur les ATOMES LOURDS. SUR PLACE par défaut, c'est-à-dire sans superposer.

    Les hydrogènes sont écartés : leur position est en grande partie décidée par le placement
    automatique, et deux poses identiques peuvent différer d'un demi-ångström rien que par eux.

    SURTOUT, deux poses issues d'un même récepteur sont DÉJÀ dans le même repère : les superposer
    effacerait la seule chose qui les distingue. Deux poses situées aux deux extrémités de la poche, ou
    retournées l'une par rapport à l'autre, se superposent parfaitement et sortiraient à 0,00 Å — on
    écarterait alors comme doublons deux modes de liaison différents, c'est-à-dire exactement ce qu'on
    cherche à distinguer. La superposition n'a de sens qu'entre CONFORMÈRES libres, avant docking, où les
    positions absolues n'ont aucune signification : d'où `superpose`, qui reste explicite.
    """
    keep = [k for k, e in enumerate(elements) if e != "H"]
    if len(keep) < 1:
        keep = list(range(len(elements)))
    P = np.asarray(a, float)[keep]
    Q = np.asarray(b, float)[keep]
    if superpose:
        P = P - P.mean(axis=0)
        Q = Q - Q.mean(axis=0)
        U, _s, Vt = np.linalg.svd(P.T @ Q)
        d = np.sign(np.linalg.det(U @ Vt))
        P = P @ (U @ np.diag([1.0, 1.0, d]) @ Vt)
    diff = P - Q
    return float(np.sqrt((diff ** 2).sum() / len(keep)))


def drop_duplicates(poses: Sequence[dict], elements: Sequence[str], cutoff: float = 1.5):
    """Écarte les poses devenues trop proches APRÈS docking. Renvoie (gardées, journal).

    Deux conformères de départ différents peuvent converger vers la même pose : les garder tous les deux
    compterait deux fois la même interaction dans les moyennes, et gonflerait artificiellement les
    statistiques d'un ligand. On garde celui dont le score est le meilleur, et on NOTE ce qu'on a retiré —
    un tri silencieux est invérifiable.
    """
    def xyz_of(p):
        """Coordonnées d'une pose, sous l'une ou l'autre des deux clés employées dans Lilian.

        Le moteur de docking rend ses poses sous « xyz », le reste du module parlait de « coords » : la
        campagne plantait à l'élagage, après le docking, c'est-à-dire au pire moment. On accepte les deux
        plutôt que de faire dépendre le résultat du vocabulaire de l'appelant.
        """
        v = p.get("xyz")
        if v is None:
            v = p.get("coords")
        if v is None:
            raise KeyError("pose sans coordonnées : ni « xyz » ni « coords »")
        return v

    order = sorted(range(len(poses)), key=lambda k: poses[k].get("score", 0.0))
    kept, log = [], []
    for i in order:
        dup = None
        for j in kept:
            r = heavy_rmsd(xyz_of(poses[i]), xyz_of(poses[j]), elements)
            if r < cutoff:
                dup = (j, r)
                break
        if dup is None:
            kept.append(i)
        else:
            j, r = dup
            log.append(_tr("%s écarté : RMSD %.2f Å (< %.2f) avec %s, score %.2f contre %.2f")
                       % (poses[i].get("name", "pose %d" % i), r, cutoff,
                          poses[j].get("name", "pose %d" % j),
                          poses[i].get("score", float("nan")), poses[j].get("score", float("nan"))))
    kept.sort()
    return [poses[k] for k in kept], log


# ------------------------------------------------------------------------------- choix de la région QM
def qm_region(rec_atoms: Sequence[dict], lig_xyz: np.ndarray, radius: float,
              whole_sidechains: bool, extra_keys: Sequence[str] = ()) -> Dict:
    """Atomes du récepteur à traiter en QM autour du ligand. Région FIGÉE : mêmes règles pour tous.

    Deux critères s'additionnent :

    * tout atome à moins de `radius` du moindre atome du ligand ;
    * si `whole_sidechains`, la CHAÎNE LATÉRALE ENTIÈRE de chaque acide aminé qui a au moins un atome
      dans ce rayon. Sans cela, le rayon coupe au milieu d'un groupe fonctionnel : on garderait l'oxygène
      d'un carboxylate sans l'autre, ou l'azote d'un imidazole sans son cycle, et la densité calculée ne
      décrirait plus le groupe qui interagit réellement.

    Les composants nommés dans `extra_keys` (un zinc, un magnésium…) sont toujours inclus : un ion
    métallique traité classiquement n'a pas de densité, donc aucune de ses interactions n'apparaîtrait.
    """
    lig = np.asarray(lig_xyz, float).reshape(-1, 3)
    P = np.array([[a["x"], a["y"], a["z"]] for a in rec_atoms], float) if rec_atoms else np.zeros((0, 3))
    if not len(P):
        return {"indices": [], "residues": [], "n_atoms": 0, "cut_bonds": 0}
    d = np.sqrt(((P[:, None, :] - lig[None, :, :]) ** 2).sum(-1)).min(axis=1)
    near = set(np.flatnonzero(d <= float(radius)).tolist())
    # résidus concernés
    res_of = [(a.get("resn", ""), a.get("chain", ""), a.get("resi", "")) for a in rec_atoms]
    touched = {res_of[i] for i in near}
    keep = set(near)
    if whole_sidechains:
        for i, key in enumerate(res_of):
            if key in touched and key[0] in AMINO and rec_atoms[i].get("name", "") not in BACKBONE:
                keep.add(i)
    for i, key in enumerate(res_of):
        tag = "%s|%s|%s" % key
        if tag in extra_keys or key[0] in extra_keys:
            keep.add(i)
    idx = sorted(keep)
    # Liaisons coupées : un atome QM dont un voisin covalent reste en MM. Chacune devra être rebouchée.
    cut = 0
    if idx:
        sub = P[idx]
        for i in idx:
            for j, q in enumerate(P):
                if j in keep or j == i:
                    continue
                if np.linalg.norm(P[i] - q) < 1.75:        # longueur de liaison la plus longue courante
                    cut += 1
    return {"indices": idx, "residues": sorted({res_of[i] for i in idx}),
            "n_atoms": len(idx), "cut_bonds": cut}


def normaliser_hydrogenes(rec_atoms: Sequence[dict], idx: Sequence[int]) -> List[int]:
    """UN HYDROGÈNE SUIT SON ATOME LOURD. Toujours, dans les deux sens.

    La région QM est choisie par distance au ligand. Une sphère coupe donc des groupes en deux : elle
    retient un carbone en laissant dehors l'un de ses hydrogènes, ou retient un hydrogène dont le
    carbone est dehors. Les deux cas se voient à l'œil sur le graphe — un méthyle à deux hydrogènes,
    un hydrogène seul au milieu de rien — et les deux sont chimiquement faux : le premier est un
    radical, le second n'est rattaché à rien.

    Pire, le premier produit un doublon : la liaison C–H coupée est rebouchée par un hydrogène posé à
    1,09 Å dans sa direction, c'est-à-dire très exactement là où se trouvait celui qu'on venait
    d'exclure. On voyait alors deux hydrogènes au même endroit.

    On complète donc la sélection par les hydrogènes des atomes lourds retenus, et on en retire ceux
    dont l'atome lourd est resté dehors. Le compte d'atomes bouge un peu ; la chimie, elle, redevient
    juste.
    """
    dedans = set(int(i) for i in idx)
    P = np.array([[a["x"], a["y"], a["z"]] for a in rec_atoms], float)
    est_h = [str(a.get("el", "")).upper() == "H" for a in rec_atoms]
    lourds = [i for i in range(len(rec_atoms)) if not est_h[i]]
    if not lourds:
        return sorted(dedans)
    L = P[lourds]
    porteur = {}
    for i in range(len(rec_atoms)):
        if not est_h[i]:
            continue
        d = np.linalg.norm(L - P[i], axis=1)
        k = int(np.argmin(d))
        if float(d[k]) < 1.35:                    # une liaison X–H, pas un simple voisinage
            porteur[i] = lourds[k]
    out = {i for i in dedans if not est_h[i]}
    for h, lourd in porteur.items():
        if lourd in out:
            out.add(h)                            # son atome lourd est dedans : il suit
    # Un hydrogène retenu sans porteur connu (eau isolée, ion) est gardé tel quel.
    for i in dedans:
        if est_h[i] and i not in porteur:
            out.add(i)
    return sorted(out)


def cap_cut_bonds(rec_atoms: Sequence[dict], idx: Sequence[int]) -> List[dict]:
    """Rebouche par des hydrogènes les liaisons coupées au bord de la région QM.

    Un carbone qui a perdu un voisin devient un radical : la densité calculée serait celle d'une espèce
    qui n'existe pas, et la topologie au voisinage de la coupure n'aurait aucun sens. L'hydrogène de
    rebouchage est posé dans la DIRECTION de la liaison coupée, à 1,09 Å — la longueur d'une liaison C–H.
    """
    inside = set(idx)
    P = np.array([[a["x"], a["y"], a["z"]] for a in rec_atoms], float)
    caps = []
    for i in idx:
        for j in range(len(rec_atoms)):
            if j in inside or j == i:
                continue
            v = P[j] - P[i]
            L = float(np.linalg.norm(v))
            if 0.5 < L < 1.75 and rec_atoms[j].get("el", "") != "H":
                caps.append({"el": "H", "x": float(P[i][0] + v[0] / L * 1.09),
                             "y": float(P[i][1] + v[1] / L * 1.09),
                             "z": float(P[i][2] + v[2] / L * 1.09),
                             "name": "HQ", "resn": "CAP", "chain": rec_atoms[i].get("chain", ""),
                             "resi": rec_atoms[i].get("resi", "")})
    return caps


def region_report(info: Dict, radius: float, whole_sidechains: bool) -> str:
    """Phrase qu'on lit AVANT de lancer : combien d'atomes, combien de résidus, et ce que ça coûtera."""
    n = int(info.get("n_atoms", 0))
    nres = len(info.get("residues", []))
    if n == 0:
        return ("Aucun atome de la protéine à moins de %.1f Å du ligand. Vérifie le centre de la boîte : "
                "à cette distance, le ligand n'est pas dans le site." % radius)
    cost = ("instantané" if n < 60 else "quelques minutes" if n < 150
            else "long — plusieurs dizaines de minutes par pose" if n < 300
            else "TRÈS long : au-delà de 300 atomes, un calcul quantique par pose n'est plus raisonnable")
    return ("Région QM : <b>%d atomes</b> du récepteur (%d résidus%s) plus le ligand. Coût attendu par "
            "pose : %s." % (n, nres, ", chaînes latérales entières" if whole_sidechains else "", cost))


#: Chaînes latérales, en formule semi-développée. Un rayon en ångströms ne dit rien tant qu'on ne voit
#: pas CE QUI entre dans la région : un méthionine apporte un soufre polarisable, une glycine
#: n'apporte rien du tout, et la densité ne décrit pas la même chose.
SIDE_CHAINS = {
    "GLY": "H", "ALA": "CH3", "SER": "CH2–OH", "CYS": "CH2–SH", "THR": "CH(OH)–CH3",
    "VAL": "CH(CH3)2", "LEU": "CH2–CH(CH3)2", "ILE": "CH(CH3)–CH2–CH3",
    "MET": "CH2–CH2–S–CH3", "PRO": "cycle –CH2–CH2–CH2–",
    "PHE": "CH2–C6H5", "TYR": "CH2–C6H4–OH", "TRP": "CH2–indole",
    "ASP": "CH2–COO⁻", "GLU": "CH2–CH2–COO⁻", "ASN": "CH2–CO–NH2", "GLN": "CH2–CH2–CO–NH2",
    "LYS": "(CH2)4–NH3⁺", "ARG": "(CH2)3–NH–C(NH2)=NH2⁺", "HIS": "CH2–imidazole",
    "HID": "CH2–imidazole (Nδ–H)", "HIE": "CH2–imidazole (Nε–H)", "HIP": "CH2–imidazole⁺",
    "CYX": "CH2–S– (pont disulfure)",
}


def side_chain(resn: str) -> str:
    """Formule semi-développée de la chaîne latérale, ou chaîne vide si ce n'est pas un acide aminé."""
    return SIDE_CHAINS.get((resn or "").strip().upper(), "")


def conformer_energies(mol, geoms) -> List[float]:
    """Énergie MMFF94 de chaque conformère, en kcal/mol, relative au plus bas.

    Ce qui intéresse n'est pas l'énergie absolue d'un champ de forces — elle ne veut rien dire hors
    contexte — mais l'ÉCART entre conformères : à plus de quelques kcal/mol du minimum, un conformère
    est peu peuplé à température ambiante et le docker dessus donne une pose qui n'existe guère en
    solution. Renvoie des NaN si le champ de forces ne s'applique pas à cette molécule.
    """
    import numpy as np
    out = [float("nan")] * len(geoms)
    try:
        from rdkit import Chem
        from rdkit.Chem import AllChem

        from lilian.chem import rdkit_bridge as rb
        rd = rb.to_rdkit(mol)
        props = AllChem.MMFFGetMoleculeProperties(rd)
        if props is None:
            return out
        conf = rd.GetConformer()
        vals = []
        for xyz in geoms:
            arr = np.asarray(xyz, float)
            if len(arr) != rd.GetNumAtoms():
                vals.append(float("nan"))
                continue
            for i, p in enumerate(arr):
                conf.SetAtomPosition(i, Chem.rdGeometry.Point3D(float(p[0]), float(p[1]), float(p[2])))
            ff = AllChem.MMFFGetMoleculeForceField(rd, props)
            vals.append(float(ff.CalcEnergy()) if ff is not None else float("nan"))
        finite = [v for v in vals if v == v]
        if finite:
            lo = min(finite)
            vals = [(v - lo) if v == v else v for v in vals]
        return vals
    except Exception:
        return out


def conformer_rmsds(geoms, elements) -> List[float]:
    """RMSD des atomes lourds de chaque conformère PAR RAPPORT AU PREMIER, après superposition.

    Ici, contrairement au tri des poses, la superposition est VOULUE : on compare des FORMES, pas des
    emplacements. Deux conformères identiques repliés dans deux orientations sont le même conformère ;
    c'est le changement de squelette qu'on cherche à voir.
    """
    if not len(geoms):
        return []
    ref = geoms[0]
    return [0.0] + [heavy_rmsd(ref, g, elements, superpose=True) for g in geoms[1:]]
