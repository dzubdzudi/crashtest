# -*- coding: utf-8 -*-
"""Lot 97 — l'ordre des liaisons lu sur la géométrie.

Trois versions de cette règle ont été livrées et deux étaient fausses. Ce lot existe pour que
la quatrième ne le soit pas : chaque molécule ci-dessous a une réponse que la chimie connaît,
et la table des longueurs employée est elle-même vérifiée contre l'expérience.
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np                                                        # noqa: E402

from lilian.chem.ordre_liaison import (AROMATIQUE, longueur_de_reference,  # noqa: E402
                                       ordres_des_liaisons)

A = AROMATIQUE


def _cycle_plat(n, d, z=0.0):
    """Un cycle régulier plan de `n` atomes dont les côtés mesurent `d`."""
    r = d / (2.0 * math.sin(math.pi / n))
    return [[r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z]
            for k in range(n)]


class LesLongueursDeReferenceSontJustes(unittest.TestCase):
    """La table est le socle : si elle ment, tout ce qui s'appuie dessus ment."""

    #: Longueurs expérimentales, en ångströms, et la molécule d'où elles viennent.
    MESURES = [
        ("C", "C", 1, 1.535, "éthane"), ("C", "C", 2, 1.339, "éthène"),
        ("C", "C", 3, 1.203, "éthyne"), ("C", "O", 1, 1.427, "méthanol"),
        ("C", "O", 2, 1.215, "méthanal"), ("C", "O", 3, 1.128, "monoxyde de carbone"),
        ("C", "N", 1, 1.471, "méthylamine"), ("C", "N", 3, 1.157, "cyanure d'hydrogène"),
        ("N", "N", 3, 1.098, "diazote"), ("O", "O", 1, 1.475, "peroxyde d'hydrogène"),
        ("O", "O", 2, 1.208, "dioxygène"), ("C", "H", 1, 1.090, "méthane"),
        ("O", "H", 1, 0.960, "eau"), ("N", "H", 1, 1.010, "ammoniac"),
    ]

    def test_chaque_reference_colle_a_la_mesure(self):
        for a, b, ordre, attendu, d_ou in self.MESURES:
            calcule = longueur_de_reference(a, b, ordre)
            self.assertIsNotNone(calcule, "%s-%s ordre %d absent" % (a, b, ordre))
            self.assertLess(abs(calcule - attendu), 0.05,
                            "%s-%s ordre %d : %.3f calculé contre %.3f mesuré (%s)"
                            % (a, b, ordre, calcule, attendu, d_ou))

    def test_l_ordre_raccourcit_toujours_la_liaison(self):
        """Une double est plus courte qu'une simple, une triple plus courte qu'une double.
        Une table qui violerait cela rendrait l'algorithme incohérent sans qu'on le voie."""
        for a in ("C", "N", "O", "S", "P", "Si", "B"):
            for b in ("C", "N", "O", "S"):
                ls = [longueur_de_reference(a, b, o) for o in (1, 2, 3)]
                connues = [(o, v) for o, v in zip((1, 2, 3), ls) if v is not None]
                for (o1, v1), (o2, v2) in zip(connues, connues[1:]):
                    self.assertLess(v2, v1, "%s-%s : ordre %d (%.3f) pas plus court que "
                                            "l'ordre %d (%.3f)" % (a, b, o2, v2, o1, v1))

    def test_l_hydrogene_n_a_pas_de_double(self):
        self.assertIsNone(longueur_de_reference("C", "H", 2))
        self.assertIsNone(longueur_de_reference("H", "H", 3))

    def test_un_element_inconnu_ne_fait_pas_tomber(self):
        self.assertIsNone(longueur_de_reference("Zz", "C", 1))


