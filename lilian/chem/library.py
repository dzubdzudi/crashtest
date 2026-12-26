"""Bibliothèque de fragments à poser dans le dessin 2D : acides aminés, lipides, acides nucléiques, sucres.

Chaque entrée est un SMILES. L'intérêt n'est pas de remplacer le dessin à la main, c'est d'éviter de
redessiner pour la dixième fois une sphingosine ou un acide aminé exotique. La liste est volontairement
large : une entrée inutile ne coûte rien, une entrée manquante coûte un quart d'heure.

Les acides aminés sont donnés sous forme libre, non ionisée, telle qu'on l'écrit sur le papier. Les sucres
sont donnés en forme cyclique (pyranose ou furanose) avec la stéréochimie, parce qu'un sucre sans
stéréochimie ne veut rien dire.

Les constructeurs (`fatty_acid_smiles`, `nucleic_smiles`) assemblent un SMILES à la demande : c'est ce qui
permet de demander « C18:3 ω-3 tout cis » ou de taper une séquence d'ADN et de la voir dessinée.
"""
from typing import Dict, List, NamedTuple, Optional, Tuple


def _tr(s: str) -> str:
    """Traduit un texte destiné à l'interface."""
    from lilian.traduction import tr_texte
    return tr_texte(s) or s



class Frag(NamedTuple):
    name: str
    code: str            # code à trois lettres, ou abréviation usuelle
    smiles: str
    note: str = ""


# --------------------------------------------------------------------------- acides aminés
#: les 20 protéinogènes, puis les deux ajoutés par le code génétique, puis les non protéinogènes et
#: bactériens qu'on rencontre vraiment (parois, antibiotiques, voies métaboliques)
AMINO: List[Frag] = [
    Frag("Alanine", "Ala", "C[C@@H](N)C(=O)O"),
    Frag("Arginine", "Arg", "NC(=N)NCCC[C@@H](N)C(=O)O"),
    Frag("Asparagine", "Asn", "NC(=O)C[C@@H](N)C(=O)O"),
    Frag("Acide aspartique", "Asp", "OC(=O)C[C@@H](N)C(=O)O"),
    Frag("Cystéine", "Cys", "SC[C@@H](N)C(=O)O"),
    Frag("Glutamine", "Gln", "NC(=O)CC[C@@H](N)C(=O)O"),
    Frag("Acide glutamique", "Glu", "OC(=O)CC[C@@H](N)C(=O)O"),
    Frag("Glycine", "Gly", "NCC(=O)O"),
    Frag("Histidine", "His", "O=C(O)[C@@H](N)Cc1c[nH]cn1"),
    Frag("Isoleucine", "Ile", "CC[C@H](C)[C@@H](N)C(=O)O"),
    Frag("Leucine", "Leu", "CC(C)C[C@@H](N)C(=O)O"),
    Frag("Lysine", "Lys", "NCCCC[C@@H](N)C(=O)O"),
    Frag("Méthionine", "Met", "CSCC[C@@H](N)C(=O)O"),
    Frag("Phénylalanine", "Phe", "O=C(O)[C@@H](N)Cc1ccccc1"),
    Frag("Proline", "Pro", "OC(=O)[C@@H]1CCCN1"),
    Frag("Sérine", "Ser", "OC[C@@H](N)C(=O)O"),
    Frag("Thréonine", "Thr", "C[C@@H](O)[C@@H](N)C(=O)O"),
    Frag("Tryptophane", "Trp", "O=C(O)[C@@H](N)Cc1c[nH]c2ccccc12"),
    Frag("Tyrosine", "Tyr", "O=C(O)[C@@H](N)Cc1ccc(O)cc1"),
    Frag("Valine", "Val", "CC(C)[C@@H](N)C(=O)O"),
    Frag("Sélénocystéine", "Sec", "[SeH]C[C@@H](N)C(=O)O", "21e acide aminé, codon UGA recodé"),
    Frag("Pyrrolysine", "Pyl", "C[C@H]1CC=N[C@@H]1C(=O)NCCCC[C@@H](N)C(=O)O",
         "22e acide aminé, archées méthanogènes"),
    # --- non protéinogènes et bactériens
    Frag("D-alanine", "D-Ala", "C[C@H](N)C(=O)O", "paroi bactérienne (peptidoglycane)"),
    Frag("Acide D-glutamique", "D-Glu", "OC(=O)CC[C@H](N)C(=O)O", "peptidoglycane"),
    Frag("Acide diaminopimélique", "Dap", "N[C@@H](CCC[C@@H](N)C(=O)O)C(=O)O",
         "pontage du peptidoglycane des bactéries à Gram négatif"),
    Frag("Ornithine", "Orn", "NCCC[C@@H](N)C(=O)O", "cycle de l'urée"),
    Frag("Citrulline", "Cit", "NC(=O)NCCC[C@@H](N)C(=O)O", "cycle de l'urée, citrullination"),
    Frag("Homosérine", "Hse", "OCC[C@@H](N)C(=O)O", "voie de la méthionine"),
    Frag("Homocystéine", "Hcy", "SCC[C@@H](N)C(=O)O"),
    Frag("Hydroxyproline (4R)", "Hyp", "OC(=O)[C@@H]1C[C@@H](O)CN1", "collagène"),
    Frag("5-hydroxylysine", "Hyl", "NC[C@@H](O)CC[C@@H](N)C(=O)O", "collagène"),
    Frag("Acide α-aminobutyrique", "Abu", "CC C[C@@H](N)C(=O)O".replace(" ", "")),
    Frag("Norleucine", "Nle", "CCCC[C@@H](N)C(=O)O"),
    Frag("Norvaline", "Nva", "CCC[C@@H](N)C(=O)O"),
    Frag("tert-leucine", "Tle", "CC(C)(C)[C@@H](N)C(=O)O"),
    Frag("Acide α-aminoisobutyrique", "Aib", "CC(C)(N)C(=O)O", "peptaïbols fongiques"),
    Frag("Sarcosine", "Sar", "CNCC(=O)O", "N-méthylglycine"),
    Frag("β-alanine", "β-Ala", "NCCC(=O)O", "coenzyme A, carnosine"),
    Frag("Acide γ-aminobutyrique", "GABA", "NCCCC(=O)O", "neurotransmetteur"),
    Frag("Taurine", "Tau", "NCCS(=O)(=O)O", "sels biliaires"),
    Frag("Acide azétidine-2-carboxylique", "Aze", "OC(=O)[C@@H]1CCN1", "betterave, muguet"),
    Frag("Acide pipécolique", "Pip", "OC(=O)[C@@H]1CCCCN1"),
    Frag("Acide 2-aminoadipique", "Aad", "OC(=O)CCC[C@@H](N)C(=O)O", "voie de la lysine (champignons)"),
    Frag("Acide 2,4-diaminobutyrique", "Dab", "NCC[C@@H](N)C(=O)O", "polymyxines"),
    Frag("Acide 2,3-diaminopropanoïque", "Dpr", "NC[C@@H](N)C(=O)O"),
    Frag("Thyroxine (T4)", "T4", "N[C@@H](Cc1cc(I)c(Oc2cc(I)c(O)c(I)c2)c(I)c1)C(=O)O", "hormone thyroïdienne"),
    Frag("3,4-dihydroxyphénylalanine", "DOPA", "N[C@@H](Cc1ccc(O)c(O)c1)C(=O)O", "précurseur de la dopamine"),
    Frag("Phosphosérine", "Sep", "OP(=O)(O)OC[C@@H](N)C(=O)O", "phosphorylation"),
    Frag("Phosphothréonine", "Tpo", "C[C@@H](OP(=O)(O)O)[C@@H](N)C(=O)O"),
    Frag("Phosphotyrosine", "Ptr", "N[C@@H](Cc1ccc(OP(=O)(O)O)cc1)C(=O)O"),
    Frag("Cystine", "Cys-Cys", "N[C@@H](CSSC[C@@H](N)C(=O)O)C(=O)O", "pont disulfure"),
    Frag("Acide kaïnique", "Kai", "C[C@H](C(=C)C)[C@@H]1C[C@H](C(=O)O)N[C@@H]1C(=O)O", "algue, agoniste du glutamate"),
    Frag("Acide tranexamique", "Txa", "NC[C@H]1CC[C@@H](CC1)C(=O)O", "antifibrinolytique"),
    Frag("Lanthionine", "Lan", "N[C@@H](CSC[C@@H](N)C(=O)O)C(=O)O", "lantibiotiques (nisine)"),
]

