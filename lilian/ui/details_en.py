"""The Details page in English.

Why a separate module. The French page works and there is no reason to disturb it, so the English
version is written beside it rather than woven through it. `details.py` dispatches on the current
language; a test checks that both versions carry the same section numbers, which is what catches
drift when one of the two is updated and the other is not.

Which comes first. From now on new sections are written in English first and translated into French
afterwards — that was an explicit instruction. Sections 1 to 17 below were translated from the
existing French, so for those the French is the original.

What must stay identical between the two. Every number, threshold, file name, command line and
bracketed reference. Those are the content; the prose around them is what gets translated. A test
compares the numeric literals of both pages for exactly that reason.
"""
from __future__ import annotations

from lilian.ui import details as D


def _ref(name: str) -> int:
    return D.R(name)


#: Les quatre références dont l'annotation est en français. Le reste de la liste est bibliographique
#: — noms d'auteurs, titres, revues — et ne se traduit pas. Seul le commentaire ajouté par Lilian le
#: fait, et il n'y en a que quatre.
REFS_EN = {
    "pKa": "Indicative (rounded) pKa values from the usual tables, e.g. D. A. Evans / H. J. Reich, "
           "https://organicchemistrydata.org/hansreich/resources/pka/.",
    "smina": "D. R. Koes, M. P. Baumgartner, C. J. Camacho, “Lessons learned in empirical scoring "
             "with smina from the CSAR 2011 benchmarking exercise”, J. Chem. Inf. Model. 2013, 53, "
             "1893–1904. Free software under GPL-2.0 — it is a fork of AutoDock Vina, whose base "
             "remains under Apache-2.0, but the smina project declares itself GPL-2.0 and that is "
             "the licence governing the whole once distributed. "
             "https://github.com/mwojcikowski/smina.",
    "s-dftd3": "S. Ehlert, simple-dftd3: a free reimplementation of the D3 correction "
               "(https://github.com/dftd3/simple-dftd3); used by Lilian through the “dftd3” "
               "package.",
    "OpenMM / PDBFixer": "P. Eastman et al., \u201cOpenMM 7: Rapid development of high "
                         "performance algorithms for molecular dynamics\u201d, PLoS Comput. Biol. "
                         "2017, 13, e1005659 (PDBFixer is part of the OpenMM project).",
    "Référence TMS": "Shifts are obtained as δ = σ(TMS) − σ(atom), with TMS computed at the same "
                     "level; see for instance M. W. Lodewyk, M. R. Siebert, D. J. Tantillo, "
                     "“Computational prediction of 1H and 13C chemical shifts”, Chem. Rev. 2012, "
                     "112, 1839–1862.",
}


#: Les INTITULÉS de références écrits en français. Le nom sert de clé à `R()`, donc il ne change
#: pas dans le code — seule sa forme affichée est traduite ici.
NOMS_REFS_EN = {
    "Rayons covalents": "Covalent radii",
    "Rayons de van der Waals": "van der Waals radii",
    "Référence TMS": "TMS reference",
    "Boltzmann RMN": "NMR Boltzmann averaging",
    "SMD (tirage)": "SMD (pulling)",
}


def _typo_en(s: str) -> str:
    """Les guillemets français d'une citation deviennent anglais.

    Le titre d'un article ne se traduit pas — le recopier autrement rendrait la référence fausse —
    mais les chevrons qui l'entourent sont une convention typographique française, déplacée dans
    une page anglaise. Seule la ponctuation change ; pas un mot de la citation.
    """
    return (s.replace("« ", "\u201c").replace(" »", "\u201d")
             .replace("«", "\u201c").replace("»", "\u201d"))


def _refs_en() -> str:
    """La liste des références : intitulés traduits, citations à l'identique."""
    return "".join(
        "<li><b>[%d] %s</b> — %s</li>"
        % (i + 1, NOMS_REFS_EN.get(n, n), REFS_EN.get(n) or _typo_en(texte))
        for i, (n, texte) in enumerate(D.REFS))


