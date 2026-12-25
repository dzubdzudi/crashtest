# -*- coding: utf-8 -*-
"""Lot 69 — l'anglais, pour de bon, et trois réparations.

Ce qui était faux, et pourquoi les contrôles précédents ne le voyaient pas :

  * ROUVRIR UN CALCUL APRÈS ENREGISTREMENT. Le dossier d'un résultat est noté en relatif, et seul le
    projet sait à quoi : « runs/… » est relatif au dossier « <projet>.lilian.files/ ». Résolu avec
    un simple `Path(folder)`, il était pris pour relatif au répertoire courant du programme — il
    n'existait donc jamais, et rouvrir répondait invariablement « dossier introuvable ».
  * LE NOM D'UN RÉSULTAT. Chaque étape qui se termine réinscrit son résultat sur le même dossier, et
    le titre suivait la dernière étape : un résultat renommé reprenait le nom du moteur.
  * L'ANGLAIS. L'enrobage à la source empêche de POSER un texte français — mais seulement s'il
    figure dans une table, au caractère près. Un gabarit formaté avant d'être traduit n'y figure
    jamais : « environ 50 s restantes » est unique à chaque seconde. Le scanner de l'époque ne
    regardait que les chaînes enveloppées, et annonçait zéro.
"""
import json
import pathlib
import tempfile

import pytest

from lilian.project2 import LilianProject

pytest.importorskip("PySide6")


@pytest.fixture(autouse=True)
def _langue_rendue():
    """Rend la langue ET le réglage persistant après CHAQUE test de ce fichier.

    Deux états débordent d'un test à l'autre : la langue courante, et le réglage enregistré que
    `MainWindow` relit à chaque construction. Restaurés test par test au lieu de l'être dans un
    `finally` par-ci par-là, ils ne peuvent plus faire basculer en anglais les fenêtres bâties par
    les fichiers suivants — une vingtaine d'échecs sans rapport, et seulement dans certains ordres
    d'exécution.
    """
    from PySide6.QtCore import QSettings
    from lilian import i18n
    reglages = QSettings("Lilian", "Lilian")
    langue, reglee = i18n.lang(), reglages.value("lang", "fr")
    try:
        yield
    finally:
        reglages.setValue("lang", reglee)
        reglages.sync()
        i18n.set_lang(langue)


def _projet_avec_resultat(d):
    pr = LilianProject.create(d / "essai.lilian", "essai")
    sid = pr.sessions()[0]["id"]
    run = pr.new_run_dir("qm")
    (run / "result.json").write_text(json.dumps({"engine": "xtb", "E": -154.2}), encoding="utf-8")
    rid = pr.add_result(sid, "dft", "xtb2 OPTFREQ", {"methode": "GFN2"}, {"E": -154.2},
                        "LIL-QM-A1", str(run))
    return pr, sid, rid, run


# ------------------------------------------------------- rouvrir un calcul après enregistrement

def test_le_dossier_d_un_resultat_se_retrouve_apres_enregistrement(tmp_path):
    """LE DÉFAUT BLOQUANT : « réouvrir après save ne marche plus du tout »."""
    from lilian.ui.relire import dossier_du_resultat, lire_resultat
    pr, _sid, _rid, _run = _projet_avec_resultat(tmp_path)
    pr.enregistrer()
    pr.close()
    with LilianProject.open(tmp_path / "essai.lilian") as pr2:
        row = dict([r for s in pr2.sessions() for r in pr2.results(s["id"])][0])
        assert not pathlib.Path(row["folder"]).is_absolute(), "le dossier est bien noté en relatif"
        base, pourquoi = dossier_du_resultat(row, pr2)
        assert base is not None, "le dossier doit être retrouvé : " + pourquoi[:120]
        res, pourquoi2 = lire_resultat(row, pr2)
        assert res is not None, pourquoi2[:120]
        assert res.get("E") == -154.2


def test_sans_le_projet_le_chemin_relatif_reste_introuvable(tmp_path):
    """Contre-épreuve : c'est bien le projet qui apporte la réponse, et non un hasard de dossier."""
    from lilian.ui.relire import dossier_du_resultat
    pr, _sid, _rid, _run = _projet_avec_resultat(tmp_path)
    try:
        row = dict(pr.results(pr.sessions()[0]["id"])[0])
        base, _ = dossier_du_resultat(row, None)
        assert base is None, "sans le projet, « runs/… » ne désigne rien"
    finally:
        pr.close()