# --------------------------------------------------------------------------- lipides
FATTY: List[Frag] = [
    Frag("Acide laurique (C12:0)", "C12:0", "CCCCCCCCCCCC(=O)O"),
    Frag("Acide myristique (C14:0)", "C14:0", "CCCCCCCCCCCCCC(=O)O"),
    Frag("Acide palmitique (C16:0)", "C16:0", "CCCCCCCCCCCCCCCC(=O)O"),
    Frag("Acide stéarique (C18:0)", "C18:0", "CCCCCCCCCCCCCCCCCC(=O)O"),
    Frag("Acide arachidique (C20:0)", "C20:0", "CCCCCCCCCCCCCCCCCCCC(=O)O"),
    Frag("Acide palmitoléique (C16:1 ω-7)", "C16:1", "CCCCCC/C=C\\CCCCCCCC(=O)O"),
    Frag("Acide oléique (C18:1 ω-9)", "C18:1", "CCCCCCCC/C=C\\CCCCCCCC(=O)O"),
    Frag("Acide élaïdique (C18:1 trans)", "C18:1t", "CCCCCCCC/C=C/CCCCCCCC(=O)O", "acide gras trans"),
    Frag("Acide vaccénique (C18:1 ω-7 trans)", "C18:1v", "CCCCCC/C=C/CCCCCCCCCC(=O)O"),
    Frag("Acide linoléique (C18:2 ω-6)", "C18:2", "CCCCC/C=C\\C/C=C\\CCCCCCCC(=O)O"),
    Frag("Acide α-linolénique (C18:3 ω-3)", "C18:3", "CC/C=C\\C/C=C\\C/C=C\\CCCCCCCC(=O)O"),
    Frag("Acide γ-linolénique (C18:3 ω-6)", "C18:3n6", "CCCCC/C=C\\C/C=C\\C/C=C\\CCCCC(=O)O"),
    Frag("Acide arachidonique (C20:4 ω-6)", "C20:4", "CCCCC/C=C\\C/C=C\\C/C=C\\C/C=C\\CCCC(=O)O"),
    Frag("EPA (C20:5 ω-3)", "C20:5", "CC/C=C\\C/C=C\\C/C=C\\C/C=C\\C/C=C\\CCCC(=O)O"),
    Frag("DHA (C22:6 ω-3)", "C22:6", "CC/C=C\\C/C=C\\C/C=C\\C/C=C\\C/C=C\\C/C=C\\CCC(=O)O"),
    Frag("Acide érucique (C22:1 ω-9)", "C22:1", "CCCCCCCC/C=C\\CCCCCCCCCCCC(=O)O"),
    Frag("Acide nervonique (C24:1 ω-9)", "C24:1", "CCCCCCCC/C=C\\CCCCCCCCCCCCCC(=O)O"),
    Frag("Acide ricinoléique", "Ric", "CCCCCC[C@@H](O)C/C=C\\CCCCCCCC(=O)O", "huile de ricin"),
]

LIPIDS: List[Frag] = [
    Frag("Glycérol", "Gro", "OCC(O)CO"),
    Frag("Sphingosine", "Sph", "CCCCCCCCCCCCC/C=C/[C@@H](O)[C@@H](N)CO"),
    Frag("Sphinganine (dihydrosphingosine)", "DHSph", "CCCCCCCCCCCCCCC[C@@H](O)[C@@H](N)CO"),
    Frag("Céramide (C16)", "Cer", "CCCCCCCCCCCCCCCC(=O)N[C@@H](CO)[C@H](O)/C=C/CCCCCCCCCCCCC"),
    Frag("Phosphocholine", "PC-tête", "C[N+](C)(C)CCOP(=O)([O-])O"),
    Frag("Phosphatidylcholine (dipalmitoyle)", "DPPC",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](COP(=O)([O-])OCC[N+](C)(C)C)OC(=O)CCCCCCCCCCCCCCC"),
    Frag("Phosphatidyléthanolamine (dipalmitoyle)", "DPPE",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](COP(=O)(O)OCCN)OC(=O)CCCCCCCCCCCCCCC"),
    Frag("Phosphatidylsérine", "PS",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](COP(=O)(O)OC[C@@H](N)C(=O)O)OC(=O)CCCCCCCCCCCCCCC"),
    Frag("Acide phosphatidique", "PA",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](COP(=O)(O)O)OC(=O)CCCCCCCCCCCCCCC"),
    Frag("Sphingomyéline (C16)", "SM",
         "CCCCCCCCCCCCCCCC(=O)N[C@@H](COP(=O)([O-])OCC[N+](C)(C)C)[C@H](O)/C=C/CCCCCCCCCCCCC"),
    Frag("Lysophosphatidylcholine (16:0)", "LPC",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](O)COP(=O)([O-])OCC[N+](C)(C)C"),
    Frag("Monopalmitine", "MAG", "CCCCCCCCCCCCCCCC(=O)OC[C@@H](O)CO"),
    Frag("Tripalmitine", "TAG",
         "CCCCCCCCCCCCCCCC(=O)OC[C@@H](OC(=O)CCCCCCCCCCCCCCC)COC(=O)CCCCCCCCCCCCCCC"),
    Frag("Cholestérol", "Chol",
         "C[C@H](CCCC(C)C)[C@H]1CC[C@@]2(C)[C@@H]1CC[C@H]1[C@@H]2CC=C2C[C@@H](O)CC[C@]12C"),
    Frag("Cardiolipine (tête)", "CL-tête", "OCC(O)COP(=O)(O)OCC(O)COP(=O)(O)OCC(O)CO"),
    Frag("Acide lipoïque", "LA", "OC(=O)CCCC[C@@H]1CCSS1"),
    Frag("Plasmalogène (éther vinylique)", "Plas",
         "CCCCCCCCCCCCCCCC/C=C\\OC[C@@H](COP(=O)([O-])OCC[N+](C)(C)C)OC(=O)CCCCCCCCCCCCCCC"),
]

