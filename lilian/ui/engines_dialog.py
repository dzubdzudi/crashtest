"""Fenêtre « Moteurs de calcul » : état de chaque composant embarqué (xtb, PySCF, docking, MD) et diagnostic détaillé."""
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from lilian.engines import manager

def _tr(s):
    """Traduit une PARTIE d'un texte assemblé, avant l'assemblage.

    Le texte entier ne peut pas figurer dans un dictionnaire : il change avec ce qu'on y insère —
    un nombre, une liste de composants, le nom d'une figure. Les parties fixes, elles, se retrouvent.
    """
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s


# (clé de manager.status(), étiquette, à quoi ça sert)
# (clé de manager.status(), étiquette, à quoi ça sert, licence)
COMPONENTS = [
    ("xtb", "xtb", "semi-empirique GFN-FF / GFN1 / GFN2", "LGPL-3.0"),
    ("pyscf", "PySCF", "DFT, HF, MP2, CCSD(T), RMN GIAO", "Apache-2.0"),
    ("d3", "simple-dftd3", "correction de dispersion D3(BJ)", "LGPL-3.0"),
    ("geometric", "geomeTRIC", "optimisation de géométrie en coordonnées internes", "BSD-3"),
    ("nmr", "pyscf-properties", "écrans RMN (GIAO)", "Apache-2.0"),
    ("vina", "AutoDock Vina", "docking (exécutable embarqué)", "Apache-2.0"),
    # smina est un fork d'AutoDock Vina : sa base vient de Vina, sous Apache-2.0, mais le projet
    # lui-même se déclare sous GPL-2.0, et c'est cette licence qui gouverne le tout une fois
    # distribué. Certains canaux de paquets l'étiquettent « Apache-2.0 » — l'étiquette de la base,
    # pas celle de l'ensemble — et c'est de là que venait l'erreur affichée ici.
    ("smina", "smina", "docking des métalloprotéines (fork de Vina, score personnalisable) — "
                       "base AutoDock Vina sous Apache-2.0", "GPL-2.0"),
    ("openbabel", "Open Babel (facultatif)",
     "filet de secours : employé seulement si Meeko refuse une structure, ou si PDBFixer est absent",
     "GPL-2.0"),
    ("meeko", "Meeko", "préparation récepteur / ligand en PDBQT (Vina)", "LGPL-2.1"),
    ("pdbfixer", "PDBFixer", "complétion et protonation des structures", "MIT"),
    ("openmm", "OpenMM", "dynamique moléculaire, SMD, umbrella sampling", "MIT / LGPL"),
    ("openff", "OpenFF Toolkit", "paramétrage des ligands pour la MD", "MIT"),
    ("interchange", "OpenFF Interchange", "construction du système MD protéine + ligand", "MIT"),
    ("mdtraj", "MDTraj", "lecture et analyse des trajectoires", "LGPL-2.1"),
    # Les trois maillons de la dynamique AVEC LIGAND, qui manquaient à cette liste alors qu'ils
    # décident de sa réussite. L'absence de lxml, en particulier, ne se découvrait qu'après la
    # solvatation : openmmforcefields s'importe très bien sans lui et ne le réclame qu'au moment
    # d'écrire le modèle de résidu du ligand.
    ("openmmforcefields", "openmmforcefields", "modèle de résidu du ligand pour OpenMM", "MIT"),
    ("lxml", "lxml", "écriture du modèle de résidu (exigé par openmmforcefields)", "BSD-3"),
    ("nagl", "OpenFF NAGL", "charges partielles du ligand quand AM1-BCC est indisponible", "MIT"),
]


class CheckThread(QThread):
    """Les versions sont lues en lançant le python des moteurs : on le fait hors du fil de l'interface."""
    done = Signal(object)

    def run(self):
        try:
            self.done.emit(manager.versions())
        except Exception as e:
            self.done.emit({"erreur": str(e)})