def test_le_panneau_atteint_le_projet_en_remontant_les_fenetres():
    """`getattr(self, "project")` valait toujours None sur un panneau : le correctif en dépendait."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui import relire
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    w.project = "SENTINELLE"
    for nom in ("md_panel", "dock_panel", "nmr_panel"):
        panneau = getattr(w, nom, None)
        if panneau is not None:
            assert relire.projet_de(panneau) == "SENTINELLE", nom


# --------------------------------------------------------------- le nom choisi par le chercheur

def test_un_resultat_renomme_garde_son_nom_quand_une_etape_suivante_se_termine(tmp_path):
    pr, sid, rid, run = _projet_avec_resultat(tmp_path)
    try:
        pr.rename_result(int(rid), "ESP du cation")
        pr.maj_result(int(rid), "xtb2 OPTFREQ", {"methode": "GFN2"}, {"E": -155.0},
                      "LIL-QM-A2", str(run))
        ligne = pr.results(sid)[0]
        assert ligne["title"] == "ESP du cation", "le moteur a repris le nom choisi"
        assert ligne["code"] == "LIL-QM-A2", "le reste doit bien suivre l'étape"
        assert ligne["summary"]["E"] == -155.0
    finally:
        pr.close()


def test_un_resultat_non_renomme_suit_bien_la_derniere_etape(tmp_path):
    """Contre-épreuve : sans renommage, le titre doit continuer de suivre le moteur."""
    pr, sid, rid, run = _projet_avec_resultat(tmp_path)
    try:
        pr.maj_result(int(rid), "xtb2 OPTFREQ — production", {}, {}, "LIL2", str(run))
        assert pr.results(sid)[0]["title"] == "xtb2 OPTFREQ — production"
    finally:
        pr.close()


def test_le_nom_choisi_survit_a_l_enregistrement(tmp_path):
    pr, _sid, rid, _run = _projet_avec_resultat(tmp_path)
    pr.rename_result(int(rid), "ESP du cation")
    pr.enregistrer()
    pr.close()
    with LilianProject.open(tmp_path / "essai.lilian") as pr2:
        rows = [r for s in pr2.sessions() for r in pr2.results(s["id"])]
        assert rows[0]["title"] == "ESP du cation"


# ------------------------------------------------------------------------------- l'anglais

def test_aucun_gabarit_francais_ne_part_en_anglais():
    """LE CONTRÔLE DE FOND : un gabarit formaté avant traduction traverse en français.

    Le scanner d'avant ne regardait que les chaînes enveloppées dans `_tr()` et annonçait zéro,
    pendant que l'utilisateur lisait « environ 50 s restantes » dans une interface anglaise.
    Celui-ci part des littéraux et vérifie que chacun a de quoi être traduit.
    """
    from lilian import i18n
    import aide_gabarits as ag
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        racine = pathlib.Path(__file__).resolve().parent.parent / "lilian"
        # Ces fichiers tiennent la version FRANÇAISE d'un contenu bilingue, choisie par une
        # branche de code : leur français est voulu, et son pendant anglais vit à côté.
        bilingues = {"details.py", "details_en.py", "details_verif.py", "info_dialog.py",
                     "aide_figures_en.py", "theme.py", "methods.py", "rapport_html.py"}
        fautifs = []
        for f in sorted(racine.rglob("*.py")):
            if any(k in f.name for k in ("traduction", "changelog")) or f.name in bilingues:
                continue
            for ligne, s in ag.fautifs(f):
                if not ag.couvert(s):
                    fautifs.append("%s:%d %r" % (f.relative_to(racine), ligne, s[:70]))
        assert fautifs == [], ("gabarits français sans traduction :\n  " + "\n  ".join(fautifs[:25]))
    finally:
        i18n.set_lang(avant)


def test_les_menus_sont_entierement_en_anglais():
    """La barre de menus en portait 27, « Fichier » et « Paramètres » compris."""
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    app = QApplication.instance() or QApplication([])
    from lilian import i18n, traduction
    import aide_inspecteur as ai
    # LE RÉGLAGE DE LANGUE EST PERSISTANT : il faut le rendre.
    #
    # `MainWindow` relit la langue dans les réglages de l'application à chaque construction. Écrire
    # « en » sans le remettre ensuite faisait basculer en anglais TOUTES les fenêtres bâties par les
    # tests suivants, qui vérifient du français : une vingtaine d'échecs sans rapport, et seulement
    # lorsque les fichiers tournaient dans un certain ordre.
    reglages = QSettings("Lilian", "Lilian")
    avant = i18n.lang()
    avant_reglage = reglages.value("lang", "fr")
    try:
        reglages.setValue("lang", "en")
        i18n.set_lang("en")
        traduction.installer(app)
        from lilian.ui.main_window import MainWindow
        w = MainWindow()
        mauvais = []

        def parcours(menu, chemin):
            for a in menu.actions():
                txt = a.text() or ""
                if a.menu():
                    if ai.francais(txt):
                        mauvais.append(chemin + " > " + txt)
                    parcours(a.menu(), chemin + " > " + txt)
                else:
                    if ai.francais(txt):
                        mauvais.append(chemin + " > " + txt)
                    tip = a.toolTip() or ""
                    if ai.francais(tip) and tip != txt:
                        mauvais.append(chemin + " > (bulle) " + tip[:60])
        for m in w.menuBar().actions():
            if m.menu():
                parcours(m.menu(), m.text() or "?")
        assert mauvais == [], "français dans les menus :\n  " + "\n  ".join(mauvais[:20])
    finally:
        reglages.setValue("lang", avant_reglage)
        i18n.set_lang(avant)


def test_le_diagnostic_du_rendu_est_en_anglais_et_vit_dans_les_reglages():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from lilian import i18n
    import aide_inspecteur as ai
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        from lilian.ui import gl_lobes
        texte = gl_lobes.report()
        assert texte and not ai.francais(texte), "diagnostic encore français : " + texte[:120]
        # et il se trouve dans les réglages, non plus dans les outils de dessin
        src = (pathlib.Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        assert "tools.addAction(\"Diagnostic du rendu" not in src
        mw = (pathlib.Path(__file__).resolve().parent.parent
              / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        assert 'sm.addAction(t("surface_rendering")' in mw, "l'entrée doit être dans Settings"
    finally:
        i18n.set_lang(avant)


def test_le_temps_restant_d_une_campagne_est_en_anglais():
    """« environ 50 s restantes » : un gabarit formaté à chaque seconde."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian import i18n
    import aide_inspecteur as ai
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        from lilian.ui.qtaimmm_window import _eta_text
        for s in (0, 45, 300, 7200):
            v = _eta_text(s)
            assert not ai.francais(v), "temps restant encore français : " + v
    finally:
        i18n.set_lang(avant)


