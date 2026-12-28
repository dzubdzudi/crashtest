"""Calculs chimiques des briques de criblage, sans aucune dépendance à l'interface.

Tout ce que fait le criblage de proprement chimique vit ici : états de protonation, tautomère
principal, descripteurs et règles ADMET, similarité, rangement par diversité, pharmacophore. Les
briques de `blocks.py` ne font que décrire des réglages, et `pipeline.py` ne fait qu'enchaîner —
de sorte que la chimie se vérifie sans ouvrir une fenêtre, et que chaque valeur produite peut être
comparée à ce qu'annonce la publication dont elle vient.

CE QUI EST CALCULÉ ICI EST UNE ESTIMATION, ET LE DIT. Aucune de ces grandeurs ne remplace une
mesure : un pKa tabulé par famille n'est pas le pKa de la molécule, et une règle publiée sur
quelques milliers de composés ne prédit pas le devenir d'un composé particulier. Les valeurs sont
donc rendues avec le nom de la règle qui les produit, pour qu'on sache toujours ce qu'on lit.
"""
from typing import Dict, List, Optional, Sequence, Tuple


# --------------------------------------------------------------------- protonation et tautomérie
#
# LES pKa SONT TABULÉS PAR FAMILLE, et c'est une approximation assumée. Le pKa d'un acide
# carboxylique dépend de ses voisins — un acide trifluoroacétique et un acide acétique sont séparés
# de trois unités — mais la question posée ici est binaire : à ce pH, le groupe est-il majoritairement
# chargé ? Pour la grande majorité des groupes usuels, la réponse ne change pas dans l'intervalle
# d'incertitude. Les cas limites (pH à moins d'une unité du pKa) sont signalés plutôt que tranchés.
#
# Chaque entrée : (nom, SMARTS, pKa, sens), où le sens dit ce qui arrive quand le pH dépasse le pKa.
ACIDES: Tuple[Tuple[str, str, float], ...] = (
    ("acide sulfonique", "[SX4](=O)(=O)[OX2H1]", -1.5),
    ("acide phosphonique", "[PX4](=O)([OX2H1])[OX2H1]", 2.0),
    ("acide carboxylique", "[CX3](=O)[OX2H1]", 4.2),
    ("tétrazole", "[nH]1nnnc1", 4.9),
    ("acide hydroxamique", "[CX3](=O)[NX3][OX2H1]", 9.0),
    ("imide", "[NX3H1](C=O)C=O", 9.5),
    ("sulfonamide", "[SX4](=O)(=O)[NX3H1]", 10.0),
    ("thiol", "[SX2H1]", 10.3),
    ("phénol", "[c][OX2H1]", 10.0),
)

BASES: Tuple[Tuple[str, str, float], ...] = (
    ("guanidine", "[NX3][CX3](=[NX2])[NX3]", 13.5),
    ("amidine", "[NX3][CX3]=[NX2]", 12.0),
    # LE MOTIF TIENT SUR UNE SEULE CHAÎNE. Écrit sur deux littéraux voisins, Python les recollait
    # bout à bout et la dernière exclusion se retrouvait HORS du crochet : le motif devenait
    # invalide, RDKit rendait None, et aucune amine n'était jamais protonée — l'éthylamine
    # ressortait neutre à pH 7,4, ce qui est faux de plus de trois unités de pH.
    ("amine aliphatique",
     "[NX3;H2,H1,H0;!$(N[a]);!$(NC=[O,N,S]);!$(N[SX4](=O)=O);!$(N#*);!$(N=*);!$([N+])]", 10.0),
    ("imidazole", "c1cnc[nH]1", 7.0),
    ("pyridine", "[nX2;$(n1ccccc1)]", 5.2),
    ("aniline", "[NX3H2,NX3H1;$(N[c])]", 4.6),
)

#: Au-delà de cet écart au pKa, l'état majoritaire ne fait aucun doute ; en deçà, on le signale.
MARGE_PKA = 1.0