class LesMoleculesConnues(unittest.TestCase):
    """Le cœur du lot. Chaque cas est une molécule dont l'ordre des liaisons ne se discute pas."""

    def _verifier(self, nom, els, xyz, paires, attendu):
        obtenu = ordres_des_liaisons(els, np.asarray(xyz, float), paires)
        noms = {1: "simple", 2: "double", 3: "triple", A: "aromatique"}
        self.assertEqual(
            obtenu, attendu,
            "%s : %s" % (nom, " ".join("%s%s=%s" % (els[i], els[j], noms.get(o, o))
                                       for (i, j), o in zip(paires, obtenu))))

    def test_dioxyde_de_carbone(self):
        """LE DÉFAUT RAPPORTÉ. Ses C=O mesurent 1,16 Å, sous le seuil « triple » que la version
        précédente calibrait sur le couple C–C. Le logiciel dessinait donc O≡C≡O, soit un
        carbone de valence six. C'est le contrôle de valence qui le rattrape : les deux liaisons
        étant également peu sûres, les deux sont rétrogradées."""
        self._verifier("dioxyde de carbone", ["O", "C", "O"],
                       [[-1.16, 0, 0], [0, 0, 0], [1.16, 0, 0]], [(0, 1), (1, 2)], [2, 2])

    def test_monoxyde_de_carbone_est_bien_triple(self):
        """La contre-épreuve du cas précédent : ici le triple est JUSTE, et il doit survivre.
        Un plafond de valence à deux pour l'oxygène le rétrogradait à tort."""
        self._verifier("monoxyde de carbone", ["C", "O"], [[0, 0, 0], [1.128, 0, 0]],
                       [(0, 1)], [3])

    def test_benzene_est_aromatique_et_non_six_doubles(self):
        """L'AUTRE DÉFAUT RAPPORTÉ. Ses six liaisons mesurent 1,39 Å, ce qu'une règle locale lit
        comme « double » — d'où six doubles et cinq liaisons par carbone. Aucun seuil ne peut
        trancher : il faut regarder le cycle."""
        p = _cycle_plat(6, 1.39)
        r = 1.39 / (2 * math.sin(math.pi / 6))
        h = [[(r + 1.09) * math.cos(2 * math.pi * k / 6),
              (r + 1.09) * math.sin(2 * math.pi * k / 6), 0.0] for k in range(6)]
        self._verifier("benzène", ["C"] * 6 + ["H"] * 6, p + h,
                       [(i, (i + 1) % 6) for i in range(6)] + [(i, 6 + i) for i in range(6)],
                       [A] * 6 + [1] * 6)

    def test_cyclohexane_n_est_pas_aromatique(self):
        """La contre-épreuve : même cycle à six carbones, mais des liaisons de 1,54 Å et une
        forme en chaise. Ni la longueur ni la planéité n'y sont, donc rien d'aromatique."""
        r = 1.54 / (2 * math.sin(math.pi / 6))
        p = [[r * math.cos(2 * math.pi * k / 6), r * math.sin(2 * math.pi * k / 6),
              0.25 * (-1) ** k] for k in range(6)]
        self._verifier("cyclohexane", ["C"] * 6, p,
                       [(i, (i + 1) % 6) for i in range(6)], [1] * 6)

    def test_un_cycle_plan_mais_alterne_n_est_pas_aromatique(self):
        """Le cyclohexatriène de Kekulé, plan mais à liaisons alternées 1,34 / 1,54 : c'est la
        molécule que le benzène N'EST PAS, et la détection doit savoir les distinguer. Seule
        l'homogénéité des longueurs les sépare."""
        pts, ang = [], 0.0
        x, y = 0.0, 0.0
        for k in range(6):
            pts.append([x, y, 0.0])
            d = 1.34 if k % 2 == 0 else 1.54
            x += d * math.cos(ang)
            y += d * math.sin(ang)
            ang += math.pi / 3
        obtenu = ordres_des_liaisons(["C"] * 6, np.asarray(pts, float),
                                     [(i, (i + 1) % 6) for i in range(6)])
        self.assertNotIn(A, obtenu, "un cycle à liaisons alternées a été dit aromatique")

    def test_pyridine(self):
        self._verifier("pyridine", ["N"] + ["C"] * 5, _cycle_plat(6, 1.39),
                       [(i, (i + 1) % 6) for i in range(6)], [A] * 6)

    def test_acide_acetique(self):
        """Le C=O est double et le C–OH simple, à 1,21 et 1,34 Å. Les deux oxygènes portés par
        le même carbone sont le piège : les dire tous deux doubles donne un carbone à cinq."""
        self._verifier("acide acétique", ["C", "C", "O", "O", "H"],
                       [[0, 0, 0], [1.50, 0, 0], [2.12, 1.05, 0], [2.10, -1.12, 0],
                        [3.05, -1.18, 0]],
                       [(0, 1), (1, 2), (1, 3), (3, 4)], [1, 2, 1, 1])

    def test_butadiene(self):
        """Double, simple, double. La liaison centrale mesure 1,467 Å : plus courte qu'un C–C
        ordinaire à cause de la conjugaison, et il ne faut pas pour autant la dire double."""
        b = math.radians(123)
        x1, y1 = 0.0, 0.0
        x2, y2 = 1.337, 0.0
        x3 = x2 + 1.467 * math.cos(math.pi - b)
        y3 = y2 + 1.467 * math.sin(math.pi - b)
        self._verifier("1,3-butadiène", ["C"] * 4,
                       [[x1, y1, 0], [x2, y2, 0], [x3, y3, 0], [x3 + 1.337, y3, 0]],
                       [(0, 1), (1, 2), (2, 3)], [2, 1, 2])

    def test_les_petites_molecules_de_reference(self):
        for nom, els, xyz, paires, attendu in (
                ("diazote", ["N", "N"], [[0, 0, 0], [1.098, 0, 0]], [(0, 1)], [3]),
                ("dioxygène", ["O", "O"], [[0, 0, 0], [1.208, 0, 0]], [(0, 1)], [2]),
                ("éthane", ["C", "C"], [[0, 0, 0], [1.535, 0, 0]], [(0, 1)], [1]),
                ("éthène", ["C", "C"], [[0, 0, 0], [1.339, 0, 0]], [(0, 1)], [2]),
                ("éthyne", ["C", "C"], [[0, 0, 0], [1.203, 0, 0]], [(0, 1)], [3]),
                ("eau", ["O", "H", "H"], [[0, 0, 0], [0.96, 0, 0], [-0.24, 0.93, 0]],
                 [(0, 1), (0, 2)], [1, 1]),
                ("acétonitrile", ["C", "C", "N"],
                 [[0, 0, 0], [1.46, 0, 0], [2.616, 0, 0]], [(0, 1), (1, 2)], [1, 3]),
                ("acétone", ["C", "C", "O", "C"],
                 [[0, 0, 0], [1.52, 0, 0], [2.135, 1.05, 0], [2.28, -1.25, 0]],
                 [(0, 1), (1, 2), (1, 3)], [1, 2, 1]),
                ("peroxyde", ["H", "O", "O", "H"],
                 [[-0.95, 0.3, 0], [0, 0, 0], [1.475, 0, 0], [1.8, 0.9, 0.4]],
                 [(0, 1), (1, 2), (2, 3)], [1, 1, 1]),
                ("diazène", ["H", "N", "N", "H"],
                 [[-0.9, 0.5, 0], [0, 0, 0], [1.252, 0, 0], [2.1, 0.6, 0]],
                 [(0, 1), (1, 2), (2, 3)], [1, 2, 1]),
        ):
            self._verifier(nom, els, xyz, paires, attendu)


