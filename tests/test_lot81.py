"""Lot 81 — le graphe fusionné garde des proportions lisibles, se grossit, et marque la jonction
par la seule couleur.

Un graphe qui occupe toute la largeur d'un écran large aplatit ses pentes : un sommet devient un
plateau, et le profil cesse de se lire d'un coup d'œil — ce qui était pourtant la raison de
fusionner les deux séries. Le grossissement, lui, ne vaut que s'il laisse voir quelque chose de
plus : rapprocher l'axe des rangs en gardant l'échelle d'énergie entière aurait rapproché pour
rien.
"""
import math
import os
import sys
import pathlib
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class BaseGraphe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app = QApplication.instance() or QApplication([])

    def graphe(self, fusionner=True, largeur=1500, hauteur=430):
        from lilian.ui.calc_panel import ScanWidget
        g = ScanWidget()
        g.resize(largeur, hauteur)
        d = [1.09 + 0.025 * i for i in range(30)] + [1.09 + 0.02 * i for i in range(20)]
        e = ([0.0] + [i * 2.6 + 9.0 * math.sin(i / 7.0) for i in range(29)]
             + [72.0 + 5.0 * math.sin(i / 5.0) + i * 0.7 for i in range(20)])
        g.set_data(d, e, None, [0] * 30 + [1] * 20, ["C1-H4", "C2-H7"])
        g.fusionner = fusionner
        return g


class LesProportionsRestentLisibles(BaseGraphe):

    def test_la_largeur_est_bornee_par_la_hauteur(self):
        g = self.graphe(largeur=2400, hauteur=430)
        _a, _b, r = g._rects(2400, 430)[0]
        self.assertLessEqual(r.width() / r.height(), g.RAPPORT_MAX + 0.01)

    def test_un_panneau_etroit_prend_ce_qu_il_peut(self):
        """On ne borne que vers le haut : à l'étroit, le graphe utilise toute la place."""
        g = self.graphe(largeur=700, hauteur=430)
        _a, _b, r = g._rects(700, 430)[0]
        self.assertGreater(r.width(), 700 - g.L - g.R - 2)

    def test_le_graphe_est_centre(self):
        g = self.graphe(largeur=2400, hauteur=430)
        _a, _b, r = g._rects(2400, 430)[0]
        gauche, droite = r.x(), 2400 - r.right()
        self.assertLess(abs(gauche - droite), 80)

    def test_les_panneaux_separes_ne_sont_pas_bornes(self):
        """Chacun a déjà son axe de distances : rien ne justifie d'y laisser du vide."""
        g = self.graphe(fusionner=False, largeur=2400, hauteur=430)
        rects = g._rects(2400, 430)
        self.assertEqual(len(rects), 2)
        total = sum(r.width() for _a, _b, r in rects)
        self.assertGreater(total, 2400 - g.L - g.R - 80)


