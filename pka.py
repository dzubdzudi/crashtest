"""Estimation de pKa par table de groupes (SMARTS + valeurs de référence), avec incertitude affichée.

Ce n'est PAS un calcul quantique : on reconnaît le groupe fonctionnel de l'atome cliqué et on renvoie la valeur typique
de la littérature pour ce groupe. Les règles sont ordonnées de la plus spécifique à la plus générale ; la première qui
correspond gagne. Les valeurs pour pKa > 15 sont des estimations de type « table d'Evans » (échelle étendue), à ± 2–3 unités.
"""
from typing import Dict, List, Optional

from lilian.chem import rdkit_bridge as rb

# (nom, SMARTS, position de l'atome acide/basique dans le motif, pKa, incertitude ±, commentaire)
ACID_RULES = [
    ("acide sulfonique (O–H)", "[SX4](=O)(=O)[OX2H1]", 3, -2.8, 1.5, "acide fort"),
    ("acide phosphonique/phosphorique (1re acidité, O–H)", "[PX4](=O)[OX2H1]", 2, 2.0, 1.0, ""),
    ("acide carboxylique (O–H)", "[CX3](=O)[OX2H1]", 2, 4.7, 1.0, "aliphatique ≈ 4,8 ; aromatique ≈ 4,2 ; α-halogéné plus acide"),
    ("thiophénol (S–H)", "[c][SX2H1]", 1, 6.6, 1.0, ""),
    ("phénol (O–H)", "[c][OX2H1]", 1, 10.0, 1.5, "nitrophénols ≈ 7 ; groupes donneurs ≈ 10,3"),
    ("sulfonamide (N–H)", "[NX3;H1,H2][SX4](=O)=O", 0, 10.1, 1.5, ""),
    ("imide (N–H)", "[NX3H1]([CX3]=O)[CX3]=O", 0, 9.6, 1.5, "succinimide ≈ 9,6"),
    ("1,3-dicétone (C–H)", "[CX4;!H0]([CX3](=O)[#6])[CX3](=O)[#6]", 0, 9.0, 1.5, "acétylacétone ≈ 9"),
    ("β-cétoester (C–H)", "[CX4;!H0]([CX3](=O)[#6])[CX3](=O)[OX2]", 0, 11.0, 1.5, ""),
    ("malonate (C–H)", "[CX4;!H0]([CX3](=O)[OX2])[CX3](=O)[OX2]", 0, 13.0, 1.5, ""),
    ("nitroalcane (C–H en α)", "[CX4;!H0][N+](=O)[O-]", 0, 10.2, 1.5, "nitrométhane ≈ 10,2"),
    ("thiol aliphatique (S–H)", "[CX4][SX2H1]", 1, 10.5, 1.0, ""),
    ("eau (O–H)", "[OX2H2]", 0, 15.7, 0.3, ""),
    ("alcool (O–H)", "[CX4][OX2H1]", 1, 16.0, 2.0, "méthanol ≈ 15,5 ; tert-butanol ≈ 17–19"),
    ("amide (N–H)", "[NX3;H1,H2][CX3]=O", 0, 17.0, 2.5, "échelle étendue ; ≈ 25 dans le DMSO"),
    ("aldéhyde (C–H en α)", "[CX4;!H0][CX3H1]=O", 0, 17.0, 2.0, "acétaldéhyde ≈ 17"),
    ("aldéhyde/cétone (C–H en α)", "[CX4;!H0][CX3](=O)[#6,#1]", 0, 19.5, 2.0, "acétone ≈ 19–20"),
    ("ester (C–H en α)", "[CX4;!H0][CX3](=O)[OX2][#6]", 0, 25.0, 2.5, "acétate d'éthyle ≈ 25"),
    ("nitrile (C–H en α)", "[CX4;!H0][CX2]#N", 0, 25.0, 3.0, "acétonitrile ≈ 25"),
    ("alcyne terminal (C–H)", "[CX2H1]#[CX2]", 0, 25.0, 2.0, "acétylène ≈ 25"),
    ("amide (C–H en α)", "[CX4;!H0][CX3](=O)[NX3]", 0, 30.0, 3.0, ""),
    ("aniline (N–H)", "[NX3;H1,H2;$(N-a)]", 0, 30.0, 3.0, "échelle étendue"),
    ("amine (N–H)", "[NX3;H1,H2;!$(N-C=O);!$(N-S(=O)=O);!$(N-a)]", 0, 35.0, 3.0, "diisopropylamine ≈ 36"),
    ("toluène / benzylique (C–H)", "[CX4;!H0]c", 0, 41.0, 3.0, ""),
    ("allylique (C–H)", "[CX4;!H0]C=C", 0, 43.0, 3.0, "propène ≈ 43"),
    ("benzène / aromatique (C–H)", "[cH]", 0, 43.0, 3.0, ""),
    ("vinylique (C–H)", "[CX3;!H0]=[CX3]", 0, 44.0, 3.0, "éthylène ≈ 44"),
    ("alcane (C–H)", "[CX4;!H0]", 0, 50.0, 3.0, "ordre de grandeur"),
]

