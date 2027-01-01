"""Lot 51 : la carte QTAIM ne doit plus coller aux doigts, et l'onglet Info dit tout.

Le lag de la carte venait du DESSIN, pas du calcul, ce qui n'allait pas de soi : on cherche
d'abord du côté de la grille. Mesuré, la repeinture coûtait 56 ms sur une poche de six cents
atomes — dix-sept images par seconde — parce que chaque atome déclenchait deux changements d'état
du peintre et parce que les liaisons covalentes étaient recalculées à chaque image.
"""
from __future__ import annotations

import os
import sys
import time
import unittest
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                                  # noqa: E402
from PySide6.QtGui import QImage, QPaintEvent                               # noqa: E402
from PySide6.QtCore import QRect                                           # noqa: E402

_app = QApplication.instance() or QApplication([])

from lilian.dock import qtaimmm_figs as G                                   # noqa: E402
from lilian.qm.orbitals import parse_molden                                 # noqa: E402
from lilian.ui import cartes                                               # noqa: E402

MOLDEN = RACINE / "tests" / "data" / "water_pyscf.molden"


def _md():
    return parse_molden(MOLDEN.read_text(encoding="utf-8"))


def _poche(n_at: int, graine: int = 7):
    """Une poche de liaison : des atomes répartis dans une boîte, comme un site de protéine."""
    rng = np.random.default_rng(graine)
    P = rng.uniform(-5.0, 5.0, (n_at, 3))
    els = list(rng.choice(["C", "N", "O", "H"], n_at))
    lig = np.zeros(n_at, bool)
    lig[:min(25, n_at)] = True
    return {"xyz": P, "els": els, "is_ligand": lig}


def _vue_prete(cl, hu=5.5, hv=4.3, cps=()):
    md = _md()
    vue = cartes.VueCarte()
    vue.resize(900, 700)
    plane = cartes.plan_principal(np.asarray(md.atoms, float))
    vue.poser(md, cl, list(cps), None, plane, hu, hv)
    fin = time.perf_counter() + 40
    while time.perf_counter() < fin:
        _app.processEvents()
        time.sleep(0.004)
        if not vue.occupe and vue._n_courant >= cartes.N_FINE and not vue._timer.isActive():
            break
    return vue


def _cout_repeinture(vue, n=15, series=5) -> float:
    """Secondes par repeinture : le MEILLEUR temps de plusieurs séries.

    Une mesure unique sur une machine à deux cœurs capte autant l'ordonnanceur et le ramasse-miettes
    que l'algorithme ; ce test tombait alors au milieu de la suite et passait seul, c'est-à-dire
    qu'il signalait une panne là où il n'y en avait pas — le pire défaut d'un test, puisqu'on finit
    par ne plus le croire. Le minimum de plusieurs séries écarte ce bruit : rien ne rend une
    repeinture plus rapide qu'elle ne l'est, donc la série la plus rapide est la plus proche du coût
    réel.
    """
    ev = QPaintEvent(QRect(0, 0, 900, 700))
    vue.paintEvent(ev)                       # une passe pour amorcer les caches
    meilleur = float("inf")
    for _ in range(series):
        t = time.perf_counter()
        for _ in range(n):
            vue.paintEvent(ev)
        meilleur = min(meilleur, (time.perf_counter() - t) / n)
    return meilleur