class LeGrossissement(BaseGraphe):

    def test_sans_zoom_tout_est_visible(self):
        g = self.graphe()
        self.assertTrue(g._visible(0, 0, 49))
        self.assertTrue(g._visible(49, 0, 49))

    def test_le_zoom_resserre_la_fenetre(self):
        g = self.graphe()
        g.zoom, g.centre = 4.0, 0.9
        self.assertFalse(g._visible(0, 0, 49))
        self.assertTrue(g._visible(49, 0, 49))

    def test_l_echelle_d_energie_suit_la_fenetre(self):
        """SINON LE ZOOM NE SERT À RIEN : une région plate resterait écrasée."""
        g = self.graphe()
        entiere = g._erange()
        g.zoom, g.centre = 3.0, 0.78
        serree = g._erange()
        self.assertLess(serree[1] - serree[0], (entiere[1] - entiere[0]) / 3.0)
        self.assertGreater(serree[0], 50.0)

    def test_l_echelle_revient_en_vue_entiere(self):
        g = self.graphe()
        entiere = g._erange()
        g.zoom, g.centre = 3.0, 0.78
        g.zoom, g.centre = 1.0, 0.5
        self.assertEqual(g._erange(), entiere)

    def test_le_zoom_ne_s_applique_pas_aux_panneaux_separes(self):
        """Chaque série y a déjà son axe à son échelle : il n'y a rien à rapprocher."""
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        g = self.graphe(fusionner=False)
        ev = QWheelEvent(QPointF(400, 200), QPointF(400, 200), QPoint(0, 0), QPoint(0, 120),
                         Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        g.wheelEvent(ev)
        self.assertEqual(g.zoom, 1.0)

    def _molette(self, sens):
        """Un événement de molette dans le sens demandé, à la convention de l'application.

        Le sens de la molette est un réglage : « deux doigts vers le haut » peut agrandir ou
        réduire selon le choix de l'utilisateur. Un test qui supposerait l'un des deux échouerait
        chez qui a choisi l'autre, sans qu'aucun défaut n'existe. On demande donc le sens au même
        module que le code éprouvé.
        """
        from PySide6.QtCore import QPoint, QPointF, Qt
        from PySide6.QtGui import QWheelEvent
        from lilian.ui import zoom as Z
        for cran in (120, -120):
            ev = QWheelEvent(QPointF(700, 200), QPointF(700, 200), QPoint(0, 0),
                             QPoint(0, cran), Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
            if (Z.delta_zoom(ev) > 0) == (sens > 0):
                return ev
        raise AssertionError("aucun sens de molette ne correspond")

    def test_la_molette_grossit_en_fusionne(self):
        g = self.graphe()
        g.show()
        self.app.processEvents()
        g.wheelEvent(self._molette(+1))
        self.assertGreater(g.zoom, 1.0)
        g.close()

    def test_la_molette_en_sens_inverse_reduit(self):
        g = self.graphe()
        g.show()
        self.app.processEvents()
        g.zoom = 4.0
        g.wheelEvent(self._molette(-1))
        self.assertLess(g.zoom, 4.0)
        g.close()

    def test_le_grossissement_est_borne(self):
        g = self.graphe()
        g.show()
        self.app.processEvents()
        for _ in range(60):
            g.wheelEvent(self._molette(+1))
        self.assertLessEqual(g.zoom, 20.0)
        for _ in range(80):
            g.wheelEvent(self._molette(-1))
        self.assertEqual(g.zoom, 1.0)
        g.close()

    def test_le_double_clic_revient_a_la_vue_entiere(self):
        """Un grossissement doit toujours pouvoir être défait, sans chercher comment."""
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        g = self.graphe()
        g.zoom, g.centre = 5.0, 0.3
        ev = QMouseEvent(QMouseEvent.MouseButtonDblClick, QPointF(700, 200),
                         Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        g.mouseDoubleClickEvent(ev)
        self.assertEqual(g.zoom, 1.0)
        self.assertEqual(g.centre, 0.5)


class LaJonctionSeLitParLaCouleur(BaseGraphe):

    def test_plus_de_trait_vertical_dans_le_code(self):
        """La couleur de la courbe et celle de la bande le disent déjà deux fois."""
        import pathlib
        src = pathlib.Path(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        t = (src / "lilian" / "ui" / "calc_panel.py").read_text(encoding="utf-8")
        i = t.index("def _dessiner_bandes")
        j = t.find("\n    def ", i + 1)
        corps = t[i:j if j > 0 else len(t)]
        self.assertNotIn("Qt.DashLine", corps)
        self.assertIn("LEG_COLORS", corps)

    def test_les_deux_bandes_sont_tracees(self):
        from PySide6.QtGui import QImage, QPainter
        g = self.graphe()
        img = QImage(1500, 430, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        try:
            g.draw(p, 1500, 430)
        finally:
            p.end()
        _a, _b, r = g._rects(1500, 430)[0]
        y = int(r.bottom() + 11)
        couleurs = {img.pixel(x, y) for x in range(int(r.x()) + 4, int(r.right()) - 4, 7)}
        self.assertGreaterEqual(len(couleurs), 2, "les deux bandes n'ont pas des couleurs distinctes")

    def test_le_dessin_ne_leve_rien_a_tout_grossissement(self):
        from PySide6.QtGui import QImage, QPainter
        for zoom in (1.0, 2.0, 8.0, 20.0):
            for centre in (0.0, 0.5, 1.0):
                g = self.graphe()
                g.zoom, g.centre = zoom, centre
                img = QImage(1500, 430, QImage.Format_ARGB32)
                p = QPainter(img)
                try:
                    g.draw(p, 1500, 430)
                finally:
                    p.end()

    def test_la_courbe_ne_deborde_pas_du_cadre(self):
        """Grossie, elle se dessinait par-dessus l'axe des ordonnées et jusqu'au bord du widget."""
        from PySide6.QtGui import QImage, QPainter
        g = self.graphe()
        # LE BORD DE LA FENÊTRE DOIT COUPER UNE SÉRIE, pas tomber entre les deux.
        #
        # Si la coupure tombe à la jonction, les images écartées sont si loin qu'elles sortent du
        # widget entier et ne peignent rien : la découpe ne change alors rien et le test ne
        # mesure plus ce qu'il croit. C'est au bord d'une série que le trait traverse le cadre.
        g.zoom, g.centre = 3.0, 0.78
        img = QImage(1500, 430, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        try:
            g.draw(p, 1500, 430)
        finally:
            p.end()
        _a, _b, r = g._rects(1500, 430)[0]
        # TOUTE la zone à gauche du cadre est examinée, pas une colonne : les points sortis de la
        # fenêtre peuvent tomber n'importe où, et une sonde unique les manque selon le réglage.
        # Seules les graduations d'énergie y ont leur place, et elles sont grises.
        bleus = 0
        for x in range(2, max(3, int(r.x()) - 2)):
            for y in range(int(r.top()) + 2, int(r.bottom()) - 2, 3):
                c = img.pixel(x, y)
                rouge, vert, bleu = (c >> 16) & 255, (c >> 8) & 255, c & 255
                # la courbe est franchement colorée ; le texte des graduations est gris
                if bleu > rouge + 40 or rouge > bleu + 40:
                    bleus += 1
        self.assertEqual(bleus, 0, "la courbe déborde à gauche du cadre (%d pixels)" % bleus)


class LaCourbePorteLaCouleurDeSaSerie(BaseGraphe):
    """Depuis qu'il n'y a plus de trait vertical, c'est elle qui marque le changement de liaison."""

    def _image(self, g, largeur=1500, hauteur=430):
        from PySide6.QtGui import QImage, QPainter
        img = QImage(largeur, hauteur, QImage.Format_ARGB32)
        img.fill(0xFFFFFFFF)
        p = QPainter(img)
        try:
            g.draw(p, largeur, hauteur)
        finally:
            p.end()
        return img

    def _teinte_du_trait(self, img, g, k):
        """Couleur dominante du segment qui suit l'image `k` : rouge ou bleu."""
        x0, y0 = g._pt(k, 1500, 430)
        x1, y1 = g._pt(k + 1, 1500, 430)
        x, y = int((x0 + x1) / 2), int((y0 + y1) / 2)
        for dx in range(-2, 3):
            for dy in range(-3, 4):
                c = img.pixel(x + dx, y + dy)
                r, _v, b = (c >> 16) & 255, (c >> 8) & 255, c & 255
                if r > b + 40:
                    return "rouge"
                if b > r + 40:
                    return "bleu"
        return "rien"

    def test_chaque_serie_a_la_couleur_de_ses_points(self):
        """LE DÉFAUT : la couleur venait du rang du PANNEAU, et il n'y en a qu'un une fois fusionné.

        Toute la courbe était donc tracée dans la couleur de la première série — bleue de bout en
        bout — pendant que les points, eux, changeaient à la jonction. On lisait une courbe bleue
        semée de points rouges sous une bande rouge : trois signaux qui se contredisent.
        """
        g = self.graphe()
        img = self._image(g)
        self.assertEqual(self._teinte_du_trait(img, g, 10), "bleu")
        self.assertEqual(self._teinte_du_trait(img, g, 40), "rouge")

    def test_les_panneaux_separes_gardent_leurs_couleurs(self):
        g = self.graphe(fusionner=False)
        img = self._image(g)
        self.assertEqual(self._teinte_du_trait(img, g, 10), "bleu")
        self.assertEqual(self._teinte_du_trait(img, g, 40), "rouge")

    def test_le_segment_de_jonction_existe_en_fusionne(self):
        """La continuité du profil est tout l'intérêt de la mise bout à bout."""
        g = self.graphe()
        img = self._image(g)
        self.assertNotEqual(self._teinte_du_trait(img, g, 29), "rien")

    def test_il_n_existe_pas_en_panneaux_separes(self):
        """Chacun a son axe : un trait les reliant traverserait un intervalle qui n'existe pas."""
        g = self.graphe(fusionner=False)
        img = self._image(g)
        self.assertEqual(self._teinte_du_trait(img, g, 29), "rien")


class LAxeDesRangsEstGradue(BaseGraphe):
    """Sans numéro d'image, une vue grossie ne se rattache à rien."""

    def _texte_dessine(self, g, largeur=1500, hauteur=430):
        from PySide6.QtGui import QPainter, QPicture
        pic = QPicture()
        p = QPainter(pic)
        vus = []
        original = QPainter.drawText

        def espion(self_p, *a):
            if a and isinstance(a[-1], str):
                vus.append(a[-1])
            return original(self_p, *a)

        QPainter.drawText = espion
        try:
            g.draw(p, largeur, hauteur)
        finally:
            QPainter.drawText = original
            p.end()
        return vus

    def test_les_numeros_d_images_sont_ecrits(self):
        g = self.graphe()
        textes = self._texte_dessine(g)
        self.assertIn("1", textes)
        self.assertTrue(any(x.isdigit() and int(x) > 25 for x in textes),
                        "aucune graduation dans la seconde moitié")

    def test_la_vue_entiere_ne_se_dit_pas_grossie(self):
        g = self.graphe()
        self.assertFalse([x for x in self._texte_dessine(g) if "zoom" in x.lower()])

    def test_une_vue_grossie_se_presente_comme_telle(self):
        """Sinon on la prend pour un autre calcul : échelle changée, une seule série visible."""
        g = self.graphe()
        g.zoom, g.centre = 3.0, 0.78
        textes = self._texte_dessine(g)
        legende = [x for x in textes if "zoom" in x.lower() or "grossi" in x.lower()]
        self.assertTrue(legende, "rien n'indique que la vue est grossie")
        self.assertTrue(any("50" in x for x in legende),
                        "la légende doit dire sur combien d'images on se trouve")

    def test_les_graduations_suivent_le_grossissement(self):
        g = self.graphe()
        g.zoom, g.centre = 3.0, 0.78
        nombres = [int(x) for x in self._texte_dessine(g) if x.isdigit()]
        self.assertTrue(nombres)
        self.assertGreater(min(n for n in nombres if n > 2), 20,
                           "les graduations montrent encore le début de la série")


if __name__ == "__main__":
    unittest.main()


class LArchiveDUnResultatEstPlafonnee(unittest.TestCase):
    """Un .lilian ne doit pas gonfler sans limite parce qu'un dossier contient beaucoup de fichiers."""

    def projet(self, fichiers, taille=1024):
        import shutil
        import tempfile
        from pathlib import Path
        from lilian.project2 import LilianProject
        base = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, base, True)
        travail = base / "calcul"
        travail.mkdir()
        for i in range(fichiers):
            (travail / ("f%04d.dat" % i)).write_bytes(b"\x01" * taille)
        pr = LilianProject.create(base / "x.lilian", "x")
        sid = pr.add_session("essai")
        return pr, sid, travail

    def test_un_dossier_ordinaire_est_embarque_en_entier(self):
        pr, sid, travail = self.projet(12)
        rid = pr.add_result(sid, "dock", "essai", {}, {}, "LIL1", str(travail))
        self.assertEqual(len(pr.fichiers_absents(rid)), 0)
        pr.close()

    def test_le_plafond_porte_sur_l_archive_entiere_pas_seulement_par_fichier(self):
        """LE DÉFAUT : la limite était par fichier, donc mille petits fichiers passaient tous.

        Un .lilian de quelques dizaines de kilo-octets pouvait ainsi atteindre plusieurs
        gigaoctets, et comme l'archivage suit chaque résultat, le projet se recopiait à chaque
        calcul, de plus en plus lourd.
        """
        from lilian.project2 import LilianProject
        ancien = LilianProject.TOTAL_MAX
        LilianProject.TOTAL_MAX = 5000
        try:
            pr, sid, travail = self.projet(20, taille=1000)
            rid = pr.add_result(sid, "dock", "essai", {}, {}, "LIL1", str(travail))
            absents = pr.fichiers_absents(rid)
            self.assertTrue(absents, "le plafond total n'a rien retenu")
            self.assertLess(len(absents), 20, "plus rien n'a été embarqué")
            pr.close()
        finally:
            LilianProject.TOTAL_MAX = ancien

    def test_le_nombre_de_fichiers_est_lui_aussi_plafonne(self):
        from lilian.project2 import LilianProject
        ancien = LilianProject.NOMBRE_MAX
        LilianProject.NOMBRE_MAX = 5
        try:
            pr, sid, travail = self.projet(12)
            rid = pr.add_result(sid, "dock", "essai", {}, {}, "LIL1", str(travail))
            self.assertEqual(len(pr.fichiers_absents(rid)), 7)
            pr.close()
        finally:
            LilianProject.NOMBRE_MAX = ancien

    def test_rien_n_est_perdu_le_projet_dit_ce_qu_il_n_a_pas_pris(self):
        """« Le chercheur décide, le logiciel suit » : on prévient, on n'interdit pas."""
        from lilian.project2 import LilianProject
        ancien = LilianProject.NOMBRE_MAX
        LilianProject.NOMBRE_MAX = 3
        try:
            pr, sid, travail = self.projet(8)
            rid = pr.add_result(sid, "dock", "essai", {}, {}, "LIL1", str(travail))
            noms = [c for c, _taille in pr.fichiers_absents(rid)]
            self.assertTrue(all(n.endswith(".dat") for n in noms))
            self.assertTrue(all(taille > 0 for _c, taille in pr.fichiers_absents(rid)),
                            "la taille des fichiers écartés doit rester connue")
            self.assertEqual(len(pr.results(sid)), 1, "le résultat lui-même a été perdu")
            pr.close()
        finally:
            LilianProject.NOMBRE_MAX = ancien


class AucunTestNeDependDUnFixtureFabriqueALaMain(unittest.TestCase):
    """Un test qui s'ignore en silence annonce une couverture qu'il n'apporte pas."""

    def test_pas_de_dossier_de_travail_code_en_dur(self):
        """LE DÉFAUT : dix tests visaient « /tmp/figtest », absent du dépôt.

        Ils s'ignoraient donc sur la machine de l'auteur comme dans l'intégration continue, et ce
        depuis toujours : la suite annonçait vert sans avoir rien vérifié de ce qu'ils gardent.
        Un fixture doit être construit par la suite elle-même, jamais cherché à un chemin absolu.
        """
        import re
        racine = pathlib.Path(__file__).resolve().parent
        motif = re.compile(r'(?:exists\(\)|is_dir\(\)|open\()[^\n]*["\']/(?:tmp|home|Users)/')
        coupables = []
        for f in sorted(racine.glob("test_*.py")):
            for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                nu = ligne.strip()
                if nu.startswith("#") or motif.search(ligne) is None:
                    continue
                coupables.append("%s:%d" % (f.name, n))
        self.assertEqual(coupables, [], "fixture attendu à un chemin absolu : " + ", ".join(coupables))

    def test_le_travail_de_figures_se_construit_tout_seul(self):
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent")
        d = pathlib.Path(aide_figtest.dossier())
        self.assertTrue((d / "job.pkl").exists())
        self.assertTrue((d / "figures_job.pkl").exists())

    def test_le_travail_de_figures_est_un_vrai_calcul(self):
        """Un faux `job` passerait les tests sans rien prouver."""
        import pickle
        import aide_figtest
        if not aide_figtest.disponible():
            self.skipTest("PySCF absent")
        with open(pathlib.Path(aide_figtest.dossier()) / "job.pkl", "rb") as f:
            job = pickle.load(f)
        familles = {}
        for cp in job["cps"]:
            familles[cp.kind] = familles.get(cp.kind, 0) + 1
        self.assertEqual(familles.get("ncp"), len(job["cluster"]["els"]),
                         "il faut un point de noyau par atome")
        self.assertGreaterEqual(familles.get("bcp", 0), 10, "trop peu de points de liaison")
        self.assertIn("[GTO]", job["molden"], "le MOLDEN doit être le texte du fichier")
        rhos = [float(cp.rho) for cp in job["cps"]]
        self.assertTrue(all(r > 0 for r in rhos), "une densité doit être positive")
