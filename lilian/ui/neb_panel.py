# -*- coding: utf-8 -*-
"""Page NEB : bande élastique entre une structure initiale et une structure finale.

POURQUOI UNE PAGE À PART. La bande élastique ne se règle pas comme les autres calculs : elle
demande DEUX géométries, et non une seule. Tant qu'elle figurait parmi les cases à cocher du
niveau de théorie, elle n'avait aucun endroit où recevoir la seconde, et le logiciel finissait par
réclamer un fichier au lancement — sans dire lequel, ni dans quel repère, ni dans quel ordre
d'atomes. C'est précisément ce qui la rendait inutilisable.

CE QUE LA PAGE MONTRE. À gauche la structure de départ, à droite celle d'arrivée, une flèche entre
les deux pour dire le sens de la réaction, et sous chacune le moyen de la remplir : reprendre le
dessin courant, ou lire un fichier. Les deux doivent porter LE MÊME NOMBRE D'ATOMES, DANS LE MÊME
ORDRE — la bande interpole atome par atome, et deux ordres différents donneraient un chemin où les
atomes se traversent. La page le vérifie et le dit avant de lancer, plutôt que de laisser le
calcul partir et rendre un chemin absurde.
"""
from typing import Callable, Dict, List, Optional

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QFrame,
                               QGroupBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSpinBox,
                               QVBoxLayout, QWidget)

from lilian.chem.molecule import Molecule

def tr_erreur(e) -> str:
    """Traduit le texte d'une exception avant de le montrer (voir traduction.py)."""
    from lilian.traduction import tr_erreur as _f
    return _f(e)


def _tr(s: str) -> str:
    """Traduit un texte peint ou posé ici. Correspondance EXACTE : un texte inconnu traverse intact."""
    from lilian.traduction import tr_texte
    return tr_texte(s) or s


class _Fleche(QWidget):
    """La flèche entre les deux vues : elle dit le sens, du réactif vers le produit."""

    def __init__(self):
        super().__init__()
        self.setFixedWidth(42)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = self.height() / 2.0
        p.setPen(QColor(90, 90, 90))
        p.drawLine(6, int(y), self.width() - 10, int(y))
        for dy in (-5, 5):
            p.drawLine(self.width() - 10, int(y), self.width() - 17, int(y + dy))


