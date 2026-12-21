"""Lot 48 — stockage des calculs, vitesse de la MD, nouvelles figures QTAIM, plage de scan.

Chaque test ci-dessous correspond à un défaut constaté par l'utilisateur, et non à une intention de
conception : c'est la seule façon de garantir qu'il ne reviendra pas.
"""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np


class DepartDuScan(unittest.TestCase):
    """« j'ai littéralement demandé de 4,8 à 1,4 il m'a lancé 2,5 à 1,3 »."""

    def test_le_moteur_part_du_depart_demande(self):
        from lilian.qm import tasks
        import lilian.qm.xtb as X
        vu = {}

        def faux(wd, args, xyz, files, cores, log, cancel, holder):
            vu.update(files)
            Path(wd).mkdir(parents=True, exist_ok=True)
            return {"ok": False, "stdout": "", "stderr": ""}

        ancien, X.run = X.run, faux
        try:
            class Ctx:
                elements = ["C", "C"]
                coords = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 2.5]])
                bonds = [(0, 1)]
                workdir = Path(tempfile.mkdtemp())
                holder = None

                def cancel(self):
                    return False

                def log(self, m):
                    pass

                def progress(self, *a):
                    pass

            try:
                tasks.xtb_scan(Ctx(), X.XtbSettings(cores=1), 0, 1, 1.4, 10, d0=4.8)
            except Exception:
                pass                       # le faux moteur échoue : seul le fichier d'entrée nous intéresse
        finally:
            X.run = ancien
        ligne = [l for l in vu["pre.inp"].splitlines() if "distance" in l]
        self.assertTrue(ligne, "l'étape initiale doit contraindre la distance")
        self.assertIn("4.8", ligne[0],
                      "la molécule doit être amenée au départ demandé (4,8 Å) et non laissée à 2,5 Å")

    def test_sans_depart_demande_on_garde_la_mesure(self):
        """Le comportement d'origine reste celui par défaut : on ne casse pas les appels existants."""
        import inspect
        from lilian.qm import tasks
        self.assertIs(inspect.signature(tasks.xtb_scan).parameters["d0"].default, None)
        self.assertIs(inspect.signature(tasks.pyscf_scan).parameters["d0"].default, None)


class ChampsTapes(unittest.TestCase):
    """Le remplissage automatique écrasait les valeurs saisies à la main."""

    def test_une_nouvelle_mesure_ne_touche_pas_un_champ_modifie(self):
        from PySide6.QtWidgets import QApplication
        from lilian.ui.calc_panel import CalcPanel
        QApplication.instance() or QApplication([])
        c = CalcPanel(lambda: None, lambda: None, lambda *a: Path(tempfile.mkdtemp()), lambda *a: None)
        leg = c.scan_legs[0]
        c._preset_leg(0, 2.5)                       # première mesure : le remplissage rend service
        self.assertAlmostEqual(leg["from"].value(), 2.5, places=3)
        leg["from"].setValue(4.8)
        leg["to"].setValue(1.4)
        c._preset_leg(0, 2.9)                       # nouvelle mesure : il ne doit plus rien écraser
        self.assertAlmostEqual(leg["from"].value(), 4.8, places=3)
        self.assertAlmostEqual(leg["to"].value(), 1.4, places=3)

    def test_les_cibles_suivent_les_champs(self):
        from PySide6.QtWidgets import QApplication
        from lilian.ui.calc_panel import CalcPanel
        QApplication.instance() or QApplication([])
        c = CalcPanel(lambda: None, lambda: None, lambda *a: Path(tempfile.mkdtemp()), lambda *a: None)
        c.scan_legs[0]["from"].setValue(4.8)
        c.scan_legs[0]["to"].setValue(1.4)
        c.scan_legs[0]["n"].setValue(20)
        cibles = c.scan_targets()[0]
        self.assertAlmostEqual(cibles[0], 4.8, places=3)
        self.assertAlmostEqual(cibles[-1], 1.4, places=3)
        self.assertEqual(len(cibles), 20)


class SolvantPendantLeScan(unittest.TestCase):
    """« quand on choisit ALPB(water) en haut ça l'applique bien durant le scan ? »"""

    def test_alpb_est_passe_a_chaque_image(self):
        from lilian.qm import xtb
        args = xtb.base_args(xtb.XtbSettings(solvent="water", cores=1), ["C", "O"])
        self.assertIn("--alpb", args)
        self.assertIn("water", args)

    def test_le_scan_emploie_les_memes_options(self):
        src = (Path(__file__).resolve().parents[1] / "lilian" / "qm" / "tasks.py").read_text(encoding="utf-8")
        bloc = src[src.index("def xtb_scan"):src.index("def pyscf_scan")]
        self.assertGreaterEqual(bloc.count("xtb.base_args("), 2,
                                "l'étape initiale ET le scan doivent passer par les options communes, "
                                "qui portent le solvant")