class RepeintureDeLaCarte(unittest.TestCase):
    """La repeinture ne doit plus s'effondrer quand la poche grossit."""

    def test_six_cents_atomes_restent_jouables(self):
        """Avant : 56 ms, soit 17 images par seconde.

        LE SEUIL EST RELATIF, ET POURQUOI IL A DÛ LE DEVENIR. Il valait 1/30 de seconde, en
        absolu. Ce test prend pourtant déjà le MEILLEUR de cinq séries pour écarter le bruit de
        l'ordonnanceur — et il est quand même tombé une fois, au milieu d'une suite complète qui
        chargeait la machine. Un seuil absolu ne mesure pas seulement le code : il mesure aussi
        la machine et ce qui tourne à côté, et il finit par signaler une panne là où il n'y en a
        pas. C'est le pire défaut d'un test, parce qu'on apprend alors à ne plus le croire.

        On mesure donc d'abord le coût d'une poche MINUSCULE dans le même processus et dans les
        mêmes conditions : c'est l'étalon de la machine à cet instant. Le coût à 600 atomes doit
        rester dans un multiple raisonnable de cet étalon. Une machine deux fois plus lente rend
        les deux mesures deux fois plus lentes, et le rapport ne bouge pas — ce qui est
        exactement ce qu'on veut vérifier : le dessin ne s'effondre pas avec le nombre d'atomes.

        Le plafond absolu est gardé, mais très large : il n'est plus là que pour attraper une
        catastrophe — une repeinture d'un quart de seconde reste injouable, quelle que soit la
        machine.
        """
        etalon = _cout_repeinture(_vue_prete(_poche(20)))
        vue = _vue_prete(_poche(600))
        dt = _cout_repeinture(vue)
        self.assertLess(dt, max(40.0 * etalon, 1 / 30.0),
                        f"repeinture à {dt*1000:.1f} ms sur 600 atomes pour un étalon de "
                        f"{etalon*1000:.2f} ms : le dessin s'effondre avec le nombre d'atomes")
        self.assertLess(dt, 0.25,
                        f"repeinture à {dt*1000:.0f} ms : injouable sur n'importe quelle machine")

    def test_le_cout_ne_croit_pas_plus_vite_que_les_atomes(self):
        """Le dessin naïf croissait en carré : 1,3 ms à 3 atomes, 56 ms à 600.

        En groupant, le coût redevient à peu près proportionnel. On vérifie que doubler le nombre
        d'atomes ne fait pas plus que tripler le coût — le carré en ferait quadrupler.
        """
        d300 = _cout_repeinture(_vue_prete(_poche(300)))
        d600 = _cout_repeinture(_vue_prete(_poche(600)))
        self.assertLess(d600, 3.0 * d300 + 0.002,
                        f"300 atomes : {d300*1000:.1f} ms, 600 atomes : {d600*1000:.1f} ms — "
                        "le coût explose encore")


class LiaisonsEnCache(unittest.TestCase):
    """`_covalent_pairs` compare toutes les paires : il ne doit pas tourner à chaque image."""

    def test_les_liaisons_ne_sont_calculees_quune_fois(self):
        cl = _poche(300)
        vue = _vue_prete(cl)
        appels = [0]
        vrai = G._covalent_pairs

        def compte(*a, **k):
            appels[0] += 1
            return vrai(*a, **k)

        G._covalent_pairs = compte
        try:
            ev = QPaintEvent(QRect(0, 0, 900, 700))
            for _ in range(10):
                vue.paintEvent(ev)
        finally:
            G._covalent_pairs = vrai
        self.assertLessEqual(appels[0], 1,
                             f"{appels[0]} recalculs des liaisons pour 10 repeintures")

    def test_le_cache_suit_un_changement_de_molecule(self):
        """Un cache qui ne se rafraîchit pas est pire que pas de cache."""
        vue = _vue_prete(_poche(60))
        P1 = np.asarray(vue.cl["xyz"], float)
        els1 = list(vue.cl["els"])
        a = vue._liaisons(P1, els1)
        b = vue._liaisons(P1, els1)
        self.assertIs(a, b, "le cache ne sert pas")
        autre = _poche(60, graine=99)
        c = vue._liaisons(np.asarray(autre["xyz"], float), list(autre["els"]))
        self.assertIsNot(a, c, "le cache a resservi pour une autre molécule")
        self.assertEqual(c, G._covalent_pairs(np.asarray(autre["xyz"], float), list(autre["els"])))


