# -*- coding: utf-8 -*-
"""Lot 42 — les triangles des orbitales, et les deux arrêts brutaux (MD et figures QTAIM).

Trois défauts signalés ensemble, dont deux avaient la même cause cachée :

* « orbitale ça lag toujours et on voit des triangles », avec la mesure décisive : envoi de la
  géométrie 103,6 ms, dessin 0,9 ms, relecture 10,8 ms. Ce n'est pas le dessin qui coûte.
* « dock QtaiM/MM n'a fait qu'un qtaim sur les 2 et n'a pas généré les figures (code 3221225477) ».
* « plateforme CPU indisponible … ÉCHEC : La simulation n'a rien produit (code 3221225477) ».
"""
import inspect
import json
import os
import pathlib
import pickle
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

RACINE = pathlib.Path(__file__).resolve().parents[1]


class LeMelangeNeDependPlusDeLOrdre(unittest.TestCase):
    """« toujours ces triangles de merde » : l'ordre de mélange n'est plus approché, il a disparu."""

    def test_deux_passes_profondeur_puis_couleur(self):
        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes.render)
        i1 = src.index("glColorMask(False, False, False, False)")
        i2 = src.index("glColorMask(True, True, True, True)")
        self.assertLess(i1, i2)
        # Passe 1 : profondeur écrite, mélange coupé — il ne reste que la surface la plus proche.
        p1 = src[i1:i2]
        self.assertIn("glDepthMask(True)", src[:i1])
        self.assertIn("glDisable(0x0BE2)", src[:i1] + p1)
        # Passe 2 : test « égal ou plus proche », pas d'écriture, mélange rétabli.
        p2 = src[i2:]
        self.assertIn("0x0203", p2)
        self.assertIn("glDepthMask(False)", p2)
        self.assertIn("glEnable(0x0BE2)", p2)

    def test_deux_appels_de_dessin_quel_que_soit_le_nombre_de_lobes(self):
        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes.render)
        self.assertEqual(src.count("glDrawArrays"), 2)
        # Plus aucun tri ni découpage en paquets dans le chemin de dessin.
        self.assertNotIn("_arrange(", src)
        self.assertNotIn("_depth_order(", src)

    def test_un_seul_bloc_par_surface_a_l_envoi(self):
        """Le découpage en paquets n'avait de raison d'être que pour ordonner le mélange."""
        from lilian.ui import gl_lobes
        src = inspect.getsource(gl_lobes._upload)
        self.assertNotIn("_chunks(", src)


class LaGeometrieNEstEnvoyeeQuUneFois(unittest.TestCase):
    """103,6 ms d'envoi contre 0,9 ms de dessin : c'est l'envoi qu'il fallait supprimer."""

    def test_plusieurs_maillages_tiennent_ensemble(self):
        """La version allégée des rotations et la surface complète ne se chassent plus l'une l'autre."""
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        self.assertEqual(c.slots, {})
        src = inspect.getsource(gl_lobes.render)
        i = src.index("key = _mesh_key(meshes)")
        bloc = src[i:i + 1200]
        self.assertIn("c.slots.get(key)", bloc, "un maillage déjà envoyé doit être repris, pas renvoyé")
        self.assertIn("_upload(", bloc)
        # L'envoi n'a lieu QUE dans la branche où le maillage est inconnu.
        avant = bloc.index("garde is not None")
        self.assertGreater(bloc.index("_upload("), avant, "on cherche dans le cache avant d'envoyer")

    def test_la_cle_de_maillage_ne_change_pas_entre_deux_images(self):
        from lilian.ui import gl_lobes
        tr = np.random.default_rng(0).normal(size=(40, 3, 3))
        no = np.random.default_rng(1).normal(size=(40, 3, 3))
        m = [{"tris": tr, "normals": no, "color": (1, 2, 3), "alpha": 200}]
        self.assertEqual(gl_lobes._mesh_key(m), gl_lobes._mesh_key(m))
        m2 = [{"tris": tr, "normals": no, "color": (1, 2, 3), "alpha": 201}]
        self.assertNotEqual(gl_lobes._mesh_key(m), gl_lobes._mesh_key(m2))

    def test_les_tampons_de_tous_les_emplacements_sont_rendus(self):
        from lilian.ui import gl_lobes
        c = gl_lobes._Cache()
        detruits = []

        class FauxTampon:
            def destroy(self):
                detruits.append(1)

        c.slots = {("a",): (FauxTampon(), FauxTampon(), FauxTampon(), 0, [], []),
                   ("b",): (FauxTampon(), FauxTampon(), FauxTampon(), 0, [], [])}
        c.release()
        self.assertEqual(sum(detruits), 6, "aucun tampon ne doit rester sur la carte")
        self.assertEqual(c.slots, {})