def details_html_en() -> str:
    """The whole page, in English. Same section numbers as the French one."""
    from lilian.ui.details_verif import verification_html_en
    R = _ref
    G = D.G
    refs = _refs_en()
    return f"""
<h2>Details — how Lilian does each thing</h2>
<p>This page states exactly what the software computes and under which assumptions. Numbers in
brackets point to the references at the end of the page. It grows with every release (xtb, PySCF,
NMR, docking, MD, screening…).</p>

<h3>1. Data model</h3>
<p>A molecule is a list of <b>atoms</b> (element, formal charge, unpaired electrons, displayed lone
pairs, <b>3D</b> coordinates in Å <i>and</i> <b>2D</b> coordinates) and of <b>bonds</b> (indices,
order 1/2/3, stereochemistry: solid or hashed wedge, drawing width). The two sets of coordinates are
independent: editing the 2D drawing does not move atoms already placed in 3D, and the reverse holds
too. That independence is what makes live synchronisation possible.</p>
<p><b>Hydrogens are explicit</b> in the model — atoms like any other. The “no H” mode
(Tool → Remove H) deletes them and derives their count from valence for display only; while it is
on, editing no longer adds hydrogens. Every operation can be undone (a 200-state history: atoms,
bonds, arrows, H mode). Vector arithmetic goes through NumPy [14]. The 3D toolbar (navigate, pencil,
eraser, region select, move, measure) follows the spirit and the icons of Avogadro 2 [12].</p>

<h3>2. Reading files (how xyz is handled)</h3>
<p><b>.xyz</b>: first line the atom count, second a comment, then “element x y z” in ångströms; the
element is normalised to “Xx” case. Bonds are not in the file — they are <b>perceived from
distance</b>: two atoms are bonded when 0.4 Å &lt; d &lt; r<sub>cov</sub>(A) + r<sub>cov</sub>(B) +
0.45 Å, using the covalent radii of Cordero et al. [9]; H–H pairs are never bonded. Bond orders are
then guessed by RDKit (<code>DetermineBonds</code>, the xyz2mol algorithm [11]) assuming a
<b>neutral</b> molecule (total charge 0); when that fails — an ion, an organometallic — every bond
stays single. Aromatic structures are converted to a Kekulé form (alternating single and double
bonds).</p>
<p><b>.mol / .sdf / .pdb / .mol2</b>: read by RDKit, hydrogens kept; if the file holds only 2D
coordinates, the 3D is generated (section 6). <b>Saving</b>: .sdf (V2000, 3D coordinates, bond
orders, charges) when RDKit is present, .xyz otherwise. The 2D coordinates are recomputed on opening
(section 4).</p>

<h3>3. Building a molecule</h3>
<p><b>Automatic hydrogens.</b> After each edit, for every heavy atom, the target number of hydrogens
is target_valence − (sum of bond orders) − unpaired electrons. Base valences: {D._val_rows()}.
The target valence is adjusted by charge: N, P, O, S, Se: base + charge (N⁺ → 4, O⁻ → 1); C, Si:
base − |charge|; B: base − charge (B⁻ → 4); anything else: base. An atom beyond its valence
(hypervalent S, P) receives no hydrogen at all. Excess hydrogens are removed, missing ones added.</p>
<p><b>Placing hydrogens and substituents.</b> The free directions around an atom follow the
hybridisation inferred from its bonds: a triple bond or two double bonds → 180°; one double bond →
120°; otherwise tetrahedral, 109.47°. With one neighbour the directions are spread at 120° of
azimuth around the bond; with two, on either side of the plane of the neighbours (±54.7° about the
bisector); with three, opposite the sum of the vectors. Lengths: C–H 1.09 Å, N–H 1.01 Å, O–H 0.96 Å,
otherwise the sum of the covalent radii [9]. Adding an atom to an atom that carries hydrogens makes
the new atom <b>take the place of one hydrogen</b>, in the same direction; an atom replaced by
another element keeps its bonds.</p>
<p><b>Rings.</b> An n-membered ring is a regular polygon of side 1.5 (2D units ≈ Å). Placed on an
atom, the ring grows into the widest angular gap around it; placed on a bond, it is fused on the
side away from the existing neighbours. Benzene receives alternating double bonds. New 3D
coordinates start flat and are then relaxed (section 6).</p>
<p><b>Charges, radicals, lone pairs.</b> A charge changes the target valence, hence the hydrogens; a
radical removes one hydrogen; lone pairs are display only (1 to 4 dashes) and affect no
calculation.</p>

<h3>4. 2D drawing and 2D ↔ 3D synchronisation</h3>
<p>“Clean up” calls RDKit's drawing engine [1] on the heavy atoms
(<code>Compute2DCoords</code>), optionally holding already-placed atoms fixed. Hydrogens are hidden
in 2D — their count is written instead: OH, NH₂… — unless “explicit H” is on, in which case they are
drawn into the widest angular gaps. After each edit the other view is updated <i>without moving what
is already there</i>: from 2D, new atoms receive a 3D position (the place of a hydrogen, or a free
direction) and are then relaxed with every pre-existing atom frozen; from 3D, new heavy atoms
receive their 2D position from RDKit, again with the existing atoms frozen. <b>→ 3D</b> regenerates
the whole 3D structure from the drawing: solid and hashed wedges become chirality tags
(<code>AssignChiralTypesFromBondDirs</code>), then ETKDGv3 geometry embedding [5] (which extends
ETKDG [4]) followed by MMFF94 optimisation [2].</p>

<h3>5. 3D rendering</h3>
<p>Orthographic projection; atoms and half-bonds are depth-sorted (the painter's algorithm) and
drawn with QPainter. Each half-bond <b>starts at the surface of its atom's sphere</b> (ball radius ×
0.92) so that it does not cut through the atom, and is drawn as a shaded cylinder (a transverse
gradient). Ball radii: 0.22 + 0.20·r<sub>cov</sub> (ball-and-stick), 0.8·r<sub>vdW</sub> [10]
(spheres), 0.11 Å (sticks). Colours follow the CPK/Jmol convention.</p>
<p><b>Armillary sphere.</b> Orientation is described by three Euler angles
(R = R<sub>z</sub>·R<sub>y</sub>·R<sub>x</sub>), one per ring. The rings are drawn in a fixed oblique
view (rotations of 24° and −32°); each bead shows the angle of its axis and follows the molecule when
it is turned by hand. In Auto mode the angular offset a of a bead from its rest position (top of the
ring) sets a rate ω = sign(a)·(|a|/180)²·{G.AUTO_MAX_DEG_S:g} °/s, zero below
{G.DEAD_ZONE_DEG:g}°; the rotation is applied about the screen axes every 33 ms. Sphere sizes
(diameters in px): {G.DIAMETERS}. Automatic focus re-frames the view — without changing the
orientation — when the molecule leaves the frame or becomes tiny.</p>
<p><b>Measurements</b> (ruler tool): distance d = |a − b|; angle = arccos(u·v/|u||v|); dihedral =
atan2((b₁×v)·w, v·w) where v and w are the components of a−b and d−c perpendicular to b₁ = c−b
(IUPAC sign convention).</p>

<h3>6. Shaping and Relax</h3>
<p><b>Shaping</b> (dragging an atom live): the MMFF94 force field [2], falling back to UFF [3] when
MMFF lacks parameters; the dragged atoms are fixed points and the rest relaxes by minimisation
(≤ 30 iterations per mouse move). Without RDKit, home-made springs.</p>
<p><b>Relax</b> (the button): the 2D drawing supplies the stereochemistry; up to {16} ETKDGv3
conformers [5] are generated (seed 7, falling back to random coordinates), each is minimised with
MMFF94 (≤ 2000 iterations, to convergence), the lowest in energy is kept, and it is finally
<b>superimposed</b> on the previous heavy-atom geometry (Kabsch's algorithm [13]) so that the view
does not jump. A flat molecule drawn flat — cyclohexane, say — becomes a genuine chair this way,
which a plain local minimisation would never produce. Beyond 200 atoms, or when RDKit fails, only a
local minimisation is run.</p>
<p><b>Springs (the fallback without RDKit)</b>: harmonic springs on bonds (ideal length × 1 / 0.92 /
0.86 for order 1 / 2 / 3), 1–3 pseudo-springs fixing the angle (law of cosines with 109.47° / 120° /
180° depending on hybridisation) and repulsion between non-bonded atoms closer than
0.75·(r<sub>vdW</sub> + r<sub>vdW</sub>); gradient descent, step 0.15, 80 iterations.</p>

<h3>7. Hydrogens according to pH</h3>
<p>“Add hydrogens according to pH” first adds every hydrogen, then puts each ionisable group into
its majority state: an acid is deprotonated (charge −1) when pH &gt; pKa, a base is protonated
(charge +1) when pH &lt; pKa — a sharp threshold, equivalent to the Henderson–Hasselbalch equation
[16] at 50 %. Groups are found by SMARTS patterns; the pKa values are <b>indicative</b> [15]:</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Group</th><th>Type</th><th>pKa</th>
<th>SMARTS pattern</th></tr>{D._pka_rows()}</table>
<p>Limits: the values are fixed — no substituent effect, no solvent, no interaction between groups —
an atom is treated only once, and molecules carrying several nearby groups are not corrected.</p>

<h3>8. SMILES</h3>
<p>The SMILES [8] is that of the heavy atoms with their hydrogen counts, produced by RDKit [1] as a
canonical isomeric SMILES. Centre stereochemistry comes from the solid and hashed wedges of the 2D
drawing; unmarked bonds give unspecified centres. Charges and radicals are those of the model.
Nothing is shown for an empty molecule.</p>

<h3>9. logP and descriptors</h3>
<p><b>logP</b>: the additive method of Wildman &amp; Crippen [6] — each atom receives a type (from
element, hybridisation and neighbourhood) and a tabulated contribution; logP = Σ contributions.
<b>MR</b> (molar refractivity): the same scheme. <b>TPSA</b>: fragment-based polar surface area
(polar N, O, S, P and their hydrogens) after Ertl et al. [7]. <b>M</b>: average molecular mass;
HBD/HBA: numbers of hydrogen-bond donors and acceptors (Lipinski's definitions as implemented in
RDKit); rotatable bonds: acyclic single bonds between non-terminal heavy atoms. Typical accuracy of
an additive logP: ±0.5 to 1 unit; unreliable for ions and organometallics.</p>

<h3>9.1. pKa estimate (the “pKa” tool of the 2D editor)</h3>
<p>This is <b>not a calculation</b>: it is a <b>lookup by functional group</b>. You click an atom —
or a hydrogen, when explicit hydrogens are shown; the heavy-atom molecule is matched against SMARTS
patterns (RDKit [1]); the <b>first rule that matches</b> wins, the rules running from the most
specific to the most general, and its typical value is displayed with its uncertainty. For an atom
carrying a hydrogen the pKa of that hydrogen is given (acidity); for a basic atom (N, O, n) the pKa
of the conjugate acid is also given (“pKaH”). The result is written beside the atom; the right-click
menu “Clear annotations” removes it.</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Group</th><th>pKa</th><th>±</th>
<th>Note</th></tr>{D._pka_tool_rows()}</table>
<p>Reference values: the Evans / Reich tables [15] and Bordwell's DMSO acidities [17]; beyond
pKa ≈ 15 these are extended-scale values, good to ± 2–3 units. Limits: no substituent effect (a
nitrophenol reads 10 here, ≈ 7 in reality), no solvent, no tautomerism, no interaction between
sites. A quantum estimate (an xtb/PySCF thermodynamic cycle) will come with the QM side.</p>

<h3>9.2. Drawing from a SMILES</h3>
<p>The SMILES [8] is read by RDKit [1] (aromaticity perceived, then converted to Kekulé), a 2D
drawing is generated (<code>Compute2DCoords</code>), stereogenic centres receive wedges and hashes
(<code>WedgeMolBonds</code>), hydrogens are added by the valence rule (section 3) and the 3D is
generated by ETKDGv3 [5] + MMFF94 [2] with the stereochemistry of the drawing. The current drawing is
replaced, and the replacement can be undone.</p>

<h3>9.3. Particular editing tools</h3>
<p><b>Bonds.</b> In drawing mode, clicking a bond cycles single → double → triple → single, with the
hydrogens readjusted. With the solid-wedge and hashed-wedge tools: the first click sets the mark, the
second reverses its direction (the point moves to the other end), the third removes it.
<b>Hand</b>: drags the page, or — when the drag starts on an atom — that atom alone, its hydrogens
following. <b>Selection</b>: atoms, arrows (end handles for size and a small circular arrow to rotate
about the midpoint, length preserved), SMILES and properties (movable; Delete hides them).
<b>Ctrl+A</b> selects everything. <b>Colours</b>: black by default; the colour picked at the bottom
(blue frame) applies to the selected atoms and then to new ones.</p>

<h3>9.4. Bundled calculation engines</h3>
<p>Every engine is <b>included in Lilian's installer</b>. At build time (GitHub Actions) a
conda-forge environment is created (Python 3.12, the <code>xtb</code> package, the OpenBLAS library);
PyPI wheels then add <code>pyscf</code>, <code>dftd3</code>, <code>geometric</code> and
<code>pyscf-properties</code>, followed by the docking and dynamics tools (<code>vina</code>,
<code>meeko</code>, <code>pdbfixer</code>, <code>openmm</code>, <code>openff-toolkit</code>,
<code>mdtraj</code>), plus <b>smina</b> [{R('smina')}] and Open Babel from conda-forge and the
official AutoDock Vina executable. The whole set is <b>tested by real calculations</b> (xtb, PySCF
and an NMR shielding on water), trimmed (headers, import libraries, documentation, tests, caches —
then tested again) and placed in the <code>engines/env</code> folder beside Lilian. Nothing is
downloaded or installed afterwards: everything works offline. Lilian runs these programs as separate
processes — a command line for xtb, a Python script for PySCF — so the interface never freezes and a
calculation can be stopped. The environment's DLLs are found through PATH (the
<code>CONDA_DLL_SEARCH_MODIFICATION_ENABLE</code> variable and <code>os.add_dll_directory</code>).
The full list of bundled packages and their licences is in
<code>engines/THIRD_PARTY_LICENSES.txt</code>, with their licence texts in <code>engines/licenses/</code>.
Each calculation is written to <code>calculs/&lt;date&gt;_&lt;type&gt;/</code> inside the project,
together with a <code>params.json</code> holding the parameters and versions.</p>

<h3>9.5. xtb: methods and commands</h3>
<p>Levels: GFN-FF [{R('GFN-FF')}] (a force field — fast, no orbitals), GFN1-xTB [{R('GFN1-xTB')}],
GFN2-xTB [{R('GFN2-xTB')}]; the xtb program itself [{R('xtb (programme)')}]. Common options:
<code>--gfn 1|2</code> or <code>--gfnff</code>; implicit solvent <code>--alpb &lt;solvent&gt;</code>
[{R('ALPB')}] (water, methanol, acetonitrile, DMSO, DMF, acetone, THF, CH₂Cl₂, CHCl₃, toluene,
benzene, hexane, ether, ethyl acetate, dioxane, octanol, aniline, phenol, nitromethane, CS₂, furan,
hexadecane, benzaldehyde); <code>--chrg q</code> (the sum of the formal charges, or the value forced
in Extras); <code>--uhf 1</code> automatically whenever the electron count is odd, or
multiplicity − 1 when one is imposed.</p>
<ul>
<li><b>Optimisation</b>: <code>--opt [tight] --input opt.inp</code>, with <code>$opt
 maxcycle=500</code> and, when there are any, <code>$constrain</code> (force constant 1.0,
 <code>distance: i, j, d</code>). The final coordinates come from <code>xtbopt.xyz</code>.</li>
<li><b>Frequencies / IR</b>: <code>--ohess [tight]</code>; <code>g98.out</code> is read (frequencies,
 IR intensities, displacements normalised so that the atom moving most has a displacement of 1) and
 <code>vibspectrum</code> is used as a fallback; the <i>TOTAL ENERGY / ENTHALPY / FREE ENERGY</i>
 values are read from the output. Imaginary frequencies (&lt; −5 cm⁻¹) are counted.</li>
<li><b>Charges</b>: the <code>charges</code> file (Mulliken [{R('Mulliken')}]) and the
 “Mulliken/CM5 charges” table of the output (CM5 [{R('CM5')}]).</li>
<li><b>Orbitals</b>: <code>--molden</code> → <code>molden.input</code> (the Molden format
 [{R('Molden')}]).</li>
<li><b>Free calculation</b>: your own options and your own xtb input file (Extras).</li>
</ul>

<h3>9.6. PySCF: levels, keywords, solvation, NMR</h3>
<p>Lilian's quantum engine is <b>PySCF</b> [{R('PySCF')}] — it replaced psi4, because PySCF has an
official Windows wheel, computes NMR shieldings, and installs without compilation. It is driven by a
Python script written into the calculation folder (<code>job.json</code> → <code>worker.py</code> →
<code>result.json</code>) and launched as a separate process: the interface never freezes and the
Stop button really does kill the calculation. The levels offered, from fastest to most accurate —
the stars are a <b>generic guide</b> for organic molecules, not a guarantee:</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Level</th><th>Method</th><th>Basis</th>
<th>Accuracy</th><th>D3(BJ)</th><th>Note</th></tr>{D._pyscf_rows()}</table>
<p>References: B3LYP [{R('B3LYP')}], ωB97X [{R('ωB97X-D')}], the def2 bases [{R('def2')}], D3(BJ)
dispersion [{R('D3(BJ)')}].
<b>Which dispersion?</b> The “D3(BJ)” column of the table answers level by level. Two points that
matter: the “D” of the original <b>ωB97X-D</b> (Chai and Head-Gordon, 2008) is a <b>D2</b>-family
correction, neither D3 nor D4; and PySCF <b>cannot evaluate</b> that functional at all
(“wb97x_d is not supported yet”). Lilian therefore offers <b>ωB97X-D3(BJ)</b>: the ωB97X functional
with D3(BJ) dispersion added explicitly. In the same spirit no composite “3c” method is offered
(<b>r²SCAN-3c</b>, HF-3c, B97-3c, PBEh-3c): a “3c” method requires its own dedicated basis, D4
dispersion <i>and</i> the gCP correction, and gCP is packaged for no Windows platform. The
def2-mTZVPP basis and dftd4 do exist, but without gCP the result would not be r²SCAN-3c, and Lilian
would rather not give that name to something else. The closest available choice is
<b>r²SCAN-D3(BJ)/def2-TZVP</b>.
Dispersion is not computed by PySCF: Lilian calls the free <code>simple-dftd3</code> library
[{R('s-dftd3')}] and <b>adds its energy and its gradient</b> to PySCF's, so that geometry
optimisation accounts for it. When the package is missing the log says so and the calculation runs
without dispersion — never silently.</p>
<p><b>Fixed parameters</b>: SCF convergence 10⁻⁹, <code>max_cycle</code> = the maximum iteration
count (500 by default, adjustable in Extras), a UKS/UHF reference as soon as the multiplicity exceeds
1, DFT grid level 3, symmetry disabled (C1).</p>
<p><b>Keywords</b>: single point; geometry optimisation (the <b>geomeTRIC</b> library
[{R('geomeTRIC')}], internal coordinates — constrained distances from Extras are written to a
<code>$freeze / distance i j</code> file); harmonic frequencies and thermochemistry
(<code>pyscf.hessian.thermo</code>: ZPE, enthalpy, Gibbs free energy at the requested temperature);
optimisation + frequencies; properties (Mulliken [{R('Mulliken')}] and Löwdin [{R('Löwdin')}]
charges, dipole moment, orbitals exported as Molden [{R('Molden')}]); and <b>NMR</b>, below.</p>
<p><b>IR intensities</b>: PySCF does not provide them. Lilian computes them itself by <b>finite
differences of the dipole moment</b> along each normal mode (displacement ±0.01 Å, two single points
per mode) and converts to km·mol⁻¹. This is as exact as the rest of the harmonic treatment, but it
costs two SCF calculations per mode: for a large molecule the “frequencies” step is therefore
markedly longer than the optimisation. If it fails, the spectrum is drawn with equal sticks and the
log says so.</p>
<p><b>Multiplicity</b>: the default is <b>1</b> (a singlet), never “0”. The <i>Detect</i> button in
Extras applies, in this order: the unpaired electrons drawn in 2D (multiplicity = n + 1); known
special cases (O₂ and S₂ triplets, atomic C/O/S triplets, N a quartet); transition metals, for which
the d configuration of the free ion gives the commonest high-spin state — flagged “to be checked”,
because the real spin state depends on the ligand field; and failing all that, the parity of the
electron count (even → singlet, odd → doublet). The reasoning is printed under the field: Lilian
never guesses silently.</p>
<p><b>Solvation — no gas-phase calculation without saying so.</b> The default medium is <b>air</b>
(ε = 1.00059) rather than “vacuum”: numerically that is almost the gas phase, but the state of the
system appears explicitly in the panel, in the report and in the Materials &amp; Methods text. The
models available through <code>pyscf.solvent</code> are C-PCM [{R('CPCM')}], IEF-PCM
[{R('IEFPCM')}], COSMO and ddCOSMO [{R('ddCOSMO')}]. Media offered, with the relative permittivity
at 25 °C:</p>
<table border="1" cellspacing="0" cellpadding="3"><tr><th>Medium</th><th>ε</th>
<th>English name (Mat &amp; Meth)</th></tr>{D._solvent_rows()}</table>
<p>The gas phase remains available, but the menu presents it as a deliberate choice. xtb keeps its
own ALPB model [{R('ALPB')}]; it has no “air” medium, so for xtb “gas phase” is displayed as
such.</p>

<h3>9.7. Quantum NMR (GIAO): conformers, Boltzmann, TMS, polar hydrogens</h3>
<p>The <i>NMR</i> keyword of a PySCF level starts a complete sequence, each step of which can be
switched on or off in the options window:</p>
<ol>
<li><b>Conformers</b> — ETKDGv3 [{R('ETKDGv3')}] + MMFF94 [{R('MMFF94')}] (RDKit), pruned at 0.5 Å
 RMSD, with an adjustable maximum count. Each conformer is optimised at the requested level, an
 option that can be turned off.</li>
<li><b>Boltzmann weights</b> — from the conformer energies, at the chosen temperature (298.15 K by
 default); <b>conformers below 1 % are dropped</b> (the threshold is adjustable) and the remaining
 weights are renormalised. The σ shieldings are averaged with those weights
 [{R('Boltzmann RMN')}]. The weights actually used are shown in the results window.</li>
<li><b>σ shieldings</b> — GIAO [{R('GIAO')}] shifts through <code>pyscf.prop.nmr</code>, with the
 coupled response (CPKS) for hybrid functionals and the uncoupled response for pure ones, since the
 magnetic coupling of the exchange–correlation term does not exist for those. <b>A limit worth
 knowing</b>: <code>pyscf.prop.nmr</code> refuses an object dressed in a continuum model, because the
 solvent's response to a magnetic field is not implemented. Lilian therefore keeps the <b>solvated
 orbitals</b> — the dominant effect of the solvent on σ — and applies the magnetic operators in the
 gas phase; the solvent acts on the density and on the geometry, not on the magnetic response. This
 approximation is written in the results window for every calculation.</li>
<li><b>TMS reference</b> — tetramethylsilane is built, optimised and computed <b>at the same level
 and in the same medium</b>, then δ = σ(TMS) − σ(atom) [{R('Référence TMS')}]. The result is cached —
 one file per level/solvent pair in <code>%LOCALAPPDATA%/Lilian/nmr_cache</code> — so it is computed
 only once. Without this option the table shows σ shieldings, and says so.</li>
<li><b>Equivalent atoms</b> — averaged over RDKit's symmetry classes, so that the three hydrogens of
 a methyl give a single signal; the spread of σ within the class is shown in the last column.</li>
<li><b>Polar hydrogens</b> — an exchangeable proton (O–H, N–H, S–H) is poorly described by a
 continuum, for want of an explicit hydrogen bond. Lilian therefore adds an <b>empirical shift</b> to
 its δ. To be clear about what these are: the values (O–H +1.50; N–H +1.00; S–H +0.30 ppm) are
 <b>orders of magnitude chosen as defaults inside Lilian</b>, not parameters taken from a
 publication. They are displayed, editable and removable, and the table's “Polar H correction”
 column states exactly what was added to which atom.</li>
</ol>
<p>What this method does not do: no scalar J couplings, therefore no multiplets; no empirical linear
scaling; no relativistic treatment; no chemical exchange and no variable temperature on forms in
equilibrium. A full NMR calculation with conformers is expensive — count several minutes per
conformer for a triple-zeta basis.</p>

<h3>9.8. Docking: sub-options, what is kept of the structure, metalloproteins</h3>
<p>The Dock tab offers <b>two engines</b> — AutoDock Vina and smina — and, for each,
<b>four sub-options</b>: a simple dock (one PDB and the ligand from the editor, everything else at
its default), a detailed dock (you choose what is kept of the original structure), one molecule
against several targets, and redocking of the co-crystallised ligand with its RMSD.</p>
<p><b>AutoDock Vina</b> [{R('Vina')}]: receptor and ligand converted to PDBQT by Meeko
[{R('Meeko')}], the structure completed and protonated by PDBFixer [{R('OpenMM / PDBFixer')}], the
PDB fetched from RCSB [{R('RCSB PDB')}]. The score is a predicted affinity in kcal/mol.</p>
<p><b>smina</b> [{R('smina')}] is the second option, meant for <b>metalloproteins</b>. It is a free
fork of AutoDock Vina, packaged for Windows, and it has two decisive advantages here: it reads a
<code>.pdb</code> receptor and an <code>.sdf</code> ligand <b>directly</b> — no PDBQT conversion, no
Meeko, one source of failure fewer — and it accepts a <b>custom scoring function</b>, term by
term.</p>
<p>In metalloprotein mode Lilian: (1) centres the box on the <b>retained metal</b> rather than on a
co-crystallised ligand; (2) starts from Vina's exact weights, or Vinardo's [{R('Vinardo')}] at your
choice, as smina itself prints them; (3) adds a <b>metal–donor coordination term</b>: a Gaussian on
the surface distance between each of smina's metal atom types (Zinc, Magnesium, Manganese, Calcium,
Iron, GenericMetal) and each N, O or S acceptor of the ligand. The offset is set so that the maximum
falls at the requested coordination distance — 2.05 Å by default — which was <b>checked by running
smina</b>: the term does peak between 2.0 and 2.1 Å.</p>
<p><b>What that term is worth, stated plainly</b>: the weight (−0.5 kcal/mol per ideal contact by
default) is a <b>choice made by Lilian</b>, not a parameter fitted to a set of complexes nor taken
from a publication. It is displayed, adjustable and removable. And because a score one has modified
oneself no longer compares to anything, Lilian re-scores <b>every pose with the base function
alone</b> and shows both side by side: the “Score” column holds the augmented score, the “Base score”
column the standard Vina or Vinardo value. You therefore see exactly what the term changed. On a test
zinc site the term brought the donor closer to the metal (2.44 → 2.30 Å) and made every pose
coordinated instead of seven out of nine.</p>
<p>smina can also make side chains flexible (<code>--flexres</code>): the residues listed in the
detailed dock are passed to it unchanged.</p>
<p><b>Detailed dock</b> — what is kept, option by option: crystallographic water; metals (a checklist);
cofactors (haem, NAD, FAD… that is, any HETATM that is neither solvent nor ion); hydrogens already
present in the file, PDBFixer otherwise placing them at the requested pH; the chosen alternate
conformation (altloc); the chains; and a list of residues explicitly removed, by name
(<code>NAG</code>) or as a precise residue (<code>GLU286A</code>). You can also ask for missing atoms
to be rebuilt and, separately, for missing <b>loops</b> — the latter off by default, because
inventing a loop changes the pocket. The log then reports, in figures, what was kept and what was
removed: nothing is discarded silently.</p>
<p>Every docking run produces a <b>calculation code</b> holding the seed, the box, the pH, the metals
and all of these options. In redocking mode a field lets you paste a code and re-run the calculation
identically.</p>

<h3>9.9. Protein–ligand interactions</h3>
<p>Once the docking is done, the selected pose is analysed and shown in the <b>Interactions</b> tab:
a 2D diagram — ligand at the centre, residues in circles around it, coloured dashed lines — and a
detailed table. The presentation takes its cue from the 2D diagram of Discovery Studio Visualizer;
<b>the detection and the drawing are entirely Lilian's own</b>, no proprietary software is used or
redistributed, and Lilian stays free.</p>
<p>Geometric criteria, all of them printed under the table and adjustable in the code:</p>
<ul>
<li><b>hydrogen bond</b>: donor–acceptor distance ≤ 3.5 Å <i>and</i> D–H···A angle ≥ 130°. When the
 structure has no explicit hydrogen at that position the angle cannot be checked: the interaction is
 still listed, but marked “angle not checked” — it is never presented as confirmed when it is
 not;</li>
<li><b>hydrophobic contact</b>: two apolar carbons within 4.0 Å;</li>
<li><b>π stacking</b>: aromatic ring centres within 5.5 Å, with an angle between the normals
 &lt; 30° (parallel) or &gt; 60° (T-shaped);</li>
<li><b>π–cation</b>: a positive charge within 4.5 Å of a ring centre; <b>salt bridge</b>: opposite
 charges within 4.0 Å;</li>
<li><b>halogen bond</b>: a halogen within 3.5 Å of an O/N/S; <b>metal coordination</b>: a donor
 within 2.8 Å of the metal;</li>
<li><b>unfavourable contact</b>: van der Waals overlap (distance &lt; the sum of the radii
 [{R('Rayons de van der Waals')}] − 0.5 Å) or two charges of the same sign within 4.0 Å.</li>
</ul>
<p>Limits: side-chain charges are those expected at physiological pH (Arg, Lys, His⁺ positive; Asp,
Glu negative), not the result of a pKa calculation; the receptor's aromatic rings are recognised by
residue (Phe, Tyr, Trp, His); water is not treated as a bridge. The diagram is a projection, not a
geometry.</p>

<h3>9.10. Molecular dynamics (OpenMM): MD, SMD, umbrella sampling, PMF</h3>
<p>The MD panel drives OpenMM [{R('OpenMM / PDBFixer')}]. The system can be a protein alone, a
protein + ligand complex, <b>any other .pdb file</b> (nucleic acids, lipids, polysaccharides) or the
ligand alone in solution. Preparation: PDBFixer (non-standard residues replaced, missing atoms
completed, hydrogens added at the chosen pH), the Amber14 [{R('Amber14SB')}] or CHARMM36 force field,
TIP3P water [{R('TIP3P')}] (or TIP4P-Ew, SPC/E), the ligand parameterised by OpenFF [{R('OpenFF')}]
or GAFF, a box with an adjustable margin and NaCl at the requested concentration. Residues for which
the force field has no template are <b>named in the log</b> before the build fails.</p>
<p>How an MD run proceeds: minimisation, heating, NVT equilibration, then NPT (a Monte-Carlo
barostat), then production. Outputs: a DCD trajectory, energies, temperature, volume, density, and —
when MDTraj is present — RMSD, RMSF and radius of gyration. Integrators: Langevin-Middle (the
default), Langevin, Nosé–Hoover, Verlet; X–H constraints by default, giving a 2 fs step; hydrogen
mass repartitioning optionally, to lengthen the step.</p>
<p><b>SMD</b>: a spring links the centres of mass of two groups — the ligand and the protein by
default — and its equilibrium length is extended at constant speed [{R('SMD (tirage)')}]. Lilian
records the force, the distance and the accumulated work, and plots the force/distance curve. With
several pulls it reports the mean work and the Jarzynski estimate [{R('Jarzynski')}] — while stating
that this estimate is biased when the pulls are few or fast.</p>
<p><b>Umbrella sampling</b> [{R('Umbrella sampling')}]: one window per value of the coordinate, each
with its own spring, equilibration then production. Lilian measures the <b>overlap of neighbouring
histograms</b> and reports the window pairs that do not overlap: a PMF computed on disjoint windows
means nothing, and that is said rather than hidden.</p>
<p><b>PMF</b>: reconstruction by WHAM [{R('WHAM')}] (a self-consistent iteration on the normalisation
constants, with an adjustable number of bins). The implementation is checked by an automated test
that recovers an analytical double-well potential to within 1 kJ/mol.</p>

<h3>9.11. Virtual screening and property calculation (blocks)</h3>
<p>The Screening tab opens a window <b>above everything else</b>: it is a separate piece of work.
There you assemble a chain of <b>interlocking blocks</b> on a canvas inspired by the <b>Blueprints
editor of Unreal Engine 5</b>: the blocks are shaped like puzzle pieces (a notch on the left, a tab on
the right), a curved wire links each block to the next to show the direction of flow, and the
<b>difficulty is written above each piece</b> (1/5 instant to 5/5 very heavy) so that nobody launches
an exhaustive docking run before a molecular-mass filter. If a heavy block sits before a fast one,
Lilian says so before starting.</p>
<p><b>Canvas gestures</b>: the wheel <b>zooms</b>, keeping the point under the cursor fixed; dragging
the background — or using the middle button — <b>moves the view</b>; dragging a block moves <b>it and
every block to its right</b>, leaving those on its left alone, which is how you open space further
down the chain without undoing its beginning; a click selects a block and shows its settings on the
right; a double-click, or the Delete key, removes it; the F key frames the whole chain. Blocks are
taken from the list on the left and <b>dragged</b> where you want them, or appended at the end with a
double-click. The chain's order remains the order of the list: the “◀ Before” and “After ▶” buttons
change it, while dragging only affects the layout.</p>
<p>The first block reads a <b>CSV</b> whose first column is named <code>ID</code> and whose second is
<code>SMILES</code>, the separator being detected automatically. Unreadable SMILES and duplicates are
<b>set aside with their reason</b>, never quietly deleted. The following blocks: cleaning
(desalting, neutralisation), physicochemical properties (molecular mass, logP [{R('logP')}], TPSA
[{R('TPSA')}], donors, acceptors, rotatable bonds, rings, Csp³ fraction, refractivity, charge,
stereogenic centres, QED [{R('QED')}]), the rule of five [{R('Lipinski')}], Veber's rules
[{R('Veber')}], synthetic accessibility [{R('SA score')}], removal of PAINS [{R('PAINS')}] (or of the
BRENK, NIH, ZINC catalogues), a required or forbidden SMARTS pattern, MMFF94 conformers, xtb
optimisation, <b>xtb optimisation + frequencies with restart along the imaginary mode</b> (up to N
attempts, or until none remains, with the option of discarding compounds that keep one), DFT
optimisation + frequencies, Vina docking, and a “rank and keep the best N” block to place just before
an expensive one.</p>
<p>For every quantity, one checkbox says whether it is <b>computed</b> and another whether a
<b>restriction</b> is applied; in the latter case the minimum and maximum bounds appear beside it. A
discarded molecule keeps its row, its values and the <b>exact reason</b> for its exit (the “discarded
by” column). Two files are written: <code>resultats.csv</code> (every molecule, with the reasons) and
<code>survivantes.csv</code>. The state is saved after each block, so that stopping — or losing
power — lets the screening <b>resume where it left off</b>. And as elsewhere, a one-line code holds
the complete chain (blocks, settings, bounds and seed), so the screening is identically
reproducible.</p>

<h3>9.12. Orbitals, Fukui, IR, relaxed scan</h3>
<p><b>Showing the lobes.</b> After any PySCF calculation — or an xtb “Orbitals” run — the orbitals
appear in the <b>Orbitals</b> tab of the calculation panel: you pick one and the lobes are drawn in
3D (blue = positive amplitude, red = negative; the “density” checkbox shows φ² instead). The blue
<i>Show the lobes of the selected orbital</i> button asks for them again at any time. PySCF writes
the Molden file itself (<code>pyscf.tools.molden</code>), which Lilian reads back with the same reader
it uses for xtb.</p>
<p><b>Orbitals.</b> The Molden file is parsed (atoms, s/p/d Gaussian contractions, orbital
coefficients; the coefficients are normalised when the file is not, tested on the s and p shells).
Spherical (5D) or Cartesian AOs are evaluated on a grid enclosing the molecule + 3.5 Å, with step
h = max(0.3 Å; (V/60000)^(1/3)); f functions and above are counted but their contribution is ignored,
which is a limitation. Surface: isovalue ±min(0.03; 0.4·max|φ|) for an orbital, 0.12·max(φ²) for a
density; meshing by <b>marching tetrahedra</b> — each cube is cut into 6 tetrahedra with linear
interpolation along the edges; drawing is depth-sorted with 4 lighting levels from the normal, and
translucent; the + lobe in blue, the − lobe in red. The mesh is registered on the molecule by the
difference of the atom centroids.</p>
<p><b>Condensed Fukui functions</b>, as in the mobile app: three xtb calculations at the same
geometry (neutral, the N−1 cation, the N+1 anion) and the charges q<sub>k</sub> (Mulliken or CM5):
f⁻<sub>k</sub> = q<sub>k</sub>(N−1) − q<sub>k</sub>(N) for electrophilic attack,
f⁺<sub>k</sub> = q<sub>k</sub>(N) − q<sub>k</sub>(N+1) for nucleophilic attack, f⁰ = (f⁺ + f⁻)/2 for
radical attack, and the dual descriptor f⁺ − f⁻ [{R('Fukui')}]. The “lobes” are HOMO² (green, f⁻) and
LUMO² (orange, f⁺).</p>
<p><b>IR.</b> The spectrum is a sum of Lorentzians of half-width 18 cm⁻¹ weighted by the intensities
and normalised; clicking a peak or a line animates the mode (normalised displacement ×0.45 Å, 24
frames in a loop). Imaginary modes are marked in red.</p>
<p><b>Relaxed scan.</b> With xtb: <code>$constrain distance: i, j, auto</code> plus
<code>$scan 1: d₀, d₁, N</code> (force constant 1.0, <code>maxcycle</code> = 500, tight option); the
frames come from <code>xtbscan.log</code>; ΔE is relative to the minimum (kcal/mol, 1 Eh =
627.5095); the “barrier” is the maximum. With PySCF: for each target distance, atom j is moved
<b>together with its fragment</b> — the connected component after cutting the i–j bond, or the atom
alone when i and j sit in the same ring — and the geometry is then optimised with that distance
frozen. The frequencies option computes them at every frame (xtb <code>--hess</code>); remember that
the frames of a scan are <i>constrained</i> geometries, so an imaginary frequency along the
coordinate is normal and proves nothing about a transition state.</p>

<h3>9.13. PAINS, R/S and E/Z configuration</h3>
<p><b>PAINS</b>: the 2D editor's “Analysis” menu → <i>Detect PAINS</i>. The three PAINS catalogues A,
B and C of Baell &amp; Holloway [{R('PAINS')}], supplied by RDKit (<code>FilterCatalog</code>), are
matched against the heavy-atom molecule; every pattern found is named and its atoms are selected. The
absence of PAINS does not prove that a molecule is “clean” — these are statistical alerts tied to
particular biochemical assays.</p>
<p><b>R/S and E/Z</b>: “Show R/S and E/Z configuration” (the Analysis menu in 2D, the Tool menu in
3D). The configuration is <b>derived from the 3D geometry</b> (RDKit's
<code>AssignStereochemistryFrom3D</code>) and then labelled by the CIP rules [{R('CIP')}]; RDKit's
newer CIP algorithm is used when it is available. It is recomputed on every change: drawing a solid
or hashed wedge in 2D regenerates the 3D (the →3D button), and moving atoms in 3D updates the label
in 2D. The labels are placed beside each centre, (R) or (S), and at the middle of each double bond,
(E) or (Z).</p>

<h3>9.14. Calculation codes (Reproducibility)</h3>
<p>Every calculation — xtb, PySCF, docking, MD, screening — carries a <b>readable one-line code</b>
holding everything that influences the result:
<code>LIL1,ENGINE,LEVEL,TASK,key:value,…</code>. For example
<code>LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:3fa9c1d0</code>
and
<code>LIL1,PSI4,r2scan-3c,OPTFREQ,PCM:CPCM:Water,CHG:0,MULT:auto,MAXITER:500,XYZ:3fa9c1d0</code>.
The keys: <code>ALPB:solvent</code> or <code>PCM:model:solvent</code>; <code>CHG</code> the charge;
<code>MULT</code> the multiplicity (auto = from the parity of the electron count);
<code>TIGHT</code>, <code>MAXITER</code>, <code>PREOPT</code>; <code>CONS:i-j=d;…</code> the
constrained distances; for a scan,
<code>PAIR:i-j,D1:final distance,N:frames,FREQ:0|1</code>; <code>ARGS:</code> the options of a free
xtb run, with spaces replaced by ~. <code>XYZ:</code> is the fingerprint — a truncated SHA-1, 8
characters — of the elements and the coordinates rounded to 10⁻⁴ Å, which is what lets you check that
a re-run starts from the same geometry. Core counts are not in the code, since they do not change the
result. The code is shown by the “Code” button of the DFT panel, written at the head of the log and
into the calculation's <code>params.json</code>; the <i>Reproducibility</i> menu applies a code, and a
pasted xyz, and re-runs.</p>

<h3>9.15. Projects, sessions, results, “Mat &amp; Meth”</h3>
<p>A project is <b>a single <code>.lilian</code> file</b>, an SQLite database: metadata,
<b>sessions</b> (renameable, deletable), the <b>molecules</b> of each session (3D SDF when RDKit is
present, XYZ otherwise — the 2D drawing is recomputed on opening) and <b>results</b> (type, title,
date, parameters, summary, calculation code, output folder). The large files that calculations
produce — logs, trajectories, poses — are stored beside it in
<code>&lt;project&gt;.lilian.files/runs/</code>, the .lilian keeping only their relative path. On
first launch a <code>Documents/Lilian/Projet.lilian</code> project is created; Ctrl+S saves the
molecule into the current session, and a second Ctrl+S updates that same molecule. The lower half of
the left panel lists the session's <b>Results</b> with a colour dot — DFT blue, Dock green, MD dark
green, Screening orange — and a double-click reopens the result with the display it had when the
calculation finished. <b>Deleting</b> asks for confirmation.</p>
<p><b>Mat &amp; Meth</b> writes a “Materials and Methods” text in English for the checked results, or
for all those of the session: structure handling (RDKit, ETKDGv3, MMFF94), then for each calculation
the software, the method, the solvent, the charge, the optimisation criteria, the frequencies, the
orbitals, the Fukui functions, the scan, the final energy and the calculation code, with the
references numbered in order of citation. The text can be copied or saved as .txt.</p>
<p><b>PAINS</b>: the button colours the atoms and bonds of the matched pattern red, in 2D and in
3D.</p>

<h3>9.16. Docking: Vina, metalloproteins, redocking</h3>
<p><b>The workflow</b> (the Dock menu), for each target:
(1) the PDB file is downloaded from the Protein Data Bank [{R('RCSB PDB')}], or read locally;
(2) the <b>co-crystallised ligand</b> is detected — the largest HETATM residue of at least 6 heavy
atoms, excluding solvents, buffers and ions (SO₄, glycerol, PEG…) and metals, or the residue forced
in the options; the docking box is centred on its centroid and is 20 Å across by default; without a
co-crystallised ligand the docking is “blind”, on the box enclosing the protein, up to 60 Å;
(3) the receptor is reassembled: protein atoms (altlocs A), the requested chains, water and metals
only if asked for, the co-crystallised ligand removed; PDBFixer [{R('OpenMM / PDBFixer')}] completes
the missing atoms, replaces non-standard residues and adds hydrogens at the chosen pH, 7.4 by
default; missing loops are not rebuilt;
(4) Meeko [{R('Meeko')}] prepares the receptor and the ligand (AutoDock atom types, torsions);
(5) AutoDock Vina [{R('Vina')}] is run with the chosen <b>exhaustiveness</b> (8 by default, 1 to
100), 9 poses, an energy range of 3 kcal/mol, the <b>seed</b> (random when left empty, then written
into the calculation code so the same docking can be repeated exactly) and the vina or vinardo
scoring function; (6) the poses are converted to SDF by Meeko, shown in 3D — the pocket in grey, the
pose in magenta — and listed with their scores.</p>
<ul>
<li><b>Simple dock</b>: one target, default options. <b>Detailed dock</b>: water, retained metals,
 pH, chains, ligand residue, scoring function, energy range, forced box centre, cores.
 <b>Several targets</b>: the same ligand from the editor is docked against every target written as
 <code>AB1C; 2FAS; E1FS</code> with the same protocol; a failure on one target does not stop the
 others.</li>
<li><b>Metalloproteins</b>: in the detailed dock the checked metals are kept in the receptor, when
 Meeko can prepare them, and ligand–metal contacts closer than 2.8 Å are listed — but <b>Vina does
 not model metal coordination</b>: the ions are simply treated as hydrogen-bond donors. For a real
 metal site, use the <b>smina</b> mode described above, which centres the box on the metal and adds
 an explicit coordination term.</li>
<li><b>Redocking</b>: the co-crystallised ligand is extracted from the target; its bond orders come
 from the RCSB ideal model (<code>…_ideal.sdf</code>, <code>AssignBondOrdersFromTemplate</code>); that
 same model, with an independent 3D conformation — ETKDG + MMFF94, restarted from the graph — is
 docked into the same box; each pose is compared with the crystallographic ligand by an “in place”
 RMSD, without realignment, that accounts for symmetry (RDKit's <code>CalcRMS</code>): on the
 <b>heavy atoms</b> and <b>with hydrogens</b>, the pose's hydrogens compared with those of the
 reference ligand as completed by RDKit, which makes that second figure indicative only. A redocking
 succeeds when the RMSD of pose 1 is below 2 Å, shown green, otherwise red. <b>Overlay colour code:
 blue = co-crystallised ligand; magenta = redocked ligand, or the selected pose; grey = pocket;
 orange = metal.</b> A PNG button saves the image.</li>
</ul>
<p>Limits: a rigid receptor with no flexible residues, residue protonation by PDBFixer with no
protein pKa calculation, cofactors and non-standard ligands other than those listed not retained,
Vina not parameterised for every metal, Meeko able to refuse certain metals or residues, and the PDB
download requiring an internet connection — a local .pdb file avoids that. Poses remain
<b>hypotheses</b> to be validated.</p>

<h3>9.17. ESP and transition states with GFN2-xTB</h3>
<p>Both of these used to require PySCF, and neither of them had to. They are fast with GFN2, and
being fast is what makes them useful: you can look at a map or probe a saddle point while still
drawing, instead of queuing a calculation and coming back later.</p>
<p><b>The ESP map.</b> xtb writes its wavefunction in Molden format (<code>--molden</code>); the
density follows from it, and the potential is
V(r) = Σ<sub>A</sub> Z<sub>eff,A</sub>/|r − R<sub>A</sub>| − ∫ ρ(r′)/|r − r′| d³r′. The electronic
term is a convolution with the 1/r kernel, computed by Fourier transform: O(N log N) instead of
O(N²). On a 64³ grid a direct sum would need about 7·10¹⁰ operations, the convolution about 10⁷.
The implementation is checked against an analytical answer — a Gaussian charge, whose potential is
q·erf(√α r)/r — and agrees to 0.1–0.2 %, the error decreasing as the grid is refined, which is what
a discretisation error must do.</p>
<p><b>The trap, and it is a serious one.</b> A GFN2 wavefunction is a VALENCE wavefunction: it
carries no core electrons. Using the atomic number Z in the nuclear term would give a massively
positive molecule — +8 on oxygen instead of +6. What is needed is the effective core charge, the
number of valence electrons the method describes, exactly as PySCF uses
<code>mol.atom_charges()</code> when a pseudopotential is in play. Lilian does not take its table on
trust: it compares the sum of the core charges with the electron count the Molden file actually
carries, and refuses the map rather than drawing a wrong one.</p>
<p>There is a second consequence, and it is what makes this approach fit xtb and not DFT. An
all-electron density has a sharp cusp at each nucleus, which a uniform grid misses: measured on
water, a 48-point potential grid captures 9.1 of the 10 electrons. A valence density is smooth —
there is no cusp at all — and the same grid captures 7.989 of 8.000. That is why PySCF integrates
analytically and why a grid convolution is the right tool here. Lilian measures that integral on
every map and says so.</p>
<p><b>Transition states.</b> xtb cannot search for a saddle point: it optimises downhill, full stop.
But <b>geomeTRIC</b>, bundled since the beginning, can — <code>transition=True</code> follows the
lowest-curvature eigenvector of the Hessian, climbing along it while descending along the others.
What was missing was something to make the two talk: geomeTRIC has engines for Psi4, Gaussian and
QChem, and none for xtb. Lilian now supplies one, which runs xtb for each energy and each gradient;
internal coordinates, the finite-difference Hessian, mode following and the convergence criteria are
all geomeTRIC's own work.</p>
<p><b>Why this is worth having.</b> A saddle-point search needs a Hessian, so 6N gradient
calculations before it can even start, and one gradient per step after that. In DFT that is hours;
with GFN2 it is seconds. You can therefore hunt a saddle point, check that it has exactly one
imaginary frequency, run the reaction path down both sides to see which minima it connects — and
only then, if the thing stands up, redo the point in DFT.</p>
<p><b>What is checked, and what is said.</b> A first-order saddle has exactly ONE imaginary
frequency. Zero means the search fell back into a minimum; two or more means a higher-order saddle,
which connects nothing chemically sensible. Lilian runs the frequencies after every search and
states the verdict rather than presenting a minimum as a transition state. The search itself is
verified against an analytical surface whose saddle is known exactly: started 0.08 Å away, it
returns to it within 2·10⁻⁵ bohr.</p>
<p><b>The limit, stated plainly.</b> A GFN2 saddle is not a reference transition state. GFN2 is a
semi-empirical method, its barriers are routinely wrong by several kcal/mol, and the geometry of the
col can be displaced. What it gives reliably is the TOPOLOGY of the path — which col connects which
minima — and a starting point for a serious calculation. Lilian writes that in the report of every
search.</p>

{verification_html_en()}

<h3>16. NMR — quantum only (GIAO)</h3>
<p>The <b>empirical table-based prediction</b> (HOSE-type environments over the NMRShiftDB2 database),
present up to step 15, was <b>removed at step 16</b> at the user's request: it forced a 150 MB
download at build time, added one more button to the 2D editor, and invented a confidence scale for a
result that remained a database statistic. Lilian's NMR is therefore entirely quantum: GIAO
shieldings computed by PySCF, a conformer search with Boltzmann averaging, mandatory implicit
solvation, an adjustable empirical correction for polar hydrogens, and a TMS reference computed at
the same level — see the “Quantum NMR” section above. The shifts are written on the atoms and in a
stick-spectrum window, as before.</p>

<h3>17. Known limits</h3>
<p>Elements available for editing: up to xenon, through the periodic table. Beyond 200 atoms the
global Relax is disabled. There is no automatic tautomer or resonance handling, no protein pKa
calculation, no explicit solvent outside molecular dynamics, and no machine learning anywhere — that
was a deliberate choice, not an omission: a prediction nobody can re-derive from the files on disk
does not belong in a tool whose point is that every result can be checked elsewhere.</p>
<p>Each section above ends with what it does not do. That is the part worth reading twice.</p>

<h3>References</h3>
<ul>{refs}</ul>
"""