# pKa de l'acide conjugué (l'atome cible est celui qui prend le proton)
BASE_RULES = [
    ("guanidine", "[NX3]C(=[NX2;!$(N-C=O)])[NX3]", 2, 13.6, 1.0, ""),
    ("amidine", "[#6][CX3](=[NX2;!$(N-C=O)])[NX3;!$(N-C=O)]", 2, 12.4, 1.0, ""),
    ("amine primaire", "[NX3;H2;!$(N-[!#6;!#1]);!$(N-C=[O,S,N]);!$(N-a);!$(N-S)]", 0, 10.6, 1.0, ""),
    ("amine secondaire", "[NX3;H1;!$(N-[!#6;!#1]);!$(N-C=[O,S,N]);!$(N-a);!$(N-S)]", 0, 10.7, 1.0, ""),
    ("amine tertiaire", "[NX3;H0;!$(N-[!#6;!#1]);!$(N-C=[O,S,N]);!$(N-a);!$(N-S)]", 0, 9.8, 1.0, "Et₃N ≈ 10,7 ; Me₃N ≈ 9,8"),
    ("imidazole", "[nX2;r5]1:c:[nX3]:c:c1", 0, 7.0, 0.5, ""),
    ("pyridine", "[nX2;r6]", 0, 5.2, 1.0, "dépend fortement des substituants"),
    ("aniline", "[NX3;$(N-a);!$(N-C=[O,S,N]);!$(N-S)]", 0, 4.6, 1.0, ""),
    ("amide (O protoné)", "[OX1]=[CX3][NX3]", 0, -0.5, 1.5, ""),
    ("alcool (O protoné)", "[OX2H1][CX4]", 0, -2.0, 1.5, ""),
    ("éther (O protoné)", "[OX2]([#6])[#6]", 0, -3.5, 1.5, ""),
    ("ester (O carbonyle protoné)", "[OX1]=[CX3][OX2][#6]", 0, -6.5, 1.5, ""),
    ("aldéhyde/cétone (O protoné)", "[OX1]=[CX3]([#6])[#6,#1]", 0, -7.0, 2.0, ""),
]

_cache: Dict[str, object] = {}


def _patt(sma: str):
    if sma not in _cache:
        _cache[sma] = rb.Chem.MolFromSmarts(sma) if rb.HAS_RDKIT else None
    return _cache[sma]


def estimate(m, atom_index: int, h_clicked: bool = False) -> List[Dict]:
    """Renvoie la liste des estimations pour l'atome (ou pour son H si h_clicked) : acide d'abord, puis base."""
    if not rb.HAS_RDKIT:
        raise RuntimeError("RDKit est nécessaire pour estimer un pKa")
    a = m.atoms[atom_index]
    if a.el == "H":
        nb = m.neighbors(atom_index)
        if not nb:
            return []
        atom_index, h_clicked = nb[0], True
        a = m.atoms[atom_index]
    mol, heavy, mp = rb._heavy_mol(m)
    try:
        rb.Chem.SanitizeMol(mol)
    except Exception:
        mol.UpdatePropertyCache(strict=False)
        rb.Chem.GetSymmSSSR(mol)
    k = mp[atom_index]
    out: List[Dict] = []
    nh = m.n_h(atom_index) if not m.no_h else 1
    if nh > 0 or h_clicked:
        for name, sma, pos, pka, unc, note in ACID_RULES:
            p = _patt(sma)
            if p is None:
                continue
            if any(match[pos] == k for match in mol.GetSubstructMatches(p)):
                out.append({"kind": "acide", "name": name, "pka": pka, "unc": unc, "note": note})
                break
    if not h_clicked:
        for name, sma, pos, pka, unc, note in BASE_RULES:
            p = _patt(sma)
            if p is None:
                continue
            if any(match[pos] == k for match in mol.GetSubstructMatches(p)):
                out.append({"kind": "base", "name": name, "pka": pka, "unc": unc, "note": note})
                break
    return out


def describe(res: List[Dict]) -> str:
    if not res:
        return "pKa : aucun groupe reconnu pour cet atome"
    parts = []
    for r in res:
        what = "pKa (acide)" if r["kind"] == "acide" else "pKaH (acide conjugué)"
        parts.append(f"{what} ≈ {r['pka']:g} ± {r['unc']:g} — {r['name']}")
    return "  |  ".join(parts)


def short(res: List[Dict]) -> str:
    if not res:
        return ""
    r = res[0]
    return f"pKa≈{r['pka']:g}" if r["kind"] == "acide" else f"pKaH≈{r['pka']:g}"
