"""Codes de calcul : une ligne lisible qui contient TOUT ce qu'il faut pour refaire un calcul à l'identique (avec le xyz).

Format : LIL1,<MOTEUR>,<NIVEAU>,<TÂCHE>,clé:valeur,…   Exemple :
    LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:3fa9c1d0
    LIL1,PSI4,r2scan-3c,OPTFREQ,PCM:CPCM:Water,CHG:0,MULT:auto,MAXITER:500,XYZ:3fa9c1d0
    LIL1,XTB,GFN2,SCAN,PAIR:1-2,D1:3.000,N:12,FREQ:0,TIGHT:1,MAXITER:500,PREOPT:1,CHG:0,MULT:auto,XYZ:3fa9c1d0
« XYZ » est une empreinte de la géométrie de départ : elle sert à vérifier qu'on relance bien sur la même molécule.
Les cœurs de calcul ne figurent pas dans le code (ils ne changent pas le résultat).
"""
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TAG = "LIL1"
PYSCF_TAG = "PYSCF"
XTB_SLUG = {"--gfn 2": "GFN2", "--gfn 1": "GFN1", "--gfnff": "GFNFF"}
XTB_PAYLOAD = {v: k for k, v in XTB_SLUG.items()}


def xyz_hash(elements: List[str], coords) -> str:
    s = ";".join(f"{e}:{x:.4f},{y:.4f},{z:.4f}" for e, (x, y, z) in zip(elements, coords))
    return hashlib.sha1(s.encode()).hexdigest()[:8]


def _b(v) -> str:
    return "1" if v else "0"


def encode(p: Dict) -> str:
    """p : engine ('XTB'|'PSI4'), level, task, solvent ('' | 'ALPB:water' | 'PCM:CPCM:Water'), charge, mult (0 = auto),
    tight, maxiter, preopt, cons [(i, j, d)] (0-based), scan {pair, d1, n, freq}, xyz (empreinte), args (xtb libre)."""
    parts = [TAG, p["engine"], p["level"], p["task"].upper()]
    if p.get("solvent"):
        parts.append(p["solvent"])
    sc = p.get("scan")
    if sc:
        parts += [f"PAIR:{sc['pair'][0] + 1}-{sc['pair'][1] + 1}", f"D1:{sc['d1']:.3f}", f"N:{sc['n']}", f"FREQ:{_b(sc.get('freq'))}"]
    parts += [f"CHG:{p.get('charge', 0)}", f"MULT:{p['mult'] if p.get('mult') else 'auto'}"]
    if p["engine"] == "XTB":
        parts.append(f"TIGHT:{_b(p.get('tight'))}")
    parts.append(f"MAXITER:{p.get('maxiter', 500)}")
    if p.get("preopt") is not None and p["engine"] == "XTB":
        parts.append(f"PREOPT:{_b(p['preopt'])}")
    if p.get("cons"):
        parts.append("CONS:" + ";".join(f"{i + 1}-{j + 1}={d:.3f}" for i, j, d in p["cons"]))
    if p.get("args"):
        parts.append("ARGS:" + p["args"].strip().replace(" ", "~"))
    if p.get("xyz"):
        parts.append(f"XYZ:{p['xyz']}")
    return ",".join(parts)


