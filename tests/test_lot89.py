# -*- coding: utf-8 -*-
"""Lot 89 — RMN : la forme des massifs, le nombre de protons, et ce qui a servi au calcul.

« c'est très opaque » : le panneau donnait un tableau de déplacements et un bâton par signal.
Un bâton ne dit pas ce qu'on lit sur un spectre — le CH₃ d'un éthyle n'est pas une raie, c'est
un triplet 1:2:1, et c'est ce triplet qui dit qu'il a deux voisins. Et rien ne disait sur quelle
structure l'écran avait été calculé.
"""
import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def ethanol():
    """CH₃–CH₂–OH. 0 C(méthyle), 1 C(méthylène), 2 O ; H : 3-5, 6-7, 8(hydroxyle)."""
    from lilian.chem.molecule import Bond, Molecule
    m = Molecule()
    m.add_atom("C", 0.0, 0.0, 0.0)
    m.add_atom("C", 1.5, 0.0, 0.0)
    m.add_atom("O", 2.2, 1.2, 0.0)
    for _ in range(6):
        m.add_atom("H", 0.0, 0.0, 0.0)
    m.bonds = [Bond(0, 1, 1), Bond(1, 2, 1),
               Bond(0, 3, 1), Bond(0, 4, 1), Bond(0, 5, 1),
               Bond(1, 6, 1), Bond(1, 7, 1), Bond(2, 8, 1)]
    return m


def preds_ethanol():
    return [
        {"nucleus": "1H", "atom": 3, "hs": [3, 4, 5], "atoms": [3, 4, 5], "shift": 1.25,
         "conf": "qm"},
        {"nucleus": "1H", "atom": 6, "hs": [6, 7], "atoms": [6, 7], "shift": 3.72, "conf": "qm"},
        {"nucleus": "1H", "atom": 8, "hs": [8], "atoms": [8], "shift": 2.60, "conf": "qm",
         "polar": "OH"},
    ]


def propan_2_ol():
    """(CH₃)₂CH–OH : les six protons des deux méthyles sont équivalents."""
    from lilian.chem.molecule import Bond, Molecule
    m = Molecule()
    for x in (0.0, 1.5, 3.0):
        m.add_atom("C", x, 0.0, 0.0)
    m.add_atom("O", 1.5, 1.4, 0.0)
    for _ in range(8):
        m.add_atom("H", 0.0, 0.0, 0.0)
    m.bonds = [Bond(0, 1, 1), Bond(1, 2, 1), Bond(1, 3, 1),
               Bond(0, 4, 1), Bond(0, 5, 1), Bond(0, 6, 1),
               Bond(2, 7, 1), Bond(2, 8, 1), Bond(2, 9, 1),
               Bond(1, 10, 1), Bond(3, 11, 1)]
    return m


def _relatives(intensites):
    """Intensités ramenées à la plus petite non nulle : 1:2:1 plutôt que 0,25:0,5:0,25."""
    base = min(x for x in intensites if x > 0)
    return [round(x / base, 2) for x in intensites]


# =====================================================================================
#  Le triangle de Pascal
# =====================================================================================
class LeTriangleDePascal(unittest.TestCase):

    def test_les_premieres_lignes(self):
        from lilian.nmr.multiplicite import pascal
        self.assertEqual(pascal(0), [1])
        self.assertEqual(pascal(1), [1, 1])
        self.assertEqual(pascal(2), [1, 2, 1])
        self.assertEqual(pascal(3), [1, 3, 3, 1])
        self.assertEqual(pascal(6), [1, 6, 15, 20, 15, 6, 1])

    def test_chaque_ligne_est_symetrique_et_somme_a_une_puissance_de_deux(self):
        from lilian.nmr.multiplicite import pascal
        for n in range(9):
            ligne = pascal(n)
            self.assertEqual(ligne, ligne[::-1], "ligne %d non symétrique" % n)
            self.assertEqual(sum(ligne), 2 ** n)

    def test_un_nombre_negatif_est_refuse(self):
        from lilian.nmr.multiplicite import pascal
        with self.assertRaises(ValueError):
            pascal(-1)


