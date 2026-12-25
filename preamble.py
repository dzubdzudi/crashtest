"""Préambule commun à TOUS les scripts lancés dans l'environnement des moteurs (docking, MD, PySCF).

Deux pannes réelles sont corrigées ici, et elles doivent l'être au même endroit pour tout le monde :

1. **« DLL load failed while importing openmm : le module spécifié est introuvable »** (docking). Depuis Python 3.8,
   Windows n'utilise plus le PATH pour résoudre les DLL des modules compilés : il faut déclarer explicitement chaque
   dossier avec `os.add_dll_directory`. Sans ça, `openmm`, `pdbfixer` (qui importe openmm) et tout paquet compilé de
   l'environnement conda échouent à l'import, alors que le fichier est bien là. `LILIAN_DLLS` est rempli par
   `manager.child_env()`.

2. **`UnicodeEncodeError` sur la sortie standard.** La sortie d'un script est lue par l'application à travers un
   tuyau ; Windows lui donne alors la page de code cp1252, qui ne sait pas écrire les caractères des moteurs
   (encadrés de xtb, Å, µ, Δ…). Un simple message de journal suffisait à tuer un calcul.
"""
PREAMBLE = r'''
import os, sys
for _d in os.environ.get("LILIAN_DLLS", "").split(os.pathsep):
    if _d and os.path.isdir(_d):
        try:
            os.add_dll_directory(_d)
        except Exception:
            pass
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
'''