class _Vue(QGroupBox):
    """Une des deux extrémités : une vue 3D, et de quoi la remplir."""

    change = Signal()

    def __init__(self, titre: str, couleur: str, prendre: Callable[[], Optional[Molecule]]):
        super().__init__(titre)
        self.setStyleSheet("QGroupBox{font-weight:600;color:%s;}" % couleur)
        self._prendre = prendre
        self._source = ""
        # LA VUE A TOUJOURS UNE MOLÉCULE, MÊME VIDE.
        #
        # Sans cela, dessiner dans ce volet n'avait nulle part où aller : seuls « Reprendre le
        # dessin » et « Fichier… » renseignaient la structure, si bien qu'une extrémité dessinée
        # ici à la main n'était jamais enregistrée. Le panneau se croyait vide, réclamait en rouge
        # de remplir les deux bouts, et refusait de lancer — alors que les deux molécules étaient
        # sous les yeux. En ajoutant les outils d'édition à ces vues, j'avais oublié de brancher
        # leur retour.
        self.mol: Optional[Molecule] = Molecule()
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(4)
        from lilian.ui.view3d import View3D
        self.vue = View3D(QColor(255, 255, 255))
        # LA BARRE D'OUTILS RESTE : ON ÉDITE ICI.
        #
        # Je l'avais masquée en pensant que ces vues servaient seulement à REGARDER les deux
        # extrémités. C'était faux : régler un chemin, c'est déplacer un atome, en retirer un,
        # corriger un angle — et sans outils on ne pouvait rien faire de ce qu'on voit.
        #
        # LA SPHÈRE ARMILLAIRE, elle, part. Ce globe translucide occupe un coin de chaque vue pour
        # donner une orientation qu'on lit déjà sur la molécule, et sur deux vues côte à côte il
        # prend deux fois la place pour deux fois la même chose.
        if getattr(self.vue, "gizmo", None) is not None:
            self.vue.gizmo.size = 0
        # LES DEUX VUES SONT LE CŒUR DE LA PAGE, PAS UNE VIGNETTE.
        #
        # On règle un NEB en regardant les deux géométries et en les tournant : à deux cents
        # pixels de haut, on ne distingue ni les atomes ni l'orientation d'un groupe. Le plancher
        # est haut, et le facteur d'étirement leur donne tout l'espace que la fenêtre libère.
        self.vue.setMinimumHeight(360)
        self.vue.setMinimumWidth(300)
        self.vue.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        v.addWidget(self.vue, 1)
        self.etat = QLabel(_tr("vide"))
        self.etat.setStyleSheet("font-size:11px;color:#666;")
        v.addWidget(self.etat)
        h = QHBoxLayout()
        h.setSpacing(4)
        self.b_prendre = QPushButton(_tr("Reprendre le dessin"))
        self.b_prendre.setToolTip(_tr("Copie ici la molécule actuellement dessinée en 2D."))
        self.b_fichier = QPushButton(_tr("Fichier…"))
        h.addWidget(self.b_prendre)
        h.addWidget(self.b_fichier)
        v.addLayout(h)
        self.b_prendre.clicked.connect(self._depuis_dessin)
        self.b_fichier.clicked.connect(self._depuis_fichier)
        self.vue.set_molecule(self.mol)
        self._ecouter(self.mol)
        self._rafraichir("")

    # -- suivi des modifications faites DANS cette vue ----------------------------------------
    def _ecouter(self, mol: Optional[Molecule]) -> None:
        """Fait suivre au panneau toute modification de la molécule affichée."""
        if mol is not None and self._sur_edition not in mol.listeners:
            mol.listeners.append(self._sur_edition)

    def _sur_edition(self, *_args) -> None:
        """Appelé à chaque édition dans la vue : l'état affiché et la validation suivent."""
        self._rafraichir(self._source)
        self.change.emit()

    def _rafraichir(self, source: str = "") -> None:
        """Réécrit la ligne d'état à partir de ce que contient RÉELLEMENT la vue."""
        mol = self.mol
        if mol is None or not mol.atoms:
            self.etat.setText(_tr("vide"))
            return
        formule = "".join(sorted({a.el for a in mol.atoms}))
        self.etat.setText(_tr("%d atomes (%s)%s")
                          % (len(mol.atoms), formule, (" — " + source) if source else ""))

    def remplie(self) -> bool:
        """Cette extrémité porte-t-elle une structure utilisable ?"""
        return bool(self.mol is not None and self.mol.atoms)

    # -- remplissage -------------------------------------------------------------------------
    def poser(self, mol: Optional[Molecule], source: str = ""):
        """Pose une COPIE de la molécule dans cette vue.

        POURQUOI UNE COPIE. « Reprendre le dessin » rend l'objet molécule du logiciel lui-même.
        Posé tel quel dans les deux vues, c'est le MÊME objet des deux côtés : déplacer un atome
        à gauche le déplaçait à droite, et les deux extrémités du chemin restaient identiques
        quoi qu'on fasse — ce qui rend la bande élastique sans objet, puisqu'elle relie deux
        géométries différentes.

        La copie isole aussi le dessin principal : on peut retravailler une extrémité ici sans
        toucher à la molécule ouverte dans Lilian.
        """
        import copy
        # UNE MOLÉCULE VIDE PLUTÔT QUE RIEN : la vue doit rester éditable après un effacement,
        # et son contenu doit continuer d'être suivi.
        self.mol = copy.deepcopy(mol) if mol is not None else Molecule()
        self._source = source
        self.vue.set_molecule(self.mol)
        self._ecouter(self.mol)
        self._rafraichir(source)
        self.change.emit()

    def _depuis_dessin(self):
        m = self._prendre()
        if m is None or not m.atoms:
            self.etat.setText(_tr("Rien n'est dessiné pour l'instant."))
            return
        self.poser(m, _tr("repris du dessin"))

    def _depuis_fichier(self):
        chemin, _ = QFileDialog.getOpenFileName(
            self, _tr("Structure"), "", _tr("Structures (*.xyz *.sdf *.mol *.pdb);;Tous (*)"))
        if not chemin:
            return
        try:
            from pathlib import Path
            from lilian.chem import rdkit_bridge as rb
            m = rb.read_molecule(Path(chemin))
        except Exception as e:
            self.etat.setText(_tr("Lecture impossible : %s") % tr_erreur(e))
            return
        self.poser(m, chemin.rsplit("/", 1)[-1].rsplit("\\", 1)[-1])