# =====================================================================================
#  La règle du n+1
# =====================================================================================
class LaMultipliciteSuitLesVoisins(unittest.TestCase):
    """L'exemple donné mot pour mot : « le CH3 d'un CH2CH3 est un triplet 1:2:1 »."""

    def test_le_methyle_d_un_ethyle_est_un_triplet_1_2_1(self):
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        d = MU.decrire(ethanol(), preds[0], preds)
        self.assertEqual(d["nom"], "triplet")
        self.assertEqual(_relatives(d["intensites"]), [1.0, 2.0, 1.0])
        self.assertEqual(d["integration"], 3)

    def test_le_methylene_est_un_quadruplet_1_3_3_1(self):
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        d = MU.decrire(ethanol(), preds[1], preds)
        self.assertEqual(d["nom"], "quadruplet")
        self.assertEqual(_relatives(d["intensites"]), [1.0, 3.0, 3.0, 1.0])
        self.assertEqual(d["integration"], 2)

    def test_le_methylene_n_est_pas_un_quintuplet(self):
        """Il le serait si le proton de l'hydroxyle couplait. Il ne couple pas : il échange trop
        vite. C'est exactement ce qui distingue un spectre d'alcool d'un spectre d'éther."""
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        self.assertEqual(MU.decrire(ethanol(), preds[1], preds)["n_raies"], 4)

    def test_le_proton_echangeable_sort_en_singulet(self):
        """L'échange coupe le couplage DANS LES DEUX SENS. N'exclure que les partenaires
        échangeables donnait au OH de l'éthanol un triplet qu'aucun spectre ne montre."""
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        d = MU.decrire(ethanol(), preds[2], preds)
        self.assertEqual(d["nom"], "singulet")
        self.assertEqual(d["n_raies"], 1)

    def test_on_peut_demander_que_les_echangeables_couplent(self):
        """L'échange dépend du solvant, de la température et de la pureté : en milieu sec et
        aprotique, le couplage du OH se voit."""
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        d = MU.decrire(ethanol(), preds[2], preds, echangeables_couplent=True)
        self.assertEqual(d["nom"], "triplet")

    def test_les_protons_du_meme_groupe_ne_se_dedoublent_pas(self):
        """Trois protons équivalents ne couplent pas entre eux : le CH₃ voit les DEUX protons du
        CH₂, pas ses propres voisins de groupe."""
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        part = MU.partenaires(ethanol(), preds[0], preds)
        self.assertEqual([n for n, _d in part], [2])

    def test_six_protons_equivalents_donnent_un_septuplet(self):
        """Les deux méthyles d'un isopropyle sont équivalents : un seul partenaire à six
        protons, donc sept raies — et non deux quadruplets."""
        from lilian.nmr import multiplicite as MU
        m = propan_2_ol()
        preds = [
            {"nucleus": "1H", "atom": 4, "hs": [4, 5, 6, 7, 8, 9], "atoms": [4, 5, 6, 7, 8, 9],
             "shift": 1.20, "conf": "qm"},
            {"nucleus": "1H", "atom": 10, "hs": [10], "atoms": [10], "shift": 4.02, "conf": "qm"},
            {"nucleus": "1H", "atom": 11, "hs": [11], "atoms": [11], "shift": 2.20, "conf": "qm",
             "polar": "OH"},
        ]
        methine = MU.decrire(m, preds[1], preds)
        self.assertEqual(methine["nom"], "septuplet")
        self.assertEqual(_relatives(methine["intensites"]), [1.0, 6.0, 15.0, 20.0, 15.0, 6.0, 1.0])
        methyles = MU.decrire(m, preds[0], preds)
        self.assertEqual(methyles["nom"], "doublet")
        self.assertEqual(methyles["integration"], 6)

    def test_deux_partenaires_inequivalents_donnent_un_multiplet(self):
        """ON NE PEUT PAS TRANCHER, ET ON NE FAIT PAS SEMBLANT.

        « doublet de quadruplets » suppose deux constantes de couplage DIFFÉRENTES, donc huit
        raies ; « quintuplet » suppose qu'elles sont égales, donc cinq. Nous n'avons aucune des
        deux valeurs — un calcul GIAO ne donne pas de J — et choisir reviendrait à tirer au sort
        entre deux spectres qui ne se ressemblent pas.
        """
        from lilian.nmr.multiplicite import motif, nom
        part = [(1, 5.0), (3, 1.0)]
        self.assertEqual(nom(part), "multiplet")
        self.assertEqual(nom(part, langue_courte=True), "m")
        # Le dessin suit le même choix : un couplage unique, donc les raies se superposent.
        self.assertEqual(len(motif(part)), 5)
        base = min(x for x in motif(part) if x > 0)
        self.assertEqual([round(x / base, 2) for x in motif(part)], [1.0, 4.0, 6.0, 4.0, 1.0])

    def test_un_carbone_n_a_pas_de_multiplicite(self):
        """Un spectre ¹³C de routine est découplé du proton : inventer une multiplicité
        dessinerait un spectre que personne ne mesure."""
        from lilian.nmr import multiplicite as MU
        p = {"nucleus": "13C", "atom": 0, "hs": [], "atoms": [0], "shift": 18.4}
        d = MU.decrire(ethanol(), p, preds_ethanol())
        self.assertEqual(d["n_raies"], 1)
        self.assertEqual(d["integration"], 0)

    def test_les_abreges_sont_ceux_d_une_partie_experimentale(self):
        from lilian.nmr.multiplicite import nom
        self.assertEqual(nom([(2, 1.0)], langue_courte=True), "t")
        self.assertEqual(nom([(3, 1.0)], langue_courte=True), "q")
        self.assertEqual(nom([], langue_courte=True), "s")

    def test_au_dela_de_sept_raies_on_dit_multiplet(self):
        """Nommer « nonuplet » un massif de neuf raies serait se donner une précision que le
        premier ordre ne porte pas."""
        from lilian.nmr.multiplicite import nom
        self.assertEqual(nom([(9, 1.0)]), "multiplet")


