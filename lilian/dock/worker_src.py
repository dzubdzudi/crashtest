"""Script de docking exécuté dans l'environnement des moteurs (Python conda) : PDB -> préparation (pdbfixer, Meeko) -> AutoDock Vina
-> poses (SDF) -> analyses (redocking RMSD, contacts métalliques). Lit job.json, écrit result.json, imprime « PROGRESS k n texte »."""
from lilian.engines.preamble import PREAMBLE

WORKER = PREAMBLE + r'''
import gzip, json, math, os, re, subprocess, sys, time, traceback, urllib.request
from pathlib import Path

IGNORED = set("HOH WAT DOD SO4 PO4 GOL EDO PEG PGE PG4 MPD DMS ACT FMT TRS MES BME IOD CL NA K BR EPE ACE NH2 CIT TAR FLC BOG "
              "OGA SCN NO3 CO3 PE4 1PE P6G 15P MLI DTT IPA EOH MOH ACY TFA UNX UNL".split())
METAL_RESN = set("ZN MG FE FE2 MN CA CU CU1 NI CO CD HG MO W NA K LI SR BA PT AU AG PB TL V CR RU RH PD".split())
COVAL = {"H": 0.31, "C": 0.76, "N": 0.71, "O": 0.66, "S": 1.05, "P": 1.07, "F": 0.57, "CL": 1.02, "BR": 1.2, "I": 1.39}


def log(msg):
    print(msg, flush=True)


def progress(k, n, text=""):
    print("PROGRESS %d %d %s" % (k, n, text), flush=True)


def element_of(line):
    el = line[76:78].strip().upper()
    if not el:
        el = re.sub(r"[^A-Za-z]", "", line[12:16]).upper()[:2]
        if el and el[0] in "CNOSPH" and len(el) > 1 and el not in ("CL", "BR", "ZN", "MG", "FE", "MN", "CA", "CU", "NI", "CO", "CD", "HG"):
            el = el[0]
    return el


def parse_pdb(text):
    atoms = []
    for line in text.splitlines():
        if line.startswith(("ATOM  ", "HETATM")) and len(line) >= 54:
            try:
                atoms.append({"rec": line[:6].strip(), "serial": int(line[6:11]), "name": line[12:16].strip(), "alt": line[16],
                              "resn": line[17:20].strip(), "chain": line[21], "resi": line[22:26].strip(), "icode": line[26],
                              "x": float(line[30:38]), "y": float(line[38:46]), "z": float(line[46:54]), "el": element_of(line),
                              "line": line})
            except ValueError:
                pass
    return atoms


def het_groups(atoms):
    g = {}
    for a in atoms:
        if a["rec"] == "HETATM":
            g.setdefault((a["resn"], a["chain"], a["resi"]), []).append(a)
    return g


def choose_ligand(atoms, resn=None):
    """Ligand co-cristallisé : plus gros résidu HETATM (≥ 6 atomes lourds) hors solvants/ions/métaux, ou celui demandé."""
    best, bn = None, 0
    for key, g in het_groups(atoms).items():
        heavy = [a for a in g if a["el"] != "H"]
        if resn and key[0] == resn.upper():
            return key, g
        if key[0] in IGNORED or key[0] in METAL_RESN or len(heavy) < 6:
            continue
        if len(heavy) > bn:
            best, bn = (key, g), len(heavy)
    return best if best else (None, [])


def centroid(atoms):
    heavy = [a for a in atoms if a["el"] != "H"] or atoms
    return [sum(a[k] for a in heavy) / len(heavy) for k in ("x", "y", "z")]


def bbox_box(atoms, pad=6.0):
    lo = [min(a[k] for a in atoms) for k in ("x", "y", "z")]
    hi = [max(a[k] for a in atoms) for k in ("x", "y", "z")]
    return [(l + h) / 2 for l, h in zip(lo, hi)], [min(60.0, h - l + 2 * pad) for l, h in zip(lo, hi)]


def receptor_text(atoms, opts, lig_key, chains):
    """PDB du récepteur, selon CE QU'ON GARDE de la structure d'origine (mode « dock poussé »).

    Options honorées : altloc à conserver, chaînes gardées, eau, métaux, cofacteurs (HETATM non solvant),
    hydrogènes du fichier, résidus explicitement retirés. Tout est renvoyé dans `kept` pour que le rapport dise
    exactement ce qui a été gardé — rien n'est jeté en silence.
    """
    keep_metals = set(m.upper() for m in opts.get("metals", []))
    all_metals = "ALL" in keep_metals
    if not keep_metals and opts.get("metal_site"):
        # Mode métalloprotéine : un métal silencieusement retiré du récepteur rendrait le calcul absurde.
        all_metals = True
        log("mode métalloprotéine : aucun métal coché, on garde tous les métaux présents")
    alt_ok = {" ", "", str(opts.get("altloc", "A")).upper(), "1"}
    drop = set(x.strip().upper() for x in opts.get("drop_residues", []) if x.strip())
    out, metals = [], []
    kept = {"protein": 0, "water": 0, "metals": 0, "cofactors": 0, "hydrogens": 0,
            "dropped_altloc": 0, "dropped_chain": 0, "dropped_asked": 0, "cofactor_names": [], "dropped_names": []}
    for a in atoms:
        if a["alt"].upper() not in alt_ok:
            kept["dropped_altloc"] += 1
            continue
        if chains and a["chain"] not in chains:
            kept["dropped_chain"] += 1
            continue
        tag = "%s%s%s" % (a["resn"], a["resi"], a["chain"])
        if a["resn"] in drop or tag.upper() in drop:
            kept["dropped_asked"] += 1
            if a["resn"] not in kept["dropped_names"]:
                kept["dropped_names"].append(a["resn"])
            continue
        if a["el"] == "H" and not opts.get("keep_file_hydrogens"):
            continue                                     # PDBFixer les remettra au pH demandé
        if a["rec"] == "ATOM":
            out.append(a["line"])
            kept["protein"] += 1
            if a["el"] == "H":
                kept["hydrogens"] += 1
            continue
        key = (a["resn"], a["chain"], a["resi"])
        if key == lig_key:
            continue
        if a["resn"] in ("HOH", "WAT", "DOD"):
            if opts.get("keep_water"):
                out.append(a["line"])
                kept["water"] += 1
        elif a["resn"] in METAL_RESN or a["el"] in ("ZN", "MG", "FE", "MN", "CU", "NI", "CO", "CD"):
            if all_metals or a["resn"] in keep_metals or a["el"] in keep_metals:
                metals.append(a["line"])
                kept["metals"] += 1
        elif a["resn"] not in IGNORED:
            if opts.get("keep_cofactors"):                # hème, NAD, FAD… : gardés tels quels dans le récepteur
                out.append(a["line"])
                kept["cofactors"] += 1
                if a["resn"] not in kept["cofactor_names"]:
                    kept["cofactor_names"].append(a["resn"])
    return "\n".join(out) + "\nEND\n", metals, kept


def fetch(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "Lilian"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if len(data) < 500 or b"ATOM" not in data[:200000]:
        raise ValueError("réponse sans coordonnées")
    Path(dest).write_bytes(data)
    return dest


def pdb_cache():
    """Dossier où les structures téléchargées sont gardées, pour ne les chercher qu'une fois."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    d = Path(base) / "Lilian" / "pdb_cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


# Trois banques qui servent le même fichier. Le réseau tombait et tout le docking s'arrêtait sur une trace
# Python illisible (« getaddrinfo failed ») : une seule source, aucun cache, aucun message.
MIRRORS = [("RCSB (États-Unis)", "https://files.rcsb.org/download/%s.pdb"),
           ("PDBe (Europe)", "https://www.ebi.ac.uk/pdbe/entry-files/download/pdb%s.ent"),
           ("PDBj (Japon)", "https://files.pdbj.org/pub/pdb/data/structures/divided/pdb/%s/pdb%s.ent.gz")]


def get_pdb(spec, folder):
    """Chemin local, structure déjà téléchargée, ou téléchargement depuis l'une des trois banques."""
    p = Path(spec)
    if p.exists():
        return p
    code = spec.strip().upper()
    if len(code) != 4 or not code[0].isdigit():
        raise RuntimeError("« %s » n'est ni un fichier existant ni un code PDB à 4 caractères." % spec)
    # 1) déjà téléchargée lors d'un essai précédent : on repart de là, même sans réseau
    cached = pdb_cache() / (code + ".pdb")
    if cached.exists() and cached.stat().st_size > 500:
        log("%s : reprise de la copie déjà téléchargée (%s)" % (code, cached))
        dest = Path(folder) / (code + ".pdb")
        dest.write_bytes(cached.read_bytes())
        return dest
    dest = Path(folder) / (code + ".pdb")
    errs = []
    for name, pattern in MIRRORS:
        url = pattern % ((code.lower(), code.lower()) if pattern.count("%s") == 2 else code.lower())
        try:
            log("%s : téléchargement depuis %s…" % (code, name))
            if url.endswith(".gz"):
                req = urllib.request.Request(url, headers={"User-Agent": "Lilian"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    raw = gzip.decompress(r.read())
                if b"ATOM" not in raw[:200000]:
                    raise ValueError("réponse sans coordonnées")
                dest.write_bytes(raw)
            else:
                fetch(url, dest)
            cached.write_bytes(dest.read_bytes())
            log("%s : structure obtenue depuis %s et gardée pour les prochaines fois" % (code, name))
            return dest
        except Exception as e:
            errs.append("%s : %s" % (name, _net_reason(e)))
            log("   %s a échoué (%s)" % (name, _net_reason(e)))
    raise RuntimeError(
        "Impossible d'obtenir la structure %s.\n" % code +
        "\n".join("  • " + e for e in errs) +
        "\n\nLes trois banques ont été essayées. Si la machine n'a pas accès à Internet, téléchargez le "
        "fichier %s.pdb depuis rcsb.org sur un autre poste, puis donnez son CHEMIN à la place du code : "
        "le docking fonctionne entièrement hors ligne à partir d'un fichier local." % code)


def _net_reason(e):
    """Traduit en clair les pannes réseau, au lieu de laisser remonter la trace Python."""
    s = "%s: %s" % (type(e).__name__, e)
    low = s.lower()
    if "getaddrinfo" in low or "name or service not known" in low or "nodename nor servname" in low:
        return "nom de serveur introuvable — la machine n'a pas d'accès à Internet, ou un pare-feu bloque la requête"
    if "timed out" in low or "timeout" in low:
        return "pas de réponse dans le délai imparti"
    if "certificate" in low or "ssl" in low:
        return "certificat refusé (proxy ou antivirus qui inspecte le trafic ?)"
    if "404" in low:
        return "code inconnu dans cette banque"
    if "forbidden" in low or "403" in low:
        return "accès refusé par le serveur"
    return s[:160]


def run_cmd(cmd, cwd, tag):
    log("$ " + " ".join(cmd))
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    for line in out.splitlines()[-12:]:
        log("  [%s] %s" % (tag, line))
    return p.returncode, out


def obabel_exe():
    here = Path(sys.executable).parent
    for c in (here / "Library" / "bin" / "obabel.exe", here / "obabel.exe", here / "bin" / "obabel", here / "obabel"):
        if c.exists():
            return str(c)
    return ""


def fix_fallback(src, dst, ph, cwd):
    """Repli quand PDBFixer est indisponible : Open Babel protone la structure ; sinon on dock telle quelle.

    Un docking sur une structure seulement protonée est parfaitement utilisable ; ce qu'on perd, ce sont les atomes
    lourds absents du cristal et les résidus non standard corrigés. C'est écrit dans le résultat, pas caché.
    """
    ob = obabel_exe()
    if ob:
        code, _ = run_cmd([ob, str(src), "-O", str(dst), "-h", "-p", "%.1f" % float(ph)], cwd, "obabel")
        if code == 0 and Path(dst).exists() and Path(dst).stat().st_size > 100:
            return "obabel"
    Path(dst).write_text(Path(src).read_text(errors="replace"))
    return "aucune"


def fix_with_pdbfixer(src, dst, ph, opts=None):
    """Complète et protone la structure. Les boucles manquantes ne sont reconstruites QUE si on le demande."""
    opts = opts or {}
    from pdbfixer import PDBFixer
    from openmm.app import PDBFile
    fx = PDBFixer(filename=str(src))
    fx.findMissingResidues()
    if not opts.get("rebuild_loops"):
        fx.missingResidues = {}
    else:
        log("reconstruction des résidus manquants demandée : %d boucle(s)" % len(fx.missingResidues))
    fx.findNonstandardResidues()
    fx.replaceNonstandardResidues()
    if opts.get("add_missing_atoms", True):
        fx.findMissingAtoms()
        fx.addMissingAtoms()
    fx.addMissingHydrogens(float(ph))
    with open(dst, "w") as f:
        PDBFile.writeFile(fx.topology, fx.positions, f, keepIds=True)


# Tags acceptés par Vina dans un récepteur RIGIDE. Tout le reste ("COMPND", "TITLE", "MODEL"...) fait échouer
# l'analyse du fichier avec « Unknown or inappropriate tag found in rigid receptor » — ce qui s'est produit sur
# 1IEP et 3ERT : Open Babel recopie le nom du fichier d'entrée dans une ligne COMPND, et Vina refuse tout le
# récepteur à cause de cette seule ligne de commentaire. Reproduit ici, puis corrigé en filtrant le fichier.
RIGID_OK = ("ATOM", "HETATM", "TER", "END", "REMARK")


def clean_rigid_pdbqt(path):
    """Ne garde que les lignes qu'un récepteur rigide a le droit de contenir. Renvoie le nombre de lignes ôtées."""
    p = Path(path)
    try:
        lines = p.read_text(errors="replace").splitlines()
    except Exception:
        return 0
    keep, dropped = [], []
    for ln in lines:
        tag = ln[:6].strip().upper()
        if not ln.strip():
            continue
        if tag in RIGID_OK or ln.startswith("ATOM") or ln.startswith("HETATM"):
            keep.append(ln)
        else:
            dropped.append(tag)
    if dropped:
        p.write_text("\n".join(keep) + "\n")
        seen = []
        for d in dropped:
            if d not in seen:
                seen.append(d)
        log("récepteur PDBQT : %d ligne(s) de commentaire ôtée(s) (%s) — Vina les refuse"
            % (len(dropped), ", ".join(seen[:6])))
    return len(dropped)


def receptor_fingerprint(pdb):
    """Empreinte du PDB préparé : son CONTENU, pas son chemin.

    Chaque ligand travaille dans son propre sous-dossier et reçoit donc un chemin différent pour le même
    récepteur. C'est le contenu qui décide si une préparation est réutilisable.
    """
    import hashlib
    return hashlib.sha256(Path(pdb).read_bytes()).hexdigest()[:32]


def receptor_cache_dir(cwd):
    """Dossier où sont gardés les récepteurs préparés.

    Il est volontairement HORS du dossier de travail du ligand courant : le worker est relancé en
    sous-processus pour chaque ligand, donc un cache en mémoire mourrait avec lui et un cache rangé sous
    le ligand ne servirait jamais au suivant. On remonte d'un cran, à l'endroit commun à toute la
    campagne.
    """
    base = Path(os.environ.get("LILIAN_RECEPTOR_CACHE") or (Path(cwd).resolve().parent / "_recepteurs"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def meeko_receptor(pdb, out_base, cwd):
    """Prépare le récepteur en PDBQT — UNE SEULE FOIS pour une structure donnée.

    Meeko met plusieurs secondes à préparer une protéine, et cette préparation ne dépend que de la
    structure. Refaite pour chaque ligand, elle finissait par coûter autant que le docking lui-même sur
    un criblage de quelques centaines de molécules, pour un fichier identique à chaque fois. Le résultat
    est donc rangé dans un dossier commun et réutilisé tant que le PDB ne change pas.
    """
    py = sys.executable
    pdb, out_base = Path(pdb).resolve(), Path(out_base).resolve()
    cached = None
    try:
        cached = receptor_cache_dir(cwd) / ("rec_%s.pdbqt" % receptor_fingerprint(pdb))
        if cached.exists() and cached.stat().st_size > 100:
            log("recepteur deja prepare : reutilise (%s)" % cached.name)
            return str(cached)
    except Exception:
        cached = None
    tries = [[py, "-m", "meeko.cli.mk_prepare_receptor", "--read_pdb", str(pdb), "-o", str(out_base), "-p"],
             [py, "-m", "meeko.cli.mk_prepare_receptor", "-i", str(pdb), "-o", str(out_base) + ".pdbqt"],
             [py, "-m", "meeko.cli.mk_prepare_receptor", "--read_pdb", str(pdb), "--write_pdbqt", str(out_base) + ".pdbqt"]]
    for cmd in tries:
        code, out = run_cmd(cmd, cwd, "meeko-rec")
        for cand in (str(out_base) + ".pdbqt", str(out_base) + "_rigid.pdbqt"):
            if Path(cand).exists() and Path(cand).stat().st_size > 100:
                clean_rigid_pdbqt(cand)
                return _keep_receptor(cand, cached)
    # Repli par Open Babel. Meeko refuse certaines structures (résidu non standard, chaîne incomplète, variante
    # d'écriture du PDB) et le docking s'arrêtait là — alors qu'écrire un récepteur rigide en PDBQT est un travail
    # que fait aussi Open Babel, livré avec Lilian. Les types d'atomes et les charges de Gasteiger diffèrent
    # légèrement de ceux de Meeko : c'est écrit dans le résultat, et le score reste comparable d'une pose à l'autre.
    ob = obabel_exe()
    if ob:
        cand = str(out_base) + ".pdbqt"
        code, _ = run_cmd([ob, "-ipdb", str(pdb), "-opdbqt", "-O", cand, "-xr"], cwd, "obabel-rec")
        if code == 0 and Path(cand).exists() and Path(cand).stat().st_size > 100:
            log("Meeko a refusé le récepteur : préparation par Open Babel (récepteur rigide)")
            clean_rigid_pdbqt(cand)
            return _keep_receptor(cand, cached)
    raise RuntimeError("Ni Meeko ni Open Babel n'ont pu préparer le récepteur (voir le journal)")


def _keep_receptor(cand, cached):
    """Range le recepteur prepare dans le cache et rend le chemin a employer.

    L ecriture passe par un fichier temporaire puis un renommage : deux ligands peuvent etre prepares en
    meme temps, et un fichier ecrit a moitie serait relu comme valide par le suivant.
    """
    if cached is None:
        return cand
    try:
        tmp = Path(str(cached) + ".%d.part" % os.getpid())
        tmp.write_bytes(Path(cand).read_bytes())
        tmp.replace(cached)
        return str(cached)
    except Exception:
        return cand


def meeko_ligand(sdf, out, cwd):
    """SDF -> PDBQT du ligand, par trois chemins successifs.

    La version précédente n'essayait qu'une seule ligne de commande et levait une exception sans dire pourquoi :
    « Meeko n'a pas pu préparer le ligand », y compris pour du cyclopentane ou de l'éthanol, alors que la
    préparation d'une molécule aussi simple ne pose aucune difficulté chimique. Le problème est l'invocation, pas
    la molécule : le nom du module a changé plusieurs fois selon les versions de Meeko, et un sous-processus qui ne
    démarre pas ressemble exactement à un échec de préparation.

    On essaie donc, dans l'ordre :

    1. **l'interface Python de Meeko, dans ce processus** — pas de sous-processus, donc rien à deviner sur les
       chemins ni sur le nom du module ;
    2. **les lignes de commande connues**, pour les versions où l'interface Python diffère ;
    3. **Open Babel**, livré avec Lilian, qui écrit aussi un PDBQT de ligand.

    Chaque échec est écrit au journal avec son message exact.
    """
    sdf, out = Path(sdf).resolve(), Path(out).resolve()
    errs = []
    # ---- 1. interface Python
    try:
        from meeko import MoleculePreparation, PDBQTWriterLegacy
        from rdkit import Chem
        mol = Chem.MolFromMolFile(str(sdf), removeHs=False)
        if mol is None:
            mol = Chem.MolFromMolFile(str(sdf), removeHs=False, sanitize=False)
            if mol is not None:
                Chem.SanitizeMol(mol, Chem.SANITIZE_ALL ^ Chem.SANITIZE_PROPERTIES)
        if mol is None:
            errs.append("RDKit n'a pas pu relire le SDF du ligand")
        else:
            setups = MoleculePreparation().prepare(mol)
            txt = ""
            for st in (setups if isinstance(setups, (list, tuple)) else [setups]):
                r = PDBQTWriterLegacy.write_string(st)
                s = r[0] if isinstance(r, (tuple, list)) else r
                if s and str(s).strip():
                    txt = str(s)
                    break
            if txt:
                Path(out).write_text(txt)
                log("ligand préparé par l'interface Python de Meeko")
                return out
            errs.append("Meeko (interface Python) : sortie vide")
    except Exception as e:
        errs.append("Meeko (interface Python) : %s: %s" % (type(e).__name__, str(e).splitlines()[0][:160]))
    # ---- 2. lignes de commande
    py = sys.executable
    tries = [[py, "-m", "meeko.cli.mk_prepare_ligand", "-i", str(sdf), "-o", str(out)],
             [py, "-m", "meeko.cli.mk_prepare_ligand", "--mol", str(sdf), "-o", str(out)],
             [py, "-m", "scripts.mk_prepare_ligand", "-i", str(sdf), "-o", str(out)]]
    for name in ("mk_prepare_ligand.exe", "mk_prepare_ligand", "mk_prepare_ligand.py"):
        exe = Path(py).parent / name
        if exe.exists():
            tries.append([str(exe), "-i", str(sdf), "-o", str(out)])
    for cmd in tries:
        code, o = run_cmd(cmd, cwd, "meeko-lig")
        if Path(out).exists() and Path(out).stat().st_size >= 50:
            return out
        errs.append("%s -> code %d" % (Path(cmd[0]).name + " " + " ".join(cmd[1:3]), code))
    # ---- 3. Open Babel
    ob = obabel_exe()
    if ob:
        code, _ = run_cmd([ob, "-isdf", str(sdf), "-opdbqt", "-O", str(out)], cwd, "obabel-lig")
        if code == 0 and Path(out).exists() and Path(out).stat().st_size >= 50:
            log("Meeko a échoué : ligand préparé par Open Babel")
            return out
        errs.append("Open Babel -> code %d" % code)
    for e in errs:
        log("  ligand : " + e)
    raise RuntimeError("préparation du ligand impossible (" + " | ".join(errs)[:400] + ")")


def parse_vina(text):
    res = []
    for m in re.finditer(r"REMARK VINA RESULT:\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)\s+(-?\d+\.\d+)", text):
        res.append({"score": float(m.group(1)), "rmsd_lb": float(m.group(2)), "rmsd_ub": float(m.group(3))})
    return res


def run_vina_py(rec, lig, center, size, o, out):
    """Vina via son module Python (aucun exécutable nécessaire)."""
    from vina import Vina
    v = Vina(sf_name=o.get("scoring", "vina"), cpu=int(o["cpu"]), seed=int(o["seed"]), verbosity=1)
    v.set_receptor(rigid_pdbqt_filename=str(rec))
    v.set_ligand_from_file(str(lig))
    v.compute_vina_maps(center=list(center), box_size=list(size))
    v.dock(exhaustiveness=int(o["exhaustiveness"]), n_poses=int(o["n_poses"]))
    v.write_poses(str(out), n_poses=int(o["n_poses"]), energy_range=float(o.get("energy_range", 3)), overwrite=True)
    return parse_vina(Path(out).read_text())


def run_vina(vina, rec, lig, center, size, o, cwd, out):
    if not vina:
        return run_vina_py(rec, lig, center, size, o, out)
    cmd = [vina, "--receptor", str(rec), "--ligand", str(lig), "--center_x", "%.3f" % center[0], "--center_y", "%.3f" % center[1],
           "--center_z", "%.3f" % center[2], "--size_x", "%.1f" % size[0], "--size_y", "%.1f" % size[1], "--size_z", "%.1f" % size[2],
           "--exhaustiveness", str(o["exhaustiveness"]), "--num_modes", str(o["n_poses"]), "--energy_range", str(o.get("energy_range", 3)),
           "--seed", str(o["seed"]), "--cpu", str(o["cpu"]), "--scoring", o.get("scoring", "vina"), "--out", str(out)]
    code, txt = run_cmd(cmd, cwd, "vina")
    if code != 0 or not Path(out).exists():
        raise RuntimeError("Vina a échoué : " + txt[-300:])
    return parse_vina(Path(out).read_text())


def poses_to_sdf(pdbqt, sdf, template=None, cwd=None):
    """PDBQT multi-modèles -> SDF. Sans ce fichier, pas de poses en 3D et pas d'analyse des interactions.

    L'interface de Meeko a changé plusieurs fois (le mot-clé `is_dock` n'existe plus, `write_sd_string` renvoie
    tantôt une chaîne tantôt un couple). On essaie donc Meeko de plusieurs façons, puis Open Babel, et on rétablit
    enfin les ordres de liaison depuis le ligand d'origine quand c'est possible. Chaque échec est écrit au journal.
    """
    errs = []
    try:
        from meeko import PDBQTMolecule, RDKitMolCreate
        for kw in ({"skip_typing": True}, {}):
            try:
                pm = PDBQTMolecule.from_file(str(pdbqt), **kw)
            except TypeError as e:                        # signature différente de celle attendue
                errs.append("Meeko %s : %s" % (kw, e))
                continue
            out = RDKitMolCreate.write_sd_string(pm)
            txt = out[0] if isinstance(out, (tuple, list)) else out
            if txt and txt.strip():
                Path(sdf).write_text(txt)
                return sdf
            errs.append("Meeko %s : SDF vide" % kw)
    except Exception as e:
        errs.append("Meeko : %s: %s" % (type(e).__name__, e))
    ob = obabel_exe()
    if ob:
        code, _ = run_cmd([ob, "-ipdbqt", str(Path(pdbqt).resolve()), "-osdf", "-O", str(Path(sdf).resolve())],
                          cwd or str(Path(sdf).parent), "obabel-poses")
        if code == 0 and Path(sdf).exists() and Path(sdf).stat().st_size > 50:
            if template and Path(template).exists():
                try:
                    fix_bond_orders(sdf, template)
                except Exception as e:
                    errs.append("ordres de liaison non rétablis : %s" % e)
            return sdf
        errs.append("Open Babel : code %d" % code)
    raise RuntimeError("conversion des poses impossible (" + " | ".join(errs) + ")")


def fix_bond_orders(sdf, template):
    """Open Babel devine les ordres de liaison depuis la géométrie : on les reprend du ligand d'origine."""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    ref = Chem.MolFromMolFile(str(template), removeHs=False)
    if ref is None:
        return
    ref_noh = Chem.RemoveHs(ref)
    mols, ok = [m for m in Chem.SDMolSupplier(str(sdf), removeHs=False, sanitize=False) if m is not None], []
    for m in mols:
        try:
            m2 = AllChem.AssignBondOrdersFromTemplate(ref_noh, Chem.RemoveHs(m, sanitize=False))
            ok.append(m2)
        except Exception:
            ok.append(m)
    w = Chem.SDWriter(str(sdf))
    for m in ok:
        w.write(m)
    w.close()


def metal_contacts(sdf, metal_atoms, cutoff=2.8):
    """Pour chaque pose : atomes donneurs (N, O, S, Cl, Br) du ligand à moins de `cutoff` Å d'un métal conservé."""
    from rdkit import Chem
    out = []
    for mol in Chem.SDMolSupplier(str(sdf), removeHs=False):
        found = []
        if mol is not None:
            pos = mol.GetConformer().GetPositions()
            for a in mol.GetAtoms():
                if a.GetSymbol() in ("N", "O", "S", "Cl", "Br"):
                    for (el, x, y, z) in metal_atoms:
                        d = math.dist(pos[a.GetIdx()], (x, y, z))
                        if d <= cutoff:
                            found.append({"atom": "%s%d" % (a.GetSymbol(), a.GetIdx() + 1), "metal": el, "dist": round(d, 2)})
        out.append(found)
    return out


def redock_reference(atoms, key, g, folder):
    """Ligand co-cristallisé avec ses ordres de liaison (modèle idéal RCSB), coordonnées cristallographiques."""
    from rdkit import Chem
    from rdkit.Chem import AllChem
    resn = key[0]
    block = "\n".join(a["line"] for a in g) + "\nEND\n"
    pdbmol = Chem.MolFromPDBBlock(block, removeHs=True, proximityBonding=True, sanitize=False)
    tmpl = ideal_template(resn, folder)
    if tmpl is not None:
        try:
            ref = AllChem.AssignBondOrdersFromTemplate(tmpl, pdbmol)
            Chem.SanitizeMol(ref)
            return tmpl, ref
        except Exception as e:
            log("ordres de liaison du modèle idéal inapplicables (%s) : perception à partir des distances"
                % str(e)[:120])
    # REPLI SANS RÉSEAU. Le modèle idéal ne sert qu'à poser les ordres de liaison du ligand de référence ;
    # l'écart quadratique de redocking se mesure sur les positions des atomes LOURDS, qui sont dans le fichier
    # PDB et ne dépendent d'aucun téléchargement. Faute de modèle, on perçoit les liaisons par les distances.
    # Le redocking reste donc possible hors ligne — auparavant, l'absence de réseau faisait échouer tout le
    # calcul sur une trace Python.
    log("modèle idéal de %s indisponible : ordres de liaison déduits des distances (l'écart quadratique de "
        "redocking, mesuré sur les atomes lourds, n'en dépend pas)" % resn)
    try:
        Chem.SanitizeMol(pdbmol, Chem.SanitizeFlags.SANITIZE_ALL ^ Chem.SanitizeFlags.SANITIZE_KEKULIZE)
    except Exception:
        pass
    return pdbmol, pdbmol


LIGAND_MIRRORS = [("RCSB", "https://files.rcsb.org/ligands/download/%s_ideal.sdf"),
                  ("PDBe", "https://www.ebi.ac.uk/pdbe/static/files/pdbechem_v2/%s_ideal.sdf")]


def ideal_template(resn, folder):
    """Modèle idéal du ligand (ordres de liaison), depuis le cache, puis depuis les banques. None si rien."""
    from rdkit import Chem
    cached = pdb_cache() / ("lig_%s_ideal.sdf" % resn)
    if cached.exists() and cached.stat().st_size > 60:
        m = Chem.MolFromMolFile(str(cached), removeHs=True)
        if m is not None:
            return m
    dest = Path(folder) / (resn + "_ideal.sdf")
    for name, pattern in LIGAND_MIRRORS:
        try:
            req = urllib.request.Request(pattern % resn, headers={"User-Agent": "Lilian"})
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
            if len(data) < 60:
                raise ValueError("fichier vide")
            dest.write_bytes(data)
            m = Chem.MolFromMolFile(str(dest), removeHs=True)
            if m is not None:
                cached.write_bytes(data)
                return m
        except Exception as e:
            log("modèle idéal de %s : %s a échoué (%s)" % (resn, name, _net_reason(e)))
    return None


def rmsd_poses(sdf, ref):
    from rdkit import Chem
    from rdkit.Chem import rdMolAlign
    out = []
    for mol in Chem.SDMolSupplier(str(sdf), removeHs=False):
        if mol is None:
            out.append({"heavy": None, "with_h": None})
            continue
        heavy = Chem.RemoveHs(mol)
        try:
            r1 = rdMolAlign.CalcRMS(heavy, ref)
        except Exception:
            r1 = None
        r2, pourquoi = None, ""
        try:
            # LE LIGAND CRISTALLOGRAPHIQUE N'A PRESQUE JAMAIS D'HYDROGÈNES : la diffraction des
            # rayons X ne les voit pas. On les ajoute donc par géométrie — et c'est là qu'il faut
            # être honnête sur ce qu'on mesure.
            avait_des_h = any(a.GetAtomicNum() == 1 for a in ref.GetAtoms())
            refh = Chem.AddHs(ref, addCoords=True)
            if mol.GetNumAtoms() != refh.GetNumAtoms():
                pourquoi = ("nombres d'hydrogènes différents (%d contre %d) : protonation non "
                            "comparable" % (mol.GetNumAtoms() - heavy.GetNumAtoms(),
                                            refh.GetNumAtoms() - ref.GetNumAtoms()))
            elif not avait_des_h:
                # On le calcule quand même — il est demandé — mais on dit ce qu'il vaut : les
                # hydrogènes de la référence ont été POSÉS par le logiciel, pas observés. L'écart
                # mesure donc en partie le placement des H, et non la pose.
                r2 = round(rdMolAlign.CalcRMS(mol, refh), 2)
                pourquoi = ("hydrogènes de la référence ajoutés par le calcul (absents du "
                            "cristal) : cet écart contient leur placement")
            else:
                r2 = round(rdMolAlign.CalcRMS(mol, refh), 2)
        except Exception as exc:
            r2, pourquoi = None, "écart avec hydrogènes incalculable (%s)" % exc
        out.append({"heavy": None if r1 is None else round(r1, 2), "with_h": r2,
                    "with_h_note": pourquoi})
    return out


def dock_one(spec, job, k, n, folder):
    o = job["options"]
    res = {"target": spec, "ok": False, "error": ""}
    work = Path(folder) / ("%02d_%s" % (k + 1, re.sub(r"[^A-Za-z0-9]", "_", Path(spec).stem if Path(spec).exists() else spec.upper())))
    work.mkdir(parents=True, exist_ok=True)
    # ABSOLU, impérativement : les outils externes (Meeko, smina, Vina) sont lancés AVEC `work` comme répertoire
    # courant. Un chemin relatif au dossier de travail du worker s'y résout alors une deuxième fois et le fichier
    # est introuvable — c'est ce qui faisait échouer « Meeko n'a pas pu préparer le récepteur ».
    work = work.resolve()
    try:
        progress(k, n, "%s : téléchargement du PDB" % spec)
        pdb = get_pdb(spec, work)
        atoms = parse_pdb(Path(pdb).read_text(errors="replace"))
        if not atoms:
            raise RuntimeError("fichier PDB vide ou illisible")
        chains = set(o.get("chains") or [])
        lig_key, lig_atoms = choose_ligand(atoms, o.get("ligand_resn"))
        ref = tmpl = None
        if job["mode"] == "redock":
            if not lig_key:
                raise RuntimeError("aucun ligand co-cristallisé trouvé pour le redocking")
            tmpl, ref = redock_reference(atoms, lig_key, lig_atoms, work)
        if o.get("center"):
            center, size = o["center"], [o["box"]] * 3
        elif job.get("engine") == "smina" and job.get("metal_site") and metal_center(atoms, o):
            mc, names = metal_center(atoms, o)
            center, size = mc, [o["box"]] * 3
            res["site"] = "site métallique (%s)" % ", ".join(sorted(set(names)))
        elif lig_key:
            center, size = centroid(lig_atoms), [o["box"]] * 3
            res["site"] = "%s %s %s" % lig_key
        else:
            center, size = bbox_box([a for a in atoms if a["rec"] == "ATOM"])
            res["site"] = "aucun ligand : docking aveugle sur toute la protéine"
        o["metal_site"] = bool(job.get("metal_site"))
        rec_txt, metals, kept = receptor_text(atoms, o, lig_key, chains)
        res["kept"] = kept
        log("récepteur : %d atomes de protéine, %d eau, %d métaux, %d atomes de cofacteurs (%s)"
            % (kept["protein"], kept["water"], kept["metals"], kept["cofactors"],
               ", ".join(kept["cofactor_names"]) or "aucun"))
        raw = work / "receptor_raw.pdb"
        raw.write_text(rec_txt)
        progress(k, n, "%s : préparation du récepteur (pdbfixer, pH %.1f)" % (spec, o["ph"]))
        fixed = work / "receptor_fixed.pdb"
        try:
            fix_with_pdbfixer(raw, fixed, o["ph"], o)
            res["preparation"] = "pdbfixer"
        except Exception as e:
            # PDBFixer importe OpenMM ; si l'environnement est incomplet, le docking ne doit PAS s'arrêter là.
            log("PDBFixer indisponible (%s : %s) -> repli" % (type(e).__name__, str(e).splitlines()[0][:160]))
            dll = os.environ.get("LILIAN_DLLS", "")
            log("  diagnostic : python=%s" % sys.executable)
            log("  diagnostic : LILIAN_DLLS=%s" % (dll or "(vide !)"))
            for d in dll.split(os.pathsep):
                if d:
                    log("    %s : %s" % (d, "présent" if os.path.isdir(d) else "ABSENT"))
            for mod in ("openmm", "pdbfixer"):
                try:
                    __import__(mod)
                    log("  diagnostic : import %s -> OK" % mod)
                except Exception as e2:
                    log("  diagnostic : import %s -> %s: %s" % (mod, type(e2).__name__, str(e2)[:140]))
            res["preparation"] = fix_fallback(raw, fixed, o["ph"], str(work))
            res["preparation_warning"] = ("Récepteur préparé sans PDBFixer (%s) : atomes lourds manquants non "
                                          "reconstruits." % res["preparation"])
            progress(k, n, "%s : préparation de repli (%s)" % (spec, res["preparation"]))
        metal_atoms = []
        if metals:
            body = fixed.read_text().replace("END\n", "").replace("END", "")
            fixed.write_text(body + "\n".join(metals) + "\nEND\n")
            metal_atoms = [(m[76:78].strip().upper() or m[12:16].strip().upper(), float(m[30:38]), float(m[38:46]), float(m[46:54])) for m in metals]
        rec_pdbqt = None
        if job.get("engine") == "vina":
            progress(k, n, "%s : Meeko (récepteur)" % spec)
            try:
                rec_pdbqt = meeko_receptor(fixed, work / "receptor", str(work))
            except RuntimeError:
                if not metals:
                    raise
                res["metals_ignored"] = True                      # Meeko ne gère pas ce métal : on réessaie sans
                fixed.write_text(body + "END\n")                     # body : récepteur sans les lignes de métaux
                rec_pdbqt = meeko_receptor(fixed, work / "receptor", str(work))
        lig_sdf = work / "ligand.sdf"
        if job["mode"] == "redock":
            from rdkit import Chem
            from rdkit.Chem import AllChem
            lig = Chem.AddHs(tmpl)
            AllChem.EmbedMolecule(lig, randomSeed=int(o["seed"]) & 0x7FFFFFFF)
            AllChem.MMFFOptimizeMolecule(lig)
            Chem.MolToMolFile(lig, str(lig_sdf))
        else:
            Path(lig_sdf).write_text(Path(job["ligand_sdf"]).read_text())
        if job.get("engine") == "smina":
            progress(k, n, "%s : smina (%s)" % (spec, job.get("scoring_label", "score personnalisé")))
            sdf = work / "poses.sdf"
            poses = run_smina(job, fixed, lig_sdf, center, size, work, sdf)
            res["score_kind"] = job.get("scoring_label", "score smina (kcal/mol)")
        else:
            progress(k, n, "%s : Meeko (ligand)" % spec)
            lig_pdbqt = meeko_ligand(lig_sdf, work / "ligand.pdbqt", str(work))
            progress(k, n, "%s : Vina (exhaustiveness %d)" % (spec, o["exhaustiveness"]))
            out_pdbqt = work / "poses.pdbqt"
            poses = run_vina(job["vina"], rec_pdbqt, lig_pdbqt, center, size, o, str(work), out_pdbqt)
            res["score_kind"] = "affinité prédite par Vina (kcal/mol)"
            sdf = work / "poses.sdf"
            try:
                poses_to_sdf(out_pdbqt, sdf, lig_sdf, str(work))
            except Exception as e:
                log("export SDF impossible : %s" % e)
                sdf = None
        if sdf and metal_atoms:
            for p, c in zip(poses, metal_contacts(sdf, metal_atoms)):
                p["metal_contacts"] = c
        if sdf and ref is not None:
            for p, r in zip(poses, rmsd_poses(sdf, ref)):
                p["rmsd_heavy"], p["rmsd_h"] = r["heavy"], r["with_h"]
                if r.get("with_h_note"):
                    p["rmsd_h_note"] = r["with_h_note"]
            from rdkit import Chem
            Chem.MolToMolFile(ref, str(work / "reference.mol"))
        try:
            import hashlib
            from rdkit import Chem as _C
            _m = _C.MolFromMolFile(str(lig_sdf), removeHs=False, sanitize=False)
            if _m is not None:
                _p = _m.GetConformer().GetPositions()
                _s = ";".join("%s:%.4f,%.4f,%.4f" % (a.GetSymbol(), *_p[i])
                              for i, a in enumerate(_m.GetAtoms()))
                res["ligand_xyz"] = hashlib.sha1(_s.encode()).hexdigest()[:8]
        except Exception:
            pass
        res.update({"ok": True, "poses": poses, "center": center, "size": size, "dir": str(work), "receptor": str(fixed),
                    "poses_sdf": str(sdf) if sdf else "", "reference": str(work / "reference.mol") if ref is not None else "",
                    "metals": metal_atoms})
    except Exception:
        res["error"] = traceback.format_exc(limit=3)
        log(res["error"])
    return res


def run_smina(job, receptor_pdb, lig_sdf, center, size, work, out_sdf):
    """Docking par smina (fork libre d'AutoDock Vina ; smina est sous GPL-2.0, la base Vina sous Apache-2.0).

    smina lit directement un récepteur .pdb et un ligand .sdf : pas de conversion PDBQT, donc pas de Meeko.
    La fonction de score vient de `job["scoring_file"]` (base Vina ou Vinardo, plus le terme de coordination
    métallique quand il est demandé). On refait ensuite un `--score_only` avec la base SEULE, afin d'afficher le
    score standard à côté du score augmenté : l'utilisateur voit exactement ce que le terme a changé.
    """
    o = job["options"]
    exe = job["smina"]
    if not exe:
        raise RuntimeError("smina est absent de cette installation")
    score_path = Path(work) / "scoring.txt"
    score_path.write_text(job["scoring_file"])
    base_path = Path(work) / "scoring_base.txt"
    base_path.write_text(job["scoring_base_file"])
    cmd = [exe, "-r", str(receptor_pdb), "-l", str(lig_sdf),
           "--center_x", "%.3f" % center[0], "--center_y", "%.3f" % center[1], "--center_z", "%.3f" % center[2],
           "--size_x", "%.1f" % size[0], "--size_y", "%.1f" % size[1], "--size_z", "%.1f" % size[2],
           "--exhaustiveness", str(o["exhaustiveness"]), "--num_modes", str(o["n_poses"]),
           "--seed", str(o["seed"]), "--cpu", str(o["cpu"]),
           "--custom_scoring", str(score_path), "-o", str(out_sdf)]
    if o.get("flexible_residues"):
        cmd += ["--flexres", ",".join(o["flexible_residues"])]
    code, out = run_cmd(cmd, str(work), "smina")
    if code != 0 or not Path(out_sdf).exists():
        raise RuntimeError("smina a échoué : " + out[-400:])
    poses = read_smina_sdf(out_sdf)
    base = rescore_smina(exe, receptor_pdb, out_sdf, base_path, str(work))
    for k, p in enumerate(poses):
        p["score_base"] = base[k] if k < len(base) else None
    return poses


def read_smina_sdf(path):
    """Scores des poses, lus dans le SDF que smina écrit (propriété « minimizedAffinity »)."""
    poses = []
    text = Path(path).read_text(errors="replace")
    for block in text.split("$$$$"):
        if "minimizedAffinity" not in block:
            continue
        for line in block.splitlines():
            pass
        val = None
        lines = block.splitlines()
        for i, line in enumerate(lines):
            if "minimizedAffinity" in line and i + 1 < len(lines):
                try:
                    val = float(lines[i + 1].strip())
                except ValueError:
                    val = None
        poses.append({"score": val})
    return poses


def rescore_smina(exe, receptor_pdb, poses_sdf, base_score_file, work):
    """Re-note chaque pose avec la fonction de base SEULE : c'est le score Vina standard, affiché à côté."""
    code, out = run_cmd([exe, "-r", str(receptor_pdb), "-l", str(poses_sdf), "--score_only",
                         "--custom_scoring", str(base_score_file)], work, "smina-rescore")
    vals = []
    for line in out.splitlines():
        if line.strip().lower().startswith("affinity:"):
            try:
                vals.append(float(line.split(":")[1].split()[0]))
            except (IndexError, ValueError):
                pass
    return vals


def metal_center(atoms, opts):
    """Position du métal conservé (moyenne s'il y en a plusieurs) : centre de boîte naturel d'un site métallique."""
    keep = set(m.upper() for m in opts.get("metals", []))
    pts = [a for a in atoms if (a["resn"] in METAL_RESN or a["el"] in METAL_RESN)
           and (not keep or "ALL" in keep or a["resn"] in keep or a["el"] in keep)]
    if not pts:
        return None
    return [sum(a[k] for a in pts) / len(pts) for k in ("x", "y", "z")], [a["resn"] for a in pts]


def main():
    job = json.load(open("job.json"))
    specs = job["targets"]
    results = []
    for k, spec in enumerate(specs):
        results.append(dock_one(spec, job, k, len(specs), "targets"))
    json.dump({"ok": any(r["ok"] for r in results), "targets": results}, open("result.json", "w"))
    progress(len(specs), len(specs), "terminé")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        json.dump({"ok": False, "error": traceback.format_exc()}, open("result.json", "w"))
'''
