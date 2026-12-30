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

def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, pos INTEGER);
CREATE TABLE IF NOT EXISTS molecules(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, name TEXT, fmt TEXT, data TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, kind TEXT, title TEXT, created TEXT,
                                   params TEXT, summary TEXT, code TEXT, folder TEXT);
CREATE TABLE IF NOT EXISTS titres_choisis(result_id INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS fichiers(id INTEGER PRIMARY KEY AUTOINCREMENT, result_id INTEGER, chemin TEXT,
                                    octets BLOB, brut INTEGER);
CREATE INDEX IF NOT EXISTS i_fichiers_result ON fichiers(result_id);
"""
KINDS = {"dft": ("DFT", (40, 110, 230)), "dock": ("Dock", (60, 180, 75)), "md": ("MD", (20, 110, 50)),
         "screen": ("Screening", (240, 150, 30))}


#: Dossier des copies de travail. Posé par l'interface au démarrage ; sans lui, on retombe sur le
#: dossier du projet, ce qui reste correct mais met les copies à côté des fichiers de l'utilisateur.
DOSSIER_TRAVAIL: Optional[Path] = None


def poser_dossier_travail(d):
    global DOSSIER_TRAVAIL
    DOSSIER_TRAVAIL = Path(d)
    DOSSIER_TRAVAIL.mkdir(parents=True, exist_ok=True)


class LilianProject:
    """Un projet ouvert travaille sur une COPIE, et n'écrit dans le fichier qu'à la sauvegarde.

    POURQUOI. Chaque opération validait directement dans le .lilian : ouvrir un projet, supprimer des
    sessions et quitter sans sauvegarder suffisait à les perdre pour de bon, puisque la suppression
    était déjà écrite. « Quitter sans sauvegarder » ne voulait rien dire.

    L'inverse — ne rien écrire avant la sauvegarde — serait pire : un calcul de quatre heures
    disparaîtrait au moindre incident. La copie de travail répond aux deux : elle reçoit tout
    immédiatement, donc rien ne se perd en cours de route, et le fichier de l'utilisateur ne change
    qu'au moment où il le demande. Elle survit aussi à un arrêt brutal, ce qui permet de proposer la
    récupération au démarrage suivant.

    Les gros fichiers (trajectoires, poses, figures) continuent d'aller dans le dossier voisin du
    VRAI projet, et non à côté de la copie : ce sont eux qu'on ne peut pas se permettre de perdre, et
    les y écrire tout de suite est la seule façon de les garder quoi qu'il arrive.
    """

    def __init__(self, path: Path, db: sqlite3.Connection, travail: Optional[Path] = None):
        self.path = Path(path)
        self.db = db
        self.travail = Path(travail) if travail else None
        self._sale = False
        self._compteur = 0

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
        # CRÉER N'EST PAS MODIFIER. Le projet vient d'être écrit sur le disque, tel qu'il est : il
        # n'y a rien à sauvegarder tant que l'utilisateur n'a rien fait. Sans cette remise à zéro,
        # Lilian demandait « veux-tu enregistrer ? » en quittant juste après le démarrage, alors
        # que personne n'avait touché à rien — une question qui n'appelle aucune réponse utile et
        # qui apprend à répondre sans lire.
        p._sale = False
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
    def open(cls, path, copie_de_travail: bool = True) -> "LilianProject":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(_tr("Projet introuvable : %s") % path)
        travail = None
        a_ouvrir = path
        if copie_de_travail:
            travail = cls._chemin_de_travail(path)
            shutil.copy2(path, travail)
            a_ouvrir = travail
        db = sqlite3.connect(str(a_ouvrir))
        db.row_factory = sqlite3.Row
        try:
            db.executescript(SCHEMA)
            db.execute("SELECT 1 FROM meta LIMIT 1")
        except sqlite3.DatabaseError as e:
            raise ValueError("Ce fichier n'est pas un projet Lilian valide") from e
        p = cls(path, db, travail)
        p._migrate()
        p._sale = False
        return p

    @classmethod
    def recuperer(cls, path) -> "LilianProject":
        """Ouvre une copie de travail laissée par une séance interrompue, sans toucher au fichier.

        On n'écrase pas le fichier au passage : l'utilisateur regarde ce qu'il récupère et décide
        ensuite d'enregistrer ou non. Récupérer ne doit jamais être un geste risqué.
        """
        path = Path(path)
        travail = cls._chemin_de_travail(path)
        if not travail.exists():
            return cls.open(path)
        db = sqlite3.connect(str(travail))
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        p = cls(path, db, travail)
        p._migrate()
        p._sale = True                     # il y a forcément quelque chose à enregistrer
        return p

    @staticmethod
    def _chemin_de_travail(path: Path) -> Path:
        """Nom de la copie de travail : stable pour un projet donné, pour pouvoir la retrouver."""
        import hashlib
        base = DOSSIER_TRAVAIL or Path(path).parent
        Path(base).mkdir(parents=True, exist_ok=True)
        empreinte = hashlib.sha1(str(Path(path).resolve()).encode("utf-8")).hexdigest()[:12]
        return Path(base) / ("travail-%s-%s" % (empreinte, Path(path).name))

    @classmethod
    def copie_a_recuperer(cls, path) -> Optional[Path]:
        """Copie de travail restée d'une session qui ne s'est pas terminée normalement.

        Elle n'existe que si Lilian s'est arrêté sans passer par la fermeture : son contenu est donc
        plus récent que le fichier, et c'est exactement ce qu'on veut récupérer après un plantage.
        """
        q = cls._chemin_de_travail(Path(path))
        if not q.exists():
            return None
        try:
            if q.stat().st_mtime <= Path(path).stat().st_mtime + 1.0:
                return None                 # pas plus récente : rien à récupérer
        except OSError:
            return None
        return q

    # ------------------------------------------------------------ sauvegarde
    @property
    def modifie(self) -> bool:
        """Y a-t-il des changements que le fichier de l'utilisateur ne contient pas encore ?"""
        return bool(self._sale)

    def _valider(self):
        """Écrit dans la copie de travail ET note qu'il y a quelque chose à sauvegarder.

        TOUTES les écritures passent ici, et c'est voulu : marquer le projet modifié dans chaque
        méthode séparément, c'est oublier la prochaine qu'on ajoutera, et l'oubli ne se voit pas —
        il se traduit par une fermeture silencieuse qui ne propose pas de sauvegarder.
        """
        self._sale = True
        self._compteur += 1
        self.db.commit()

    def commit(self):
        """Écrit dans la copie de travail. Ne touche pas au fichier de l'utilisateur."""
        self.db.commit()

    def enregistrer(self) -> Path:
        """Recopie la copie de travail par-dessus le fichier de l'utilisateur.

        L'écriture passe par un fichier temporaire puis un remplacement atomique : une coupure de
        courant au milieu laisse l'ancien fichier intact plutôt qu'un projet à moitié écrit.
        """
        self.db.commit()
        if self.travail is not None and self.travail != self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".ecriture")
            shutil.copy2(self.travail, tmp)
            tmp.replace(self.path)
        self._sale = False
        return self.path

    def abandonner(self):
        """Ferme sans rien reporter. Le fichier de l'utilisateur reste tel qu'il était."""
        try:
            self.db.commit()
            self.db.close()
        except Exception:
            pass
        self.oublier_la_copie()

    def oublier_la_copie(self):
        if self.travail is not None and self.travail != self.path:
            for suffixe in ("", "-wal", "-shm"):
                q = Path(str(self.travail) + suffixe)
                try:
                    q.unlink()
                except OSError:
                    pass

    def dossiers_orphelins(self) -> List[str]:
        """Dossiers de calcul écrits depuis l'ouverture et que le fichier ne référencera pas.

        Les résultats lourds sont écrits tout de suite, donc ils restent sur le disque même si l'on
        abandonne les modifications. Plutôt que de les effacer — ce serait perdre des heures de
        calcul sur un clic — on dit où ils sont.
        """
        gardes = set()
        for r in self.db.execute("SELECT folder FROM results WHERE folder != ''").fetchall():
            gardes.add(str(r["folder"]).split("/")[0].split("\\")[0])
        racine = self.files_dir / "runs"
        if not racine.exists():
            return []
        return sorted(str(d) for d in racine.iterdir() if d.is_dir() and d.name not in gardes)

    # UN PROJET SE FERME TOUJOURS, MÊME QUAND QUELQUE CHOSE A ÉCHOUÉ.
    #
    # SQLite garde le fichier ouvert tant qu'on ne le ferme pas. Sous Linux cela ne se voit pas :
    # on peut effacer un fichier ouvert. Sous Windows, non — « The process cannot access the file
    # because it is being used by another process ». Un oubli de `close()` y devient donc une
    # erreur bruyante, et, pire, elle masque l'erreur qui l'a précédée : l'échec qu'on cherchait à
    # lire disparaît derrière un WinError 32.
    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            self.close()
        except Exception:
            pass
        return False

    def close(self, propre: bool = True):
        """Ferme le projet, et EFFACE LA COPIE DE TRAVAIL si la fermeture est normale.

        Rien ne l'effaçait. Or sa seule raison d'être est de signaler un arrêt brutal : laissée en
        place après une fermeture normale, elle se retrouve plus récente que le fichier — il suffit
        d'avoir changé d'onglet, ce qui s'y note — et Lilian annonçait donc « une séance ne s'est pas
        terminée normalement » À CHAQUE OUVERTURE. Un avertissement qui se déclenche toujours
        n'avertit plus de rien : on apprend à répondre sans lire, et le jour où il y a vraiment eu
        un plantage, on écarte la récupération du même geste.

        `propre=False` la garde : c'est le cas d'un arrêt qu'on veut pouvoir reprendre.
        """
        # FERMER DEUX FOIS NE DOIT PAS ÊTRE UNE ERREUR.
        #
        # Dès qu'un `with` ou un filet de sécurité garantit la fermeture, le second appel arrive
        # fatalement — et « Cannot operate on a closed database » remplacerait alors l'erreur
        # d'origine, qui est celle qu'on voulait lire.
        if getattr(self, "_ferme", False):
            return
        self._ferme = True
        try:
            self.db.commit()
        except Exception:
            pass
        finally:
            try:
                self.db.close()
            except Exception:
                pass
        if propre and self.travail is not None:
            try:
                Path(self.travail).unlink()
            except OSError:
                pass

    # ------------------------------------------------------------ méta
    def set_meta(self, key: str, value: str):
        self.db.execute("INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)", (key, value))
        self._valider()

    def noter_reperes(self, key: str, value: str):
        """Écrit un repère de navigation SANS marquer le projet modifié.

        La session affichée doit être retrouvée à la réouverture, mais la choisir n'est pas un
        travail : si cette écriture marquait le projet modifié, cliquer d'un onglet à l'autre
        suffirait à faire demander « veux-tu enregistrer ? » en quittant. Or une question posée sans
        motif apprend surtout à répondre sans lire. Le repère est donc écrit dans la copie de
        travail et reporté avec la prochaine vraie sauvegarde.
        """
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
        self._valider()
        return cur.lastrowid

    def rename_session(self, sid: int, name: str):
        self.db.execute("UPDATE sessions SET name=? WHERE id=?", (name.strip() or "Session", sid))
        self._valider()

    def delete_session(self, sid: int):
        self.db.execute("DELETE FROM molecules WHERE session_id=?", (sid,))
        self.db.execute("DELETE FROM results WHERE session_id=?", (sid,))
        self.db.execute("DELETE FROM sessions WHERE id=?", (sid,))
        self._valider()

    def session(self, sid: int):
        return self.db.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()

    def set_draft(self, sid: int, text: str, fmt: str, current_mol: Optional[int] = None):
        """Enregistre la molécule affichée d'une session (son « onglet ») : elle revient telle quelle à la réouverture."""
        self.db.execute("UPDATE sessions SET draft=?, draft_fmt=?, current_mol=? WHERE id=?",
                        (text, fmt, current_mol, sid))
        self._valider()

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
        self._valider()

    # ------------------------------------------------------------ molécules
    def molecules(self, sid: int) -> List[sqlite3.Row]:
        return self.db.execute("SELECT id, name, fmt FROM molecules WHERE session_id=? ORDER BY id", (sid,)).fetchall()

    def save_molecule(self, sid: int, name: str, text: str, fmt: str, mol_id: Optional[int] = None) -> int:
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        if mol_id:
            self.db.execute("UPDATE molecules SET name=?, fmt=?, data=?, created=? WHERE id=?", (name, fmt, text, now, mol_id))
            self._valider()
            return mol_id
        cur = self.db.execute("INSERT INTO molecules(session_id, name, fmt, data, created) VALUES(?,?,?,?,?)",
                              (sid, name, fmt, text, now))
        self._valider()
        return cur.lastrowid

    def load_molecule(self, mol_id: int):
        r = self.db.execute("SELECT name, fmt, data FROM molecules WHERE id=?", (mol_id,)).fetchone()
        return (r["name"], r["fmt"], r["data"]) if r else None

    def delete_molecule(self, mol_id: int):
        self.db.execute("DELETE FROM molecules WHERE id=?", (mol_id,))
        self._valider()

    # ------------------------------------------------------------ résultats
    def result_du_dossier(self, sid: int, kind: str, folder: str):
        """Le résultat déjà inscrit pour ce dossier de travail, s'il y en a un.

        Un calcul conduit par étapes est UN calcul : il doit laisser une entrée, pas sept. Le
        dossier de travail est ce qui les relie — c'est lui qu'on rouvrira.
        """
        if not folder:
            return None
        rel = self.chemin_relatif(folder)
        for r in self.results(sid):
            if r["kind"] == kind and r["folder"] in (rel, str(folder)):
                return r
        return None

    def maj_result(self, rid: int, title: str, params: Dict, summary: Dict, code: str = "",
                   folder: str = "") -> int:
        """Met à jour un résultat déjà inscrit, au lieu d'en ajouter un second."""
        # UN NOM CHOISI PAR LE CHERCHEUR N'EST PAS REPRIS PAR LE MOTEUR.
        #
        # Chaque étape qui se termine réinscrit son résultat sur le même dossier, et le titre
        # suivait la dernière étape : un résultat renommé « ESP du cation » redevenait
        # « xtb2 OPTFREQ » à l'étape d'après, sans que rien ne le signale. Le reste — paramètres,
        # résumé, code, dossier — continue d'être mis à jour : c'est le propre d'une étape
        # suivante. Seul le nom appartient à celui qui l'a écrit.
        choisi = self.db.execute("SELECT 1 FROM titres_choisis WHERE result_id=?",
                                 (int(rid),)).fetchone() is not None
        if choisi:
            self.db.execute(
                "UPDATE results SET params=?, summary=?, code=?, folder=? WHERE id=?",
                (json.dumps(params or {}, default=str), json.dumps(summary or {}, default=str),
                 code or "", self.chemin_relatif(folder) if folder else "", int(rid)))
        else:
            self.db.execute(
                "UPDATE results SET title=?, params=?, summary=?, code=?, folder=? WHERE id=?",
                (title, json.dumps(params or {}, default=str),
                 json.dumps(summary or {}, default=str),
                 code or "", self.chemin_relatif(folder) if folder else "", int(rid)))
        self._archiver_apres(int(rid), folder)
        self._valider()
        return int(rid)

    def _archiver_apres(self, rid: int, folder: str):
        """Range les fichiers du calcul dans le projet, juste après avoir écrit sa ligne.

        C'est fait ici plutôt qu'à l'enregistrement explicite pour que l'invariant tienne tout le
        temps : si le projet contient la ligne d'un résultat, il en contient aussi les octets. Un
        archivage reporté à la sauvegarde laisserait une fenêtre pendant laquelle le fichier
        annonce un calcul dont il n'a pas le contenu.
        """
        if not folder:
            return
        try:
            self.archiver_resultat(rid, self.result_folder({"folder": folder}, extraire=False))
        except Exception:
            # Un archivage qui échoue ne doit jamais faire perdre le calcul lui-même : le dossier
            # de travail est toujours là, et le résultat reste consultable sur cette machine.
            pass

    def add_result(self, sid: int, kind: str, title: str, params: Dict, summary: Dict, code: str = "", folder: str = "") -> int:
        folder = self.chemin_relatif(folder) if folder else ""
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
        self._archiver_apres(int(cur.lastrowid), folder)
        self._valider()
        return cur.lastrowid

    def results(self, sid: int) -> List[Dict]:
        out = []
        choisis = {int(x[0]) for x in
                   self.db.execute("SELECT result_id FROM titres_choisis").fetchall()}
        for r in self.db.execute("SELECT * FROM results WHERE session_id=? ORDER BY id DESC", (sid,)).fetchall():
            d = dict(r)
            d["params"] = json.loads(d["params"] or "{}")
            d["summary"] = json.loads(d["summary"] or "{}")
            # UN TITRE CHOISI PAR LA PERSONNE EST LE TITRE ENTIER.
            #
            # La liste affichait « <genre> · <titre> » : le genre venait du type de calcul et le
            # renommage ne pouvait donc pas l'atteindre. Un résultat nommé « DFT · xtb scan … »
            # gardait son « DFT » quoi qu'on tape. Quand le titre a été choisi, il remplace tout,
            # genre compris ; seuls la date et l'heure restent ajoutées.
            d["titre_choisi"] = int(d["id"]) in choisis
            out.append(d)
        return out

    # ------------------------------------------------- fichiers rangés DANS le projet
    #
    # UN .lilian DOIT POUVOIR PARTIR SEUL. Les fichiers d'un calcul — géométries, trajectoires,
    # journaux, figures — étaient écrits dans le dossier voisin « <projet>.lilian.files/ », et le
    # projet n'en gardait que le chemin relatif. Envoyer « ethanol.lilian » par courriel envoyait
    # donc un fichier qui, à l'ouverture, prétendait contenir des résultats et renvoyait vers un
    # dossier absent : le destinataire voyait la liste des calculs et rien dedans.
    #
    # Les octets sont maintenant rangés dans le projet lui-même, compressés. Le dossier voisin reste
    # utilisé comme espace de travail — on n'écrit pas une trajectoire dans une base pendant qu'elle
    # se remplit — mais il n'est plus la seule copie : s'il manque, on le reconstitue depuis le
    # projet, et le calcul se rouvre à l'identique.

    #: Au-delà de cette taille, un fichier est rangé tel quel : zlib ne gagne rien sur un PNG ou une
    #: trajectoire déjà compacte, et la compression coûterait des minutes sur plusieurs gigaoctets.
    SANS_COMPRESSION = {".png", ".jpg", ".jpeg", ".gz", ".zip", ".xz", ".dcd"}

    #: Taille au-delà de laquelle un fichier n'est PAS rangé dans le projet.
    #:
    #: SQLite refuse les valeurs de plus d'un gigaoctet, et il faudrait de toute façon charger le
    #: fichier entier en mémoire pour l'y mettre. Une trajectoire de dynamique dépasse couramment
    #: ces tailles. Le fichier reste donc dans le dossier de travail — mais le projet GARDE SA
    #: TRACE : un .lilian qui aurait perdu une trajectoire en silence serait pire que celui d'avant,
    #: puisqu'il se présenterait comme complet.
    TAILLE_MAX = 256 * 1024 * 1024
    # PLAFOND DE L'ARCHIVE ENTIÈRE, en plus du plafond par fichier.
    #
    # La limite était uniquement par fichier : un dossier de milliers de petits fichiers passait
    # donc en entier, sans que rien ne le signale. Un .lilian de quelques dizaines de kilo-octets
    # peut ainsi gonfler jusqu'à plusieurs gigaoctets — et comme l'archivage suit chaque résultat,
    # le projet se recopie à chaque calcul, de plus en plus lourd.
    #
    # On ne refuse rien : les fichiers au-delà du plafond sont inscrits SANS octets, exactement
    # comme ceux qui sont trop gros à eux seuls. Le projet sait qu'ils existaient, sous quel nom
    # et de quelle taille, `fichiers_absents` les énumère, et le calcul reste consultable sur la
    # machine qui l'a fait. Le chercheur décide, le logiciel ne fait que prévenir.
    TOTAL_MAX = 1024 * 1024 * 1024
    NOMBRE_MAX = 20000

    def archiver_resultat(self, rid: int, dossier: Optional[Path] = None) -> int:
        """Range dans le projet tous les fichiers du dossier d'un résultat. Rend le nombre rangés."""
        import zlib
        if dossier is None:
            r = self.db.execute("SELECT folder FROM results WHERE id=?", (rid,)).fetchone()
            if not r or not r["folder"]:
                return 0
            dossier = self.result_folder({"folder": r["folder"]}, extraire=False)
        if dossier is None or not Path(dossier).is_dir():
            return 0
        racine = Path(dossier)
        self.db.execute("DELETE FROM fichiers WHERE result_id=?", (rid,))
        n = 0
        cumul = 0
        vus = 0
        for f in sorted(racine.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(racine).as_posix()
            try:
                taille = f.stat().st_size
            except OSError:
                continue
            vus += 1
            if taille > self.TAILLE_MAX or cumul + taille > self.TOTAL_MAX or vus > self.NOMBRE_MAX:
                # TROP GROS POUR ÊTRE EMBARQUÉ : on inscrit une ligne SANS octets. Le projet sait
                # alors que ce fichier existait, comment il s'appelait et ce qu'il pesait, et peut
                # le dire à l'ouverture au lieu de laisser croire qu'il n'a jamais existé.
                self.db.execute(
                    "INSERT INTO fichiers(result_id, chemin, octets, brut) VALUES(?,?,?,?)",
                    (rid, rel, None, int(taille)))
                continue
            try:
                brut = f.read_bytes()
            except OSError:
                # Fichier encore ouvert par le calcul en cours, typiquement sous Windows.
                continue
            if f.suffix.lower() in self.SANS_COMPRESSION:
                paquet = brut
            else:
                paquet = zlib.compress(brut, 6)
                if len(paquet) >= len(brut):          # texte déjà court : inutile de compresser
                    paquet = brut
            try:
                self.db.execute(
                    "INSERT INTO fichiers(result_id, chemin, octets, brut) VALUES(?,?,?,?)",
                    (rid, rel, sqlite3.Binary(paquet), len(brut)))
                cumul += taille
            except sqlite3.Error:
                # Un seul fichier récalcitrant ne doit pas faire perdre tous les autres : avant,
                # l'exception remontait et le reste du dossier n'était jamais rangé.
                self.db.execute("DELETE FROM fichiers WHERE result_id=? AND chemin=?", (rid, rel))
                self.db.execute(
                    "INSERT INTO fichiers(result_id, chemin, octets, brut) VALUES(?,?,?,?)",
                    (rid, rel, None, int(taille)))
                continue
            n += 1
        self._valider()
        return n

    def fichiers_absents(self, rid: int):
        """Fichiers que le projet n'a pas pu embarquer : [(chemin, taille en octets), …].

        Ils restent dans le dossier de travail de la machine qui a fait le calcul. C'est ce que
        l'on doit pouvoir dire au destinataire d'un projet, plutôt que de lui laisser découvrir un
        dossier incomplet.
        """
        return [(str(r["chemin"]), int(r["brut"] or 0)) for r in self.db.execute(
            "SELECT chemin, brut FROM fichiers WHERE result_id=? AND octets IS NULL ORDER BY id",
            (rid,)).fetchall()]

    def extraire_resultat(self, rid: int, dest: Path) -> int:
        """Réécrit sur le disque les fichiers rangés dans le projet. Rend le nombre réécrits."""
        import zlib
        lignes = self.db.execute(
            "SELECT chemin, octets, brut FROM fichiers WHERE result_id=? ORDER BY id", (rid,)).fetchall()
        if not lignes:
            return 0
        dest = Path(dest)
        dest.mkdir(parents=True, exist_ok=True)
        n = 0
        for l in lignes:
            # Un chemin enregistré ne doit jamais sortir du dossier d'accueil : un projet reçu par
            # courriel est un fichier d'origine inconnue, et « ../../ » y écrirait n'importe où.
            rel = Path(str(l["chemin"]))
            if rel.is_absolute() or ".." in rel.parts:
                continue
            cible = dest / rel
            cible.parent.mkdir(parents=True, exist_ok=True)
            if l["octets"] is None:
                continue                   # fichier trop gros pour être embarqué : rien à réécrire
            paquet = bytes(l["octets"] or b"")
            try:
                octets = zlib.decompress(paquet) if len(paquet) != int(l["brut"] or 0) else paquet
            except zlib.error:
                octets = paquet
            try:
                cible.write_bytes(octets)
            except OSError:
                continue
            n += 1
        # CE QUI MANQUE EST ÉCRIT SUR PLACE, en clair.
        #
        # Savoir qu'un fichier n'a pas pu être embarqué ne sert à rien si personne ne le lit. Le
        # destinataire d'un projet ouvre le dossier du calcul : il doit y trouver la liste de ce
        # qui n'y est pas, plutôt que de supposer que le calcul n'avait rien produit d'autre.
        absents = self.fichiers_absents(rid)
        if absents:
            lignes = ["Files that could not be embedded in the .lilian project",
                      "=" * 56,
                      "",
                      "These files were too large to store inside the project file. They are still",
                      "in the working folder on the machine that ran the calculation; ask its owner",
                      "for them if you need them.",
                      ""]
            for chemin, taille in absents:
                lignes.append("  %-48s %8.1f MB" % (chemin, taille / 1024.0 / 1024.0))
            try:
                (dest / "FICHIERS_ABSENTS.txt").write_text("\n".join(lignes) + "\n",
                                                          encoding="utf-8")
            except OSError:
                pass
        return n

    def poids_archive(self, rid: Optional[int] = None) -> int:
        """Place occupée dans le projet par les fichiers rangés, en octets."""
        if rid is None:
            r = self.db.execute("SELECT COALESCE(SUM(LENGTH(octets)), 0) s FROM fichiers").fetchone()
        else:
            r = self.db.execute(
                "SELECT COALESCE(SUM(LENGTH(octets)), 0) s FROM fichiers WHERE result_id=?", (rid,)).fetchone()
        return int(r["s"] or 0)

    def result_folder(self, row: Dict, extraire: bool = True) -> Optional[Path]:
        """Dossier d'un résultat, résolu RELATIVEMENT AU DOSSIER DES FICHIERS.

        Il était résolu par rapport au dossier du projet, alors que les chemins sont enregistrés
        relativement à « <projet>.lilian.files ». Le chemin rendu désignait donc un dossier d'un
        niveau trop haut, qui n'existe pas : un résultat parfaitement présent sur le disque était
        déclaré introuvable.
        """
        if not row.get("folder"):
            return None
        p = Path(row["folder"])
        p = p if p.is_absolute() else (self.files_dir / p)
        # LE CHEMIN EST NORMALISÉ, sans quoi le même dossier porte deux noms.
        #
        # Sous Windows, un même dossier d'utilisateur porte deux écritures selon qui le nomme :
        # la forme courte 8.3 (un nom tronqué suivi d'un tilde) et la forme longue
        # désignent le même endroit et ne se comparent pas égales. Un lien symbolique produit le
        # même écart ailleurs. Deux moitiés du programme calculant ce dossier par des chemins
        # différents ne se reconnaissaient donc pas, et un résultat parfaitement présent pouvait
        # être déclaré ailleurs. On rend toujours la forme canonique.
        try:
            p = p.resolve()
        except OSError:
            pass
        # SI LE DOSSIER MANQUE, ON LE RECONSTITUE DEPUIS LE PROJET.
        #
        # C'est le cas du projet reçu par courriel : les octets sont dans le fichier, le dossier
        # voisin n'a jamais existé sur cette machine. On le réécrit au premier accès, et le calcul
        # s'ouvre comme chez l'expéditeur.
        if extraire and row.get("id") and not p.is_dir():
            try:
                self.extraire_resultat(int(row["id"]), p)
            except Exception:
                pass
        return p

    def rename_result(self, rid: int, titre: str):
        """Change le nom d'un résultat, sans toucher à ce qu'il contient.

        « xtb opt » dit ce qu'on a lancé, pas ce qu'on cherchait. Au bout de vingt calculs dans une
        session, c'est le nom qu'on s'est donné — « scan 1 », « ESP du cation » — qui permet de
        retrouver le bon. Seul le titre change : le code de reproductibilité, les paramètres et le
        dossier restent ce qu'ils sont, et le résultat reste donc relisable à l'identique.
        """
        titre = (titre or "").strip()
        if not titre:
            return
        self.db.execute("UPDATE results SET title=? WHERE id=?", (titre, rid))
        # On retient que CE nom-là a été choisi, pour qu'une étape suivante ne le reprenne pas.
        self.db.execute("INSERT OR IGNORE INTO titres_choisis(result_id) VALUES(?)", (int(rid),))
        self._valider()

    def delete_result(self, rid: int):
        self.db.execute("DELETE FROM results WHERE id=?", (rid,))
        self._valider()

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

    def chemin_relatif(self, dossier) -> str:
        """Chemin d'un dossier de calcul tel qu'il doit être ENREGISTRÉ : relatif au projet.

        Il était enregistré en absolu. Un projet déplacé, renommé, ou simplement ouvert depuis un
        autre ordinateur ne retrouvait donc plus un seul de ses calculs — et « Enregistrer sous »,
        qui réécrit les chemins, les traitait déjà comme relatifs : les deux moitiés du programme ne
        s'accordaient pas, et le résultat était qu'un double-clic sur un résultat ne rouvrait rien.
        """
        d = Path(dossier)
        try:
            return d.resolve().relative_to(self.files_dir.resolve()).as_posix()
        except (ValueError, OSError):
            return str(d)

    def chemin_absolu(self, folder: str) -> Optional[Path]:
        """Le dossier d'un résultat, là où il se trouve MAINTENANT. None s'il a disparu."""
        if not folder:
            return None
        d = Path(folder)
        if not d.is_absolute():
            d = self.files_dir / folder
        return d if d.exists() else None