class LePremierOrdreAUnDomaineDeValidite(unittest.TestCase):
    """La règle du n+1 suppose Δν ≫ J. Quand deux protons couplés ont des déplacements voisins,
    le massif réel n'est plus un multiplet de Pascal : les intensités penchent l'une vers l'autre
    et des raies apparaissent. Dessiner Pascal là serait montrer un spectre qui n'existe pas."""

    def test_deux_signaux_eloignes_sont_du_premier_ordre(self):
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        self.assertFalse(MU.decrire(ethanol(), preds[0], preds)["premier_ordre_douteux"])

    def test_deux_signaux_voisins_sont_signales(self):
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        preds[1]["shift"] = 1.27                       # 0,02 ppm du CH₃ : Δν ≈ 8 Hz à 400 MHz
        self.assertTrue(MU.decrire(ethanol(), preds[0], preds)["premier_ordre_douteux"])

    def test_le_seuil_depend_de_la_frequence_du_spectrometre(self):
        """Le même couple de signaux est du second ordre à 60 MHz et du premier à 600."""
        from lilian.nmr import multiplicite as MU
        preds = preds_ethanol()
        preds[1]["shift"] = 1.45
        self.assertTrue(MU.decrire(ethanol(), preds[0], preds, frequence_mhz=60.0)
                        ["premier_ordre_douteux"])
        self.assertFalse(MU.decrire(ethanol(), preds[0], preds, frequence_mhz=600.0)
                         ["premier_ordre_douteux"])


# =====================================================================================
#  Le dessin
# =====================================================================================
class LeSpectreMontreLesMassifs(unittest.TestCase):

    def _trace(self, integration=True):
        from lilian.ui.nmr_dialog import StickPlot
        _app()
        preds = preds_ethanol()
        t = StickPlot(preds, 0.0, 12.0, mol=ethanol(), tous=preds)
        t.poser_integration(integration)
        t.resize(700, 240)
        self.addCleanup(t.deleteLater)
        return t

    def test_chaque_signal_garde_sa_forme(self):
        t = self._trace()
        formes = sorted((m["forme"]["nom"], m["n"]) for m in t._massifs())
        self.assertEqual(formes, [("quadruplet", 2), ("singulet", 1), ("triplet", 3)])

    def test_deux_massifs_de_formes_differentes_ne_fusionnent_pas(self):
        """Deux signaux au même déplacement se RECOUVRENT sur un spectre : ils ne se confondent
        pas en un bâton plus haut."""
        from lilian.ui.nmr_dialog import StickPlot
        _app()
        preds = preds_ethanol()
        preds[1]["shift"] = preds[0]["shift"]
        t = StickPlot(preds, 0.0, 12.0, mol=ethanol(), tous=preds)
        self.addCleanup(t.deleteLater)
        noms = {m["forme"]["nom"] for m in t._massifs() if m["forme"]}
        self.assertIn("triplet", noms)
        self.assertIn("quadruplet", noms)

    def test_le_dessin_ne_leve_rien(self):
        from PySide6.QtGui import QPixmap
        t = self._trace()
        img = QPixmap(700, 240)
        t.render(img)
        self.assertFalse(img.isNull())

    def test_sans_molecule_le_spectre_reste_en_batons(self):
        """Un résultat relu d'une ancienne version n'a pas forcément sa molécule sous la main :
        le spectre doit s'afficher quand même, sans multiplicité."""
        from lilian.ui.nmr_dialog import StickPlot
        _app()
        preds = preds_ethanol()
        t = StickPlot(preds, 0.0, 12.0, mol=None, tous=preds)
        self.addCleanup(t.deleteLater)
        self.assertTrue(all(m["forme"] is None for m in t._massifs()))

    def test_l_accolade_est_tracee_sous_le_nombre_de_protons(self):
        from tests.aide_inspecteur import corps_de
        src = corps_de("lilian/ui/nmr_dialog.py", "_accolade")
        self.assertIn("QPainterPath", src, "l'accolade n'est pas tracée")
        self.assertIn("LARGEUR_MIN", src,
                      "une accolade de dix pixels ressemble à un accent circonflexe")

    def test_l_echelle_des_couplages_est_dite(self):
        """Un couplage de 7 Hz à 400 MHz vaut 0,0175 ppm : moins d'un pixel. Taire que
        l'écartement n'est pas à l'échelle laisserait mesurer des J sur le dessin."""
        src = (pathlib.Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "nmr_panel.py").read_text(encoding="utf-8")
        self.assertIn("n'est PAS", src)
        self.assertIn("0,0175 ppm", src)