def decode(code: str) -> Dict:
    t = [x.strip() for x in code.strip().split(",") if x.strip()]
    if len(t) < 4 or t[0] != TAG:
        raise ValueError("Code de calcul invalide (il doit commencer par LIL1,MOTEUR,NIVEAU,TÂCHE)")
    if t[1].upper() == "VINA":
        return decode_dock(t)
    if t[1].upper() == "SMINA":
        return decode_dock(t)
    if t[1].upper() == "MD":
        return decode_md(t)
    if t[1].upper() == "SCREEN":
        return decode_screen(t)
    if t[3].upper() == "NMR":
        return decode_nmr(t)
    p: Dict = {"engine": t[1].upper(), "level": t[2], "task": t[3].lower(), "solvent": "", "charge": 0, "mult": 0,
               "tight": False, "maxiter": 500, "preopt": True, "cons": [], "scan": None, "xyz": "", "args": ""}
    sc: Dict = {}
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        k = k.upper()
        if k in ("ALPB", "PCM"):
            p["solvent"] = tok
        elif k == "CHG":
            p["charge"] = int(v)
        elif k == "MULT":
            p["mult"] = 0 if v == "auto" else int(v)
        elif k == "TIGHT":
            p["tight"] = v == "1"
        elif k == "MAXITER":
            p["maxiter"] = int(v)
        elif k == "PREOPT":
            p["preopt"] = v == "1"
        elif k == "PAIR":
            a, _, b = v.partition("-")
            sc["pair"] = (int(a) - 1, int(b) - 1)
        elif k == "D1":
            sc["d1"] = float(v)
        elif k == "N":
            sc["n"] = int(v)
        elif k == "FREQ":
            sc["freq"] = v == "1"
        elif k == "CONS":
            for c in v.split(";"):
                pr, _, d = c.partition("=")
                a, _, b = pr.partition("-")
                p["cons"].append((int(a) - 1, int(b) - 1, float(d)))
        elif k == "ARGS":
            p["args"] = v.replace("~", " ")
        elif k == "XYZ":
            p["xyz"] = v
    if sc:
        p["scan"] = sc
    return p


# ------------------------------------------------------------ RMN quantique
def encode_nmr(p: Dict, xyz: str = "") -> str:
    """LIL1,PYSCF,<niveau>,NMR,PCM:<modèle>:<milieu>,CHG:…,MULT:…,CONF:10,CUT:1.0,T:298.15,OPT:1,TMS:1,POLAR:O-H=1.50;N-H=1.00,AVG:1,XYZ:…"""
    s = p.get("solvent") or ["", ""]
    parts = [TAG, "PYSCF", p["level"], "NMR"]
    if s[0]:
        parts.append(f"PCM:{s[0]}:{s[1]}")
    parts += [f"CHG:{p.get('charge', 0)}", f"MULT:{p.get('mult', 1)}",
              f"CONF:{p.get('n_conf_max', 1) if p.get('conformers') else 1}",
              f"CUT:{float(p.get('boltzmann_cut', 1.0)):.2f}", f"T:{float(p.get('temperature', 298.15)):.2f}",
              f"OPT:{_b(p.get('optimize'))}", f"TMS:{_b(p.get('tms'))}", f"AVG:{_b(p.get('average_equivalent'))}"]
    if p.get("polar_correction") and p.get("polar_shifts"):
        parts.append("POLAR:" + ";".join(f"{k}={v:.2f}" for k, v in sorted(p["polar_shifts"].items())))
    if xyz:
        parts.append(f"XYZ:{xyz}")
    return ",".join(parts)


def decode_nmr(t: List[str]) -> Dict:
    p: Dict = {"engine": "PYSCF", "level": t[2], "task": "nmr", "solvent": ["", ""], "charge": 0, "mult": 1,
               "n_conf_max": 1, "conformers": False, "boltzmann_cut": 1.0, "temperature": 298.15, "optimize": True,
               "tms": True, "average_equivalent": True, "polar_correction": False, "polar_shifts": {}, "xyz": ""}
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        k = k.upper()
        if k == "PCM":
            model, _, solv = v.partition(":")
            p["solvent"] = [model, solv]
        elif k == "CHG":
            p["charge"] = int(v)
        elif k == "MULT":
            p["mult"] = int(v)
        elif k == "CONF":
            p["n_conf_max"] = int(v)
            p["conformers"] = int(v) > 1
        elif k == "CUT":
            p["boltzmann_cut"] = float(v)
        elif k == "T":
            p["temperature"] = float(v)
        elif k == "OPT":
            p["optimize"] = v == "1"
        elif k == "TMS":
            p["tms"] = v == "1"
        elif k == "AVG":
            p["average_equivalent"] = v == "1"
        elif k == "POLAR":
            p["polar_correction"] = True
            for item in v.split(";"):
                a, _, b = item.partition("=")
                if a and b:
                    p["polar_shifts"][a] = float(b)
        elif k == "XYZ":
            p["xyz"] = v
    return p


