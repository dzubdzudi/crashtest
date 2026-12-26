# -*- coding: utf-8 -*-
"""Lot 70 — le projet rend ce qu'on y a mis, et le chemin de réaction en GFN2.

Ce que ce lot corrige, et pourquoi les contrôles précédents ne le voyaient pas :

  * LE BROUILLON D'UNE SESSION était écrit au format natif — celui qui garde les flèches, les traits
    au pinceau et les images — mais relu en le confiant à RDKit, qui ne connaît pas ce format.
    L'exception était avalée : la molécule revenait VIDE et le dessin disparaissait, alors que tout
    était bien dans le fichier. Les tests portaient sur l'écriture, jamais sur ce chemin de lecture.
  * L'ONGLET SCAN s'ouvrait sur une page muette : aucun atome désigné, rien pour dire quoi faire.
  * MM-GBSA ne cherchait le ligand que dans le SDF des réglages. Un ligand qui n'a jamais existé
    qu'à l'intérieur du PDB de départ n'était jamais trouvé.
  * LE CHEMIN DE RÉACTION n'existait pas : ni bande élastique, ni IRC exposé.

Le moteur xtb n'existe pas sur la machine de développement. Les algorithmes sont donc éprouvés avec
MMFF94 à sa place — vraies énergies, vrais gradients — sur la rotation de l'éthane, dont la barrière
est connue. Ce qui est vérifié est l'algorithme et son câblage ; le moteur lui-même est le même code
que celui qu'OptTS emploie déjà.
"""
import pathlib
import tempfile

import numpy as np
import pytest

from lilian.project2 import LilianProject

pytest.importorskip("PySide6")


@pytest.fixture(autouse=True)
def _langue_rendue():
    """Rend la langue et le réglage persistant après chaque test (cf. lot 69)."""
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


# ----------------------------------------------- le projet rend ce qu'on y a mis

def _page_complete():
    """Une page comme celle que l'utilisateur avait enregistrée : molécule, tracé, image."""
    from PySide6.QtGui import QImage
    from lilian.chem.molecule import Molecule
    from lilian.chem import etat
    from lilian.ui.images2d import CalqueImages
    m = Molecule.from_atoms([("C", 0, 0, 0), ("O", 1.4, 0, 0)])
    m.shapes = [{"type": "stroke", "pts": [[0, 0], [1, 1], [2, 0]], "color": None, "w": 2.5}]
    d = pathlib.Path(tempfile.mkdtemp())
    QImage(40, 30, QImage.Format_RGB32).save(str(d / "img.png"))
    c = CalqueImages()
    c.ajouter(str(d / "img.png"), 1.0, 2.0, 8.0)
    return etat.ecrire(m, c)


def test_le_brouillon_revient_avec_son_dessin_et_son_image(tmp_path):
    """LE DÉFAUT DE CE LOT : « réouvrir .lilian ne sauvegarde plus molécule »."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    pr = LilianProject.create(tmp_path / "essai.lilian", "essai")
    sid = pr.sessions()[0]["id"]
    pr.set_draft(sid, _page_complete(), "lilian", None)
    pr.enregistrer()
    pr.close()

    w = MainWindow()
    w.open_project(str(tmp_path / "essai.lilian"))
    assert len(w.mol.atoms) == 2, "la molécule revenait vide"
    assert [s["type"] for s in (w.mol.shapes or [])] == ["stroke"], "le tracé au pinceau était perdu"
    assert len(w.view2d.images.images) == 1, "l'image importée était perdue"
    assert (w.view2d.images.images[0].img.width(),
            w.view2d.images.images[0].img.height()) == (40, 30)


def test_un_brouillon_illisible_ne_vide_pas_la_page_en_silence(tmp_path):
    """Le défaut tenait à une exception avalée : elle doit maintenant se voir."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    pr = LilianProject.create(tmp_path / "e.lilian", "e")
    sid = pr.sessions()[0]["id"]
    pr.set_draft(sid, "{ceci n'est pas un état}", "lilian", None)
    pr.enregistrer()
    pr.close()
    w = MainWindow()
    w.open_project(str(tmp_path / "e.lilian"))
    assert w.statusBar().currentMessage(), "l'échec de lecture doit être dit, pas avalé"