def _rdkit():
    from rdkit import Chem
    from rdkit import RDLogger
    RDLogger.DisableLog("rdApp.*")
    return Chem


def _motif(Chem, smarts: str):
    """Compile un SMARTS, ou rend None s'il est fautif — une table ne doit pas faire tomber un criblage."""
    try:
        return Chem.MolFromSmarts(smarts)
    except Exception:
        return None


def etat_de_protonation(smiles: str, ph: float = 7.4) -> Dict:
    """Rend l'état majoritaire au pH demandé : SMILES, charge nette, groupes touchés.

    On ne génère PAS toutes les microespèces : on applique à chaque groupe reconnu la règle
    « acide déprotoné si pH > pKa, base protonée si pH < pKa », ce qui donne la forme majoritaire.
    C'est l'approximation usuelle, et elle suffit à ce que le docking et les descripteurs portent
    sur la bonne espèce — un acide carboxylique neutre à pH 7,4 est une erreur bien plus grossière
    que l'incertitude sur son pKa exact.
    """
    Chem = _rdkit()
    mol = Chem.MolFromSmiles(smiles or "")
    if mol is None:
        return {"erreur": "SMILES illisible"}
    rw = Chem.RWMol(mol)
    touches: List[str] = []
    limites: List[str] = []
    charge = 0
    # UN ATOME NE SE CHARGE QU'UNE FOIS, et un groupe reconnu interdit les motifs qui le
    # recouvrent. Une guanidine CONTIENT une amidine, qui contient elle-même une amine : sans
    # cette mémoire, les trois règles s'appliquaient l'une après l'autre et le guanidinium
    # ressortait doublement chargé. Les tables sont rangées du motif le plus spécifique au plus
    # général, de sorte que c'est toujours le plus précis qui l'emporte.
    consommes: set = set()

    def _appliquer(table, acide: bool):
        nonlocal charge
        for nom, smarts, pka in table:
            m = _motif(Chem, smarts)
            if m is None:
                continue
            # Le voisinage du pKa se signale, que la règle agisse ou non : c'est justement quand
            # elle est sur le point de basculer que l'utilisateur doit le savoir.
            if abs(ph - pka) < MARGE_PKA:
                limites.append("%s : pH à %.1f unité du pKa, les deux formes coexistent"
                               % (nom, abs(ph - pka)))
            agit = (ph > pka) if acide else (ph < pka)
            if not agit:
                continue
            vus = rw.GetSubstructMatches(m)
            if not vus:
                continue
            for occurrence in vus:
                if any(int(i) in consommes for i in occurrence):
                    continue
                cible = _atome_cible(rw, occurrence, acide)
                if cible is None:
                    continue
                a = rw.GetAtomWithIdx(cible)
                if a.GetFormalCharge() != 0:
                    continue          # déjà porté par le SMILES d'entrée : on n'y touche pas
                if acide:
                    if a.GetTotalNumHs() < 1:
                        continue
                    a.SetFormalCharge(-1)
                    a.SetNumExplicitHs(max(0, a.GetTotalNumHs() - 1))
                    charge -= 1
                else:
                    a.SetFormalCharge(+1)
                    a.SetNumExplicitHs(a.GetTotalNumHs() + 1)
                    charge += 1
                a.SetNoImplicit(True)
                consommes.update(int(i) for i in occurrence)
                touches.append("%s (pKa ≈ %.1f)" % (nom, pka))

    _appliquer(ACIDES, True)
    _appliquer(BASES, False)
    try:
        out = rw.GetMol()
        Chem.SanitizeMol(out)
        propre = Chem.MolToSmiles(out)
    except Exception:
        # Une règle qui produit une valence impossible ne doit pas emporter la molécule : on rend
        # la forme d'entrée en le disant, plutôt qu'une structure fausse ou rien du tout.
        return {"smiles_ph": Chem.MolToSmiles(mol), "charge_ph": 0,
                "groupes_ionises": "", "note_pka": "règle inapplicable, forme d'entrée conservée"}
    return {"smiles_ph": propre, "charge_ph": int(charge),
            "groupes_ionises": " ; ".join(sorted(set(touches))),
            "note_pka": " ; ".join(sorted(set(limites)))}


