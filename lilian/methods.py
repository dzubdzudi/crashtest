"""Génère le texte « Materials and Methods » (en anglais) à partir des résultats cochés du projet, avec les références."""
from typing import Dict, List

from lilian import __version__
from lilian.ui.details import REFS, R

PYSCF_REFS = {"hf": [], "pbe": [], "pbe0": [], "b3lyp": ["B3LYP"], "m06-2x": [], "wb97x-d": ["ωB97X-D"],
              "r2scan": [], "mp2": [], "ccsd(t)": []}
XTB_NAMES = {"GFN2": ("GFN2-xTB", "GFN2-xTB"), "GFN1": ("GFN1-xTB", "GFN1-xTB"), "GFNFF": ("GFN-FF", "GFN-FF")}


class _Cites:
    def __init__(self):
        self.order: List[str] = []

    def __call__(self, *names: str) -> str:
        nums = []
        for n in names:
            if n not in self.order:
                self.order.append(n)
            nums.append(self.order.index(n) + 1)
        return "[" + ", ".join(str(x) for x in sorted(set(nums))) + "]" if nums else ""


def _solvent_sentence(p: Dict, eng: str, c: _Cites) -> str:
    """Phrase « solvatation » du Mat & Meth. Le milieu est toujours nommé : l'air est écrit comme tel, pas passé sous silence."""
    from lilian.qm import pyscfrun
    s = p.get("solvent")
    if not s:
        return "Calculations were performed in the gas phase. "
    if isinstance(s, (list, tuple)):
        model, solv = (list(s) + ["", ""])[:2]
    else:
        # LE SOLVANT ÉCRIT EN UNE SEULE CHAÎNE EST DÉCOUPÉ.
        #
        # Un code de reproductibilité porte « ALPB:water », ou « PCM:CPCM:Water » quand le modèle
        # continu est nommé. La chaîne entière atterrissait dans `solv` en laissant `model` vide,
        # et la phrase qui suit déclarait alors le calcul « in the gas phase » — pour un calcul
        # bel et bien solvaté. Dans un article, c'est une méthode fausse, pas une imprécision.
        morceaux = [x for x in str(s).split(":") if x]
        if len(morceaux) >= 3:               # PCM:CPCM:Water — le modèle précis est au milieu
            model, solv = morceaux[1], morceaux[2]
        elif len(morceaux) == 2:             # ALPB:water
            model, solv = morceaux[0], morceaux[1]
        else:
            model, solv = "", str(s)
    if not model:
        return "Calculations were performed in the gas phase. "
    if eng.lower() == "xtb" or model.upper() == "ALPB":
        return (f"Solvent effects ({solv}) were included with the analytical linearised Poisson–Boltzmann (ALPB) implicit "
                f"solvation model {c('ALPB')}. ")
    eps, english = pyscfrun.SOLVENTS.get(solv, (None, solv))
    ref = {"C-PCM": c("CPCM"), "COSMO": c("ddCOSMO"), "ddCOSMO": c("ddCOSMO")}.get(model, c("IEFPCM"))
    medium = f"{english}" + (f", relative permittivity {eps:g}" if eps else "")
    if english == "air":
        return (f"All calculations were carried out in an implicit {model} continuum representing air "
                f"(relative permittivity {eps:g}) {ref} rather than in vacuum. ")
    return f"Solvent effects were included with the {model} implicit solvation model {ref} for {medium}. "


