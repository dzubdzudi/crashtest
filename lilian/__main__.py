"""Point d'entrée de Lilian.

Un second rôle, discret : `--figures <fichier>` fait de ce même exécutable le processus fils qui
produit les figures d'une pose. Il faut que ce soit le MÊME exécutable, car dans une installation
figée il n'y a pas d'interpréteur Python séparé à appeler.
"""
import sys

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--figures":
        from lilian.dock.figs_worker import run_payload
        sys.exit(run_payload(sys.argv[2]))
    from lilian.ui.main_window import run
    run()
