"""Onglet « Files » : tout ce qu'un calcul a produit, listé et téléchargeable.

POURQUOI
--------
Un résultat affiché dans Lilian est une interprétation : une courbe, un tableau, une surface. Pour
VÉRIFIER ce qui a été fait, ou pour refaire la même chose ailleurs, il faut les fichiers eux-mêmes —
la géométrie de départ, la géométrie finale, la fonction d'onde, le journal du moteur, le code de
reproductibilité. Ils existent déjà, dans le dossier du calcul ; simplement, rien ne les montrait, et
il fallait savoir où regarder sur le disque.

Cet onglet les liste avec, pour chacun, ce que c'est et à quoi il sert. On les enregistre un par un
ou tous d'un coup. Un résumé en texte est fabriqué à la volée : il rassemble ce qui est dispersé
entre les réglages, le code et le journal, de façon qu'une seule page suffise à redire ce qui a été
calculé.
"""
from __future__ import annotations

import json
import shutil
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from lilian.ui.enrouler import Enrouler

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)
def _tr(s):
    """Traduit un MODÈLE de texte avant que ses valeurs n'y entrent.

    Formaté d'abord, un message ne correspond plus à aucune entrée du dictionnaire et reste dans
    sa langue d'origine. C'est ainsi qu'une interface se retrouve à moitié traduite sans que rien
    ne le signale.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


#: (motif, nom affiché, à quoi ça sert). Le premier motif qui correspond gagne, donc les plus
#: précis d'abord. Un fichier qu'aucun motif ne décrit est tout de même listé : mieux vaut un nom
#: brut qu'un fichier caché.
DESCRIPTIONS: List[Tuple[str, str, str]] = [
    # L'ORDRE DE CETTE TABLE EST L'ORDRE DE PERTINENCE : c'est lui qui classe les fichiers dans la
    # liste, et il suit celui dans lequel on les ouvre. Le résumé d'abord, les journaux en dernier.
    # Ajouter une entrée à la fin la ferait donc apparaître APRÈS les journaux, ce qui est arrivé en
    # ajoutant l'état de transition : `tests/test_lot55.py` vérifie maintenant ce classement.
    #
    # Le motif le PLUS PRÉCIS l'emporte pour la description (voir `specificite`), de sorte qu'un
    # motif général placé n'importe où ne masque pas un motif précis.

    # ---- ce qu'on lit en premier ---------------------------------------------------------------
    ("resume_lilian.txt", "Résumé du calcul",
     "Tout ce qui a été employé, en clair : moteur, niveau, base, solvant, charge, graine, "
     "exhaustivité, et le code de reproductibilité. À joindre à un rapport."),
    ("code_reproductibilite.txt", "Code de reproductibilité",
     "Une ligne qui contient tout ce qui change le résultat. Le coller dans Lilian relance le même "
     "calcul à l'identique."),

    # ---- géométries ------------------------------------------------------------------------------
    ("depart.xyz", "Géométrie de départ", "Les coordonnées telles qu'elles ont été envoyées au moteur."),
    ("input.xyz", "Géométrie de départ", "Les coordonnées envoyées au moteur."),
    ("final.xyz", "Géométrie finale", "Le résultat de l'optimisation, en ångströms."),
    ("xtbopt.xyz", "Géométrie finale (xtb)", "La géométrie optimisée rendue par xtb."),
    ("optts.xyz", "Géométrie de l'état de transition",
     "Le point selle trouvé. À vérifier par les fréquences : un vrai état de transition en a "
     "exactement une imaginaire. C'est aussi le point de départ à reprendre pour un calcul DFT, "
     "car un col GFN2 donne la topologie du chemin, pas une barrière de référence."),
    ("irc.xyz", "Chemin de réaction (IRC)",
     "La descente du col des deux côtés, une image par pas. C'est elle qui dit sur le col de QUELLE "
     "réaction on se trouve : une fréquence imaginaire prouve un col, pas lequel. S'ouvre comme une "
     "animation dans VMD ou PyMOL."),
    ("conformere_*.xyz", "Conformère envoyé au docking",
     "La géométrie exacte d'un conformère avant son docking."),

    # ---- fonctions d'onde --------------------------------------------------------------------------
    ("molden.input", "Fonction d'onde (Molden)",
     "Les orbitales et la base. C'est le fichier à ouvrir dans Multiwfn, Avogadro ou GaussView pour "
     "refaire les orbitales, l'ESP ou une analyse QTAIM de son côté."),
    ("*.molden", "Fonction d'onde (Molden)",
     "Les orbitales et la base, lisibles par Multiwfn, Avogadro ou GaussView."),
    ("*.gbw", "Fonction d'onde (ORCA)", "Fichier binaire d'orbitales d'ORCA."),
    ("*.fchk", "Fonction d'onde (formatted checkpoint)",
     "Orbitales au format texte de Gaussian, lisible par la plupart des analyseurs."),

    # ---- structures ------------------------------------------------------------------------------
    ("*.sdf", "Structure 3D (SDF)",
     "Géométrie avec les ordres de liaison. S'ouvre dans PyMOL, Discovery Studio, Avogadro."),
    ("*.mol2", "Structure 3D (MOL2)", "Géométrie avec types d'atomes et charges."),
    ("*.pdbqt", "Structure pour le docking (PDBQT)",
     "Récepteur ou ligand au format d'AutoDock, avec les types d'atomes et les torsions."),
    ("receptor_fixed.pdb", "Récepteur préparé",
     "La protéine après complétion et protonation : c'est ELLE qui a servi au docking, et non le "
     "fichier d'origine."),
    ("complexe.pdb", "Complexe protéine + pose", "Protéine préparée et meilleure pose dans un seul fichier."),
    ("*.pdb", "Structure (PDB)", "Coordonnées au format PDB."),

    # ---- résultats en tableau ------------------------------------------------------------------------
    ("resultats.csv", "Toutes les molécules du criblage",
     "Chaque molécule avec ses valeurs ET la raison exacte de sa sortie, s'il y en a une. C'est le "
     "fichier qui permet de défendre un filtre : rien n'est écarté en silence."),
    ("survivantes.csv", "Molécules retenues",
     "Celles qui ont passé toute la chaîne de filtres."),
    ("cps.csv", "Points critiques (QTAIM)",
     "Un point critique par ligne, avec sa position, sa nature, ρ, ∇²ρ et l'énergie d'Espinosa. "
     "Les positions sont en ångströms, les dérivées en unités atomiques."),
    ("poses_dock.csv", "Poses du docking",
     "Chaque pose avec son score, son conformère et sa molécule, avant l'analyse topologique."),
    ("*.csv", "Tableau de valeurs", "Les nombres, séparés par des virgules ou des points-virgules."),

    # ---- dynamique -----------------------------------------------------------------------------------
    ("system.xml", "Système OpenMM",
     "Le système sérialisé : champ de force, contraintes, barostat. Avec le PDB de départ, il suffit "
     "à refaire la trajectoire avec n'importe quel OpenMM."),
    ("*.dcd", "Trajectoire", "Les positions au cours du temps, lisibles par VMD, PyMOL ou MDAnalysis."),

    # ---- grilles et figures -------------------------------------------------------------------------
    ("esp_rho.npy", "Grille de densité (carte ESP)",
     "La densité électronique sur la grille fine : c'est elle qui donne la FORME de la surface "
     "d'isodensité sur laquelle le potentiel est peint."),
    ("esp_pot.npy", "Grille du potentiel (carte ESP)",
     "Le potentiel électrostatique sur la grille grossière, en unités atomiques. Il varie lentement "
     "et se contente d'une grille plus lâche, puis il est interpolé sur la surface. Multiplier par "
     "627,5095 pour l'avoir en kcal/mol."),
    ("*.npy", "Grille volumique", "Valeurs sur une grille 3D (densité, potentiel, Fukui)."),
    ("*.png", "Figure", "Image produite par le calcul."),
    ("*.glb", "Modèle 3D", "Surface ou molécule en 3D, ouvrable dans PowerPoint, Word ou un navigateur."),

    # ---- de quoi refaire ------------------------------------------------------------------------------
    ("chaine.json", "Chaîne de criblage",
     "Les blocs, leurs réglages et leurs bornes, dans l'ordre. C'est de quoi refaire le même "
     "criblage ailleurs."),
    ("figures_job_*.pkl", "Travail de figures",
     "Ce qu'il faut pour refaire les figures d'une pose : région QM, points critiques, plan de "
     "projection et réglages. C'est lui que lit le bouton « Personnaliser cette figure »."),
    ("result.json", "Résultat complet (JSON)",
     "Tout ce que Lilian a retenu du calcul. C'est ce fichier qui permet de rouvrir le résultat "
     "sans rien relancer."),
    ("*.inp", "Entrée du moteur", "Le fichier d'entrée exact donné au moteur."),
    ("gradient", "Gradient (format Turbomole)",
     "Énergie et dérivées premières d'un pas d'optimisation. Coordonnées en bohr, gradient en "
     "hartree par bohr."),

    # ---- journaux, EN DERNIER : on y va quand quelque chose a mal tourné -------------------------------
    ("journal*.txt", "Journal du moteur", "Ce que le moteur a écrit pendant le calcul, mot pour mot."),
    ("*.out", "Sortie du moteur", "La sortie brute du moteur de calcul."),
    ("*.log", "Journal", "Journal d'exécution."),

    # ---- fourre-tout ------------------------------------------------------------------------------------
    ("*.xyz", "Coordonnées (XYZ)", "Géométrie en ångströms."),
]


#: Fichiers qu'on ne liste pas : ils n'apprennent rien et encombrent.
IGNORES = ("*.pyc", "__pycache__", "*.lock", ".DS_Store", "*.tmp")


def specificite(motif: str) -> Tuple[int, int]:
    """À quel point un motif est précis. Plus c'est grand, plus il l'emporte.

    POURQUOI CE N'EST PAS L'ORDRE DE LA TABLE QUI DÉCIDE. La table prenait le PREMIER motif qui
    correspond, de sorte qu'un motif général placé avant un motif précis gagnait : `*.npy` répondait
    « grille volumique » pour `esp_pot.npy`, et `*.csv` répondait « tableau de valeurs » pour
    `resultats.csv`. Corriger l'ordre marcherait une fois ; le prochain qui ajoute un motif précis
    retomberait dans le piège sans rien voir, puisque le résultat reste plausible. On classe donc par
    précision : d'abord le nombre de jokers (moins il y en a, mieux c'est), puis la longueur.
    """
    return (-motif.count("*") - motif.count("?"), len(motif))


def _decrire(nom: str) -> Tuple[str, str]:
    import fnmatch
    trouves = [(specificite(m), t, a) for m, t, a in DESCRIPTIONS
               if fnmatch.fnmatch(nom.lower(), m.lower())]
    if not trouves:
        return nom, ""
    trouves.sort(key=lambda x: x[0], reverse=True)
    return trouves[0][1], trouves[0][2]


def _poids(n: int) -> str:
    for unite, seuil in (("Go", 1 << 30), ("Mo", 1 << 20), ("ko", 1 << 10)):
        if n >= seuil:
            return "%.1f %s" % (n / seuil, unite)
    return "%d o" % n


def lister(dossier) -> List[Path]:
    """Les fichiers du calcul, les plus parlants d'abord."""
    import fnmatch
    d = Path(dossier)
    if not d.exists():
        return []
    out = []
    for f in sorted(d.rglob("*")):
        if not f.is_file():
            continue
        if any(fnmatch.fnmatch(f.name, m) for m in IGNORES):
            continue
        out.append(f)
    rang = {m: i for i, (m, _t, _a) in enumerate(DESCRIPTIONS)}

    def cle(f: Path):
        # Le classement suit la table — c'est l'ordre de pertinence voulu — mais parmi les motifs
        # qui correspondent on retient le PLUS PRÉCIS, pour la même raison que `_decrire`.
        candidats = [m for m, _t, _a in DESCRIPTIONS
                     if fnmatch.fnmatch(f.name.lower(), m.lower())]
        if candidats:
            motif = max(candidats, key=specificite)
            return (rang[motif], f.name)
        return (len(DESCRIPTIONS), f.name)

    return sorted(out, key=cle)