# ------------------------------------------------------------ dynamique moléculaire (OpenMM)
# Les réglages de MD sont nombreux : le code en liste les clés qui changent le résultat, sous la forclé:valeur.
MD_KEYS = [("task", "TASK", str), ("pdb", "PDB", str), ("ligand_sdf", "LIG", str), ("ph", "PH", float),
           ("protein_ff", "FF", str), ("water_model", "WAT", str), ("ligand_ff", "LFF", str),
           ("box_padding", "PAD", float), ("ion_concentration", "ION", float), ("integrator", "INT", str),
           ("timestep_fs", "DT", float), ("temperature", "T", float), ("friction", "GAM", float),
           ("pressure_bar", "P", float), ("constraints", "CONS", str), ("nonbonded_cutoff", "CUT", float),
           ("minimize_steps", "MIN", int), ("nvt_ps", "NVT", float), ("npt_ps", "NPT", float),
           ("production_ns", "PROD", float), ("seed", "SEED", int),
           ("smd_group1", "G1", str), ("smd_group2", "G2", str), ("smd_velocity", "V", float),
           ("smd_spring", "KS", float), ("smd_distance", "D", float), ("smd_repeats", "REP", int),
           ("us_min", "USLO", float), ("us_max", "USHI", float), ("us_windows", "USN", int),
           ("us_spring", "USK", float), ("us_equil_ps", "USEQ", float), ("us_prod_ps", "USPR", float),
           ("wham_bins", "BINS", int)]


def encode_md(o: Dict) -> str:
    """LIL1,MD,<tâche>,MD,TASK:smd,T:310.00,DT:2.00,… — tout ce qui change le résultat d'une simulation."""
    parts = [TAG, "MD", str(o.get("task", "md")).upper(), "MD"]
    for key, tag, typ in MD_KEYS:
        if key not in o or o[key] in ("", None):
            continue
        v = o[key]
        if typ is float:
            parts.append(f"{tag}:{float(v):g}")
        elif typ is int:
            parts.append(f"{tag}:{int(v)}")
        else:
            s = str(v).replace(",", "_").replace(" ", "~")
            if tag in ("PDB", "LIG"):
                s = Path(s).name if s else s
            parts.append(f"{tag}:{s}")
    return ",".join(parts)


def decode_md(t: List[str]) -> Dict:
    o: Dict = {}
    by_tag = {tag: (key, typ) for key, tag, typ in MD_KEYS}
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        if k.upper() not in by_tag:
            continue
        key, typ = by_tag[k.upper()]
        o[key] = typ(v) if typ is not str else v.replace("~", " ")
    return {"engine": "MD", "task": str(o.get("task", t[2].lower())).lower(), "level": t[2], "md_options": o,
            "solvent": ["", o.get("water_model", "")], "xyz": ""}


# ------------------------------------------------------------ criblage virtuel (blocs)
# Les caractères qui servent à découper le code sont échappés, pour que la relecture rende EXACTEMENT la valeur
# d'origine (un « ; » dans une liste de cibles PDB, par exemple).
_ESCAPES = [("%", "%25"), (",", "%2C"), (";", "%3B"), ("|", "%7C"), ("[", "%5B"), ("]", "%5D"),
            ("=", "%3D"), (":", "%3A"), (" ", "%20")]


def _escape(s: str) -> str:
    for a, b in _ESCAPES:
        s = s.replace(a, b)
    return s


def _unescape(s: str) -> str:
    for a, b in reversed(_ESCAPES):
        s = s.replace(b, a)
    return s


def _screen_value(v) -> str:
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return f"{v:g}"
    return _escape(str(v))