def _atome_cible(rw, occurrence: Sequence[int], acide: bool) -> Optional[int]:
    """Quel atome du motif porte la charge : l'oxygène ou le soufre acide, l'azote basique."""
    for i in occurrence:
        a = rw.GetAtomWithIdx(int(i))
        if acide and a.GetSymbol() in ("O", "S", "N") and a.GetTotalNumHs() >= 1:
            return int(i)
        if not acide and a.GetSymbol() == "N" and a.GetFormalCharge() == 0:
            return int(i)
    return None


def tautomere_principal(smiles: str) -> Dict:
    """Rend le tautomère canonique de RDKit et le nombre de formes dénombrées.

    Le choix du tautomère change les donneurs et accepteurs de liaison hydrogène, donc le docking
    et le pharmacophore. Le prendre au hasard de l'écriture du fichier d'entrée, c'est laisser le
    résultat dépendre de qui a tapé le SMILES.
    """
    Chem = _rdkit()
    from rdkit.Chem.MolStandardize import rdMolStandardize
    mol = Chem.MolFromSmiles(smiles or "")
    if mol is None:
        return {"erreur": "SMILES illisible"}
    te = rdMolStandardize.TautomerEnumerator()
    try:
        canon = te.Canonicalize(mol)
        n = len(te.Enumerate(mol))
    except Exception:
        return {"smiles_tautomere": Chem.MolToSmiles(mol), "n_tautomeres": 1}
    return {"smiles_tautomere": Chem.MolToSmiles(canon), "n_tautomeres": int(n)}


# ------------------------------------------------------------------------------ descripteurs ADMET
def esol_logS(mol) -> Optional[float]:
    """Solubilité aqueuse estimée (log S, mol/L) par l'équation ESOL de Delaney (2004).

    logS = 0,16 − 0,63·clogP − 0,0062·MW + 0,066·RB − 0,74·AP

    Quatre descripteurs, une régression publiée sur 2 874 composés : c'est une estimation grossière
    et c'est dit comme tel. Elle a le mérite d'être reproductible et vérifiable ligne à ligne.
    """
    try:
        from rdkit.Chem import Crippen, Descriptors, rdMolDescriptors
        aromatiques = sum(1 for a in mol.GetAtoms() if a.GetIsAromatic())
        lourds = mol.GetNumHeavyAtoms()
        ap = (aromatiques / lourds) if lourds else 0.0
        return float(0.16 - 0.63 * Crippen.MolLogP(mol) - 0.0062 * Descriptors.MolWt(mol)
                     + 0.066 * rdMolDescriptors.CalcNumRotatableBonds(mol) - 0.74 * ap)
    except Exception:
        return None


def logd(logp: float, charge: float) -> float:
    """logD approché à partir du logP et de la charge nette au pH considéré.

    Une espèce chargée se partage beaucoup moins dans l'octanol. La correction employée ici est la
    plus simple qui soit — une unité de log par charge — et ne prétend à rien de plus : elle évite
    seulement de présenter le logP d'une forme neutre pour une molécule qui est ionisée au pH du
    test, ce qui est l'erreur la plus courante et la plus trompeuse.
    """
    return float(logp) - abs(float(charge or 0.0))