class EtranglementDuRecalcul(unittest.TestCase):
    """Pendant un geste, la grille grossière ne doit pas être relancée à chaque pixel."""

    def test_le_delai_suit_le_cout_mesure(self):
        vue = _vue_prete(_poche(30))
        vue._cout_rapide = 0.400           # on fait comme si la grille coûtait 400 ms
        vue._t_lance = time.monotonic()
        vue.occupe = False
        lances = [0]
        vrai = vue.recalculer

        def compte(n=cartes.N_FINE):
            lances[0] += 1
            return vrai(n)

        vue.recalculer = compte
        for _ in range(30):                # trente mouvements de souris d'affilée
            vue._demander_grossier()
        self.assertEqual(0, lances[0],
                         "une grille a été lancée alors que la précédente coûtait 400 ms")
        self.assertTrue(vue._geste_en_attente, "le recalcul en attente n'a pas été noté")

    def test_un_geste_fini_passe_en_grille_fine(self):
        """L'étranglement ne doit pas retenir la grille fine : c'est elle qu'on attend."""
        vue = _vue_prete(_poche(30))
        vu = []
        vue.recalculer = lambda n=cartes.N_FINE: vu.append(n)
        vue._apres_geste(fin=True)
        self.assertEqual([cartes.N_FINE], vu)
        self.assertFalse(vue._geste_en_attente)


class DessinGroupe(unittest.TestCase):
    """Le regroupement ne doit pas changer ce qui s'affiche."""

    def test_les_atomes_sont_toujours_dessines(self):
        """Une optimisation qui supprime le dessin serait très rapide et parfaitement inutile."""
        cl = _poche(220)
        vue = _vue_prete(cl)
        ellipses = [0]
        lignes = [0]
        ev = QPaintEvent(QRect(0, 0, 900, 700))
        from PySide6.QtGui import QPainter
        vrai_pa = type(vue)._peindre_atomes

        def pa(self, p):
            _e, _l = p.drawEllipse, p.drawLines
            p.drawEllipse = lambda *a, **k: (ellipses.__setitem__(0, ellipses[0] + 1), _e(*a, **k))[1]
            p.drawLines = lambda *a, **k: (lignes.__setitem__(0, lignes[0] + 1), _l(*a, **k))[1]
            return vrai_pa(self, p)

        type(vue)._peindre_atomes = pa
        try:
            vue.paintEvent(ev)
        finally:
            type(vue)._peindre_atomes = vrai_pa
        self.assertGreater(ellipses[0], 0, "aucun atome dessiné")
        self.assertGreater(lignes[0], 0, "aucune liaison dessinée")

    def test_les_atomes_hors_cadre_sont_ecartes(self):
        """Le masque vectorisé doit retenir exactement les mêmes atomes que l'ancien test par
        atome : dans le cadre ET à moins de 1,6 Å du plan."""
        cl = _poche(300)
        vue = _vue_prete(cl)
        P = np.asarray(cl["xyz"], float)
        q = G._project(vue.plane, P)
        attendu = [k for k in range(len(q))
                   if -vue.hu <= q[k, 0] <= vue.hu and -vue.hv <= q[k, 1] <= vue.hv]
        dans = (np.abs(q[:, 0]) <= vue.hu) & (np.abs(q[:, 1]) <= vue.hv)
        self.assertEqual(attendu, list(np.nonzero(dans)[0]))

    def test_aucun_arrondi_de_lopacite(self):
        """On a essayé d'arrondir l'opacité pour réunir les groupes : mesuré, cela ne rapportait
        rien (6,4 ms contre 7,4 ms, dans le bruit) et cela modifiait le rendu. Le code ne doit pas
        y revenir sans mesure à l'appui."""
        src = (RACINE / "lilian" / "ui" / "cartes.py").read_text(encoding="utf-8")
        code = "\n".join(l.split("#", 1)[0] if l.lstrip().startswith("#") else l
                         for l in src.splitlines())
        self.assertNotIn("PAS_OPACITE", code)
        self.assertEqual(2, code.count("cran = alpha"))


