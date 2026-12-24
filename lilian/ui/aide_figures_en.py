"""The figure help cards, in English.

Why these needed doing. The Info pages became bilingual at step 52, but these cards did not — and
they are the texts that explain HOW TO READ a QTAIM figure, so they are exactly the ones a
non-French reader needs most. Clicking “?” in English mode returned French.

Same arrangement as the Details page: the French text stays where it is, the English lives beside
it, and `aide_figure` picks by language. A test checks that both carry the same keys, which is what
catches drift when a figure is added to one and not the other.
"""
from __future__ import annotations

from typing import Dict, Tuple

AIDE_FIGURES_EN: Dict[str, Tuple[str, str]] = {
    "graphe": (
        "QTAIM molecular graph",
        "<b>What it is.</b> The map of the atoms and of what links them, seen in the plane that shows "
        "the contact best. The skeleton is drawn from covalent radii; the critical points of the "
        "density are laid on top.<br><br>"
        "<b>What it is for.</b> Seeing at a glance WHICH atoms of the ligand touch WHICH residues, and "
        "on what grounds. This is the figure to look at first.<br><br>"
        "<b>How to read it.</b> Ligand atoms are large, ringed in black and named; site atoms are "
        "small and pale, with their residue name written once (SER102, LEU55). A <b>green</b> dashed "
        "line marks a contact with the look of a hydrogen bond; a <b>red</b> one, another kind of "
        "contact. The dot in the middle of the dashes is the bond critical point (3,−1): that is where "
        "the ρ and the energy quoted in the legend are measured.<br><br>"
        "<b>What it does not say.</b> A line is not a force: it says a density path exists. The "
        "strength is read from ρ and from the Espinosa energy, not from the thickness of the line."),
    "surface": (
        "Isodensity surface",
        "<b>What it is.</b> The surface on which the electron density takes a fixed value (0.02 a.u. by "
        "default), which is roughly the envelope of the matter.<br><br>"
        "<b>What it is for.</b> Showing the SHAPE of the contact: what fits into what, over what "
        "extent, and whether the ligand is snug or rattling around.<br><br>"
        "<b>How to read it.</b> Cool tint: the site. Warm tint: the ligand. Where the two surfaces "
        "meet, the seam marks the contact area. The yellow dots are the interface bond critical "
        "points, each labelled with its value of ρ — the larger it is, the tighter the contact. Green "
        "dots carry the names of the site residues, so you know which pocket you are looking at.<br><br>"
        "<b>Orders of magnitude.</b> ρ ≈ 0.002 to 0.005: a weak, van der Waals-type contact. 0.01 to "
        "0.03: a genuine hydrogen bond. Above 0.1: this is no longer an interaction but a chemical "
        "bond."),
    "densite": (
        "Electron density map",
        "<b>What it is.</b> ρ in the plane of the contact, on a logarithmic scale.<br><br>"
        "<b>What it is for.</b> Seeing whether the density closes up between the two partners — a "
        "bridge — or collapses between them — two objects brushing past each other without "
        "binding.<br><br>"
        "<b>How to read it.</b> Dark red: the nuclei. The pale zone between two atoms is the density "
        "saddle; its height is ρ at the bond critical point. The scale is logarithmic because ρ varies "
        "by a factor of a thousand between a nucleus and an interface: a linear scale would show "
        "nothing but the nuclei.<br><br>"
        "<b>Adjustable.</b> The bounds of the scale are the setting that matters here. A contact's "
        "density is a hundred times smaller than a covalent bond's, so a scale set on the bonds shows "
        "nothing of the contacts — which are the subject of the figure."),
    "laplacien": (
        "Laplacian of the density",
        "<b>What it is.</b> ∇²ρ, the curvature of the density, in the same plane.<br><br>"
        "<b>What it is for.</b> Telling a SHARED (covalent) interaction from a CLOSED-SHELL one "
        "(electrostatic, hydrogen bond, van der Waals). It is the most widely used criterion of the "
        "theory.<br><br>"
        "<b>How to read it.</b> Red: ∇²ρ &lt; 0, charge is concentrated — lone pairs, covalent bonds. "
        "Blue: ∇²ρ &gt; 0, charge is depleted — closed shells. At the interface of a non-covalent "
        "complex you expect blue between the partners; red there would signal the beginning of a "
        "chemical bond, which is worth a close look.<br><br>"
        "<b>Adjustable.</b> The bound of the scale decides what this map shows: too wide and "
        "everything looks neutral, too narrow and everything saturates. No single value suits every "
        "system, which is why it is a setting."),
    "deformation": (
        "Deformation density",
        "<b>What it is.</b> ρ(complex) − Σ ρ(isolated atoms): what forming the complex displaced, and "
        "nothing else.<br><br>"
        "<b>What it is for.</b> Isolating the effect of the interaction. The total density is "
        "dominated by the core shells, which take part in nothing; the difference removes them.<br><br>"
        "<b>How to read it.</b> Positive regions gained density, negative ones lost it. A charge "
        "transfer from the site towards the ligand shows up as a loss/gain pair on either side of the "
        "contact."),
    "barres": (
        "Contact energies",
        "<b>What it is.</b> One bar per ligand–site contact, sorted from strongest to weakest. The "
        "length is the Espinosa energy, E ≈ ½·V measured at the contact's critical point.<br><br>"
        "<b>What it is for.</b> The table gives the same numbers; the bar gives the HIERARCHY. That is "
        "what you look at when comparing two ligands, or when working out which contact you would lose "
        "by modifying part of the molecule.<br><br>"
        "<b>How to read it.</b> Green: the contact has the look of a hydrogen bond. Red: another kind "
        "of contact. The distance is written beside the energy, because two contacts of equal energy at "
        "different distances are not of the same nature.<br><br>"
        "<b>What it does not say.</b> The sum of the bars is not the interaction energy of the complex. "
        "The Espinosa estimate was established on hydrogen bonds; applied to a dispersive contact it "
        "gives an order of magnitude, not a measurement.<br><br>"
        "<b>Adjustable.</b> The number of bars and an energy threshold. A protein interface easily "
        "carries forty contacts, thirty of them below half a kcal/mol, and drawing them all crushes "
        "the five that actually hold the complex together. Whatever is left out is stated under the "
        "figure.<br><br>"
        "<b>Text on the image.</b> The line explaining how the figure is built is NOT drawn on it: a figure is downloaded to be published, and that explanation belongs in the article caption, not inside the image. What remains on the figure is what is needed to read it — the title, the colour key, and a statement of anything left out. The explanatory line can be put back in the figure settings, under “Explanatory line on the figure”."),
    "correlation": (
        "Density against contact energy",
        "<b>What it is.</b> Each contact plotted with ρ at the critical point on the x axis and |E| on "
        "the y axis, with the least-squares line and its coefficient.<br><br>"
        "<b>What it is for.</b> Two things. Checking that the series holds together: the relation "
        "between ρ at the critical point and the interaction energy is one of the best established "
        "results of the QTAIM analysis of hydrogen bonds, and a series that follows it is a series you "
        "can present. And spotting the point that falls off the line, which is often the most "
        "interesting one.<br><br>"
        "<b>How to read it.</b> An r close to 1 says the contacts are of the same nature. A scattered "
        "cloud says they are not — typically a mixture of hydrogen bonds and dispersive contacts, "
        "which do not follow the same law.<br><br>"
        "<b>What it does not say.</b> The line is descriptive. It is not there to predict the energy "
        "of a contact you have not computed.<br><br>"
        "<b>Adjustable.</b> A “hydrogen bonds only” filter, precisely because mixing in van der Waals "
        "contacts degrades the fit without that meaning anything about the system."),
    "nci": (
        "NCI diagram",
        "<b>What it is.</b> The reduced density gradient s = |∇ρ| / (2(3π²)^⅓ ρ^(4/3)) plotted against "
        "sign(λ₂)·ρ, over a whole volume around the ligand rather than at the critical points "
        "alone.<br><br>"
        "<b>What it is for.</b> The molecular graph says WHERE the contacts are. This one says what "
        "NATURE they are, and it sees interactions too diffuse to produce a critical point — the "
        "stacking of two rings, for instance. It is the figure expected nowadays in an interface "
        "study.<br><br>"
        "<b>How to read it.</b> Each spike coming down towards the axis is an interaction. Its "
        "horizontal position gives its strength. Its colour gives its nature: <b>blue</b> for an "
        "attractive, directed interaction (hydrogen bond, halogen bond), <b>green</b> for van der "
        "Waals, <b>red</b> for steric strain — the centre of a ring, two groups pushing each other "
        "apart. It is the sign of λ₂ that makes this distinction: ρ alone cannot.<br><br>"
        "<b>What it does not say.</b> A complex held together by dispersion alone gives an all-green "
        "diagram with no blue spike. That is not a failure of the calculation: that is the "
        "result.<br><br>"
        "<b>Cost.</b> This is the most expensive figure: it samples a volume and computes curvatures. "
        "It gets its own process, so that an accident on its part does not take the other figures down "
        "with it. The number of points sampled is adjustable, and it is what the cost is proportional "
        "to."),
    "radar": (
        "Comparative radar",
        "<b>What it is.</b> The molecules of the campaign superimposed on the same axes, each on its "
        "BEST pose.<br><br>"
        "<b>What it is for.</b> Ranking, not quantifying. You see at once which one dominates and on "
        "which criterion.<br><br>"
        "<b>How to read it.</b> Each axis is normalised over the range of the campaign: the shape means "
        "nothing in absolute terms, only relative to one another. Axes where “less is better” (docking "
        "score, Espinosa energy) are flipped, so that outwards always means “better”.<br><br>"
        "<b>Text on the image.</b> The line explaining how the figure is built is NOT drawn on it: a figure is downloaded to be published, and that explanation belongs in the article caption, not inside the image. What remains on the figure is what is needed to read it — the title, the colour key, and a statement of anything left out. The explanatory line can be put back in the figure settings, under “Explanatory line on the figure”."),
}