def admet(smiles: str, charge_ph: Optional[float] = None) -> Dict:
    """Descripteurs et règles publiées renseignant sur le devenir d'un composé.

    CE N'EST PAS UNE PRÉDICTION ADMET au sens des modèles appris : ce sont des descripteurs et des
    règles, chacune citable, chacune calculée de la même façon pour tout le monde. On y gagne en
    honnêteté ce qu'on y perd en finesse — une règle dit pourquoi elle écarte, un modèle ne le dit
    pas, et un modèle entraîné sur une autre chimie que la vôtre se trompe sans prévenir.
    """
    Chem = _rdkit()
    from rdkit.Chem import Crippen, Descriptors, QED, rdMolDescriptors
    mol = Chem.MolFromSmiles(smiles or "")
    if mol is None:
        return {"erreur": "SMILES illisible"}
    mw = float(Descriptors.MolWt(mol))
    logp = float(Crippen.MolLogP(mol))
    tpsa = float(rdMolDescriptors.CalcTPSA(mol))
    hbd = int(rdMolDescriptors.CalcNumHBD(mol))
    hba = int(rdMolDescriptors.CalcNumHBA(mol))
    rb = int(rdMolDescriptors.CalcNumRotatableBonds(mol))
    cycles_ar = int(rdMolDescriptors.CalcNumAromaticRings(mol))
    fsp3 = float(rdMolDescriptors.CalcFractionCSP3(mol))
    lourds = int(mol.GetNumHeavyAtoms())
    stereo = len(Chem.FindMolChiralCenters(mol, includeUnassigned=True, useLegacyImplementation=False))
    out = {
        "mw": round(mw, 2), "logp": round(logp, 2), "tpsa": round(tpsa, 2),
        "hbd": hbd, "hba": hba, "rot_bonds": rb, "aromatic_rings": cycles_ar,
        "fsp3": round(fsp3, 3), "heavy_atoms": lourds, "stereocentres": int(stereo),
        "qed": round(float(QED.qed(mol)), 3),
    }
    s = esol_logS(mol)
    if s is not None:
        out["logs_esol"] = round(s, 2)
    if charge_ph is not None:
        out["logd_ph"] = round(logd(logp, charge_ph), 2)

    # --- règles publiées, chacune comptée en VIOLATIONS pour qu'on puisse en tolérer.
    out["lipinski_violations"] = int((mw > 500) + (logp > 5) + (hbd > 5) + (hba > 10))
    out["veber_violations"] = int((rb > 10) + (tpsa > 140))
    # Ghose : 160 ≤ MW ≤ 480, −0,4 ≤ logP ≤ 5,6, 20 ≤ atomes ≤ 70, réfractivité 40 ≤ MR ≤ 130.
    mr = float(Crippen.MolMR(mol))
    out["molar_refractivity"] = round(mr, 2)
    out["ghose_violations"] = int(not (160 <= mw <= 480) + 0) + int(not (-0.4 <= logp <= 5.6)) \
        + int(not (20 <= lourds <= 70)) + int(not (40 <= mr <= 130))
    # Egan (absorption orale) : TPSA ≤ 131,6 et −1 ≤ logP ≤ 5,88.
    out["egan_violations"] = int(tpsa > 131.6) + int(not (-1.0 <= logp <= 5.88))
    # Muegge : filtre « drug-likeness » à sept conditions.
    out["muegge_violations"] = int(not (200 <= mw <= 600)) + int(not (-2 <= logp <= 5)) \
        + int(tpsa > 150) + int(rdMolDescriptors.CalcNumRings(mol) > 7) + int(hbd > 5) \
        + int(hba > 10) + int(rb > 15)
    # Règle de trois (fragments).
    out["ro3_violations"] = int(mw > 300) + int(logp > 3) + int(hbd > 3) + int(hba > 3) + int(rb > 3)
    # Lead-likeness : 250 ≤ MW ≤ 350, logP ≤ 3,5, rotables ≤ 7.
    out["leadlike_violations"] = int(not (250 <= mw <= 350)) + int(logp > 3.5) + int(rb > 7)
    # Franchissement de la barrière hémato-encéphalique, règle d'Egan-Lanevskij simplifiée.
    out["bbb_likely"] = int(tpsa <= 90 and mw <= 450 and hbd <= 3 and 1.0 <= logp <= 4.0)
    return out


ALERTES = ("BRENK", "NIH", "PAINS")


