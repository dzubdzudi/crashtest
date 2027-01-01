# PyInstaller : dossier portable (rapide à lancer, contrairement à un exe unique auto-extractible)
import os

from PyInstaller.utils.hooks import collect_all, collect_data_files

rd_datas, rd_bins, rd_hidden = collect_all('rdkit')

# Le score d'accessibilité synthétique du criblage vit dans RDKit/Contrib, que collect_all ne ramène pas toujours :
# on l'ajoute explicitement, sinon le bloc « Accessibilité synthétique » échoue dans la version compilée.
contrib = []
try:
    from rdkit.Chem import RDConfig
    sa = os.path.join(RDConfig.RDContribDir, 'SA_Score')
    for name in os.listdir(sa):
        contrib.append((os.path.join(sa, name), os.path.join('rdkit', 'Contrib', 'SA_Score')))
except Exception as e:                      # pragma: no cover
    print('ATTENTION : RDKit/Contrib/SA_Score introuvable :', e)

# Modules chargés à la demande dans l'interface (imports à l'intérieur de fonctions) : PyInstaller doit les embarquer.
hidden = rd_hidden + [
    # psutil : le sous-processus PySCF s'en sert pour savoir combien de mémoire il peut
    # promettre. Absent, le garde-fou retombait sur `os.sysconf`, qui n'existe pas sous
    # Windows — il ne limitait donc RIEN sur la plateforme visée.
    'psutil',
    'lilian.md.run', 'lilian.md.worker_src', 'lilian.screen.blocks', 'lilian.screen.pipeline',
    'lilian.dock.interactions', 'lilian.nmr.qmnmr', 'lilian.qm.pyscfrun', 'lilian.qm.spin',
    # Chargé à l'intérieur du dessin du spectre, pas en tête de fichier : l'analyse de
    # PyInstaller ne le suit pas toujours, et son absence ôterait la multiplicité sans
    # rien casser d'autre — le genre de manque qu'on ne voit qu'à l'usage.
    'lilian.nmr.multiplicite',
    'lilian.ui.chat_sprite',
    'lilian.ui.chat_fenetre',
    'lilian.ui.chat_vie',
    'lilian.ui.enrouler',
    'lilian.ui.screening_window', 'lilian.ui.md_panel', 'lilian.ui.interactions_view',
    'lilian.ui.qmnmr_dialog', 'lilian.ui.blueprint', 'lilian.changelog', 'lilian.dock.smina_score',
    'lilian.nmr.display',
    'lilian.ui.nmr_panel',
    'lilian.repro.explain',
    'lilian.md.report',
    'lilian.export3d',
    'lilian.ui.superpose',
    'lilian.ui.snapshot',
    'lilian.ui.gl_lobes',
    'lilian.ui.panes',
    'lilian.ui.md_window',
    'lilian.qm.surfaces',
    'lilian.qm.qtaim',
    'lilian.ui.colors_dialog',
    'lilian.ui.bio_dialog',
    'lilian.chem.library',
    # Rendu des surfaces par la carte graphique. Partie de PySide6, déjà embarqué (LGPL v3) : rien de
    # nouveau à redistribuer. opengl32.dll est fourni par Windows.
    'PySide6.QtOpenGL',
    'PySide6.QtOpenGLWidgets',
    # Musique d'ambiance. Partie de PySide6, déjà embarqué (LGPL v3) : rien de nouveau à
    # redistribuer, et aucun fichier son n'est joint — Lilian calcule le sien à la première
    # écoute, à partir de notes qui sont dans le domaine public depuis 1801.
    'PySide6.QtMultimedia',
    'lilian.ambiance',
    'lilian.ui.musique',
    'lilian.engines.preamble',
    'lilian.chem.air',
    'lilian.ui.air_dialog',
    'lilian.ui.cartoon',
    'lilian.ui.raster',
    'lilian.ui.theme',
]

a = Analysis(['lilian/__main__.py'], binaries=rd_bins,
             datas=[('assets', 'assets')] + rd_datas + contrib,
             hiddenimports=hidden)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='Lilian', icon='assets/lilian.ico', console=False)
coll = COLLECT(exe, a.binaries, a.datas, name='Lilian')