def test_un_ancien_brouillon_sdf_reste_lisible(tmp_path):
    """On ne casse pas les projets d'avant : un brouillon XYZ doit toujours s'ouvrir."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    pr = LilianProject.create(tmp_path / "v.lilian", "v")
    sid = pr.sessions()[0]["id"]
    pr.set_draft(sid, "3\nancien\nC 0 0 0\nO 1.4 0 0\nH 2.0 0 0\n", "xyz", None)
    pr.enregistrer()
    pr.close()
    w = MainWindow()
    w.open_project(str(tmp_path / "v.lilian"))
    assert len(w.mol.atoms) == 3


def test_le_cache_de_session_garde_aussi_les_images(tmp_path):
    """En revenant sur un onglet, les images ne devaient pas avoir disparu."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    pr = LilianProject.create(tmp_path / "s.lilian", "s")
    sid = pr.sessions()[0]["id"]
    pr.set_draft(sid, _page_complete(), "lilian", None)
    autre = pr.add_session("Session 2")
    pr.enregistrer()
    pr.close()
    w = MainWindow()
    w.open_project(str(tmp_path / "s.lilian"))
    assert len(w.view2d.images.images) == 1
    w._session_changed(autre)
    w._session_changed(sid)
    assert len(w.view2d.images.images) == 1, "les images étaient perdues au retour sur l'onglet"


# ----------------------------------------------------------------- onglet Scan

def test_venir_sur_l_onglet_scan_amorce_la_designation():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    w.set_current(rb.from_smiles("CCO"))
    c = w.calc
    assert c.SCAN_TAB >= 0
    c.tabs.setCurrentIndex(c.SCAN_TAB)
    assert c._scan_picking is True, "l'onglet s'ouvrait sur une page muette"
    assert c.scan_info.text(), "il doit dire quoi faire"


def test_sans_molecule_l_onglet_scan_le_dit_au_lieu_de_se_taire():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    c = w.calc
    c.tabs.setCurrentIndex(c.SCAN_TAB)
    assert c._scan_picking is not True
    assert c.scan_info.text(), "un écran vide sans explication, c'est le défaut d'origine"


# --------------------------------------------------------- exports du scan

def _panneau_avec_scan():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.chem import rdkit_bridge as rb
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    m = rb.from_smiles("CCO")
    w.set_current(m)
    c = w.calc
    frames = [np.array([[a.x + k * 0.05, a.y, a.z] for a in m.atoms]) for k in range(7)]
    c.scan_frames = frames
    c.scan_plot.set_data([1.4 + 0.1 * k for k in range(7)],
                         [0.0, 5.0, 12.0, 18.0, 12.5, 6.0, 1.0])
    return w, c, m, frames


def test_la_trajectoire_du_scan_est_un_xyz_multi_images():
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    w, c, m, frames = _panneau_avec_scan()
    els = [a.el for a in m.atoms]
    txt = c._texte_trajectoire(els, frames)
    lignes = txt.splitlines()
    assert len(lignes) == len(frames) * (len(els) + 2), "un bloc par image : compte, commentaire, atomes"
    assert lignes[0] == str(len(els))
    assert "image 1/7" in lignes[1] and "1.4000" in lignes[1] and "kJ/mol" in lignes[1]
    # relu par le lecteur du logiciel lui-même
    from lilian.chem.xyzio import parse_xyz
    at = parse_xyz("\n".join(lignes[:len(els) + 2]))
    assert len(at) == len(els) and [x[0] for x in at] == els


def test_la_trajectoire_refuse_une_molecule_qui_ne_correspond_plus():
    """Un XYZ aux mauvais éléments serait pire qu'aucun fichier."""
    from lilian.chem import rdkit_bridge as rb
    if not rb.HAS_RDKIT:
        pytest.skip("RDKit absent")
    w, c, m, frames = _panneau_avec_scan()
    w.set_current(rb.from_smiles("C"))          # une autre molécule, moins d'atomes
    appels, avertis = [], []
    from lilian.ui import calc_panel as cp
    # LA BOÎTE D'AVERTISSEMENT EST MODALE : sans écran, `QMessageBox.warning` attend un clic qui
    # ne viendra jamais, et le test ne tombe pas — il reste suspendu, ce qui est pire.
    avant_f, avant_m = cp.QFileDialog.getSaveFileName, cp.QMessageBox.warning
    cp.QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: appels.append(1) or ("", ""))
    cp.QMessageBox.warning = staticmethod(lambda *a, **k: avertis.append(a[-1] if a else ""))
    try:
        c._scan_xyz()
    finally:
        cp.QFileDialog.getSaveFileName = avant_f
        cp.QMessageBox.warning = avant_m
    assert appels == [], "il ne doit même pas demander où écrire"
    assert avertis, "et il doit dire pourquoi"


