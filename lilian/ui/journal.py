"""Comportement commun des zones de journal.

Un journal de calcul sert à deux choses opposées : suivre ce qui arrive, et relire ce qui est
arrivé. Le réglage naïf — descendre à chaque ligne — sert la première et empêche la seconde : dès
qu'on remonte lire un message, la ligne suivante ramène la vue en bas, et il devient impossible de
lire quoi que ce soit pendant qu'un calcul tourne. C'est ce qui donne l'impression que la molette
ou le pavé tactile « ne marchent pas » : ils marchent, et le journal annule le geste aussitôt.

La règle posée ici est celle des consoles et des messageries : on ne descend tout seul QUE si le
lecteur était déjà en bas. S'il est remonté, on le laisse où il est.
"""
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QPlainTextEdit

#: Marge, en pixels de barre de défilement, sous laquelle on considère qu'on est « en bas ».
#
# Zéro exactement serait trop strict : un pavé tactile envoie des pas fractionnaires, et la
# position descend rarement sur la dernière unité.
MARGE_BAS = 4


def preparer(widget: QPlainTextEdit, lignes_max: int = 5000) -> QPlainTextEdit:
    """Règle une zone de texte pour servir de journal."""
    widget.setReadOnly(True)
    widget.setMaximumBlockCount(int(lignes_max))
    widget.setCenterOnScroll(False)
    f = QFont("Consolas")
    f.setStyleHint(QFont.Monospace)
    f.setPointSizeF(max(8.0, widget.font().pointSizeF() - 0.5))
    widget.setFont(f)
    # LA ROULETTE ET LE PAVÉ TACTILE DOIVENT TOUJOURS POUVOIR AGIR, même quand le journal n'a pas
    # le focus : on lit un journal sans cliquer dedans.
    widget.setFocusPolicy(widget.focusPolicy())
    widget.verticalScrollBar().setSingleStep(max(1, widget.fontMetrics().height() // 2))
    return widget


def en_bas(widget: QPlainTextEdit) -> bool:
    """Le lecteur est-il (presque) au bas du journal ?"""
    b = widget.verticalScrollBar()
    return b.value() >= b.maximum() - MARGE_BAS


def traduire(ligne: str) -> str:
    """Traduit une ligne de journal, gabarits compris.

    POURQUOI ICI ET NULLE PART AILLEURS. Le traducteur d'interface parcourt les WIDGETS quand ils
    s'affichent : il voit un titre, un bouton, une étiquette. Une ligne de journal n'est pas un
    widget — c'est du texte ajouté au fil de l'eau dans une zone déjà affichée, et aucun balayage
    ne repassera jamais dessus. C'est pourquoi un journal entier restait en français dans une
    interface anglaise alors que sa traduction existait, mot pour mot, dans les tables : personne
    ne la lui appliquait.

    Le point de passage est commun à tous les journaux — calcul, NEB, criblage, RMN, QTAIM/MM —
    donc les traduire ici les traduit tous, et un journal ajouté demain héritera du correctif sans
    que personne ait à y penser.
    """
    try:
        from lilian.traduction import tr_texte
        return tr_texte(str(ligne))
    except Exception:
        # Un journal qui s'affiche en français vaut mieux qu'un journal qui ne s'affiche pas.
        return str(ligne)


def ajouter(widget: QPlainTextEdit, texte: str) -> None:
    """Ajoute une ligne — traduite — et ne descend QUE si le lecteur était déjà en bas.

    C'est la règle des consoles : suivre quand on suit, laisser lire quand on lit.
    """
    suivait = en_bas(widget)
    widget.appendPlainText(traduire(texte).rstrip())
    # LE VRAI CORRECTIF EST L'ABSENCE DE FORÇAGE, pas la ligne ci-dessous.
    #
    # Qt descend déjà tout seul quand le curseur est au bout et que la vue y était : le défaut
    # venait du `setValue(maximum())` INCONDITIONNEL qui suivait chaque ajout et ramenait le
    # lecteur en bas même lorsqu'il venait de remonter. Le conditionnel qui reste est un filet
    # pour les cas où le curseur n'est pas en fin de document ; retiré, le comportement est le
    # même dans l'usage courant — c'est voulu, et c'est pourquoi aucun test ne l'exige.
    if suivait:
        b = widget.verticalScrollBar()
        b.setValue(b.maximum())


def descendre(widget: QPlainTextEdit) -> None:
    """Ramène la vue tout en bas, sur demande explicite."""
    b = widget.verticalScrollBar()
    b.setValue(b.maximum())