def encode_screen(blocks: List[Dict], csv_name: str = "", seed: int = 0) -> str:
    """LIL1,SCREEN,<nom du CSV>,SCREEN,SEED:…,B:lipinski[max_violations=1|f.mw=~500]

    Chaque bloc est écrit avec son type, ses réglages (`clé=valeur`), les grandeurs cochées (`m.clé`) et les bornes
    actives (`f.clé=min~max`). Relire le code reconstruit exactement la même chaîne.
    """
    parts = [TAG, "SCREEN", (csv_name or "entree").replace(",", "_"), "SCREEN", f"SEED:{int(seed)}"]
    for b in blocks:
        bits: List[str] = []
        for k in sorted(b.get("params") or {}):
            v = (b["params"])[k]
            if v in ("", None):
                continue
            bits.append(f"{k}={_screen_value(v)}")
        for k in sorted(b.get("metrics") or []):
            bits.append(f"m.{k}")
        for k in sorted(b.get("filters") or {}):
            f = (b["filters"])[k]
            if not f.get("on"):
                continue
            lo = "" if f.get("min") is None else f"{float(f['min']):g}"
            hi = "" if f.get("max") is None else f"{float(f['max']):g}"
            bits.append(f"f.{k}={lo}~{hi}")
        parts.append("B:" + b["kind"] + (f"[{'|'.join(bits)}]" if bits else ""))
    return ",".join(parts)


def decode_screen(t: List[str]) -> Dict:
    """Reconstruit la chaîne de blocs : params, grandeurs cochées et bornes actives."""
    blocks: List[Dict] = []
    seed = 0
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        if k.upper() == "SEED":
            seed = int(v)
        elif k.upper() == "B":
            kind, _, rest = v.partition("[")
            block: Dict = {"kind": kind, "params": {}, "metrics": [], "filters": {}}
            for item in rest.rstrip("]").split("|"):
                if not item:
                    continue
                if item.startswith("m."):
                    block["metrics"].append(item[2:])
                elif item.startswith("f."):
                    key, _, bounds = item[2:].partition("=")
                    lo, _, hi = bounds.partition("~")
                    block["filters"][key] = {"on": True,
                                             "min": float(lo) if lo else None,
                                             "max": float(hi) if hi else None}
                else:
                    a, _, b = item.partition("=")
                    if a:
                        block["params"][a] = _unescape(b)
            blocks.append(block)
    return {"engine": "SCREEN", "task": "screen", "level": t[2], "csv": t[2], "blocks": blocks, "seed": seed,
            "xyz": ""}


# ------------------------------------------------------------ docking (AutoDock Vina)
MODE_TAG = {"simple": "DOCK", "detail": "DOCKX", "multi": "MULTI", "metal": "METAL", "redock": "REDOCK",
            "metal_simple": "MET", "metal_detail": "METX", "metal_multi": "METMULTI", "metal_redock": "METREDOCK"}
TAG_MODE = {v: k for k, v in MODE_TAG.items()}