def test_la_console_se_replie_apres_un_scan_et_se_ramene():
    """La courbe est ce qu'on regarde une fois le calcul fini ; le journal lui prenait le tiers."""
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    w = MainWindow()
    c = w.calc

    class _FauxSplit:
        """Un séparateur de substitution : l'environnement sans écran ne pose aucune taille."""
        def __init__(self):
            self._t = [220, 480, 180]
        def count(self):
            return 3
        def sizes(self):
            return list(self._t)
        def setSizes(self, t):
            self._t = list(t)
    c.split = _FauxSplit()
    c._replier_journal()
    assert c.split.sizes()[2] == 0, "le journal doit être replié"
    assert c.split.sizes()[0] == 220, "la part du haut garde sa hauteur"
    assert sum(c.split.sizes()) == 880, "la hauteur totale est conservée"
    c._deplier_journal()
    assert c.split.sizes() == [220, 480, 180], "la poignée doit tout ramener"


def test_replier_deux_fois_ne_perd_pas_la_hauteur_d_origine():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from lilian.ui.main_window import MainWindow
    c = MainWindow().calc

    class _FauxSplit:
        def __init__(self):
            self._t = [220, 480, 180]
        def count(self):
            return 3
        def sizes(self):
            return list(self._t)
        def setSizes(self, t):
            self._t = list(t)
    c.split = _FauxSplit()
    c._replier_journal()
    c._replier_journal()                        # second repli : ne doit pas écraser la mémoire
    c._deplier_journal()
    assert c.split.sizes() == [220, 480, 180]


# ------------------------------------------------- MM-GBSA : le ligand est cherché partout

def _programme_embarque():
    racine = pathlib.Path(__file__).resolve().parent.parent
    src = (racine / "lilian" / "md" / "worker_src.py").read_text(encoding="utf-8")
    d = src.index("r'''")
    return src[d + 4:src.index("'''", d + 4)]


def test_le_ligand_est_cherche_a_trois_endroits():
    prog = _programme_embarque()
    assert 'S.get("ligand_sdf")' in prog, "1. le SDF des réglages"
    assert '"ligand.sdf"' in prog, "2. la copie laissée dans le dossier de travail"
    assert "def ligand_depuis_structure" in prog, "3. la structure elle-même"
    assert "CHARGES_ESSAYEES" in prog, "plusieurs charges totales doivent être essayées"
    assert 'lig.to_file("ligand.sdf"' in prog, "la préparation doit déposer la copie"


def test_le_ligand_deduit_est_pris_dans_le_sous_systeme_et_non_dans_la_trajectoire():
    """Le découpage renumérote les atomes : le ligand occupe les DERNIERS indices."""
    prog = _programme_embarque()
    assert "idx_lig = list(range(int(n_prot), int(sub.n_atoms)))" in prog


def test_le_bloc_xyz_du_ligand_redonne_la_bonne_molecule():
    """La déduction est éprouvée sur une benzamidine protonée, charge +1."""
    rdkit = pytest.importorskip("rdkit")
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdDetermineBonds
    import ast as _ast
    ns = {"log": lambda *a, **k: None}
    arbre = _ast.parse(_programme_embarque())
    corps = [n for n in arbre.body if isinstance(n, _ast.FunctionDef) and n.name == "bloc_xyz"]
    assert corps, "bloc_xyz doit être dans le programme embarqué"
    exec(compile(_ast.Module(body=corps, type_ignores=[]), "<worker>", "exec"), ns)

    ref = Chem.AddHs(Chem.MolFromSmiles("c1ccc(cc1)C(=[NH2+])N"))
    AllChem.EmbedMolecule(ref, randomSeed=1)
    AllChem.MMFFOptimizeMolecule(ref)
    conf = ref.GetConformer()
    symboles = [a.GetSymbol() for a in ref.GetAtoms()]
    positions_nm = [[conf.GetAtomPosition(i).x / 10.0, conf.GetAtomPosition(i).y / 10.0,
                     conf.GetAtomPosition(i).z / 10.0] for i in range(ref.GetNumAtoms())]
    xyz = ns["bloc_xyz"](symboles, positions_nm)
    assert xyz.splitlines()[0] == str(ref.GetNumAtoms())
    brut = Chem.MolFromXYZBlock(xyz)
    rdDetermineBonds.DetermineBonds(brut, charge=1)
    Chem.SanitizeMol(brut)
    assert Chem.MolToSmiles(Chem.RemoveHs(brut)) == Chem.MolToSmiles(Chem.RemoveHs(ref))