def _dft(r: Dict, c: _Cites) -> str:
    p, s = r["params"], r["summary"]
    # LE NOM DU MOTEUR EST COMPARÉ SANS TENIR COMPTE DE LA CASSE.
    #
    # Les réglages d'une session portent « xtb », un code de reproductibilité porte « XTB » : la
    # comparaison stricte envoyait tout code relu dans la branche PySCF, et le paragraphe annonçait
    # « performed with PySCF » pour un calcul semi-empirique. Une méthode fausse dans un article
    # est pire qu'une méthode absente.
    eng = str(p.get("engine", "xtb") or "").lower()
    task = str(p.get("task", "opt") or "").lower()
    t = ""
    if eng == "xtb":
        lv = str(p.get("level", "--gfn 2")).replace("--gfnff", "GFNFF").replace("--gfn 2", "GFN2").replace("--gfn 1", "GFN1")
        label, ref = XTB_NAMES.get(lv, ("GFN2-xTB", "GFN2-xTB"))
        t += f"Semi-empirical calculations were performed with xtb {c('xtb (programme)')} using the {label} method {c(ref)}. "
    else:
        lv = str(p.get("level", ""))
        t += f"Quantum-chemical calculations were performed with PySCF {c('PySCF')} at the {lv} level"
        refs = []
        for key, names in PYSCF_REFS.items():
            if lv.lower().startswith(key):
                refs += names
        if "def2" in lv.lower():
            refs.append("def2")
        if "d3bj" in lv.lower():
            refs += ["D3(BJ)", "s-dftd3"]
        t += (" " + c(*refs) if refs else "") + ". "
        if "d3bj" in lv.lower():
            t += ("The D3(BJ) dispersion energy and its gradient were added to the PySCF energy and gradient. ")
        if task in ("opt", "optfreq", "nmr", "scan"):
            t += f"Geometries were optimised in internal coordinates with geomeTRIC {c('geomeTRIC')}. "
    t += _solvent_sentence(p, eng, c)
    chg = p.get("charge", 0)
    mult = p.get("mult", 1) or 1
    names = {1: "singlet", 2: "doublet", 3: "triplet", 4: "quartet", 5: "quintet"}
    t += ("The system was treated as neutral" if chg == 0 else f"The total charge was {chg:+d}") + \
        f" and the spin multiplicity was {mult} ({names.get(int(mult), str(mult))}). "
    mx = p.get("maxiter", 500)
    if task in ("opt", "optfreq", "freq", "fukui", "orb"):
        t += f"Geometries were optimised with a maximum of {mx} cycles" + (" using tight convergence criteria" if p.get("tight") else "") + ". "
    if task in ("freq", "optfreq"):
        t += "Harmonic vibrational frequencies were computed at the optimised geometry" + \
            (f"; {s.get('n_imag')} imaginary frequencies were found" if s.get("n_imag") is not None else "") + ". "
    if task == "orb":
        t += f"Molecular orbitals were obtained from a single-point calculation (Molden format {c('Molden')}) and displayed as isosurfaces. "
    if task == "fukui":
        t += (f"Condensed Fukui functions {c('Fukui')} were evaluated by finite differences from atomic charges "
              f"({c('Mulliken')} Mulliken, {c('CM5')} CM5) of the N, N−1 and N+1 electron systems at the same geometry: "
              "f⁻ = q(N−1) − q(N), f⁺ = q(N) − q(N+1). ")
    if task == "scan" or p.get("pair"):
        pair = p.get("pair", ["?", "?"])
        t += (f"A relaxed potential-energy scan was performed along the distance between atoms {pair[0]} and {pair[1]} "
              f"up to {p.get('d_final', '?')} Å in {p.get('images', '?')} steps; all other degrees of freedom were optimised at each point"
              f"{' with vibrational frequencies computed at every point' if p.get('freq') else ''}. ")
    if task == "nmr":
        t += _nmr_sentences(p, s, c)
    if task in ("props",):
        t += f"Atomic charges ({c('Mulliken')} Mulliken, {c('Löwdin')} Löwdin) and orbitals were obtained from the converged wavefunction. "
    if s.get("E") is not None:
        t += f"The final electronic energy was {s['E']:.6f} E_h. "
    if r.get("code"):
        t += f"(Lilian calculation code: {r['code']}.)"
    return t.strip()