# =====================================================================================
#  Ce qui a servi au calcul
# =====================================================================================
class LeCalculDitSurQuoiIlAPorte(unittest.TestCase):
    """« aucun fichier associé (géométries avant/après…) » et « c'est très opaque »."""

    def test_l_ecart_ignore_un_simple_deplacement(self):
        """Sans recalage, deux copies de la même molécule placées à deux endroits donnent un
        écart énorme : on mesurerait la translation, pas la différence de forme."""
        import numpy as np
        from lilian.nmr.qmnmr import rmsd_apres_recalage
        A = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
        self.assertAlmostEqual(rmsd_apres_recalage(A, A + 7.0), 0.0, places=6)

    def test_l_ecart_voit_une_deformation(self):
        import numpy as np
        from lilian.nmr.qmnmr import rmsd_apres_recalage
        A = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0]])
        B = A.copy()
        B[2, 1] = 1.5
        self.assertGreater(rmsd_apres_recalage(A, B), 0.1)

    def test_les_conformeres_ecartes_figurent_quand_meme(self):
        """Sans cette ligne, on ne distingue pas « il n'y en avait qu'un » de « il y en avait
        cinq et quatre ont été écartés »."""
        from lilian.nmr.qmnmr import _detail_des_conformeres
        els = ["C", "H"]
        geom = [[0.0, 0, 0], [1.0, 0, 0]]
        runs = [{"E": -100.0, "geom": geom}, {"E": -99.99, "geom": geom}, {"E": -99.0, "geom": geom}]
        detail = _detail_des_conformeres(els, runs, [0.7, 0.3, 0.0], 298.15)
        self.assertEqual(len(detail), 3)
        self.assertEqual([c["retenu"] for c in detail], [True, True, False])
        self.assertTrue(detail[0]["plus_stable"])

    def test_les_energies_relatives_partent_du_plus_stable(self):
        from lilian.nmr.qmnmr import _detail_des_conformeres
        runs = [{"E": -99.0, "geom": None}, {"E": -100.0, "geom": None}]
        detail = _detail_des_conformeres(["C"], runs, [0.0, 1.0], 298.15)
        self.assertAlmostEqual(detail[1]["energie_relative_kj"], 0.0, places=6)
        self.assertGreater(detail[0]["energie_relative_kj"], 2000.0)

    def test_les_geometries_sont_ecrites_sur_le_disque(self):
        """Elles existaient en mémoire et disparaissaient avec le processus : l'onglet Files d'un
        calcul RMN était vide, alors que c'est la première chose qu'on veut revoir."""
        from lilian.nmr.qmnmr import _detail_des_conformeres, _ecrire_les_geometries
        d = pathlib.Path(tempfile.mkdtemp())
        els = ["C", "H", "H"]
        geom = [[0.0, 0, 0], [1.0, 0, 0], [0.0, 1.0, 0]]
        runs = [{"E": -100.0, "geom": geom}, {"E": -99.0, "geom": geom}]
        detail = _detail_des_conformeres(els, runs, [1.0, 0.0], 298.15)
        self.assertEqual(_ecrire_les_geometries(d, els, detail, lambda *_a: None), 2)
        ecrits = sorted(p.name for p in (d / "geometries").glob("*.xyz"))
        self.assertEqual(ecrits, ["conf_01.xyz", "conf_02_ecarte.xyz"])
        texte = (d / "geometries" / "conf_01.xyz").read_text(encoding="utf-8").split("\n")
        self.assertEqual(texte[0].strip(), "3", "le compte d'atomes du .xyz est faux")
        self.assertIn("poids 100.0 %", texte[1])
        self.assertTrue(texte[2].startswith("C "))

    def test_une_ecriture_impossible_ne_fait_pas_echouer_le_calcul(self):
        """Un calcul qui a abouti ne doit pas être perdu parce qu'un dossier est en lecture seule."""
        from lilian.nmr.qmnmr import _ecrire_les_geometries
        dits = []
        n = _ecrire_les_geometries("/proc/interdit/vraiment", ["C"],
                                   [{"index": 0, "geometrie": [[0.0, 0, 0]],
                                     "energie_hartree": -1.0, "energie_relative_kj": 0.0,
                                     "poids": 1.0, "retenu": True}], dits.append)
        self.assertEqual(n, 0)
        self.assertTrue(dits, "l'échec d'écriture est passé sous silence")