# ===================================================================================================
#  Le résumé en texte
# ===================================================================================================
def ecrire_resume(dossier, record: Dict, res: Optional[Dict] = None, projet=None) -> Optional[Path]:
    """Fabrique « resume_lilian.txt » : une page qui dit tout ce qui a servi.

    Ce fichier n'existe pas avant qu'on le demande : il est reconstruit à partir des réglages
    enregistrés avec le résultat, de son code de reproductibilité et de son contenu. Le refaire à
    chaque ouverture coûte quelques millisecondes et garantit qu'il correspond à ce que Lilian sait
    aujourd'hui, plutôt qu'à ce qu'elle savait le jour du calcul.
    """
    d = Path(dossier)
    if not d.exists():
        return None
    from lilian import __version__
    from lilian.ui import relire
    res = res if res is not None else (relire.lire_resultat(record, projet)[0] or {})
    p = relire.parametres(record)
    lignes = [
        _tr("RÉSUMÉ DU CALCUL — Lilian %s") % __version__,
        "=" * 64,
        "",
        _tr("Nom           : %s") % (record.get("title") or "—"),
        _tr("Type          : %s") % (record.get("kind") or "—"),
        _tr("Date          : %s") % (record.get("created") or record.get("date") or "—"),
        _tr("Dossier       : %s") % d,
        "",
        "CODE DE REPRODUCTIBILITÉ",
        "-" * 64,
        str(record.get("code") or "— (ce calcul n'en a pas gardé)"),
        "",
        "RÉGLAGES EMPLOYÉS",
        "-" * 64,
    ]
    if p:
        largeur = max(len(str(k)) for k in p)
        for k in sorted(p):
            lignes.append(_tr("%-*s : %s") % (largeur, k, _court(p[k])))
    else:
        lignes.append(_tr("— aucun réglage enregistré avec ce résultat"))
    resume = record.get("summary") or res.get("summary") or {}
    if isinstance(resume, dict) and resume:
        lignes += ["", "RÉSULTATS PRINCIPAUX", "-" * 64]
        largeur = max(len(str(k)) for k in resume)
        for k in sorted(resume):
            lignes.append(_tr("%-*s : %s") % (largeur, k, _court(resume[k])))
    fichiers = lister(d)
    if fichiers:
        lignes += ["", "FICHIERS DU CALCUL", "-" * 64]
        for f in fichiers:
            titre, _aide = _decrire(f.name)
            lignes.append("%-34s %-34s %s" % (f.relative_to(d), titre, _poids(f.stat().st_size)))
    lignes += [
        "",
        "COMMENT REFAIRE CE CALCUL",
        "-" * 64,
        "Dans Lilian : onglet Reproducibility, colle le code ci-dessus, puis « Appliquer ».",
        "Ailleurs    : la géométrie de départ et le fichier d'entrée du moteur sont dans ce dossier ;",
        "              les réglages ci-dessus disent le niveau, la base, le solvant et la charge.",
        "",
    ]
    cible = d / "resume_lilian.txt"
    cible.write_text("\n".join(lignes), encoding="utf-8")
    return cible