def encode_dock(p: Dict) -> str:
    """LIL1,VINA,<cibles séparées par ;>,<MODE>,EXH:8,NP:9,BOX:20,SEED:…,PH:7.4,SC:vina[,CTR:x;y;z][,WAT:1][,MET:ZN;MG][,CH:A;B][,LIG:STI],XYZ:…
    Exemple : LIL1,VINA,1IEP,DOCK,EXH:8,NP:9,BOX:20,SEED:1234567890,PH:7.4,SC:vina,XYZ:3fa9c1d0"""
    o = p["options"]
    engine = "SMINA" if str(p.get("mode", "")).startswith("metal_") else "VINA"
    parts = [TAG, engine, ";".join(p["targets"]), MODE_TAG.get(p["mode"], "DOCK"), f"EXH:{o.get('exhaustiveness', 8)}",
             f"NP:{o.get('n_poses', 9)}", f"BOX:{o.get('box', 20):g}", f"SEED:{o.get('seed', 0)}", f"PH:{o.get('ph', 7.4):g}",
             f"SC:{o.get('scoring', 'vina')}", f"ER:{o.get('energy_range', 3)}"]
    if o.get("center"):
        parts.append("CTR:" + ";".join(f"{x:g}" for x in o["center"]))
    if o.get("keep_water"):
        parts.append("WAT:1")
    if o.get("metals"):
        parts.append("MET:" + ";".join(o["metals"]))
    if o.get("chains"):
        parts.append("CH:" + ";".join(o["chains"]))
    if o.get("ligand_resn"):
        parts.append("LIG:" + o["ligand_resn"])
    for key, tag in (("keep_cofactors", "COF"), ("keep_file_hydrogens", "FH"), ("add_missing_atoms", "ADD"),
                     ("rebuild_loops", "LOOP")):
        if o.get(key):
            parts.append(f"{tag}:1")
    if engine == "SMINA":                              # terme de coordination métallique : il change le résultat
        parts.append(f"MT:{_b(o.get('metal_term', True))}")
        if o.get("metal_term", True):
            parts.append(f"MW:{float(o.get('metal_weight', -0.5)):g}")
            parts.append(f"MO:{float(o.get('metal_offset', -0.85)):g}")
            parts.append(f"MD:{float(o.get('metal_width', 0.4)):g}")
    if o.get("altloc") and o["altloc"] != "A":
        parts.append("ALT:" + str(o["altloc"]))
    if o.get("drop_residues"):
        parts.append("DROP:" + ";".join(o["drop_residues"]))
    if o.get("flexible_residues"):
        parts.append("FLEX:" + ";".join(o["flexible_residues"]))
    if p.get("xyz"):
        parts.append("XYZ:" + p["xyz"])
    return ",".join(parts)


def decode_dock(t: List[str]) -> Dict:
    o: Dict = {"exhaustiveness": 8, "n_poses": 9, "box": 20.0, "seed": 0, "ph": 7.4, "scoring": "vina", "energy_range": 3,
               "keep_water": False, "metals": [], "chains": [], "ligand_resn": "", "center": None,
               "keep_cofactors": False, "keep_file_hydrogens": False, "add_missing_atoms": True,
               "rebuild_loops": False, "altloc": "A", "drop_residues": [], "flexible_residues": [],
               "metal_term": True, "metal_weight": -0.5, "metal_offset": -0.85, "metal_width": 0.4}
    xyz = ""
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        k = k.upper()
        if k == "EXH":
            o["exhaustiveness"] = int(v)
        elif k == "NP":
            o["n_poses"] = int(v)
        elif k == "BOX":
            o["box"] = float(v)
        elif k == "SEED":
            o["seed"] = int(v)
        elif k == "PH":
            o["ph"] = float(v)
        elif k == "SC":
            o["scoring"] = v
        elif k == "ER":
            o["energy_range"] = int(v)
        elif k == "CTR":
            o["center"] = [float(x) for x in v.split(";")]
        elif k == "WAT":
            o["keep_water"] = v == "1"
        elif k == "MET":
            o["metals"] = v.split(";")
        elif k == "CH":
            o["chains"] = v.split(";")
        elif k == "LIG":
            o["ligand_resn"] = v
        elif k == "COF":
            o["keep_cofactors"] = v == "1"
        elif k == "FH":
            o["keep_file_hydrogens"] = v == "1"
        elif k == "ADD":
            o["add_missing_atoms"] = v == "1"
        elif k == "LOOP":
            o["rebuild_loops"] = v == "1"
        elif k == "ALT":
            o["altloc"] = v
        elif k == "DROP":
            o["drop_residues"] = v.split(";")
        elif k == "FLEX":
            o["flexible_residues"] = v.split(";")
        elif k == "MT":
            o["metal_term"] = v == "1"
        elif k == "MW":
            o["metal_weight"] = float(v)
        elif k == "MO":
            o["metal_offset"] = float(v)
        elif k == "MD":
            o["metal_width"] = float(v)
        elif k == "XYZ":
            xyz = v
    return {"engine": t[1].upper(), "targets": t[2].split(";"), "mode": TAG_MODE.get(t[3].upper(), "simple"),
            "dock_options": o, "xyz": xyz, "task": "dock", "level": t[2]}