def alertes_structurales(smiles: str, catalogues: Sequence[str] = ALERTES) -> Dict:
    """Compte les motifs signalés par les catalogues d'alertes de RDKit, catalogue par catalogue."""
    Chem = _rdkit()
    from rdkit.Chem import FilterCatalog
    mol = Chem.MolFromSmiles(smiles or "")
    if mol is None:
        return {"erreur": "SMILES illisible"}
    out: Dict[str, object] = {}
    noms: List[str] = []
    for nom in catalogues:
        try:
            p = FilterCatalog.FilterCatalogParams()
            p.AddCatalog(getattr(FilterCatalog.FilterCatalogParams.FilterCatalogs, nom))
            cat = FilterCatalog.FilterCatalog(p)
            touches = cat.GetMatches(mol)
            out["alert_%s" % nom.lower()] = len(touches)
            noms += [t.GetDescription() for t in touches]
        except Exception:
            out["alert_%s" % nom.lower()] = 0
    out["alertes_total"] = int(sum(v for k, v in out.items() if k.startswith("alert_")))
    out["alertes_noms"] = " ; ".join(sorted(set(noms))[:6])
    return out


# ------------------------------------------------------------------------------------- similarité
def empreinte(smiles: str, rayon: int = 2, bits: int = 2048):
    """Empreinte circulaire de Morgan — l'empreinte de référence pour la similarité en criblage."""
    Chem = _rdkit()
    from rdkit.Chem import rdFingerprintGenerator as FG
    mol = Chem.MolFromSmiles(smiles or "")
    if mol is None:
        return None
    return FG.GetMorganGenerator(radius=int(rayon), fpSize=int(bits)).GetFingerprint(mol)


def tanimoto(smiles: str, references: Sequence, rayon: int = 2, bits: int = 2048) -> Dict:
    """Similarité de Tanimoto à un jeu de références : la plus forte, et la référence qui la porte.

    `references` est une suite de couples (nom, empreinte) préparés une fois pour toutes : recalculer
    l'empreinte des références à chaque molécule du lot coûterait autant que le criblage lui-même.
    """
    from rdkit import DataStructs
    fp = empreinte(smiles, rayon, bits)
    if fp is None or not references:
        return {"tanimoto_max": None, "tanimoto_ref": ""}
    best, qui = -1.0, ""
    for nom, ref in references:
        if ref is None:
            continue
        s = float(DataStructs.TanimotoSimilarity(fp, ref))
        if s > best:
            best, qui = s, nom
    if best < 0:
        return {"tanimoto_max": None, "tanimoto_ref": ""}
    return {"tanimoto_max": round(best, 4), "tanimoto_ref": qui}


# ------------------------------------------------------------------------------------- diversité
def bornes_par_defaut() -> Dict[str, List[float]]:
    """Bornes fixes de départ, celles des intervalles usuels d'un composé à visée orale."""
    return {"mw": [150.0, 250.0, 350.0, 450.0, 550.0],
            "logp": [-1.0, 1.0, 2.0, 3.0, 5.0],
            "tpsa": [20.0, 60.0, 90.0, 140.0]}


def reperes_de_la_chimiotheque(valeurs: Sequence[float]) -> Dict[str, float]:
    """Min, quartiles et max d'une grandeur sur le lot — ce qu'il faut voir pour choisir des bornes.

    Des bornes fixes sont comparables d'un criblage à l'autre, mais on ne sait pas où les poser
    sans connaître le lot : des bornes de masse 150-550 sur une chimiothèque de fragments mettent
    tout dans la première case, et le tri par diversité ne trie plus rien.
    """
    v = sorted(float(x) for x in valeurs if x is not None)
    if not v:
        return {}

    def q(p: float) -> float:
        if len(v) == 1:
            return v[0]
        i = p * (len(v) - 1)
        bas = int(i)
        haut = min(bas + 1, len(v) - 1)
        return v[bas] + (v[haut] - v[bas]) * (i - bas)

    return {"n": len(v), "min": round(v[0], 2), "q1": round(q(0.25), 2), "median": round(q(0.5), 2),
            "q3": round(q(0.75), 2), "max": round(v[-1], 2)}


