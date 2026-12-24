"""Onglet « Détails » : documentation complète des méthodes utilisées (générée à partir des constantes du code)."""
from lilian.chem import edit
from lilian.chem import elements as E
from lilian.chem import rdkit_bridge as rb
from lilian.ui import gizmo as G
def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s



def _pka_rows():
    rows = []
    for name, sma, pos, kind, pka in rb.PKA_RULES:
        rows.append(f"<tr><td>{name}</td><td>{'acide' if kind == 'acid' else 'base'}</td><td>{pka:g}</td>"
                    f"<td><code>{sma.replace('<', '&lt;')}</code></td></tr>")
    return "".join(rows)


def _pka_tool_rows():
    from lilian.chem import pka as P
    rows = []
    for name, _s, _p, v, u, note in P.ACID_RULES:
        rows.append("<tr><td>%s</td><td>%g</td><td>%g</td><td>%s</td></tr>"
                    % (_tr("acidité : %s") % name, v, u, note))
    for name, _s, _p, v, u, note in P.BASE_RULES:
        rows.append("<tr><td>%s</td><td>%g</td><td>%g</td><td>%s</td></tr>"
                    % (_tr("pKaH : %s") % name, v, u, note))
    return "".join(rows)


def _pyscf_rows():
    from lilian.qm import pyscfrun as P
    return "".join(f"<tr><td>{n}</td><td><code>{m}</code></td><td>{b or 'incluse'}</td><td>{'★' * s}{'☆' * (5 - s)}</td>"
                   f"<td>{'oui' if d3 else 'non'}</td><td>{note}</td></tr>"
                   for (n, m, b, s, d3, note) in P.PYSCF_LEVELS)


def _solvent_rows():
    from lilian.qm import pyscfrun as P
    return "".join(f"<tr><td>{k}</td><td>{v[0]:g}</td><td>{v[1]}</td></tr>" for k, v in P.SOLVENTS.items())


def _val_rows():
    return ", ".join(f"{k} : {v}" for k, v in E.VALENCE.items())


REFS = [
    ("RDKit", "G. Landrum et al., RDKit: Open-source cheminformatics, https://www.rdkit.org."),
    ("MMFF94", "T. A. Halgren, « Merck molecular force field. I. Basis, form, scope, parameterization, and performance of MMFF94 », J. Comput. Chem. 1996, 17, 490–519."),
    ("UFF", "A. K. Rappé, C. J. Casewit, K. S. Colwell, W. A. Goddard III, W. M. Skiff, « UFF, a full periodic table force field… », J. Am. Chem. Soc. 1992, 114, 10024–10035."),
    ("ETKDG", "S. Riniker, G. A. Landrum, « Better informed distance geometry: using what we know to improve conformation generation », J. Chem. Inf. Model. 2015, 55, 2562–2574."),
    ("ETKDGv3", "S. Wang, J. Witek, G. A. Landrum, S. Riniker, « Improving conformer generation for small rings and macrocycles… », J. Chem. Inf. Model. 2020, 60, 2044–2058."),
    ("logP", "S. A. Wildman, G. M. Crippen, « Prediction of physicochemical parameters by atomic contributions », J. Chem. Inf. Comput. Sci. 1999, 39, 868–873."),
    ("TPSA", "P. Ertl, B. Rohde, P. Selzer, « Fast calculation of molecular polar surface area… », J. Med. Chem. 2000, 43, 3714–3717."),
    ("SMILES", "D. Weininger, « SMILES, a chemical language and information system. 1 », J. Chem. Inf. Comput. Sci. 1988, 28, 31–36."),
    ("Rayons covalents", "B. Cordero et al., « Covalent radii revisited », Dalton Trans. 2008, 2832–2838."),
    ("Rayons de van der Waals", "A. Bondi, « van der Waals volumes and radii », J. Phys. Chem. 1964, 68, 441–451."),
    ("xyz2mol", "Y. Kim, W. Y. Kim, « Universal structure conversion method for organic molecules: from atomic connectivity to three-dimensional geometry », Bull. Korean Chem. Soc. 2015, 36, 1769–1777."),
    ("Avogadro", "M. D. Hanwell, D. E. Curtis, D. C. Lonie, T. Vandermeersch, E. Zurek, G. R. Hutchison, « Avogadro: an advanced semantic chemical editor, visualization, and analysis platform », J. Cheminform. 2012, 4, 17."),
    ("Kabsch", "W. Kabsch, « A solution for the best rotation to relate two sets of vectors », Acta Crystallogr. A 1976, 32, 922–923."),
    ("NumPy", "C. R. Harris et al., « Array programming with NumPy », Nature 2020, 585, 357–362."),
    ("pKa", "Valeurs de pKa indicatives (arrondies) d'après les tables usuelles, p. ex. D. A. Evans / H. J. Reich, https://organicchemistrydata.org/hansreich/resources/pka/."),
    ("Henderson–Hasselbalch", "H. N. Po, N. M. Senozan, « The Henderson–Hasselbalch equation: its history and limitations », J. Chem. Educ. 2001, 78, 1499–1503."),
    ("Bordwell", "F. G. Bordwell, « Equilibrium acidities in dimethyl sulfoxide solution », Acc. Chem. Res. 1988, 21, 456–463."),
    ("GFN2-xTB", "C. Bannwarth, S. Ehlert, S. Grimme, « GFN2-xTB — an accurate and broadly parametrized self-consistent tight-binding quantum chemical method with multipole electrostatics and density-dependent dispersion contributions », J. Chem. Theory Comput. 2019, 15, 1652–1671."),
    ("GFN1-xTB", "S. Grimme, C. Bannwarth, P. Shushkov, « A robust and accurate tight-binding quantum chemical method for structures, vibrational frequencies, and noncovalent interactions of large molecular systems parametrized for all spd-block elements (Z = 1–86) », J. Chem. Theory Comput. 2017, 13, 1989–2009."),
    ("GFN-FF", "S. Spicher, S. Grimme, « Robust atomistic modeling of materials, organometallic, and biochemical systems », Angew. Chem. Int. Ed. 2020, 59, 15665–15673."),
    ("xtb (programme)", "C. Bannwarth et al., « Extended tight-binding quantum chemistry methods », WIREs Comput. Mol. Sci. 2021, 11, e1493."),
    ("ALPB", "S. Ehlert, M. Stahn, S. Spicher, S. Grimme, « Robust and efficient implicit solvation model for fast semiempirical methods », J. Chem. Theory Comput. 2021, 17, 4250–4261."),
    ("Psi4", "D. G. A. Smith et al., « PSI4 1.4: Open-source software for high-throughput quantum chemistry », J. Chem. Phys. 2020, 152, 184108."),
    ("CPCM", "V. Barone, M. Cossi, « Quantum calculation of molecular energies and energy gradients in solution by a conductor solvent model », J. Phys. Chem. A 1998, 102, 1995–2001."),
    ("IEFPCM", "E. Cancès, B. Mennucci, J. Tomasi, « A new integral equation formalism for the polarizable continuum model », J. Chem. Phys. 1997, 107, 3032–3041."),
    ("PCMSolver", "R. Di Remigio et al., « PCMSolver: an open-source library for solvation modeling », Int. J. Quantum Chem. 2019, 119, e25685."),
    ("r2SCAN-3c", "S. Grimme, A. Hansen, S. Ehlert, J.-M. Mewes, « r²SCAN-3c: a “Swiss army knife” composite electronic-structure method », J. Chem. Phys. 2021, 154, 064103."),
    ("PBEh-3c", "S. Grimme, J. G. Brandenburg, C. Bannwarth, A. Hansen, « Consistent structures and interactions by density functional theory with small atomic orbital basis sets », J. Chem. Phys. 2015, 143, 054107."),
    ("B97-3c", "J. G. Brandenburg, C. Bannwarth, A. Hansen, S. Grimme, « B97-3c: a revised low-cost variant of the B97-D density functional method », J. Chem. Phys. 2018, 148, 064104."),
    ("HF-3c", "R. Sure, S. Grimme, « Corrected small basis set Hartree–Fock method for large systems », J. Comput. Chem. 2013, 34, 1672–1685."),
    ("D3(BJ)", "S. Grimme, S. Ehrlich, L. Goerigk, « Effect of the damping function in dispersion corrected density functional theory », J. Comput. Chem. 2011, 32, 1456–1465."),
    ("def2", "F. Weigend, R. Ahlrichs, « Balanced basis sets of split valence, triple zeta valence and quadruple zeta valence quality for H to Rn », Phys. Chem. Chem. Phys. 2005, 7, 3297–3305."),
    ("ωB97X-D", "J.-D. Chai, M. Head-Gordon, « Long-range corrected hybrid density functionals with damped atom–atom dispersion corrections », Phys. Chem. Chem. Phys. 2008, 10, 6615–6620."),
    ("B3LYP", "A. D. Becke, « Density-functional thermochemistry. III. The role of exact exchange », J. Chem. Phys. 1993, 98, 5648–5652 ; C. Lee, W. Yang, R. G. Parr, Phys. Rev. B 1988, 37, 785–789."),
    ("Fukui", "R. G. Parr, W. Yang, « Density functional approach to the frontier-electron theory of chemical reactivity », J. Am. Chem. Soc. 1984, 106, 4049–4050 ; W. Yang, W. J. Mortier, J. Am. Chem. Soc. 1986, 108, 5708–5711 (fonctions de Fukui condensées)."),
    ("Mulliken", "R. S. Mulliken, « Electronic population analysis on LCAO–MO molecular wave functions. I », J. Chem. Phys. 1955, 23, 1833–1840."),
    ("CM5", "A. V. Marenich, S. V. Jerome, C. J. Cramer, D. G. Truhlar, « Charge Model 5: an extension of Hirshfeld population analysis for the accurate description of molecular interactions in gaseous and condensed phases », J. Chem. Theory Comput. 2012, 8, 527–541."),
    ("Molden", "G. Schaftenaar, J. H. Noordik, « Molden: a pre- and post-processing program for molecular and electronic structures », J. Comput.-Aided Mol. Des. 2000, 14, 123–134."),
    ("PAINS", "J. B. Baell, G. A. Holloway, « New substructure filters for removal of pan assay interference compounds (PAINS) from screening libraries and for their exclusion in bioassays », J. Med. Chem. 2010, 53, 2719–2740."),
    ("CIP", "R. S. Cahn, C. Ingold, V. Prelog, Angew. Chem. Int. Ed. 1966, 5, 385–415 ; R. M. Hanson et al., « Algorithmic analysis of Cahn–Ingold–Prelog rules of stereochemistry », J. Chem. Inf. Model. 2018, 58, 1755–1765 (algorithme utilisé par RDKit rdCIPLabeler)."),
    ("Vina", "O. Trott, A. J. Olson, « AutoDock Vina: improving the speed and accuracy of docking with a new scoring function, efficient optimization, and multithreading », J. Comput. Chem. 2010, 31, 455–461 ; J. Eberhardt, D. Santos-Martins, A. F. Tillack, S. Forli, « AutoDock Vina 1.2.0: new docking methods, expanded force field, and Python bindings », J. Chem. Inf. Model. 2021, 61, 3891–3898."),
    ("smina", "D. R. Koes, M. P. Baumgartner, C. J. Camacho, « Lessons learned in empirical scoring with smina from the CSAR 2011 benchmarking exercise », J. Chem. Inf. Model. 2013, 53, 1893–1904. Logiciel libre sous GPL-2.0 — c'est un fork d'AutoDock Vina, dont la base reste sous Apache-2.0, mais le projet smina se déclare sous GPL-2.0 et c'est cette licence qui gouverne l'ensemble une fois distribué. https://github.com/mwojcikowski/smina."),
    ("Vinardo", "R. Quiroga, M. A. Villarreal, « Vinardo: a scoring function based on AutoDock Vina improves scoring, docking, and virtual screening », PLoS ONE 2016, 11, e0155183."),
    ("Meeko", "Forli Lab, Meeko: preparation of small molecules for AutoDock (LGPL-2.1), https://github.com/forlilab/Meeko."),
    ("OpenMM / PDBFixer", "P. Eastman et al., « OpenMM 7: Rapid development of high performance algorithms for molecular dynamics », PLoS Comput. Biol. 2017, 13, e1005659 (PDBFixer fait partie du projet OpenMM)."),
    ("RCSB PDB", "H. M. Berman et al., « The Protein Data Bank », Nucleic Acids Res. 2000, 28, 235–242 ; https://www.rcsb.org."),
    ("PySCF", "Q. Sun et al., « Recent developments in the PySCF program package », J. Chem. Phys. 2020, 153, 024109."),
    ("geomeTRIC", "L.-P. Wang, C. Song, « Geometry optimization made simple with translation and rotation coordinates », J. Chem. Phys. 2016, 144, 214108."),
    ("GIAO", "R. Ditchfield, « Self-consistent perturbation theory of diamagnetism. I. A gauge-invariant LCAO method for N.M.R. chemical shifts », Mol. Phys. 1974, 27, 789–807 ; K. Wolinski, J. F. Hinton, P. Pulay, J. Am. Chem. Soc. 1990, 112, 8251–8260."),
    ("ddCOSMO", "A. Klamt, G. Schüürmann, « COSMO: a new approach to dielectric screening in solvents… », J. Chem. Soc. Perkin Trans. 2 1993, 799–805 ; E. Cancès, Y. Maday, B. Stamm, « Domain decomposition for implicit solvation models », J. Chem. Phys. 2013, 139, 054111."),
    ("s-dftd3", "S. Ehlert, simple-dftd3 : réimplémentation libre de la correction D3 (https://github.com/dftd3/simple-dftd3) ; utilisée par Lilian via le paquet « dftd3 »."),
    ("Boltzmann RMN", "S. G. Smith, J. M. Goodman, « Assigning stereochemistry to single diastereoisomers by GIAO NMR calculation: the DP4 probability », J. Am. Chem. Soc. 2010, 132, 12946–12959 (moyenne des conformères pondérée par Boltzmann)."),
    ("Référence TMS", "Les déplacements sont obtenus par δ = σ(TMS) − σ(atome), le TMS étant calculé au même niveau ; voir p. ex. M. W. Lodewyk, M. R. Siebert, D. J. Tantillo, « Computational prediction of 1H and 13C chemical shifts », Chem. Rev. 2012, 112, 1839–1862."),
    ("Umbrella sampling", "G. M. Torrie, J. P. Valleau, « Nonphysical sampling distributions in Monte Carlo free-energy estimation: umbrella sampling », J. Comput. Phys. 1977, 23, 187–199."),
    ("WHAM", "S. Kumar, J. M. Rosenberg, D. Bouzida, R. H. Swendsen, P. A. Kollman, « The weighted histogram analysis method for free-energy calculations on biomolecules. I », J. Comput. Chem. 1992, 13, 1011–1021."),
    ("SMD (tirage)", "S. Park, K. Schulten, « Calculating potentials of mean force from steered molecular dynamics simulations », J. Chem. Phys. 2004, 120, 5946–5961 (égalité de Jarzynski appliquée au tirage)."),
    ("Jarzynski", "C. Jarzynski, « Nonequilibrium equality for free energy differences », Phys. Rev. Lett. 1997, 78, 2690–2693."),
    ("Amber14SB", "J. A. Maier, C. Martinez, K. Kasavajhala, L. Wickstrom, K. E. Hauser, C. Simmerling, « ff14SB: improving the accuracy of protein side chain and backbone parameters from ff99SB », J. Chem. Theory Comput. 2015, 11, 3696–3713."),
    ("OpenFF", "S. Boothroyd et al., « Development and benchmarking of Open Force Field 2.0.0 », J. Chem. Theory Comput. 2023, 19, 3251–3275."),
    ("TIP3P", "W. L. Jorgensen, J. Chandrasekhar, J. D. Madura, R. W. Impey, M. L. Klein, « Comparison of simple potential functions for simulating liquid water », J. Chem. Phys. 1983, 79, 926–935."),
    ("Lipinski", "C. A. Lipinski, F. Lombardo, B. W. Dominy, P. J. Feeney, « Experimental and computational approaches to estimate solubility and permeability in drug discovery and development settings », Adv. Drug Delivery Rev. 1997, 23, 3–25."),
    ("Veber", "D. F. Veber, S. R. Johnson, H.-Y. Cheng, B. R. Smith, K. W. Ward, K. D. Kopple, « Molecular properties that influence the oral bioavailability of drug candidates », J. Med. Chem. 2002, 45, 2615–2623."),
    ("QED", "G. R. Bickerton, G. V. Paolini, J. Besnard, S. Muresan, A. L. Hopkins, « Quantifying the chemical beauty of drugs », Nat. Chem. 2012, 4, 90–98."),
    ("SA score", "P. Ertl, A. Schuffenhauer, « Estimation of synthetic accessibility score of drug-like molecules based on molecular complexity and fragment contributions », J. Cheminform. 2009, 1, 8."),
    ("Löwdin", "P.-O. Löwdin, « On the non-orthogonality problem connected with the use of atomic wave functions in the theory of molecules and crystals », J. Chem. Phys. 1950, 18, 365–375."),
]


