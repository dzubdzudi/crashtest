"""Gestion de projet : un projet = un dossier lisible, sans base de données cachée.

mon_projet/
  lilian_project.json   (nom, version, date)
  molecules/            structures (.xyz et autres formats importés)
  calculs/              un sous-dossier par calcul : params.json + fichiers de sortie
"""
import json
import re
import shutil
import time
from pathlib import Path
from typing import Dict, List, Optional

from lilian import __version__

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


PROJECT_FILE = "lilian_project.json"
MOL_EXT = {".xyz", ".mol", ".sdf", ".pdb", ".mol2", ".cube", ".molden", ".cif"}


def _safe(name: str) -> str:
    s = re.sub(r"[^\w\-. ]+", "_", name.strip(), flags=re.UNICODE).strip(" .")
    return s or "sans_nom"


class Project:
    def __init__(self, root: Path, meta: Dict):
        self.root = Path(root)
        self.meta = meta

    # --- création / ouverture ---
    @classmethod
    def create(cls, root, name: str) -> "Project":
        root = Path(root)
        if (root / PROJECT_FILE).exists():
            raise FileExistsError("Ce dossier contient déjà un projet Lilian")
        (root / "molecules").mkdir(parents=True, exist_ok=True)
        (root / "calculs").mkdir(exist_ok=True)
        meta = {"name": name, "lilian_version": __version__,
                "created": time.strftime("%Y-%m-%d %H:%M:%S")}
        (root / PROJECT_FILE).write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        return cls(root, meta)

    @classmethod
    def open(cls, root) -> "Project":
        root = Path(root)
        f = root / PROJECT_FILE
        if not f.exists():
            raise FileNotFoundError("Pas de projet Lilian dans ce dossier")
        meta = json.loads(f.read_text(encoding="utf-8"))
        (root / "molecules").mkdir(exist_ok=True)
        (root / "calculs").mkdir(exist_ok=True)
        return cls(root, meta)

    @property
    def name(self) -> str:
        return self.meta.get("name", self.root.name)

    # --- molécules ---
    def molecules(self) -> List[Path]:
        d = self.root / "molecules"
        return sorted(p for p in d.iterdir() if p.suffix.lower() in MOL_EXT)

    def _unique(self, folder: Path, stem: str, ext: str) -> Path:
        p = folder / f"{stem}{ext}"
        i = 2
        while p.exists():
            p = folder / f"{stem}_{i}{ext}"
            i += 1
        return p

    def add_molecule(self, name: str, text: str, ext: str = ".xyz") -> Path:
        p = self._unique(self.root / "molecules", _safe(name), ext)
        p.write_text(text, encoding="utf-8")
        return p

    def new_molecule_path(self, name: str, ext: str = ".sdf") -> Path:
        return self._unique(self.root / "molecules", _safe(name), ext)

    def import_file(self, src) -> Path:
        src = Path(src)
        if src.suffix.lower() not in MOL_EXT:
            raise ValueError(_tr("Format non géré : %s") % src.suffix)
        p = self._unique(self.root / "molecules", _safe(src.stem), src.suffix.lower())
        shutil.copy2(src, p)
        return p

    def export_copy(self, mol: Path, dest) -> None:
        shutil.copy2(mol, dest)

    # --- calculs (reproductibilité) ---
    def new_calc(self, kind: str, params: Dict, versions: Optional[Dict] = None) -> Path:
        stamp = time.strftime("%Y%m%d_%H%M%S")
        d = self._unique(self.root / "calculs", f"{stamp}_{_safe(kind)}", "")
        d.mkdir(parents=True)
        rec = {"kind": kind, "params": params, "versions": versions or {},
               "lilian_version": __version__, "date": time.strftime("%Y-%m-%d %H:%M:%S")}
        (d / "params.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
        return d

    def calcs(self) -> List[Path]:
        d = self.root / "calculs"
        return sorted((p for p in d.iterdir() if p.is_dir()), reverse=True)
