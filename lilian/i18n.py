"""Traductions FR/EN très simples. t("clé") renvoie le texte dans la langue courante."""
_LANG = "fr"

STR = {
    "file": ("Fichier", "File"),
    "new_project": ("Nouveau projet…", "New project…"),
    "open_project": ("Ouvrir un projet…", "Open project…"),
    "recent": ("Projets récents", "Recent projects"),
    "import_mol": ("Importer une molécule…", "Import molecule…"),
    "export_xyz": ("Exporter en .xyz…", "Export as .xyz…"),
    "new_mol": ("Nouvelle molécule", "New molecule"),
    "save_mol": ("Enregistrer la molécule", "Save molecule"),
    "edit": ("Édition", "Edit"),
    "undo": ("Annuler", "Undo"),
    "redo": ("Rétablir", "Redo"),
    "add_h": ("Ajouter les H", "Add hydrogens"),
    "rm_h": ("Retirer les H", "Remove hydrogens"),
    "ph_h": ("Ajouter les H selon le pH…", "Add hydrogens for pH…"),
    "show_h3d": ("Afficher les H en 3D", "Show hydrogens in 3D"),
    "quit": ("Quitter", "Quit"),
    "tool": ("Tool", "Tool"),
    "gizmo_size": ("Taille des cercles de rotation", "Rotation circles size"),
    "gizmo_mode": ("Mode des cercles", "Circles mode"),
    "gizmo_move": ("Déplacement (curseurs)", "Move (sliders)"),
    "gizmo_auto": ("Rotation automatique", "Auto rotation"),
    "shaping": ("Shaping", "Shaping"),
    "settings": ("Paramètres", "Settings"),
    "language": ("Langue", "Language"),
    "bg3d": ("Couleur du fond 3D…", "3D background colour…"),
    "invert_zoom": ("Deux doigts vers le haut = agrandir", "Two fingers up = zoom in"),
    "valence_badge": ("Signaler les valences inhabituelles",
                      "Flag unusual valences"),
    "surface_rendering": ("Rendu des surfaces…", "Surface rendering…"),
    "surface_rendering_tip": (
        "Indique si les surfaces (orbitales, Fukui, ESP, densités) sont dessinées par la carte "
        "graphique ou par le processeur, et mesure le temps d'une image.",
        "Shows whether surfaces (orbitals, Fukui functions, ESP maps, densities) are drawn by the "
        "graphics card or by the processor, and measures the time per frame."),
    "no3d": ("La vue 3D n'est pas ouverte.", "The 3D view is not open."),
    "info": ("Info", "Info"),
    "project": ("Projet", "Project"),
    "molecules": ("Molécules", "Molecules"),
    "calcs": ("Calculs", "Calculations"),
    "no_project": ("Aucun projet ouvert", "No project open"),
    "pane3d_ph": ("Zone 3D (moteur : étape 2)", "3D area (engine: step 2)"),
    "pane2d_ph": ("Zone 2D (éditeur : étape 3)", "2D area (editor: step 3)"),
    "name": ("Nom", "Name"),
    "choose_folder": ("Choisir le dossier du projet", "Choose project folder"),
    "project_name": ("Nom du projet", "Project name"),
    "need_project": ("Ouvre ou crée d'abord un projet.", "Open or create a project first."),
    "dev": ("Développement", "Development"),
    "dev_text": ("Logiciel programmé avec l'aide de Claude (Anthropic).",
                 "Software programmed with the help of Claude (Anthropic)."),
    "restart": ("La langue sera appliquée au prochain démarrage.", "Language applies at next start."),
    # Licence. La distinction que porte ce texte n'est pas cosmétique : le CODE de Lilian est sous
    # MIT, l'INSTALLATION est une collection sous licences mixtes. Confondre les deux, c'est
    # annoncer une licence qu'on n'a pas le droit d'annoncer.
    "licence_line": (
        "{auteur} — code sous licence <b>MIT</b>. Les logiciels embarqués restent sous leurs "
        "licences respectives (deux d'entre eux, smina et Open Babel, sont sous GPL-2.0) : voir le "
        "tableau ci-dessous et l'onglet <b>Crédits</b>.",
        "{auteur} — Lilian's own code is under the <b>MIT</b> license. The bundled programs remain "
        "under their own licenses (two of them, smina and Open Babel, are under GPL-2.0): see the "
        "table below and the <b>Credits</b> tab."),
}


def set_lang(code: str):
    global _LANG
    ancien = _LANG
    _LANG = "en" if code == "en" else "fr"
    if _LANG != ancien:
        # LA TRADUCTION GARDE EN MÉMOIRE CE QU'ELLE A DÉJÀ RECONNU : cette mémoire ne vaut que
        # pour une langue, et doit être vidée quand on en change. Sans cela, les textes déjà
        # rencontrés gardaient la réponse donnée dans l'autre langue, et l'interface se retrouvait
        # à moitié dans chacune — d'autant plus qu'on avait travaillé avant de basculer.
        try:
            from lilian import traduction
            traduction.oublier_memoire()
        except Exception:
            pass


def lang() -> str:
    return _LANG


def t(key: str) -> str:
    fr_en = STR.get(key)
    if not fr_en:
        return key
    return fr_en[1] if _LANG == "en" else fr_en[0]