def _nmr_sentences(p: Dict, s: Dict, c: _Cites) -> str:
    """Paragraphe « RMN calculée » : conformères, Boltzmann, GIAO, référence TMS, corrections."""
    t = ""
    if p.get("conformers"):
        t += (f"Conformers were generated with ETKDGv3 {c('ETKDG', 'ETKDGv3')} and refined with MMFF94 {c('MMFF94')} "
              f"(up to {p.get('n_conf_max', 1)} conformers, pruned at 0.5 Å RMSD)")
        t += (", each optimised at the same level of theory. " if p.get("optimize") else ". ")
        t += (f"Isotropic shieldings were averaged over conformers using Boltzmann populations at "
              f"{p.get('temperature', 298.15):g} K; conformers below {p.get('boltzmann_cut', 1.0):g} % were discarded "
              f"{c('Boltzmann RMN')}. ")
    t += f"Nuclear magnetic shieldings were computed with gauge-including atomic orbitals (GIAO) {c('GIAO')}. "
    if p.get("tms"):
        t += (f"Chemical shifts were obtained as delta = sigma(TMS) - sigma(nucleus), with tetramethylsilane computed at the "
              f"same level of theory and in the same medium {c('Référence TMS')}. ")
    else:
        t += "Values are reported as absolute isotropic shieldings (no TMS reference was computed). "
    if p.get("average_equivalent"):
        t += "Shieldings of chemically equivalent nuclei were averaged. "
    if p.get("polar_correction") and p.get("polar_shifts"):
        items = ", ".join(f"{k} {v:+.2f} ppm" for k, v in sorted(p["polar_shifts"].items()))
        t += (f"An additive empirical offset was applied to exchangeable protons ({items}) to account for the absence of "
              f"explicit hydrogen bonding in the continuum description; these offsets are Lilian defaults chosen by the "
              f"user, not fitted literature parameters. ")
    t += ("Because the response of the continuum to the magnetic field is not available, the shielding tensors were "
          "evaluated with gas-phase magnetic operators using the solvated orbitals. ")
    return t


