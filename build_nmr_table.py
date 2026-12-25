"""Conservé volontairement vide : la prédiction RMN empirique par table a été retirée (étape 16).

Le workflow GitHub appelle encore ce script tant que `.github/workflows/windows.yml` n'a pas été remis à jour (ce
dossier est ignoré lors d'un envoi de fichiers depuis l'interface de GitHub). Il sort donc en succès sans rien
faire, pour qu'une compilation ne s'arrête pas sur une étape devenue inutile. La RMN de Lilian est désormais
uniquement quantique (GIAO, PySCF) : elle n'a besoin d'aucune table.
"""
import sys

print("la prédiction RMN empirique (table NMRShiftDB2) a été retirée : rien à construire", flush=True)
sys.exit(0)