# --------------------------------------------------------------------------- acides nucléiques
#: bases, nucléosides et nucléotides, plus les modifications courantes
NUCLEIC: List[Frag] = [
    Frag("Adénine", "A (base)", "Nc1ncnc2[nH]cnc12"),
    Frag("Guanine", "G (base)", "Nc1nc2[nH]cnc2c(=O)[nH]1"),
    Frag("Cytosine", "C (base)", "Nc1cc[nH]c(=O)n1"),
    Frag("Thymine", "T (base)", "Cc1c[nH]c(=O)[nH]c1=O"),
    Frag("Uracile", "U (base)", "O=c1cc[nH]c(=O)[nH]1"),
    Frag("Hypoxanthine", "HX", "O=c1[nH]cnc2[nH]cnc12"),
    Frag("Xanthine", "X", "O=c1[nH]c(=O)c2[nH]cnc2[nH]1"),
    Frag("Adénosine", "A (ribo)", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](CO)[C@@H](O)[C@H]1O"),
    Frag("Guanosine", "G (ribo)", "Nc1nc2c(ncn2[C@@H]2O[C@H](CO)[C@@H](O)[C@H]2O)c(=O)[nH]1"),
    Frag("Cytidine", "C (ribo)", "Nc1ccn([C@@H]2O[C@H](CO)[C@@H](O)[C@H]2O)c(=O)n1"),
    Frag("Uridine", "U (ribo)", "O=c1ccn([C@@H]2O[C@H](CO)[C@@H](O)[C@H]2O)c(=O)[nH]1"),
    Frag("Désoxyadénosine", "dA", "Nc1ncnc2c1ncn2[C@H]1C[C@H](O)[C@@H](CO)O1"),
    Frag("Désoxyguanosine", "dG", "Nc1nc2c(ncn2[C@H]2C[C@H](O)[C@@H](CO)O2)c(=O)[nH]1"),
    Frag("Désoxycytidine", "dC", "Nc1ccn([C@H]2C[C@H](O)[C@@H](CO)O2)c(=O)n1"),
    Frag("Thymidine", "dT", "Cc1cn([C@H]2C[C@H](O)[C@@H](CO)O2)c(=O)[nH]c1=O"),
    Frag("AMP", "AMP", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]1O"),
    Frag("ADP", "ADP", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](COP(=O)(O)OP(=O)(O)O)[C@@H](O)[C@H]1O"),
    Frag("ATP", "ATP", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](COP(=O)(O)OP(=O)(O)OP(=O)(O)O)[C@@H](O)[C@H]1O"),
    Frag("GTP", "GTP",
         "Nc1nc2c(ncn2[C@@H]2O[C@H](COP(=O)(O)OP(=O)(O)OP(=O)(O)O)[C@@H](O)[C@H]2O)c(=O)[nH]1"),
    Frag("cAMP", "cAMP", "Nc1ncnc2c1ncn2[C@@H]1O[C@@H]2COP(=O)(O)O[C@H]2[C@H]1O"),
    Frag("NAD⁺ (nicotinamide riboside)", "NR", "NC(=O)c1ccc[n+](c1)[C@@H]1O[C@H](CO)[C@@H](O)[C@H]1O"),
    Frag("5-méthylcytosine", "5mC", "Cc1c(N)nc(=O)[nH]c1", "marque épigénétique"),
    Frag("Pseudouridine", "Ψ", "O=c1cc([C@@H]2O[C@H](CO)[C@@H](O)[C@H]2O)[nH]c(=O)[nH]1", "ARN modifié"),
    Frag("Inosine", "I (ribo)", "O=c1[nH]cnc2c1ncn2[C@@H]1O[C@H](CO)[C@@H](O)[C@H]1O", "édition de l'ARN"),
    Frag("Désoxyribose", "dRib", "OC[C@H]1O[C@H](O)C[C@@H]1O"),
    Frag("Ribose", "Rib", "OC[C@H]1O[C@H](O)[C@H](O)[C@@H]1O"),
]

