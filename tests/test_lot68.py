# -*- coding: utf-8 -*-
"""Lot 68 — ce que seule une compilation Windows avait révélé.

Ces trois défauts ne pouvaient pas tomber sur la machine de développement, et c'est précisément ce
qui les rendait durables :

  * un dossier de résultat était rendu tel qu'il avait été écrit, sans normalisation. Sous Windows
    un même dossier d'utilisateur porte deux écritures selon qui le nomme — la forme courte 8.3 et
    la forme longue : le même endroit, deux noms, et une comparaison qui échoue ;
  * SQLite garde son fichier ouvert tant qu'on ne le ferme pas. Sous Linux on efface un fichier
    ouvert sans broncher ; sous Windows, non — et l'échec de nettoyage masquait l'erreur d'origine ;
  * `soft()` transformait en avertissement une erreur de programmation, si bien qu'un contrôle qui
    ne vérifiait plus rien continuait d'apparaître dans le journal comme s'il passait.
"""
import ast
import pathlib
import tempfile

import pytest

from lilian.project2 import LilianProject


def test_le_dossier_d_un_resultat_est_rendu_sous_sa_forme_canonique(tmp_path):
    """Reproduit l'écart Windows entre forme courte et forme longue, par un lien symbolique."""
    reel = tmp_path / "reel"
    reel.mkdir()
    lien = tmp_path / "raccourci"
    try:
        lien.symlink_to(reel)
    except (OSError, NotImplementedError):
        pytest.skip("liens symboliques indisponibles")
    with LilianProject.create(lien / "essai") as p:
        sid = p.sessions()[0]["id"]
        run = p.new_run_dir("xtb_opt")
        p.add_result(sid, "dft", "opt", {}, {"E": -5.07}, "LIL1", str(run))
        row = p.results(sid)[0]
        assert p.result_folder(row) == run.resolve(), (
            "le même dossier nommé de deux façons doit se comparer égal")


def test_fermer_deux_fois_ne_leve_rien(tmp_path):
    """Dès qu'un filet garantit la fermeture, le second appel arrive — et ne doit rien casser."""
    p = LilianProject.create(tmp_path / "e")
    p.close()
    p.close()                      # ne doit pas lever « Cannot operate on a closed database »


def test_la_seconde_fermeture_n_execute_pas_le_corps_une_deuxieme_fois(tmp_path):
    """Le garde ne sert pas qu'à éviter une exception : il empêche de REJOUER les effets.

    On recrée la copie de travail entre les deux appels. Si le second appel exécutait le corps, il
    l'effacerait — c'est-à-dire qu'il détruirait un fichier qu'il n'a pas ouvert.
    """
    LilianProject.create(tmp_path / "e").close()
    p = LilianProject.open(tmp_path / "e.lilian")      # une OUVERTURE a une copie de travail
    p.close()
    assert p.travail is not None, "le cas testé est bien celui d'un projet ouvert"
    temoin = pathlib.Path(p.travail)
    temoin.write_bytes(b"recree par quelqu'un d'autre")
    p.close()
    assert temoin.exists(), "la seconde fermeture a rejoué son corps et effacé un fichier étranger"


def test_le_projet_se_ferme_tout_seul_en_sortie_de_bloc(tmp_path):
    with LilianProject.create(tmp_path / "e") as p:
        assert p.sessions()
    assert p._ferme is True, "sans fermeture, Windows ne peut plus effacer le fichier"


def test_un_projet_ouvert_n_empeche_plus_d_effacer_le_dossier():
    """Le scénario exact du journal de compilation : WinError 32 au nettoyage."""
    with tempfile.TemporaryDirectory() as d:
        with LilianProject.create(pathlib.Path(d) / "essai") as p:
            assert p.sessions()
        with LilianProject.open(pathlib.Path(d) / "essai.lilian") as q:
            assert q.sessions()
    # la sortie du bloc efface le dossier : sous Windows, elle échouerait si un handle restait


# ------------------------------------------------- un contrôle muet ne doit plus passer pour réussi

def test_soft_distingue_un_defaut_du_code_d_une_difference_d_environnement():
    from tests import test_rdkit_bridge as trb
    del trb.BOGUES_VUS[:]
    del trb.WARN[:]
    trb.soft("dépaquetage fautif", lambda: (_ for _ in ()).throw(ValueError("too many values")))
    assert trb.BOGUES_VUS, "une erreur de programmation doit être retenue, pas seulement affichée"
    del trb.BOGUES_VUS[:]
    trb.soft("dépendance absente", lambda: (_ for _ in ()).throw(ImportError("pas de module")))
    assert trb.BOGUES_VUS == [], "une différence d'environnement reste un simple avertissement"
    del trb.WARN[:]