class PanneauMoteurs(QWidget):
    """L'état des moteurs embarqués, leurs versions réelles et le diagnostic.

    C'ÉTAIT UNE FENÊTRE À PART, dans le menu DFT. Elle n'avait rien à y faire : on n'y va pas pour
    calculer, on y va pour savoir ce que Lilian a sous le capot — exactement la question de
    l'onglet Info. C'est donc un widget, logé dans Info comme sous-onglet. La fenêtre
    `EnginesDialog` reste définie plus bas, pour le code et les tests qui l'ouvraient encore.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setTextFormat(Qt.RichText)
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        if manager.is_bundled():
            info = QLabel(_tr("Tous les moteurs sont <b>inclus dans Lilian</b> (dossier <code>") + str(manager.env_dir()) +
                          "</code>) : <b>rien à télécharger, rien à installer, aucun bouton à cliquer</b>. "
                          "Tout fonctionne hors ligne.")
        else:
            info = QLabel("Lilian ne trouve pas son dossier <code>engines</code> : tu l'exécutes depuis les sources. "
                          "Dans l'installeur Windows tout est déjà là ; depuis les sources, lance une fois "
                          "<code>python tools/build_engines.py engines</code> (c'est le script qu'utilise la "
                          "compilation, à l'identique).")
        info.setWordWrap(True)
        info.setTextFormat(Qt.RichText)
        v.addWidget(info)
        row = QHBoxLayout()
        self.b_chk = QPushButton("Vérifier et lire les versions")
        self.b_chk.clicked.connect(self._check)
        row.addWidget(self.b_chk)
        self.b_diag = QPushButton("Diagnostic complet (à copier-coller)")
        self.b_diag.setToolTip("Relevé brut de ce que contient le dossier des moteurs : c'est ce texte qu'il faut "
                               "envoyer quand un composant manque")
        self.b_diag.clicked.connect(self._diagnostic)
        row.addWidget(self.b_diag)
        self.b_copy = QPushButton("Copier")
        self.b_copy.clicked.connect(self._copy)
        row.addWidget(self.b_copy)
        self.b_lic = QPushButton("Licences")
        self.b_lic.clicked.connect(self._licences)
        row.addWidget(self.b_lic)
        row.addStretch()
        v.addLayout(row)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        v.addWidget(self.log, 1)
        self.thread = None
        self._refresh()
        s = manager.status()
        if not all(s.values()):                 # quelque chose manque : on montre le diagnostic d'emblée
            self._diagnostic()

    def _refresh(self):
        s = manager.status()
        def mark(b):
            return "<span style='color:#2a9d3f'>✔</span>" if b else "<span style='color:#c33'>✘</span>"
        # Le libellé et le RÔLE sont du français dans la table des composants : ils se traduisent
        # avant d'entrer dans la ligne. La licence, elle, est un identifiant (« LGPL-2.1 ») et ne
        # se traduit pas.
        rows = "".join(f"<tr><td>{mark(s.get(k, False))}</td><td><b>{_tr(lab)}</b></td>"
                       f"<td>{_tr(what)}</td><td><i>{lic}</i></td></tr>"
                       for k, lab, what, lic in COMPONENTS)
        missing = [_tr(lab) for k, lab, _w, _l in COMPONENTS if not s.get(k, False)]
        # Le paragraphe d'explication se traduit D'UN BLOC. Il était auparavant rattrapé par des
        # morceaux — « contient », « et », « : c'est là qu'est écrite… » —, et c'est un de ces
        # morceaux qui a fini par couper une phrase sans rapport ailleurs dans le logiciel.
        explication = _tr(
            "<p>Le diagnostic ci-dessous dit où Lilian cherche et ce qu'il trouve réellement. "
            "Si tu compiles sur GitHub, l'artefact <b>Lilian-build-logs</b> contient "
            "<code>logs/engines.txt</code> et <code>engines/BUILD_REPORT.txt</code> : c'est là "
            "qu'est écrite la raison exacte.</p>")
        head = (_tr("<h3 style='color:#2a9d3f'>Tous les composants sont présents.</h3>")
                if not missing
                else (f"<h3 style='color:#c33'>{_tr('Manquant :')} {', '.join(missing)}</h3>"
                      + explication))
        self.status.setText(head + "<table cellspacing='2' cellpadding='2'>" + rows + "</table>")

    def _check(self):
        self._refresh()
        self.b_chk.setEnabled(False)
        self.log.appendPlainText(_tr("Lecture des versions (lancement du python des moteurs)…"))
        self.thread = CheckThread()
        self.thread.done.connect(self._versions)
        self.thread.start()

    def _versions(self, v):
        self.b_chk.setEnabled(True)
        self.log.appendPlainText("Versions : " + (", ".join(f"{k} {x}" for k, x in v.items()) or "aucun moteur trouvé"))
        self.log.appendPlainText("Composants : " + ", ".join(f"{k} {'✔' if ok else '✘'}"
                                                             for k, ok in manager.status().items()))
        rep = manager.root() / "BUILD_REPORT.txt"
        if rep.exists():
            self.log.appendPlainText(_tr("\n--- rapport de compilation ---\n") + rep.read_text(encoding="utf-8",
                                                                                          errors="replace"))

    def _diagnostic(self):
        """Affiche le relevé brut du dossier des moteurs, puis VÉRIFIE par un import réel.

        La liste des composants manquants est d'abord établie sur l'existence d'un dossier, ce qui
        est instantané mais faillible : un paquet installé peut ranger son code ailleurs que là où
        on le cherche, et il était alors déclaré absent — OpenMM et PDBFixer figuraient parmi les
        absents sur une installation où la dynamique moléculaire tournait très bien.

        Ici seulement, on importe pour de bon. C'est la preuve la plus forte — un paquet qui
        s'importe EST là — et c'est l'endroit où le prix en vaut la peine : on vient justement de
        chercher pourquoi quelque chose ne marche pas. La table est ensuite redessinée avec cette
        réponse-là.
        """
        self.log.appendPlainText(_tr("=== DIAGNOSTIC DES MOTEURS ==="))
        try:
            self.log.appendPlainText(manager.diagnostic())
        except Exception as e:
            self.log.appendPlainText(_tr("diagnostic impossible : %s") % tr_erreur(e))
        try:
            manquants = [manager.MODULE_DE_CLE[k] for k, _l, _w, _li in COMPONENTS
                         if k in manager.MODULE_DE_CLE and not manager.status().get(k, False)]
            if manquants:
                essais = manager.probe_modules(manquants)
                self.log.appendPlainText(_tr("--- VÉRIFICATION PAR IMPORT RÉEL ---"))
                for mod, err in sorted(essais.items()):
                    # La raison vient du cache, où elle est rangée NON TRADUITE : c'est ici,
                    # où la langue courante est connue, qu'elle se traduit.
                    self.log.appendPlainText("  %-24s %s"
                                             % (mod, _tr(err) if err else _tr("s'importe")))
                # Un import réussi corrige la table : `status()` en tient compte désormais.
                if any(e == "" for e in essais.values()):
                    self._refresh()
        except Exception as e:
            self.log.appendPlainText(_tr("vérification par import impossible : %s") % tr_erreur(e))
        self.log.appendPlainText("")
        self.log.verticalScrollBar().setValue(0)

    def _copy(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.log.toPlainText())
        self.log.appendPlainText(_tr("\n(texte du journal copié dans le presse-papiers)"))

    def _licences(self):
        """Liste complète des paquets embarqués avec leur licence, écrite à la compilation."""
        for name in ("THIRD_PARTY_LICENSES.txt", "THIRD_PARTY.tsv"):
            f = manager.root() / name
            if f.exists():
                self.log.appendPlainText(f"\n--- {name} ---\n"
                                         + f.read_text(encoding="utf-8", errors="replace")[:20000])
                return
        self.log.appendPlainText(_tr("Le relevé des licences est écrit à la compilation (engines/THIRD_PARTY_LICENSES.txt) "
                                 "et n'est pas présent ici. Les licences de chaque composant sont listées ci-dessus, "
                                 "et le détail complet est dans Info → Détails."))


class EnginesDialog(QDialog):
    """Enveloppe : le contenu vit désormais dans `PanneauMoteurs`, affiché dans Info."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Moteurs de calcul")
        self.resize(760, 600)
        v = QVBoxLayout(self)
        self.panneau = PanneauMoteurs(self)
        v.addWidget(self.panneau)

    def __getattr__(self, nom):
        """Les anciens appels (`.log`, `._check`, `._refresh`…) continuent de fonctionner."""
        if nom == "panneau":
            raise AttributeError(nom)
        return getattr(self.panneau, nom)