class NouvellesFigures(unittest.TestCase):
    """« ajoute d'autres figures importantes en analyse QTAIM »."""

    def test_les_figures_sont_declarees_partout(self):
        from lilian.dock import figs_worker as W
        from lilian.ui import qtaimmm_window as F
        for nom in ("barres", "correlation", "nci"):
            self.assertIn(nom, W.FIGURES, "%s doit être une figure connue du processus" % nom)
            self.assertIn(nom, [k for k, _t, _d in F.FIGURES], "%s doit apparaître dans la galerie" % nom)
            self.assertIn(nom, F.AIDE_FIGURES, "%s doit avoir sa fiche « ? »" % nom)

    def test_le_nci_a_son_propre_processus(self):
        from lilian.dock.figs_worker import GROUPES
        groupes = dict(GROUPES)
        self.assertIn("nci", groupes)
        self.assertEqual(groupes["nci"], ["nci"],
                         "la figure la plus chère doit être seule, pour qu'un incident n'emporte "
                         "pas les cartes")

    def test_gradient_reduit_sur_un_cas_connu(self):
        """Sur une densité analytique, s doit valoir ce que dit sa définition."""
        from lilian.dock import qtaimmm_figs as G

        class FausseDensite:
            """ρ(r) = exp(−a·r²) : son gradient est connu exactement."""
            a = 1.3

        import lilian.qm.qtaim as Q
        ancien = Q.density
        Q.density = lambda md, pts: np.exp(-FausseDensite.a * np.sum(np.asarray(pts, float) ** 2, axis=1))
        try:
            pts = np.array([[0.4, 0.0, 0.0], [0.0, 0.7, 0.0]])
            rho, s = G.rdg_et_signe(None, pts)
            r = np.linalg.norm(pts, axis=1)
            attendu_grad = 2 * FausseDensite.a * r * np.exp(-FausseDensite.a * r ** 2)
            attendu = attendu_grad / (2 * (3 * np.pi ** 2) ** (1 / 3) * rho ** (4 / 3))
            np.testing.assert_allclose(s, attendu, rtol=2e-3)
        finally:
            Q.density = ancien

    def test_l_echantillon_nci_n_est_pas_trie(self):
        """Garder les points de plus bas gradient choisit l'échantillon d'après ce qu'on veut y voir."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "dock" / "qtaimmm_figs.py").read_text(
            encoding="utf-8")
        bloc = src[src.index("def nci_points"):src.index("def nci_diagram")]
        self.assertIn("default_rng", bloc, "le tirage doit être au hasard")
        self.assertNotIn("np.argsort(s)", bloc, "trier par gradient biaise le diagramme")


class StockageDesCalculs(unittest.TestCase):
    """« les results, on doit pouvoir les revoir à tout moment sans refaire le calcul »."""

    def test_enregistrer_sous_emporte_le_dossier_des_calculs(self):
        from lilian.project2 import LilianProject
        base = Path(tempfile.mkdtemp())
        src = base / "a.lilian"
        pr = LilianProject.create(src, "essai")
        sid = pr.add_session("Session 1")
        d = pr.files_dir / "runs" / "20261220_000000_dft"
        d.mkdir(parents=True, exist_ok=True)
        (d / "result.json").write_text(json.dumps({"ok": True}), encoding="utf-8")
        pr.add_result(sid, "dft", "Calcul", {}, {}, "", str(d.relative_to(pr.path.parent)))
        pr.close()
        dest = base / "b.lilian"
        LilianProject.open(src).enregistrer_sous(dest)
        self.assertTrue(dest.exists(), "le fichier doit être copié")
        jumeau = dest.parent / (dest.name + ".files")
        self.assertTrue(jumeau.exists(), "le dossier des calculs doit suivre")
        trouves = list(jumeau.rglob("result.json"))
        self.assertTrue(trouves, "les résultats doivent être lisibles depuis la copie")
        self.assertEqual(json.loads(trouves[0].read_text(encoding="utf-8")), {"ok": True})

    def test_les_brouillons_ne_sont_pas_dans_le_dossier_temporaire(self):
        """Un brouillon rangé dans Temp disparaît au redémarrage, avec les calculs dedans."""
        src = (Path(__file__).resolve().parents[1] / "lilian" / "ui" / "main_window.py").read_text(
            encoding="utf-8")
        bloc = src[src.index("def dossier_brouillons"):src.index("def dossier_brouillons") + 1400]
        self.assertIn("AppLocalDataLocation", bloc)
        self.assertNotIn("mkdtemp", bloc, "un brouillon doit survivre au redémarrage")


class VitesseDeLaMd(unittest.TestCase):
    """« chauffage NVT il a pris 27 min alors qu'avogadro2 avait pris 6 min »."""

    def test_le_chauffage_est_proportionnel_a_l_etape(self):
        from lilian.md import worker_src
        self.assertIn("ps_total = min(12.0, 0.2 * demande)", worker_src.WORKER,
                      "le chauffage progressif ne doit pas coûter plus que l'étape demandée : il "
                      "ajoutait 12 ps fixes, soit six fois la durée demandée sur une étape de 2 ps")

    def test_le_debit_est_annonce_en_ns_par_jour(self):
        from lilian.md import worker_src
        self.assertIn("ns/jour", worker_src.WORKER,
                      "sans débit annoncé, on ne peut pas comparer à un autre logiciel")

    def test_l_avancement_est_repris_a_la_reouverture(self):
        from lilian.ui import md_panel
        src = Path(md_panel.__file__).read_text(encoding="utf-8")
        bloc = src[src.index("def _dossier_etapes"):src.index("def _dossier_etapes") + 1600]
        self.assertIn("system.xml", bloc,
                      "on doit retrouver le dossier d'un système déjà construit, pas en créer un neuf")


if __name__ == "__main__":
    unittest.main()
