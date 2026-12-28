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


def _tr(s: str) -> str:
    """Traduit un message destiné à l'utilisateur, sans toucher aux codes eux-mêmes."""
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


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
    if sc and "neb" in sc:
        # UNE BANDE ÉLASTIQUE N'EST PAS UN SCAN, ET N'A PAS DE PAIRE D'ATOMES.
        #
        # Son descripteur passait par le champ réservé au scan, où l'encodeur cherchait aussitôt
        # « pair » : le code levait une KeyError et le calcul ne partait pas du tout. Ce que la
        # bande a à transmettre est d'une autre nature — le nombre d'images, les cycles, la
        # raideur du ressort, l'image grimpante, et l'empreinte de la structure d'arrivée, sans
        # laquelle le chemin n'est pas reproductible puisqu'il relie DEUX structures.
        nb = sc["neb"]
        parts.append("NEB:%d-%d-%.3f-%s" % (int(nb.get("images", 11)), int(nb.get("maxcyc", 100)),
                                            float(nb.get("ressort", 1.0)),
                                            _b(nb.get("grimpante"))))
        if nb.get("produit"):
            parts.append("PROD:%s" % nb["produit"])
    elif sc:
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
    # UN CODE SE COLLE DEPUIS UNE PHRASE, ET RAMÈNE SA PONCTUATION.
    #
    # Copié depuis un article, un courriel ou un journal, il arrive souvent suivi du point ou de la
    # parenthèse qui fermait la phrase : « …,XYZ:fda33be8.) ». Ces caractères ne peuvent appartenir
    # à aucun champ. Les garder faisait échouer la comparaison d'empreinte sans rien expliquer : le
    # code semblait accepté, et l'avertissement de géométrie différente tombait à tort. On les ôte
    # donc, et on ne touche à rien d'autre : un code réellement abîmé doit toujours être refusé.
    code = str(code or "").strip()
    while code and code[-1] in ".,;:)]}>\u00bb\u201d\"'":
        code = code[:-1].rstrip()
    while code and code[0] in "([{<\u00ab\u201c\"'":
        code = code[1:].lstrip()
    t = [x.strip() for x in code.strip().split(",") if x.strip()]
    if len(t) < 4 or t[0] != TAG:
        raise ValueError(_tr("Code de calcul invalide (il doit commencer par LIL1,MOTEUR,NIVEAU,TÂCHE)"))
    if t[1].upper() == "VINA":
        return decode_dock(t)
    if t[1].upper() == "SMINA":
        return decode_dock(t)
    if t[1].upper() == "MD":
        return decode_md(t)
    if t[1].upper() == "QTAIMMM":
        return decode_qtaimmm(t)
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
        elif k == "NEB":
            # images-cycles-ressort-grimpante
            m = v.split("-")
            sc["neb"] = {"images": int(m[0]), "maxcyc": int(m[1]), "ressort": float(m[2]),
                         "grimpante": (len(m) > 3 and m[3] == "1")}
        elif k == "PROD":
            sc.setdefault("neb", {})["produit"] = v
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
#: Les réglages de MD qui changent le résultat, sous la forme clé:valeur.
#:
#: CETTE LISTE DOIT COUVRIR TOUT CE QUI CHANGE LE RÉSULTAT. Douze réglages y manquaient — la forme de
#: la boîte, la répartition de la masse des hydrogènes, le départ en douceur, l'eau et les cofacteurs
#: conservés, les contraintes supplémentaires, les réglages d'analyse — et un code incomplet est pire
#: qu'une absence de code : il donne l'assurance d'une reproductibilité qu'il ne garantit pas.
#: `tests/test_lot53.py` dérive la liste des champs de `MdSettings` moins `SANS_EFFET` et vérifie
#: qu'aucun ne manque, de sorte qu'un réglage ajouté plus tard et oublié ici fait échouer la suite.
# L'ÉTAPE FAIT PARTIE DU CODE.
#
# Elle n'y figurait pas : une dynamique conduite pas à pas inscrit un résultat par étape, et les
# codes de deux étapes d'un même calcul ne différaient par rien — même tâche, mêmes réglages. On ne
# pouvait donc pas dire, d'un code trouvé dans un cahier ou un article, s'il décrivait la production
# ou la minimisation, alors que c'est la première chose à savoir pour le refaire.
MD_KEYS = [("task", "TASK", str), ("stage", "STAGE", str), ("pdb", "PDB", str),
           ("ligand_sdf", "LIG", str),
           ("ligand_from_editor", "LED", bool), ("ph", "PH", float),
           ("keep_water", "KWAT", bool), ("keep_cofactors", "KCOF", bool),
           ("protein_ff", "FF", str), ("water_model", "WAT", str), ("ligand_ff", "LFF", str),
           ("box_padding", "PAD", float), ("box_shape", "SHAPE", str),
           ("ion_concentration", "ION", float), ("integrator", "INT", str),
           ("timestep_fs", "DT", float), ("temperature", "T", float), ("friction", "GAM", float),
           ("pressure_bar", "P", float), ("constraints", "CONS", str),
           ("nonbonded_cutoff", "CUT", float),
           ("hydrogen_mass_repartition", "HMR", bool), ("soft_start", "SOFT", bool),
           ("minimize_steps", "MIN", int), ("nvt_ps", "NVT", float), ("npt_ps", "NPT", float),
           ("production_ns", "PROD", float), ("seed", "SEED", int),
           ("contact_nm", "CNM", float), ("hbond_occupancy", "HBO", float),
           ("skip_ns", "SKIP", float),
           ("smd_group1", "G1", str), ("smd_group2", "G2", str), ("smd_velocity", "V", float),
           ("smd_spring", "KS", float), ("smd_distance", "D", float), ("smd_repeats", "REP", int),
           ("us_min", "USLO", float), ("us_max", "USHI", float), ("us_windows", "USN", int),
           ("us_spring", "USK", float), ("us_equil_ps", "USEQ", float), ("us_prod_ps", "USPR", float),
           ("us_from_smd", "USSMD", bool),
           ("wham_bins", "BINS", int), ("wham_tolerance", "WTOL", float),
           # Les contraintes supplémentaires sont une LISTE de quadruplets (i, j, k, d₀) : elles ont
           # leur propre encodage, « RES:i-j=k@d;i-j=k@d ». Sans elles, deux calculs portant le même
           # code pouvaient tirer sur des atomes différents.
           ("extra_restraints", "RES", "restraints"),
           # LES RÉSIDUS RETIRÉS CHANGENT LE SYSTÈME SIMULÉ : les omettre rendrait le code menteur.
           # Deux calculs de même code doivent décrire le même système, cofacteur retiré compris.
           ("residus_retires", "DEL", "residus")]


