"""Test RÉEL des moteurs (long : installe au besoin l'environnement, puis lance de vrais calculs).
Lancé seulement à la demande (voir le workflow). Code de sortie ≠ 0 si quelque chose échoue."""
import sys
import tempfile
from pathlib import Path

import numpy as np

# La sortie des moteurs contient des caractères que cp1252 (sortie standard de Windows) ne sait pas écrire.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from lilian.engines import manager                                      # noqa: E402
from lilian.qm import pyscfrun, tasks, xtb                              # noqa: E402

ok = True


def step(name, fn):
    global ok
    try:
        r = fn()
        print(f"[moteurs] OK  {name}: {r}")
    except Exception as e:
        ok = False
        print(f"[moteurs] ÉCHEC {name}: {type(e).__name__}: {e}")


def install():
    code = manager.install(print)
    assert code == 0, f"installation : code {code}"
    return manager.status()


els = ["O", "H", "H"]
co = np.array([[0.0, 0.0, 0.117], [0.0, 0.757, -0.469], [0.0, -0.757, -0.469]])


def ctx(sub):
    return tasks.Ctx(els, co, [(0, 1), (0, 2)], Path(tempfile.mkdtemp()) / sub, log=lambda s: None)


def xtb_opt():
    r = tasks.xtb_opt(ctx("opt"), xtb.XtbSettings(cores=2))
    assert not r.get("error"), r.get("error")
    return f"E = {r['E']} Eh ; convergé : {r['converged']}"


def xtb_freq():
    r = tasks.xtb_freq(ctx("freq"), xtb.XtbSettings(cores=2))
    assert not r.get("error") and len(r["vibs"]) == 3, r.get("error")
    return [round(v.freq) for v in r["vibs"]]


def xtb_orb():
    r = tasks.xtb_orbitals(ctx("orb"), xtb.XtbSettings(cores=2), preopt=False)
    from lilian.qm import orbitals
    md = orbitals.parse_molden(r["molden"])
    assert md and orbitals.build_mesh(md, orbitals.homo_index(md)), "molden / maillage"
    return f"{len(md.orbs)} orbitales"


def xtb_scan():
    r = tasks.xtb_scan(ctx("scan"), xtb.XtbSettings(cores=2), 0, 1, 1.3, 4, preopt=False)
    assert not r.get("error") and len(r["frames"]) >= 3, r.get("error")
    return f"{len(r['frames'])} images"


def pyscf_sp():
    p = pyscfrun.PyscfSettings(level_index=0, task="props", threads=2)     # HF / def2-SVP, milieu air
    r = tasks.pyscf_task(ctx("pyscf"), p)
    assert not r.get("error"), r.get("error")
    return f"E = {r['E']} Eh ; PySCF {r.get('version')}"


step("installation des moteurs", install)
if manager.status().get("xtb"):
    step("xtb optimisation", xtb_opt)
    step("xtb fréquences", xtb_freq)
    step("xtb orbitales + maillage", xtb_orb)
    step("xtb scan relaxé", xtb_scan)
if manager.status().get("pyscf"):
    step("PySCF HF/def2-SVP (propriétés)", pyscf_sp)

    def pyscf_nmr():
        p = pyscfrun.PyscfSettings(level_index=0, task="nmr", threads=2)
        r = tasks.pyscf_task(ctx("nmr"), p)
        assert not r.get("error"), r.get("error")
        return f"σ = {[round(x, 1) for x in r['shieldings']]} ppm"
    step("PySCF RMN GIAO", pyscf_nmr)
sys.exit(0 if ok else 1)
