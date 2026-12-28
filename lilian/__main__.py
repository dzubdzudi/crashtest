"""Point d'entrée de Lilian.

Un second rôle, discret : `--figures <fichier>` fait de ce même exécutable le processus fils qui
produit les figures d'une pose. Il faut que ce soit le MÊME exécutable, car dans une installation
figée il n'y a pas d'interpréteur Python séparé à appeler.
"""
import sys


def _sortie_en_utf8():
    """Force la sortie texte du programme en UTF-8, console comprise.

    POURQUOI. Sous Windows, la sortie standard d'un programme sans console attachée prend l'encodage
    hérité de la machine — cp1252 en France — et non UTF-8. Tout ce que le logiciel écrit y perd ses
    accents : « 890 gradients calculés » devient « 890 gradients calcul?s » dans la fenêtre de
    console. Ce n'est pas seulement laid, c'est fonctionnel : la traduction anglaise retrouve un
    message à son gabarit français, et un gabarit dont une lettre a été remplacée ne correspond plus
    à rien. Le message reste donc en français EN PLUS d'être abîmé, et l'on croit à un oubli de
    traduction là où il n'y a qu'un octet perdu.
    """
    for flux in (sys.stdout, sys.stderr):
        try:
            flux.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


if __name__ == "__main__":
    _sortie_en_utf8()
    if len(sys.argv) > 2 and sys.argv[1] == "--figures":
        from lilian.dock.figs_worker import run_payload
        sys.exit(run_payload(sys.argv[2]))
    from lilian.ui.main_window import run
    run()