def _dock(r: Dict, c: _Cites) -> str:
    p, s = r["params"], r["summary"]
    o = p.get("options", {})
    tg = ", ".join(p.get("targets", []))
    mode = p.get("mode", "simple")
    smina = str(mode).startswith("metal_") or p.get("engine") == "smina"
    if smina:
        t = (f"Docking into the metal site was performed with smina {c('smina')}, a free fork of AutoDock Vina "
             f"{c('Vina')}, on PDB: {tg}. Structures were retrieved from the Protein Data Bank {c('RCSB PDB')}. ")
    else:
        t = (f"Molecular docking was performed with AutoDock Vina {c('Vina')} on PDB: {tg}. Structures were "
             f"retrieved from the Protein Data Bank {c('RCSB PDB')}. ")
    loops = "rebuilt" if o.get("rebuild_loops") else "not rebuilt"
    t += (f"Receptors were completed and protonated at pH {o.get('ph', 7.4)} with PDBFixer "
          f"{c('OpenMM / PDBFixer')}; missing loops were {loops}. ")
    if smina:
        base = "Vinardo" if o.get("scoring") == "vinardo" else "Vina"
        t += (f"smina reads the receptor in PDB and the ligand in SDF directly, so no PDBQT conversion was needed. "
              f"The search box was centred on the retained metal ion. The {base} scoring function "
              f"{c('Vinardo') if base == 'Vinardo' else ''}was used".replace("  ", " "))
        if o.get("metal_term", True):
            w = float(o.get("metal_weight", -0.5))
            d = float(o.get("metal_offset", -0.85)) + 2.9
            t += (f", augmented with an explicit metal-coordination term: a Gaussian on the metal-to-acceptor "
                  f"surface distance (maximum at {d:.2f} A, width {float(o.get('metal_width', 0.4)):g} A) with a "
                  f"weight of {w:g} kcal/mol per ideal contact, applied between the retained metal atom types and "
                  f"ligand N, O and S acceptors. This weight is a choice made in Lilian, not a parameter fitted on a "
                  f"benchmark or taken from the literature; every pose is therefore also reported with the "
                  f"unmodified {base} score so that the effect of the term is visible. ")
        else:
            t += " without any added metal term. "
    else:
        t += f"Receptor and ligand were converted to PDBQT with Meeko {c('Meeko')}. "
    water = "retained" if o.get("keep_water") else "removed"
    t += f"Crystallographic water was {water}"
    if o.get("metals"):
        t += f"; the metal ions {', '.join(o['metals'])} were kept in the receptor"
    t += ". "
    # Le centre de la boîte est indispensable : sans lui le docking n'est pas reproductible. Il est pris
    # d'abord dans les centres réellement employés, enregistrés cible par cible une fois le calcul fait ;
    # l'ancienne version ne regardait que les options, où il est absent quand le site a été déduit.
    centers = r.get("params", {}).get("centers") or {}
    if not centers and o.get("center"):
        centers = {"": o["center"]}
    if centers:
        bits = []
        for name, c in centers.items():
            xyz = "(%.3f, %.3f, %.3f) A" % (float(c[0]), float(c[1]), float(c[2]))
            bits.append(("%s: %s" % (name, xyz)) if name else xyz)
        where = ", centred at " + "; ".join(bits)
    else:
        where = " (box centre not recorded)"
    t += (f"The search box was {o.get('box', 20):g} x {o.get('box', 20):g} x {o.get('box', 20):g} A"
          f"{where}. "
          f"Docking used exhaustiveness {o.get('exhaustiveness', 8)}, {o.get('n_poses', 9)} poses and random seed "
          f"{o.get('seed')}. ")
    if mode == "redock":
        rm = [x.get("rmsd") for x in s.get("targets", []) if x.get("rmsd") is not None]
        t += ("Redocking was assessed by the symmetry-aware heavy-atom RMSD between the top-ranked pose and the crystallographic ligand "
              + (f"({', '.join(f'{x:.2f} Å' for x in rm)}). " if rm else ". "))
    if smina or mode == "metal":
        t += "Ligand donor atoms within 2.8 A of a metal ion were reported as potential coordination contacts. "
    if s.get("best_score") is not None:
        t += f"The best predicted binding affinity was {s['best_score']} kcal/mol. "
    if r.get("code"):
        t += f"(Lilian calculation code: {r['code']}.)"
    return t.strip()