class ContoursVectorises(unittest.TestCase):
    """Les lignes de niveau partaient segment par segment : 482 appels de dessin par image."""

    def test_un_appel_de_dessin_par_niveau(self):
        vue = _vue_prete(_poche(30))
        self.assertTrue(vue._segments, "aucun contour calculé : le test ne prouve rien")
        total = sum(len(uu) for _lv, uu, _vv in vue._segments)
        self.assertGreater(total, 50, "trop peu de segments pour que la mesure ait un sens")
        appels = [0]
        ev = QPaintEvent(QRect(0, 0, 900, 700))
        vrai = type(vue)._peindre_contours

        def pc(self, p):
            # Le compteur est REFERMÉ à la sortie : le peintre est le même pour les atomes et les
            # points critiques, dessinés juste après, et sans cela on compterait leurs appels aussi.
            _l, _li = p.drawLines, p.drawLine
            p.drawLines = lambda *a, **k: (appels.__setitem__(0, appels[0] + 1), _l(*a, **k))[1]
            p.drawLine = lambda *a, **k: (appels.__setitem__(0, appels[0] + 1000), _li(*a, **k))[1]
            try:
                return vrai(self, p)
            finally:
                p.drawLines, p.drawLine = _l, _li

        type(vue)._peindre_contours = pc
        try:
            vue.paintEvent(ev)
        finally:
            type(vue)._peindre_contours = vrai
        self.assertGreater(appels[0], 0, "aucun contour dessiné")
        self.assertLessEqual(appels[0], len(vue._segments),
                             f"{appels[0]} appels de dessin pour {len(vue._segments)} niveaux "
                             f"({total} segments) : le dessin est reparti segment par segment")