class LOngletDInformationsEstRempli(unittest.TestCase):

    def _panneau(self):
        from lilian.ui.nmr_panel import NmrPanel
        _app()
        d = pathlib.Path(tempfile.mkdtemp())
        p = NmrPanel(lambda: ethanol(), lambda: None, lambda: str(d))
        self.addCleanup(p.deleteLater)
        return p

    def _res(self):
        return {"ok": True, "preds": preds_ethanol(), "reference": {"C": 188.1, "H": 31.8},
                "reference_how": "calculé", "weights": [0.72, 0.28], "n_conf": 3, "n_kept": 2,
                "notes": [], "level": "PBE0/def2-SVP", "solvent": "C-PCM / chloroforme",
                "temperature": 298.15, "boltzmann_cut": 1.0,
                "conformeres": [
                    {"index": 0, "energie_hartree": -155.1, "energie_relative_kj": 0.0,
                     "poids": 0.72, "retenu": True, "rmsd_au_plus_stable": 0.0,
                     "plus_stable": True, "geometrie": None},
                    {"index": 1, "energie_hartree": -155.09, "energie_relative_kj": 26.2,
                     "poids": 0.0, "retenu": False, "rmsd_au_plus_stable": 1.237,
                     "plus_stable": False, "geometrie": None}]}

    def test_les_ecrans_du_tms_sont_donnes(self):
        p = self._panneau()
        p._fill(preds_ethanol(), self._res())
        html = p.infos.toHtml()
        self.assertIn("188.10", html, "l'écran du TMS sur le carbone n'est pas affiché")
        self.assertIn("31.80", html)

    def test_les_conformeres_et_leurs_poids_sont_donnes(self):
        p = self._panneau()
        p._fill(preds_ethanol(), self._res())
        html = p.infos.toHtml()
        self.assertIn("72.0 %", html)
        self.assertIn("1.237", html, "l'écart entre conformères n'est pas affiché")
        self.assertIn("26.20", html, "l'énergie relative n'est pas affichée")

    def test_un_resultat_ancien_le_dit_au_lieu_de_mentir(self):
        p = self._panneau()
        res = self._res()
        res.pop("conformeres")
        p._fill(preds_ethanol(), res)
        self.assertIn("version", p.infos.toHtml())

    def test_sans_reference_on_dit_que_ce_sont_des_ecrans(self):
        """Afficher des σ sous l'étiquette δ serait faux de près de deux cents ppm."""
        p = self._panneau()
        res = self._res()
        res["reference"] = None
        p._fill(preds_ethanol(), res)
        self.assertIn("σ", p.infos.toHtml())

    def test_les_cases_agissent_sans_refaire_le_calcul(self):
        p = self._panneau()
        p._fill(preds_ethanol(), self._res())
        p.chk_integration.setChecked(True)
        self.assertTrue(all(t.montrer_integration for t in p._traces))
        p.chk_multi.setChecked(False)
        self.assertTrue(all(not t.montrer_multiplicite for t in p._traces))

    def test_l_onglet_des_deplacements_ne_dit_plus_displacements(self):
        """« Déplacements » tout court sert aussi à l'outil de déplacement de la vue 3D, et une
        table de traduction ne distingue pas deux sens du même mot."""
        import lilian.i18n as i18n
        from lilian.traduction import tr_texte
        avant = i18n.lang()
        self.addCleanup(lambda: i18n.set_lang(avant))
        i18n.set_lang("en")
        self.assertEqual(tr_texte("Déplacements chimiques"), "Chemical shifts")


if __name__ == "__main__":
    unittest.main()