def _md(r: Dict, c: _Cites) -> str:
    """Paragraphe « Molecular dynamics » : système, champs de force, déroulé, et la méthode de l'énergie libre."""
    p, s = r["params"], r["summary"]
    task = p.get("task", "md")
    ff = p.get("protein_ff", "amber14-all.xml")
    ff_ref = c("Amber14SB") if "amber" in str(ff).lower() else ""
    t = (f"Molecular dynamics simulations were run with OpenMM {c('OpenMM / PDBFixer')}. "
         f"Structures were completed and protonated at pH {p.get('ph', 7.4)} with PDBFixer; missing loops were "
         f"{'rebuilt' if p.get('rebuild_loops') else 'not rebuilt'}. ")
    t += f"The {ff} force field {ff_ref} was used for the biomolecule"
    if p.get("ligand_sdf"):
        lff = str(p.get("ligand_ff", "openff-2.2.0"))
        t += f" and {lff} {c('OpenFF') if lff.startswith('openff') else ''} for the ligand"
    t += (f", with the {p.get('water_model', 'tip3p')} water model {c('TIP3P')} in a periodic box with "
          f"{p.get('box_padding', 1.0)} nm padding and {p.get('ion_concentration', 0.15)} M NaCl. ")
    t += (f"Bonds to hydrogen were constrained, a {p.get('nonbonded_cutoff', 1.0)} nm cutoff with PME was applied, and "
          f"the equations of motion were integrated with a {p.get('integrator', 'LangevinMiddle')} integrator "
          f"({p.get('timestep_fs', 2.0)} fs time step, {p.get('temperature', 300.0)} K, friction "
          f"{p.get('friction', 1.0)} ps-1). ")
    t += (f"The system was energy-minimised ({p.get('minimize_steps', 5000)} iterations), equilibrated for "
          f"{p.get('nvt_ps', 100.0)} ps at constant volume and {p.get('npt_ps', 200.0)} ps at "
          f"{p.get('pressure_bar', 1.0)} bar. ")
    if task == "md":
        t += f"Production was run for {p.get('production_ns', 1.0)} ns. "
    elif task == "smd":
        t += (f"Steered molecular dynamics was then performed by pulling the centre of mass of the "
              f"{p.get('smd_group1', 'ligand')} away from the {p.get('smd_group2', 'protein')} at "
              f"{p.get('smd_velocity', 0.01)} nm/ps over {p.get('smd_distance', 3.0)} nm with a "
              f"{p.get('smd_spring', 1000.0)} kJ/mol/nm2 spring, repeated {p.get('smd_repeats', 1)} time(s) "
              f"{c('SMD (tirage)')}. ")
        if s.get("dG_jarzynski") is not None:
            t += (f"The free-energy change was estimated from the pulling work with the Jarzynski equality "
                  f"{c('Jarzynski')} as {s['dG_jarzynski']:.1f} kJ/mol; with few and fast pulls this estimate is "
                  f"biased and should be read as an upper bound rather than a converged value. ")
    elif task in ("us", "pmf"):
        t += (f"Umbrella sampling {c('Umbrella sampling')} was performed in {p.get('us_windows', 28)} windows spanning "
              f"{p.get('us_min', 0.3)}-{p.get('us_max', 3.0)} nm with a {p.get('us_spring', 1000.0)} kJ/mol/nm2 "
              f"restraint, {p.get('us_equil_ps', 100.0)} ps of equilibration and {p.get('us_prod_ps', 500.0)} ps of "
              f"sampling per window. Histogram overlap between neighbouring windows was checked. ")
        if task == "pmf":
            t += f"The potential of mean force was reconstructed with WHAM {c('WHAM')}. "
            if s.get("pmf_depth_kj") is not None:
                t += f"The depth of the profile was {s['pmf_depth_kj']:.1f} kJ/mol. "
    if p.get("seed"):
        t += f"The random seed was {p['seed']}. "
    if r.get("code"):
        t += f"(Lilian calculation code: {r['code']}.)"
    return t.strip()