def test_le_bouton_d_une_etape_de_md_se_dit_en_anglais_dans_les_deux_etats():
    from lilian import i18n
    from lilian.traduction import tr_texte
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        assert tr_texte("↻ Relancer") == "↻ Re-run"
        assert tr_texte("▶ Lancer") == "▶ Run"
    finally:
        i18n.set_lang(avant)


def test_les_messages_de_progression_de_la_md_sont_en_anglais():
    from lilian import i18n
    from lilian.traduction import tr_riche
    import aide_inspecteur as ai
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        for s in ("construction du système…",
                  "construction du champ de forces (1234 atomes)…",
                  "ajout des hydrogènes à pH 7.40…"):
            v = tr_riche(s)
            assert not ai.francais(v), "progression encore française : " + v
    finally:
        i18n.set_lang(avant)


# ------------------------------------------------------------------------------ MM-GBSA

def test_l_echec_mmgbsa_dit_en_anglais_ce_qu_il_faut_fournir():
    """« Un ligand non protéique demande ses propres paramètres » ne disait ni lequel ni comment."""
    racine = pathlib.Path(__file__).resolve().parent.parent
    src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
    deb = src.index("r'''")
    prog = src[deb + 4:src.index("'''", deb + 4)]
    assert "MM-GBSA: the force field cannot build this subsystem" in prog
    assert "No ligand structure file was supplied" in prog, "il faut dire quoi fournir"
    assert "mmgbsa_impossible" in prog, "et le dire dès la préparation, pas après des heures de MD"


def test_aucune_fenetre_n_affiche_de_francais_en_anglais():
    """Le contrôle qui compte vraiment : l'interface BÂTIE, et non le texte du source.

    Scanner les sources ne suffisait pas — un littéral peut être traduit à l'affichage, et un texte
    parfaitement enveloppé peut n'avoir aucune entrée dans la table. On construit donc les fenêtres
    comme au démarrage, traducteur installé, et on lit ce qui s'y trouve.
    """
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    app = QApplication.instance() or QApplication([])
    from lilian import i18n, traduction
    import aide_inspecteur as ai
    QSettings("Lilian", "Lilian").setValue("lang", "en")
    i18n.set_lang("en")
    traduction.installer(app)
    from lilian.chem import rdkit_bridge as rb
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    w.show()
    app.processEvents()
    fenetres = [("fenêtre principale", w)]
    if rb.HAS_RDKIT:
        w.set_current(rb.from_smiles("c1ccccc1C(=N)N"))
        from lilian.ui.qtaimmm_window import QtaimMmWindow
        f = QtaimMmWindow(w, lambda: w.mol)
        f.show()
        for i in range(f.tabs.count()):
            f.tabs.setCurrentIndex(i)
        fenetres.append(("dock QTAIM/MM", f))
    from lilian.ui.md_window import MdWindow
    m = MdWindow(w, lambda *a, **k: None)
    m.show()
    fenetres.append(("MD pas à pas", m))
    app.processEvents()
    mauvais = []
    for nom, obj in fenetres:
        for cls, prop, v in ai.parcourir(obj):
            mauvais.append("%s [%s.%s] %s" % (nom, cls, prop, v[:70].replace("\n", " ")))
    # dédoublonné : un même texte revient sur plusieurs widgets
    uniques = sorted(set(mauvais))
    assert uniques == [], "français visible en mode anglais :\n  " + "\n  ".join(uniques[:20])