# ------------------------------------------------------- chemin de réaction

def _moteur_de_substitution(mol):
    """Remplace xtb par MMFF94 dans les deux modules qui l'emploient."""
    import aide_mmff
    from lilian.qm import xtb_chemin as XC, xtb_ts as TS
    M = aide_mmff.moteur_mmff(mol)
    faux = lambda molecule, reglages, dossier, log=None, annule=None: M(molecule)
    XC.moteur_xtb = faux
    TS.moteur_xtb = faux


def _ethane():
    from rdkit import Chem
    from rdkit.Chem import AllChem, rdMolTransforms as T
    mol = Chem.AddHs(Chem.MolFromSmiles("CC"))
    AllChem.EmbedMolecule(mol, randomSeed=3)
    AllChem.MMFFOptimizeMolecule(mol)
    c = mol.GetConformer()
    reactif = np.array([[c.GetAtomPosition(i).x, c.GetAtomPosition(i).y, c.GetAtomPosition(i).z]
                        for i in range(mol.GetNumAtoms())])
    m2 = Chem.Mol(mol)
    c2 = m2.GetConformer()
    T.SetDihedralDeg(c2, 2, 0, 1, 5, T.GetDihedralDeg(c2, 2, 0, 1, 5) + 120.0)
    AllChem.MMFFOptimizeMolecule(m2)
    produit = np.array([[c2.GetAtomPosition(i).x, c2.GetAtomPosition(i).y, c2.GetAtomPosition(i).z]
                        for i in range(m2.GetNumAtoms())])
    return mol, [a.GetSymbol() for a in mol.GetAtoms()], reactif, produit


def test_l_interpolation_relie_bien_les_deux_bouts():
    from lilian.qm.xtb_chemin import interpoler
    a = np.zeros((3, 3))
    b = np.ones((3, 3))
    im = interpoler(a, b, 5)
    assert len(im) == 5
    assert np.allclose(im[0], a) and np.allclose(im[-1], b)
    assert np.allclose(im[2], 0.5)


def test_l_interpolation_refuse_deux_molecules_differentes():
    from lilian.qm.xtb_chemin import interpoler
    with pytest.raises(ValueError):
        interpoler(np.zeros((3, 3)), np.zeros((4, 3)), 5)


def test_les_energies_relatives_partent_du_reactif():
    """Relatives au PREMIER point : c'est de lui qu'on compte la barrière."""
    from lilian.qm.xtb_chemin import relatives_kcal
    r = relatives_kcal([-10.0, -9.9, -10.2])
    assert abs(r[0]) < 1e-9
    assert r[1] > 0 and r[2] < 0, "un creux sous le réactif doit rester négatif"
    assert relatives_kcal([]) == []


def test_la_bande_elastique_retrouve_la_barriere_de_rotation_de_l_ethane():
    """L'ALGORITHME ÉPROUVÉ SUR UNE VALEUR CONNUE : MMFF94 donne ~3 kcal/mol pour l'éthane."""
    pytest.importorskip("rdkit")
    pytest.importorskip("geometric")
    from lilian.qm import xtb_chemin as XC, xtb as X
    mol, els, reactif, produit = _ethane()
    _moteur_de_substitution(mol)
    d = pathlib.Path(tempfile.mkdtemp())
    r = XC.bande_elastique(els, reactif, produit, X.XtbSettings(), d, n_images=9, maxcyc=60)
    assert r["ok"], r["message"]
    assert len(r["chemin"]) == 9
    barriere = max(r["energies"])
    assert 2.0 < barriere < 4.5, "barrière hors du domaine attendu : %.2f kcal/mol" % barriere
    assert r["sommet"] == 4, "le col d'une rotation symétrique est au milieu : %s" % r["sommet"]