def test_tous_les_appels_a_stereo_labels_depaquettent_bien_trois_valeurs():
    """Le défaut d'origine : la fonction a gagné une troisième valeur, un appelant est resté à deux.

    Un contrôle statique plutôt qu'un test d'exécution, parce que l'appelant fautif se trouvait
    dans une branche qu'aucun test n'atteignait vraiment.
    """
    racine = pathlib.Path(__file__).resolve().parent.parent
    fautifs = []
    for f in list(racine.rglob("lilian/**/*.py")) + list(racine.rglob("tests/*.py")):
        try:
            arbre = ast.parse(f.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for n in ast.walk(arbre):
            if not isinstance(n, ast.Assign) or not isinstance(n.value, ast.Call):
                continue
            fn = n.value.func
            nom = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if nom != "stereo_labels":
                continue
            for cible in n.targets:
                if isinstance(cible, ast.Tuple) and len(cible.elts) != 3:
                    fautifs.append("%s:%d (%d valeurs)"
                                   % (f.relative_to(racine), n.lineno, len(cible.elts)))
    assert fautifs == [], "stereo_labels rend trois valeurs : " + ", ".join(fautifs)


# ------------------------------------- un fichier trop gros ne doit pas disparaître en silence

def _projet_avec_gros_fichier(dossier, taille, plafond=None):
    """Projet contenant un fichier « trop gros », SANS écrire des centaines de mégaoctets.

    La première version de ce test écrivait réellement 256 Mo — trois fois par exécution, et pytest
    garde les dossiers des trois dernières. Il remplissait donc le disque de la machine de
    développement, ce qui est un comble pour un test qui vérifie qu'on ne perd pas de fichier. On
    abaisse le plafond du projet le temps du test : la logique éprouvée est exactement la même,
    l'écriture pèse quelques kilooctets.
    """
    p = LilianProject.create(dossier / "md.lilian")
    if plafond is not None:
        p.TAILLE_MAX = plafond
    sid = p.sessions()[0]["id"]
    run = p.files_dir / "runs" / "md"
    run.mkdir(parents=True)
    (run / "rapport.html").write_text("<html>ok</html>", encoding="utf-8")
    with open(run / "traj.dcd", "wb") as f:
        f.write(b"\x00" * taille)
    rid = p.add_result(sid, "md", "production", {}, {}, "LIL1", "runs/md")
    return p, rid, run


def test_un_fichier_trop_gros_est_trace_et_n_efface_pas_les_autres(tmp_path):
    """Le défaut d'origine : la trajectoire dépassait la limite de SQLite, l'exception était
    avalée, et le projet se présentait comme complet alors qu'il avait perdu le calcul."""
    p, rid, _run = _projet_avec_gros_fichier(tmp_path, 4096, plafond=2048)
    try:
        ranges = [r["chemin"] for r in p.db.execute(
            "SELECT chemin FROM fichiers WHERE octets IS NOT NULL")]
        assert "rapport.html" in ranges, "les autres fichiers du dossier doivent être rangés"
        absents = p.fichiers_absents(rid)
        assert [c for c, _ in absents] == ["traj.dcd"]
        assert absents[0][1] == 4096, "sa taille réelle doit être retenue"
    finally:
        p.close()


def test_le_dossier_reconstitue_dit_ce_qui_lui_manque(tmp_path):
    p, rid, _run = _projet_avec_gros_fichier(tmp_path, 4096, plafond=2048)
    try:
        dest = tmp_path / "ailleurs"
        p.extraire_resultat(rid, dest)
        note = dest / "FICHIERS_ABSENTS.txt"
        assert note.exists(), "sans cette note, le destinataire croit le dossier complet"
        texte = note.read_text(encoding="utf-8")
        assert "traj.dcd" in texte
        assert not any(c in texte for c in "éèêàçùôûî"), "la note doit être en anglais"
    finally:
        p.close()


def test_un_fichier_de_taille_ordinaire_est_bien_embarque(tmp_path):
    """Contre-épreuve : la limite ne doit pas écarter ce qui tient largement dedans."""
    p, rid, _run = _projet_avec_gros_fichier(tmp_path, 1024, plafond=2048)
    try:
        assert p.fichiers_absents(rid) == []
        ranges = [r["chemin"] for r in p.db.execute(
            "SELECT chemin FROM fichiers WHERE octets IS NOT NULL")]
        assert sorted(ranges) == ["rapport.html", "traj.dcd"]
    finally:
        p.close()
