"""Onglet Reproducibility : relancer un calcul à l'identique à partir d'un (ou plusieurs) xyz + un code de calcul."""
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton,
                               QTextBrowser, QVBoxLayout)

from lilian.chem.molecule import Molecule
from lilian.chem.xyzio import parse_xyz_souple
from lilian.repro import code as repro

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


EXAMPLE = "LIL1,XTB,GFN2,OPT,ALPB:water,CHG:0,MULT:auto,TIGHT:1,MAXITER:500,PREOPT:1,XYZ:3fa9c1d0"


class ReproDialog(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("Reproducibility")
        self.resize(880, 680)
        v = QVBoxLayout(self)
        v.addWidget(QLabel("<b>Relancer un calcul à l'identique.</b> Colle un ou plusieurs xyz (séparés par une ligne vide) et le code de calcul. "
                           "Le code est affiché dans le journal de chaque calcul et via le bouton « Code » du panneau DFT."))
        self.xyz = QPlainTextEdit()
        # Les coordonnées SEULES suffisent : le nombre d'atomes se compte, et le commentaire ne sert
        # à rien ici. Un en-tête collé avec le reste reste accepté.
        self.xyz.setPlaceholderText(_tr(
            "O 0.0 0.0 0.117\nH 0.0 0.757 -0.469\nH 0.0 -0.757 -0.469\n\n"
            "(les coordonnées seules suffisent — en-tête .xyz accepté aussi ; "
            "laisser vide : on utilise la molécule actuelle)"))
        v.addWidget(self.xyz, 1)
        self.code = QLineEdit()
        self.code.setPlaceholderText(_tr("Code de calcul, par exemple : ") + EXAMPLE)
        v.addWidget(self.code)
        # Explication du format : sans elle, « LIL1 » ou « XYZ:1d688e44 » ne veulent rien dire pour qui lit
        # un code pour la première fois — y compris pour l'auteur du calcul, six mois plus tard.
        self.help = QTextBrowser()
        self.help.setOpenExternalLinks(False)
        from lilian.repro.explain import html as _explain_html
        self.help.setHtml(_explain_html())
        self.help.setMinimumHeight(220)
        b_help = QPushButton("À quoi correspond chaque partie d'un code ?")
        b_help.setCheckable(True)
        b_help.toggled.connect(self.help.setVisible)
        self.help.hide()
        v.addWidget(b_help)
        v.addWidget(self.help, 2)
        row = QHBoxLayout()
        b1 = QPushButton("Appliquer le code")
        b1.clicked.connect(lambda: self._go(False))
        b2 = QPushButton("Appliquer et lancer")
        b2.clicked.connect(lambda: self._go(True))
        b3 = QPushButton(_tr("Build Mat & Meth from a code"))
        b3.setToolTip(_tr("Rédige le paragraphe « Materials and Methods » du calcul que ce code "
                          "décrit, avec ses références, prêt à coller dans un manuscrit."))
        b3.clicked.connect(self._mat_meth)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addWidget(b3)
        v.addLayout(row)
        # LE PARAGRAPHE EST ÉCRIT DANS UNE ZONE QU'ON PEUT RELIRE ET COPIER.
        #
        # Un « Materials and Methods » fait plusieurs lignes et part dans un manuscrit : l'afficher
        # dans une étiquette le rendrait illisible et impossible à copier proprement.
        self.mat = QPlainTextEdit()
        self.mat.setReadOnly(True)
        self.mat.setMinimumHeight(180)
        self.mat.setPlaceholderText(_tr("Le paragraphe « Materials and Methods » s'écrira ici."))
        self.mat.hide()
        self.b_copier = QPushButton(_tr("Copier le paragraphe"))
        self.b_copier.clicked.connect(self._copier_mat)
        self.b_copier.hide()
        v.addWidget(self.mat, 2)
        v.addWidget(self.b_copier)
        self.out = QLabel("")
        self.out.setWordWrap(True)
        v.addWidget(self.out)

    def _mat_meth(self):
        """Écrit le Mat & Meth du code saisi, sans rien inventer de ce que le code ne porte pas."""
        from lilian.repro import materiel
        code = self.code.text().strip()
        if not code:
            self.out.setText(_tr("Colle d'abord un code de calcul."))
            return
        try:
            texte = materiel.texte_complet(code)
        except ValueError as e:
            self.mat.hide()
            self.b_copier.hide()
            self.out.setText(_tr("Code illisible : %s") % tr_erreur(e))
            return
        self.mat.setPlainText(texte)
        self.mat.show()
        self.b_copier.show()
        self.out.setText(_tr("Paragraphe écrit d'après le code seul : relis les points à compléter "
                             "à la main, en bas."))

    def _copier_mat(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.mat.toPlainText())
        self.out.setText(_tr("Paragraphe copié."))

    def _molecules(self):
        text = self.xyz.toPlainText().strip()
        if not text:
            return [self.main.mol]
        mols = []
        for blk in [b for b in text.replace("\r", "").split("\n\n") if b.strip()]:
            m = Molecule.from_atoms(parse_xyz_souple(blk.strip()))
            mols.append(m)
        return mols

    def _go(self, run: bool):
        try:
            mols = self._molecules()
            p = repro.decode(self.code.text())
        except Exception as e:
            QMessageBox.warning(self, "Reproducibility", str(e))
            return
        # LA MOLÉCULE EST DESSINÉE POUR TOUS LES MOTEURS.
        #
        # Elle ne l'était que dans la branche du calcul quantique : la branche du docking rendait la
        # main avant d'y arriver. Coller un code de docking avec ses coordonnées appliquait donc les
        # réglages sans rien afficher — et comme le docking part de la molécule de l'éditeur, on se
        # retrouvait à devoir la dessiner soi-même, alors qu'on venait de la fournir.
        first = mols[0] if mols else None
        if first is not None and first is not self.main.mol:
            self.main.set_current(first)
        if p["engine"] == "VINA":
            self.main.dock_panel.apply_code(self.code.text())
            self.main.dock_dock.show()
            # Le message disait de choisir la molécule dans l'éditeur, alors qu'on venait de la
            # donner : il annonce maintenant ce qui a été fait, et ne réclame que ce qui manque.
            if first is not None:
                h = repro.xyz_hash([a.el for a in first.atoms], first.coords())
                msg = _tr("Code Vina appliqué, molécule dessinée (%d atomes).") % len(first.atoms)
                if p["xyz"] and p["xyz"] != h:
                    msg += _tr(" ⚠ Son empreinte (%s) diffère de celle du code (%s) : ce n'est pas "
                               "la géométrie de départ d'origine.") % (h, p["xyz"])
                msg += _tr(" Clique sur Lancer pour relancer le docking.")
            else:
                msg = (_tr("Code Vina appliqué : choisis la molécule à docker dans l'éditeur "
                           "(empreinte attendue : %s) puis clique sur Lancer.")
                       % (p["xyz"] or _tr("non précisée")))
            self.out.setText(msg)
            if run:
                self.main.dock_panel.start()
            return
        panel = self.main.calc
        try:
            panel.apply_code(self.code.text())
        except Exception as e:
            QMessageBox.warning(self, "Reproducibility", str(e))
            return
        self.main.calc_dock.show()
        h = repro.xyz_hash([a.el for a in first.atoms], first.coords())
        msg = "Code appliqué."
        if p["xyz"] and p["xyz"] != h:
            msg += _tr(" ⚠ L'empreinte du xyz (%s) diffère de celle du code (%s) : "
                       "géométrie de départ différente.") % (h, p["xyz"])
        if len(mols) > 1:
            msg += _tr(" %d molécules : seule la première est chargée ; relance le code pour "
                       "chacune (traitement en série à venir).") % len(mols)
        self.out.setText(msg)
        if run:
            panel.run_scan() if p["scan"] else panel.run_current()