def case_de(valeur: Optional[float], bornes: Sequence[float]) -> int:
    """Rang de la case où tombe une valeur ; -1 si la valeur manque."""
    if valeur is None:
        return -1
    n = 0
    for b in bornes:
        if float(valeur) >= float(b):
            n += 1
    return n


def case_par_largeur(valeur: Optional[float], largeur: float, origine: float = 0.0) -> int:
    """Rang de la case quand les cases ont toutes la MÊME largeur ; -1 si la valeur manque.

    POURQUOI UNE LARGEUR PLUTÔT QU'UNE LISTE DE BORNES. Une liste demande de choisir chaque coupure
    à la main, donc de connaître déjà la chimiothèque, et elle ne se transpose pas : les bornes
    posées sur un lot de fragments n'ont plus de sens sur un lot de composés entiers. Une largeur —
    « 50 g/mol », « 0,5 unité de logP », « 10 Å² » — se dit en une fois, se comprend sans tableau,
    et découpe n'importe quel lot de la même façon. C'est aussi la seule forme qui se dessine : les
    cases sont alors des cubes réguliers, et l'image du cube découpé dit exactement ce que fait
    l'algorithme.
    """
    if valeur is None:
        return -1
    import math
    if float(largeur) <= 0:
        return 0
    return int(math.floor((float(valeur) - float(origine)) / float(largeur)))


def repartir_en_cases(lignes: Sequence[Dict], bornes: Dict[str, Sequence[float]],
                      par_case: int = 5, colonne: str = "", meilleur_grand: bool = False,
                      graine: int = 2026,
                      largeurs: Optional[Dict[str, float]] = None) -> Tuple[List[int], Dict]:
    """Garde au plus `par_case` molécules par case de l'espace (MW, logP, TPSA).

    Rend les indices gardés et un compte rendu des cases. Le choix à l'intérieur d'une case suit
    `colonne` si elle est donnée — on garde alors les mieux notées —, et sinon un tirage de graine
    fixe : reproductible d'un criblage à l'autre, ce qui est tout l'intérêt d'une graine.

    POURQUOI TRIER AINSI. Garder « les mille meilleures » d'un criblage donne mille analogues du
    même squelette : le score récompense une famille, et la liste finale n'explore rien. Découper
    l'espace physico-chimique et n'en garder qu'un petit nombre par case force la variété là où
    elle compte — ce qu'on peut formuler, doser et faire entrer dans une cellule.
    """
    import random
    cases: Dict[Tuple[int, int, int], List[int]] = {}
    sans = []

    def rang(r, k):
        """Par largeur si une largeur est donnée pour cette grandeur, par bornes sinon."""
        if largeurs and largeurs.get(k):
            return case_par_largeur(r.get(k), float(largeurs[k]))
        return case_de(r.get(k), bornes.get(k, ()))

    for i, r in enumerate(lignes):
        cle = tuple(rang(r, k) for k in ("mw", "logp", "tpsa"))
        if -1 in cle:
            sans.append(i)
            continue
        cases.setdefault(cle, []).append(i)
    gardes: List[int] = []
    alea = random.Random(int(graine))
    for cle, membres in sorted(cases.items()):
        if colonne:
            notes = [(lignes[i].get(colonne), i) for i in membres]
            connus = [(v, i) for v, i in notes if isinstance(v, (int, float))]
            inconnus = [i for v, i in notes if not isinstance(v, (int, float))]
            connus.sort(key=lambda t: float(t[0]), reverse=bool(meilleur_grand))
            ordre = [i for _v, i in connus] + inconnus
        else:
            ordre = list(membres)
            alea.shuffle(ordre)
        gardes += ordre[:max(1, int(par_case))]
    compte = {"cases_occupees": len(cases), "gardees": len(gardes),
              "sans_valeur": len(sans),
              "case_la_plus_peuplee": max((len(v) for v in cases.values()), default=0)}
    return sorted(gardes), compte


# ---------------------------------------------------------------------------------- pharmacophore
FAMILLES = ("Aromatic", "Donor", "Acceptor", "Hydrophobe", "PosIonizable", "NegIonizable")