class PanneauNEB(QWidget):
    """Réglages et lancement d'une bande élastique.

    Le panneau ne lance rien lui-même : il décrit le calcul et émet `demande`. C'est le panneau de
    calcul qui possède le fil d'exécution, le dossier de travail et le code de reproductibilité, et
    deux chemins de lancement concurrents finiraient par diverger.
    """

    demande = Signal(dict)

    def __init__(self, prendre_molecule: Callable[[], Optional[Molecule]], parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 8)
        v.setSpacing(8)

        # ---- en-tête : variante et niveau de théorie
        haut = QHBoxLayout()
        haut.setSpacing(8)
        self.cb_variante = QComboBox()
        self.cb_variante.addItem(_tr("NEB-CI (image grimpante)"), True)
        self.cb_variante.addItem(_tr("NEB (bande simple)"), False)
        self.cb_variante.setToolTip(_tr(
            "L'image grimpante abandonne le ressort au sommet et remonte jusqu'au col : elle rend "
            "une géométrie utilisable comme départ d'une recherche d'état de transition. Sans "
            "elle, le col tombe entre deux images."))
        self.cb_theorie = QComboBox()
        self.cb_theorie.addItem("GFN2-xTB", "gfn2")
        self.cb_theorie.addItem("GFN1-xTB", "gfn1")
        self.cb_theorie.addItem("GFN-FF", "gfnff")
        haut.addWidget(QLabel(_tr("Méthode")))
        haut.addWidget(self.cb_variante, 1)
        haut.addWidget(QLabel(_tr("Niveau de théorie")))
        haut.addWidget(self.cb_theorie, 1)
        v.addLayout(haut)

        # ---- les deux extrémités
        milieu = QHBoxLayout()
        milieu.setSpacing(4)
        self.depart = _Vue(_tr("Structure initiale"), "#1565C0", prendre_molecule)
        self.arrivee = _Vue(_tr("Structure finale"), "#C0392B", prendre_molecule)
        milieu.addWidget(self.depart, 1)
        milieu.addWidget(_Fleche())
        milieu.addWidget(self.arrivee, 1)
        v.addLayout(milieu, 5)

        # ---- réglages
        reg = QGroupBox(_tr("Réglages de la bande"))
        f = QFormLayout(reg)
        f.setContentsMargins(8, 6, 8, 6)
        f.setSpacing(3)
        self.sp_images = QSpinBox(); self.sp_images.setRange(3, 60); self.sp_images.setValue(11)
        self.sp_images.setToolTip(_tr("Nombre d'images le long du chemin, extrémités comprises. "
                                      "Chaque cycle coûte un gradient par image."))
        self.sp_maxiter = QSpinBox(); self.sp_maxiter.setRange(5, 2000); self.sp_maxiter.setValue(100)
        self.sp_maxiter.setToolTip(_tr("Nombre maximal de cycles d'optimisation de la bande."))
        self.sp_ressort = QDoubleSpinBox(); self.sp_ressort.setRange(0.01, 100.0)
        self.sp_ressort.setDecimals(2); self.sp_ressort.setValue(1.0)
        self.sp_ressort.setToolTip(_tr("Raideur du ressort qui garde les images réparties le long "
                                       "du chemin. Trop faible, elles glissent vers les minima ; "
                                       "trop forte, elles coupent le virage au sommet."))
        f.addRow(_tr("Images"), self.sp_images)
        f.addRow(_tr("Cycles maximum"), self.sp_maxiter)
        f.addRow(_tr("Ressort (kcal/mol/Å²)"), self.sp_ressort)
        v.addWidget(reg)

        # ---- note de cohérence puis lancement, moteur tout en bas
        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setStyleSheet("font-size:11px;")
        v.addWidget(self.note)
        bas = QHBoxLayout()
        self.b_run = QPushButton(_tr("Lancer la bande élastique"))
        self.b_run.setStyleSheet("QPushButton{background:#2e7d32;color:white;font-weight:600;"
                                 "padding:6px 14px;border-radius:4px;}"
                                 "QPushButton:disabled{background:#9e9e9e;}")
        self.lbl_moteur = QLabel("")
        self.lbl_moteur.setStyleSheet("font-size:11px;color:#666;")
        bas.addWidget(self.lbl_moteur, 1)
        bas.addWidget(self.b_run)
        v.addLayout(bas)

        # ---- LE JOURNAL DU CALCUL, ICI MÊME.
        #
        # Il n'y en avait pas : une fois la bande lancée depuis cette fenêtre, tout se passait dans
        # le panneau de calcul de la fenêtre principale — cachée derrière celle-ci, puisqu'elle en
        # occupe tout l'écran. On ne voyait donc rien : ni le démarrage, ni l'avancement image par
        # image, ni la raison d'un arrêt. Un calcul qui dure sans donner signe de vie ne se
        # distingue pas d'un calcul qui n'a pas démarré.
        from PySide6.QtWidgets import QPlainTextEdit
        from lilian.ui import journal as J
        # L'AVANCEMENT SE LIT AU-DESSUS DE LA CONSOLE, ET NE S'Y EMPILE PAS.
        #
        # Une bande de cinquante images écrit plusieurs centaines de lignes d'avancement. Versées
        # dans la console, elles poussent hors de vue la seule ligne qui compte vraiment — celle
        # qui dit pourquoi le calcul s'est arrêté — et il faut remonter trois cents « 32 % » pour
        # la retrouver. Une ligne d'avancement n'a d'intérêt que tant qu'elle est la dernière :
        # elle se REMPLACE, elle ne s'accumule pas.
        self.avancement = QLabel("")
        self.avancement.setWordWrap(True)
        self.avancement.setStyleSheet("font-size:12px;font-weight:600;")
        self.avancement.setVisible(False)
        v.addWidget(self.avancement)
        self.journal = J.preparer(QPlainTextEdit())
        self.journal.setMaximumHeight(130)
        self.journal.setPlaceholderText(_tr("Les messages du calcul s'afficheront ici."))
        v.addWidget(self.journal)

        # ---- résultat : la courbe, et les deux extrémités dessinées en 2D
        self.res = QGroupBox(_tr("Chemin obtenu"))
        rv = QVBoxLayout(self.res)
        rv.setContentsMargins(8, 6, 8, 6)
        from lilian.ui.calc_panel import ScanWidget
        self.courbe = ScanWidget()
        self.courbe.setMinimumHeight(220)
        rv.addWidget(self.courbe, 1)
        self.vignettes = QLabel("")
        self.vignettes.setAlignment(Qt.AlignCenter)
        rv.addWidget(self.vignettes)
        self.res.setVisible(False)
        v.addWidget(self.res, 2)

        self.depart.change.connect(self._verifier)
        self.arrivee.change.connect(self._verifier)
        self.b_run.clicked.connect(self._lancer)
        self._verifier()

    # -- cohérence ---------------------------------------------------------------------------
    def _probleme(self) -> str:
        """Dit ce qui empêche de lancer, ou une chaîne vide si tout va bien."""
        a, b = self.depart.mol, self.arrivee.mol
        # UNE EXTRÉMITÉ VIDE SE DIT AVANT TOUT LE RESTE.
        #
        # Les deux volets portent désormais une molécule dès l'ouverture — vide, mais présente,
        # pour qu'on puisse y dessiner directement. Deux molécules vides ont le même nombre
        # d'atomes et les mêmes coordonnées : les contrôles suivants les déclaraient « identiques »
        # alors que le vrai problème est qu'elles ne contiennent rien. Un message exact vaut mieux
        # qu'un message qui en dit trop.
        if a is None or b is None or not a.atoms or not b.atoms:
            return _tr("Remplis les deux extrémités : la bande relie une structure initiale à une "
                       "structure finale.")
        if len(a.atoms) != len(b.atoms):
            return _tr("Les deux structures n'ont pas le même nombre d'atomes (%d et %d) : la "
                       "bande interpole atome par atome.") % (len(a.atoms), len(b.atoms))
        ea = [x.el for x in a.atoms]
        eb = [x.el for x in b.atoms]
        if ea != eb:
            # ON RANGE LES ATOMES PLUTÔT QUE DE RENVOYER L'UTILISATEUR À SON DESSIN.
            #
            # La bande interpole atome par atome : le n° 3 du départ doit être le n° 3 de
            # l'arrivée. Mais quand on dessine deux structures séparément, rien ne garantit cet
            # ordre — et il n'y a aucun moyen de le choisir en dessinant. Exiger de refaire la
            # structure finale à partir de l'initiale revenait à demander un geste que l'éditeur
            # ne propose pas, pour un détail de numérotation interne dont personne n'a à se
            # soucier. Si les deux structures ont la même composition, l'appariement existe et se
            # trouve : on le fait, et on le dit.
            if sorted(ea) == sorted(eb):
                ordre = apparier(a, b)
                if ordre is not None:
                    reordonner(b, ordre)
                    self.arrivee._rafraichir(self.arrivee._source)
                    self._renumerote = True
                    eb = [x.el for x in b.atoms]
        if ea != eb:
            k = next((i for i, (x, y) in enumerate(zip(ea, eb)) if x != y), 0)
            return _tr("Les atomes ne sont pas dans le même ordre : le n° %d est %s d'un côté et "
                       "%s de l'autre, et l'appariement automatique n'a pas abouti. Vérifie que "
                       "les deux structures décrivent bien la même molécule.") % (k + 1, ea[k], eb[k])
        d = float(np.linalg.norm(np.asarray(_xyz(a)) - np.asarray(_xyz(b))))
        if d < 1e-6:
            return _tr("Les deux structures sont identiques : il n'y a aucun chemin à chercher.")
        return ""

    def dire(self, ligne: str):
        """Range la ligne là où elle doit aller : l'avancement au-dessus, le reste dans la console.

        Appelée par le panneau de calcul, qui est le seul à savoir ce que fait le moteur.
        """
        try:
            from lilian.ui import journal as J
            from lilian import progression
            if progression.est_un_avancement(ligne):
                texte = J.traduire(progression.sans_marque(ligne)).strip()
                self.avancement.setText(texte)
                self.avancement.setVisible(bool(texte))
                return
            J.ajouter(self.journal, ligne)
        except Exception:
            pass

    def finir_l_avancement(self):
        """Efface l'avancement : un « 96 % » laissé en place après la fin ferait croire à un arrêt."""
        try:
            self.avancement.setText("")
            self.avancement.setVisible(False)
        except Exception:
            pass

    def vider_journal(self):
        try:
            self.finir_l_avancement()
            self.journal.clear()
        except Exception:
            pass

    def _verifier(self):
        p = self._probleme()
        # LE BOUTON RESTE CLIQUABLE, TOUJOURS. Grisé, il n'apprenait rien : on ne sait pas si le
        # logiciel refuse, s'il n'a pas vu le dessin, ou s'il est en panne. Cliquable, il répond.
        self.b_run.setEnabled(True)
        self.note.setText(p)
        # Le motif d'un refus se lit à la même taille que le reste, pas en note de bas de page.
        self.note.setStyleSheet("font-size:%dpx;font-weight:%d;color:%s;"
                                % (13 if p else 11, 600 if p else 400, "#b00" if p else "#2e7d32"))
        self.note.setWordWrap(True)
        if not p:
            n = self.sp_images.value()
            texte = _tr("Prêt : %d images, soit %d gradients par cycle.") % (n, n)
            if getattr(self, "_renumerote", False):
                # On le dit une fois, pour que personne ne découvre après coup que la structure
                # finale n'est plus numérotée comme elle a été dessinée.
                texte += "  " + _tr("(les atomes de la structure finale ont été renumérotés pour "
                                    "correspondre à ceux de la structure initiale)")
            self.note.setText(texte)

    # -- lancement ---------------------------------------------------------------------------
    def reglages(self) -> Dict:
        return {"grimpante": bool(self.cb_variante.currentData()),
                "methode": str(self.cb_theorie.currentData()),
                "n_images": int(self.sp_images.value()),
                "maxcyc": int(self.sp_maxiter.value()),
                "ressort": float(self.sp_ressort.value())}

    def _lancer(self):
        p = self._probleme()
        if p:
            # UN REFUS DOIT SE VOIR, LÀ OÙ L'ON VIENT DE CLIQUER.
            #
            # Le bouton était grisé et le motif s'écrivait en onze pixels, ailleurs dans la page.
            # Cliquer ne produisait alors rien du tout — ni mouvement, ni message : le bouton
            # paraissait cassé, et c'est exactement ce qui a été signalé. On garde le bouton
            # cliquable et on répond sur place : le chercheur décide, le logiciel explique.
            from PySide6.QtWidgets import QMessageBox
            b = QMessageBox(self)
            b.setIcon(QMessageBox.Information)
            b.setWindowTitle(_tr("Bande élastique"))
            b.setText(_tr("La bande ne peut pas partir pour l'instant."))
            b.setInformativeText(p)
            b.exec()
            return
        d = self.reglages()
        d["depart"] = self.depart.mol
        d["arrivee"] = self.arrivee.mol
        self.demande.emit(d)

    # -- résultat ----------------------------------------------------------------------------
    def montrer_resultat(self, distances, energies_kcal, sommet: Optional[int] = None):
        """Affiche la courbe et les deux extrémités dessinées, une fois le chemin obtenu."""
        self.courbe.set_data(list(distances), [float(e) * 4.184 for e in energies_kcal])
        self.vignettes.setPixmap(self._vignettes())
        self.res.setVisible(True)

    def _vignettes(self) -> QPixmap:
        """Les deux extrémités en 2D, côte à côte, avec la flèche entre elles."""
        gauche = _depiction(self.depart.mol)
        droite = _depiction(self.arrivee.mol)
        l = gauche.width() if gauche else 0
        r = droite.width() if droite else 0
        h = max(gauche.height() if gauche else 0, droite.height() if droite else 0, 1)
        pm = QPixmap(l + r + 70, h)
        pm.fill(QColor(255, 255, 255))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        if gauche:
            p.drawImage(0, 0, gauche)
        if droite:
            p.drawImage(l + 70, 0, droite)
        y = h / 2.0
        p.setPen(QColor(90, 90, 90))
        p.drawLine(l + 14, int(y), l + 56, int(y))
        for dy in (-5, 5):
            p.drawLine(l + 56, int(y), l + 49, int(y + dy))
        f = QFont(self.font().family())
        f.setPixelSize(10)
        p.setFont(f)
        p.drawText(0, h - 2, _tr("initiale"))
        p.drawText(l + 70, h - 2, _tr("finale"))
        p.end()
        return pm


