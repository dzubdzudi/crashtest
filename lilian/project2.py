"""Projet Lilian : UN fichier « .lilian » (base SQLite) contenant des SESSIONS, leurs molécules et leurs RÉSULTATS.

Les gros fichiers produits par les calculs (trajectoires, poses, journaux…) restent dans un dossier voisin
« <projet>.lilian.files/ » : le .lilian garde seulement leur chemin relatif et un résumé.
"""
import json
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Dict, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, pos INTEGER);
CREATE TABLE IF NOT EXISTS molecules(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, name TEXT, fmt TEXT, data TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, kind TEXT, title TEXT, created TEXT,
                                   params TEXT, summary TEXT, code TEXT, folder TEXT);
"""
KINDS = {"dft": ("DFT", (40, 110, 230)), "dock": ("Dock", (60, 180, 75)), "md": ("MD", (20, 110, 50)),
         "screen": ("Screening", (240, 150, 30))}


class LilianProject:
    def __init__(self, path: Path, db: sqlite3.Connection):
        self.path = Path(path)
        self.db = db

    # ------------------------------------------------------------ création / ouverture
    @classmethod
    def create(cls, path, name: str = "") -> "LilianProject":
        path = Path(path)
        if path.suffix.lower() != ".lilian":
            path = path.with_suffix(".lilian")
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(str(path))
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        p = cls(path, db)
        p.set_meta("name", name or path.stem)
        p.set_meta("created", time.strftime("%Y-%m-%d %H:%M:%S"))
        p.set_meta("format", "2")
        p._migrate()
        p.add_session("Session 1")
        return p

    # Colonnes ajoutées après coup : une session garde son brouillon (la molécule affichée) comme un onglet de navigateur.
    EXTRA_COLUMNS = (("sessions", "draft", "TEXT"), ("sessions", "draft_fmt", "TEXT"),
                     ("sessions", "current_mol", "INTEGER"))

    def _migrate(self):
        for table, col, typ in self.EXTRA_COLUMNS:
            cols = {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})").fetchall()}
            if col not in cols:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        self.db.commit()

    @classmethod
    def open(cls, path) -> "LilianProject":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Projet introuvable : {path}")
        db = sqlite3.connect(str(path))
        db.row_factory = sqlite3.Row
        try:
            db.executescript(SCHEMA)
            db.execute("SELECT 1 FROM meta LIMIT 1")
        except sqlite3.DatabaseError as e:
            raise ValueError("Ce fichier n'est pas un projet Lilian valide") from e
        p = cls(path, db)
        p._migrate()
        return p

    def commit(self):
        """Force l'écriture sur le disque. Chaque opération valide déjà, mais « Enregistrer » doit être explicite."""
        self.db.commit()

    def close(self):
        self.db.commit()
        self.db.close()

    # ------------------------------------------------------------ méta
    def set_meta(self, key: str, value: str):
        self.db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)", (key, value))
        self.db.commit()

    def meta(self, key: str, default: str = "") -> str:
        r = self.db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    @property
    def name(self) -> str:
        return self.meta("name", self.path.stem)

    @property
    def files_dir(self) -> Path:
        d = self.path.with_name(self.path.name + ".files")
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ------------------------------------------------------------ sessions
    def sessions(self) -> List[sqlite3.Row]:
        return self.db.execute("SELECT * FROM sessions ORDER BY pos, id").fetchall()

    def add_session(self, name: Optional[str] = None) -> int:
        n = self.db.execute("SELECT COUNT(*) c FROM sessions").fetchone()["c"]
        cur = self.db.execute("INSERT INTO sessions(name, pos) VALUES(?, ?)", (name or f"Session {n + 1}", n))
        self.db.commit()
        return cur.lastrowid

    def rename_session(self, sid: int, name: str):
        self.db.execute("UPDATE sessions SET name=? WHERE id=?", (name.strip() or "Session", sid))
        self.db.commit()

    def delete_session(self, sid: int):
        self.db.execute("DELETE FROM molecules WHERE session_id=?", (sid,))
        self.db.execute("DELETE FROM results WHERE session_id=?", (sid,))
        self.db.execute("DELETE FROM sessions WHERE id=?", (sid,))
        self.db.commit()

    def session(self, sid: int):
        return self.db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()

    def set_draft(self, sid: int, text: str, fmt: str, current_mol: Optional[int] = None):
        """Enregistre la molécule affichée d'une session (son « onglet ») : elle revient telle quelle à la réouverture."""
        self.db.execute("UPDATE sessions SET draft=?, draft_fmt=?, current_mol=? WHERE id=?",
                        (text, fmt, current_mol, sid))
        self.db.commit()

    def draft(self, sid: int):
        r = self.session(sid)
        if not r:
            return None
        try:
            data, fmt = r["draft"], r["draft_fmt"]
        except (IndexError, KeyError):
            return None
        if not data:
            return None
        return {"data": data, "fmt": fmt or "sdf", "current_mol": r["current_mol"]}

    def clear_draft(self, sid: int):
        self.db.execute("UPDATE sessions SET draft=NULL, draft_fmt=NULL, current_mol=NULL WHERE id=?", (sid,))
        self.db.commit()

    # ------------------------------------------------------------ molécules
    def molecules(self, sid: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT id, name, fmt FROM molecules WHERE session_id=? ORDER BY id", (sid,)).fetchall()

    def save_molecule(self, sid: int, name: str, text: str, fmt: str, mol_id: Optional[int] = None) -> int:
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        if mol_id:
            self.db.execute("UPDATE molecules SET name=?, fmt=?, data=?, created=? WHERE id=?", (name, fmt, text, now, mol_id))
            self.db.commit()
            return mol_id
        cur = self.db.execute("INSERT INTO molecules(session_id, name, fmt, data, created) VALUES(?,?,?,?,?)",
                              (sid, name, fmt, text, now))
        self.db.commit()
        return cur.lastrowid

    def load_molecule(self, mol_id: int):
        r = self.db.execute("SELECT name, fmt, data FROM molecules WHERE id=?", (mol_id,)).fetchone()
        return (r["name"], r["fmt"], r["data"]) if r else None

    def delete_molecule(self, mol_id: int):
        self.db.execute("DELETE FROM molecules WHERE id=?", (mol_id,))
        self.db.commit()

    # ------------------------------------------------------------ résultats
    def add_result(self, sid: int, kind: str, title: str, params: Dict, summary: Dict, code: str = "", folder: str = "") -> int:
        rel = ""
        if folder:
            try:
                rel = str(Path(folder).resolve().relative_to(self.path.resolve().parent))
            except ValueError:
                rel = str(folder)
        cur = self.db.execute(
            "INSERT INTO results(session_id, kind, title, created, params, summary, code, folder) VALUES(?,?,?,?,?,?,?,?)",
            (sid, kind, title, time.strftime("%Y-%m-%d %H:%M:%S"), json.dumps(params, default=str, ensure_ascii=False),
             json.dumps(summary, default=str, ensure_ascii=False), code, rel))
        self.db.commit()
        return cur.lastrowid

    def results(self, sid: int) -> List[Dict]:
        out = []
        for r in self.db.execute("SELECT * FROM results WHERE session_id=? ORDER BY id DESC", (sid,)).fetchall():
            d = dict(r)
            d["params"] = json.loads(d["params"] or "{}")
            d["summary"] = json.loads(d["summary"] or "{}")
            out.append(d)
        return out

    def result_folder(self, row: Dict) -> Optional[Path]:
        if not row.get("folder"):
            return None
        p = Path(row["folder"])
        return p if p.is_absolute() else self.path.resolve().parent / p

    def delete_result(self, rid: int):
        self.db.execute("DELETE FROM results WHERE id=?", (rid,))
        self.db.commit()

    def enregistrer_sous(self, dest) -> "LilianProject":
        """Enregistre le projet ailleurs, AVEC son dossier de calculs.

        Ce qui était fait jusqu'ici : copier le seul fichier .lilian. Or ce fichier ne contient que des
        résumés et des CHEMINS ; tout ce qui pèse — trajectoires, poses, journaux, figures, grilles —
        vit dans le dossier voisin « <projet>.lilian.files ». Un projet brouillon étant rangé dans un
        dossier temporaire, « Enregistrer sous » produisait donc un fichier qui, une fois le dossier
        temporaire nettoyé par le système, ne renvoyait plus à rien. Des heures de calcul tenaient à
        la durée de vie d'un dossier temporaire.

        On déplace donc aussi le dossier des fichiers, et l'on réécrit les chemins qu'il contient : ils
        sont enregistrés relativement au dossier du projet et commencent par son nom, lequel change.
        """
        dest = Path(dest)
        if dest.suffix.lower() != ".lilian":
            dest = dest.with_suffix(".lilian")
        dest.parent.mkdir(parents=True, exist_ok=True)
        ancien_nom = self.path.name + ".files"
        nouveau_nom = dest.name + ".files"
        src_files = self.path.with_name(ancien_nom)
        self.commit()
        shutil.copy2(self.path, dest)
        if src_files.exists():
            cible = dest.with_name(nouveau_nom)
            if cible.exists():
                shutil.rmtree(cible, ignore_errors=True)
            shutil.copytree(src_files, cible)
        neuf = LilianProject.open(dest)
        if ancien_nom != nouveau_nom:
            # Les chemins enregistrés commencent par l'ancien nom du dossier : on le remplace, sinon
            # chaque résultat désignerait un dossier qui n'existe pas à côté du nouveau fichier.
            for r in neuf.db.execute("SELECT id, folder FROM results").fetchall():
                f = r["folder"] or ""
                if f.startswith(ancien_nom):
                    neuf.db.execute("UPDATE results SET folder=? WHERE id=?",
                                    (nouveau_nom + f[len(ancien_nom):], r["id"]))
            neuf.db.commit()
        return neuf

    def new_run_dir(self, label: str) -> Path:
        d = self.files_dir / "runs" / f"{time.strftime('%Y%m%d_%H%M%S')}_{label}"
        d.mkdir(parents=True, exist_ok=True)
        return d