class LeContourNEstPlusEnLigneBrisee(unittest.TestCase):
    """« on voit des triangles sur les bords » : la silhouette d'un maillage est un polygone."""

    def test_image_fixe_surechantillonnee(self):
        src = (RACINE / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        m = re.search(r"ech = ([\d.]+) if self\._interacting else ([\d.]+)", src)
        self.assertIsNotNone(m, "l'échelle de rendu doit dépendre de l'interaction")
        bouge, arret = float(m.group(1)), float(m.group(2))
        self.assertLess(bouge, 1.0, "pendant qu'on tourne, la fluidité prime")
        self.assertGreater(arret, 1.0, "à l'arrêt, le contour prime : on dessine plus grand et on réduit")

    def test_la_reduction_est_lissee(self):
        src = (RACINE / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("SmoothTransformation", src, "réduire sans lisser ne gagnerait rien")

    def test_les_occulteurs_suivent_l_echelle(self):
        src = (RACINE / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("occ[:, 3] *= ech", src, "le rayon des atomes est en pixels de l'image rendue")


class LesGreffonsDOpenMMSontTrouves(unittest.TestCase):
    """« There is no registered Platform called "CPU" » ne parle pas du processeur, mais d'un dossier."""

    def test_le_dossier_des_greffons_est_cherche_aux_bons_endroits(self):
        from lilian.engines import manager as M
        vrai = M.env_dir
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            M.env_dir = lambda: d
            self.assertIsNone(M.openmm_plugin_dir(), "rien à trouver tant que rien n'est posé")
            for sous in ("Library/lib/plugins", "Lib/site-packages/openmm/plugins"):
                (d / sous).mkdir(parents=True)
                (d / sous / "libOpenMMCPU.dll").write_text("x")
            self.assertEqual(M.openmm_plugin_dir(), d / "Library" / "lib" / "plugins")
            import shutil
            shutil.rmtree(d / "Library")
            self.assertEqual(M.openmm_plugin_dir(), d / "Lib" / "site-packages" / "openmm" / "plugins")
        finally:
            M.env_dir = vrai

    def test_le_chemin_est_passe_aux_moteurs(self):
        from lilian.engines import manager as M
        vrai = M.env_dir
        d = pathlib.Path(tempfile.mkdtemp())
        try:
            (d / "lib" / "plugins").mkdir(parents=True)
            (d / "lib" / "plugins" / "x.so").write_text("x")
            M.env_dir = lambda: d
            env = M.child_env()
            self.assertEqual(env.get("OPENMM_PLUGIN_DIR"), str(d / "lib" / "plugins"))
        finally:
            M.env_dir = vrai

    def _bloc(self):
        from lilian.md.worker_src import WORKER
        deb = WORKER.index("def diagnostiquer_plateformes")
        return WORKER[deb:WORKER.index("\ndef ", WORKER.index("def make_simulation"))]

    def _exec(self, noms, echecs, dossier=None, charge=None):
        class P:
            def __init__(s, n):
                s.n = n

            def getName(s):
                return s.n

        def charger(p):
            if charge is not None:
                charge.append(p)
            noms.append("CPU")

        mm = types.SimpleNamespace(Platform=types.SimpleNamespace(
            getNumPlatforms=lambda: len(noms), getPlatform=lambda i: P(noms[i]),
            getPluginLoadFailures=lambda: echecs, loadPluginsFromDirectory=charger,
            getDefaultPluginsDirectory=lambda: "/nexistepas"))
        lignes = []
        avant = os.environ.get("OPENMM_PLUGIN_DIR")
        if dossier:
            os.environ["OPENMM_PLUGIN_DIR"] = dossier
        else:
            os.environ.pop("OPENMM_PLUGIN_DIR", None)
        try:
            ns = {"mm": mm, "log": lignes.append, "S": {}, "os": os}
            exec(self._bloc(), ns)
            # Appelé ICI, tant que la variable d'environnement est encore posée : c'est elle qu'on teste.
            dispo = ns["diagnostiquer_plateformes"]()
            return dispo, lignes
        finally:
            if avant is None:
                os.environ.pop("OPENMM_PLUGIN_DIR", None)
            else:
                os.environ["OPENMM_PLUGIN_DIR"] = avant

    def test_les_greffons_sont_recharges_depuis_le_chemin_donne(self):
        d = tempfile.mkdtemp()
        charge = []
        dispo, lignes = self._exec(["Reference"], [], dossier=d, charge=charge)
        self.assertEqual(charge, [d], "il faut recharger depuis le dossier réel")
        self.assertIn("CPU", dispo, "c'est le rechargement qui fait apparaître la plateforme CPU")

    def test_la_raison_de_chaque_echec_est_dite(self):
        _, lignes = self._exec(["Reference"], ["Error loading libOpenMMCPU.dll: introuvable"])
        texte = "\n".join(lignes)
        self.assertIn("libOpenMMCPU.dll", texte, "la seule information utile est la raison de l'échec")
        self.assertIn("CPU manque", texte)

    def test_reference_seule_est_refusee(self):
        """Cent fois plus lente, et pas prévue pour un système solvaté : autant le dire tout de suite."""
        from lilian.md.worker_src import WORKER
        i = WORKER.index("def make_simulation")
        bloc = WORKER[i:WORKER.index("\ndef ", i + 10)]
        self.assertIn('choisie == "Reference"', bloc)
        self.assertIn("raise RuntimeError", bloc)
        # ET LA PLATEFORME EST CHOISIE, pas subie. Ce test exigeait auparavant « name = "CPU" » :
        # forcer le processeur mettait bien à l'abri d'une carte graphique en mauvais état, mais
        # refusait du même coup l'accélération d'un facteur dix à vingt sur toutes les machines où
        # la carte fonctionne — ce qui faisait durer deux heures et demie une équilibration menée
        # ailleurs en trente-sept minutes. On vérifie maintenant l'intention qui remplace celle-là :
        # chaque plateforme est ESSAYÉE, de la plus rapide à la plus lente, et retenue sur preuve.
        self.assertIn("choisir_plateforme(modeller, system)", bloc)
        src = (Path(__file__).resolve().parents[1] / "lilian" / "md" / "worker_src.py").read_text(
            encoding="utf-8")
        self.assertIn("PLATEFORMES = ((\"CUDA\"", src, "les cartes graphiques d'abord")
        self.assertIn("def plateforme_utilisable", src, "une plateforme doit être essayée")
        essai = src[src.index("def plateforme_utilisable"):src.index("def choisir_plateforme")]
        self.assertIn("getForces", essai, "l'essai doit vérifier que les forces sont finies")
        self.assertNotIn("integ.step(", essai,
                         "l'essai ne doit PAS intégrer : un système fraîchement solvaté diverge "
                         "sur n'importe quelle plateforme, et toutes seraient écartées")


class LesFiguresSurviventAUnArretBrutal(unittest.TestCase):
    """Code 3221225477 : aucune exception, aucun `finally`. Seul ce qui est déjà écrit survit."""

    def test_le_compte_rendu_est_reecrit_apres_chaque_figure(self):
        src = (RACINE / "lilian" / "dock" / "figs_worker.py").read_text(encoding="utf-8")
        i = src.index("def essai(")
        bloc = src[i:i + 900]
        self.assertIn("rendre_compte()", bloc, "une chute ne doit coûter que la figure en cours")
        self.assertIn("os.fsync", src, "le contenu doit être sur le disque, pas dans un tampon")

    def test_le_pere_garde_ce_qui_a_ete_produit(self):
        src = (RACINE / "lilian" / "dock" / "qtaimmm_run.py").read_text(encoding="utf-8")
        i = src.index("code, sortie = _run_figure_process(payload)")
        bloc = src[i:i + 2500]
        self.assertIn("if code != 0", bloc, "tombé en route, le fils a quand même laissé des figures")
        # Ce qu'il avait écrit est repris avant d'examiner le code de sortie : l'ordre compte.
        self.assertLess(bloc.index("faites.update"), bloc.index("if code != 0"))
        self.assertIn("Les autres figures sont", bloc)

    def test_pas_de_plateforme_offscreen_sous_windows(self):
        """Le greffon offscreen de Qt n'y voit AUCUNE police : chaque lettre devient un carré vide."""
        for f in ("lilian/dock/figs_worker.py", "lilian/dock/qtaimmm_run.py"):
            src = (RACINE / f).read_text(encoding="utf-8")
            i = src.index("QT_QPA_PLATFORM")
            bloc = src[max(0, i - 700):i + 300]
            self.assertIn("win32", bloc, "%s force encore offscreen partout" % f)

    def test_la_garde_openmp_est_posee(self):
        """Deux exécutions OpenMP dans un processus : Intel le coupe sans message. Même signature
        sur la MD et sur les figures, deux travaux qui n'ont en commun que le dossier des moteurs."""
        from lilian.engines.manager import child_env
        self.assertEqual(child_env().get("KMP_DUPLICATE_LIB_OK"), "TRUE")
        src = (RACINE / "lilian" / "dock" / "qtaimmm_run.py").read_text(encoding="utf-8")
        self.assertIn("KMP_DUPLICATE_LIB_OK", src)


class LesEtiquettesDeResidusSontDesResidus(unittest.TestCase):
    """Une étiquette « de » posée au milieu du graphe : les « H de rebouchage » pris pour un résidu."""

    def test_rebouchage_n_est_pas_un_residu(self):
        from lilian.dock.qtaimmm_figs import _residue_labels
        xyz = np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [5, 5, 0], [6, 5, 0]])
        cl = {"is_ligand": np.zeros(6, bool),
              "labels": ["CA LEU346:A", "CB LEU346:A", "H de rebouchage", "H de rebouchage",
                         "N SER12:B", "CA SER12:B"]}
        noms = set(_residue_labels(cl, xyz))
        self.assertEqual(noms, {"LEU346", "SER12"})
        self.assertNotIn("de", noms)

    def test_sur_le_vrai_travail_de_l_utilisateur(self):
        """Ses propres fichiers : 14 hydrogènes de rebouchage donnaient une étiquette « de »."""
        from lilian.dock.qtaimmm_figs import _RES_RE
        for bon in ("LEU346", "ALA1", "HIS57"):
            self.assertTrue(_RES_RE.match(bon))
        for mauvais in ("de", "rebouchage", "A", ""):
            self.assertFalse(_RES_RE.match(mauvais))


if __name__ == "__main__":
    unittest.main()