def apparier(depart, arrivee) -> Optional[List[int]]:
    """Trouve, pour chaque atome du départ, l'atome d'arrivée qui lui correspond.

    Rend la liste des indices d'arrivée dans l'ordre du départ, ou None si l'appariement n'a pas
    de sens — compositions différentes, ou tailles différentes.

    LE CRITÈRE EST GÉOMÉTRIQUE, ÉLÉMENT PAR ÉLÉMENT. Deux structures reliées par une bande sont
    les deux bouts d'un même chemin : chaque atome d'arrivée est proche de l'atome de départ dont
    il provient, une fois les deux structures recentrées. On apparie donc les carbones avec les
    carbones et les hydrogènes avec les hydrogènes, en prenant chaque fois le plus proche encore
    libre. Mélanger les éléments n'aurait aucun sens : un hydrogène ne devient pas un carbone.

    Le choix glouton — le plus proche d'abord — n'est pas garanti optimal au sens de la somme des
    distances, mais pour deux conformations d'une même molécule il donne l'appariement attendu, et
    son résultat est vérifiable : la fonction appelante contrôle que les éléments concordent
    ensuite, ce qui est la seule chose dont dépend la justesse de l'interpolation.
    """
    if depart is None or arrivee is None:
        return None
    if len(depart.atoms) != len(arrivee.atoms):
        return None
    ea = [x.el for x in depart.atoms]
    eb = [x.el for x in arrivee.atoms]
    if sorted(ea) != sorted(eb):
        return None
    A = np.asarray(_xyz(depart), float).reshape(-1, 3)
    B = np.asarray(_xyz(arrivee), float).reshape(-1, 3)
    A = A - A.mean(axis=0)
    B = B - B.mean(axis=0)
    libres = {}
    for j, el in enumerate(eb):
        libres.setdefault(el, []).append(j)
    ordre: List[int] = []
    for i, el in enumerate(ea):
        candidats = libres.get(el) or []
        if not candidats:
            return None
        j = min(candidats, key=lambda c: float(np.sum((A[i] - B[c]) ** 2)))
        candidats.remove(j)
        ordre.append(j)
    return ordre