def _court(v, n: int = 200) -> str:
    s = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
    return s if len(s) <= n else s[: n - 1] + "…"


# ===================================================================================================
#  L'onglet
# ===================================================================================================
class PanneauFichiers(QWidget):
    """Liste des fichiers d'un calcul, avec enregistrement un par un ou en archive."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dossier: Optional[Path] = None
        self.record: Dict = {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(7)
        self.intro = QLabel(
            "Tout ce que ce calcul a produit. Les fichiers sont déjà sur le disque : cette liste "
            "sert à les retrouver, à savoir ce que chacun contient, et à les emporter ailleurs pour "
            "refaire ou vérifier le calcul.")
        self.intro.setWordWrap(True)
        self.intro.setStyleSheet("color:#5c6170;font-size:11px;")
        lay.addWidget(self.intro)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Fichier", "Ce que c'est", "Taille", "Rôle"])
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setWordWrap(True)
        e = self.table.horizontalHeader()
        e.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        e.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        e.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        e.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.itemDoubleClicked.connect(lambda *_: self._enregistrer_un())
        lay.addWidget(self.table, 1)

        # Rangée ENROULÉE : trois boutons aux intitulés explicites font 431 pixels, qu'une
        # rangée ordinaire exigerait comme largeur minimale du panneau entier. Ils passent à la
        # ligne quand la place manque, ce qui laisse l'utilisateur rétrécir la fenêtre.
        r = Enrouler(ecart=6)
        self.b_un = QPushButton("Enregistrer le fichier choisi…")
        self.b_un.clicked.connect(self._enregistrer_un)
        r.addWidget(self.b_un)
        self.b_zip = QPushButton("Tout enregistrer (.zip)…")
        self.b_zip.setToolTip("Une archive contenant l'ensemble du dossier de ce calcul.")
        self.b_zip.clicked.connect(self._enregistrer_tout)
        r.addWidget(self.b_zip)
        self.b_dossier = QPushButton("Ouvrir le dossier")
        self.b_dossier.clicked.connect(self._ouvrir_dossier)
        r.addWidget(self.b_dossier)
        lay.addLayout(r)

    # ------------------------------------------------------------------ données
    def poser(self, dossier, record: Optional[Dict] = None, res: Optional[Dict] = None):
        """Montre les fichiers de ce calcul. `record` sert à écrire le résumé."""
        self.dossier = Path(dossier) if dossier else None
        self.record = dict(record or {})
        if self.dossier is not None and self.dossier.exists():
            try:
                ecrire_resume(self.dossier, self.record, res)
            except Exception:
                pass                       # un résumé manquant ne doit pas vider la liste
        self.rafraichir()

    def rafraichir(self):
        self.table.setRowCount(0)
        if self.dossier is None or not self.dossier.exists():
            self.intro.setText("Ce calcul n'a pas de dossier de travail sur le disque.")
            return
        for f in lister(self.dossier):
            titre, aide = _decrire(f.name)
            r = self.table.rowCount()
            self.table.insertRow(r)
            it = QTableWidgetItem(str(f.relative_to(self.dossier)))
            it.setData(Qt.UserRole, str(f))
            self.table.setItem(r, 0, it)
            self.table.setItem(r, 1, QTableWidgetItem(titre))
            taille = QTableWidgetItem(_poids(f.stat().st_size))
            taille.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(r, 2, taille)
            self.table.setItem(r, 3, QTableWidgetItem(aide))
        self.table.resizeRowsToContents()

    # ------------------------------------------------------------------ sorties
    def _choisi(self) -> Optional[Path]:
        it = self.table.item(self.table.currentRow(), 0)
        return Path(it.data(Qt.UserRole)) if it is not None else None

    def _enregistrer_un(self):
        f = self._choisi()
        if f is None:
            QMessageBox.information(self, "Files", "Choisis d'abord un fichier dans la liste.")
            return
        dest, _x = QFileDialog.getSaveFileName(self, "Enregistrer", f.name, _tr("Tous les fichiers (*)"))
        if not dest:
            return
        try:
            shutil.copy2(f, dest)
        except Exception as e:
            QMessageBox.warning(self, "Files", _tr("Le fichier n'a pas pu être copié :\n%s") % tr_erreur(e))

    def _enregistrer_tout(self):
        if self.dossier is None:
            return
        nom = (self.record.get("title") or self.dossier.name).replace(" ", "_")
        dest, _x = QFileDialog.getSaveFileName(self, _tr("Tout enregistrer"), "%s.zip" % nom,
                                               "Archive (*.zip)")
        if not dest:
            return
        try:
            with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
                for f in lister(self.dossier):
                    z.write(f, f.relative_to(self.dossier).as_posix())
        except Exception as e:
            QMessageBox.warning(self, "Files", _tr("L'archive n'a pas pu être écrite :\n%s") % tr_erreur(e))
            return
        QMessageBox.information(self, "Files", _tr("Archive écrite :\n%s") % dest)

    def _ouvrir_dossier(self):
        if self.dossier is None or not self.dossier.exists():
            return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.dossier)))


def ouvrir_fenetre(parent, dossier, record=None, res=None, titre: str = "Files"):
    """Ouvre l'onglet Files dans une fenêtre à part.

    Tous les panneaux n'ont pas d'onglets — le docking range ses pages dans un séparateur, le
    criblage est déjà une fenêtre — et leur en inventer pour y loger les fichiers déplacerait des
    choses qui marchent. Une fenêtre convient, à condition que ce soit LA MÊME partout : c'est le
    rôle de cette fonction, et c'est ce qui évite trois variantes qui divergeraient.

    Rend la fenêtre, ou None quand il n'y a pas de dossier à montrer.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QMessageBox, QVBoxLayout, QWidget
    from pathlib import Path as _P
    d = str(dossier or "")
    if not d or not _P(d).exists():
        QMessageBox.information(parent, titre,
                                _tr("Aucun dossier de résultats : lance d'abord un calcul."))
        return None
    fen = QWidget(parent, Qt.Window)
    fen.setWindowTitle(titre)
    fen.resize(980, 620)
    lay = QVBoxLayout(fen)
    lay.setContentsMargins(0, 0, 0, 0)
    panneau = PanneauFichiers(fen)
    lay.addWidget(panneau)
    try:
        panneau.poser(d, record or {}, res)
    except Exception as e:
        QMessageBox.warning(parent, titre, _tr("Les fichiers n'ont pas pu être listés :\n%s") % tr_erreur(e))
        return None
    fen.show()
    fen.raise_()
    # La fenêtre est gardée sur le parent : sans référence, Python la ramasse aussitôt et elle
    # disparaît avant d'être vue.
    if parent is not None:
        gardees = getattr(parent, "_fenetres_fichiers", None)
        if gardees is None:
            gardees = []
            parent._fenetres_fichiers = gardees
        gardees.append(fen)
    return fen