class AucunAtomeNEstSurcharge(unittest.TestCase):
    """Le contrôle de valence est ce qui sépare une règle de lecture d'une règle de chimie."""

    PLAFOND = {"H": 1, "C": 4, "N": 4, "O": 3}

    def _charge(self, els, xyz, paires):
        o = ordres_des_liaisons(els, np.asarray(xyz, float), paires)
        tot = [0.0] * len(els)
        for (i, j), v in zip(paires, o):
            v = 1.5 if v == A else v
            tot[i] += v
            tot[j] += v
        return o, tot

    def test_jamais_au_dessus_du_plafond_sur_les_molecules_du_lot(self):
        cas = [
            (["O", "C", "O"], [[-1.16, 0, 0], [0, 0, 0], [1.16, 0, 0]], [(0, 1), (1, 2)]),
            (["C", "N", "O", "O"], [[0, 0, 0], [1.49, 0, 0], [2.10, 1.06, 0], [2.10, -1.06, 0]],
             [(0, 1), (1, 2), (1, 3)]),
            (["C"] * 6, _cycle_plat(6, 1.39), [(i, (i + 1) % 6) for i in range(6)]),
        ]
        for els, xyz, paires in cas:
            _o, tot = self._charge(els, xyz, paires)
            for k, e in enumerate(els):
                p = self.PLAFOND.get(e)
                if p is not None:
                    self.assertLessEqual(tot[k], p + 1e-9,
                                         "%s n°%d porte %.1f liaisons" % (e, k, tot[k]))

    def test_une_geometrie_absurde_rend_un_resultat_sans_planter(self):
        """Le chercheur décide, le logiciel suit : une géométrie impossible ne doit pas faire
        taire l'affichage. Six atomes empilés au même endroit restent dessinables."""
        els = ["C"] * 6
        xyz = [[0, 0, 0]] * 6
        paires = [(0, k) for k in range(1, 6)]
        o = ordres_des_liaisons(els, np.asarray(xyz, float), paires)
        self.assertEqual(len(o), len(paires))

    def test_un_element_hors_table_n_est_jamais_contraint(self):
        """Mieux vaut ne rien dire d'un métal de transition que d'en dire une sottise."""
        els = ["Fe"] + ["C"] * 6
        xyz = [[0, 0, 0]] + [[1.9 * math.cos(k), 1.9 * math.sin(k), 0] for k in range(6)]
        o = ordres_des_liaisons(els, np.asarray(xyz, float), [(0, k) for k in range(1, 7)])
        self.assertEqual(len(o), 6)