def _fabrique():
    """Fabrique de caractéristiques de RDKit, construite une seule fois."""
    global _FABRIQUE
    try:
        return _FABRIQUE
    except NameError:
        pass
    import os
    from rdkit import RDConfig
    from rdkit.Chem import ChemicalFeatures
    _FABRIQUE = ChemicalFeatures.BuildFeatureFactory(
        os.path.join(RDConfig.RDDataDir, "BaseFeatures.fdef"))
    return _FABRIQUE


def caracteristiques(mol, conformere: int = 0) -> Dict[str, List]:
    """Positions des caractéristiques pharmacophoriques d'un conformère, par famille."""
    f = _fabrique()
    out: Dict[str, List] = {}
    for feat in f.GetFeaturesForMol(mol, confId=int(conformere)):
        fam = feat.GetFamily()
        p = feat.GetPos(int(conformere))
        out.setdefault(fam, []).append((float(p.x), float(p.y), float(p.z)))
    return out


def satisfait_pharmacophore(smiles: str, contraintes: Sequence[Dict], n_conformeres: int = 10,
                            graine: int = 2026, mol=None) -> Dict:
    """Dit si une molécule peut satisfaire TOUTES les contraintes dans un même conformère.

    UN PHARMACOPHORE SE VÉRIFIE EN TROIS DIMENSIONS, ET SUR UNE SEULE FORME À LA FOIS. Exiger un
    cycle aromatique à 5 Å d'un accepteur ne veut rien dire si les deux distances sont mesurées sur
    deux conformères différents : la molécule ne peut pas adopter les deux en même temps. On
    engendre donc plusieurs formes et l'on cherche celle qui satisfait l'ensemble.

    Chaque contrainte : {"a": famille, "b": famille, "dmin": Å, "dmax": Å}.
    """
    Chem = _rdkit()
    from rdkit.Chem import AllChem
    if mol is None:
        mol = Chem.MolFromSmiles(smiles or "")
        if mol is None:
            return {"erreur": "SMILES illisible"}
        mol = Chem.AddHs(mol)
        p = AllChem.ETKDGv3()
        p.randomSeed = int(graine)
        if AllChem.EmbedMultipleConfs(mol, numConfs=max(1, int(n_conformeres)), params=p) == 0:
            return {"pharmacophore_ok": 0, "pharmacophore_note": "aucun conformère engendré"}
    if not contraintes:
        return {"pharmacophore_ok": 1, "pharmacophore_note": "aucune contrainte"}
    manquantes: List[str] = []
    for conf in mol.GetConformers():
        feats = caracteristiques(mol, conf.GetId())
        absentes = [c for c in contraintes
                    if not feats.get(str(c.get("a"))) or not feats.get(str(c.get("b")))]
        if absentes:
            manquantes = ["%s–%s : caractéristique absente" % (c.get("a"), c.get("b"))
                          for c in absentes]
            continue
        if all(_paire_ok(feats, c) for c in contraintes):
            return {"pharmacophore_ok": 1, "pharmacophore_note": "",
                    "pharmacophore_conformere": int(conf.GetId())}
    note = " ; ".join(sorted(set(manquantes))) or "aucun conformère ne satisfait les distances"
    return {"pharmacophore_ok": 0, "pharmacophore_note": note}


def _paire_ok(feats: Dict[str, List], c: Dict) -> bool:
    """Existe-t-il un couple de caractéristiques dont la distance tombe dans l'intervalle demandé ?"""
    import math
    a = feats.get(str(c.get("a"))) or []
    b = feats.get(str(c.get("b"))) or []
    dmin = float(c.get("dmin", 0.0))
    dmax = float(c.get("dmax", 99.0))
    for pa in a:
        for pb in b:
            if pa is pb:
                continue
            d = math.dist(pa, pb)
            if d <= 1e-6:
                continue           # la même caractéristique comptée deux fois
            if dmin <= d <= dmax:
                return True
    return False