def reordonner(mol, ordre: List[int]) -> None:
    """Range les atomes de `mol` dans l'ordre donné, en suivant les liaisons."""
    anciens = list(mol.atoms)
    rang = {ancien: nouveau for nouveau, ancien in enumerate(ordre)}
    mol.atoms[:] = [anciens[j] for j in ordre]
    for b in mol.bonds:
        b.a, b.b = rang.get(b.a, b.a), rang.get(b.b, b.b)
    mol.changed("topo")


def _xyz(m: Molecule) -> List[List[float]]:
    return [[float(a.x), float(a.y), float(a.z)] for a in m.atoms]


def _depiction(m: Optional[Molecule], largeur: int = 230, hauteur: int = 170) -> Optional[QImage]:
    """Un dessin 2D de la molécule, fait par RDKit, qui est embarqué dans tous les cas.

    Rendu en SVG puis en image : le rendu bitmap de RDKit demande cairo, qui n'est pas garanti
    présent, alors que Qt sait lire un SVG sans rien de plus.
    """
    if m is None or not m.atoms:
        return None
    try:
        from rdkit import Chem
        from rdkit.Chem import rdDepictor
        from rdkit.Chem.Draw import rdMolDraw2D
        from PySide6.QtSvg import QSvgRenderer
        from lilian.chem import rdkit_bridge as rb
        brut = rb.to_rdkit(m)
        if brut is None:
            return None
        plat = Chem.RemoveHs(brut) if brut.GetNumAtoms() > 3 else brut
        rdDepictor.Compute2DCoords(plat)
        d = rdMolDraw2D.MolDraw2DSVG(largeur, hauteur)
        rdMolDraw2D.PrepareAndDrawMolecule(d, plat)
        d.FinishDrawing()
        img = QImage(largeur, hauteur, QImage.Format_ARGB32)
        img.fill(QColor(255, 255, 255))
        r = QSvgRenderer(bytearray(d.GetDrawingText(), encoding="utf-8"))
        p = QPainter(img)
        r.render(p)
        p.end()
        return img
    except Exception:
        return None
