# -*- coding: utf-8 -*-
"""Lot 67 — un .lilian qui se suffit à lui-même, et les décisions rendues au chercheur.

Ce que ce lot corrige, et que ces tests surveillent :
  * le .lilian ne contenait ni les fichiers des calculs, ni les images, ni les tracés : envoyé seul
    par courriel, il annonçait des résultats dont il n'avait pas le contenu ;
  * un résidu sans modèle dans le champ de force arrêtait la MD sans dire lequel ;
  * un descripteur R/S ou E/Z ne pouvait pas être basculé ;
  * la fenêtre MD débordait sous la barre des tâches, cachant les dernières lignes du journal ;
  * deux boutons d'image presque identiques, dont l'un ne servait à rien.
"""
import pathlib
import shutil
import tempfile

import pytest

from lilian.chem import etat
from lilian.chem.molecule import Molecule
from lilian.project2 import LilianProject

pytest.importorskip("PySide6")


def _mol():
    m = Molecule.from_atoms([("C", 0, 0, 0), ("O", 1.4, 0, 0), ("N", 2.8, 0, 0)])
    m.name = "mécanisme"
    m.shapes = [{"type": "arrow", "p1": [0, 0], "p2": [2, 2], "color": (0, 0, 255)},
                {"type": "stroke", "pts": [[0, 0], [1, 1]], "color": (255, 0, 0), "w": 2.5},
                {"type": "text", "p": [1, 1], "s": "état de transition", "color": (0, 0, 0)}]
    m.atoms[1].note = "δ−"
    m.atoms[1].color = (200, 0, 0)
    return m


# ------------------------------------------------------------------ format natif

def test_le_format_natif_garde_ce_que_le_sdf_perdait():
    """Flèches, traits, textes, notes et couleurs survivent à l'aller-retour."""
    m2, _ = etat.lire(etat.ecrire(_mol()))
    assert [s["type"] for s in m2.shapes] == ["arrow", "stroke", "text"]
    assert [s for s in m2.shapes if s["type"] == "text"][0]["s"] == "état de transition"
    assert m2.atoms[1].note == "δ−"
    assert m2.atoms[1].color == (200, 0, 0)
    assert m2.name == "mécanisme"
    assert len(m2.atoms) == 3 and len(m2.bonds) == len(_mol().bonds)


def test_un_etat_qui_n_en_est_pas_un_est_refuse():
    with pytest.raises(ValueError):
        etat.lire('{"autre": 1}')


def test_les_images_voyagent_avec_leurs_octets_pas_leur_chemin(tmp_path):
    """Une image dont on ne garderait que le chemin laisserait un trou chez le destinataire."""
    from PySide6.QtGui import QImage
    from lilian.ui.images2d import CalqueImages
    src = tmp_path / "schema.png"
    QImage(60, 40, QImage.Format_RGB32).save(str(src))
    c = CalqueImages()
    assert c.ajouter(str(src), 1.0, 2.0, 8.0) is not None
    texte = etat.ecrire(_mol(), c)
    src.unlink()                       # le fichier d'origine n'existe plus : c'est tout l'enjeu
    _m, images = etat.lire(texte)
    c2 = CalqueImages()
    assert etat.liste_vers_images(c2, images) == 1
    assert (c2.images[0].img.width(), c2.images[0].img.height()) == (60, 40)


# ------------------------------------------------- le .lilian part seul par courriel

