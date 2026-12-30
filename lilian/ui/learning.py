"""Fiches d'apprentissage : la liste, le PDF affiché dans Lilian, et son téléchargement.

POURQUOI UN LECTEUR PLUTÔT QU'UN LIEN
-------------------------------------
Ouvrir le PDF dans le lecteur du système marcherait, mais sortirait de Lilian au moment précis où
l'on veut lire une fiche en gardant un calcul sous les yeux. On l'affiche donc ici, page après page,
et le bouton de téléchargement reste là pour qui veut le fichier.

Le rendu passe par Qt PDF, qui arrive avec PySide6 : rien de plus à installer, et la même licence
LGPL-3.0 que le reste de Qt. Si Qt PDF manque à l'appel, on le dit et on propose le téléchargement,
plutôt que d'afficher une page blanche.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QSizePolicy, QSpinBox, QVBoxLayout,
                               QWidget)

from lilian import i18n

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



def dossier_fiches() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base / "assets" / "learning"


#: (clé, titre affiché, {langue: nom de fichier}). Une seule fiche pour l'instant ; la liste est
#: faite pour en accueillir d'autres sans toucher au reste.
FICHES: List[Tuple[str, str, dict]] = [
    ("lilian", "Lilian", {"fr": "Lilian_FR.pdf", "en": "Lilian_EN.pdf"}),
]


def fiches_disponibles() -> List[Tuple[str, str, dict]]:
    """Celles dont au moins un fichier existe vraiment : on ne propose pas ce qu'on n'a pas."""
    d = dossier_fiches()
    out = []
    for cle, titre, fichiers in FICHES:
        presents = {lang: nom for lang, nom in fichiers.items() if (d / nom).exists()}
        if presents:
            out.append((cle, titre, presents))
    return out


# ===================================================================================================
#  Rendu d'un PDF
# ===================================================================================================
class _Rendu:
    """Transforme les pages d'un PDF en images.

    Le moteur est QtPdf, livré avec PySide6 : aucune dépendance de plus à installer, et il est
    sous LGPL-3.0 comme le reste de Qt.

    Un mot sur ce qui n'est PAS employé ici. PyMuPDF rendrait ces pages tout aussi bien, mais il
    est sous AGPL-3.0 : l'importer obligerait Lilian entière à passer sous AGPL-3.0, puisque la
    licence s'étend à tout programme qui édite un lien avec la bibliothèque. Pour afficher dix
    pages de fiches, le prix serait absurde. Si quelqu'un reprend ce fichier : ne remettez pas
    `import fitz` sans avoir lu l'AGPL en entier.
    """

    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)
        self.moteur = ""
        self._qt = None
        try:
            from PySide6.QtPdf import QPdfDocument
            self._qt = QPdfDocument(None)
            self._qt.load(str(self.chemin))
            self.moteur = "qtpdf"
        except Exception:
            self.moteur = ""

    def pages(self) -> int:
        if self.moteur == "qtpdf":
            return int(self._qt.pageCount())
        return 0

    def image(self, n: int, largeur: int) -> Optional[QImage]:
        """Page `n` (à partir de 0) rendue à la largeur demandée."""
        try:
            if self.moteur == "qtpdf":
                from PySide6.QtCore import QSize
                taille = self._qt.pagePointSize(n)
                h = int(largeur * max(taille.height(), 1.0) / max(taille.width(), 1.0))
                return self._qt.render(n, QSize(int(largeur), h))
        except Exception:
            return None
        return None


# ===================================================================================================
#  La fenêtre
# ===================================================================================================
class FenetreFiches(QWidget):
    """Liste des fiches, choix de la langue, lecture page par page, téléchargement."""

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Learning")
        self.resize(1000, 860)
        self._rendu: Optional[_Rendu] = None
        self._chemin: Optional[Path] = None
        self._pages: List[QLabel] = []
        self._bati()
        self._remplir()

    def _bati(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        haut = QHBoxLayout()
        haut.addWidget(QLabel("Fiche"))
        self.cb_fiche = QComboBox()
        self.cb_fiche.setMinimumWidth(190)
        self.cb_fiche.currentIndexChanged.connect(self._fiche_change)
        haut.addWidget(self.cb_fiche)
        haut.addSpacing(14)
        haut.addWidget(QLabel("Langue"))
        self.cb_langue = QComboBox()
        self.cb_langue.setMinimumWidth(150)
        self.cb_langue.currentIndexChanged.connect(self._charger)
        haut.addWidget(self.cb_langue)
        haut.addStretch(1)
        self.b_pdf = QPushButton("Download PDF")
        self.b_pdf.setToolTip("Enregistre le fichier PDF là où tu veux.")
        self.b_pdf.clicked.connect(self._telecharger)
        haut.addWidget(self.b_pdf)
        self.b_ext = QPushButton("Ouvrir dans le lecteur du système")
        self.b_ext.clicked.connect(self._ouvrir_dehors)
        haut.addWidget(self.b_ext)
        lay.addLayout(haut)

        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#5c6170;font-size:11px;")
        lay.addWidget(self.etat)

        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.pile = QWidget()
        self.pile_lay = QVBoxLayout(self.pile)
        self.pile_lay.setContentsMargins(0, 0, 0, 0)
        self.pile_lay.setSpacing(14)
        self.pile_lay.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.zone.setWidget(self.pile)
        lay.addWidget(self.zone, 1)

        bas = QHBoxLayout()
        bas.addWidget(QLabel("Largeur"))
        self.sp_larg = QSpinBox()
        self.sp_larg.setRange(500, 2400)
        self.sp_larg.setSingleStep(100)
        self.sp_larg.setValue(900)
        self.sp_larg.setSuffix(" px")
        self.sp_larg.valueChanged.connect(self._redessiner)
        bas.addWidget(self.sp_larg)
        bas.addStretch(1)
        lay.addLayout(bas)

    # ------------------------------------------------------------------ données
    def _remplir(self):
        self.cb_fiche.blockSignals(True)
        self.cb_fiche.clear()
        for cle, titre, fichiers in fiches_disponibles():
            self.cb_fiche.addItem(titre, (cle, fichiers))
        self.cb_fiche.blockSignals(False)
        self._fiche_change()

    def _fiche_change(self):
        d = self.cb_fiche.currentData()
        self.cb_langue.blockSignals(True)
        self.cb_langue.clear()
        if d:
            _cle, fichiers = d
            noms = {"fr": "Lilian FR", "en": "Lilian EN"}
            for lang in ("fr", "en"):
                if lang in fichiers:
                    self.cb_langue.addItem(noms.get(lang, lang.upper()), lang)
            # On propose d'abord la langue de l'interface : c'est celle qu'il lira.
            i = self.cb_langue.findData(i18n.lang())
            if i >= 0:
                self.cb_langue.setCurrentIndex(i)
        self.cb_langue.blockSignals(False)
        self._charger()

    def _charger(self):
        d = self.cb_fiche.currentData()
        lang = self.cb_langue.currentData()
        if not d or not lang:
            return
        _cle, fichiers = d
        self._chemin = dossier_fiches() / fichiers[lang]
        self._rendu = _Rendu(self._chemin)
        if not self._rendu.moteur:
            self.etat.setText(
                "Aucun lecteur de PDF n'est disponible dans cette installation : le fichier ne peut "
                "pas être affiché ici. Les deux boutons ci-dessus permettent de l'enregistrer ou de "
                "l'ouvrir dans le lecteur du système.")
            self._vider()
            return
        self.etat.setText("%s — %d pages (%s)" % (self._chemin.name, self._rendu.pages(),
                                                  self._rendu.moteur))
        self._redessiner()

    def _vider(self):
        while self.pile_lay.count():
            it = self.pile_lay.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        self._pages = []

    def _redessiner(self):
        """Dessine les pages une par une, sans bloquer l'interface.

        Un document de dix pages rendu d'un coup fige la fenêtre une seconde ou deux, et l'on croit
        qu'elle a planté. Chaque page est donc posée au tour suivant de la boucle d'événements : la
        première apparaît tout de suite, les autres se remplissent pendant qu'on la lit.
        """
        if self._rendu is None or not self._rendu.moteur:
            return
        self._vider()
        n = self._rendu.pages()
        larg = int(self.sp_larg.value())
        for i in range(n):
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            lab.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            lab.setStyleSheet("background:#ffffff;border:1px solid #d8dbe2;")
            lab.setFixedWidth(larg)
            lab.setFixedHeight(int(larg * 1.414))
            self.pile_lay.addWidget(lab)
            self._pages.append(lab)
        self._suivante(0, larg)

    def _suivante(self, i: int, larg: int):
        if i >= len(self._pages) or self._rendu is None:
            return
        img = self._rendu.image(i, larg)
        if img is not None and not img.isNull():
            self._pages[i].setFixedHeight(img.height())
            self._pages[i].setPixmap(QPixmap.fromImage(img))
        QTimer.singleShot(0, lambda: self._suivante(i + 1, larg))

    # ------------------------------------------------------------------ sorties
    def _telecharger(self):
        if self._chemin is None or not self._chemin.exists():
            return
        dest, _f = QFileDialog.getSaveFileName(self, "Download PDF", self._chemin.name,
                                               "PDF (*.pdf)")
        if not dest:
            return
        try:
            shutil.copy2(self._chemin, dest)
        except Exception as e:
            QMessageBox.warning(self, "Learning", _tr("Le fichier n'a pas pu être écrit :\n%s") % tr_erreur(e))
            return
        QMessageBox.information(self, "Learning", _tr("Fiche enregistrée :\n%s") % dest)

    def _ouvrir_dehors(self):
        if self._chemin is None or not self._chemin.exists():
            return
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._chemin)))