class OngletInfo(unittest.TestCase):
    """L'onglet Info remanié : inspirations retirées, versions ajoutées, crédits séparés."""

    @classmethod
    def setUpClass(cls):
        from lilian.ui.info_dialog import InfoDialog
        cls.d = InfoDialog()
        cls.infos = cls.d.vue_infos.toHtml()
        cls.credits = cls.d.vue_credits.toHtml()

    @classmethod
    def tearDownClass(cls):
        cls.d.close()

    def test_les_cinq_sous_onglets(self):
        noms = [self.d.tabs.tabText(i) for i in range(self.d.tabs.count())]
        # Le journal des versions a quitté Info (lot 56) : il reste dans `changelog.py` et le README.
        self.assertEqual(["Infos", "Détails", "Crédits", "Moteurs"], noms)

    def test_la_partie_inspiration_est_retiree(self):
        """Elle était dans « Infos » et il l'a demandée retirée."""
        self.assertNotIn("nspiration", self.infos)
        self.assertNotIn("Can I lick it", self.infos)

    def test_les_versions_sont_affichees(self):
        """Sans version, le tableau des logiciels ne sert à rien pour un article."""
        from lilian.changelog import SOFTWARE
        self.assertIn("Logiciels intégrés", self.infos)
        xtb = next(s for s in SOFTWARE if s.name == "xtb")
        self.assertIn(xtb.version, self.infos)

    def test_les_mis_en_avant_existent_dans_la_table(self):
        """Un nom mal orthographié disparaîtrait du tableau sans la moindre erreur."""
        from lilian.ui.info_dialog import EN_AVANT
        from lilian.changelog import SOFTWARE
        noms = {s.name for s in SOFTWARE}
        self.assertEqual([], [n for n in EN_AVANT if n not in noms])

    def test_les_cles_de_version_existent_aussi(self):
        from lilian.ui.info_dialog import CLES_VERSION
        from lilian.changelog import SOFTWARE
        noms = {s.name for s in SOFTWARE}
        self.assertEqual([], [n for n in CLES_VERSION if n not in noms])

    def test_les_credits_nont_plus_le_journal(self):
        """« retire la partie journal » : les crédits ne gardent que le tableau et les références."""
        self.assertIn("Références à citer", self.credits)
        self.assertNotIn("Journal des versions", self.credits)
        # Aucun numéro de version de Lilian : c'est la marque du journal.
        self.assertNotIn("0.42.", self.credits)

    def test_les_credits_citent_auteurs_et_sources(self):
        """La colonne « Source » porte la RÉFÉRENCE à citer, et l'adresse seulement à défaut.

        Elle portait un lien cliquable nommé « source ». Une adresse de dépôt ne se recopie pas
        dans une bibliographie, et c'est pourtant ce qu'on vient chercher dans un tableau de
        crédits : un auteur, une revue, une année. L'adresse ne reste donc que pour les logiciels
        sans article, et en clair, pour qu'on puisse la recopier.
        """
        from lilian.changelog import SOFTWARE, reference_de
        for s in SOFTWARE:
            self.assertIn(s.name, self.credits, f"{s.name} absent des crédits")
        grimme = next(s for s in SOFTWARE if s.name == "xtb")
        self.assertIn("Grimme", self.credits)
        ref = reference_de(grimme, False)
        self.assertTrue(ref, "xtb devrait avoir une référence bibliographique")
        self.assertIn(ref, self.credits)
        # et pas de lien cliquable nommé « source » pour un logiciel qui a un article
        self.assertNotIn(">source<", self.credits)

    def test_sans_article_la_source_reste_une_adresse_en_clair(self):
        """« ou alors du github si ya pas » : le repli, vérifié sur un cas réel.

        `importlib_resources` est une dépendance sans article : la colonne doit alors porter son
        adresse, écrite en clair et non cachée derrière un lien.
        """
        from lilian.changelog import SOFTWARE, reference_de
        s = next(x for x in SOFTWARE if x.name == "importlib_resources")
        self.assertEqual(s.source, reference_de(s, False),
                         "sans article, la référence doit se replier sur l'adresse")
        self.assertIn(s.source, self.credits)

    def test_le_journal_est_dans_son_onglet(self):
        """Retiré des crédits, mais pas perdu."""
        from lilian.changelog import changelog_html
        self.assertIn("0.42", changelog_html())

    def test_les_boutons_de_navigation_existent(self):
        from PySide6.QtWidgets import QPushButton
        libelles = [b.text() for b in self.d.findChildren(QPushButton)]
        for attendu in ("Aller voir le calcul quantique", "Aller voir le docking",
                        "Aller voir la dynamique"):
            self.assertIn(attendu, libelles)

    def test_les_boutons_sans_fenetre_principale_sont_inertes(self):
        """Info s'ouvre aussi sans fenêtre principale : elle ne doit pas planter pour autant."""
        from PySide6.QtWidgets import QPushButton
        b = next(b for b in self.d.findChildren(QPushButton)
                 if b.text() == "Aller voir le docking")
        self.assertFalse(b.isEnabled())


class MoteursDansInfo(unittest.TestCase):
    """Le panneau des moteurs a quitté le menu DFT."""

    def test_le_panneau_est_un_widget(self):
        from lilian.ui.engines_dialog import PanneauMoteurs
        from PySide6.QtWidgets import QWidget
        self.assertTrue(issubclass(PanneauMoteurs, QWidget))

    def test_lancienne_fenetre_marche_encore(self):
        """Du code et des tests l'ouvraient : l'enveloppe doit rester utilisable."""
        from lilian.ui.engines_dialog import EnginesDialog
        d = EnginesDialog()
        try:
            self.assertTrue(hasattr(d, "log"))
            self.assertTrue(callable(d._refresh))
        finally:
            d.close()

    def test_plus_dentree_dans_le_menu_dft(self):
        src = (RACINE / "lilian" / "ui" / "main_window.py").read_text(encoding="utf-8")
        code = "\n".join(l.split("#", 1)[0] if l.lstrip().startswith("#") else l
                         for l in src.splitlines())
        self.assertNotIn('dm.addAction("Moteurs de calcul', code)

    def test_les_renvois_pointent_vers_le_nouvel_endroit(self):
        """Un message qui envoie l'utilisateur dans un menu disparu est pire que pas de message."""
        fautifs = []
        for f in (RACINE / "lilian").rglob("*.py"):
            if f.name in ("traduction.py", "changelog.py") or "__pycache__" in f.parts:
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            if "DFT → Moteurs" in txt:
                fautifs.append(str(f.relative_to(RACINE)))
        self.assertEqual([], fautifs, f"renvois vers le menu disparu : {fautifs}")