def _projet_avec_calcul(dossier):
    pr = LilianProject.create(dossier / "ethanol.lilian", "ethanol")
    sid = pr.add_session("xtb2 optfreq")
    run = pr.files_dir / "runs" / "run_001"
    (run / "figures").mkdir(parents=True)
    (run / "geom.xyz").write_text("3\nethanol\nC 0 0 0\n", encoding="utf-8")
    (run / "journal.log").write_text("convergence atteinte\n" * 400, encoding="utf-8")
    (run / "figures" / "ir.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 5000)
    pr.add_result(sid, "dft", "xtb2 OPTFREQ", {"methode": "GFN2"}, {"E": -154.2},
                  code="LIL-QM-ABC123", folder="runs/run_001")
    return pr, run


def test_les_fichiers_du_calcul_sont_ranges_dans_le_projet(tmp_path):
    pr, _run = _projet_avec_calcul(tmp_path)
    try:
        n = pr.db.execute("SELECT COUNT(*) c FROM fichiers").fetchone()["c"]
        assert n == 3, "les trois fichiers du calcul doivent être dans le .lilian"
        assert pr.poids_archive() > 0
    finally:
        pr.close()


def test_envoye_seul_par_courriel_le_projet_rouvre_a_l_identique(tmp_path):
    """LE TEST DE CE LOT : on n'envoie que le .lilian, et rien ne manque à l'arrivée."""
    exp = tmp_path / "expediteur"
    exp.mkdir()
    pr, run = _projet_avec_calcul(exp)
    attendu = {str(f.relative_to(run)): f.read_bytes() for f in run.rglob("*") if f.is_file()}
    pr.enregistrer()
    pr.close()

    dest = tmp_path / "destinataire"
    dest.mkdir()
    shutil.copy2(exp / "ethanol.lilian", dest / "ethanol.lilian")
    assert [p.name for p in dest.iterdir()] == ["ethanol.lilian"], "rien d'autre n'est envoyé"

    pr2 = LilianProject.open(dest / "ethanol.lilian")
    try:
        rows = [dict(r) for s in pr2.sessions() for r in pr2.results(s["id"])]
        assert len(rows) == 1 and rows[0]["code"] == "LIL-QM-ABC123"
        d = pr2.result_folder(rows[0])
        obtenu = {str(f.relative_to(d)): f.read_bytes() for f in d.rglob("*") if f.is_file()}
        assert obtenu == attendu, "les fichiers doivent revenir octet pour octet"
    finally:
        pr2.close()


def test_un_chemin_qui_sortirait_du_dossier_est_refuse(tmp_path):
    """Un projet reçu est d'origine inconnue : « ../.. » n'écrira jamais hors du dossier d'accueil."""
    pr = LilianProject.create(tmp_path / "p.lilian", "p")
    try:
        sid = pr.add_session("s")
        rid = pr.add_result(sid, "dft", "T", {}, {}, folder="")
        pr.db.execute("INSERT INTO fichiers(result_id, chemin, octets, brut) VALUES(?,?,?,?)",
                      (rid, "../../evade.txt", b"x", 1))
        pr.db.execute("INSERT INTO fichiers(result_id, chemin, octets, brut) VALUES(?,?,?,?)",
                      (rid, "sage.txt", b"y", 1))
        dest = tmp_path / "accueil"
        assert pr.extraire_resultat(rid, dest) == 1, "seul le chemin sage est écrit"
        assert (dest / "sage.txt").exists()
        assert not (tmp_path.parent / "evade.txt").exists()
    finally:
        pr.close()


def test_un_projet_d_avant_garde_ses_molecules(tmp_path):
    """Les enregistrements SDF/XYZ existants restent lisibles : on ne casse pas l'ancien."""
    pr = LilianProject.create(tmp_path / "vieux.lilian", "vieux")
    try:
        sid = pr.add_session("s")
        mid = pr.save_molecule(sid, "ethanol", "3\nethanol\nC 0 0 0\nO 1.4 0 0\nH 2 0 0\n", "xyz")
        nom, fmt, data = pr.load_molecule(mid)
        assert (nom, fmt) == ("ethanol", "xyz") and "ethanol" in data
    finally:
        pr.close()


# --------------------------------------------- résidus sans modèle dans le champ de force

def test_le_moteur_decrit_les_residus_sans_modele_et_sait_les_retirer():
    """Le programme embarqué doit porter le détail ET le retrait, pas seulement la liste des noms."""
    src = pathlib.Path("lilian/md/worker_src.py").read_text(encoding="utf-8")
    deb = src.index("r'''")
    prog = src[deb + 4:src.index("'''", deb + 4)]
    assert 'report["residus_sans_modele"] = detail' in prog, "le détail doit remonter à l'interface"
    for champ in ('"chaine"', '"numero"', '"atomes"', '"cle"'):
        assert champ in prog, "il faut pouvoir retrouver le résidu dans la structure : " + champ
    assert 'S.get("residus_retires")' in prog, "la décision du chercheur doit être lue"
    assert "modeller.delete(cibles)" in prog, "et appliquée au système"


def test_le_reglage_de_retrait_arrive_jusqu_au_moteur():
    from lilian.md import run as mdrun
    s = mdrun.MdSettings(pdb="x.pdb")
    assert s.residus_retires == [], "le champ existe toujours, même vide"
    s.residus_retires = ["A:HEM:401"]
    assert mdrun.build_job(s)["settings"]["residus_retires"] == ["A:HEM:401"]


def test_la_fenetre_ne_retire_que_les_residus_coches(qapp=None):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.md_residus import ResidusSansModele
    residus = [{"nom": "HEM", "chaine": "A", "numero": "401", "atomes": 43, "cle": "A:HEM:401"},
               {"nom": "GOL", "chaine": "B", "numero": "502", "atomes": 6, "cle": "B:GOL:502"}]
    d = ResidusSansModele(None, residus)
    assert d.table.rowCount() == 2
    assert d.a_retirer() == [], "rien n'est retiré tant que rien n'est coché"
    d._cases[1].setChecked(True)
    assert d.a_retirer() == ["B:GOL:502"], "et surtout pas le cofacteur qu'on a gardé"


def test_la_fenetre_des_residus_sert_les_deux_langues():
    """En anglais, plus un mot de français ; en français, plus un mot d'anglais."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian import i18n
    from lilian.ui.md_residus import ResidusSansModele
    residus = [{"nom": "GOL", "chaine": "B", "numero": "1", "atomes": 6, "cle": "B:GOL:1"}]
    avant = i18n.lang()
    try:
        i18n.set_lang("en")
        d = ResidusSansModele(None, residus)
        textes = [d.windowTitle(), d.intro.text(), d.note.text()]
        textes += [d.table.horizontalHeaderItem(i).text() for i in range(d.table.columnCount())]
        for s in textes:
            assert not any(c in s for c in "éèêàçùôûî"), "encore du français : " + s[:60]
        assert d.windowTitle() == "Residues with no force-field template"
        i18n.set_lang("fr")
        d2 = ResidusSansModele(None, residus)
        assert "Résidus" in d2.windowTitle(), "le francophone doit lire du français"
    finally:
        i18n.set_lang(avant)


# ------------------------------------------------------------------ bascule R/S et E/Z

def test_basculer_un_centre_inverse_le_descripteur():
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    m = rb.from_smiles("C[C@H](N)C(=O)O")
    avant, _, _ = rb.stereo_labels(m)
    assert avant, "la molécule doit avoir un centre défini"
    idx = list(avant)[0]
    n = len(m.atoms)
    assert rb.basculer_centre(m, idx) is True
    apres, _, _ = rb.stereo_labels(m)
    assert apres[idx] != avant[idx], "R doit devenir S, et inversement"
    assert len(m.atoms) == n, "la bascule ne doit ni ajouter ni perdre d'atome"


def test_basculer_une_double_liaison_inverse_e_et_z():
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    m = rb.from_smiles("C/C=C/C")
    _, avant, _ = rb.stereo_labels(m)
    assert avant
    a, b = list(avant)[0]
    assert rb.basculer_double_liaison(m, a, b) is True
    _, apres, _ = rb.stereo_labels(m)
    assert apres[(a, b)] != avant[(a, b)]


def test_un_atome_sans_configuration_ne_casse_rien():
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    m = rb.from_smiles("CCO")
    avant = [(a.x, a.y, a.z) for a in m.atoms]
    assert rb.basculer_centre(m, 0) is False
    assert [(a.x, a.y, a.z) for a in m.atoms] == avant, "la molécule doit rester intacte"


def test_le_double_clic_bascule_et_previent_la_3d():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    from lilian.ui.view2d import View2D
    v = View2D()
    v.resize(900, 700)
    m = rb.from_smiles("C[C@H](N)C(=O)O")
    v.set_molecule(m)
    v.show_stereo = True
    v._stereo = rb.stereo_labels(m)
    at = dict(v._stereo[0])
    idx = list(at)[0]
    vus = []
    m.listeners.append(lambda quoi: vus.append(quoi))
    x, y = v._s(m.atoms[idx].u, m.atoms[idx].v)
    assert v._basculer_stereo(x, y) is True
    assert v._stereo[0][idx] != at[idx]
    assert "geom" in vus, "la 3D doit être prévenue, sinon elle montre l'autre énantiomère"


def test_un_double_clic_loin_de_tout_ne_bascule_rien():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    from lilian.ui.view2d import View2D
    v = View2D()
    v.resize(900, 700)
    m = rb.from_smiles("C[C@H](N)C(=O)O")
    v.set_molecule(m)
    v.show_stereo = True
    v._stereo = rb.stereo_labels(m)
    avant = dict(v._stereo[0])
    assert v._basculer_stereo(5.0, 5.0) is False
    assert v._stereo[0] == avant


# ------------------------------------------------------------------ interface

def test_un_seul_bouton_d_image_et_il_importe():
    """« IMG » et « +IMG » voisinaient ; le premier ne servait à rien tant que rien n'était posé."""
    src = pathlib.Path("lilian/ui/view2d.py").read_text(encoding="utf-8")
    assert src.count('setText("+PIC")') == 1
    assert "b_img_add" not in src, "l'ancien second bouton doit avoir disparu"
    assert src.count('setText("+IMG")') == 0


def test_la_fenetre_md_tient_dans_la_zone_utilisable():
    """1500 × 950 passait sous la barre des tâches : les dernières lignes du journal étaient cachées."""
    src = pathlib.Path("lilian/ui/md_window.py").read_text(encoding="utf-8")
    assert "availableGeometry()" in src
    assert "dispo.height() - 40" in src, "la hauteur doit être bornée par la zone disponible"
    # et la part du journal ne dérive plus quand la fenêtre change de taille
    assert "def resizeEvent" in src and "PART_JOURNAL" in src


def test_une_image_sans_octets_est_relue_depuis_son_chemin(tmp_path):
    """Repli pour les images posées avant ce lot : elles n'ont pas d'octets, mais un chemin valide."""
    from PySide6.QtGui import QImage
    from lilian.ui.images2d import CalqueImages, Image2D
    src = tmp_path / "ancienne.png"
    QImage(32, 16, QImage.Format_RGB32).save(str(src))
    c = CalqueImages()
    c.images.append(Image2D(img=QImage(str(src)), x=0, y=0, w=4, h=2, chemin=str(src)))
    assert c.images[0].octets == b"", "le cas testé est bien celui d'une image sans octets"
    liste = etat.images_vers_liste(c)
    assert liste and liste[0]["donnees"], "elle doit être relue depuis le disque, pas perdue"
    c2 = CalqueImages()
    assert etat.liste_vers_images(c2, liste) == 1
    assert (c2.images[0].img.width(), c2.images[0].img.height()) == (32, 16)

def test_la_proportion_du_journal_ne_derive_pas_au_redimensionnement():
    """Laissée à Qt, elle montait à la moitié de la hauteur et mangeait la frise des étapes."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.md_window import MdWindow
    w = MdWindow(None, lambda *a, **k: None)
    for h in (1000, 1400, 1800):
        w.resize(1600, h)
        w.show()
        tailles = w._split.sizes()
        if sum(tailles) > 200:
            part = tailles[1] / float(sum(tailles))
            assert 0.2 < part < 0.35, "part du journal hors bornes à %d px : %.2f" % (h, part)


def test_sur_une_petite_fenetre_le_journal_garde_sa_hauteur_minimale():
    """En dessous d'une certaine taille, c'est la lisibilité qui prime sur la proportion :
    un journal réduit à trois lignes ne permet plus de suivre un calcul."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.md_window import MdWindow
    w = MdWindow(None, lambda *a, **k: None)
    w.resize(1600, 700)
    w.show()
    assert w._split.sizes()[1] >= 200, "le journal doit rester lisible même en petite fenêtre"


def test_la_poignee_deplacee_a_la_main_est_respectee():
    """Ce réglage appartient à celui qui regarde le calcul : on ne le lui reprend pas."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.md_window import MdWindow
    w = MdWindow(None, lambda *a, **k: None)
    w.resize(1600, 1000)
    w.show()
    w._split.splitterMoved.emit(500, 1)          # le chercheur tire la poignée
    assert w._split_a_la_main is True
    h = w._split.height()
    w._split.setSizes([int(h * 0.3), h - int(h * 0.3)])
    voulu = w._split.sizes()
    w.resize(1600, 1100)
    w.show()
    part = w._split.sizes()[1] / float(max(1, sum(w._split.sizes())))
    attendu = voulu[1] / float(max(1, sum(voulu)))
    assert abs(part - attendu) < 0.12, "le choix fait à la main doit être conservé"