def R(name: str) -> int:
    """Numéro de référence d'après son nom (évite les erreurs de numérotation)."""
    return [n for n, _ in REFS].index(name) + 1


def details_html() -> str:
    """La page des détails, dans la langue courante.

    Le corps de l'onglet Info est du HTML construit dans le code : la traduction au moment de
    l'affichage, qui marche sur les libellés, les onglets et les boutons, ne l'atteint pas. La page
    existe donc en deux versions, et c'est la langue qui décide. Les sections 12 à 15 (unités, chemin
    des données, vérification) vivent dans `details_verif.py`, et la version anglaise entière dans
    `details_en.py` : un test compare les numéros de section et les nombres des deux, parce qu'une
    version qui évolue sans l'autre est la panne qu'on ne voit jamais.
    """
    from lilian import i18n
    if i18n.lang() == "en":
        from lilian.ui.details_en import details_html_en
        return details_html_en()
    return _details_html_fr()


def _details_html_fr() -> str:
    """La version française. Les sections 12 à 15 viennent de `details_verif.py`."""
    from lilian.ui.details_verif import verification_html
    refs = "".join(f"<li><b>[{i + 1}] {n}</b> — {t}</li>" for i, (n, t) in enumerate(REFS))
    return f"""
<h2>Détails — comment Lilian fait chaque chose</h2>
<p>Cette page décrit exactement ce que le logiciel calcule et avec quelles hypothèses. Les numéros entre crochets
renvoient aux références en fin de page. Elle est complétée à chaque livraison (xtb, PySCF, RMN, docking, MD, criblage…).</p>

<h3>1. Modèle de données</h3>
<p>Une molécule est une liste d'<b>atomes</b> (élément, charge formelle, électrons célibataires, doublets affichés,
coordonnées <b>3D</b> en Å <i>et</i> coordonnées <b>2D</b>) et de <b>liaisons</b> (indices, ordre 1/2/3, stéréo :
coin plein ou hachuré, épaisseur d'affichage). Les deux jeux de coordonnées sont indépendants : modifier la 2D ne
déplace pas les atomes déjà placés en 3D, et inversement. C'est ce qui permet la synchronisation en direct.</p>
<p>Les <b>hydrogènes sont explicites</b> dans le modèle (des atomes comme les autres). Le mode « sans H » (Tool → Retirer les H)
les supprime et calcule leur nombre par la valence pour l'affichage ; en mode « sans H », les éditions n'ajoutent plus d'H.
Toutes les opérations sont annulables (historique de 200 états : atomes, liaisons, flèches, mode H). Les calculs vectoriels utilisent
NumPy [14]. La barre d'outils 3D (navigation, crayon, gomme, sélection de zone, déplacement, mesure) reprend l'esprit et les
icônes d'Avogadro 2 [12].</p>

<h3>2. Lecture des fichiers (traitement du xyz)</h3>
<p><b>.xyz</b> : première ligne = nombre d'atomes, deuxième = commentaire, puis « élément x y z » en Å ; l'élément est mis en
casse « Xx ». Les liaisons ne sont pas dans le fichier : elles sont <b>perçues par la distance</b> — deux atomes sont liés si
0,4 Å &lt; d &lt; r<sub>cov</sub>(A) + r<sub>cov</sub>(B) + 0,45 Å, avec les rayons covalents de Cordero et al. [9] ; les paires
H–H ne sont jamais liées. Les ordres de liaison sont ensuite devinés par RDKit (<code>DetermineBonds</code>, algorithme
xyz2mol [11]) en supposant une molécule <b>neutre</b> (charge totale 0) ; si cela échoue (ion, organométallique), toutes les
liaisons restent simples. Les structures aromatiques sont converties en forme de Kekulé (liaisons simples/doubles alternées).</p>
<p><b>.mol / .sdf / .pdb / .mol2</b> : lus par RDKit, H conservés ; si le fichier ne contient que des coordonnées 2D, la 3D est
générée (section 6). <b>Enregistrement</b> : .sdf (V2000, coordonnées 3D, ordres de liaison, charges) si RDKit est présent,
sinon .xyz. Les coordonnées 2D sont recalculées à l'ouverture (section 4).</p>

<h3>3. Construction d'une molécule</h3>
<p><b>Hydrogènes automatiques.</b> Après chaque édition, pour chaque atome lourd, le nombre de H visé est
valence_cible − (somme des ordres de liaison) − électrons célibataires. Valences de base : {_val_rows()}.
La valence cible est ajustée par la charge : N, P, O, S, Se : base + charge (N⁺ → 4, O⁻ → 1) ; C, Si : base − |charge| ;
B : base − charge (B⁻ → 4) ; autres : base. Un atome au-delà de sa valence (S, P hypervalents) ne reçoit aucun H. S'il y a trop de
H, on en retire ; s'il en manque, on en ajoute.</p>
<p><b>Placement des H et des substituants.</b> Les directions libres autour d'un atome dépendent de son hybridation déduite
des liaisons : triple liaison ou deux doubles → 180° ; une double → 120° ; sinon tétraédrique 109,47°. Avec 1 voisin : les
directions sont réparties à 120° d'azimut autour de la liaison ; avec 2 voisins : de part et d'autre du plan des voisins
(±54,7° autour de la bissectrice) ; avec 3 voisins : à l'opposé de la somme des vecteurs. Longueurs : C–H 1,09 Å, N–H 1,01 Å,
O–H 0,96 Å, sinon somme des rayons covalents [9]. Quand on ajoute un atome à un atome qui porte des H, le nouvel atome
<b>prend la place d'un H</b> (même direction) ; l'atome remplacé par un autre élément garde ses liaisons.</p>
<p><b>Cycles.</b> Un cycle à n atomes est un polygone régulier de côté 1,5 (unités 2D ≈ Å). Sur un atome : le cycle part dans le plus
grand vide angulaire autour de cet atome ; sur une liaison : fusion du côté opposé aux voisins existants. Le benzène reçoit
des doubles liaisons alternées. Les nouvelles coordonnées 3D sont d'abord planes puis relaxées (section 6).</p>
<p><b>Charges, radicaux, doublets.</b> Une charge change la valence cible (donc les H) ; un radical retire un H ; les doublets
non liants sont un affichage (1 à 4 traits) sans effet sur le calcul.</p>

<h3>4. Dessin 2D et synchronisation 2D ↔ 3D</h3>
<p>« Nettoyer » appelle le moteur de dessin de RDKit [1] sur les atomes lourds (<code>Compute2DCoords</code>), les atomes
déjà placés pouvant être imposés. Les H sont cachés en 2D (leur nombre est écrit : OH, NH₂…) sauf si « H explicites » est actif :
ils sont alors dessinés dans les plus grands vides angulaires. Après chaque édition, on met à jour l'autre vue <i>sans bouger
l'existant</i> : en 2D → les nouveaux atomes reçoivent une position 3D (place d'un H, ou direction libre) puis sont relaxés avec
tous les atomes déjà présents fixés ; en 3D → les nouveaux atomes lourds reçoivent leur position 2D par RDKit, atomes existants fixés.
<b>→ 3D</b> régénère toute la 3D depuis le dessin : les coins pleins/hachurés deviennent des étiquettes de chiralité
(<code>AssignChiralTypesFromBondDirs</code>), puis plongement de géométrie ETKDGv3 [5] (qui prolonge ETKDG [4]) et optimisation MMFF94 [2].</p>

<h3>5. Rendu 3D</h3>
<p>Projection orthographique ; les atomes et les demi-liaisons sont triés par profondeur (algorithme du peintre), le tout dessiné
par QPainter. Chaque demi-liaison <b>démarre à la surface de la sphère</b> de son atome (rayon boule × 0,92) pour éviter qu'elle
traverse l'atome, et est dessinée en cylindre ombré (dégradé transversal). Rayons de boule : 0,22 + 0,20·r<sub>cov</sub> (boules et
bâtons), 0,8·r<sub>vdW</sub> [10] (sphères), 0,11 Å (bâtons). Couleurs : convention CPK/Jmol.</p>
<p><b>Sphère armillaire.</b> L'orientation est décrite par trois angles d'Euler (R = R<sub>z</sub>·R<sub>y</sub>·R<sub>x</sub>), un par anneau.
Les anneaux sont tracés dans une vue oblique fixe (rotations de 24° et −32°) ; chaque perle indique l'angle de son axe et suit la
molécule quand on la tourne à la main. En mode Auto, l'écart d'angle a de la perle par rapport à son repos (haut de l'anneau)
donne une vitesse ω = signe(a)·(|a|/180)²·{G.AUTO_MAX_DEG_S:g} °/s, nulle sous {G.DEAD_ZONE_DEG:g}° ; la rotation est appliquée autour
des axes de l'écran toutes les 33 ms. Tailles de la sphère (diamètres en px) : {G.DIAMETERS}. Le focus automatique recadre la vue
(sans changer l'orientation) quand la molécule sort du cadre ou devient minuscule.</p>
<p><b>Mesures</b> (outil règle) : distance d = |a − b| ; angle = arccos(u·v/|u||v|) ; dièdre = atan2((b₁×v)·w, v·w) avec v, w les
composantes de a−b et d−c perpendiculaires à b₁ = c−b (signe IUPAC).</p>

<h3>6. Shaping et Relax</h3>
<p><b>Shaping</b> (déplacer un atome en direct) : champ de force MMFF94 [2] (sinon UFF [3] si MMFF n'a pas tous les paramètres) ;
les atomes déplacés sont des points fixes, le reste relaxe par minimisation (≤ 30 itérations par mouvement de souris). Sans RDKit :
ressorts maison.</p>
<p><b>Relax</b> (bouton) : le dessin 2D est utilisé pour la stéréochimie ; on génère jusqu'à {16} conformères ETKDGv3 [5]
(graine 7, repli sur coordonnées aléatoires), chacun est minimisé en MMFF94 (≤ 2000 itérations, à convergence), on garde le plus
bas en énergie, puis on le <b>superpose</b> sur la géométrie précédente des atomes lourds (algorithme de Kabsch [13]) pour que la
vue ne saute pas. Une molécule plane dessinée à plat (p. ex. cyclohexane) devient ainsi une vraie chaise, ce qu'une simple
minimisation locale ne ferait pas. Au-delà de 200 atomes, ou si RDKit échoue : minimisation locale seule.</p>
<p><b>Ressorts (secours sans RDKit)</b> : ressorts harmoniques sur les liaisons (longueur idéale × 1 / 0,92 / 0,86 pour ordre 1 / 2 / 3),
pseudo-ressorts 1–3 fixant l'angle (loi des cosinus avec 109,47° / 120° / 180° selon l'hybridation) et répulsion entre atomes non liés
plus proches que 0,75·(r<sub>vdW</sub> + r<sub>vdW</sub>) ; descente de gradient, pas 0,15, 80 itérations.</p>

<h3>7. Hydrogènes selon le pH</h3>
<p>« Ajouter les H selon le pH » ajoute d'abord tous les H, puis met chaque groupe ionisable dans son état majoritaire : un acide est
déprotoné (charge −1) si pH &gt; pKa, une base est protonée (charge +1) si pH &lt; pKa (seuil net, équivalent à l'équation de
Henderson–Hasselbalch [16] à 50 %). Les groupes sont repérés par motifs SMARTS ; les pKa sont des valeurs <b>indicatives</b> [15] :</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Groupe</th><th>Type</th><th>pKa</th><th>Motif SMARTS</th></tr>{_pka_rows()}</table>
<p>Limites : valeurs fixes (pas d'effet de substituants, de solvant ni d'interactions entre groupes), un atome n'est traité qu'une fois,
molécules à plusieurs groupes proches non corrigées.</p>

<h3>8. SMILES</h3>
<p>Le SMILES [8] est celui des atomes lourds avec leur nombre de H, produit par RDKit [1] en SMILES canonique isomérique. La stéréochimie
des centres vient des coins pleins/hachurés du dessin 2D ; les liaisons sans marque donnent des centres non spécifiés. Les charges et
radicaux sont ceux du modèle. Rien n'est affiché si la molécule est vide.</p>

<h3>9. logP et descripteurs</h3>
<p><b>logP</b> : méthode additive de Wildman & Crippen [6] : chaque atome reçoit un type (selon élément, hybridation, voisinage) et une
contribution tabulée ; logP = Σ contributions. <b>MR</b> (réfractivité molaire) : même schéma. <b>TPSA</b> : surface polaire par
fragments (N, O, S, P polaires et leurs H) selon Ertl et al. [7]. <b>M</b> : masse moléculaire moyenne ; HBD/HBA : nombres de donneurs /
accepteurs de liaison H (définitions de Lipinski dans RDKit) ; liaisons rotatives : liaisons simples non cycliques entre atomes lourds
non terminaux. Précision typique du logP additif : ±0,5 à 1 unité ; non fiable pour les ions et organométalliques.</p>

<h3>9.1. Estimation de pKa (outil « pKa » de l'éditeur 2D)</h3>
<p>Ce n'est <b>pas un calcul</b> : c'est une <b>recherche par groupe fonctionnel</b>. On clique sur un atome (ou sur un H quand les H
explicites sont affichés) ; la molécule des atomes lourds est analysée par motifs SMARTS (RDKit [1]) ; la <b>première règle qui
correspond</b> gagne (les règles vont de la plus spécifique à la plus générale) et on affiche sa valeur typique avec son incertitude.
Pour un atome qui porte un H on donne le pKa de ce H (acidité) ; pour un atome basique (N, O, n) on donne aussi le pKa de
l'acide conjugué (« pKaH »). Le résultat est écrit à côté de l'atome ; le menu clic droit « Effacer les annotations » le retire.</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Groupe</th><th>pKa</th><th>±</th><th>Remarque</th></tr>{_pka_tool_rows()}</table>
<p>Valeurs de référence : tables d'Evans / Reich [15] et acidités dans le DMSO de Bordwell [17] ; au-delà de pKa ≈ 15 ce sont des
valeurs sur échelle étendue, à ± 2–3 unités. Limites : pas d'effet des substituants (un nitrophénol vaut 10 ici, ≈ 7 en réalité),
pas de solvant, pas de tautomérie, pas d'interactions entre sites. Un calcul quantique (cycle thermodynamique xtb/PySCF) viendra avec
la partie QM.</p>

<h3>9.2. Dessiner depuis un SMILES</h3>
<p>Le SMILES [8] est lu par RDKit [1] (aromaticité perçue puis convertie en Kekulé), un dessin 2D est généré
(<code>Compute2DCoords</code>), les centres stéréogènes reçoivent des coins/hachures (<code>WedgeMolBonds</code>), les H sont ajoutés
par la règle des valences (section 3) et la 3D est générée par ETKDGv3 [5] + MMFF94 [2] avec la stéréochimie du dessin. Le contenu actuel
du dessin est remplacé (annulable).</p>

<h3>9.3. Outils d'édition particuliers</h3>
<p><b>Liaisons.</b> En mode dessin, un clic sur une liaison fait simple → double → triple → simple (les H sont réajustés). Avec
les outils coin plein/hachuré : 1er clic = pose la marque, 2e clic = inverse le sens (la pointe passe de l'autre côté), 3e = retire.
<b>Main</b> : fait glisser la page ou, si on part d'un atome, cet atome seul (ses H le suivent). <b>Sélection</b> : atomes, flèches
(poignées d'extrémités pour la taille et petit cercle fléché pour la rotation autour du milieu, longueur conservée), SMILES et
propriétés (déplaçables, Suppr les masque). <b>Ctrl+A</b> sélectionne tout. <b>Couleurs</b> : noir par défaut ; la couleur choisie en
bas (cadre bleu) s'applique aux atomes sélectionnés puis aux nouveaux atomes.</p>

<h3>9.4. Moteurs de calcul embarqués</h3>
<p>Tous les moteurs sont <b>inclus dans l'installeur de Lilian</b> : au moment de la compilation (GitHub Actions) on crée un environnement conda-forge
(Python 3.12, paquet <code>xtb</code>, bibliothèque OpenBLAS), on y installe par roues PyPI <code>pyscf</code>, <code>dftd3</code>, <code>geometric</code>,
<code>pyscf-properties</code>, puis les outils de docking et de dynamique (<code>vina</code>, <code>meeko</code>, <code>pdbfixer</code>, <code>openmm</code>,
<code>openff-toolkit</code>, <code>mdtraj</code>), ainsi que <b>smina</b> [{R('smina')}] et Open Babel par conda-forge et
l'exécutable officiel d'AutoDock Vina. On <b>teste l'ensemble par de vrais calculs</b> (xtb, PySCF et un écran RMN sur l'eau),
on l'allège (en-têtes, bibliothèques d'import, documentation, tests, caches ; puis nouveau test) et on le place dans le dossier <code>engines/env</code> à côté de Lilian. Rien n'est à télécharger
ni à installer ensuite : tout fonctionne hors ligne. Lilian lance ces programmes comme des processus séparés (ligne de commande pour xtb, script Python pour PySCF) : l'interface ne se fige pas
et un calcul peut être arrêté. Les DLL de l'environnement sont trouvées via le PATH (variable <code>CONDA_DLL_SEARCH_MODIFICATION_ENABLE</code> et <code>os.add_dll_directory</code>). La liste complète des
paquets inclus et de leurs licences est dans <code>engines/THIRD_PARTY_LICENSES.txt</code>. Si une version de Lilian est livrée sans moteurs (compilation légère), le menu Calcul → <i>Moteurs de calcul</i> peut les
télécharger (micromamba officiel, conda-forge). Chaque calcul est écrit dans <code>calculs/&lt;date&gt;_&lt;type&gt;/</code> du projet avec <code>params.json</code> (paramètres, versions).</p>

<h3>9.5. xtb : méthodes et commandes</h3>
<p>Niveaux : GFN-FF [{R('GFN-FF')}] (champ de force, rapide, pas d'orbitales), GFN1-xTB [{R('GFN1-xTB')}], GFN2-xTB [{R('GFN2-xTB')}] ; programme xtb [{R('xtb (programme)')}].
Options communes (comme dans l'appli mobile) : <code>--gfn 1|2</code> ou <code>--gfnff</code> ; solvant implicite <code>--alpb &lt;solvant&gt;</code> [{R('ALPB')}]
(liste : eau, méthanol, acétonitrile, DMSO, DMF, acétone, THF, CH₂Cl₂, CHCl₃, toluène, benzène, hexane, éther, acétate d'éthyle, dioxane, octanol,
aniline, phénol, nitrométhane, CS₂, furane, hexadécane, benzaldéhyde) ; <code>--chrg q</code> (somme des charges formelles ou valeur imposée dans Extras) ;
<code>--uhf 1</code> automatiquement quand le nombre d'électrons est impair (ou multiplicité − 1 si imposée).</p>
<ul>
<li><b>Optimisation</b> : <code>--opt [tight] --input opt.inp</code>, avec <code>$opt maxcycle=500</code> et, s'il y en a, <code>$constrain</code> (constante de force 1,0,
 <code>distance: i, j, d</code>). Les coordonnées finales viennent de <code>xtbopt.xyz</code>.</li>
<li><b>Fréquences / IR</b> : <code>--ohess [tight]</code> ; lecture de <code>g98.out</code> (fréquences, intensités IR, déplacements normalisés pour que
 l'atome qui bouge le plus ait un déplacement de 1) et, à défaut, de <code>vibspectrum</code> ; énergies <i>TOTAL ENERGY / ENTHALPY / FREE ENERGY</i> lues dans la sortie.
 Les fréquences imaginaires (&lt; −5 cm⁻¹) sont comptées.</li>
<li><b>Charges</b> : fichier <code>charges</code> (Mulliken [{R('Mulliken')}]) et tableau « Mulliken/CM5 charges » de la sortie (CM5 [{R('CM5')}]).</li>
<li><b>Orbitales</b> : <code>--molden</code> → <code>molden.input</code> (format Molden [{R('Molden')}]).</li>
<li><b>Calcul libre</b> : tes propres options et ton fichier d'entrée xtb (Extras).</li>
</ul>

<h3>9.6. PySCF : niveaux, mots-clés, solvatation, RMN</h3>
<p>Le moteur quantique de Lilian est <b>PySCF</b> [{R('PySCF')}] (il remplace psi4 depuis cette version : PySCF a une roue Windows officielle,
il calcule les écrans RMN et il s'installe sans compilation). Il est piloté par un script Python écrit dans le dossier du calcul
(<code>job.json</code> → <code>worker.py</code> → <code>result.json</code>), lancé comme processus séparé : l'interface ne se fige jamais et le bouton Stop
tue réellement le calcul. Niveaux proposés, du plus rapide au plus précis (les étoiles sont un <b>repère générique</b> pour des molécules
organiques, pas une garantie) :</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Niveau</th><th>Méthode</th><th>Base</th><th>Précision</th><th>D3(BJ)</th><th>Remarque</th></tr>{_pyscf_rows()}</table>
<p>Références : B3LYP [{R('B3LYP')}], ωB97X [{R('ωB97X-D')}], bases def2 [{R('def2')}], dispersion D3(BJ) [{R('D3(BJ)')}].
<b>Quelle dispersion ?</b> La colonne « D3(BJ) » du tableau le dit niveau par niveau. Deux précisions qui comptent :
le « D » de l'<b>ωB97X-D</b> d'origine (Chai et Head-Gordon, 2008) est une correction de la famille <b>D2</b>, pas D3 ni D4 ;
et PySCF <b>ne sait pas évaluer</b> cette fonctionnelle (« wb97x_d is not supported yet »). Lilian propose donc
<b>ωB97X-D3(BJ)</b> : la fonctionnelle ωB97X avec la dispersion D3(BJ) ajoutée explicitement. De même, aucune méthode
composite « 3c » n'est proposée (<b>r²SCAN-3c</b>, HF-3c, B97-3c, PBEh-3c) : un « 3c » exige sa base dédiée, la dispersion
D4 <i>et</i> la correction gCP, et gCP n'est packagée pour aucune plateforme Windows. La base def2-mTZVPP et dftd4 existent
bien, mais sans gCP ce ne serait pas r²SCAN-3c, et Lilian préfère ne pas donner ce nom à autre chose. Le plus proche
disponible est <b>r²SCAN-D3(BJ)/def2-TZVP</b>.
La dispersion n'est pas calculée par PySCF : Lilian appelle la bibliothèque libre <code>simple-dftd3</code> [{R('s-dftd3')}] et <b>ajoute son énergie et son
gradient</b> à ceux de PySCF, de sorte que l'optimisation de géométrie en tient compte. Si le paquet manque, le journal le dit et le calcul se fait
sans dispersion (il n'est jamais fait en silence).</p>
<p><b>Paramètres fixes</b> : SCF à convergence 10⁻⁹, <code>max_cycle</code> = itérations maximum (500 par défaut, réglable dans Extras),
référence UKS/UHF dès que la multiplicité dépasse 1, grille DFT de niveau 3, symétrie désactivée (C1).</p>
<p><b>Mots-clés</b> : point simple ; optimisation de géométrie (bibliothèque <b>geomeTRIC</b> [{R('geomeTRIC')}], coordonnées internes ; les distances
contraintes d'Extras sont écrites dans un fichier <code>$freeze / distance i j</code>) ; fréquences harmoniques et thermochimie
(<code>pyscf.hessian.thermo</code> : ZPE, enthalpie, énergie libre de Gibbs à la température demandée) ; optimisation + fréquences ;
propriétés (charges de Mulliken [{R('Mulliken')}] et de Löwdin [{R('Löwdin')}], moment dipolaire, orbitales exportées en Molden [{R('Molden')}]) ;
<b>RMN</b> (ci-dessous).</p>
<p><b>Intensités IR</b> : PySCF ne les fournit pas. Lilian les calcule lui-même par <b>différences finies du moment dipolaire</b> le long de chaque
mode normal (déplacement ±0,01 Å, deux points simples par mode) puis conversion en km·mol⁻¹. C'est exact au même titre que le reste du calcul
harmonique, mais cela coûte deux calculs SCF par mode : pour une grosse molécule, l'étape « fréquences » est donc nettement plus longue que
l'optimisation. Si elle échoue, le spectre est tracé en bâtons égaux et le journal l'indique.</p>
<p><b>Multiplicité</b> : la valeur par défaut est <b>1</b> (singulet), jamais « 0 ». Le bouton <i>Détecter</i> d'Extras applique, dans cet ordre :
les électrons célibataires dessinés en 2D (multiplicité = n + 1) ; les cas particuliers connus (O₂ et S₂ triplets, atomes C/O/S triplets, N quadruplet) ;
les métaux de transition, pour lesquels la configuration d de l'ion isolé donne l'état haut spin le plus courant — signalé « à vérifier », car l'état de
spin réel dépend du champ des ligands ; à défaut la parité des électrons (pair → singulet, impair → doublet). L'explication est affichée sous le champ :
Lilian ne devine jamais en silence.</p>
<p><b>Solvatation — aucun calcul dans le vide sans le dire.</b> Le milieu par défaut est l'<b>air</b> (ε = 1,00059) et non « le vide » : numériquement
c'est presque la phase gaz, mais l'état du système apparaît explicitement dans le panneau, dans le compte rendu et dans le Mat &amp; Meth. Modèles
disponibles via <code>pyscf.solvent</code> : C-PCM [{R('CPCM')}], IEF-PCM [{R('IEFPCM')}], COSMO et ddCOSMO [{R('ddCOSMO')}].
Milieux proposés (permittivité relative à 25 °C) :</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Milieu</th><th>ε</th><th>Nom anglais (Mat &amp; Meth)</th></tr>{_solvent_rows()}</table>
<p>La phase gaz reste accessible, mais le menu la présente comme un choix délibéré. xtb garde son propre modèle ALPB [{R('ALPB')}] (il n'a pas de
milieu « air » : pour xtb, « phase gaz » est affiché tel quel).</p>

<h3>9.7. RMN quantique (GIAO) : conformères, Boltzmann, TMS, H polaires</h3>
<p>Le mot-clé <i>RMN</i> d'un niveau PySCF lance un enchaînement complet, dont chaque étape est activable dans la fenêtre d'options :</p>
<ol>
<li><b>Conformères</b> — ETKDGv3 [{R('ETKDGv3')}] + MMFF94 [{R('MMFF94')}] (RDKit), élagage à 0,5 Å de RMSD, nombre maximum réglable.
 Chaque conformère est optimisé au niveau demandé (option décochable).</li>
<li><b>Poids de Boltzmann</b> — à partir des énergies des conformères, à la température choisie (298,15 K par défaut) ;
 <b>les conformères sous 1 % sont ignorés</b> (seuil réglable) et les poids restants sont renormalisés. Les écrans σ sont moyennés avec ces poids
 [{R('Boltzmann RMN')}]. Les poids retenus sont affichés dans la fenêtre de résultats.</li>
<li><b>Écrans σ</b> — déplacements GIAO [{R('GIAO')}] par <code>pyscf.prop.nmr</code>, avec la réponse couplée (CPKS) pour les fonctionnelles hybrides
 et la réponse non couplée pour les fonctionnelles pures (le couplage magnétique du terme d'échange-corrélation n'existe pas pour celles-ci).
 <b>Limite à connaître</b> : <code>pyscf.prop.nmr</code> refuse un objet habillé par un modèle de continuum, car la réponse du solvant au champ
 magnétique n'est pas implémentée. Lilian conserve donc les <b>orbitales solvatées</b> (l'effet dominant du solvant sur σ) et applique les opérateurs
 magnétiques en phase gaz ; le solvant agit sur la densité et sur la géométrie, pas sur la réponse magnétique. Cette approximation est écrite dans la
 fenêtre de résultats à chaque calcul.</li>
<li><b>Référence TMS</b> — le tétraméthylsilane est construit, optimisé et calculé <b>au même niveau et dans le même milieu</b>, puis
 δ = σ(TMS) − σ(atome) [{R('Référence TMS')}]. Le résultat est mis en cache (un fichier par couple niveau/solvant dans
 <code>%LOCALAPPDATA%/Lilian/nmr_cache</code>) : il n'est calculé qu'une seule fois. Sans cette option, le tableau affiche des écrans σ, et le dit.</li>
<li><b>Atomes équivalents</b> — moyenne sur les classes de symétrie de RDKit (les trois H d'un méthyle donnent un seul signal) ; la dispersion
 des σ dans la classe est affichée en dernière colonne.</li>
<li><b>H polaires</b> — un proton échangeable (O–H, N–H, S–H) est mal décrit en continuum, faute de liaison hydrogène explicite. Lilian ajoute donc un
 <b>décalage empirique</b> à son δ. Il faut être clair : ces valeurs (O–H +1,50 ; N–H +1,00 ; S–H +0,30 ppm) sont des <b>ordres de grandeur choisis par
 défaut dans Lilian</b>, pas des paramètres tirés d'une publication. Elles sont affichées, modifiables, désactivables, et la colonne « Correction H
 polaire » du tableau dit exactement ce qui a été ajouté à quel atome.</li>
</ol>
<p>Ce que cette méthode ne fait pas : pas de couplages scalaires J (donc pas de multiplets), pas de mise à l'échelle linéaire empirique, pas de
traitement relativiste, pas d'échange chimique ni de température variable sur les formes en équilibre. Un calcul RMN complet avec conformères coûte
cher : compte plusieurs minutes par conformère pour une base triple-zêta.</p>

<h3>9.8. Docking : sous-options, ce qu'on garde de la structure, métalloprotéines</h3>
<p>L'onglet Dock propose <b>deux moteurs</b> — AutoDock Vina et smina — et, pour chacun, <b>quatre sous-options</b> : dock simple (un PDB et le ligand
de l'éditeur, tout le reste par défaut), dock poussé (on choisit ce qu'on garde de la structure d'origine), une molécule
sur plusieurs cibles, et redocking du ligand co-cristallisé avec son RMSD.</p>
<p><b>AutoDock Vina</b> [{R('Vina')}] : récepteur et ligand convertis en PDBQT par Meeko [{R('Meeko')}], structure complétée
et protonée par PDBFixer [{R('OpenMM / PDBFixer')}], PDB récupéré sur RCSB [{R('RCSB PDB')}]. Le score est une affinité
prédite en kcal/mol.</p>
<p><b>smina</b> [{R('smina')}] est la seconde option, pour les <b>métalloprotéines</b>. C'est un fork libre d'AutoDock Vina
(Apache-2.0), packagé pour Windows, et il présente deux avantages décisifs ici : il lit <b>directement</b> un récepteur
<code>.pdb</code> et un ligand <code>.sdf</code> (donc pas de conversion PDBQT, pas de Meeko, une source d'échec en moins),
et il accepte une <b>fonction de score personnalisée</b>, terme par terme.</p>
<p>En mode métalloprotéine, Lilian : (1) centre la boîte sur le <b>métal conservé</b> plutôt que sur un ligand
co-cristallisé ; (2) part des poids exacts de Vina (ou de Vinardo [{R('Vinardo')}], au choix), tels que smina les imprime ;
(3) y ajoute un <b>terme de coordination métal–donneur</b> : une gaussienne sur la distance de surface entre chaque type
d'atome métallique de smina (Zinc, Magnesium, Manganese, Calcium, Iron, GenericMetal) et chaque accepteur N, O ou S du
ligand. Le décalage est réglé pour que le maximum tombe à la distance de coordination demandée (2,05 Å par défaut), ce qui
a été <b>vérifié en exécutant smina</b> : le terme culmine bien entre 2,0 et 2,1 Å.</p>
<p><b>Ce que vaut ce terme, dit franchement</b> : le poids (−0,5 kcal/mol par contact idéal par défaut) est un
<b>choix de Lilian</b>, pas un paramètre ajusté sur un jeu de complexes ni tiré d'une publication. Il est affiché,
réglable et désactivable. Et parce qu'un score qu'on a soi-même modifié ne se compare plus à rien, Lilian re-note
<b>chaque pose avec la fonction de base seule</b> et affiche les deux côte à côte : la colonne « Score » montre le score
augmenté, la colonne « Score base » le score Vina ou Vinardo standard. On voit donc exactement ce que le terme a changé.
Sur un site à zinc d'essai, le terme a rapproché le donneur du métal (2,44 → 2,30 Å) et rendu toutes les poses
coordonnées au lieu de sept sur neuf.</p>
<p>smina sait aussi rendre des chaînes latérales flexibles (<code>--flexres</code>) : les résidus indiqués dans « dock
poussé » lui sont passés tels quels.</p>
<p><b>Dock poussé</b> — ce qu'on garde, option par option : l'eau cristallographique ; les métaux (liste à cocher) ; les
cofacteurs (hème, NAD, FAD… c'est-à-dire tout HETATM qui n'est ni solvant ni ion) ; les hydrogènes déjà présents dans le
fichier (sinon PDBFixer les replace au pH demandé) ; la conformation alternative (altloc) choisie ; les chaînes ; et une
liste de résidus explicitement retirés, par nom (<code>NAG</code>) ou résidu précis (<code>GLU286A</code>). On peut aussi
demander la reconstruction des atomes manquants et, séparément, celle des <b>boucles</b> manquantes — cette dernière est
désactivée par défaut, car inventer une boucle change la poche. Le journal indique ensuite, en chiffres, ce qui a été
gardé et ce qui a été retiré : rien n'est jeté en silence.</p>
<p>Chaque docking produit un <b>code de calcul</b> contenant la graine, la boîte, le pH, les métaux et toutes ces options.
En mode redocking, un champ permet de coller un code et de relancer le calcul à l'identique.</p>

<h3>9.9. Interactions protéine–ligand</h3>
<p>Une fois le docking fini, la pose choisie est analysée et affichée dans l'onglet <b>Interactions</b> : un diagramme 2D
(ligand au centre, résidus en cercles autour, traits pointillés colorés) et un tableau détaillé. La présentation s'inspire
du diagramme 2D de Discovery Studio Visualizer ; <b>la détection et le dessin sont entièrement ceux de Lilian</b>, aucun
logiciel privateur n'est utilisé ni redistribué, et Lilian reste libre.</p>
<p>Critères géométriques (tous affichés sous le tableau, et réglables dans le code) :</p>
<ul>
<li><b>liaison hydrogène</b> : distance donneur–accepteur ≤ 3,5 Å <i>et</i> angle D–H···A ≥ 130°. Quand la structure n'a
 pas d'hydrogène explicite à cet endroit, l'angle ne peut pas être vérifié : l'interaction est quand même listée, mais
 marquée « angle non vérifié » — elle n'est jamais présentée comme confirmée alors qu'elle ne l'est pas ;</li>
<li><b>contact hydrophobe</b> : deux carbones apolaires à ≤ 4,0 Å ;</li>
<li><b>empilement π</b> : centres de cycles aromatiques à ≤ 5,5 Å, avec un angle entre normales &lt; 30° (parallèle) ou
 &gt; 60° (en T) ;</li>
<li><b>π–cation</b> : charge positive à ≤ 4,5 Å du centre d'un cycle ; <b>pont salin</b> : charges opposées à ≤ 4,0 Å ;</li>
<li><b>liaison halogène</b> : halogène à ≤ 3,5 Å d'un O/N/S ; <b>coordination métallique</b> : donneur à ≤ 2,8 Å du métal ;</li>
<li><b>contact défavorable</b> : recouvrement de van der Waals (distance &lt; somme des rayons [{R('Rayons de van der Waals')}]
 − 0,5 Å) ou deux charges de même signe à ≤ 4,0 Å.</li>
</ul>
<p>Limites : les charges des chaînes latérales sont celles attendues au pH physiologique (Arg, Lys, His⁺ positives ; Asp,
Glu négatives), pas le résultat d'un calcul de pKa ; les cycles aromatiques du récepteur sont reconnus par résidu
(Phe, Tyr, Trp, His) ; l'eau n'est pas traitée comme un pont. Le diagramme est une projection, pas une géométrie.</p>

<h3>9.10. Dynamique moléculaire (OpenMM) : MD, SMD, umbrella sampling, PMF</h3>
<p>Le panneau MD pilote OpenMM [{R('OpenMM / PDBFixer')}]. Le système peut être une protéine seule, un complexe
protéine + ligand, <b>n'importe quel autre fichier .pdb</b> (acides nucléiques, lipides, polysaccharides) ou le ligand seul
en solution. Préparation : PDBFixer (résidus non standard remplacés, atomes manquants complétés, hydrogènes ajoutés au pH
choisi), champ de force Amber14 [{R('Amber14SB')}] ou CHARMM36, eau TIP3P [{R('TIP3P')}] (ou TIP4P-Ew, SPC/E), ligand
paramétré par OpenFF [{R('OpenFF')}] ou GAFF, boîte avec marge réglable et NaCl à la concentration demandée. Les résidus
pour lesquels le champ de force n'a pas de modèle sont <b>nommés dans le journal</b> avant que la construction échoue.</p>
<p>Déroulé d'une MD : minimisation, chauffage, équilibrage NVT, puis NPT (barostat de Monte-Carlo), puis production.
Sorties : trajectoire DCD, énergies, température, volume, densité, et — si MDTraj est présent — RMSD, RMSF et rayon de
giration. Intégrateurs : Langevin-Middle (défaut), Langevin, Nosé–Hoover, Verlet ; contraintes X–H par défaut (pas de 2 fs) ;
répartition de la masse des hydrogènes en option pour allonger le pas.</p>
<p><b>SMD</b> : un ressort relie les centres de masse de deux groupes (le ligand et la protéine, par défaut) et sa longueur
d'équilibre est allongée à vitesse constante [{R('SMD (tirage)')}]. Lilian enregistre la force, la distance et le travail
accumulé, et trace la courbe force/distance. Avec plusieurs tirages, il donne le travail moyen et l'estimation de
Jarzynski [{R('Jarzynski')}] — en précisant que cette estimation est biaisée quand les tirages sont peu nombreux ou rapides.</p>
<p><b>Umbrella sampling</b> [{R('Umbrella sampling')}] : une fenêtre par valeur de la coordonnée, chacune avec son ressort,
équilibrage puis production. Lilian mesure le <b>recouvrement des histogrammes voisins</b> et signale les paires de fenêtres
qui ne se recouvrent pas : un PMF calculé sur des fenêtres disjointes n'a pas de sens, et c'est dit au lieu d'être caché.</p>
<p><b>PMF</b> : reconstruction par WHAM [{R('WHAM')}] (itération auto-cohérente sur les constantes de normalisation, nombre de
classes réglable). L'implémentation est vérifiée par un test automatique qui retrouve un potentiel analytique à double puits
à moins de 1 kJ/mol près.</p>

<h3>9.11. Criblage virtuel et calcul de propriétés (blocs)</h3>
<p>L'onglet Screening ouvre une fenêtre <b>par-dessus tout le reste</b> : c'est un travail à part. On y assemble une chaîne
de <b>briques emboîtées</b> dans un canevas inspiré de l'éditeur de <b>Blueprints d'Unreal Engine 5</b> : les briques ont la
forme de pièces de puzzle (encoche à gauche, tenon à droite), un fil courbe relie chaque brique à la suivante pour montrer
le sens du flux, et la <b>difficulté est écrite au-dessus de chaque pièce</b> (1/5 instantané à 5/5 très lourd) pour qu'on
ne lance pas un docking exhaustif avant un filtre de masse molaire. Si une brique lourde se trouve avant une brique rapide,
Lilian le signale avant de lancer.</p>
<p><b>Gestes du canevas</b> : la molette <b>zoome</b> en gardant fixe le point sous le curseur ; glisser le fond (ou le
bouton du milieu) <b>déplace la vue</b> ; glisser une brique la déplace <b>elle et toutes celles à sa droite</b>, sans
toucher à celles de gauche — c'est ainsi qu'on ouvre de la place dans la suite du traitement sans défaire le début ; un
clic sélectionne la brique et montre ses réglages à droite ; un double-clic (ou la touche Suppr) la retire ; la touche F
cadre toute la chaîne. Les briques se prennent dans la liste de gauche et se <b>glissent</b> à l'endroit voulu, ou
s'ajoutent au bout d'un double-clic. L'ordre de la chaîne reste celui de la liste : les boutons « ◀ Avant » et
« Après ▶ » le changent, le déplacement à la souris ne sert qu'à la mise en page.</p>
<p>Le premier bloc lit un <b>CSV</b> dont la première colonne s'appelle <code>ID</code> et la deuxième <code>SMILES</code>
(séparateur détecté automatiquement). Les SMILES illisibles et les doublons sont <b>mis de côté avec leur raison</b>, jamais
supprimés discrètement. Blocs suivants : nettoyage (dessalage, neutralisation), propriétés physico-chimiques (masse molaire,
logP [{R('logP')}], TPSA [{R('TPSA')}], donneurs, accepteurs, rotables, cycles, fraction Csp³, réfractivité, charge, centres
stéréogènes, QED [{R('QED')}]), règle de cinq [{R('Lipinski')}], règles de Veber [{R('Veber')}], accessibilité synthétique
[{R('SA score')}], retrait des PAINS [{R('PAINS')}] (ou des catalogues BRENK, NIH, ZINC), motif SMARTS obligatoire ou
interdit, conformères MMFF94, optimisation xtb, <b>optimisation + fréquences xtb avec reprise le long du mode imaginaire</b>
(jusqu'à N essais, ou jusqu'à ce qu'il n'y en ait plus, avec la possibilité d'écarter les composés qui en gardent),
optimisation + fréquences DFT, docking Vina, et un bloc « classer et garder les N meilleures » à placer juste avant un bloc
coûteux.</p>
<p>Pour chaque grandeur, une case dit si on la <b>calcule</b> et une autre si on <b>impose une restriction</b> ; dans ce cas,
les bornes minimale et maximale apparaissent à côté. Une molécule écartée garde sa ligne, ses valeurs et la <b>raison
exacte</b> de sa sortie (colonne « écartée par »). Deux fichiers sont écrits : <code>resultats.csv</code> (toutes les
molécules, avec les raisons) et <code>survivantes.csv</code>. L'état est enregistré après chaque bloc : si on arrête, ou si
la machine s'éteint, le criblage <b>reprend où il s'était arrêté</b>. Et comme pour le reste, un code d'une ligne contient la
chaîne complète — blocs, réglages, bornes et graine — de sorte que le criblage est reproductible à l'identique.</p>

<h3>9.12. Orbitales, Fukui, IR, scan relaxé</h3>
<p><b>Afficher les lobes.</b> Après n'importe quel calcul PySCF (ou un calcul xtb « Orbitales »), les orbitales
apparaissent dans l'onglet <b>Orbitales</b> du panneau de calcul : on en choisit une et les lobes se dessinent en 3D
(bleu = amplitude positive, rouge = négative ; la case « densité » affiche φ² à la place). Le bouton bleu
<i>Afficher les lobes de l'orbitale choisie</i> permet de les redemander à tout moment. PySCF écrit le fichier Molden
lui-même (<code>pyscf.tools.molden</code>), que Lilian relit avec le même lecteur que pour xtb.</p>
<p><b>Orbitales.</b> Le fichier Molden est lu (atomes, contractions gaussiennes s/p/d, coefficients des orbitales ; les coefficients sont normalisés si le fichier ne l'est pas,
test sur les couches s et p). Les AO sphériques (5D) ou cartésiennes sont évaluées sur une grille englobant la molécule + 3,5 Å, de pas h = max(0,3 Å ; (V/60000)^(1/3)) ; les
fonctions f et supérieures sont comptées mais leur contribution est ignorée (limitation). Surface : isovaleur ±min(0,03 ; 0,4·max|φ|) pour une orbitale, 0,12·max(φ²) pour une
densité ; maillage par <b>tétraèdres marcheurs</b> (chaque cube est découpé en 6 tétraèdres, interpolation linéaire des sommets) ; dessin trié par profondeur, 4 niveaux d'éclairage selon la normale,
translucide ; lobe + en bleu, − en rouge. Le maillage est recalé sur la molécule par la différence des centres des atomes.</p>
<p><b>Fukui condensées</b> (comme l'appli mobile) : trois calculs xtb à la même géométrie (neutre, cation N−1, anion N+1) et les charges q<sub>k</sub> (Mulliken ou CM5) :
f⁻<sub>k</sub> = q<sub>k</sub>(N−1) − q<sub>k</sub>(N) (attaque électrophile), f⁺<sub>k</sub> = q<sub>k</sub>(N) − q<sub>k</sub>(N+1) (attaque nucléophile), f⁰ = (f⁺ + f⁻)/2 (radicalaire),
descripteur dual = f⁺ − f⁻ [{R('Fukui')}]. Les « lobes » sont HOMO² (vert, f⁻) et LUMO² (orange, f⁺).</p>
<p><b>IR.</b> Spectre = somme de lorentziennes de demi-largeur 18 cm⁻¹ pondérées par les intensités (normalisé) ; clic sur un pic ou une ligne = animation du mode (déplacement normalisé ×0,45 Å,
24 images en boucle). Les modes imaginaires sont marqués en rouge.</p>
<p><b>Scan relaxé.</b> xtb : <code>$constrain distance: i, j, auto</code> + <code>$scan 1: d₀, d₁, N</code> (constante de force 1,0, <code>maxcycle</code> = 500, option tight) ; les images viennent de
<code>xtbscan.log</code> ; ΔE est relative au minimum (kcal/mol, 1 Eh = 627,5095) ; « barrière » = maximum. PySCF : pour chaque distance cible, on déplace l'atome j <b>avec son fragment</b> (composante
connexe après coupure de la liaison i–j ; atome seul si i et j sont dans un même cycle), puis on optimise en gelant la distance. Option fréquences : calcul à chaque image (xtb <code>--hess</code>) ; les images d'un scan sont
des géométries <i>contraintes</i> : une fréquence imaginaire le long de la coordonnée est normale et ne prouve pas un état de transition.</p>

<h3>9.13. PAINS, configuration R/S et E/Z</h3>
<p><b>PAINS</b> : menu « Analyse » de l'éditeur 2D → <i>Détecter les PAINS</i>. Les trois catalogues PAINS A, B et C de Baell & Holloway [{R('PAINS')}], fournis par RDKit
(<code>FilterCatalog</code>), sont comparés à la molécule des atomes lourds ; chaque motif trouvé est nommé et ses atomes sont sélectionnés. L'absence de PAINS ne prouve pas qu'une molécule est « propre »
(ce sont des alertes statistiques sur des essais biochimiques précis).</p>
<p><b>R/S et E/Z</b> : « Afficher la configuration R/S et E/Z » (menu Analyse en 2D, menu Tool en 3D). La configuration est <b>déduite de la géométrie 3D</b> (<code>AssignStereochemistryFrom3D</code> de RDKit), puis étiquetée par les
règles CIP [{R('CIP')}] ; quand l'algorithme CIP récent de RDKit est disponible il est utilisé. Elle est recalculée à chaque modification : dessiner un coin plein/hachuré en 2D régénère la 3D (bouton →3D), déplacer
des atomes en 3D met l'étiquette à jour en 2D. Les étiquettes sont posées près de chaque centre (R)/(S) et au milieu de chaque double liaison (E)/(Z).</p>

<h3>9.14. Codes de calcul (Reproducibility)</h3>
<p>Chaque calcul (xtb, PySCF, docking, MD, criblage) a un <b>code lisible d'une ligne</b> contenant tout ce qui influence le résultat : <code>LIL1,MOTEUR,NIVEAU,TÂCHE,clé:valeur,…</code>. Exemples :
<code>LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:3fa9c1d0</code> et
<code>LIL1,PSI4,r2scan-3c,OPTFREQ,PCM:CPCM:Water,CHG:0,MULT:auto,MAXITER:500,XYZ:3fa9c1d0</code>. Clés : <code>ALPB:solvant</code> ou <code>PCM:modèle:solvant</code> ; <code>CHG</code> charge ; <code>MULT</code> multiplicité
(auto = selon la parité des électrons) ; <code>TIGHT</code>, <code>MAXITER</code>, <code>PREOPT</code> ; <code>CONS:i-j=d;…</code> distances contraintes ; scan : <code>PAIR:i-j,D1:distance finale,N:images,FREQ:0|1</code> ;
<code>ARGS:</code> options d'un calcul xtb libre (espaces remplacés par ~). <code>XYZ:</code> est l'empreinte (SHA-1 tronqué, 8 caractères) des éléments et coordonnées arrondies à 10⁻⁴ Å : elle permet de vérifier qu'on relance sur la même
géométrie. Les cœurs de calcul n'y figurent pas (ils ne changent pas le résultat). Le code est affiché par le bouton « Code » du panneau DFT, écrit en tête du journal et dans <code>params.json</code> du calcul ;
le menu <i>Reproducibility</i> applique un code (et un xyz collé) et relance. Les codes Vina, MD et screening suivront avec leurs onglets.</p>

<h3>9.15. Projets, sessions, résultats, « Mat &amp; Meth »</h3>
<p>Un projet est <b>un seul fichier <code>.lilian</code></b> (base SQLite) : métadonnées, <b>sessions</b> (renommables, supprimables), <b>molécules</b> de chaque session (SDF 3D si RDKit est présent, sinon XYZ ; le dessin 2D est recalculé à
l'ouverture) et <b>résultats</b> (type, titre, date, paramètres, résumé, code de calcul, dossier de sortie). Les gros fichiers produits par les calculs (journaux, trajectoires, poses…) sont rangés à côté, dans
<code>&lt;projet&gt;.lilian.files/runs/</code>, le .lilian ne gardant que leur chemin relatif. Au premier lancement un projet <code>Documents/Lilian/Projet.lilian</code> est créé ; Ctrl+S enregistre la molécule dans la session courante
(un second Ctrl+S met à jour la même molécule). La moitié basse du panneau de gauche liste les <b>Results</b> de la session avec une pastille de couleur : DFT bleu, Dock vert, MD vert foncé, Screening orange ; un double-clic recharge
le code de calcul. <b>Supprimer</b> demande confirmation (« Êtes-vous sûr ? », Entrée = Oui).</p>
<p><b>Mat &amp; Meth</b> : rédige en anglais, pour les résultats cochés (ou tous ceux de la session), un texte « Materials and Methods » : traitement des structures (RDKit, ETKDGv3, MMFF94), puis pour chaque calcul le logiciel,
la méthode, le solvant, la charge, les critères d'optimisation, les fréquences, les orbitales, les Fukui, le scan, l'énergie finale et le code de calcul, avec les références numérotées dans l'ordre de citation. Texte copiable ou
enregistrable en .txt ; les paragraphes Dock, MD et Screening seront ajoutés avec ces modules.</p>
<p><b>PAINS</b> : le bouton colore en rouge les atomes et les liaisons du motif (2D et 3D).</p>

<h3>9.16. Docking : Vina, métalloprotéines, redocking</h3>
<p><b>Chaîne de travail</b> (menu Dock) — pour chaque cible :
(1) le fichier PDB est téléchargé depuis la Protein Data Bank [{R('RCSB PDB')}] (ou lu en local) ;
(2) le <b>ligand co-cristallisé</b> est détecté : le plus gros résidu HETATM d'au moins 6 atomes lourds, hors solvants, tampons et ions (SO₄, glycérol, PEG…) et métaux (ou le résidu imposé dans les options) ; la boîte de docking est centrée sur son
barycentre et mesure 20 Å par défaut ; sans ligand co-cristallisé, le docking est « aveugle » sur la boîte englobant la protéine (60 Å au plus) ;
(3) le récepteur est reconstitué : atomes de la protéine (altlocs A), chaînes demandées, eau et métaux seulement si demandés, ligand co-cristallisé retiré ; PDBFixer [{R('OpenMM / PDBFixer')}] complète les atomes manquants, remplace les résidus non
standard et ajoute les hydrogènes au pH choisi (7,4 par défaut) ; les boucles manquantes ne sont pas reconstruites ;
(4) Meeko [{R('Meeko')}] prépare le récepteur et le ligand (types d'atomes AutoDock, torsions) ; (5) AutoDock Vina [{R('Vina')}] est lancé avec l'<b>exhaustiveness</b> choisie (8 par défaut, 1 à 100), 9 poses, plage d'énergie 3 kcal/mol, la
<b>graine</b> (aléatoire si vide, puis écrite dans le code de calcul pour pouvoir refaire exactement le même docking), fonction de score vina ou vinardo ; (6) les poses sont converties en SDF par Meeko, affichées en 3D (poche en gris, pose en magenta) et listées avec leur score.</p>
<ul>
<li><b>Dock simple</b> : une cible, options par défaut. <b>Dock détaillé</b> : eau, métaux conservés, pH, chaînes, résidu du ligand, fonction de score, plage d'énergie, centre de boîte imposé, cœurs.
 <b>Plusieurs cibles</b> : le même ligand de l'éditeur est docké sur chaque cible écrite sous la forme <code>AB1C; 2FAS; E1FS</code> avec le même protocole ; un échec sur une cible n'arrête pas les autres.</li>
<li><b>Métalloprotéines</b> : dans le dock détaillé, les métaux cochés sont conservés dans le récepteur (si Meeko sait les préparer) et les contacts ligand–métal à moins de 2,8 Å sont listés, mais
 <b>Vina ne modélise pas la coordination métallique</b> : les ions sont simplement traités comme des donneurs de liaison hydrogène. Pour un vrai site métallique, emploie le mode <b>smina</b> décrit plus haut, qui centre la boîte sur le métal et ajoute un terme de coordination explicite
 dans le menu Dock tant qu'il n'est pas intégré.</li>
 <li><b>Redocking</b> : pour la cible, le ligand co-cristallisé est extrait ; ses ordres de liaison viennent du modèle idéal de la banque RCSB (<code>…_ideal.sdf</code>, <code>AssignBondOrdersFromTemplate</code>) ; ce même modèle, avec une conformation 3D
indépendante (ETKDG + MMFF94 en recommençant depuis le graphe), est docké dans la même boîte ; chaque pose est comparée au ligand cristallographique par le RMSD « sur place » (sans réalignement) qui tient compte des symétries (RDKit <code>CalcRMS</code>) :
sur les <b>atomes lourds</b> et <b>avec hydrogènes</b> (H de la pose comparés aux H du ligand de référence complétés par RDKit : valeur indicative). Un redocking est réussi quand le RMSD de la pose 1 est inférieur à 2 Å (affiché en vert, sinon rouge).
 <b>Code couleur de la superposition : bleu = ligand co-cristallisé ; magenta = ligand redocké (ou pose sélectionnée) ; gris = poche ; orange = métal.</b> Bouton PNG pour enregistrer l'image.</li>
</ul>
<p>Limites : récepteur rigide (pas de résidus flexibles), protonation des résidus par PDBFixer (pas de calcul de pKa de la protéine), cofacteurs et ligands non standards autres que ceux listés non conservés, Vina non paramétré pour tous les métaux,
Meeko peut refuser certains métaux ou résidus, et le téléchargement du PDB demande Internet (un fichier .pdb local évite cela). Les poses restent des <b>hypothèses</b> à valider.</p>

<h3>9.17. ESP et état de transition avec GFN2-xTB</h3>
<p>Les deux demandaient PySCF, et aucun des deux n'avait à le demander. Avec GFN2 ils sont rapides,
et c'est leur rapidité qui les rend utiles : on regarde une carte ou l'on sonde un col <i>en
dessinant</i>, au lieu de mettre un calcul en file et de revenir plus tard.</p>
<p><b>La carte ESP.</b> xtb écrit sa fonction d'onde au format Molden (<code>--molden</code>) ; la
densité en découle, et le potentiel vaut
V(r) = Σ<sub>A</sub> Z<sub>eff,A</sub>/|r − R<sub>A</sub>| − ∫ ρ(r′)/|r − r′| d³r′. Le terme
électronique est une convolution avec le noyau 1/r, calculée par transformée de Fourier : O(N log N)
au lieu de O(N²). Sur une grille de 64³ points, une somme directe demanderait 7·10¹⁰ opérations, la
convolution en demande 10⁷. L'implémentation est comparée à une réponse analytique — une charge
gaussienne, dont le potentiel vaut q·erf(√α r)/r — et s'en écarte de 0,1 à 0,2 %, l'écart diminuant
quand la grille s'affine, ce que doit faire une erreur de discrétisation.</p>
<p><b>Le piège, et il est sérieux.</b> La fonction d'onde de GFN2 est une fonction d'onde de
VALENCE : elle ne porte pas d'électrons de cœur. Employer le numéro atomique Z dans le terme
nucléaire donnerait une molécule massivement positive — +8 sur l'oxygène au lieu de +6. Il faut la
charge de cœur effective, c'est-à-dire le nombre d'électrons de valence que la méthode décrit,
exactement comme PySCF emploie <code>mol.atom_charges()</code> quand un pseudo-potentiel est en jeu.
Lilian ne croit pas sa table sur parole : elle compare la somme des charges de cœur au nombre
d'électrons que porte réellement le fichier Molden, et refuse la carte plutôt que d'en dessiner une
fausse.</p>
<p>Il y a une seconde conséquence, et c'est elle qui fait que cette méthode convient à xtb et non à
la DFT. Une densité tous électrons a un pic aigu sur chaque noyau, qu'une grille régulière rate :
mesuré sur l'eau, une grille de potentiel à 48 points ne capture que 9,1 des 10 électrons. Une
densité de valence est lisse — il n'y a pas de pic du tout — et la même grille en capture 7,989 sur
8,000. C'est pourquoi PySCF intègre analytiquement, et pourquoi une convolution de grille est le bon
outil ici. Lilian mesure cette intégrale sur chaque carte et l'écrit.</p>
<p><b>États de transition.</b> xtb ne sait pas chercher un point selle : il optimise vers le bas, un
point c'est tout. Mais <b>geomeTRIC</b>, embarqué depuis le début, le sait — <code>transition=True</code>
suit le vecteur propre de plus basse courbure de la hessienne, en montant dessus tout en descendant
selon les autres. Il manquait de quoi faire parler les deux : geomeTRIC a des moteurs pour Psi4,
Gaussian et QChem, et aucun pour xtb. Lilian en fournit un, qui lance xtb pour chaque énergie et
chaque gradient ; les coordonnées internes, la hessienne par différences finies, le suivi de mode et
les critères de convergence restent le travail de geomeTRIC.</p>
<p><b>Pourquoi cela vaut la peine.</b> Une recherche de point selle demande une hessienne, donc 6N
calculs de gradient rien que pour démarrer, puis un gradient par pas. En DFT c'est l'affaire
d'heures ; avec GFN2 c'est l'affaire de secondes. On peut donc chasser un col, vérifier qu'il n'a
qu'une seule fréquence imaginaire, descendre le chemin de réaction des deux côtés pour voir quels
minima il relie — et seulement ensuite, si la chose tient debout, refaire le point en DFT.</p>
<p><b>Ce qui est vérifié, et ce qui est dit.</b> Un point selle d'ordre un a exactement UNE fréquence
imaginaire. Zéro veut dire que la recherche est retombée dans un minimum ; deux ou plus, qu'on est
sur un col d'ordre supérieur, qui ne relie rien de chimiquement sensé. Lilian calcule les fréquences
après chaque recherche et énonce le verdict, au lieu de présenter un minimum comme un état de
transition. La recherche elle-même est vérifiée contre une surface analytique dont le col est connu
exactement : partie à 0,08 Å de là, elle y revient à 2·10⁻⁵ bohr près.</p>
<p><b>La limite, dite franchement.</b> Un col GFN2 n'est pas un état de transition de référence.
GFN2 est une méthode semi-empirique, ses barrières sont couramment fausses de plusieurs kcal/mol, et
la géométrie du col peut être déplacée. Ce qu'il donne de fiable, c'est la TOPOLOGIE du chemin —
quel col relie quels minima — et un point de départ pour un calcul sérieux. Lilian l'écrit dans le
compte rendu de chaque recherche.</p>

{verification_html()}

<h3>16. RMN — uniquement quantique (GIAO)</h3>
<p>La <b>prédiction empirique par table</b> (environnements « de type HOSE » sur la base NMRShiftDB2), présente
jusqu'à l'étape 15, a été <b>retirée à l'étape 16</b>, à la demande de l'utilisateur : elle imposait un
téléchargement de 150 Mo à la compilation, un bouton de plus dans l'éditeur 2D, et une échelle de confiance
inventée pour un résultat qui restait une statistique de base de données. La RMN de Lilian est donc entièrement
quantique : écrans GIAO calculés par PySCF, recherche de conformères avec moyenne de Boltzmann, solvatation
implicite obligatoire, correction empirique réglable des H polaires et référence TMS calculée au même niveau
(section « RMN quantique » ci-dessus). Les déplacements s'écrivent sur les atomes et dans une fenêtre de spectre
en bâtons, comme avant.</p>

<h3>17. Limites connues</h3>
<p>Éléments disponibles à l'édition : jusqu'au xénon (tableau périodique). Plus de 200 atomes : Relax global désactivé. Pas
d'aromaticité affichée (Kekulé). Les flèches et signes sont du dessin, sans effet chimique. Les angles d'Euler présentent un blocage
de cardan quand l'angle Y vaut ±90°.</p>

<h3>Références</h3>
<ol>{refs}</ol>
"""