def _enc_restraints(v) -> str:
    """(i, j, k, d₀) → « i-j=k@d », séparés par des points-virgules."""
    bouts = []
    for r in (v or []):
        try:
            i, j, k, d = r
        except (TypeError, ValueError):
            continue
        bouts.append("%d-%d=%g@%g" % (int(i), int(j), float(k), float(d)))
    return ";".join(bouts)


def _dec_restraints(s: str):
    out = []
    for bout in str(s).split(";"):
        bout = bout.strip()
        if not bout:
            continue
        try:
            paire, reste = bout.split("=", 1)
            i, j = paire.split("-", 1)
            k, d = reste.split("@", 1)
            out.append((int(i), int(j), float(k), float(d)))
        except (ValueError, IndexError):
            continue                   # un bout illisible ne doit pas perdre les autres
    return out


def encode_md(o: Dict) -> str:
    """LIL1,MD,<tâche>,MD,TASK:smd,T:310.00,DT:2.00,… — tout ce qui change le résultat d'une simulation."""
    parts = [TAG, "MD", str(o.get("task", "md")).upper(), "MD"]
    for key, tag, typ in MD_KEYS:
        if key not in o or o[key] is None:
            continue
        v = o[key]
        if typ == "restraints":
            s = _enc_restraints(v)
            if s:                                  # une liste vide n'encombre pas le code
                parts.append(f"{tag}:{s}")
            continue
        if typ == "residus":
            # Les clés sont « chaîne:nom:numéro ». Le double-point sépare déjà le tag de sa valeur
            # et la virgule sépare les champs du code : on remplace donc l'un par un point, et on
            # sépare les résidus par un point-virgule, comme le fait déjà la liste des contraintes.
            s = ";".join(str(x).replace(":", ".") for x in (v or []) if str(x).strip())
            if s:
                parts.append(f"{tag}:{s}")
            continue
        # LES BOOLÉENS SONT ÉCRITS MÊME QUAND ILS SONT FAUX. Les sauter — ce que faisait le test
        # `in ("", None)` étendu aux valeurs fausses — rendait « eau non conservée » et « réglage
        # absent du code » indistinguables, donc le code ne disait plus ce qui avait été fait.
        if typ is bool:
            parts.append(f"{tag}:{_b(v)}")
            continue
        if v == "":
            continue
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
        if typ == "restraints":
            o[key] = _dec_restraints(v)
        elif typ == "residus":
            o[key] = [m.replace(".", ":") for m in v.split(";") if m.strip()]
        elif typ is bool:
            o[key] = v == "1"
        elif typ is str:
            o[key] = v.replace("~", " ")
        else:
            try:
                o[key] = typ(v)
            except (TypeError, ValueError):
                pass                   # valeur abîmée : on garde le défaut plutôt que de planter
    # L'étape est remontée au premier niveau, à côté de la tâche : c'est ce qu'on lit en premier
    # d'un code de dynamique, et la laisser enfouie dans les options reviendrait à ne pas l'avoir.
    return {"engine": "MD", "task": str(o.get("task", t[2].lower())).lower(), "level": t[2],
            "stage": str(o.get("stage", "")).lower(), "md_options": o,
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


# ------------------------------------------------------------ dock QTAIM/MM (campagne)
#: Les réglages d'une campagne QTAIM/MM qui changent le résultat.
#:
#: CETTE CAMPAGNE N'AVAIT AUCUN CODE. C'était la plus coûteuse de Lilian — conformères, docking,
#: découpe de la région QM, topologie de la densité, figures — et la seule dont on ne pouvait rien
#: refaire. Pire : elle ne passait AUCUNE graine à Vina, qui est stochastique, de sorte que deux
#: exécutions des mêmes réglages donnaient des poses différentes et que l'analyse QTAIM portait sur
#: une pose impossible à retrouver.
#:
#: `tests/test_lot53.py` dérive la liste des champs de `Settings` et vérifie qu'aucun ne manque ici.
QTAIMMM_KEYS = [
    # molécules et conformères
    ("source", "SRC", str), ("csv_path", "CSV", str), ("smiles_column", "COL", str),
    ("gen_conformers", "GC", bool), ("n_conf", "NC", int), ("conf_rms", "CRMS", float),
    ("conf_seed", "CSEED", int), ("boltzmann", "BZ", bool), ("temperature", "T", float),
    # docking
    ("engine", "ENG", str), ("pdb", "PDB", str), ("keep", "KEEP", "liste"),
    ("center", "CTR", "triplet"), ("box", "BOX", float), ("exhaustiveness", "EXH", int),
    ("n_poses", "NP", int), ("ph", "PH", float), ("seed", "SEED", int),
    ("dedup_rmsd", "DRMS", float),
    # région QM
    ("qm_level", "QM", str), ("mm_forcefield", "MM", str), ("qm_radius", "RAD", float),
    ("whole_sidechains", "SC", bool), ("qm_components", "QMC", "liste"), ("qm_mode", "QMODE", str),
    ("charge", "CHG", int), ("multiplicity", "MULT", int),
    # figures
    ("fig_dpi", "DPI", int), ("graph_options", "GOPT", "options"),
    ("graph_plane", "PLANE", "plan"), ("fig_opts", "FOPT", "figures"),
    # tableau
    ("columns", "COLS", "liste"),
]

#: Réglages qui ne changent AUCUN résultat : où écrire, et avec combien de cœurs.
QTAIMMM_SANS_EFFET = ("out_dir", "n_threads")


def _enc_liste(v) -> str:
    return ";".join(_escape(str(x)) for x in (v or []))


def _dec_liste(s: str) -> List[str]:
    return [_unescape(x) for x in str(s).split(";") if x]


def _enc_options(v) -> str:
    """Un dictionnaire de cases à cocher : « clé=0;clé=1 », trié pour que le code soit stable."""
    return ";".join("%s=%s" % (_escape(k), _b(x)) for k, x in sorted((v or {}).items()))


def _dec_options(s: str) -> Dict:
    out = {}
    for bout in str(s).split(";"):
        if "=" in bout:
            k, _, x = bout.partition("=")
            out[_unescape(k)] = x == "1"
    return out


def _enc_figures(v) -> str:
    """Les réglages de CHAQUE figure : « figure[clé=valeur|clé=valeur]figure[…] ».

    Ils changent ce que la figure MONTRE — les bornes d'une carte, le seuil d'un graphe en bâtons,
    les bornes d'un diagramme NCI — donc ce qu'on en conclut. Une figure refaite avec d'autres
    bornes et le même code dirait deux choses différentes sous la même référence.
    """
    bouts = []
    for figure, reglages in sorted((v or {}).items()):
        if not reglages:
            continue
        dedans = "|".join("%s=%s" % (_escape(k), _enc_val(x))
                          for k, x in sorted(reglages.items()))
        bouts.append("%s[%s]" % (_escape(figure), dedans))
    return "".join(bouts)


def _enc_val(x) -> str:
    if isinstance(x, bool):
        return _b(x)
    if isinstance(x, float):
        return "%g" % x
    return _escape(str(x))


def _types_figures() -> Dict[str, Dict[str, str]]:
    """Le type attendu de chaque réglage, par figure. Vide si la table n'est pas chargeable.

    Le code ne porte que des caractères : « 0 » peut être le nombre zéro ou le booléen faux, et
    seule la table sait lequel. Sans cette relecture, un réglage booléen revenait en entier et
    `options_figure` le laissait tel quel — ce qui marche par hasard pour une case à cocher, mais
    fait mentir une comparaison entre le code écrit et le code relu.
    """
    try:
        from lilian.dock.qtaimmm_figs import OPTIONS_FIGURES
    except Exception:
        return {}
    return {figure: {o[0]: o[3] for o in spec} for figure, spec in OPTIONS_FIGURES.items()}


def _dec_figures(s: str) -> Dict:
    types = _types_figures()
    out: Dict[str, Dict] = {}
    reste = str(s)
    while "[" in reste and "]" in reste:
        figure, _, apres = reste.partition("[")
        dedans, _, reste = apres.partition("]")
        nom = _unescape(figure)
        attendu = types.get(nom, {})
        reglages = {}
        for bout in dedans.split("|"):
            if "=" not in bout:
                continue
            k, _, v = bout.partition("=")
            cle = _unescape(k)
            brut = _unescape(v)
            typ = attendu.get(cle)
            if typ == "bool":
                reglages[cle] = brut == "1"
            elif typ == "int":
                try:
                    reglages[cle] = int(float(brut))
                except ValueError:
                    reglages[cle] = _dec_val(brut)
            elif typ == "float":
                try:
                    reglages[cle] = float(brut)
                except ValueError:
                    reglages[cle] = _dec_val(brut)
            elif typ == "choix":
                reglages[cle] = brut
            else:
                reglages[cle] = _dec_val(brut)
        if nom:
            out[nom] = reglages
    return out


def _dec_val(v: str):
    """Rend un nombre quand c'en est un, sinon le texte. Les booléens sont relus par la table des
    réglages, qui seule connaît le type attendu."""
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _enc_plan(v) -> str:
    """Le plan de projection choisi à la main : origine et deux vecteurs, six décimales.

    Sans lui, refaire une figure sous « le plan qui étale le plus » ne redonne pas l'angle sous
    lequel on avait vu quelque chose — et c'est précisément pour cela qu'on l'avait choisi.
    """
    if not v:
        return ""
    try:
        import numpy as _np
        bouts = []
        for cle in ("origin", "u", "v"):
            a = _np.asarray(v[cle], float).ravel()
            bouts.append(";".join("%.6f" % float(x) for x in a[:3]))
        return "|".join(bouts)
    except Exception:
        return ""


def _dec_plan(s: str) -> Optional[Dict]:
    if not s:
        return None
    try:
        import numpy as _np
        o, u, vv = (x.split(";") for x in str(s).split("|"))
        plan = {"origin": _np.array([float(x) for x in o]),
                "u": _np.array([float(x) for x in u]),
                "v": _np.array([float(x) for x in vv])}
        plan["n"] = _np.cross(plan["u"], plan["v"])
        return plan
    except Exception:
        return None


def encode_qtaimmm(s) -> str:
    """LIL1,QTAIMMM,<niveau QM>,CAMP,… — tout ce qui change le résultat d'une campagne QTAIM/MM.

    `s` est un `Settings` de `lilian.dock.qtaimmm`, ou son dictionnaire.
    """
    o = s if isinstance(s, dict) else dict(getattr(s, "__dict__", {}))
    parts = [TAG, "QTAIMMM", str(o.get("qm_level", "gfn2")), "CAMP"]
    for key, tag, typ in QTAIMMM_KEYS:
        if key not in o or o[key] is None:
            continue
        v = o[key]
        if typ is bool:
            parts.append(f"{tag}:{_b(v)}")
        elif typ == "liste":
            s2 = _enc_liste(v)
            if s2:
                parts.append(f"{tag}:{s2}")
        elif typ == "options":
            s2 = _enc_options(v)
            if s2:
                parts.append(f"{tag}:{s2}")
        elif typ == "figures":
            s2 = _enc_figures(v)
            if s2:
                parts.append(f"{tag}:{s2}")
        elif typ == "plan":
            s2 = _enc_plan(v)
            if s2:
                parts.append(f"{tag}:{s2}")
        elif typ == "triplet":
            parts.append(f"{tag}:" + ";".join("%g" % float(x) for x in v))
        elif v == "":
            continue
        elif typ is float:
            parts.append(f"{tag}:{float(v):g}")
        elif typ is int:
            parts.append(f"{tag}:{int(v)}")
        else:
            val = str(v)
            if tag in ("PDB", "CSV"):
                val = Path(val).name                # le chemin complet ne regarde personne
            parts.append(f"{tag}:{_escape(val)}")
    return ",".join(parts)


def decode_qtaimmm(t: List[str]) -> Dict:
    """Rend un dictionnaire de réglages, prêt à être posé sur un `Settings`."""
    by_tag = {tag: (key, typ) for key, tag, typ in QTAIMMM_KEYS}
    o: Dict = {}
    for tok in t[4:]:
        k, _, v = tok.partition(":")
        if k.upper() not in by_tag:
            continue
        key, typ = by_tag[k.upper()]
        if typ is bool:
            o[key] = v == "1"
        elif typ == "liste":
            o[key] = _dec_liste(v)
        elif typ == "options":
            o[key] = _dec_options(v)
        elif typ == "figures":
            o[key] = _dec_figures(v)
        elif typ == "plan":
            o[key] = _dec_plan(v)
        elif typ == "triplet":
            try:
                o[key] = tuple(float(x) for x in v.split(";"))
            except ValueError:
                pass
        elif typ is str:
            o[key] = _unescape(v)
        else:
            try:
                o[key] = typ(v)
            except (TypeError, ValueError):
                pass
    o.setdefault("qm_level", t[2])
    return {"engine": "QTAIMMM", "task": "camp", "level": t[2], "qtaimmm": o, "xyz": ""}
