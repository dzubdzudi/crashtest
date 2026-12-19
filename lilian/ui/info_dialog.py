from PySide6.QtWidgets import QDialog, QTabWidget, QTextBrowser, QVBoxLayout

from lilian import AUTHOR, __version__
from lilian.i18n import t
from lilian.changelog import changelog_html
from lilian.ui.details import details_html

# Relevé court affiché dans l'onglet « Infos ». Le relevé COMPLET (auteurs, versions, rôle) est dans
# lilian/changelog.py et s'affiche dans l'onglet « Journal et crédits ».
# (nom, licence, référence, embarqué ?)
COMPONENTS = [
    ("RDKit", "BSD-3-Clause", "rdkit.org — dessin 2D, champs de force MMFF94/UFF, plongement ETKDGv3, SMILES, logP (Crippen)", True),
    ("Qt for Python (PySide6)", "LGPL-3.0", "qt.io", True),
    ("NumPy", "BSD-3-Clause", "Harris et al., Nature 2020, 585, 357", True),
    ("xtb", "LGPL-3.0", "Bannwarth, Ehlert, Grimme, J. Chem. Theory Comput. 2019, 15, 1652 (GFN2-xTB) — inclus dans l'installeur", True),
    ("PySCF", "Apache-2.0", "Sun et al., J. Chem. Phys. 2020, 153, 024109 — inclus dans l'installeur", True),
    ("simple-dftd3", "LGPL-3.0", "Grimme et al., J. Comput. Chem. 2011, 32, 1456 (D3(BJ)) — inclus", True),
    ("geomeTRIC", "BSD-3-Clause", "Wang & Song, J. Chem. Phys. 2016, 144, 214108 — inclus", True),
    ("OpenMM", "MIT / LGPL", "Eastman et al., PLoS Comput. Biol. 2017, 13, e1005659 — inclus (MD, SMD, umbrella)", True),
    ("openmmforcefields / OpenFF", "MIT", "Boothroyd et al., J. Chem. Theory Comput. 2023, 19, 3251 — inclus", True),
    ("MDTraj", "LGPL-2.1", "McGibbon et al., Biophys. J. 2015, 109, 1528 — inclus", True),
    ("AutoDock Vina", "Apache-2.0", "Trott & Olson, J. Comput. Chem. 2010, 31, 455 ; Eberhardt et al., J. Chem. Inf. Model. 2021, 61, 3891 — exécutable inclus", True),
    ("smina", "Apache-2.0", "Koes, Baumgartner, Camacho, J. Chem. Inf. Model. 2013, 53, 1893 — inclus (métalloprotéines)", True),
    ("Open Babel", "GPL-2.0", "O'Boyle et al., J. Cheminform. 2011, 3, 33 — inclus (lecture des formats pour smina)", True),
    ("Meeko", "LGPL-2.1", "Forli Lab, github.com/forlilab/Meeko — inclus", True),
    ("PDBFixer", "MIT", "github.com/openmm/pdbfixer — inclus", True),
]


class InfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(t("info"))
        self.resize(820, 680)
        from lilian.chem import rdkit_bridge as rb
        rows = "".join(
            f"<tr><td><b>{n}</b>{' ' + rb.version() if n == 'RDKit' and ok is True else ''}</td><td>{l}</td><td>{r}</td>"
            f"<td>{'✔' if ok else '(à venir)'}</td></tr>"
            for n, l, r, ok in COMPONENTS)
        info = QTextBrowser()
        from lilian.engines import manager
        st = manager.status()
        ready = sum(1 for v in st.values() if v)
        state = (f"<p><b>Moteurs embarqués :</b> {ready}/{len(st)} présents "
                 f"({', '.join(k for k, v in sorted(st.items()) if v) or 'aucun'}). "
                 f"Rien à installer : tout est livré avec Lilian. "
                 f"Détail et licences : menu <i>DFT → Moteurs de calcul…</i></p>")
        info.setHtml(
            f"<h2>Lilian {__version__}</h2><p>{AUTHOR} — GPL-3.0</p>"
            + state
            + f"<h3>{t('dev')}</h3><p>{t('dev_text')}</p>"
            + f"<h3>Inspirations</h3><p>Les outils et icônes de la vue 3D (navigation, crayon, gomme, sélection de zone, déplacement, "
            + f"mesure) sont inspirés d'<b>Avogadro 2</b> (Hanwell et al., J. Cheminform. 2012, 4, 17). "
            + f"Le tableau périodique « Can I lick it? » reprend l'idée d'un mème : "
            + f"<i>humour uniquement, aucun conseil de sécurité</i>.</p>"
            + f"<h3>Logiciels intégrés / Bundled software</h3><table cellspacing='6'>{rows}</table>"
            + f"<p>Le détail complet des méthodes est dans l'onglet <b>Détails</b> ; l'historique des modifications "
            + f"et les crédits complets (auteurs, versions, licences, rôle de chaque logiciel) sont dans l'onglet "
            + f"<b>Journal et crédits</b>.</p>")
        det = QTextBrowser()
        det.setHtml(details_html())
        log = QTextBrowser()
        log.setHtml(changelog_html())
        tabs = QTabWidget()
        tabs.addTab(info, "Infos")
        tabs.addTab(det, "Détails")
        tabs.addTab(log, "Journal et crédits")
        lay = QVBoxLayout(self)
        lay.addWidget(tabs)