def test_l_irc_descend_des_deux_cotes_du_col():
    """Depuis le col, le profil doit monter puis redescendre, symétriquement."""
    pytest.importorskip("rdkit")
    pytest.importorskip("geometric")
    from lilian.qm import xtb_ts as TS, xtb_chemin as XC, xtb as X
    mol, els, reactif, produit = _ethane()
    _moteur_de_substitution(mol)
    d = pathlib.Path(tempfile.mkdtemp())
    bande = XC.bande_elastique(els, reactif, produit, X.XtbSettings(), d / "neb",
                               n_images=9, maxcyc=60)
    assert bande["ok"]
    col = bande["chemin"][bande["sommet"]]
    r = TS.descendre_irc(els, col, X.XtbSettings(), d / "irc", direction="both", maxiter=40)
    assert r["ok"], r["message"]
    e = [float(x) for x in r["energies"]]
    rel = [(x - min(e)) * 627.509474 for x in e]
    k = int(np.argmax(rel))
    assert 0 < k < len(rel) - 1, "le col doit être au MILIEU du chemin, pas à un bout"
    assert rel[0] < max(rel) - 0.5 and rel[-1] < max(rel) - 0.5, "il doit descendre des deux côtés"
    assert 2.0 < max(rel) < 4.5, "hauteur du col : %.2f kcal/mol" % max(rel)


def test_la_tache_neb_rend_un_resultat_en_forme_de_scan():
    """Le chemin hérite ainsi de la courbe, de l'animation et des trois exports."""
    pytest.importorskip("rdkit")
    pytest.importorskip("geometric")
    # LE CHEMIN ÉPROUVÉ EST CELUI QUI PART CHEZ L'UTILISATEUR.
    #
    # La bande élastique s'exécute dans un SOUS-PROCESSUS, parce que geomeTRIC n'est pas dans
    # l'exécutable gelé. L'appeler ici dans le processus de test ne vérifierait donc plus rien du
    # chemin réel : ni le programme embarqué, ni le fichier d'échange, ni la lecture du gradient.
    # On lui donne donc un xtb de substitution, qui calcule un vrai gradient MMFF94.
    import aide_xtb_factice as fx
    from lilian.engines import manager
    from lilian.qm import tasks, xtb as X
    mol, els, reactif, produit = _ethane()
    boite = pathlib.Path(tempfile.mkdtemp())
    exe = fx.installer(boite, "CC")
    ancien = manager.xtb_exe
    manager.xtb_exe = lambda: exe
    travail = pathlib.Path(tempfile.mkdtemp())

    class _Ctx:
        elements = els
        coords = reactif
        workdir = travail
        log = staticmethod(lambda s: None)
        progress = staticmethod(lambda *a: None)
        cancel = staticmethod(lambda: False)
        holder = None
    try:
        r = tasks.xtb_neb(_Ctx(), X.XtbSettings(), produit, n_images=9, maxcyc=60)
    finally:
        manager.xtb_exe = ancien
    assert r.get("error") is None, r.get("error")
    assert r["kind"] == "scan", "c'est la forme qui donne la courbe et les exports"
    for champ in ("frames", "energies", "dists"):
        assert len(r[champ]) == 9, champ
    assert r["dists"][0] == 0.0 and r["dists"][-1] > 0, "abscisse curviligne croissante"
    assert all(b >= a for a, b in zip(r["dists"], r["dists"][1:])), "elle ne doit jamais reculer"
    assert r.get("notes"), "le sommet doit être signalé"


def test_les_deux_taches_sont_proposees_et_resolvent_bien():
    from lilian.qm import catalog as C
    assert C.keywords_for_task("neb") == {"neb"}
    assert C.keywords_for_task("irc") == {"irc"}
    assert C.resolve_task({"neb"}) == "neb"
    assert C.resolve_task({"irc"}) == "irc"
    cles = [k.key for k in C.KEYWORDS]
    assert "neb" in cles and "irc" in cles, "les pastilles doivent exister dans le catalogue"


def test_l_abscisse_curviligne_mesure_le_chemin_parcouru():
    from lilian.qm.tasks import _longueurs_cumulees
    a = np.zeros((2, 3))
    b = np.array([[1.0, 0, 0], [1.0, 0, 0]])
    c = np.array([[2.0, 0, 0], [2.0, 0, 0]])
    d = _longueurs_cumulees([a, b, c])
    assert d[0] == 0.0
    assert abs(d[1] - 1.0) < 1e-9 and abs(d[2] - 2.0) < 1e-9