class SousOngletDetails(unittest.TestCase):
    """« détaille encore PLUS, vraiment tout à 100 % »."""

    @classmethod
    def setUpClass(cls):
        from lilian.ui.details import details_html
        cls.h = details_html()

    def test_aucun_numero_de_section_en_double(self):
        """Il y en avait cinq : « 9 decies », « 9.9 » et « 9.10 » apparaissaient chacun deux fois."""
        import re
        titres = re.findall(r"<h3>([^<]*)</h3>", self.h)
        nums = [t.split(".")[0] + "." + t.split(".")[1] if t[0].isdigit() and "." in t
                else t.split(".")[0]
                for t in titres if t[0].isdigit()]
        doubles = sorted({n for n in nums if nums.count(n) > 1})
        self.assertEqual([], doubles, f"numéros en double : {doubles}")

    def test_les_sections_vont_de_1_a_17(self):
        import re
        titres = re.findall(r"<h3>(\d+)\.", self.h)
        self.assertIn("17", titres)
        self.assertNotIn("decies", self.h)

    def test_les_unites_sont_donnees(self):
        """C'est ce qu'il a demandé nommément : « quelle unité »."""
        for mot in ("hartree", "kcal/mol", "kJ/mol", "bohr", "ångström", "debye", "ppm", "cm⁻¹"):
            self.assertIn(mot, self.h, f"l'unité « {mot} » n'est nulle part")

    def test_les_facteurs_de_conversion_sont_ecrits(self):
        """Une conversion fausse donne un résultat plausible : les facteurs doivent être lisibles."""
        self.assertIn("627,509474", self.h)
        self.assertIn("2625,499639", self.h)
        self.assertIn("0,52917721092", self.h)

    def test_le_piege_des_nanometres_est_signale(self):
        """OpenMM est en nanomètres, tout le reste de Lilian en ångströms."""
        self.assertIn("nanomètres", self.h)

    def test_le_chemin_des_donnees_est_decrit_pour_chaque_methode(self):
        """« comment les xyz sont noté, envoyé calculé, comment vérifier »."""
        from lilian.ui.details_verif import CHEMINS
        self.assertGreaterEqual(len(CHEMINS), 6)
        for nom, *_ in CHEMINS:
            self.assertIn(nom, self.h, f"la méthode « {nom} » n'est pas décrite")
        for attendu in ("Ce qui est écrit", "Ce qui est lancé", "Ce qui revient", "Unités",
                        "Comment vérifier ailleurs"):
            self.assertIn(attendu, self.h)

    def test_les_fichiers_dechange_sont_nommes(self):
        """Ce sont eux qui rendent un résultat vérifiable ailleurs."""
        for f in ("depart.xyz", "entree_pyscf.py", "molden.input", "system.xml",
                  "resume_lilian.txt", "xtbscan.log", "poses.sdf"):
            self.assertIn(f, self.h, f"{f} n'est mentionné nulle part")

    def test_multiwfn_est_cite_pour_le_qtaim(self):
        """La topologie est la seule chose que Lilian calcule elle-même : il faut dire par quoi
        la contrôler."""
        self.assertIn("Multiwfn", self.h)

    def test_ce_qui_empeche_la_reproductibilite_est_liste(self):
        from lilian.ui.details_verif import ALEAS
        self.assertGreaterEqual(len(ALEAS), 5)
        for nom, _ in ALEAS:
            self.assertIn(nom, self.h)

    def test_la_page_a_vraiment_grossi(self):
        """Garde-fou grossier : si quelqu'un vide la page, le test le dit."""
        self.assertGreater(len(self.h), 70000,
                           f"la page Détails ne fait plus que {len(self.h)} caractères")


if __name__ == "__main__":
    unittest.main()