def _screen(r: Dict, c: _Cites) -> str:
    """Paragraphe « Virtual screening » : la chaîne de blocs, dans l'ordre, avec les bornes réellement appliquées."""
    from lilian.screen import blocks as B
    p, s = r["params"], r["summary"]
    chain = p.get("chain") or []
    t = (f"Compounds were read from a CSV file (ID and SMILES columns) and processed with RDKit {c('RDKit')} through a "
         f"chain of {max(0, len(chain) - 1)} filtering and scoring steps, applied in the following order. ")
    for blk in chain:
        kind = blk.get("kind")
        d = B.BY_KIND.get(kind)
        if d is None or kind == "csv":
            continue
        bounds = []
        for key, f in (blk.get("filters") or {}).items():
            if not f.get("on"):
                continue
            lo, hi = f.get("min"), f.get("max")
            if lo is not None and hi is not None:
                bounds.append(f"{lo:g} <= {key} <= {hi:g}")
            elif hi is not None:
                bounds.append(f"{key} <= {hi:g}")
            elif lo is not None:
                bounds.append(f"{key} >= {lo:g}")
        refs = {"lipinski": ["Lipinski"], "veber": ["Veber"], "pains": ["PAINS"], "sa": ["SA score"],
                "conformers": ["ETKDGv3", "MMFF94"], "physchem": ["logP", "TPSA", "QED"],
                "dock": ["Vina", "Meeko"], "dft": ["PySCF"], "xtb_opt": ["GFN2-xTB"], "xtb_freq": ["GFN2-xTB"]}
        cite = c(*refs[kind]) if kind in refs else ""
        name = (d.label_en or d.label)
        t += f"{name[0].upper()}{name[1:]} {cite}".strip()
        if bounds:
            t += " (" + "; ".join(bounds) + ")"
        if kind == "pains":
            t += f" using the {(blk.get('params') or {}).get('catalogue', 'PAINS')} catalogue"
        if kind == "dock":
            o = blk.get("params") or {}
            t += (f" against {o.get('targets', '?')} with exhaustiveness {o.get('exhaustiveness', 8)}, "
                  f"{o.get('n_poses', 9)} poses and seed {o.get('seed', 0)}")
        if kind == "xtb_freq":
            o = blk.get("params") or {}
            t += (f", geometries being displaced along the lowest imaginary mode and re-optimised up to "
                  f"{o.get('max_attempts', 10)} times until no imaginary frequency remained")
        t += ". "
    if s.get("total") is not None:
        t += (f"Of {s['total']} input structures, {s.get('survivors', 0)} passed the whole chain; every discarded "
              f"compound is reported together with the criterion that removed it. ")
    if r.get("code"):
        t += f"(Lilian calculation code: {r['code']}.)"
    return t.strip()


def _generic(r: Dict, c: _Cites) -> str:
    p = ", ".join(f"{k} = {v}" for k, v in r["params"].items() if k != "code")
    return f"{r['title']} ({r['kind']}): {p}. " + (f"Lilian calculation code: {r['code']}." if r.get("code") else "")


def generate(results: List[Dict]) -> str:
    c = _Cites()
    paras = [f"Molecular structures were built and handled in Lilian {__version__} with RDKit {c('RDKit')}; hydrogens were completed from standard valences, "
             f"and three-dimensional geometries were generated with ETKDGv3 {c('ETKDGv3')} and refined with the MMFF94 force field {c('MMFF94')}. "]
    titles = {"dft": "Quantum-chemical calculations", "dock": "Molecular docking", "md": "Molecular dynamics", "screen": "Virtual screening"}
    # ---- QUAND IL Y EN A PLUSIEURS DU MÊME TYPE, ON LES NUMÉROTE.
    #
    # Trois calculs quantiques donnaient trois paragraphes ouvrant tous sur « Quantum-chemical
    # calculations. » : rien ne disait lequel était lequel, ni combien il y en avait, et le lecteur
    # — relecteur compris — ne pouvait rattacher un paragraphe à un résultat. Le numéro n'apparaît
    # que là où il sert : un calcul unique de son espèce garde son titre nu.
    combien = {}
    for r in results:
        combien[r["kind"]] = combien.get(r["kind"], 0) + 1
    rang = {}
    for r in results:
        maker = {"dft": _dft, "dock": _dock, "md": _md, "screen": _screen}.get(r["kind"], _generic)
        body = maker(r, c)
        titre = titles.get(r["kind"], r["kind"])
        if combien[r["kind"]] > 1:
            rang[r["kind"]] = rang.get(r["kind"], 0) + 1
            titre = "%s, calculation %d of %d" % (titre, rang[r["kind"]], combien[r["kind"]])
        paras.append(f"{titre}. {body}")
    refs = dict(REFS)
    lines = ["MATERIALS AND METHODS", "", *paras[:1], ""]
    for p in paras[1:]:
        lines += [p, ""]
    lines += ["REFERENCES"]
    for i, name in enumerate(c.order, 1):
        lines.append(f"[{i}] {refs.get(name, name)}")
    return "\n".join(lines)