# --------------------------------------------------------------------------- sucres
SUGARS: List[Frag] = [
    Frag("β-D-glucopyranose", "Glc", "OC[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("α-D-glucopyranose", "α-Glc", "OC[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("β-D-galactopyranose", "Gal", "OC[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@H]1O"),
    Frag("β-D-mannopyranose", "Man", "OC[C@H]1O[C@@H](O)[C@@H](O)[C@@H](O)[C@@H]1O"),
    Frag("β-D-fructopyranose", "Fru", "OC[C@]1(O)O[C@H](CO)[C@@H](O)[C@@H]1O"),
    Frag("β-D-fructofuranose", "Fruf", "OC[C@H]1O[C@](O)(CO)[C@@H]1O"),
    Frag("β-D-xylopyranose", "Xyl", "O[C@@H]1CO[C@@H](O)[C@H](O)[C@H]1O"),
    Frag("α-L-arabinopyranose", "Ara", "O[C@H]1CO[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("α-L-rhamnopyranose", "Rha", "C[C@@H]1O[C@H](O)[C@H](O)[C@H](O)[C@H]1O", "6-désoxy-L-mannose"),
    Frag("α-L-fucopyranose", "Fuc", "C[C@@H]1O[C@H](O)[C@@H](O)[C@@H](O)[C@H]1O"),
    Frag("D-ribose (furanose)", "Rib", "OC[C@H]1O[C@H](O)[C@H](O)[C@@H]1O"),
    Frag("Saccharose", "Suc",
         "OC[C@H]1O[C@@](CO)(O[C@H]2O[C@H](CO)[C@@H](O)[C@H](O)[C@H]2O)[C@@H](O)[C@@H]1O"),
    Frag("Lactose", "Lac",
         "OC[C@H]1O[C@@H](O[C@H]2[C@H](O)[C@@H](O)[C@@H](O)O[C@@H]2CO)[C@H](O)[C@@H](O)[C@H]1O"),
    Frag("Maltose", "Mal",
         "OC[C@H]1O[C@H](O[C@H]2[C@H](O)[C@@H](O)[C@@H](O)O[C@@H]2CO)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("Cellobiose", "Cel",
         "OC[C@H]1O[C@@H](O[C@H]2[C@H](O)[C@@H](O)[C@@H](O)O[C@@H]2CO)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("Tréhalose", "Tre",
         "OC[C@H]1O[C@H](O[C@H]2O[C@H](CO)[C@@H](O)[C@H](O)[C@H]2O)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("N-acétyl-D-glucosamine", "GlcNAc", "CC(=O)N[C@H]1[C@@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O"),
    Frag("N-acétyl-D-galactosamine", "GalNAc", "CC(=O)N[C@H]1[C@@H](O)O[C@H](CO)[C@H](O)[C@@H]1O"),
    Frag("N-acétylmuramique", "MurNAc",
         "C[C@@H](O[C@H]1[C@@H](NC(C)=O)[C@@H](O)O[C@H](CO)[C@@H]1O)C(=O)O", "paroi bactérienne"),
    Frag("Acide N-acétylneuraminique", "Neu5Ac",
         "CC(=O)N[C@@H]1[C@@H](O)C[C@](O)(C(=O)O)O[C@H]1[C@H](O)[C@H](O)CO", "acide sialique"),
    Frag("D-glucosamine", "GlcN", "N[C@H]1[C@@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O"),
    # Ces trois entrées, écrites à la main, avaient une stéréochimie fausse : les ramener au sucre
    # correspondant (COOH → CH₂OH) ne redonnait pas le glucose ni le galactose. Elles sont maintenant
    # dérivées du sucre vérifié par oxydation du C6, ce qui laisse les autres centres intacts.
    Frag("Acide D-glucuronique", "GlcA", "O=C(O)[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("Acide D-galacturonique", "GalA", "O=C(O)[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@H]1O"),
    Frag("Acide L-iduronique", "IdoA", "O=C(O)[C@@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@@H]1O", "héparine — épimère en C5 de l'acide glucuronique"),
    Frag("Glucose-6-phosphate", "G6P",
         "O[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H](O)[C@H]1O"),
    Frag("Glucose-1-phosphate", "G1P",
         "OC[C@H]1O[C@H](OP(=O)(O)O)[C@H](O)[C@@H](O)[C@@H]1O"),
    Frag("Fructose-1,6-bisphosphate", "FBP",
         "OP(=O)(O)OC[C@H]1O[C@](O)(COP(=O)(O)O)[C@@H](O)[C@@H]1O"),
    Frag("Glucose-6-sulfate", "Glc6S", "O[C@@H]1O[C@H](COS(=O)(=O)O)[C@@H](O)[C@H](O)[C@H]1O"),
    Frag("GlcNAc-6-sulfate", "GlcNAc6S",
         "CC(=O)N[C@H]1[C@@H](O)O[C@H](COS(=O)(=O)O)[C@@H](O)[C@@H]1O", "glycosaminoglycanes"),
    Frag("D-sorbitol", "Sor", "OC[C@H](O)[C@@H](O)[C@H](O)[C@H](O)CO", "polyol"),
    Frag("Xylitol", "Xyt", "OC[C@H](O)[C@@H](O)[C@H](O)CO"),
    Frag("Myo-inositol", "Ins", "O[C@H]1[C@H](O)[C@@H](O)[C@H](O)[C@H](O)[C@H]1O"),
    Frag("Acide muramique", "Mur", "C[C@@H](O[C@H]1[C@@H](N)[C@@H](O)O[C@H](CO)[C@@H]1O)C(=O)O"),
    Frag("2-désoxy-D-glucose", "2DG", "OC[C@H]1O[C@@H](O)C[C@@H](O)[C@@H]1O", "traceur TEP"),
    Frag("L-sorbose", "Sbo", "OC[C@@H]1O[C@](O)(CO)[C@H](O)[C@@H]1O"),
    Frag("Kdo (acide désoxyoctulosonique)", "Kdo",
         "O[C@@H]1[C@H](O)[C@@H](CO)O[C@](O)(C(=O)O)C1", "lipopolysaccharide"),
]


# --------------------------------------------------------------------------- hormones
HORMONES: List[Frag] = [
    Frag("Testostérone", "Testo", "C[C@]12CC[C@H]3[C@@H](CCC4=CC(=O)CC[C@]34C)[C@@H]1CC[C@@H]2O",
         "cétone Δ4 conjuguée — c'est ce qui la distingue de la DHT"),
    Frag("Dihydrotestostérone", "DHT", "C[C@]12CC[C@H]3[C@@H](CC[C@H]4CC(=O)CC[C@]34C)[C@@H]1CC[C@@H]2O"),
    Frag("Œstradiol", "E2", "C[C@]12CC[C@H]3c4ccc(O)cc4CC[C@H]3[C@@H]1CC[C@@H]2O"),
    Frag("Œstrone", "E1", "C[C@]12CC[C@H]3c4ccc(O)cc4CC[C@H]3[C@@H]1CCC2=O"),
    Frag("Progestérone", "P4", "CC(=O)[C@H]1CC[C@H]2[C@@H]3CCC4=CC(=O)CC[C@]4(C)[C@H]3CC[C@]12C"),
    Frag("Cortisol", "Cortisol",
         "C[C@]12C[C@H](O)[C@H]3[C@@H](CCC4=CC(=O)CC[C@]34C)[C@@H]1CC[C@]2(O)C(=O)CO"),
    Frag("Cortisone", "Cortisone",
         "C[C@]12CC(=O)[C@H]3[C@@H](CCC4=CC(=O)CC[C@]34C)[C@@H]1CC[C@]2(O)C(=O)CO"),
    Frag("Aldostérone", "Aldo",
         "O=C[C@]12CC[C@H](C(=O)CO)[C@@]1(O)CC[C@H]1[C@@H]2CCC2=CC(=O)CC[C@]12C"),
    Frag("Thyroxine (T4)", "T4", "N[C@@H](Cc1cc(I)c(Oc2cc(I)c(O)c(I)c2)c(I)c1)C(=O)O"),
    Frag("Triiodothyronine (T3)", "T3", "N[C@@H](Cc1cc(I)c(Oc2ccc(O)c(I)c2)c(I)c1)C(=O)O"),
    Frag("Adrénaline", "Adr", "CNC[C@H](O)c1ccc(O)c(O)c1"),
    Frag("Noradrénaline", "NAdr", "NC[C@H](O)c1ccc(O)c(O)c1"),
    Frag("Dopamine", "DA", "NCCc1ccc(O)c(O)c1"),
    Frag("Sérotonine", "5-HT", "NCCc1c[nH]c2ccc(O)cc12"),
    Frag("Mélatonine", "Mel", "CC(=O)NCCc1c[nH]c2ccc(OC)cc12"),
    Frag("Histamine", "His-amine", "NCCc1c[nH]cn1"),
    Frag("Cholécalciférol (vit. D₃)", "D3",
         "C[C@H](CCCC(C)C)[C@H]1CC[C@H]2C(=CC=C3C[C@@H](O)CCC3=C)CCC[C@]12C"),
    Frag("Acétylcholine", "ACh", "CC(=O)OCC[N+](C)(C)C"),
    Frag("Prostaglandine E₂", "PGE2",
         "CCCCC[C@H](O)/C=C/[C@H]1[C@H](O)CC(=O)[C@@H]1C/C=C\\CCCC(=O)O"),
    Frag("Thyréostimuline (fragment pyroGlu-His)", "TRH-frag",
         "O=C1CC[C@H](N1)C(=O)N[C@@H](Cc1c[nH]cn1)C(=O)N"),
]

# --------------------------------------------------------------------------- vitamines
VITAMINES: List[Frag] = [
    Frag("Acide ascorbique (vit. C)", "C", "OC[C@H](O)[C@H]1OC(=O)C(O)=C1O"),
    Frag("Rétinol (vit. A)", "A", "CC(=C/CO)\\C=C\\C=C(C)\\C=C\\C1=C(C)CCCC1(C)C"),
    Frag("Thiamine (vit. B₁)", "B1", "Cc1ncc(C[n+]2csc(CCO)c2C)c(N)n1"),
    Frag("Riboflavine (vit. B₂)", "B2",
         "Cc1cc2nc3c(=O)[nH]c(=O)nc-3n(C[C@H](O)[C@H](O)[C@H](O)CO)c2cc1C"),
    Frag("Niacine (vit. B₃)", "B3", "OC(=O)c1cccnc1"),
    Frag("Nicotinamide", "B3-amide", "NC(=O)c1cccnc1"),
    Frag("Acide pantothénique (vit. B₅)", "B5", "CC(C)(CO)[C@@H](O)C(=O)NCCC(=O)O"),
    Frag("Pyridoxine (vit. B₆)", "B6", "Cc1ncc(CO)c(CO)c1O"),
    Frag("Biotine (vit. B₈)", "B8", "O=C1N[C@@H]2[C@@H](CCCCC(=O)O)SC[C@@H]2N1"),
    Frag("Acide folique (vit. B₉)", "B9",
         "Nc1nc2ncc(CNc3ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc3)nc2c(=O)[nH]1"),
    Frag("Acide rétinoïque", "ATRA", "CC(=C/C(=O)O)\\C=C\\C=C(C)\\C=C\\C1=C(C)CCCC1(C)C"),
    Frag("α-tocophérol (vit. E)", "E",
         "Cc1c(C)c2c(c(C)c1O)CC[C@](C)(CCC[C@H](C)CCC[C@H](C)CCCC(C)C)O2"),
    Frag("Ménadione (vit. K₃)", "K3", "Cc1c(=O)c2ccccc2c(=O)c1"),
    Frag("Phylloquinone (vit. K₁)", "K1",
         "Cc1c(C/C=C(C)/CCC[C@H](C)CCCC(C)C)c(=O)c2ccccc2c1=O"),
    Frag("Choline", "Choline", "OCC[N+](C)(C)C"),
    Frag("Coenzyme Q (ubiquinone, n=1)", "CoQ", "COc1c(OC)c(=O)c(C/C=C(C)/C)c(C)c1=O"),
]

# --------------------------------------------------------------------------- médicaments
MEDICAMENTS: List[Frag] = [
    Frag("Aspirine", "ASA", "CC(=O)Oc1ccccc1C(=O)O"),
    Frag("Paracétamol", "APAP", "CC(=O)Nc1ccc(O)cc1"),
    Frag("Ibuprofène", "IBU", "CC(C)Cc1ccc(cc1)[C@H](C)C(=O)O"),
    Frag("Naproxène", "NPX", "C[C@H](C(=O)O)c1ccc2cc(OC)ccc2c1"),
    Frag("Diclofénac", "DCF", "OC(=O)Cc1ccccc1Nc1c(Cl)cccc1Cl"),
    Frag("Caféine", "CAF", "Cn1cnc2c1c(=O)n(C)c(=O)n2C"),
    Frag("Théophylline", "THEO", "Cn1c(=O)c2[nH]cnc2n(C)c1=O"),
    Frag("Morphine", "MOR",
         "CN1CC[C@]23c4c5ccc(O)c4O[C@H]2[C@@H](O)C=C[C@H]3[C@H]1C5"),
    Frag("Codéine", "COD",
         "CN1CC[C@]23c4c5ccc(OC)c4O[C@H]2[C@@H](O)C=C[C@H]3[C@H]1C5"),
    Frag("Amoxicilline", "AMX",
         "CC1(C)S[C@@H]2[C@H](NC(=O)[C@H](N)c3ccc(O)cc3)C(=O)N2[C@H]1C(=O)O"),
    Frag("Pénicilline G", "PenG",
         "CC1(C)S[C@@H]2[C@H](NC(=O)Cc3ccccc3)C(=O)N2[C@H]1C(=O)O"),
    Frag("Ciprofloxacine", "CIP",
         "OC(=O)c1cn(C2CC2)c2cc(N3CCNCC3)c(F)cc2c1=O"),
    Frag("Métronidazole", "MTZ", "Cc1ncc([N+](=O)[O-])n1CCO"),
    Frag("Imatinib", "IMA",
         "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1"),
    Frag("Tamoxifène", "TAM", "CC/C(=C(\\c1ccccc1)c1ccc(OCCN(C)C)cc1)c1ccccc1"),
    Frag("Métformine", "MET", "CN(C)C(=N)NC(=N)N"),
    Frag("Atorvastatine (noyau)", "ATV",
         "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O"),
    Frag("Oméprazole", "OME",
         "Cc1ncc(C)c(S(=O)Cc2nc3cc(OC)ccc3[nH]2)c1C"),
    Frag("Diazépam", "DZP", "CN1c2ccc(Cl)cc2C(=NCC1=O)c1ccccc1"),
    Frag("Salbutamol", "SAL", "CC(C)(C)NC[C@H](O)c1ccc(O)c(CO)c1"),
    Frag("Warfarine", "WAR", "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O"),
    Frag("Fluoxétine", "FLX", "CNCC[C@@H](Oc1ccc(cc1)C(F)(F)F)c1ccccc1"),
    Frag("Méthotrexate", "MTX",
         "Nc1nc(N)c2nc(CN(C)c3ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc3)cnc2n1"),
    Frag("Cisplatine", "CDDP", "N[Pt](N)(Cl)Cl"),
    Frag("Paclitaxel (noyau oxétane simplifié)", "PTX-frag",
         "CC(=O)O[C@H]1C[C@]2(O)CO[C@@H]2[C@H](O)[C@@H]1O"),
    Frag("Acide valproïque", "VPA", "CCC[C@@H](CCC)C(=O)O"),
    Frag("Lidocaïne", "LID", "CCN(CC)CC(=O)Nc1c(C)cccc1C"),
]

SIMPLE_SUGARS = {"Glc", "α-Glc", "Gal", "Man", "Fru", "Fruf", "Xyl", "Ara", "Rha", "Fuc", "Rib",
                 "Suc", "Lac", "Mal", "Cel", "Tre", "GlcN", "Sor", "Xyt", "Ins"}

#: Arbre de la bibliothèque : catégorie → sous-groupe → entrées. Les sous-groupes servent à ne pas noyer
#: les structures courantes sous les exotiques : on déplie ce dont on a besoin.
TREE: Dict[str, Dict[str, List[Frag]]] = {
    "Acides aminés": {
        "Protéinogènes (22)": AMINO[:22],
        "Non protéinogènes et bactériens": AMINO[22:],
    },
    "Acides gras et lipides": {
        "Acides gras": FATTY,
        "Glycérolipides et phospholipides": [f for f in LIPIDS if f.code not in {"Sph", "DHSph", "Cer", "SM", "Chol", "LA"}],
        "Sphingolipides et stérols": [f for f in LIPIDS if f.code in {"Sph", "DHSph", "Cer", "SM", "Chol", "LA"}],
    },
    "Acides nucléiques": {
        "Bases": [f for f in NUCLEIC if "base" in f.code or f.code in {"HX", "X"}],
        "Nucléosides": [f for f in NUCLEIC if "ribo" in f.code or f.code.startswith("d")],
        "Nucléotides et dérivés": [f for f in NUCLEIC if f.code in {"AMP", "ADP", "ATP", "GTP", "cAMP", "NR"}],
        "Modifications et sucres": [f for f in NUCLEIC if f.code in {"5mC", "Ψ", "Rib", "dRib"}],
    },
    "Sucres": {
        "Usuels": [f for f in SUGARS if f.code in SIMPLE_SUGARS],
        "Dérivés (acétylés, sulfatés, phosphorylés, uroniques)":
            [f for f in SUGARS if f.code not in SIMPLE_SUGARS],
    },
    "Hormones et neurotransmetteurs": {
        "Stéroïdes": [f for f in HORMONES if f.code in {"Testo", "DHT", "E2", "E1", "P4", "Cortisol",
                                                        "Cortisone", "Aldo", "D3"}],
        "Amines et dérivés d'acides aminés": [f for f in HORMONES if f.code in {"Adr", "NAdr", "DA", "5-HT",
                                                                                "Mel", "His-amine", "ACh",
                                                                                "T4", "T3", "TRH-frag"}],
        "Eicosanoïdes": [f for f in HORMONES if f.code in {"PGE2"}],
    },
    "Vitamines et cofacteurs": {
        "Hydrosolubles": [f for f in VITAMINES if f.code in {"C", "B1", "B2", "B3", "B3-amide", "B5",
                                                             "B6", "B8", "B9", "Choline"}],
        "Liposolubles": [f for f in VITAMINES if f.code in {"A", "ATRA", "E", "K1", "K3", "CoQ"}],
    },
    "Médicaments": {
        "Anti-inflammatoires et antalgiques": [f for f in MEDICAMENTS if f.code in
                                               {"ASA", "APAP", "IBU", "NPX", "DCF", "MOR", "COD", "LID"}],
        "Anti-infectieux": [f for f in MEDICAMENTS if f.code in {"AMX", "PenG", "CIP", "MTZ"}],
        "Anticancéreux": [f for f in MEDICAMENTS if f.code in {"IMA", "TAM", "MTX", "CDDP", "PTX-frag"}],
        "Autres": [f for f in MEDICAMENTS if f.code in {"CAF", "THEO", "MET", "ATV", "OME", "DZP",
                                                        "SAL", "WAR", "FLX", "VPA"}],
    },
}

#: configurateur disponible dans chaque catégorie (onglet « Configurer » DANS la catégorie, pas à côté)
BUILDERS = {
    "Acides aminés": "peptide",
    "Acides gras et lipides": "fatty",
    "Acides nucléiques": "nucleic",
    "Sucres": "sugar",
}

#: conservé pour compatibilité : liste plate par grande catégorie
CATEGORIES: Dict[str, List[Frag]] = {k: [f for sub in v.values() for f in sub] for k, v in TREE.items()}


# --------------------------------------------------------------------------- constructeur d'acide gras
def fatty_acid_smiles(carbons: int, double_bonds: int = 0, omega: int = 9, cis: bool = True,
                      methyl_interrupted: bool = True) -> Tuple[str, str]:
    """SMILES d'un acide gras à la demande, et son nom abrégé.

    `omega` compte depuis l'extrémité méthyle : la première double liaison est entre C(ω) et C(ω+1). Les
    suivantes sont espacées de trois carbones vers le carboxyle quand `methyl_interrupted` est vrai, ce qui
    est la règle des acides gras polyinsaturés naturels (ω-3, ω-6…). Sinon elles sont conjuguées.

    Lève ValueError si la configuration demandée ne tient pas dans la chaîne.
    """
    n = int(carbons)
    nd = max(0, int(double_bonds))
    if n < 2:
        raise ValueError("Il faut au moins 2 carbones.")
    if nd == 0:
        return "C" * (n - 1) + "C(=O)O", "C%d:0" % n
    step = 3 if methyl_interrupted else 2
    # ATTENTION À L'ORIGINE DU COMPTAGE. La chaîne est écrite ci-dessous en partant du MÉTHYLE, le
    # carboxyle venant en dernier ; les positions doivent donc être comptées depuis le méthyle, pas depuis
    # le carboxyle. « ω-k » signifie précisément : double liaison entre le k-ième et le (k+1)-ième carbone
    # à partir du méthyle. Les insaturations suivantes s'en éloignent de trois carbones vers le carboxyle.
    # Compter dans l'autre sens donne le bon résultat pour un ω-9 mono-insaturé (9 = 18−9, par chance) et
    # faux pour tous les polyinsaturés : c'était le cas ici, l'acide linoléique sortait en Δ6,Δ9.
    starts = [int(omega) + k * step for k in range(nd)]
    if min(starts) < 1 or max(starts) + 1 > n - 1:
        raise ValueError("Impossible : %d insaturation(s) ω-%d ne tiennent pas dans une chaîne de %d "
                         "carbones (il faut au moins %d)." % (nd, omega, n, max(starts) + 2))
    bonds = set(starts)
    mark = "/C=C\\" if cis else "/C=C/"
    out, i = [], 1
    while i <= n:
        if i in bonds and i + 1 <= n:
            out.append(mark if i > 1 else mark.lstrip("/"))
            i += 2
        else:
            out.append("C")
            i += 1
    smi = "".join(out)
    # le carboxyle remplace le dernier carbone écrit
    smi = smi[::-1].replace("C", "", 1)[::-1] + "C(=O)O"
    name = "C%d:%d ω-%d %s" % (n, nd, int(omega), "cis" if cis else "trans")
    return smi, name


# --------------------------------------------------------------------------- constructeur d'oligonucléotide
#: bases écrites comme substituant du carbone 1' du sucre (la liaison part de N9 pour les purines, de N1
#: pour les pyrimidines). {r1} et {r2} sont des NUMÉROS DE CYCLE à remplir : voir _ring ci-dessous.
BASES_RNA = {
    "A": "n{r1}cnc{r2}c(N)ncnc{r2}{r1}",
    "G": "n{r1}cnc{r2}c{r1}nc(N)[nH]c{r2}=O",
    "C": "n{r1}ccc(N)nc{r1}=O",
    "U": "n{r1}ccc(=O)[nH]c{r1}=O",
}
BASES_DNA = {"A": BASES_RNA["A"], "G": BASES_RNA["G"], "C": BASES_RNA["C"],
             "T": "n{r1}cc(C)c(=O)[nH]c{r1}=O"}


def _ring(n: int) -> str:
    """Numéro de fermeture de cycle en SMILES : un chiffre seul, ou %NN au-delà de 9."""
    return str(n) if n < 10 else "%%%02d" % n


def nucleic_smiles(sequence: str, dna: bool = True) -> Tuple[str, str]:
    """SMILES d'un oligonucléotide écrit 5'→3' à partir de sa séquence, et le nom à afficher.

    Le squelette est construit résidu par résidu : phosphate 5' en tête, puis pour chaque résidu le sucre
    (désoxyribose pour l'ADN, ribose pour l'ARN) portant sa base sur le carbone 1', relié au suivant par un
    phosphodiester 3'→5'. Le dernier résidu garde un 3'-OH libre.

    CHAQUE CYCLE REÇOIT UN NUMÉRO UNIQUE. C'est tout le problème de cette fonction : en SMILES, le chiffre
    qui ouvre un cycle le referme au premier chiffre identique rencontré. Écrire « 1 » pour le sucre, « 1 »
    pour la base et « 1 » pour le résidu suivant faisait se refermer les cycles entre eux, n'importe
    comment : on obtenait des cycles à 4, 8 et 9 atomes au lieu de furanoses et de bases. Trois numéros
    sont donc réservés par résidu.

    Lève ValueError sur une lettre inconnue EN LA NOMMANT : taper « AZGT » doit dire quel caractère ne va
    pas, pas renvoyer un échec muet.
    """
    seq = "".join(ch for ch in str(sequence).upper() if ch.isalpha())
    if not seq:
        raise ValueError("Séquence vide.")
    table = BASES_DNA if dna else BASES_RNA
    bad = sorted({ch for ch in seq if ch not in table})
    if bad:
        raise ValueError("Lettre(s) impossible(s) en %s : %s (attendu : %s)"
                         % (_tr("ADN" if dna else "ARN"), ", ".join(bad), ", ".join(sorted(table))))
    if len(seq) > 30:
        raise ValueError("Séquence trop longue pour rester lisible en 2D (%d bases, maximum 30). "
                         "Dessine-la en morceaux." % len(seq))

    def unit(k: int) -> str:
        # trois numéros réservés : un pour le furanose, deux pour la base (les purines en ont deux)
        s, r1, r2 = _ring(3 * k + 1), _ring(3 * k + 2), _ring(3 * k + 3)
        base = table[seq[k]].format(r1=r1, r2=r2)
        tail = "OP(=O)(O)O" + unit(k + 1) if k + 1 < len(seq) else "O"
        # Stéréochimie : β-D-ribofuranose et 2-désoxy-β-D-ribofuranose. Les descripteurs ci-dessous ont
        # été obtenus en comparant le résultat canonique à l'AMP et au dAMP de référence — écrits à la
        # main, ils donnaient un sucre de configuration fausse (deux centres inversés).
        if dna:
            return "C[C@H]%sO[C@@H](%s)C[C@@H]%s%s" % (s, base, s, tail)
        return "C[C@H]%sO[C@@H](%s)[C@H](O)[C@@H]%s%s" % (s, base, s, tail)

    smi = "OP(=O)(O)O" + unit(0)
    # L'étiquette rendue ici s'affiche telle quelle dans l'interface : elle doit donc passer par
    # la traduction, sans quoi « ADN 5'-ATGC-3' » reste français sous une interface anglaise.
    return smi, _tr("ADN" if dna else "ARN") + " 5'-" + seq + "-3'"


# --------------------------------------------------------------------------- constructeur de peptide
#: chaîne latérale de chaque résidu, et descripteur du carbone α. {r1}/{r2} = numéros de cycle à attribuer.
#: Chaque entrée a été vérifiée en construisant le résidu SEUL : le résultat doit redonner exactement
#: l'acide aminé libre du catalogue ci-dessus, stéréochimie comprise. C'est ce qui garantit à la fois la
#: chaîne latérale et la configuration L.
SIDE_CHAINS = {
    "Ala": ("C", "@"), "Arg": ("CCCNC(=N)N", "@"), "Asn": ("CC(N)=O", "@"),
    "Asp": ("CC(=O)O", "@"), "Cys": ("CS", "@"), "Gln": ("CCC(N)=O", "@"),
    "Glu": ("CCC(=O)O", "@"), "His": ("Cc{r1}c[nH]cn{r1}", "@@"), "Ile": ("[C@@H](C)CC", "@"),
    "Leu": ("CC(C)C", "@"), "Lys": ("CCCCN", "@"), "Met": ("CCSC", "@"),
    "Phe": ("Cc{r1}ccccc{r1}", "@@"), "Ser": ("CO", "@"), "Thr": ("[C@@H](C)O", "@"),
    "Trp": ("Cc{r1}c[nH]c{r2}ccccc{r2}{r1}", "@@"), "Tyr": ("Cc{r1}ccc(O)cc{r1}", "@@"),
    "Val": ("C(C)C", "@"), "Sec": ("C[SeH]", "@"),
}

#: code à une lettre → code à trois lettres
ONE_TO_THREE = {
    "A": "Ala", "R": "Arg", "N": "Asn", "D": "Asp", "C": "Cys", "Q": "Gln", "E": "Glu", "G": "Gly",
    "H": "His", "I": "Ile", "L": "Leu", "K": "Lys", "M": "Met", "F": "Phe", "P": "Pro", "S": "Ser",
    "T": "Thr", "W": "Trp", "Y": "Tyr", "V": "Val", "U": "Sec",
}
THREE_TO_ONE = {v: k for k, v in ONE_TO_THREE.items()}
PEPTIDE_RESIDUES = sorted(set(SIDE_CHAINS) | {"Gly", "Pro"})


def parse_sequence(text: str, three_letter: bool = False) -> List[str]:
    """Lit une séquence peptidique et renvoie la liste des codes à trois lettres.

    En code à une lettre, les espaces et les tirets sont ignorés. En code à trois lettres, les résidus
    peuvent être séparés par un tiret, un espace ou une virgule, et la casse n'importe pas (« ALA-gly »
    passe). Lève ValueError en NOMMANT le code fautif.
    """
    raw = str(text).strip()
    if not raw:
        raise ValueError("Séquence vide.")
    if three_letter:
        parts = [q for q in raw.replace(",", " ").replace("-", " ").split() if q]
        out, bad = [], []
        for q in parts:
            code = q.capitalize()
            if code in PEPTIDE_RESIDUES:
                out.append(code)
            else:
                bad.append(q)
        if bad:
            raise ValueError("Code(s) à trois lettres inconnu(s) : %s" % ", ".join(bad))
        return out
    letters = [ch for ch in raw.upper() if ch.isalpha()]
    bad = sorted({ch for ch in letters if ch not in ONE_TO_THREE})
    if bad:
        raise ValueError("Lettre(s) inconnue(s) : %s (attendu : %s)"
                         % (", ".join(bad), "".join(sorted(ONE_TO_THREE))))
    if not letters:
        raise ValueError("Aucun résidu reconnu.")
    return [ONE_TO_THREE[ch] for ch in letters]


def peptide_smiles(sequence: str, three_letter: bool = False, cap_n: str = "",
                   cap_c: str = "") -> Tuple[str, str]:
    """SMILES d'un peptide linéaire, écrit de l'extrémité N vers l'extrémité C, et son nom.

    `cap_n` : "" extrémité amine libre, "acetyl" pour un N-acétyle. `cap_c` : "" acide carboxylique libre,
    "amide" pour un C-amide, "methyl" pour un ester méthylique. Ce sont les trois formes qu'on rencontre
    dans un peptide de synthèse.

    La proline est traitée à part : son azote fait partie du cycle, elle ne peut donc pas s'écrire comme
    les autres. Chaque cycle reçoit un numéro unique, pour la même raison que dans `nucleic_smiles`.
    """
    codes = parse_sequence(sequence, three_letter)
    if len(codes) > 30:
        raise ValueError("Peptide trop long pour rester lisible en 2D (%d résidus, maximum 30)."
                         % len(codes))
    ring = 1
    parts = []
    for k, code in enumerate(codes):
        # CHAQUE résidu écrit son propre azote : celui du premier est l'amine libre, celui des suivants
        # est l'azote de la liaison amide avec le résidu précédent, qui vient de finir par « C(=O) ».
        # Ne l'écrire que pour le premier résidu ne créait aucune liaison peptidique : on obtenait des
        # fragments séparés, et la formule le montrait tout de suite (un seul azote pour Ala-Gly).
        head = "N"
        if code == "Pro":
            # azote dans le cycle : il porte la liaison avec le résidu précédent
            r = _ring(ring)
            ring += 1
            parts.append("N%sCCC[C@H]%sC(=O)" % (r, r))
        elif code == "Gly":
            parts.append("%sCC(=O)" % head)
        else:
            side, tag = SIDE_CHAINS[code]
            r1, r2 = _ring(ring), _ring(ring + 1)
            ring += 2 if "{r2}" in side else (1 if "{r1}" in side else 0)
            parts.append("%s[C%sH](%s)C(=O)" % (head, tag, side.format(r1=r1, r2=r2)))
    smi = "".join(parts)
    if cap_n == "acetyl":
        smi = "CC(=O)" + smi if codes[0] == "Pro" else "CC(=O)" + smi
    if cap_c == "amide":
        smi += "N"
    elif cap_c == "methyl":
        smi += "OC"
    else:
        smi += "O"
    name = "-".join(codes) if three_letter else "".join(THREE_TO_ONE.get(c, c) for c in codes)
    label = "Peptide " + name + (" (N-acétylé)" if cap_n == "acetyl" else "")
    if cap_c == "amide":
        label += " amide"
    elif cap_c == "methyl":
        label += " ester méthylique"
    return smi, label


# --------------------------------------------------------------------------- configurateur de sucre
#: squelettes de départ, tous VÉRIFIÉS dans le catalogue ci-dessus
SUGAR_BASES = {
    "β-D-glucose": "Glc", "α-D-glucose": "α-Glc", "β-D-galactose": "Gal", "β-D-mannose": "Man",
}
SUGAR_C6 = {
    "–CH₂OH (inchangé)": "oh",
    "–CH₂–O–PO₃H₂ (6-phosphate)": "phosphate",
    "–CH₂–O–SO₃H (6-sulfate)": "sulfate",
    "–COOH (acide uronique)": "carboxyl",
    "–CH₃ (6-désoxy)": "deoxy",
}
SUGAR_C2 = {
    "–OH (inchangé)": "oh",
    "–NH₂ (osamine)": "n",
    "–NH–C(=O)CH₃ (N-acétylé)": "nhac",
    "–H (2-désoxy)": "deoxy",
}


def _sugar_sites(m):
    """Repère les positions utiles sur un pyranose : carbone anomérique, C5, C6, O6, C2, O2.

    On ne compte pas les atomes à la main : on les retrouve par leur environnement, ce qui marche quel que
    soit l'ordre d'écriture du SMILES de départ.
    """
    ri = m.GetRingInfo()
    rings = [r for r in ri.AtomRings() if any(m.GetAtomWithIdx(i).GetSymbol() == "O" for i in r)]
    if not rings:
        raise ValueError("Squelette inattendu : aucun cycle contenant un oxygène.")
    ring = rings[0]
    rs = set(ring)
    ano = c5 = c6 = o6 = c2 = o2 = None
    for i in ring:
        a = m.GetAtomWithIdx(i)
        if a.GetSymbol() != "C":
            continue
        in_o = [n.GetIdx() for n in a.GetNeighbors() if n.GetSymbol() == "O" and n.GetIdx() in rs]
        out_o = [n.GetIdx() for n in a.GetNeighbors() if n.GetSymbol() == "O" and n.GetIdx() not in rs]
        out_c = [n.GetIdx() for n in a.GetNeighbors() if n.GetSymbol() == "C" and n.GetIdx() not in rs]
        if in_o and out_o:
            ano = i
        if in_o and out_c:
            c5, c6 = i, out_c[0]
    if c6 is not None:
        oo = [n.GetIdx() for n in m.GetAtomWithIdx(c6).GetNeighbors() if n.GetSymbol() == "O"]
        o6 = oo[0] if oo else None
    if ano is not None:
        for n in m.GetAtomWithIdx(ano).GetNeighbors():
            if n.GetIdx() in rs and n.GetSymbol() == "C":
                oo = [q.GetIdx() for q in n.GetNeighbors()
                      if q.GetSymbol() == "O" and q.GetIdx() not in rs]
                if oo:
                    c2, o2 = n.GetIdx(), oo[0]
    return dict(ano=ano, c5=c5, c6=c6, o6=o6, c2=c2, o2=o2)


def _drop_substituent(m, carbon: int, oxygen: int):
    """Retire un substituant oxygéné et remet le carbone d'aplomb.

    Deux détails que RDKit ne devine pas : le carbone doit retrouver l'hydrogène qui remplace le
    substituant (sans quoi on obtient un radical, repéré par la formule C6H11O5 au lieu de C6H12O5), et il
    n'est PLUS un centre stéréogène — garder son descripteur produirait une stéréochimie inventée.
    """
    from rdkit import Chem
    a = m.GetAtomWithIdx(carbon)
    a.SetNoImplicit(False)
    a.SetNumExplicitHs(0)
    a.SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED)
    m.RemoveAtom(oxygen)


def sugar_smiles(base: str = "β-D-glucose", c6: str = "oh", c2: str = "oh") -> Tuple[str, str]:
    """Construit un sucre modifié à partir d'un squelette vérifié, et renvoie (SMILES, nom).

    POURQUOI PAS UN GABARIT TEXTE. Les descripteurs de stéréochimie d'un SMILES dépendent de l'ORDRE dans
    lequel les voisins sont écrits : remplacer –CH₂OH par –COOH en C6 change les descripteurs de C5 ET de
    C4, alors que la molécule n'a pas tourné. Un gabarit écrit à la main se trompe donc dès qu'on change un
    substituant — constaté sur l'acide glucuronique. On part donc d'un sucre du catalogue, déjà vérifié, et
    on le modifie atome par atome : les centres non touchés gardent leur configuration, sans qu'on ait à y
    penser.
    """
    from rdkit import Chem
    code = SUGAR_BASES.get(base, base)
    src = {f.code: f.smiles for f in SUGARS}.get(code)
    if src is None:
        raise ValueError("Squelette inconnu : %s" % base)
    smi = src
    # une modification à la fois, en repassant par le SMILES entre les deux : retirer un atome rend les
    # indices et les informations de cycle périmés, et la deuxième recherche échouait.
    for which, mod in (("c2", c2), ("c6", c6)):
        if mod == "oh":
            continue
        m = Chem.RWMol(Chem.MolFromSmiles(smi))
        s = _sugar_sites(m)
        if which == "c2":
            if s["o2"] is None:
                raise ValueError("Ce squelette n'a pas d'hydroxyle en position 2.")
            if mod == "deoxy":
                _drop_substituent(m, s["c2"], s["o2"])
            else:
                m.GetAtomWithIdx(s["o2"]).SetAtomicNum(7)
                if mod == "nhac":
                    k = m.AddAtom(Chem.Atom(6))
                    m.AddBond(s["o2"], k, Chem.BondType.SINGLE)
                    o = m.AddAtom(Chem.Atom(8))
                    m.AddBond(k, o, Chem.BondType.DOUBLE)
                    me = m.AddAtom(Chem.Atom(6))
                    m.AddBond(k, me, Chem.BondType.SINGLE)
        else:
            if s["c6"] is None or s["o6"] is None:
                raise ValueError("Ce squelette n'a pas de carbone 6 hydroxylé.")
            c6i, o6i = s["c6"], s["o6"]
            if mod == "deoxy":
                _drop_substituent(m, c6i, o6i)
            elif mod == "carboxyl":
                m.RemoveBond(c6i, o6i)
                m.AddBond(c6i, o6i, Chem.BondType.DOUBLE)
                oh = m.AddAtom(Chem.Atom(8))
                m.AddBond(c6i, oh, Chem.BondType.SINGLE)
            elif mod == "phosphate":
                ph = m.AddAtom(Chem.Atom(15))
                m.AddBond(o6i, ph, Chem.BondType.SINGLE)
                a = m.AddAtom(Chem.Atom(8))
                m.AddBond(ph, a, Chem.BondType.DOUBLE)
                for _ in range(2):
                    b = m.AddAtom(Chem.Atom(8))
                    m.AddBond(ph, b, Chem.BondType.SINGLE)
            elif mod == "sulfate":
                su = m.AddAtom(Chem.Atom(16))
                m.AddBond(o6i, su, Chem.BondType.SINGLE)
                for _ in range(2):
                    a = m.AddAtom(Chem.Atom(8))
                    m.AddBond(su, a, Chem.BondType.DOUBLE)
                b = m.AddAtom(Chem.Atom(8))
                m.AddBond(su, b, Chem.BondType.SINGLE)
            else:
                raise ValueError("Modification en C6 inconnue : %s" % mod)
        out = m.GetMol()
        Chem.SanitizeMol(out)
        smi = Chem.MolToSmiles(out)
    bits = [base]
    inv = {v: k for k, v in SUGAR_C2.items()}
    inv6 = {v: k for k, v in SUGAR_C6.items()}
    if c2 != "oh":
        bits.append("C2 " + inv.get(c2, c2))
    if c6 != "oh":
        bits.append("C6 " + inv6.get(c6, c6))
    return smi, ", ".join(bits)