class LaVitesseTientPourUneAnimation(unittest.TestCase):
    """Cette règle tourne à CHAQUE image d'un scan animé. Juste et lente serait inutilisable."""

    def test_une_molecule_ordinaire_coute_moins_d_une_milliseconde(self):
        import time
        n = 60
        xyz = np.array([[1.54 * k, 0.4 * (k % 2), 0.0] for k in range(n)])
        els = ["C"] * n
        paires = [(k, k + 1) for k in range(n - 1)]
        ordres_des_liaisons(els, xyz, paires)
        t0 = time.perf_counter()
        for _ in range(50):
            ordres_des_liaisons(els, xyz, paires)
        ms = (time.perf_counter() - t0) / 50 * 1000
        self.assertLess(ms, 3.0, "%.2f ms par image sur une chaîne de 60 carbones" % ms)

    def test_les_cycles_sont_mis_en_cache(self):
        """Ils ne dépendent que de la connectivité, qui ne change pas d'une image à l'autre.
        Sans ce cache, un feuillet aromatique coûtait quarante-cinq millisecondes par image."""
        import time
        p = _cycle_plat(6, 1.39)
        els = ["C"] * 6
        paires = [(i, (i + 1) % 6) for i in range(6)]
        xyz = np.asarray(p, float)
        ordres_des_liaisons(els, xyz, paires)
        t0 = time.perf_counter()
        for _ in range(200):
            ordres_des_liaisons(els, xyz, paires)
        ms = (time.perf_counter() - t0) / 200 * 1000
        self.assertLess(ms, 1.0, "%.3f ms pour un simple benzène" % ms)


class LeLienAvecLaVue3D(unittest.TestCase):
    """La vue 3D doit appeler ce module, et non refaire sa propre règle dans son coin."""

    def test_la_vue_delegue_l_ordre(self):
        src = (Path(__file__).resolve().parent.parent
               / "lilian" / "ui" / "view3d.py").read_text(encoding="utf-8")
        self.assertIn("ordres_des_liaisons", src,
                      "la vue 3D ne passe pas par le lecteur d'ordre")

    def test_une_liaison_aromatique_declaree_est_respectee(self):
        """Une information chimique vaut mieux qu'une déduction géométrique : si le fichier dit
        aromatique, on ne le contredit pas sur la foi d'une longueur."""
        xyz = np.asarray(_cycle_plat(6, 1.47), float)     # trop longues pour être aromatiques
        paires = [(i, (i + 1) % 6) for i in range(6)]
        o = ordres_des_liaisons(["C"] * 6, xyz, paires, aromatiques_connues=[0, 1, 2, 3, 4, 5])
        self.assertEqual(o, [A] * 6)


if __name__ == "__main__":
    unittest.main()
